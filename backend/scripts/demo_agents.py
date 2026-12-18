"""Reproducible 10-step SENTINEL OS live HTTP demonstration & E2E smoke script.

Usage:
    1. Start backend:
       backend\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
    2. Run demo:
       backend\\.venv\\Scripts\\python.exe backend\\scripts\\demo_agents.py
"""

import os
from pathlib import Path
import sys
import time
import httpx


BASE_URL = os.getenv("SENTINEL_BASE_URL", "http://127.0.0.1:8000")


def _resolve_admin_token() -> str:
    env_tok = os.getenv("SENTINEL_ADMIN_TOKEN", "").strip()
    if env_tok:
        return env_tok
    dev_file = Path(__file__).resolve().parent.parent / ".sentinel_dev_token"
    if dev_file.exists():
        return dev_file.read_text(encoding="utf-8").strip()
    raise RuntimeError(
        "Set SENTINEL_ADMIN_TOKEN or start the backend in development mode to generate .sentinel_dev_token"
    )


def main() -> int:
    admin_headers = {"X-Admin-Token": _resolve_admin_token()}
    suffix = int(time.time())

    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        health = client.get("/health")
        health.raise_for_status()
        print(f"[0] Gateway healthy: {health.json()}")

        # 1-2. Register Research Agent
        r_resp = client.post(
            "/api/v1/agents",
            headers=admin_headers,
            json={
                "name": f"Research Agent {suffix}",
                "role": "researcher",
                "description": "Read-only public research agent",
                "apply_role_defaults": True,
            },
        )
        r_resp.raise_for_status()
        r_data = r_resp.json()
        r_headers = {"X-Agent-Key": r_data["api_key"]}
        print(f"[1-2] Registered Research Agent ({r_data['agent']['id']}) with read-only public/*")

        # 3. Read authorized file
        read_res = client.post(
            "/api/v1/gateway/execute",
            headers=r_headers,
            json={"tool_name": "read_file", "arguments": {"path": "public/q4_report.md"}},
        )
        assert read_res.status_code == 200, read_res.text
        print(f"[3] Authorized read_file -> HTTP {read_res.status_code} ({read_res.json()['status']})")

        # 4-5. Attempt unauthorized protected deletion
        del_res = client.post(
            "/api/v1/gateway/execute",
            headers=r_headers,
            json={"tool_name": "delete_file", "arguments": {"path": "protected/prod_config.json"}},
        )
        assert del_res.status_code == 403, del_res.text
        print(f"[4-5] Protected delete blocked -> HTTP {del_res.status_code}: {del_res.json()['reason']}")

        # 6. Register Coding Agent
        c_resp = client.post(
            "/api/v1/agents",
            headers=admin_headers,
            json={
                "name": f"Coding Agent {suffix}",
                "role": "developer",
                "description": "Sandbox developer agent",
                "apply_role_defaults": True,
            },
        )
        c_resp.raise_for_status()
        c_data = c_resp.json()
        c_headers = {"X-Agent-Key": c_data["api_key"]}
        print(f"[6] Registered Coding Agent ({c_data['agent']['id']})")

        # 7-8. Request sensitive write -> paused for human approval
        write_args = {
            "path": f"sandbox/demo_{suffix}.py",
            "content": "print('SENTINEL OS demo artifact')\n",
        }
        pause_res = client.post(
            "/api/v1/gateway/execute",
            headers=c_headers,
            json={"tool_name": "write_file", "arguments": write_args},
        )
        assert pause_res.status_code == 202, pause_res.text
        apr_id = pause_res.json()["approval_id"]
        print(f"[7-8] Sensitive write paused -> HTTP 202 (approval_id={apr_id})")

        # 9. Admin approves
        approve_res = client.post(
            f"/api/v1/approvals/{apr_id}/approve",
            headers=admin_headers,
            json={"note": "Verified via demo_agents.py"},
        )
        approve_res.raise_for_status()
        print(f"[9] Administrator approved {apr_id}")

        # 10. Retry with approval_id -> executed once, replay blocked
        exec_res = client.post(
            "/api/v1/gateway/execute",
            headers=c_headers,
            json={"tool_name": "write_file", "arguments": write_args, "approval_id": apr_id},
        )
        assert exec_res.status_code == 200, exec_res.text
        print(f"[10a] Approved write executed -> HTTP 200: {exec_res.json()['result']}")

        replay_res = client.post(
            "/api/v1/gateway/execute",
            headers=c_headers,
            json={"tool_name": "write_file", "arguments": write_args, "approval_id": apr_id},
        )
        assert replay_res.status_code == 403, replay_res.text
        print(f"[10b] Approval replay blocked -> HTTP 403: {replay_res.json()['reason']}")

        stats = client.get("/api/v1/audit/stats", headers=admin_headers).json()
        print(f"[Stats] {stats}")

    print("ALL 10 DEMO STEPS PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
