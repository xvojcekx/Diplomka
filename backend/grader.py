"""Property-based exam grader (Grader v2) supporting non-unique optimal solutions."""
from __future__ import annotations

import re
from typing import Any, Optional

from .algorithms import _clean_num, _edge_weight, _fmt_num, solve_algorithm
from .models import EdgeModel, GradeResponse, NodeModel


_NO_SOLUTION_KEYWORDS = {
    "neexistuje",
    "nedosažitelný",
    "nedosazitelny",
    "nedosažitelná",
    "nedosazitelna",
    "není",
    "neni",
    "nelze",
    "cyklus",
    "none",
    "no",
    "-",
    "–",
}


def _build_node_lookup(nodes: list[NodeModel]) -> tuple[dict[str, str], dict[str, str]]:
    """Return exact and lowercase maps from node id/label -> canonical node id."""
    exact: dict[str, str] = {}
    lower: dict[str, str] = {}
    for n in nodes:
        exact[n.id] = n.id
        lower[n.id.lower()] = n.id
        if n.label:
            exact.setdefault(n.label, n.id)
            lower.setdefault(n.label.lower(), n.id)
    return exact, lower


def _resolve_node(token: str, exact: dict[str, str], lower: dict[str, str]) -> Optional[str]:
    cleaned = token.strip().strip("()[]{}")
    if not cleaned:
        return None
    if cleaned in exact:
        return exact[cleaned]
    return lower.get(cleaned.lower())


def _parse_node_sequence(
    answer: str,
    nodes: list[NodeModel],
) -> tuple[Optional[list[str]], Optional[str]]:
    """Parse a sequence of node identifiers from free-form student text."""
    text = answer.strip()
    if not text:
        return None, "Odpověď je prázdná."

    # Normalize arrow and dash separators to commas
    normalized = re.sub(r"\s*(?:->|=>|→|⇒|↔|—|–|-|,|;|\n|\r)+\s*", ",", text)
    # Split on commas or remaining whitespace
    raw_tokens = [tok for chunk in normalized.split(",") for tok in chunk.split() if tok.strip()]

    if not raw_tokens:
        return None, "Nepodařilo se rozpoznat žádné uzly v zadané odpovědi."

    exact, lower = _build_node_lookup(nodes)
    parsed: list[str] = []
    unknown: list[str] = []
    for tok in raw_tokens:
        nid = _resolve_node(tok, exact, lower)
        if nid is None:
            unknown.append(tok)
        else:
            parsed.append(nid)

    if unknown:
        return (
            None,
            f"Nepodařilo se rozpoznat uzly: {', '.join(unknown)}. Zkontrolujte formát odpovědi (vyžaduje ruční kontrolu učitelem).",
        )
    return parsed, None


