"""Codec for MENDELU .tg graph format and initial graph layout computation."""
from __future__ import annotations

from collections import deque
import math
import re
from typing import Iterable, Sequence

import networkx as nx

from .models import EdgeModel, NodeModel

# Canvas bounding box for initial node placement
LAYOUT_X_MIN = 90.0
LAYOUT_X_MAX = 910.0
LAYOUT_Y_MIN = 80.0
LAYOUT_Y_MAX = 520.0

_NODE_RE = re.compile(r"^[uU]\s+([^\s;]+)(?:\s+(.*))?$")
_EDGE_RE = re.compile(r"^[hH]\s+([^\s;]+)\s+([><-])\s+([^\s;]+)(?:\s+(.*))?$")


def _strip_comment(line: str) -> str:
    """Remove '#' or '//' comments from a single line."""
    hash_idx = line.find("#")
    slash_idx = line.find("//")
    cut = len(line)
    if hash_idx != -1:
        cut = min(cut, hash_idx)
    if slash_idx != -1:
        cut = min(cut, slash_idx)
    return line[:cut].strip()


def _format_weight(weight: float) -> str:
    """Format numeric weight cleanly without trailing '.0' for integers."""
    if math.isfinite(weight) and float(weight).is_integer():
        return str(int(weight))
    return f"{weight:g}"


def _try_parse_number(text: str) -> float | None:
    """Return finite float value if text represents a number, else None."""
    try:
        val = float(text)
    except ValueError:
        return None
    return val if math.isfinite(val) else None


def _scale_positions(
    raw_pos: dict[str, tuple[float, float]],
    x_min: float = LAYOUT_X_MIN,
    x_max: float = LAYOUT_X_MAX,
    y_min: float = LAYOUT_Y_MIN,
    y_max: float = LAYOUT_Y_MAX,
) -> dict[str, tuple[float, float]]:
    """Linearly scale raw 2D coordinates into the target canvas bounding box."""
    if not raw_pos:
        return {}

    xs = [float(p[0]) for p in raw_pos.values()]
    ys = [float(p[1]) for p in raw_pos.values()]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    dx = max_x - min_x
    dy = max_y - min_y

    mid_x = (x_min + x_max) / 2.0
    mid_y = (y_min + y_max) / 2.0

    scaled: dict[str, tuple[float, float]] = {}
    for node_id, (px, py) in raw_pos.items():
        sx = mid_x if dx < 1e-9 else x_min + ((float(px) - min_x) / dx) * (x_max - x_min)
        sy = mid_y if dy < 1e-9 else y_min + ((float(py) - min_y) / dy) * (y_max - y_min)
        scaled[node_id] = (round(sx, 1), round(sy, 1))
    return scaled


def _dag_layout(graph: nx.DiGraph) -> dict[str, tuple[float, float]]:
    """Compute a clean left-to-right layered layout for a DAG."""
    generations = [sorted(layer) for layer in nx.topological_generations(graph)]
    num_layers = len(generations)
    raw_pos: dict[str, tuple[float, float]] = {}
    for layer_idx, layer_nodes in enumerate(generations):
        x = float(layer_idx) / max(num_layers - 1, 1)
        count = len(layer_nodes)
        for pos_idx, node_id in enumerate(layer_nodes):
            # Center single-node layers vertically at 0.5
            y = 0.5 if count == 1 else float(pos_idx) / (count - 1)
            raw_pos[node_id] = (x, y)
    return raw_pos


def _bipartite_layout(graph: nx.Graph) -> dict[str, tuple[float, float]] | None:
    """Compute a two-column bipartite layout if the graph is bipartite."""
    undirected = graph.to_undirected()
    if not nx.is_bipartite(undirected):
        return None

    left_nodes: list[str] = []
    right_nodes: list[str] = []
    for comp in nx.connected_components(undirected):
        sub = undirected.subgraph(comp)
        coloring = nx.bipartite.color(sub)
        for node_id in sorted(comp):
            if coloring[node_id] == 0:
                left_nodes.append(node_id)
            else:
                right_nodes.append(node_id)

    if not left_nodes or not right_nodes:
        return None

    raw_pos: dict[str, tuple[float, float]] = {}
    for idx, node_id in enumerate(left_nodes):
        y = 0.5 if len(left_nodes) == 1 else float(idx) / (len(left_nodes) - 1)
        raw_pos[node_id] = (0.0, y)
    for idx, node_id in enumerate(right_nodes):
        y = 0.5 if len(right_nodes) == 1 else float(idx) / (len(right_nodes) - 1)
        raw_pos[node_id] = (1.0, y)
    return raw_pos


