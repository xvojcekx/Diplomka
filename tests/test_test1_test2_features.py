"""Unit tests for MENDELU Test 1, Test 2, Matrices, Walks, Filter, and BST features."""
from __future__ import annotations

from pathlib import Path

import pytest

from backend.algorithms import (
    compute_matrix,
    compute_properties,
    filter_graph_elements,
    find_walks,
    perform_bst_operation,
    solve_algorithm,
)
from backend.models import EdgeModel, NodeModel
from backend.tg_codec import parse_tg

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"


def _nodes(*ids: str) -> list[NodeModel]:
    return [NodeModel(id=nid, label=nid) for nid in ids]


def _edges(specs: list[tuple[str, str, float | None, str]]) -> list[EdgeModel]:
    return [
        EdgeModel(id=eid, source=u, target=v, weight=w, label=eid)
        for u, v, w, eid in specs
    ]


def _load_sample(filename: str) -> dict:
    return parse_tg((SAMPLES_DIR / filename).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 1. MENDELU 10-point classification & connectivity & negative cycles
# ---------------------------------------------------------------------------

def test_mendelu_prosty_vs_jednoduchy_classification() -> None:
    """Verify MENDELU TGR distinction: prostý allows loops, jednoduchý forbids loops & multiedges."""
    nodes = _nodes("A", "B", "C")

    # Simple graph: no loops, no multiedges -> both prostý and jednoduchý
    simple_edges = _edges([("A", "B", 1.0, "h1"), ("B", "C", 2.0, "h2")])
    props_simple = compute_properties(nodes, simple_edges, directed=True, weighted=True)
    assert props_simple["is_prosty"] is True
    assert props_simple["is_jednoduchy"] is True
    assert props_simple["is_simple"] is True
    assert props_simple["has_loops"] is False
    assert props_simple["has_multiedges"] is False
    assert props_simple["is_finite"] is True

    # Loop only (no parallel edges) -> prostý = True, jednoduchý = False
    loop_edges = _edges([("A", "B", 1.0, "h1"), ("B", "C", 2.0, "h2"), ("A", "A", 3.0, "h3")])
    props_loop = compute_properties(nodes, loop_edges, directed=True, weighted=True)
    assert props_loop["has_loops"] is True
    assert props_loop["loop_count"] == 1
    assert props_loop["has_multiedges"] is False
    assert props_loop["is_prosty"] is True
    assert props_loop["is_jednoduchy"] is False
    assert props_loop["is_simple"] is False

    # Parallel edges (no loops) -> prostý = False, jednoduchý = False
    multi_edges = _edges(
        [("A", "B", 1.0, "h1"), ("A", "B", 4.0, "h2"), ("B", "C", 2.0, "h3")]
    )
    props_multi = compute_properties(nodes, multi_edges, directed=True, weighted=True)
    assert props_multi["has_loops"] is False
    assert props_multi["has_multiedges"] is True
    assert props_multi["multiedge_count"] == 1
    assert props_multi["is_prosty"] is False
    assert props_multi["is_jednoduchy"] is False
    assert props_multi["is_simple"] is False


def test_connectivity_labels_strong_weak_disconnected() -> None:
    """Directed graphs distinguish Silně souvislý, Slabě souvislý, and Nesouvislý."""
    nodes = _nodes("A", "B", "C")

    # Strongly connected cycle A -> B -> C -> A
    strong_edges = _edges(
        [("A", "B", 1.0, "h1"), ("B", "C", 1.0, "h2"), ("C", "A", 1.0, "h3")]
    )
    p_strong = compute_properties(nodes, strong_edges, directed=True, weighted=False)
    assert p_strong["is_connected"] is True
    assert p_strong["is_strongly_connected"] is True
    assert p_strong["connectivity_label"] == "Silně souvislý"

    # Weakly connected path A -> B -> C
    weak_edges = _edges([("A", "B", 1.0, "h1"), ("B", "C", 1.0, "h2")])
    p_weak = compute_properties(nodes, weak_edges, directed=True, weighted=False)
    assert p_weak["is_connected"] is True
    assert p_weak["is_strongly_connected"] is False
    assert p_weak["connectivity_label"] == "Slabě souvislý"

    # Disconnected directed graph (C isolated)
    disc_edges = _edges([("A", "B", 1.0, "h1")])
    p_disc = compute_properties(nodes, disc_edges, directed=True, weighted=False)
    assert p_disc["is_connected"] is False
    assert p_disc["is_strongly_connected"] is False
    assert p_disc["connectivity_label"] == "Nesouvislý"


def test_negative_cycle_detection_on_sample_10_and_synthetic() -> None:
    """Negative cycle is detected with witness cycle on 10.tg and on synthetic graph."""
    # Sample 10.tg has cycle B -> C (-1) -> D (1) -> B (-1), total weight = -1
    s10 = _load_sample("10.tg")
    props10 = compute_properties(s10["nodes"], s10["edges"], s10["directed"], s10["weighted"])
    assert props10["has_negative_cycle"] is True
    assert props10["negative_cycle"] is not None
    assert len(props10["negative_cycle"]) >= 4
    assert props10["negative_cycle"][0] == props10["negative_cycle"][-1]
    assert set(props10["negative_cycle"]).issubset({"B", "C", "D"})
    assert props10["distance_matrix"] is None

    # Synthetic negative cycle: X -> Y (2), Y -> Z (-5), Z -> X (1) => weight -2
    nodes = _nodes("W", "X", "Y", "Z")
    edges = _edges(
        [
            ("W", "X", 3.0, "h1"),
            ("X", "Y", 2.0, "h2"),
            ("Y", "Z", -5.0, "h3"),
            ("Z", "X", 1.0, "h4"),
        ]
    )
    props_syn = compute_properties(nodes, edges, directed=True, weighted=True)
    assert props_syn["has_negative_cycle"] is True
    assert props_syn["negative_cycle"] is not None
    assert props_syn["negative_cycle"][0] == props_syn["negative_cycle"][-1]
    assert set(props_syn["negative_cycle"]) == {"X", "Y", "Z"}


# ---------------------------------------------------------------------------
# 2. node_details & extremes on 01.tg
# ---------------------------------------------------------------------------

def test_node_details_and_extremes_on_sample_01() -> None:
    """Verify node_details (U-, U+, H-, H+, min/max incident, reachable) and extremes on 01.tg."""
    s01 = _load_sample("01.tg")
    props = compute_properties(s01["nodes"], s01["edges"], s01["directed"], s01["weighted"])

    assert props["node_count"] == 8
    assert props["edge_count"] == 14
    assert props["connectivity_label"] == "Silně souvislý"

    nd_e = props["node_details"]["E"]
    assert nd_e["predecessors"] == ["C", "D", "H"]
    assert nd_e["successors"] == ["A", "B", "F", "G"]
    assert {e["id"] for e in nd_e["in_edges"]} == {"h6", "h8", "h12"}
    assert {e["id"] for e in nd_e["out_edges"]} == {"h4", "h5", "h9", "h11"}
    assert nd_e["in_degree"] == 3
    assert nd_e["out_degree"] == 4
    assert nd_e["degree"] == 7
    assert nd_e["min_incident_edge"]["id"] == "h4"
    assert nd_e["min_incident_edge"]["weight"] == 2
    assert nd_e["max_incident_edge"]["weight"] == 6
    assert nd_e["max_incident_edge"]["id"] in {"h11", "h12"}
    assert nd_e["reachable"] == ["A", "B", "C", "D", "E", "F", "G", "H"]

    extremes = props["extremes"]
    assert extremes["max_degree"] == {"value": 7, "nodes": ["E"]}
    assert extremes["max_successors"] == {"value": 4, "nodes": ["E"]}
    assert extremes["max_predecessors"] == {"value": 3, "nodes": ["E"]}
    assert extremes["max_weight_edges"]["value"] == 7
    assert {e["id"] for e in extremes["max_weight_edges"]["edges"]} == {"h13", "h14"}
    assert extremes["min_weight_edges"]["value"] == 1
    assert {e["id"] for e in extremes["min_weight_edges"]["edges"]} == {"h1", "h2"}
    assert extremes["global_shortest_paths"]["distance"] == 1
    assert len(extremes["global_shortest_paths"]["paths"]) >= 2


# ---------------------------------------------------------------------------
# 3. Matrix engine: all 10 matrix types + cell_lookup + search_matches + min_walks + stats
# ---------------------------------------------------------------------------

ALL_MATRIX_TYPES = [
    "adjacency_binary",
    "adjacency_weighted",
    "adjacency_power",
    "sign",
    "incidence",
    "direct_distance",
    "direct_predecessor",
    "distance",
    "predecessor",
    "laplacian",
]


@pytest.mark.parametrize("matrix_type", ALL_MATRIX_TYPES)
def test_compute_matrix_all_10_types_on_sample_01(matrix_type: str) -> None:
    """All 10 MENDELU matrix types compute cleanly with expected dimensions and stats."""
    s01 = _load_sample("01.tg")
    res = compute_matrix(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        matrix_type=matrix_type,
        power=3,
    )
    assert res["matrix_type"] == matrix_type
    assert res["has_negative_cycle"] is False
    assert len(res["row_labels"]) == 8
    assert len(res["matrix"]) == 8

    expected_cols = 14 if matrix_type == "incidence" else 8
    assert len(res["col_labels"]) == expected_cols
    assert all(len(row) == expected_cols for row in res["matrix"])

    stats = res["stats"]
    assert stats["rows"] == 8
    assert stats["cols"] == expected_cols
    for key in (
        "zeros",
        "ones",
        "nonzero",
        "positive",
        "negative",
        "diag_zeros",
        "diag_ones",
        "zero_rows",
        "zero_cols",
    ):
        assert key in stats


def test_compute_matrix_values_queries_and_stats() -> None:
    """Verify exact matrix entries, cell_lookup, search_matches, min_walks, and stats."""
    s01 = _load_sample("01.tg")

    # A^3 cell lookup (A, F) == 2 walks, search_matches for "2", min_walks threshold
    pow3 = compute_matrix(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        matrix_type="adjacency_power",
        power=3,
        row="A",
        col="F",
        search_value="2",
        min_walks=5,
    )
    assert pow3["power"] == 3
    assert pow3["cell_lookup"] == {"row": "A", "col": "F", "value": 2, "found": True}
    assert pow3["search_matches"]["value"] == "2"
    assert pow3["search_matches"]["count"] >= 1
    assert any(m["row"] == "A" and m["col"] == "F" for m in pow3["search_matches"]["matches"])
    assert pow3["min_walks_nodes"] is not None
    assert len(pow3["min_walks_nodes"]) >= 1
    assert all(
        item["in_walks"] >= 5 or item["out_walks"] >= 5
        for item in pow3["min_walks_nodes"]
    )

    # Cell lookup for missing label returns found=False
    missing_lookup = compute_matrix(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        matrix_type="adjacency_binary",
        row="A",
        col="NO_SUCH_NODE",
    )
    assert missing_lookup["cell_lookup"]["found"] is False
    assert missing_lookup["cell_lookup"]["value"] is None

    # Sign matrix contains only "+" and "-"
    sign_res = compute_matrix(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        matrix_type="sign",
        row="A",
        col="B",
        search_value="+",
    )
    assert sign_res["cell_lookup"]["value"] == "+"
    assert sign_res["search_matches"]["count"] == 14
    assert sign_res["stats"]["positive"] == 14
    assert sign_res["stats"]["negative"] == 64 - 14

    # Directed incidence matrix: h1 is A -> B, so A has -1 and B has +1
    inc_res = compute_matrix(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        matrix_type="incidence",
        row="A",
        col="h1",
    )
    assert inc_res["cell_lookup"]["value"] == -1
    inc_b = compute_matrix(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        matrix_type="incidence",
        row="B",
        col="h1",
    )
    assert inc_b["cell_lookup"]["value"] == 1

    # Laplacian row sums equal 0
    lap_res = compute_matrix(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        matrix_type="laplacian",
    )
    assert all(sum(r) == 0 for r in lap_res["matrix"])

    # Direct distance & Floyd-Warshall distance/predecessor on A -> F
    # In 01.tg: A -> B (1) -> C (1) -> F (4) has length 6
    dd_res = compute_matrix(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        matrix_type="direct_distance",
        row="A",
        col="F",
    )
    assert dd_res["cell_lookup"]["value"] is None

    fw_dist = compute_matrix(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        matrix_type="distance",
        row="A",
        col="F",
    )
    assert fw_dist["cell_lookup"]["value"] == 6

    fw_pred = compute_matrix(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        matrix_type="predecessor",
        row="A",
        col="F",
    )
    assert fw_pred["cell_lookup"]["value"] == "C"


# ---------------------------------------------------------------------------
# 4. Walks enumeration & element filter queries
# ---------------------------------------------------------------------------

def test_find_walks_on_sample_01() -> None:
    """In 01.tg there are exactly 2 walks of length 3 from A to F."""
    s01 = _load_sample("01.tg")
    res = find_walks(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        source="A",
        target="F",
        length=3,
        max_output=20,
    )
    assert res["valid"] is True
    assert res["total_count"] == 2
    assert res["truncated"] is False
    assert res["walks"] == [
        ["A", "B", "C", "F"],
        ["A", "D", "E", "F"],
    ]
    assert len(res["walk_details"]) == 2
    assert res["walk_details"][0]["edges"] == ["h1", "h2", "h7"]
    assert res["walk_details"][1]["edges"] == ["h3", "h8", "h9"]


def test_filter_graph_elements_exact_degree_and_weight() -> None:
    """Filter nodes by exact in/out/total degree and edges by exact weight on 01.tg."""
    s01 = _load_sample("01.tg")

    # Total degree == 7 -> only E; exact_weight == 7 -> h13 and h14
    res = filter_graph_elements(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        degree_type="total",
        exact_degree=7,
        exact_weight=7.0,
    )
    assert res["degree_match_count"] == 1
    assert [m["id"] for m in res["degree_matches"]] == ["E"]
    assert res["weight_match_count"] == 2
    assert {e["id"] for e in res["weight_matches"]} == {"h13", "h14"}

    # Out-degree == 4 -> only E
    res_out = filter_graph_elements(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        degree_type="out",
        exact_degree=4,
    )
    assert [m["id"] for m in res_out["degree_matches"]] == ["E"]

    # In-degree == 3 -> only E
    res_in = filter_graph_elements(
        s01["nodes"],
        s01["edges"],
        s01["directed"],
        s01["weighted"],
        degree_type="in",
        exact_degree=3,
    )
    assert [m["id"] for m in res_in["degree_matches"]] == ["E"]


# ---------------------------------------------------------------------------
# 5. All 6 new Test 2 algorithms (steps & table non-empty + exact results)
# ---------------------------------------------------------------------------

def test_bfs_and_dfs_algorithms() -> None:
    """BFS and DFS return exact traversal orders, levels/times, steps, and table."""
    nodes = _nodes("A", "B", "C", "D", "E")
    edges = _edges(
        [
            ("A", "B", None, "h1"),
            ("A", "C", None, "h2"),
            ("B", "D", None, "h3"),
            ("C", "E", None, "h4"),
        ]
    )

    bfs = solve_algorithm(nodes, edges, True, False, "bfs", source="A")
    assert bfs["valid"] is True
    assert bfs["result"]["order"] == ["A", "B", "C", "D", "E"]
    assert bfs["result"]["levels"] == {"A": 0, "B": 1, "C": 1, "D": 2, "E": 2}
    assert len(bfs["steps"]) > 0
    assert len(bfs["table"]["headers"]) > 0
    assert len(bfs["table"]["rows"]) == 5

    dfs = solve_algorithm(nodes, edges, True, False, "dfs", source="A")
    assert dfs["valid"] is True
    assert dfs["result"]["order"] == ["A", "B", "D", "C", "E"]
    assert dfs["result"]["discovery_time"]["A"] == 1
    assert dfs["result"]["finish_time"]["A"] == 10
    assert len(dfs["steps"]) > 0
    assert len(dfs["table"]["headers"]) > 0
    assert len(dfs["table"]["rows"]) == 5


def test_max_spanning_tree_algorithm() -> None:
    """Maximum spanning tree picks highest-weight acyclic edges with steps and table."""
    nodes = _nodes("A", "B", "C", "D")
    edges = _edges(
        [
            ("A", "B", 1.0, "h1"),
            ("B", "C", 2.0, "h2"),
            ("C", "D", 3.0, "h3"),
            ("A", "D", 10.0, "h4"),
            ("A", "C", 8.0, "h5"),
        ]
    )
    res = solve_algorithm(nodes, edges, False, True, "max_spanning_tree")
    assert res["valid"] is True
    # Max ST uses A-D (10), A-C (8), C-D would cycle? Wait: A-D(10), A-C(8), B-C(2) => 20
    # Wait: edges are A-D(10), A-C(8), C-D(3 -> cycle A-C-D), B-C(2 -> connects B), total = 20
    assert res["result"]["total_weight"] == 20
    assert res["result"]["is_spanning_tree"] is True
    assert set(res["result"]["mst_edges"]) == {"h4", "h5", "h2"}
    assert len(res["steps"]) > 0
    assert len(res["table"]["headers"]) > 0
    assert len(res["table"]["rows"]) > 0


def test_floyd_warshall_algorithm() -> None:
    """Floyd-Warshall computes all-pairs distances/paths and detects negative cycles."""
    nodes = _nodes("A", "B", "C", "D")
    edges = _edges(
        [
            ("A", "B", 4.0, "h1"),
            ("A", "C", 5.0, "h2"),
            ("C", "B", -3.0, "h3"),
            ("B", "D", 2.0, "h4"),
        ]
    )
    fw = solve_algorithm(nodes, edges, True, True, "floyd_warshall", source="A", target="D")
    assert fw["valid"] is True
    assert fw["result"]["distance"] == 4
    assert fw["result"]["path"] == ["A", "C", "B", "D"]
    assert fw["result"]["negative_cycle"] is False
    assert len(fw["steps"]) > 0
    assert len(fw["table"]["headers"]) == 5
    assert len(fw["table"]["rows"]) == 4

    # Negative cycle graph (10.tg) returns valid=False with negative_cycle=True
    s10 = _load_sample("10.tg")
    fw_neg = solve_algorithm(
        s10["nodes"], s10["edges"], s10["directed"], s10["weighted"], "floyd_warshall", source="A", target="D"
    )
    assert fw_neg["valid"] is False
    assert fw_neg["result"]["negative_cycle"] is True
    assert len(fw_neg["steps"]) > 0


def test_longest_path_dag_algorithm() -> None:
    """Longest path in DAG computes critical path via topological DP with steps and table."""
    nodes = _nodes("A", "B", "C", "D")
    edges = _edges(
        [
            ("A", "B", 3.0, "h1"),
            ("A", "C", 2.0, "h2"),
            ("B", "D", 4.0, "h3"),
            ("C", "B", 5.0, "h4"),
            ("C", "D", 1.0, "h5"),
        ]
    )
    # Longest path A -> C (2) -> B (5) -> D (4) = 11
    res = solve_algorithm(nodes, edges, True, True, "longest_path_dag", source="A", target="D")
    assert res["valid"] is True
    assert res["result"]["distance"] == 11
    assert res["result"]["path"] == ["A", "C", "B", "D"]
    assert len(res["steps"]) > 0
    assert len(res["table"]["headers"]) > 0
    assert len(res["table"]["rows"]) == 4


def test_widest_path_algorithm() -> None:
    """Widest path maximizes bottleneck capacity along a path with steps and table."""
    nodes = _nodes("A", "B", "C", "D")
    edges = _edges(
        [
            ("A", "B", 4.0, "h1"),
            ("B", "D", 10.0, "h2"),
            ("A", "C", 8.0, "h3"),
            ("C", "D", 7.0, "h4"),
            ("A", "D", 5.0, "h5"),
        ]
    )
    # Paths A->D: direct cap 5, A->B->D cap min(4,10)=4, A->C->D cap min(8,7)=7 (optimal!)
    res = solve_algorithm(nodes, edges, False, True, "widest_path", source="A", target="D")
    assert res["valid"] is True
    assert res["result"]["bottleneck_capacity"] == 7
    assert res["result"]["path"] == ["A", "C", "D"]
    assert res["result"]["bottleneck_edges"] == ["h4"]
    assert len(res["steps"]) > 0
    assert len(res["table"]["headers"]) > 0
    assert len(res["table"]["rows"]) == 4


# ---------------------------------------------------------------------------
# 6. BST operations: check, insert, delete (leaf, 1-child, 2-child successor)
# ---------------------------------------------------------------------------

def test_perform_bst_operations_check_insert_delete_all_cases() -> None:
    """Test BST check, insert, and delete for leaf, 1-child, and 2-child inorder successor."""
    # Start with a valid BST:
    #         50
    #       /    \
    #     30      70
    #    /  \    /  \
    #  20   40  60   80
    nodes = _nodes("50", "30", "70", "20", "40", "60", "80")
    edges = _edges(
        [
            ("50", "30", None, "h1"),
            ("50", "70", None, "h2"),
            ("30", "20", None, "h3"),
            ("30", "40", None, "h4"),
            ("70", "60", None, "h5"),
            ("70", "80", None, "h6"),
        ]
    )

    # 1) Check valid BST
    chk = perform_bst_operation(nodes, edges, directed=True, operation="check")
    assert chk["is_bst"] is True
    assert chk["root"] == "50"

    # Check invalid BST (directed=False fails BST check)
    chk_bad = perform_bst_operation(nodes, edges, directed=False, operation="check")
    assert chk_bad["is_bst"] is False

    # 2) Insert 65 (becomes right child of 60)
    ins = perform_bst_operation(nodes, edges, directed=True, operation="insert", value="65")
    assert ins["is_bst"] is True
    assert ins["root"] == "50"
    assert len(ins["nodes"]) == 8
    assert ("60", "65") in {(e.source, e.target) for e in ins["edges"]}
    assert compute_properties(ins["nodes"], ins["edges"], True, False)["is_bst"] is True

    # 3) Delete leaf (20)
    del_leaf = perform_bst_operation(
        ins["nodes"], ins["edges"], directed=True, operation="delete", value="20"
    )
    assert del_leaf["is_bst"] is True
    assert "20" not in {n.id for n in del_leaf["nodes"]}
    assert len(del_leaf["nodes"]) == 7
    assert compute_properties(del_leaf["nodes"], del_leaf["edges"], True, False)["is_bst"] is True

    # 4) Delete 1-child node (30 now has only right child 40)
    del_one = perform_bst_operation(
        del_leaf["nodes"], del_leaf["edges"], directed=True, operation="delete", value="30"
    )
    assert del_one["is_bst"] is True
    assert "30" not in {n.id for n in del_one["nodes"]}
    assert ("50", "40") in {(e.source, e.target) for e in del_one["edges"]}
    assert compute_properties(del_one["nodes"], del_one["edges"], True, False)["is_bst"] is True

    # 5) Delete 2-child root (50 has left child 40 and right subtree rooted at 70 with min=60, 60->65)
    # Inorder successor of 50 is 60; 60 replaces 50 as new root, and 65 moves under 70 as left child!
    del_two = perform_bst_operation(
        del_one["nodes"], del_one["edges"], directed=True, operation="delete", value="50"
    )
    assert del_two["is_bst"] is True
    assert del_two["root"] == "60"
    assert "50" not in {n.id for n in del_two["nodes"]}
    edge_pairs = {(e.source, e.target) for e in del_two["edges"]}
    assert ("60", "40") in edge_pairs
    assert ("60", "70") in edge_pairs
    assert ("70", "65") in edge_pairs
    assert ("70", "80") in edge_pairs
    assert compute_properties(del_two["nodes"], del_two["edges"], True, False)["is_bst"] is True


def test_grader_mst_rejects_disconnected_graph() -> None:
    """Grader v2 must reject a partial forest on a disconnected graph for MST."""
    from backend.grader import grade_submission

    nodes = [NodeModel(id="A", label="A"), NodeModel(id="B", label="B"), NodeModel(id="C", label="C")]
    edges = [EdgeModel(id="h1", source="A", target="B", weight=2.0, label="h1")]
    res = grade_submission(nodes, edges, directed=False, weighted=True, task_type="mst", answer="h1")
    assert res.correct is False
    assert res.score == 0.0
    assert "souvislý" in res.feedback.lower()


def test_bst_single_node_zero_edges_check_insert_and_delete() -> None:
    """A 1-node 0-edge graph is a valid BST even with directed=False, and can be deleted down to 0 nodes."""
    single = [NodeModel(id="93", label="93")]
    chk = perform_bst_operation(single, [], directed=False, operation="check")
    assert chk["is_bst"] is True
    assert chk["root"] == "93"

    ins = perform_bst_operation(single, [], directed=False, operation="insert", value="50")
    assert ins["is_bst"] is True
    assert ins["directed"] is True
    assert len(ins["nodes"]) == 2 and len(ins["edges"]) == 1

    dele = perform_bst_operation(single, [], directed=False, operation="delete", value="93")
    assert len(dele["nodes"]) == 0
    assert len(dele["edges"]) == 0
    assert dele["root"] is None


def test_matrix_stats_symbolic_rectangular_and_notes() -> None:
    """Verify symbolic matrix stats, rectangular incidence diagonal, and directed Laplacian / negative-cycle notes."""
    s10 = _load_sample("10.tg")
    sign_res = compute_matrix(s10["nodes"], s10["edges"], s10["directed"], s10["weighted"], matrix_type="sign")
    assert sign_res["stats"]["is_symbolic"] is True
    assert sign_res["stats"]["zeros"] == 0
    assert sign_res["stats"]["plus_count"] > 0
    assert sign_res["stats"]["minus_count"] > 0

    inc_res = compute_matrix(s10["nodes"], s10["edges"], s10["directed"], s10["weighted"], matrix_type="incidence")
    assert inc_res["stats"]["is_square"] is False
    assert inc_res["stats"]["diag_ones"] is None
    assert inc_res["stats"]["diag_zeros"] is None

    dist_res = compute_matrix(s10["nodes"], s10["edges"], s10["directed"], s10["weighted"], matrix_type="distance")
    assert dist_res["note"] is not None
    assert "záporný cyklus" in dist_res["note"].lower()
    assert dist_res["stats"]["zero_rows"] == []

    lap_res = compute_matrix(s10["nodes"], s10["edges"], s10["directed"], s10["weighted"], matrix_type="laplacian")
    assert lap_res["note"] is not None
    assert "neorientovan" in lap_res["note"].lower()
