"""Tamper-evident SHA-256 hash-chained audit logging & external checkpoint verification."""

from datetime import datetime, timezone
import hashlib
import hmac
import json
import sqlite3
import threading
from typing import Any

from app.config import get_effective_hmac_key, get_settings


GENESIS_HASH = "0" * 64
_CHECKPOINT_LOCK = threading.Lock()


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def compute_entry_hash(
    *,
    seq: int,
    timestamp: str,
    agent_id: str | None,
    agent_name: str | None,
    event_type: str,
    action: str | None,
    resource: str | None,
    decision: str,
    reason: str,
    metadata_json: str,
    prev_hash: str,
) -> str:
    """Compute canonical SHA-256 digest binding all fields and the previous hash."""
    payload = json.dumps(
        {
            "seq": seq,
            "timestamp": timestamp,
            "agent_id": agent_id,
            "agent_name": agent_name,
            "event_type": event_type,
            "action": action,
            "resource": resource,
            "decision": decision,
            "reason": reason,
            "metadata_json": metadata_json,
            "prev_hash": prev_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _sign_checkpoint(seq: int, entry_hash: str, timestamp: str) -> str:
    key = get_effective_hmac_key().encode("utf-8")
    msg = f"{seq}:{entry_hash}:{timestamp}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def write_external_checkpoint(*, seq: int, entry_hash: str, timestamp: str) -> None:
    """Append an HMAC-signed integrity anchor to the external checkpoint file."""
    cp_path = get_settings().resolved_checkpoint_path()
    cp_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "seq": seq,
        "entry_hash": entry_hash,
        "timestamp": timestamp,
        "hmac": _sign_checkpoint(seq, entry_hash, timestamp),
    }
    line = json.dumps(record, separators=(",", ":")) + "\n"
    with _CHECKPOINT_LOCK:
        with cp_path.open("a", encoding="utf-8") as fh:
            fh.write(line)
            fh.flush()


def record_audit_event(
    conn: sqlite3.Connection,
    *,
    event_type: str,
    decision: str,
    reason: str,
    agent_id: str | None = None,
    agent_name: str | None = None,
    action: str | None = None,
    resource: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> int:
    """Persist a hash-chained append-only audit entry and external HMAC checkpoint."""
    ts = utc_now_iso()
    metadata_json = json.dumps(metadata or {}, sort_keys=True, separators=(",", ":"))

    last_row = conn.execute(
        "SELECT seq, entry_hash FROM audit_logs ORDER BY seq DESC, id DESC LIMIT 1"
    ).fetchone()
    if last_row is None:
        next_seq = 1
        prev_hash = GENESIS_HASH
    else:
        next_seq = int(last_row["seq"]) + 1
        prev_hash = str(last_row["entry_hash"])

    entry_hash = compute_entry_hash(
        seq=next_seq,
        timestamp=ts,
        agent_id=agent_id,
        agent_name=agent_name,
        event_type=event_type,
        action=action,
        resource=resource,
        decision=decision,
        reason=reason,
        metadata_json=metadata_json,
        prev_hash=prev_hash,
    )

    cursor = conn.execute(
        """
        INSERT INTO audit_logs (
            seq, timestamp, agent_id, agent_name, event_type,
            action, resource, decision, reason, metadata_json, prev_hash, entry_hash
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            next_seq,
            ts,
            agent_id,
            agent_name,
            event_type,
            action,
            resource,
            decision,
            reason,
            metadata_json,
            prev_hash,
            entry_hash,
        ),
    )
    write_external_checkpoint(seq=next_seq, entry_hash=entry_hash, timestamp=ts)
    return int(cursor.lastrowid)


def verify_audit_integrity(conn: sqlite3.Connection) -> dict[str, Any]:
    """
    Verify hash chain linkage, monotonic sequence numbers, SQLite append-only triggers,
    and external HMAC-signed checkpoints to detect modification, deletion, reordering,
    or full-chain rewriting.
    """
    alerts: list[str] = []
    rows = conn.execute("SELECT * FROM audit_logs ORDER BY id ASC").fetchall()

    # 1. Verify SQLite append-only triggers remain installed
    triggers = {
        r["name"]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'audit_logs'"
        ).fetchall()
    }
    triggers_present = {"prevent_audit_update", "prevent_audit_delete"}.issubset(triggers)
    if not triggers_present:
        alerts.append("SQLite append-only protection triggers are missing from audit_logs")

    # 2. Verify hash chain and contiguous sequence numbers
    expected_prev = GENESIS_HASH
    expected_seq = 1
    broken_at_id: int | None = None
    verified_records = 0
    db_hashes_by_seq: dict[int, str] = {}

    for row in rows:
        row_id = int(row["id"])
        row_seq = int(row["seq"])
        if row_seq != expected_seq:
            alerts.append(
                f"Sequence gap or reordering detected at id={row_id}: expected seq={expected_seq}, got seq={row_seq}"
            )
            if broken_at_id is None:
                broken_at_id = row_id
        if row["prev_hash"] != expected_prev:
            alerts.append(f"Broken prev_hash link at seq={row_seq} (id={row_id})")
            if broken_at_id is None:
                broken_at_id = row_id

        recomputed = compute_entry_hash(
            seq=row_seq,
            timestamp=row["timestamp"],
            agent_id=row["agent_id"],
            agent_name=row["agent_name"],
            event_type=row["event_type"],
            action=row["action"],
            resource=row["resource"],
            decision=row["decision"],
            reason=row["reason"],
            metadata_json=row["metadata_json"],
            prev_hash=row["prev_hash"],
        )
        if not hmac.compare_digest(row["entry_hash"], recomputed):
            alerts.append(f"Record payload tampered at seq={row_seq} (id={row_id}): hash mismatch")
            if broken_at_id is None:
                broken_at_id = row_id
        elif row_seq == expected_seq and row["prev_hash"] == expected_prev:
            verified_records += 1

        db_hashes_by_seq[row_seq] = row["entry_hash"]
        expected_prev = row["entry_hash"]
        expected_seq = row_seq + 1

    # 3. Cross-check against external HMAC-signed checkpoint file
    cp_path = get_settings().resolved_checkpoint_path()
    checkpoint_verified = True
    if cp_path.exists():
        cp_entries: list[dict[str, Any]] = []
        with _CHECKPOINT_LOCK:
            lines = cp_path.read_text(encoding="utf-8").splitlines()
        for line_no, raw in enumerate(lines, start=1):
            if not raw.strip():
                continue
            try:
                cp = json.loads(raw)
                expected_hmac = _sign_checkpoint(int(cp["seq"]), cp["entry_hash"], cp["timestamp"])
                if not hmac.compare_digest(str(cp.get("hmac", "")), expected_hmac):
                    checkpoint_verified = False
                    alerts.append(f"External checkpoint HMAC invalid at line {line_no}")
                else:
                    cp_entries.append(cp)
            except Exception:
                checkpoint_verified = False
                alerts.append(f"Malformed external checkpoint entry at line {line_no}")

        if cp_entries:
            max_cp_seq = max(int(c["seq"]) for c in cp_entries)
            max_db_seq = max(db_hashes_by_seq.keys()) if db_hashes_by_seq else 0
            if max_db_seq < max_cp_seq:
                checkpoint_verified = False
                alerts.append(
                    f"Audit truncation detected: external checkpoint expects seq={max_cp_seq}, DB max seq={max_db_seq}"
                )
            for cp in cp_entries:
                c_seq = int(cp["seq"])
                if c_seq not in db_hashes_by_seq:
                    checkpoint_verified = False
                    alerts.append(f"Deleted audit record detected: seq={c_seq} exists in checkpoint but missing in DB")
                elif not hmac.compare_digest(db_hashes_by_seq[c_seq], cp["entry_hash"]):
                    checkpoint_verified = False
                    alerts.append(
                        f"Full-chain rewrite or modification detected at seq={c_seq}: DB hash differs from HMAC checkpoint"
                    )
                    if broken_at_id is None:
                        broken_at_id = c_seq
    elif len(rows) > 0:
        checkpoint_verified = False
        alerts.append("External audit checkpoint file missing while audit records exist")

    tampering_detected = len(alerts) > 0
    latest_seq = int(rows[-1]["seq"]) if rows else 0
    latest_hash = str(rows[-1]["entry_hash"]) if rows else None

    return {
        "intact": not tampering_detected,
        "tampering_detected": tampering_detected,
        "total_records": len(rows),
        "verified_records": verified_records,
        "latest_seq": latest_seq,
        "latest_hash": latest_hash,
        "checkpoint_verified": checkpoint_verified,
        "triggers_present": triggers_present,
        "alerts": alerts,
        "verified_at": utc_now_iso(),
        "broken_at_id": broken_at_id,
    }
