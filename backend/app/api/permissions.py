"""Admin endpoints for RBAC role templates and per-agent permission management."""

import sqlite3
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import require_admin
from app.core.audit import record_audit_event, utc_now_iso
from app.core.auth import row_to_agent_summary
from app.core.rbac import (
    apply_default_role_permissions,
    evaluate_permission,
    get_agent_permissions,
    list_role_templates,
    replace_agent_permissions,
)
from app.database import get_db
from app.models import (
    AgentPermissionsReplaceRequest,
    AgentRole,
    AuthorizationCheckRequest,
    AuthorizationDecision,
    PermissionRuleResponse,
    RoleTemplateResponse,
)

router = APIRouter(
    prefix="/api/v1/permissions",
    tags=["Permissions & RBAC"],
    dependencies=[Depends(require_admin)],
)


def _require_agent(conn: sqlite3.Connection, agent_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM agents WHERE id = ?", (agent_id,)).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent '{agent_id}' not found",
        )
    return row


@router.get("/roles", response_model=list[RoleTemplateResponse])
def get_role_templates() -> list[RoleTemplateResponse]:
    """List predefined least-privilege RBAC role templates."""
    return list_role_templates()


@router.get("/agents/{agent_id}", response_model=list[PermissionRuleResponse])
def read_agent_permissions(agent_id: str) -> list[PermissionRuleResponse]:
    """List all permission rules currently assigned to an agent."""
    with get_db() as conn:
        _require_agent(conn, agent_id)
        return get_agent_permissions(conn, agent_id)


@router.put("/agents/{agent_id}", response_model=list[PermissionRuleResponse])
def update_agent_permissions(
    agent_id: str, payload: AgentPermissionsReplaceRequest
) -> list[PermissionRuleResponse]:
    """Replace an agent's permission ruleset."""
    with get_db() as conn:
        row = _require_agent(conn, agent_id)
        updated = replace_agent_permissions(conn, agent_id, payload.rules)
        record_audit_event(
            conn,
            agent_id=agent_id,
            agent_name=row["name"],
            event_type="PERMISSION_UPDATED",
            decision="INFO",
            reason=f"Updated {len(updated)} permission rule(s) for agent '{row['name']}'",
        )
        return updated


@router.post("/agents/{agent_id}/apply-role/{role}", response_model=list[PermissionRuleResponse])
def reset_agent_to_role(agent_id: str, role: AgentRole) -> list[PermissionRuleResponse]:
    """Update an agent's role and apply that role's default least-privilege permissions."""
    with get_db() as conn:
        row = _require_agent(conn, agent_id)
        conn.execute(
            "UPDATE agents SET role = ?, updated_at = ? WHERE id = ?",
            (role.value, utc_now_iso(), agent_id),
        )
        rules = apply_default_role_permissions(conn, agent_id, role)
        record_audit_event(
            conn,
            agent_id=agent_id,
            agent_name=row["name"],
            event_type="ROLE_APPLIED",
            decision="INFO",
            reason=f"Applied role '{role.value}' defaults to agent '{row['name']}'",
        )
        return rules


@router.post("/agents/{agent_id}/evaluate", response_model=AuthorizationDecision)
def evaluate_agent_permission(
    agent_id: str, payload: AuthorizationCheckRequest
) -> AuthorizationDecision:
    """Dry-run permission check for an agent without executing any tool."""
    with get_db() as conn:
        row = _require_agent(conn, agent_id)
        agent = row_to_agent_summary(row)
        return evaluate_permission(
            conn,
            agent,
            payload.action,
            payload.resource,
            write_audit=False,
        )
