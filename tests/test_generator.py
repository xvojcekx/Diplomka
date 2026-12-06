"""Unit tests for deterministic graph generator and didactic presets."""
from __future__ import annotations

import networkx as nx
import pytest
from pydantic import ValidationError

from backend.algorithms import build_nx_graph, compute_properties
from backend.generator import PRESETS, create_empty_graph, generate_batch, generate_graph
from backend.models import GraphConfig


def test_all_seven_presets_generate_valid_graphs() -> None:
    """All 7 MENDELU didactic presets (including bst_tree) generate valid graphs."""
    assert len(PRESETS) == 7
    expected_ids = {
        "dijkstra",
        "mst",
        "bellman_ford",
        "dag",
        "max_flow",
        "bridges_bipartite",
        "bst_tree",
    }
    assert {p["id"] for p in PRESETS} == expected_ids

    for preset in PRESETS:
        cfg_data = dict(preset["config"])
        cfg_data["seed"] = 12345
        cfg = GraphConfig(**cfg_data)
        res = generate_graph(cfg)

        assert len(res["nodes"]) == cfg.node_count_min
        assert len(res["edges"]) == cfg.edge_count_min
        assert res["directed"] == cfg.directed
        assert res["weighted"] == cfg.weighted
        assert res["seed"] == 12345
        assert res["tg_source"].strip() != ""


def test_deterministic_seed_reproducibility() -> None:
    """Same GraphConfig + seed produces identical nodes, edges, weights, coords, and .tg."""
    cfg = GraphConfig(
        node_count_min=6,
        node_count_max=9,
        edge_count_min=9,
        edge_count_max=14,
        directed=False,
        weighted=True,
        weight_min=1,
        weight_max=25,
        connected=True,
        seed=424242,
    )
    g1 = generate_graph(cfg)
    g2 = generate_graph(cfg)

    assert g1["seed"] == g2["seed"] == 424242
    assert g1["tg_source"] == g2["tg_source"]
    assert [(n.id, n.x, n.y) for n in g1["nodes"]] == [(n.id, n.x, n.y) for n in g2["nodes"]]
    assert [(e.id, e.source, e.target, e.weight) for e in g1["edges"]] == [
        (e.id, e.source, e.target, e.weight) for e in g2["edges"]
    ]


def test_batch_generation_increments_seed() -> None:
    """Batch generation creates `count` graphs with sequential seeds."""
    cfg = GraphConfig(
        count=4,
        node_count_min=5,
        node_count_max=5,
        edge_count_min=6,
        edge_count_max=6,
        seed=100,
    )
    batch = generate_batch(cfg)
    assert len(batch) == 4
    assert [g["seed"] for g in batch] == [100, 101, 102, 103]


def test_connected_undirected_graph() -> None:
    """Generated connected undirected graph is indeed connected."""
    cfg = GraphConfig(
        node_count_min=8,
        node_count_max=8,
        edge_count_min=9,
        edge_count_max=12,
        directed=False,
        connected=True,
        seed=7,
    )
    res = generate_graph(cfg)
    G = build_nx_graph(res["nodes"], res["edges"], directed=False, weighted=True)
    assert nx.is_connected(G)


def test_acyclic_dag_and_tree() -> None:
    """Acyclic flag produces a valid DAG when directed and a tree when undirected+connected."""
    dag_cfg = GraphConfig(
        node_count_min=7,
        node_count_max=7,
        edge_count_min=10,
        edge_count_max=10,
        directed=True,
        weighted=False,
        connected=True,
        acyclic=True,
        seed=11,
    )
    dag_res = generate_graph(dag_cfg)
    G_dag = build_nx_graph(dag_res["nodes"], dag_res["edges"], directed=True, weighted=False)
    assert nx.is_directed_acyclic_graph(G_dag)
    assert nx.is_weakly_connected(G_dag)

    tree_cfg = GraphConfig(
        node_count_min=7,
        node_count_max=7,
        edge_count_min=6,
        edge_count_max=6,
        directed=False,
        weighted=False,
        connected=True,
        acyclic=True,
        seed=12,
    )
    tree_res = generate_graph(tree_cfg)
    G_tree = build_nx_graph(tree_res["nodes"], tree_res["edges"], directed=False, weighted=False)
    assert nx.is_tree(G_tree)


