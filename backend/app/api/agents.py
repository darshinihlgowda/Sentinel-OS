"""Admin endpoints for AI agent identity lifecycle management."""

import sqlite3
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import require_admin
from app.core.audit import record_audit_event, utc_now_iso
from app.core.auth import (
    extract_key_prefix,
    generate_agent_id,
    generate_api_key,
    hash_api_key,
    row_to_agent_summary,
)
from app.core.rbac import apply_default_role_permissions, get_agent_permissions
from app.database import get_db
from app.models import (
    AgentCreateRequest,
    AgentKeyRotateResponse,
    AgentRegisterResponse,
    AgentStatus,
    AgentSummary,
)

router = APIRouter(
    prefix="/api/v1/agents",
    tags=["Agent Identity"],
    dependencies=[Depends(require_admin)],
)


def _get_agent_row_or_404(conn: sqlite3.Connection, agent_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM agents WHERE id = ?", (agent_id,)).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent '{agent_id}' not found",
        )
    return row


@router.post("", response_model=AgentRegisterResponse, status_code=status.HTTP_201_CREATED)
def register_agent(payload: AgentCreateRequest) -> AgentRegisterResponse:
    """Register a new AI agent, issue a one-time API key, and apply least-privilege defaults."""
    agent_id = generate_agent_id()
    raw_key = generate_api_key()
    key_hash = hash_api_key(raw_key)
    key_prefix = extract_key_prefix(raw_key)
    now = utc_now_iso()

    with get_db() as conn:
        existing = conn.execute(
            "SELECT id FROM agents WHERE lower(name) = lower(?)",
            (payload.name,),
        ).fetchone()
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"An agent named '{payload.name}' already exists",
            )

        conn.execute(
            """
            INSERT INTO agents (
                id, name, role, description, api_key_hash, api_key_prefix,
                status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                agent_id,
                payload.name,
                payload.role.value,
                payload.description,
                key_hash,
                key_prefix,
                AgentStatus.ACTIVE.value,
                now,
                now,
            ),
        )

        permissions = (
            apply_default_role_permissions(conn, agent_id, payload.role)
            if payload.apply_role_defaults
            else []
        )

        record_audit_event(
            conn,
            agent_id=agent_id,
            agent_name=payload.name,
            event_type="AGENT_REGISTERED",
            decision="INFO",
            reason=f"Registered agent '{payload.name}' with role '{payload.role.value}'",
            metadata={"apply_role_defaults": payload.apply_role_defaults},
        )

        row = _get_agent_row_or_404(conn, agent_id)
        return AgentRegisterResponse(
            agent=row_to_agent_summary(row),
            api_key=raw_key,
            permissions=permissions,
        )


@router.get("", response_model=list[AgentSummary])
def list_agents() -> list[AgentSummary]:
    """List all registered AI agents without exposing secret key hashes."""
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM agents ORDER BY created_at DESC").fetchall()
        return [row_to_agent_summary(r) for r in rows]


@router.get("/{agent_id}", response_model=AgentSummary)
def get_agent(agent_id: str) -> AgentSummary:
    """Retrieve metadata for a specific registered agent."""
    with get_db() as conn:
        row = _get_agent_row_or_404(conn, agent_id)
        return row_to_agent_summary(row)


@router.post("/{agent_id}/revoke", response_model=AgentSummary)
def revoke_agent(agent_id: str) -> AgentSummary:
    """Immediately revoke an agent's credentials."""
    with get_db() as conn:
        row = _get_agent_row_or_404(conn, agent_id)
        now = utc_now_iso()
        conn.execute(
            "UPDATE agents SET status = ?, updated_at = ? WHERE id = ?",
            (AgentStatus.REVOKED.value, now, agent_id),
        )
        record_audit_event(
            conn,
            agent_id=agent_id,
            agent_name=row["name"],
            event_type="AGENT_REVOKED",
            decision="INFO",
            reason=f"Administrator revoked credentials for agent '{row['name']}'",
        )
        updated = _get_agent_row_or_404(conn, agent_id)
        return row_to_agent_summary(updated)


@router.post("/{agent_id}/activate", response_model=AgentSummary)
def activate_agent(agent_id: str) -> AgentSummary:
    """Re-activate a previously revoked agent."""
    with get_db() as conn:
        row = _get_agent_row_or_404(conn, agent_id)
        now = utc_now_iso()
        conn.execute(
            "UPDATE agents SET status = ?, updated_at = ? WHERE id = ?",
            (AgentStatus.ACTIVE.value, now, agent_id),
        )
        record_audit_event(
            conn,
            agent_id=agent_id,
            agent_name=row["name"],
            event_type="AGENT_ACTIVATED",
            decision="INFO",
            reason=f"Administrator re-activated agent '{row['name']}'",
        )
        updated = _get_agent_row_or_404(conn, agent_id)
        return row_to_agent_summary(updated)


@router.post("/{agent_id}/rotate-key", response_model=AgentKeyRotateResponse)
def rotate_agent_key(agent_id: str) -> AgentKeyRotateResponse:
    """Issue a new API key and immediately invalidate the previous key hash."""
    raw_key = generate_api_key()
    key_hash = hash_api_key(raw_key)
    key_prefix = extract_key_prefix(raw_key)
    now = utc_now_iso()

    with get_db() as conn:
        row = _get_agent_row_or_404(conn, agent_id)
        conn.execute(
            """
            UPDATE agents
            SET api_key_hash = ?, api_key_prefix = ?, updated_at = ?
            WHERE id = ?
            """,
            (key_hash, key_prefix, now, agent_id),
        )
        record_audit_event(
            conn,
            agent_id=agent_id,
            agent_name=row["name"],
            event_type="AGENT_KEY_ROTATED",
            decision="INFO",
            reason=f"Rotated API key for agent '{row['name']}'",
            metadata={"new_prefix": key_prefix},
        )
        return AgentKeyRotateResponse(
            agent_id=agent_id,
            api_key_prefix=key_prefix,
            api_key=raw_key,
        )
