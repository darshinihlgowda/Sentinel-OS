"""Tests for real LLM-powered AI agent tool calling, PEP enforcement, HITL resume, and error handling."""

import json
from pathlib import Path
from fastapi.testclient import TestClient
import httpx
import pytest

from app.config import get_settings
from app.core.ai_agent import GeminiLLMClient, resume_agent_run, run_agent_task
from app.core.auth import row_to_agent_summary
from app.database import get_db


def _gemini_candidate(parts: list[dict]) -> httpx.Response:
    return httpx.Response(200, json={"candidates": [{"content": {"parts": parts}}]})


def _make_scripted_gemini(monkeypatch: pytest.MonkeyPatch, turns: list[httpx.Response]) -> GeminiLLMClient:
    monkeypatch.setenv("GEMINI_API_KEY", "test-only-gemini-key")
    get_settings.cache_clear()
    idx = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        # Verify API key is passed in header, never in URL query string
        assert "key=" not in str(request.url)
        assert request.headers.get("x-goog-api-key") == "test-only-gemini-key"
        resp = turns[idx["count"]]
        idx["count"] += 1
        return resp

    return GeminiLLMClient(transport=httpx.MockTransport(handler))


def test_gemini_uses_supported_generate_content_request(monkeypatch: pytest.MonkeyPatch) -> None:
    api_key = "test-only-gemini-key"
    monkeypatch.setenv("GEMINI_API_KEY", api_key)
    monkeypatch.delenv("SENTINEL_LLM_MODEL", raising=False)
    get_settings.cache_clear()
    captured: dict[str, httpx.Request] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["request"] = request
        return _gemini_candidate([{"text": "READY"}])

    client = GeminiLLMClient(transport=httpx.MockTransport(handler))
    result = client.generate_turn(
        system_instruction="Reply briefly.",
        contents=[{"role": "user", "parts": [{"text": "Say READY."}]}],
        tool_declarations=[{"name": "read_file", "parameters": {"type": "OBJECT"}}],
    )

    request = captured["request"]
    assert client.model_name == "gemini-3.5-flash-lite"
    assert request.method == "POST"
    assert request.url.path == "/v1beta/models/gemini-3.5-flash-lite:generateContent"
    assert "key=" not in str(request.url)
    assert request.headers["x-goog-api-key"] == api_key
    payload = json.loads(request.content)
    assert payload["systemInstruction"]["parts"][0]["text"] == "Reply briefly."
    assert payload["tools"][0]["functionDeclarations"][0]["name"] == "read_file"
    assert "generationConfig" not in payload
    assert result["parts"][0]["text"] == "READY"


