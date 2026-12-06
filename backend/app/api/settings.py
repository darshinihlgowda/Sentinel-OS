"""Admin endpoints for runtime security policy settings."""

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends

from app.api.deps import require_admin
from app.config import get_settings
from app.core.approval_manager import get_effective_approval_ttl
from app.core.audit import record_audit_event, utc_now_iso
from app.database import get_db
from app.tools.workspace import get_workspace_root


router = APIRouter(
    prefix="/api/v1/settings",
    tags=["Settings"],
    dependencies=[Depends(require_admin)],
)


class SettingsUpdateRequest(BaseModel):
    approval_ttl_seconds: int = Field(..., ge=10, le=86_400)


@router.get("")
def get_security_settings() -> dict:
    """Return active security policy settings and architecture guarantees."""
    settings = get_settings()
    with get_db() as conn:
        ttl = get_effective_approval_ttl(conn)
    return {
        "service": settings.sentinel_app_name,
        "approval_ttl_seconds": ttl,
        "workspace_dir": str(get_workspace_root()),
        "protected_paths": ["protected/*"],
        "api_key_hashing": "SHA-256 + hmac.compare_digest",
        "pep_enforced": True,
        "llm_in_authorization_loop": False,
        "anti_replay_enabled": True,
        "path_traversal_protection": True,
    }


@router.put("")
def update_security_settings(payload: SettingsUpdateRequest) -> dict:
    """Persist updated approval TTL setting and record an audit event."""
    now = utc_now_iso()
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO system_settings (key, value, updated_at)
            VALUES ('approval_ttl_seconds', ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (str(payload.approval_ttl_seconds), now),
        )
        record_audit_event(
            conn,
            event_type="SETTINGS_UPDATED",
            decision="INFO",
            reason=f"Updated approval_ttl_seconds to {payload.approval_ttl_seconds}s",
        )
    return get_security_settings()