def test_bipartite_graph() -> None:
    """Bipartite flag produces a valid 2-colorable graph."""
    cfg = GraphConfig(
        node_count_min=8,
        node_count_max=8,
        edge_count_min=10,
        edge_count_max=10,
        directed=False,
        weighted=False,
        connected=True,
        bipartite=True,
        seed=19,
    )
    res = generate_graph(cfg)
    G = build_nx_graph(res["nodes"], res["edges"], directed=False, weighted=False)
    assert nx.is_bipartite(G)
    assert nx.is_connected(G)


def test_complete_graph() -> None:
    """Complete flag generates K_n with n*(n-1)/2 edges (undirected) or n*(n-1) (directed)."""
    undir_cfg = GraphConfig(
        node_count_min=5,
        node_count_max=5,
        edge_count_min=0,
        edge_count_max=20,
        directed=False,
        complete=True,
        seed=21,
    )
    undir = generate_graph(undir_cfg)
    assert len(undir["edges"]) == 10

    dir_cfg = GraphConfig(
        node_count_min=4,
        node_count_max=4,
        edge_count_min=0,
        edge_count_max=20,
        directed=True,
        complete=True,
        seed=22,
    )
    directed = generate_graph(dir_cfg)
    assert len(directed["edges"]) == 12


def test_unique_weights() -> None:
    """unique_weights guarantees strictly distinct edge weights."""
    cfg = GraphConfig(
        node_count_min=6,
        node_count_max=6,
        edge_count_min=10,
        edge_count_max=10,
        directed=False,
        weighted=True,
        weight_min=1,
        weight_max=15,
        unique_weights=True,
        seed=33,
    )
    res = generate_graph(cfg)
    weights = [e.weight for e in res["edges"]]
    assert len(weights) == 10
    assert len(set(weights)) == 10


def test_allow_negative_edge_has_no_negative_cycle() -> None:
    """allow_negative_edge places at least one negative edge without creating a negative cycle."""
    for seed in (101, 202, 303):
        cfg = GraphConfig(
            node_count_min=6,
            node_count_max=6,
            edge_count_min=9,
            edge_count_max=9,
            directed=True,
            weighted=True,
            weight_min=1,
            weight_max=12,
            connected=True,
            allow_negative_edge=True,
            seed=seed,
        )
        res = generate_graph(cfg)
        weights = [e.weight for e in res["edges"]]
        assert any(w is not None and w < 0 for w in weights)
        G = build_nx_graph(res["nodes"], res["edges"], directed=True, weighted=True)
        assert not nx.negative_edge_cycle(G, weight="weight")


def test_force_bridge_verified_with_networkx() -> None:
    """force_bridge guarantees at least one bridge detected by nx.bridges."""
    for seed in (5, 15, 25):
        cfg = GraphConfig(
            node_count_min=8,
            node_count_max=8,
            edge_count_min=10,
            edge_count_max=10,
            directed=False,
            weighted=False,
            connected=True,
            force_bridge=True,
            seed=seed,
        )
        res = generate_graph(cfg)
        G = build_nx_graph(res["nodes"], res["edges"], directed=False, weighted=False)
        assert nx.is_connected(G)
        bridges = list(nx.bridges(G))
        assert len(bridges) >= 1


def test_impossible_configs_raise_validation_or_value_errors() -> None:
    """Impossible GraphConfig combinations are rejected cleanly."""
    # Pydantic model_validator errors
    with pytest.raises(ValidationError):
        GraphConfig(node_count_min=8, node_count_max=4)

    with pytest.raises(ValidationError):
        GraphConfig(complete=True, acyclic=True, node_count_min=4, node_count_max=4)

    with pytest.raises(ValidationError):
        GraphConfig(complete=True, bipartite=True, node_count_min=4, node_count_max=4)

    with pytest.raises(ValidationError):
        GraphConfig(complete=True, force_bridge=True, node_count_min=4, node_count_max=4)

    # Generator-level impossibility errors
    with pytest.raises(ValueError):
        generate_graph(
            GraphConfig(
                node_count_min=6,
                node_count_max=6,
                edge_count_min=10,
                edge_count_max=10,
                directed=True,
                force_bridge=True,
                seed=1,
            )
        )

    with pytest.raises(ValueError):
        generate_graph(
            GraphConfig(
                node_count_min=6,
                node_count_max=6,
                edge_count_min=1,
                edge_count_max=2,  # connected needs >= 5 edges
                directed=False,
                connected=True,
                seed=1,
            )
        )

    with pytest.raises(ValueError):
        generate_graph(
            GraphConfig(
                node_count_min=5,
                node_count_max=5,
                edge_count_min=8,
                edge_count_max=8,
                directed=False,
                weighted=True,
                weight_min=1,
                weight_max=3,  # only 3 unique weights for 8 edges
                unique_weights=True,
                seed=1,
            )
        )


