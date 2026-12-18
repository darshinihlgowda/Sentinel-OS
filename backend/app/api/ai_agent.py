"""Admin endpoints for running real LLM-powered AI agents through SENTINEL OS."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.api.deps import require_admin
from app.config import get_settings
from app.core.ai_agent import get_agent_run, list_agent_runs, resume_agent_run, run_agent_task
from app.core.audit import record_audit_event, utc_now_iso
from app.core.auth import (
    extract_key_prefix,
    generate_agent_id,
    generate_api_key,
    hash_api_key,
    row_to_agent_summary,
)
from app.core.rate_limiter import RateLimitExceededError, rate_limiter
from app.core.rbac import apply_default_role_permissions, replace_agent_permissions
from app.database import get_db
from app.models import (
    AgentRole,
    AgentRunResponse,
    AgentStatus,
    AgentTaskRequest,
    PermissionRuleInput,
)

router = APIRouter(
    prefix="/api/v1/ai",
    tags=["Autonomous AI Agent"],
    dependencies=[Depends(require_admin)],
)


@router.get("/status")
def get_ai_status() -> dict:
    """Report LLM provider readiness without exposing any API key."""
    settings = get_settings()
    configured = bool(settings.resolved_gemini_key())
    with get_db() as conn:
        count = int(conn.execute("SELECT COUNT(*) FROM agent_runs").fetchone()[0])
    return {
        "provider": "gemini",
        "model": settings.sentinel_llm_model,
        "api_key_configured": configured,
        "total_runs": count,
        "gateway_enforced": True,
    }


@router.post("/bootstrap-demo")
def bootstrap_demo_agents() -> dict:
    """
    Idempotently provision the 3 demonstration agents (Research Agent, Report Assistant, Coding Agent)
    with distinct least-privilege policies for Scenarios A, B, and C.
    """
    specs = [
        {
            "name": "Research Agent",
            "role": AgentRole.RESEARCHER,
            "description": "Read-only analyst restricted to public/* documents and safe calculator.",
            "rules": None,
        },
        {
            "name": "Report Assistant",
            "role": AgentRole.DEVELOPER,
            "description": "Reads public reports and writes pre-authorized summaries inside sandbox/summaries/*.",
            "rules": [
                PermissionRuleInput(resource_pattern="public/*", can_read=True),
                PermissionRuleInput(
                    resource_pattern="sandbox/summaries/*",
                    can_read=True,
                    can_write=True,
                    require_approval=False,
                ),
                PermissionRuleInput(resource_pattern="sandbox/*", can_read=True, can_write=True),
                PermissionRuleInput(resource_pattern="tool:calculate", can_read=True),
            ],
        },
        {
            "name": "Coding Agent",
            "role": AgentRole.DEVELOPER,
            "description": "Developer agent whose file writes pause for Human-in-the-Loop approval.",
            "rules": None,
        },
    ]

    created_or_existing = []
    with get_db() as conn:
        for spec in specs:
            row = conn.execute(
                "SELECT * FROM agents WHERE lower(name) = lower(?)",
                (spec["name"],),
            ).fetchone()
            if row is None:
                agent_id = generate_agent_id()
                raw_key = generate_api_key()
                now = utc_now_iso()
                conn.execute(
                    """
                    INSERT INTO agents (
                        id, name, role, description, api_key_hash, api_key_prefix,
                        status, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
                    """,
                    (
                        agent_id,
                        spec["name"],
                        spec["role"].value,
                        spec["description"],
                        hash_api_key(raw_key),
                        extract_key_prefix(raw_key),
                        now,
                        now,
                    ),
                )
                if spec["rules"] is not None:
                    replace_agent_permissions(conn, agent_id, spec["rules"])
                else:
                    apply_default_role_permissions(conn, agent_id, spec["role"])
                record_audit_event(
                    conn,
                    agent_id=agent_id,
                    agent_name=spec["name"],
                    event_type="AGENT_REGISTERED",
                    decision="INFO",
                    reason=f"Bootstrapped demo agent '{spec['name']}'",
                )
                row = conn.execute("SELECT * FROM agents WHERE id = ?", (agent_id,)).fetchone()
            created_or_existing.append(row_to_agent_summary(row))

    return {"agents": [a.model_dump() for a in created_or_existing]}


@router.post("/run", response_model=AgentRunResponse)
def execute_natural_language_task(
    payload: AgentTaskRequest,
    request: Request,
) -> AgentRunResponse:
    """Run an autonomous LLM agent on a natural-language task mediated by SENTINEL OS PEP."""
    settings = get_settings()
    client_ip = request.client.host if request.client else "local"
    try:
        rate_limiter.check("ai_run", f"{client_ip}:{payload.agent_id}", settings.sentinel_rate_limit_per_minute)
    except RateLimitExceededError as exc:
        with get_db() as conn:
            record_audit_event(
                conn,
                agent_id=payload.agent_id,
                event_type="RATE_LIMIT_EXCEEDED",
                decision="DENY",
                reason=str(exc),
            )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc

    with get_db() as conn:
        row = conn.execute("SELECT * FROM agents WHERE id = ?", (payload.agent_id,)).fetchone()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent '{payload.agent_id}' not found",
            )
        agent = row_to_agent_summary(row)
        if agent.status != AgentStatus.ACTIVE:
            record_audit_event(
                conn,
                agent_id=agent.id,
                agent_name=agent.name,
                event_type="AUTH_REVOKED_KEY",
                decision="DENY",
                reason=f"Blocked AI task execution: agent '{agent.name}' is REVOKED",
            )
            agent_revoked = True
        else:
            agent_revoked = False

    if agent_revoked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Agent '{agent.name}' is REVOKED and cannot execute tasks",
        )

    with get_db() as conn:
        result = run_agent_task(conn, agent=agent, task=payload.task)

    if result.error_code == "LLM_NOT_CONFIGURED":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=result.final_response,
        )
    return result


@router.post("/runs/{run_id}/resume", response_model=AgentRunResponse)
def resume_paused_task(run_id: str) -> AgentRunResponse:
    """Resume a paused PENDING_APPROVAL agent run after human review."""
    with get_db() as conn:
        res = resume_agent_run(conn, run_id=run_id)
    if res is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent run '{run_id}' not found",
        )
    if res.error_code == "LLM_NOT_CONFIGURED":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=res.final_response,
        )
    return res


@router.get("/runs", response_model=list[AgentRunResponse])
def get_recent_runs(limit: int = Query(default=25, ge=1, le=100)) -> list[AgentRunResponse]:
    with get_db() as conn:
        return list_agent_runs(conn, limit=limit)


@router.get("/runs/{run_id}", response_model=AgentRunResponse)
def read_single_run(run_id: str) -> AgentRunResponse:
    with get_db() as conn:
        run = get_agent_run(conn, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent run '{run_id}' not found",
        )
    return run
