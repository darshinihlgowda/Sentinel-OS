"""SQLite persistence layer and append-only audit triggers for SENTINEL OS."""

from contextlib import contextmanager
import sqlite3
from typing import Iterator

from app.config import get_settings


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS agents (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    api_key_hash TEXT NOT NULL,
    api_key_prefix TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'REVOKED')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    last_seen_at TEXT
);

CREATE TABLE IF NOT EXISTS agent_permissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id TEXT NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    resource_pattern TEXT NOT NULL,
    can_read INTEGER NOT NULL DEFAULT 0 CHECK (can_read IN (0, 1)),
    can_write INTEGER NOT NULL DEFAULT 0 CHECK (can_write IN (0, 1)),
    can_delete INTEGER NOT NULL DEFAULT 0 CHECK (can_delete IN (0, 1)),
    require_approval INTEGER DEFAULT NULL CHECK (require_approval IS NULL OR require_approval IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(agent_id, resource_pattern)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    seq INTEGER NOT NULL,
    timestamp TEXT NOT NULL,
    agent_id TEXT,
    agent_name TEXT,
    event_type TEXT NOT NULL,
    action TEXT,
    resource TEXT,
    decision TEXT NOT NULL CHECK (decision IN ('ALLOW', 'DENY', 'PENDING', 'INFO')),
    reason TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    prev_hash TEXT NOT NULL,
    entry_hash TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS prevent_audit_update
BEFORE UPDATE ON audit_logs
BEGIN
    SELECT RAISE(ABORT, 'Audit logs are append-only: UPDATE is forbidden');
END;

CREATE TRIGGER IF NOT EXISTS prevent_audit_delete
BEFORE DELETE ON audit_logs
BEGIN
    SELECT RAISE(ABORT, 'Audit logs are append-only: DELETE is forbidden');
END;

CREATE TABLE IF NOT EXISTS approval_requests (
    id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    agent_name TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    action TEXT NOT NULL,
    resource TEXT NOT NULL,
    arguments_json TEXT NOT NULL,
    action_hash TEXT NOT NULL,
    risk_level TEXT NOT NULL CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH')),
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'EXPIRED', 'CONSUMED')),
    admin_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    decided_at TEXT,
    consumed_at TEXT
);

CREATE TABLE IF NOT EXISTS tool_requests (
    id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    agent_name TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    action TEXT,
    resource TEXT,
    risk_level TEXT NOT NULL CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH')),
    decision TEXT NOT NULL CHECK (decision IN ('ALLOW', 'DENY', 'REQUIRE_APPROVAL')),
    execution_status TEXT NOT NULL CHECK (execution_status IN ('EXECUTED', 'DENIED', 'PENDING_APPROVAL', 'ERROR')),
    reason TEXT NOT NULL,
    approval_id TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS agent_runs (
    id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    agent_name TEXT NOT NULL,
    task TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('RUNNING', 'COMPLETED', 'PENDING_APPROVAL', 'DENIED', 'FAILED')),
    final_response TEXT NOT NULL DEFAULT '',
    reasoning_summary TEXT NOT NULL DEFAULT '',
    steps_json TEXT NOT NULL DEFAULT '[]',
    pending_approval_id TEXT,
    pending_call_json TEXT,
    messages_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS system_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_agents_api_key_hash ON agents(api_key_hash);
CREATE INDEX IF NOT EXISTS idx_permissions_agent ON agent_permissions(agent_id);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_logs(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_audit_seq ON audit_logs(seq);
CREATE INDEX IF NOT EXISTS idx_audit_agent ON audit_logs(agent_id);
CREATE INDEX IF NOT EXISTS idx_approvals_status ON approval_requests(status, expires_at);
CREATE INDEX IF NOT EXISTS idx_approvals_agent ON approval_requests(agent_id);
CREATE INDEX IF NOT EXISTS idx_tool_requests_created ON tool_requests(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_runs_created ON agent_runs(created_at DESC);
"""


def _migrate_existing_schema(conn: sqlite3.Connection) -> None:
    """Upgrade legacy tables from v0.1 without silently destroying existing data."""
    perm_cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(agent_permissions)").fetchall()
    }
    if perm_cols and "require_approval" not in perm_cols:
        conn.execute(
            "ALTER TABLE agent_permissions ADD COLUMN require_approval INTEGER DEFAULT NULL"
        )

    audit_cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(audit_logs)").fetchall()
    }
    if audit_cols and "entry_hash" not in audit_cols:
        # Preserve legacy audit rows by rebuilding into the hash-chained schema
        legacy_rows = conn.execute("SELECT * FROM audit_logs ORDER BY id ASC").fetchall()
        conn.execute("DROP TABLE audit_logs")
        conn.executescript(SCHEMA_SQL)
        from app.core.audit import compute_entry_hash, write_external_checkpoint

        prev_hash = "0" * 64
        for idx, row in enumerate(legacy_rows, start=1):
            entry_hash = compute_entry_hash(
                seq=idx,
                timestamp=row["timestamp"],
                agent_id=row["agent_id"],
                agent_name=row["agent_name"],
                event_type=row["event_type"],
                action=row["action"],
                resource=row["resource"],
                decision=row["decision"],
                reason=row["reason"],
                metadata_json=row["metadata_json"],
                prev_hash=prev_hash,
            )
            conn.execute(
                """
                INSERT INTO audit_logs (
                    id, seq, timestamp, agent_id, agent_name, event_type,
                    action, resource, decision, reason, metadata_json, prev_hash, entry_hash
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["id"],
                    idx,
                    row["timestamp"],
                    row["agent_id"],
                    row["agent_name"],
                    row["event_type"],
                    row["action"],
                    row["resource"],
                    row["decision"],
                    row["reason"],
                    row["metadata_json"],
                    prev_hash,
                    entry_hash,
                ),
            )
            write_external_checkpoint(seq=idx, entry_hash=entry_hash, timestamp=row["timestamp"])
            prev_hash = entry_hash


def _connect(db_path: str | None = None) -> sqlite3.Connection:
    resolved_path = db_path or get_settings().sentinel_db_path
    conn = sqlite3.connect(resolved_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def get_db(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    """Yield an auto-committing/rolling-back SQLite connection."""
    conn = _connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | None = None) -> None:
    """Create all database tables, triggers, and indexes if they do not exist."""
    with get_db(db_path) as conn:
        _migrate_existing_schema(conn)
        conn.executescript(SCHEMA_SQL)