def test_bst_tree_preset_produces_valid_bst() -> None:
    """The bst_tree preset generates a valid directed Binary Search Tree (is_bst == True)."""
    bst_preset = next(p for p in PRESETS if p["id"] == "bst_tree")
    for seed in (101, 202, 303):
        cfg_data = dict(bst_preset["config"])
        cfg_data["seed"] = seed
        res = generate_graph(GraphConfig(**cfg_data))

        assert res["directed"] is True
        assert len(res["nodes"]) == 7
        assert len(res["edges"]) == 6
        props = compute_properties(res["nodes"], res["edges"], res["directed"], res["weighted"])
        assert props["is_bst"] is True
        assert props["is_tree"] is True


def test_allow_loops_and_allow_multiedges() -> None:
    """allow_loops=True and allow_multiedges=True generate self-loops and parallel edges."""
    cfg_loops = GraphConfig(
        node_count_min=6,
        node_count_max=6,
        edge_count_min=9,
        edge_count_max=9,
        directed=True,
        weighted=True,
        connected=True,
        allow_loops=True,
        allow_multiedges=False,
        seed=501,
    )
    res_loops = generate_graph(cfg_loops)
    props_loops = compute_properties(
        res_loops["nodes"], res_loops["edges"], res_loops["directed"], res_loops["weighted"]
    )
    assert props_loops["has_loops"] is True
    assert props_loops["loop_count"] >= 1
    assert props_loops["is_prosty"] is True
    assert props_loops["is_jednoduchy"] is False

    cfg_multi = GraphConfig(
        node_count_min=6,
        node_count_max=6,
        edge_count_min=10,
        edge_count_max=10,
        directed=True,
        weighted=True,
        connected=True,
        allow_loops=False,
        allow_multiedges=True,
        seed=502,
    )
    res_multi = generate_graph(cfg_multi)
    props_multi = compute_properties(
        res_multi["nodes"], res_multi["edges"], res_multi["directed"], res_multi["weighted"]
    )
    assert props_multi["has_multiedges"] is True
    assert props_multi["multiedge_count"] >= 1
    assert props_multi["is_prosty"] is False
    assert props_multi["is_jednoduchy"] is False

    cfg_both = GraphConfig(
        node_count_min=6,
        node_count_max=6,
        edge_count_min=11,
        edge_count_max=11,
        directed=False,
        weighted=True,
        connected=True,
        allow_loops=True,
        allow_multiedges=True,
        seed=503,
    )
    res_both = generate_graph(cfg_both)
    props_both = compute_properties(
        res_both["nodes"], res_both["edges"], res_both["directed"], res_both["weighted"]
    )
    assert props_both["has_loops"] is True
    assert props_both["has_multiedges"] is True


def test_generate_large_50_node_graph() -> None:
    """Generating a 50-node graph succeeds cleanly with N1..N50 labels and valid layout."""
    cfg = GraphConfig(
        node_count_min=50,
        node_count_max=50,
        edge_count_min=80,
        edge_count_max=80,
        directed=False,
        weighted=True,
        weight_min=1,
        weight_max=50,
        connected=True,
        seed=9001,
    )
    res = generate_graph(cfg)
    assert len(res["nodes"]) == 50
    assert len(res["edges"]) == 80
    assert res["nodes"][0].id == "N1"
    assert res["nodes"][-1].id == "N50"
    for node in res["nodes"]:
        assert 0.0 <= node.x <= 1000.0
        assert 0.0 <= node.y <= 600.0
    props = compute_properties(res["nodes"], res["edges"], res["directed"], res["weighted"])
    assert props["node_count"] == 50
    assert props["edge_count"] == 80
    assert props["is_connected"] is True


def test_create_empty_graph() -> None:
    """create_empty_graph() returns a valid empty graph payload with requested flags."""
    empty_default = create_empty_graph()
    assert empty_default["nodes"] == []
    assert empty_default["edges"] == []
    assert empty_default["directed"] is False
    assert empty_default["weighted"] is True
    assert empty_default["seed"] is None
    assert empty_default["tg_source"] == ""

    empty_dir_unweighted = create_empty_graph(directed=True, weighted=False)
    assert empty_dir_unweighted["directed"] is True
    assert empty_dir_unweighted["weighted"] is False
    assert empty_dir_unweighted["nodes"] == []
    assert empty_dir_unweighted["edges"] == []
