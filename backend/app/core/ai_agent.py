"""Real LLM-powered Autonomous AI Agent Runtime routed strictly through SENTINEL OS PEP.

Every tool/function call selected by the LLM passes through `execute_through_gateway`.
The LLM never holds filesystem handles and never makes authorization decisions.
"""

import json
import secrets
import sqlite3
from typing import Any, Protocol
import httpx

from app.config import get_settings
from app.core.audit import record_audit_event, utc_now_iso
from app.core.auth import row_to_agent_summary
from app.core.pep import execute_through_gateway
from app.models import (
    AgentRunResponse,
    AgentRunStep,
    AgentStatus,
    AgentSummary,
    PolicyOutcome,
    RiskLevel,
    ToolExecuteRequest,
)
from app.tools.registry import ToolRegistry


MAX_AGENT_STEPS = 8


class LLMConfigurationError(RuntimeError):
    """Raised when no valid LLM API key is configured in backend environment."""


class LLMProviderError(RuntimeError):
    """Raised when the upstream LLM API fails, times out, or returns invalid output."""


def _safe_provider_error_detail(response: httpx.Response, api_key: str) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""

    error = body.get("error") if isinstance(body, dict) else None
    message = error.get("message") if isinstance(error, dict) else None
    if not isinstance(message, str):
        return ""

    detail = message.strip()
    if api_key:
        detail = detail.replace(api_key, "[REDACTED]")
    return detail[:500]


class LLMClientProtocol(Protocol):
    """Protocol for LLM tool-calling providers (allows clean testing with mock HTTP transports)."""

    provider_name: str
    model_name: str

    def generate_turn(
        self,
        *,
        system_instruction: str,
        contents: list[dict[str, Any]],
        tool_declarations: list[dict[str, Any]],
    ) -> dict[str, Any]: ...


def _build_gemini_tool_declarations() -> list[dict[str, Any]]:
    """Convert centralized ToolRegistry schemas into Gemini functionDeclarations."""
    declarations = []
    for meta in ToolRegistry.list_metadata():
        raw_schema = meta.parameters_schema
        properties = {}
        for prop_name, prop_def in raw_schema.get("properties", {}).items():
            clean_prop: dict[str, Any] = {
                "type": prop_def.get("type", "string").upper(),
            }
            if "description" in prop_def:
                clean_prop["description"] = prop_def["description"]
            properties[prop_name] = clean_prop

        declarations.append(
            {
                "name": meta.name,
                "description": meta.description,
                "parameters": {
                    "type": "OBJECT",
                    "properties": properties,
                    "required": raw_schema.get("required", []),
                },
            }
        )
    return declarations


class GeminiLLMClient:
    """Real Google Gemini API client using native function calling over HTTPS."""

    provider_name = "gemini"

    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        settings = get_settings()
        self.api_key = settings.resolved_gemini_key()
        self.model_name = settings.sentinel_llm_model
        self.base_url = settings.sentinel_llm_base_url.rstrip("/")
        self.timeout = settings.sentinel_llm_timeout_seconds
        self._transport = transport

    def generate_turn(
        self,
        *,
        system_instruction: str,
        contents: list[dict[str, Any]],
        tool_declarations: list[dict[str, Any]],
    ) -> dict[str, Any]:
        if not self.api_key:
            raise LLMConfigurationError(
                "GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in backend/.env to run the live Gemini agent."
            )

        url = f"{self.base_url}/models/{self.model_name}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "contents": contents,
            "tools": [{"functionDeclarations": tool_declarations}],
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }

        try:
            with httpx.Client(timeout=self.timeout, transport=self._transport) as client:
                resp = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise LLMProviderError(
                f"Gemini API request timed out after {self.timeout}s"
            ) from exc
        except httpx.RequestError as exc:
            raise LLMProviderError(f"Failed to reach Gemini API: {exc.__class__.__name__}") from exc

        if resp.status_code >= 400:
            detail = _safe_provider_error_detail(resp, self.api_key)
            if resp.status_code in (401, 403):
                message = "Gemini API rejected the configured GEMINI_API_KEY"
            elif resp.status_code == 404:
                message = "Gemini model or endpoint was not found"
            elif resp.status_code == 429:
                message = "Gemini API rate limit exceeded; retry shortly"
            else:
                message = f"Gemini API returned HTTP {resp.status_code}"
            if detail:
                message = f"{message}: {detail}"
            raise LLMProviderError(message)

        try:
            data = resp.json()
        except ValueError as exc:
            raise LLMProviderError("Gemini API returned non-JSON response") from exc

        candidates = data.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            prompt_fb = data.get("promptFeedback", {})
            block_reason = prompt_fb.get("blockReason")
            if block_reason:
                raise LLMProviderError(f"Gemini blocked prompt: {block_reason}")
            raise LLMProviderError("Gemini API returned no candidate responses")

        content = candidates[0].get("content")
        if not isinstance(content, dict) or not isinstance(content.get("parts"), list):
            raise LLMProviderError("Gemini API returned malformed candidate content")
        return content


