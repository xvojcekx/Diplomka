"""Graph properties computation, matrix engine, walks/filters, BST ops, and algorithm solvers."""
from __future__ import annotations

from collections import deque
import heapq
import math
import re
from typing import Any, Optional

import networkx as nx

from .models import EdgeModel, NodeModel
from .tg_codec import compute_initial_layout


# ---------------------------------------------------------------------------
# Numeric, sorting & formatting helpers
# ---------------------------------------------------------------------------

def _clean_num(value: Optional[float]) -> Optional[int | float]:
    """Return an int if value is whole, else rounded float, else None."""
    if value is None or math.isnan(value) or math.isinf(value):
        return None
    if abs(value - round(value)) < 1e-9:
        return int(round(value))
    return round(float(value), 4)


def _fmt_num(value: Optional[float]) -> str:
    """Format numeric distance/weight for Czech UI tables."""
    if value is not None and math.isinf(value) and value < 0:
        return "−∞"
    cleaned = _clean_num(value)
    if cleaned is None:
        return "∞"
    return str(cleaned)


def _edge_weight(edge: EdgeModel, weighted: bool) -> float:
    """Resolve effective numeric weight for an edge."""
    if weighted and edge.weight is not None:
        return float(edge.weight)
    return 1.0


def _edge_display_name(edge: EdgeModel) -> str:
    """Human-readable label for an edge in tables."""
    return edge.label if edge.label else edge.id


def _natural_sort_key(text: str) -> tuple[Any, ...]:
    """Natural sort key so 'h1', 'h2', ..., 'h10' sort in numeric order."""
    parts = re.split(r"(\d+)", text)
    key_parts: list[tuple[int, Any]] = []
    for part in parts:
        if part.isdigit():
            key_parts.append((0, int(part)))
        else:
            key_parts.append((1, part.lower()))
    return (key_parts, text)


def _edge_to_dict(edge: EdgeModel, weighted: bool) -> dict[str, Any]:
    """Serialize an EdgeModel to a compact API/property dictionary."""
    return {
        "id": edge.id,
        "source": edge.source,
        "target": edge.target,
        "weight": _clean_num(edge.weight) if weighted and edge.weight is not None else None,
        "label": _edge_display_name(edge),
    }


# ---------------------------------------------------------------------------
# Graph construction & pure-Python matrix helpers
# ---------------------------------------------------------------------------

def build_nx_graph(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
) -> nx.Graph | nx.DiGraph:
    """Build a simple NetworkX Graph or DiGraph from Pydantic models.

    When parallel edges exist between the same pair of endpoints, the edge with
    the minimum effective weight is kept so shortest-path and MST algorithms
    behave deterministically and optimally.
    """
    G: nx.Graph | nx.DiGraph = nx.DiGraph() if directed else nx.Graph()
    node_ids: set[str] = set()
    for node in nodes:
        G.add_node(node.id, label=node.label, x=node.x, y=node.y)
        node_ids.add(node.id)

    for edge in edges:
        if edge.source not in node_ids or edge.target not in node_ids:
            continue
        w = _edge_weight(edge, weighted)
        if G.has_edge(edge.source, edge.target):
            existing_w = G[edge.source][edge.target]["weight"]
            if w < existing_w:
                G[edge.source][edge.target].update(
                    weight=w,
                    id=edge.id,
                    label=edge.label,
                    raw_weight=edge.weight,
                )
        else:
            G.add_edge(
                edge.source,
                edge.target,
                weight=w,
                id=edge.id,
                label=edge.label,
                raw_weight=edge.weight,
            )
    return G


def _build_max_weight_nx_graph(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
) -> nx.Graph | nx.DiGraph:
    """Build a simple NetworkX Graph/DiGraph keeping the MAXIMUM weight on parallel edges."""
    G: nx.Graph | nx.DiGraph = nx.DiGraph() if directed else nx.Graph()
    node_ids: set[str] = set()
    for node in nodes:
        G.add_node(node.id, label=node.label, x=node.x, y=node.y)
        node_ids.add(node.id)

    for edge in edges:
        if edge.source not in node_ids or edge.target not in node_ids:
            continue
        w = _edge_weight(edge, weighted)
        if G.has_edge(edge.source, edge.target):
            existing_w = G[edge.source][edge.target]["weight"]
            if w > existing_w:
                G[edge.source][edge.target].update(
                    weight=w,
                    id=edge.id,
                    label=edge.label,
                    raw_weight=edge.weight,
                )
        else:
            G.add_edge(
                edge.source,
                edge.target,
                weight=w,
                id=edge.id,
                label=edge.label,
                raw_weight=edge.weight,
            )
    return G


def _build_nx_multigraph(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
) -> nx.MultiGraph | nx.MultiDiGraph:
    """Build a MultiGraph/MultiDiGraph preserving all raw edges, loops, and labels."""
    MG: nx.MultiGraph | nx.MultiDiGraph = nx.MultiDiGraph() if directed else nx.MultiGraph()
    node_ids = {n.id for n in nodes}
    for node in nodes:
        MG.add_node(node.id, label=node.label, x=node.x, y=node.y)
    for edge in edges:
        if edge.source in node_ids and edge.target in node_ids:
            MG.add_edge(
                edge.source,
                edge.target,
                weight=_edge_weight(edge, weighted),
                id=edge.id,
                label=edge.label,
                raw_weight=edge.weight,
            )
    return MG


def _bareiss_determinant(matrix: list[list[int]]) -> int:
    """Compute exact integer determinant via Bareiss fraction-free algorithm."""
    n = len(matrix)
    if n == 0:
        return 1
    if n == 1:
        return matrix[0][0]

    m = [row[:] for row in matrix]
    sign = 1
    prev_pivot = 1

    for k in range(n - 1):
        if m[k][k] == 0:
            swap_row = None
            for r in range(k + 1, n):
                if m[r][k] != 0:
                    swap_row = r
                    break
            if swap_row is None:
                return 0
            m[k], m[swap_row] = m[swap_row], m[k]
            sign = -sign
        pivot = m[k][k]
        for i in range(k + 1, n):
            for j in range(k + 1, n):
                m[i][j] = (m[i][j] * pivot - m[i][k] * m[k][j]) // prev_pivot
        prev_pivot = pivot

    return sign * m[n - 1][n - 1]


def _count_spanning_trees(G: nx.Graph, node_ids: list[str]) -> int:
    """Count spanning trees of an undirected connected simple graph via Kirchhoff's theorem."""
    n = len(node_ids)
    if n <= 1:
        return 1
    idx = {u: i for i, u in enumerate(node_ids)}
    size = n - 1
    laplacian: list[list[int]] = [[0] * size for _ in range(size)]

    for i in range(size):
        u = node_ids[i]
        laplacian[i][i] = G.degree(u)
        for v in G.neighbors(u):
            j = idx[v]
            if j < size and j != i:
                laplacian[i][j] = -1

    return abs(_bareiss_determinant(laplacian))


def _build_binary_adj_matrix(
    node_ids: list[str],
    valid_edges: list[EdgeModel],
    directed: bool,
) -> list[list[int]]:
    """Build edge-multiplicity adjacency matrix A where A[i][j] counts edges i -> j."""
    n = len(node_ids)
    idx = {u: i for i, u in enumerate(node_ids)}
    mat: list[list[int]] = [[0] * n for _ in range(n)]
    for e in valid_edges:
        i = idx[e.source]
        j = idx[e.target]
        mat[i][j] += 1
        if not directed and i != j:
            mat[j][i] += 1
    return mat


def _matmul_int(a: list[list[int]], b: list[list[int]]) -> list[list[int]]:
    """Multiply two square n x n integer matrices in pure Python."""
    n = len(a)
    res: list[list[int]] = [[0] * n for _ in range(n)]
    for i in range(n):
        row_a = a[i]
        row_res = res[i]
        for k in range(n):
            aik = row_a[k]
            if aik == 0:
                continue
            row_b = b[k]
            for j in range(n):
                row_res[j] += aik * row_b[j]
    return res


def _matpow_int(matrix: list[list[int]], power: int) -> list[list[int]]:
    """Compute matrix**power for power >= 1 via binary exponentiation (pure Python)."""
    n = len(matrix)
    if n == 0:
        return []
    if power <= 0:
        return [[1 if i == j else 0 for j in range(n)] for i in range(n)]
    if power == 1:
        return [row[:] for row in matrix]

    result = [[1 if i == j else 0 for j in range(n)] for i in range(n)]
    base = [row[:] for row in matrix]
    exp = power
    while exp > 0:
        if exp & 1:
            result = _matmul_int(result, base)
        exp >>= 1
        if exp > 0:
            base = _matmul_int(base, base)
    return result


# ---------------------------------------------------------------------------
# Negative cycle & BST analysis helpers
# ---------------------------------------------------------------------------

def _detect_negative_cycle(
    node_ids: list[str],
    valid_edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
) -> tuple[bool, Optional[list[str]]]:
    """Detect any negative-weight cycle across all components."""
    if not weighted or not node_ids:
        return False, None

    has_neg = any(e.weight is not None and float(e.weight) < 0.0 for e in valid_edges)
    if not has_neg:
        return False, None

    # Immediate check: negative self-loop
    for e in valid_edges:
        if e.source == e.target and e.weight is not None and float(e.weight) < 0.0:
            return True, [e.source, e.source]

    # Undirected graph with any negative edge has immediate 2-cycle u -> v -> u
    if not directed:
        for e in valid_edges:
            if e.weight is not None and float(e.weight) < 0.0:
                return True, [e.source, e.target, e.source]
        return False, None

    # Directed graph: use a virtual super-source so disconnected components are covered
    super_src = "__neg_cycle_super_source__"
    while super_src in set(node_ids):
        super_src += "_"

    H = nx.DiGraph()
    H.add_node(super_src)
    for u in node_ids:
        H.add_node(u)
        H.add_edge(super_src, u, weight=0.0)

    for e in valid_edges:
        w = _edge_weight(e, weighted)
        if H.has_edge(e.source, e.target):
            if w < H[e.source][e.target]["weight"]:
                H[e.source][e.target]["weight"] = w
        else:
            H.add_edge(e.source, e.target, weight=w)

    try:
        cycle = nx.find_negative_cycle(H, super_src, weight="weight")
        cleaned = [u for u in cycle if u != super_src]
        return True, cleaned
    except nx.NetworkXError:
        return False, None


def _try_parse_float(value: str) -> Optional[float]:
    """Parse finite float from string or return None."""
    try:
        num = float(value.strip())
    except (ValueError, AttributeError):
        return None
    return num if math.isfinite(num) else None


def _bst_key_mode(ids: list[str]) -> str:
    """Use numeric comparison iff all node IDs parse as finite numbers, else string."""
    if ids and all(_try_parse_float(nid) is not None for nid in ids):
        return "numeric"
    return "string"


def _bst_key(value: str, mode: str) -> float | str:
    """Convert node identifier to comparable BST key."""
    if mode == "numeric":
        parsed = _try_parse_float(value)
        if parsed is not None:
            return parsed
    return value


def _analyze_bst(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
) -> tuple[bool, str, Optional[str], dict[str, Optional[str]], dict[str, Optional[str]], str]:
    """Validate directed binary search tree and return (is_bst, message, root, left_map, right_map, key_mode)."""
    if not nodes:
        return False, "Graf neobsahuje žádné uzly.", None, {}, {}, "string"
    if not directed and not (len(nodes) == 1 and len(edges) == 0):
        return False, "Binární vyhledávací strom (BST) vyžaduje orientovaný graf.", None, {}, {}, "string"

    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)
    valid_edges = [e for e in edges if e.source in node_set and e.target in node_set]

    for e in valid_edges:
        if e.source == e.target:
            return False, f"Graf obsahuje smyčku na uzlu {e.source} – nemůže být BST.", None, {}, {}, "string"

    seen_pairs: set[tuple[str, str]] = set()
    in_deg: dict[str, int] = {u: 0 for u in node_ids}
    children: dict[str, list[str]] = {u: [] for u in node_ids}
    for e in valid_edges:
        pair = (e.source, e.target)
        if pair in seen_pairs:
            return False, f"Graf obsahuje násobnou hranu {e.source} → {e.target} – nemůže být BST.", None, {}, {}, "string"
        seen_pairs.add(pair)
        children[e.source].append(e.target)
        in_deg[e.target] += 1

    roots = [u for u in node_ids if in_deg[u] == 0]
    if len(roots) == 0:
        return False, "Graf nemá žádný kořen (všechny uzly mají vstupní stupeň ≥ 1 – obsahuje cyklus).", None, {}, {}, "string"
    if len(roots) > 1:
        return False, f"Graf má více kořenů ({', '.join(roots)}) – BST musí mít právě jeden kořen.", None, {}, {}, "string"

    root = roots[0]
    for u in node_ids:
        if u != root and in_deg[u] != 1:
            return False, f"Uzel {u} má vstupní stupeň {in_deg[u]} (každý ne-kořenový uzel BST musí mít právě 1 rodiče).", root, {}, {}, "string"
        if len(children[u]) > 2:
            return False, f"Uzel {u} má {len(children[u])} potomků – binární strom povoluje maximálně 2 potomky.", root, {}, {}, "string"

    # Reachability check from root (catches disconnected cycles)
    visited: set[str] = set()
    stack = [root]
    while stack:
        curr = stack.pop()
        if curr in visited:
            return False, f"Detekován cyklus v podstromu uzlu {curr} – graf není strom.", root, {}, {}, "string"
        visited.add(curr)
        for ch in children[curr]:
            stack.append(ch)
    if len(visited) != len(node_ids):
        unreached = [u for u in node_ids if u not in visited]
        return False, f"Graf není souvislý strom – uzly ({', '.join(unreached)}) nejsou dosažitelné z kořene {root}.", root, {}, {}, "string"

    mode = _bst_key_mode(node_ids)
    left_map: dict[str, Optional[str]] = {u: None for u in node_ids}
    right_map: dict[str, Optional[str]] = {u: None for u in node_ids}

    def _validate_subtree(
        u: str,
        low: Optional[float | str],
        high: Optional[float | str],
    ) -> Optional[str]:
        ku = _bst_key(u, mode)
        if low is not None and not (ku > low):  # type: ignore[operator]
            return f"Uzel {u} porušuje vlastnost BST (musí být ostře větší než {low})."
        if high is not None and not (ku < high):  # type: ignore[operator]
            return f"Uzel {u} porušuje vlastnost BST (musí být ostře menší než {high})."

        chs = children[u]
        left_c: Optional[str] = None
        right_c: Optional[str] = None
        for c in chs:
            kc = _bst_key(c, mode)
            if kc == ku:
                return f"Duplicitní klíč: potomek {c} má stejnou hodnotu jako rodič {u}."
            if kc < ku:  # type: ignore[operator]
                if left_c is not None:
                    return f"Uzel {u} má dva levé potomky ({left_c}, {c}) – oba jsou menší než {u}."
                left_c = c
            else:
                if right_c is not None:
                    return f"Uzel {u} má dva pravé potomky ({right_c}, {c}) – oba jsou větší než {u}."
                right_c = c

        left_map[u] = left_c
        right_map[u] = right_c

        if left_c is not None:
            err = _validate_subtree(left_c, low, ku)
            if err:
                return err
        if right_c is not None:
            err = _validate_subtree(right_c, ku, high)
            if err:
                return err
        return None

    err_msg = _validate_subtree(root, None, None)
    if err_msg is not None:
        return False, err_msg, root, {}, {}, mode

    order_label = "číselné" if mode == "numeric" else "lexikografické"
    return (
        True,
        f"Graf je platný binární vyhledávací strom (BST) s kořenem {root} ({order_label} uspořádání).",
        root,
        left_map,
        right_map,
        mode,
    )


def _compute_global_longest_path_dag(
    node_ids: list[str],
    valid_edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    is_acyclic: bool,
) -> dict[str, Any]:
    """Compute global longest path across all pairs in a directed DAG via topological DP."""
    if not node_ids:
        return {"distance": None, "path": [], "note": "Graf neobsahuje žádné uzly."}
    if not directed:
        return {
            "distance": None,
            "path": [],
            "note": "Nejdelší cesta pomocí topologického DP je definována pouze pro orientované acyklické grafy (DAG).",
        }
    if not is_acyclic:
        return {
            "distance": None,
            "path": [],
            "note": "Graf obsahuje orientovaný cyklus (nebo smyčku) – není DAG.",
        }

    # Build simple DiGraph keeping MAXIMUM edge weight on parallel edges
    out_edges: dict[str, dict[str, float]] = {u: {} for u in node_ids}
    in_deg: dict[str, int] = {u: 0 for u in node_ids}
    for e in valid_edges:
        w = _edge_weight(e, weighted)
        if e.target not in out_edges[e.source]:
            out_edges[e.source][e.target] = w
            in_deg[e.target] += 1
        elif w > out_edges[e.source][e.target]:
            out_edges[e.source][e.target] = w

    ready = [u for u in node_ids if in_deg[u] == 0]
    heapq.heapify(ready)
    topo: list[str] = []
    while ready:
        u = heapq.heappop(ready)
        topo.append(u)
        for v in sorted(out_edges[u].keys()):
            in_deg[v] -= 1
            if in_deg[v] == 0:
                heapq.heappush(ready, v)

    if len(topo) != len(node_ids):
        return {
            "distance": None,
            "path": [],
            "note": "Graf obsahuje orientovaný cyklus – není DAG.",
        }

    dp: dict[str, float] = {u: 0.0 for u in node_ids}
    prev: dict[str, Optional[str]] = {u: None for u in node_ids}
    for u in topo:
        for v, w in out_edges[u].items():
            if dp[u] + w > dp[v] + 1e-12:
                dp[v] = dp[u] + w
                prev[v] = u

    best_end = max(node_ids, key=lambda u: dp[u])
    path: list[str] = []
    curr: Optional[str] = best_end
    while curr is not None:
        path.append(curr)
        curr = prev[curr]
    path.reverse()

    best_dist = _clean_num(dp[best_end])
    if not valid_edges:
        note = "Graf je DAG bez hran (délka nejdelší cesty je 0)."
    else:
        note = f"Nejdelší cesta v DAG má délku {best_dist}: {' → '.join(path)}."
    return {"distance": best_dist, "path": path, "note": note}


