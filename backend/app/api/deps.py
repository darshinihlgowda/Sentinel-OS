"""FastAPI authentication and authorization dependencies."""

from fastapi import Header, HTTPException, status

from app.core.auth import (
    AuthenticationError,
    RevokedAgentError,
    authenticate_agent,
    verify_admin_token,
)
from app.database import get_db
from app.models import AgentSummary


def require_admin(
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> None:
    """Enforce administrator control-plane authentication."""
    if not verify_admin_token(x_admin_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing administrator token",
        )


def get_authenticated_agent(
    x_agent_key: str | None = Header(default=None, alias="X-Agent-Key"),
) -> AgentSummary:
    """Authenticate an AI agent using its API key and verify ACTIVE status."""
    auth_error: str | None = None
    revoked_error: str | None = None

    # Exit the DB context cleanly before raising HTTPException so failed-auth audit logs commit.
    with get_db() as conn:
        try:
            return authenticate_agent(conn, x_agent_key)
        except AuthenticationError as exc:
            auth_error = str(exc)
        except RevokedAgentError as exc:
            revoked_error = str(exc)

    if auth_error is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=auth_error,
        )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=revoked_error or "Agent credentials have been revoked",
    )
