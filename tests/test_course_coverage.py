"""
test_course_coverage.py — Ověření kompletního pokrytí předmětu Teorie grafů (PEF MENDELU)

Testuje:
- Všech 20 oficiálních cvičných grafů (01.tg–20.tg) z cviceni_Teorie_Grafu
- Opravy .tg parseru a exporteru (prokládaný zápis, operátory <, -, >, smyčky, multihrany)
- Cvičení 1 (10 vlastností grafu, charakteristiky uzlů)
- Cvičení 2 (všech 9 maticových a seznamových reprezentací)
- Cvičení 3 (Kirchhoff / počet koster, Jarník–Prim, maximální kostra, průchody stromem)
- Cvičení 4 (Moorův, Floyd–Warshall, nejdelší, nejširší, nejbezpečnější cesta, CPM)
- Cvičení 5 & TGR06–09 (Edmonds–Karp se zlepšujícími polocestami, čínský pošťák, TSP, párování/König, hranové barvení)
- Nové API endpointy, písemkové scénáře a krokovací vizualizace
"""

import networkx as nx
import pytest
from fastapi.testclient import TestClient

from main import app
from exporter import parse_tg, export_to_tg
from sample_library import list_sample_graphs, load_sample_tg
from solver import (
    graph_properties,
    vertex_characteristics,
    graph_representations,
    floyd_warshall_all_pairs,
    spanning_tree_count,
    minimum_spanning_tree,
    prim_mst,
    prim_steps,
    maximum_spanning_tree,
    tree_traversals,
    moore_shortest_path,
    longest_path_dag,
    widest_path,
    widest_path_steps,
    safest_path,
    cpm_analysis,
    cpm_steps,
    edmonds_karp_max_flow,
    edmonds_karp_steps,
    chinese_postman,
    tsp_solve,
    matching_and_covering,
    edge_coloring,
    compute_all_algorithms,
)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


class TestTgFormatAnd20Samples:
    """Ověření gramatiky .tg a bezchybného zpracování všech 20 vzorových grafů."""

    def test_interleaved_tg_preserves_node_order_and_reverse_operator(self):
        """01.tg má hranu 'h A < E 2 :h4;' před deklarací 'u D; u E;' — uzly D a E se nesmí prohodit."""
        txt = load_sample_tg("01")
        parsed = parse_tg(txt, directed=None)
        assert parsed["directed"] is True
        assert parsed["weighted"] is True
        assert parsed["node_labels"] == ["A", "B", "C", "D", "E", "F", "G", "H"]
        # Ověř obrácenou hranu h A < E 2 :h4; => hrana E (4) -> A (0) s váhou 2 a štítkem h4
        h4 = next(e for e in parsed["edge_list"] if e["label"] == "h4")
        assert h4["source"] == 4
        assert h4["target"] == 0
        assert h4["weight"] == 2

    def test_undirected_export_uses_dash_operator(self):
        """Export neorientovaného grafu musí používat '-', orientovaného '>'."""
        undir_data = {
            "config": {"directed": False, "weighted": True},
            "properties": {"node_count": 2},
            "edge_list": [{"source": 0, "target": 1, "weight": 5, "label": "h1"}],
        }
        tg_u = export_to_tg(undir_data)
        assert "h A - B 5 :h1;" in tg_u

        dir_data = {
            "config": {"directed": True, "weighted": True},
            "properties": {"node_count": 2},
            "edge_list": [{"source": 0, "target": 1, "weight": 5, "label": "h1"}],
        }
        tg_d = export_to_tg(dir_data)
        assert "h A > B 5 :h1;" in tg_d

    def test_selfloops_and_multiedges_classification(self):
        """03.tg má smyčky (prostý=Ano, jednoduchý=Ne); 04.tg má multihrany (prostý=Ne, jednoduchý=Ne)."""
        p03 = parse_tg(load_sample_tg("03"), directed=None)
        props03 = graph_properties(p03["graph"], edge_list=p03["edge_list"])
        assert props03["has_selfloops"] is True
        assert props03["has_multiedges"] is False
        assert props03["is_simple_no_multiedges"] is True
        assert props03["is_jednoduchy"] is False

        p04 = parse_tg(load_sample_tg("04"), directed=None)
        props04 = graph_properties(p04["graph"], edge_list=p04["edge_list"])
        assert props04["has_multiedges"] is True
        assert props04["is_simple_no_multiedges"] is False
        assert props04["is_jednoduchy"] is False

    def test_k5_sample_20_properties_and_cayley(self):
        """20.tg je úplný graf K_5: úplný, 4-regulární, nerovinný, 125 koster (5^3)."""
        p20 = parse_tg(load_sample_tg("20"), directed=None)
        G = p20["graph"]
        props = graph_properties(G, edge_list=p20["edge_list"])
        assert props["is_directed"] is False
        assert props["is_complete"] is True
        assert props["is_regular"] is True
        assert props["regular_degree"] == 4
        assert props["is_planar"] is False
        assert props["is_bipartite"] is False
        assert props["clique_number"] == 5
        assert props["independence_number"] == 1

        stc = spanning_tree_count(G, edge_list=p20["edge_list"])
        assert stc["count"] == 125

    def test_all_20_samples_parse_and_solve_cleanly(self):
        """Všech 20 souborů 01.tg–20.tg projde kompletní analýzou bez výjimky."""
        samples = list_sample_graphs()
        assert len(samples) == 20
        for meta in samples:
            txt = load_sample_tg(meta["id"])
            p = parse_tg(txt, directed=None)
            G = p["graph"]
            props = graph_properties(G, edge_list=p["edge_list"], node_labels=p["node_labels"])
            assert "error" not in props
            algos = compute_all_algorithms(G, edge_list=p["edge_list"], node_labels=p["node_labels"])
            assert len(algos["vertex_characteristics"]) == p["node_count"]
            assert len(algos["representations"]["incidence_matrix"]) == p["node_count"]
            assert len(algos["representations"]["incidence_matrix"][0]) == p["edge_count"]
            if not p["directed"] and props["is_connected"]:
                assert algos["mst"]["total_weight"] == algos["prim_mst"]["total_weight"]
                assert algos["max_spanning_tree"]["total_weight"] >= algos["mst"]["total_weight"]


