"""End-to-end REST API integration tests using FastAPI TestClient."""
from __future__ import annotations

import io
import json
import zipfile

from fastapi.testclient import TestClient


def test_health_presets_and_samples(client: TestClient) -> None:
    """Basic metadata endpoints return expected structures."""
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_presets = client.get("/api/presets")
    assert r_presets.status_code == 200
    presets = r_presets.json()
    assert len(presets) == 7
    preset_ids = {p["id"] for p in presets}
    assert "dijkstra" in preset_ids
    assert "bst_tree" in preset_ids

    r_samples = client.get("/api/samples")
    assert r_samples.status_code == 200
    sample_names = {s["filename"] for s in r_samples.json()}
    assert len(sample_names) == 22
    assert {"01.tg", "02.tg", "08.tg", "10.tg", "20.tg", "strom_hvezdicky.tg", "multigraf_smycky.tg"}.issubset(
        sample_names
    )


def test_generate_preset_import_and_crud_flow(client: TestClient) -> None:
    """Full lifecycle: generate, preset, import-tg, import-sample, layout, structure, delete."""
    # 1) Generate batch of 2 graphs
    r_gen = client.post(
        "/api/graphs/generate",
        json={
            "count": 2,
            "node_count_min": 5,
            "node_count_max": 5,
            "edge_count_min": 6,
            "edge_count_max": 6,
            "directed": False,
            "weighted": True,
            "seed": 777,
            "tag": "TestBatch",
            "title": "Zkouška",
        },
    )
    assert r_gen.status_code == 200
    graphs = r_gen.json()["graphs"]
    assert len(graphs) == 2
    g_id = graphs[0]["id"]

    # 2) Generate from preset 'dijkstra'
    r_preset = client.post("/api/graphs/preset/dijkstra")
    assert r_preset.status_code == 200
    preset_graph = r_preset.json()
    assert preset_graph["directed"] is False
    assert preset_graph["weighted"] is True
    assert len(preset_graph["nodes"]) == 7

    # 3) Import raw .tg
    r_imp = client.post(
        "/api/graphs/import-tg",
        json={
            "tg_text": "u A;\nu B;\nu C;\nh A - B 2 :h1;\nh B - C 3 :h2;\nh A - C 10 :h3;",
            "title": "Ruční import",
            "tag": "Import",
        },
    )
    assert r_imp.status_code == 200
    imp_graph = r_imp.json()
    assert len(imp_graph["nodes"]) == 3
    assert len(imp_graph["edges"]) == 3

    # 4) Import official sample 01.tg
    r_sample = client.post("/api/graphs/import-sample/01.tg")
    assert r_sample.status_code == 200
    sample_graph = r_sample.json()
    assert len(sample_graph["nodes"]) > 0

    # 5) PATCH layout (positions + title + tag)
    r_layout = client.patch(
        f"/api/graphs/{g_id}/layout",
        json={
            "positions": {"A": {"x": 123.5, "y": 234.5}},
            "title": "Upravený název",
            "tag": "Upraveno",
        },
    )
    assert r_layout.status_code == 200
    updated_layout = r_layout.json()
    assert updated_layout["title"] == "Upravený název"
    assert updated_layout["tag"] == "Upraveno"
    node_a = next(n for n in updated_layout["nodes"] if n["id"] == "A")
    assert node_a["x"] == 123.5
    assert node_a["y"] == 234.5

    # 6) PATCH structure (recomputes properties and .tg source)
    r_struct = client.patch(
        f"/api/graphs/{imp_graph['id']}/structure",
        json={
            "nodes": [
                {"id": "A", "label": "A", "x": 100.0, "y": 100.0},
                {"id": "B", "label": "B", "x": 300.0, "y": 100.0},
                {"id": "C", "label": "C", "x": 500.0, "y": 100.0},
            ],
            "edges": [
                {"id": "h1", "source": "A", "target": "B", "weight": 2.0, "label": "h1"},
                {"id": "h2", "source": "B", "target": "C", "weight": 3.0, "label": "h2"},
            ],
            "directed": False,
            "weighted": True,
        },
    )
    assert r_struct.status_code == 200
    struct_graph = r_struct.json()
    assert struct_graph["properties"]["is_tree"] is True
    assert len(struct_graph["edges"]) == 2
    assert "h A - B 2 :h1;" in struct_graph["tg_source"]

    # 7) DELETE graph and verify 404 afterwards
    r_del = client.delete(f"/api/graphs/{g_id}")
    assert r_del.status_code == 200
    assert r_del.json() == {"deleted": True}

    r_missing = client.get(f"/api/graphs/{g_id}")
    assert r_missing.status_code == 404


