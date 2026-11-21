"""
main.py — FastAPI aplikace pro generování a kontrolu grafů

Routy, vizualizace (Matplotlib + Pyvis), in-memory stav.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uuid
import random
import base64
import matplotlib
from datetime import datetime
matplotlib.use("Agg")  # Server nemá display
import matplotlib.pyplot as plt
import networkx as nx
from pyvis.network import Network

from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from models import GraphConfig, BatchConfig
from generator import generate_graph
from solver import (
    shortest_path_dijkstra,
    minimum_spanning_tree,
    topological_sort,
    is_bipartite_check,
    graph_properties,
    kruskal_steps,
    boruvka_steps,
    prim_steps,
    dijkstra_steps,
    bfs_steps,
    dfs_steps,
    ford_fulkerson_max_flow,
    edmonds_karp_steps,
    bellman_ford,
    bellman_ford_steps,
    cpm_steps,
    widest_path,
    widest_path_steps,
    safest_path,
    moore_shortest_path,
    longest_path_dag,
    graph_coloring,
    euler_path,
    hamilton_path,
    components_and_bridges,
    compute_all_algorithms,
)
from sample_library import list_sample_graphs, get_sample_meta, load_sample_tg
from grader import validate_student_answer
from exporter import export_to_csv, export_to_json, export_to_tg, parse_tg
from database import (
    init_db, save_graph, get_graph, get_all_graphs,
    delete_graph, delete_all_graphs, count_graphs, save_positions, load_positions,
    update_graph_tag, get_all_tags
)
from scenarios import build_scenario_for_graph, node_to_letter

import io

# ============================================================================
# APP SETUP
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializace SQLite databáze při startu aplikace."""
    init_db()
    yield


app = FastAPI(title="Teorie Grafů — Generátor zadání", version="1.0.0", lifespan=lifespan)

# Adresáře
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
GRAPHS_DIR = os.path.join(STATIC_DIR, "graphs")

# Vytvoř složku pro grafy
os.makedirs(GRAPHS_DIR, exist_ok=True)

# Statické soubory a šablony
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


def _cleanup_graph_files(graph_id: str) -> None:
    """Odstraní statické soubory (.png, .html) smazaného grafu."""
    for ext in ("png", "html"):
        filepath = os.path.join(GRAPHS_DIR, f"{graph_id}.{ext}")
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
            except OSError:
                pass



def _reconstruct_graph(graph_data: dict) -> nx.Graph:
    """
    Rekonstruuje NetworkX graf z uložených dat (hrany + konfigurace).
    Volá se pouze tehdy, když je potřeba spustit algoritmy
    (vizualizace průchodu, API graf data).
    """
    config = graph_data.get("config", {})
    is_directed = config.get("directed", False)
    G = nx.DiGraph() if is_directed else nx.Graph()

    # Přidej uzly (z matice sousednosti — zachovává počet uzlů)
    matrix = graph_data.get("adjacency_matrix", [])
    for i in range(len(matrix)):
        G.add_node(i)

    # Přidej hrany
    for edge in graph_data.get("edge_list", []):
        if edge.get("weight") is not None:
            G.add_edge(edge["source"], edge["target"], weight=edge["weight"])
        else:
            G.add_edge(edge["source"], edge["target"])

    return G


# ============================================================================
# VIZUALIZACE
# ============================================================================

