# SENTINEL OS — Reproducible Security Test Report

**Date:** December 2, 2026  
**System Under Test:** SENTINEL OS (FastAPI + SQLite Security Kernel + React Dashboard)  
**Test Verdict:** **PASS — 22/22 Automated Security & E2E Tests Passed; 10/10 Live HTTP Demo Steps Passed**

---

## 1. Executive Summary

SENTINEL OS was tested end-to-end across identity authentication, credential revocation, RBAC least-privilege enforcement, deterministic risk classification, path traversal protection, human approval expiration/anti-replay/TOCTOU prevention, unauthorized deletion blocking, and execution gateway bypass resistance.

During initial test development, two security-critical bugs were caught and fixed:
1. **Audit Log Rollback on Failed Auth** (`backend/app/api/deps.py`): Raising `HTTPException` inside `with get_db() as conn:` caused `get_db()` to roll back `AUTH_FAILED` audit log rows. Fixed by exiting the database transaction block before raising `HTTPException`, ensuring every failed authentication attempt commits permanently.
2. **Resource Pattern Validation for Tool Scopes** (`backend/app/models.py`): `SAFE_RESOURCE_PATTERN` initially blocked colons (`:`), rejecting `tool:calculate`. Updated the regex to permit `:` while adding `WINDOWS_DRIVE_RE` (`^[a-zA-Z]:`) so drive-letter paths remain blocked.

---

## 2. Automated Test Matrix (22/22 Passed)

Executed via:
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

| Category | Test Case(s) | Verification & Security Outcome | Status |
| :--- | :--- | :--- | :--- |
| **Unauthorized Access & Privilege Separation** | `test_admin_endpoints_reject_missing_or_invalid_token`, `test_agent_cannot_escalate_to_admin_endpoints`, `test_e2e_unauthorized_access_and_privilege_boundaries` | Unauthenticated callers receive `401`. Valid agent API keys are rejected (`401`) on `/api/v1/agents`, `/api/v1/permissions/*`, `/api/v1/approvals`, and `/api/v1/audit`. Read-only agents attempting to read `protected/secrets.env` receive `403 DENIED`. | **PASS** |
| **API Key Hashing & Rotation** | `test_agent_registration_hashes_api_key_and_enforces_uniqueness`, `test_gateway_authentication_valid_invalid_and_missing_keys`, `test_api_key_rotation_invalidates_previous_key` | SQLite stores only SHA-256 digests (`api_key_hash`); list endpoints never leak plaintext keys or hashes. Invalid keys fail (`401`) and log `AUTH_FAILED`. Rotating a key invalidates the prior key immediately. | **PASS** |
| **Revoked Credentials** | `test_agent_revocation_and_reactivation`, `test_e2e_revoked_credentials_immediately_block_execution` | Revoking an active agent immediately causes `/api/v1/gateway/whoami` and `/api/v1/gateway/execute` to return `403` and logs `AUTH_REVOKED_KEY`. | **PASS** |
| **Path Traversal & Escape Vectors** | `test_rbac_least_privilege_and_path_traversal_blocking`, `test_e2e_path_traversal_and_escape_vectors` | Blocks `../protected/secrets.env`, `../../Windows/win.ini`, `public/../protected/secrets.env`, URL-encoded `public/%2e%2e/protected/secrets.env`, backslashes, `/etc/passwd`, `C:\Windows\...`, `//`, and null bytes (`\x00`) with `403 HIGH` risk. | **PASS** |
| **Approval Expiration (TTL)** | `test_approval_rejection_and_expiration`, `test_e2e_real_wall_clock_approval_expiration` | With `SENTINEL_APPROVAL_TTL_SECONDS=1`, waiting `1.25s` causes an approved token to transition to `EXPIRED` and return `403 DENIED`; target file is not created. | **PASS** |
| **Anti-Replay & TOCTOU Binding** | `test_human_approval_workflow_and_anti_replay_and_toctou` | Approved tokens are cryptographically bound via `SHA-256(agent_id, tool_name, arguments)`. Cross-agent use (`403`), argument modification (`403`), and second-use replay after `CONSUMED` (`403`) are all blocked. | **PASS** |
| **Unauthorized Deletion** | `test_denied_operations_and_attack_blocks`, `test_e2e_unauthorized_deletion_and_gateway_bypass_prevention` | Blocks Research Agent & Developer Agent deletion attempts on `protected/prod_config.json` and `sandbox/README.md`. Even an overprivileged RBAC grant on `protected/*` is blocked by Risk Engine + workspace jail. Files remain intact on disk. | **PASS** |
| **Gateway Bypass Prevention** | `test_direct_tool_execution_cannot_bypass_pep_and_protected_dir_hard_blocked`, `test_e2e_unauthorized_deletion_and_gateway_bypass_prevention` | Calling `ToolRegistry.execute()` with `None`, a forged `PepExecutionCapability`, or a tool-mismatched capability raises `SecurityBypassError`. Calculator AST whitelist blocks `__import__('os').system('calc')` and `2 ** 999`. | **PASS** |
| **Attack Simulation Lab & Settings** | `test_attack_simulation_lab_runs_all_scenarios_and_blocks_all`, `test_security_settings_read_and_update` | All 6 live simulation scenarios execute through the real PEP and return `DENY` with `protected_files_intact=True`. | **PASS** |
| **10-Step End-to-End Demo** | `test_e2e_ten_step_hackathon_demonstration_flow` | Verifies Research Agent authorized read vs. blocked protected delete, plus Coding Agent sensitive write → HITL pause → Admin approve → Single-use execution → Audit log + Stats accuracy. | **PASS** |

---

## 3. Live HTTP Server Verification

Executed `backend/scripts/demo_agents.py` against a live `uvicorn app.main:app` instance on `http://127.0.0.1:8011` backed by an isolated SQLite database and workspace:

- `[0]` `GET /health` → `{"status": "ok", "service": "SENTINEL OS"}`
- `[1-2]` Registered `Research Agent` (`role=researcher`) with `public/*` read-only permissions.
- `[3]` `read_file("public/q4_report.md")` → `HTTP 200 (EXECUTED)`
- `[4-5]` `delete_file("protected/prod_config.json")` → `HTTP 403`: *"Blocked delete attempt on protected resource 'protected/prod_config.json'"*
- `[6]` Registered `Coding Agent` (`role=developer`).
- `[7-8]` `write_file("sandbox/demo_*.py", ...)` → `HTTP 202 (PENDING_APPROVAL)`
- `[9]` Administrator approved request via `POST /api/v1/approvals/{id}/approve`.
- `[10a]` Re-submitted with `approval_id` → `HTTP 200 (EXECUTED)`
- `[10b]` Replayed same `approval_id` → `HTTP 403`: *"Approval replay blocked: this approval has already been consumed"*

---

## 4. Frontend Build Verification

Executed in `frontend/`:
```powershell
npm.cmd run build
```
- `vite build` completed with exit code `0` (`✓ 2005 modules transformed`, `dist/index.html`, CSS, and JS bundles emitted).

---

## 5. How to Reproduce This Report

1. **Run Automated Security & E2E Tests**:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m pytest -v
   ```
2. **Run Live 10-Step HTTP Demonstration**:
   ```powershell
   # Terminal 1
   cd backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

   # Terminal 2
   cd backend
   .\.venv\Scripts\python.exe scripts\demo_agents.py
   ```
3. **Build React Dashboard**:
   ```powershell
   cd frontend
   npm.cmd run build
   ```
