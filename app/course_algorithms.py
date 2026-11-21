"""
course_algorithms.py — Kompletní algoritmy a analýzy pro předmět Teorie grafů (PEF MENDELU)

Pokrývá kompletní látku všech 5 cvičení (tg-c01 až tg-c05) a přednášek (TGR01 až TGR09):
- Cvičení 1 (TGR01): Rozšířené vlastnosti grafu (10 vlastností) a charakteristiky uzlů (U+, U-, U, H+, H-, H, d+, d-, d)
- Cvičení 2 (TGR02): Všech 9 maticových a seznamových reprezentací grafu (A, znaménková, A², A³, incidence, D0, Dn, P, L, seznamy)
- Cvičení 3 (TGR03–04): Počet koster (Kirchhoff / Laplace), Jarník–Prim–Dijkstra (+ kroky), Maximální kostra, Průchody stromem
- Cvičení 4 (TGR05): Moorův algoritmus, Floyd–Warshall, Nejdelší cesta v DAG, Nejširší cesta (+ kroky), Nejbezpečnější cesta, Metoda kritické cesty CPM (+ kroky)
- Cvičení 5 & TGR06–09: Edmonds–Karp se zlepšujícími cestami (+ kroky), Problém čínského pošťáka, Obchodní cestující (TSP), Párování a pokrytí (König / Maďarský), Hranové barvení χ_H(G)
"""

import math
import heapq
from collections import deque
from typing import Any, Dict, List, Optional, Tuple
import networkx as nx


# ============================================================================
# POMOCNÉ FUNKCE
# ============================================================================

def _clean_num(val: Any) -> Any:
    if isinstance(val, float):
        if math.isinf(val) or math.isnan(val):
            return val
        if val.is_integer():
            return int(val)
        return round(val, 4)
    return val