class TestExercise1And2MatricesAndVertices:
    """Cvičení 1 & 2: charakteristiky uzlů a 9 maticových/seznamových reprezentací."""

    def test_vertex_characteristics_handshake_and_incidence(self):
        p = parse_tg(load_sample_tg("06"), directed=None)
        G = p["graph"]
        vchars = vertex_characteristics(G, edge_list=p["edge_list"], node_labels=p["node_labels"])
        sum_out = sum(v["out_degree"] for v in vchars)
        sum_in = sum(v["in_degree"] for v in vchars)
        assert sum_out == p["edge_count"]
        assert sum_in == p["edge_count"]

        rep = graph_representations(G, edge_list=p["edge_list"], node_labels=p["node_labels"])
        inc = rep["incidence_matrix"]
        # V orientovaném grafu bez smyček má každý sloupec matice incidence součet 0 (+1 a -1)
        for col in range(p["edge_count"]):
            assert sum(inc[row][col] for row in range(p["node_count"])) == 0
        assert rep["adjacency_power_2"] is not None
        assert rep["adjacency_power_3"] is not None
        assert rep["floyd_warshall"]["error"] is None


class TestExercise3TreesAndSpanningTrees:
    """Cvičení 3: Kirchhoffův počet koster, Jarník–Prim, maximální kostra, průchody stromem."""

    def test_kirchhoff_spanning_tree_count_known_graphs(self):
        # Strom na 6 uzlech => přesně 1 kostra
        T = nx.path_graph(6)
        assert spanning_tree_count(T)["count"] == 1
        # Cyklus C_7 => přesně 7 koster
        C7 = nx.cycle_graph(7)
        assert spanning_tree_count(C7)["count"] == 7
        # Úplný graf K_4 => 4^(4-2) = 16 koster
        K4 = nx.complete_graph(4)
        assert spanning_tree_count(K4)["count"] == 16

    def test_prim_matches_kruskal_and_steps(self):
        p = parse_tg(load_sample_tg("18"), directed=None)
        G = p["graph"]
        kr = minimum_spanning_tree(G)
        pr = prim_mst(G, start_node=0)
        assert kr["error"] is None
        assert pr["error"] is None
        assert kr["total_weight"] == pr["total_weight"]
        assert len(pr["tree_edges"]) == G.number_of_nodes() - 1

        st = prim_steps(G, start_node=0)
        assert st["error"] is None
        assert st["total_weight"] == pr["total_weight"]
        assert st["steps"][-1]["action"] == "done"

    def test_binary_tree_traversals(self):
        # Binární strom: 0 -> (1, 2), 1 -> (3, 4)
        T = nx.Graph()
        T.add_edges_from([(0, 1), (0, 2), (1, 3), (1, 4)])
        res = tree_traversals(T, root=0)
        assert res["is_native_tree"] is True
        assert res["level_order"] == ["A", "B", "C", "D", "E"]
        assert res["pre_order"] == ["A", "B", "D", "E", "C"]
        assert res["in_order"] == ["D", "B", "E", "A", "C"]
        assert res["post_order"] == ["D", "E", "B", "C", "A"]