def _is_directed_rooted_tree(
    node_ids: Sequence[str],
    edge_pairs: Sequence[tuple[str, str]],
) -> bool:
    """Return True iff the directed graph is an acyclic rooted tree (arborescence)."""
    n = len(node_ids)
    if n < 2 or len(edge_pairs) != n - 1:
        return False

    node_set = set(node_ids)
    in_deg: dict[str, int] = {nid: 0 for nid in node_ids}
    children: dict[str, list[str]] = {nid: [] for nid in node_ids}

    for u, v in edge_pairs:
        if u not in node_set or v not in node_set or u == v:
            return False
        in_deg[v] += 1
        children[u].append(v)

    roots = [nid for nid in node_ids if in_deg[nid] == 0]
    if len(roots) != 1:
        return False
    root = roots[0]
    if any(in_deg[nid] != 1 for nid in node_ids if nid != root):
        return False

    # Confirm acyclicity and full reachability from the single root
    visited: set[str] = set()
    stack = [root]
    while stack:
        curr = stack.pop()
        if curr in visited:
            return False
        visited.add(curr)
        stack.extend(children[curr])

    return len(visited) == n


def _tree_layout(
    nodes: Iterable[NodeModel | str],
    edges: Iterable[EdgeModel | tuple[str, str]],
    directed: bool = True,
    slot_hints: dict[str, int] | None = None,
) -> dict[str, tuple[float, float]]:
    """Pure-Python hierarchical top-down tree layout (zero numpy dependency).

    Places roots at the top center, levels cleanly top-to-bottom, and for binary
    trees (including heap/star notation and numeric BSTs) separates left and
    right subtrees cleanly without overlaps.
    """
    node_ids: list[str] = [
        node.id if isinstance(node, NodeModel) else str(node) for node in nodes
    ]
    if not node_ids:
        return {}
    if len(node_ids) == 1:
        return {node_ids[0]: (0.5, 0.0)}

    node_set = set(node_ids)
    edge_pairs: list[tuple[str, str]] = []
    for edge in edges:
        if isinstance(edge, EdgeModel):
            u, v = edge.source, edge.target
        else:
            u, v = str(edge[0]), str(edge[1])
        if u in node_set and v in node_set and u != v:
            edge_pairs.append((u, v))

    # Build adjacency preserving edge insertion order (deduplicated)
    adj: dict[str, list[str]] = {nid: [] for nid in node_ids}
    seen_adj: dict[str, set[str]] = {nid: set() for nid in node_ids}
    in_deg: dict[str, int] = {nid: 0 for nid in node_ids}

    for u, v in edge_pairs:
        if v not in seen_adj[u]:
            seen_adj[u].add(v)
            adj[u].append(v)
            in_deg[v] += 1
        if not directed and u not in seen_adj[v]:
            seen_adj[v].add(u)
            adj[v].append(u)

    # Identify roots and build an acyclic spanning forest via BFS
    visited: set[str] = set()
    tree_children: dict[str, list[str]] = {nid: [] for nid in node_ids}
    depth: dict[str, int] = {}
    forest_roots: list[str] = []

    if directed:
        candidate_roots = [nid for nid in node_ids if in_deg[nid] == 0]
    else:
        candidate_roots = [node_ids[0]]

    # Append remaining nodes so disconnected or cyclic components are also placed
    ordered_starts = candidate_roots + [nid for nid in node_ids if nid not in set(candidate_roots)]

    for start in ordered_starts:
        if start in visited:
            continue
        forest_roots.append(start)
        visited.add(start)
        depth[start] = 0
        queue: deque[str] = deque([start])
        while queue:
            curr = queue.popleft()
            for nxt in adj[curr]:
                if nxt not in visited:
                    visited.add(nxt)
                    depth[nxt] = depth[curr] + 1
                    tree_children[curr].append(nxt)
                    queue.append(nxt)

    # Check whether all nodes have numeric IDs (e.g., BST)
    numeric_values: dict[str, float] = {}
    all_numeric = True
    for nid in node_ids:
        parsed_num = _try_parse_number(nid)
        if parsed_num is None:
            all_numeric = False
            break
        numeric_values[nid] = parsed_num

    is_binary = all(len(tree_children[nid]) <= 2 for nid in node_ids)
    use_binary_inorder = is_binary and (bool(slot_hints) or all_numeric)

    raw_pos: dict[str, tuple[float, float]] = {}
    x_cursor = 0.0

    def _split_binary_children(parent: str) -> tuple[str | None, str | None]:
        ch = tree_children[parent]
        if not ch:
            return None, None

        if slot_hints and parent in slot_hints:
            p_idx = slot_hints[parent]
            left_idx = 2 * p_idx + 1
            right_idx = 2 * p_idx + 2
            left_node: str | None = None
            right_node: str | None = None
            unmatched: list[str] = []
            for child in ch:
                c_idx = slot_hints.get(child)
                if c_idx == left_idx and left_node is None:
                    left_node = child
                elif c_idx == right_idx and right_node is None:
                    right_node = child
                else:
                    unmatched.append(child)
            for child in unmatched:
                if left_node is None:
                    left_node = child
                elif right_node is None:
                    right_node = child
            return left_node, right_node

        if all_numeric:
            if len(ch) == 2:
                a, b = ch[0], ch[1]
                if numeric_values[a] <= numeric_values[b]:
                    return a, b
                return b, a
            only = ch[0]
            if numeric_values[only] < numeric_values[parent]:
                return only, None
            return None, only

        if len(ch) == 2:
            return ch[0], ch[1]
        return ch[0], None

    if use_binary_inorder:
        def _assign_inorder(node_id: str) -> None:
            nonlocal x_cursor
            left_node, right_node = _split_binary_children(node_id)
            if left_node is not None:
                _assign_inorder(left_node)
            raw_pos[node_id] = (x_cursor, float(depth[node_id]))
            x_cursor += 1.0
            if right_node is not None:
                _assign_inorder(right_node)

        for root_idx, root in enumerate(forest_roots):
            if root_idx > 0:
                x_cursor += 1.0
            _assign_inorder(root)
    else:
        def _assign_postorder(node_id: str) -> float:
            nonlocal x_cursor
            ch = tree_children[node_id]
            if not ch:
                my_x = x_cursor
                x_cursor += 1.0
            else:
                child_xs = [_assign_postorder(child) for child in ch]
                my_x = (child_xs[0] + child_xs[-1]) / 2.0
            raw_pos[node_id] = (my_x, float(depth[node_id]))
            return my_x

        for root_idx, root in enumerate(forest_roots):
            if root_idx > 0:
                x_cursor += 1.0
            _assign_postorder(root)

    return raw_pos