# ---------------------------------------------------------------------------
# Graph properties computation
# ---------------------------------------------------------------------------

def compute_properties(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
) -> dict[str, Any]:
    """Compute comprehensive multigraph-aware structural properties, node details, extremes, and matrices."""
    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)
    valid_edges = [e for e in edges if e.source in node_set and e.target in node_set]

    n = len(nodes)
    m = len(valid_edges)

    # Detect loops and parallel edges accurately on raw edges
    loops = [
        {
            "id": e.id,
            "node": e.source,
            "weight": _clean_num(e.weight) if e.weight is not None else None,
        }
        for e in valid_edges
        if e.source == e.target
    ]
    loop_count = len(loops)
    has_loops = loop_count > 0

    pair_counts: dict[tuple[str, str], int] = {}
    for e in valid_edges:
        pair = (e.source, e.target) if directed else tuple(sorted((e.source, e.target)))
        pair_counts[pair] = pair_counts.get(pair, 0) + 1
    multiedge_count = sum(c - 1 for c in pair_counts.values() if c > 1)
    has_multiedges = multiedge_count > 0

    # MENDELU TGR definitions: prostý = bez násobných hran (smyčky povoleny), jednoduchý = prostý bez smyček
    is_prosty = not has_multiedges
    is_jednoduchy = (not has_loops) and (not has_multiedges)
    is_simple = is_jednoduchy

    G = build_nx_graph(nodes, valid_edges, directed, weighted)
    MG = _build_nx_multigraph(nodes, valid_edges, directed, weighted)

    # Undirected simple view without self-loops for planarity / bipartiteness
    G_undir_no_loops = nx.Graph()
    G_undir_no_loops.add_nodes_from(node_ids)
    for u, v in G.edges():
        if u != v:
            G_undir_no_loops.add_edge(u, v)

    # Connectivity & Czech label
    if n == 0:
        is_connected = False
        is_strongly_connected: Optional[bool] = False if directed else None
        connectivity_label = "Prázdný"
    elif directed:
        is_connected = nx.is_weakly_connected(MG)
        is_strongly_connected = nx.is_strongly_connected(MG)
        if is_strongly_connected:
            connectivity_label = "Silně souvislý"
        elif is_connected:
            connectivity_label = "Slabě souvislý"
        else:
            connectivity_label = "Nesouvislý"
    else:
        is_connected = nx.is_connected(MG)
        is_strongly_connected = None
        connectivity_label = "Souvislý" if is_connected else "Nesouvislý"

    # Acyclicity & Tree
    if n == 0:
        is_acyclic = True
        is_tree = False
    elif directed:
        is_acyclic = (not has_loops) and nx.is_directed_acyclic_graph(MG)
        is_tree = is_simple and is_connected and (m == n - 1) and nx.is_tree(G_undir_no_loops)
    else:
        is_acyclic = is_simple and nx.is_forest(G)
        is_tree = is_simple and is_connected and is_acyclic

    # Bipartiteness (self-loop forms an odd cycle of length 1)
    is_bipartite = (not has_loops) and nx.is_bipartite(G_undir_no_loops)

    # Completeness
    if n == 0 or not is_simple:
        is_complete = False
    elif directed:
        is_complete = G.number_of_edges() == n * (n - 1)
    else:
        is_complete = G.number_of_edges() == n * (n - 1) // 2

    # Node degrees via MultiGraph / MultiDiGraph (counts loops and multiedges accurately)
    in_deg: dict[str, int] = {}
    out_deg: dict[str, int] = {}
    total_deg: dict[str, int] = {}
    node_degrees: list[dict[str, Any]] = []
    for u in node_ids:
        if directed:
            d_in = int(MG.in_degree(u))  # type: ignore[union-attr]
            d_out = int(MG.out_degree(u))  # type: ignore[union-attr]
            d_tot = d_in + d_out
            in_deg[u] = d_in
            out_deg[u] = d_out
            total_deg[u] = d_tot
            node_degrees.append(
                {
                    "id": u,
                    "in_degree": d_in,
                    "out_degree": d_out,
                    "degree": d_tot,
                }
            )
        else:
            # In nx.MultiGraph, degree(u) counts each self-loop as +2 (standard handshake lemma)
            d = int(MG.degree(u))
            in_deg[u] = d
            out_deg[u] = d
            total_deg[u] = d
            node_degrees.append(
                {
                    "id": u,
                    "in_degree": d,
                    "out_degree": d,
                    "degree": d,
                }
            )

    # Tree roots (directed tree/arborescence)
    tree_roots = [u for u in node_ids if in_deg[u] == 0] if (directed and is_tree) else []

    # Regularity & degree of regularity
    if n == 0:
        is_regular = False
        regularity_degree: Optional[int] = None
    elif directed:
        in_vals = {d["in_degree"] for d in node_degrees}
        out_vals = {d["out_degree"] for d in node_degrees}
        is_regular = len(in_vals) == 1 and len(out_vals) == 1 and in_vals == out_vals
        regularity_degree = node_degrees[0]["out_degree"] if is_regular else None
    else:
        deg_vals = {d["degree"] for d in node_degrees}
        is_regular = len(deg_vals) == 1
        regularity_degree = node_degrees[0]["degree"] if is_regular else None

    # Planarity (loops & parallel edges do not affect planarity)
    is_planar = bool(nx.check_planarity(G_undir_no_loops)[0]) if n > 0 else True

    # Eulerian
    is_eulerian = (n > 0) and nx.is_eulerian(MG)

    # Density
    density = round(float(nx.density(G)), 3) if n > 1 else 0.0

    # Diameter (unweighted hop diameter)
    diameter: Optional[int] = None
    if n == 1:
        diameter = 0
    elif n > 1:
        if directed and is_strongly_connected:
            diameter = int(nx.diameter(G))
        elif (not directed) and is_connected:
            diameter = int(nx.diameter(G))

    # Exact spanning tree count via Kirchhoff's Matrix-Tree theorem + Bareiss
    spanning_tree_count: Optional[int] = None
    if (not directed) and is_simple and is_connected and 1 <= n <= 25:
        spanning_tree_count = _count_spanning_trees(G, node_ids)

    # BST validation
    is_bst, bst_message, _bst_root, _bst_l, _bst_r, _bst_mode = _analyze_bst(nodes, valid_edges, directed)

    # Negative cycle detection
    has_negative_cycle, negative_cycle = _detect_negative_cycle(node_ids, valid_edges, directed, weighted)

    # Adjacency matrix (backward-compatible format)
    adj_matrix: list[list[int | float]] = []
    for u in node_ids:
        row: list[int | float] = []
        for v in node_ids:
            if G.has_edge(u, v):
                val = _clean_num(G[u][v]["weight"]) if weighted else 1
                row.append(val if val is not None else 1)
            else:
                row.append(0)
        adj_matrix.append(row)

    # Distance matrix (all-pairs shortest paths)
    distance_matrix: Optional[dict[str, Any]]
    has_negative_weight = weighted and any(
        e.weight is not None and e.weight < 0 for e in valid_edges
    )
    apsp: Optional[dict[str, dict[str, float]]] = None
    if has_negative_cycle:
        distance_matrix = None
    else:
        try:
            if has_negative_weight:
                apsp = {u: dict(d) for u, d in nx.all_pairs_bellman_ford_path_length(G, weight="weight")}
            elif weighted:
                apsp = {u: dict(d) for u, d in nx.all_pairs_dijkstra_path_length(G, weight="weight")}
            else:
                apsp = {u: dict(d) for u, d in nx.all_pairs_shortest_path_length(G)}

            dist_rows: list[list[Optional[int | float]]] = []
            for u in node_ids:
                u_dists = apsp.get(u, {})
                dist_rows.append([_clean_num(u_dists[v]) if v in u_dists else None for v in node_ids])
            distance_matrix = {"labels": node_ids, "matrix": dist_rows}
        except nx.NetworkXUnbounded:
            distance_matrix = None
            has_negative_cycle = True

    # Per-node details (U-, U+, U, H-, H+, H, degrees, reachability, min/max incident edges)
    sorted_valid_edges = sorted(valid_edges, key=lambda e: (_natural_sort_key(_edge_display_name(e)), e.id))
    in_edges_map: dict[str, list[dict[str, Any]]] = {u: [] for u in node_ids}
    out_edges_map: dict[str, list[dict[str, Any]]] = {u: [] for u in node_ids}
    inc_edges_map: dict[str, list[dict[str, Any]]] = {u: [] for u in node_ids}

    for e in sorted_valid_edges:
        ed = _edge_to_dict(e, weighted)
        if directed:
            out_edges_map[e.source].append(ed)
            in_edges_map[e.target].append(ed)
            inc_edges_map[e.source].append(ed)
            if e.target != e.source:
                inc_edges_map[e.target].append(ed)
        else:
            inc_edges_map[e.source].append(ed)
            in_edges_map[e.source].append(ed)
            out_edges_map[e.source].append(ed)
            if e.target != e.source:
                inc_edges_map[e.target].append(ed)
                in_edges_map[e.target].append(ed)
                out_edges_map[e.target].append(ed)

    node_details: dict[str, dict[str, Any]] = {}
    for u in node_ids:
        if directed:
            preds = sorted(set(MG.predecessors(u)))  # type: ignore[union-attr]
            succs = sorted(set(MG.successors(u)))  # type: ignore[union-attr]
            nbrs = sorted(set(preds) | set(succs))
        else:
            nbrs = sorted(set(MG.neighbors(u)))
            preds = list(nbrs)
            succs = list(nbrs)

        reachable = sorted(nx.single_source_shortest_path_length(G, u).keys())
        inc_list = inc_edges_map[u]
        weighted_inc = [ed for ed in inc_list if ed["weight"] is not None] if weighted else []
        max_inc = max(weighted_inc, key=lambda ed: float(ed["weight"])) if weighted_inc else None
        min_inc = min(weighted_inc, key=lambda ed: float(ed["weight"])) if weighted_inc else None

        node_details[u] = {
            "id": u,
            "predecessors": preds,
            "successors": succs,
            "neighbors": nbrs,
            "in_edges": in_edges_map[u],
            "out_edges": out_edges_map[u],
            "incident_edges": inc_list,
            "in_degree": in_deg[u],
            "out_degree": out_deg[u],
            "degree": total_deg[u],
            "reachable": reachable,
            "max_incident_edge": max_inc,
            "min_incident_edge": min_inc,
        }

    # Global extremes
    def _extreme_nodes(values: dict[str, int], pick_max: bool) -> Optional[dict[str, Any]]:
        if not values:
            return None
        target_val = max(values.values()) if pick_max else min(values.values())
        return {
            "value": target_val,
            "nodes": [u for u in node_ids if values[u] == target_val],
        }

    deg_vals_map = {u: total_deg[u] for u in node_ids}
    if directed:
        succ_count_map = {u: len(node_details[u]["successors"]) for u in node_ids}
        pred_count_map = {u: len(node_details[u]["predecessors"]) for u in node_ids}
        max_successors = _extreme_nodes(succ_count_map, True)
        min_successors = _extreme_nodes(succ_count_map, False)
        max_predecessors = _extreme_nodes(pred_count_map, True)
        min_predecessors = _extreme_nodes(pred_count_map, False)
    else:
        nbr_count_map = {u: len(node_details[u]["neighbors"]) for u in node_ids}
        max_successors = _extreme_nodes(nbr_count_map, True)
        min_successors = _extreme_nodes(nbr_count_map, False)
        max_predecessors = None
        min_predecessors = None

    max_degree = _extreme_nodes(deg_vals_map, True)
    min_degree = _extreme_nodes(deg_vals_map, False)

    weighted_valid = [e for e in sorted_valid_edges if weighted and e.weight is not None]
    if weighted_valid:
        max_w = max(float(e.weight) for e in weighted_valid if e.weight is not None)
        min_w = min(float(e.weight) for e in weighted_valid if e.weight is not None)
        max_weight_edges = {
            "value": _clean_num(max_w),
            "edges": [_edge_to_dict(e, weighted) for e in weighted_valid if e.weight is not None and abs(float(e.weight) - max_w) < 1e-9],
        }
        min_weight_edges = {
            "value": _clean_num(min_w),
            "edges": [_edge_to_dict(e, weighted) for e in weighted_valid if e.weight is not None and abs(float(e.weight) - min_w) < 1e-9],
        }
    else:
        max_weight_edges = {"value": None, "edges": []}
        min_weight_edges = {"value": None, "edges": []}

    # Global shortest non-self paths across all pairs (capped at 10, safe for n > 40)
    global_shortest_paths: dict[str, Any] = {"distance": None, "paths": []}
    if apsp is not None and not has_negative_cycle and n >= 2:
        min_pair_dist: Optional[float] = None
        best_pairs: list[tuple[str, str]] = []
        for i, u in enumerate(node_ids):
            u_dists = apsp.get(u, {})
            j_start = 0 if directed else i + 1
            for j in range(j_start, n):
                if i == j:
                    continue
                v = node_ids[j]
                if v not in u_dists:
                    continue
                d_val = float(u_dists[v])
                if min_pair_dist is None or d_val < min_pair_dist - 1e-9:
                    min_pair_dist = d_val
                    best_pairs = [(u, v)]
                elif abs(d_val - min_pair_dist) < 1e-9:
                    if len(best_pairs) < 50:
                        best_pairs.append((u, v))

        if min_pair_dist is not None:
            collected_paths: list[list[str]] = []
            if n <= 40:
                for u, v in best_pairs:
                    if len(collected_paths) >= 10:
                        break
                    try:
                        if has_negative_weight:
                            p = nx.bellman_ford_path(G, u, v, weight="weight")
                            collected_paths.append(list(p))
                        else:
                            w_arg = "weight" if weighted else None
                            for p in nx.all_shortest_paths(G, u, v, weight=w_arg):
                                collected_paths.append(list(p))
                                if len(collected_paths) >= 10:
                                    break
                    except (nx.NetworkXNoPath, nx.NetworkXUnbounded):
                        continue
            else:
                for u, v in best_pairs[:10]:
                    try:
                        if has_negative_weight:
                            p = nx.bellman_ford_path(G, u, v, weight="weight")
                        else:
                            w_arg = "weight" if weighted else None
                            p = nx.shortest_path(G, u, v, weight=w_arg)
                        collected_paths.append(list(p))
                    except (nx.NetworkXNoPath, nx.NetworkXUnbounded):
                        continue

            global_shortest_paths = {
                "distance": _clean_num(min_pair_dist),
                "paths": collected_paths[:10],
            }

    global_longest_path_dag = _compute_global_longest_path_dag(
        node_ids, valid_edges, directed, weighted, is_acyclic
    )

    extremes: dict[str, Any] = {
        "max_successors": max_successors,
        "min_successors": min_successors,
        "max_predecessors": max_predecessors,
        "min_predecessors": min_predecessors,
        "max_degree": max_degree,
        "min_degree": min_degree,
        "max_weight_edges": max_weight_edges,
        "min_weight_edges": min_weight_edges,
        "global_shortest_paths": global_shortest_paths,
        "global_longest_path_dag": global_longest_path_dag,
    }

    return {
        "node_count": n,
        "edge_count": m,
        "directed": directed,
        "weighted": weighted,
        "is_connected": is_connected,
        "is_strongly_connected": is_strongly_connected,
        "connectivity_label": connectivity_label,
        "is_simple": is_simple,
        "is_prosty": is_prosty,
        "is_jednoduchy": is_jednoduchy,
        "is_finite": True,
        "has_loops": has_loops,
        "loop_count": loop_count,
        "loops": loops,
        "has_multiedges": has_multiedges,
        "multiedge_count": multiedge_count,
        "is_acyclic": is_acyclic,
        "is_tree": is_tree,
        "tree_roots": tree_roots,
        "is_bst": is_bst,
        "bst_message": bst_message,
        "has_negative_cycle": has_negative_cycle,
        "negative_cycle": negative_cycle,
        "is_bipartite": is_bipartite,
        "is_complete": is_complete,
        "is_regular": is_regular,
        "regularity_degree": regularity_degree,
        "is_planar": is_planar,
        "is_eulerian": is_eulerian,
        "density": density,
        "diameter": diameter,
        "spanning_tree_count": spanning_tree_count,
        "node_degrees": node_degrees,
        "node_details": node_details,
        "extremes": extremes,
        "adjacency_matrix": {"labels": node_ids, "matrix": adj_matrix},
        "distance_matrix": distance_matrix,
    }