class TestExercise4OptimalPathsAndCPM:
    """Cvičení 4: Moorův, Floyd–Warshall, nejdelší, nejširší, nejbezpečnější cesta a CPM."""

    def test_cpm_textbook_network(self):
        """Ručně ověřený projektový graf (DAG): kritická cesta A->B->D->E s délkou 12."""
        G = nx.DiGraph()
        G.add_weighted_edges_from([
            (0, 1, 3),  # A->B (3)
            (0, 2, 2),  # A->C (2)
            (1, 3, 5),  # B->D (5)
            (2, 3, 2),  # C->D (2)
            (3, 4, 4),  # D->E (4)
        ])
        res = cpm_analysis(G)
        assert res["error"] is None
        assert res["project_duration"] == 12
        assert res["critical_paths"] == [[0, 1, 3, 4]]
        # Uzel C (2): Tm = 2, Tp = 6, rezerva = 4
        node_c = next(r for r in res["node_table"] if r["node"] == 2)
        assert node_c["tm"] == 2
        assert node_c["tp"] == 6
        assert node_c["reserve"] == 4
        # Činnost C->D (trvání 2): Rc = Tp(D) - Tm(C) - 2 = 8 - 2 - 2 = 4, Rv = Tm(D) - Tm(C) - 2 = 4, Rn = max(0, 8 - 6 - 2) = 0
        act_cd = next(a for a in res["activity_table"] if a["source"] == 2 and a["target"] == 3)
        assert act_cd["rc"] == 4
        assert act_cd["rv"] == 4
        assert act_cd["rn"] == 0
        assert act_cd["is_critical"] is False

        # Krokování CPM
        st = cpm_steps(G)
        assert st["error"] is None
        assert st["steps"][-1]["action"] == "done"

    def test_moore_widest_safest_and_longest(self):
        G = nx.DiGraph()
        G.add_weighted_edges_from([
            (0, 1, 10),
            (1, 3, 10),
            (0, 2, 2),
            (2, 3, 2),
            (0, 3, 5),
        ])
        m = moore_shortest_path(G, 0, 3)
        assert m["distance"] == 1
        assert m["path"] == [0, 3]

        w = widest_path(G, 0, 3)
        assert w["bottleneck"] == 10
        assert w["path"] == [0, 1, 3]

        ws = widest_path_steps(G, 0, 3)
        assert ws["error"] is None
        assert ws["total_weight"] == 10

        lp = longest_path_dag(G, 0, 3)
        assert lp["length"] == 20
        assert lp["path"] == [0, 1, 3]

        # Nejbezpečnější cesta na pravděpodobnostním grafu
        P = nx.DiGraph()
        P.add_weighted_edges_from([(0, 1, 0.9), (1, 2, 0.9), (0, 2, 0.5)])
        sp = safest_path(P, 0, 2)
        assert sp["error"] is None
        assert sp["path"] == [0, 1, 2]
        assert abs(sp["reliability"] - 0.81) < 1e-6


class TestExercise5AndLectures6To9:
    """Cvičení 5 & TGR06–TGR09: Edmonds–Karp, Čínský pošťák, TSP, Párování/König, Hranové barvení."""

    def test_edmonds_karp_augmenting_paths_and_min_cut(self):
        p16 = parse_tg(load_sample_tg("16"), directed=None)
        G = p16["graph"]
        res = edmonds_karp_max_flow(G, 0, 7)
        assert res["error"] is None
        assert res["max_flow"] == res["min_cut_value"]
        assert sum(ap["bottleneck"] for ap in res["augmenting_paths"]) == res["max_flow"]
        assert len(res["augmenting_paths"]) >= 1

        st = edmonds_karp_steps(G, 0, 7)
        assert st["error"] is None
        assert st["total_weight"] == res["max_flow"]

    def test_chinese_postman_eulerian_and_non_eulerian(self):
        # Cyklus C_4 je již Eulerovský => extra_cost == 0
        C4 = nx.Graph()
        C4.add_weighted_edges_from([(0, 1, 2), (1, 2, 3), (2, 3, 4), (3, 0, 5)])
        cpp_e = chinese_postman(C4)
        assert cpp_e["error"] is None
        assert cpp_e["extra_cost"] == 0
        assert cpp_e["total_cost"] == 14

        # Cesta 0-1-2: liché uzly 0 a 2, nutno zdvojit celou cestu => 2 * (3 + 4) = 14
        P3 = nx.Graph()
        P3.add_weighted_edges_from([(0, 1, 3), (1, 2, 4)])
        cpp_p = chinese_postman(P3)
        assert cpp_p["error"] is None
        assert cpp_p["extra_cost"] == 7
        assert cpp_p["total_cost"] == 14

    def test_tsp_exact_and_heuristic(self):
        K4 = nx.Graph()
        K4.add_weighted_edges_from([
            (0, 1, 1), (1, 2, 1), (2, 3, 1), (3, 0, 1),
            (0, 2, 10), (1, 3, 10),
        ])
        res = tsp_solve(K4)
        assert res["error"] is None
        assert res["optimal_cost"] == 4
        assert res["heuristic_cost"] >= res["optimal_cost"]

    def test_matching_konig_and_assignment(self):
        # Kompletní bipartitní K_{2,2} s vahami: (0,2)=1, (1,3)=2 vs (0,3)=10, (1,2)=10
        B = nx.Graph()
        B.add_weighted_edges_from([(0, 2, 1), (1, 3, 2), (0, 3, 10), (1, 2, 10)])
        res = matching_and_covering(B)
        assert res["error"] is None
        assert res["is_bipartite"] is True
        assert res["max_matching_size"] == 2
        assert res["is_perfect_matching"] is True
        assert res["min_vertex_cover_size"] == 2  # Königova věta
        assert res["assignment_total"] == 3  # Maďarský / min weight full matching

    def test_edge_coloring_valid_and_vizing(self):
        K4 = nx.complete_graph(4)
        res = edge_coloring(K4)
        assert res["error"] is None
        assert res["max_degree_delta"] == 3
        assert res["chromatic_index"] >= 3