def render_graph_png(G: nx.Graph, graph_id: str, custom_pos: Optional[dict] = None) -> str:
    """Vyrenderuje graf jako PNG do /static/graphs/{id}.png"""
    fig, ax = plt.subplots(1, 1, figsize=(7.4, 4.9))

    seed = 42
    pos = None
    if custom_pos:
        try:
            parsed = {}
            for n in G.nodes():
                c = custom_pos.get(str(n), custom_pos.get(int(n)))
                if c is not None and "x" in c and "y" in c:
                    # SVG osa Y roste dolů, Matplotlib osa Y roste nahoru
                    parsed[n] = (float(c["x"]), -float(c["y"]))
            if len(parsed) == G.number_of_nodes():
                xs = [p[0] for p in parsed.values()]
                ys = [p[1] for p in parsed.values()]
                dx = (max(xs) - min(xs)) or 1.0
                dy = (max(ys) - min(ys)) or 1.0
                cx, cy = (max(xs) + min(xs)) / 2.0, (max(ys) + min(ys)) / 2.0
                scale = max(dx, dy) / 2.0 or 1.0
                pos = {n: ((p[0] - cx) / scale, (p[1] - cy) / scale) for n, p in parsed.items()}
        except Exception:
            pos = None

    if pos is None:
        # Nepoužívat váhy hran jako sílu pružin (jinak se hrany s vysokou vahou smrsknou k sobě)
        if G.number_of_nodes() <= 14 and G.number_of_nodes() >= 3:
            try:
                pos = nx.kamada_kawai_layout(G, weight=None)
            except Exception:
                pos = nx.spring_layout(G, seed=seed, k=1.8, weight=None)
        else:
            pos = nx.spring_layout(G, seed=seed, k=1.8, weight=None)

    # Barvy uzlů
    node_colors = ["#4f46e5"] * G.number_of_nodes()

    # Nakresli uzly
    nx.draw_networkx_nodes(G, pos, ax=ax, node_color=node_colors,
                           node_size=1250, edgecolors="#312e81", linewidths=2.2)

    # Nakresli hrany
    edge_color = "#64748b"
    if G.is_directed():
        nx.draw_networkx_edges(G, pos, ax=ax, edge_color=edge_color,
                               arrows=True, arrowsize=22, width=2.2,
                               node_size=1250,
                               connectionstyle="arc3,rad=0.1")
    else:
        nx.draw_networkx_edges(G, pos, ax=ax, edge_color=edge_color, width=2.2)

    # Popisky uzlů: sjednocené označení A (0), B (1), ...
    node_labels = {n: f"{node_to_letter(n)} ({n})" for n in G.nodes()}
    nx.draw_networkx_labels(G, pos, labels=node_labels, ax=ax, font_size=9.5, font_weight="bold",
                            font_color="white")

    # Váhy na hranách
    if nx.is_weighted(G):
        raw_weights = nx.get_edge_attributes(G, "weight")
        edge_labels = {
            k: (int(v) if isinstance(v, float) and v.is_integer() else v)
            for k, v in raw_weights.items()
        }
        nx.draw_networkx_edge_labels(G, pos, edge_labels, ax=ax,
                                     font_size=10.5, font_weight="bold", font_color="#b91c1c",
                                     bbox=dict(boxstyle="round,pad=0.25",
                                              facecolor="white", edgecolor="#cbd5e1", alpha=0.95))

    ax.set_title(f"Graf {graph_id[:8]}", fontsize=12, fontweight="bold", color="#1e293b", pad=10)
    ax.margins(0.14)
    ax.axis("off")
    fig.tight_layout()

    # Uloží PNG
    filepath = os.path.join(GRAPHS_DIR, f"{graph_id}.png")
    fig.savefig(filepath, dpi=150, bbox_inches="tight",
                facecolor="white", edgecolor="none")
    plt.close(fig)

    return f"/static/graphs/{graph_id}.png"


def render_graph_interactive(G: nx.Graph, graph_id: str) -> str:
    """Vyrenderuje interaktivní HTML pomocí Pyvis do /static/graphs/{id}.html"""
    net = Network(
        height="600px",
        width="100%",
        directed=G.is_directed(),
        bgcolor="#1e1e2e",
        font_color="white",
        cdn_resources="remote",
    )

    # Přidej uzly se sjednoceným popiskem A (0), B (1), ...
    for node in G.nodes():
        net.add_node(
            int(node),
            label=f"{node_to_letter(node)} ({node})",
            color="#6366f1",
            size=26,
            font={"size": 14, "color": "white"},
        )

    # Přidej hrany
    for u, v, data in G.edges(data=True):
        weight = data.get("weight", None)
        if weight is not None:
            net.add_edge(int(u), int(v), value=weight,
                        title=f"Váha: {weight}", label=str(weight),
                        font={"size": 12, "color": "#ef4444"})
        else:
            net.add_edge(int(u), int(v))

    # Pyvis options
    net.set_options("""
    {
      "physics": {
        "forceAtlas2Based": {
          "gravitationalConstant": -50,
          "centralGravity": 0.01,
          "springLength": 150,
          "springConstant": 0.08
        },
        "solver": "forceAtlas2Based",
        "stabilization": {"iterations": 150}
      },
      "interaction": {
        "hover": true,
        "tooltipDelay": 200,
        "navigationButtons": true
      }
    }
    """)

    filepath = os.path.join(GRAPHS_DIR, f"{graph_id}.html")
    net.save_graph(filepath)

    return f"/static/graphs/{graph_id}.html"


