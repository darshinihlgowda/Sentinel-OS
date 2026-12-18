"""Admin endpoints for viewing immutable security audit logs."""

from fastapi import APIRouter, Depends, Query

from app.api.deps import require_admin
from app.core.approval_manager import expire_stale_approvals
from app.core.audit import verify_audit_integrity
from app.database import get_db
from app.models import AuditIntegrityReport, AuditLogEntry, DashboardStatsResponse

router = APIRouter(
    prefix="/api/v1/audit",
    tags=["Audit Logs"],
    dependencies=[Depends(require_admin)],
)


@router.get("", response_model=list[AuditLogEntry])
def list_audit_logs(
    agent_id: str | None = Query(default=None),
    decision: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[AuditLogEntry]:
    """Fetch recent audit log records with optional filters."""
    clauses: list[str] = []
    params: list[object] = []

    if agent_id:
        clauses.append("agent_id = ?")
        params.append(agent_id)
    if decision:
        clauses.append("decision = ?")
        params.append(decision.upper())

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT id, seq, timestamp, agent_id, agent_name, event_type,
               action, resource, decision, reason, metadata_json, prev_hash, entry_hash
        FROM audit_logs
        {where_sql}
        ORDER BY id DESC
        LIMIT ?
    """
    params.append(limit)

    with get_db() as conn:
        rows = conn.execute(query, params).fetchall()
        return [AuditLogEntry(**dict(r)) for r in rows]


@router.get("/verify", response_model=AuditIntegrityReport)
def verify_audit_chain() -> AuditIntegrityReport:
    """Cryptographically verify the audit log hash chain, triggers, and external HMAC checkpoint."""
    with get_db() as conn:
        report = verify_audit_integrity(conn)
        return AuditIntegrityReport(**report)


@router.get("/alerts")
def get_security_alerts(limit: int = Query(default=25, ge=1, le=100)) -> list[dict]:
    """Return real-time security alerts including tampering, blocks, rate limits, and pending approvals."""
    alerts: list[dict] = []
    with get_db() as conn:
        integrity = verify_audit_integrity(conn)
        if integrity["tampering_detected"]:
            for idx, msg in enumerate(integrity["alerts"]):
                alerts.append(
                    {
                        "id": f"tamper-{idx}",
                        "severity": "CRITICAL",
                        "category": "AUDIT_TAMPERING",
                        "agent_name": "Audit Subsystem",
                        "message": msg,
                        "timestamp": integrity["verified_at"],
                    }
                )

        rows = conn.execute(
            """
            SELECT id, timestamp, agent_name, event_type, action, resource, decision, reason
            FROM audit_logs
            WHERE decision IN ('DENY', 'PENDING')
               OR event_type IN ('RATE_LIMIT_EXCEEDED', 'AUTH_FAILED', 'AUTH_REVOKED_KEY', 'TOOL_DENIED')
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        for r in rows:
            alerts.append(
                {
                    "id": f"audit-{r['id']}",
                    "severity": "HIGH" if r["decision"] == "DENY" else "MEDIUM",
                    "category": r["event_type"],
                    "agent_name": r["agent_name"] or "Unauthenticated Caller",
                    "message": r["reason"],
                    "resource": r["resource"],
                    "timestamp": r["timestamp"],
                }
            )
    return alerts


@router.get("/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats() -> DashboardStatsResponse:
    """Compute real-time security and execution counts directly from SQLite."""
    with get_db() as conn:
        expire_stale_approvals(conn)
        agent_counts = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status = 'ACTIVE' THEN 1 ELSE 0 END) AS active
            FROM agents
            """
        ).fetchone()
        req_counts = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN execution_status = 'EXECUTED' THEN 1 ELSE 0 END) AS allowed,
                SUM(CASE WHEN execution_status = 'DENIED' THEN 1 ELSE 0 END) AS blocked
            FROM tool_requests
            """
        ).fetchone()
        pending_row = conn.execute(
            "SELECT COUNT(*) AS pending FROM approval_requests WHERE status = 'PENDING'"
        ).fetchone()

        return DashboardStatsResponse(
            registered_agents=int(agent_counts["total"] or 0),
            active_agents=int(agent_counts["active"] or 0),
            total_tool_requests=int(req_counts["total"] or 0),
            allowed_requests=int(req_counts["allowed"] or 0),
            blocked_requests=int(req_counts["blocked"] or 0),
            pending_approvals=int(pending_row["pending"] or 0),
        )


