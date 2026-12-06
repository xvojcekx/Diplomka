"""Deterministic graph generator and didactic MENDELU presets."""
from __future__ import annotations

from collections import deque
import random
from typing import Any

import networkx as nx

from .models import EdgeModel, GraphConfig, NodeModel
from .tg_codec import compute_initial_layout, serialize_tg

PRESETS: list[dict[str, Any]] = [
    {
        "id": "dijkstra",
        "name": "Nejkratší cesta (Dijkstra)",
        "description": "Neorientovaný ohodnocený souvislý graf s kladnými vahami (1–15) pro Dijkstrův algoritmus.",
        "default_algorithm": "dijkstra",
        "config": {
            "count": 1,
            "node_count_min": 7,
            "node_count_max": 7,
            "edge_count_min": 11,
            "edge_count_max": 11,
            "directed": False,
            "weighted": True,
            "weight_min": 1,
            "weight_max": 15,
            "connected": True,
            "acyclic": False,
            "bipartite": False,
            "complete": False,
            "unique_weights": False,
            "allow_negative_edge": False,
            "force_bridge": False,
            "tag": "Dijkstra",
            "title": "Nejkratší cesta (Dijkstra)",
        },
    },
    {
        "id": "mst",
        "name": "Minimální kostra (Kruskal / Prim)",
        "description": "Neorientovaný souvislý graf s unikátními vahami (1–20) zaručujícími jednoznačnou minimální kostru.",
        "default_algorithm": "kruskal",
        "config": {
            "count": 1,
            "node_count_min": 7,
            "node_count_max": 7,
            "edge_count_min": 11,
            "edge_count_max": 11,
            "directed": False,
            "weighted": True,
            "weight_min": 1,
            "weight_max": 20,
            "connected": True,
            "acyclic": False,
            "bipartite": False,
            "complete": False,
            "unique_weights": True,
            "allow_negative_edge": False,
            "force_bridge": False,
            "tag": "Kostra",
            "title": "Minimální kostra (Kruskal / Prim)",
        },
    },
    {
        "id": "bellman_ford",
        "name": "Záporné hrany (Bellman–Ford)",
        "description": "Orientovaný ohodnocený graf se zápornými hranami bez záporného cyklu.",
        "default_algorithm": "bellman_ford",
        "config": {
            "count": 1,
            "node_count_min": 6,
            "node_count_max": 6,
            "edge_count_min": 9,
            "edge_count_max": 9,
            "directed": True,
            "weighted": True,
            "weight_min": 1,
            "weight_max": 12,
            "connected": True,
            "acyclic": False,
            "bipartite": False,
            "complete": False,
            "unique_weights": False,
            "allow_negative_edge": True,
            "force_bridge": False,
            "tag": "Bellman-Ford",
            "title": "Záporné hrany (Bellman–Ford)",
        },
    },
    {
        "id": "dag",
        "name": "Topologické řazení (DAG)",
        "description": "Orientovaný acyklický graf (DAG) určený pro topologické uspořádání uzlů.",
        "default_algorithm": "topological_sort",
        "config": {
            "count": 1,
            "node_count_min": 7,
            "node_count_max": 7,
            "edge_count_min": 10,
            "edge_count_max": 10,
            "directed": True,
            "weighted": False,
            "weight_min": 1,
            "weight_max": 10,
            "connected": True,
            "acyclic": True,
            "bipartite": False,
            "complete": False,
            "unique_weights": False,
            "allow_negative_edge": False,
            "force_bridge": False,
            "tag": "DAG",
            "title": "Topologické řazení (DAG)",
        },
    },
    {
        "id": "max_flow",
        "name": "Maximální tok (Edmonds–Karp)",
        "description": "Orientovaná toková síť s kapacitami hran (2–15) pro výpočet maximálního toku.",
        "default_algorithm": "max_flow",
        "config": {
            "count": 1,
            "node_count_min": 6,
            "node_count_max": 6,
            "edge_count_min": 10,
            "edge_count_max": 10,
            "directed": True,
            "weighted": True,
            "weight_min": 2,
            "weight_max": 15,
            "connected": True,
            "acyclic": False,
            "bipartite": False,
            "complete": False,
            "unique_weights": False,
            "allow_negative_edge": False,
            "force_bridge": False,
            "tag": "MaxFlow",
            "title": "Maximální tok (Edmonds–Karp)",
        },
    },
    {
        "id": "bridges_bipartite",
        "name": "Mosty, artikulace a bipartitnost",
        "description": "Neorientovaný souvislý graf se zaručeným mostem a artikulacemi.",
        "default_algorithm": "bridges_articulations",
        "config": {
            "count": 1,
            "node_count_min": 8,
            "node_count_max": 8,
            "edge_count_min": 10,
            "edge_count_max": 10,
            "directed": False,
            "weighted": False,
            "weight_min": 1,
            "weight_max": 10,
            "connected": True,
            "acyclic": False,
            "bipartite": False,
            "complete": False,
            "unique_weights": False,
            "allow_negative_edge": False,
            "force_bridge": True,
            "tag": "Mosty",
            "title": "Mosty, artikulace a bipartitnost",
        },
    },
    {
        "id": "bst_tree",
        "name": "Binární vyhledávací strom (BST)",
        "description": "Orientovaný vyvážený binární vyhledávací strom se 7 číselnými uzly pro průchody a BST operace.",
        "default_algorithm": "bfs",
        "layout_hint": "tree",
        "config": {
            "count": 1,
            "node_count_min": 7,
            "node_count_max": 7,
            "edge_count_min": 6,
            "edge_count_max": 6,
            "directed": True,
            "weighted": False,
            "weight_min": 1,
            "weight_max": 10,
            "connected": True,
            "acyclic": True,
            "bipartite": False,
            "complete": False,
            "unique_weights": False,
            "allow_negative_edge": False,
            "force_bridge": False,
            "allow_loops": False,
            "allow_multiedges": False,
            "tag": "BST",
            "title": "Binární vyhledávací strom (BST)",
        },
    },
]


