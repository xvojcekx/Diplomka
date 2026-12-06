"""Pytest configuration and isolated FastAPI TestClient fixtures."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

# Ensure module-level GraphRepository() in backend.main never touches production DB
_SESSION_DB = Path(tempfile.mkdtemp(prefix="graph_studio_test_")) / "session.db"
os.environ["GRAPH_STUDIO_DB"] = str(_SESSION_DB)

from backend import main as app_main  # noqa: E402
from backend.storage import GraphRepository  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Provide a fresh temporary SQLite database for every test function."""
    db_file = tmp_path / "test_studio.db"
    monkeypatch.setenv("GRAPH_STUDIO_DB", str(db_file))
    fresh_repo = GraphRepository(db_file)
    monkeypatch.setattr(app_main, "repo", fresh_repo)
    return db_file


@pytest.fixture()
def client(isolated_db: Path) -> Iterator[TestClient]:
    """FastAPI TestClient backed by the per-test isolated SQLite database."""
    with TestClient(app_main.app) as test_client:
        yield test_client
