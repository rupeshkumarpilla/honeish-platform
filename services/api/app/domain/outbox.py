"""Transactional outbox with leasing (FOR UPDATE SKIP LOCKED), exponential backoff and a dead-letter state."""

from datetime import timedelta

from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.util import now
from app.models import OutboxEvent

MAX_ATTEMPTS = 8
LEASE_SECONDS = 120


def enqueue(db: Session, topic: str, aggregate_id: object, payload: dict, idempotency_key: str) -> None:
    """Idempotent: the same key is stored once, however often the business action is retried."""
    db.execute(
        insert(OutboxEvent)
        .values(topic=topic, aggregate_id=str(aggregate_id), payload=payload, idempotency_key=idempotency_key)
        .on_conflict_do_nothing(index_elements=["idempotency_key"])
    )


def lease(db: Session, topics: list[str] | None, limit: int = 20) -> list[OutboxEvent]:
    t = now()
    q = (
        select(OutboxEvent)
        .where(
            or_(
                (OutboxEvent.status.in_(["pending", "failed"])) & (OutboxEvent.available_at <= t),
                (OutboxEvent.status == "leased") & (OutboxEvent.leased_until < t),
            )
        )
        .order_by(OutboxEvent.available_at)
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    if topics:
        q = q.where(OutboxEvent.topic.in_(topics))
    events = list(db.scalars(q))
    for e in events:
        e.status = "leased"
        e.leased_until = t + timedelta(seconds=LEASE_SECONDS)
        e.attempts += 1
    db.commit()
    return events


def complete(db: Session, event: OutboxEvent, result: dict | None = None) -> None:
    event.status = "done"
    event.result = result or {}
    event.completed_at = now()
    event.last_error = None


def fail(db: Session, event: OutboxEvent, error: str, *, permanent: bool = False) -> None:
    event.last_error = error[:2000]
    if permanent or event.attempts >= MAX_ATTEMPTS:
        event.status = "dead"
        return
    event.status = "failed"
    event.available_at = now() + timedelta(seconds=min(30 * 2 ** (event.attempts - 1), 6 * 3600))


def retry(db: Session, event: OutboxEvent) -> None:
    event.status = "pending"
    event.attempts = 0
    event.available_at = now()
    event.last_error = None
