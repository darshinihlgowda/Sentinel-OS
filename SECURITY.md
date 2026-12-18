# SENTINEL OS — Security Architecture & Threat Model

## 1. Security Guarantees

| Control | Implementation | Threat Mitigated |
| :--- | :--- | :--- |
| **Admin Secret Validation** | `validate_security_config()` rejects known weak/legacy tokens (via SHA-256 rejectlist) and enforces `>=24`-char `SENTINEL_ADMIN_TOKEN` and `SENTINEL_AUDIT_HMAC_KEY` in `production` mode. | Credential stuffing / default credential exploitation |
| **Agent Identity & Key Storage** | 32-byte `secrets.token_urlsafe` API keys returned once at creation; only SHA-256 digests stored in SQLite and compared via `hmac.compare_digest`. | Database leak exposing plaintext credentials |
| **Privilege Separation** | Separate `require_admin` (`X-Admin-Token`) and `get_authenticated_agent` (`X-Agent-Key`) FastAPI dependencies. | Compromised agent escalating to admin routes |
| **Least-Privilege RBAC** | Deny-by-default rule matching sorted by pattern specificity (`_pattern_specificity`) so narrow restrictions override broad wildcards. | Excessive agent permissions |
| **Non-Bypassable PEP** | `ToolRegistry.execute()` requires a sealed `PepExecutionCapability` minted exclusively in `core/pep.py` after `PolicyOutcome.ALLOW`. | Direct tool invocation bypassing policy checks |
| **Workspace Jail & Traversal Defense** | Rejects `..`, `.`, `//`, null bytes, URL-encoded escapes, drive letters, and symlinks escaping `sentinel_workspace/`. `protected/*` mutations are hard-blocked in both Risk Engine and file handlers. | Arbitrary file read/write/delete & path traversal |
| **Command & Code Injection Defense** | Zero shell execution tools; `calculate` uses a strict Python `ast` arithmetic whitelist with bounded exponents; Risk Engine rejects shell metacharacters (`;`, `&`, `|`, `` ` ``, `$(`, `%3b`, etc.). | Shell injection / arbitrary code execution |
| **Single-Use HITL Approvals** | Bound via `SHA-256(agent_id, tool_name, canonical_args)`, enforced TTL expiration, and atomic `UPDATE ... WHERE status = 'APPROVED'` transition to `CONSUMED`. | Approval replay & TOCTOU argument tampering |
| **Sliding-Window Rate Limiting** | 60-second sliding-window limiter (`core/rate_limiter.py`) returning HTTP `429` + `Retry-After` and logging `RATE_LIMIT_EXCEEDED`. | Brute-force & runaway autonomous agent loops |
| **Sanitized Error Handling** | Global exception handler logs full tracebacks server-side and returns generic `{"detail": "Internal security gateway error"}` to clients. | Information disclosure via stack traces |

---

## 2. Tamper-Evident Audit Design & Honest Limitations

SENTINEL OS implements three layered defenses on `audit_logs`:
1. **Cryptographic Hash Chaining**: Every entry binds monotonic `seq`, timestamp, actor, event, decision, metadata, and `prev_hash` into `entry_hash` (`SHA-256`).
2. **SQLite Append-Only Triggers**: `prevent_audit_update` and `prevent_audit_delete` abort normal SQL `UPDATE`/`DELETE` operations.
3. **External HMAC-Signed Checkpoint** (`*.checkpoint.jsonl`): Each appended record writes an HMAC-SHA256-signed `{seq, entry_hash, timestamp, hmac}` anchor outside the SQLite database file.

**Honest Threat Boundary**: Hash chaining inside a single SQLite file does *not* by itself prevent an attacker with raw OS filesystem write access from dropping SQLite triggers and rewriting the entire database chain from genesis. That is why SENTINEL OS cross-checks SQLite against the external HMAC-signed checkpoint (and flags missing triggers), detecting middle deletions, tail truncation, and full-chain rewrites—provided the external checkpoint and `SENTINEL_AUDIT_HMAC_KEY` are stored on protected/write-once infrastructure in deployment.