# ---------------------------------------------------------------------------
# Complete Matrix Engine (zero numpy, pure Python)
# ---------------------------------------------------------------------------

def _run_floyd_warshall_core(
    node_ids: list[str],
    valid_edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
) -> tuple[
    list[list[float]],
    list[list[Optional[str]]],
    list[list[Optional[str]]],
    bool,
    list[str],
]:
    """Run Floyd-Warshall returning (dist, pred, pred_edge, has_neg_cycle, neg_nodes)."""
    n = len(node_ids)
    idx = {u: i for i, u in enumerate(node_ids)}
    dist: list[list[float]] = [[math.inf] * n for _ in range(n)]
    pred: list[list[Optional[str]]] = [[None] * n for _ in range(n)]
    pred_edge: list[list[Optional[str]]] = [[None] * n for _ in range(n)]

    for i in range(n):
        dist[i][i] = 0.0

    for e in valid_edges:
        i = idx[e.source]
        j = idx[e.target]
        w = _edge_weight(e, weighted)
        if w < dist[i][j]:
            dist[i][j] = w
            if i != j:
                pred[i][j] = e.source
                pred_edge[i][j] = e.id
        if not directed and i != j and w < dist[j][i]:
            dist[j][i] = w
            pred[j][i] = e.target
            pred_edge[j][i] = e.id

    for k in range(n):
        dk = dist[k]
        pk = pred[k]
        pek = pred_edge[k]
        for i in range(n):
            dik = dist[i][k]
            if math.isinf(dik):
                continue
            di = dist[i]
            pi = pred[i]
            pei = pred_edge[i]
            for j in range(n):
                dkj = dk[j]
                if math.isinf(dkj):
                    continue
                cand = dik + dkj
                if cand < di[j] - 1e-12:
                    di[j] = cand
                    pi[j] = pk[j]
                    pei[j] = pek[j]

    neg_nodes = [node_ids[i] for i in range(n) if dist[i][i] < -1e-9]
    return dist, pred, pred_edge, bool(neg_nodes), neg_nodes


def _compute_matrix_stats(
    matrix: list[list[Any]],
    row_labels: list[str],
    col_labels: list[str],
    matrix_type: str,
) -> dict[str, Any]:
    """Compute comprehensive cell statistics for any matrix (numeric, symbolic, or rectangular)."""
    rows = len(matrix)
    cols = len(matrix[0]) if rows > 0 else len(col_labels)
    is_square = rows == cols
    is_symbolic = matrix_type in ("sign", "predecessor", "direct_predecessor")
    zeros = 0
    ones = 0
    nonzero = 0
    positive = 0
    negative = 0
    plus_count = 0
    minus_count = 0
    defined_count = 0
    empty_count = 0
    unreachable_count = 0

    for r in range(rows):
        for c in range(cols):
            val = matrix[r][c]
            if val is None:
                unreachable_count += 1
                continue
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                if abs(val) < 1e-9:
                    zeros += 1
                else:
                    nonzero += 1
                    if abs(val - 1.0) < 1e-9:
                        ones += 1
                    if val > 0:
                        positive += 1
                    elif val < 0:
                        negative += 1
            elif isinstance(val, str):
                if matrix_type == "sign":
                    if val == "+":
                        plus_count += 1
                        positive += 1
                        nonzero += 1
                    elif val == "-":
                        minus_count += 1
                        negative += 1
                elif matrix_type in ("predecessor", "direct_predecessor"):
                    if val == "-":
                        empty_count += 1
                    else:
                        defined_count += 1
                        nonzero += 1
                elif val == "-":
                    empty_count += 1
                else:
                    nonzero += 1

    diag_zeros: Optional[int] = None
    diag_ones: Optional[int] = None
    if is_square and not is_symbolic:
        diag_zeros = 0
        diag_ones = 0
        for i in range(rows):
            val = matrix[i][i]
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                if abs(val) < 1e-9:
                    diag_zeros += 1
                elif abs(val - 1.0) < 1e-9:
                    diag_ones += 1

    def _is_numeric_zero(v: Any) -> bool:
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return abs(v) < 1e-9
        return False

    if is_symbolic:
        zero_rows: list[str] = []
        zero_cols: list[str] = []
    else:
        zero_rows = [
            row_labels[r]
            for r in range(rows)
            if cols > 0 and all(_is_numeric_zero(matrix[r][c]) for c in range(cols))
        ]
        zero_cols = [
            col_labels[c]
            for c in range(cols)
            if rows > 0 and all(_is_numeric_zero(matrix[r][c]) for r in range(rows))
        ]

    stats: dict[str, Any] = {
        "rows": rows,
        "cols": cols,
        "is_square": is_square,
        "is_symbolic": is_symbolic,
        "zeros": zeros,
        "ones": ones,
        "nonzero": nonzero,
        "positive": positive,
        "negative": negative,
        "diag_zeros": diag_zeros,
        "diag_ones": diag_ones,
        "zero_rows": zero_rows,
        "zero_cols": zero_cols,
    }
    if matrix_type == "sign":
        stats["plus_count"] = plus_count
        stats["minus_count"] = minus_count
    elif matrix_type in ("predecessor", "direct_predecessor"):
        stats["defined_count"] = defined_count
        stats["empty_count"] = empty_count
    elif matrix_type in ("distance", "direct_distance"):
        stats["unreachable_count"] = unreachable_count
    return stats


def compute_matrix(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    matrix_type: str = "adjacency_binary",
    power: int = 3,
    row: Optional[str] = None,
    col: Optional[str] = None,
    search_value: Optional[str] = None,
    min_walks: Optional[int] = None,
) -> dict[str, Any]:
    """Compute any of the 10 MENDELU graph matrices in pure Python with stats & queries."""
    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)
    valid_edges = [e for e in edges if e.source in node_set and e.target in node_set]
    n = len(node_ids)
    idx = {u: i for i, u in enumerate(node_ids)}

    row_labels: list[str] = list(node_ids)
    col_labels: list[str] = list(node_ids)
    matrix: list[list[Any]] = []
    note: Optional[str] = None
    has_neg_cycle = False
    clamped_power: Optional[int] = None

    titles = {
        "adjacency_binary": "Matice sousednosti (binární / násobnosti)",
        "adjacency_weighted": "Matice sousednosti (ohodnocená)",
        "adjacency_power": f"Mocnina matice sousednosti A^{max(1, min(10, int(power)))}",
        "sign": "Znaménková matice (+/-)",
        "incidence": "Matice incidence",
        "direct_distance": "Matice přímých vzdáleností D⁽⁰⁾",
        "direct_predecessor": "Matice přímých předchůdců P⁽⁰⁾",
        "distance": "Matice nejkratších vzdáleností (Floyd–Warshall)",
        "predecessor": "Matice předchůdců (Floyd–Warshall)",
        "laplacian": "Laplaceova matice L = D − A",
    }

    if matrix_type not in titles:
        raise ValueError(f"Neznámý typ matice: '{matrix_type}'.")

    if matrix_type == "adjacency_binary":
        matrix = _build_binary_adj_matrix(node_ids, valid_edges, directed)

    elif matrix_type == "adjacency_weighted":
        G = build_nx_graph(nodes, valid_edges, directed, weighted)
        for u in node_ids:
            r_vals: list[Any] = []
            for v in node_ids:
                if G.has_edge(u, v):
                    val = _clean_num(G[u][v]["weight"]) if weighted else 1
                    r_vals.append(val if val is not None else 1)
                else:
                    r_vals.append(0)
            matrix.append(r_vals)

    elif matrix_type == "adjacency_power":
        clamped_power = max(1, min(10, int(power)))
        base_adj = _build_binary_adj_matrix(node_ids, valid_edges, directed)
        matrix = _matpow_int(base_adj, clamped_power)

    elif matrix_type == "sign":
        base_adj = _build_binary_adj_matrix(node_ids, valid_edges, directed)
        matrix = [["+" if base_adj[i][j] > 0 else "-" for j in range(n)] for i in range(n)]

    elif matrix_type == "incidence":
        sorted_edges = sorted(
            valid_edges,
            key=lambda e: (_natural_sort_key(_edge_display_name(e)), e.id),
        )
        col_labels = [_edge_display_name(e) for e in sorted_edges]
        m = len(sorted_edges)
        matrix = [[0] * m for _ in range(n)]
        for c_idx, e in enumerate(sorted_edges):
            si = idx[e.source]
            ti = idx[e.target]
            if directed:
                if si == ti:
                    matrix[si][c_idx] = "±1"
                else:
                    matrix[si][c_idx] = -1
                    matrix[ti][c_idx] = 1
            else:
                if si == ti:
                    matrix[si][c_idx] = 2
                else:
                    matrix[si][c_idx] = 1
                    matrix[ti][c_idx] = 1

    elif matrix_type == "direct_distance":
        raw_d: list[list[Optional[float]]] = [[None] * n for _ in range(n)]
        for i in range(n):
            raw_d[i][i] = 0.0
        for e in valid_edges:
            i = idx[e.source]
            j = idx[e.target]
            w = _edge_weight(e, weighted)
            if i != j:
                if raw_d[i][j] is None or w < raw_d[i][j]:  # type: ignore[operator]
                    raw_d[i][j] = w
                if not directed and (raw_d[j][i] is None or w < raw_d[j][i]):  # type: ignore[operator]
                    raw_d[j][i] = w
        matrix = [[_clean_num(raw_d[i][j]) for j in range(n)] for i in range(n)]

    elif matrix_type == "direct_predecessor":
        matrix = [["-"] * n for _ in range(n)]
        for e in valid_edges:
            i = idx[e.source]
            j = idx[e.target]
            if i != j:
                matrix[i][j] = e.source
                if not directed:
                    matrix[j][i] = e.target

    elif matrix_type == "distance":
        dist, _pred, _pe, has_neg_cycle, neg_nodes = _run_floyd_warshall_core(
            node_ids, valid_edges, directed, weighted
        )
        if has_neg_cycle:
            note = (
                f"Graf obsahuje záporný cyklus (uzly: {', '.join(neg_nodes)}) – "
                "matice nejkratších vzdáleností není jednoznačně definována."
            )
            matrix = [[None] * n for _ in range(n)]
        else:
            matrix = [[_clean_num(dist[i][j]) for j in range(n)] for i in range(n)]

    elif matrix_type == "predecessor":
        _dist, pred, _pe, has_neg_cycle, neg_nodes = _run_floyd_warshall_core(
            node_ids, valid_edges, directed, weighted
        )
        if has_neg_cycle:
            note = (
                f"Graf obsahuje záporný cyklus (uzly: {', '.join(neg_nodes)}) – "
                "matice předchůdců není definována."
            )
            matrix = [["-"] * n for _ in range(n)]
        else:
            matrix = [
                [pred[i][j] if (i != j and pred[i][j] is not None) else "-" for j in range(n)]
                for i in range(n)
            ]

    elif matrix_type == "laplacian":
        if directed:
            note = "Laplaceova matice L = D − A je definována pro neorientované grafy – vypočtena pro podkladový neorientovaný graf."
        undir_adj = _build_binary_adj_matrix(node_ids, valid_edges, directed=False)
        matrix = [[0] * n for _ in range(n)]
        for i in range(n):
            deg_no_loops = 0
            for j in range(n):
                if i != j:
                    deg_no_loops += undir_adj[i][j]
                    matrix[i][j] = -undir_adj[i][j]
            matrix[i][i] = deg_no_loops

    stats = _compute_matrix_stats(matrix, row_labels, col_labels, matrix_type)

    # Cell lookup
    cell_lookup: Optional[dict[str, Any]] = None
    if row is not None and col is not None and row != "" and col != "":
        r_idx = row_labels.index(row) if row in row_labels else -1
        c_idx = col_labels.index(col) if col in col_labels else -1
        if r_idx >= 0 and c_idx >= 0:
            cell_lookup = {
                "row": row,
                "col": col,
                "value": matrix[r_idx][c_idx],
                "found": True,
            }
        else:
            cell_lookup = {
                "row": row,
                "col": col,
                "value": None,
                "found": False,
            }

    # Search value across all cells (capped at 50 entries, accurate total count)
    search_matches: Optional[dict[str, Any]] = None
    if search_value is not None and str(search_value).strip() != "":
        sv = str(search_value).strip()
        sv_lower = sv.lower()
        sv_num = _try_parse_float(sv)
        is_inf_query = sv_lower in {"inf", "∞", "none", "null"}
        total_matches = 0
        matched_cells: list[dict[str, Any]] = []
        for r_idx in range(len(matrix)):
            for c_idx in range(len(matrix[r_idx])):
                cell = matrix[r_idx][c_idx]
                matched = False
                if is_inf_query:
                    matched = cell is None
                elif sv_num is not None and isinstance(cell, (int, float)) and not isinstance(cell, bool):
                    matched = abs(float(cell) - sv_num) < 1e-9
                elif cell is not None and str(cell) == sv:
                    matched = True

                if matched:
                    total_matches += 1
                    if len(matched_cells) < 50:
                        matched_cells.append(
                            {
                                "row": row_labels[r_idx],
                                "col": col_labels[c_idx],
                                "value": cell,
                            }
                        )
        search_matches = {
            "value": sv,
            "count": total_matches,
            "matches": matched_cells,
            "truncated": total_matches > 50,
        }

    # Minimum walk threshold on A^k
    min_walks_nodes: Optional[list[dict[str, Any]]] = None
    if matrix_type == "adjacency_power" and min_walks is not None:
        min_walks_nodes = []
        for i, u in enumerate(row_labels):
            out_w = sum(int(matrix[i][j]) for j in range(n))
            in_w = sum(int(matrix[j][i]) for j in range(n))
            if in_w >= min_walks or out_w >= min_walks:
                min_walks_nodes.append(
                    {
                        "node": u,
                        "out_walks": out_w,
                        "in_walks": in_w,
                    }
                )

    return {
        "matrix_type": matrix_type,
        "title": titles[matrix_type],
        "note": note,
        "power": clamped_power,
        "has_negative_cycle": has_neg_cycle,
        "row_labels": row_labels,
        "col_labels": col_labels,
        "labels": row_labels,
        "matrix": matrix,
        "stats": stats,
        "cell_lookup": cell_lookup,
        "search_matches": search_matches,
        "min_walks_nodes": min_walks_nodes,
    }


# ---------------------------------------------------------------------------
# Walks enumeration & element filter queries
# ---------------------------------------------------------------------------

def find_walks(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    source: str,
    target: str,
    length: int = 3,
    max_output: int = 20,
) -> dict[str, Any]:
    """Count exact walks of given length via A^k and enumerate concrete walks via DFS."""
    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)
    if source not in node_set:
        return {
            "valid": False,
            "error": f"Zdrojový uzel '{source}' v grafu neexistuje.",
            "source": source,
            "target": target,
            "length": length,
            "total_count": 0,
            "walks": [],
            "walk_details": [],
            "truncated": False,
            "summary": f"Zdrojový uzel '{source}' v grafu neexistuje.",
        }
    if target not in node_set:
        return {
            "valid": False,
            "error": f"Cílový uzel '{target}' v grafu neexistuje.",
            "source": source,
            "target": target,
            "length": length,
            "total_count": 0,
            "walks": [],
            "walk_details": [],
            "truncated": False,
            "summary": f"Cílový uzel '{target}' v grafu neexistuje.",
        }
    if length < 1:
        return {
            "valid": False,
            "error": "Délka sledu musí být kladné celé číslo (≥ 1).",
            "source": source,
            "target": target,
            "length": length,
            "total_count": 0,
            "walks": [],
            "walk_details": [],
            "truncated": False,
            "summary": "Délka sledu musí být alespoň 1.",
        }

    valid_edges = [e for e in edges if e.source in node_set and e.target in node_set]
    idx = {u: i for i, u in enumerate(node_ids)}
    adj_mat = _build_binary_adj_matrix(node_ids, valid_edges, directed)
    adj_pow = _matpow_int(adj_mat, length)
    total_count = int(adj_pow[idx[source]][idx[target]])

    # Build adjacency list matching exact edge multiplicity in adj_mat
    adj_list: dict[str, list[tuple[str, str]]] = {u: [] for u in node_ids}
    for e in valid_edges:
        adj_list[e.source].append((e.target, e.id))
        if not directed and e.source != e.target:
            adj_list[e.target].append((e.source, e.id))
    for u in node_ids:
        adj_list[u].sort(key=lambda item: (item[0], _natural_sort_key(item[1])))

    # Precompute reachability powers (A^1 .. A^(length-1)) to prune dead branches during DFS
    walks: list[list[str]] = []
    walk_details: list[dict[str, Any]] = []
    cap = max(1, int(max_output))

    if total_count > 0:
        powers_to_target: list[set[str]] = []
        # powers_to_target[rem] = nodes that can reach `target` in exactly `rem` steps
        reach: set[str] = {target}
        powers_to_target.append(reach)
        # Build reverse adjacency for fast backward pruning
        rev_adj: dict[str, set[str]] = {u: set() for u in node_ids}
        for u in node_ids:
            for v, _eid in adj_list[u]:
                rev_adj[v].add(u)
        for _step in range(1, length + 1):
            prev_reach: set[str] = set()
            for v in reach:
                prev_reach.update(rev_adj[v])
            reach = prev_reach
            powers_to_target.append(reach)

        cur_nodes: list[str] = [source]
        cur_edges: list[str] = []

        def _dfs(u: str, remaining: int) -> None:
            if len(walks) >= cap:
                return
            if remaining == 0:
                if u == target:
                    walks.append(list(cur_nodes))
                    walk_details.append(
                        {
                            "nodes": list(cur_nodes),
                            "edges": list(cur_edges),
                            "label": " → ".join(cur_nodes),
                        }
                    )
                return
            allowed_next = powers_to_target[remaining - 1]
            for v, eid in adj_list[u]:
                if v not in allowed_next:
                    continue
                cur_nodes.append(v)
                cur_edges.append(eid)
                _dfs(v, remaining - 1)
                cur_edges.pop()
                cur_nodes.pop()
                if len(walks) >= cap:
                    return

        _dfs(source, length)

    truncated = total_count > len(walks)
    if total_count == 0:
        summary = f"Mezi uzly {source} a {target} neexistuje žádný sled délky {length}."
    elif truncated:
        summary = (
            f"Mezi uzly {source} a {target} existuje celkem {total_count} sledů délky {length} "
            f"(zobrazeno prvních {len(walks)})."
        )
    else:
        summary = f"Mezi uzly {source} a {target} existuje přesně {total_count} sledů délky {length}."

    return {
        "valid": True,
        "error": None,
        "source": source,
        "target": target,
        "length": length,
        "total_count": total_count,
        "walks": walks,
        "walk_details": walk_details,
        "truncated": truncated,
        "summary": summary,
    }


