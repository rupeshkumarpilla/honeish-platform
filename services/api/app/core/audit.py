"""Tamper-evident audit trail: every row stores sha256(prev_hash + canonical row). Verify with `verify_chain`."""

import hashlib
import json
from datetime import UTC, datetime

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import AuditLog, SecurityEvent

GENESIS = "0" * 64
SENSITIVE_KEYS = {"password", "token", "secret", "cv", "message", "body", "phone", "email"}


def _scrub(detail: dict) -> dict:
    return {k: ("[redacted]" if k.lower() in SENSITIVE_KEYS else v) for k, v in (detail or {}).items()}


def _digest(
    prev_hash: str, at: datetime, actor: str, action: str, entity: str, entity_id: str | None, detail: dict
) -> str:
    canonical = json.dumps(
        [prev_hash, at.isoformat(), actor, action, entity, entity_id, detail],
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def record(
    db: Session,
    *,
    actor,
    action: str,
    entity: str,
    entity_id: object = None,
    detail: dict | None = None,
    severity: str = "info",
    fingerprint: str | None = None,
) -> AuditLog:
    """Append within the caller's transaction. A transaction-level advisory lock serialises the chain."""
    db.execute(text("SELECT pg_advisory_xact_lock(724001)"))
    prev = db.scalar(select(AuditLog.hash).order_by(AuditLog.id.desc()).limit(1)) or GENESIS
    at = datetime.now(UTC)
    actor_id = getattr(actor, "id", None)
    actor_label = getattr(actor, "email", None) or (actor if isinstance(actor, str) else "system")
    clean = _scrub(detail or {})
    eid = str(entity_id) if entity_id is not None else None
    row = AuditLog(
        at=at,
        actor_id=actor_id,
        actor_label=actor_label,
        action=action,
        entity=entity,
        entity_id=eid,
        detail=clean,
        severity=severity,
        ip_fingerprint=fingerprint,
        prev_hash=prev,
        hash=_digest(prev, at, actor_label, action, entity, eid, clean),
    )
    db.add(row)
    db.flush()
    return row


def verify_chain(db: Session) -> dict:
    prev = GENESIS
    count = 0
    for row in db.scalars(select(AuditLog).order_by(AuditLog.id)):
        expected = _digest(prev, row.at, row.actor_label, row.action, row.entity, row.entity_id, row.detail)
        if row.prev_hash != prev or row.hash != expected:
            return {"valid": False, "checked": count, "broken_at": row.id}
        prev = row.hash
        count += 1
    return {"valid": True, "checked": count, "broken_at": None}


def security_event(
    db: Session,
    kind: str,
    *,
    severity: str = "low",
    fingerprint: str | None = None,
    detail: dict | None = None,
) -> None:
    db.add(SecurityEvent(kind=kind, severity=severity, fingerprint=fingerprint, detail=_scrub(detail or {})))
