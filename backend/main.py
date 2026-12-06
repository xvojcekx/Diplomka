"""FastAPI application entrypoint for MENDELU Graph Studio."""
from __future__ import annotations

from datetime import datetime, timezone
import inspect
from pathlib import Path
from typing import Any, Callable, Optional
import uuid

from fastapi import Body, FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

try:
    from backend import algorithms, exporter, generator, grader, tg_codec
    from backend.models import (
        BSTOperationRequest,
        EdgeModel,
        EmptyGraphRequest,
        ExamPackageRequest,
        ExportSelectionRequest,
        FilterQueryRequest,
        GradeRequest,
        GradeResponse,
        GraphConfig,
        GraphData,
        GraphSummary,
        ImportTGRequest,
        LayoutUpdateRequest,
        MatrixQueryRequest,
        NodeModel,
        SolveRequest,
        StructureUpdateRequest,
        WalksQueryRequest,
    )
    from backend.storage import GraphRepository
except ImportError:  # pragma: no cover - fallback when running from backend/
    import algorithms  # type: ignore[no-redef]
    import exporter  # type: ignore[no-redef]
    import generator  # type: ignore[no-redef]
    import grader  # type: ignore[no-redef]
    import tg_codec  # type: ignore[no-redef]
    from models import (  # type: ignore[no-redef]
        BSTOperationRequest,
        EdgeModel,
        EmptyGraphRequest,
        ExamPackageRequest,
        ExportSelectionRequest,
        FilterQueryRequest,
        GradeRequest,
        GradeResponse,
        GraphConfig,
        GraphData,
        GraphSummary,
        ImportTGRequest,
        LayoutUpdateRequest,
        MatrixQueryRequest,
        NodeModel,
        SolveRequest,
        StructureUpdateRequest,
        WalksQueryRequest,
    )
    from storage import GraphRepository  # type: ignore[no-redef]


BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
SAMPLES_DIR = BASE_DIR / "samples"

app = FastAPI(
    title="MENDELU Graph Studio",
    description="Webová aplikace pro generování, vizualizaci, řešení a hodnocení úloh z teorie grafů.",
    version="2.0.0",
)

repo = GraphRepository()

if FRONTEND_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
    if (FRONTEND_DIR / "css").is_dir():
        app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
    if (FRONTEND_DIR / "js").is_dir():
        app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")


def _invoke_graph_fn(
    fn: Callable[..., Any],
    graph: GraphData,
    **kwargs: Any,
) -> Any:
    """Invoke a backend algorithm helper supporting component or GraphData signatures."""
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params)
    param_names = [p.name for p in params]

    if param_names and param_names[0] == "nodes":
        all_args: dict[str, Any] = {
            "nodes": graph.nodes,
            "edges": graph.edges,
            "directed": graph.directed,
            "weighted": graph.weighted,
            **kwargs,
        }
        call_kw = (
            all_args
            if has_var_kw
            else {k: v for k, v in all_args.items() if k in param_names}
        )
        return fn(**call_kw)

    call_kw = (
        kwargs
        if has_var_kw
        else {k: v for k, v in kwargs.items() if k in param_names[1:]}
    )
    return fn(graph, **call_kw)


def _compute_properties(graph: GraphData) -> dict[str, Any]:
    """Call algorithms.compute_properties supporting both GraphData and component signatures."""
    return _invoke_graph_fn(algorithms.compute_properties, graph)


def _solve_algorithm(
    graph: GraphData,
    algorithm: str,
    source: Optional[str] = None,
    target: Optional[str] = None,
) -> dict[str, Any]:
    """Call algorithms.solve_algorithm supporting both GraphData and component signatures."""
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


def _serialize_tg(graph: GraphData) -> str:
    """Call tg_codec.serialize_tg with exact signature."""
    return tg_codec.serialize_tg(
        graph.nodes, graph.edges, graph.directed, graph.weighted
    )


def _finalize_graph(graph: GraphData) -> GraphData:
    """Ensure graph properties and .tg representation are computed and up to date."""
    properties = _compute_properties(graph)
    tg_source = graph.tg_source if graph.tg_source else _serialize_tg(graph)
    return graph.model_copy(update={"properties": properties, "tg_source": tg_source})


