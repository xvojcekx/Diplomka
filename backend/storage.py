"""SQLite persistence layer for MENDELU Graph Studio."""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Iterator, Optional

try:
    from backend.models import EdgeModel, GraphData, GraphSummary, NodeModel
except ImportError:  # pragma: no cover - fallback when running from backend/
    from models import EdgeModel, GraphData, GraphSummary, NodeModel


DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "studio.db"


class GraphRepository:
    """Thread-safe SQLite repository for storing and querying graphs."""

    def __init__(self, db_path: Optional[str | Path] = None) -> None:
        resolved = db_path or os.environ.get("GRAPH_STUDIO_DB") or str(DEFAULT_DB_PATH)
        self.db_path = str(resolved)
        if self.db_path != ":memory:":
            Path(self.db_path).expanduser().resolve().parent.mkdir(
                parents=True, exist_ok=True
            )
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS graphs (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    tag TEXT NOT NULL DEFAULT '',
                    seed INTEGER,
                    created_at TEXT NOT NULL,
                    directed INTEGER NOT NULL,
                    weighted INTEGER NOT NULL,
                    nodes_json TEXT NOT NULL,
                    edges_json TEXT NOT NULL,
                    properties_json TEXT NOT NULL,
                    tg_source TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_graphs_tag ON graphs(tag)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_graphs_created_at ON graphs(created_at)"
            )

    @staticmethod
    def _row_to_graph(row: sqlite3.Row) -> GraphData:
        raw_nodes = json.loads(row["nodes_json"])
        raw_edges = json.loads(row["edges_json"])
        raw_props = json.loads(row["properties_json"])
        return GraphData(
            id=row["id"],
            title=row["title"],
            tag=row["tag"],
            seed=row["seed"],
            created_at=row["created_at"],
            directed=bool(row["directed"]),
            weighted=bool(row["weighted"]),
            nodes=[NodeModel.model_validate(item) for item in raw_nodes],
            edges=[EdgeModel.model_validate(item) for item in raw_edges],
            properties=raw_props if isinstance(raw_props, dict) else {},
            tg_source=row["tg_source"],
        )

    @staticmethod
    def _row_to_summary(row: sqlite3.Row) -> GraphSummary:
        raw_nodes = json.loads(row["nodes_json"])
        raw_edges = json.loads(row["edges_json"])
        return GraphSummary(
            id=row["id"],
            title=row["title"],
            tag=row["tag"],
            seed=row["seed"],
            created_at=row["created_at"],
            directed=bool(row["directed"]),
            weighted=bool(row["weighted"]),
            node_count=len(raw_nodes),
            edge_count=len(raw_edges),
        )

    def save_graph(self, graph: GraphData) -> GraphData:
        """Insert or replace a graph record."""
        nodes_json = json.dumps(
            [node.model_dump() for node in graph.nodes], ensure_ascii=False
        )
        edges_json = json.dumps(
            [edge.model_dump() for edge in graph.edges], ensure_ascii=False
        )
        properties_json = json.dumps(graph.properties, ensure_ascii=False)

        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO graphs (
                    id, title, tag, seed, created_at, directed, weighted,
                    nodes_json, edges_json, properties_json, tg_source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    graph.id,
                    graph.title,
                    graph.tag,
                    graph.seed,
                    graph.created_at,
                    int(graph.directed),
                    int(graph.weighted),
                    nodes_json,
                    edges_json,
                    properties_json,
                    graph.tg_source,
                ),
            )
        return graph

    def get_graph(self, graph_id: str) -> Optional[GraphData]:
        """Retrieve a single graph by ID."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM graphs WHERE id = ?",
                (graph_id,),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_graph(row)

    def list_graphs(
        self, tag: Optional[str] = None, q: Optional[str] = None
    ) -> list[GraphSummary]:
        """List graph summaries with optional tag and text search filters."""
        clauses: list[str] = []
        params: list[Any] = []

        if tag is not None and tag.strip():
            clauses.append("tag = ?")
            params.append(tag.strip())

        if q is not None and q.strip():
            pattern = f"%{q.strip().lower()}%"
            clauses.append(
                "(LOWER(title) LIKE ? OR LOWER(tag) LIKE ? "
                "OR LOWER(id) LIKE ? OR CAST(COALESCE(seed, '') AS TEXT) LIKE ?)"
            )
            params.extend([pattern, pattern, pattern, pattern])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT id, title, tag, seed, created_at, directed, weighted,
                   nodes_json, edges_json
            FROM graphs
            {where_sql}
            ORDER BY created_at DESC, rowid DESC
        """
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._row_to_summary(row) for row in rows]

    def list_all_graphs(self) -> list[GraphData]:
        """Retrieve all stored graphs ordered newest-first."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM graphs ORDER BY created_at DESC, rowid DESC"
            ).fetchall()
        return [self._row_to_graph(row) for row in rows]

    def get_graphs_by_ids(self, ids: list[str]) -> list[GraphData]:
        """Retrieve graphs matching the given IDs, preserving requested order."""
        if not ids:
            return []

        unique_ids = list(dict.fromkeys(ids))
        placeholders = ",".join("?" for _ in unique_ids)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM graphs WHERE id IN ({placeholders})",
                unique_ids,
            ).fetchall()

        by_id = {row["id"]: self._row_to_graph(row) for row in rows}
        return [by_id[gid] for gid in unique_ids if gid in by_id]

    def update_layout(
        self,
        graph_id: str,
        positions: dict[str, dict[str, float]],
        title: Optional[str] = None,
        tag: Optional[str] = None,
    ) -> Optional[GraphData]:
        """Update node coordinates and optional title/tag for an existing graph."""
        graph = self.get_graph(graph_id)
        if graph is None:
            return None

        updated_nodes: list[NodeModel] = []
        for node in graph.nodes:
            pos = positions.get(node.id)
            if isinstance(pos, dict):
                new_x = float(pos["x"]) if "x" in pos and pos["x"] is not None else node.x
                new_y = float(pos["y"]) if "y" in pos and pos["y"] is not None else node.y
                updated_nodes.append(
                    node.model_copy(update={"x": new_x, "y": new_y})
                )
            else:
                updated_nodes.append(node)

        new_title = graph.title
        if title is not None and title.strip():
            new_title = title.strip()

        new_tag = graph.tag if tag is None else tag.strip()

        updated = graph.model_copy(
            update={
                "nodes": updated_nodes,
                "title": new_title,
                "tag": new_tag,
            }
        )
        nodes_json = json.dumps(
            [node.model_dump() for node in updated.nodes], ensure_ascii=False
        )
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE graphs
                SET title = ?, tag = ?, nodes_json = ?
                WHERE id = ?
                """,
                (updated.title, updated.tag, nodes_json, graph_id),
            )
        return updated

    def update_structure(
        self,
        graph_id: str,
        nodes: list[NodeModel],
        edges: list[EdgeModel],
        directed: bool,
        weighted: bool,
        properties: dict[str, Any],
        tg_source: str,
    ) -> Optional[GraphData]:
        """Update graph topology, recomputed properties, and .tg source."""
        graph = self.get_graph(graph_id)
        if graph is None:
            return None

        updated = graph.model_copy(
            update={
                "nodes": nodes,
                "edges": edges,
                "directed": directed,
                "weighted": weighted,
                "properties": properties,
                "tg_source": tg_source,
            }
        )
        nodes_json = json.dumps(
            [node.model_dump() for node in updated.nodes], ensure_ascii=False
        )
        edges_json = json.dumps(
            [edge.model_dump() for edge in updated.edges], ensure_ascii=False
        )
        properties_json = json.dumps(updated.properties, ensure_ascii=False)

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE graphs
                SET directed = ?, weighted = ?, nodes_json = ?, edges_json = ?,
                    properties_json = ?, tg_source = ?
                WHERE id = ?
                """,
                (
                    int(updated.directed),
                    int(updated.weighted),
                    nodes_json,
                    edges_json,
                    properties_json,
                    updated.tg_source,
                    graph_id,
                ),
            )
        return updated

    def delete_graph(self, graph_id: str) -> bool:
        """Delete a graph by ID. Returns True if a row was removed."""
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM graphs WHERE id = ?",
                (graph_id,),
            )
        return cursor.rowcount > 0

    def list_tags(self) -> list[str]:
        """Return sorted list of distinct non-empty tags."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT tag
                FROM graphs
                WHERE TRIM(tag) != ''
                ORDER BY LOWER(tag) ASC, tag ASC
                """
            ).fetchall()
        return [str(row["tag"]) for row in rows]