def compute_initial_layout(
    nodes: Iterable[NodeModel],
    edges: Iterable[EdgeModel],
    directed: bool,
    layout_hint: str = "auto",
    slot_hints: dict[str, int] | None = None,
) -> dict[str, tuple[float, float]]:
    """Compute clean initial (x, y) coordinates in [90..910] x [80..520]."""
    node_list = list(nodes)
    edge_list = list(edges)
    n = len(node_list)

    if n == 0:
        return {}
    if n == 1:
        return {node_list[0].id: (500.0, 300.0)}

    hint = layout_hint.lower().strip() if layout_hint else "auto"

    if n == 2 and hint != "tree":
        return {
            node_list[0].id: (260.0, 300.0),
            node_list[1].id: (740.0, 300.0),
        }

    node_ids = [node.id for node in node_list]
    edge_pairs = [(edge.source, edge.target) for edge in edge_list]

    graph: nx.Graph = nx.DiGraph() if directed else nx.Graph()
    for node in node_list:
        graph.add_node(node.id)
    for edge in edge_list:
        if edge.source in graph and edge.target in graph:
            graph.add_edge(edge.source, edge.target)

    raw_pos: dict[str, tuple[float, float]] | None = None

    if hint == "auto":
        if directed and edge_list and _is_directed_rooted_tree(node_ids, edge_pairs):
            hint = "tree"
        elif directed and edge_list and nx.is_directed_acyclic_graph(graph):
            hint = "dag"
        elif not edge_list:
            hint = "circular"
        else:
            hint = "spring"

    if hint == "tree":
        raw_pos = _tree_layout(node_list, edge_list, directed, slot_hints=slot_hints)
    elif hint == "dag" and directed and nx.is_directed_acyclic_graph(graph):
        raw_pos = _dag_layout(graph)  # type: ignore[arg-type]
    elif hint == "bipartite":
        raw_pos = _bipartite_layout(graph)
    elif hint == "circular":
        raw_pos = _circular_layout(node_ids)

    if raw_pos is None:
        raw_pos = _pure_spring_layout(node_ids, edge_pairs, iterations=100)

    if hint == "bipartite":
        return _scale_positions(raw_pos, x_min=220.0, x_max=780.0)
    if hint == "tree" and raw_pos:
        xs = [p[0] for p in raw_pos.values()]
        span_x = max(xs) - min(xs)
        if span_x <= 1.5:
            return _scale_positions(raw_pos, x_min=300.0, x_max=700.0)
        if span_x <= 3.0:
            return _scale_positions(raw_pos, x_min=190.0, x_max=810.0)
    return _scale_positions(raw_pos)