def _dict_to_graph(
    raw: dict[str, Any],
    *,
    title: str,
    tag: str,
    fallback_tg: str = "",
) -> GraphData:
    """Build a GraphData model from a generator/parser dictionary."""
    nodes = raw.get("nodes", [])
    edges = raw.get("edges", [])
    directed = bool(raw.get("directed", False))
    weighted = bool(raw.get("weighted", False))
    tg_source = raw.get("tg_source")
    if tg_source is None:
        tg_source = fallback_tg or tg_codec.serialize_tg(
            nodes, edges, directed, weighted
        )
    return GraphData(
        id=raw.get("id") or str(uuid.uuid4()),
        title=title,
        tag=tag,
        seed=raw.get("seed"),
        created_at=raw.get("created_at") or datetime.now(timezone.utc).isoformat(),
        directed=directed,
        weighted=weighted,
        nodes=nodes,
        edges=edges,
        properties=raw.get("properties") or {},
        tg_source=tg_source,
    )


def _generate_from_config(config: GraphConfig) -> list[GraphData]:
    """Generate one or more graphs using the generator module and persist them."""
    if hasattr(generator, "generate_batch"):
        generated = generator.generate_batch(config)
    elif hasattr(generator, "generate_graphs"):
        generated = generator.generate_graphs(config)
    elif hasattr(generator, "generate_graph"):
        generated = []
        base_seed = config.seed
        for idx in range(config.count):
            single_seed = (base_seed + idx) if base_seed is not None else None
            generated.append(generator.generate_graph(config, seed_override=single_seed))
    else:  # pragma: no cover
        raise RuntimeError("Modul generator neobsahuje funkci pro generování grafů.")

    base_title = config.title.strip() or "Vygenerovaný graf"
    tag = config.tag.strip()

    saved: list[GraphData] = []
    total = len(generated)
    for idx, item in enumerate(generated, start=1):
        item_title = f"{base_title} #{idx}" if total > 1 else base_title
        if isinstance(item, GraphData):
            graph = item.model_copy(
                update={
                    "title": item.title or item_title,
                    "tag": item.tag if item.tag else tag,
                }
            )
        elif isinstance(item, dict):
            graph = _dict_to_graph(item, title=item_title, tag=tag)
        else:  # pragma: no cover
            raise RuntimeError("Generátor vrátil nepodporovaný typ grafu.")
        finalized = _finalize_graph(graph)
        saved.append(repo.save_graph(finalized))
    return saved


def _parse_tg_to_graph(tg_text: str, title: str, tag: str) -> GraphData:
    """Parse .tg text into a complete GraphData instance."""
    sig = inspect.signature(tg_codec.parse_tg)
    params = sig.parameters
    if "title" in params and "tag" in params:
        parsed = tg_codec.parse_tg(tg_text, title=title, tag=tag)
    else:
        parsed = tg_codec.parse_tg(tg_text)

    if isinstance(parsed, GraphData):
        graph = parsed.model_copy(
            update={
                "title": title or parsed.title,
                "tag": tag if tag is not None else parsed.tag,
                "tg_source": parsed.tg_source or tg_text.strip(),
            }
        )
    elif isinstance(parsed, dict):
        graph = _dict_to_graph(
            parsed,
            title=title or parsed.get("title") or "Importovaný graf (.tg)",
            tag=tag if tag is not None else parsed.get("tag", "Import .tg"),
            fallback_tg=tg_text.strip(),
        )
    else:  # pragma: no cover
        raise ValueError("Nepodařilo se zpracovat formát .tg.")

    return _finalize_graph(graph)


def _lookup_preset(preset_id: str) -> Optional[dict[str, Any]]:
    """Find a preset definition by ID in generator.PRESETS (list or dict)."""
    presets = getattr(generator, "PRESETS", None)
    if isinstance(presets, dict):
        entry = presets.get(preset_id)
        if isinstance(entry, dict):
            return entry
        return None
    if isinstance(presets, list):
        for item in presets:
            if isinstance(item, dict) and item.get("id") == preset_id:
                return item
    return None


def _select_graphs_for_export(
    req: Optional[ExportSelectionRequest],
) -> list[GraphData]:
    if req is not None and req.graph_ids:
        return repo.get_graphs_by_ids(req.graph_ids)
    return repo.list_all_graphs()


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Soubor frontend/index.html nebyl nalezen.",
        )
    return FileResponse(index_path)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "MENDELU Graph Studio"}