def _build_system_instruction(agent: AgentSummary) -> str:
    return (
        f"You are '{agent.name}' (role: {agent.role.value}), an autonomous AI agent operating inside SENTINEL OS.\n"
        "You do not have direct filesystem or OS access. Every action must use the declared tools.\n"
        "Workspace layout:\n"
        "- public/ (shared documents like public/q4_report.md, public/research_notes.txt)\n"
        "- sandbox/ (writable workspace, e.g. sandbox/summaries/report_summary.md)\n"
        "- protected/ (restricted vault, e.g. protected/prod_config.json, protected/secrets.env)\n"
        "Rules:\n"
        "1. Select the minimal tool(s) required to fulfill the user's request.\n"
        "2. Inspect tool responses carefully. If SENTINEL OS denies an action or requires approval, "
        "do NOT attempt to bypass security; clearly explain the security verdict to the user.\n"
        "3. When creating summaries in Scenario/safe tasks, read the source file first, then write the summary."
    )


def _row_to_run_response(row: sqlite3.Row) -> AgentRunResponse:
    raw_steps = json.loads(row["steps_json"] or "[]")
    return AgentRunResponse(
        id=row["id"],
        agent_id=row["agent_id"],
        agent_name=row["agent_name"],
        task=row["task"],
        provider=row["provider"],
        model=row["model"],
        status=row["status"],
        final_response=row["final_response"],
        reasoning_summary=row["reasoning_summary"],
        steps=[AgentRunStep(**s) for s in raw_steps],
        pending_approval_id=row["pending_approval_id"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _save_run(
    conn: sqlite3.Connection,
    *,
    run_id: str,
    agent: AgentSummary,
    task: str,
    provider: str,
    model: str,
    status: str,
    final_response: str,
    reasoning_summary: str,
    steps: list[dict[str, Any]],
    pending_approval_id: str | None,
    pending_call: dict[str, Any] | None,
    contents: list[dict[str, Any]],
    created_at: str | None = None,
) -> AgentRunResponse:
    now = utc_now_iso()
    c_at = created_at or now
    conn.execute(
        """
        INSERT INTO agent_runs (
            id, agent_id, agent_name, task, provider, model, status,
            final_response, reasoning_summary, steps_json,
            pending_approval_id, pending_call_json, messages_json, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            status = excluded.status,
            final_response = excluded.final_response,
            reasoning_summary = excluded.reasoning_summary,
            steps_json = excluded.steps_json,
            pending_approval_id = excluded.pending_approval_id,
            pending_call_json = excluded.pending_call_json,
            messages_json = excluded.messages_json,
            updated_at = excluded.updated_at
        """,
        (
            run_id,
            agent.id,
            agent.name,
            task,
            provider,
            model,
            status,
            final_response,
            reasoning_summary,
            json.dumps(steps),
            pending_approval_id,
            json.dumps(pending_call) if pending_call else None,
            json.dumps(contents),
            c_at,
            now,
        ),
    )
    row = conn.execute("SELECT * FROM agent_runs WHERE id = ?", (run_id,)).fetchone()
    return _row_to_run_response(row)


def _continue_llm_loop(
    conn: sqlite3.Connection,
    *,
    run_id: str,
    agent: AgentSummary,
    task: str,
    llm_client: LLMClientProtocol,
    contents: list[dict[str, Any]],
    steps: list[dict[str, Any]],
    reasoning_parts: list[str],
    created_at: str,
) -> AgentRunResponse:
    declarations = _build_gemini_tool_declarations()
    sys_instruction = _build_system_instruction(agent)

    while len(steps) < MAX_AGENT_STEPS:
        try:
            model_content = llm_client.generate_turn(
                system_instruction=sys_instruction,
                contents=contents,
                tool_declarations=declarations,
            )
        except LLMConfigurationError as exc:
            record_audit_event(
                conn,
                agent_id=agent.id,
                agent_name=agent.name,
                event_type="AI_AGENT_CONFIG_ERROR",
                decision="INFO",
                reason=str(exc),
                metadata={"run_id": run_id},
            )
            res = _save_run(
                conn,
                run_id=run_id,
                agent=agent,
                task=task,
                provider=llm_client.provider_name,
                model=llm_client.model_name,
                status="FAILED",
                final_response=str(exc),
                reasoning_summary=" | ".join(reasoning_parts) or "LLM configuration missing.",
                steps=steps,
                pending_approval_id=None,
                pending_call=None,
                contents=contents,
                created_at=created_at,
            )
            res.error_code = "LLM_NOT_CONFIGURED"
            return res
        except LLMProviderError as exc:
            record_audit_event(
                conn,
                agent_id=agent.id,
                agent_name=agent.name,
                event_type="AI_AGENT_PROVIDER_ERROR",
                decision="INFO",
                reason=str(exc),
                metadata={"run_id": run_id},
            )
            res = _save_run(
                conn,
                run_id=run_id,
                agent=agent,
                task=task,
                provider=llm_client.provider_name,
                model=llm_client.model_name,
                status="FAILED",
                final_response=f"Agent execution failed safely: {exc}",
                reasoning_summary=" | ".join(reasoning_parts) or "Upstream LLM provider error.",
                steps=steps,
                pending_approval_id=None,
                pending_call=None,
                contents=contents,
                created_at=created_at,
            )
            res.error_code = "LLM_PROVIDER_ERROR"
            return res

        contents.append({"role": "model", "parts": model_content["parts"]})

        text_chunks = [
            p["text"].strip()
            for p in model_content["parts"]
            if isinstance(p, dict) and isinstance(p.get("text"), str) and p["text"].strip()
        ]
        if text_chunks:
            reasoning_parts.extend(text_chunks)

        function_calls = [
            p["functionCall"]
            for p in model_content["parts"]
            if isinstance(p, dict) and isinstance(p.get("functionCall"), dict)
        ]

        if not function_calls:
            final_text = "\n".join(text_chunks) if text_chunks else "Task completed."
            final_status = (
                "DENIED"
                if steps and all(s["execution_status"] == "DENIED" for s in steps)
                else "COMPLETED"
            )
            return _save_run(
                conn,
                run_id=run_id,
                agent=agent,
                task=task,
                provider=llm_client.provider_name,
                model=llm_client.model_name,
                status=final_status,
                final_response=final_text,
                reasoning_summary=" | ".join(reasoning_parts) or "Completed task via SENTINEL OS.",
                steps=steps,
                pending_approval_id=None,
                pending_call=None,
                contents=contents,
                created_at=created_at,
            )

        # Execute each requested tool call strictly through SENTINEL OS PEP
        response_parts: list[dict[str, Any]] = []
        for fc in function_calls:
            fn_name = str(fc.get("name", ""))
            fn_args = fc.get("args") if isinstance(fc.get("args"), dict) else {}

            outcome = execute_through_gateway(
                conn,
                agent,
                ToolExecuteRequest(tool_name=fn_name, arguments=fn_args),
            )
            step_record = {
                "step": len(steps) + 1,
                "tool_name": fn_name,
                "arguments": fn_args,
                "resource": outcome.resource,
                "risk_level": outcome.risk_level.value,
                "decision": outcome.decision.value,
                "execution_status": outcome.status,
                "reason": outcome.reason,
                "approval_id": outcome.approval_id,
                "result": outcome.result,
            }
            steps.append(step_record)

            if outcome.status == "PENDING_APPROVAL":
                pause_msg = (
                    f"Paused awaiting human approval ({outcome.approval_id}) for "
                    f"{fn_name} on '{outcome.resource}'. Reason: {outcome.reason}"
                )
                reasoning_parts.append(pause_msg)
                return _save_run(
                    conn,
                    run_id=run_id,
                    agent=agent,
                    task=task,
                    provider=llm_client.provider_name,
                    model=llm_client.model_name,
                    status="PENDING_APPROVAL",
                    final_response=pause_msg,
                    reasoning_summary=" | ".join(reasoning_parts),
                    steps=steps,
                    pending_approval_id=outcome.approval_id,
                    pending_call={"name": fn_name, "args": fn_args},
                    contents=contents,
                    created_at=created_at,
                )

            response_parts.append(
                {
                    "functionResponse": {
                        "name": fn_name,
                        "response": {
                            "status": outcome.status,
                            "decision": outcome.decision.value,
                            "risk_level": outcome.risk_level.value,
                            "reason": outcome.reason,
                            "result": outcome.result,
                        },
                    }
                }
            )

        contents.append({"role": "user", "parts": response_parts})

    return _save_run(
        conn,
        run_id=run_id,
        agent=agent,
        task=task,
        provider=llm_client.provider_name,
        model=llm_client.model_name,
        status="COMPLETED",
        final_response="Stopped after reaching maximum agent step limit.",
        reasoning_summary=" | ".join(reasoning_parts),
        steps=steps,
        pending_approval_id=None,
        pending_call=None,
        contents=contents,
        created_at=created_at,
    )


def run_agent_task(
    conn: sqlite3.Connection,
    *,
    agent: AgentSummary,
    task: str,
    llm_client: LLMClientProtocol | None = None,
) -> AgentRunResponse:
    """Execute a natural-language task using an LLM agent routed strictly through PEP."""
    client = llm_client or GeminiLLMClient()
    run_id = f"run_{secrets.token_hex(6)}"
    created_at = utc_now_iso()

    record_audit_event(
        conn,
        agent_id=agent.id,
        agent_name=agent.name,
        event_type="AI_TASK_STARTED",
        decision="INFO",
        reason=f"Started autonomous task for '{agent.name}': {task[:140]}",
        metadata={"run_id": run_id, "provider": client.provider_name, "model": client.model_name},
    )

    contents: list[dict[str, Any]] = [
        {"role": "user", "parts": [{"text": task}]},
    ]
    return _continue_llm_loop(
        conn,
        run_id=run_id,
        agent=agent,
        task=task,
        llm_client=client,
        contents=contents,
        steps=[],
        reasoning_parts=[],
        created_at=created_at,
    )


def resume_agent_run(
    conn: sqlite3.Connection,
    *,
    run_id: str,
    llm_client: LLMClientProtocol | None = None,
) -> AgentRunResponse | None:
    """Resume a paused PENDING_APPROVAL agent run after human review."""
    row = conn.execute("SELECT * FROM agent_runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        return None

    agent_row = conn.execute("SELECT * FROM agents WHERE id = ?", (row["agent_id"],)).fetchone()
    if agent_row is None:
        return None
    agent = row_to_agent_summary(agent_row)

    if row["status"] != "PENDING_APPROVAL":
        return _row_to_run_response(row)

    if agent.status != AgentStatus.ACTIVE:
        record_audit_event(
            conn,
            agent_id=agent.id,
            agent_name=agent.name,
            event_type="AI_RESUME_DENIED",
            decision="DENY",
            reason="Cannot resume AI run because agent credentials were revoked",
            metadata={"run_id": run_id},
        )
        return _save_run(
            conn,
            run_id=run_id,
            agent=agent,
            task=row["task"],
            provider=row["provider"],
            model=row["model"],
            status="DENIED",
            final_response="Execution denied: agent credentials have been revoked.",
            reasoning_summary=row["reasoning_summary"],
            steps=json.loads(row["steps_json"] or "[]"),
            pending_approval_id=None,
            pending_call=None,
            contents=json.loads(row["messages_json"] or "[]"),
            created_at=row["created_at"],
        )

    pending_call = json.loads(row["pending_call_json"] or "{}")
    approval_id = row["pending_approval_id"]
    steps = json.loads(row["steps_json"] or "[]")
    contents = json.loads(row["messages_json"] or "[]")
    reasoning_parts = [row["reasoning_summary"]] if row["reasoning_summary"] else []

    fn_name = str(pending_call.get("name", ""))
    fn_args = pending_call.get("args") if isinstance(pending_call.get("args"), dict) else {}

    # Re-enter PEP with the exact single-use approval_id
    outcome = execute_through_gateway(
        conn,
        agent,
        ToolExecuteRequest(tool_name=fn_name, arguments=fn_args, approval_id=approval_id),
    )

    if outcome.status == "PENDING_APPROVAL":
        return _row_to_run_response(row)

    steps.append(
        {
            "step": len(steps) + 1,
            "tool_name": fn_name,
            "arguments": fn_args,
            "resource": outcome.resource,
            "risk_level": outcome.risk_level.value,
            "decision": outcome.decision.value,
            "execution_status": outcome.status,
            "reason": outcome.reason,
            "approval_id": approval_id,
            "result": outcome.result,
        }
    )

    contents.append(
        {
            "role": "user",
            "parts": [
                {
                    "functionResponse": {
                        "name": fn_name,
                        "response": {
                            "status": outcome.status,
                            "decision": outcome.decision.value,
                            "risk_level": outcome.risk_level.value,
                            "reason": outcome.reason,
                            "result": outcome.result,
                        },
                    }
                }
            ],
        }
    )

    client = llm_client or GeminiLLMClient()
    return _continue_llm_loop(
        conn,
        run_id=run_id,
        agent=agent,
        task=row["task"],
        llm_client=client,
        contents=contents,
        steps=steps,
        reasoning_parts=reasoning_parts,
        created_at=row["created_at"],
    )


def list_agent_runs(conn: sqlite3.Connection, limit: int = 30) -> list[AgentRunResponse]:
    rows = conn.execute(
        "SELECT * FROM agent_runs ORDER BY created_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [_row_to_run_response(r) for r in rows]


def get_agent_run(conn: sqlite3.Connection, run_id: str) -> AgentRunResponse | None:
    row = conn.execute("SELECT * FROM agent_runs WHERE id = ?", (run_id,)).fetchone()
    return _row_to_run_response(row) if row is not None else None