def create_empty_graph(directed: bool = False, weighted: bool = True) -> dict[str, Any]:
    """Return an empty graph payload ready for manual interactive editing."""
    return {
        "nodes": [],
        "edges": [],
        "directed": directed,
        "weighted": weighted,
        "seed": None,
        "tg_source": "",
    }


def _make_node_labels(n: int) -> list[str]:
    """Generate node labels A..Z (or N1..Nn when n > 26, supporting up to 60+ nodes)."""
    if n <= 26:
        return [chr(ord("A") + i) for i in range(n)]
    return [f"N{i + 1}" for i in range(n)]


def _canonical(u: int, v: int, directed: bool) -> tuple[int, int]:
    if directed or u < v:
        return (u, v)
    return (v, u)


def _spanning_tree_edges(nodes: list[int], rng: random.Random) -> list[tuple[int, int]]:
    """Build a random undirected spanning tree over the given node indices."""
    if len(nodes) <= 1:
        return []
    order = list(nodes)
    rng.shuffle(order)
    edges: list[tuple[int, int]] = []
    for idx in range(1, len(order)):
        parent = order[rng.randint(0, idx - 1)]
        edges.append(_canonical(parent, order[idx], directed=False))
    return edges


def _bipartite_spanning_edges(
    part_a: list[int],
    part_b: list[int],
    directed: bool,
    rng: random.Random,
) -> list[tuple[int, int]]:
    """Build a spanning tree/arborescence using only cross-partition edges."""
    if not part_a or not part_b:
        return []

    visited_a = [part_a[0]]
    visited_b: list[int] = []
    rem_a = list(part_a[1:])
    rem_b = list(part_b)
    rng.shuffle(rem_a)
    rng.shuffle(rem_b)

    edges: list[tuple[int, int]] = []
    # First connect one node from part_b to part_a[0] so both partitions have visited nodes
    first_b = rem_b.pop()
    edges.append(_canonical(visited_a[0], first_b, directed))
    visited_b.append(first_b)

    remaining: list[tuple[int, int]] = [(node, 0) for node in rem_a] + [(node, 1) for node in rem_b]
    rng.shuffle(remaining)

    for node, part_idx in remaining:
        if part_idx == 0:
            parent = rng.choice(visited_b)
            edges.append(_canonical(parent, node, directed))
            visited_a.append(node)
        else:
            parent = rng.choice(visited_a)
            edges.append(_canonical(parent, node, directed))
            visited_b.append(node)

    return edges


