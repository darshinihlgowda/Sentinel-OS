"""Official Model Context Protocol (MCP) interoperability server for SENTINEL OS.

Every MCP tool call is authenticated with an agent API key and routed through
the exact same PDP + PEP security gateway as HTTP agent requests.
"""

import os
from typing import Any

from mcp.server.fastmcp import FastMCP

from app.core.approval_manager import get_approval_by_id
from app.core.auth import AuthenticationError, RevokedAgentError, authenticate_agent
from app.core.pep import execute_through_gateway
from app.database import get_db, init_db
from app.models import ToolExecuteRequest
from app.tools.workspace import init_workspace


mcp = FastMCP("SENTINEL OS")


def _authenticate_for_mcp(agent_api_key: str | None):
    raw_key = agent_api_key or os.getenv("SENTINEL_AGENT_KEY")
    auth_error: str | None = None
    revoked_error: str | None = None

    with get_db() as conn:
        try:
            return authenticate_agent(conn, raw_key)
        except AuthenticationError as exc:
            auth_error = str(exc)
        except RevokedAgentError as exc:
            revoked_error = str(exc)

    if auth_error is not None:
        return {"status": "DENIED", "decision": "DENY", "reason": auth_error, "http_status": 401}
    return {
        "status": "DENIED",
        "decision": "DENY",
        "reason": revoked_error or "Agent credentials have been revoked",
        "http_status": 403,
    }


def invoke_gated_tool(
    *,
    tool_name: str,
    arguments: dict[str, Any],
    agent_api_key: str | None = None,
    approval_id: str | None = None,
) -> dict[str, Any]:
    """Authenticate the MCP caller and enforce execution through SENTINEL OS PEP."""
    auth_result = _authenticate_for_mcp(agent_api_key)
    if isinstance(auth_result, dict):
        return auth_result

    with get_db() as conn:
        outcome = execute_through_gateway(
            conn,
            auth_result,
            ToolExecuteRequest(
                tool_name=tool_name,
                arguments=arguments,
                approval_id=approval_id,
            ),
        )
    return outcome.model_dump()


@mcp.tool()
def sentinel_list_files(directory: str = "public", agent_api_key: str | None = None) -> dict[str, Any]:
    """List files inside an authorized SENTINEL OS workspace directory."""
    return invoke_gated_tool(
        tool_name="list_files",
        arguments={"directory": directory},
        agent_api_key=agent_api_key,
    )


@mcp.tool()
def sentinel_read_file(path: str, agent_api_key: str | None = None) -> dict[str, Any]:
    """Read a text file from an authorized workspace path via SENTINEL OS PEP."""
    return invoke_gated_tool(
        tool_name="read_file",
        arguments={"path": path},
        agent_api_key=agent_api_key,
    )


@mcp.tool()
def sentinel_write_file(
    path: str,
    content: str,
    approval_id: str | None = None,
    agent_api_key: str | None = None,
) -> dict[str, Any]:
    """Write a file inside an authorized sandbox path (requires HITL approval)."""
    return invoke_gated_tool(
        tool_name="write_file",
        arguments={"path": path, "content": content},
        approval_id=approval_id,
        agent_api_key=agent_api_key,
    )


@mcp.tool()
def sentinel_delete_file(
    path: str,
    approval_id: str | None = None,
    agent_api_key: str | None = None,
) -> dict[str, Any]:
    """Delete a file inside an authorized sandbox path (high risk, requires HITL approval)."""
    return invoke_gated_tool(
        tool_name="delete_file",
        arguments={"path": path},
        approval_id=approval_id,
        agent_api_key=agent_api_key,
    )


@mcp.tool()
def sentinel_calculate(expression: str, agent_api_key: str | None = None) -> dict[str, Any]:
    """Evaluate a pure arithmetic expression using SENTINEL OS's AST-whitelisted calculator."""
    return invoke_gated_tool(
        tool_name="calculate",
        arguments={"expression": expression},
        agent_api_key=agent_api_key,
    )


@mcp.tool()
def sentinel_check_approval(approval_id: str, agent_api_key: str | None = None) -> dict[str, Any]:
    """Check the status of an agent's own Human-in-the-Loop approval request."""
    auth_result = _authenticate_for_mcp(agent_api_key)
    if isinstance(auth_result, dict):
        return auth_result

    with get_db() as conn:
        approval = get_approval_by_id(conn, approval_id)
    if approval is None or approval.agent_id != auth_result.id:
        return {"status": "NOT_FOUND", "reason": f"Approval '{approval_id}' not found for this agent"}
    return approval.model_dump()


def main() -> None:
    init_db()
    init_workspace()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