def test_solve_grade_and_exports(client: TestClient) -> None:
    """Integration test for /solve, /grade, and /export/{tg,zip,csv,json}."""
    r_imp = client.post(
        "/api/graphs/import-tg",
        json={
            "tg_text": (
                "u A;\nu B;\nu C;\nu D;\n"
                "h A - B 2 :h1;\n"
                "h B - D 3 :h2;\n"
                "h A - C 1 :h3;\n"
                "h C - D 4 :h4;\n"
            ),
            "title": "Testovací graf",
            "tag": "Zkouška",
        },
    )
    assert r_imp.status_code == 200
    graph_id = r_imp.json()["id"]

    # Solve Dijkstra
    r_solve = client.post(
        f"/api/graphs/{graph_id}/solve",
        json={"algorithm": "dijkstra", "source": "A", "target": "D"},
    )
    assert r_solve.status_code == 200
    solve_data = r_solve.json()
    assert solve_data["valid"] is True
    assert solve_data["result"]["distance"] == 5
    assert len(solve_data["steps"]) > 0

    # Grade shortest path (both A->B->D and A->C->D have distance 5)
    r_grade = client.post(
        f"/api/graphs/{graph_id}/grade",
        json={
            "task_type": "shortest_path",
            "answer": "A -> C -> D",
            "source": "A",
            "target": "D",
        },
    )
    assert r_grade.status_code == 200
    grade_data = r_grade.json()
    assert grade_data["correct"] is True
    assert grade_data["score"] == 1.0

    # Export single .tg
    r_tg = client.get(f"/api/graphs/{graph_id}/export/tg")
    assert r_tg.status_code == 200
    assert "u A;" in r_tg.text
    assert "h A - B 2 :h1;" in r_tg.text

    # Export ZIP
    r_zip = client.post("/api/export/zip", json={"graph_ids": [graph_id]})
    assert r_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip.content), "r") as zf:
        names = zf.namelist()
        assert "README.txt" in names
        assert any(name.endswith(".tg") for name in names)

    # Export CSV (UTF-8 BOM + expected columns)
    r_csv = client.post("/api/export/csv", json={"graph_ids": [graph_id]})
    assert r_csv.status_code == 200
    assert r_csv.text.startswith("\ufeff")
    assert "graph_id,title,tag" in r_csv.text
    assert graph_id in r_csv.text

    # Export JSON
    r_json = client.post("/api/export/json", json={"graph_ids": [graph_id]})
    assert r_json.status_code == 200
    payload = json.loads(r_json.text)
    assert payload["count"] == 1
    assert payload["graphs"][0]["id"] == graph_id


def test_empty_graph_and_bst_endpoints_persisted_in_sqlite(client: TestClient) -> None:
    """Test POST /api/graphs/empty, /preset/bst_tree, and /bst check/insert/delete persistence."""
    # 1) Create empty graph
    r_empty = client.post(
        "/api/graphs/empty",
        json={
            "title": "Prázdné plátno",
            "tag": "Ruční",
            "directed": True,
            "weighted": False,
        },
    )
    assert r_empty.status_code == 200
    empty_graph = r_empty.json()
    assert empty_graph["title"] == "Prázdné plátno"
    assert empty_graph["directed"] is True
    assert empty_graph["weighted"] is False
    assert empty_graph["nodes"] == []
    assert empty_graph["edges"] == []

    # 2) Generate BST from preset 'bst_tree'
    r_bst_preset = client.post("/api/graphs/preset/bst_tree")
    assert r_bst_preset.status_code == 200
    bst_graph = r_bst_preset.json()
    bst_id = bst_graph["id"]
    assert bst_graph["directed"] is True
    assert len(bst_graph["nodes"]) == 7
    assert len(bst_graph["edges"]) == 6
    assert bst_graph["properties"]["is_bst"] is True

    # 3) BST check
    r_chk = client.post(f"/api/graphs/{bst_id}/bst", json={"operation": "check"})
    assert r_chk.status_code == 200
    chk_data = r_chk.json()
    assert chk_data["is_bst"] is True
    assert chk_data["root"] is not None
    assert chk_data["mutated"] is False

    # 4) BST insert new unique value "105" and verify SQLite persistence via GET
    r_ins = client.post(
        f"/api/graphs/{bst_id}/bst",
        json={"operation": "insert", "value": "105"},
    )
    assert r_ins.status_code == 200
    ins_data = r_ins.json()
    assert ins_data["is_bst"] is True
    assert ins_data["mutated"] is True
    assert len(ins_data["graph"]["nodes"]) == 8

    r_get_after_ins = client.get(f"/api/graphs/{bst_id}")
    assert r_get_after_ins.status_code == 200
    persisted_ins = r_get_after_ins.json()
    assert "105" in {n["id"] for n in persisted_ins["nodes"]}
    assert persisted_ins["properties"]["is_bst"] is True

    # 5) BST delete root (2-child case) and verify SQLite persistence via GET
    root_to_delete = chk_data["root"]
    r_del = client.post(
        f"/api/graphs/{bst_id}/bst",
        json={"operation": "delete", "value": root_to_delete},
    )
    assert r_del.status_code == 200
    del_data = r_del.json()
    assert del_data["is_bst"] is True
    assert del_data["mutated"] is True
    assert root_to_delete not in {n["id"] for n in del_data["graph"]["nodes"]}

    r_get_after_del = client.get(f"/api/graphs/{bst_id}")
    assert r_get_after_del.status_code == 200
    persisted_del = r_get_after_del.json()
    assert len(persisted_del["nodes"]) == 7
    assert root_to_delete not in {n["id"] for n in persisted_del["nodes"]}
    assert persisted_del["properties"]["is_bst"] is True


