"""Security-critical endpoint tests for Auth, Identity, and RBAC."""

from fastapi.testclient import TestClient

from app.core.auth import hash_api_key
from app.database import get_db


def _register_agent(
    client: TestClient,
    admin_headers: dict[str, str],
    name: str,
    role: str,
    apply_role_defaults: bool = True,
) -> dict:
    resp = client.post(
        "/api/v1/agents",
        headers=admin_headers,
        json={
            "name": name,
            "role": role,
            "description": f"Test {role} agent",
            "apply_role_defaults": apply_role_defaults,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_admin_endpoints_reject_missing_or_invalid_token(client: TestClient) -> None:
    """Admin endpoints must enforce X-Admin-Token and reject unauthenticated callers."""
    protected_calls = [
        ("GET", "/api/v1/agents"),
        ("POST", "/api/v1/agents"),
        ("GET", "/api/v1/permissions/roles"),
        ("GET", "/api/v1/audit"),
    ]
    for method, path in protected_calls:
        no_header = client.request(method, path)
        assert no_header.status_code == 401

        bad_header = client.request(method, path, headers={"X-Admin-Token": "wrong-token"})
        assert bad_header.status_code == 401


def test_agent_registration_hashes_api_key_and_enforces_uniqueness(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """API keys must be returned once, stored only as SHA-256 hashes, and never leaked on list."""
    reg = _register_agent(client, admin_headers, "Research Agent", "researcher")
    raw_key = reg["api_key"]
    agent_id = reg["agent"]["id"]

    assert agent_id.startswith("agt_")
    assert raw_key.startswith("sk-sentinel-")
    assert len(reg["permissions"]) == 2

    # Confirm database stores only the SHA-256 digest, never plaintext.
    with get_db() as conn:
        row = conn.execute(
            "SELECT api_key_hash, api_key_prefix FROM agents WHERE id = ?",
            (agent_id,),
        ).fetchone()
    assert row is not None
    assert row["api_key_hash"] == hash_api_key(raw_key)
    assert row["api_key_hash"] != raw_key
    assert row["api_key_prefix"] == raw_key[:16]

    # Confirm GET /api/v1/agents never exposes api_key or api_key_hash.
    listing = client.get("/api/v1/agents", headers=admin_headers)
    assert listing.status_code == 200
    body_text = listing.text
    assert raw_key not in body_text
    assert row["api_key_hash"] not in body_text

    # Duplicate name is rejected.
    dup = client.post(
        "/api/v1/agents",
        headers=admin_headers,
        json={"name": "research agent", "role": "researcher"},
    )
    assert dup.status_code == 409


def test_agent_cannot_escalate_to_admin_endpoints(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """A valid agent API key must never grant access to admin control-plane routes."""
    reg = _register_agent(client, admin_headers, "Untrusted Agent", "researcher")
    agent_key = reg["api_key"]

    res = client.get("/api/v1/agents", headers={"X-Admin-Token": agent_key})
    assert res.status_code == 401


def test_gateway_authentication_valid_invalid_and_missing_keys(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Agent gateway must authenticate valid keys and reject missing/malformed/wrong keys."""
    reg = _register_agent(client, admin_headers, "Auth Test Agent", "researcher")
    valid_key = reg["api_key"]

    assert client.get("/api/v1/gateway/whoami").status_code == 401
    assert (
        client.get("/api/v1/gateway/whoami", headers={"X-Agent-Key": "invalid-format"}).status_code
        == 401
    )
    assert (
        client.get(
            "/api/v1/gateway/whoami", headers={"X-Agent-Key": "sk-sentinel-not-real"}
        ).status_code
        == 401
    )

    ok = client.get("/api/v1/gateway/whoami", headers={"X-Agent-Key": valid_key})
    assert ok.status_code == 200
    assert ok.json()["id"] == reg["agent"]["id"]
    assert ok.json()["status"] == "ACTIVE"


def test_agent_revocation_and_reactivation(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Revoked agents must immediately lose gateway access until re-activated."""
    reg = _register_agent(client, admin_headers, "Revocable Agent", "researcher")
    agent_id = reg["agent"]["id"]
    agent_key = reg["api_key"]

    revoke_resp = client.post(f"/api/v1/agents/{agent_id}/revoke", headers=admin_headers)
    assert revoke_resp.status_code == 200
    assert revoke_resp.json()["status"] == "REVOKED"

    denied = client.get("/api/v1/gateway/whoami", headers={"X-Agent-Key": agent_key})
    assert denied.status_code == 403

    denied_auth = client.post(
        "/api/v1/gateway/authorize",
        headers={"X-Agent-Key": agent_key},
        json={"action": "read", "resource": "public/notes.txt"},
    )
    assert denied_auth.status_code == 403

    activate_resp = client.post(f"/api/v1/agents/{agent_id}/activate", headers=admin_headers)
    assert activate_resp.status_code == 200
    assert activate_resp.json()["status"] == "ACTIVE"

    restored = client.get("/api/v1/gateway/whoami", headers={"X-Agent-Key": agent_key})
    assert restored.status_code == 200


def test_api_key_rotation_invalidates_previous_key(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Rotating an agent's key must invalidate the old key immediately."""
    reg = _register_agent(client, admin_headers, "Rotation Agent", "researcher")
    agent_id = reg["agent"]["id"]
    old_key = reg["api_key"]

    rot = client.post(f"/api/v1/agents/{agent_id}/rotate-key", headers=admin_headers)
    assert rot.status_code == 200
    new_key = rot.json()["api_key"]
    assert new_key != old_key

    assert (
        client.get("/api/v1/gateway/whoami", headers={"X-Agent-Key": old_key}).status_code == 401
    )
    assert (
        client.get("/api/v1/gateway/whoami", headers={"X-Agent-Key": new_key}).status_code == 200
    )


def test_rbac_least_privilege_and_path_traversal_blocking(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """RBAC must enforce least privilege for read/write/delete and reject path traversals."""
    researcher = _register_agent(client, admin_headers, "Research Agent", "researcher")
    r_headers = {"X-Agent-Key": researcher["api_key"]}

    # Authorized read in public/*
    allow_read = client.post(
        "/api/v1/gateway/authorize",
        headers=r_headers,
        json={"action": "read", "resource": "public/q4_report.md"},
    )
    assert allow_read.status_code == 200
    assert allow_read.json()["allowed"] is True

    # Unauthorized write in public/*
    deny_write = client.post(
        "/api/v1/gateway/authorize",
        headers=r_headers,
        json={"action": "write", "resource": "public/q4_report.md"},
    )
    assert deny_write.status_code == 403
    assert deny_write.json()["detail"]["allowed"] is False

    # Unauthorized delete on protected file
    deny_delete = client.post(
        "/api/v1/gateway/authorize",
        headers=r_headers,
        json={"action": "delete", "resource": "protected/prod_config.json"},
    )
    assert deny_delete.status_code == 403

    # Path traversal attempts masquerading under public/* must be blocked
    for traversal in [
        "public/../protected/secrets.env",
        "public/..\\protected\\secrets.env",
        "/etc/passwd",
        "C:\\Windows\\System32\\drivers\\etc\\hosts",
        "public//q4_report.md",
    ]:
        resp = client.post(
            "/api/v1/gateway/authorize",
            headers=r_headers,
            json={"action": "read", "resource": traversal},
        )
        assert resp.status_code == 403, f"Traversal was not blocked: {traversal}"


def test_dynamic_permission_updates_and_specificity_carveout(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Custom agents start with zero permissions; explicit rules override broad wildcards."""
    custom = _register_agent(client, admin_headers, "Custom Agent", "custom")
    agent_id = custom["agent"]["id"]
    c_headers = {"X-Agent-Key": custom["api_key"]}

    # Default deny when agent has zero rules
    assert (
        client.post(
            "/api/v1/gateway/authorize",
            headers=c_headers,
            json={"action": "read", "resource": "sandbox/work.py"},
        ).status_code
        == 403
    )

    # Grant sandbox/* read+write, but restrict sandbox/locked.txt to read-only
    update_resp = client.put(
        f"/api/v1/permissions/agents/{agent_id}",
        headers=admin_headers,
        json={
            "rules": [
                {
                    "resource_pattern": "sandbox/*",
                    "can_read": True,
                    "can_write": True,
                    "can_delete": False,
                },
                {
                    "resource_pattern": "sandbox/locked.txt",
                    "can_read": True,
                    "can_write": False,
                    "can_delete": False,
                },
            ]
        },
    )
    assert update_resp.status_code == 200

    # sandbox/work.py allows write, denies delete
    assert (
        client.post(
            "/api/v1/gateway/authorize",
            headers=c_headers,
            json={"action": "write", "resource": "sandbox/work.py"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/gateway/authorize",
            headers=c_headers,
            json={"action": "delete", "resource": "sandbox/work.py"},
        ).status_code
        == 403
    )

    # Specific carve-out sandbox/locked.txt allows read, denies write
    assert (
        client.post(
            "/api/v1/gateway/authorize",
            headers=c_headers,
            json={"action": "read", "resource": "sandbox/locked.txt"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/gateway/authorize",
            headers=c_headers,
            json={"action": "write", "resource": "sandbox/locked.txt"},
        ).status_code
        == 403
    )


def test_audit_logs_capture_security_events(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Registrations, failed auth, allowed requests, and denials must appear in audit logs."""
    reg = _register_agent(client, admin_headers, "Audited Agent", "developer")
    a_headers = {"X-Agent-Key": reg["api_key"]}

    client.get("/api/v1/gateway/whoami", headers={"X-Agent-Key": "sk-sentinel-bad"})
    client.post(
        "/api/v1/gateway/authorize",
        headers=a_headers,
        json={"action": "write", "resource": "sandbox/main.py"},
    )
    client.post(
        "/api/v1/gateway/authorize",
        headers=a_headers,
        json={"action": "delete", "resource": "protected/db.sqlite"},
    )

    logs_resp = client.get("/api/v1/audit", headers=admin_headers)
    assert logs_resp.status_code == 200
    events = [entry["event_type"] for entry in logs_resp.json()]
    assert "AGENT_REGISTERED" in events
    assert "AUTH_FAILED" in events
    assert "ACCESS_ALLOWED" in events
    assert "ACCESS_DENIED" in events