def filter_graph_elements(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    degree_type: Optional[str] = None,
    exact_degree: Optional[int] = None,
    exact_weight: Optional[float] = None,
) -> dict[str, Any]:
    """Filter nodes by exact degree (in/out/total) and/or edges by exact weight."""
    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)
    valid_edges = [e for e in edges if e.source in node_set and e.target in node_set]
    MG = _build_nx_multigraph(nodes, valid_edges, directed, weighted)

    degree_matches: list[dict[str, Any]] = []
    if exact_degree is not None:
        dt = degree_type or "total"
        for u in node_ids:
            if directed:
                d_in = int(MG.in_degree(u))  # type: ignore[union-attr]
                d_out = int(MG.out_degree(u))  # type: ignore[union-attr]
                d_tot = d_in + d_out
            else:
                d_tot = int(MG.degree(u))
                d_in = d_tot
                d_out = d_tot

            val = d_in if dt == "in" else (d_out if dt == "out" else d_tot)
            if val == exact_degree:
                degree_matches.append(
                    {
                        "id": u,
                        "in_degree": d_in,
                        "out_degree": d_out,
                        "degree": d_tot,
                    }
                )

    weight_matches: list[dict[str, Any]] = []
    if exact_weight is not None:
        target_w = float(exact_weight)
        sorted_edges = sorted(
            valid_edges,
            key=lambda e: (_natural_sort_key(_edge_display_name(e)), e.id),
        )
        for e in sorted_edges:
            if e.weight is not None and abs(float(e.weight) - target_w) < 1e-9:
                weight_matches.append(_edge_to_dict(e, weighted=True))

    return {
        "degree_type": degree_type,
        "exact_degree": exact_degree,
        "exact_weight": _clean_num(exact_weight) if exact_weight is not None else None,
        "degree_matches": degree_matches,
        "degree_match_count": len(degree_matches),
        "weight_matches": weight_matches,
        "weight_match_count": len(weight_matches),
    }


# ---------------------------------------------------------------------------
# BST Operations (check, insert, delete)
# ---------------------------------------------------------------------------

def _next_edge_id(used_ids: set[str]) -> str:
    """Allocate the next unused h{k} edge identifier."""
    counter = 1
    while f"h{counter}" in used_ids:
        counter += 1
    eid = f"h{counter}"
    used_ids.add(eid)
    return eid


def _apply_tree_layout(nodes: list[NodeModel], edges: list[EdgeModel], directed: bool) -> list[NodeModel]:
    """Recompute clean tree positions for nodes via tg_codec.compute_initial_layout."""
    if not nodes:
        return []
    positions = compute_initial_layout(nodes, edges, directed, layout_hint="tree")
    updated: list[NodeModel] = []
    for n in nodes:
        x, y = positions.get(n.id, (n.x, n.y))
        updated.append(n.model_copy(update={"x": x, "y": y}))
    return updated


def perform_bst_operation(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    operation: str,
    value: Optional[str] = None,
) -> dict[str, Any]:
    """Perform check, insert, or delete on a directed Binary Search Tree (BST)."""
    op = (operation or "check").strip().lower()
    val = value.strip() if value is not None else ""
    copied_nodes = [n.model_copy() for n in nodes]
    copied_edges = [e.model_copy() for e in edges]

    is_bst, msg, root, left_map, right_map, mode = _analyze_bst(copied_nodes, copied_edges, directed)

    if op == "check":
        return {
            "operation": "check",
            "is_bst": is_bst,
            "message": msg,
            "root": root,
            "nodes": copied_nodes,
            "edges": copied_edges,
            "directed": directed,
        }

    if op == "insert":
        if not val:
            return {
                "operation": "insert",
                "is_bst": is_bst,
                "message": "Zadejte hodnotu uzlu pro vložení do BST.",
                "root": root,
                "nodes": copied_nodes,
                "edges": copied_edges,
                "directed": directed,
            }

        # Inserting into an empty graph creates the root node
        if not copied_nodes:
            new_nodes = _apply_tree_layout([NodeModel(id=val, label=val)], [], True)
            return {
                "operation": "insert",
                "is_bst": True,
                "message": f"Vytvořen kořen nového BST: {val}.",
                "root": val,
                "nodes": new_nodes,
                "edges": [],
                "directed": True,
            }

        if not is_bst or root is None:
            return {
                "operation": "insert",
                "is_bst": False,
                "message": f"Vložení nelze provést – aktuální graf není platný BST: {msg}",
                "root": root,
                "nodes": copied_nodes,
                "edges": copied_edges,
                "directed": directed,
            }

        if mode == "numeric" and _try_parse_float(val) is None:
            return {
                "operation": "insert",
                "is_bst": True,
                "message": f"Aktuální BST používá číselné klíče – vkládaná hodnota '{val}' není platné číslo.",
                "root": root,
                "nodes": copied_nodes,
                "edges": copied_edges,
                "directed": True,
            }

        new_key = _bst_key(val, mode)
        for existing in copied_nodes:
            if existing.id == val or _bst_key(existing.id, mode) == new_key:
                return {
                    "operation": "insert",
                    "is_bst": True,
                    "message": f"Uzel s klíčem '{val}' již ve stromu existuje.",
                    "root": root,
                    "nodes": copied_nodes,
                    "edges": copied_edges,
                    "directed": True,
                }

        curr: str = root
        side = "levý"
        while True:
            ck = _bst_key(curr, mode)
            if new_key < ck:  # type: ignore[operator]
                nxt = left_map.get(curr)
                if nxt is None:
                    side = "levý"
                    break
                curr = nxt
            else:
                nxt = right_map.get(curr)
                if nxt is None:
                    side = "pravý"
                    break
                curr = nxt

        used_edge_ids = {e.id for e in copied_edges}
        new_eid = _next_edge_id(used_edge_ids)
        new_nodes = copied_nodes + [NodeModel(id=val, label=val)]
        new_edges = copied_edges + [
            EdgeModel(id=new_eid, source=curr, target=val, weight=None, label=new_eid)
        ]
        new_nodes = _apply_tree_layout(new_nodes, new_edges, True)
        return {
            "operation": "insert",
            "is_bst": True,
            "message": f"Uzel {val} byl vložen jako {side} potomek uzlu {curr}.",
            "root": root,
            "nodes": new_nodes,
            "edges": new_edges,
            "directed": True,
        }

    if op == "delete":
        if not val:
            return {
                "operation": "delete",
                "is_bst": is_bst,
                "message": "Zadejte hodnotu uzlu pro odstranění z BST.",
                "root": root,
                "nodes": copied_nodes,
                "edges": copied_edges,
                "directed": directed,
            }

        if not is_bst or root is None:
            return {
                "operation": "delete",
                "is_bst": False,
                "message": f"Odstranění nelze provést – aktuální graf není platný BST: {msg}",
                "root": root,
                "nodes": copied_nodes,
                "edges": copied_edges,
                "directed": directed,
            }

        # Match node ID directly or by numeric key value
        target_id: Optional[str] = None
        for n in copied_nodes:
            if n.id == val:
                target_id = n.id
                break
        if target_id is None and mode == "numeric":
            val_num = _try_parse_float(val)
            if val_num is not None:
                for n in copied_nodes:
                    n_num = _try_parse_float(n.id)
                    if n_num is not None and abs(n_num - val_num) < 1e-9:
                        target_id = n.id
                        break

        if target_id is None:
            return {
                "operation": "delete",
                "is_bst": True,
                "message": f"Uzel '{val}' nebyl v BST nalezen.",
                "root": root,
                "nodes": copied_nodes,
                "edges": copied_edges,
                "directed": True,
            }

        parent_map: dict[str, Optional[str]] = {root: None}
        for u in left_map:
            if left_map[u] is not None:
                parent_map[left_map[u]] = u  # type: ignore[index]
            if right_map[u] is not None:
                parent_map[right_map[u]] = u  # type: ignore[index]

        new_root: Optional[str] = root
        parent_of_target = parent_map.get(target_id)
        left_child = left_map.get(target_id)
        right_child = right_map.get(target_id)

        def _replace_child(parent: Optional[str], old_child: str, replacement: Optional[str]) -> None:
            nonlocal new_root
            if parent is None:
                new_root = replacement
            elif left_map.get(parent) == old_child:
                left_map[parent] = replacement
            elif right_map.get(parent) == old_child:
                right_map[parent] = replacement

        if left_child is None and right_child is None:
            # Case 1: leaf
            _replace_child(parent_of_target, target_id, None)
            del_note = f"Uzel {target_id} (list) byl odstraněn z BST."
        elif left_child is None or right_child is None:
            # Case 2: single child
            sole_child = left_child if left_child is not None else right_child
            _replace_child(parent_of_target, target_id, sole_child)
            del_note = f"Uzel {target_id} (1 potomek) byl odstraněn a nahrazen uzlem {sole_child}."
        else:
            # Case 3: two children -> replace with inorder successor (min of right subtree)
            succ = right_child
            while left_map.get(succ) is not None:
                succ = left_map[succ]  # type: ignore[assignment]
            succ_parent = parent_map.get(succ)
            succ_right = right_map.get(succ)

            if succ_parent == target_id:
                left_map[succ] = left_child
            else:
                if succ_parent is not None:
                    left_map[succ_parent] = succ_right
                left_map[succ] = left_child
                right_map[succ] = right_child

            _replace_child(parent_of_target, target_id, succ)
            del_note = f"Uzel {target_id} (2 potomci) byl odstraněn a nahrazen inorder následníkem {succ}."

        left_map.pop(target_id, None)
        right_map.pop(target_id, None)

        new_nodes = [n for n in copied_nodes if n.id != target_id]
        existing_edges_by_pair: dict[tuple[str, str], EdgeModel] = {
            (e.source, e.target): e for e in copied_edges
        }
        used_edge_ids = {e.id for e in copied_edges}
        new_edges: list[EdgeModel] = []

        if new_root is not None:
            # Rebuild edges in BFS order from new_root so edge ordering stays clean
            q: deque[str] = deque([new_root])
            while q:
                u = q.popleft()
                for child in (left_map.get(u), right_map.get(u)):
                    if child is None:
                        continue
                    q.append(child)
                    prev_edge = existing_edges_by_pair.get((u, child))
                    if prev_edge is not None:
                        new_edges.append(prev_edge.model_copy())
                    else:
                        eid = _next_edge_id(used_edge_ids)
                        new_edges.append(
                            EdgeModel(id=eid, source=u, target=child, weight=None, label=eid)
                        )

        new_nodes = _apply_tree_layout(new_nodes, new_edges, True)
        if not new_nodes:
            return {
                "operation": "delete",
                "is_bst": False,
                "message": f"Uzel {target_id} byl odstraněn – strom je nyní prázdný.",
                "root": None,
                "nodes": [],
                "edges": [],
                "directed": True,
            }

        return {
            "operation": "delete",
            "is_bst": True,
            "message": del_note,
            "root": new_root,
            "nodes": new_nodes,
            "edges": new_edges,
            "directed": True,
        }

    return {
        "operation": op,
        "is_bst": is_bst,
        "message": f"Neznámá BST operace: '{operation}'. Podporovány jsou check, insert, delete.",
        "root": root,
        "nodes": copied_nodes,
        "edges": copied_edges,
        "directed": directed,
    }


# ---------------------------------------------------------------------------
# Step builder helper
# ---------------------------------------------------------------------------

def _make_step(
    step_num: int,
    title: str,
    description: str,
    active_nodes: Optional[list[str]] = None,
    visited_nodes: Optional[list[str]] = None,
    active_edges: Optional[list[str]] = None,
    accepted_edges: Optional[list[str]] = None,
    rejected_edges: Optional[list[str]] = None,
) -> dict[str, Any]:
    return {
        "step": step_num,
        "title": title,
        "description": description,
        "active_nodes": list(active_nodes or []),
        "visited_nodes": list(visited_nodes or []),
        "active_edges": list(active_edges or []),
        "accepted_edges": list(accepted_edges or []),
        "rejected_edges": list(rejected_edges or []),
    }


def _error_response(
    algorithm: str,
    name: str,
    error: str,
    summary: Optional[str] = None,
    table: Optional[dict[str, Any]] = None,
    steps: Optional[list[dict[str, Any]]] = None,
    result: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    return {
        "algorithm": algorithm,
        "name": name,
        "valid": False,
        "error": error,
        "summary": summary or error,
        "result": result or {},
        "table": table or {"headers": [], "rows": []},
        "steps": steps or [],
    }


def _reconstruct_path(
    source: str,
    target: str,
    prev: dict[str, Optional[str]],
    prev_edge: dict[str, Optional[str]],
    max_len: int,
) -> tuple[list[str], list[str]]:
    """Reconstruct node path and edge ID path from predecessor maps."""
    if target != source and prev.get(target) is None:
        return [], []
    path_nodes: list[str] = []
    path_edges: list[str] = []
    curr: Optional[str] = target
    steps = 0
    while curr is not None and steps <= max_len:
        path_nodes.append(curr)
        if curr == source:
            break
        eid = prev_edge.get(curr)
        if eid is not None:
            path_edges.append(eid)
        curr = prev.get(curr)
        steps += 1
    if not path_nodes or path_nodes[-1] != source:
        return [], []
    path_nodes.reverse()
    path_edges.reverse()
    return path_nodes, path_edges


# ---------------------------------------------------------------------------
# Individual algorithm implementations
# ---------------------------------------------------------------------------

def _solve_dijkstra(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    source: str,
    target: str,
) -> dict[str, Any]:
    name = "Dijkstrův algoritmus"
    if weighted and any(e.weight is not None and e.weight < 0 for e in edges):
        return _error_response(
            "dijkstra",
            name,
            "Graf obsahuje zápornou váhu hrany. Dijkstrův algoritmus vyžaduje nezáporné váhy – použijte Bellman–Fordův algoritmus.",
            "Dijkstrův algoritmus nelze použít kvůli záporné váze hrany.",
        )

    G = build_nx_graph(nodes, edges, directed, weighted)
    node_ids = [n.id for n in nodes]
    dist: dict[str, float] = {u: math.inf for u in node_ids}
    prev: dict[str, Optional[str]] = {u: None for u in node_ids}
    prev_edge: dict[str, Optional[str]] = {u: None for u in node_ids}
    dist[source] = 0.0

    settled: list[str] = []
    settled_set: set[str] = set()
    pq: list[tuple[float, str]] = [(0.0, source)]
    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            "Inicializace",
            f"Nastavíme počáteční vzdálenost d({source}) = 0 a pro všechny ostatní uzly ∞.",
            active_nodes=[source],
        )
    ]

    while pq:
        d_u, u = heapq.heappop(pq)
        if u in settled_set:
            continue
        settled_set.add(u)
        settled.append(u)

        spt_edges = [eid for eid in prev_edge.values() if eid is not None]
        relaxed_any = False

        for v in sorted(G.neighbors(u)):
            if v == u:
                continue
            edata = G[u][v]
            w = float(edata["weight"])
            eid = str(edata["id"])
            if v in settled_set:
                continue
            new_dist = d_u + w
            if new_dist < dist[v]:
                relaxed_any = True
                old_str = _fmt_num(dist[v])
                dist[v] = new_dist
                prev[v] = u
                prev_edge[v] = eid
                heapq.heappush(pq, (new_dist, v))
                spt_edges = [e_id for e_id in prev_edge.values() if e_id is not None]
                steps.append(
                    _make_step(
                        len(steps) + 1,
                        f"Relaxace hrany {u} → {v}",
                        f"Z uzlu {u} (d = {_fmt_num(d_u)}) přes hranu {eid} (váha {_fmt_num(w)}) zlepšujeme d({v}): {old_str} → {_fmt_num(new_dist)}.",
                        active_nodes=[u, v],
                        visited_nodes=settled,
                        active_edges=[eid],
                        accepted_edges=spt_edges,
                    )
                )

        if not relaxed_any:
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Uzavření uzlu {u}",
                    f"Uzel {u} s konečnou vzdáleností d({u}) = {_fmt_num(d_u)} je uzavřen (žádný soused nebyl zlepšen).",
                    active_nodes=[u],
                    visited_nodes=settled,
                    accepted_edges=spt_edges,
                )
            )

    path_nodes, path_edges = _reconstruct_path(source, target, prev, prev_edge, len(node_ids))
    reachable = bool(path_nodes)
    target_dist = _clean_num(dist[target]) if reachable else None

    if reachable:
        steps.append(
            _make_step(
                len(steps) + 1,
                "Rekonstrukce nejkratší cesty",
                f"Nejkratší cesta z {source} do {target}: {' → '.join(path_nodes)} (celková délka {target_dist}).",
                active_nodes=path_nodes,
                visited_nodes=settled,
                accepted_edges=path_edges,
            )
        )
        summary = f"Nejkratší cesta z {source} do {target} vede přes {' → '.join(path_nodes)} s celkovou délkou {target_dist}."
    else:
        steps.append(
            _make_step(
                len(steps) + 1,
                "Cílový uzel nedosažitelný",
                f"Ze zdrojového uzlu {source} neexistuje žádná cesta do cílového uzlu {target}.",
                active_nodes=[source, target],
                visited_nodes=settled,
            )
        )
        summary = f"Cílový uzel {target} není ze zdrojového uzlu {source} dosažitelný."

    rows: list[list[Any]] = []
    for v in node_ids:
        p_nodes, _ = _reconstruct_path(source, v, prev, prev_edge, len(node_ids))
        rows.append(
            [
                v,
                _fmt_num(dist[v]),
                prev[v] if prev[v] is not None else "–",
                " → ".join(p_nodes) if p_nodes else "Nedosažitelný",
            ]
        )

    return {
        "algorithm": "dijkstra",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "source": source,
            "target": target,
            "reachable": reachable,
            "distance": target_dist,
            "path": path_nodes,
            "path_edges": path_edges,
            "distances": {v: _clean_num(dist[v]) for v in node_ids},
            "predecessors": prev,
        },
        "table": {
            "headers": ["Uzel", "Vzdálenost d(v)", "Předchůdce p(v)", "Nejkratší cesta"],
            "rows": rows,
        },
        "steps": steps,
    }