def _parse_mst_answer(
    answer: str,
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    weighted: bool,
) -> tuple[Optional[list[EdgeModel]], Optional[list[tuple[str, str]]], Optional[str]]:
    """Parse student MST answer as edge IDs or node pairs.

    Returns (matched_edges, nonexistent_pairs, parse_error).
    - If parse_error is not None -> ambiguous/unparseable input -> flag manual_review.
    - If nonexistent_pairs is non-empty -> valid node pairs, but edge missing in G -> wrong answer.
    """
    text = answer.strip()
    if not text:
        return None, None, "Odpověď je prázdná."

    node_exact, node_lower = _build_node_lookup(nodes)

    # Edge ID / label lookup
    edge_exact: dict[str, EdgeModel] = {}
    edge_lower: dict[str, EdgeModel] = {}
    for e in edges:
        edge_exact[e.id] = e
        edge_lower[e.id.lower()] = e
        if e.label:
            edge_exact.setdefault(e.label, e)
            edge_lower.setdefault(e.label.lower(), e)

    # Best (minimum-weight) undirected edge lookup per node pair
    pair_best_edge: dict[tuple[str, str], EdgeModel] = {}
    for e in edges:
        key = tuple(sorted((e.source, e.target)))
        w = _edge_weight(e, weighted)
        if key not in pair_best_edge or w < _edge_weight(pair_best_edge[key], weighted):
            pair_best_edge[key] = e

    # Convert parenthesized/braced pairs like "(A, B)" or "{A, B}" into "A-B" before comma splitting
    preprocessed = re.sub(
        r"[\(\{\[]\s*([^\s,\)\}\]]+)\s*[,;:\s]\s*([^\s,\)\}\]]+)\s*[\)\}\]]",
        r"\1-\2",
        text,
    )
    # Normalize unicode dashes / arrows inside pairs
    preprocessed = re.sub(r"\s*(?:<->|->|↔|→|—|–|-)\s*", "-", preprocessed)

    # Split into primary chunks by comma, semicolon, or newline
    if any(sep in preprocessed for sep in (",", ";", "\n", "\r")):
        chunks = [c.strip() for c in re.split(r"[,;\n\r]+", preprocessed) if c.strip()]
    else:
        tokens = preprocessed.split()
        if not tokens:
            return None, None, "Odpověď neobsahuje žádné hrany."
        # Decide whether space-separated tokens are individual edge IDs / dash-pairs, or flat node pairs
        all_edge_or_dash = all(
            ("-" in t) or (t in edge_exact) or (t.lower() in edge_lower) for t in tokens
        )
        if all_edge_or_dash:
            chunks = tokens
        elif len(tokens) % 2 == 0 and all(_resolve_node(t, node_exact, node_lower) is not None for t in tokens):
            chunks = [f"{tokens[i]}-{tokens[i + 1]}" for i in range(0, len(tokens), 2)]
        else:
            chunks = tokens

    if not chunks:
        return None, None, "Nepodařilo se rozpoznat žádné hrany v zadané odpovědi."

    matched_edges: list[EdgeModel] = []
    nonexistent_pairs: list[tuple[str, str]] = []
    unknown_tokens: list[str] = []

    for chunk in chunks:
        clean_chunk = chunk.strip().strip("()[]{}")
        if not clean_chunk:
            continue

        # 1) Try direct edge ID / label match
        if clean_chunk in edge_exact:
            matched_edges.append(edge_exact[clean_chunk])
            continue
        if clean_chunk.lower() in edge_lower:
            matched_edges.append(edge_lower[clean_chunk.lower()])
            continue

        # 2) Try node pair "u-v" or "u v"
        pair_parts: Optional[list[str]] = None
        if "-" in clean_chunk:
            parts = [p.strip() for p in clean_chunk.split("-") if p.strip()]
            if len(parts) == 2:
                pair_parts = parts
        elif " " in clean_chunk:
            parts = clean_chunk.split()
            if len(parts) == 2:
                pair_parts = parts
        elif len(clean_chunk) == 2:
            # Support compact notation like "AB" when single-character node IDs exist
            u_try = _resolve_node(clean_chunk[0], node_exact, node_lower)
            v_try = _resolve_node(clean_chunk[1], node_exact, node_lower)
            if u_try is not None and v_try is not None:
                pair_parts = [clean_chunk[0], clean_chunk[1]]

        if pair_parts is not None:
            u = _resolve_node(pair_parts[0], node_exact, node_lower)
            v = _resolve_node(pair_parts[1], node_exact, node_lower)
            if u is not None and v is not None:
                key = tuple(sorted((u, v)))
                if key in pair_best_edge:
                    matched_edges.append(pair_best_edge[key])
                else:
                    nonexistent_pairs.append((u, v))
                continue

        unknown_tokens.append(chunk)

    if unknown_tokens:
        return (
            None,
            None,
            f"Nepodařilo se jednoznačně rozpoznat zápis: {', '.join(unknown_tokens)}. "
            "Zadejte ID hran (např. h1, h3, h5) nebo dvojice uzlů (např. A-B, B-C). Odpověď byla označena k ruční kontrole.",
        )

    return matched_edges, nonexistent_pairs, None


# ---------------------------------------------------------------------------
# Task-specific graders
# ---------------------------------------------------------------------------

