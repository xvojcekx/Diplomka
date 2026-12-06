"""Unit tests for graph properties, all 8 algorithms, and Grader v2."""
from __future__ import annotations

from backend.algorithms import compute_properties, solve_algorithm
from backend.grader import grade_submission
from backend.models import EdgeModel, NodeModel


def _nodes(*ids: str) -> list[NodeModel]:
    return [NodeModel(id=nid, label=nid) for nid in ids]


def _edges(specs: list[tuple[str, str, float | None, str]]) -> list[EdgeModel]:
    return [
        EdgeModel(id=eid, source=u, target=v, weight=w, label=eid)
        for u, v, w, eid in specs
    ]


# ---------------------------------------------------------------------------
# Properties & Kirchhoff spanning tree count
# ---------------------------------------------------------------------------

def test_kirchhoff_spanning_tree_count_k4() -> None:
    """Complete graph K4 has exactly 4^(4-2) = 16 spanning trees."""
    nodes = _nodes("A", "B", "C", "D")
    edges = _edges(
        [
            ("A", "B", 1.0, "h1"),
            ("A", "C", 1.0, "h2"),
            ("A", "D", 1.0, "h3"),
            ("B", "C", 1.0, "h4"),
            ("B", "D", 1.0, "h5"),
            ("C", "D", 1.0, "h6"),
        ]
    )
    props = compute_properties(nodes, edges, directed=False, weighted=False)
    assert props["is_complete"] is True
    assert props["is_connected"] is True
    assert props["spanning_tree_count"] == 16


# ---------------------------------------------------------------------------
# All 8 algorithms + non-empty steps
# ---------------------------------------------------------------------------

def test_dijkstra_and_bellman_ford() -> None:
    """Dijkstra and Bellman-Ford compute exact shortest paths and non-empty steps."""
    nodes = _nodes("A", "B", "C", "D")
    edges = _edges(
        [
            ("A", "B", 2.0, "h1"),
            ("B", "D", 5.0, "h2"),
            ("A", "C", 1.0, "h3"),
            ("C", "D", 3.0, "h4"),
        ]
    )
    dijk = solve_algorithm(nodes, edges, False, True, "dijkstra", source="A", target="D")
    assert dijk["valid"] is True
    assert dijk["result"]["distance"] == 4
    assert dijk["result"]["path"] == ["A", "C", "D"]
    assert len(dijk["steps"]) > 0

    # Directed graph with a negative edge (no negative cycle)
    neg_edges = _edges(
        [
            ("A", "B", 4.0, "h1"),
            ("A", "C", 5.0, "h2"),
            ("C", "B", -3.0, "h3"),
            ("B", "D", 2.0, "h4"),
        ]
    )
    dijk_neg = solve_algorithm(nodes, neg_edges, True, True, "dijkstra", source="A", target="D")
    assert dijk_neg["valid"] is False

    bf = solve_algorithm(nodes, neg_edges, True, True, "bellman_ford", source="A", target="D")
    assert bf["valid"] is True
    assert bf["result"]["distance"] == 4
    assert bf["result"]["path"] == ["A", "C", "B", "D"]
    assert bf["result"]["negative_cycle"] is False
    assert len(bf["steps"]) > 0


def test_kruskal_and_prim() -> None:
    """Kruskal and Prim produce identical optimal MST weight with non-empty steps."""
    nodes = _nodes("A", "B", "C", "D")
    edges = _edges(
        [
            ("A", "B", 1.0, "h1"),
            ("B", "C", 2.0, "h2"),
            ("C", "D", 3.0, "h3"),
            ("A", "D", 10.0, "h4"),
            ("A", "C", 5.0, "h5"),
        ]
    )
    kr = solve_algorithm(nodes, edges, False, True, "kruskal")
    pr = solve_algorithm(nodes, edges, False, True, "prim", source="A")

    assert kr["valid"] is True
    assert pr["valid"] is True
    assert kr["result"]["total_weight"] == 6
    assert pr["result"]["total_weight"] == 6
    assert kr["result"]["is_spanning_tree"] is True
    assert pr["result"]["is_spanning_tree"] is True
    assert len(kr["steps"]) > 0
    assert len(pr["steps"]) > 0