def _node_letter(idx: int, node_labels: Optional[List[str]] = None) -> str:
    i = int(idx)
    if node_labels and 0 <= i < len(node_labels):
        return str(node_labels[i])
    if 0 <= i < 26:
        return chr(65 + i)
    return chr(65 + (i // 26) - 1) + chr(65 + (i % 26))


def _fmt_node(idx: int, node_labels: Optional[List[str]] = None) -> str:
    return f"{_node_letter(idx, node_labels)} ({int(idx)})"


def _normalize_edges(G: nx.Graph, edge_list: Optional[List[dict]] = None) -> List[dict]:
    """Sjednotí seznam hran (zachovává násobné hrany, smyčky a štítky :h1..:hm)."""
    if edge_list is not None and len(edge_list) > 0:
        out = []
        for idx, e in enumerate(edge_list):
            lbl = e.get("label") or f"h{idx + 1}"
            item = {
                "source": int(e["source"]),
                "target": int(e["target"]),
                "label": str(lbl),
            }
            if "weight" in e and e["weight"] is not None:
                item["weight"] = _clean_num(e["weight"])
            out.append(item)
        return out

    out = []
    for idx, (u, v, data) in enumerate(G.edges(data=True)):
        lbl = data.get("label") or f"h{idx + 1}"
        item = {"source": int(u), "target": int(v), "label": str(lbl)}
        if "weight" in data and data["weight"] is not None:
            item["weight"] = _clean_num(data["weight"])
        out.append(item)
    return out


def _exact_det_int(matrix: List[List[int]]) -> int:
    """
    Přesný výpočet celočíselného determinantu matice pomocí Bareissova algoritmu.
    Zabraňuje jakýmkoli zaokrouhlovacím chybám plovoucí čárky.
    """
    n = len(matrix)
    if n == 0:
        return 1
    if n == 1:
        return int(matrix[0][0])

    M = [[int(x) for x in row] for row in matrix]
    sign = 1
    prev_pivot = 1

    for k in range(n - 1):
        # Najdi nenulový pivot
        if M[k][k] == 0:
            swap_row = None
            for r in range(k + 1, n):
                if M[r][k] != 0:
                    swap_row = r
                    break
            if swap_row is None:
                return 0
            M[k], M[swap_row] = M[swap_row], M[k]
            sign = -sign

        pivot = M[k][k]
        for i in range(k + 1, n):
            for j in range(k + 1, n):
                M[i][j] = (M[i][j] * pivot - M[i][k] * M[k][j]) // prev_pivot
            M[i][k] = 0
        prev_pivot = pivot

    return sign * M[n - 1][n - 1]


# ============================================================================
# CVIČENÍ 1 (TGR01): ROZŠÍŘENÉ VLASTNOSTI GRAFU A CHARAKTERISTIKY UZLŮ
# ============================================================================

def extended_graph_properties(
    G: nx.Graph,
    edge_list: Optional[List[dict]] = None,
    node_labels: Optional[List[str]] = None,
) -> dict:
    """
    Spočítá všech 10 vlastností z Cvičení 1 (tg-c01.pdf, Úloha 2) a doplňkové invarianty.
    Terminologie PEF MENDELU (TGR01 str. 16):
      - prostý graf: neobsahuje násobné hrany (může obsahovat smyčky)
      - jednoduchý graf: prostý graf bez smyček
    """
    edges = _normalize_edges(G, edge_list)
    n = G.number_of_nodes()
    is_dir = G.is_directed()

    # Detekce smyček a násobných hran
    seen_pairs = set()
    has_selfloops = False
    has_multiedges = False
    for e in edges:
        u, v = e["source"], e["target"]
        if u == v:
            has_selfloops = True
        key = (u, v) if is_dir else (min(u, v), max(u, v))
        if key in seen_pairs:
            has_multiedges = True
        else:
            seen_pairs.add(key)

    is_simple_no_multiedges = not has_multiedges
    is_jednoduchy = (not has_multiedges) and (not has_selfloops)

    # Podkladový neorientovaný jednoduchý graf (bez smyček a multihran) pro rovinnost, klikovost apod.
    G_undir = nx.Graph()
    G_undir.add_nodes_from(G.nodes())
    for e in edges:
        if e["source"] != e["target"]:
            G_undir.add_edge(e["source"], e["target"])

    # Souvislost
    if n == 0:
        is_connected = False
        is_strongly_connected = False
    elif is_dir:
        is_connected = nx.is_weakly_connected(G)
        is_strongly_connected = nx.is_strongly_connected(G)
    else:
        is_connected = nx.is_connected(G)
        is_strongly_connected = is_connected

    # Rovinnost (Kuratoswki / Boyer-Myrvold)
    try:
        is_planar, _ = nx.check_planarity(G_undir)
    except Exception:
        is_planar = False

    # Úplný graf K_n (každé 2 různé uzly spojeny hranou)
    if n <= 1:
        is_complete = True
    elif is_dir:
        unique_dir_non_loops = {(e["source"], e["target"]) for e in edges if e["source"] != e["target"]}
        is_complete = len(unique_dir_non_loops) == n * (n - 1)
    else:
        is_complete = G_undir.number_of_edges() == n * (n - 1) // 2

    # Stupně uzlů (smyčka přispívá +2 k celkovému stupni)
    deg_map = {int(u): 0 for u in G.nodes()}
    for e in edges:
        u, v = e["source"], e["target"]
        if u == v:
            deg_map[u] = deg_map.get(u, 0) + 2
        else:
            deg_map[u] = deg_map.get(u, 0) + 1
            deg_map[v] = deg_map.get(v, 0) + 1

    deg_values = list(deg_map.values())
    is_regular = (len(set(deg_values)) == 1) if deg_values else False
    regular_degree = deg_values[0] if is_regular else None

    # Bipartitnost (graf se smyčkou má lichý cyklus délky 1 => není bipartitní)
    is_bipartite = (not has_selfloops) and nx.is_bipartite(G_undir)

    # Acykličnost, strom, les
    if is_dir:
        is_acyclic = (not has_selfloops) and nx.is_directed_acyclic_graph(G)
        is_forest = (not has_selfloops) and (not has_multiedges) and nx.is_forest(G_undir)
    else:
        is_forest = (not has_selfloops) and (not has_multiedges) and nx.is_forest(G)
        is_acyclic = is_forest
    is_tree = is_forest and is_connected and n > 0

    # Eulerovskost
    try:
        is_eulerian = (len(edges) > 0) and nx.is_eulerian(G)
    except Exception:
        is_eulerian = False

    # Klikovost ω(G) a číslo nezávislosti α(G) (pro grafy do 25 uzlů)
    clique_number = None
    independence_number = None
    if 0 < n <= 25:
        try:
            clique_number = max((len(c) for c in nx.find_cliques(G_undir)), default=0)
            comp_G = nx.complement(G_undir)
            independence_number = max((len(c) for c in nx.find_cliques(comp_G)), default=0)
        except Exception:
            pass

    return {
        "edge_count": len(edges),
        "has_selfloops": has_selfloops,
        "has_multiedges": has_multiedges,
        "is_simple_no_multiedges": is_simple_no_multiedges,
        "is_jednoduchy": is_jednoduchy,
        "is_strongly_connected": is_strongly_connected,
        "is_planar": bool(is_planar),
        "is_finite": True,
        "is_complete": bool(is_complete),
        "is_regular": bool(is_regular),
        "regular_degree": regular_degree,
        "is_bipartite": bool(is_bipartite),
        "is_acyclic": bool(is_acyclic),
        "is_tree": bool(is_tree),
        "is_forest": bool(is_forest),
        "is_eulerian": bool(is_eulerian),
        "clique_number": clique_number,
        "independence_number": independence_number,
    }


def vertex_characteristics(
    G: nx.Graph,
    edge_list: Optional[List[dict]] = None,
    node_labels: Optional[List[str]] = None,
) -> List[dict]:
    """
    Cvičení 1, Úloha 3 (tg-c01.pdf) & TGR01 str. 17:
    Pro každý uzel x spočítá:
      U+(x) následníci, U-(x) předchůdci, U(x) sousedé,
      H+(x) výstupní okolí, H-(x) vstupní okolí, H(x) okolí uzlu,
      d+(x) výstupní stupeň, d-(x) vstupní stupeň, d(x) stupeň uzlu,
      příznaky izolovaného uzlu a listu.
    """
    edges = _normalize_edges(G, edge_list)
    nodes = sorted(int(u) for u in G.nodes())
    is_dir = G.is_directed()

    result = []
    for u in nodes:
        succ_set = []
        pred_set = []
        out_edges = []
        in_edges = []
        inc_edges = []

        for e in edges:
            src, tgt, lbl = e["source"], e["target"], e["label"]
            if is_dir:
                if src == u:
                    out_edges.append(lbl)
                    if tgt not in succ_set:
                        succ_set.append(tgt)
                if tgt == u:
                    in_edges.append(lbl)
                    if src not in pred_set:
                        pred_set.append(src)
                if src == u or tgt == u:
                    if lbl not in inc_edges:
                        inc_edges.append(lbl)
            else:
                if src == u and tgt == u:
                    # Smyčka v neorientovaném grafu
                    out_edges.append(lbl)
                    in_edges.append(lbl)
                    inc_edges.append(lbl)
                    if u not in succ_set:
                        succ_set.append(u)
                    if u not in pred_set:
                        pred_set.append(u)
                elif src == u:
                    out_edges.append(lbl)
                    in_edges.append(lbl)
                    inc_edges.append(lbl)
                    if tgt not in succ_set:
                        succ_set.append(tgt)
                    if tgt not in pred_set:
                        pred_set.append(tgt)
                elif tgt == u:
                    out_edges.append(lbl)
                    in_edges.append(lbl)
                    inc_edges.append(lbl)
                    if src not in succ_set:
                        succ_set.append(src)
                    if src not in pred_set:
                        pred_set.append(src)

        succ_set.sort()
        pred_set.sort()
        neighbors_set = sorted(set(succ_set) | set(pred_set))

        if is_dir:
            d_out = len(out_edges)
            d_in = len(in_edges)
            d_tot = d_out + d_in
        else:
            # U neorientovaného grafu přispívá smyčka +2 ke stupni
            d_tot = 0
            for e in edges:
                if e["source"] == u and e["target"] == u:
                    d_tot += 2
                elif e["source"] == u or e["target"] == u:
                    d_tot += 1
            d_out = d_tot
            d_in = d_tot

        result.append({
            "node": u,
            "label": _node_letter(u, node_labels),
            "dual_label": _fmt_node(u, node_labels),
            "successors": [_node_letter(x, node_labels) for x in succ_set],
            "predecessors": [_node_letter(x, node_labels) for x in pred_set],
            "neighbors": [_node_letter(x, node_labels) for x in neighbors_set],
            "out_edges": out_edges,
            "in_edges": in_edges,
            "incident_edges": inc_edges,
            "out_degree": d_out,
            "in_degree": d_in,
            "degree": d_tot,
            "is_isolated": d_tot == 0,
            "is_leaf": d_tot == 1,
        })

    return result


# ============================================================================
# CVIČENÍ 2 (TGR02): VŠECHNY MATICOVÉ A SEZNAMOVÉ REPREZENTACE GRAFU
# ============================================================================

def _mat_mul_int(A: List[List[int]], B: List[List[int]]) -> List[List[int]]:
    n = len(A)
    res = [[0] * n for _ in range(n)]
    for i in range(n):
        row_a = A[i]
        for k in range(n):
            aik = row_a[k]
            if aik == 0:
                continue
            row_b = B[k]
            for j in range(n):
                res[i][j] += aik * row_b[j]
    return res


def floyd_warshall_all_pairs(
    G: nx.Graph,
    node_labels: Optional[List[str]] = None,
) -> dict:
    """
    Floydův–Warshallův algoritmus (TGR05 str. 12 & tg-c02.pdf Úloha 5–6).
    Spočítá matici nejkratších vzdáleností D^(n) a matici předchůdců P mezi všemi dvojicemi uzlů.
    """
    try:
        nodes = sorted(int(u) for u in G.nodes())
        n = len(nodes)
        if n == 0:
            return {"error": "Graf je prázdný."}

        idx_of = {u: i for i, u in enumerate(nodes)}
        INF = float("inf")
        is_w = nx.is_weighted(G)

        dist = [[INF] * n for _ in range(n)]
        pred: List[List[Optional[int]]] = [[None] * n for _ in range(n)]

        for i in range(n):
            dist[i][i] = 0

        for u, v, d in G.edges(data=True):
            i, j = idx_of[int(u)], idx_of[int(v)]
            w = float(d.get("weight", 1)) if is_w else 1.0
            if w < dist[i][j]:
                dist[i][j] = w
                pred[i][j] = int(u)
            if not G.is_directed():
                if w < dist[j][i]:
                    dist[j][i] = w
                    pred[j][i] = int(v)

        for k in range(n):
            for i in range(n):
                dik = dist[i][k]
                if dik == INF:
                    continue
                for j in range(n):
                    dkj = dist[k][j]
                    if dkj == INF:
                        continue
                    cand = dik + dkj
                    if cand < dist[i][j] - 1e-12:
                        dist[i][j] = cand
                        pred[i][j] = pred[k][j]

        has_neg_cycle = any(dist[i][i] < -1e-12 for i in range(n))

        dist_fmt = [
            ["∞" if math.isinf(val) else _clean_num(val) for val in row]
            for row in dist
        ]
        pred_fmt = [
            ["—" if val is None else _node_letter(val, node_labels) for val in row]
            for row in pred
        ]

        return {
            "nodes": [_fmt_node(u, node_labels) for u in nodes],
            "distance_matrix": dist_fmt,
            "predecessor_matrix": pred_fmt,
            "negative_cycle": has_neg_cycle,
            "error": "Graf obsahuje záporný cyklus — matice nejkratších vzdáleností není konečná." if has_neg_cycle else None,
        }
    except Exception as e:
        return {"error": str(e)}


def graph_representations(
    G: nx.Graph,
    edge_list: Optional[List[dict]] = None,
    node_labels: Optional[List[str]] = None,
) -> dict:
    """
    Cvičení 2 (tg-c02.pdf) & TGR02 + TGR04:
    Sestaví všechny maticové a seznamové reprezentace grafu:
      1. Matice sousednosti A_G (počty hran)
      2. Znaménková matice sousednosti (+1 / -1 / ±1 / 0)
      3. Druhá a třetí mocnina matice sousednosti (A_G², A_G³)
      4. Matice incidence (|U| × |H|)
      5. Matice délek D^(0) a matice nejkratších vzdáleností D^(n)
      6. Matice předchůdců P
      7. Laplaceova matice L_G
      8. Tabulka incidentních hran
      9. Seznam sousedů
    """
    edges = _normalize_edges(G, edge_list)
    nodes = sorted(int(u) for u in G.nodes())
    n = len(nodes)
    m = len(edges)
    idx_of = {u: i for i, u in enumerate(nodes)}
    is_dir = G.is_directed()
    is_w = nx.is_weighted(G) or any("weight" in e for e in edges)

    labels_dual = [_fmt_node(u, node_labels) for u in nodes]
    labels_short = [_node_letter(u, node_labels) for u in nodes]
    edge_labels = [e["label"] for e in edges]

    # 1. Matice sousednosti (počty hran — TGR02 str. 7)
    adj = [[0] * n for _ in range(n)]
    for e in edges:
        i, j = idx_of[e["source"]], idx_of[e["target"]]
        if i == j:
            adj[i][j] += 1 if is_dir else 2
        else:
            adj[i][j] += 1
            if not is_dir:
                adj[j][i] += 1

    # 2. Znaménková matice sousednosti (tg-c02.pdf Úloha 2)
    sign_mat = [["0"] * n for _ in range(n)]
    if is_dir:
        has_edge_dir = set((idx_of[e["source"]], idx_of[e["target"]]) for e in edges)
        for i in range(n):
            for j in range(n):
                fwd = (i, j) in has_edge_dir
                bwd = (j, i) in has_edge_dir
                if i == j and fwd:
                    sign_mat[i][j] = "+1"
                elif fwd and bwd:
                    sign_mat[i][j] = "±1"
                elif fwd:
                    sign_mat[i][j] = "+1"
                elif bwd:
                    sign_mat[i][j] = "-1"
    else:
        for i in range(n):
            for j in range(n):
                if adj[i][j] > 0:
                    sign_mat[i][j] = "+1"

    # 3. Mocniny matice sousednosti A^2, A^3 (pro rozumné velikosti grafu)
    adj_pow2 = _mat_mul_int(adj, adj) if n <= 30 else None
    adj_pow3 = _mat_mul_int(adj_pow2, adj) if (adj_pow2 is not None and n <= 30) else None

    # 4. Matice incidence (|U| x |H| — TGR02 str. 9–11)
    inc = [[0] * m for _ in range(n)]
    for col, e in enumerate(edges):
        i, j = idx_of[e["source"]], idx_of[e["target"]]
        if i == j:
            inc[i][col] = 2
        elif is_dir:
            inc[i][col] = 1
            inc[j][col] = -1
        else:
            inc[i][col] = 1
            inc[j][col] = 1

    # 5. Matice délek D^(0) a výchozí matice předchůdců P^(0)
    dist0 = [["∞"] * n for _ in range(n)]
    pred0 = [["—"] * n for _ in range(n)]
    for i in range(n):
        dist0[i][i] = 0
    for e in edges:
        i, j = idx_of[e["source"]], idx_of[e["target"]]
        w = _clean_num(e.get("weight", 1)) if is_w else 1
        if dist0[i][j] == "∞" or w < dist0[i][j]:
            dist0[i][j] = w
            pred0[i][j] = labels_short[i]
        if not is_dir:
            if dist0[j][i] == "∞" or w < dist0[j][i]:
                dist0[j][i] = w
                pred0[j][i] = labels_short[j]

    # 6. Floyd–Warshall (D^(n) a P^(n))
    fw = floyd_warshall_all_pairs(G, node_labels=node_labels) if n <= 30 else {"error": "Graf je příliš velký (>30 uzlů)."}

    # 7. Laplaceova matice L_G (neorientovaný podkladový multigraf bez smyček — TGR04 str. 11)
    lap = [[0] * n for _ in range(n)]
    for e in edges:
        i, j = idx_of[e["source"]], idx_of[e["target"]]
        if i == j:
            continue
        lap[i][j] -= 1
        lap[j][i] -= 1
        lap[i][i] += 1
        lap[j][j] += 1

    # 8. Tabulka incidentních hran & 9. Seznam sousedů
    vchars = vertex_characteristics(G, edge_list=edges, node_labels=node_labels)
    incident_table = [
        {
            "node": vc["dual_label"],
            "out_edges": vc["out_edges"],
            "in_edges": vc["in_edges"],
            "incident_edges": vc["incident_edges"],
        }
        for vc in vchars
    ]

    adjacency_list = []
    for u in nodes:
        items = []
        for e in edges:
            if is_dir:
                if e["source"] == u:
                    lbl_t = _node_letter(e["target"], node_labels)
                    items.append(f"{lbl_t} ({e['weight']})" if "weight" in e else lbl_t)
            else:
                if e["source"] == u:
                    lbl_t = _node_letter(e["target"], node_labels)
                    items.append(f"{lbl_t} ({e['weight']})" if "weight" in e else lbl_t)
                elif e["target"] == u:
                    lbl_t = _node_letter(e["source"], node_labels)
                    items.append(f"{lbl_t} ({e['weight']})" if "weight" in e else lbl_t)
        adjacency_list.append({
            "node": _fmt_node(u, node_labels),
            "neighbors": items,
        })

    return {
        "node_labels": labels_dual,
        "node_short_labels": labels_short,
        "edge_labels": edge_labels,
        "adjacency_matrix": adj,
        "sign_matrix": sign_mat,
        "adjacency_power_2": adj_pow2,
        "adjacency_power_3": adj_pow3,
        "incidence_matrix": inc,
        "distance_matrix_initial": dist0,
        "predecessor_matrix_initial": pred0,
        "floyd_warshall": fw,
        "laplacian_matrix": lap,
        "incident_edges_table": incident_table,
        "adjacency_list": adjacency_list,
    }


# ============================================================================
# CVIČENÍ 3 (TGR03–04): POČET KOSTER, JARNÍK–PRIM, MAX. KOSTRA, PRŮCHODY STROMEM
# ============================================================================

def spanning_tree_count(G: nx.Graph, edge_list: Optional[List[dict]] = None) -> dict:
    """
    Kirchhoffova věta (Matrix-Tree Theorem — tg-c03.pdf Úloha 5 & TGR04 str. 9–11):
    Počet všech koster grafu = determinant kofaktoru Laplaceovy matice det(L').
    Funguje přesně i pro multigrafy (ignoruje smyčky, respektuje násobné hrany).
    """
    try:
        nodes = sorted(int(u) for u in G.nodes())
        n = len(nodes)
        if n == 0:
            return {"count": 0, "error": "Graf je prázdný."}
        if n == 1:
            return {"count": 1, "laplacian_matrix": [[0]], "error": None}

        edges = _normalize_edges(G, edge_list)
        idx_of = {u: i for i, u in enumerate(nodes)}

        # Podkladový neorientovaný graf pro kontrolu souvislosti
        G_undir = nx.Graph()
        G_undir.add_nodes_from(nodes)
        lap = [[0] * n for _ in range(n)]
        for e in edges:
            i, j = idx_of[e["source"]], idx_of[e["target"]]
            if i == j:
                continue
            G_undir.add_edge(e["source"], e["target"])
            lap[i][j] -= 1
            lap[j][i] -= 1
            lap[i][i] += 1
            lap[j][j] += 1

        if not nx.is_connected(G_undir):
            return {
                "count": 0,
                "laplacian_matrix": lap,
                "note": "Podkladový graf není souvislý — počet koster je 0.",
                "error": None,
            }

        # Podmatice L' (vynecháme poslední řádek a poslední sloupec)
        cofactor = [row[:-1] for row in lap[:-1]]
        count = abs(_exact_det_int(cofactor))

        # Kontrola Cayleyho vzorce pro úplný prostý graf K_n
        is_complete_simple = (
            G_undir.number_of_edges() == n * (n - 1) // 2
            and len([e for e in edges if e["source"] != e["target"]]) == n * (n - 1) // 2
            and not G.is_directed()
        )
        cayley_note = f"Úplný graf K_{n}: dle Cayleyho vzorce n^(n-2) = {n}^{n - 2} = {n ** (n - 2)}." if is_complete_simple else None

        return {
            "count": int(count),
            "laplacian_matrix": lap,
            "is_directed_underlying": G.is_directed(),
            "cayley_note": cayley_note,
            "error": None,
        }
    except Exception as e:
        return {"count": 0, "error": str(e)}


def prim_mst(G: nx.Graph, start_node: Optional[int] = None) -> dict:
    """
    Jarníkův–Primův–Dijkstrův algoritmus pro minimální kostru (TGR04 str. 16–17, tg-c03.pdf Úloha 6a).
    """
    try:
        if G.is_directed():
            return {"tree_edges": [], "total_weight": 0, "error": "Minimální kostra je definována pouze pro neorientované grafy."}
        if G.number_of_nodes() == 0:
            return {"tree_edges": [], "total_weight": 0, "error": "Graf je prázdný."}
        if not nx.is_connected(G):
            return {"tree_edges": [], "total_weight": 0, "error": "Graf není souvislý — minimální kostru nelze sestavit."}

        nodes = sorted(int(u) for u in G.nodes())
        start = int(start_node) if (start_node is not None and int(start_node) in nodes) else nodes[0]

        visited = {start}
        order_nodes = [start]
        tree_edges = []
        total_weight = 0.0
        pq = []

        for v in sorted(G.neighbors(start)):
            if int(v) == start:
                continue
            w = G[start][v].get("weight", 1)
            heapq.heappush(pq, (w, start, int(v)))

        while pq and len(visited) < len(nodes):
            w, u, v = heapq.heappop(pq)
            if v in visited:
                continue
            visited.add(v)
            order_nodes.append(v)
            tree_edges.append({"source": int(u), "target": int(v), "weight": _clean_num(w)})
            total_weight += w
            for nxt in sorted(G.neighbors(v)):
                nxt_i = int(nxt)
                if nxt_i not in visited:
                    nw = G[v][nxt].get("weight", 1)
                    heapq.heappush(pq, (nw, v, nxt_i))

        return {
            "start_node": start,
            "order_nodes": order_nodes,
            "tree_edges": tree_edges,
            "total_weight": _clean_num(total_weight),
            "error": None,
        }
    except Exception as e:
        return {"tree_edges": [], "total_weight": 0, "error": str(e)}


def prim_steps(G: nx.Graph, start_node: Optional[int] = None) -> dict:
    """
    Jarníkův–Primův–Dijkstrův algoritmus — krok po kroku pro interaktivní vizualizaci.
    """
    try:
        if G.is_directed():
            return {"error": "Jarníkův–Primův algoritmus je definován pouze pro neorientované grafy."}
        if not nx.is_connected(G):
            return {"error": "Graf není souvislý — minimální kostru nelze sestavit."}

        nodes = sorted(int(u) for u in G.nodes())
        start = int(start_node) if (start_node is not None and int(start_node) in nodes) else nodes[0]

        visited = {start}
        selected_edges = []
        total_weight = 0.0
        steps = []
        step_num = 0

        steps.append({
            "step": step_num,
            "action": "init",
            "edge": None,
            "weight": None,
            "description": f"Inicializace Jarník–Prim: začínáme v počátečním uzlu {_fmt_node(start)}. Strom obsahuje 1 uzel.",
            "selected_edges": [],
            "current_edge": None,
            "highlight_nodes": [start],
        })
        step_num += 1

        pq = []
        for v in sorted(G.neighbors(start)):
            if int(v) == start:
                continue
            w = G[start][v].get("weight", 1)
            heapq.heappush(pq, (w, start, int(v)))

        while pq and len(visited) < len(nodes):
            w, u, v = heapq.heappop(pq)
            edge = [int(u), int(v)]

            steps.append({
                "step": step_num,
                "action": "examine",
                "edge": edge,
                "weight": _clean_num(w),
                "description": f"Zkoumáme nejlevnější hraniční hranu {_fmt_node(u)}–{_fmt_node(v)} (váha {_clean_num(w)}).",
                "selected_edges": [list(e) for e in selected_edges],
                "current_edge": edge,
                "highlight_nodes": [int(u), int(v)],
            })
            step_num += 1

            if v in visited:
                steps.append({
                    "step": step_num,
                    "action": "reject",
                    "edge": edge,
                    "weight": _clean_num(w),
                    "description": f"Hrana {_fmt_node(u)}–{_fmt_node(v)} ZAMÍTNUTA — uzel {_fmt_node(v)} již v rostoucím stromu je (vznikl by cyklus).",
                    "selected_edges": [list(e) for e in selected_edges],
                    "current_edge": edge,
                    "highlight_nodes": [int(u), int(v)],
                })
                step_num += 1
                continue

            visited.add(v)
            selected_edges.append(edge)
            total_weight += w
            steps.append({
                "step": step_num,
                "action": "accept",
                "edge": edge,
                "weight": _clean_num(w),
                "description": f"Hrana {_fmt_node(u)}–{_fmt_node(v)} (váha {_clean_num(w)}) PŘIJATA — připojujeme uzel {_fmt_node(v)} ke stromu.",
                "selected_edges": [list(e) for e in selected_edges],
                "current_edge": edge,
                "highlight_nodes": sorted(list(visited)),
            })
            step_num += 1

            for nxt in sorted(G.neighbors(v)):
                nxt_i = int(nxt)
                if nxt_i not in visited:
                    nw = G[v][nxt].get("weight", 1)
                    heapq.heappush(pq, (nw, v, nxt_i))

        steps.append({
            "step": step_num,
            "action": "done",
            "edge": None,
            "weight": None,
            "description": f"Hotovo! Jarníkův–Primův algoritmus nalezl minimální kostru ({len(selected_edges)} hran, celková váha {_clean_num(total_weight)}).",
            "selected_edges": [list(e) for e in selected_edges],
            "current_edge": None,
            "highlight_nodes": sorted(list(visited)),
        })

        return {
            "algorithm": "prim",
            "algorithm_name": "Jarníkův–Primův–Dijkstrův algoritmus (MST)",
            "steps": steps,
            "result_edges": [list(e) for e in selected_edges],
            "total_weight": _clean_num(total_weight),
            "error": None,
        }
    except Exception as e:
        return {"error": str(e)}


def maximum_spanning_tree(G: nx.Graph) -> dict:
    """
    Maximální (nejtěžší) kostra neorientovaného grafu (tg-c03.pdf Úloha 7 & TGR04 str. 20).
    """
    try:
        if G.is_directed():
            return {"tree_edges": [], "total_weight": 0, "error": "Maximální kostra je definována pouze pro neorientované grafy."}
        if not nx.is_connected(G):
            return {"tree_edges": [], "total_weight": 0, "error": "Graf není souvislý — maximální kostru nelze spočítat."}

        max_st = nx.maximum_spanning_tree(G, algorithm="kruskal")
        tree_edges = []
        total_weight = 0.0
        for u, v, data in sorted(max_st.edges(data=True), key=lambda x: (-x[2].get("weight", 1), min(x[0], x[1]), max(x[0], x[1]))):
            w = data.get("weight", 1)
            tree_edges.append({"source": int(u), "target": int(v), "weight": _clean_num(w)})
            total_weight += w

        return {
            "tree_edges": tree_edges,
            "total_weight": _clean_num(total_weight),
            "error": None,
        }
    except Exception as e:
        return {"tree_edges": [], "total_weight": 0, "error": str(e)}


def tree_traversals(G: nx.Graph, root: Optional[int] = None, node_labels: Optional[List[str]] = None) -> dict:
    """
    Průchody stromem (TGR03 str. 16 & tg-c03.pdf Úloha 1–3):
    level-order, pre-order, in-order, post-order.
    Pokud graf není strom, použije se BFS kostra z kořene `root`.
    """
    try:
        nodes = sorted(int(u) for u in G.nodes())
        if not nodes:
            return {"error": "Graf je prázdný."}

        r = int(root) if (root is not None and int(root) in nodes) else nodes[0]

        # Zjistíme, zda je graf strom (nebo orientovaný strom / arborescence)
        if G.is_directed():
            is_native_tree = nx.is_arborescence(G)
            if is_native_tree:
                # Skutečný kořen arborescence má vstupní stupeň 0
                roots = [u for u in nodes if G.in_degree(u) == 0]
                if roots:
                    r = roots[0]
        else:
            is_native_tree = nx.is_tree(G)

        # Sestavíme kořenový strom (slovník dětí pro každý uzel) pomocí BFS z r
        children: Dict[int, List[int]] = {u: [] for u in nodes}
        visited = {r}
        q = deque([r])
        level_order = []

        while q:
            u = q.popleft()
            level_order.append(u)
            for v in sorted(int(x) for x in G.neighbors(u)):
                if v not in visited:
                    visited.add(v)
                    children[u].append(v)
                    q.append(v)

        pre_order: List[int] = []
        in_order: List[int] = []
        post_order: List[int] = []

        def dfs_traverse(u: int):
            pre_order.append(u)
            ch = children[u]
            if not ch:
                in_order.append(u)
            else:
                dfs_traverse(ch[0])
                in_order.append(u)
                for c in ch[1:]:
                    dfs_traverse(c)
            post_order.append(u)

        dfs_traverse(r)

        def fmt_list(seq: List[int]) -> List[str]:
            return [_node_letter(x, node_labels) for x in seq]

        return {
            "root": r,
            "root_label": _fmt_node(r, node_labels),
            "is_native_tree": bool(is_native_tree),
            "on_bfs_tree": not is_native_tree,
            "visited_count": len(level_order),
            "level_order": fmt_list(level_order),
            "pre_order": fmt_list(pre_order),
            "in_order": fmt_list(in_order),
            "post_order": fmt_list(post_order),
            "error": None,
        }
    except Exception as e:
        return {"error": str(e)}


# ============================================================================
# CVIČENÍ 4 (TGR05): OPTIMÁLNÍ SLEDY A METODA KRITICKÉ CESTY (CPM)
# ============================================================================

def moore_shortest_path(G: nx.Graph, source: int, target: int, node_labels: Optional[List[str]] = None) -> dict:
    """
    Moorův algoritmus (TGR05 str. 9):
    Nejkratší cesta podle počtu hran (neohodnocený graf) se značkami (p, d) a vrstvami V_k.
    """
    try:
        nodes = sorted(int(u) for u in G.nodes())
        if source not in nodes or target not in nodes:
            return {"error": "Zdrojový nebo cílový uzel v grafu neexistuje."}

        dist = {u: None for u in nodes}
        pred = {u: None for u in nodes}
        dist[source] = 0
        layers: Dict[int, List[str]] = {0: [_node_letter(source, node_labels)]}

        q = deque([int(source)])
        while q:
            u = q.popleft()
            for v in sorted(int(x) for x in G.neighbors(u)):
                if dist[v] is None:
                    dist[v] = dist[u] + 1
                    pred[v] = u
                    layers.setdefault(dist[v], []).append(_node_letter(v, node_labels))
                    q.append(v)

        if dist[target] is None:
            return {
                "source": int(source),
                "target": int(target),
                "path": [],
                "distance": float("inf"),
                "layers": layers,
                "error": f"Neexistuje cesta z {_fmt_node(source, node_labels)} do {_fmt_node(target, node_labels)}.",
            }

        path = []
        curr = int(target)
        while curr is not None:
            path.append(curr)
            curr = pred[curr]
        path.reverse()

        labels_pd = {
            _node_letter(u, node_labels): {
                "p": _node_letter(pred[u], node_labels) if pred[u] is not None else "—",
                "d": dist[u] if dist[u] is not None else "∞",
            }
            for u in nodes
        }

        return {
            "source": int(source),
            "target": int(target),
            "path": path,
            "path_labels": [_node_letter(x, node_labels) for x in path],
            "distance": int(dist[target]),
            "layers": layers,
            "labels": labels_pd,
            "error": None,
        }
    except Exception as e:
        return {"error": str(e)}


def longest_path_dag(
    G: nx.Graph,
    source: Optional[int] = None,
    target: Optional[int] = None,
    node_labels: Optional[List[str]] = None,
) -> dict:
    """
    Nejdelší cesta v orientovaném acyklickém grafu — DAG (tg-c04.pdf Úloha 1b & TGR05 str. 13).
    Spočítá jak nejdelší cestu v celém DAGu, tak mezi konkrétní dvojicí (source → target).
    """
    try:
        if not G.is_directed():
            return {"error": "Nejdelší cesta v DAG je definována pro orientované acyklické grafy."}
        if not nx.is_directed_acyclic_graph(G):
            return {"error": "Graf obsahuje orientovaný cyklus — nejdelší cestu v DAG nelze určit."}

        topo = list(nx.topological_sort(G))
        is_w = nx.is_weighted(G)

        # 1. Globální nejdelší cesta v celém DAGu
        g_dist = {u: 0.0 for u in topo}
        g_pred: Dict[int, Optional[int]] = {u: None for u in topo}
        for u in topo:
            for v in G.successors(u):
                w = float(G[u][v].get("weight", 1)) if is_w else 1.0
                if g_dist[u] + w > g_dist[v]:
                    g_dist[v] = g_dist[u] + w
                    g_pred[v] = u

        end_global = max(topo, key=lambda x: g_dist[x])
        global_path = []
        curr = end_global
        while curr is not None:
            global_path.append(int(curr))
            curr = g_pred[curr]
        global_path.reverse()

        # 2. Nejdelší cesta mezi konkrétní dvojicí source → target
        nodes = sorted(int(u) for u in G.nodes())
        s = int(source) if (source is not None and int(source) in nodes) else nodes[0]
        t = int(target) if (target is not None and int(target) in nodes) else nodes[-1]

        s_dist = {u: float("-inf") for u in topo}
        s_pred: Dict[int, Optional[int]] = {u: None for u in topo}
        s_dist[s] = 0.0
        for u in topo:
            if math.isinf(s_dist[u]):
                continue
            for v in G.successors(u):
                w = float(G[u][v].get("weight", 1)) if is_w else 1.0
                if s_dist[u] + w > s_dist[v]:
                    s_dist[v] = s_dist[u] + w
                    s_pred[v] = u

        pair_path = []
        pair_length = None
        if not math.isinf(s_dist[t]):
            curr = t
            while curr is not None:
                pair_path.append(int(curr))
                curr = s_pred[curr]
            pair_path.reverse()
            pair_length = _clean_num(s_dist[t])

        return {
            "source": s,
            "target": t,
            "path": pair_path,
            "path_labels": [_node_letter(x, node_labels) for x in pair_path],
            "length": pair_length,
            "global_path": global_path,
            "global_path_labels": [_node_letter(x, node_labels) for x in global_path],
            "global_length": _clean_num(g_dist[end_global]),
            "error": None,
        }
    except Exception as e:
        return {"error": str(e)}


def widest_path(G: nx.Graph, source: int, target: int, node_labels: Optional[List[str]] = None) -> dict:
    """
    Nejširší cesta / Max-Min Bottleneck Path (tg-c04.pdf Úloha 1d & TGR05 str. 34–35).
    Maximalizuje minimální váhu (úzké hrdlo) na cestě z uzlu `source` do `target`.
    """
    try:
        nodes = sorted(int(u) for u in G.nodes())
        if source not in nodes or target not in nodes:
            return {"error": "Zdrojový nebo cílový uzel v grafu neexistuje."}
        if not nx.has_path(G, source, target):
            return {"error": f"Neexistuje cesta z {_fmt_node(source, node_labels)} do {_fmt_node(target, node_labels)}."}

        width = {u: float("-inf") for u in nodes}
        pred: Dict[int, Optional[int]] = {u: None for u in nodes}
        width[source] = float("inf")
        visited = set()
        # Max-heap přes negaci hodnoty
        pq = [(-float("inf"), int(source))]

        while pq:
            neg_b, u = heapq.heappop(pq)
            if u in visited:
                continue
            visited.add(u)
            b_u = -neg_b
            for v in G.neighbors(u):
                v_i = int(v)
                if v_i in visited:
                    continue
                w = float(G[u][v].get("weight", 1))
                cand = min(b_u, w)
                if cand > width[v_i]:
                    width[v_i] = cand
                    pred[v_i] = u
                    heapq.heappush(pq, (-cand, v_i))

        if math.isinf(width[target]) and width[target] < 0:
            return {"error": f"Uzel {_fmt_node(target, node_labels)} není dosažitelný."}

        path = []
        curr: Optional[int] = int(target)
        while curr is not None:
            path.append(curr)
            curr = pred[curr]
        path.reverse()

        bottleneck = _clean_num(width[target]) if not math.isinf(width[target]) else 0
        widths_fmt = {
            _node_letter(u, node_labels): ("∞" if math.isinf(width[u]) and width[u] > 0 else ("—" if math.isinf(width[u]) else _clean_num(width[u])))
            for u in nodes
        }

        return {
            "source": int(source),
            "target": int(target),
            "path": path,
            "path_labels": [_node_letter(x, node_labels) for x in path],
            "bottleneck": bottleneck,
            "widths": widths_fmt,
            "error": None,
        }
    except Exception as e:
        return {"error": str(e)}


def widest_path_steps(G: nx.Graph, source: int, target: int) -> dict:
    """
    Nejširší cesta (Max-Min Bottleneck Path) — krok po kroku pro interaktivní vizualizér.
    """
    try:
        if not nx.has_path(G, source, target):
            return {"error": f"Neexistuje cesta z {_fmt_node(source)} do {_fmt_node(target)}."}

        nodes = sorted(int(u) for u in G.nodes())
        width = {u: float("-inf") for u in nodes}
        pred: Dict[int, Optional[int]] = {u: None for u in nodes}
        width[source] = float("inf")
        visited = set()
        pq = [(-float("inf"), int(source))]

        steps = []
        step_num = 0
        steps.append({
            "step": step_num,
            "action": "init",
            "edge": None,
            "weight": None,
            "description": f"Inicializace nejširší cesty (Max-Min): zdroj = {_fmt_node(source)} (b = ∞), cíl = {_fmt_node(target)}.",
            "selected_edges": [],
            "current_edge": None,
            "highlight_nodes": [int(source)],
        })
        step_num += 1

        while pq:
            neg_b, u = heapq.heappop(pq)
            if u in visited:
                continue
            visited.add(u)
            b_u = -neg_b
            b_u_str = "∞" if math.isinf(b_u) else str(_clean_num(b_u))

            steps.append({
                "step": step_num,
                "action": "examine",
                "edge": [int(pred[u]), int(u)] if pred[u] is not None else None,
                "weight": None if math.isinf(b_u) else _clean_num(b_u),
                "description": f"Uzavíráme uzel {_fmt_node(u)} s nejvyšší šířkou b = {b_u_str}.",
                "selected_edges": [[int(p), int(k)] for k, p in pred.items() if p is not None and k in visited],
                "current_edge": [int(pred[u]), int(u)] if pred[u] is not None else None,
                "highlight_nodes": [int(u)],
            })
            step_num += 1

            if u == target:
                break

            for v in sorted(int(x) for x in G.neighbors(u)):
                if v in visited:
                    continue
                w = float(G[u][v].get("weight", 1))
                cand = min(b_u, w)
                edge = [int(u), v]
                old_str = "−∞" if math.isinf(width[v]) else str(_clean_num(width[v]))
                if cand > width[v]:
                    width[v] = cand
                    pred[v] = u
                    heapq.heappush(pq, (-cand, v))
                    steps.append({
                        "step": step_num,
                        "action": "accept",
                        "edge": edge,
                        "weight": _clean_num(w),
                        "description": f"Hrana {_fmt_node(u)} → {_fmt_node(v)} (šířka {_clean_num(w)}): min({b_u_str}, {_clean_num(w)}) = {_clean_num(cand)} > {old_str} → aktualizujeme.",
                        "selected_edges": [[int(p), int(k)] for k, p in pred.items() if p is not None and k in visited],
                        "current_edge": edge,
                        "highlight_nodes": [int(u), v],
                    })
                else:
                    steps.append({
                        "step": step_num,
                        "action": "reject",
                        "edge": edge,
                        "weight": _clean_num(w),
                        "description": f"Hrana {_fmt_node(u)} → {_fmt_node(v)} (šířka {_clean_num(w)}): min({b_u_str}, {_clean_num(w)}) = {_clean_num(cand)} ≤ {old_str} → nezlepšuje.",
                        "selected_edges": [[int(p), int(k)] for k, p in pred.items() if p is not None and k in visited],
                        "current_edge": edge,
                        "highlight_nodes": [int(u), v],
                    })
                step_num += 1

        path = []
        curr: Optional[int] = int(target)
        while curr is not None:
            path.append(curr)
            curr = pred[curr]
        path.reverse()
        path_edges = [[path[i], path[i + 1]] for i in range(len(path) - 1)]

        steps.append({
            "step": step_num,
            "action": "done",
            "edge": None,
            "weight": None,
            "description": f"Hotovo! Nejširší cesta: {' → '.join(_fmt_node(x) for x in path)} (úzké hrdlo / šířka = {_clean_num(width[target])}).",
            "selected_edges": path_edges,
            "current_edge": None,
            "highlight_nodes": path,
        })

        return {
            "algorithm": "widest_path",
            "algorithm_name": "Nejširší cesta (Max-Min / Bottleneck)",
            "steps": steps,
            "result_edges": path_edges,
            "total_weight": _clean_num(width[target]),
            "error": None,
        }
    except Exception as e:
        return {"error": str(e)}


def safest_path(G: nx.Graph, source: int, target: int, node_labels: Optional[List[str]] = None) -> dict:
    """
    Nejbezpečnější cesta (tg-c04.pdf Úloha 1c & TGR05 str. 33):
    Maximalizuje spolehlivost (součin pravděpodobností průchodu hranami Π p_e).
    - Jsou-li váhy v intervalu (0, 1], bere je přímo jako pravděpodobnosti p_e.
    - Jsou-li kladné váhy > 1 (např. procenta 1..100 nebo obecné kladné hodnoty),
      normalizuje je na pravděpodobnosti p_e = w_e / scale (scale = 100 pokud max <= 100, jinak max_w + 1)
      a vrací výsledek přes transformaci -ln(p_e) pro Dijkstrův algoritmus.
    """
    try:
        nodes = sorted(int(u) for u in G.nodes())
        if source not in nodes or target not in nodes:
            return {"error": "Zdrojový nebo cílový uzel v grafu neexistuje."}
        if not nx.has_path(G, source, target):
            return {"error": f"Neexistuje cesta z {_fmt_node(source, node_labels)} do {_fmt_node(target, node_labels)}."}

        weights = [float(d.get("weight", 1)) for _, _, d in G.edges(data=True)]
        if not weights:
            return {"error": "Graf neobsahuje žádné hrany."}
        if any(w <= 0 for w in weights):
            return {"error": "Nejbezpečnější cesta vyžaduje kladné váhy hran (> 0)."}

        max_w = max(weights)
        if max_w <= 1.0:
            scale = 1.0
            mode_note = "Váhy hran jsou přímo pravděpodobnosti úspěchu p ∈ (0, 1]."
        elif max_w <= 100.0:
            scale = 100.0
            mode_note = "Váhy hran interpretovány jako spolehlivost v % (p_e = w_e / 100)."
        else:
            scale = max_w + 1.0
            mode_note = f"Váhy normalizovány na (0, 1] dělením hodnotou {_clean_num(scale)}."

        H = nx.DiGraph() if G.is_directed() else nx.Graph()
        H.add_nodes_from(G.nodes())
        for u, v, d in G.edges(data=True):
            p_val = float(d.get("weight", 1)) / scale
            cost = -math.log(p_val)
            H.add_edge(int(u), int(v), neg_log=cost, prob=p_val)

        path = nx.shortest_path(H, source=int(source), target=int(target), weight="neg_log")
        reliability = 1.0
        for i in range(len(path) - 1):
            reliability *= H[path[i]][path[i + 1]]["prob"]

        return {
            "source": int(source),
            "target": int(target),
            "path": [int(x) for x in path],
            "path_labels": [_node_letter(x, node_labels) for x in path],
            "reliability": round(reliability, 6),
            "reliability_percent": round(reliability * 100.0, 2),
            "mode_note": mode_note,
            "error": None,
        }
    except Exception as e:
        return {"error": str(e)}


def cpm_analysis(
    G: nx.Graph,
    edge_list: Optional[List[dict]] = None,
    node_labels: Optional[List[str]] = None,
) -> dict:
    """
    Metoda kritické cesty — CPM (Critical Path Method, TGR05 str. 14–31, tg-c04.pdf Úloha 2–3).
    Určeno pro orientovaný acyklický hranově ohodnocený síťový graf (DAG, váhy >= 0).
    Vypočítá:
      - Nejdříve možné termíny uzlů T_i^m (chod vpřed)
      - Nejpozději přípustné termíny uzlů T_i^p (chod vzad)
      - Rezervy uzlů R_i = T_i^p - T_i^m a kritické uzly
      - Pro každou činnost (hranu i→j):
          * Celková rezerva R_ij^c = T_j^p - T_i^m - t_ij
          * Volná rezerva   R_ij^v = T_j^m - T_i^m - t_ij
          * Nezávislá rezerva R_ij^n = max(0, T_j^m - T_i^p - t_ij)
      - Všechny kritické cesty a celkovou dobu trvání projektu.
    """
    try:
        if not G.is_directed():
            return {"error": "Metoda kritické cesty (CPM) vyžaduje orientovaný graf."}
        if not nx.is_directed_acyclic_graph(G):
            return {"error": "Graf obsahuje orientovaný cyklus — síťový graf CPM musí být acyklický (DAG)."}
        if G.number_of_edges() == 0:
            return {"error": "Graf neobsahuje žádné činnosti (hrany)."}

        edges = _normalize_edges(G, edge_list)
        is_w = nx.is_weighted(G) or any("weight" in e for e in edges)
        for e in edges:
            w = float(e.get("weight", 1)) if is_w else 1.0
            if w < 0:
                return {"error": "Metoda kritické cesty (CPM) vyžaduje nezáporné doby trvání činností (≥ 0)."}

        topo = [int(u) for u in nx.topological_sort(G)]

        # Sestavíme seznamy sousedů z edges (podporuje i případné paralelní činnosti)
        out_adj: Dict[int, List[Tuple[int, float, str]]] = {u: [] for u in topo}
        in_adj: Dict[int, List[Tuple[int, float, str]]] = {u: [] for u in topo}
        for e in edges:
            u, v = e["source"], e["target"]
            w = float(e.get("weight", 1)) if is_w else 1.0
            out_adj[u].append((v, w, e["label"]))
            in_adj[v].append((u, w, e["label"]))

        # 1. CHOD VPŘED: T_i^m
        tm: Dict[int, float] = {}
        for u in topo:
            if not in_adj[u]:
                tm[u] = 0.0
            else:
                tm[u] = max(tm[p] + w for p, w, _ in in_adj[u])

        project_duration = max(tm.values()) if tm else 0.0

        # 2. CHOD VZAD: T_i^p
        tp: Dict[int, float] = {}
        for u in reversed(topo):
            if not out_adj[u]:
                tp[u] = project_duration
            else:
                tp[u] = min(tp[nxt] - w for nxt, w, _ in out_adj[u])

        # Tabulka uzlů
        node_table = []
        critical_nodes = []
        for u in sorted(topo):
            reserve = tp[u] - tm[u]
            is_crit = abs(reserve) < 1e-9
            if is_crit:
                critical_nodes.append(u)
            node_table.append({
                "node": u,
                "label": _node_letter(u, node_labels),
                "dual_label": _fmt_node(u, node_labels),
                "tm": _clean_num(tm[u]),
                "tp": _clean_num(tp[u]),
                "reserve": _clean_num(reserve),
                "is_critical": is_crit,
            })

        # Tabulka činností (hran) a jejich časové rezervy
        activity_table = []
        critical_edge_adj: Dict[int, List[int]] = {u: [] for u in topo}
        for e in edges:
            u, v = e["source"], e["target"]
            t_ij = float(e.get("weight", 1)) if is_w else 1.0
            rc = tp[v] - tm[u] - t_ij
            rv = tm[v] - tm[u] - t_ij
            rn = max(0.0, tm[v] - tp[u] - t_ij)
            is_crit = abs(rc) < 1e-9
            if is_crit and v not in critical_edge_adj[u]:
                critical_edge_adj[u].append(v)

            activity_table.append({
                "label": e["label"],
                "source": u,
                "target": v,
                "source_label": _node_letter(u, node_labels),
                "target_label": _node_letter(v, node_labels),
                "duration": _clean_num(t_ij),
                "rc": _clean_num(rc),
                "rv": _clean_num(rv),
                "rn": _clean_num(rn),
                "is_critical": is_crit,
            })

        # Hledání všech kritických cest (ze zdrojových uzlů s Tm=0 do cílových uzlů s Tm=T_celk)
        start_crit = [u for u in critical_nodes if not in_adj[u] and abs(tm[u]) < 1e-9]
        end_crit = {u for u in critical_nodes if not out_adj[u] and abs(tm[u] - project_duration) < 1e-9}

        critical_paths: List[List[int]] = []

        def dfs_crit(curr: int, path: List[int]):
            if len(critical_paths) >= 12:
                return
            if curr in end_crit:
                critical_paths.append(list(path))
                return
            for nxt in sorted(critical_edge_adj[curr]):
                path.append(nxt)
                dfs_crit(nxt, path)
                path.pop()

        for s_node in sorted(start_crit):
            dfs_crit(s_node, [s_node])

        critical_paths_labels = [
            [_node_letter(x, node_labels) for x in cp]
            for cp in critical_paths
        ]

        return {
            "project_duration": _clean_num(project_duration),
            "topological_order": topo,
            "critical_nodes": critical_nodes,
            "critical_nodes_labels": [_node_letter(x, node_labels) for x in critical_nodes],
            "critical_paths": critical_paths,
            "critical_paths_labels": critical_paths_labels,
            "node_table": node_table,
            "activity_table": activity_table,
            "error": None,
        }
    except Exception as e:
        return {"error": str(e)}


def cpm_steps(G: nx.Graph) -> dict:
    """
    Metoda kritické cesty (CPM) — krok po kroku pro interaktivní vizualizaci.
    Zobrazí chod vpřed (Tm), chod vzad (Tp) a finální zvýraznění kritické cesty.
    """
    res = cpm_analysis(G)
    if res.get("error"):
        return {"error": res["error"]}

    topo = res["topological_order"]
    node_map = {row["node"]: row for row in res["node_table"]}
    crit_edges_all = [[a["source"], a["target"]] for a in res["activity_table"] if a["is_critical"]]

    steps = []
    step_num = 0
    steps.append({
        "step": step_num,
        "action": "init",
        "edge": None,
        "weight": None,
        "description": f"Inicializace CPM: topologické pořadí uzlů = {' → '.join(_fmt_node(u) for u in topo)}. Zahajujeme chod vpřed (Tᵐ).",
        "selected_edges": [],
        "current_edge": None,
        "highlight_nodes": [topo[0]] if topo else [],
    })
    step_num += 1

    # Chod vpřed
    visited_fwd = []
    for u in topo:
        visited_fwd.append(u)
        tm_u = node_map[u]["tm"]
        steps.append({
            "step": step_num,
            "action": "examine",
            "edge": None,
            "weight": tm_u,
            "description": f"Chod vpřed — uzel {_fmt_node(u)}: nejdříve možný termín Tᵐ({_fmt_node(u)}) = {tm_u}.",
            "selected_edges": [],
            "current_edge": None,
            "highlight_nodes": list(visited_fwd),
        })
        step_num += 1

    # Chod vzad
    visited_bwd = []
    for u in reversed(topo):
        visited_bwd.append(u)
        row = node_map[u]
        crit_txt = " ⇒ KRITICKÝ UZEL (R = 0)" if row["is_critical"] else f" (rezerva R = {row['reserve']})"
        steps.append({
            "step": step_num,
            "action": "accept" if row["is_critical"] else "examine",
            "edge": None,
            "weight": row["tp"],
            "description": f"Chod vzad — uzel {_fmt_node(u)}: Tᵐ = {row['tm']}, nejpozději přípustný Tᵖ = {row['tp']}{crit_txt}.",
            "selected_edges": crit_edges_all if row["is_critical"] else [],
            "current_edge": None,
            "highlight_nodes": [u],
        })
        step_num += 1

    # Finální kritická cesta
    cpaths_txt = " | ".join(" → ".join(_fmt_node(x) for x in cp) for cp in res["critical_paths"])
    steps.append({
        "step": step_num,
        "action": "done",
        "edge": None,
        "weight": res["project_duration"],
        "description": f"Hotovo! Minimální doba trvání projektu = {res['project_duration']}. Kritická cesta: {cpaths_txt}.",
        "selected_edges": crit_edges_all,
        "current_edge": None,
        "highlight_nodes": res["critical_nodes"],
    })

    return {
        "algorithm": "cpm",
        "algorithm_name": "Metoda kritické cesty (CPM)",
        "steps": steps,
        "result_edges": crit_edges_all,
        "total_weight": res["project_duration"],
        "error": None,
    }


# ============================================================================
# CVIČENÍ 5 (TGR07): EDMONDS–KARP S VÝPISEM ZLEPŠUJÍCÍCH POLOCEST + KROKOVÁNÍ
# ============================================================================

def edmonds_karp_max_flow(
    G: nx.Graph,
    source: Optional[int] = None,
    sink: Optional[int] = None,
    node_labels: Optional[List[str]] = None,
) -> dict:
    """
    Edmondsův–Karpův algoritmus (TGR07 str. 24 & tg-c05.pdf):
    Hledá maximální tok pomocí nejkratších zlepšujících polocest (BFS v reziduální síti).
    Vrací přesný seznam všech zlepšujících polocest (včetně zpětných hran '-') a jejich přírůstků δ,
    finální tok na hranách a minimální s-t řez (S, T).
    """
    try:
        if G.number_of_nodes() < 2:
            return {"max_flow": 0, "error": "Graf musí mít alespoň 2 uzly."}

        nodes = sorted(int(u) for u in G.nodes())
        s = int(source) if (source is not None and int(source) in nodes) else nodes[0]
        t = int(sink) if (sink is not None and int(sink) in nodes) else nodes[-1]
        if s == t:
            return {"max_flow": 0, "error": "Zdroj a spotřebič musí být různé uzly."}

        is_dir = G.is_directed()
        # Sestavíme kapacity a reziduální síť
        capacity: Dict[int, Dict[int, float]] = {u: {} for u in nodes}
        orig_edges: List[Tuple[int, int, float]] = []
        for u, v, d in G.edges(data=True):
            u_i, v_i = int(u), int(v)
            if u_i == v_i:
                continue
            w = float(d.get("weight", 1))
            if w < 0:
                return {"max_flow": 0, "error": "Maximální tok vyžaduje nezáporné kapacity hran."}
            orig_edges.append((u_i, v_i, w))
            capacity[u_i][v_i] = capacity[u_i].get(v_i, 0.0) + w
            capacity[v_i].setdefault(u_i, 0.0)
            if not is_dir:
                capacity[v_i][u_i] = capacity[v_i].get(u_i, 0.0) + w

        residual: Dict[int, Dict[int, float]] = {u: dict(nbrs) for u, nbrs in capacity.items()}
        flow: Dict[int, Dict[int, float]] = {u: {v: 0.0 for v in nbrs} for u, nbrs in capacity.items()}

        max_flow = 0.0
        augmenting_paths = []
        iter_num = 0

        while True:
            # BFS v reziduální síti (nejkratší zlepšující polocesta)
            parent: Dict[int, Optional[int]] = {s: None}
            q = deque([s])
            while q and t not in parent:
                u = q.popleft()
                for v in sorted(residual[u].keys()):
                    if v not in parent and residual[u][v] > 1e-12:
                        parent[v] = u
                        q.append(v)

            if t not in parent:
                break

            # Rekonstrukce cesty a výpočet rezervy δ
            path_nodes = []
            curr: Optional[int] = t
            bottleneck = float("inf")
            while curr is not None:
                path_nodes.append(curr)
                p = parent[curr]
                if p is not None:
                    bottleneck = min(bottleneck, residual[p][curr])
                curr = p
            path_nodes.reverse()

            # Zaznamenání směru (+ dopředná hrana / - zpětná hrana) před aktualizací
            signed_parts = [_node_letter(path_nodes[0], node_labels)]
            path_edge_details = []
            for i in range(len(path_nodes) - 1):
                u, v = path_nodes[i], path_nodes[i + 1]
                # Dopředná hrana, pokud existuje originální kapacita a nejsme pouze na zpětném toku
                is_backward = is_dir and (capacity[u].get(v, 0.0) <= 1e-12 or flow[v].get(u, 0.0) > 1e-12)
                sign = "−" if is_backward else "+"
                signed_parts.append(f"({sign})→ {_node_letter(v, node_labels)}")
                path_edge_details.append({"source": u, "target": v, "sign": sign})

            # Aktualizace toku a reziduálních kapacit
            for i in range(len(path_nodes) - 1):
                u, v = path_nodes[i], path_nodes[i + 1]
                residual[u][v] -= bottleneck
                residual[v][u] = residual[v].get(u, 0.0) + bottleneck
                flow[u][v] = flow[u].get(v, 0.0) + bottleneck
                flow[v][u] = flow[v].get(u, 0.0) - bottleneck

            max_flow += bottleneck
            iter_num += 1
            augmenting_paths.append({
                "step": iter_num,
                "path": path_nodes,
                "path_labels": [_node_letter(x, node_labels) for x in path_nodes],
                "path_signed": " ".join(signed_parts),
                "edges": path_edge_details,
                "bottleneck": _clean_num(bottleneck),
                "cumulative_flow": _clean_num(max_flow),
            })

        # Minimální s-t řez: množina S = uzly dosažitelné ze zdroje s v finální reziduální síti
        reachable = {s}
        q = deque([s])
        while q:
            u = q.popleft()
            for v, rem in residual[u].items():
                if v not in reachable and rem > 1e-12:
                    reachable.add(v)
                    q.append(v)

        set_s = sorted(reachable)
        set_t = sorted(u for u in nodes if u not in reachable)

        # Tok na originálních hranách
        flow_edges = []
        for u, v, cap in orig_edges:
            f_uv = flow[u].get(v, 0.0)
            if not is_dir:
                f_uv = abs(f_uv)
            else:
                f_uv = max(0.0, f_uv)
            if f_uv > 0 or cap > 0:
                flow_edges.append({
                    "source": u,
                    "target": v,
                    "flow": _clean_num(f_uv),
                    "capacity": _clean_num(cap),
                })

        # Kritické hrany minimálního řezu (vedou z S do T)
        min_cut_edges = []
        cut_val = 0.0
        for u, v, cap in orig_edges:
            if u in reachable and v not in reachable:
                min_cut_edges.append({"source": u, "target": v, "capacity": _clean_num(cap)})
                cut_val += cap
            elif (not is_dir) and (v in reachable and u not in reachable):
                min_cut_edges.append({"source": v, "target": u, "capacity": _clean_num(cap)})
                cut_val += cap

        return {
            "max_flow": _clean_num(max_flow),
            "source": s,
            "sink": t,
            "augmenting_paths": augmenting_paths,
            "flow_edges": flow_edges,
            "min_cut_value": _clean_num(cut_val),
            "min_cut_sets": (set_s, set_t),
            "min_cut_edges": min_cut_edges,
            "error": None,
        }
    except Exception as e:
        return {"max_flow": 0, "error": str(e)}


def edmonds_karp_steps(G: nx.Graph, source: Optional[int] = None, sink: Optional[int] = None) -> dict:
    """
    Edmondsův–Karpův algoritmus — krok po kroku pro interaktivní vizualizér.
    """
    res = edmonds_karp_max_flow(G, source=source, sink=sink)
    if res.get("error"):
        return {"error": res["error"]}

    s, t = res["source"], res["sink"]
    steps = []
    step_num = 0
    steps.append({
        "step": step_num,
        "action": "init",
        "edge": None,
        "weight": 0,
        "description": f"Inicializace Edmonds–Karp: zdroj = {_fmt_node(s)}, stok = {_fmt_node(t)}, počáteční tok |f| = 0.",
        "selected_edges": [],
        "current_edge": None,
        "highlight_nodes": [s, t],
    })
    step_num += 1

    used_edges: List[List[int]] = []
    for ap in res["augmenting_paths"]:
        ap_edges = [[e["source"], e["target"]] for e in ap["edges"]]
        for ae in ap_edges:
            if ae not in used_edges:
                used_edges.append(ae)

        steps.append({
            "step": step_num,
            "action": "examine",
            "edge": ap_edges[0] if ap_edges else None,
            "weight": ap["bottleneck"],
            "description": f"Iterace {ap['step']}: Nalezena nejkratší zlepšující polocesta {ap['path_signed']} s rezervou δ = {ap['bottleneck']}.",
            "selected_edges": ap_edges,
            "current_edge": ap_edges[0] if ap_edges else None,
            "highlight_nodes": ap["path"],
        })
        step_num += 1

        steps.append({
            "step": step_num,
            "action": "accept",
            "edge": None,
            "weight": ap["cumulative_flow"],
            "description": f"Iterace {ap['step']}: Zvyšujeme tok podél polocesty o δ = {ap['bottleneck']} ⇒ celkový tok |f| = {ap['cumulative_flow']}.",
            "selected_edges": [list(e) for e in used_edges],
            "current_edge": None,
            "highlight_nodes": ap["path"],
        })
        step_num += 1

    cut_edges = [[e["source"], e["target"]] for e in res["min_cut_edges"]]
    steps.append({
        "step": step_num,
        "action": "done",
        "edge": None,
        "weight": res["max_flow"],
        "description": (
            f"Hotovo! Žádná další zlepšující polocesta neexistuje. Maximální tok |f_max| = {res['max_flow']}. "
            f"Minimální řez: S = {{{', '.join(_node_letter(x) for x in res['min_cut_sets'][0])}}}, "
            f"T = {{{', '.join(_node_letter(x) for x in res['min_cut_sets'][1])}}}."
        ),
        "selected_edges": cut_edges if cut_edges else used_edges,
        "current_edge": None,
        "highlight_nodes": res["min_cut_sets"][0],
    })

    return {
        "algorithm": "edmonds_karp",
        "algorithm_name": "Edmondsův–Karpův algoritmus (Maximální tok)",
        "steps": steps,
        "result_edges": cut_edges,
        "total_weight": res["max_flow"],
        "error": None,
    }


# ============================================================================
# PŘEDNÁŠKY 6, 8, 9: ČÍNSKÝ POŠŤÁK, TSP, PÁROVÁNÍ A POKRYTÍ, HRANOVÉ BARVENÍ
# ============================================================================

def chinese_postman(G: nx.Graph, node_labels: Optional[List[str]] = None) -> dict:
    """
    Problém čínského pošťáka — Chinese Postman Problem (TGR06 str. 10–13).
    Pro neorientovaný souvislý graf s nezápornými vahami najde nejkratší uzavřený sled
    procházející každou hranu alespoň jednou.
    """
    try:
        if G.is_directed():
            return {"error": "Klasický problém čínského pošťáka (párovaní lichých uzlů) je implementován pro neorientované grafy."}
        if G.number_of_edges() == 0:
            return {"error": "Graf neobsahuje žádné hrany."}
        if not nx.is_connected(G):
            return {"error": "Graf není souvislý — uzavřený sled procházející všemi hranami neexistuje."}

        is_w = nx.is_weighted(G)
        orig_weight = 0.0
        for _, _, d in G.edges(data=True):
            w = float(d.get("weight", 1)) if is_w else 1.0
            if w < 0:
                return {"error": "Problém čínského pošťáka vyžaduje nezáporné váhy hran."}
            orig_weight += w

        odd_nodes = sorted(int(u) for u, deg in G.degree() if deg % 2 == 1)
        MG = nx.MultiGraph()
        MG.add_nodes_from(G.nodes())
        for u, v, d in G.edges(data=True):
            MG.add_edge(int(u), int(v), weight=float(d.get("weight", 1)) if is_w else 1.0)

        extra_cost = 0.0
        paired_paths = []

        if odd_nodes:
            # Sestavíme úplný graf nad lichými uzly s nejkratšími vzdálenostmi
            K_odd = nx.Graph()
            sp_cache: Dict[Tuple[int, int], Tuple[float, List[int]]] = {}
            weight_attr = "weight" if is_w else None
            for i in range(len(odd_nodes)):
                u = odd_nodes[i]
                dists, paths = nx.single_source_dijkstra(G, u, weight=weight_attr)
                for j in range(i + 1, len(odd_nodes)):
                    v = odd_nodes[j]
                    d_uv = float(dists[v])
                    sp_cache[(u, v)] = (d_uv, [int(x) for x in paths[v]])
                    K_odd.add_edge(u, v, weight=d_uv)

            matching = nx.min_weight_matching(K_odd, weight="weight")
            for u, v in sorted((min(a, b), max(a, b)) for a, b in matching):
                d_uv, path_uv = sp_cache[(u, v)]
                extra_cost += d_uv
                paired_paths.append({
                    "pair": f"{_node_letter(u, node_labels)}–{_node_letter(v, node_labels)}",
                    "path_labels": [_node_letter(x, node_labels) for x in path_uv],
                    "cost": _clean_num(d_uv),
                })
                for k in range(len(path_uv) - 1):
                    a, b = path_uv[k], path_uv[k + 1]
                    w_ab = float(G[a][b].get("weight", 1)) if is_w else 1.0
                    MG.add_edge(a, b, weight=w_ab)

        circuit = list(nx.eulerian_circuit(MG, source=sorted(G.nodes())[0]))
        tour_nodes = [int(circuit[0][0])] + [int(v) for _, v in circuit]

        return {
            "is_already_eulerian": len(odd_nodes) == 0,
            "odd_nodes": odd_nodes,
            "odd_nodes_labels": [_node_letter(x, node_labels) for x in odd_nodes],
            "paired_paths": paired_paths,
            "original_weight": _clean_num(orig_weight),
            "extra_cost": _clean_num(extra_cost),
            "total_cost": _clean_num(orig_weight + extra_cost),
            "tour_nodes": tour_nodes,
            "tour_labels": [_node_letter(x, node_labels) for x in tour_nodes],
            "error": None,
        }
    except Exception as e:
        return {"error": str(e)}


def tsp_solve(G: nx.Graph, node_labels: Optional[List[str]] = None) -> dict:
    """
    Problém obchodního cestujícího — TSP (TGR06 str. 18–26).
    - Exaktní řešení (Held–Karp dynamické programování) pro grafy do 14 uzlů.
    - Hladová heuristika nejbližšího souseda (Nearest Neighbor, TGR06 str. 23).
    """
    try:
        nodes = sorted(int(u) for u in G.nodes())
        n = len(nodes)
        if n < 3:
            return {"error": "TSP vyžaduje alespoň 3 uzly."}

        idx_of = {u: i for i, u in enumerate(nodes)}
        is_w = nx.is_weighted(G)
        INF = float("inf")

        # Matice přímých vzdáleností
        W = [[INF] * n for _ in range(n)]
        for u, v, d in G.edges(data=True):
            i, j = idx_of[int(u)], idx_of[int(v)]
            if i == j:
                continue
            w = float(d.get("weight", 1)) if is_w else 1.0
            if w < W[i][j]:
                W[i][j] = w
            if not G.is_directed() and w < W[j][i]:
                W[j][i] = w

        # 1. Hladová heuristika nejbližšího souseda (TGR06 str. 23) z uzlu 0
        nn_cycle = None
        nn_cost = None
        visited = {0}
        curr = 0
        order = [0]
        cost_acc = 0.0
        ok_nn = True
        while len(visited) < n:
            best_nxt = None
            best_w = INF
            for nxt in range(n):
                if nxt not in visited and W[curr][nxt] < best_w:
                    best_w = W[curr][nxt]
                    best_nxt = nxt
            if best_nxt is None:
                ok_nn = False
                break
            visited.add(best_nxt)
            order.append(best_nxt)
            cost_acc += best_w
            curr = best_nxt
        if ok_nn and not math.isinf(W[curr][0]):
            nn_cycle = [nodes[i] for i in order] + [nodes[0]]
            nn_cost = _clean_num(cost_acc + W[curr][0])

        # 2. Exaktní řešení (Held–Karp DP) pro n <= 14
        opt_cycle = None
        opt_cost = None
        exact_skipped = n > 14

        if not exact_skipped:
            dp: Dict[Tuple[int, int], float] = {(1, 0): 0.0}
            parent: Dict[Tuple[int, int], int] = {}

            for mask in range(1, 1 << n):
                if not (mask & 1):
                    continue
                for u in range(n):
                    state = (mask, u)
                    if state not in dp:
                        continue
                    cur_cost = dp[state]
                    for v in range(1, n):
                        if mask & (1 << v):
                            continue
                        w_uv = W[u][v]
                        if math.isinf(w_uv):
                            continue
                        nmask = mask | (1 << v)
                        nstate = (nmask, v)
                        ncost = cur_cost + w_uv
                        if ncost < dp.get(nstate, INF):
                            dp[nstate] = ncost
                            parent[nstate] = u

            full_mask = (1 << n) - 1
            best_total = INF
            best_last = None
            for u in range(1, n):
                if (full_mask, u) in dp and not math.isinf(W[u][0]):
                    cand = dp[(full_mask, u)] + W[u][0]
                    if cand < best_total:
                        best_total = cand
                        best_last = u

            if best_last is not None:
                opt_cost = _clean_num(best_total)
                rev_path = [0, best_last]
                mask = full_mask
                curr = best_last
                while curr != 0:
                    prev_u = parent[(mask, curr)]
                    mask ^= (1 << curr)
                    curr = prev_u
                    rev_path.append(curr)
                rev_path.reverse()
                opt_cycle = [nodes[i] for i in rev_path]

        ratio = None
        if opt_cost and nn_cost and opt_cost > 0:
            ratio = round(nn_cost / opt_cost, 3)

        return {
            "has_hamilton_tour": opt_cycle is not None or nn_cycle is not None,
            "exact_skipped": exact_skipped,
            "optimal_cycle": opt_cycle,
            "optimal_cycle_labels": [_node_letter(x, node_labels) for x in opt_cycle] if opt_cycle else [],
            "optimal_cost": opt_cost,
            "heuristic_cycle": nn_cycle,
            "heuristic_cycle_labels": [_node_letter(x, node_labels) for x in nn_cycle] if nn_cycle else [],
            "heuristic_cost": nn_cost,
            "approximation_ratio": ratio,
            "error": None,
        }
    except Exception as e:
        return {"error": str(e)}


def matching_and_covering(G: nx.Graph, node_labels: Optional[List[str]] = None) -> dict:
    """
    Párování a pokrytí grafu (TGR08 str. 1–21):
    - Největší párování (Maximum Cardinality Matching) ν(G) a kontrola perfektního párování.
    - Pro ohodnocený graf: maximální vážené párování.
    - Pro bipartitní graf: minimální uzlové pokrytí (Königova–Egerváryho věta)
      a přiřazovací problém (minimální vážené perfektní párování, existuje-li).
    """
    try:
        H = nx.Graph()
        H.add_nodes_from(int(u) for u in G.nodes())
        is_w = nx.is_weighted(G)
        for u, v, d in G.edges(data=True):
            u_i, v_i = int(u), int(v)
            if u_i == v_i:
                continue
            w = float(d.get("weight", 1)) if is_w else 1.0
            if not H.has_edge(u_i, v_i):
                H.add_edge(u_i, v_i, weight=w)

        n = H.number_of_nodes()
        if n == 0:
            return {"error": "Graf je prázdný."}

        # Největší párování (kardinalita)
        H_unw = nx.Graph()
        H_unw.add_nodes_from(H.nodes())
        H_unw.add_edges_from(H.edges())
        max_m = nx.max_weight_matching(H_unw, maxcardinality=True)
        max_m_edges = sorted((min(u, v), max(u, v)) for u, v in max_m)
        is_perfect = (2 * len(max_m_edges) == n)

        # Vážené párování (pokud je graf vážený)
        max_weight_edges = None
        max_weight_total = None
        if is_w and H.number_of_edges() > 0:
            wm = nx.max_weight_matching(H, maxcardinality=False, weight="weight")
            max_weight_edges = [
                {
                    "pair": f"{_node_letter(min(u, v), node_labels)}–{_node_letter(max(u, v), node_labels)}",
                    "weight": _clean_num(H[u][v].get("weight", 1)),
                }
                for u, v in sorted((min(a, b), max(a, b)) for a, b in wm)
            ]
            max_weight_total = _clean_num(sum(H[u][v].get("weight", 1) for u, v in wm))

        # Bipartitní analýza: Königova věta (min. uzlové pokrytí) & Přiřazovací problém
        is_bip = nx.is_bipartite(H)
        min_vertex_cover = None
        assignment_edges = None
        assignment_total = None

        if is_bip and H.number_of_edges() > 0:
            try:
                # Bipartitní komponenty mohou být nesouvislé — použijeme coloring
                color = nx.bipartite.color(H)
                top_nodes = {u for u, c in color.items() if c == 0}
                bip_matching = nx.bipartite.hopcroft_karp_matching(H, top_nodes=top_nodes)
                cover = nx.bipartite.to_vertex_cover(H, bip_matching, top_nodes=top_nodes)
                min_vertex_cover = [_node_letter(x, node_labels) for x in sorted(cover)]

                # Přiřazovací problém (Maďarský / minimální vážené perfektní párování bez závislosti na scipy)
                if is_w and is_perfect:
                    bot_nodes = set(H.nodes()) - top_nodes
                    if len(top_nodes) == len(bot_nodes):
                        full_m = nx.min_weight_matching(H, weight="weight")
                        if 2 * len(full_m) == n:
                            a_edges = []
                            a_tot = 0.0
                            for u, v in sorted((min(a, b), max(a, b)) for a, b in full_m):
                                w_uv = H[u][v].get("weight", 1)
                                a_tot += w_uv
                                a_edges.append({
                                    "pair": f"{_node_letter(u, node_labels)}–{_node_letter(v, node_labels)}",
                                    "weight": _clean_num(w_uv),
                                })
                            assignment_edges = a_edges
                            assignment_total = _clean_num(a_tot)
            except Exception:
                pass

        return {
            "max_matching_size": len(max_m_edges),
            "max_matching_edges": [f"{_node_letter(u, node_labels)}–{_node_letter(v, node_labels)}" for u, v in max_m_edges],
            "is_perfect_matching": is_perfect,
            "is_bipartite": is_bip,
            "min_vertex_cover": min_vertex_cover,
            "min_vertex_cover_size": len(min_vertex_cover) if min_vertex_cover is not None else None,
            "max_weight_matching_edges": max_weight_edges,
            "max_weight_matching_total": max_weight_total,
            "assignment_edges": assignment_edges,
            "assignment_total": assignment_total,
            "error": None,
        }
    except Exception as e:
        return {"error": str(e)}


def edge_coloring(
    G: nx.Graph,
    edge_list: Optional[List[dict]] = None,
    node_labels: Optional[List[str]] = None,
) -> dict:
    """
    Hranové barvení grafu — chromatický index χ_H(G) (TGR09 str. 17–21).
    Barví hrany tak, aby žádné dvě incidentní hrany neměly stejnou barvu (přes hranový graf L(G)).
    """
    try:
        edges = _normalize_edges(G, edge_list)
        non_loop_edges = [e for e in edges if e["source"] != e["target"]]
        if not non_loop_edges:
            return {
                "chromatic_index": 0,
                "max_degree_delta": 0,
                "vizing_bound": 0,
                "color_classes": {},
                "error": "Graf neobsahuje žádné hrany (kromě případných smyček).",
            }

        # Sestavíme hranový graf L(G), kde uzly odpovídají indexům v non_loop_edges
        L = nx.Graph()
        for idx in range(len(non_loop_edges)):
            L.add_node(idx)
        for i in range(len(non_loop_edges)):
            u1, v1 = non_loop_edges[i]["source"], non_loop_edges[i]["target"]
            for j in range(i + 1, len(non_loop_edges)):
                u2, v2 = non_loop_edges[j]["source"], non_loop_edges[j]["target"]
                if u1 in (u2, v2) or v1 in (u2, v2):
                    L.add_edge(i, j)

        raw_colors = nx.coloring.greedy_color(L, strategy="largest_first")
        num_colors = (max(raw_colors.values()) + 1) if raw_colors else 0

        color_classes: Dict[str, List[str]] = {}
        edge_colors: Dict[str, int] = {}
        for idx, c in sorted(raw_colors.items()):
            e = non_loop_edges[idx]
            desc = f"{e['label']} ({_node_letter(e['source'], node_labels)}–{_node_letter(e['target'], node_labels)})"
            edge_colors[e["label"]] = int(c) + 1
            color_classes.setdefault(f"Barva {int(c) + 1}", []).append(desc)

        # Maximální stupeň Δ(G) pro Vizingovu větu (Δ <= χ_H <= Δ + 1 pro jednoduché grafy)
        deg_cnt: Dict[int, int] = {}
        for e in non_loop_edges:
            deg_cnt[e["source"]] = deg_cnt.get(e["source"], 0) + 1
            deg_cnt[e["target"]] = deg_cnt.get(e["target"], 0) + 1
        delta = max(deg_cnt.values()) if deg_cnt else 0

        return {
            "chromatic_index": int(num_colors),
            "max_degree_delta": int(delta),
            "vizing_bound": int(delta + 1),
            "edge_colors": edge_colors,
            "color_classes": color_classes,
            "error": None,
        }
    except Exception as e:
        return {"chromatic_index": 0, "error": str(e)}