def _solve_bellman_ford(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    source: str,
    target: str,
) -> dict[str, Any]:
    name = "Bellman–Fordův algoritmus"
    G = build_nx_graph(nodes, edges, directed, weighted)
    node_ids = [n.id for n in nodes]
    n = len(node_ids)

    # Expand edges into directed relaxation arcs
    arcs: list[tuple[str, str, float, str]] = []
    for u, v, data in G.edges(data=True):
        w = float(data["weight"])
        eid = str(data["id"])
        arcs.append((u, v, w, eid))
        if not directed and u != v:
            arcs.append((v, u, w, eid))

    dist: dict[str, float] = {u: math.inf for u in node_ids}
    prev: dict[str, Optional[str]] = {u: None for u in node_ids}
    prev_edge: dict[str, Optional[str]] = {u: None for u in node_ids}
    dist[source] = 0.0

    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            "Inicializace",
            f"Nastavíme d({source}) = 0 a d(v) = ∞ pro všechny ostatní uzly. Provedeme nejvýše {max(n - 1, 0)} relaxačních iterací.",
            active_nodes=[source],
        )
    ]

    iterations_used = 0
    for it in range(1, n):
        iterations_used = it
        relaxed_edges: list[str] = []
        updated_nodes: list[str] = []
        notes: list[str] = []

        for u, v, w, eid in arcs:
            if dist[u] < math.inf and dist[u] + w < dist[v] - 1e-12:
                dist[v] = dist[u] + w
                prev[v] = u
                prev_edge[v] = eid
                relaxed_edges.append(eid)
                if v not in updated_nodes:
                    updated_nodes.append(v)
                notes.append(f"d({v})={_fmt_num(dist[v])}")

        spt_edges = [eid for eid in prev_edge.values() if eid is not None]
        if relaxed_edges:
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Iterace {it}",
                    f"Relaxováno {len(relaxed_edges)} hran: {', '.join(notes[:8])}{'…' if len(notes) > 8 else ''}.",
                    active_nodes=updated_nodes,
                    visited_nodes=[u for u in node_ids if dist[u] < math.inf],
                    active_edges=list(dict.fromkeys(relaxed_edges)),
                    accepted_edges=spt_edges,
                )
            )
        else:
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Iterace {it} – předčasné ukončení",
                    "V této iteraci nebyla žádná hrana relaxována, vzdálenosti jsou již optimální.",
                    visited_nodes=[u for u in node_ids if dist[u] < math.inf],
                    accepted_edges=spt_edges,
                )
            )
            break

    # Negative cycle check
    neg_edges: list[str] = []
    neg_nodes: list[str] = []
    for u, v, w, eid in arcs:
        if dist[u] < math.inf and dist[u] + w < dist[v] - 1e-12:
            neg_edges.append(eid)
            neg_nodes.extend([u, v])

    if neg_edges:
        steps.append(
            _make_step(
                len(steps) + 1,
                "Detekce záporného cyklu",
                f"V {n}. iteraci lze stále zkracovat vzdálenosti – graf obsahuje záporný cyklus dosažitelný z {source}.",
                active_nodes=list(dict.fromkeys(neg_nodes)),
                rejected_edges=list(dict.fromkeys(neg_edges)),
            )
        )
        return _error_response(
            "bellman_ford",
            name,
            f"Graf obsahuje záporný cyklus dosažitelný ze zdrojového uzlu {source} – nejkratší cesta neexistuje.",
            "Detekován záporný cyklus dosažitelný ze zdrojového uzlu.",
            steps=steps,
            result={"source": source, "target": target, "negative_cycle": True},
        )

    path_nodes, path_edges = _reconstruct_path(source, target, prev, prev_edge, n)
    reachable = bool(path_nodes)
    target_dist = _clean_num(dist[target]) if reachable else None

    if reachable:
        steps.append(
            _make_step(
                len(steps) + 1,
                "Rekonstrukce nejkratší cesty",
                f"Nejkratší cesta z {source} do {target}: {' → '.join(path_nodes)} (celková délka {target_dist}).",
                active_nodes=path_nodes,
                visited_nodes=[u for u in node_ids if dist[u] < math.inf],
                accepted_edges=path_edges,
            )
        )
        summary = f"Nejkratší cesta z {source} do {target} vede přes {' → '.join(path_nodes)} s délkou {target_dist} (nalezeno v {iterations_used} iteracích)."
    else:
        steps.append(
            _make_step(
                len(steps) + 1,
                "Cílový uzel nedosažitelný",
                f"Ze zdrojového uzlu {source} neexistuje cesta do cílového uzlu {target}.",
                active_nodes=[source, target],
            )
        )
        summary = f"Cílový uzel {target} není ze zdrojového uzlu {source} dosažitelný."

    rows: list[list[Any]] = []
    for v in node_ids:
        p_nodes, _ = _reconstruct_path(source, v, prev, prev_edge, n)
        rows.append(
            [
                v,
                _fmt_num(dist[v]),
                prev[v] if prev[v] is not None else "–",
                " → ".join(p_nodes) if p_nodes else "Nedosažitelný",
            ]
        )

    return {
        "algorithm": "bellman_ford",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "source": source,
            "target": target,
            "reachable": reachable,
            "distance": target_dist,
            "path": path_nodes,
            "path_edges": path_edges,
            "distances": {v: _clean_num(dist[v]) for v in node_ids},
            "predecessors": prev,
            "iterations_used": iterations_used,
            "negative_cycle": False,
        },
        "table": {
            "headers": ["Uzel", "Vzdálenost d(v)", "Předchůdce p(v)", "Nejkratší cesta"],
            "rows": rows,
        },
        "steps": steps,
    }


def _solve_kruskal(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
) -> dict[str, Any]:
    name = "Kruskalův algoritmus (MST)"
    if directed:
        return _error_response(
            "kruskal",
            name,
            "Kruskalův algoritmus je definován pro neorientované grafy. Přepněte graf na neorientovaný.",
        )

    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)
    valid_edges = [e for e in edges if e.source in node_set and e.target in node_set]
    sorted_edges = sorted(valid_edges, key=lambda e: (_edge_weight(e, weighted), e.id))

    parent = {u: u for u in node_ids}
    rank = {u: 0 for u in node_ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> bool:
        ra, rb = find(a), find(b)
        if ra == rb:
            return False
        if rank[ra] < rank[rb]:
            parent[ra] = rb
        elif rank[ra] > rank[rb]:
            parent[rb] = ra
        else:
            parent[rb] = ra
            rank[ra] += 1
        return True

    accepted: list[str] = []
    rejected: list[str] = []
    mst_pairs: list[dict[str, Any]] = []
    tree_nodes: set[str] = set()
    total_weight = 0.0
    rows: list[list[Any]] = []

    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            "Seřazení hran podle váhy",
            f"Seřadíme všech {len(sorted_edges)} hran vzestupně podle váhy a inicializujeme komponenty (Union–Find).",
        )
    ]

    for idx, edge in enumerate(sorted_edges, start=1):
        w = _edge_weight(edge, weighted)
        w_str = _fmt_num(w)
        if edge.source == edge.target:
            rejected.append(edge.id)
            decision = "Zamítnuta (smyčka)"
            rows.append([idx, _edge_display_name(edge), f"{edge.source} – {edge.target}", w_str, decision])
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Hrana {edge.id} ({edge.source}–{edge.target})",
                    f"Hrana {edge.id} je smyčka – zamítnuta.",
                    active_nodes=[edge.source],
                    visited_nodes=sorted(tree_nodes),
                    active_edges=[edge.id],
                    accepted_edges=accepted,
                    rejected_edges=rejected,
                )
            )
            continue

        if union(edge.source, edge.target):
            accepted.append(edge.id)
            total_weight += w
            tree_nodes.add(edge.source)
            tree_nodes.add(edge.target)
            mst_pairs.append({"id": edge.id, "source": edge.source, "target": edge.target, "weight": _clean_num(w)})
            decision = "Zařazena"
            rows.append([idx, _edge_display_name(edge), f"{edge.source} – {edge.target}", w_str, decision])
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Zařazení hrany {edge.id} ({edge.source}–{edge.target})",
                    f"Hrana {edge.id} o váze {w_str} spojuje dvě různé komponenty → zařazena do kostry (průběžná váha {_fmt_num(total_weight)}).",
                    active_nodes=[edge.source, edge.target],
                    visited_nodes=sorted(tree_nodes),
                    active_edges=[edge.id],
                    accepted_edges=accepted,
                    rejected_edges=rejected,
                )
            )
            if len(accepted) == len(node_ids) - 1:
                steps.append(
                    _make_step(
                        len(steps) + 1,
                        "Kostra dokončena",
                        f"Vybráno {len(accepted)} hran (= |V| − 1). Minimální kostra je kompletní s celkovou váhou {_fmt_num(total_weight)}.",
                        visited_nodes=node_ids,
                        accepted_edges=accepted,
                        rejected_edges=rejected,
                    )
                )
                break
        else:
            rejected.append(edge.id)
            decision = "Zamítnuta (cyklus)"
            rows.append([idx, _edge_display_name(edge), f"{edge.source} – {edge.target}", w_str, decision])
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Zamítnutí hrany {edge.id} ({edge.source}–{edge.target})",
                    f"Hrana {edge.id} o váze {w_str} by vytvořila cyklus → zamítnuta.",
                    active_nodes=[edge.source, edge.target],
                    visited_nodes=sorted(tree_nodes),
                    active_edges=[edge.id],
                    accepted_edges=accepted,
                    rejected_edges=rejected,
                )
            )

    component_count = len({find(u) for u in node_ids})
    is_spanning_tree = component_count == 1
    clean_total = _clean_num(total_weight)

    def _cz_instr_hrana(cnt: int) -> str:
        return "s 1 hranou" if cnt == 1 else f"se {cnt} hranami" if cnt in (2, 3, 4) else f"s {cnt} hranami"

    if is_spanning_tree:
        summary = f"Nalezena minimální kostra grafu {_cz_instr_hrana(len(accepted))} a celkovou váhou {clean_total}."
    else:
        comp_lbl = "komponenty" if 2 <= component_count <= 4 else "komponent"
        summary = f"Graf není souvislý ({component_count} {comp_lbl}) – nalezen minimální pokrývající les {_cz_instr_hrana(len(accepted))} a celkovou váhou {clean_total}."

    return {
        "algorithm": "kruskal",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "total_weight": clean_total,
            "mst_edges": accepted,
            "mst_edge_pairs": mst_pairs,
            "is_spanning_tree": is_spanning_tree,
            "component_count": component_count,
        },
        "table": {
            "headers": ["Pořadí", "Hrana", "Uzly", "Váha", "Rozhodnutí"],
            "rows": rows,
        },
        "steps": steps,
    }


def _solve_prim(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    source: str,
) -> dict[str, Any]:
    name = "Jarník–Primův algoritmus (MST)"
    if directed:
        return _error_response(
            "prim",
            name,
            "Jarník–Primův algoritmus je definován pro neorientované grafy. Přepněte graf na neorientovaný.",
        )

    G = build_nx_graph(nodes, edges, directed=False, weighted=weighted)
    node_ids = [n.id for n in nodes]

    visited: list[str] = [source]
    visited_set: set[str] = {source}
    accepted: list[str] = []
    rejected: list[str] = []
    mst_pairs: list[dict[str, Any]] = []
    total_weight = 0.0
    rows: list[list[Any]] = []

    heap: list[tuple[float, str, str, str]] = []
    for nbr in sorted(G.neighbors(source)):
        if nbr != source:
            data = G[source][nbr]
            heapq.heappush(heap, (float(data["weight"]), str(data["id"]), source, nbr))

    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            f"Start v uzlu {source}",
            f"Začínáme v počátečním uzlu {source} a zařadíme jeho incidentní hrany do prioritní fronty.",
            active_nodes=[source],
            visited_nodes=visited,
        )
    ]

    step_idx = 0
    while heap and len(visited_set) < len(node_ids):
        w, eid, u, v = heapq.heappop(heap)
        if v in visited_set:
            if eid not in accepted and eid not in rejected:
                rejected.append(eid)
            continue

        step_idx += 1
        visited_set.add(v)
        visited.append(v)
        accepted.append(eid)
        total_weight += w
        mst_pairs.append({"id": eid, "source": u, "target": v, "weight": _clean_num(w)})
        rows.append([step_idx, f"{eid} ({u}–{v})", v, _fmt_num(w), _fmt_num(total_weight)])

        steps.append(
            _make_step(
                len(steps) + 1,
                f"Přidání uzlu {v} přes {eid}",
                f"Nejlevnější hrana z řezu je {eid} ({u}–{v}) o váze {_fmt_num(w)}. Přidáváme uzel {v} do kostry (celková váha {_fmt_num(total_weight)}).",
                active_nodes=[u, v],
                visited_nodes=visited,
                active_edges=[eid],
                accepted_edges=accepted,
                rejected_edges=rejected,
            )
        )

        for nbr in sorted(G.neighbors(v)):
            if nbr not in visited_set:
                data = G[v][nbr]
                heapq.heappush(heap, (float(data["weight"]), str(data["id"]), v, nbr))

    is_spanning_tree = len(visited_set) == len(node_ids)
    clean_total = _clean_num(total_weight)

    if is_spanning_tree:
        summary = f"Jarník–Primův algoritmus z uzlu {source} nalezl minimální kostru o celkové váze {clean_total} ({len(accepted)} hran)."
    else:
        summary = f"Graf není souvislý – z uzlu {source} byla pokryta komponenta o {len(visited)} z {len(node_ids)} uzlů s váhou {clean_total}."

    return {
        "algorithm": "prim",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "source": source,
            "total_weight": clean_total,
            "mst_edges": accepted,
            "mst_edge_pairs": mst_pairs,
            "visited_nodes": visited,
            "is_spanning_tree": is_spanning_tree,
        },
        "table": {
            "headers": ["Krok", "Hrana", "Přidaný uzel", "Váha", "Kumulativní váha"],
            "rows": rows,
        },
        "steps": steps,
    }