def _grade_mst(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    answer: str,
) -> GradeResponse:
    if directed:
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback="Minimální kostra grafu (MST) je definována pouze pro neorientované grafy.",
            manual_review=False,
        )

    ref = solve_algorithm(nodes, edges, directed=False, weighted=weighted, algorithm="kruskal")
    if not ref["valid"]:
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback=ref.get("error") or "Nepodařilo se vypočítat referenční kostru.",
            manual_review=True,
        )

    optimal_weight = float(ref["result"]["total_weight"])
    is_connected_graph = bool(ref["result"]["is_spanning_tree"])
    if not is_connected_graph:
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback="Graf není souvislý – kostra grafu neexistuje (lze nalézt pouze minimální pokrývající les).",
            manual_review=False,
            details={"is_connected": False},
        )
    expected_edge_count = len(ref["result"]["mst_edges"])

    matched_edges, nonexistent_pairs, parse_err = _parse_mst_answer(answer, nodes, edges, weighted)
    if parse_err is not None or matched_edges is None:
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback=parse_err or "Nepodařilo se zpracovat odpověď.",
            manual_review=True,
            details={"optimal_weight": _clean_num(optimal_weight)},
        )

    if nonexistent_pairs:
        missing_str = ", ".join(f"{u}–{v}" for u, v in nonexistent_pairs)
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback=f"Zadané hrany v grafu neexistují: {missing_str}.",
            manual_review=False,
            details={"nonexistent_pairs": nonexistent_pairs, "optimal_weight": _clean_num(optimal_weight)},
        )

    # Check duplicate edges
    seen_ids: set[str] = set()
    duplicates: list[str] = []
    for e in matched_edges:
        if e.id in seen_ids:
            duplicates.append(e.id)
        seen_ids.add(e.id)

    if duplicates:
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback=f"Odpověď obsahuje duplicitní hrany: {', '.join(duplicates)}.",
            manual_review=False,
            details={"duplicate_edges": duplicates},
        )

    # Check acyclicity & connectivity using Union-Find
    node_ids = [n.id for n in nodes]
    parent = {u: u for u in node_ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    has_cycle = False
    cycle_edges: list[str] = []
    student_weight = 0.0
    for e in matched_edges:
        student_weight += _edge_weight(e, weighted)
        if e.source == e.target:
            has_cycle = True
            cycle_edges.append(e.id)
            continue
        ra, rb = find(e.source), find(e.target)
        if ra == rb:
            has_cycle = True
            cycle_edges.append(e.id)
        else:
            parent[rb] = ra

    components = len({find(u) for u in node_ids})
    spans_all = components == int(ref["result"]["component_count"])
    correct_count = len(matched_edges) == expected_edge_count
    is_valid_tree = (not has_cycle) and spans_all and correct_count

    details = {
        "parsed_edges": [e.id for e in matched_edges],
        "student_weight": _clean_num(student_weight),
        "optimal_weight": _clean_num(optimal_weight),
        "is_acyclic": not has_cycle,
        "spans_graph": spans_all,
        "edge_count": len(matched_edges),
        "expected_edge_count": expected_edge_count,
    }

    if not is_valid_tree:
        reasons: list[str] = []
        if has_cycle:
            reasons.append(f"vybrané hrany obsahují cyklus (např. hrana {', '.join(cycle_edges[:3])})")
        if not spans_all:
            reasons.append("vybrané hrany nepropojují všechny uzly grafu (výsledek není souvislý)")
        if not correct_count:
            reasons.append(f"nesprávný počet hran ({len(matched_edges)} místo {expected_edge_count})")
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback=f"Zadané hrany netvoří platnou {'kostru' if is_connected_graph else 'pokrývající les'}: {'; '.join(reasons)}.",
            manual_review=False,
            details=details,
        )

    if abs(student_weight - optimal_weight) < 1e-9:
        return GradeResponse(
            correct=True,
            score=1.0,
            feedback=f"Výborně! Vaše řešení tvoří platnou minimální kostru grafu o optimální váze {_fmt_num(optimal_weight)}.",
            manual_review=False,
            details=details,
        )

    return GradeResponse(
        correct=False,
        score=0.5,
        feedback=(
            f"Zadané hrany tvoří platnou kostru grafu, ale její celková váha ({_fmt_num(student_weight)}) "
            f"není minimální (optimální váha MST je {_fmt_num(optimal_weight)})."
        ),
        manual_review=False,
        details=details,
    )


