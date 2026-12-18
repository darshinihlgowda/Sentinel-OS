"""Pytest fixtures for isolated SENTINEL OS security tests."""

from pathlib import Path
import secrets
from fastapi.testclient import TestClient
import pytest

from app.config import get_settings, reset_runtime_secrets
from app.core.rate_limiter import rate_limiter
from app.database import init_db
from app.main import create_app
from app.tools.workspace import init_workspace


TEST_ADMIN_TOKEN = f"test_admin_{secrets.token_urlsafe(24)}"
TEST_HMAC_KEY = f"test_hmac_{secrets.token_urlsafe(24)}"


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Create a FastAPI TestClient backed by a fresh temporary SQLite DB, checkpoint, and workspace."""
    db_file = tmp_path / "test_sentinel.db"
    cp_file = tmp_path / "test_sentinel.checkpoint.jsonl"
    workspace_dir = tmp_path / "sentinel_workspace"

    monkeypatch.setenv("SENTINEL_ENV", "test")
    monkeypatch.setenv("SENTINEL_DB_PATH", str(db_file))
    monkeypatch.setenv("SENTINEL_AUDIT_CHECKPOINT_PATH", str(cp_file))
    monkeypatch.setenv("SENTINEL_WORKSPACE_DIR", str(workspace_dir))
    monkeypatch.setenv("SENTINEL_ADMIN_TOKEN", TEST_ADMIN_TOKEN)
    monkeypatch.setenv("SENTINEL_AUDIT_HMAC_KEY", TEST_HMAC_KEY)
    monkeypatch.setenv("SENTINEL_RATE_LIMIT_PER_MINUTE", "500")

    get_settings.cache_clear()
    reset_runtime_secrets()
    rate_limiter.reset()
    init_db(str(db_file))
    init_workspace()

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client

    get_settings.cache_clear()
    reset_runtime_secrets()
    rate_limiter.reset()


@pytest.fixture()
def admin_headers() -> dict[str, str]:
    """Valid administrator authentication headers."""
    return {"X-Admin-Token": TEST_ADMIN_TOKEN}
