"""Pydantic schemas and domain enums for SENTINEL OS."""

from enum import Enum
import re
from pydantic import BaseModel, Field, field_validator


SAFE_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9 _.-]{1,62}$")
SAFE_RESOURCE_PATTERN = re.compile(r"^[a-zA-Z0-9_.:/*-]{1,120}$")
WINDOWS_DRIVE_RE = re.compile(r"^[a-zA-Z]:")


class AgentStatus(str, Enum):
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"


class AgentRole(str, Enum):
    RESEARCHER = "researcher"
    DEVELOPER = "developer"
    OPERATOR = "operator"
    AUDITOR = "auditor"
    CUSTOM = "custom"


class PermissionAction(str, Enum):
    READ = "read"
    WRITE = "write"
    DELETE = "delete"


class AgentCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=64, examples=["Research Agent"])
    role: AgentRole = Field(default=AgentRole.RESEARCHER)
    description: str = Field(default="", max_length=256)
    apply_role_defaults: bool = Field(
        default=True,
        description="Assign least-privilege default rules for the selected role.",
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not SAFE_NAME_PATTERN.match(cleaned):
            raise ValueError(
                "Agent name must be 2-63 chars and contain only letters, numbers, spaces, '_', '-', or '.'"
            )
        return cleaned


class AgentSummary(BaseModel):
    id: str
    name: str
    role: AgentRole
    description: str
    api_key_prefix: str
    status: AgentStatus
    created_at: str
    updated_at: str
    last_seen_at: str | None = None


class PermissionRuleInput(BaseModel):
    resource_pattern: str = Field(..., min_length=1, max_length=120, examples=["public/*"])
    can_read: bool = False
    can_write: bool = False
    can_delete: bool = False
    require_approval: bool | None = Field(
        default=None,
        description="Optional override: True forces HITL approval, False skips HITL for safe sandbox writes, None uses Risk Engine default.",
    )

    @field_validator("resource_pattern")
    @classmethod
    def validate_resource_pattern(cls, value: str) -> str:
        cleaned = value.strip().replace("\\", "/")
        if ".." in cleaned or cleaned.startswith("/") or WINDOWS_DRIVE_RE.match(cleaned):
            raise ValueError("Resource pattern cannot contain '..', leading '/', or drive letters")
        if not SAFE_RESOURCE_PATTERN.match(cleaned):
            raise ValueError("Resource pattern contains unsupported characters")
        return cleaned


class PermissionRuleResponse(BaseModel):
    id: int
    agent_id: str
    resource_pattern: str
    can_read: bool
    can_write: bool
    can_delete: bool
    require_approval: bool | None = None
    created_at: str
    updated_at: str


class AgentRegisterResponse(BaseModel):
    agent: AgentSummary
    api_key: str
    permissions: list[PermissionRuleResponse]
    warning: str = "Store this API key securely now. It will not be shown again."


class AgentKeyRotateResponse(BaseModel):
    agent_id: str
    api_key_prefix: str
    api_key: str
    warning: str = "Previous API key has been invalidated immediately."


class AgentPermissionsReplaceRequest(BaseModel):
    rules: list[PermissionRuleInput] = Field(default_factory=list)


class RoleTemplateResponse(BaseModel):
    role: AgentRole
    description: str
    default_rules: list[PermissionRuleInput]


class AuthorizationCheckRequest(BaseModel):
    action: PermissionAction
    resource: str = Field(..., min_length=1, max_length=256)

    @field_validator("resource")
    @classmethod
    def normalize_resource(cls, value: str) -> str:
        cleaned = value.strip().replace("\\", "/")
        if not cleaned or "\x00" in cleaned:
            raise ValueError("Invalid resource identifier")
        return cleaned


class AuthorizationDecision(BaseModel):
    allowed: bool
    agent_id: str
    agent_name: str
    role: AgentRole
    action: PermissionAction
    resource: str
    matched_rule: str | None = None
    matched_require_approval: bool | None = None
    reason: str


class AuditLogEntry(BaseModel):
    id: int
    seq: int
    timestamp: str
    agent_id: str | None
    agent_name: str | None
    event_type: str
    action: str | None
    resource: str | None
    decision: str
    reason: str
    metadata_json: str
    prev_hash: str
    entry_hash: str


class AuditIntegrityReport(BaseModel):
    intact: bool
    tampering_detected: bool
    total_records: int
    verified_records: int
    latest_seq: int
    latest_hash: str | None = None
    checkpoint_verified: bool
    triggers_present: bool
    alerts: list[str]
    verified_at: str
    broken_at_id: int | None = None


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class PolicyOutcome(str, Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"


class ApprovalStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    CONSUMED = "CONSUMED"


class RiskAssessmentResult(BaseModel):
    risk_level: RiskLevel
    requires_approval: bool
    blocked_by_risk: bool
    factors: list[str]
    reason: str


class PolicyDecision(BaseModel):
    outcome: PolicyOutcome
    agent_id: str
    agent_name: str
    tool_name: str
    action: PermissionAction | None = None
    resource: str | None = None
    risk_level: RiskLevel
    reason: str
    matched_rule: str | None = None
    approval_id: str | None = None
    risk_factors: list[str] = Field(default_factory=list)


class ToolExecuteRequest(BaseModel):
    tool_name: str = Field(..., min_length=1, max_length=64)
    arguments: dict = Field(default_factory=dict)
    approval_id: str | None = Field(default=None, max_length=64)


class ToolExecuteResponse(BaseModel):
    request_id: str
    status: str  # EXECUTED | PENDING_APPROVAL | DENIED
    decision: PolicyOutcome
    risk_level: RiskLevel
    tool_name: str
    resource: str | None = None
    reason: str
    approval_id: str | None = None
    expires_at: str | None = None
    result: dict | list | str | int | float | None = None


class ApprovalRequestResponse(BaseModel):
    id: str
    agent_id: str
    agent_name: str
    tool_name: str
    action: str
    resource: str
    arguments_json: str
    action_hash: str
    risk_level: RiskLevel
    reason: str
    status: ApprovalStatus
    admin_note: str
    created_at: str
    expires_at: str
    decided_at: str | None = None
    consumed_at: str | None = None


class ApprovalDecisionRequest(BaseModel):
    note: str = Field(default="", max_length=256)


class ToolMetadataResponse(BaseModel):
    name: str
    description: str
    required_action: PermissionAction
    base_risk: RiskLevel
    parameters_schema: dict


class DashboardStatsResponse(BaseModel):
    registered_agents: int
    active_agents: int
    total_tool_requests: int
    allowed_requests: int
    blocked_requests: int
    pending_approvals: int


class AgentRunStep(BaseModel):
    step: int
    tool_name: str
    arguments: dict
    resource: str | None = None
    risk_level: RiskLevel
    decision: PolicyOutcome
    execution_status: str
    reason: str
    approval_id: str | None = None
    result: dict | str | None = None


class AgentTaskRequest(BaseModel):
    agent_id: str = Field(..., min_length=3, max_length=64)
    task: str = Field(..., min_length=2, max_length=2000)


class AgentRunResponse(BaseModel):
    id: str
    agent_id: str
    agent_name: str
    task: str
    provider: str
    model: str
    status: str
    final_response: str
    reasoning_summary: str
    steps: list[AgentRunStep]
    pending_approval_id: str | None = None
    created_at: str
    updated_at: str
    error_code: str | None = None