def _grade_shortest_path(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    answer: str,
    source: Optional[str],
    target: Optional[str],
) -> GradeResponse:
    node_ids = [n.id for n in nodes]
    src = source if source else node_ids[0]
    tgt = target if target else node_ids[-1]

    ref = solve_algorithm(
        nodes, edges, directed=directed, weighted=weighted, algorithm="bellman_ford", source=src, target=tgt
    )
    if not ref["valid"]:
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback=ref.get("error") or "Nepodařilo se vypočítat nejkratší cestu (pravděpodobně záporný cyklus).",
            manual_review=True,
        )

    reachable = bool(ref["result"]["reachable"])
    if not reachable:
        if answer.strip().lower() in _NO_SOLUTION_KEYWORDS:
            return GradeResponse(
                correct=True,
                score=1.0,
                feedback=f"Správně! Z uzlu {src} do uzlu {tgt} skutečně neexistuje žádná cesta.",
                manual_review=False,
                details={"source": src, "target": tgt, "reachable": False},
            )
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback=f"Z uzlu {src} do uzlu {tgt} neexistuje žádná cesta.",
            manual_review=False,
            details={"source": src, "target": tgt, "reachable": False},
        )

    optimal_dist = float(ref["result"]["distance"])
    seq, parse_err = _parse_node_sequence(answer, nodes)
    if parse_err is not None or seq is None:
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback=parse_err or "Nepodařilo se zpracovat zadanou cestu.",
            manual_review=True,
            details={"source": src, "target": tgt, "optimal_distance": _clean_num(optimal_dist)},
        )

    if seq[0] != src or seq[-1] != tgt:
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback=f"Cesta musí začínat v uzlu {src} a končit v uzlu {tgt} (zadáno: {seq[0]} … {seq[-1]}).",
            manual_review=False,
            details={"parsed_path": seq, "source": src, "target": tgt, "optimal_distance": _clean_num(optimal_dist)},
        )

    # Map valid directed/undirected transitions to minimum weight
    edge_min_weight: dict[tuple[str, str], float] = {}
    for e in edges:
        w = _edge_weight(e, weighted)
        pairs = [(e.source, e.target)] if directed else [(e.source, e.target), (e.target, e.source)]
        for pair in pairs:
            if pair not in edge_min_weight or w < edge_min_weight[pair]:
                edge_min_weight[pair] = w

    student_dist = 0.0
    for i in range(len(seq) - 1):
        u, v = seq[i], seq[i + 1]
        if (u, v) not in edge_min_weight:
            arrow = "→" if directed else "–"
            return GradeResponse(
                correct=False,
                score=0.0,
                feedback=f"Hrana {u} {arrow} {v} v grafu neexistuje.",
                manual_review=False,
                details={
                    "parsed_path": seq,
                    "invalid_step": [u, v],
                    "source": src,
                    "target": tgt,
                    "optimal_distance": _clean_num(optimal_dist),
                },
            )
        student_dist += edge_min_weight[(u, v)]

    details = {
        "parsed_path": seq,
        "student_distance": _clean_num(student_dist),
        "optimal_distance": _clean_num(optimal_dist),
        "source": src,
        "target": tgt,
    }
    path_str = " → ".join(seq)

    if abs(student_dist - optimal_dist) < 1e-9:
        return GradeResponse(
            correct=True,
            score=1.0,
            feedback=f"Správně! Zadaná cesta ({path_str}) je nejkratší cestou z {src} do {tgt} o délce {_fmt_num(optimal_dist)}.",
            manual_review=False,
            details=details,
        )

    return GradeResponse(
        correct=False,
        score=0.5,
        feedback=(
            f"Zadaná cesta ({path_str}) je platná cesta z {src} do {tgt}, "
            f"ale má délku {_fmt_num(student_dist)}, zatímco nejkratší délka je {_fmt_num(optimal_dist)}."
        ),
        manual_review=False,
        details=details,
    )