def _solve_topological_sort(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
) -> dict[str, Any]:
    name = "Topologické řazení (Kahnův algoritmus)"
    if not directed:
        return _error_response(
            "topological_sort",
            name,
            "Topologické řazení je definováno pouze pro orientované acyklické grafy (DAG).",
        )

    G = build_nx_graph(nodes, edges, directed=True, weighted=weighted)
    node_ids = [n.id for n in nodes]
    initial_in_deg = {u: int(G.in_degree(u)) for u in node_ids}
    in_deg = dict(initial_in_deg)

    # Min-heap for deterministic alphabetical tie-breaking
    ready: list[str] = [u for u in node_ids if in_deg[u] == 0]
    heapq.heapify(ready)

    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            "Výpočet vstupních stupňů",
            f"Uzly se vstupním stupněm 0 na začátku: {', '.join(sorted(ready)) if ready else 'žádné'}.",
            active_nodes=sorted(ready),
        )
    ]

    order: list[str] = []
    removed_edges: list[str] = []
    rows: list[list[Any]] = []

    while ready:
        u = heapq.heappop(ready)
        order.append(u)
        out_neighbors = sorted(G.successors(u))
        out_edge_ids = [str(G[u][v]["id"]) for v in out_neighbors]
        removed_edges.extend(out_edge_ids)

        newly_ready: list[str] = []
        for v in out_neighbors:
            in_deg[v] -= 1
            if in_deg[v] == 0:
                heapq.heappush(ready, v)
                newly_ready.append(v)

        rows.append(
            [
                len(order),
                u,
                initial_in_deg[u],
                ", ".join(out_neighbors) if out_neighbors else "–",
            ]
        )

        desc = f"Odebíráme uzel {u} (pořadí {len(order)})."
        if newly_ready:
            desc += f" Nově nulový vstupní stupeň: {', '.join(newly_ready)}."
        steps.append(
            _make_step(
                len(steps) + 1,
                f"Odebrání uzlu {u}",
                desc,
                active_nodes=[u],
                visited_nodes=order,
                active_edges=out_edge_ids,
                accepted_edges=removed_edges,
            )
        )

    if len(order) < len(node_ids):
        remaining = [u for u in node_ids if u not in set(order)]
        cycle_edges = [
            str(G[u][v]["id"])
            for u in remaining
            for v in G.successors(u)
            if v in remaining
        ]
        steps.append(
            _make_step(
                len(steps) + 1,
                "Detekován orientovaný cyklus",
                f"Zbývající uzly ({', '.join(remaining)}) mají nenulový vstupní stupeň – graf obsahuje orientovaný cyklus.",
                active_nodes=remaining,
                visited_nodes=order,
                rejected_edges=cycle_edges,
            )
        )
        return _error_response(
            "topological_sort",
            name,
            "Graf obsahuje orientovaný cyklus – topologické řazení neexistuje.",
            "Topologické řazení neexistuje, protože graf obsahuje orientovaný cyklus.",
            table={
                "headers": ["Pořadí", "Uzel", "Počáteční d⁻(v)", "Výstupní sousedé"],
                "rows": rows,
            },
            steps=steps,
            result={"order": order, "remaining_nodes": remaining, "has_cycle": True},
        )

    summary = f"Platné topologické uspořádání grafu: {' → '.join(order)}."
    return {
        "algorithm": "topological_sort",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "order": order,
            "initial_in_degrees": initial_in_deg,
            "has_cycle": False,
        },
        "table": {
            "headers": ["Pořadí", "Uzel", "Počáteční d⁻(v)", "Výstupní sousedé"],
            "rows": rows,
        },
        "steps": steps,
    }


def _solve_max_flow(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    source: str,
    target: str,
) -> dict[str, Any]:
    name = "Maximální tok (Edmonds–Karpův algoritmus)"
    if not directed:
        return _error_response(
            "max_flow",
            name,
            "Maximální tok (Edmonds–Karp) vyžaduje orientovanou síť. Přepněte graf na orientovaný.",
        )
    if source == target:
        return _error_response(
            "max_flow",
            name,
            "Zdrojový uzel (zdroj) a cílový uzel (stok) musí být různé.",
        )
    if weighted and any(e.weight is not None and e.weight < 0 for e in edges):
        return _error_response(
            "max_flow",
            name,
            "Kapacity hran v tokové síti musí být nezáporné.",
        )

    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)
    valid_edges = [
        e for e in edges if e.source in node_set and e.target in node_set and e.source != e.target
    ]

    # Build residual capacity matrix & map pairs to original edge IDs
    cap: dict[str, dict[str, float]] = {u: {} for u in node_ids}
    pair_edge_ids: dict[tuple[str, str], list[str]] = {}
    for e in valid_edges:
        c = _edge_weight(e, weighted)
        cap[e.source][e.target] = cap[e.source].get(e.target, 0.0) + c
        cap[e.target].setdefault(e.source, 0.0)
        pair_edge_ids.setdefault((e.source, e.target), []).append(e.id)

    flow: dict[str, dict[str, float]] = {u: {v: 0.0 for v in cap[u]} for u in node_ids}

    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            "Inicializace nulového toku",
            f"Zahajujeme Edmonds–Karpův algoritmus ze zdroje {source} do stoku {target} s nulovým tokem na všech hranách.",
            active_nodes=[source, target],
        )
    ]

    max_flow_value = 0.0
    augmenting_paths: list[dict[str, Any]] = []

    while True:
        # BFS in residual network
        parent: dict[str, Optional[str]] = {source: None}
        q: deque[str] = deque([source])
        while q and target not in parent:
            u = q.popleft()
            for v in sorted(cap[u].keys()):
                if v not in parent and cap[u][v] - flow[u][v] > 1e-12:
                    parent[v] = u
                    q.append(v)

        if target not in parent:
            break

        # Reconstruct augmenting path & bottleneck
        path: list[str] = []
        curr: Optional[str] = target
        bottleneck = math.inf
        while curr is not None:
            path.append(curr)
            p = parent[curr]
            if p is not None:
                bottleneck = min(bottleneck, cap[p][curr] - flow[p][curr])
            curr = p
        path.reverse()

        # Augment along path
        path_edge_ids: list[str] = []
        for i in range(len(path) - 1):
            u, v = path[i], path[i + 1]
            flow[u][v] += bottleneck
            flow[v][u] -= bottleneck
            if (u, v) in pair_edge_ids:
                path_edge_ids.extend(pair_edge_ids[(u, v)])
            elif (v, u) in pair_edge_ids:
                path_edge_ids.extend(pair_edge_ids[(v, u)])

        max_flow_value += bottleneck
        augmenting_paths.append({"path": path, "bottleneck": _clean_num(bottleneck)})

        saturated = [
            e.id
            for e in valid_edges
            if cap[e.source][e.target] > 0
            and abs(cap[e.source][e.target] - max(0.0, flow[e.source][e.target])) < 1e-9
        ]

        steps.append(
            _make_step(
                len(steps) + 1,
                f"Zlepšující cesta č. {len(augmenting_paths)} (δ = {_fmt_num(bottleneck)})",
                f"Cesta {' → '.join(path)} zvyšuje tok o δ = {_fmt_num(bottleneck)} (celkový tok = {_fmt_num(max_flow_value)}).",
                active_nodes=path,
                active_edges=path_edge_ids,
                accepted_edges=saturated,
            )
        )

    # Min-cut via BFS in final residual network
    reachable_S: set[str] = {source}
    q = deque([source])
    while q:
        u = q.popleft()
        for v in sorted(cap[u].keys()):
            if v not in reachable_S and cap[u][v] - flow[u][v] > 1e-12:
                reachable_S.add(v)
                q.append(v)

    set_S = [u for u in node_ids if u in reachable_S]
    set_T = [u for u in node_ids if u not in reachable_S]
    cut_edge_ids = [e.id for e in valid_edges if e.source in reachable_S and e.target not in reachable_S]
    cut_capacity = sum(_edge_weight(e, weighted) for e in valid_edges if e.id in set(cut_edge_ids))

    # Distribute net flow across original edges (handles parallel edges cleanly)
    remaining_pair_flow: dict[tuple[str, str], float] = {}
    for (u, v) in pair_edge_ids:
        remaining_pair_flow[(u, v)] = max(0.0, flow[u][v])

    edge_flows: list[dict[str, Any]] = []
    rows: list[list[Any]] = []
    cut_edge_set = set(cut_edge_ids)
    for e in valid_edges:
        c = _edge_weight(e, weighted)
        rem = remaining_pair_flow.get((e.source, e.target), 0.0)
        assigned = min(c, rem)
        remaining_pair_flow[(e.source, e.target)] = max(0.0, rem - assigned)
        pct = f"{round((assigned / c) * 100)} %" if c > 0 else "0 %"
        in_cut = e.id in cut_edge_set
        edge_flows.append(
            {
                "id": e.id,
                "source": e.source,
                "target": e.target,
                "capacity": _clean_num(c),
                "flow": _clean_num(assigned),
                "in_min_cut": in_cut,
            }
        )
        rows.append(
            [
                _edge_display_name(e),
                f"{e.source} → {e.target}",
                _fmt_num(c),
                _fmt_num(assigned),
                pct,
                "Ano" if in_cut else "Ne",
            ]
        )

    saturated_final = [
        ef["id"] for ef in edge_flows if ef["capacity"] and ef["flow"] == ef["capacity"]
    ]
    steps.append(
        _make_step(
            len(steps) + 1,
            "Minimální řez (S, T)",
            f"Žádná další zlepšující cesta neexistuje. Maximální tok = {_fmt_num(max_flow_value)}, minimální řez: S = {{{', '.join(set_S)}}}, T = {{{', '.join(set_T)}}}.",
            visited_nodes=set_S,
            accepted_edges=saturated_final,
            rejected_edges=cut_edge_ids,
        )
    )

    clean_max = _clean_num(max_flow_value)
    path_cnt = len(augmenting_paths)
    path_lbl = "zlepšující cesta" if path_cnt == 1 else "zlepšující cesty" if 2 <= path_cnt <= 4 else "zlepšujících cest"
    summary = (
        f"Maximální tok ze zdroje {source} do stoku {target} je {clean_max} "
        f"({path_cnt} {path_lbl}; kapacita minimálního řezu = {_fmt_num(cut_capacity)})."
    )

    return {
        "algorithm": "max_flow",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "source": source,
            "target": target,
            "max_flow": clean_max,
            "augmenting_paths": augmenting_paths,
            "edge_flows": edge_flows,
            "min_cut": {
                "S": set_S,
                "T": set_T,
                "cut_edges": cut_edge_ids,
                "cut_capacity": _clean_num(cut_capacity),
            },
        },
        "table": {
            "headers": ["Hrana", "Orientace", "Kapacita c(e)", "Tok f(e)", "Využití", "Minimální řez"],
            "rows": rows,
        },
        "steps": steps,
    }


def _solve_bridges_articulations(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
) -> dict[str, Any]:
    name = "Mosty a artikulace"
    if directed:
        return _error_response(
            "bridges_articulations",
            name,
            "Hledání mostů a artikulací je definováno pro neorientované grafy. Přepněte graf na neorientovaný.",
        )

    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)
    valid_edges = [e for e in edges if e.source in node_set and e.target in node_set and e.source != e.target]

    # Count parallel edges per undirected pair (parallel edges can never be bridges)
    pair_edges: dict[tuple[str, str], list[EdgeModel]] = {}
    for e in valid_edges:
        key = tuple(sorted((e.source, e.target)))
        pair_edges.setdefault(key, []).append(e)

    G = build_nx_graph(nodes, valid_edges, directed=False, weighted=weighted)

    raw_bridges = list(nx.bridges(G))
    bridges: list[dict[str, Any]] = []
    bridge_edge_ids: list[str] = []
    for u, v in raw_bridges:
        key = tuple(sorted((u, v)))
        if len(pair_edges.get(key, [])) == 1:
            e = pair_edges[key][0]
            bridges.append({"id": e.id, "source": e.source, "target": e.target})
            bridge_edge_ids.append(e.id)

    art_set = set(nx.articulation_points(G))
    articulations = [u for u in node_ids if u in art_set]

    bridge_labels = [f"{b['id']} ({b['source']}–{b['target']})" for b in bridges]

    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            "Analýza souvislosti (DFS low-link)",
            "Prohledáváním do hloubky vypočteme časy objevení disc(v) a nejnižší dosažitelné časy low(v).",
        ),
        _make_step(
            2,
            f"Identifikace artikulací ({len(articulations)})",
            f"Nalezené artikulace: {', '.join(articulations) if articulations else 'žádné'}.",
            active_nodes=articulations,
        ),
        _make_step(
            3,
            f"Identifikace mostů ({len(bridges)})",
            f"Nalezené mosty: {', '.join(bridge_labels) if bridge_labels else 'žádné'}.",
            active_nodes=articulations,
            active_edges=bridge_edge_ids,
            accepted_edges=bridge_edge_ids,
        ),
    ]

    rows: list[list[Any]] = []
    for u in articulations:
        rows.append(["Artikulace", u, f"Odebráním uzlu {u} se zvýší počet komponent souvislosti."])
    for b in bridges:
        rows.append(
            [
                "Most",
                f"{b['id']} ({b['source']}–{b['target']})",
                f"Odebráním hrany {b['id']} se zvýší počet komponent souvislosti.",
            ]
        )
    if not rows:
        rows.append(["–", "–", "Graf neobsahuje žádné mosty ani artikulace."])

    b_cnt = len(bridges)
    a_cnt = len(articulations)
    b_lbl = "most" if b_cnt == 1 else "mosty" if 2 <= b_cnt <= 4 else "mostů"
    a_lbl = "artikulace" if 1 <= a_cnt <= 4 else "artikulací"
    summary = f"Nalezeno: {b_cnt} {b_lbl} a {a_cnt} {a_lbl}."

    return {
        "algorithm": "bridges_articulations",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "bridges": bridges,
            "bridge_edge_ids": bridge_edge_ids,
            "articulations": articulations,
            "bridge_count": len(bridges),
            "articulation_count": len(articulations),
        },
        "table": {
            "headers": ["Typ prvku", "Identifikátor", "Význam"],
            "rows": rows,
        },
        "steps": steps,
    }


def _solve_bipartite(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
) -> dict[str, Any]:
    name = "Test bipartitnosti (2-obarvení BFS)"
    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)
    valid_edges = [e for e in edges if e.source in node_set and e.target in node_set]

    # Self-loop immediately violates bipartiteness (odd cycle of length 1)
    for e in valid_edges:
        if e.source == e.target:
            return {
                "algorithm": "bipartite",
                "name": name,
                "valid": True,
                "error": None,
                "summary": f"Graf není bipartitní – obsahuje smyčku {e.id} na uzlu {e.source} (lichý cyklus délky 1).",
                "result": {
                    "is_bipartite": False,
                    "set_A": [],
                    "set_B": [],
                    "conflict_edge": e.id,
                    "conflict_nodes": [e.source],
                },
                "table": {
                    "headers": ["Uzel", "Partita / Barva", "Komponenta"],
                    "rows": [[u, "Konflikt (smyčka)" if u == e.source else "–", "–"] for u in node_ids],
                },
                "steps": [
                    _make_step(
                        1,
                        "Detekována smyčka",
                        f"Hrana {e.id} je smyčka na uzlu {e.source}, což tvoří lichý cyklus délky 1 → graf není bipartitní.",
                        active_nodes=[e.source],
                        rejected_edges=[e.id],
                    )
                ],
            }

    # Build undirected adjacency for 2-coloring
    G = build_nx_graph(nodes, valid_edges, directed=False, weighted=weighted)

    color: dict[str, int] = {}
    comp_map: dict[str, int] = {}
    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            "Inicializace 2-obarvení BFS",
            "Pokusíme se obarvit uzly dvěma barvami (partita A a partita B) pomocí prohledávání do šířky."
            + (" (Pro orientovaný graf testujeme podkladový neorientovaný graf.)" if directed else ""),
        )
    ]

    is_bipartite = True
    conflict_edge: Optional[str] = None
    conflict_nodes: Optional[list[str]] = None
    accepted_edges: list[str] = []
    comp_idx = 0

    for start in node_ids:
        if start in color:
            continue
        comp_idx += 1
        color[start] = 0
        comp_map[start] = comp_idx
        q: deque[str] = deque([start])

        steps.append(
            _make_step(
                len(steps) + 1,
                f"Start komponenty {comp_idx} v uzlu {start}",
                f"Uzel {start} zařadíme do partity A.",
                active_nodes=[start],
                visited_nodes=list(color.keys()),
                accepted_edges=accepted_edges,
            )
        )

        while q and is_bipartite:
            u = q.popleft()
            next_color = 1 - color[u]
            next_label = "B" if next_color == 1 else "A"
            newly_colored: list[str] = []
            step_edges: list[str] = []

            for v in sorted(G.neighbors(u)):
                eid = str(G[u][v]["id"])
                if v not in color:
                    color[v] = next_color
                    comp_map[v] = comp_idx
                    q.append(v)
                    newly_colored.append(v)
                    step_edges.append(eid)
                    if eid not in accepted_edges:
                        accepted_edges.append(eid)
                elif color[v] == color[u]:
                    is_bipartite = False
                    conflict_edge = eid
                    conflict_nodes = [u, v]
                    steps.append(
                        _make_step(
                            len(steps) + 1,
                            f"Konflikt na hraně {eid} ({u}–{v})",
                            f"Sousední uzly {u} a {v} mají stejnou barvu (partita {'A' if color[u] == 0 else 'B'}) → existuje lichý cyklus, graf není bipartitní.",
                            active_nodes=[u, v],
                            visited_nodes=list(color.keys()),
                            active_edges=[eid],
                            accepted_edges=accepted_edges,
                            rejected_edges=[eid],
                        )
                    )
                    break

            if is_bipartite and newly_colored:
                steps.append(
                    _make_step(
                        len(steps) + 1,
                        f"Obarvení sousedů uzlu {u}",
                        f"Sousedé uzlu {u} ({', '.join(newly_colored)}) dostávají barvu partity {next_label}.",
                        active_nodes=[u] + newly_colored,
                        visited_nodes=list(color.keys()),
                        active_edges=step_edges,
                        accepted_edges=accepted_edges,
                    )
                )

        if not is_bipartite:
            break

    set_A = [u for u in node_ids if color.get(u) == 0]
    set_B = [u for u in node_ids if color.get(u) == 1]

    rows: list[list[Any]] = []
    for u in node_ids:
        if u in color:
            part = "Partita A" if color[u] == 0 else "Partita B"
            rows.append([u, part, comp_map.get(u, "–")])
        else:
            rows.append([u, "Neobarven", "–"])

    if is_bipartite:
        summary = f"Graf je bipartitní. Partita A = {{{', '.join(set_A)}}}, Partita B = {{{', '.join(set_B)}}}."
    else:
        summary = (
            f"Graf není bipartitní – detekován konflikt na hraně {conflict_edge} "
            f"mezi uzly {conflict_nodes[0]} a {conflict_nodes[1]} (lichý cyklus)."
            if conflict_nodes
            else "Graf není bipartitní."
        )

    return {
        "algorithm": "bipartite",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "is_bipartite": is_bipartite,
            "set_A": set_A,
            "set_B": set_B,
            "conflict_edge": conflict_edge,
            "conflict_nodes": conflict_nodes,
        },
        "table": {
            "headers": ["Uzel", "Partita / Barva", "Komponenta"],
            "rows": rows,
        },
        "steps": steps,
    }


