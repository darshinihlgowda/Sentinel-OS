"""Agent-facing gateway endpoints authenticated via X-Agent-Key."""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse

from app.api.deps import get_authenticated_agent
from app.core.approval_manager import get_approval_by_id
from app.core.pep import execute_through_gateway
from app.core.rbac import evaluate_permission, get_agent_permissions
from app.database import get_db
from app.models import (
    AgentSummary,
    ApprovalRequestResponse,
    AuthorizationCheckRequest,
    AuthorizationDecision,
    PermissionRuleResponse,
    ToolExecuteRequest,
    ToolExecuteResponse,
    ToolMetadataResponse,
)
from app.tools.registry import ToolRegistry

router = APIRouter(
    prefix="/api/v1/gateway",
    tags=["Agent Gateway"],
)


@router.get("/whoami", response_model=AgentSummary)
def agent_whoami(agent: AgentSummary = Depends(get_authenticated_agent)) -> AgentSummary:
    """Verify agent API key and return the authenticated agent's identity."""
    return agent


@router.get("/permissions", response_model=list[PermissionRuleResponse])
def my_permissions(
    agent: AgentSummary = Depends(get_authenticated_agent),
) -> list[PermissionRuleResponse]:
    """Return the authenticated agent's own assigned permission rules."""
    with get_db() as conn:
        return get_agent_permissions(conn, agent.id)


@router.post("/authorize", response_model=AuthorizationDecision)
def authorize_action(
    payload: AuthorizationCheckRequest,
    agent: AgentSummary = Depends(get_authenticated_agent),
) -> AuthorizationDecision:
    """Enforce RBAC authorization for an agent's requested action and resource."""
    with get_db() as conn:
        decision = evaluate_permission(
            conn,
            agent,
            payload.action,
            payload.resource,
            write_audit=True,
        )
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=decision.model_dump(),
        )
    return decision


@router.get("/tools", response_model=list[ToolMetadataResponse])
def list_available_tools(
    _: AgentSummary = Depends(get_authenticated_agent),
) -> list[ToolMetadataResponse]:
    """List tools registered in SENTINEL OS (invocation still gated by PEP)."""
    return ToolRegistry.list_metadata()


@router.post(
    "/execute",
    response_model=ToolExecuteResponse,
    responses={
        202: {"model": ToolExecuteResponse, "description": "Paused pending human approval"},
        403: {"model": ToolExecuteResponse, "description": "Denied by security policy"},
    },
)
def execute_tool(
    payload: ToolExecuteRequest,
    agent: AgentSummary = Depends(get_authenticated_agent),
) -> JSONResponse:
    """Route an agent tool request through the PDP and PEP security gateway."""
    with get_db() as conn:
        outcome = execute_through_gateway(conn, agent, payload)

    if outcome.status == "PENDING_APPROVAL":
        http_status = status.HTTP_202_ACCEPTED
    elif outcome.status == "DENIED":
        http_status = status.HTTP_403_FORBIDDEN
    elif outcome.status == "ERROR":
        http_status = status.HTTP_400_BAD_REQUEST
    else:
        http_status = status.HTTP_200_OK

    return JSONResponse(status_code=http_status, content=outcome.model_dump())


@router.get("/approvals/{approval_id}", response_model=ApprovalRequestResponse)
def get_my_approval_status(
    approval_id: str,
    agent: AgentSummary = Depends(get_authenticated_agent),
) -> ApprovalRequestResponse:
    """Allow an agent to check the status of its own approval request."""
    with get_db() as conn:
        approval = get_approval_by_id(conn, approval_id)
    if approval is None or approval.agent_id != agent.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Approval '{approval_id}' not found for this agent",
        )
    return approval
