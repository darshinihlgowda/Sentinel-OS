"""FastAPI authentication, rate-limiting, and authorization dependencies."""

from fastapi import Header, HTTPException, Request, status

from app.config import get_settings
from app.core.audit import record_audit_event
from app.core.auth import (
    AuthenticationError,
    RevokedAgentError,
    authenticate_agent,
    extract_key_prefix,
    verify_admin_token,
)
from app.core.rate_limiter import RateLimitExceededError, rate_limiter
from app.database import get_db
from app.models import AgentSummary


def require_admin(
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> None:
    """Enforce administrator control-plane authentication with failed-auth rate limiting."""
    client_ip = request.client.host if request.client else "local"
    if not verify_admin_token(x_admin_token):
        try:
            rate_limiter.check(
                "admin_auth_fail",
                client_ip,
                max(10, get_settings().sentinel_rate_limit_per_minute),
            )
        except RateLimitExceededError as exc:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=str(exc),
                headers={"Retry-After": str(exc.retry_after_seconds)},
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing administrator token",
        )


def get_authenticated_agent(
    request: Request,
    x_agent_key: str | None = Header(default=None, alias="X-Agent-Key"),
) -> AgentSummary:
    """Authenticate an AI agent using its API key, enforce rate limits, and verify ACTIVE status."""
    settings = get_settings()
    client_ip = request.client.host if request.client else "local"
    rate_key = f"{client_ip}:{extract_key_prefix(x_agent_key)}" if x_agent_key else client_ip

    try:
        rate_limiter.check("gateway", rate_key, settings.sentinel_rate_limit_per_minute)
    except RateLimitExceededError as exc:
        with get_db() as conn:
            record_audit_event(
                conn,
                event_type="RATE_LIMIT_EXCEEDED",
                decision="DENY",
                reason=str(exc),
                metadata={"client_ip": client_ip},
            )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc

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
