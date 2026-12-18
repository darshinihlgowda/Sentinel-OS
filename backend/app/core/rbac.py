"""Role-Based Access Control (RBAC) and Least-Privilege Permission Engine."""

import fnmatch
from pathlib import PurePosixPath
import re
import sqlite3

from app.core.audit import record_audit_event, utc_now_iso
from app.models import (
    AgentRole,
    AgentSummary,
    AuthorizationDecision,
    PermissionAction,
    PermissionRuleInput,
    PermissionRuleResponse,
    RoleTemplateResponse,
)


ROLE_TEMPLATES: dict[AgentRole, tuple[str, list[PermissionRuleInput]]] = {
    AgentRole.RESEARCHER: (
        "Read-only access to public documents and safe calculator.",
        [
            PermissionRuleInput(resource_pattern="public/*", can_read=True),
            PermissionRuleInput(resource_pattern="tool:calculate", can_read=True),
        ],
    ),
    AgentRole.DEVELOPER: (
        "Read public files, read/write inside sandbox workspace, and run calculator.",
        [
            PermissionRuleInput(resource_pattern="public/*", can_read=True),
            PermissionRuleInput(resource_pattern="sandbox/*", can_read=True, can_write=True),
            PermissionRuleInput(resource_pattern="tool:calculate", can_read=True),
        ],
    ),
    AgentRole.OPERATOR: (
        "Read/write in public and sandbox, delete in sandbox only.",
        [
            PermissionRuleInput(resource_pattern="public/*", can_read=True, can_write=True),
            PermissionRuleInput(
                resource_pattern="sandbox/*", can_read=True, can_write=True, can_delete=True
            ),
            PermissionRuleInput(resource_pattern="tool:calculate", can_read=True),
        ],
    ),
    AgentRole.AUDITOR: (
        "Read-only inspection across public and sandbox workspaces.",
        [
            PermissionRuleInput(resource_pattern="public/*", can_read=True),
            PermissionRuleInput(resource_pattern="sandbox/*", can_read=True),
        ],
    ),
    AgentRole.CUSTOM: (
        "Zero permissions by default (strict least privilege).",
        [],
    ),
}

DRIVE_PREFIX_RE = re.compile(r"^[a-zA-Z]:")


def list_role_templates() -> list[RoleTemplateResponse]:
    """Return predefined RBAC role templates."""
    return [
        RoleTemplateResponse(role=role, description=desc, default_rules=rules)
        for role, (desc, rules) in ROLE_TEMPLATES.items()
    ]