def test_topological_sort() -> None:
    """Topological sort orders DAG nodes validly and emits non-empty steps."""
    nodes = _nodes("A", "B", "C", "D")
    edges = _edges(
        [
            ("A", "B", None, "h1"),
            ("A", "C", None, "h2"),
            ("B", "D", None, "h3"),
            ("C", "D", None, "h4"),
        ]
    )
    res = solve_algorithm(nodes, edges, True, False, "topological_sort")
    assert res["valid"] is True
    order = res["result"]["order"]
    assert set(order) == {"A", "B", "C", "D"}
    assert order.index("A") < order.index("B") < order.index("D")
    assert order.index("A") < order.index("C") < order.index("D")
    assert len(res["steps"]) > 0


def test_max_flow() -> None:
    """Edmonds-Karp computes exact max flow, min cut, and non-empty steps."""
    nodes = _nodes("S", "A", "B", "T")
    edges = _edges(
        [
            ("S", "A", 10.0, "h1"),
            ("S", "B", 5.0, "h2"),
            ("A", "B", 15.0, "h3"),
            ("A", "T", 5.0, "h4"),
            ("B", "T", 10.0, "h5"),
        ]
    )
    res = solve_algorithm(nodes, edges, True, True, "max_flow", source="S", target="T")
    assert res["valid"] is True
    assert res["result"]["max_flow"] == 15
    assert res["result"]["min_cut"]["cut_capacity"] == 15
    assert len(res["steps"]) > 0


def test_bridges_articulations_and_bipartite() -> None:
    """Tarjan finds exact bridges/articulations and BFS checks bipartiteness."""
    # Two triangles (A-B-C) and (D-E-F) connected by bridge C-D
    nodes = _nodes("A", "B", "C", "D", "E", "F")
    edges = _edges(
        [
            ("A", "B", None, "h1"),
            ("B", "C", None, "h2"),
            ("C", "A", None, "h3"),
            ("C", "D", None, "h4"),
            ("D", "E", None, "h5"),
            ("E", "F", None, "h6"),
            ("F", "D", None, "h7"),
        ]
    )
    ba = solve_algorithm(nodes, edges, False, False, "bridges_articulations")
    assert ba["valid"] is True
    assert ba["result"]["bridge_edge_ids"] == ["h4"]
    assert set(ba["result"]["articulations"]) == {"C", "D"}
    assert len(ba["steps"]) > 0

    # Triangles are not bipartite
    bip_false = solve_algorithm(nodes, edges, False, False, "bipartite")
    assert bip_false["valid"] is True
    assert bip_false["result"]["is_bipartite"] is False
    assert len(bip_false["steps"]) > 0

    # 4-cycle A-B-C-D-A is bipartite
    c4_nodes = _nodes("A", "B", "C", "D")
    c4_edges = _edges(
        [
            ("A", "B", None, "h1"),
            ("B", "C", None, "h2"),
            ("C", "D", None, "h3"),
            ("D", "A", None, "h4"),
        ]
    )
    bip_true = solve_algorithm(c4_nodes, c4_edges, False, False, "bipartite")
    assert bip_true["valid"] is True
    assert bip_true["result"]["is_bipartite"] is True
    assert set(bip_true["result"]["set_A"]) | set(bip_true["result"]["set_B"]) == {"A", "B", "C", "D"}
    assert len(bip_true["steps"]) > 0


# ---------------------------------------------------------------------------
# Grader v2 (property-based grading & manual_review fallback)
# ---------------------------------------------------------------------------

