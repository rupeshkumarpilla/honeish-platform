"""Small shared helpers: references, rate limiting, idempotency, feature flags, spam scoring."""

import re
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import IdempotencyKey, RateCounter, Setting

_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I


def reference(prefix: str) -> str:
    raw = "".join(secrets.choice(_ALPHABET) for _ in range(8))
    return f"{prefix}-{raw[:4]}-{raw[4:]}"


def now() -> datetime:
    return datetime.now(UTC)


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:150] or "item"


def check_rate(db: Session, bucket: str, fingerprint: str, limit: int, window_seconds: int) -> None:
    since = now() - timedelta(seconds=window_seconds)
    count = db.scalar(
        select(func.count())
        .select_from(RateCounter)
        .where(RateCounter.bucket == bucket, RateCounter.fingerprint == fingerprint, RateCounter.at >= since)
    )
    if count >= limit:
        raise ApiError(
            429,
            "rate_limited",
            "Too many requests. Please try again later.",
            headers={"Retry-After": str(window_seconds)},
        )
    db.add(RateCounter(bucket=bucket, fingerprint=fingerprint))
    if secrets.randbelow(50) == 0:  # opportunistic cleanup
        db.execute(delete(RateCounter).where(RateCounter.at < now() - timedelta(days=2)))


def idempotent_response(db: Session, scope: str, key: str | None) -> dict | None:
    if not key:
        return None
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,80}", key):
        raise ApiError(400, "bad_idempotency_key", "Idempotency-Key must be 8-80 URL-safe characters.")
    row = db.get(IdempotencyKey, key)
    if row and row.scope != scope:
        raise ApiError(409, "conflict", "Idempotency-Key was used for a different request.")
    return row.response if row else None


def remember_response(db: Session, scope: str, key: str | None, response: dict) -> None:
    if key:
        db.add(IdempotencyKey(key=key, scope=scope, response=response))


DEFAULT_SETTINGS: dict[str, tuple[dict, str]] = {
    "commerce": (
        {"cart": False, "checkout": False, "payments": False, "registration": False, "orders": False},
        "Ecommerce switches. All off: the website is catalogue-only.",
    ),
    "promotions": ({"enabled": False}, "Coupons and discounts stay inactive until approved."),
    "loyalty": (
        {"enabled": False, "enrolment": False, "transactions": False},
        "Loyalty platform (prepared, off).",
    ),
    "notifications": (
        {"status": "undecided", "channels": {}, "provider": None},
        "Notification architecture is undecided: nothing is sent until it is configured.",
    ),
    "customer_accounts": ({"enabled": False}, "Customer registration is not active."),
    "pricing": (
        {"show_prices": False, "show_wholesale_publicly": False},
        "Public price display. Only approved prices can ever be shown.",
    ),
    "inventory": ({"show_availability": False}, "Show ERPNext stock availability on the website."),
    "contact": (
        {
            "email": None,
            "phone": None,
            "whatsapp": None,
            "address": None,
            "hours": None,
            "grievance_officer": None,
        },
        "Approved business contact details (none confirmed yet).",
    ),
    "analytics": ({"enabled": True, "retention_days": 395}, "First-party, cookie-less analytics."),
    "spam": ({"min_seconds_on_form": 3, "blocked_terms": []}, "Form spam protection."),
}


def get_setting(db: Session, key: str) -> dict:
    row = db.get(Setting, key)
    if row is not None:
        return row.value
    return DEFAULT_SETTINGS.get(key, ({}, ""))[0]


def spam_score(text: str, elapsed_ms: int | None, honeypot: str | None, min_seconds: int) -> int:
    score = 0
    if honeypot:
        score += 100
    if elapsed_ms is not None and elapsed_ms < min_seconds * 1000:
        score += 60
    links = len(re.findall(r"https?://", text or ""))
    score += min(links * 15, 60)
    if re.search(r"(?i)\b(viagra|casino|crypto ?airdrop|seo services|backlinks)\b", text or ""):
        score += 50
    return score
