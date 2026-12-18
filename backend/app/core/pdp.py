"""Policy Decision Point (PDP) for SENTINEL OS.

Evaluates identity permissions, strict argument schemas, deterministic risk,
and human approvals without ever executing a tool directly.
"""

import sqlite3
from typing import Any

from app.core.approval_manager import verify_and_consume_approval
from app.core.rbac import evaluate_permission
from app.core.risk_engine import assess_risk
from app.models import (
    AgentSummary,
    PolicyDecision,
    PolicyOutcome,
    RiskLevel,
)
from app.tools.registry import StrictBaseArgs, ToolRegistry


def evaluate_policy(
    conn: sqlite3.Connection,
    agent: AgentSummary,
    tool_name: str,
    raw_arguments: dict[str, Any],
    approval_id: str | None = None,
) -> tuple[PolicyDecision, StrictBaseArgs | None]:
    """Return a deterministic ALLOW / DENY / REQUIRE_APPROVAL decision."""
    spec = ToolRegistry.get_spec(tool_name)
    if spec is None:
        return (
            PolicyDecision(
                outcome=PolicyOutcome.DENY,
                agent_id=agent.id,
                agent_name=agent.name,
                tool_name=tool_name,
                risk_level=RiskLevel.HIGH,
                reason=f"Unknown or unregistered tool '{tool_name}'",
                risk_factors=["UNKNOWN_TOOL"],
            ),
            None,
        )

    try:
        validated_args = ToolRegistry.validate_args(spec, raw_arguments)
    except ValueError as exc:
        return (
            PolicyDecision(
                outcome=PolicyOutcome.DENY,
                agent_id=agent.id,
                agent_name=agent.name,
                tool_name=tool_name,
                action=spec.required_action,
                risk_level=RiskLevel.HIGH,
                reason=str(exc),
                risk_factors=["INVALID_TOOL_ARGUMENTS"],
            ),
            None,
        )

    resource = spec.resource_extractor(validated_args)
    rbac_decision = evaluate_permission(
        conn,
        agent,
        spec.required_action,
        resource,
        write_audit=False,
    )

    risk_result = assess_risk(
        spec=spec,
        validated_args=validated_args,
        resource=resource,
        rbac_allowed=rbac_decision.allowed,
    )

    if risk_result.blocked_by_risk:
        return (
            PolicyDecision(
                outcome=PolicyOutcome.DENY,
                agent_id=agent.id,
                agent_name=agent.name,
                tool_name=tool_name,
                action=spec.required_action,
                resource=resource,
                risk_level=risk_result.risk_level,
                reason=risk_result.reason,
                matched_rule=rbac_decision.matched_rule,
                risk_factors=risk_result.factors,
            ),
            validated_args,
        )

    if not rbac_decision.allowed:
        return (
            PolicyDecision(
                outcome=PolicyOutcome.DENY,
                agent_id=agent.id,
                agent_name=agent.name,
                tool_name=tool_name,
                action=spec.required_action,
                resource=resource,
                risk_level=risk_result.risk_level,
                reason=rbac_decision.reason,
                matched_rule=rbac_decision.matched_rule,
                risk_factors=risk_result.factors,
            ),
            validated_args,
        )

    requires_approval = risk_result.requires_approval
    # Policy rule may explicitly mark safe sandbox/*.md or sandbox/summaries/* writes as pre-authorized
    if (
        spec.required_action.value == "write"
        and rbac_decision.matched_require_approval is False
        and resource.startswith("sandbox/")
        and "PROMPT_INJECTION_PATTERN_DETECTED" not in risk_result.factors
    ):
        requires_approval = False
    elif rbac_decision.matched_require_approval is True and spec.required_action.value in ("write", "delete"):
        requires_approval = True

    if requires_approval:
        if approval_id:
            outcome, approval_reason = verify_and_consume_approval(
                conn,
                approval_id=approval_id,
                agent_id=agent.id,
                tool_name=tool_name,
                canonical_args=validated_args.model_dump(),
            )
            return (
                PolicyDecision(
                    outcome=outcome,
                    agent_id=agent.id,
                    agent_name=agent.name,
                    tool_name=tool_name,
                    action=spec.required_action,
                    resource=resource,
                    risk_level=risk_result.risk_level,
                    reason=approval_reason,
                    matched_rule=rbac_decision.matched_rule,
                    approval_id=approval_id,
                    risk_factors=risk_result.factors,
                ),
                validated_args,
            )

        return (
            PolicyDecision(
                outcome=PolicyOutcome.REQUIRE_APPROVAL,
                agent_id=agent.id,
                agent_name=agent.name,
                tool_name=tool_name,
                action=spec.required_action,
                resource=resource,
                risk_level=risk_result.risk_level,
                reason=risk_result.reason,
                matched_rule=rbac_decision.matched_rule,
                risk_factors=risk_result.factors,
            ),
            validated_args,
        )

    return (
        PolicyDecision(
            outcome=PolicyOutcome.ALLOW,
            agent_id=agent.id,
            agent_name=agent.name,
            tool_name=tool_name,
            action=spec.required_action,
            resource=resource,
            risk_level=risk_result.risk_level,
            reason=f"{rbac_decision.reason}; {risk_result.reason}",
            matched_rule=rbac_decision.matched_rule,
            risk_factors=risk_result.factors,
        ),
        validated_args,
    )