def _circular_layout(node_ids: list[str]) -> dict[str, tuple[float, float]]:
    """Pure-Python circular layout (zero numpy dependency)."""
    n = len(node_ids)
    return {
        nid: (
            math.cos(2.0 * math.pi * idx / n - math.pi / 2.0),
            math.sin(2.0 * math.pi * idx / n - math.pi / 2.0),
        )
        for idx, nid in enumerate(node_ids)
    }


def _pure_spring_layout(
    node_ids: list[str],
    edges: list[tuple[str, str]],
    iterations: int = 100,
) -> dict[str, tuple[float, float]]:
    """Deterministic pure-Python Fruchterman-Reingold layout (zero numpy dependency)."""
    n = len(node_ids)
    pos = {nid: list(coords) for nid, coords in _circular_layout(node_ids).items()}
    area = 4.0
    k = math.sqrt(area / max(n, 1))
    temp = 0.6
    unique_edges = {(u, v) for u, v in edges if u in pos and v in pos and u != v}

    for _ in range(iterations):
        disp: dict[str, list[float]] = {nid: [0.0, 0.0] for nid in node_ids}
        for i in range(n):
            u = node_ids[i]
            ux, uy = pos[u]
            for j in range(i + 1, n):
                v = node_ids[j]
                dx = ux - pos[v][0]
                dy = uy - pos[v][1]
                dist = math.hypot(dx, dy) or 1e-4
                force = (k * k) / dist
                fx, fy = (dx / dist) * force, (dy / dist) * force
                disp[u][0] += fx
                disp[u][1] += fy
                disp[v][0] -= fx
                disp[v][1] -= fy
        for u, v in unique_edges:
            dx = pos[u][0] - pos[v][0]
            dy = pos[u][1] - pos[v][1]
            dist = math.hypot(dx, dy) or 1e-4
            force = (dist * dist) / k
            fx, fy = (dx / dist) * force, (dy / dist) * force
            disp[u][0] -= fx
            disp[u][1] -= fy
            disp[v][0] += fx
            disp[v][1] += fy
        for nid in node_ids:
            dx, dy = disp[nid]
            dist = math.hypot(dx, dy) or 1e-4
            step = min(dist, temp)
            pos[nid][0] += (dx / dist) * step
            pos[nid][1] += (dy / dist) * step
        temp *= 0.94

    return {nid: (coords[0], coords[1]) for nid, coords in pos.items()}


