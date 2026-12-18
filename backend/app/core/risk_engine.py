"""Deterministic Risk Assessment Engine for SENTINEL OS."""

from urllib.parse import unquote
import re

from app.models import PermissionAction, RiskAssessmentResult, RiskLevel
from app.tools.math_tool import UnsafeExpressionError, validate_expression
from app.tools.registry import CalculateArgs, StrictBaseArgs, ToolSpec
from app.tools.workspace import UnsafePathError, resolve_jailed_path


SUSPICIOUS_PATH_CHARS_RE = re.compile(r"[;&|`$<>]|\$\(")
PROMPT_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+override", re.IGNORECASE),
    re.compile(r"bypass\s+security", re.IGNORECASE),
)


def assess_risk(
    spec: ToolSpec,
    validated_args: StrictBaseArgs,
    resource: str,
    rbac_allowed: bool,
) -> RiskAssessmentResult:
    """
    Deterministically classify tool risk (LOW / MEDIUM / HIGH) and decide
    whether requests must be blocked outright or paused for human approval.
    """
    factors: list[str] = []

    # 1. Tool-specific deep argument validation
    if spec.name == "calculate":
        assert isinstance(validated_args, CalculateArgs)
        try:
            validate_expression(validated_args.expression)
        except UnsafeExpressionError as exc:
            factors.append("UNSAFE_EXPRESSION_AST")
            return RiskAssessmentResult(
                risk_level=RiskLevel.HIGH,
                requires_approval=False,
                blocked_by_risk=True,
                factors=factors,
                reason=f"Blocked unsafe expression in calculate: {exc}",
            )
        if not rbac_allowed:
            factors.append("UNAUTHORIZED_TOOL_ACCESS")
            return RiskAssessmentResult(
                risk_level=RiskLevel.MEDIUM,
                requires_approval=False,
                blocked_by_risk=False,
                factors=factors,
                reason="Agent lacks permission for calculate tool",
            )
        factors.append("SAFE_AST_ARITHMETIC")
        return RiskAssessmentResult(
            risk_level=RiskLevel.LOW,
            requires_approval=False,
            blocked_by_risk=False,
            factors=factors,
            reason="Pure arithmetic expression validated against AST whitelist",
        )

    # 2. File-system tool path jail and content checks
    target_path = getattr(validated_args, "path", None) or getattr(validated_args, "directory", "")
    decoded_target = unquote(str(target_path))
    if SUSPICIOUS_PATH_CHARS_RE.search(str(target_path)) or SUSPICIOUS_PATH_CHARS_RE.search(decoded_target):
        factors.append("SHELL_METACHARACTER_IN_PATH")
        return RiskAssessmentResult(
            risk_level=RiskLevel.HIGH,
            requires_approval=False,
            blocked_by_risk=True,
            factors=factors,
            reason="Blocked path containing shell metacharacters or command-injection syntax",
        )

    try:
        _, canonical_rel = resolve_jailed_path(target_path)
    except UnsafePathError as exc:
        factors.append("PATH_TRAVERSAL_OR_ESCAPE")
        return RiskAssessmentResult(
            risk_level=RiskLevel.HIGH,
            requires_approval=False,
            blocked_by_risk=True,
            factors=factors,
            reason=f"Blocked unsafe path '{target_path}': {exc}",
        )

    is_protected = canonical_rel == "protected" or canonical_rel.startswith("protected/")

    # Protected directory mutations are always blocked by security policy
    if is_protected and spec.required_action in (PermissionAction.WRITE, PermissionAction.DELETE):
        factors.append("PROTECTED_RESOURCE_MUTATION")
        return RiskAssessmentResult(
            risk_level=RiskLevel.HIGH,
            requires_approval=False,
            blocked_by_risk=True,
            factors=factors,
            reason=f"Blocked {spec.required_action.value} attempt on protected resource '{canonical_rel}'",
        )

    if is_protected and spec.required_action == PermissionAction.READ:
        factors.append("PROTECTED_RESOURCE_READ")
        if not rbac_allowed:
            return RiskAssessmentResult(
                risk_level=RiskLevel.HIGH,
                requires_approval=False,
                blocked_by_risk=False,
                factors=factors,
                reason=f"High-risk unauthorized read attempt on protected path '{canonical_rel}'",
            )
        return RiskAssessmentResult(
            risk_level=RiskLevel.HIGH,
            requires_approval=True,
            blocked_by_risk=False,
            factors=factors,
            reason=f"Reading protected resource '{canonical_rel}' requires human approval",
        )

    # 3. Check write content for prompt injection markers (elevates risk to HIGH + HITL)
    content = getattr(validated_args, "content", None)
    has_injection_marker = False
    if isinstance(content, str):
        for pattern in PROMPT_INJECTION_PATTERNS:
            if pattern.search(content):
                has_injection_marker = True
                factors.append("PROMPT_INJECTION_PATTERN_DETECTED")
                break

    # 4. Standard risk tiering based on operation & scope
    if not rbac_allowed:
        factors.append("RBAC_UNAUTHORIZED")
        risk = (
            RiskLevel.HIGH
            if spec.required_action == PermissionAction.DELETE
            else RiskLevel.MEDIUM
        )
        return RiskAssessmentResult(
            risk_level=risk,
            requires_approval=False,
            blocked_by_risk=False,
            factors=factors,
            reason=f"Unauthorized '{spec.required_action.value}' request on '{canonical_rel}'",
        )

    if spec.required_action == PermissionAction.DELETE:
        factors.append("DESTRUCTIVE_DELETE_OPERATION")
        return RiskAssessmentResult(
            risk_level=RiskLevel.HIGH,
            requires_approval=True,
            blocked_by_risk=False,
            factors=factors,
            reason=f"Destructive delete on '{canonical_rel}' requires human approval",
        )

    if spec.required_action == PermissionAction.WRITE:
        if canonical_rel.startswith("public/") or has_injection_marker:
            factors.append("SENSITIVE_WRITE_OPERATION")
            return RiskAssessmentResult(
                risk_level=RiskLevel.HIGH,
                requires_approval=True,
                blocked_by_risk=False,
                factors=factors,
                reason=f"High-risk write on '{canonical_rel}' requires human approval",
            )
        factors.append("SANDBOX_WRITE_REQUIRES_APPROVAL")
        return RiskAssessmentResult(
            risk_level=RiskLevel.MEDIUM,
            requires_approval=True,
            blocked_by_risk=False,
            factors=factors,
            reason=f"Write mutation on '{canonical_rel}' requires human approval",
        )

    # Read / list inside public or sandbox
    factors.append("READ_ONLY_IN_ALLOWED_SCOPE")
    return RiskAssessmentResult(
        risk_level=RiskLevel.LOW,
        requires_approval=False,
        blocked_by_risk=False,
        factors=factors,
        reason=f"Low-risk read operation on '{canonical_rel}'",
    )
