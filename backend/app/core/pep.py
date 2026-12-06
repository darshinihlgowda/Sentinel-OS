"""Policy Enforcement Point (PEP) for SENTINEL OS.

All protected tool execution MUST pass through `execute_through_gateway`.
"""

import secrets
import sqlite3

from app.core.approval_manager import create_pending_approval, get_approval_by_id
from app.core.audit import record_audit_event, utc_now_iso
from app.core.pdp import evaluate_policy
from app.models import (
    AgentSummary,
    PolicyOutcome,
    ToolExecuteRequest,
    ToolExecuteResponse,
)
from app.tools.registry import ToolRegistry, mint_pep_capability


def _record_tool_request(
    conn: sqlite3.Connection,
    *,
    request_id: str,
    agent: AgentSummary,
    tool_name: str,
    action: str | None,
    resource: str | None,
    risk_level: str,
    decision: str,
    execution_status: str,
    reason: str,
    approval_id: str | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO tool_requests (
            id, agent_id, agent_name, tool_name, action, resource,
            risk_level, decision, execution_status, reason, approval_id, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            request_id,
            agent.id,
            agent.name,
            tool_name,
            action,
            resource,
            risk_level,
            decision,
            execution_status,
            reason,
            approval_id,
            utc_now_iso(),
        ),
    )


def execute_through_gateway(
    conn: sqlite3.Connection,
    agent: AgentSummary,
    request: ToolExecuteRequest,
) -> ToolExecuteResponse:
    """Enforce PDP decision, manage HITL approval pauses, and execute approved tools."""
    request_id = f"req_{secrets.token_hex(6)}"
    decision, validated_args = evaluate_policy(
        conn,
        agent=agent,
        tool_name=request.tool_name,
        raw_arguments=request.arguments,
        approval_id=request.approval_id,
    )

    action_val = decision.action.value if decision.action else None

    if decision.outcome == PolicyOutcome.DENY:
        _record_tool_request(
            conn,
            request_id=request_id,
            agent=agent,
            tool_name=request.tool_name,
            action=action_val,
            resource=decision.resource,
            risk_level=decision.risk_level.value,
            decision=PolicyOutcome.DENY.value,
            execution_status="DENIED",
            reason=decision.reason,
            approval_id=request.approval_id,
        )
        record_audit_event(
            conn,
            agent_id=agent.id,
            agent_name=agent.name,
            event_type="TOOL_DENIED",
            action=action_val,
            resource=decision.resource,
            decision="DENY",
            reason=decision.reason,
            metadata={
                "request_id": request_id,
                "tool_name": request.tool_name,
                "risk_level": decision.risk_level.value,
                "risk_factors": decision.risk_factors,
            },
        )
        return ToolExecuteResponse(
            request_id=request_id,
            status="DENIED",
            decision=PolicyOutcome.DENY,
            risk_level=decision.risk_level,
            tool_name=request.tool_name,
            resource=decision.resource,
            reason=decision.reason,
            approval_id=request.approval_id,
        )

    if decision.outcome == PolicyOutcome.REQUIRE_APPROVAL:
        assert validated_args is not None
        if request.approval_id:
            existing = get_approval_by_id(conn, request.approval_id)
            approval_id = existing.id if existing else request.approval_id
            expires_at = existing.expires_at if existing else None
        else:
            created = create_pending_approval(
                conn,
                agent_id=agent.id,
                agent_name=agent.name,
                tool_name=request.tool_name,
                action=action_val or "write",
                resource=decision.resource or "",
                canonical_args=validated_args.model_dump(),
                risk_level=decision.risk_level,
                reason=decision.reason,
            )
            approval_id = created.id
            expires_at = created.expires_at

        _record_tool_request(
            conn,
            request_id=request_id,
            agent=agent,
            tool_name=request.tool_name,
            action=action_val,
            resource=decision.resource,
            risk_level=decision.risk_level.value,
            decision=PolicyOutcome.REQUIRE_APPROVAL.value,
            execution_status="PENDING_APPROVAL",
            reason=decision.reason,
            approval_id=approval_id,
        )
        record_audit_event(
            conn,
            agent_id=agent.id,
            agent_name=agent.name,
            event_type="APPROVAL_REQUIRED",
            action=action_val,
            resource=decision.resource,
            decision="PENDING",
            reason=decision.reason,
            metadata={
                "request_id": request_id,
                "tool_name": request.tool_name,
                "approval_id": approval_id,
                "risk_level": decision.risk_level.value,
            },
        )
        return ToolExecuteResponse(
            request_id=request_id,
            status="PENDING_APPROVAL",
            decision=PolicyOutcome.REQUIRE_APPROVAL,
            risk_level=decision.risk_level,
            tool_name=request.tool_name,
            resource=decision.resource,
            reason=decision.reason,
            approval_id=approval_id,
            expires_at=expires_at,
        )

    # PolicyOutcome.ALLOW — Mint single-purpose PEP capability and execute tool
    assert validated_args is not None
    capability = mint_pep_capability(request_id, agent.id, request.tool_name)
    try:
        output = ToolRegistry.execute(capability, request.tool_name, validated_args)
    except Exception as exc:
        err_msg = f"Tool execution error: {exc}"
        _record_tool_request(
            conn,
            request_id=request_id,
            agent=agent,
            tool_name=request.tool_name,
            action=action_val,
            resource=decision.resource,
            risk_level=decision.risk_level.value,
            decision=PolicyOutcome.ALLOW.value,
            execution_status="ERROR",
            reason=err_msg,
            approval_id=request.approval_id,
        )
        record_audit_event(
            conn,
            agent_id=agent.id,
            agent_name=agent.name,
            event_type="TOOL_ERROR",
            action=action_val,
            resource=decision.resource,
            decision="ALLOW",
            reason=err_msg,
            metadata={"request_id": request_id, "tool_name": request.tool_name},
        )
        return ToolExecuteResponse(
            request_id=request_id,
            status="ERROR",
            decision=PolicyOutcome.ALLOW,
            risk_level=decision.risk_level,
            tool_name=request.tool_name,
            resource=decision.resource,
            reason=err_msg,
            approval_id=request.approval_id,
        )

    _record_tool_request(
        conn,
        request_id=request_id,
        agent=agent,
        tool_name=request.tool_name,
        action=action_val,
        resource=decision.resource,
        risk_level=decision.risk_level.value,
        decision=PolicyOutcome.ALLOW.value,
        execution_status="EXECUTED",
        reason=decision.reason,
        approval_id=request.approval_id,
    )
    record_audit_event(
        conn,
        agent_id=agent.id,
        agent_name=agent.name,
        event_type="TOOL_EXECUTED",
        action=action_val,
        resource=decision.resource,
        decision="ALLOW",
        reason=decision.reason,
        metadata={
            "request_id": request_id,
            "tool_name": request.tool_name,
            "risk_level": decision.risk_level.value,
            "approval_id": request.approval_id,
        },
    )
    return ToolExecuteResponse(
        request_id=request_id,
        status="EXECUTED",
        decision=PolicyOutcome.ALLOW,
        risk_level=decision.risk_level,
        tool_name=request.tool_name,
        resource=decision.resource,
        reason=decision.reason,
        approval_id=request.approval_id,
        result=output,
    )
