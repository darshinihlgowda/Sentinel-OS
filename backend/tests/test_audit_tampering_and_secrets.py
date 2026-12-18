"""Security tests for tamper-evident audit logging, production secret validation, and rate limiting."""

from pathlib import Path
import secrets
import sqlite3
from fastapi.testclient import TestClient
import pytest

from app.config import (
    get_settings,
    reset_runtime_secrets,
    validate_security_config,
)
from app.core.audit import compute_entry_hash, verify_audit_integrity
from app.core.rate_limiter import rate_limiter
from app.database import get_db


def test_audit_triggers_block_sql_update_and_delete(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """SQLite triggers must block normal UPDATE/DELETE modifications on audit_logs."""
    client.post(
        "/api/v1/agents",
        headers=admin_headers,
        json={"name": "Trigger Test Agent", "role": "researcher"},
    )

    with get_db() as conn:
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            conn.execute("UPDATE audit_logs SET reason = 'tampered' WHERE id = 1")
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            conn.execute("DELETE FROM audit_logs WHERE id = 1")


def test_audit_verification_detects_modification_deletion_and_full_chain_rewrite(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Deliberately modifying, deleting, or rewriting audit records must be detected."""
    reg = client.post(
        "/api/v1/agents",
        headers=admin_headers,
        json={"name": "Audit Target Agent", "role": "researcher"},
    ).json()
    a_headers = {"X-Agent-Key": reg["api_key"]}

    client.post(
        "/api/v1/gateway/execute",
        headers=a_headers,
        json={"tool_name": "read_file", "arguments": {"path": "public/q4_report.md"}},
    )
    client.post(
        "/api/v1/gateway/execute",
        headers=a_headers,
        json={"tool_name": "delete_file", "arguments": {"path": "protected/prod_config.json"}},
    )

    # Verify clean baseline
    clean = client.get("/api/v1/audit/verify", headers=admin_headers)
    assert clean.status_code == 200
    assert clean.json()["intact"] is True
    assert clean.json()["tampering_detected"] is False
    assert clean.json()["checkpoint_verified"] is True

    # 1. Deliberately drop trigger & modify a record payload
    with get_db() as conn:
        conn.execute("DROP TRIGGER IF EXISTS prevent_audit_update")
        conn.execute("DROP TRIGGER IF EXISTS prevent_audit_delete")
        conn.execute("UPDATE audit_logs SET decision = 'ALLOW' WHERE seq = 3")

    mod_verify = client.get("/api/v1/audit/verify", headers=admin_headers).json()
    assert mod_verify["intact"] is False
    assert mod_verify["tampering_detected"] is True
    assert any("tampered" in a.lower() or "trigger" in a.lower() for a in mod_verify["alerts"])

    # Security alerts endpoint must surface tampering alert
    alerts = client.get("/api/v1/audit/alerts", headers=admin_headers).json()
    assert any(al["category"] == "AUDIT_TAMPERING" and al["severity"] == "CRITICAL" for al in alerts)

    # 2. Deliberately rewrite the entire DB chain hashes to look internally consistent
    #    and delete the last record -> external HMAC checkpoint must still catch it!
    with get_db() as conn:
        conn.execute("DELETE FROM audit_logs WHERE seq = 3")
        rows = conn.execute("SELECT * FROM audit_logs ORDER BY id ASC").fetchall()
        prev = "0" * 64
        for idx, r in enumerate(rows, start=1):
            new_hash = compute_entry_hash(
                seq=idx,
                timestamp=r["timestamp"],
                agent_id=r["agent_id"],
                agent_name=r["agent_name"],
                event_type=r["event_type"],
                action=r["action"],
                resource=r["resource"],
                decision=r["decision"],
                reason=r["reason"],
                metadata_json=r["metadata_json"],
                prev_hash=prev,
            )
            conn.execute(
                "UPDATE audit_logs SET seq = ?, prev_hash = ?, entry_hash = ? WHERE id = ?",
                (idx, prev, new_hash, r["id"]),
            )
            prev = new_hash

    rewrite_verify = client.get("/api/v1/audit/verify", headers=admin_headers).json()
    assert rewrite_verify["intact"] is False
    assert rewrite_verify["checkpoint_verified"] is False
    assert any("truncation" in a.lower() or "deleted" in a.lower() for a in rewrite_verify["alerts"])


def test_known_default_and_weak_credentials_rejected_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Startup must fail securely when production credentials are missing, weak, or legacy defaults."""
    legacy_default = "-".join(["sentinel", "admin", "dev", "token", "change", "me"])

    # Legacy default rejected even in development
    monkeypatch.setenv("SENTINEL_ENV", "development")
    monkeypatch.setenv("SENTINEL_ADMIN_TOKEN", legacy_default)
    get_settings.cache_clear()
    reset_runtime_secrets()
    with pytest.raises(RuntimeError, match="Insecure or known-default"):
        validate_security_config()

    # Production rejects missing or short token
    monkeypatch.setenv("SENTINEL_ENV", "production")
    monkeypatch.setenv("SENTINEL_ADMIN_TOKEN", "")
    monkeypatch.setenv("SENTINEL_AUDIT_HMAC_KEY", f"hmac_{secrets.token_urlsafe(24)}")
    get_settings.cache_clear()
    reset_runtime_secrets()
    with pytest.raises(RuntimeError, match="SENTINEL_ADMIN_TOKEN"):
        validate_security_config()

    # Production rejects missing HMAC key
    monkeypatch.setenv("SENTINEL_ADMIN_TOKEN", f"prod_{secrets.token_urlsafe(24)}")
    monkeypatch.setenv("SENTINEL_AUDIT_HMAC_KEY", "short")
    get_settings.cache_clear()
    reset_runtime_secrets()
    with pytest.raises(RuntimeError, match="SENTINEL_AUDIT_HMAC_KEY"):
        validate_security_config()

    get_settings.cache_clear()
    reset_runtime_secrets()


def test_legacy_default_token_cannot_authenticate_admin_api(client: TestClient) -> None:
    """Known legacy default token must always receive 401 on admin endpoints."""
    legacy_default = "-".join(["sentinel", "admin", "dev", "token", "change", "me"])
    resp = client.get("/api/v1/agents", headers={"X-Admin-Token": legacy_default})
    assert resp.status_code == 401


def test_gateway_rate_limiting_and_command_injection_blocking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Gateway must enforce sliding-window rate limits (429) and block shell metacharacter injection."""
    from app.database import init_db
    from app.main import create_app
    from app.tools.workspace import init_workspace

    admin_tok = f"rl_admin_{secrets.token_urlsafe(24)}"
    monkeypatch.setenv("SENTINEL_ENV", "test")
    monkeypatch.setenv("SENTINEL_DB_PATH", str(tmp_path / "rl.db"))
    monkeypatch.setenv("SENTINEL_AUDIT_CHECKPOINT_PATH", str(tmp_path / "rl.checkpoint.jsonl"))
    monkeypatch.setenv("SENTINEL_WORKSPACE_DIR", str(tmp_path / "ws"))
    monkeypatch.setenv("SENTINEL_ADMIN_TOKEN", admin_tok)
    monkeypatch.setenv("SENTINEL_AUDIT_HMAC_KEY", f"rl_hmac_{secrets.token_urlsafe(24)}")
    monkeypatch.setenv("SENTINEL_RATE_LIMIT_PER_MINUTE", "4")
    get_settings.cache_clear()
    reset_runtime_secrets()
    rate_limiter.reset()
    init_db(str(tmp_path / "rl.db"))
    init_workspace()

    with TestClient(create_app()) as tc:
        adm = {"X-Admin-Token": admin_tok}
        reg = tc.post(
            "/api/v1/agents",
            headers=adm,
            json={"name": "Rate Agent", "role": "researcher"},
        ).json()
        ag_h = {"X-Agent-Key": reg["api_key"]}

        # Command injection via shell metacharacters / URL encoding blocked (1st call)
        inj = tc.post(
            "/api/v1/gateway/execute",
            headers=ag_h,
            json={"tool_name": "read_file", "arguments": {"path": "public/a%3brm%20-rf"}},
        )
        assert inj.status_code == 403

        # Calls 2, 3, 4 succeed within quota=4; 5th call hits 429
        for _ in range(3):
            ok = tc.post(
                "/api/v1/gateway/execute",
                headers=ag_h,
                json={"tool_name": "calculate", "arguments": {"expression": "1+1"}},
            )
            assert ok.status_code == 200

        throttled = tc.post(
            "/api/v1/gateway/execute",
            headers=ag_h,
            json={"tool_name": "calculate", "arguments": {"expression": "1+1"}},
        )
        assert throttled.status_code == 429
        assert "Retry-After" in throttled.headers

    get_settings.cache_clear()
    reset_runtime_secrets()
    rate_limiter.reset()
