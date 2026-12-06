## Demo video
[Watch Full Demo Video-Click Here](https://drive.google.com/file/d/1iP7U7VJYCEQypod-wzAB7da1ShvtSuGE/view?usp=sharing)


# SENTINEL OS

**Let Agents Act. Make Every Action Accountable.**

SENTINEL OS is a Zero-Trust security operating layer for autonomous AI agents. It acts as deterministic middleware between AI agents (HTTP or MCP clients) and protected tools, files, and arithmetic resources—enforcing authentication, least-privilege RBAC, risk classification, Human-in-the-Loop (HITL) approvals, and immutable audit logging.

---

## Architecture

```text
AI Agents (HTTP / MCP Python SDK)
   │  X-Agent-Key
   ▼
API Gateway & Auth (SHA-256 + hmac.compare_digest)
   │
   ▼
Policy Enforcement Point (PEP: core/pep.py) ──► Policy Decision Point (PDP: core/pdp.py)
   │                                              ├─ Strict Pydantic Argument Validation
   │                                              ├─ Least-Privilege RBAC (core/rbac.py)
   │                                              ├─ Risk Engine: LOW / MEDIUM / HIGH (core/risk_engine.py)
   │                                              └─ HITL Action-Hash & Anti-Replay (core/approval_manager.py)
   ├── DENY ──────────────► Audit Log (SQLite)
   ├── REQUIRE_APPROVAL ──► Approval Queue (Admin Dashboard)
   └── ALLOW (PEP Cap) ───► Controlled Tool Registry (Jailed Files + AST Calculator)
```

---

## Quick Start

### 1. Backend (FastAPI + SQLite + MCP)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend (React + Vite + Tailwind)
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open `http://localhost:5173` and connect using your `SENTINEL_ADMIN_TOKEN` (see `.env.example` for the local dev token).

### 3. Run Security Tests & 10-Step Demo
```powershell
# Automated security & E2E test suite
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Live 10-step Research + Coding Agent demonstration (while backend runs on :8000)
.\.venv\Scripts\python.exe scripts\demo_agents.py
```

### 4. MCP Server Interoperability
```powershell
cd backend
.\.venv\Scripts\python.exe -m app.mcp_server
```
See [SECURITY_TEST_REPORT.md](SECURITY_TEST_REPORT.md) for the verified security test matrix.