@router.get("/requests")
def list_tool_requests(
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict]:
    """Return recent tool execution requests processed by the PEP."""
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, agent_id, agent_name, tool_name, action, resource,
                   risk_level, decision, execution_status, reason, approval_id, created_at
            FROM tool_requests
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


@router.get("/monitoring")
def get_monitoring_metrics() -> dict:
    """Return real aggregated telemetry from SQLite for Security Monitoring charts."""
    with get_db() as conn:
        risk_rows = conn.execute(
            """
            SELECT risk_level, COUNT(*) AS count
            FROM tool_requests
            GROUP BY risk_level
            """
        ).fetchall()
        status_rows = conn.execute(
            """
            SELECT execution_status, COUNT(*) AS count
            FROM tool_requests
            GROUP BY execution_status
            """
        ).fetchall()
        tool_rows = conn.execute(
            """
            SELECT tool_name,
                   COUNT(*) AS total,
                   SUM(CASE WHEN execution_status = 'EXECUTED' THEN 1 ELSE 0 END) AS allowed,
                   SUM(CASE WHEN execution_status = 'DENIED' THEN 1 ELSE 0 END) AS denied,
                   SUM(CASE WHEN execution_status = 'PENDING_APPROVAL' THEN 1 ELSE 0 END) AS pending
            FROM tool_requests
            GROUP BY tool_name
            ORDER BY total DESC
            """
        ).fetchall()
        agent_rows = conn.execute(
            """
            SELECT agent_name,
                   COUNT(*) AS total,
                   SUM(CASE WHEN execution_status = 'EXECUTED' THEN 1 ELSE 0 END) AS allowed,
                   SUM(CASE WHEN execution_status = 'DENIED' THEN 1 ELSE 0 END) AS denied
            FROM tool_requests
            GROUP BY agent_id, agent_name
            ORDER BY total DESC
            LIMIT 8
            """
        ).fetchall()
        timeline_rows = conn.execute(
            """
            SELECT substr(created_at, 12, 5) AS bucket,
                   SUM(CASE WHEN execution_status = 'EXECUTED' THEN 1 ELSE 0 END) AS allowed,
                   SUM(CASE WHEN execution_status = 'DENIED' THEN 1 ELSE 0 END) AS denied,
                   SUM(CASE WHEN execution_status = 'PENDING_APPROVAL' THEN 1 ELSE 0 END) AS pending
            FROM tool_requests
            GROUP BY bucket
            ORDER BY MIN(created_at) ASC
            LIMIT 24
            """
        ).fetchall()

        risk_map = {"LOW": 0, "MEDIUM": 0, "HIGH": 0}
        for r in risk_rows:
            risk_map[r["risk_level"]] = int(r["count"])

        status_map = {"EXECUTED": 0, "DENIED": 0, "PENDING_APPROVAL": 0, "ERROR": 0}
        for r in status_rows:
            status_map[r["execution_status"]] = int(r["count"])

        return {
            "risk_distribution": [
                {"name": k, "value": v} for k, v in risk_map.items()
            ],
            "status_distribution": [
                {"name": k, "value": v} for k, v in status_map.items()
            ],
            "by_tool": [dict(r) for r in tool_rows],
            "by_agent": [dict(r) for r in agent_rows],
            "timeline": [dict(r) for r in timeline_rows],
        }