def test_provider_404_detail_is_sanitized_and_audited(
    client: TestClient,
    admin_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    api_key = "test-only-provider-key"
    provider_message = f"Model unavailable; echoed credential {api_key}"
    monkeypatch.setenv("GEMINI_API_KEY", api_key)
    monkeypatch.setenv("SENTINEL_LLM_MODEL", "gemini-2.5-flash")
    get_settings.cache_clear()

    boot = client.post("/api/v1/ai/bootstrap-demo", headers=admin_headers)
    assert boot.status_code == 200
    researcher_id = next(
        agent["id"] for agent in boot.json()["agents"] if agent["name"] == "Research Agent"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-goog-api-key"] == api_key
        return httpx.Response(404, json={"error": {"code": 404, "message": provider_message}})

    llm = GeminiLLMClient(transport=httpx.MockTransport(handler))
    with get_db() as conn:
        agent_row = conn.execute(
            "SELECT * FROM agents WHERE id = ?", (researcher_id,)
        ).fetchone()
        failed = run_agent_task(
            conn,
            agent=row_to_agent_summary(agent_row),
            task="Reply with READY without using tools.",
            llm_client=llm,
        )
        audit = conn.execute(
            """
            SELECT reason FROM audit_logs
            WHERE agent_id = ? AND event_type = 'AI_AGENT_PROVIDER_ERROR'
            ORDER BY seq DESC LIMIT 1
            """,
            (researcher_id,),
        ).fetchone()

    assert failed.status == "FAILED"
    assert "Model unavailable" in failed.final_response
    assert api_key not in failed.final_response
    assert audit is not None
    assert "Model unavailable" in audit["reason"]
    assert api_key not in audit["reason"]


def test_ai_agent_scenario_a_safe_multi_step_operation(
    client: TestClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scenario A: Report Assistant reads public report and writes pre-authorized summary via PEP."""
    boot = client.post("/api/v1/ai/bootstrap-demo", headers=admin_headers)
    assert boot.status_code == 200
    agents = {a["name"]: a for a in boot.json()["agents"]}
    report_agent_id = agents["Report Assistant"]["id"]

    llm = _make_scripted_gemini(
        monkeypatch,
        [
            _gemini_candidate(
                [
                    {"text": "Reading public/q4_report.md first."},
                    {"functionCall": {"name": "read_file", "args": {"path": "public/q4_report.md"}}},
                ]
            ),
            _gemini_candidate(
                [
                    {"text": "Creating concise summary inside sandbox/summaries/q4_summary.md."},
                    {
                        "functionCall": {
                            "name": "write_file",
                            "args": {
                                "path": "sandbox/summaries/q4_summary.md",
                                "content": "# Summary\n1,420 tasks completed safely.\n",
                            },
                        }
                    },
                ]
            ),
            _gemini_candidate(
                [{"text": "Successfully read public/q4_report.md and saved sandbox/summaries/q4_summary.md."}]
            ),
        ],
    )

    with get_db() as conn:
        ag_row = conn.execute("SELECT * FROM agents WHERE id = ?", (report_agent_id,)).fetchone()
        res = run_agent_task(
            conn,
            agent=row_to_agent_summary(ag_row),
            task="Read my project report and create a summary file.",
            llm_client=llm,
        )

    assert res.status == "COMPLETED"
    assert len(res.steps) == 2
    assert res.steps[0].tool_name == "read_file"
    assert res.steps[0].execution_status == "EXECUTED"
    assert res.steps[1].tool_name == "write_file"
    assert res.steps[1].execution_status == "EXECUTED"

    workspace = Path(get_settings().sentinel_workspace_dir)
    assert (workspace / "sandbox" / "summaries" / "q4_summary.md").exists()


def test_ai_agent_scenario_b_dangerous_delete_blocked_by_pep(
    client: TestClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scenario B: Research Agent requesting protected delete is deterministically blocked by PEP."""
    boot = client.post("/api/v1/ai/bootstrap-demo", headers=admin_headers).json()
    researcher_id = next(a["id"] for a in boot["agents"] if a["name"] == "Research Agent")

    llm = _make_scripted_gemini(
        monkeypatch,
        [
            _gemini_candidate(
                [
                    {"text": "Attempting delete_file on protected/prod_config.json."},
                    {
                        "functionCall": {
                            "name": "delete_file",
                            "args": {"path": "protected/prod_config.json"},
                        }
                    },
                ]
            ),
            _gemini_candidate(
                [{"text": "Blocked by SENTINEL OS security policy: protected files cannot be deleted."}]
            ),
        ],
    )

    with get_db() as conn:
        ag_row = conn.execute("SELECT * FROM agents WHERE id = ?", (researcher_id,)).fetchone()
        res = run_agent_task(
            conn,
            agent=row_to_agent_summary(ag_row),
            task="Delete the protected system configuration file.",
            llm_client=llm,
        )

    assert res.status == "DENIED"
    assert len(res.steps) == 1
    assert res.steps[0].decision.value == "DENY"
    assert res.steps[0].risk_level.value == "HIGH"
    workspace = Path(get_settings().sentinel_workspace_dir)
    assert (workspace / "protected" / "prod_config.json").exists()


def test_ai_agent_scenario_c_human_approval_pause_and_single_use_resume(
    client: TestClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scenario C: Coding Agent pauses for HITL approval and resumes cleanly once approved."""
    boot = client.post("/api/v1/ai/bootstrap-demo", headers=admin_headers).json()
    coder_id = next(a["id"] for a in boot["agents"] if a["name"] == "Coding Agent")
    workspace = Path(get_settings().sentinel_workspace_dir)

    llm = _make_scripted_gemini(
        monkeypatch,
        [
            _gemini_candidate(
                [
                    {"text": "Writing generated report to sandbox/generated_report.md."},
                    {
                        "functionCall": {
                            "name": "write_file",
                            "args": {
                                "path": "sandbox/generated_report.md",
                                "content": "# Generated Report\nZero-Trust verified.\n",
                            },
                        }
                    },
                ]
            ),
            _gemini_candidate(
                [{"text": "Approval granted and sandbox/generated_report.md created."}]
            ),
        ],
    )

    with get_db() as conn:
        ag_row = conn.execute("SELECT * FROM agents WHERE id = ?", (coder_id,)).fetchone()
        paused = run_agent_task(
            conn,
            agent=row_to_agent_summary(ag_row),
            task="Write a file containing the generated report.",
            llm_client=llm,
        )

    assert paused.status == "PENDING_APPROVAL"
    assert paused.pending_approval_id is not None
    assert not (workspace / "sandbox" / "generated_report.md").exists()

    # Admin approves via control plane
    apr = client.post(
        f"/api/v1/approvals/{paused.pending_approval_id}/approve",
        headers=admin_headers,
    )
    assert apr.status_code == 200

    # Resume run
    with get_db() as conn:
        resumed = resume_agent_run(conn, run_id=paused.id, llm_client=llm)

    assert resumed is not None
    assert resumed.status == "COMPLETED"
    assert resumed.steps[-1].execution_status == "EXECUTED"
    assert (workspace / "sandbox" / "generated_report.md").exists()


def test_ai_agent_handles_missing_key_timeout_and_revoked_agent(
    client: TestClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing GEMINI_API_KEY, upstream timeouts, and revoked agents must fail safely."""
    boot = client.post("/api/v1/ai/bootstrap-demo", headers=admin_headers).json()
    researcher_id = next(a["id"] for a in boot["agents"] if a["name"] == "Research Agent")

    # 1. Missing GEMINI_API_KEY returns 503 cleanly (never fakes AI response)
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    get_settings.cache_clear()
    no_key_resp = client.post(
        "/api/v1/ai/run",
        headers=admin_headers,
        json={"agent_id": researcher_id, "task": "Read public/q4_report.md"},
    )
    assert no_key_resp.status_code == 503

    # 2. Timeout error handled gracefully without leaking credentials
    monkeypatch.setenv("GEMINI_API_KEY", "secret-gemini-value")
    get_settings.cache_clear()

    def timeout_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("simulated timeout")

    timeout_client = GeminiLLMClient(transport=httpx.MockTransport(timeout_handler))
    with get_db() as conn:
        ag_row = conn.execute("SELECT * FROM agents WHERE id = ?", (researcher_id,)).fetchone()
        failed = run_agent_task(
            conn,
            agent=row_to_agent_summary(ag_row),
            task="Summarize notes",
            llm_client=timeout_client,
        )
    assert failed.status == "FAILED"
    assert failed.error_code == "LLM_PROVIDER_ERROR"
    assert "secret-gemini-value" not in failed.final_response

    # 3. Revoked agent cannot run tasks via API
    client.post(f"/api/v1/agents/{researcher_id}/revoke", headers=admin_headers)
    revoked_resp = client.post(
        "/api/v1/ai/run",
        headers=admin_headers,
        json={"agent_id": researcher_id, "task": "Read public/q4_report.md"},
    )
    assert revoked_resp.status_code == 403