def row_to_permission_response(row: sqlite3.Row) -> PermissionRuleResponse:
    """Convert SQLite permission row to API schema."""
    raw_req_apr = row["require_approval"] if "require_approval" in row.keys() else None
    return PermissionRuleResponse(
        id=row["id"],
        agent_id=row["agent_id"],
        resource_pattern=row["resource_pattern"],
        can_read=bool(row["can_read"]),
        can_write=bool(row["can_write"]),
        can_delete=bool(row["can_delete"]),
        require_approval=None if raw_req_apr is None else bool(raw_req_apr),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def get_agent_permissions(
    conn: sqlite3.Connection, agent_id: str
) -> list[PermissionRuleResponse]:
    """Fetch all permission rules assigned to an agent."""
    rows = conn.execute(
        "SELECT * FROM agent_permissions WHERE agent_id = ? ORDER BY resource_pattern ASC",
        (agent_id,),
    ).fetchall()
    return [row_to_permission_response(r) for r in rows]


def replace_agent_permissions(
    conn: sqlite3.Connection,
    agent_id: str,
    rules: list[PermissionRuleInput],
) -> list[PermissionRuleResponse]:
    """Replace an agent's permission rules atomically."""
    now = utc_now_iso()
    conn.execute("DELETE FROM agent_permissions WHERE agent_id = ?", (agent_id,))
    for rule in rules:
        req_apr = None if rule.require_approval is None else int(rule.require_approval)
        conn.execute(
            """
            INSERT INTO agent_permissions (
                agent_id, resource_pattern, can_read, can_write, can_delete,
                require_approval, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                agent_id,
                rule.resource_pattern,
                int(rule.can_read),
                int(rule.can_write),
                int(rule.can_delete),
                req_apr,
                now,
                now,
            ),
        )
    return get_agent_permissions(conn, agent_id)


def apply_default_role_permissions(
    conn: sqlite3.Connection, agent_id: str, role: AgentRole
) -> list[PermissionRuleResponse]:
    """Assign least-privilege default rules for a given role."""
    _, default_rules = ROLE_TEMPLATES[role]
    return replace_agent_permissions(conn, agent_id, default_rules)


def _is_unsafe_resource(resource: str) -> str | None:
    """Reject traversal, absolute paths, drive letters, or malformed resource strings."""
    if "\x00" in resource:
        return "Null byte detected in resource path"
    normalized = resource.replace("\\", "/").strip()
    if not normalized:
        return "Empty resource identifier"
    if normalized.startswith("/") or DRIVE_PREFIX_RE.match(normalized):
        return "Absolute paths are forbidden; use workspace-relative resources"
    if "//" in normalized:
        return "Repeated path separators are not permitted"
    parts = PurePosixPath(normalized).parts
    if any(part in ("..", ".") for part in parts):
        return "Path traversal segments ('.' or '..') are forbidden"
    return None


def _pattern_specificity(pattern: str) -> tuple[int, int]:
    """Rank more explicit patterns higher than broad wildcards."""
    wildcard_count = pattern.count("*")
    literal_len = len(pattern.replace("*", ""))
    return (1 if wildcard_count == 0 else 0, literal_len - wildcard_count * 2)


def _action_allowed_by_rule(rule: PermissionRuleResponse, action: PermissionAction) -> bool:
    if action == PermissionAction.READ:
        return rule.can_read
    if action == PermissionAction.WRITE:
        return rule.can_write
    if action == PermissionAction.DELETE:
        return rule.can_delete
    return False


def evaluate_permission(
    conn: sqlite3.Connection,
    agent: AgentSummary,
    action: PermissionAction,
    resource: str,
    *,
    write_audit: bool = True,
) -> AuthorizationDecision:
    """Evaluate whether an authenticated agent may perform `action` on `resource`."""
    normalized_resource = resource.replace("\\", "/").strip()
    unsafe_reason = _is_unsafe_resource(normalized_resource)
    if unsafe_reason is not None:
        if write_audit:
            record_audit_event(
                conn,
                agent_id=agent.id,
                agent_name=agent.name,
                event_type="ACCESS_DENIED",
                action=action.value,
                resource=normalized_resource,
                decision="DENY",
                reason=unsafe_reason,
            )
        return AuthorizationDecision(
            allowed=False,
            agent_id=agent.id,
            agent_name=agent.name,
            role=agent.role,
            action=action,
            resource=normalized_resource,
            matched_rule=None,
            reason=unsafe_reason,
        )

    rules = get_agent_permissions(conn, agent.id)
    matching_rules = [
        rule for rule in rules if fnmatch.fnmatchcase(normalized_resource, rule.resource_pattern)
    ]

    if not matching_rules:
        reason = (
            f"Least-privilege default deny: agent '{agent.name}' ({agent.role.value}) "
            f"has no permission rule matching '{normalized_resource}'"
        )
        if write_audit:
            record_audit_event(
                conn,
                agent_id=agent.id,
                agent_name=agent.name,
                event_type="ACCESS_DENIED",
                action=action.value,
                resource=normalized_resource,
                decision="DENY",
                reason=reason,
            )
        return AuthorizationDecision(
            allowed=False,
            agent_id=agent.id,
            agent_name=agent.name,
            role=agent.role,
            action=action,
            resource=normalized_resource,
            matched_rule=None,
            reason=reason,
        )

    # Most specific rule takes precedence (allows explicit carve-outs inside broader patterns).
    matching_rules.sort(key=lambda r: _pattern_specificity(r.resource_pattern), reverse=True)
    selected_rule = matching_rules[0]
    allowed = _action_allowed_by_rule(selected_rule, action)

    if allowed:
        reason = (
            f"Allowed '{action.value}' on '{normalized_resource}' "
            f"by rule '{selected_rule.resource_pattern}'"
        )
        event_type = "ACCESS_ALLOWED"
        decision = "ALLOW"
    else:
        reason = (
            f"Denied '{action.value}' on '{normalized_resource}': "
            f"rule '{selected_rule.resource_pattern}' does not grant '{action.value}' permission"
        )
        event_type = "ACCESS_DENIED"
        decision = "DENY"

    if write_audit:
        record_audit_event(
            conn,
            agent_id=agent.id,
            agent_name=agent.name,
            event_type=event_type,
            action=action.value,
            resource=normalized_resource,
            decision=decision,
            reason=reason,
            metadata={"matched_rule": selected_rule.resource_pattern},
        )

    return AuthorizationDecision(
        allowed=allowed,
        agent_id=agent.id,
        agent_name=agent.name,
        role=agent.role,
        action=action,
        resource=normalized_resource,
        matched_rule=selected_rule.resource_pattern,
        matched_require_approval=selected_rule.require_approval,
        reason=reason,
    )
