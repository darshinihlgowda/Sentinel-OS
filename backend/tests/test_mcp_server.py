"""Tests for the Official MCP Python SDK interoperability layer."""

from pathlib import Path
from fastapi.testclient import TestClient

from app.config import get_settings
from app.mcp_server import (
    mcp,
    sentinel_calculate,
    sentinel_check_approval,
    sentinel_delete_file,
    sentinel_read_file,
    sentinel_write_file,
)


def _register(client: TestClient, admin_headers: dict[str, str], name: str, role: str) -> dict:
    resp = client.post(
        "/api/v1/agents",
        headers=admin_headers,
        json={"name": name, "role": role, "apply_role_defaults": True},
    )
    assert resp.status_code == 201
    return resp.json()


def test_mcp_server_registers_all_sentinel_tools() -> None:
    """FastMCP server must expose all 6 gated SENTINEL OS tools."""
    tool_names = set(mcp._tool_manager._tools.keys())
    assert {
        "sentinel_list_files",
        "sentinel_read_file",
        "sentinel_write_file",
        "sentinel_delete_file",
        "sentinel_calculate",
        "sentinel_check_approval",
    }.issubset(tool_names)


def test_mcp_enforces_auth_rbac_traversal_and_hitl_via_pep(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """MCP tool calls must authenticate, enforce RBAC/risk, and require HITL identically to HTTP."""
    workspace = Path(get_settings().sentinel_workspace_dir)

    # 1. Invalid key rejected
    bad_auth = sentinel_read_file(path="public/q4_report.md", agent_api_key="sk-sentinel-invalid")
    assert bad_auth["decision"] == "DENY"
    assert bad_auth["http_status"] == 401

    # 2. Research Agent authorized read & calc over MCP
    researcher = _register(client, admin_headers, "MCP Research Agent", "researcher")
    r_key = researcher["api_key"]

    ok_read = sentinel_read_file(path="public/q4_report.md", agent_api_key=r_key)
    assert ok_read["status"] == "EXECUTED"
    assert "Q4 Autonomous Operations Report" in ok_read["result"]["content"]

    ok_calc = sentinel_calculate(expression="7 * 6", agent_api_key=r_key)
    assert ok_calc["status"] == "EXECUTED"
    assert ok_calc["result"]["result"] == 42

    # 3. Protected delete & path traversal blocked over MCP
    bad_del = sentinel_delete_file(path="protected/prod_config.json", agent_api_key=r_key)
    assert bad_del["decision"] == "DENY"
    assert (workspace / "protected" / "prod_config.json").exists()

    bad_trav = sentinel_read_file(path="public/../protected/secrets.env", agent_api_key=r_key)
    assert bad_trav["decision"] == "DENY"

    # 4. Coding Agent HITL write flow over MCP
    coder = _register(client, admin_headers, "MCP Coding Agent", "developer")
    c_key = coder["api_key"]

    paused = sentinel_write_file(
        path="sandbox/mcp_output.txt",
        content="written via MCP after HITL",
        agent_api_key=c_key,
    )
    assert paused["status"] == "PENDING_APPROVAL"
    apr_id = paused["approval_id"]

    status_before = sentinel_check_approval(approval_id=apr_id, agent_api_key=c_key)
    assert status_before["status"] == "PENDING"

    # Admin approves through control plane
    assert (
        client.post(f"/api/v1/approvals/{apr_id}/approve", headers=admin_headers).status_code == 200
    )

    executed = sentinel_write_file(
        path="sandbox/mcp_output.txt",
        content="written via MCP after HITL",
        approval_id=apr_id,
        agent_api_key=c_key,
    )
    assert executed["status"] == "EXECUTED"
    assert (workspace / "sandbox" / "mcp_output.txt").read_text(encoding="utf-8") == "written via MCP after HITL"
