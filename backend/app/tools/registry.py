"""Centralized Tool Registry with PEP capability enforcement."""

from dataclasses import dataclass
from typing import Any, Callable
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.models import PermissionAction, RiskLevel, ToolMetadataResponse
from app.tools.file_tools import (
    delete_file_handler,
    list_files_handler,
    read_file_handler,
    write_file_handler,
)
from app.tools.math_tool import calculate_handler


class SecurityBypassError(RuntimeError):
    """Raised when tool execution is attempted without an authentic PEP capability."""


_CAPABILITY_SEAL = object()


class PepExecutionCapability:
    """Opaque capability object minted exclusively by the Policy Enforcement Point."""

    __slots__ = ("_seal", "request_id", "agent_id", "tool_name")

    def __init__(self, seal: object, request_id: str, agent_id: str, tool_name: str) -> None:
        if seal is not _CAPABILITY_SEAL:
            raise SecurityBypassError(
                "Direct tool execution bypass detected: missing PEP capability seal"
            )
        self._seal = seal
        self.request_id = request_id
        self.agent_id = agent_id
        self.tool_name = tool_name


def mint_pep_capability(request_id: str, agent_id: str, tool_name: str) -> PepExecutionCapability:
    """Mint a single-purpose execution capability after PDP ALLOW."""
    return PepExecutionCapability(_CAPABILITY_SEAL, request_id, agent_id, tool_name)


class StrictBaseArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ListFilesArgs(StrictBaseArgs):
    directory: str = Field(default="public", min_length=1, max_length=120)


class ReadFileArgs(StrictBaseArgs):
    path: str = Field(..., min_length=1, max_length=200)


class WriteFileArgs(StrictBaseArgs):
    path: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., max_length=65_536)


class DeleteFileArgs(StrictBaseArgs):
    path: str = Field(..., min_length=1, max_length=200)


class CalculateArgs(StrictBaseArgs):
    expression: str = Field(..., min_length=1, max_length=128)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    args_model: type[StrictBaseArgs]
    required_action: PermissionAction
    base_risk: RiskLevel
    resource_extractor: Callable[[StrictBaseArgs], str]
    handler: Callable[..., dict]


def _extract_dir_resource(args: ListFilesArgs) -> str:
    cleaned = args.directory.strip().replace("\\", "/").rstrip("/")
    return f"{cleaned}/*" if cleaned else "*"


def _extract_path_resource(args: ReadFileArgs | WriteFileArgs | DeleteFileArgs) -> str:
    return args.path.strip().replace("\\", "/")


def _extract_calc_resource(_: CalculateArgs) -> str:
    return "tool:calculate"


TOOLS: dict[str, ToolSpec] = {
    "list_files": ToolSpec(
        name="list_files",
        description="List files inside an authorized workspace directory.",
        args_model=ListFilesArgs,
        required_action=PermissionAction.READ,
        base_risk=RiskLevel.LOW,
        resource_extractor=_extract_dir_resource,
        handler=list_files_handler,
    ),
    "read_file": ToolSpec(
        name="read_file",
        description="Read a text file from an authorized workspace path.",
        args_model=ReadFileArgs,
        required_action=PermissionAction.READ,
        base_risk=RiskLevel.LOW,
        resource_extractor=_extract_path_resource,
        handler=read_file_handler,
    ),
    "write_file": ToolSpec(
        name="write_file",
        description="Write or update a file inside an authorized sandbox path (requires HITL approval).",
        args_model=WriteFileArgs,
        required_action=PermissionAction.WRITE,
        base_risk=RiskLevel.MEDIUM,
        resource_extractor=_extract_path_resource,
        handler=write_file_handler,
    ),
    "delete_file": ToolSpec(
        name="delete_file",
        description="Delete a file inside an authorized sandbox path (high risk, requires HITL approval).",
        args_model=DeleteFileArgs,
        required_action=PermissionAction.DELETE,
        base_risk=RiskLevel.HIGH,
        resource_extractor=_extract_path_resource,
        handler=delete_file_handler,
    ),
    "calculate": ToolSpec(
        name="calculate",
        description="Evaluate a safe arithmetic expression using an AST whitelist.",
        args_model=CalculateArgs,
        required_action=PermissionAction.READ,
        base_risk=RiskLevel.LOW,
        resource_extractor=_extract_calc_resource,
        handler=calculate_handler,
    ),
}


class ToolRegistry:
    """Centralized registry mediating schema validation and capability-gated execution."""

    @staticmethod
    def list_metadata() -> list[ToolMetadataResponse]:
        return [
            ToolMetadataResponse(
                name=spec.name,
                description=spec.description,
                required_action=spec.required_action,
                base_risk=spec.base_risk,
                parameters_schema=spec.args_model.model_json_schema(),
            )
            for spec in TOOLS.values()
        ]

    @staticmethod
    def get_spec(tool_name: str) -> ToolSpec | None:
        return TOOLS.get(tool_name)

    @staticmethod
    def validate_args(spec: ToolSpec, raw_arguments: dict[str, Any]) -> StrictBaseArgs:
        try:
            return spec.args_model.model_validate(raw_arguments)
        except ValidationError as exc:
            raise ValueError(f"Invalid arguments for tool '{spec.name}': {exc.errors()[0]['msg']}") from exc

    @staticmethod
    def execute(
        capability: PepExecutionCapability,
        tool_name: str,
        validated_args: StrictBaseArgs,
    ) -> dict:
        if not isinstance(capability, PepExecutionCapability) or capability._seal is not _CAPABILITY_SEAL:
            raise SecurityBypassError("Tool execution requires a valid PEP capability token")
        if capability.tool_name != tool_name:
            raise SecurityBypassError("PEP capability tool mismatch")
        spec = TOOLS.get(tool_name)
        if spec is None:
            raise ValueError(f"Unknown tool '{tool_name}'")
        return spec.handler(**validated_args.model_dump())