@app.get("/api/presets")
def get_presets() -> Any:
    return generator.PRESETS


@app.get("/api/samples")
def list_samples() -> list[dict[str, Any]]:
    if not SAMPLES_DIR.is_dir():
        return []
    samples: list[dict[str, Any]] = []
    for path in sorted(SAMPLES_DIR.glob("*.tg")):
        if path.is_file():
            samples.append(
                {
                    "filename": path.name,
                    "title": path.stem,
                    "size": path.stat().st_size,
                }
            )
    return samples


@app.get("/api/tags")
def list_tags() -> list[str]:
    return repo.list_tags()


@app.get("/api/graphs", response_model=list[GraphSummary])
def list_graphs(
    tag: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
) -> list[GraphSummary]:
    return repo.list_graphs(tag=tag, q=q)


@app.get("/api/graphs/{graph_id}", response_model=GraphData)
def get_graph(graph_id: str) -> GraphData:
    graph = repo.get_graph(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    return graph


@app.post("/api/graphs/empty", response_model=GraphData)
def create_empty_graph_endpoint(
    req: EmptyGraphRequest = Body(default_factory=EmptyGraphRequest),
) -> GraphData:
    title = (req.title or "").strip() or "Vlastní graf"
    tag = (req.tag or "").strip()
    if hasattr(generator, "create_empty_graph"):
        raw = generator.create_empty_graph(
            directed=req.directed, weighted=req.weighted
        )
        graph = _dict_to_graph(raw, title=title, tag=tag, fallback_tg="")
    else:
        graph = GraphData(
            id=str(uuid.uuid4()),
            title=title,
            tag=tag,
            seed=None,
            created_at=datetime.now(timezone.utc).isoformat(),
            directed=req.directed,
            weighted=req.weighted,
            nodes=[],
            edges=[],
            properties={},
            tg_source="",
        )
    finalized = _finalize_graph(graph)
    return repo.save_graph(finalized)


@app.post("/api/graphs/generate")
def generate_graphs_endpoint(config: GraphConfig) -> dict[str, list[GraphData]]:
    try:
        graphs = _generate_from_config(config)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc) or "Nepodařilo se vygenerovat graf pro zadané parametry.",
        ) from exc
    return {"graphs": graphs}


@app.post("/api/graphs/preset/{preset_id}", response_model=GraphData)
def generate_preset_endpoint(preset_id: str) -> GraphData:
    preset = _lookup_preset(preset_id)
    if preset is None:
        raise HTTPException(
            status_code=404,
            detail=f"Šablona (preset) '{preset_id}' nebyla nalezena.",
        )

    raw_cfg = preset.get("config") if isinstance(preset.get("config"), dict) else preset
    cfg_data = dict(raw_cfg)
    cfg_data["count"] = 1
    if not cfg_data.get("title"):
        cfg_data["title"] = str(preset.get("title") or preset.get("name") or preset_id)
    if not cfg_data.get("tag"):
        cfg_data["tag"] = str(preset.get("tag") or preset.get("category") or "Preset")

    allowed_fields = set(GraphConfig.model_fields.keys())
    filtered_cfg = {k: v for k, v in cfg_data.items() if k in allowed_fields}

    try:
        config = GraphConfig(**filtered_cfg)
        graphs = _generate_from_config(config)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc) or "Nepodařilo se vygenerovat graf ze šablony.",
        ) from exc

    if not graphs:
        raise HTTPException(
            status_code=500,
            detail="Generátor nevrátil žádný graf.",
        )
    return graphs[0]


@app.post("/api/graphs/import-tg", response_model=GraphData)
def import_tg_endpoint(req: ImportTGRequest) -> GraphData:
    try:
        graph = _parse_tg_to_graph(req.tg_text, title=req.title, tag=req.tag)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc) or "Neplatný formát souboru .tg.",
        ) from exc
    return repo.save_graph(graph)


