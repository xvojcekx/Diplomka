"""Pydantic data models for the MENDELU Graph Studio REST API."""
from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, model_validator


AlgorithmName = Literal[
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
]

MatrixType = Literal[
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
]


class NodeModel(BaseModel):
    id: str
    label: str
    x: float = 0.0
    y: float = 0.0
    weight: Optional[float] = None


class EdgeModel(BaseModel):
    id: str
    source: str
    target: str
    weight: Optional[float] = None
    label: str = ""


class GraphConfig(BaseModel):
    count: int = Field(default=1, ge=1, le=50)
    node_count_min: int = Field(default=7, ge=2, le=60)
    node_count_max: int = Field(default=7, ge=2, le=60)
    edge_count_min: int = Field(default=10, ge=0, le=1800)
    edge_count_max: int = Field(default=10, ge=0, le=1800)
    directed: bool = False
    weighted: bool = True
    weight_min: int = Field(default=1, ge=-100, le=1000)
    weight_max: int = Field(default=15, ge=-100, le=1000)
    connected: bool = True
    acyclic: bool = False
    bipartite: bool = False
    complete: bool = False
    unique_weights: bool = False
    allow_negative_edge: bool = False
    force_bridge: bool = False
    allow_loops: bool = False
    allow_multiedges: bool = False
    seed: Optional[int] = None
    tag: str = Field(default="", max_length=80)
    title: str = Field(default="", max_length=120)

    @model_validator(mode="after")
    def validate_ranges(self) -> "GraphConfig":
        if self.node_count_min > self.node_count_max:
            raise ValueError("Minimální počet uzlů nesmí být větší než maximální.")
        if self.edge_count_min > self.edge_count_max:
            raise ValueError("Minimální počet hran nesmí být větší než maximální.")
        if self.weight_min > self.weight_max:
            raise ValueError("Minimální váha hrany nesmí být větší než maximální.")
        if self.complete and self.acyclic and self.node_count_max > 2:
            raise ValueError("Úplný graf s více než 2 uzly nemůže být acyklický.")
        if self.complete and self.bipartite and self.node_count_max > 2:
            raise ValueError("Úplný graf s více než 2 uzly nemůže být bipartitní.")
        if self.complete and self.force_bridge and self.node_count_max > 2:
            raise ValueError("Úplný graf s více než 2 uzly nemůže obsahovat most.")
        return self


class EmptyGraphRequest(BaseModel):
    title: str = Field(default="Vlastní graf", max_length=120)
    tag: str = Field(default="Ruční návrh", max_length=80)
    directed: bool = False
    weighted: bool = True


class ImportTGRequest(BaseModel):
    tg_text: str = Field(..., min_length=1)
    title: str = Field(default="Importovaný graf (.tg)", max_length=120)
    tag: str = Field(default="Import .tg", max_length=80)


class LayoutUpdateRequest(BaseModel):
    positions: dict[str, dict[str, float]] = Field(default_factory=dict)
    title: Optional[str] = Field(default=None, max_length=120)
    tag: Optional[str] = Field(default=None, max_length=80)


class StructureUpdateRequest(BaseModel):
    nodes: list[NodeModel]
    edges: list[EdgeModel]
    directed: bool
    weighted: bool


class SolveRequest(BaseModel):
    algorithm: AlgorithmName
    source: Optional[str] = None
    target: Optional[str] = None


class MatrixQueryRequest(BaseModel):
    matrix_type: MatrixType = "adjacency_binary"
    power: int = Field(default=3, ge=1, le=10)
    row: Optional[str] = None
    col: Optional[str] = None
    search_value: Optional[str] = None
    min_walks: Optional[int] = Field(default=None, ge=1, le=100000)


class WalksQueryRequest(BaseModel):
    source: str
    target: str
    length: int = Field(default=3, ge=1, le=8)
    max_output: int = Field(default=20, ge=1, le=100)


class FilterQueryRequest(BaseModel):
    degree_type: Optional[Literal["in", "out", "total"]] = None
    exact_degree: Optional[int] = Field(default=None, ge=0)
    exact_weight: Optional[float] = None


class BSTOperationRequest(BaseModel):
    operation: Literal["check", "insert", "delete"]
    value: Optional[str] = None


class ExamPackageRequest(BaseModel):
    exam_name: str = Field(default="Test1", max_length=80)
    group: str = Field(default="A", max_length=20)
    task_type: str = Field(default="dijkstra", max_length=60)
    source: Optional[str] = None
    target: Optional[str] = None
    focus_node: Optional[str] = None
    matrix_type: MatrixType = "incidence"
    power: int = Field(default=3, ge=1, le=10)


class GradeRequest(BaseModel):
    task_type: Literal["mst", "shortest_path", "topological_sort"]
    answer: str = Field(..., min_length=1)
    source: Optional[str] = None
    target: Optional[str] = None


class GradeResponse(BaseModel):
    correct: bool
    score: float
    feedback: str
    manual_review: bool = False
    details: dict[str, Any] = Field(default_factory=dict)


class ExportSelectionRequest(BaseModel):
    graph_ids: list[str] = Field(default_factory=list)


class GraphSummary(BaseModel):
    id: str
    title: str
    tag: str
    seed: Optional[int]
    created_at: str
    directed: bool
    weighted: bool
    node_count: int
    edge_count: int


class GraphData(BaseModel):
    id: str
    title: str
    tag: str
    seed: Optional[int]
    created_at: str
    directed: bool
    weighted: bool
    nodes: list[NodeModel]
    edges: list[EdgeModel]
    properties: dict[str, Any]
    tg_source: str
