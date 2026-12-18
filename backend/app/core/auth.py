"""Agent identity, API key hashing, and authentication logic."""

import hashlib
import hmac
import secrets
import sqlite3

from app.config import get_effective_admin_token, is_forbidden_weak_token
from app.core.audit import record_audit_event, utc_now_iso
from app.models import AgentStatus, AgentSummary


API_KEY_PREFIX = "sk-sentinel-"


class AuthenticationError(Exception):
    """Raised when credentials are missing or invalid (HTTP 401)."""


class RevokedAgentError(Exception):
    """Raised when an authenticated agent has been revoked (HTTP 403)."""


def generate_agent_id() -> str:
    """Generate a unique, readable identifier for an AI agent."""
    return f"agt_{secrets.token_hex(6)}"


def generate_api_key() -> str:
    """Generate a cryptographically random API key."""
    return f"{API_KEY_PREFIX}{secrets.token_urlsafe(32)}"


def hash_api_key(raw_key: str) -> str:
    """Return SHA-256 hex digest of an API key. Plaintext keys are never stored."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def extract_key_prefix(raw_key: str) -> str:
    """Return non-secret prefix for admin display."""
    return raw_key[:16]


def verify_admin_token(provided_token: str | None) -> bool:
    """Constant-time verification of the administrator control-plane token."""
    if not provided_token or is_forbidden_weak_token(provided_token):
        return False
    expected = get_effective_admin_token()
    return hmac.compare_digest(provided_token.encode("utf-8"), expected.encode("utf-8"))


def row_to_agent_summary(row: sqlite3.Row) -> AgentSummary:
    """Convert a SQLite agent row into a safe AgentSummary (excluding key hash)."""
    return AgentSummary(
        id=row["id"],
        name=row["name"],
        role=row["role"],
        description=row["description"],
        api_key_prefix=row["api_key_prefix"],
        status=AgentStatus(row["status"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        last_seen_at=row["last_seen_at"],
    )


def authenticate_agent(conn: sqlite3.Connection, raw_key: str | None) -> AgentSummary:
    """Authenticate an agent via API key hash and enforce active status."""
    if not raw_key or not raw_key.startswith(API_KEY_PREFIX):
        record_audit_event(
            conn,
            event_type="AUTH_FAILED",
            decision="DENY",
            reason="Missing or malformed X-Agent-Key header",
        )
        raise AuthenticationError("Missing or invalid agent API key")

    candidate_hash = hash_api_key(raw_key)
    row = conn.execute(
        "SELECT * FROM agents WHERE api_key_hash = ?",
        (candidate_hash,),
    ).fetchone()

    if row is None or not hmac.compare_digest(row["api_key_hash"], candidate_hash):
        record_audit_event(
            conn,
            event_type="AUTH_FAILED",
            decision="DENY",
            reason="Unrecognized agent API key",
            metadata={"key_prefix": extract_key_prefix(raw_key)},
        )
        raise AuthenticationError("Invalid agent API key")

    if row["status"] != AgentStatus.ACTIVE.value:
        record_audit_event(
            conn,
            agent_id=row["id"],
            agent_name=row["name"],
            event_type="AUTH_REVOKED_KEY",
            decision="DENY",
            reason="Attempted authentication using a revoked agent credential",
        )
        raise RevokedAgentError("Agent credentials have been revoked")

    now = utc_now_iso()
    conn.execute(
        "UPDATE agents SET last_seen_at = ? WHERE id = ?",
        (now, row["id"]),
    )
    updated_row = conn.execute("SELECT * FROM agents WHERE id = ?", (row["id"],)).fetchone()
    return row_to_agent_summary(updated_row)
