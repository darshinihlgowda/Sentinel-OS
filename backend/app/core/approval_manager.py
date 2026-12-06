"""Human-in-the-Loop (HITL) Approval Manager with expiration and anti-replay protection."""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import secrets
import sqlite3

from app.config import get_settings
from app.core.audit import record_audit_event, utc_now_iso
from app.models import (
    ApprovalRequestResponse,
    ApprovalStatus,
    PolicyOutcome,
    RiskLevel,
)


def compute_action_hash(agent_id: str, tool_name: str, canonical_args: dict) -> str:
    """Cryptographically bind an approval to exact (agent_id, tool_name, arguments)."""
    serialized = json.dumps(
        {
            "agent_id": agent_id,
            "tool_name": tool_name,
            "arguments": canonical_args,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _row_to_approval(row: sqlite3.Row) -> ApprovalRequestResponse:
    return ApprovalRequestResponse(
        id=row["id"],
        agent_id=row["agent_id"],
        agent_name=row["agent_name"],
        tool_name=row["tool_name"],
        action=row["action"],
        resource=row["resource"],
        arguments_json=row["arguments_json"],
        action_hash=row["action_hash"],
        risk_level=RiskLevel(row["risk_level"]),
        reason=row["reason"],
        status=ApprovalStatus(row["status"]),
        admin_note=row["admin_note"],
        created_at=row["created_at"],
        expires_at=row["expires_at"],
        decided_at=row["decided_at"],
        consumed_at=row["consumed_at"],
    )


def expire_stale_approvals(conn: sqlite3.Connection) -> int:
    """Mark any PENDING or unconsumed APPROVED requests past expires_at as EXPIRED."""
    now = utc_now_iso()
    cursor = conn.execute(
        """
        UPDATE approval_requests
        SET status = 'EXPIRED'
        WHERE status IN ('PENDING', 'APPROVED') AND expires_at <= ?
        """,
        (now,),
    )
    return cursor.rowcount


def get_effective_approval_ttl(conn: sqlite3.Connection) -> int:
    """Read approval TTL from system_settings if configured, else app settings."""
    row = conn.execute(
        "SELECT value FROM system_settings WHERE key = 'approval_ttl_seconds'"
    ).fetchone()
    if row is not None:
        try:
            return max(5, int(row["value"]))
        except ValueError:
            pass
    return max(1, get_settings().sentinel_approval_ttl_seconds)


def create_pending_approval(
    conn: sqlite3.Connection,
    *,
    agent_id: str,
    agent_name: str,
    tool_name: str,
    action: str,
    resource: str,
    canonical_args: dict,
    risk_level: RiskLevel,
    reason: str,
) -> ApprovalRequestResponse:
    """Create a new PENDING approval request with bounded TTL and action hash."""
    approval_id = f"apr_{secrets.token_hex(6)}"
    now_dt = datetime.now(timezone.utc)
    ttl = get_effective_approval_ttl(conn)
    expires_dt = now_dt + timedelta(seconds=ttl)

    action_hash = compute_action_hash(agent_id, tool_name, canonical_args)
    args_json = json.dumps(canonical_args, sort_keys=True, separators=(",", ":"))

    conn.execute(
        """
        INSERT INTO approval_requests (
            id, agent_id, agent_name, tool_name, action, resource,
            arguments_json, action_hash, risk_level, reason, status,
            admin_note, created_at, expires_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', '', ?, ?)
        """,
        (
            approval_id,
            agent_id,
            agent_name,
            tool_name,
            action,
            resource,
            args_json,
            action_hash,
            risk_level.value,
            reason,
            now_dt.isoformat(),
            expires_dt.isoformat(),
        ),
    )
    row = conn.execute("SELECT * FROM approval_requests WHERE id = ?", (approval_id,)).fetchone()
    return _row_to_approval(row)


def get_approval_by_id(
    conn: sqlite3.Connection, approval_id: str
) -> ApprovalRequestResponse | None:
    """Fetch a single approval after refreshing expired statuses."""
    expire_stale_approvals(conn)
    row = conn.execute("SELECT * FROM approval_requests WHERE id = ?", (approval_id,)).fetchone()
    return _row_to_approval(row) if row is not None else None


def list_approvals(
    conn: sqlite3.Connection, status_filter: str | None = None
) -> list[ApprovalRequestResponse]:
    """List approval requests with automatic expiry synchronization."""
    expire_stale_approvals(conn)
    if status_filter:
        rows = conn.execute(
            "SELECT * FROM approval_requests WHERE status = ? ORDER BY created_at DESC",
            (status_filter.upper(),),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM approval_requests ORDER BY created_at DESC"
        ).fetchall()
    return [_row_to_approval(r) for r in rows]


def admin_decide_approval(
    conn: sqlite3.Connection,
    *,
    approval_id: str,
    approve: bool,
    note: str = "",
) -> tuple[ApprovalRequestResponse | None, str | None]:
    """
    Approve or reject a PENDING approval request.
    Returns (updated_approval, error_message).
    """
    expire_stale_approvals(conn)
    row = conn.execute("SELECT * FROM approval_requests WHERE id = ?", (approval_id,)).fetchone()
    if row is None:
        return None, f"Approval request '{approval_id}' not found"

    if row["status"] != ApprovalStatus.PENDING.value:
        return (
            _row_to_approval(row),
            f"Approval '{approval_id}' cannot be modified because status is '{row['status']}'",
        )

    new_status = ApprovalStatus.APPROVED.value if approve else ApprovalStatus.REJECTED.value
    now = utc_now_iso()
    conn.execute(
        """
        UPDATE approval_requests
        SET status = ?, admin_note = ?, decided_at = ?
        WHERE id = ? AND status = 'PENDING'
        """,
        (new_status, note, now, approval_id),
    )

    record_audit_event(
        conn,
        agent_id=row["agent_id"],
        agent_name=row["agent_name"],
        event_type="APPROVAL_GRANTED" if approve else "APPROVAL_REJECTED",
        action=row["action"],
        resource=row["resource"],
        decision="ALLOW" if approve else "DENY",
        reason=(
            f"Administrator {'approved' if approve else 'rejected'} "
            f"{row['tool_name']} on '{row['resource']}'"
            + (f" ({note})" if note else "")
        ),
        metadata={"approval_id": approval_id},
    )

    updated = conn.execute("SELECT * FROM approval_requests WHERE id = ?", (approval_id,)).fetchone()
    return _row_to_approval(updated), None


def verify_and_consume_approval(
    conn: sqlite3.Connection,
    *,
    approval_id: str,
    agent_id: str,
    tool_name: str,
    canonical_args: dict,
) -> tuple[PolicyOutcome, str]:
    """
    Validate an approval token for the exact agent and arguments, check TTL,
    and atomically consume it so it can never be replayed.
    """
    expire_stale_approvals(conn)
    row = conn.execute("SELECT * FROM approval_requests WHERE id = ?", (approval_id,)).fetchone()
    if row is None:
        return PolicyOutcome.DENY, f"Approval '{approval_id}' does not exist"

    if row["agent_id"] != agent_id:
        return PolicyOutcome.DENY, "Approval token belongs to a different agent"

    expected_hash = compute_action_hash(agent_id, tool_name, canonical_args)
    if row["action_hash"] != expected_hash:
        return (
            PolicyOutcome.DENY,
            "Approval action mismatch: tool name or arguments differ from approved request",
        )

    current_status = row["status"]
    if current_status == ApprovalStatus.CONSUMED.value:
        return (
            PolicyOutcome.DENY,
            "Approval replay blocked: this approval has already been consumed",
        )
    if current_status == ApprovalStatus.EXPIRED.value:
        return PolicyOutcome.DENY, "Approval request has expired"
    if current_status == ApprovalStatus.REJECTED.value:
        return PolicyOutcome.DENY, "Approval request was rejected by administrator"
    if current_status == ApprovalStatus.PENDING.value:
        return (
            PolicyOutcome.REQUIRE_APPROVAL,
            "Approval request is still pending administrator review",
        )

    # Atomic single-use consumption
    now = utc_now_iso()
    cursor = conn.execute(
        """
        UPDATE approval_requests
        SET status = 'CONSUMED', consumed_at = ?
        WHERE id = ? AND status = 'APPROVED'
        """,
        (now, approval_id),
    )
    if cursor.rowcount != 1:
        return PolicyOutcome.DENY, "Approval replay blocked during concurrent consumption"

    return PolicyOutcome.ALLOW, f"Human approval '{approval_id}' verified and consumed (single-use)"