def _compute_edge_bounds(n: int, config: GraphConfig) -> tuple[int, int]:
    """Compute (min_possible_edges, max_possible_edges) for the base simple graph."""
    if config.complete:
        exact = n * (n - 1) if config.directed else n * (n - 1) // 2
        return exact, exact

    if config.force_bridge:
        n1 = n // 2
        n2 = n - n1
        if config.bipartite:
            # Each half is bipartite internally
            l0, l1 = n1 // 2, n1 - (n1 // 2)
            r0, r1 = n2 // 2, n2 - (n2 // 2)
            max_edges = (l0 * l1) + (r0 * r1) + 1
        else:
            max_edges = (n1 * (n1 - 1) // 2) + (n2 * (n2 - 1) // 2) + 1
        if config.acyclic:
            max_edges = min(max_edges, n - 1)
        min_edges = (n - 1) if config.connected else 1
        return min_edges, max_edges

    if config.acyclic and not config.directed:
        # Undirected acyclic graph is a forest (or tree when connected)
        min_edges = (n - 1) if config.connected else 0
        return min_edges, n - 1

    if config.bipartite:
        n1 = n // 2
        n2 = n - n1
        if config.directed and config.acyclic:
            # Interleaved partitions: even indices vs odd indices with i < j
            even_count = (n + 1) // 2
            odd_count = n // 2
            max_edges = even_count * odd_count
        elif config.directed:
            max_edges = 2 * n1 * n2
        else:
            max_edges = n1 * n2
        min_edges = (n - 1) if config.connected else 0
        return min_edges, max_edges

    if config.acyclic and config.directed:
        max_edges = n * (n - 1) // 2
        min_edges = (n - 1) if config.connected else 0
        return min_edges, max_edges

    if config.directed:
        max_edges = n * (n - 1)
    else:
        max_edges = n * (n - 1) // 2
    min_edges = (n - 1) if config.connected else 0
    return min_edges, max_edges


def _build_edges(n: int, target_m: int, config: GraphConfig, rng: random.Random) -> list[tuple[int, int]]:
    """Construct `target_m` simple edges satisfying all structural constraints."""
    edge_set: set[tuple[int, int]] = set()

    if config.complete:
        if config.directed:
            return [(i, j) for i in range(n) for j in range(n) if i != j]
        return [(i, j) for i in range(n) for j in range(i + 1, n)]

    if config.force_bridge:
        n1 = n // 2
        left = list(range(n1))
        right = list(range(n1, n))

        if config.bipartite:
            l0 = left[: n1 // 2]
            l1 = left[n1 // 2 :]
            r0 = right[: (n - n1) // 2]
            r1 = right[(n - n1) // 2 :]

            if config.connected:
                if l0 and l1:
                    edge_set.update(_bipartite_spanning_edges(l0, l1, directed=False, rng=rng))
                if r0 and r1:
                    edge_set.update(_bipartite_spanning_edges(r0, r1, directed=False, rng=rng))

            # Connect opposite colors with exactly one bridge
            u_bridge = rng.choice(l0 if l0 else left)
            v_bridge = rng.choice(r1 if r1 else right)
            edge_set.add(_canonical(u_bridge, v_bridge, directed=False))

            candidates = [
                _canonical(u, v, directed=False)
                for u in l0
                for v in l1
                if _canonical(u, v, directed=False) not in edge_set
            ] + [
                _canonical(u, v, directed=False)
                for u in r0
                for v in r1
                if _canonical(u, v, directed=False) not in edge_set
            ]
        else:
            if config.connected:
                edge_set.update(_spanning_tree_edges(left, rng))
                edge_set.update(_spanning_tree_edges(right, rng))

            # Single bridge edge joining the two components
            edge_set.add(_canonical(rng.choice(left), rng.choice(right), directed=False))

            candidates = [
                _canonical(left[i], left[j], directed=False)
                for i in range(len(left))
                for j in range(i + 1, len(left))
                if _canonical(left[i], left[j], directed=False) not in edge_set
            ] + [
                _canonical(right[i], right[j], directed=False)
                for i in range(len(right))
                for j in range(i + 1, len(right))
                if _canonical(right[i], right[j], directed=False) not in edge_set
            ]

        extra_needed = target_m - len(edge_set)
        if extra_needed > 0:
            edge_set.update(rng.sample(candidates, extra_needed))
        return sorted(edge_set)

    if config.acyclic and not config.directed:
        tree_edges = _spanning_tree_edges(list(range(n)), rng)
        if target_m < len(tree_edges):
            return sorted(rng.sample(tree_edges, target_m))
        return sorted(tree_edges)

    if config.bipartite:
        if config.directed and config.acyclic:
            # Interleaved partitions guarantee every j > 0 has an i < j in the opposite partition
            if config.connected:
                for j in range(1, n):
                    valid_parents = [i for i in range(j) if (i % 2) != (j % 2)]
                    edge_set.add((rng.choice(valid_parents), j))
            candidates = [
                (i, j)
                for i in range(n)
                for j in range(i + 1, n)
                if (i % 2) != (j % 2) and (i, j) not in edge_set
            ]
        else:
            n1 = n // 2
            part_a = list(range(n1))
            part_b = list(range(n1, n))
            if config.connected:
                edge_set.update(_bipartite_spanning_edges(part_a, part_b, config.directed, rng))
            if config.directed:
                candidates = [
                    (u, v) for u in part_a for v in part_b if (u, v) not in edge_set
                ] + [
                    (v, u) for u in part_a for v in part_b if (v, u) not in edge_set
                ]
            else:
                candidates = [
                    _canonical(u, v, directed=False)
                    for u in part_a
                    for v in part_b
                    if _canonical(u, v, directed=False) not in edge_set
                ]

        extra_needed = target_m - len(edge_set)
        if extra_needed > 0:
            edge_set.update(rng.sample(candidates, extra_needed))
        return sorted(edge_set)

    if config.acyclic and config.directed:
        # Strict DAG: only edges (i, j) with i < j
        if config.connected:
            for j in range(1, n):
                parent = rng.randint(0, j - 1)
                edge_set.add((parent, j))
        candidates = [
            (i, j)
            for i in range(n)
            for j in range(i + 1, n)
            if (i, j) not in edge_set
        ]
        extra_needed = target_m - len(edge_set)
        if extra_needed > 0:
            edge_set.update(rng.sample(candidates, extra_needed))
        return sorted(edge_set)

    if config.directed:
        if config.connected:
            # Forward spanning arborescence rooted at node 0 ('A')
            rest = list(range(1, n))
            rng.shuffle(rest)
            order = [0] + rest
            for idx in range(1, n):
                parent = order[rng.randint(0, idx - 1)]
                edge_set.add((parent, order[idx]))
        candidates = [
            (i, j)
            for i in range(n)
            for j in range(n)
            if i != j and (i, j) not in edge_set
        ]
        extra_needed = target_m - len(edge_set)
        if extra_needed > 0:
            edge_set.update(rng.sample(candidates, extra_needed))
        return sorted(edge_set)

    # General undirected graph
    if config.connected:
        edge_set.update(_spanning_tree_edges(list(range(n)), rng))
    candidates = [
        (i, j)
        for i in range(n)
        for j in range(i + 1, n)
        if (i, j) not in edge_set
    ]
    extra_needed = target_m - len(edge_set)
    if extra_needed > 0:
        edge_set.update(rng.sample(candidates, extra_needed))
    return sorted(edge_set)


def _sync_min_digraph_edge(
    nx_graph: nx.DiGraph,
    edges: list[tuple[int, int]],
    weights: list[int],
    u: int,
    v: int,
) -> None:
    """Keep the minimum weight among all parallel edges (u, v) in `nx_graph`."""
    min_w = min(w for (eu, ev), w in zip(edges, weights) if eu == u and ev == v)
    nx_graph.add_edge(u, v, weight=min_w)


def _assign_weights(
    edges: list[tuple[int, int]],
    n: int,
    config: GraphConfig,
    rng: random.Random,
) -> list[float | None]:
    """Assign edge weights respecting uniqueness and negative-edge constraints."""
    if not config.weighted:
        return [None] * len(edges)

    num_edges = len(edges)
    if num_edges == 0:
        return []

    if config.allow_negative_edge:
        base_min = max(1, config.weight_min)
        base_max = max(base_min, config.weight_max)
        if config.unique_weights:
            available = base_max - base_min + 1
            if available < num_edges:
                raise ValueError(
                    f"Rozsah kladných vah [{base_min}, {base_max}] je příliš malý "
                    f"pro {num_edges} unikátních vah hran."
                )
            weights: list[int] = rng.sample(range(base_min, base_max + 1), num_edges)
        else:
            weights = [rng.randint(base_min, base_max) for _ in range(num_edges)]

        # Build NetworkX DiGraph keeping min weight per (u, v) to safely place 1-2 negative edges
        nx_graph = nx.DiGraph()
        nx_graph.add_nodes_from(range(n))
        for (u, v), w in zip(edges, weights):
            if nx_graph.has_edge(u, v):
                if w < nx_graph[u][v]["weight"]:
                    nx_graph[u][v]["weight"] = w
            else:
                nx_graph.add_edge(u, v, weight=w)

        target_neg = min(2, num_edges) if num_edges >= 4 else 1
        used_weights = set(weights)

        # Prefer edges not lying on any cycle, never place negative weight on a self-loop
        non_cycle_indices: list[int] = []
        cycle_indices: list[int] = []
        for idx, (u, v) in enumerate(edges):
            if u == v:
                continue
            if not nx.has_path(nx_graph, v, u):
                non_cycle_indices.append(idx)
            else:
                cycle_indices.append(idx)
        rng.shuffle(non_cycle_indices)
        rng.shuffle(cycle_indices)
        ordered_indices = non_cycle_indices + cycle_indices

        neg_candidates = [-1, -2, -3, -4, -5]
        placed = 0
        for idx in ordered_indices:
            if placed >= target_neg:
                break
            u, v = edges[idx]
            old_w = weights[idx]
            trial_vals = list(neg_candidates)
            rng.shuffle(trial_vals)

            for cand_w in trial_vals:
                if config.unique_weights and cand_w in used_weights:
                    continue
                weights[idx] = cand_w
                _sync_min_digraph_edge(nx_graph, edges, weights, u, v)
                if not nx.negative_edge_cycle(nx_graph, weight="weight"):
                    used_weights.discard(old_w)
                    used_weights.add(cand_w)
                    placed += 1
                    break
                weights[idx] = old_w
                _sync_min_digraph_edge(nx_graph, edges, weights, u, v)

        return [float(w) for w in weights]

    if config.unique_weights:
        available = config.weight_max - config.weight_min + 1
        if available < num_edges:
            raise ValueError(
                f"Rozsah vah [{config.weight_min}, {config.weight_max}] je příliš malý "
                f"pro {num_edges} unikátních vah hran."
            )
        sampled = rng.sample(range(config.weight_min, config.weight_max + 1), num_edges)
        return [float(w) for w in sampled]

    return [float(rng.randint(config.weight_min, config.weight_max)) for _ in range(num_edges)]


def generate_bst_tree(
    n: int = 7,
    seed_override: int | None = None,
    weighted: bool = False,
    weight_min: int = 1,
    weight_max: int = 10,
) -> dict[str, Any]:
    """Generate a clean balanced directed Binary Search Tree (BST) with integer node IDs."""
    used_seed = seed_override if seed_override is not None else random.randint(100000, 999999)
    rng = random.Random(used_seed)

    node_count = max(2, min(60, n))
    if node_count <= 90:
        sorted_vals = sorted(rng.sample(range(10, 100), node_count))
    else:
        sorted_vals = sorted(rng.sample(range(1, node_count * 3), node_count))

    # Build a balanced BST in BFS level-order so nodes and edges read cleanly top-to-bottom
    children_map: dict[int, list[int]] = {val: [] for val in sorted_vals}

    def _build_balanced(lo: int, hi: int) -> int | None:
        if lo > hi:
            return None
        mid = (lo + hi) // 2
        root_val = sorted_vals[mid]
        left_val = _build_balanced(lo, mid - 1)
        if left_val is not None:
            children_map[root_val].append(left_val)
        right_val = _build_balanced(mid + 1, hi)
        if right_val is not None:
            children_map[root_val].append(right_val)
        return root_val

    root_val = _build_balanced(0, len(sorted_vals) - 1)
    assert root_val is not None

    bfs_nodes: list[int] = []
    bfs_edges: list[tuple[int, int]] = []
    queue: deque[int] = deque([root_val])
    while queue:
        curr = queue.popleft()
        bfs_nodes.append(curr)
        for child in children_map[curr]:
            bfs_edges.append((curr, child))
            queue.append(child)

    nodes = [NodeModel(id=str(val), label=str(val)) for val in bfs_nodes]
    edges: list[EdgeModel] = []
    for idx, (u_val, v_val) in enumerate(bfs_edges, start=1):
        w = float(rng.randint(weight_min, weight_max)) if weighted else None
        edges.append(
            EdgeModel(
                id=f"h{idx}",
                source=str(u_val),
                target=str(v_val),
                weight=w,
                label=f"h{idx}",
            )
        )

    positions = compute_initial_layout(nodes, edges, directed=True, layout_hint="tree")
    for node in nodes:
        x, y = positions.get(node.id, (500.0, 300.0))
        node.x = x
        node.y = y

    tg_source = serialize_tg(nodes, edges, directed=True, weighted=weighted)

    return {
        "nodes": nodes,
        "edges": edges,
        "directed": True,
        "weighted": weighted,
        "seed": used_seed,
        "tg_source": tg_source,
    }


def generate_graph(config: GraphConfig, seed_override: int | None = None) -> dict[str, Any]:
    """Generate a single deterministic graph matching the given GraphConfig."""
    if config.force_bridge and config.directed:
        raise ValueError("Vynucený most lze generovat pouze pro neorientovaný graf.")
    if config.allow_negative_edge and config.weighted and not config.directed:
        raise ValueError("Záporné hrany bez záporného cyklu lze generovat pouze pro orientovaný graf.")

    used_seed = (
        seed_override
        if seed_override is not None
        else (config.seed if config.seed is not None else random.randint(100000, 999999))
    )

    # Delegate BST preset/configs cleanly to the dedicated balanced BST generator
    if config.tag.strip().upper() == "BST" and config.directed and config.acyclic:
        rng_bst = random.Random(used_seed)
        bst_n = rng_bst.randint(config.node_count_min, config.node_count_max)
        return generate_bst_tree(
            n=bst_n,
            seed_override=used_seed,
            weighted=config.weighted,
            weight_min=config.weight_min,
            weight_max=config.weight_max,
        )

    rng = random.Random(used_seed)

    n = rng.randint(config.node_count_min, config.node_count_max)
    min_possible, max_possible = _compute_edge_bounds(n, config)

    loops_enabled = (
        config.allow_loops
        and not config.acyclic
        and not config.complete
        and not config.bipartite
    )
    multi_enabled = (
        config.allow_multiedges
        and not config.acyclic
        and not config.complete
    )

    max_loops = min(2, n) if loops_enabled else 0
    max_multi = 2 if multi_enabled else 0
    max_possible_effective = max_possible + max_loops + max_multi

    if config.complete:
        target_m = max_possible
    else:
        lo = max(config.edge_count_min, min_possible)
        hi = min(config.edge_count_max, max_possible_effective)
        if lo > hi:
            if config.edge_count_max < min_possible:
                raise ValueError(
                    f"Pro {n} uzlů a zvolené vlastnosti je potřeba alespoň {min_possible} hran "
                    f"(zadané maximum je {config.edge_count_max})."
                )
            raise ValueError(
                f"Pro {n} uzlů a zvolené vlastnosti lze vytvořit nejvýše {max_possible_effective} hran "
                f"(zadané minimum je {config.edge_count_min})."
            )
        target_m = rng.randint(lo, hi)

    num_loops = rng.randint(1, max_loops) if max_loops > 0 else 0
    num_multi = rng.randint(1, max_multi) if max_multi > 0 else 0

    if num_loops > 0 or num_multi > 0:
        min_base = max(min_possible, 1) if (num_multi > 0 and max_possible >= 1 and target_m > 0) else min_possible
        base_target_m = max(min_base, min(max_possible, target_m - num_loops - num_multi))
    else:
        base_target_m = target_m

    raw_edges = _build_edges(n, base_target_m, config, rng)

    # Add 1–2 self-loops cleanly when enabled
    if num_loops > 0:
        loop_nodes = rng.sample(range(n), num_loops)
        for v in loop_nodes:
            raw_edges.append((v, v))

    # Add 1–2 parallel edges cleanly when enabled (never duplicating a forced bridge)
    if num_multi > 0:
        if config.force_bridge:
            n1 = n // 2
            eligible_for_multi = [
                (u, v) for (u, v) in raw_edges
                if u != v and ((u < n1 and v < n1) or (u >= n1 and v >= n1))
            ]
        else:
            eligible_for_multi = [(u, v) for (u, v) in raw_edges if u != v]

        if eligible_for_multi:
            actual_multi = min(num_multi, len(eligible_for_multi))
            for u, v in rng.sample(eligible_for_multi, actual_multi):
                raw_edges.append((u, v))

    weights = _assign_weights(raw_edges, n, config, rng)

    labels = _make_node_labels(n)
    nodes = [NodeModel(id=lbl, label=lbl) for lbl in labels]
    edges = [
        EdgeModel(
            id=f"h{idx}",
            source=labels[u],
            target=labels[v],
            weight=w,
            label=f"h{idx}",
        )
        for idx, ((u, v), w) in enumerate(zip(raw_edges, weights), start=1)
    ]

    if config.bipartite:
        layout_hint = "bipartite"
    elif config.directed and config.acyclic:
        layout_hint = "dag"
    else:
        layout_hint = "spring"

    positions = compute_initial_layout(nodes, edges, config.directed, layout_hint=layout_hint)
    for node in nodes:
        x, y = positions.get(node.id, (500.0, 300.0))
        node.x = x
        node.y = y

    tg_source = serialize_tg(nodes, edges, config.directed, config.weighted)

    return {
        "nodes": nodes,
        "edges": edges,
        "directed": config.directed,
        "weighted": config.weighted,
        "seed": used_seed,
        "tg_source": tg_source,
    }


def generate_batch(config: GraphConfig) -> list[dict[str, Any]]:
    """Generate `config.count` graphs (using seed + i when an explicit seed is provided)."""
    results: list[dict[str, Any]] = []
    for idx in range(config.count):
        seed_override = (config.seed + idx) if config.seed is not None else None
        results.append(generate_graph(config, seed_override=seed_override))
    return results
