from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_event import AuditEvent

GENESIS_HASH = "0" * 64
SENSITIVE_KEYS = {
    "api_key",
    "gemini_api_key",
    "token",
    "secret",
    "password",
    "raw_phi",
    "ssn",
    "phone",
    "email",
}


@dataclass(frozen=True)
class AuditChainCheck:
    valid: bool
    checked_count: int
    broken_event_id: str | None = None
    reason: str | None = None


def redact_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Strip sensitive keys recursively before writing to the audit log."""
    cleaned: dict[str, Any] = {}
    for key, val in payload.items():
        if key.lower() in SENSITIVE_KEYS:
            cleaned[key] = "[REDACTED]"
        elif isinstance(val, dict):
            cleaned[key] = redact_payload(val)
        elif isinstance(val, list):
            cleaned[key] = [
                redact_payload(item) if isinstance(item, dict) else item for item in val
            ]
        else:
            cleaned[key] = val
    return cleaned


def compute_event_hash(
    *,
    prev_event_hash: str,
    event_type: str,
    actor_id: str,
    redacted_payload: dict[str, Any],
    schema_version: str,
    created_at: datetime,
    incident_id: uuid.UUID | None,
) -> str:
    ts = created_at.astimezone(timezone.utc).isoformat()
    canonical = json.dumps(
        {
            "prev_event_hash": prev_event_hash,
            "incident_id": str(incident_id) if incident_id else None,
            "event_type": event_type,
            "actor_id": actor_id,
            "redacted_payload": redacted_payload,
            "schema_version": schema_version,
            "created_at": ts,
        },
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def append_audit_event(
    db: Session,
    *,
    incident_id: uuid.UUID | None,
    event_type: str,
    actor_id: str,
    payload: dict[str, Any],
    schema_version: str = "1.0",
) -> AuditEvent:
    """Append a hash-chained audit event using row-level locking on the chain tip."""
    latest = db.execute(
        select(AuditEvent)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .limit(1)
        .with_for_update()
    ).scalar_one_or_none()

    prev_hash = latest.event_hash if latest is not None else GENESIS_HASH
    now = datetime.now(timezone.utc)
    safe_payload = redact_payload(payload)
    event_hash = compute_event_hash(
        prev_event_hash=prev_hash,
        event_type=event_type,
        actor_id=actor_id,
        redacted_payload=safe_payload,
        schema_version=schema_version,
        created_at=now,
        incident_id=incident_id,
    )

    record = AuditEvent(
        incident_id=incident_id,
        prev_event_hash=prev_hash,
        event_type=event_type,
        actor_id=actor_id,
        redacted_payload=safe_payload,
        schema_version=schema_version,
        created_at=now,
        event_hash=event_hash,
    )
    db.add(record)
    db.flush()
    return record


def verify_audit_chain(db: Session, *, incident_id: uuid.UUID | None = None) -> AuditChainCheck:
    """Verify the global audit hash chain (optionally reporting incident-scoped count)."""
    events = db.execute(
        select(AuditEvent).order_by(AuditEvent.created_at.asc(), AuditEvent.id.asc())
    ).scalars().all()

    expected_prev = GENESIS_HASH
    checked = 0
    for ev in events:
        if ev.prev_event_hash != expected_prev:
            return AuditChainCheck(
                valid=False,
                checked_count=checked,
                broken_event_id=str(ev.id),
                reason="prev_event_hash mismatch",
            )
        recomputed = compute_event_hash(
            prev_event_hash=ev.prev_event_hash,
            event_type=ev.event_type,
            actor_id=ev.actor_id,
            redacted_payload=ev.redacted_payload,
            schema_version=ev.schema_version,
            created_at=ev.created_at,
            incident_id=ev.incident_id,
        )
        if recomputed != ev.event_hash:
            return AuditChainCheck(
                valid=False,
                checked_count=checked,
                broken_event_id=str(ev.id),
                reason="event_hash mismatch (payload or metadata tampered)",
            )
        expected_prev = ev.event_hash
        if incident_id is None or ev.incident_id == incident_id:
            checked += 1

    return AuditChainCheck(valid=True, checked_count=checked)
