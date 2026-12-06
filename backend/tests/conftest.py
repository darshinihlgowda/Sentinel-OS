"""Pytest fixtures for isolated SENTINEL OS security tests."""

from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from app.config import get_settings
from app.database import init_db
from app.main import create_app
from app.tools.workspace import init_workspace


ADMIN_TOKEN = "test-sentinel-admin-token"


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Create a FastAPI TestClient backed by a fresh temporary SQLite DB and workspace."""
    db_file = tmp_path / "test_sentinel.db"
    workspace_dir = tmp_path / "sentinel_workspace"
    monkeypatch.setenv("SENTINEL_DB_PATH", str(db_file))
    monkeypatch.setenv("SENTINEL_WORKSPACE_DIR", str(workspace_dir))
    monkeypatch.setenv("SENTINEL_ADMIN_TOKEN", ADMIN_TOKEN)
    get_settings.cache_clear()
    init_db(str(db_file))
    init_workspace()

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client

    get_settings.cache_clear()


@pytest.fixture()
def admin_headers() -> dict[str, str]:
    """Valid administrator authentication headers."""
    return {"X-Admin-Token": ADMIN_TOKEN}