def test_matrix_walks_filter_and_new_export_endpoints(client: TestClient) -> None:
    """Test /matrix, /walks, /filter, /export/analysis, /export/matrices-zip, and /export/exam-package."""
    # Import official sample 01.tg
    r_sample = client.post("/api/graphs/import-sample/01.tg")
    assert r_sample.status_code == 200
    graph_id = r_sample.json()["id"]

    # 1) POST /api/graphs/{id}/matrix
    r_mat = client.post(
        f"/api/graphs/{graph_id}/matrix",
        json={
            "matrix_type": "adjacency_power",
            "power": 3,
            "row": "A",
            "col": "F",
            "search_value": "2",
            "min_walks": 5,
        },
    )
    assert r_mat.status_code == 200
    mat_data = r_mat.json()
    assert mat_data["matrix_type"] == "adjacency_power"
    assert mat_data["cell_lookup"] == {"row": "A", "col": "F", "value": 2, "found": True}
    assert mat_data["search_matches"]["count"] >= 1
    assert mat_data["min_walks_nodes"] is not None
    assert mat_data["stats"]["rows"] == 8

    # 2) POST /api/graphs/{id}/walks
    r_walks = client.post(
        f"/api/graphs/{graph_id}/walks",
        json={"source": "A", "target": "F", "length": 3, "max_output": 20},
    )
    assert r_walks.status_code == 200
    walks_data = r_walks.json()
    assert walks_data["valid"] is True
    assert walks_data["total_count"] == 2
    assert walks_data["walks"] == [["A", "B", "C", "F"], ["A", "D", "E", "F"]]

    # 3) POST /api/graphs/{id}/filter
    r_filter = client.post(
        f"/api/graphs/{graph_id}/filter",
        json={"degree_type": "total", "exact_degree": 7, "exact_weight": 7.0},
    )
    assert r_filter.status_code == 200
    filter_data = r_filter.json()
    assert [m["id"] for m in filter_data["degree_matches"]] == ["E"]
    assert {e["id"] for e in filter_data["weight_matches"]} == {"h13", "h14"}

    # 4) GET /api/graphs/{id}/export/analysis
    r_analysis = client.get(
        f"/api/graphs/{graph_id}/export/analysis",
        params={"source": "A", "target": "F"},
    )
    assert r_analysis.status_code == 200
    assert "text/plain" in r_analysis.headers["content-type"]
    assert len(r_analysis.text) > 200
    assert "A" in r_analysis.text and "F" in r_analysis.text

    # 5) GET /api/graphs/{id}/export/matrices-zip
    r_mzip = client.get(
        f"/api/graphs/{graph_id}/export/matrices-zip",
        params={"power": 3},
    )
    assert r_mzip.status_code == 200
    assert "application/zip" in r_mzip.headers["content-type"]
    with zipfile.ZipFile(io.BytesIO(r_mzip.content), "r") as zf:
        m_names = set(zf.namelist())
        assert "README.txt" in m_names
        assert "matice_sousednosti.csv" in m_names
        assert "matice_incidence.csv" in m_names
        assert "matice_mocnina_A3.csv" in m_names
        assert "matice_vzdalenosti_fw.csv" in m_names
        # Verify UTF-8 BOM on CSVs
        assert zf.read("matice_sousednosti.csv").decode("utf-8").startswith("\ufeff")

    # 6) POST /api/graphs/{id}/export/exam-package
    r_exam = client.post(
        f"/api/graphs/{graph_id}/export/exam-package",
        json={
            "exam_name": "Test1",
            "group": "B",
            "task_type": "dijkstra",
            "source": "A",
            "target": "F",
            "focus_node": "E",
            "matrix_type": "incidence",
            "power": 3,
        },
    )
    assert r_exam.status_code == 200
    assert "application/zip" in r_exam.headers["content-type"]
    assert "Test1_Skupina_B_komplet.zip" in r_exam.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(r_exam.content), "r") as zf:
        exam_names = set(zf.namelist())
        assert "Test1_Skupina_B.tg" in exam_names
        assert "Test1_Skupina_B_analyza.txt" in exam_names
        assert "Test1_Skupina_B_KLIC_vysledky.json" in exam_names
        assert "Test1_Skupina_B_KLIC_tabulka.csv" in exam_names
        assert "matice/Test1_Skupina_B_incidence.csv" in exam_names
        assert "matice/Test1_Skupina_B_sousednost.csv" in exam_names
        assert "matice/Test1_Skupina_B_vzdalenosti.csv" in exam_names

        key_json = json.loads(zf.read("Test1_Skupina_B_KLIC_vysledky.json").decode("utf-8"))
        assert key_json["exam_name"] == "Test1"
        assert key_json["group"] == "B"
        assert key_json["focus_node_details"]["id"] == "E"
        assert key_json["algorithm_solution"]["algorithm"] == "dijkstra"
        assert key_json["algorithm_solution"]["result"]["distance"] == 6
        assert zf.read("Test1_Skupina_B_KLIC_tabulka.csv").decode("utf-8").startswith("\ufeff")