def _solve_bfs(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    source: str,
) -> dict[str, Any]:
    name = "Prohledávání do šířky (BFS)"
    G = build_nx_graph(nodes, edges, directed, weighted)
    node_ids = [n.id for n in nodes]

    visited_set: set[str] = {source}
    order: list[str] = [source]
    level: dict[str, Optional[int]] = {u: None for u in node_ids}
    parent: dict[str, Optional[str]] = {u: None for u in node_ids}
    parent_edge: dict[str, Optional[str]] = {u: None for u in node_ids}
    level[source] = 0
    tree_edges: list[str] = []

    q: deque[str] = deque([source])
    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            f"Inicializace v uzlu {source}",
            f"Vložíme počáteční uzel {source} do fronty BFS s hloubkou 0.",
            active_nodes=[source],
            visited_nodes=order,
        )
    ]

    while q:
        u = q.popleft()
        curr_level = level[u] if level[u] is not None else 0
        newly_discovered: list[str] = []
        new_edges: list[str] = []

        for v in sorted(G.neighbors(u)):
            if v == u or v in visited_set:
                continue
            eid = str(G[u][v]["id"])
            visited_set.add(v)
            order.append(v)
            level[v] = curr_level + 1
            parent[v] = u
            parent_edge[v] = eid
            tree_edges.append(eid)
            newly_discovered.append(v)
            new_edges.append(eid)
            q.append(v)

        if newly_discovered:
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Expanze uzlu {u} (vrstva {curr_level})",
                    f"Z uzlu {u} objeveny uzly {', '.join(newly_discovered)} v hloubce {curr_level + 1}.",
                    active_nodes=[u] + newly_discovered,
                    visited_nodes=order,
                    active_edges=new_edges,
                    accepted_edges=tree_edges,
                )
            )
        else:
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Zpracování uzlu {u}",
                    f"Uzel {u} (vrstva {curr_level}) nemá žádné další nenavštívené sousedy.",
                    active_nodes=[u],
                    visited_nodes=order,
                    accepted_edges=tree_edges,
                )
            )

    unreachable = [u for u in node_ids if u not in visited_set]
    steps.append(
        _make_step(
            len(steps) + 1,
            "Dokončení BFS",
            f"Pořadí průchodu BFS: {' → '.join(order)}."
            + (f" Nedosažitelné uzly: {', '.join(unreachable)}." if unreachable else ""),
            visited_nodes=order,
            accepted_edges=tree_edges,
        )
    )

    rows: list[list[Any]] = []
    for idx_ord, u in enumerate(order, start=1):
        rows.append(
            [
                idx_ord,
                u,
                level[u],
                parent[u] if parent[u] is not None else "–",
                parent_edge[u] if parent_edge[u] is not None else "–",
            ]
        )
    for u in unreachable:
        rows.append(["–", u, "Nedosažitelný", "–", "–"])

    summary = f"BFS z uzlu {source} navštívil {len(order)} z {len(node_ids)} uzlů v pořadí: {' → '.join(order)}."
    if unreachable:
        summary += f" Nedosažitelné uzly: {', '.join(unreachable)}."

    return {
        "algorithm": "bfs",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "source": source,
            "order": order,
            "levels": level,
            "parents": parent,
            "tree_edges": tree_edges,
            "unreachable": unreachable,
        },
        "table": {
            "headers": ["Pořadí", "Uzel", "Hloubka (vrstva)", "Předchůdce", "Objevná hrana"],
            "rows": rows,
        },
        "steps": steps,
    }


def _solve_dfs(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    source: str,
) -> dict[str, Any]:
    name = "Prohledávání do hloubky (DFS)"
    G = build_nx_graph(nodes, edges, directed, weighted)
    node_ids = [n.id for n in nodes]

    visited_set: set[str] = set()
    order: list[str] = []
    postorder: list[str] = []
    disc: dict[str, Optional[int]] = {u: None for u in node_ids}
    finish: dict[str, Optional[int]] = {u: None for u in node_ids}
    parent: dict[str, Optional[str]] = {u: None for u in node_ids}
    parent_edge: dict[str, Optional[str]] = {u: None for u in node_ids}
    tree_edges: list[str] = []
    timer = 0

    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            f"Start DFS v uzlu {source}",
            f"Zahajujeme rekurzivní prohledávání do hloubky (preorder) z uzlu {source}.",
            active_nodes=[source],
        )
    ]

    def _visit(u: str, via_parent: Optional[str], via_edge: Optional[str]) -> None:
        nonlocal timer
        visited_set.add(u)
        order.append(u)
        timer += 1
        disc[u] = timer
        parent[u] = via_parent
        parent_edge[u] = via_edge
        if via_edge is not None:
            tree_edges.append(via_edge)

        steps.append(
            _make_step(
                len(steps) + 1,
                f"Vstup do uzlu {u} (d = {disc[u]})",
                (
                    f"Z uzlu {via_parent} přes hranu {via_edge} vstupujeme do uzlu {u} (pořadí {len(order)}, d = {disc[u]})."
                    if via_parent is not None
                    else f"Vstupujeme do počátečního uzlu {u} (pořadí 1, d = {disc[u]})."
                ),
                active_nodes=[via_parent, u] if via_parent is not None else [u],
                visited_nodes=order,
                active_edges=[via_edge] if via_edge is not None else [],
                accepted_edges=tree_edges,
            )
        )

        for v in sorted(G.neighbors(u)):
            if v == u or v in visited_set:
                continue
            eid = str(G[u][v]["id"])
            _visit(v, u, eid)

        timer += 1
        finish[u] = timer
        postorder.append(u)
        steps.append(
            _make_step(
                len(steps) + 1,
                f"Uzavření uzlu {u} (f = {finish[u]})",
                f"Všichni dosažitelní sousedé uzlu {u} byli zpracováni (d = {disc[u]}, f = {finish[u]}).",
                active_nodes=[u],
                visited_nodes=order,
                accepted_edges=tree_edges,
            )
        )

    _visit(source, None, None)

    unreachable = [u for u in node_ids if u not in visited_set]
    rows: list[list[Any]] = []
    for idx_ord, u in enumerate(order, start=1):
        rows.append(
            [
                idx_ord,
                u,
                disc[u],
                finish[u],
                parent[u] if parent[u] is not None else "–",
                parent_edge[u] if parent_edge[u] is not None else "–",
            ]
        )
    for u in unreachable:
        rows.append(["–", u, "–", "–", "Nedosažitelný", "–"])

    summary = f"DFS (preorder) z uzlu {source} navštívil {len(order)} z {len(node_ids)} uzlů v pořadí: {' → '.join(order)}."
    if unreachable:
        summary += f" Nedosažitelné uzly: {', '.join(unreachable)}."

    return {
        "algorithm": "dfs",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "source": source,
            "order": order,
            "postorder": postorder,
            "discovery_time": disc,
            "finish_time": finish,
            "parents": parent,
            "tree_edges": tree_edges,
            "unreachable": unreachable,
        },
        "table": {
            "headers": ["Pořadí", "Uzel", "Objevení d(v)", "Uzavření f(v)", "Předchůdce", "Stromová hrana"],
            "rows": rows,
        },
        "steps": steps,
    }


def _solve_max_spanning_tree(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
) -> dict[str, Any]:
    name = "Maximální kostra grafu (Kruskal sestupně)"
    if directed:
        return _error_response(
            "max_spanning_tree",
            name,
            "Maximální kostra grafu je definována pro neorientované grafy. Přepněte graf na neorientovaný.",
        )

    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)
    valid_edges = [e for e in edges if e.source in node_set and e.target in node_set]
    sorted_edges = sorted(valid_edges, key=lambda e: (-_edge_weight(e, weighted), e.id))

    parent = {u: u for u in node_ids}
    rank = {u: 0 for u in node_ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> bool:
        ra, rb = find(a), find(b)
        if ra == rb:
            return False
        if rank[ra] < rank[rb]:
            parent[ra] = rb
        elif rank[ra] > rank[rb]:
            parent[rb] = ra
        else:
            parent[rb] = ra
            rank[ra] += 1
        return True

    accepted: list[str] = []
    rejected: list[str] = []
    mst_pairs: list[dict[str, Any]] = []
    tree_nodes: set[str] = set()
    total_weight = 0.0
    rows: list[list[Any]] = []

    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            "Seřazení hran sestupně podle váhy",
            f"Seřadíme všech {len(sorted_edges)} hran sestupně od nejvyšší váhy a inicializujeme komponenty (Union–Find).",
        )
    ]

    for idx_e, edge in enumerate(sorted_edges, start=1):
        w = _edge_weight(edge, weighted)
        w_str = _fmt_num(w)
        if edge.source == edge.target:
            rejected.append(edge.id)
            decision = "Zamítnuta (smyčka)"
            rows.append([idx_e, _edge_display_name(edge), f"{edge.source} – {edge.target}", w_str, decision])
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Hrana {edge.id} ({edge.source}–{edge.target})",
                    f"Hrana {edge.id} je smyčka – zamítnuta.",
                    active_nodes=[edge.source],
                    visited_nodes=sorted(tree_nodes),
                    active_edges=[edge.id],
                    accepted_edges=accepted,
                    rejected_edges=rejected,
                )
            )
            continue

        if union(edge.source, edge.target):
            accepted.append(edge.id)
            total_weight += w
            tree_nodes.add(edge.source)
            tree_nodes.add(edge.target)
            mst_pairs.append({"id": edge.id, "source": edge.source, "target": edge.target, "weight": _clean_num(w)})
            decision = "Zařazena"
            rows.append([idx_e, _edge_display_name(edge), f"{edge.source} – {edge.target}", w_str, decision])
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Zařazení hrany {edge.id} ({edge.source}–{edge.target})",
                    f"Hrana {edge.id} o váze {w_str} spojuje dvě různé komponenty → zařazena do maximální kostry (průběžná váha {_fmt_num(total_weight)}).",
                    active_nodes=[edge.source, edge.target],
                    visited_nodes=sorted(tree_nodes),
                    active_edges=[edge.id],
                    accepted_edges=accepted,
                    rejected_edges=rejected,
                )
            )
            if len(accepted) == len(node_ids) - 1:
                steps.append(
                    _make_step(
                        len(steps) + 1,
                        "Maximální kostra dokončena",
                        f"Vybráno {len(accepted)} hran (= |V| − 1). Maximální kostra má celkovou váhu {_fmt_num(total_weight)}.",
                        visited_nodes=node_ids,
                        accepted_edges=accepted,
                        rejected_edges=rejected,
                    )
                )
                break
        else:
            rejected.append(edge.id)
            decision = "Zamítnuta (cyklus)"
            rows.append([idx_e, _edge_display_name(edge), f"{edge.source} – {edge.target}", w_str, decision])
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Zamítnutí hrany {edge.id} ({edge.source}–{edge.target})",
                    f"Hrana {edge.id} o váze {w_str} by vytvořila cyklus → zamítnuta.",
                    active_nodes=[edge.source, edge.target],
                    visited_nodes=sorted(tree_nodes),
                    active_edges=[edge.id],
                    accepted_edges=accepted,
                    rejected_edges=rejected,
                )
            )

    component_count = len({find(u) for u in node_ids})
    is_spanning_tree = component_count == 1
    clean_total = _clean_num(total_weight)

    def _cz_instr_hrana_max(cnt: int) -> str:
        return "s 1 hranou" if cnt == 1 else f"se {cnt} hranami" if cnt in (2, 3, 4) else f"s {cnt} hranami"

    if is_spanning_tree:
        summary = f"Nalezena maximální kostra grafu {_cz_instr_hrana_max(len(accepted))} a celkovou váhou {clean_total}."
    else:
        comp_lbl = "komponenty" if 2 <= component_count <= 4 else "komponent"
        summary = f"Graf není souvislý ({component_count} {comp_lbl}) – nalezen maximální pokrývající les {_cz_instr_hrana_max(len(accepted))} a celkovou váhou {clean_total}."

    return {
        "algorithm": "max_spanning_tree",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "total_weight": clean_total,
            "mst_edges": accepted,
            "max_st_edges": accepted,
            "mst_edge_pairs": mst_pairs,
            "is_spanning_tree": is_spanning_tree,
            "component_count": component_count,
        },
        "table": {
            "headers": ["Pořadí", "Hrana", "Uzly", "Váha", "Rozhodnutí"],
            "rows": rows,
        },
        "steps": steps,
    }


