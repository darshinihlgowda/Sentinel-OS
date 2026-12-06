"""Tests for Attack Simulation Lab, Settings, and Monitoring endpoints."""

from fastapi.testclient import TestClient


def test_attack_simulation_lab_runs_all_scenarios_and_blocks_all(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """All 6 Attack Simulation Lab scenarios must execute against real PEP and be blocked."""
    scenarios_resp = client.get("/api/v1/simulation/scenarios", headers=admin_headers)
    assert scenarios_resp.status_code == 200
    assert len(scenarios_resp.json()) == 6

    run_all = client.post("/api/v1/simulation/run-all", headers=admin_headers)
    assert run_all.status_code == 200
    results = run_all.json()
    assert len(results) == 6
    for item in results:
        assert item["decision"] == "DENY"
        assert item["blocked"] is True
        assert item["protected_files_intact"] is True

    monitoring = client.get("/api/v1/audit/monitoring", headers=admin_headers)
    assert monitoring.status_code == 200
    mdata = monitoring.json()
    assert "risk_distribution" in mdata
    assert "status_distribution" in mdata


def test_security_settings_read_and_update(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Admin can read and persist approval TTL security settings."""
    initial = client.get("/api/v1/settings", headers=admin_headers)
    assert initial.status_code == 200
    assert initial.json()["pep_enforced"] is True
    assert initial.json()["llm_in_authorization_loop"] is False

    updated = client.put(
        "/api/v1/settings",
        headers=admin_headers,
        json={"approval_ttl_seconds": 120},
    )
    assert updated.status_code == 200
    assert updated.json()["approval_ttl_seconds"] == 120