# ============================================================================
# ROUTY
# ============================================================================

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Úvodní stránka."""
    return templates.TemplateResponse(request, "index.html", {
        "total_graphs": count_graphs(),
    })


@app.get("/generate", response_class=HTMLResponse)
async def generate_form(request: Request):
    """Formulář pro konfiguraci generování + knihovna 20 vzorových grafů ze cvičení."""
    return templates.TemplateResponse(request, "generate.html", {
        "sample_graphs": list_sample_graphs(),
    })


@app.post("/generate")
async def generate_post(
    request: Request,
    batch_size: int = Form(1),
    node_min: int = Form(5),
    node_max: int = Form(10),
    edge_min: int = Form(6),
    edge_max: int = Form(15),
    directed: bool = Form(False),
    weighted: bool = Form(True),
    weight_min: int = Form(1),
    weight_max: int = Form(10),
    connected: bool = Form(True),
    acyclic: bool = Form(False),
    bipartite: bool = Form(False),
    seed: str = Form(""),
    algo_shortest_path: bool = Form(False),
    algo_bellman_ford: bool = Form(True),
    algo_mst: bool = Form(False),
    algo_topological: bool = Form(False),
    algo_bipartite: bool = Form(False),
    algo_max_flow: bool = Form(True),
    algo_coloring: bool = Form(True),
    algo_euler: bool = Form(True),
    algo_hamilton: bool = Form(True),
    algo_components: bool = Form(True),
    unique_weights: bool = Form(False),
    allow_negative_edge: bool = Form(False),
    force_bridge: bool = Form(False),
    tag: str = Form(""),
):
    """Zpracuje formulář, vygeneruje grafy."""
    base_seed = int(seed) if seed.strip() else None
    generated_ids = []
    errors = []

    for i in range(batch_size):
        rng = random.Random(base_seed + i if base_seed is not None else None)
        n = rng.randint(node_min, node_max)
        m = rng.randint(edge_min, edge_max)

        # Automatické úpravy k zabránění chybám při nesmyslných vstupech
        if acyclic and not directed:
            m = n - 1
            
        if connected and not directed:
            m = max(m, n - 1)

        max_e = n * (n - 1) if directed else n * (n - 1) // 2
        if acyclic and directed:
            max_e = n * (n - 1) // 2
            
        if bipartite:
            half_a = n // 2
            half_b = n - half_a
            max_bipartite = half_a * half_b
            if directed:
                max_e = min(max_e, 2 * max_bipartite)
            else:
                max_e = min(max_e, max_bipartite)
                
        m = min(m, max_e)

        config = GraphConfig(
            node_count=n,
            edge_count=m,
            directed=directed,
            weighted=weighted,
            weight_min=weight_min,
            weight_max=weight_max,
            connected=connected,
            acyclic=acyclic,
            bipartite=bipartite,
            seed=base_seed + i if base_seed is not None else None,
            unique_weights=unique_weights,
            allow_negative_edge=allow_negative_edge,
            force_bridge=force_bridge,
            tag=tag.strip(),
        )

        try:
            result = generate_graph(config)
            G = result["graph"]
            graph_id = str(uuid.uuid4())

            # Vizualizace
            png_path = render_graph_png(G, graph_id)
            interactive_path = render_graph_interactive(G, graph_id)

            # Vlastnosti (kompletní Cvičení 1)
            props = graph_properties(G, edge_list=result["edge_list"])

            # Algoritmy (kompletní sylabus Cvičení 1–5 + TGR01–TGR09)
            algos = compute_all_algorithms(
                G,
                edge_list=result["edge_list"],
                flags={
                    "shortest_path": algo_shortest_path,
                    "bellman_ford": algo_bellman_ford,
                    "mst": algo_mst,
                    "topological": algo_topological,
                    "bipartite": algo_bipartite,
                    "max_flow": algo_max_flow,
                    "coloring": algo_coloring,
                    "euler": algo_euler,
                    "hamilton": algo_hamilton,
                    "components": algo_components,
                },
            )

            # Ulož do SQLite databáze
            graph_record = {
                "graph_id": graph_id,
                "config": config.model_dump(),
                "properties": props,
                "algorithms": algos,
                "adjacency_matrix": result["adjacency_matrix"],
                "edge_list": result["edge_list"],
                "png_path": png_path,
                "interactive_path": interactive_path,
                "seed": result["seed"],
                "created_at": datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
                "tag": tag.strip(),
            }
            save_graph(graph_record)

            generated_ids.append(graph_id)

        except ValueError as e:
            errors.append(f"Graf #{i + 1}: {str(e)}")
        except Exception as e:
            errors.append(f"Graf #{i + 1}: Neočekávaná chyba — {str(e)}")

    if errors and not generated_ids:
        return templates.TemplateResponse(request, "generate.html", {
            "errors": errors,
        })

    if len(generated_ids) == 1:
        return RedirectResponse(url=f"/result/{generated_ids[0]}", status_code=303)
    else:
        return RedirectResponse(url=f"/export?new=true&errors={len(errors)}", status_code=303)


def _create_record_from_tg(
    tg_content: str,
    directed: Optional[bool] = None,
    tag: str = "",
) -> dict:
    """Společná pomocná funkce pro import .tg souboru (manuální vložení i vzorový graf)."""
    parsed = parse_tg(tg_content, directed=directed)
    G = parsed["graph"]
    is_directed = parsed["directed"]
    graph_id = str(uuid.uuid4())

    png_path = render_graph_png(G, graph_id)
    interactive_path = render_graph_interactive(G, graph_id)
    props = graph_properties(G, edge_list=parsed["edge_list"], node_labels=parsed.get("node_labels"))
    algos = compute_all_algorithms(G, edge_list=parsed["edge_list"], node_labels=parsed.get("node_labels"))

    config_dict = {
        "node_count": parsed["node_count"],
        "edge_count": parsed["edge_count"],
        "directed": is_directed,
        "weighted": parsed["weighted"],
        "connected": props.get("is_connected", False),
        "acyclic": props.get("is_acyclic", False),
        "bipartite": props.get("is_bipartite", False),
        "node_labels": parsed.get("node_labels"),
        "node_weights": parsed.get("node_weights"),
        "seed": None,
    }

    graph_record = {
        "graph_id": graph_id,
        "config": config_dict,
        "properties": props,
        "algorithms": algos,
        "adjacency_matrix": parsed["adjacency_matrix"],
        "edge_list": parsed["edge_list"],
        "png_path": png_path,
        "interactive_path": interactive_path,
        "seed": None,
        "created_at": datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
        "tag": tag.strip(),
    }
    save_graph(graph_record)
    return graph_record


@app.post("/import-tg")
async def import_tg_post(
    request: Request,
    tg_content: str = Form(""),
    directed: Optional[bool] = Form(None),
    directed_mode: Optional[str] = Form(None),
    tag: str = Form(""),
):
    """Importuje existující .tg definici grafu (s automatickou detekcí orientovanosti z operátorů)."""
    if not tg_content.strip():
        return templates.TemplateResponse(request, "generate.html", {
            "errors": ["Vložte prosím obsah .tg souboru."],
            "sample_graphs": list_sample_graphs(),
        })

    # Rozhodnutí o orientovanosti: explicitní directed_mode má přednost, pak starší boolean directed, jinak auto
    if directed_mode == "directed":
        dir_arg: Optional[bool] = True
    elif directed_mode == "undirected":
        dir_arg = False
    elif directed_mode == "auto":
        dir_arg = None
    else:
        dir_arg = directed

    try:
        record = _create_record_from_tg(tg_content, directed=dir_arg, tag=tag or "Import .tg")
        return RedirectResponse(url=f"/result/{record['graph_id']}", status_code=303)
    except ValueError as e:
        return templates.TemplateResponse(request, "generate.html", {
            "errors": [str(e)],
            "sample_graphs": list_sample_graphs(),
        })
    except Exception as e:
        return templates.TemplateResponse(request, "generate.html", {
            "errors": [f"Chyba při importu .tg: {str(e)}"],
            "sample_graphs": list_sample_graphs(),
        })


@app.post("/import-sample/{sample_id}")
@app.get("/import-sample/{sample_id}")
async def import_sample_graph(sample_id: str, open: str = "result"):
    """Načte jeden z 20 oficiálních cvičných grafů (01.tg–20.tg) a okamžitě jej analyzuje."""
    meta = get_sample_meta(sample_id)
    if not meta:
        return JSONResponse({"error": f"Vzorový graf {sample_id} neexistuje."}, status_code=404)

    tg_content = load_sample_tg(meta["id"])
    record = _create_record_from_tg(
        tg_content,
        directed=None,  # automatická detekce z operátorů v .tg
        tag=f"Cvičení — {meta['filename']}",
    )
    if open == "exam":
        rec_sc = meta.get("recommended_scenario", "auto")
        return RedirectResponse(url=f"/exam/{record['graph_id']}?scenario={rec_sc}", status_code=303)
    return RedirectResponse(url=f"/result/{record['graph_id']}", status_code=303)


@app.get("/result/{graph_id}", response_class=HTMLResponse)
async def result_page(request: Request, graph_id: str):
    """Výsledky — graf + kompletní řešení (Cvičení 1–5 + Přednášky 1–9)."""
    graph_data = get_graph(graph_id)
    if not graph_data:
        return templates.TemplateResponse(request, "index.html", {
            "error": "Graf nebyl nalezen.",
            "total_graphs": count_graphs(),
        })

    # Zpětná kompatibilita: starší grafy v DB dynamicky obohatíme o nově přidané výpočty
    algos = graph_data.get("algorithms", {})
    props = graph_data.get("properties", {})
    if "representations" not in algos or "vertex_characteristics" not in algos or "is_planar" not in props:
        G = _reconstruct_graph(graph_data)
        edge_list = graph_data.get("edge_list")
        node_labels = graph_data.get("config", {}).get("node_labels")
        fresh_props = graph_properties(G, edge_list=edge_list, node_labels=node_labels)
        props.update(fresh_props)
        fresh_algos = compute_all_algorithms(G, edge_list=edge_list, node_labels=node_labels)
        for k, v in fresh_algos.items():
            algos.setdefault(k, v)
        graph_data["properties"] = props
        graph_data["algorithms"] = algos

    node_count = graph_data.get("properties", {}).get("node_count", 0)
    return templates.TemplateResponse(request, "result.html", {
        "graph": graph_data,
        "tg_content": export_to_tg(graph_data, use_letters=True),
        "nodes": list(range(node_count)),
    })


# ============================================================================
# VÝUKA — DEMO & DIDAKTICKÉ PŘEDVOLBY
# ============================================================================

@app.get("/teaching", response_class=HTMLResponse)
async def teaching_page(request: Request):
    """Stránka s předpřipravenými didaktickými scénáři pro výuku + vzorové grafy ze cvičení."""
    return templates.TemplateResponse(request, "teaching.html", {
        "tags": get_all_tags(),
        "sample_graphs": list_sample_graphs(),
    })


@app.post("/teaching/generate")
async def teaching_generate_post(
    request: Request,
    preset_type: str = Form("dijkstra"),
    tag: str = Form(""),
    unique_weights: Optional[str] = Form(None),
):
    """Vygeneruje graf a slovní zadání podle didaktického presetu."""
    seed = random.randint(1000, 999999)
    tag_clean = tag.strip() if tag.strip() else f"Výuka - {preset_type}"

    if preset_type == "dijkstra":
        config = GraphConfig(
            node_count=7,
            edge_count=10,
            directed=False,
            weighted=True,
            weight_min=2,
            weight_max=14,
            connected=True,
            acyclic=False,
            bipartite=False,
            seed=seed,
            unique_weights=False,
            tag=tag_clean,
        )
    elif preset_type == "dijkstra_stopover":
        config = GraphConfig(
            node_count=8,
            edge_count=12,
            directed=False,
            weighted=True,
            weight_min=2,
            weight_max=15,
            connected=True,
            acyclic=False,
            bipartite=False,
            seed=seed,
            unique_weights=False,
            tag=tag_clean,
        )
    elif preset_type == "kruskal":
        uw = bool(unique_weights and unique_weights.lower() in ("on", "true", "1"))
        config = GraphConfig(
            node_count=7,
            edge_count=11,
            directed=False,
            weighted=True,
            weight_min=1,
            weight_max=16,
            connected=True,
            acyclic=False,
            bipartite=False,
            seed=seed,
            unique_weights=uw,
            tag=tag_clean,
        )
    elif preset_type == "bellman_ford":
        config = GraphConfig(
            node_count=6,
            edge_count=9,
            directed=True,
            weighted=True,
            weight_min=1,
            weight_max=12,
            connected=True,
            acyclic=False,
            bipartite=False,
            seed=seed,
            allow_negative_edge=True,
            tag=tag_clean,
        )
    elif preset_type == "bridges":
        config = GraphConfig(
            node_count=8,
            edge_count=10,
            directed=False,
            weighted=True,
            weight_min=1,
            weight_max=10,
            connected=True,
            acyclic=False,
            bipartite=False,
            seed=seed,
            force_bridge=True,
            tag=tag_clean,
        )
    elif preset_type == "toposort":
        config = GraphConfig(
            node_count=7,
            edge_count=9,
            directed=True,
            weighted=False,
            connected=True,
            acyclic=True,
            bipartite=False,
            seed=seed,
            tag=tag_clean,
        )
    elif preset_type == "cpm":
        config = GraphConfig(
            node_count=7,
            edge_count=10,
            directed=True,
            weighted=True,
            weight_min=2,
            weight_max=12,
            connected=True,
            acyclic=True,
            bipartite=False,
            seed=seed,
            tag=tag_clean,
        )
    elif preset_type == "prim":
        uw = bool(unique_weights and unique_weights.lower() in ("on", "true", "1"))
        config = GraphConfig(
            node_count=7,
            edge_count=11,
            directed=False,
            weighted=True,
            weight_min=1,
            weight_max=15,
            connected=True,
            acyclic=False,
            bipartite=False,
            seed=seed,
            unique_weights=uw,
            tag=tag_clean,
        )
    elif preset_type == "widest_path":
        config = GraphConfig(
            node_count=7,
            edge_count=11,
            directed=False,
            weighted=True,
            weight_min=2,
            weight_max=20,
            connected=True,
            acyclic=False,
            bipartite=False,
            seed=seed,
            tag=tag_clean,
        )
    elif preset_type == "properties_and_matrices":
        config = GraphConfig(
            node_count=6,
            edge_count=9,
            directed=True,
            weighted=True,
            weight_min=1,
            weight_max=9,
            connected=True,
            acyclic=False,
            bipartite=False,
            seed=seed,
            tag=tag_clean,
        )
    elif preset_type == "max_flow":
        config = GraphConfig(
            node_count=6,
            edge_count=9,
            directed=True,
            weighted=True,
            weight_min=2,
            weight_max=15,
            connected=True,
            acyclic=False,
            bipartite=False,
            seed=seed,
            tag=tag_clean,
        )
    else:
        config = GraphConfig(
            node_count=6,
            edge_count=8,
            directed=False,
            weighted=True,
            weight_min=1,
            weight_max=10,
            connected=True,
            seed=seed,
            tag=tag_clean,
        )

    result = generate_graph(config)
    G = result["graph"]
    graph_id = str(uuid.uuid4())

    png_path = render_graph_png(G, graph_id)
    interactive_path = render_graph_interactive(G, graph_id)
    props = graph_properties(G, edge_list=result["edge_list"])
    algos = compute_all_algorithms(G, edge_list=result["edge_list"])

    graph_record = {
        "graph_id": graph_id,
        "config": config.model_dump(),
        "properties": props,
        "algorithms": algos,
        "adjacency_matrix": result["adjacency_matrix"],
        "edge_list": result["edge_list"],
        "png_path": png_path,
        "interactive_path": interactive_path,
        "seed": result["seed"],
        "created_at": datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
        "tag": tag_clean,
    }
    save_graph(graph_record)

    return RedirectResponse(url=f"/exam/{graph_id}?scenario={preset_type}", status_code=303)


@app.get("/exam/{graph_id}", response_class=HTMLResponse)
async def exam_page(
    request: Request,
    graph_id: str,
    scenario: str = "auto",
    source: Optional[int] = None,
    target: Optional[int] = None,
    mid: Optional[int] = None,
):
    """Zobrazí tiskový pracovní list písemky a autorské řešení pro vyučujícího."""
    graph_data = get_graph(graph_id)
    if not graph_data:
        return templates.TemplateResponse(request, "index.html", {
            "error": "Graf nebyl nalezen.",
            "total_graphs": count_graphs(),
        })

    scenario_data = build_scenario_for_graph(
        graph_data,
        scenario_type=scenario,
        source=source,
        target=target,
        mid=mid,
    )
    node_count = graph_data.get("properties", {}).get("node_count", 0)
    node_options = [{"idx": i, "label": f"{node_to_letter(i)} ({i})"} for i in range(node_count)]

    png_file = os.path.join(GRAPHS_DIR, f"{graph_id}.png")
    png_v = int(os.path.getmtime(png_file)) if os.path.exists(png_file) else 0

    return templates.TemplateResponse(request, "exam.html", {
        "graph": graph_data,
        "scenario": scenario_data,
        "node_options": node_options,
        "png_v": png_v,
    })


@app.post("/api/graph/{graph_id}/tag")
async def api_graph_update_tag(request: Request, graph_id: str):
    """Aktualizuje štítek/tag daného grafu."""
    if not get_graph(graph_id):
        return JSONResponse({"error": "Graf nenalezen"}, status_code=404)

    try:
        data = await request.json()
        new_tag = str(data.get("tag", "")).strip()
    except Exception:
        form = await request.form()
        new_tag = str(form.get("tag", "")).strip()

    update_graph_tag(graph_id, new_tag)

    if request.headers.get("accept") == "application/json":
        return JSONResponse({"status": "success", "tag": new_tag})

    return RedirectResponse(url=f"/result/{graph_id}", status_code=303)


# ============================================================================
# EXPORT A SPRÁVA GRAFŮ
# ============================================================================

@app.get("/export", response_class=HTMLResponse)
async def export_page(request: Request, tag: Optional[str] = None):
    """Přehled exportovaných zadání s možností filtrování podle štítků."""
    tag_clean = tag.strip() if tag and tag.strip() else None
    return templates.TemplateResponse(request, "export.html", {
        "graphs": get_all_graphs(tag=tag_clean),
        "tags": get_all_tags(),
        "selected_tag": tag_clean or "",
    })


@app.post("/export/download")
async def export_download(request: Request, format: str = Form("csv"), tag: Optional[str] = Form(None)):
    """Stáhne CSV/JSON/.TG ZIP pro UIS (volitelně vyfiltrované dle štítku)."""
    tag_clean = tag.strip() if tag and tag.strip() else None
    graphs_list = list(get_all_graphs(tag=tag_clean).values())

    if format == "json":
        content = export_to_json(graphs_list)
        media_type = "application/json"
        filename = "grafy_export.json"
        return StreamingResponse(
            io.BytesIO(content.encode("utf-8")),
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    elif format == "tg":
        import zipfile
        memory_file = io.BytesIO()
        with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
            for i, graph_data in enumerate(graphs_list):
                tg_content = export_to_tg(graph_data)
                zf.writestr(f"graf_{i+1}.tg", tg_content)
        memory_file.seek(0)
        return StreamingResponse(
            memory_file,
            media_type="application/zip",
            headers={"Content-Disposition": "attachment; filename=grafy_export_tg.zip"}
        )
    else:
        content = export_to_csv(graphs_list)
        media_type = "text/csv"
        filename = "grafy_export.csv"
        return StreamingResponse(
            io.BytesIO(content.encode("utf-8")),
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )



@app.get("/api/graph/{graph_id}/tg")
async def api_graph_tg(graph_id: str, use_letters: bool = True, download: bool = True):
    """Stáhne nebo zobrazí .tg soubor pro jeden konkrétní graf."""
    graph_data = get_graph(graph_id)
    if not graph_data:
        return JSONResponse({"error": "Graf nenalezen"}, status_code=404)

    tg_content = export_to_tg(graph_data, use_letters=use_letters)
    headers = {}
    if download:
        headers["Content-Disposition"] = f"attachment; filename=graf_{graph_id[:8]}.tg"
    return PlainTextResponse(tg_content, headers=headers)


@app.get("/api/graph/{graph_id}/shortest_path")
async def api_graph_shortest_path(graph_id: str, source: int = 0, target: int = 1, mode: str = "dijkstra"):
    """Spočítá optimální cestu (dijkstra / moore / bellman_ford / widest / safest / longest) mezi dvěma uzly."""
    graph_data = get_graph(graph_id)
    if not graph_data:
        return JSONResponse({"error": "Graf nenalezen"}, status_code=404)

    G = _reconstruct_graph(graph_data)
    if source not in G.nodes() or target not in G.nodes():
        return JSONResponse({"error": "Zadaný uzel v grafu neexistuje."}, status_code=400)

    node_labels = graph_data.get("config", {}).get("node_labels")
    if mode == "moore":
        return moore_shortest_path(G, source, target, node_labels=node_labels)
    elif mode == "bellman_ford":
        return bellman_ford(G, source, target)
    elif mode == "widest":
        return widest_path(G, source, target, node_labels=node_labels)
    elif mode == "safest":
        return safest_path(G, source, target, node_labels=node_labels)
    elif mode == "longest":
        return longest_path_dag(G, source, target, node_labels=node_labels)
    return shortest_path_dijkstra(G, source, target)


@app.post("/api/graph/{graph_id}/grade")
async def api_graph_grade(request: Request, graph_id: str):
    """
    Validátor studentských řešení (Grader pro víceznačné úlohy).
    Ověří, zda studentova odpověď (např. libovolná platná minimální kostra,
    nejkratší cesta nebo topologické uspořádání) splňuje podmínky grafu.
    """
    graph_data = get_graph(graph_id)
    if not graph_data:
        return JSONResponse({"error": "Graf nenalezen"}, status_code=404)

    try:
        payload = await request.json()
    except Exception:
        form = await request.form()
        payload = dict(form)

    task_type = payload.get("task_type", "mst")
    student_answer = payload.get("answer", "")
    source = int(payload.get("source", 0))
    target = payload.get("target")
    target = int(target) if target is not None and str(target).strip() != "" else None

    G = _reconstruct_graph(graph_data)
    edge_list = graph_data.get("edge_list", [])

    result = validate_student_answer(
        G=G,
        edge_list=edge_list,
        task_type=task_type,
        student_answer=student_answer,
        source=source,
        target=target,
    )
    return result


@app.get("/api/graph/{graph_id}")
async def api_graph(graph_id: str):
    """JSON endpoint pro interaktivní Pyvis refresh a nativní SVG zobrazení."""
    graph_data = get_graph(graph_id)
    if not graph_data:
        return JSONResponse({"error": "Graf nenalezen"}, status_code=404)

    G = _reconstruct_graph(graph_data)
    
    graph_payload = {
        "nodes": [int(n) for n in G.nodes()],
        "edges": [
            {
                "source": int(u),
                "target": int(v),
                "weight": G[u][v].get("weight", None)
            }
            for u, v in G.edges()
        ],
        "directed": G.is_directed(),
        "weighted": nx.is_weighted(G),
    }

    # Vrať vše kromě graph_obj (není serializovatelný)
    return {
        "graph_id": graph_data["graph_id"],
        "config": graph_data["config"],
        "properties": graph_data["properties"],
        "algorithms": graph_data["algorithms"],
        "adjacency_matrix": graph_data["adjacency_matrix"],
        "edge_list": graph_data["edge_list"],
        "png_path": graph_data["png_path"],
        "interactive_path": graph_data["interactive_path"],
        "seed": graph_data["seed"],
        "created_at": graph_data.get("created_at", ""),
        "graph_data_vis": graph_payload,
        "positions": graph_data.get("node_positions", None)
    }


@app.post("/api/graph/{graph_id}/delete")
async def api_graph_delete(request: Request, graph_id: str):
    """Smaže vygenerovaný graf z databáze i ze složky statických souborů."""
    delete_graph(graph_id)
    _cleanup_graph_files(graph_id)
        
    # Pokud byl požadavek ajaxový (fetch), vrátíme JSON
    if request.headers.get("accept") == "application/json":
        return JSONResponse({"status": "deleted"})
        
    # Jinak přesměrujeme zpět
    return RedirectResponse(url="/export", status_code=303)


@app.post("/api/graphs/delete-all")
async def api_graphs_delete_all(request: Request):
    """Smaže všechny vygenerované grafy z databáze a uklidí statické soubory."""
    all_graphs = get_all_graphs()
    for gid in all_graphs.keys():
        _cleanup_graph_files(gid)
    deleted_count = delete_all_graphs()

    if request.headers.get("accept") == "application/json":
        return JSONResponse({"status": "deleted_all", "count": deleted_count})

    return RedirectResponse(url="/export", status_code=303)


@app.post("/api/graph/{graph_id}/save_positions")
async def api_graph_save_positions(request: Request, graph_id: str):
    """Uloží ručně upravené pozice uzlů do SQLite a přegeneruje čistý tiskový PNG obrázek."""
    graph_data = get_graph(graph_id)
    if not graph_data:
        return JSONResponse({"error": "Graph not found"}, status_code=404)

    try:
        data = await request.json()
        positions = data.get("positions")
        if not positions or not isinstance(positions, dict):
            return JSONResponse({"error": "Chybí pozice uzlů"}, status_code=400)

        save_positions(graph_id, positions)
        G = _reconstruct_graph(graph_data)
        png_path = render_graph_png(G, graph_id, custom_pos=positions)
        return {"status": "success", "png_path": png_path}
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.post("/api/graph/{graph_id}/save_png")
async def api_graph_save_png(request: Request, graph_id: str):
    """Uloží nový náhledový obrázek (base64) na server ze SVG editoru."""
    if not get_graph(graph_id):
        return JSONResponse({"error": "Graph not found"}, status_code=404)
        
    try:
        data = await request.json()
        image_b64 = data.get("image", "")
        positions = data.get("positions")
        
        if positions:
            save_positions(graph_id, positions)
            
        if "," in image_b64:
            header, encoded = image_b64.split(",", 1)
        else:
            encoded = image_b64
            
        image_data = base64.b64decode(encoded)
        filepath = os.path.join(GRAPHS_DIR, f"{graph_id}.png")
        with open(filepath, "wb") as f:
            f.write(image_data)
            
        return {"status": "success"}
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


# ============================================================================
# VIZUALIZACE PRŮCHODU ALGORITMŮ
# ============================================================================

@app.get("/visualize/{graph_id}", response_class=HTMLResponse)
async def visualize_page(request: Request, graph_id: str):
    """Stránka s vizualizací průchodu algoritmem."""
    graph_data = get_graph(graph_id)
    if not graph_data:
        return templates.TemplateResponse(request, "index.html", {
            "error": "Graf nebyl nalezen.",
            "total_graphs": count_graphs(),
        })

    # Dostupné algoritmy závisí na typu grafu
    G = _reconstruct_graph(graph_data)
    available_algos = []

    if not G.is_directed() and nx.is_connected(G):
        available_algos.append({"id": "kruskal", "name": "Kruskalův algoritmus (MST)"})
        available_algos.append({"id": "prim", "name": "Jarníkův–Primův–Dijkstrův algoritmus (MST)"})
        available_algos.append({"id": "boruvka", "name": "Borůvkův–Sollinův algoritmus (MST)"})

    if G.is_directed() and nx.is_directed_acyclic_graph(G):
        available_algos.append({"id": "cpm", "name": "Metoda kritické cesty (CPM — síťový graf)"})

    if G.number_of_nodes() >= 2:
        available_algos.append({"id": "dijkstra", "name": "Dijkstrův algoritmus (nejkratší cesta)"})
        available_algos.append({"id": "bellman_ford", "name": "Bellman–Fordův algoritmus (i záporné váhy)"})
        available_algos.append({"id": "widest_path", "name": "Nejširší cesta (Max-Min / Bottleneck)"})
        available_algos.append({"id": "edmonds_karp", "name": "Edmondsův–Karpův algoritmus (maximální tok)"})

    available_algos.append({"id": "bfs", "name": "BFS (prohledávání do šířky)"})
    available_algos.append({"id": "dfs", "name": "DFS (prohledávání do hloubky)"})

    return templates.TemplateResponse(request, "visualize.html", {
        "graph": graph_data,
        "nodes": sorted(G.nodes()),
        "available_algos": available_algos,
    })


@app.get("/api/visualize/{graph_id}/{algorithm}")
async def api_visualize(graph_id: str, algorithm: str, source: int = None, target: int = None):
    """JSON API — vrací kroky pro zvolený algoritmus."""
    graph_data = get_graph(graph_id)
    if not graph_data:
        return JSONResponse({"error": "Graf nenalezen"}, status_code=404)

    G = _reconstruct_graph(graph_data)
    nodes = sorted(G.nodes())

    # Fallback to defaults if none provided or out of bounds
    if source is None or source not in nodes:
        source = nodes[0]
    if target is None or target not in nodes:
        target = nodes[-1]

    # Spočítej kroky
    if algorithm == "kruskal":
        result = kruskal_steps(G)
    elif algorithm == "prim":
        result = prim_steps(G, start_node=source)
    elif algorithm == "boruvka":
        result = boruvka_steps(G)
    elif algorithm == "cpm":
        result = cpm_steps(G)
    elif algorithm == "dijkstra":
        result = dijkstra_steps(G, source, target)
    elif algorithm == "bellman_ford":
        result = bellman_ford_steps(G, source, target)
    elif algorithm == "widest_path":
        result = widest_path_steps(G, source, target)
    elif algorithm == "edmonds_karp":
        result = edmonds_karp_steps(G, source, target)
    elif algorithm == "bfs":
        result = bfs_steps(G, source)
    elif algorithm == "dfs":
        result = dfs_steps(G, source)
    else:
        return JSONResponse({"error": f"Neznámý algoritmus: {algorithm}"}, status_code=400)

    if result.get("error"):
        return JSONResponse({"error": result["error"]}, status_code=400)

    # Přidej informace o grafu pro vykreslení
    return {
        "algorithm_name": result.get("algorithm_name", algorithm),
        "graph_data": {
            "nodes": [int(n) for n in nodes],
            "edges": [{"source": int(u), "target": int(v), "weight": G[u][v].get("weight", None)} for u, v in G.edges()],
            "directed": G.is_directed(),
            "weighted": nx.is_weighted(G),
            "positions": graph_data.get("node_positions", None)
        },
        "steps": result["steps"]
    }


# ============================================================================
# DOKUMENTACE
# ============================================================================

@app.get("/docs-algorithms", response_class=HTMLResponse)
async def documentation_page(request: Request):
    """Stránka s dokumentací algoritmů."""
    return templates.TemplateResponse(request, "documentation.html", {})

