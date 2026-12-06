"""Structured audit logging helper for SENTINEL OS."""

from datetime import datetime, timezone
import json
import sqlite3
from typing import Any


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def record_audit_event(
    conn: sqlite3.Connection,
    *,
    event_type: str,
    decision: str,
    reason: str,
    agent_id: str | None = None,
    agent_name: str | None = None,
    action: str | None = None,
    resource: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> int:
    """Persist an immutable audit log entry and return its row ID."""
    cursor = conn.execute(
        """
        INSERT INTO audit_logs (
            timestamp, agent_id, agent_name, event_type,
            action, resource, decision, reason, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            utc_now_iso(),
            agent_id,
            agent_name,
            event_type,
            action,
            resource,
            decision,
            reason,
            json.dumps(metadata or {}, separators=(",", ":")),
        ),
    )
    return int(cursor.lastrowid)
