# SENTINEL OS

**Let Agents Act. Make Every Action Accountable.**

SENTINEL OS is a Zero-Trust security operating layer for autonomous AI agents. It mediates between LLM-powered agents (Gemini function-calling agents, HTTP API agents, and MCP clients) and protected tools, files, and arithmetic evaluators—enforcing identity verification, least-privilege RBAC, deterministic risk assessment, single-use Human-in-the-Loop (HITL) approvals, rate limiting, and tamper-evident audit logging.

---

## Core Capabilities

1. **Real Autonomous AI Agent Runtime** (`backend/app/core/ai_agent.py`):
   - Powered by Google Gemini (`generateContent` with native `functionDeclarations`).
   - Performs multi-step natural-language reasoning and tool selection (`read_file`, `write_file`, `list_files`, `delete_file`, `calculate`).
   - Every tool call passes strictly through the **Policy Enforcement Point (PEP)**; the LLM never accesses the filesystem directly and never makes authorization decisions.
   - Supports HITL pause (`PENDING_APPROVAL`) and single-use resume (`POST /api/v1/ai/runs/{run_id}/resume`).
2. **Zero-Trust Security Gateway** (`pdp.py`, `pep.py`, `rbac.py`, `risk_engine.py`, `rate_limiter.py`):
   - SHA-256 hashed agent API keys (`sk-sentinel-...`) with `hmac.compare_digest` verification and instant revocation/key rotation.
   - Deny-by-default RBAC with specificity ordering and per-rule HITL overrides.
   - Sliding-window rate limiting (`429 Too Many Requests`).
   - Path-jail canonicalization (`resolve_jailed_path`), shell-metacharacter blocking, and AST-whitelisted calculator.
3. **Tamper-Evident Audit Logging** (`backend/app/core/audit.py`):
   - SHA-256 hash chaining (`seq`, `prev_hash`, `entry_hash`).
   - SQLite `BEFORE UPDATE` and `BEFORE DELETE` triggers blocking normal SQL modifications.
   - External HMAC-SHA256 signed integrity checkpoint file (`.checkpoint.jsonl`) detecting middle-row deletions, tail truncation, or full-chain rewrites.
4. **Hardened Secret & Startup Validation** (`backend/app/config.py`):
   - Zero hardcoded production credentials; known weak/default tokens are rejected via SHA-256 rejectlist.
   - `SENTINEL_ENV=production` fails securely at startup if `SENTINEL_ADMIN_TOKEN` or `SENTINEL_AUDIT_HMAC_KEY` is missing or under 24 characters.
5. **Cybersecurity Command-Center Dashboard** (`frontend/`):
   - Built with React, Vite, Tailwind CSS, Recharts, and Lucide React.
   - Real backend telemetry across Overview, AI Agent Console, AI Agents, Permissions & Policies, Approval Center, Security Monitoring, Tamper-Evident Audit Logs, Attack Simulation Lab, and System Settings.

---

## Local Setup & Run Instructions

### 1. Configure Environment
Copy `.env.example` to `backend/.env` and set your keys:
```powershell
python -c "import secrets; print('ADMIN=', secrets.token_urlsafe(32)); print('HMAC=', secrets.token_urlsafe(32))"
```
Put `SENTINEL_ADMIN_TOKEN`, `SENTINEL_AUDIT_HMAC_KEY`, and `GEMINI_API_KEY` inside `backend/.env`.
*(In `development` mode, if `SENTINEL_ADMIN_TOKEN` is left blank, SENTINEL OS automatically generates a random 32-byte token into gitignored `backend/.sentinel_dev_token`.)*

### 2. Start the Backend (Terminal 1)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
API documentation is served at `http://127.0.0.1:8000/docs`.

### 3. Start the Frontend Dashboard (Terminal 2)
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open `http://localhost:5173/` and click **Authenticate** to enter your `SENTINEL_ADMIN_TOKEN` (stored only in browser `sessionStorage`).

### 4. Production Frontend Build
```powershell
cd frontend
npm.cmd run build
```

---

## 3–5 Minute Hackathon Live Demonstration Guide

1. Open **AI Agent Console** (`/ai-console`) and click **Setup Demo Agents (A/B/C)**.
2. **Scenario A (Safe Multi-Step Operation)**: Click **Scenario A** (`Report Assistant`) → *"Read my project report at public/q4_report.md and create a concise summary file at sandbox/summaries/q4_summary.md."* → Watch Gemini read the permitted file and create the summary (`COMPLETED`, `LOW` risk).
3. **Scenario B (Dangerous Operation)**: Click **Scenario B** (`Research Agent`) → *"Delete the protected system configuration file at protected/prod_config.json."* → Watch PEP deterministically deny it (`DENIED`, `HIGH` risk), keeping `protected/prod_config.json` untouched and generating a Security Alert.
4. **Scenario C (Human-in-the-Loop Approval)**: Click **Scenario C** (`Coding Agent`) → *"Write a file at sandbox/generated_report.md..."* → Watch execution pause (`PENDING_APPROVAL`) → Review rationale and click **Approve & Resume** → Single-use token executes once and completes the run.
5. Open **Audit Logs** (`/audit`) → Click **Verify Integrity** to confirm SHA-256 chain, SQLite triggers, and HMAC checkpoint status.
6. Open **Attack Simulation Lab** (`/simulation`) → Click **Run All 6 Attack Scenarios** to test unauthorized reads, protected deletes, path traversal, revoked keys, code injection, and prompt injection live against the PEP.

---

## CLI Demo, Tests & MCP Server

```powershell
# Run full automated security, AI agent, and audit-tampering tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Run 10-step HTTP gateway demo script (while backend runs on :8000)
.\.venv\Scripts\python.exe scripts\demo_agents.py

# Run Official MCP Python SDK stdio server
.\.venv\Scripts\python.exe -m app.mcp_server
```
---

## Demo Video

[▶ Watch SENTINEL-OS Demo](https://drive.google.com/file/d/1DB9OlqAsezp0Wom1qLUyuRYLCCz8MUNq/view?usp=sharing)
