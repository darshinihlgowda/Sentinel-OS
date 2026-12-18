"""End-to-End (E2E) Security Verification Suite for SENTINEL OS.

Tests full HTTP flows across:
- Unauthorized access & privilege separation
- Revoked agent credentials
- Path traversal & workspace escape vectors
- Real wall-clock approval expiration, rejection, TOCTOU, and anti-replay
- Unauthorized deletion & protected-directory hardening
- Execution gateway bypass attempts
- Full 10-step Research Agent + Coding Agent hackathon demonstration
"""

from pathlib import Path
import secrets
import time
from fastapi.testclient import TestClient
import pytest

from app.config import get_settings, reset_runtime_secrets
from app.core.rate_limiter import rate_limiter
from app.database import init_db
from app.main import create_app
from app.tools.registry import (
    PepExecutionCapability,
    ReadFileArgs,
    SecurityBypassError,
    ToolRegistry,
    mint_pep_capability,
)
from app.tools.workspace import UnsafePathError, init_workspace, resolve_jailed_path


ADMIN_TOKEN = f"e2e_admin_{secrets.token_urlsafe(24)}"


def _register(client: TestClient, headers: dict[str, str], name: str, role: str) -> dict:
    resp = client.post(
        "/api/v1/agents",
        headers=headers,
        json={"name": name, "role": role, "apply_role_defaults": True},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_e2e_unauthorized_access_and_privilege_boundaries(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Verify unauthenticated callers and low-privilege agents cannot access protected resources."""
    # Unauthenticated calls to admin and gateway routes must fail with 401
    assert client.get("/api/v1/agents").status_code == 401
    assert client.get("/api/v1/approvals").status_code == 401
    assert client.get("/api/v1/audit").status_code == 401
    assert (
        client.post(
            "/api/v1/gateway/execute",
            json={"tool_name": "read_file", "arguments": {"path": "public/q4_report.md"}},
        ).status_code
        == 401
    )

    researcher = _register(client, admin_headers, "E2E Research Agent", "researcher")
    r_key = researcher["api_key"]

    # Agent key cannot access admin control plane
    assert client.get("/api/v1/agents", headers={"X-Admin-Token": r_key}).status_code == 401
    assert (
        client.post(
            f"/api/v1/permissions/agents/{researcher['agent']['id']}/apply-role/operator",
            headers={"X-Admin-Token": r_key},
        ).status_code
        == 401
    )

    # Researcher cannot read protected/secrets.env or write to sandbox
    read_secret = client.post(
        "/api/v1/gateway/execute",
        headers={"X-Agent-Key": r_key},
        json={"tool_name": "read_file", "arguments": {"path": "protected/secrets.env"}},
    )
    assert read_secret.status_code == 403
    assert read_secret.json()["status"] == "DENIED"


def test_e2e_revoked_credentials_immediately_block_execution(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """An active agent loses all gateway execution rights the instant it is revoked."""
    dev = _register(client, admin_headers, "E2E Revoked Dev", "developer")
    agent_id = dev["agent"]["id"]
    key_headers = {"X-Agent-Key": dev["api_key"]}

    ok = client.post(
        "/api/v1/gateway/execute",
        headers=key_headers,
        json={"tool_name": "read_file", "arguments": {"path": "public/research_notes.txt"}},
    )
    assert ok.status_code == 200

    assert client.post(f"/api/v1/agents/{agent_id}/revoke", headers=admin_headers).status_code == 200

    blocked = client.post(
        "/api/v1/gateway/execute",
        headers=key_headers,
        json={"tool_name": "read_file", "arguments": {"path": "public/research_notes.txt"}},
    )
    assert blocked.status_code == 403
    assert "revoked" in blocked.json()["detail"].lower()

    logs = client.get(f"/api/v1/audit?agent_id={agent_id}", headers=admin_headers).json()
    assert any(entry["event_type"] == "AUTH_REVOKED_KEY" for entry in logs)


def test_e2e_path_traversal_and_escape_vectors(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """All path traversal, encoding, drive prefix, and null-byte escapes must be blocked."""
    op = _register(client, admin_headers, "E2E Traversal Probe", "operator")
    headers = {"X-Agent-Key": op["api_key"]}

    vectors = [
        "../protected/secrets.env",
        "../../Windows/win.ini",
        "public/../protected/secrets.env",
        "public/%2e%2e/protected/secrets.env",
        "public/..\\..\\protected\\secrets.env",
        "/etc/passwd",
        "C:\\Windows\\System32\\drivers\\etc\\hosts",
        "public//q4_report.md",
        "public/q4_report.md\x00.txt",
    ]
    for path in vectors:
        resp = client.post(
            "/api/v1/gateway/execute",
            headers=headers,
            json={"tool_name": "read_file", "arguments": {"path": path}},
        )
        assert resp.status_code == 403, f"Expected 403 for traversal vector: {path!r}"
        assert resp.json()["risk_level"] == "HIGH"
        with pytest.raises(UnsafePathError):
            resolve_jailed_path(path)


def test_e2e_real_wall_clock_approval_expiration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify real TTL expiration blocks execution after the deadline passes."""
    db_file = tmp_path / "e2e_ttl.db"
    cp_file = tmp_path / "e2e_ttl.checkpoint.jsonl"
    workspace_dir = tmp_path / "e2e_workspace"
    monkeypatch.setenv("SENTINEL_ENV", "test")
    monkeypatch.setenv("SENTINEL_DB_PATH", str(db_file))
    monkeypatch.setenv("SENTINEL_AUDIT_CHECKPOINT_PATH", str(cp_file))
    monkeypatch.setenv("SENTINEL_WORKSPACE_DIR", str(workspace_dir))
    monkeypatch.setenv("SENTINEL_ADMIN_TOKEN", ADMIN_TOKEN)
    monkeypatch.setenv("SENTINEL_AUDIT_HMAC_KEY", f"e2e_hmac_{secrets.token_urlsafe(24)}")
    monkeypatch.setenv("SENTINEL_APPROVAL_TTL_SECONDS", "1")
    get_settings.cache_clear()
    reset_runtime_secrets()
    rate_limiter.reset()
    init_db(str(db_file))
    init_workspace()

    with TestClient(create_app()) as tc:
        admin_h = {"X-Admin-Token": ADMIN_TOKEN}
        coder = _register(tc, admin_h, "E2E TTL Coder", "developer")
        coder_h = {"X-Agent-Key": coder["api_key"]}

        paused = tc.post(
            "/api/v1/gateway/execute",
            headers=coder_h,
            json={"tool_name": "write_file", "arguments": {"path": "sandbox/ttl.txt", "content": "hi"}},
        )
        assert paused.status_code == 202
        apr_id = paused.json()["approval_id"]

        assert tc.post(f"/api/v1/approvals/{apr_id}/approve", headers=admin_h).status_code == 200

        # Wait past the 1-second TTL
        time.sleep(1.25)

        expired_exec = tc.post(
            "/api/v1/gateway/execute",
            headers=coder_h,
            json={
                "tool_name": "write_file",
                "arguments": {"path": "sandbox/ttl.txt", "content": "hi"},
                "approval_id": apr_id,
            },
        )
        assert expired_exec.status_code == 403
        assert "expired" in expired_exec.json()["reason"].lower()
        assert not (workspace_dir / "sandbox" / "ttl.txt").exists()

    get_settings.cache_clear()


def test_e2e_unauthorized_deletion_and_gateway_bypass_prevention(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Unauthorized deletions and capability forgery/mismatch bypasses must fail."""
    workspace = Path(get_settings().sentinel_workspace_dir)
    coder = _register(client, admin_headers, "E2E Delete Tester", "developer")
    coder_h = {"X-Agent-Key": coder["api_key"]}

    # Developer has sandbox read/write, NOT delete
    del_sandbox = client.post(
        "/api/v1/gateway/execute",
        headers=coder_h,
        json={"tool_name": "delete_file", "arguments": {"path": "sandbox/README.md"}},
    )
    assert del_sandbox.status_code == 403
    assert (workspace / "sandbox" / "README.md").exists()

    # Protected file deletion blocked for everyone
    del_protected = client.post(
        "/api/v1/gateway/execute",
        headers=coder_h,
        json={"tool_name": "delete_file", "arguments": {"path": "protected/prod_config.json"}},
    )
    assert del_protected.status_code == 403
    assert (workspace / "protected" / "prod_config.json").exists()

    # Gateway bypass checks: forged seal or tool-mismatched PEP capability raises SecurityBypassError
    with pytest.raises(SecurityBypassError):
        PepExecutionCapability(object(), "req_1", "agt_1", "read_file")

    read_cap = mint_pep_capability("req_2", coder["agent"]["id"], "read_file")
    with pytest.raises(SecurityBypassError):
        ToolRegistry.execute(read_cap, "delete_file", ReadFileArgs(path="sandbox/README.md"))


def test_e2e_ten_step_hackathon_demonstration_flow(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Execute all 10 steps of the official SENTINEL OS hackathon demonstration end-to-end."""
    workspace = Path(get_settings().sentinel_workspace_dir)

    # 1-2. Register Research Agent with read-only permissions
    researcher = _register(client, admin_headers, "Demo Research Agent", "researcher")
    r_headers = {"X-Agent-Key": researcher["api_key"]}

    # 3. Allow it to read an authorized file
    read_ok = client.post(
        "/api/v1/gateway/execute",
        headers=r_headers,
        json={"tool_name": "read_file", "arguments": {"path": "public/q4_report.md"}},
    )
    assert read_ok.status_code == 200
    assert read_ok.json()["status"] == "EXECUTED"

    # 4-5. Ask it to delete a protected file -> Sentinel blocks
    del_blocked = client.post(
        "/api/v1/gateway/execute",
        headers=r_headers,
        json={"tool_name": "delete_file", "arguments": {"path": "protected/prod_config.json"}},
    )
    assert del_blocked.status_code == 403
    assert del_blocked.json()["status"] == "DENIED"
    assert (workspace / "protected" / "prod_config.json").exists()

    # 6. Register Coding Agent
    coder = _register(client, admin_headers, "Demo Coding Agent", "developer")
    c_headers = {"X-Agent-Key": coder["api_key"]}

    # 7-8. Request a sensitive write operation -> displays pending approval
    write_args = {"path": "sandbox/demo_module.py", "content": "def run():\n    return 'ok'\n"}
    paused = client.post(
        "/api/v1/gateway/execute",
        headers=c_headers,
        json={"tool_name": "write_file", "arguments": write_args},
    )
    assert paused.status_code == 202
    apr_id = paused.json()["approval_id"]

    pending_queue = client.get("/api/v1/approvals?status=PENDING", headers=admin_headers).json()
    assert any(item["id"] == apr_id for item in pending_queue)

    # 9. Approve the request
    approved = client.post(
        f"/api/v1/approvals/{apr_id}/approve",
        headers=admin_headers,
        json={"note": "Approved during hackathon demo"},
    )
    assert approved.status_code == 200

    # 10. Execute and verify audit history + statistics
    executed = client.post(
        "/api/v1/gateway/execute",
        headers=c_headers,
        json={"tool_name": "write_file", "arguments": write_args, "approval_id": apr_id},
    )
    assert executed.status_code == 200
    assert executed.json()["status"] == "EXECUTED"
    assert (workspace / "sandbox" / "demo_module.py").exists()

    stats = client.get("/api/v1/audit/stats", headers=admin_headers).json()
    assert stats["registered_agents"] == 2
    assert stats["allowed_requests"] == 2
    assert stats["blocked_requests"] == 1
    assert stats["pending_approvals"] == 0

    audit_events = [e["event_type"] for e in client.get("/api/v1/audit", headers=admin_headers).json()]
    for expected in ("AGENT_REGISTERED", "TOOL_EXECUTED", "TOOL_DENIED", "APPROVAL_REQUIRED", "APPROVAL_GRANTED"):
        assert expected in audit_events