class TestNewEndpointsAndUI:
    """End-to-end testy pro knihovnu 20 grafů, nové scénáře a nové krokovací vizualizace."""

    def test_import_sample_endpoint_and_pages(self, client):
        r = client.get("/import-sample/01", follow_redirects=False)
        assert r.status_code == 303
        gid = r.headers["location"].split("/")[-1]

        res_page = client.get(f"/result/{gid}")
        assert res_page.status_code == 200
        assert "Charakteristiky uzlů" in res_page.text
        assert "Matice incidence" in res_page.text
        assert "Laplaceova matice" in res_page.text
        # Ověř zachování původních štítků hran h7 (C>F) a h8 (D>E) po uložení a načtení ze SQLite
        tg_res = client.get(f"/api/graph/{gid}/tg")
        assert tg_res.status_code == 200
        assert "h D > E 4 :h8;" in tg_res.text
        assert "h C > F 4 :h7;" in tg_res.text
        # Ověř, že Pyvis interaktivní HTML neobsahuje rozbitý lokální odkaz lib/bindings/utils.js (404)
        html_res = client.get(f"/static/graphs/{gid}.html")
        assert html_res.status_code == 200
        assert "lib/bindings/utils.js" not in html_res.text

        # Test přepočtu nejširší a Moorovy cesty přes API
        r_wide = client.get(f"/api/graph/{gid}/shortest_path?source=0&target=7&mode=widest")
        assert r_wide.status_code == 200
        assert r_wide.json().get("error") is None

        r_moore = client.get(f"/api/graph/{gid}/shortest_path?source=0&target=7&mode=moore")
        assert r_moore.status_code == 200
        assert r_moore.json().get("error") is None

    def test_new_teaching_presets_and_visualizers(self, client):
        for preset in ("cpm", "prim", "widest_path", "properties_and_matrices"):
            r = client.post(
                "/teaching/generate",
                data={"preset_type": preset, "tag": f"Test {preset}"},
                follow_redirects=False,
            )
            assert r.status_code == 303
            exam_url = r.headers["location"]
            gid = exam_url.split("/exam/")[1].split("?")[0]

            r_exam = client.get(exam_url)
            assert r_exam.status_code == 200
            assert "Autorské řešení" in r_exam.text

            # Ověření krokování pro odpovídající algoritmus
            if preset == "cpm":
                v = client.get(f"/api/visualize/{gid}/cpm")
                assert v.status_code == 200
                assert len(v.json()["steps"]) >= 3
            elif preset == "prim":
                v = client.get(f"/api/visualize/{gid}/prim?source=0")
                assert v.status_code == 200
                assert len(v.json()["steps"]) >= 3
            elif preset == "widest_path":
                v = client.get(f"/api/visualize/{gid}/widest_path?source=0&target=6")
                assert v.status_code == 200
                assert len(v.json()["steps"]) >= 3

        # Ověření krokování Edmonds–Karp na 16.tg
        r16 = client.get("/import-sample/16", follow_redirects=False)
        gid16 = r16.headers["location"].split("/")[-1]
        v_ek = client.get(f"/api/visualize/{gid16}/edmonds_karp?source=0&target=7")
        assert v_ek.status_code == 200
        assert len(v_ek.json()["steps"]) >= 3
