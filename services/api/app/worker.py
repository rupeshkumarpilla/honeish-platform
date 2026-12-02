"""Background worker: scheduled publishing, retention clean-up and housekeeping (Postgres-backed, no Redis).

uv run python -m app.worker            # loop every 60 s
"""

import argparse
import logging
import time
from datetime import timedelta

from sqlalchemy import delete

from app.core.util import get_setting, now
from app.db.session import get_sessionmaker
from app.domain.content import run_schedules
from app.models import AnalyticsEvent, IdempotencyKey, OutboxEvent, RateCounter, StaffSession

log = logging.getLogger("honeish.worker")


def housekeeping(db) -> dict:
    retention = get_setting(db, "analytics").get("retention_days", 395)
    t = now()
    out = {
        "analytics": db.execute(
            delete(AnalyticsEvent).where(AnalyticsEvent.at < t - timedelta(days=retention))
        ).rowcount,
        "rate": db.execute(delete(RateCounter).where(RateCounter.at < t - timedelta(days=2))).rowcount,
        "idempotency": db.execute(
            delete(IdempotencyKey).where(IdempotencyKey.created_at < t - timedelta(days=7))
        ).rowcount,
        "sessions": db.execute(
            delete(StaffSession).where(StaffSession.expires_at < t - timedelta(days=30))
        ).rowcount,
        "outbox": db.execute(
            delete(OutboxEvent).where(
                OutboxEvent.status == "done", OutboxEvent.completed_at < t - timedelta(days=90)
            )
        ).rowcount,
    }
    db.commit()
    return out


def tick() -> dict:
    with get_sessionmaker()() as db:
        return {"content": run_schedules(db), "housekeeping": housekeeping(db)}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    p = argparse.ArgumentParser()
    p.add_argument("--once", action="store_true")
    p.add_argument("--interval", type=int, default=60)
    args = p.parse_args()
    while True:
        try:
            log.info("tick %s", tick())
        except Exception:  # noqa: BLE001 - keep the worker alive; the error is logged with traceback
            log.exception("worker tick failed")
        if args.once:
            return
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