def _grade_topological_sort(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    answer: str,
) -> GradeResponse:
    if not directed:
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback="Topologické řazení je definováno pouze pro orientované acyklické grafy (DAG).",
            manual_review=False,
        )

    ref = solve_algorithm(nodes, edges, directed=True, weighted=weighted, algorithm="topological_sort")
    if not ref["valid"]:
        if answer.strip().lower() in _NO_SOLUTION_KEYWORDS:
            return GradeResponse(
                correct=True,
                score=1.0,
                feedback="Správně! Graf obsahuje orientovaný cyklus, takže topologické řazení neexistuje.",
                manual_review=False,
                details={"has_cycle": True},
            )
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback="Graf obsahuje orientovaný cyklus – topologické řazení neexistuje.",
            manual_review=False,
            details={"has_cycle": True},
        )

    seq, parse_err = _parse_node_sequence(answer, nodes)
    if parse_err is not None or seq is None:
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback=parse_err or "Nepodařilo se zpracovat zadané pořadí uzlů.",
            manual_review=True,
        )

    node_ids = [n.id for n in nodes]
    node_set = set(node_ids)

    seen: set[str] = set()
    duplicates: list[str] = []
    for u in seq:
        if u in seen:
            duplicates.append(u)
        seen.add(u)
    missing = [u for u in node_ids if u not in seen]

    if missing or duplicates:
        parts: list[str] = []
        if missing:
            parts.append(f"chybí uzly: {', '.join(missing)}")
        if duplicates:
            parts.append(f"duplicitní uzly: {', '.join(duplicates)}")
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback=f"Topologické pořadí musí obsahovat každý uzel grafu právě jednou ({'; '.join(parts)}).",
            manual_review=False,
            details={"parsed_order": seq, "missing_nodes": missing, "duplicate_nodes": duplicates},
        )

    pos = {u: i for i, u in enumerate(seq)}
    violated: list[list[str]] = []
    for e in edges:
        if e.source in node_set and e.target in node_set:
            if pos[e.source] >= pos[e.target]:
                violated.append([e.source, e.target])

    if violated:
        violated_str = ", ".join(f"{u} → {v}" for u, v in violated[:5])
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback=f"Zadané pořadí porušuje orientaci hran: {violated_str} (výchozí uzel musí předcházet cílovému).",
            manual_review=False,
            details={"parsed_order": seq, "violated_edges": violated},
        )

    return GradeResponse(
        correct=True,
        score=1.0,
        feedback=f"Správně! Zadané pořadí ({' → '.join(seq)}) je platným topologickým uspořádáním grafu.",
        manual_review=False,
        details={"parsed_order": seq, "violated_edges": []},
    )


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def grade_submission(
    nodes: list[NodeModel],
    edges: list[EdgeModel],
    directed: bool,
    weighted: bool,
    task_type: str,
    answer: str,
    source: Optional[str] = None,
    target: Optional[str] = None,
) -> GradeResponse:
    """Grade a student's graph theory answer using property-based verification."""
    if not nodes:
        return GradeResponse(
            correct=False,
            score=0.0,
            feedback="Graf neobsahuje žádné uzly.",
            manual_review=True,
        )

    if task_type == "mst":
        return _grade_mst(nodes, edges, directed, weighted, answer)
    if task_type == "shortest_path":
        return _grade_shortest_path(nodes, edges, directed, weighted, answer, source, target)
    if task_type == "topological_sort":
        return _grade_topological_sort(nodes, edges, directed, weighted, answer)

    return GradeResponse(
        correct=False,
        score=0.0,
        feedback=f"Nepodporovaný typ úlohy pro automatické hodnocení: '{task_type}'.",
        manual_review=True,
    )