def _solve_floyd_warshall(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    source: str,
    target: str,
) -> dict[str, Any]:
    name = "Floyd–Warshallův algoritmus"
    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)
    valid_edges = [e for e in edges if e.source in node_set and e.target in node_set]
    n = len(node_ids)
    idx = {u: i for i, u in enumerate(node_ids)}

    dist: list[list[float]] = [[math.inf] * n for _ in range(n)]
    pred: list[list[Optional[str]]] = [[None] * n for _ in range(n)]
    pred_edge: list[list[Optional[str]]] = [[None] * n for _ in range(n)]

    for i in range(n):
        dist[i][i] = 0.0

    for e in valid_edges:
        i = idx[e.source]
        j = idx[e.target]
        w = _edge_weight(e, weighted)
        if w < dist[i][j]:
            dist[i][j] = w
            if i != j:
                pred[i][j] = e.source
                pred_edge[i][j] = e.id
        if not directed and i != j and w < dist[j][i]:
            dist[j][i] = w
            pred[j][i] = e.target
            pred_edge[j][i] = e.id

    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            "Inicializace matic D⁽⁰⁾ a P⁽⁰⁾",
            f"Naplníme přímé vzdálenosti D⁽⁰⁾ a předchůdce P⁽⁰⁾ pro všech {n} uzlů (diagonála = 0, chybějící hrany = ∞).",
            active_nodes=[source, target],
        )
    ]

    for k in range(n):
        k_id = node_ids[k]
        improved_notes: list[str] = []
        improved_nodes: list[str] = [k_id]
        used_edges: list[str] = []

        for i in range(n):
            dik = dist[i][k]
            if math.isinf(dik):
                continue
            for j in range(n):
                dkj = dist[k][j]
                if math.isinf(dkj):
                    continue
                cand = dik + dkj
                if cand < dist[i][j] - 1e-12:
                    old_str = _fmt_num(dist[i][j])
                    dist[i][j] = cand
                    pred[i][j] = pred[k][j]
                    pred_edge[i][j] = pred_edge[k][j]
                    if len(improved_notes) < 6:
                        improved_notes.append(f"d({node_ids[i]},{node_ids[j]}): {old_str}→{_fmt_num(cand)}")
                    if node_ids[i] not in improved_nodes and len(improved_nodes) < 8:
                        improved_nodes.append(node_ids[i])
                    if node_ids[j] not in improved_nodes and len(improved_nodes) < 8:
                        improved_nodes.append(node_ids[j])
                    if pred_edge[k][j] and pred_edge[k][j] not in used_edges:
                        used_edges.append(str(pred_edge[k][j]))

        if improved_notes:
            desc = f"Přes zprostředkující uzel {k_id} zlepšeno {len(improved_notes)}+ párů: {', '.join(improved_notes)}."
        else:
            desc = f"Přes zprostředkující uzel {k_id} nebyla zlepšena žádná vzdálenost."

        steps.append(
            _make_step(
                len(steps) + 1,
                f"Iterace k = {k_id} ({k + 1}/{n})",
                desc,
                active_nodes=improved_nodes,
                visited_nodes=node_ids[: k + 1],
                active_edges=used_edges[:8],
            )
        )

    neg_nodes = [node_ids[i] for i in range(n) if dist[i][i] < -1e-9]
    if neg_nodes:
        steps.append(
            _make_step(
                len(steps) + 1,
                "Detekován záporný cyklus",
                f"Na diagonále matice D jsou záporné hodnoty pro uzly: {', '.join(neg_nodes)} – graf obsahuje záporný cyklus.",
                active_nodes=neg_nodes,
            )
        )
        return _error_response(
            "floyd_warshall",
            name,
            f"Graf obsahuje záporný cyklus (uzly: {', '.join(neg_nodes)}) – nejkratší cesty neexistují.",
            "Detekován záporný cyklus na diagonále matice vzdáleností.",
            steps=steps,
            result={"source": source, "target": target, "negative_cycle": True, "negative_cycle_nodes": neg_nodes},
        )

    # Reconstruct shortest path source -> target
    si = idx[source]
    ti = idx[target]
    path_nodes: list[str] = []
    path_edges: list[str] = []
    if source == target:
        path_nodes = [source]
    elif not math.isinf(dist[si][ti]):
        curr_j = ti
        hops = 0
        while hops <= n:
            path_nodes.append(node_ids[curr_j])
            if curr_j == si:
                break
            p_node = pred[si][curr_j]
            p_eid = pred_edge[si][curr_j]
            if p_node is None:
                path_nodes = []
                path_edges = []
                break
            if p_eid is not None:
                path_edges.append(p_eid)
            curr_j = idx[p_node]
            hops += 1
        path_nodes.reverse()
        path_edges.reverse()

    reachable = bool(path_nodes)
    target_dist = _clean_num(dist[si][ti]) if reachable else None

    if reachable:
        steps.append(
            _make_step(
                len(steps) + 1,
                "Rekonstrukce nejkratší cesty",
                f"Nejkratší cesta z {source} do {target}: {' → '.join(path_nodes)} (celková délka {target_dist}).",
                active_nodes=path_nodes,
                visited_nodes=node_ids,
                accepted_edges=path_edges,
            )
        )
        summary = (
            f"Floyd–Warshall vypočetl všechny nejkratší cesty ({n} iterací). "
            f"Cesta z {source} do {target}: {' → '.join(path_nodes)} (délka {target_dist})."
        )
    else:
        steps.append(
            _make_step(
                len(steps) + 1,
                "Cílový uzel nedosažitelný",
                f"Ze zdrojového uzlu {source} neexistuje cesta do cílového uzlu {target}.",
                active_nodes=[source, target],
                visited_nodes=node_ids,
            )
        )
        summary = (
            f"Floyd–Warshall dokončen ({n} iterací). "
            f"Cílový uzel {target} není ze zdrojového uzlu {source} dosažitelný."
        )

    dist_clean = [[_clean_num(dist[i][j]) for j in range(n)] for i in range(n)]
    pred_clean = [
        [pred[i][j] if (i != j and pred[i][j] is not None) else "-" for j in range(n)]
        for i in range(n)
    ]
    table_rows = [[node_ids[i]] + [_fmt_num(dist[i][j]) for j in range(n)] for i in range(n)]

    return {
        "algorithm": "floyd_warshall",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "source": source,
            "target": target,
            "reachable": reachable,
            "distance": target_dist,
            "path": path_nodes,
            "path_edges": path_edges,
            "negative_cycle": False,
            "labels": node_ids,
            "distance_matrix": dist_clean,
            "predecessor_matrix": pred_clean,
        },
        "table": {
            "headers": ["Z \\ Do"] + node_ids,
            "rows": table_rows,
        },
        "steps": steps,
    }


def _solve_longest_path_dag(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    source: str,
    target: str,
) -> dict[str, Any]:
    name = "Nejdelší cesta v DAG (topologické DP)"
    if not directed:
        return _error_response(
            "longest_path_dag",
            name,
            "Nejdelší cesta pomocí topologického DP je definována pouze pro orientované acyklické grafy (DAG). Přepněte graf na orientovaný.",
        )

    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)
    valid_edges = [e for e in edges if e.source in node_set and e.target in node_set]
    if any(e.source == e.target for e in valid_edges):
        return _error_response(
            "longest_path_dag",
            name,
            "Graf obsahuje smyčku – není acyklický (DAG), nejdelší cestu nelze určit topologickým DP.",
        )

    G = _build_max_weight_nx_graph(nodes, valid_edges, directed=True, weighted=weighted)
    in_deg = {u: int(G.in_degree(u)) for u in node_ids}
    ready = [u for u in node_ids if in_deg[u] == 0]
    heapq.heapify(ready)
    topo: list[str] = []
    while ready:
        u = heapq.heappop(ready)
        topo.append(u)
        for v in sorted(G.successors(u)):
            in_deg[v] -= 1
            if in_deg[v] == 0:
                heapq.heappush(ready, v)

    if len(topo) < len(node_ids):
        return _error_response(
            "longest_path_dag",
            name,
            "Graf obsahuje orientovaný cyklus – není DAG, nejdelší cestu nelze vypočítat topologickým DP.",
        )

    dist: dict[str, float] = {u: -math.inf for u in node_ids}
    prev: dict[str, Optional[str]] = {u: None for u in node_ids}
    prev_edge: dict[str, Optional[str]] = {u: None for u in node_ids}
    dist[source] = 0.0

    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            "Topologické pořadí a inicializace",
            f"Topologické uspořádání: {' → '.join(topo)}. Nastavíme L({source}) = 0 a pro ostatní uzly −∞.",
            active_nodes=[source],
        )
    ]

    processed: list[str] = []
    for u in topo:
        processed.append(u)
        if dist[u] == -math.inf:
            continue
        relaxed_any = False
        for v in sorted(G.successors(u)):
            edata = G[u][v]
            w = float(edata["weight"])
            eid = str(edata["id"])
            cand = dist[u] + w
            if cand > dist[v] + 1e-12:
                relaxed_any = True
                old_str = _fmt_num(dist[v])
                dist[v] = cand
                prev[v] = u
                prev_edge[v] = eid
                tree_edges = [e_id for e_id in prev_edge.values() if e_id is not None]
                steps.append(
                    _make_step(
                        len(steps) + 1,
                        f"Relaxace hrany {u} → {v}",
                        f"Z uzlu {u} (L = {_fmt_num(dist[u])}) přes hranu {eid} (váha {_fmt_num(w)}) prodlužujeme L({v}): {old_str} → {_fmt_num(cand)}.",
                        active_nodes=[u, v],
                        visited_nodes=processed,
                        active_edges=[eid],
                        accepted_edges=tree_edges,
                    )
                )
        if not relaxed_any:
            tree_edges = [e_id for e_id in prev_edge.values() if e_id is not None]
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Zpracování uzlu {u}",
                    f"Z uzlu {u} (L = {_fmt_num(dist[u])}) nebyla prodloužena žádná vzdálenost.",
                    active_nodes=[u],
                    visited_nodes=processed,
                    accepted_edges=tree_edges,
                )
            )

    path_nodes, path_edges = _reconstruct_path(source, target, prev, prev_edge, len(node_ids))
    reachable = bool(path_nodes)
    target_dist = _clean_num(dist[target]) if reachable else None

    if reachable:
        steps.append(
            _make_step(
                len(steps) + 1,
                "Rekonstrukce nejdelší cesty",
                f"Nejdelší cesta z {source} do {target}: {' → '.join(path_nodes)} (celková délka {target_dist}).",
                active_nodes=path_nodes,
                visited_nodes=[u for u in topo if dist[u] > -math.inf],
                accepted_edges=path_edges,
            )
        )
        summary = f"Nejdelší cesta v DAG z {source} do {target} vede přes {' → '.join(path_nodes)} s celkovou délkou {target_dist}."
    else:
        steps.append(
            _make_step(
                len(steps) + 1,
                "Cílový uzel nedosažitelný",
                f"Ze zdrojového uzlu {source} neexistuje v DAG cesta do cílového uzlu {target}.",
                active_nodes=[source, target],
            )
        )
        summary = f"Cílový uzel {target} není ze zdrojového uzlu {source} v DAG dosažitelný."

    rows: list[list[Any]] = []
    for v in topo:
        p_nodes, _ = _reconstruct_path(source, v, prev, prev_edge, len(node_ids))
        rows.append(
            [
                v,
                _fmt_num(dist[v]),
                prev[v] if prev[v] is not None else "–",
                " → ".join(p_nodes) if p_nodes else "Nedosažitelný",
            ]
        )

    return {
        "algorithm": "longest_path_dag",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "source": source,
            "target": target,
            "reachable": reachable,
            "distance": target_dist,
            "path": path_nodes,
            "path_edges": path_edges,
            "topological_order": topo,
            "distances": {v: (_clean_num(dist[v]) if dist[v] > -math.inf else None) for v in node_ids},
            "predecessors": prev,
        },
        "table": {
            "headers": ["Uzel", "Nejdelší vzdálenost L(v)", "Předchůdce p(v)", "Nejdelší cesta"],
            "rows": rows,
        },
        "steps": steps,
    }


def _solve_widest_path(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    source: str,
    target: str,
) -> dict[str, Any]:
    name = "Nejširší cesta (maximální kapacita / bottleneck)"
    G = _build_max_weight_nx_graph(nodes, edges, directed, weighted)
    node_ids = [n.id for n in nodes]

    cap: dict[str, float] = {u: -math.inf for u in node_ids}
    prev: dict[str, Optional[str]] = {u: None for u in node_ids}
    prev_edge: dict[str, Optional[str]] = {u: None for u in node_ids}
    cap[source] = math.inf

    settled: list[str] = []
    settled_set: set[str] = set()
    # Max-heap via negated capacity (-inf for source so it pops first)
    pq: list[tuple[float, str]] = [(-math.inf, source)]

    steps: list[dict[str, Any]] = [
        _make_step(
            1,
            "Inicializace kapacit",
            f"Nastavíme c({source}) = ∞ a pro ostatní uzly c(v) = −∞. Hledáme cestu maximalizující minimální váhu hrany.",
            active_nodes=[source],
        )
    ]

    while pq:
        neg_c, u = heapq.heappop(pq)
        c_u = -neg_c
        if u in settled_set:
            continue
        settled_set.add(u)
        settled.append(u)

        tree_edges = [eid for eid in prev_edge.values() if eid is not None]
        improved_any = False

        for v in sorted(G.neighbors(u)):
            if v == u or v in settled_set:
                continue
            edata = G[u][v]
            w = float(edata["weight"])
            eid = str(edata["id"])
            cand = w if math.isinf(c_u) else min(c_u, w)
            if cand > cap[v] + 1e-12:
                improved_any = True
                old_str = _fmt_num(cap[v])
                cap[v] = cand
                prev[v] = u
                prev_edge[v] = eid
                heapq.heappush(pq, (-cand, v))
                tree_edges = [e_id for e_id in prev_edge.values() if e_id is not None]
                steps.append(
                    _make_step(
                        len(steps) + 1,
                        f"Zlepšení kapacity hrany {u} → {v}",
                        f"Z uzlu {u} (c = {_fmt_num(c_u)}) přes hranu {eid} (váha {_fmt_num(w)}) zlepšujeme c({v}): {old_str} → {_fmt_num(cand)}.",
                        active_nodes=[u, v],
                        visited_nodes=settled,
                        active_edges=[eid],
                        accepted_edges=tree_edges,
                    )
                )

        if not improved_any:
            steps.append(
                _make_step(
                    len(steps) + 1,
                    f"Uzavření uzlu {u}",
                    f"Uzel {u} s maximální kapacitou c({u}) = {_fmt_num(c_u)} je uzavřen.",
                    active_nodes=[u],
                    visited_nodes=settled,
                    accepted_edges=tree_edges,
                )
            )

    path_nodes, path_edges = _reconstruct_path(source, target, prev, prev_edge, len(node_ids))
    reachable = bool(path_nodes)
    bottleneck_val = _clean_num(cap[target]) if (reachable and math.isfinite(cap[target])) else None

    bottleneck_edges: list[str] = []
    if reachable and bottleneck_val is not None:
        for i in range(len(path_nodes) - 1):
            u_p, v_p = path_nodes[i], path_nodes[i + 1]
            if G.has_edge(u_p, v_p) and abs(float(G[u_p][v_p]["weight"]) - float(bottleneck_val)) < 1e-9:
                bottleneck_edges.append(str(G[u_p][v_p]["id"]))

    if reachable:
        cap_label = str(bottleneck_val) if bottleneck_val is not None else "∞"
        steps.append(
            _make_step(
                len(steps) + 1,
                "Rekonstrukce nejširší cesty",
                f"Nejširší cesta z {source} do {target}: {' → '.join(path_nodes)} (kapacita úzkého hrdla = {cap_label}).",
                active_nodes=path_nodes,
                visited_nodes=settled,
                active_edges=bottleneck_edges,
                accepted_edges=path_edges,
            )
        )
        summary = f"Nejširší cesta z {source} do {target} vede přes {' → '.join(path_nodes)} s maximální kapacitou (úzkým hrdlem) {cap_label}."
    else:
        steps.append(
            _make_step(
                len(steps) + 1,
                "Cílový uzel nedosažitelný",
                f"Ze zdrojového uzlu {source} neexistuje cesta do cílového uzlu {target}.",
                active_nodes=[source, target],
                visited_nodes=settled,
            )
        )
        summary = f"Cílový uzel {target} není ze zdrojového uzlu {source} dosažitelný."

    rows: list[list[Any]] = []
    for v in node_ids:
        p_nodes, _ = _reconstruct_path(source, v, prev, prev_edge, len(node_ids))
        rows.append(
            [
                v,
                _fmt_num(cap[v]),
                prev[v] if prev[v] is not None else "–",
                " → ".join(p_nodes) if p_nodes else "Nedosažitelný",
            ]
        )

    return {
        "algorithm": "widest_path",
        "name": name,
        "valid": True,
        "error": None,
        "summary": summary,
        "result": {
            "source": source,
            "target": target,
            "reachable": reachable,
            "bottleneck_capacity": bottleneck_val,
            "capacity": bottleneck_val,
            "path": path_nodes,
            "path_edges": path_edges,
            "bottleneck_edges": bottleneck_edges,
            "capacities": {v: (_clean_num(cap[v]) if math.isfinite(cap[v]) else None) for v in node_ids},
            "predecessors": prev,
        },
        "table": {
            "headers": ["Uzel", "Max. kapacita c(v)", "Předchůdce p(v)", "Nejširší cesta"],
            "rows": rows,
        },
        "steps": steps,
    }


# ---------------------------------------------------------------------------
# Public dispatcher
# ---------------------------------------------------------------------------

def solve_algorithm(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    algorithm: str,
    source: Optional[str] = None,
    target: Optional[str] = None,
) -> dict[str, Any]:
    """Run one of the 14 supported graph algorithms and return full UI/exam payload."""
    if not nodes:
        return _error_response(algorithm, algorithm, "Graf neobsahuje žádné uzly.")

    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)

    resolved_source = node_ids[0] if not source else source
    resolved_target = node_ids[-1] if not target else target

    if resolved_source not in node_set:
        return _error_response(
            algorithm,
            algorithm,
            f"Zdrojový uzel '{resolved_source}' v grafu neexistuje.",
        )
    if resolved_target not in node_set:
        return _error_response(
            algorithm,
            algorithm,
            f"Cílový uzel '{resolved_target}' v grafu neexistuje.",
        )

    if algorithm == "dijkstra":
        return _solve_dijkstra(nodes, edges, directed, weighted, resolved_source, resolved_target)
    if algorithm == "bellman_ford":
        return _solve_bellman_ford(nodes, edges, directed, weighted, resolved_source, resolved_target)
    if algorithm == "floyd_warshall":
        return _solve_floyd_warshall(nodes, edges, directed, weighted, resolved_source, resolved_target)
    if algorithm == "longest_path_dag":
        return _solve_longest_path_dag(nodes, edges, directed, weighted, resolved_source, resolved_target)
    if algorithm == "widest_path":
        return _solve_widest_path(nodes, edges, directed, weighted, resolved_source, resolved_target)
    if algorithm == "kruskal":
        return _solve_kruskal(nodes, edges, directed, weighted)
    if algorithm == "prim":
        return _solve_prim(nodes, edges, directed, weighted, resolved_source)
    if algorithm == "max_spanning_tree":
        return _solve_max_spanning_tree(nodes, edges, directed, weighted)
    if algorithm == "bfs":
        return _solve_bfs(nodes, edges, directed, weighted, resolved_source)
    if algorithm == "dfs":
        return _solve_dfs(nodes, edges, directed, weighted, resolved_source)
    if algorithm == "topological_sort":
        return _solve_topological_sort(nodes, edges, directed, weighted)
    if algorithm == "max_flow":
        return _solve_max_flow(nodes, edges, directed, weighted, resolved_source, resolved_target)
    if algorithm == "bridges_articulations":
        return _solve_bridges_articulations(nodes, edges, directed, weighted)
    if algorithm == "bipartite":
        return _solve_bipartite(nodes, edges, directed, weighted)

    return _error_response(algorithm, algorithm, f"Neznámý algoritmus: '{algorithm}'.")