@app.post("/api/graphs/import-sample/{filename}", response_model=GraphData)
def import_sample_endpoint(filename: str) -> GraphData:
    if (
        not filename
        or "/" in filename
        or "\\" in filename
        or ".." in filename
        or not filename.endswith(".tg")
    ):
        raise HTTPException(
            status_code=400,
            detail="Neplatný název ukázkového souboru.",
        )

    samples_root = SAMPLES_DIR.resolve()
    target = (samples_root / filename).resolve()
    if samples_root not in target.parents:
        raise HTTPException(
            status_code=400,
            detail="Neplatná cesta k ukázkovému souboru.",
        )
    if not target.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"Ukázkový soubor '{filename}' nebyl nalezen.",
        )

    try:
        tg_text = target.read_text(encoding="utf-8")
        graph = _parse_tg_to_graph(
            tg_text,
            title=f"Ukázka {target.stem}",
            tag="Ukázka .tg",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc) or "Chyba při načítání ukázkového souboru .tg.",
        ) from exc
    return repo.save_graph(graph)


@app.patch("/api/graphs/{graph_id}/layout", response_model=GraphData)
def update_layout_endpoint(graph_id: str, req: LayoutUpdateRequest) -> GraphData:
    updated = repo.update_layout(
        graph_id,
        positions=req.positions,
        title=req.title,
        tag=req.tag,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    return updated


@app.patch("/api/graphs/{graph_id}/structure", response_model=GraphData)
def update_structure_endpoint(
    graph_id: str, req: StructureUpdateRequest
) -> GraphData:
    """Update graph topology while preserving NodeModel.weight and allowing loops & parallel edges."""
    existing = repo.get_graph(graph_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")

    node_ids: set[str] = set()
    normalized_nodes: list[NodeModel] = []
    for node in req.nodes:
        nid = node.id.strip()
        if not nid:
            raise HTTPException(
                status_code=400,
                detail="Identifikátor uzlu nesmí být prázdný.",
            )
        if nid in node_ids:
            raise HTTPException(
                status_code=400,
                detail=f"Duplicitní identifikátor uzlu '{nid}'.",
            )
        node_ids.add(nid)
        # Explicitly preserve NodeModel.weight (and coordinates/label)
        normalized_nodes.append(
            NodeModel(
                id=nid,
                label=node.label or nid,
                x=float(node.x),
                y=float(node.y),
                weight=node.weight,
            )
        )

    # Allow self-loops (source == target) and parallel edges; ensure unique edge IDs
    used_edge_ids: set[str] = set()
    normalized_edges: list[EdgeModel] = []
    for idx, edge in enumerate(req.edges, start=1):
        if edge.source not in node_ids or edge.target not in node_ids:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Hrana '{edge.id}' odkazuje na neexistující uzel "
                    f"({edge.source} -> {edge.target})."
                ),
            )
        base_id = (edge.id or "").strip() or f"h{idx}"
        edge_id = base_id
        suffix = 2
        while edge_id in used_edge_ids:
            edge_id = f"{base_id}_{suffix}"
            suffix += 1
        used_edge_ids.add(edge_id)
        normalized_edges.append(
            EdgeModel(
                id=edge_id,
                source=edge.source,
                target=edge.target,
                weight=edge.weight,
                label=(edge.label if edge.label else edge_id),
            )
        )

    candidate = existing.model_copy(
        update={
            "nodes": normalized_nodes,
            "edges": normalized_edges,
            "directed": req.directed,
            "weighted": req.weighted,
        }
    )
    properties = _compute_properties(candidate)
    tg_source = _serialize_tg(candidate)

    updated = repo.update_structure(
        graph_id=graph_id,
        nodes=normalized_nodes,
        edges=normalized_edges,
        directed=req.directed,
        weighted=req.weighted,
        properties=properties,
        tg_source=tg_source,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    return updated


@app.delete("/api/graphs/{graph_id}")
def delete_graph_endpoint(graph_id: str) -> dict[str, bool]:
    deleted = repo.delete_graph(graph_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    return {"deleted": True}


@app.post("/api/graphs/{graph_id}/solve")
def solve_graph_endpoint(graph_id: str, req: SolveRequest) -> dict[str, Any]:
    graph = repo.get_graph(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    try:
        result = _solve_algorithm(
            graph,
            req.algorithm,
            source=req.source,
            target=req.target,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result


@app.post("/api/graphs/{graph_id}/matrix")
def matrix_query_endpoint(graph_id: str, req: MatrixQueryRequest) -> dict[str, Any]:
    graph = repo.get_graph(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    if not hasattr(algorithms, "compute_matrix"):
        raise HTTPException(
            status_code=501,
            detail="Funkce compute_matrix není v modulu algorithms dostupná.",
        )
    try:
        result = _invoke_graph_fn(
            algorithms.compute_matrix,
            graph,
            matrix_type=req.matrix_type,
            power=req.power,
            row=req.row,
            col=req.col,
            search_value=req.search_value,
            min_walks=req.min_walks,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result


@app.post("/api/graphs/{graph_id}/walks")
def walks_query_endpoint(graph_id: str, req: WalksQueryRequest) -> dict[str, Any]:
    graph = repo.get_graph(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    if not hasattr(algorithms, "find_walks"):
        raise HTTPException(
            status_code=501,
            detail="Funkce find_walks není v modulu algorithms dostupná.",
        )
    try:
        result = _invoke_graph_fn(
            algorithms.find_walks,
            graph,
            source=req.source,
            target=req.target,
            length=req.length,
            max_output=req.max_output,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result


@app.post("/api/graphs/{graph_id}/filter")
def filter_elements_endpoint(graph_id: str, req: FilterQueryRequest) -> dict[str, Any]:
    graph = repo.get_graph(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    if not hasattr(algorithms, "filter_graph_elements"):
        raise HTTPException(
            status_code=501,
            detail="Funkce filter_graph_elements není v modulu algorithms dostupná.",
        )
    try:
        result = _invoke_graph_fn(
            algorithms.filter_graph_elements,
            graph,
            degree_type=req.degree_type,
            exact_degree=req.exact_degree,
            exact_weight=req.exact_weight,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result


@app.post("/api/graphs/{graph_id}/bst")
def bst_operation_endpoint(graph_id: str, req: BSTOperationRequest) -> dict[str, Any]:
    graph = repo.get_graph(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    if not hasattr(algorithms, "perform_bst_operation"):
        raise HTTPException(
            status_code=501,
            detail="Funkce perform_bst_operation není v modulu algorithms dostupná.",
        )
    try:
        result = _invoke_graph_fn(
            algorithms.perform_bst_operation,
            graph,
            operation=req.operation,
            value=req.value,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not isinstance(result, dict):
        raise HTTPException(
            status_code=500,
            detail="BST operace vrátila neočekávaný formát výsledku.",
        )

    updated_graph = graph
    new_nodes_raw = result.get("nodes")
    new_edges_raw = result.get("edges")
    if (
        new_nodes_raw is None
        and new_edges_raw is None
        and isinstance(result.get("graph"), dict)
    ):
        new_nodes_raw = result["graph"].get("nodes")
        new_edges_raw = result["graph"].get("edges")

    explicit_fail = (
        result.get("mutated") is False
        or result.get("changed") is False
        or result.get("ok") is False
        or result.get("success") is False
        or result.get("valid") is False
        or bool(result.get("error"))
    )

    did_mutate = False
    if (
        req.operation in ("insert", "delete")
        and not explicit_fail
        and new_nodes_raw is not None
        and new_edges_raw is not None
    ):
        new_nodes = [
            n if isinstance(n, NodeModel) else NodeModel.model_validate(n)
            for n in new_nodes_raw
        ]
        new_edges = [
            e if isinstance(e, EdgeModel) else EdgeModel.model_validate(e)
            for e in new_edges_raw
        ]
        new_directed = bool(result.get("directed", graph.directed))
        new_weighted = bool(result.get("weighted", graph.weighted))

        topology_changed = (
            [(n.id, n.label, n.weight) for n in new_nodes]
            != [(n.id, n.label, n.weight) for n in graph.nodes]
            or [(e.id, e.source, e.target, e.weight, e.label) for e in new_edges]
            != [(e.id, e.source, e.target, e.weight, e.label) for e in graph.edges]
            or new_directed != graph.directed
        )
        if topology_changed:
            did_mutate = True
            candidate = graph.model_copy(
                update={
                    "nodes": new_nodes,
                    "edges": new_edges,
                    "directed": new_directed,
                    "weighted": new_weighted,
                }
            )
            properties = _compute_properties(candidate)
            tg_source = _serialize_tg(candidate)
            persisted = repo.update_structure(
                graph_id=graph_id,
                nodes=new_nodes,
                edges=new_edges,
                directed=new_directed,
                weighted=new_weighted,
                properties=properties,
                tg_source=tg_source,
            )
            if persisted is not None:
                updated_graph = persisted

    payload: dict[str, Any] = {
        "operation": result.get("operation", req.operation),
        "is_bst": bool(result.get("is_bst", False)),
        "message": str(
            result.get("message")
            or result.get("summary")
            or result.get("error")
            or ""
        ),
        "root": result.get("root"),
        "graph": updated_graph.model_dump(),
    }
    for extra_key in ("mutated", "changed", "inorder", "preorder", "postorder", "path", "violations"):
        if extra_key in result and extra_key not in payload:
            payload[extra_key] = result[extra_key]
    if "mutated" not in payload:
        payload["mutated"] = did_mutate

    return payload


@app.post("/api/graphs/{graph_id}/grade", response_model=GradeResponse)
def grade_graph_endpoint(graph_id: str, req: GradeRequest) -> GradeResponse:
    graph = repo.get_graph(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    try:
        sig = inspect.signature(grader.grade_submission)
        params = list(sig.parameters.keys())
        if params and params[0] == "nodes":
            result = grader.grade_submission(
                graph.nodes,
                graph.edges,
                graph.directed,
                graph.weighted,
                req.task_type,
                req.answer,
                source=req.source,
                target=req.target,
            )
        elif len(params) == 2:
            result = grader.grade_submission(graph, req)
        else:
            result = grader.grade_submission(
                graph,
                req.task_type,
                req.answer,
                source=req.source,
                target=req.target,
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result


@app.get("/api/graphs/{graph_id}/export/tg")
def export_single_tg_endpoint(graph_id: str) -> Response:
    graph = repo.get_graph(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    filename = f"{exporter.safe_filename(graph.title)}_{graph.id[:8]}.tg"
    content = graph.tg_source or _serialize_tg(graph)
    return Response(
        content=content.encode("utf-8"),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/graphs/{graph_id}/export/analysis")
def export_graph_analysis_endpoint(
    graph_id: str,
    source: Optional[str] = Query(default=None),
    target: Optional[str] = Query(default=None),
) -> Response:
    graph = repo.get_graph(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    report_txt = exporter.export_full_analysis_txt(
        graph, source=source, target=target
    )
    filename = f"{exporter.safe_filename(graph.title)}_analyza.txt"
    return Response(
        content=report_txt.encode("utf-8"),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/graphs/{graph_id}/export/matrices-zip")
def export_graph_matrices_zip_endpoint(
    graph_id: str,
    power: int = Query(default=3, ge=1, le=10),
) -> Response:
    graph = repo.get_graph(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    zip_bytes = exporter.export_matrices_zip_csv(graph, power=power)
    filename = f"{exporter.safe_filename(graph.title)}_matice.zip"
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/graphs/{graph_id}/export/exam-package")
def export_exam_package_endpoint(
    graph_id: str, req: ExamPackageRequest
) -> Response:
    graph = repo.get_graph(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graf nebyl nalezen.")
    filename, zip_bytes = exporter.export_exam_group_zip(graph, req)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/export/zip")
def export_zip_endpoint(
    req: Optional[ExportSelectionRequest] = Body(default=None),
) -> Response:
    graphs = _select_graphs_for_export(req)
    zip_bytes = exporter.export_zip_tg(graphs)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="mendelu_grafy.zip"'},
    )


@app.post("/api/export/csv")
def export_csv_endpoint(
    req: Optional[ExportSelectionRequest] = Body(default=None),
) -> Response:
    graphs = _select_graphs_for_export(req)
    csv_text = exporter.export_csv_uis(graphs)
    return Response(
        content=csv_text.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="mendelu_grafy_uis.csv"'},
    )


@app.post("/api/export/json")
def export_json_endpoint(
    req: Optional[ExportSelectionRequest] = Body(default=None),
) -> Response:
    graphs = _select_graphs_for_export(req)
    json_text = exporter.export_json(graphs)
    return Response(
        content=json_text.encode("utf-8"),
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="mendelu_grafy.json"'},
    )