def test_grader_non_unique_mst() -> None:
    """Grader v2 accepts ANY valid minimum spanning tree on a graph with tied weights."""
    # Square A-B-C-D with all edges weight 2 -> 4 distinct MSTs of total weight 6
    nodes = _nodes("A", "B", "C", "D")
    edges = _edges(
        [
            ("A", "B", 2.0, "h1"),
            ("B", "C", 2.0, "h2"),
            ("C", "D", 2.0, "h3"),
            ("D", "A", 2.0, "h4"),
            ("A", "C", 5.0, "h5"),
        ]
    )
    g1 = grade_submission(nodes, edges, False, True, "mst", "h1, h2, h3")
    g2 = grade_submission(nodes, edges, False, True, "mst", "A-B, C-D, D-A")
    assert g1.correct is True and g1.score == 1.0 and g1.manual_review is False
    assert g2.correct is True and g2.score == 1.0 and g2.manual_review is False

    # Suboptimal spanning tree (uses diagonal weight 5 -> total 9) gets partial score 0.5
    subopt = grade_submission(nodes, edges, False, True, "mst", "h1, h3, h5")
    assert subopt.correct is False and subopt.score == 0.5 and subopt.manual_review is False

    # Invalid MST (contains cycle) gets 0.0
    cycle = grade_submission(nodes, edges, False, True, "mst", "h1, h2, h5")
    assert cycle.correct is False and cycle.score == 0.0 and cycle.manual_review is False


def test_grader_non_unique_shortest_path() -> None:
    """Grader v2 accepts ANY optimal shortest path between source and target."""
    nodes = _nodes("A", "B", "C", "D")
    edges = _edges(
        [
            ("A", "B", 3.0, "h1"),
            ("B", "D", 4.0, "h2"),
            ("A", "C", 2.0, "h3"),
            ("C", "D", 5.0, "h4"),
            ("A", "D", 10.0, "h5"),
        ]
    )
    p1 = grade_submission(nodes, edges, False, True, "shortest_path", "A -> B -> D", "A", "D")
    p2 = grade_submission(nodes, edges, False, True, "shortest_path", "A, C, D", "A", "D")
    assert p1.correct is True and p1.score == 1.0
    assert p2.correct is True and p2.score == 1.0

    # Valid but suboptimal path
    subopt = grade_submission(nodes, edges, False, True, "shortest_path", "A -> D", "A", "D")
    assert subopt.correct is False and subopt.score == 0.5

    # Invalid edge in path
    bad = grade_submission(nodes, edges, False, True, "shortest_path", "A -> B -> C -> D", "A", "D")
    assert bad.correct is False and bad.score == 0.0 and bad.manual_review is False


def test_grader_topological_sort_and_invalid_answers() -> None:
    """Grader v2 accepts any valid topological order and rejects violated edge orders."""
    nodes = _nodes("A", "B", "C", "D")
    edges = _edges(
        [
            ("A", "B", None, "h1"),
            ("A", "C", None, "h2"),
            ("B", "D", None, "h3"),
            ("C", "D", None, "h4"),
        ]
    )
    ok1 = grade_submission(nodes, edges, True, False, "topological_sort", "A, B, C, D")
    ok2 = grade_submission(nodes, edges, True, False, "topological_sort", "A -> C -> B -> D")
    assert ok1.correct is True and ok1.score == 1.0
    assert ok2.correct is True and ok2.score == 1.0

    # Reversed order violates edges
    bad = grade_submission(nodes, edges, True, False, "topological_sort", "D, C, B, A")
    assert bad.correct is False and bad.score == 0.0 and bad.manual_review is False


def test_grader_malformed_input_flags_manual_review() -> None:
    """Unparseable / unknown tokens in student answers trigger manual_review=True."""
    nodes = _nodes("A", "B", "C")
    edges = _edges([("A", "B", 1.0, "h1"), ("B", "C", 2.0, "h2")])

    mst_bad = grade_submission(nodes, edges, False, True, "mst", "??? nesmysl xyz")
    assert mst_bad.correct is False
    assert mst_bad.manual_review is True

    sp_bad = grade_submission(nodes, edges, False, True, "shortest_path", "A -> UNKNOWN -> C", "A", "C")
    assert sp_bad.correct is False
    assert sp_bad.manual_review is True

    topo_bad = grade_submission(nodes, edges, True, False, "topological_sort", "A, BOGUS, C")
    assert topo_bad.correct is False
    assert topo_bad.manual_review is True