def _parse_node_weight(tail: str | None, line_no: int) -> float | None:
    """Parse optional `[WEIGHT]` suffix of a node statement `u <ID> [WEIGHT];`."""
    if not tail:
        return None

    parts = tail.split()
    if len(parts) > 1:
        raise ValueError(
            f"Řádek {line_no}: neplatný zápis uzlu – příliš mnoho parametrů ('{tail}')."
        )

    raw_val = parts[0]
    try:
        val = float(raw_val)
    except ValueError as exc:
        raise ValueError(
            f"Řádek {line_no}: neplatná hodnota váhy uzlu '{raw_val}'."
        ) from exc
    if not math.isfinite(val):
        raise ValueError(
            f"Řádek {line_no}: váha uzlu musí být konečné číslo ('{raw_val}')."
        )
    return val


def _parse_edge_tail(tail: str | None, line_no: int) -> tuple[float | None, str | None]:
    """Parse optional `[WEIGHT] [:LABEL]` suffix of an edge statement."""
    if not tail:
        return None, None

    parts = tail.split()
    if len(parts) > 2:
        raise ValueError(
            f"Řádek {line_no}: neplatný zápis hrany – příliš mnoho parametrů ('{tail}')."
        )

    weight: float | None = None
    label: str | None = None

    for part in parts:
        if part.startswith(":"):
            if label is not None:
                raise ValueError(
                    f"Řádek {line_no}: hrana obsahuje více než jedno označení ('{tail}')."
                )
            lbl = part[1:].strip()
            if not lbl:
                raise ValueError(f"Řádek {line_no}: prázdné označení hrany po znaku ':'.")
            label = lbl
        else:
            if weight is not None:
                raise ValueError(
                    f"Řádek {line_no}: hrana obsahuje více než jednu váhu ('{tail}')."
                )
            try:
                val = float(part)
            except ValueError as exc:
                raise ValueError(
                    f"Řádek {line_no}: neplatná hodnota váhy hrany '{part}'."
                ) from exc
            if not math.isfinite(val):
                raise ValueError(
                    f"Řádek {line_no}: váha hrany musí být konečné číslo ('{part}')."
                )
            weight = val

    return weight, label


