"""Editorial workflow: draft -> in_review -> approved -> scheduled | published -> unpublished/archived.

Rules: authors (content.edit) move drafts to review; publishers (content.publish) approve, schedule, publish and
unpublish. Articles, pages and legal texts can only be published once `claims_verified` is set, which records
that every factual statement about HONEISH was checked against approved business information.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.errors import ApiError
from app.core.util import now
from app.models import ContentEntry, ContentRevision

TRANSITIONS: dict[str, dict[str, str]] = {
    # action: {from_status: to_status}
    "submit": {"draft": "in_review", "unpublished": "in_review"},
    "request_changes": {"in_review": "draft", "approved": "draft"},
    "approve": {"in_review": "approved"},
    "schedule": {"approved": "scheduled"},
    "publish": {"approved": "published", "scheduled": "published", "unpublished": "published"},
    "unpublish": {"published": "unpublished", "scheduled": "approved"},
    "archive": {"draft": "archived", "unpublished": "archived", "approved": "archived"},
    "restore": {"archived": "draft"},
}
PUBLISHER_ACTIONS = {"approve", "schedule", "publish", "unpublish", "archive", "restore"}
FACTUAL_KINDS = {"article", "page", "legal", "landing"}
SNAPSHOT_FIELDS = (
    "title",
    "excerpt",
    "body",
    "data",
    "seo",
    "tags",
    "slug",
    "status",
    "category_id",
    "cover_asset_id",
    "author_name",
    "regions",
    "claims_verified",
    "fact_check_notes",
)


def snapshot(entry: ContentEntry) -> dict:
    out = {}
    for f in SNAPSHOT_FIELDS:
        v = getattr(entry, f)
        out[f] = str(v) if f.endswith("_id") and v is not None else v
    return out


def save_revision(db: Session, entry: ContentEntry, actor, note: str | None = None) -> None:
    db.add(
        ContentRevision(
            entry_id=entry.id,
            version=entry.version,
            snapshot=snapshot(entry),
            note=note,
            author_id=getattr(actor, "id", None),
        )
    )


def refresh_search_text(entry: ContentEntry) -> None:
    entry.search_text = " ".join(
        filter(None, [entry.title, entry.excerpt, entry.body, " ".join(entry.tags or [])])
    )[:20000]


def transition(db: Session, entry: ContentEntry, action: str, staff, publish_at=None) -> ContentEntry:
    allowed = TRANSITIONS.get(action)
    if not allowed or entry.status not in allowed:
        raise ApiError(409, "invalid_transition", f"Cannot {action} content that is {entry.status}.")
    if action in PUBLISHER_ACTIONS and not staff.can("content.publish"):
        raise ApiError(403, "forbidden", "Publishing permission is required.")
    if action in {"publish", "schedule"} and entry.kind in FACTUAL_KINDS and not entry.claims_verified:
        raise ApiError(
            409,
            "fact_check_required",
            "Confirm the fact check (claims verified against approved information) before publishing.",
        )
    if action == "schedule":
        if publish_at is None or publish_at <= now():
            raise ApiError(422, "validation_error", "Choose a future publish time.")
        entry.publish_at = publish_at
    entry.status = allowed[entry.status]
    if action == "approve":
        entry.approved_by = staff.id
    if entry.status == "published":
        entry.published_at = entry.published_at or now()
        entry.publish_at = None
    entry.version += 1
    save_revision(db, entry, staff, note=action)
    audit.record(
        db,
        actor=staff,
        action=f"content.{action}",
        entity=entry.kind,
        entity_id=entry.id,
        detail={"slug": entry.slug, "locale": entry.locale, "status": entry.status},
    )
    return entry


def run_schedules(db: Session) -> dict:
    """Publish due scheduled content and unpublish expired content. Called by the worker every minute."""
    t = now()
    published = unpublished = 0
    for entry in db.scalars(
        select(ContentEntry).where(ContentEntry.status == "scheduled", ContentEntry.publish_at <= t)
    ):
        entry.status, entry.published_at, entry.publish_at = "published", t, None
        entry.version += 1
        save_revision(db, entry, None, note="scheduled publish")
        audit.record(db, actor="scheduler", action="content.publish", entity=entry.kind, entity_id=entry.id)
        published += 1
    for entry in db.scalars(
        select(ContentEntry).where(ContentEntry.status == "published", ContentEntry.unpublish_at <= t)
    ):
        entry.status, entry.unpublish_at = "unpublished", None
        entry.version += 1
        save_revision(db, entry, None, note="scheduled unpublish")
        audit.record(db, actor="scheduler", action="content.unpublish", entity=entry.kind, entity_id=entry.id)
        unpublished += 1
    db.commit()
    return {"published": published, "unpublished": unpublished}
