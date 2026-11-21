"""
exporter.py — Export a import grafů pro UIS MENDELU (.tg, CSV, JSON)

Podporuje plnou oficiální gramatiku .tg ze cvičení PEF MENDELU (tg-c01.pdf):
    u identifikátor [ohodnocení];
    h uzel1 (< | - | >) uzel2 [ohodnocení] [:označení];

Exportuje vygenerovaná grafová zadání a výsledky algoritmů do .tg, CSV a JSON.
"""

import csv
import json
import io
from typing import List, Optional


def index_to_label(i: int) -> str:
    """Převede číselný index uzlu (0, 1, 2...) na písmenný label (A, B, C... Z, AA, AB...)."""
    if i < 26:
        return chr(65 + i)
    return chr(65 + (i // 26) - 1) + chr(65 + (i % 26))


def _format_num(val):
    if isinstance(val, float) and val.is_integer():
        return int(val)
    return val


def export_to_tg(graph_data: dict, use_letters: bool = True) -> str:
    """
    Exportuje jeden graf do formátu .tg (plně kompatibilní s UIS MENDELU).

    - Pro orientované grafy používá operátor '>' (např. h A > B 10 :h1;).
    - Pro neorientované grafy používá operátor '-' (např. h A - B 10 :h1;).
    - Zachovává případná vlastní označení uzlů, vah uzlů a názvů hran (:h1...).
    """
    output = io.StringIO()
    edges = graph_data.get("edge_list", [])
    config = graph_data.get("config", {})
    props = graph_data.get("properties", {})
    is_weighted = config.get("weighted", props.get("is_weighted", False))
    is_directed = config.get("directed", props.get("is_directed", False))
    node_labels = graph_data.get("node_labels") or config.get("node_labels")
    node_weights = graph_data.get("node_weights") or config.get("node_weights") or {}

    node_count = props.get("node_count", len(graph_data.get("adjacency_matrix", [])))

    def fmt_node(n: int) -> str:
        idx = int(n)
        if use_letters and node_labels and 0 <= idx < len(node_labels):
            return str(node_labels[idx])
        return index_to_label(idx) if use_letters else str(idx)

    # Uzly
    for i in range(node_count):
        nw = node_weights.get(str(i), node_weights.get(i))
        if nw is not None:
            output.write(f"u {fmt_node(i)} {_format_num(nw)};\n")
        else:
            output.write(f"u {fmt_node(i)};\n")

    # Hrany
    op = ">" if is_directed else "-"
    for idx, edge in enumerate(edges):
        source = fmt_node(edge["source"])
        target = fmt_node(edge["target"])
        weight = edge.get("weight")
        edge_label = edge.get("label") or f"h{idx + 1}"
        if not str(edge_label).startswith(":"):
            edge_label_str = f":{edge_label}"
        else:
            edge_label_str = str(edge_label)

        if is_weighted and weight is not None:
            w_val = _format_num(weight)
            output.write(f"h {source} {op} {target} {w_val} {edge_label_str};\n")
        else:
            output.write(f"h {source} {op} {target} {edge_label_str};\n")

    return output.getvalue()


def parse_tg(tg_content: str, directed: Optional[bool] = None) -> dict:
    """
    Načte graf ze zápisu ve formátu .tg (dle specifikace tg-c01.pdf PEF MENDELU)
    a převede jej na strukturu kompatibilní s aplikací.

    Podporuje:
    - dvouprůchodové načítání (správné pořadí uzlů i při prokládaném zápisu jako 01.tg a 05.tg),
    - automatickou detekci orientovanosti z operátorů ('>' / '<' => orientovaný, '-' => neorientovaný),
    - opačnou orientaci '<' (h A < E 2 :h4; znamená hranu E → A),
    - volitelné ohodnocení uzlů (u A 5;) a placeholder uzly binárních stromů (u *;),
    - záporná i desetinná ohodnocení hran (10.tg, 13.tg),
    - volitelné identifikátory hran (:h1, :h2...),
    - detekci smyček (03.tg, 08.tg) a násobných hran (04.tg, 15.tg).
    """
    import networkx as nx

    explicit_nodes = []
    node_weights_by_name = {}
    raw_edge_tokens = []
    has_weights = False
    saw_directed_op = False
    saw_undirected_op = False

    # Odstraníme komentáře (pokud jsou) a rozdělíme po střednících
    statements = tg_content.replace("\r", "\n").split(";")

    # 1. PRŮCHOD: sesbíráme všechny explicitní deklarace uzlů 'u ...' a surové hrany 'h ...'
    for stmt in statements:
        line = stmt.strip()
        if not line:
            continue
        # Ignorovat případné řádkové komentáře před příkazem
        cleaned_lines = [ln.strip() for ln in line.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        if not cleaned_lines:
            continue
        line = " ".join(cleaned_lines)
        parts = line.split()
        if not parts:
            continue

        kind = parts[0].lower()
        if kind == "u" and len(parts) >= 2:
            node_name = parts[1]
            if node_name == "*":
                # Placeholder prázdného podstromu u binárního stromu dle tg-c01.pdf
                continue
            if node_name not in explicit_nodes:
                explicit_nodes.append(node_name)
            if len(parts) >= 3:
                try:
                    val = float(parts[2])
                    node_weights_by_name[node_name] = _format_num(val)
                except ValueError:
                    pass
        elif kind == "h" and len(parts) >= 4:
            u_name = parts[1]
            op = parts[2]
            v_name = parts[3]

            if op in (">", "<"):
                saw_directed_op = True
            elif op == "-":
                saw_undirected_op = True

            weight = None
            label = None
            for token in parts[4:]:
                if token.startswith(":"):
                    lbl = token[1:].strip()
                    if lbl:
                        label = lbl
                else:
                    try:
                        val = float(token)
                        weight = _format_num(val)
                        has_weights = True
                    except ValueError:
                        pass

            if op == "<":
                u_name, v_name = v_name, u_name

            raw_edge_tokens.append((u_name, v_name, weight, label, op))

    # 2. PRŮCHOD: doplníme případné nedeklarované uzly na konec za explicitně deklarované
    raw_nodes = list(explicit_nodes)
    for u_name, v_name, _, _, _ in raw_edge_tokens:
        if u_name not in raw_nodes:
            raw_nodes.append(u_name)
        if v_name not in raw_nodes:
            raw_nodes.append(v_name)

    if len(raw_nodes) < 2:
        raise ValueError("Soubor .tg musí obsahovat alespoň 2 uzly (např. 'u A; u B;').")
    if len(raw_edge_tokens) < 1:
        raise ValueError("Soubor .tg musí obsahovat alespoň 1 hranu (např. 'h A > B :h1;' nebo 'h A - B :h1;').")

    # Automatická detekce orientovanosti, pokud caller nespecifikoval explicitně
    if directed is None:
        is_directed = saw_directed_op and not (saw_undirected_op and not saw_directed_op)
        if saw_directed_op:
            is_directed = True
        else:
            is_directed = False
    else:
        is_directed = bool(directed)

    node_map = {name: idx for idx, name in enumerate(raw_nodes)}
    n = len(raw_nodes)
    node_weights = {
        str(node_map[name]): w
        for name, w in node_weights_by_name.items()
        if name in node_map
    }

    G = nx.DiGraph() if is_directed else nx.Graph()
    G.add_nodes_from(range(n))

    edge_list = []
    seen_pairs = set()
    has_selfloops = False
    has_multiedges = False

    # Přiřazení výchozích názvů h1..hm pro hrany bez explicitního :označení
    used_labels = {lbl for _, _, _, lbl, _ in raw_edge_tokens if lbl}
    auto_idx = 1

    for u_name, v_name, weight, label, _ in raw_edge_tokens:
        u_idx = node_map[u_name]
        v_idx = node_map[v_name]

        if u_idx == v_idx:
            has_selfloops = True

        pair_key = (u_idx, v_idx) if is_directed else (min(u_idx, v_idx), max(u_idx, v_idx))
        if pair_key in seen_pairs:
            has_multiedges = True
        else:
            seen_pairs.add(pair_key)

        if label is None:
            while f"h{auto_idx}" in used_labels:
                auto_idx += 1
            label = f"h{auto_idx}"
            used_labels.add(label)
            auto_idx += 1

        w = weight if (has_weights and weight is not None) else (1 if has_weights else None)

        edge_entry = {"source": u_idx, "target": v_idx, "label": label}
        if w is not None:
            edge_entry["weight"] = w
        edge_list.append(edge_entry)

        # Do jednoduchého NetworkX grafu přidáme hranu (při multihraně ponecháme nižší váhu)
        if w is not None:
            if not G.has_edge(u_idx, v_idx):
                G.add_edge(u_idx, v_idx, weight=w, label=label)
            else:
                existing_w = G[u_idx][v_idx].get("weight", w)
                if w < existing_w:
                    G[u_idx][v_idx]["weight"] = w
        else:
            if not G.has_edge(u_idx, v_idx):
                G.add_edge(u_idx, v_idx, label=label)

    # Matice sousednosti (pro vážené prosté grafy obsahuje váhy; pro nevážené/multigrafy počty hran)
    matrix = [[0] * n for _ in range(n)]
    if has_weights and not has_multiedges:
        for u, v, data in G.edges(data=True):
            w = data.get("weight", 1)
            matrix[u][v] = w
            if not is_directed:
                matrix[v][u] = w
    else:
        for e in edge_list:
            u, v = e["source"], e["target"]
            if u == v:
                matrix[u][v] += 1 if is_directed else 2
            else:
                matrix[u][v] += 1
                if not is_directed:
                    matrix[v][u] += 1

    return {
        "graph": G,
        "adjacency_matrix": matrix,
        "edge_list": edge_list,
        "node_labels": raw_nodes,
        "node_weights": node_weights,
        "weighted": has_weights,
        "directed": is_directed,
        "has_selfloops": has_selfloops,
        "has_multiedges": has_multiedges,
        "node_count": n,
        "edge_count": len(edge_list),
    }


def export_to_csv(graphs: list) -> str:
    """
    CSV formát pro UIS MENDELU.

    Sloupce: graph_id, popis_grafu, typ_otazky, otazka, spravna_odpoved
    """
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";", quoting=csv.QUOTE_ALL)

    writer.writerow([
        "graph_id",
        "popis_grafu",
        "typ_otazky",
        "otazka",
        "spravna_odpoved",
    ])

    for graph_data in graphs:
        graph_id = graph_data["graph_id"]
        props = graph_data.get("properties", {})
        algos = graph_data.get("algorithms", {})
        config = graph_data.get("config", {})

        desc_parts = [
            f"Uzlů: {props.get('node_count', '?')}",
            f"Hran: {props.get('edge_count', '?')}",
        ]
        if config.get("directed"):
            desc_parts.append("orientovaný")
        if config.get("weighted"):
            desc_parts.append("ohodnocený")
        if config.get("connected") or props.get("is_connected"):
            desc_parts.append("souvislý")
        description = ", ".join(desc_parts)

        # Nejkratší cesta (Dijkstra)
        if "shortest_path" in algos:
            sp = algos["shortest_path"]
            if sp.get("error") is None and sp.get("path"):
                writer.writerow([
                    graph_id, description, "shortest_path",
                    f"Jaká je nejkratší cesta z {index_to_label(sp['path'][0])} do {index_to_label(sp['path'][-1])}?",
                    f"Cesta: {' → '.join(index_to_label(x) for x in sp['path'])}, Vzdálenost: {sp['distance']}",
                ])

        # Minimální kostra (MST)
        if "mst" in algos:
            mst = algos["mst"]
            if mst.get("error") is None:
                writer.writerow([
                    graph_id, description, "mst_weight",
                    "Jaká je celková váha minimální kostry (MST)?",
                    f"Celková váha: {mst['total_weight']}",
                ])

        # Maximální kostra
        if "max_spanning_tree" in algos:
            max_st = algos["max_spanning_tree"]
            if max_st.get("error") is None:
                writer.writerow([
                    graph_id, description, "max_spanning_tree",
                    "Jaká je celková váha maximální kostry grafu?",
                    f"Celková váha: {max_st['total_weight']}",
                ])

        # Počet koster (Kirchhoff)
        if "spanning_tree_count" in algos:
            stc = algos["spanning_tree_count"]
            if stc.get("error") is None:
                writer.writerow([
                    graph_id, description, "spanning_tree_count",
                    "Kolik různých koster má tento graf (Kirchhoffova věta)?",
                    f"Počet koster: {stc['count']}",
                ])

        # Metoda kritické cesty (CPM)
        if "cpm" in algos:
            cpm = algos["cpm"]
            if cpm.get("error") is None:
                cpaths = [" → ".join(p) for p in cpm.get("critical_paths_labels", [])]
                writer.writerow([
                    graph_id, description, "cpm",
                    "Jaká je minimální doba trvání projektu a kritická cesta (CPM)?",
                    f"Doba trvání: {cpm['project_duration']}, Kritická cesta: {' | '.join(cpaths)}",
                ])

        # Nejširší cesta
        if "widest_path" in algos:
            wp = algos["widest_path"]
            if wp.get("error") is None and wp.get("path"):
                writer.writerow([
                    graph_id, description, "widest_path",
                    f"Jaká je nejširší cesta z {index_to_label(wp['source'])} do {index_to_label(wp['target'])}?",
                    f"Cesta: {' → '.join(index_to_label(x) for x in wp['path'])}, Šířka (úzké hrdlo): {wp['bottleneck']}",
                ])

        # Topologické třídění
        if "topological_sort" in algos:
            ts = algos["topological_sort"]
            if ts.get("error") is None and ts.get("valid"):
                writer.writerow([
                    graph_id, description, "topological_order",
                    "Jaké je topologické pořadí uzlů?",
                    f"Pořadí: {' → '.join(index_to_label(x) for x in ts['order'])}",
                ])

        # Bipartitnost
        if "bipartite" in algos:
            bp = algos["bipartite"]
            if bp.get("error") is None:
                writer.writerow([
                    graph_id, description, "bipartite_check",
                    "Je graf bipartitní? Pokud ano, uveďte rozdělení.",
                    f"Bipartitní: {'Ano' if bp['is_bipartite'] else 'Ne'}"
                    + (f", Množiny: {bp['sets']}" if bp.get("sets") else ""),
                ])

        # Bellman-Ford
        if "bellman_ford" in algos:
            bf = algos["bellman_ford"]
            if bf.get("error") is None and bf.get("path"):
                writer.writerow([
                    graph_id, description, "bellman_ford",
                    f"Jaká je nejkratší cesta (Bellman–Ford) z {index_to_label(bf['source'])} do {index_to_label(bf['target'])}?",
                    f"Cesta: {' → '.join(index_to_label(x) for x in bf['path'])}, Vzdálenost: {bf['distance']}",
                ])

        # Maximální tok a minimální řez
        if "max_flow" in algos:
            mf = algos["max_flow"]
            if mf.get("error") is None:
                writer.writerow([
                    graph_id, description, "max_flow",
                    f"Jaká je velikost maximálního toku (a minimálního řezu) z {index_to_label(mf.get('source', 0))} do {index_to_label(mf.get('sink', 1))}?",
                    f"Maximální tok: {mf['max_flow']}",
                ])

        # Uzlové barvení
        if "coloring" in algos:
            col = algos["coloring"]
            if col.get("error") is None:
                writer.writerow([
                    graph_id, description, "graph_coloring",
                    "Jaký je horní odhad chromatického čísla χ(G)?",
                    f"Počet barev: {col['chromatic_number']}, Obarvení: {col['coloring']}",
                ])

        # Hranové barvení
        if "edge_coloring" in algos:
            ec = algos["edge_coloring"]
            if ec.get("error") is None:
                writer.writerow([
                    graph_id, description, "edge_coloring",
                    "Jaký je chromatický index χ_H(G) (hranové barvení)?",
                    f"Počet barev hran: {ec['chromatic_index']}",
                ])

        # Eulerovský tah / kružnice
        if "euler" in algos:
            eu = algos["euler"]
            if eu.get("error") is None:
                writer.writerow([
                    graph_id, description, "euler_check",
                    "Obsahuje graf Eulerovský tah nebo Eulerovskou kružnici?",
                    f"Kružnice: {'Ano' if eu['has_euler_circuit'] else 'Ne'}, Tah: {'Ano' if eu['has_euler_path'] else 'Ne'}",
                ])

        # Čínský pošťák
        if "chinese_postman" in algos:
            cpp = algos["chinese_postman"]
            if cpp.get("error") is None:
                writer.writerow([
                    graph_id, description, "chinese_postman",
                    "Jaká je délka optimálního uzavřeného sledu v problému čínského pošťáka?",
                    f"Celková délka: {cpp['total_cost']} (přidaná délka: {cpp['extra_cost']})",
                ])

        # Hamiltonovská cesta / kružnice & TSP
        if "hamilton" in algos:
            hm = algos["hamilton"]
            if hm.get("error") is None:
                writer.writerow([
                    graph_id, description, "hamilton_check",
                    "Obsahuje graf Hamiltonovskou cestu nebo kružnici?",
                    f"Kružnice: {'Ano' if hm['has_hamilton_cycle'] else 'Ne'}, Cesta: {'Ano' if hm['has_hamilton_path'] else 'Ne'}",
                ])

        if "tsp" in algos:
            tsp = algos["tsp"]
            if tsp.get("error") is None and tsp.get("optimal_cost") is not None:
                writer.writerow([
                    graph_id, description, "tsp",
                    "Jaká je délka nejkratší Hamiltonovské kružnice (TSP)?",
                    f"Délka: {tsp['optimal_cost']}, Okruh: {' → '.join(tsp.get('optimal_cycle_labels', []))}",
                ])

        # Párování
        if "matching" in algos:
            mt = algos["matching"]
            if mt.get("error") is None:
                writer.writerow([
                    graph_id, description, "matching",
                    "Jaká je velikost největšího párování ν(G)?",
                    f"Velikost: {mt['max_matching_size']}, Perfektní: {'Ano' if mt['is_perfect_matching'] else 'Ne'}",
                ])

        # Vlastnosti grafu
        writer.writerow([
            graph_id, description, "graph_properties",
            "Uveďte základní vlastnosti grafu (hustota, průměr, rovinný, regulární, úplný, prostý, jednoduchý).",
            f"Hustota: {props.get('density', '?')}, "
            f"Průměr: {props.get('diameter', '?')}, "
            f"Rovinný: {'Ano' if props.get('is_planar') else 'Ne'}, "
            f"Prostý: {'Ano' if props.get('is_simple_no_multiedges', True) else 'Ne'}, "
            f"Jednoduchý: {'Ano' if props.get('is_jednoduchy', True) else 'Ne'}, "
            f"Stupně: {props.get('degree_sequence', '?')}",
        ])

    return output.getvalue()


def export_to_json(graphs: list) -> str:
    """
    JSON formát pro případný přímý import do UIS.
    """
    export_data = []

    for graph_data in graphs:
        item = {
            "graph_id": graph_data["graph_id"],
            "config": graph_data.get("config", {}),
            "properties": graph_data.get("properties", {}),
            "algorithms": {},
            "adjacency_matrix": graph_data.get("adjacency_matrix", []),
            "edge_list": graph_data.get("edge_list", []),
        }

        algos = graph_data.get("algorithms", {})
        for key, value in algos.items():
            if isinstance(value, dict) and value.get("error") is None:
                item["algorithms"][key] = value

        export_data.append(item)

    return json.dumps(export_data, indent=2, ensure_ascii=False, default=str)