def parse_tg(tg_text: str) -> dict:
    """Parse MENDELU .tg format text into structured graph data with initial layout.

    Supports:
    - Node statements `u <ID> [WEIGHT];`
    - Edge statements `h <U> <OP> <V> [WEIGHT] [:LABEL];` with parallel edges and loops
    - Binary tree star/heap notation (`u A; u B; u *; ...` with no explicit `h` edges)
    """
    if not tg_text or not tg_text.strip():
        raise ValueError("Vstupní text ve formátu .tg je prázdný.")

    cleaned_text = tg_text.lstrip("\ufeff")

    raw_node_decls: list[tuple[str, float | None]] = []
    node_ids: list[str] = []
    node_set: set[str] = set()
    node_weights: dict[str, float | None] = {}
    raw_edges: list[tuple[str, str, float | None, str | None]] = []
    directed = False
    weighted = False

    def ensure_node(nid: str, weight: float | None = None) -> None:
        if nid not in node_set:
            node_set.add(nid)
            node_ids.append(nid)
            node_weights[nid] = weight
        elif weight is not None:
            node_weights[nid] = weight

    for line_no, raw_line in enumerate(cleaned_text.splitlines(), start=1):
        cleaned = _strip_comment(raw_line)
        if not cleaned:
            continue

        if not cleaned.endswith(";"):
            raise ValueError(
                f"Řádek {line_no}: příkaz musí být ukončen středníkem ';' ('{cleaned}')."
            )

        statements = [stmt.strip() for stmt in cleaned.split(";") if stmt.strip()]
        for stmt in statements:
            node_match = _NODE_RE.match(stmt)
            if node_match:
                nid, tail = node_match.groups()
                n_weight = _parse_node_weight(tail, line_no)
                raw_node_decls.append((nid, n_weight))
                if nid != "*":
                    ensure_node(nid, n_weight)
                continue

            edge_match = _EDGE_RE.match(stmt)
            if edge_match:
                u_id, op, v_id, tail = edge_match.groups()
                weight, label = _parse_edge_tail(tail, line_no)

                if op == ">":
                    source, target = u_id, v_id
                    directed = True
                elif op == "<":
                    source, target = v_id, u_id
                    directed = True
                else:
                    source, target = u_id, v_id

                if weight is not None:
                    weighted = True

                ensure_node(u_id)
                ensure_node(v_id)
                raw_edges.append((source, target, weight, label))
                continue

            raise ValueError(
                f"Řádek {line_no}: neplatná syntaxe .tg příkazu '{stmt}'. "
                "Očekává se 'u <ID> [VÁHA];' nebo 'h <U> <OP> <V> [VÁHA] [:POPIS];'."
            )

    has_star_placeholder = any(nid == "*" for nid, _ in raw_node_decls)
    slot_hints: dict[str, int] | None = None
    layout_hint = "auto"

    # Binary tree star/heap notation: triggered ONLY when `*` placeholders exist and no explicit `h` edges
    if has_star_placeholder and not raw_edges:
        directed = True
        layout_hint = "tree"
        slot_hints = {}
        total_slots = len(raw_node_decls)

        for idx, (nid, _) in enumerate(raw_node_decls):
            if nid != "*" and nid not in slot_hints:
                slot_hints[nid] = idx

        for idx, (parent_id, _) in enumerate(raw_node_decls):
            if parent_id == "*":
                continue
            left_idx = 2 * idx + 1
            right_idx = 2 * idx + 2
            if left_idx < total_slots:
                left_id = raw_node_decls[left_idx][0]
                if left_id != "*":
                    raw_edges.append((parent_id, left_id, None, None))
            if right_idx < total_slots:
                right_id = raw_node_decls[right_idx][0]
                if right_id != "*":
                    raw_edges.append((parent_id, right_id, None, None))

    if not node_ids and not raw_edges:
        raise ValueError("Vstupní soubor .tg neobsahuje žádné platné uzly ani hrany.")

    # Assign unique edge IDs (preserving explicit labels and all parallel edges/loops)
    used_edge_ids: set[str] = set()
    explicit_labels = {lbl for _, _, _, lbl in raw_edges if lbl is not None}
    auto_counter = 1

    edges: list[EdgeModel] = []
    for source, target, weight, explicit_label in raw_edges:
        if explicit_label is not None:
            base_id = explicit_label
            edge_id = base_id
            suffix = 2
            while edge_id in used_edge_ids:
                edge_id = f"{base_id}_{suffix}"
                suffix += 1
            used_edge_ids.add(edge_id)
            edge_label = explicit_label
        else:
            while f"h{auto_counter}" in used_edge_ids or f"h{auto_counter}" in explicit_labels:
                auto_counter += 1
            edge_id = f"h{auto_counter}"
            auto_counter += 1
            used_edge_ids.add(edge_id)
            edge_label = edge_id

        edges.append(
            EdgeModel(
                id=edge_id,
                source=source,
                target=target,
                weight=weight,
                label=edge_label,
            )
        )

    nodes = [NodeModel(id=nid, label=nid, weight=node_weights.get(nid)) for nid in node_ids]
    positions = compute_initial_layout(
        nodes,
        edges,
        directed,
        layout_hint=layout_hint,
        slot_hints=slot_hints,
    )
    for node in nodes:
        x, y = positions.get(node.id, (500.0, 300.0))
        node.x = x
        node.y = y

    return {
        "nodes": nodes,
        "edges": edges,
        "directed": directed,
        "weighted": weighted,
    }


def serialize_tg(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
) -> str:
    """Serialize nodes and edges into MENDELU .tg format (preserving weights, loops, parallel edges)."""
    lines: list[str] = []
    for node in nodes:
        if node.weight is not None:
            lines.append(f"u {node.id} {_format_weight(node.weight)};")
        else:
            lines.append(f"u {node.id};")

    op = ">" if directed else "-"

    for idx, edge in enumerate(edges, start=1):
        raw_label = (edge.label or edge.id or f"h{idx}").strip()
        clean_label = raw_label.lstrip(":") or f"h{idx}"

        parts = ["h", edge.source, op, edge.target]
        if weighted and edge.weight is not None:
            parts.append(_format_weight(edge.weight))
        parts.append(f":{clean_label}")
        lines.append(" ".join(parts) + ";")

    return "\n".join(lines)
