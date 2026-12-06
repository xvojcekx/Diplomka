"""Export utilities for MENDELU Graph Studio (.tg ZIP, UIS CSV, JSON, full analysis TXT, matrices ZIP, exam group ZIP)."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import inspect
import io
import json
import math
import re
from typing import Any, Optional
import unicodedata
import zipfile

try:
    from backend import algorithms, tg_codec
    from backend.models import ExamPackageRequest, GraphData
except ImportError:  # pragma: no cover - fallback when running from backend/
    import algorithms  # type: ignore[no-redef]
    import tg_codec  # type: ignore[no-redef]
    from models import ExamPackageRequest, GraphData  # type: ignore[no-redef]


CSV_COLUMNS = [
    "graph_id",
    "title",
    "tag",
    "seed",
    "directed",
    "weighted",
    "node_count",
    "edge_count",
    "is_connected",
    "is_bipartite",
    "is_acyclic",
    "dijkstra_summary",
    "mst_summary",
    "topological_summary",
    "tg_code",
]

KNOWN_ALGORITHM_NAMES = {
    "dijkstra",
    "bellman_ford",
    "floyd_warshall",
    "longest_path_dag",
    "widest_path",
    "kruskal",
    "prim",
    "max_spanning_tree",
    "bfs",
    "dfs",
    "topological_sort",
    "max_flow",
    "bridges_articulations",
    "bipartite",
}

KNOWN_MATRIX_TYPES = {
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
}


def safe_filename(title: str, fallback: str = "graf", max_len: int = 50) -> str:
    """Convert an arbitrary (possibly Czech) title into a safe lowercase ASCII filename slug."""
    normalized = unicodedata.normalize("NFKD", title or "")
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9]+", "_", ascii_only).strip("_").lower()
    if not slug:
        slug = fallback
    return slug[:max_len].rstrip("_") or fallback


def safe_prefix_segment(text: str, fallback: str = "Export", max_len: int = 40) -> str:
    """Convert text into a safe ASCII filename segment preserving original letter case."""
    normalized = unicodedata.normalize("NFKD", text or "")
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9]+", "_", ascii_only).strip("_")
    if not slug:
        slug = fallback
    return slug[:max_len].rstrip("_") or fallback


def _fmt_bool_cz(value: Optional[bool]) -> str:
    if value is None:
        return "N/A"
    return "Ano" if value else "Ne"


def _fmt_number(value: Any, none_str: str = "–") -> str:
    """Format numeric or symbolic values cleanly for Czech plain-text and CSV exports."""
    if value is None:
        return none_str
    if isinstance(value, bool):
        return _fmt_bool_cz(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isnan(value):
            return none_str
        if math.isinf(value):
            return "∞" if value > 0 else "-∞"
        if abs(value - round(value)) < 1e-9:
            return str(int(round(value)))
        return f"{round(value, 4):g}"
    text = str(value)
    if text.lower() in ("inf", "+inf", "infinity"):
        return "∞"
    if text.lower() in ("-inf", "-infinity"):
        return "-∞"
    return text


def _matrix_none_symbol(matrix_type: str) -> str:
    if matrix_type in ("direct_distance", "distance"):
        return "∞"
    if matrix_type in ("direct_predecessor", "predecessor"):
        return "–"
    return "0"


def _format_text_table(headers: list[str], rows: list[list[Any]]) -> str:
    """Render an aligned plain-text table suitable for Czech UTF-8 .txt reports."""
    str_headers = [str(h) for h in headers]
    str_rows = [[str(cell) for cell in row] for row in rows]
    col_count = len(str_headers)
    if col_count == 0:
        return "(Prázdná tabulka)"

    widths = [len(h) for h in str_headers]
    for row in str_rows:
        for idx in range(min(col_count, len(row))):
            widths[idx] = max(widths[idx], len(row[idx]))

    def _fmt_row(values: list[str]) -> str:
        padded: list[str] = []
        for idx in range(col_count):
            val = values[idx] if idx < len(values) else ""
            # Right-align pure numbers/short symbols except first column
            if idx > 0 and re.fullmatch(r"[-+±]?\d+(?:\.\d+)?|∞|–|0", val):
                padded.append(val.rjust(widths[idx]))
            else:
                padded.append(val.ljust(widths[idx]))
        return " | ".join(padded)

    sep = "-+-".join("-" * w for w in widths)
    lines = [_fmt_row(str_headers), sep]
    for row in str_rows:
        lines.append(_fmt_row(row))
    return "\n".join(lines)


def _rows_to_bom_csv(headers: list[str], rows: list[list[Any]]) -> str:
    """Serialize headers and rows into an Excel-ready UTF-8 with BOM CSV string."""
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    return "\ufeff" + output.getvalue()


def export_zip_tg(graphs: list[GraphData]) -> bytes:
    """Create an in-memory ZIP archive containing .tg files and a README.txt manifest."""
    buffer = io.BytesIO()
    used_names: set[str] = set()
    manifest_lines = [
        "MENDELU Graph Studio – Export grafů (.tg)",
        f"Čas exportu (UTC): {datetime.now(timezone.utc).isoformat()}",
        f"Počet grafů: {len(graphs)}",
        "=" * 64,
        "",
    ]

    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for idx, graph in enumerate(graphs, start=1):
            base = f"{safe_filename(graph.title)}_{graph.id[:8]}"
            filename = f"{base}.tg"
            counter = 2
            while filename in used_names:
                filename = f"{base}_{counter}.tg"
                counter += 1
            used_names.add(filename)

            tg_content = graph.tg_source or ""
            if tg_content and not tg_content.endswith("\n"):
                tg_content += "\n"
            zf.writestr(filename, tg_content.encode("utf-8"))

            kind = "orientovaný" if graph.directed else "neorientovaný"
            weight_str = "ohodnocený" if graph.weighted else "neohodnocený"
            seed_str = str(graph.seed) if graph.seed is not None else "-"
            tag_str = graph.tag or "-"
            manifest_lines.append(
                f"{idx}. {filename} | {graph.title} | štítek: {tag_str} | "
                f"seed: {seed_str} | {kind}, {weight_str} | "
                f"|V|={len(graph.nodes)}, |E|={len(graph.edges)}"
            )

        manifest_lines.append("")
        zf.writestr("README.txt", "\n".join(manifest_lines).encode("utf-8"))

    return buffer.getvalue()


def _extract_summary(
    result: Any, algorithm: str, fallback: str = "N/A"
) -> str:
    """Extract a compact human-readable summary string from solve_algorithm output."""
    if not isinstance(result, dict):
        return str(result) if result is not None else fallback

    if result.get("ok") is False or result.get("applicable") is False or result.get("valid") is False:
        return str(
            result.get("summary")
            or result.get("error")
            or result.get("message")
            or "Nelze použít"
        )

    if result.get("error"):
        return str(result["error"])

    if result.get("summary"):
        return str(result["summary"])

    if algorithm == "dijkstra":
        path = result.get("path")
        distance = result.get("distance")
        if path and distance is not None:
            return f"Cesta: {' -> '.join(map(str, path))} (délka {distance})"
        distances = result.get("distances")
        if isinstance(distances, dict):
            reachable = sum(1 for v in distances.values() if v is not None and v != "inf")
            return f"Dosažitelné uzly: {reachable}/{len(distances)}"

    if algorithm == "kruskal":
        total = result.get("total_weight")
        edges = result.get("edges") or result.get("tree_edges") or result.get("mst_edges")
        if total is not None:
            edge_info = f", hran: {len(edges)}" if isinstance(edges, list) else ""
            return f"Váha kostry: {total}{edge_info}"

    if algorithm == "topological_sort":
        order = result.get("order") or result.get("topological_order")
        if isinstance(order, list) and order:
            return " -> ".join(map(str, order))

    if result.get("message"):
        return str(result["message"])

    return fallback


def _call_solve_algorithm(
    graph: GraphData,
    algorithm: str,
    source: Optional[str] = None,
    target: Optional[str] = None,
) -> Any:
    """Invoke algorithms.solve_algorithm regardless of whether it takes GraphData or components."""
    params = list(inspect.signature(algorithms.solve_algorithm).parameters.keys())
    if params and params[0] == "nodes":
        return algorithms.solve_algorithm(
            graph.nodes,
            graph.edges,
            graph.directed,
            graph.weighted,
            algorithm,
            source=source,
            target=target,
        )
    return algorithms.solve_algorithm(
        graph,
        algorithm,
        source=source,
        target=target,
    )


def _safe_solve_dict(
    graph: GraphData,
    algorithm: str,
    source: Optional[str] = None,
    target: Optional[str] = None,
) -> dict[str, Any]:
    """Run algorithms.solve_algorithm safely and always return a structured dictionary."""
    if not graph.nodes:
        return {
            "algorithm": algorithm,
            "name": algorithm,
            "valid": False,
            "error": "Prázdný graf (neobsahuje žádné uzly).",
            "summary": "Prázdný graf (neobsahuje žádné uzly).",
            "result": {},
            "table": {"headers": [], "rows": []},
        }
    try:
        res = _call_solve_algorithm(graph, algorithm, source=source, target=target)
        if isinstance(res, dict):
            return res
        return {
            "algorithm": algorithm,
            "name": algorithm,
            "valid": True,
            "error": None,
            "summary": str(res),
            "result": {"value": res},
            "table": {"headers": [], "rows": []},
        }
    except Exception as exc:  # pragma: no cover - defensive guard for export
        return {
            "algorithm": algorithm,
            "name": algorithm,
            "valid": False,
            "error": str(exc),
            "summary": f"Nelze použít ({exc})",
            "result": {},
            "table": {"headers": [], "rows": []},
        }


def _safe_algorithm_summary(
    graph: GraphData,
    algorithm: str,
    source: Optional[str] = None,
    target: Optional[str] = None,
) -> str:
    """Run algorithms.solve_algorithm safely and return a concise summary string."""
    if not graph.nodes:
        return "Prázdný graf"
    try:
        res = _call_solve_algorithm(
            graph,
            algorithm,
            source=source,
            target=target,
        )
        return _extract_summary(res, algorithm)
    except ValueError as exc:
        return str(exc)
    except Exception as exc:  # pragma: no cover - defensive guard for export
        return f"N/A ({exc})"


def _fallback_compute_matrix(
    graph: GraphData,
    matrix_type: str,
    power: int = 3,
) -> dict[str, Any]:
    """Local mathematically exact fallback matrix computation if algorithms.compute_matrix is unavailable."""
    node_ids = [n.id for n in graph.nodes]
    node_idx = {nid: i for i, nid in enumerate(node_ids)}
    n = len(node_ids)
    valid_edges = [e for e in graph.edges if e.source in node_idx and e.target in node_idx]
    m = len(valid_edges)

    def _ew(edge: Any) -> float:
        if graph.weighted and edge.weight is not None:
            return float(edge.weight)
        return 1.0

    # Binary adjacency (and multiplicity for power)
    adj_bin: list[list[int]] = [[0] * n for _ in range(n)]
    adj_cnt: list[list[int]] = [[0] * n for _ in range(n)]
    adj_w: list[list[Optional[float]]] = [[None] * n for _ in range(n)]

    for e in valid_edges:
        i, j = node_idx[e.source], node_idx[e.target]
        w = _ew(e)
        adj_bin[i][j] = 1
        adj_cnt[i][j] += 1
        if adj_w[i][j] is None or w < adj_w[i][j]:  # type: ignore[operator]
            adj_w[i][j] = w
        if not graph.directed and i != j:
            adj_bin[j][i] = 1
            adj_cnt[j][i] += 1
            if adj_w[j][i] is None or w < adj_w[j][i]:  # type: ignore[operator]
                adj_w[j][i] = w

    if matrix_type == "adjacency_binary":
        return {
            "matrix_type": matrix_type,
            "title": "Matice sousednosti (binární)",
            "valid": True,
            "row_labels": node_ids,
            "col_labels": node_ids,
            "matrix": adj_bin,
        }

    if matrix_type == "adjacency_weighted":
        mat_w = [
            [0 if adj_w[i][j] is None else adj_w[i][j] for j in range(n)]
            for i in range(n)
        ]
        return {
            "matrix_type": matrix_type,
            "title": "Matice sousednosti (ohodnocená)",
            "valid": True,
            "row_labels": node_ids,
            "col_labels": node_ids,
            "matrix": mat_w,
        }

    if matrix_type == "adjacency_power":
        k = max(1, int(power))
        res_mat = [[1 if i == j else 0 for j in range(n)] for i in range(n)]
        base = [row[:] for row in adj_cnt]

        def _mat_mul(a: list[list[int]], b: list[list[int]]) -> list[list[int]]:
            out = [[0] * n for _ in range(n)]
            for r in range(n):
                for t in range(n):
                    if a[r][t] == 0:
                        continue
                    for c in range(n):
                        out[r][c] += a[r][t] * b[t][c]
            return out

        exp = k
        while exp > 0:
            if exp & 1:
                res_mat = _mat_mul(res_mat, base)
            base = _mat_mul(base, base)
            exp >>= 1
        return {
            "matrix_type": matrix_type,
            "title": f"{k}. mocnina matice sousednosti (A^{k})",
            "valid": True,
            "row_labels": node_ids,
            "col_labels": node_ids,
            "matrix": res_mat,
        }

    if matrix_type == "sign":
        sign_mat: list[list[str]] = [["0"] * n for _ in range(n)]
        for i in range(n):
            for j in range(n):
                if graph.directed:
                    fwd = adj_bin[i][j] > 0
                    bwd = adj_bin[j][i] > 0
                    if fwd and bwd:
                        sign_mat[i][j] = "±"
                    elif fwd:
                        sign_mat[i][j] = "+"
                    elif bwd:
                        sign_mat[i][j] = "-"
                    else:
                        sign_mat[i][j] = "0"
                else:
                    sign_mat[i][j] = "+" if adj_bin[i][j] > 0 else "0"
        return {
            "matrix_type": matrix_type,
            "title": "Znaménková matice",
            "valid": True,
            "row_labels": node_ids,
            "col_labels": node_ids,
            "matrix": sign_mat,
        }

    if matrix_type == "incidence":
        col_labels = [e.label or e.id for e in valid_edges]
        inc: list[list[Any]] = [[0] * m for _ in range(n)]
        for col, e in enumerate(valid_edges):
            u, v = node_idx[e.source], node_idx[e.target]
            if graph.directed:
                if u == v:
                    inc[u][col] = "±1"
                else:
                    inc[u][col] = 1
                    inc[v][col] = -1
            else:
                if u == v:
                    inc[u][col] = 2
                else:
                    inc[u][col] = 1
                    inc[v][col] = 1
        return {
            "matrix_type": matrix_type,
            "title": "Matice incidence",
            "valid": True,
            "row_labels": node_ids,
            "col_labels": col_labels,
            "matrix": inc,
        }

    if matrix_type in ("direct_distance", "direct_predecessor"):
        dd: list[list[Optional[float]]] = [
            [0.0 if i == j else adj_w[i][j] for j in range(n)]
            for i in range(n)
        ]
        if matrix_type == "direct_distance":
            return {
                "matrix_type": matrix_type,
                "title": "Matice přímých délek",
                "valid": True,
                "row_labels": node_ids,
                "col_labels": node_ids,
                "matrix": dd,
            }
        dp: list[list[Optional[str]]] = [
            [node_ids[i] if (i != j and adj_w[i][j] is not None) else None for j in range(n)]
            for i in range(n)
        ]
        return {
            "matrix_type": matrix_type,
            "title": "Matice přímých předchůdců",
            "valid": True,
            "row_labels": node_ids,
            "col_labels": node_ids,
            "matrix": dp,
        }

    if matrix_type in ("distance", "predecessor"):
        dist: list[list[float]] = [
            [0.0 if i == j else (adj_w[i][j] if adj_w[i][j] is not None else math.inf) for j in range(n)]
            for i in range(n)
        ]
        pred: list[list[Optional[str]]] = [
            [node_ids[i] if (i != j and adj_w[i][j] is not None) else None for j in range(n)]
            for i in range(n)
        ]
        for k_idx in range(n):
            for i in range(n):
                if math.isinf(dist[i][k_idx]):
                    continue
                for j in range(n):
                    if math.isinf(dist[k_idx][j]):
                        continue
                    cand = dist[i][k_idx] + dist[k_idx][j]
                    if cand < dist[i][j] - 1e-12:
                        dist[i][j] = cand
                        pred[i][j] = pred[k_idx][j]

        has_neg_cycle = any(dist[i][i] < -1e-9 for i in range(n))
        if has_neg_cycle:
            return {
                "matrix_type": matrix_type,
                "title": "Matice vzdáleností (Floyd–Warshall)" if matrix_type == "distance" else "Matice předchůdců (Floyd–Warshall)",
                "valid": False,
                "error": "Graf obsahuje záporný cyklus – matici Floyd–Warshall nelze sestrojit.",
                "row_labels": node_ids,
                "col_labels": node_ids,
                "matrix": [],
            }

        if matrix_type == "distance":
            clean_dist: list[list[Optional[float]]] = [
                [None if math.isinf(dist[i][j]) else dist[i][j] for j in range(n)]
                for i in range(n)
            ]
            return {
                "matrix_type": matrix_type,
                "title": "Matice vzdáleností (Floyd–Warshall)",
                "valid": True,
                "row_labels": node_ids,
                "col_labels": node_ids,
                "matrix": clean_dist,
            }
        return {
            "matrix_type": matrix_type,
            "title": "Matice předchůdců (Floyd–Warshall)",
            "valid": True,
            "row_labels": node_ids,
            "col_labels": node_ids,
            "matrix": pred,
        }

    if matrix_type == "laplacian":
        lap: list[list[int]] = [[0] * n for _ in range(n)]
        for i in range(n):
            deg = 0
            for j in range(n):
                if i != j and adj_cnt[i][j] > 0:
                    lap[i][j] = -adj_cnt[i][j]
                    deg += adj_cnt[i][j]
            lap[i][i] = deg
        return {
            "matrix_type": matrix_type,
            "title": "Laplaceova matice",
            "valid": True,
            "row_labels": node_ids,
            "col_labels": node_ids,
            "matrix": lap,
        }

    return {
        "matrix_type": matrix_type,
        "title": matrix_type,
        "valid": False,
        "error": f"Nepodporovaný typ matice: {matrix_type}",
        "row_labels": [],
        "col_labels": [],
        "matrix": [],
    }


def _normalize_matrix_payload(
    raw: Any,
    matrix_type: str,
    default_title: str,
) -> dict[str, Any]:
    """Normalize matrix response dictionaries from algorithms.compute_matrix or local fallback."""
    if not isinstance(raw, dict):
        return {
            "matrix_type": matrix_type,
            "title": default_title,
            "valid": False,
            "error": "Neplatný výsledek výpočtu matice.",
            "row_labels": [],
            "col_labels": [],
            "matrix": [],
        }

    matrix = raw.get("matrix")
    if matrix is None:
        matrix = raw.get("data")
    if matrix is None:
        matrix = []

    row_labels = (
        raw.get("row_labels")
        if raw.get("row_labels") is not None
        else (raw.get("labels") if raw.get("labels") is not None else [])
    )
    col_labels = (
        raw.get("col_labels")
        if raw.get("col_labels") is not None
        else (raw.get("labels") if raw.get("labels") is not None else row_labels)
    )

    valid = raw.get("valid")
    if valid is None:
        valid = raw.get("ok", True)
    error = raw.get("error")
    if bool(raw.get("has_negative_cycle")) and matrix_type in ("distance", "predecessor"):
        valid = False
        error = error or raw.get("note") or "Graf obsahuje záporný cyklus."
    if error and not matrix:
        valid = False

    return {
        "matrix_type": raw.get("matrix_type", matrix_type),
        "title": str(raw.get("title") or raw.get("name") or default_title),
        "valid": bool(valid),
        "error": error,
        "row_labels": list(row_labels),
        "col_labels": list(col_labels),
        "matrix": matrix,
        "raw": raw,
    }


def _get_matrix(
    graph: GraphData,
    matrix_type: str,
    power: int = 3,
    default_title: str = "",
) -> dict[str, Any]:
    """Compute a graph matrix using algorithms.compute_matrix when available, else local fallback."""
    title = default_title or matrix_type
    if hasattr(algorithms, "compute_matrix"):
        try:
            sig = inspect.signature(algorithms.compute_matrix)
            params = list(sig.parameters.keys())
            kwargs: dict[str, Any] = {}
            if "power" in params:
                kwargs["power"] = power
            if params and params[0] == "nodes":
                raw = algorithms.compute_matrix(
                    graph.nodes,
                    graph.edges,
                    graph.directed,
                    graph.weighted,
                    matrix_type,
                    **kwargs,
                )
            else:
                raw = algorithms.compute_matrix(graph, matrix_type, **kwargs)
            return _normalize_matrix_payload(raw, matrix_type, title)
        except Exception:
            pass
    raw = _fallback_compute_matrix(graph, matrix_type, power=power)
    return _normalize_matrix_payload(raw, matrix_type, title)


def _matrix_to_table_data(
    mat_payload: dict[str, Any],
    corner_label: str = "Uzel",
) -> tuple[list[str], list[list[str]]]:
    """Convert normalized matrix payload into (headers, string_rows)."""
    matrix_type = str(mat_payload.get("matrix_type") or "")
    none_sym = _matrix_none_symbol(matrix_type)
    row_labels: list[str] = [str(r) for r in mat_payload.get("row_labels", [])]
    col_labels: list[str] = [str(c) for c in mat_payload.get("col_labels", [])]
    matrix = mat_payload.get("matrix") or []

    headers = [corner_label] + col_labels
    rows: list[list[str]] = []
    for r_idx, row in enumerate(matrix):
        r_lbl = row_labels[r_idx] if r_idx < len(row_labels) else str(r_idx + 1)
        formatted_row = [r_lbl] + [_fmt_number(cell, none_str=none_sym) for cell in row]
        rows.append(formatted_row)
    return headers, rows


def _compute_node_details(graph: GraphData) -> list[dict[str, Any]]:
    """Compute per-node degrees, predecessors, successors, and incident edges directly from graph data."""
    node_ids = [n.id for n in graph.nodes]
    node_set = set(node_ids)
    valid_edges = [e for e in graph.edges if e.source in node_set and e.target in node_set]

    in_deg = {u: 0 for u in node_ids}
    out_deg = {u: 0 for u in node_ids}
    undir_deg = {u: 0 for u in node_ids}
    preds: dict[str, list[str]] = {u: [] for u in node_ids}
    succs: dict[str, list[str]] = {u: [] for u in node_ids}
    incident: dict[str, list[str]] = {u: [] for u in node_ids}

    for e in valid_edges:
        elbl = e.label or e.id
        if graph.directed:
            out_deg[e.source] += 1
            in_deg[e.target] += 1
            if e.target not in succs[e.source]:
                succs[e.source].append(e.target)
            if e.source not in preds[e.target]:
                preds[e.target].append(e.source)
            incident[e.source].append(elbl)
            if e.target != e.source:
                incident[e.target].append(elbl)
        else:
            if e.source == e.target:
                undir_deg[e.source] += 2
                if e.source not in preds[e.source]:
                    preds[e.source].append(e.source)
                if e.source not in succs[e.source]:
                    succs[e.source].append(e.source)
                incident[e.source].append(elbl)
            else:
                undir_deg[e.source] += 1
                undir_deg[e.target] += 1
                if e.target not in succs[e.source]:
                    succs[e.source].append(e.target)
                if e.target not in preds[e.source]:
                    preds[e.source].append(e.target)
                if e.source not in succs[e.target]:
                    succs[e.target].append(e.source)
                if e.source not in preds[e.target]:
                    preds[e.target].append(e.source)
                incident[e.source].append(elbl)
                incident[e.target].append(elbl)

    details: list[dict[str, Any]] = []
    for node in graph.nodes:
        u = node.id
        if graph.directed:
            d_in = in_deg[u]
            d_out = out_deg[u]
            d_tot = d_in + d_out
        else:
            d_in = undir_deg[u]
            d_out = undir_deg[u]
            d_tot = undir_deg[u]
        details.append(
            {
                "id": u,
                "label": node.label,
                "weight": node.weight,
                "in_degree": d_in,
                "out_degree": d_out,
                "degree": d_tot,
                "predecessors": preds[u],
                "successors": succs[u],
                "incident_edges": incident[u],
            }
        )
    return details


def _get_bst_status(graph: GraphData, props: dict[str, Any]) -> dict[str, Any]:
    """Determine BST status using properties or algorithms.perform_bst_operation if available."""
    if isinstance(props.get("bst"), dict):
        return dict(props["bst"])
    if "is_bst" in props:
        tree_roots = props.get("tree_roots")
        inferred_root = props.get("bst_root")
        if inferred_root is None and isinstance(tree_roots, list) and len(tree_roots) == 1:
            inferred_root = tree_roots[0]
        return {
            "is_bst": bool(props.get("is_bst")),
            "root": inferred_root,
            "message": props.get("bst_message") or ("Platný BST" if props.get("is_bst") else "Není BST"),
        }
    if hasattr(algorithms, "perform_bst_operation"):
        try:
            sig = inspect.signature(algorithms.perform_bst_operation)
            params = list(sig.parameters.keys())
            if params and params[0] == "nodes":
                call_args: dict[str, Any] = {
                    "nodes": graph.nodes,
                    "edges": graph.edges,
                    "directed": graph.directed,
                    "weighted": graph.weighted,
                    "operation": "check",
                }
                filtered = {k: v for k, v in call_args.items() if k in params}
                res = algorithms.perform_bst_operation(**filtered)
            else:
                res = algorithms.perform_bst_operation(graph, operation="check")
            if isinstance(res, dict):
                return {
                    "is_bst": bool(res.get("is_bst", False)),
                    "root": res.get("root"),
                    "message": str(res.get("message") or ("Platný BST" if res.get("is_bst") else "Není BST")),
                }
        except Exception:
            pass
    return {"is_bst": None, "root": None, "message": "Neověřeno"}


def _build_mendelu_properties(graph: GraphData) -> dict[str, Any]:
    """Assemble all 10 MENDELU properties plus extended structural properties."""
    props = dict(graph.properties or {})
    if not props and hasattr(algorithms, "compute_properties"):
        try:
            params = list(inspect.signature(algorithms.compute_properties).parameters.keys())
            if params and params[0] == "nodes":
                props = algorithms.compute_properties(
                    graph.nodes, graph.edges, graph.directed, graph.weighted
                )
            else:
                props = algorithms.compute_properties(graph)
        except Exception:
            props = {}

    has_loops = bool(props.get("has_loops", any(e.source == e.target for e in graph.edges)))
    if "has_multiedges" in props:
        has_multiedges = bool(props["has_multiedges"])
    else:
        seen: set[tuple[str, str]] = set()
        has_multiedges = False
        for e in graph.edges:
            pair = (e.source, e.target) if graph.directed else tuple(sorted((e.source, e.target)))
            if pair in seen:
                has_multiedges = True
                break
            seen.add(pair)

    is_prosty = bool(props.get("is_prosty", not has_multiedges))
    is_simple = bool(props.get("is_simple", (not has_loops) and (not has_multiedges)))

    # Negative cycle check via props or distance matrix
    if "has_negative_cycle" in props:
        has_negative_cycle: Optional[bool] = bool(props["has_negative_cycle"])
    elif "distance_matrix" in props and props.get("distance_matrix") is None and graph.weighted and any(
        e.weight is not None and e.weight < 0 for e in graph.edges
    ):
        has_negative_cycle = True
    else:
        dist_mat = _get_matrix(graph, "distance")
        has_negative_cycle = (not dist_mat["valid"]) and bool(
            graph.weighted and any(e.weight is not None and e.weight < 0 for e in graph.edges)
        )

    bst_info = _get_bst_status(graph, props)

    return {
        "weighted": graph.weighted,
        "directed": graph.directed,
        "is_connected": props.get("is_connected"),
        "is_weakly_connected": props.get("is_weakly_connected", props.get("is_connected")),
        "is_strongly_connected": props.get("is_strongly_connected"),
        "is_prosty": is_prosty,
        "is_simple": is_simple,
        "is_planar": props.get("is_planar"),
        "is_finite": True,
        "is_complete": props.get("is_complete"),
        "is_regular": props.get("is_regular"),
        "is_bipartite": props.get("is_bipartite"),
        "has_loops": has_loops,
        "has_multiedges": has_multiedges,
        "is_acyclic": props.get("is_acyclic"),
        "is_tree": props.get("is_tree"),
        "is_eulerian": props.get("is_eulerian"),
        "has_negative_cycle": has_negative_cycle,
        "density": props.get("density"),
        "diameter": props.get("diameter"),
        "spanning_tree_count": props.get("spanning_tree_count"),
        "bst": bst_info,
    }


def _compute_extremes(
    graph: GraphData,
    node_details: list[dict[str, Any]],
    dist_payload: dict[str, Any],
    pred_payload: dict[str, Any],
) -> dict[str, Any]:
    """Compute degree extremes, edge weight extremes, and globally shortest path."""
    extremes: dict[str, Any] = {}

    if node_details:
        max_d = max(nd["degree"] for nd in node_details)
        min_d = min(nd["degree"] for nd in node_details)
        extremes["max_degree"] = {
            "value": max_d,
            "nodes": [nd["id"] for nd in node_details if nd["degree"] == max_d],
        }
        extremes["min_degree"] = {
            "value": min_d,
            "nodes": [nd["id"] for nd in node_details if nd["degree"] == min_d],
        }
        if graph.directed:
            max_in = max(nd["in_degree"] for nd in node_details)
            min_in = min(nd["in_degree"] for nd in node_details)
            max_out = max(nd["out_degree"] for nd in node_details)
            min_out = min(nd["out_degree"] for nd in node_details)
            extremes["max_in_degree"] = {
                "value": max_in,
                "nodes": [nd["id"] for nd in node_details if nd["in_degree"] == max_in],
            }
            extremes["min_in_degree"] = {
                "value": min_in,
                "nodes": [nd["id"] for nd in node_details if nd["in_degree"] == min_in],
            }
            extremes["max_out_degree"] = {
                "value": max_out,
                "nodes": [nd["id"] for nd in node_details if nd["out_degree"] == max_out],
            }
            extremes["min_out_degree"] = {
                "value": min_out,
                "nodes": [nd["id"] for nd in node_details if nd["out_degree"] == min_out],
            }

    weighted_edges = [e for e in graph.edges if e.weight is not None]
    if graph.weighted and weighted_edges:
        max_w = max(float(e.weight) for e in weighted_edges if e.weight is not None)
        min_w = min(float(e.weight) for e in weighted_edges if e.weight is not None)
        op = "→" if graph.directed else "–"
        extremes["max_edge_weight"] = {
            "value": max_w,
            "edges": [
                f"{e.label or e.id} ({e.source} {op} {e.target})"
                for e in weighted_edges
                if e.weight is not None and abs(float(e.weight) - max_w) < 1e-9
            ],
        }
        extremes["min_edge_weight"] = {
            "value": min_w,
            "edges": [
                f"{e.label or e.id} ({e.source} {op} {e.target})"
                for e in weighted_edges
                if e.weight is not None and abs(float(e.weight) - min_w) < 1e-9
            ],
        }

    # Globally shortest path among distinct pairs (u != v)
    if dist_payload.get("valid") and dist_payload.get("matrix"):
        labels = [str(lbl) for lbl in dist_payload.get("row_labels", [])]
        mat = dist_payload["matrix"]
        pred_mat = pred_payload.get("matrix") if pred_payload.get("valid") else None
        idx_map = {lbl: i for i, lbl in enumerate(labels)}

        best_val: Optional[float] = None
        best_pair: Optional[tuple[int, int]] = None
        for i in range(len(labels)):
            for j in range(len(labels)):
                if i == j:
                    continue
                val = mat[i][j]
                if val is None:
                    continue
                try:
                    num = float(val)
                except (TypeError, ValueError):
                    continue
                if math.isnan(num) or math.isinf(num):
                    continue
                if best_val is None or num < best_val:
                    best_val = num
                    best_pair = (i, j)

        if best_pair is not None and best_val is not None:
            si, ti = best_pair
            path_nodes: list[str] = [labels[si], labels[ti]]
            if pred_mat and si < len(pred_mat) and ti < len(pred_mat[si]):
                reconstructed: list[str] = [labels[ti]]
                curr = labels[ti]
                guard = 0
                while curr != labels[si] and guard <= len(labels):
                    ci = idx_map.get(curr)
                    if ci is None:
                        break
                    prev_node = pred_mat[si][ci]
                    if not prev_node or prev_node == "–":
                        break
                    reconstructed.append(str(prev_node))
                    curr = str(prev_node)
                    guard += 1
                if reconstructed[-1] == labels[si]:
                    reconstructed.reverse()
                    path_nodes = reconstructed
            extremes["global_shortest_path"] = {
                "source": labels[si],
                "target": labels[ti],
                "distance": best_val,
                "path": path_nodes,
            }
    elif not dist_payload.get("valid") and dist_payload.get("error"):
        extremes["global_shortest_path_error"] = dist_payload["error"]

    return extremes


def export_csv_uis(graphs: list[GraphData]) -> str:
    """Create a UTF-8 with BOM CSV suitable for UIS and Microsoft Excel."""
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)

    for graph in graphs:
        props = graph.properties or {}
        is_connected = props.get("is_connected", props.get("connected", ""))
        is_bipartite = props.get("is_bipartite", props.get("bipartite", ""))
        is_acyclic = props.get("is_acyclic", props.get("acyclic", ""))

        source = graph.nodes[0].id if graph.nodes else None
        target = graph.nodes[-1].id if len(graph.nodes) >= 2 else None

        dijkstra_summary = _safe_algorithm_summary(
            graph, "dijkstra", source=source, target=target
        )
        mst_summary = _safe_algorithm_summary(graph, "kruskal")
        topological_summary = _safe_algorithm_summary(graph, "topological_sort")

        writer.writerow(
            [
                graph.id,
                graph.title,
                graph.tag,
                "" if graph.seed is None else graph.seed,
                graph.directed,
                graph.weighted,
                len(graph.nodes),
                len(graph.edges),
                is_connected,
                is_bipartite,
                is_acyclic,
                dijkstra_summary,
                mst_summary,
                topological_summary,
                graph.tg_source,
            ]
        )

    return "\ufeff" + output.getvalue()


def export_json(graphs: list[GraphData]) -> str:
    """Export graphs including their computed properties as pretty-printed JSON."""
    payload = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "count": len(graphs),
        "graphs": [graph.model_dump() for graph in graphs],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def export_full_analysis_txt(
    graph: GraphData,
    source: Optional[str] = None,
    target: Optional[str] = None,
) -> str:
    """Generate a complete, structured Czech plain-text analysis report (_analyza.txt)."""
    node_ids = [n.id for n in graph.nodes]
    node_set = set(node_ids)
    resolved_source = source if (source and source in node_set) else (node_ids[0] if node_ids else None)
    resolved_target = (
        target
        if (target and target in node_set)
        else (node_ids[-1] if len(node_ids) >= 2 else resolved_source)
    )

    mprops = _build_mendelu_properties(graph)
    node_details = _compute_node_details(graph)

    matrix_specs = [
        ("adjacency_binary", "Matice sousednosti – binární (A)", "Uzel"),
        ("adjacency_weighted", "Matice sousednosti – ohodnocená (W)", "Uzel"),
        ("adjacency_power", "3. mocnina matice sousednosti (A³)", "Uzel"),
        ("sign", "Znaménková matice", "Uzel"),
        ("incidence", "Matice incidence (uzly × hrany)", "Uzel \\ Hrana"),
        ("distance", "Matice vzdáleností (Floyd–Warshall)", "Uzel"),
        ("predecessor", "Matice předchůdců (Floyd–Warshall)", "Uzel"),
    ]
    computed_matrices: dict[str, dict[str, Any]] = {}
    for mtype, mtitle, _ in matrix_specs:
        computed_matrices[mtype] = _get_matrix(graph, mtype, power=3, default_title=mtitle)

    extremes = _compute_extremes(
        graph,
        node_details,
        computed_matrices["distance"],
        computed_matrices["predecessor"],
    )

    lines: list[str] = []
    sep_major = "=" * 74
    sep_minor = "-" * 74

    # ------------------------------------------------------------------
    # Header
    # ------------------------------------------------------------------
    lines.append(sep_major)
    lines.append("MENDELU GRAPH STUDIO – KOMPLETNÍ ANALÝZA GRAFU")
    lines.append(sep_major)
    lines.append(f"Název grafu : {graph.title}")
    lines.append(f"Štítek      : {graph.tag or '–'}")
    lines.append(f"Seed        : {graph.seed if graph.seed is not None else '–'}")
    lines.append(f"ID grafu    : {graph.id}")
    lines.append(
        f"Typ grafu   : {'Orientovaný' if graph.directed else 'Neorientovaný'}, "
        f"{'Ohodnocený' if graph.weighted else 'Neohodnocený'}"
    )
    lines.append(f"Počet uzlů  : |V| = {len(graph.nodes)}")
    lines.append(f"Počet hran  : |E| = {len(graph.edges)}")
    lines.append(f"Vygenerováno: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    lines.append("")

    # ------------------------------------------------------------------
    # 1. All 10 MENDELU properties + extended properties
    # ------------------------------------------------------------------
    lines.append(sep_minor)
    lines.append("1. VLASTNOSTI GRAFU (10 ZÁKLADNÍCH VLASTNOSTÍ MENDELU + ROZŠÍŘENÍ)")
    lines.append(sep_minor)

    if graph.directed:
        if mprops["is_strongly_connected"]:
            conn_desc = "Silně souvislý (a tedy i slabě souvislý)"
        elif mprops["is_connected"]:
            conn_desc = "Slabě souvislý (není silně souvislý)"
        else:
            conn_desc = "Nesouvislý"
    else:
        conn_desc = "Souvislý" if mprops["is_connected"] else "Nesouvislý"

    reg_desc = _fmt_bool_cz(mprops["is_regular"])
    if mprops["is_regular"] and node_details:
        reg_k = node_details[0]["in_degree"] if graph.directed else node_details[0]["degree"]
        reg_desc = f"Ano (k = {reg_k})"

    bst_info = mprops["bst"]
    if bst_info.get("is_bst") is True:
        root_txt = f" (kořen: {bst_info.get('root')})" if bst_info.get("root") else ""
        bst_desc = f"Platný BST{root_txt}"
    elif bst_info.get("is_bst") is False:
        bst_desc = f"Není BST ({bst_info.get('message', '')})".rstrip(" ()")
    else:
        bst_desc = str(bst_info.get("message") or "Neověřeno")

    spanning_txt = (
        str(mprops["spanning_tree_count"])
        if mprops["spanning_tree_count"] is not None
        else "N/A (vyžaduje neorientovaný jednoduchý souvislý graf s |V| ≤ 25)"
    )

    lines.append(f"  1. Ohodnocený          : {_fmt_bool_cz(mprops['weighted'])}")
    lines.append(f"  2. Orientovaný         : {_fmt_bool_cz(mprops['directed'])}")
    lines.append(f"  3. Souvislost          : {conn_desc}")
    if graph.directed:
        lines.append(f"     - Slabě souvislý    : {_fmt_bool_cz(mprops['is_weakly_connected'])}")
        lines.append(f"     - Silně souvislý    : {_fmt_bool_cz(mprops['is_strongly_connected'])}")
    lines.append(f"  4. Prostý              : {_fmt_bool_cz(mprops['is_prosty'])} (bez násobných hran)")
    lines.append(f"  5. Jednoduchý          : {_fmt_bool_cz(mprops['is_simple'])} (bez smyček a násobných hran)")
    lines.append(f"  6. Rovinný             : {_fmt_bool_cz(mprops['is_planar'])}")
    lines.append(f"  7. Konečný             : {_fmt_bool_cz(mprops['is_finite'])}")
    lines.append(f"  8. Úplný               : {_fmt_bool_cz(mprops['is_complete'])}")
    lines.append(f"  9. Regulární           : {reg_desc}")
    lines.append(f" 10. Bipartitní          : {_fmt_bool_cz(mprops['is_bipartite'])}")
    lines.append("")
    lines.append("Doplňkové charakteristiky:")
    lines.append(f"  - Obsahuje smyčky      : {_fmt_bool_cz(mprops['has_loops'])}")
    lines.append(f"  - Obsahuje násobné hr. : {_fmt_bool_cz(mprops['has_multiedges'])}")
    lines.append(f"  - Záporný cyklus       : {_fmt_bool_cz(mprops['has_negative_cycle'])}")
    lines.append(f"  - Počet koster         : {spanning_txt}")
    lines.append(f"  - Stav BST             : {bst_desc}")
    lines.append(f"  - Acyklický            : {_fmt_bool_cz(mprops['is_acyclic'])}")
    lines.append(f"  - Strom                : {_fmt_bool_cz(mprops['is_tree'])}")
    lines.append(f"  - Eulerovský           : {_fmt_bool_cz(mprops['is_eulerian'])}")
    lines.append(f"  - Hustota grafu        : {_fmt_number(mprops['density'])}")
    lines.append(f"  - Průměr grafu (hrany) : {_fmt_number(mprops['diameter'])}")
    lines.append("")

    # ------------------------------------------------------------------
    # 2. Node summary table
    # ------------------------------------------------------------------
    lines.append(sep_minor)
    lines.append("2. SOUHRNNÁ TABULKA UZLŮ")
    lines.append(sep_minor)
    if node_details:
        has_node_weights = any(nd["weight"] is not None for nd in node_details)
        node_headers = ["Uzel", "d⁻", "d⁺", "d", "Předchůdci", "Následníci", "Incidentní hrany"]
        if has_node_weights:
            node_headers.insert(1, "Váha")
        node_rows: list[list[Any]] = []
        for nd in node_details:
            row = [
                nd["id"],
                nd["in_degree"],
                nd["out_degree"],
                nd["degree"],
                ", ".join(nd["predecessors"]) if nd["predecessors"] else "–",
                ", ".join(nd["successors"]) if nd["successors"] else "–",
                ", ".join(nd["incident_edges"]) if nd["incident_edges"] else "–",
            ]
            if has_node_weights:
                row.insert(1, _fmt_number(nd["weight"]))
            node_rows.append(row)
        lines.append(_format_text_table(node_headers, node_rows))
    else:
        lines.append("(Graf neobsahuje žádné uzly.)")
    lines.append("")

    # ------------------------------------------------------------------
    # 3. Extremes
    # ------------------------------------------------------------------
    lines.append(sep_minor)
    lines.append("3. EXTRÉMY GRAFU")
    lines.append(sep_minor)
    if "max_degree" in extremes:
        lines.append(
            f"  - Maximální stupeň uzlu d(v) : {extremes['max_degree']['value']} "
            f"(uzly: {', '.join(extremes['max_degree']['nodes'])})"
        )
        lines.append(
            f"  - Minimální stupeň uzlu d(v) : {extremes['min_degree']['value']} "
            f"(uzly: {', '.join(extremes['min_degree']['nodes'])})"
        )
        if graph.directed and "max_in_degree" in extremes:
            lines.append(
                f"  - Max / Min vstupní d⁻(v)    : {extremes['max_in_degree']['value']} "
                f"({', '.join(extremes['max_in_degree']['nodes'])}) / "
                f"{extremes['min_in_degree']['value']} ({', '.join(extremes['min_in_degree']['nodes'])})"
            )
            lines.append(
                f"  - Max / Min výstupní d⁺(v)   : {extremes['max_out_degree']['value']} "
                f"({', '.join(extremes['max_out_degree']['nodes'])}) / "
                f"{extremes['min_out_degree']['value']} ({', '.join(extremes['min_out_degree']['nodes'])})"
            )
    else:
        lines.append("  - Stupně uzlů                : N/A (prázdný graf)")

    if "max_edge_weight" in extremes:
        lines.append(
            f"  - Maximální váha hrany       : {_fmt_number(extremes['max_edge_weight']['value'])} "
            f"({', '.join(extremes['max_edge_weight']['edges'])})"
        )
        lines.append(
            f"  - Minimální váha hrany       : {_fmt_number(extremes['min_edge_weight']['value'])} "
            f"({', '.join(extremes['min_edge_weight']['edges'])})"
        )
    else:
        lines.append("  - Váhy hran                  : Graf není ohodnocený nebo nemá hrany.")

    if "global_shortest_path" in extremes:
        gsp = extremes["global_shortest_path"]
        lines.append(
            f"  - Globálně nejkratší cesta   : {gsp['source']} → {gsp['target']} "
            f"(délka {_fmt_number(gsp['distance'])}, trasa: {' → '.join(gsp['path'])})"
        )
    elif "global_shortest_path_error" in extremes:
        lines.append(f"  - Globálně nejkratší cesta   : {extremes['global_shortest_path_error']}")
    else:
        lines.append("  - Globálně nejkratší cesta   : Neexistuje žádná cesta mezi dvěma různými uzly.")
    lines.append("")

    # ------------------------------------------------------------------
    # 4. Key matrices
    # ------------------------------------------------------------------
    lines.append(sep_minor)
    lines.append("4. KLÍČOVÉ MATICE GRAFU")
    lines.append(sep_minor)
    for mtype, mtitle, corner in matrix_specs:
        mp = computed_matrices[mtype]
        lines.append(f"### {mp.get('title') or mtitle}")
        if not mp["valid"]:
            lines.append(f"  Nelze zobrazit: {mp.get('error') or 'Matice není pro tento graf definována.'}")
        elif not mp["matrix"] or (mtype == "incidence" and not mp["col_labels"]):
            lines.append("  (Matice je prázdná – graf nemá uzly nebo hrany.)")
        else:
            headers, rows = _matrix_to_table_data(mp, corner_label=corner)
            lines.append(_format_text_table(headers, rows))
        lines.append("")

    # ------------------------------------------------------------------
    # 5. Key algorithm summaries
    # ------------------------------------------------------------------
    lines.append(sep_minor)
    lines.append("5. SOUHRN KLÍČOVÝCH ALGORITMŮ")
    lines.append(sep_minor)
    lines.append(
        f"Výchozí uzel: {resolved_source or '–'} | Cílový uzel: {resolved_target or '–'}"
    )
    lines.append("")

    algo_specs = [
        ("dijkstra", "Dijkstrův algoritmus", resolved_source, resolved_target),
        ("bellman_ford", "Bellman–Fordův algoritmus", resolved_source, resolved_target),
        ("kruskal", "Kruskalův algoritmus (Minimální kostra – MST)", None, None),
        ("max_spanning_tree", "Maximální kostra (MaxST)", None, None),
        ("widest_path", "Nejširší cesta (Widest Path)", resolved_source, resolved_target),
        ("bfs", "Prohledávání do šířky (BFS)", resolved_source, None),
        ("dfs", "Prohledávání do hloubky (DFS)", resolved_source, None),
    ]

    for algo_key, algo_label, src, tgt in algo_specs:
        res = _safe_solve_dict(graph, algo_key, source=src, target=tgt)
        status = "OK" if res.get("valid", True) and not res.get("error") else "Nelze použít"
        summary = _extract_summary(res, algo_key)
        lines.append(f"  * {algo_label} [{status}]")
        lines.append(f"    {summary}")
        inner = res.get("result") if isinstance(res.get("result"), dict) else {}
        if status == "OK" and inner:
            if algo_key in ("dijkstra", "bellman_ford") and inner.get("path"):
                lines.append(
                    f"    Trasa: {' → '.join(map(str, inner['path']))} | "
                    f"Délka: {_fmt_number(inner.get('distance'))}"
                )
            elif algo_key in ("kruskal", "max_spanning_tree") and inner.get("total_weight") is not None:
                edge_list = inner.get("mst_edges") or inner.get("edges") or []
                lines.append(
                    f"    Celková váha: {_fmt_number(inner.get('total_weight'))} | "
                    f"Hrany kostry: {', '.join(map(str, edge_list)) if edge_list else '–'}"
                )
            elif algo_key == "widest_path" and inner.get("path"):
                cap = inner.get("bottleneck", inner.get("capacity", inner.get("width")))
                lines.append(
                    f"    Trasa: {' → '.join(map(str, inner['path']))} | "
                    f"Šířka / kapacita: {_fmt_number(cap)}"
                )
            elif algo_key in ("bfs", "dfs"):
                order = inner.get("order") or inner.get("visited_nodes") or inner.get("traversal")
                if isinstance(order, list) and order:
                    lines.append(f"    Pořadí průchodu: {' → '.join(map(str, order))}")
    lines.append("")
    lines.append(sep_major)

    return "\n".join(lines) + "\n"


def export_matrices_zip_csv(graph: GraphData, power: int = 3) -> bytes:
    """Create an in-memory ZIP containing Excel-ready UTF-8 BOM CSV files for all applicable matrices."""
    safe_power = max(1, min(10, int(power)))
    matrix_files = [
        ("adjacency_binary", "matice_sousednosti.csv", "Matice sousednosti (binární)", "Uzel"),
        ("adjacency_weighted", "matice_sousednosti_vahy.csv", "Matice sousednosti (ohodnocená)", "Uzel"),
        ("adjacency_power", f"matice_mocnina_A{safe_power}.csv", f"Mocnina matice sousednosti A^{safe_power}", "Uzel"),
        ("sign", "matice_znamenkova.csv", "Znaménková matice", "Uzel"),
        ("incidence", "matice_incidence.csv", "Matice incidence", "Uzel \\ Hrana"),
        ("direct_distance", "matice_prime_delky.csv", "Matice přímých délek", "Uzel"),
        ("distance", "matice_vzdalenosti_fw.csv", "Matice vzdáleností (Floyd–Warshall)", "Uzel"),
        ("predecessor", "matice_predchudci_fw.csv", "Matice předchůdců (Floyd–Warshall)", "Uzel"),
        ("laplacian", "matice_laplace.csv", "Laplaceova matice", "Uzel"),
    ]

    buffer = io.BytesIO()
    readme_lines = [
        f"MENDELU Graph Studio – Export matic (CSV, UTF-8 BOM)",
        f"Graf: {graph.title} (ID: {graph.id})",
        f"Čas exportu (UTC): {datetime.now(timezone.utc).isoformat()}",
        "=" * 64,
        "",
    ]

    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for mtype, fname, title, corner in matrix_files:
            mp = _get_matrix(graph, mtype, power=safe_power, default_title=title)
            if not mp["valid"] or not mp["matrix"]:
                reason = mp.get("error") or "Matice je prázdná nebo není aplikovatelná."
                readme_lines.append(f"[PRESKOCENO] {fname} – {title}: {reason}")
                continue
            if mtype == "incidence" and not mp["col_labels"]:
                readme_lines.append(f"[PRESKOCENO] {fname} – {title}: Graf neobsahuje žádné hrany.")
                continue

            headers, rows = _matrix_to_table_data(mp, corner_label=corner)
            csv_text = _rows_to_bom_csv(headers, rows)
            zf.writestr(fname, csv_text.encode("utf-8"))
            readme_lines.append(f"[OK] {fname} – {mp['title']}")

        readme_lines.append("")
        zf.writestr("README.txt", "\n".join(readme_lines).encode("utf-8"))

    return buffer.getvalue()


def _matrix_csv_or_notice(
    graph: GraphData,
    matrix_type: str,
    power: int = 3,
    corner_label: str = "Uzel",
) -> str:
    """Render a matrix as UTF-8 BOM CSV, or a clean 1-row CSV notice if inapplicable."""
    mp = _get_matrix(graph, matrix_type, power=power)
    if not mp["valid"]:
        return _rows_to_bom_csv(
            ["Stav", "Poznámka"],
            [["Nelze spočítat", mp.get("error") or "Matice není pro tento graf aplikovatelná."]],
        )
    if not mp["matrix"] or (matrix_type == "incidence" and not mp["col_labels"]):
        return _rows_to_bom_csv(
            ["Stav", "Poznámka"],
            [["Prázdná matice", "Graf neobsahuje uzly nebo hrany."]],
        )
    headers, rows = _matrix_to_table_data(mp, corner_label=corner_label)
    return _rows_to_bom_csv(headers, rows)


def export_exam_group_zip(
    graph: GraphData,
    req: ExamPackageRequest,
) -> tuple[str, bytes]:
    """Build a complete exam group package ZIP with paired .tg, analysis, JSON key, CSV key, and matrices."""
    safe_exam = safe_prefix_segment(req.exam_name, fallback="Test", max_len=40)
    safe_group = safe_prefix_segment(req.group, fallback="A", max_len=20)
    prefix = f"{safe_exam}_Skupina_{safe_group}"
    zip_filename = f"{prefix}_komplet.zip"

    node_ids = [n.id for n in graph.nodes]
    node_set = set(node_ids)
    resolved_source = (
        req.source
        if (req.source and req.source in node_set)
        else (node_ids[0] if node_ids else None)
    )
    resolved_target = (
        req.target
        if (req.target and req.target in node_set)
        else (node_ids[-1] if len(node_ids) >= 2 else resolved_source)
    )
    resolved_focus = (
        req.focus_node
        if (req.focus_node and req.focus_node in node_set)
        else resolved_source
    )

    mprops = _build_mendelu_properties(graph)
    node_details = _compute_node_details(graph)
    focus_node_details = next(
        (nd for nd in node_details if nd["id"] == resolved_focus),
        None,
    )

    # Selected matrix key
    matrix_key_raw = _get_matrix(graph, req.matrix_type, power=req.power)
    matrix_key = {
        "matrix_type": matrix_key_raw["matrix_type"],
        "title": matrix_key_raw["title"],
        "valid": matrix_key_raw["valid"],
        "error": matrix_key_raw.get("error"),
        "row_labels": matrix_key_raw["row_labels"],
        "col_labels": matrix_key_raw["col_labels"],
        "matrix": matrix_key_raw["matrix"],
    }

    # Selected task solution
    task_key = (req.task_type or "").strip().lower()
    algorithm_solution: Optional[dict[str, Any]] = None
    key_table_csv: str

    if task_key in KNOWN_ALGORITHM_NAMES:
        raw_sol = _safe_solve_dict(
            graph,
            task_key,
            source=resolved_source,
            target=resolved_target,
        )
        algorithm_solution = {
            "algorithm": raw_sol.get("algorithm", task_key),
            "name": raw_sol.get("name", task_key),
            "valid": raw_sol.get("valid", True),
            "error": raw_sol.get("error"),
            "summary": raw_sol.get("summary") or _extract_summary(raw_sol, task_key),
            "result": raw_sol.get("result") or {},
            "table": raw_sol.get("table") or {"headers": [], "rows": []},
        }
        tbl = algorithm_solution["table"]
        if isinstance(tbl, dict) and tbl.get("headers") and tbl.get("rows"):
            key_table_csv = _rows_to_bom_csv(
                [str(h) for h in tbl["headers"]],
                [[_fmt_number(c) for c in row] for row in tbl["rows"]],
            )
        else:
            key_table_csv = _rows_to_bom_csv(
                ["Položka", "Hodnota"],
                [
                    ["Úloha", algorithm_solution["name"]],
                    ["Stav", "OK" if algorithm_solution["valid"] else "Nelze použít"],
                    ["Výsledek", algorithm_solution["summary"]],
                ],
            )
    elif task_key == "matrix" or task_key in KNOWN_MATRIX_TYPES:
        target_mtype = req.matrix_type if task_key == "matrix" else task_key
        corner = "Uzel \\ Hrana" if target_mtype == "incidence" else "Uzel"
        key_table_csv = _matrix_csv_or_notice(
            graph, target_mtype, power=req.power, corner_label=corner
        )
        if target_mtype != req.matrix_type:
            mk = _get_matrix(graph, target_mtype, power=req.power)
            matrix_key = {
                "matrix_type": mk["matrix_type"],
                "title": mk["title"],
                "valid": mk["valid"],
                "error": mk.get("error"),
                "row_labels": mk["row_labels"],
                "col_labels": mk["col_labels"],
                "matrix": mk["matrix"],
            }
    elif task_key in ("properties", "vlastnosti"):
        key_table_csv = _rows_to_bom_csv(
            ["Vlastnost", "Hodnota"],
            [
                ["Ohodnocený", _fmt_bool_cz(mprops["weighted"])],
                ["Orientovaný", _fmt_bool_cz(mprops["directed"])],
                ["Souvislý (slabě)", _fmt_bool_cz(mprops["is_weakly_connected"])],
                ["Silně souvislý", _fmt_bool_cz(mprops["is_strongly_connected"])],
                ["Prostý", _fmt_bool_cz(mprops["is_prosty"])],
                ["Jednoduchý", _fmt_bool_cz(mprops["is_simple"])],
                ["Rovinný", _fmt_bool_cz(mprops["is_planar"])],
                ["Konečný", _fmt_bool_cz(mprops["is_finite"])],
                ["Úplný", _fmt_bool_cz(mprops["is_complete"])],
                ["Regulární", _fmt_bool_cz(mprops["is_regular"])],
                ["Bipartitní", _fmt_bool_cz(mprops["is_bipartite"])],
                ["Smyčky", _fmt_bool_cz(mprops["has_loops"])],
                ["Násobné hrany", _fmt_bool_cz(mprops["has_multiedges"])],
                ["Záporný cyklus", _fmt_bool_cz(mprops["has_negative_cycle"])],
                ["Počet koster", _fmt_number(mprops["spanning_tree_count"], none_str="N/A")],
                ["BST", str(mprops["bst"].get("message") or "Neověřeno")],
            ],
        )
    else:
        # Default fallback: node analysis table
        key_table_csv = _rows_to_bom_csv(
            ["Uzel", "d⁻", "d⁺", "d", "Předchůdci", "Následníci", "Incidentní hrany"],
            [
                [
                    nd["id"],
                    nd["in_degree"],
                    nd["out_degree"],
                    nd["degree"],
                    ", ".join(nd["predecessors"]) if nd["predecessors"] else "–",
                    ", ".join(nd["successors"]) if nd["successors"] else "–",
                    ", ".join(nd["incident_edges"]) if nd["incident_edges"] else "–",
                ]
                for nd in node_details
            ],
        )

    # Assemble JSON key
    key_json_payload = {
        "exam_name": req.exam_name,
        "group": req.group,
        "prefix": prefix,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "graph": {
            "id": graph.id,
            "title": graph.title,
            "tag": graph.tag,
            "seed": graph.seed,
            "directed": graph.directed,
            "weighted": graph.weighted,
            "node_count": len(graph.nodes),
            "edge_count": len(graph.edges),
        },
        "task": {
            "task_type": req.task_type,
            "source": resolved_source,
            "target": resolved_target,
            "focus_node": resolved_focus,
            "matrix_type": req.matrix_type,
            "power": req.power,
        },
        "properties": mprops,
        "focus_node_details": focus_node_details,
        "algorithm_solution": algorithm_solution,
        "matrix_key": matrix_key,
    }

    tg_content = graph.tg_source or tg_codec.serialize_tg(
        graph.nodes, graph.edges, graph.directed, graph.weighted
    )
    if tg_content and not tg_content.endswith("\n"):
        tg_content += "\n"

    analysis_txt = export_full_analysis_txt(
        graph, source=resolved_source, target=resolved_target
    )

    inc_csv = _matrix_csv_or_notice(graph, "incidence", power=req.power, corner_label="Uzel \\ Hrana")
    adj_csv = _matrix_csv_or_notice(graph, "adjacency_binary", power=req.power, corner_label="Uzel")
    dist_csv = _matrix_csv_or_notice(graph, "distance", power=req.power, corner_label="Uzel")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{prefix}.tg", tg_content.encode("utf-8"))
        zf.writestr(f"{prefix}_analyza.txt", analysis_txt.encode("utf-8"))
        zf.writestr(
            f"{prefix}_KLIC_vysledky.json",
            json.dumps(key_json_payload, indent=2, ensure_ascii=False).encode("utf-8"),
        )
        zf.writestr(f"{prefix}_KLIC_tabulka.csv", key_table_csv.encode("utf-8"))
        zf.writestr(f"matice/{prefix}_incidence.csv", inc_csv.encode("utf-8"))
        zf.writestr(f"matice/{prefix}_sousednost.csv", adj_csv.encode("utf-8"))
        zf.writestr(f"matice/{prefix}_vzdalenosti.csv", dist_csv.encode("utf-8"))

    return zip_filename, buffer.getvalue()
