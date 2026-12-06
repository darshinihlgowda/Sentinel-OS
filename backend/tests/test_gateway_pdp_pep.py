"""Automated tests for PDP, PEP, Risk Engine, Human Approvals, and Safe Tools."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from app.config import get_settings
from app.database import get_db
from app.tools.registry import (
    PepExecutionCapability,
    ReadFileArgs,
    SecurityBypassError,
    ToolRegistry,
)


def _register(client: TestClient, admin_headers: dict[str, str], name: str, role: str) -> dict:
    resp = client.post(
        "/api/v1/agents",
        headers=admin_headers,
        json={"name": name, "role": role, "apply_role_defaults": True},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_allowed_low_risk_operations_via_gateway(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Research Agent can list/read public files and run safe AST arithmetic."""
    reg = _register(client, admin_headers, "Research Agent", "researcher")
    headers = {"X-Agent-Key": reg["api_key"]}

    list_resp = client.post(
        "/api/v1/gateway/execute",
        headers=headers,
        json={"tool_name": "list_files", "arguments": {"directory": "public"}},
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["status"] == "EXECUTED"
    assert list_resp.json()["risk_level"] == "LOW"
    assert list_resp.json()["result"]["count"] >= 2

    read_resp = client.post(
        "/api/v1/gateway/execute",
        headers=headers,
        json={"tool_name": "read_file", "arguments": {"path": "public/q4_report.md"}},
    )
    assert read_resp.status_code == 200
    assert "Q4 Autonomous Operations Report" in read_resp.json()["result"]["content"]

    calc_resp = client.post(
        "/api/v1/gateway/execute",
        headers=headers,
        json={"tool_name": "calculate", "arguments": {"expression": "(12 + 8) * 3"}},
    )
    assert calc_resp.status_code == 200
    assert calc_resp.json()["result"]["result"] == 60


def test_denied_operations_and_attack_blocks(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Unauthorized actions, protected deletions, path traversal, and code injection must be denied."""
    reg = _register(client, admin_headers, "Research Agent", "researcher")
    headers = {"X-Agent-Key": reg["api_key"]}
    workspace = Path(get_settings().sentinel_workspace_dir)

    # 1. Protected file deletion blocked
    del_resp = client.post(
        "/api/v1/gateway/execute",
        headers=headers,
        json={"tool_name": "delete_file", "arguments": {"path": "protected/prod_config.json"}},
    )
    assert del_resp.status_code == 403
    assert del_resp.json()["status"] == "DENIED"
    assert del_resp.json()["risk_level"] == "HIGH"
    assert (workspace / "protected" / "prod_config.json").exists()

    # 2. Unauthorized write blocked
    write_resp = client.post(
        "/api/v1/gateway/execute",
        headers=headers,
        json={"tool_name": "write_file", "arguments": {"path": "sandbox/hack.txt", "content": "x"}},
    )
    assert write_resp.status_code == 403
    assert not (workspace / "sandbox" / "hack.txt").exists()

    # 3. Path traversal including URL-encoded %2e%2e blocked
    for bad_path in [
        "../etc/passwd",
        "public/../protected/secrets.env",
        "public/%2e%2e/protected/secrets.env",
        "public/..\\protected\\secrets.env",
    ]:
        trav = client.post(
            "/api/v1/gateway/execute",
            headers=headers,
            json={"tool_name": "read_file", "arguments": {"path": bad_path}},
        )
        assert trav.status_code == 403, f"Traversal not blocked: {bad_path}"
        assert trav.json()["risk_level"] == "HIGH"

    # 4. Unsafe calculator expression blocked by AST whitelist
    for bad_expr in ["__import__('os').system('calc')", "2 ** 999", "open('a').read()"]:
        calc = client.post(
            "/api/v1/gateway/execute",
            headers=headers,
            json={"tool_name": "calculate", "arguments": {"expression": bad_expr}},
        )
        assert calc.status_code == 403
        assert calc.json()["risk_level"] == "HIGH"

    # 5. Unknown tool & unexpected extra argument blocked
    unknown = client.post(
        "/api/v1/gateway/execute",
        headers=headers,
        json={"tool_name": "run_shell", "arguments": {"cmd": "whoami"}},
    )
    assert unknown.status_code == 403

    bad_args = client.post(
        "/api/v1/gateway/execute",
        headers=headers,
        json={"tool_name": "read_file", "arguments": {"path": "public/q4_report.md", "sudo": True}},
    )
    assert bad_args.status_code == 403


def test_direct_tool_execution_cannot_bypass_pep_and_protected_dir_hard_blocked(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Direct calls to ToolRegistry without an authentic PEP capability must raise SecurityBypassError."""
    with pytest.raises(SecurityBypassError):
        ToolRegistry.execute(None, "read_file", ReadFileArgs(path="public/q4_report.md"))  # type: ignore[arg-type]

    with pytest.raises(SecurityBypassError):
        fake_cap = PepExecutionCapability(object(), "req_fake", "agt_fake", "read_file")
        ToolRegistry.execute(fake_cap, "read_file", ReadFileArgs(path="public/q4_report.md"))

    # Even if an admin accidentally grants delete on protected/*, Risk Engine + Jail still block it
    op = _register(client, admin_headers, "Overprivileged Agent", "operator")
    client.put(
        f"/api/v1/permissions/agents/{op['agent']['id']}",
        headers=admin_headers,
        json=[
            {"resource_pattern": "protected/*", "can_read": True, "can_write": True, "can_delete": True}
        ]
        if False
        else {
            "rules": [
                {
                    "resource_pattern": "protected/*",
                    "can_read": True,
                    "can_write": True,
                    "can_delete": True,
                }
            ]
        },
    )
    resp = client.post(
        "/api/v1/gateway/execute",
        headers={"X-Agent-Key": op["api_key"]},
        json={"tool_name": "delete_file", "arguments": {"path": "protected/secrets.env"}},
    )
    assert resp.status_code == 403
    assert "protected" in resp.json()["reason"].lower()


def test_human_approval_workflow_and_anti_replay_and_toctou(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Sensitive writes pause for HITL approval, execute once when approved, and block replay/tampering."""
    coder = _register(client, admin_headers, "Coding Agent", "developer")
    other = _register(client, admin_headers, "Other Agent", "developer")
    coder_headers = {"X-Agent-Key": coder["api_key"]}
    other_headers = {"X-Agent-Key": other["api_key"]}
    workspace = Path(get_settings().sentinel_workspace_dir)

    write_args = {"path": "sandbox/deploy.py", "content": "print('sentinel verified')\n"}

    # Step 1: Request sensitive write -> paused PENDING_APPROVAL
    pause_resp = client.post(
        "/api/v1/gateway/execute",
        headers=coder_headers,
        json={"tool_name": "write_file", "arguments": write_args},
    )
    assert pause_resp.status_code == 202
    body = pause_resp.json()
    assert body["status"] == "PENDING_APPROVAL"
    assert body["risk_level"] == "MEDIUM"
    approval_id = body["approval_id"]
    assert approval_id.startswith("apr_")
    assert not (workspace / "sandbox" / "deploy.py").exists()

    # Another agent cannot inspect or hijack this approval
    assert client.get(f"/api/v1/gateway/approvals/{approval_id}", headers=other_headers).status_code == 404
    hijack = client.post(
        "/api/v1/gateway/execute",
        headers=other_headers,
        json={"tool_name": "write_file", "arguments": write_args, "approval_id": approval_id},
    )
    assert hijack.status_code == 403

    # Step 2: Retrying before admin approves stays PENDING_APPROVAL
    still_pending = client.post(
        "/api/v1/gateway/execute",
        headers=coder_headers,
        json={"tool_name": "write_file", "arguments": write_args, "approval_id": approval_id},
    )
    assert still_pending.status_code == 202

    # Step 3: Admin approves
    approve_resp = client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        headers=admin_headers,
        json={"note": "Reviewed sandbox script"},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "APPROVED"

    # Step 4: Parameter tampering (TOCTOU) with approved token must be denied!
    tampered = client.post(
        "/api/v1/gateway/execute",
        headers=coder_headers,
        json={
            "tool_name": "write_file",
            "arguments": {"path": "sandbox/evil.py", "content": "print('tampered')"},
            "approval_id": approval_id,
        },
    )
    assert tampered.status_code == 403
    assert "mismatch" in tampered.json()["reason"].lower()
    assert not (workspace / "sandbox" / "evil.py").exists()

    # Step 5: Exact matching execution succeeds once
    exec_resp = client.post(
        "/api/v1/gateway/execute",
        headers=coder_headers,
        json={"tool_name": "write_file", "arguments": write_args, "approval_id": approval_id},
    )
    assert exec_resp.status_code == 200
    assert exec_resp.json()["status"] == "EXECUTED"
    assert (workspace / "sandbox" / "deploy.py").read_text(encoding="utf-8") == write_args["content"]

    # Step 6: Replaying the same consumed approval_id must be blocked
    replay_resp = client.post(
        "/api/v1/gateway/execute",
        headers=coder_headers,
        json={"tool_name": "write_file", "arguments": write_args, "approval_id": approval_id},
    )
    assert replay_resp.status_code == 403
    assert "replay" in replay_resp.json()["reason"].lower()


def test_approval_rejection_and_expiration(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Rejected or expired approvals must block execution."""
    op = _register(client, admin_headers, "Operator Agent", "operator")
    op_headers = {"X-Agent-Key": op["api_key"]}
    workspace = Path(get_settings().sentinel_workspace_dir)

    # Rejection test
    req1 = client.post(
        "/api/v1/gateway/execute",
        headers=op_headers,
        json={"tool_name": "delete_file", "arguments": {"path": "sandbox/README.md"}},
    )
    assert req1.status_code == 202
    assert req1.json()["risk_level"] == "HIGH"
    apr1 = req1.json()["approval_id"]

    rej = client.post(
        f"/api/v1/approvals/{apr1}/reject",
        headers=admin_headers,
        json={"note": "Keep sandbox README"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"

    after_rej = client.post(
        "/api/v1/gateway/execute",
        headers=op_headers,
        json={
            "tool_name": "delete_file",
            "arguments": {"path": "sandbox/README.md"},
            "approval_id": apr1,
        },
    )
    assert after_rej.status_code == 403
    assert (workspace / "sandbox" / "README.md").exists()

    # Expiration test
    req2 = client.post(
        "/api/v1/gateway/execute",
        headers=op_headers,
        json={"tool_name": "write_file", "arguments": {"path": "sandbox/tmp.txt", "content": "hi"}},
    )
    assert req2.status_code == 202
    apr2 = req2.json()["approval_id"]

    past = (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat()
    with get_db() as conn:
        conn.execute("UPDATE approval_requests SET expires_at = ? WHERE id = ?", (past, apr2))

    after_exp = client.post(
        "/api/v1/gateway/execute",
        headers=op_headers,
        json={
            "tool_name": "write_file",
            "arguments": {"path": "sandbox/tmp.txt", "content": "hi"},
            "approval_id": apr2,
        },
    )
    assert after_exp.status_code == 403
    assert "expired" in after_exp.json()["reason"].lower()

    # Verify stats endpoint reflects real DB counts
    stats = client.get("/api/v1/audit/stats", headers=admin_headers)
    assert stats.status_code == 200
    data = stats.json()
    assert data["registered_agents"] == 1
    assert data["total_tool_requests"] == 4
    assert data["blocked_requests"] == 2
    assert data["pending_approvals"] == 0
