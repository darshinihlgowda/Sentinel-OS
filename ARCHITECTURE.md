# SENTINEL OS — System Architecture

## 1. High-Level Control & Data Flow

```text
  User Natural-Language Task               External Agent / MCP Client
              │                                         │
              ▼                                         │ (X-Agent-Key)
   ┌──────────────────────┐                             │
   │  AI Agent Runtime    │ (Gemini Function Calling)   │
   │  core/ai_agent.py    │                             │
   └──────────┬───────────┘                             │
              │ ToolCall (no direct FS/OS access)       │
              ▼                                         ▼
   ┌──────────────────────────────────────────────────────────────┐
   │           POLICY ENFORCEMENT POINT (PEP) — core/pep.py       │
   │  • Rate Limiting (core/rate_limiter.py)                      │
   │  • Calls PDP; NEVER executes unless outcome == ALLOW         │
   │  • Records tool_requests + hash-chained audit_logs           │
   └───────────────┬────────────────────────────────┬─────────────┘
                   │                                │
         (evaluates policy)               (mints PepExecutionCapability)
                   ▼                                ▼
   ┌───────────────────────────────┐    ┌─────────────────────────┐
   │  POLICY DECISION POINT (PDP)  │    │ CONTROLLED TOOL REGISTRY│
   │  core/pdp.py                  │    │ tools/registry.py       │
   │  1. Strict Pydantic Schema    │    │ • list_files (jailed)   │
   │  2. RBAC Check (core/rbac.py) │    │ • read_file (jailed)    │
   │  3. Risk Engine (risk_engine) │    │ • write_file (jailed)   │
   │  4. Single-Use HITL Approval  │    │ • delete_file (jailed)  │
   └───────────────────────────────┘    │ • calculate (AST only)  │
                                        └─────────────────────────┘
```

---

## 2. Trust Boundaries

1. **Control Plane (`/api/v1/agents`, `/permissions`, `/approvals`, `/audit`, `/ai`, `/simulation`, `/settings`)**:
   - Protected by `require_admin` (`X-Admin-Token` compared with `hmac.compare_digest` + failed-auth rate limiting).
   - Agent API keys are rejected (`401`) on all control-plane routes.
2. **Agent Gateway Plane (`/api/v1/gateway/*` & `app/mcp_server.py`)**:
   - Protected by `get_authenticated_agent` (`X-Agent-Key` hashed via SHA-256 and checked against `ACTIVE` status + sliding-window rate limit).
   - Agents can only list available tools, execute tools through the PEP, and inspect their own `approval_id` status.
3. **LLM Isolation Boundary**:
   - Gemini receives tool schemas and sanitized tool outputs (`functionResponse`).
   - Gemini never receives `SENTINEL_ADMIN_TOKEN`, never accesses SQLite directly, and never overrides PDP/PEP authorization decisions.

---

## 3. API Surface Summary

| Plane | Method & Endpoint | Purpose |
| :--- | :--- | :--- |
| System | `GET /health` | Service status, environment, audit integrity flag, Gemini readiness |
| AI Agent | `GET /api/v1/ai/status` | LLM model and key readiness (boolean only) |
| AI Agent | `POST /api/v1/ai/bootstrap-demo` | Idempotent creation of Research, Report Assistant, and Coding agents |
| AI Agent | `POST /api/v1/ai/run` | Execute natural-language task via Gemini + PEP |
| AI Agent | `POST /api/v1/ai/runs/{id}/resume` | Resume a paused `PENDING_APPROVAL` run after admin decision |
| AI Agent | `GET /api/v1/ai/runs` | List autonomous agent run traces |
| Agents | `POST/GET /api/v1/agents` | Register (one-time key) & list agents |
| Agents | `POST /api/v1/agents/{id}/revoke\|activate\|rotate-key` | Credential lifecycle management |
| Permissions | `GET /api/v1/permissions/roles` | Predefined RBAC role templates |
| Permissions | `GET/PUT /api/v1/permissions/agents/{id}` | Per-agent granular read/write/delete & HITL policy rules |
| Approvals | `GET /api/v1/approvals`, `POST .../approve\|reject` | HITL review queue with TTL & action-hash binding |
| Gateway | `POST /api/v1/gateway/execute` | PEP-enforced tool execution for external agents |
| Audit | `GET /api/v1/audit`, `/verify`, `/alerts`, `/stats`, `/monitoring` | Hash-chained logs, integrity check, alerts, and telemetry |
| Simulation | `GET /api/v1/simulation/scenarios`, `POST .../run\|run-all` | Live attack simulation runner |
| Settings | `GET/PUT /api/v1/settings` | Runtime approval TTL configuration |
