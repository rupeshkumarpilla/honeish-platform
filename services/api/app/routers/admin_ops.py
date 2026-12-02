"""Workflow endpoints that need more than CRUD: approvals, verification, publishing, CRM moves, support replies,
DAM uploads, dashboards, analytics/BI, settings, audit and synchronisation."""

import io
import uuid
from datetime import datetime, timedelta
from typing import Annotated, Literal

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, Body, Depends, File, Form, Query, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import Date, Float, String, and_, cast, func, select
from sqlalchemy.orm import Session

from app.auth import Staff, current_staff, require, require_any
from app.core import audit
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.storage import get_storage
from app.core.util import DEFAULT_SETTINGS, now
from app.db.session import get_db
from app.domain import outbox
from app.domain.assets import ingest
from app.domain.content import TRANSITIONS, transition
from app.models import (
    Activity,
    AnalyticsEvent,
    Application,
    Asset,
    AssetVersion,
    AuditLog,
    Batch,
    ContentEntry,
    ContentRevision,
    Enquiry,
    ErpRecord,
    LabReport,
    Lead,
    OutboxEvent,
    Pipeline,
    PipelineStage,
    Price,
    Product,
    SecurityEvent,
    Setting,
    StaffUser,
    SyncConflict,
    SyncCursor,
    Ticket,
    TicketMessage,
)
from app.routers.admin_resources import serialize

router = APIRouter(prefix="/v1/admin", tags=["admin"])
Db = Annotated[Session, Depends(get_db)]


def _get(db: Session, model, item_id: str):
    try:
        obj = db.get(model, uuid.UUID(item_id))
    except ValueError:
        obj = None
    if obj is None:
        raise ApiError(404, "not_found", "Not found.")
    return obj


# ---------------------------------------------------------------- content workflow


class TransitionIn(BaseModel):
    action: Literal[
        "submit", "request_changes", "approve", "schedule", "publish", "unpublish", "archive", "restore"
    ]
    publish_at: datetime | None = None
    note: str | None = Field(default=None, max_length=300)


@router.post("/content/{entry_id}/transition")
def content_transition(
    entry_id: str, body: TransitionIn, db: Db, staff: Staff = Depends(require("content.edit"))
):
    entry = _get(db, ContentEntry, entry_id)
    transition(db, entry, body.action, staff, body.publish_at)
    db.commit()
    return serialize(entry, ("search_text",))


@router.get("/content/{entry_id}/revisions")
def content_revisions(entry_id: str, db: Db, _: Staff = Depends(require("content.edit"))) -> dict:
    rows = db.scalars(
        select(ContentRevision)
        .where(ContentRevision.entry_id == uuid.UUID(entry_id))
        .order_by(ContentRevision.version.desc())
        .limit(100)
    )
    return {
        "items": [serialize(r) for r in rows],
        "transitions": {k: list(v) for k, v in TRANSITIONS.items()},
    }


@router.post("/content/{entry_id}/revisions/{version}/restore")
def content_restore(entry_id: str, version: int, db: Db, staff: Staff = Depends(require("content.edit"))):
    entry = _get(db, ContentEntry, entry_id)
    rev = db.scalar(
        select(ContentRevision).where(
            ContentRevision.entry_id == entry.id, ContentRevision.version == version
        )
    )
    if rev is None:
        raise ApiError(404, "not_found", "Revision not found.")
    if entry.status not in {"draft", "unpublished"}:
        raise ApiError(409, "locked", "Move the entry back to draft before restoring a revision.")
    for f in ("title", "excerpt", "body", "data", "seo", "tags"):
        setattr(entry, f, rev.snapshot.get(f))
    entry.claims_verified = False
    entry.version += 1
    from app.domain.content import refresh_search_text, save_revision

    refresh_search_text(entry)
    save_revision(db, entry, staff, note=f"restored v{version}")
    audit.record(
        db,
        actor=staff,
        action="content.restore",
        entity=entry.kind,
        entity_id=entry.id,
        detail={"version": version},
    )
    db.commit()
    return serialize(entry, ("search_text",))


@router.get("/content-calendar")
def content_calendar(
    db: Db,
    _: Staff = Depends(require("content.edit")),
    start: datetime | None = None,
    days: Annotated[int, Query(ge=1, le=120)] = 42,
) -> dict:
    start = start or now() - timedelta(days=7)
    end = start + timedelta(days=days)
    rows = db.scalars(
        select(ContentEntry)
        .where(
            ((ContentEntry.publish_at >= start) & (ContentEntry.publish_at < end))
            | ((ContentEntry.published_at >= start) & (ContentEntry.published_at < end))
            | (ContentEntry.status.in_(["draft", "in_review", "approved"]))
        )
        .limit(500)
    ).unique()
    return {
        "items": [
            {
                "id": str(e.id),
                "title": e.title,
                "kind": e.kind,
                "status": e.status,
                "locale": e.locale,
                "date": (e.publish_at or e.published_at or e.updated_at).isoformat(),
            }
            for e in rows
        ]
    }


# ---------------------------------------------------------------- prices, lab reports, batches


@router.post("/prices/{price_id}/approve")
def approve_price(
    price_id: str,
    db: Db,
    staff: Staff = Depends(require("prices.approve")),
    approved: Annotated[bool, Body(embed=True)] = True,
) -> dict:
    p = _get(db, Price, price_id)
    p.approved = approved
    p.approved_by, p.approved_at = (staff.id, now()) if approved else (None, None)
    audit.record(
        db,
        actor=staff,
        action="price.approve" if approved else "price.unapprove",
        entity="price",
        entity_id=p.id,
        detail={"amount": str(p.amount), "currency": p.currency, "kind": p.kind},
        severity="notice",
    )
    db.commit()
    return serialize(p)


@router.post("/lab-reports/{report_id}/verify")
def verify_report(
    report_id: str,
    db: Db,
    staff: Staff = Depends(require("quality.verify")),
    verified: Annotated[bool, Body(embed=True)] = True,
) -> dict:
    r = _get(db, LabReport, report_id)
    if verified and not r.file_asset_id:
        raise ApiError(
            409, "document_required", "Attach the laboratory's original report (PDF) before verifying."
        )
    r.verified = verified
    r.verified_by, r.verified_at = (staff.id, now()) if verified else (None, None)
    if not verified:
        r.published = False
    audit.record(
        db,
        actor=staff,
        action="lab_report.verify" if verified else "lab_report.unverify",
        entity="lab_report",
        entity_id=r.id,
        severity="notice",
    )
    db.commit()
    return serialize(r)


@router.post("/lab-reports/{report_id}/publish")
def publish_report(
    report_id: str,
    db: Db,
    staff: Staff = Depends(require("quality.manage")),
    published: Annotated[bool, Body(embed=True)] = True,
) -> dict:
    r = _get(db, LabReport, report_id)
    if published and not r.verified:
        raise ApiError(409, "verification_required", "Only verified reports can be published.")
    if published and r.file_asset_id:
        asset = db.get(Asset, r.file_asset_id)
        if asset.visibility != "public" or asset.status != "approved":
            asset.visibility, asset.status = "public", "approved"
            asset.approved_by, asset.approved_at = staff.id, now()
            _move_visibility(db, asset)
    r.published = published
    audit.record(
        db,
        actor=staff,
        action="lab_report.publish" if published else "lab_report.unpublish",
        entity="lab_report",
        entity_id=r.id,
    )
    db.commit()
    return serialize(r)


@router.get("/batches/{batch_id}/qr.svg")
def batch_qr(batch_id: str, db: Db, _: Staff = Depends(require("quality.manage"))) -> Response:
    b = _get(db, Batch, batch_id)
    url = f"{get_settings().site_url}/trace/{b.qr_token}"
    img = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return Response(
        buf.getvalue(),
        media_type="image/svg+xml",
        headers={"Content-Disposition": f'attachment; filename="{b.batch_no}-qr.svg"'},
    )


@router.get("/batches/{batch_id}/detail")
def batch_detail(batch_id: str, db: Db, _: Staff = Depends(require("quality.manage"))) -> dict:
    b = _get(db, Batch, batch_id)
    return serialize(b) | {
        "reports": [serialize(r) for r in b.reports],
        "inspections": [serialize(q) for q in b.inspections],
        "trace_url": f"{get_settings().site_url}/trace/{b.qr_token}",
    }


# ---------------------------------------------------------------- DAM


def _move_visibility(db: Session, asset: Asset) -> None:
    """Visibility is encoded in the storage key prefix: copy every version to the new prefix."""
    store = get_storage()
    for v in asset.versions:
        prefix_from = "private/" if asset.visibility == "public" else "public/"
        if v.storage_key.startswith(prefix_from):
            new_key = asset.visibility + "/" + v.storage_key.split("/", 1)[1]
            with store.open(v.storage_key) as fh:
                store.put(new_key, fh)
            store.delete(v.storage_key)
            v.storage_key = new_key
            moved = {}
            for name, key in v.variants.items():
                nk = asset.visibility + "/" + key.split("/", 1)[1]
                with store.open(key) as fh:
                    store.put(nk, fh)
                store.delete(key)
                moved[name] = nk
            v.variants = moved


@router.post("/assets/upload", status_code=201)
async def upload_asset(
    db: Db,
    file: Annotated[UploadFile, File()],
    staff: Staff = Depends(require("assets.manage")),
    title: Annotated[str | None, Form(max_length=200)] = None,
    visibility: Annotated[Literal["public", "private"], Form()] = "private",
    folder_id: Annotated[str | None, Form()] = None,
    tags: Annotated[str | None, Form(max_length=600)] = None,
    is_concept: Annotated[bool, Form()] = False,
) -> dict:
    asset = await ingest(
        db,
        file,
        title=title,
        visibility=visibility,
        folder_id=uuid.UUID(folder_id) if folder_id else None,
        tags=[t.strip()[:60] for t in (tags or "").split(",") if t.strip()][:30],
        actor_id=staff.id,
    )
    asset.is_concept = is_concept
    audit.record(
        db,
        actor=staff,
        action="asset.upload",
        entity="asset",
        entity_id=asset.id,
        detail={"kind": asset.kind, "visibility": visibility},
    )
    db.commit()
    return serialize(asset)


@router.post("/assets/{asset_id}/versions", status_code=201)
async def upload_version(
    asset_id: str,
    db: Db,
    file: Annotated[UploadFile, File()],
    staff: Staff = Depends(require("assets.manage")),
) -> dict:
    asset = _get(db, Asset, asset_id)
    await ingest(db, file, asset=asset, actor_id=staff.id)
    audit.record(
        db,
        actor=staff,
        action="asset.version",
        entity="asset",
        entity_id=asset.id,
        detail={"version": asset.current_version},
    )
    db.commit()
    return serialize(asset)


@router.get("/assets/{asset_id}/versions")
def asset_versions(asset_id: str, db: Db, _: Staff = Depends(require("assets.manage"))) -> dict:
    asset = _get(db, Asset, asset_id)
    return {"items": [serialize(v) for v in asset.versions]}


@router.post("/assets/{asset_id}/review")
def review_asset(
    asset_id: str,
    db: Db,
    staff: Staff = Depends(require_any("assets.manage", "assets.approve")),
    decision: Annotated[Literal["submit", "approve", "reject", "archive"], Body(embed=True)] = "submit",
):
    asset = _get(db, Asset, asset_id)
    if decision in {"approve", "reject"} and not staff.can("assets.approve"):
        raise ApiError(403, "forbidden", "Approval permission is required.")
    asset.status = {"submit": "in_review", "approve": "approved", "reject": "draft", "archive": "archived"}[
        decision
    ]
    if decision == "approve":
        asset.approved_by, asset.approved_at = staff.id, now()
    audit.record(db, actor=staff, action=f"asset.{decision}", entity="asset", entity_id=asset.id)
    db.commit()
    return serialize(asset)


@router.post("/assets/{asset_id}/visibility")
def asset_visibility(
    asset_id: str,
    db: Db,
    staff: Staff = Depends(require("assets.approve")),
    visibility: Annotated[Literal["public", "private"], Body(embed=True)] = "private",
):
    asset = _get(db, Asset, asset_id)
    if "personal-data" in asset.tags and visibility == "public":
        raise ApiError(409, "personal_data", "Assets containing personal data can never be public.")
    if asset.visibility != visibility:
        asset.visibility = visibility
        _move_visibility(db, asset)
        audit.record(
            db,
            actor=staff,
            action="asset.visibility",
            entity="asset",
            entity_id=asset.id,
            detail={"visibility": visibility},
            severity="notice",
        )
    db.commit()
    return serialize(asset)


@router.get("/assets/{asset_id}/file")
def asset_file(
    asset_id: str,
    db: Db,
    staff: Staff = Depends(require_any("assets.manage", "careers.manage", "quality.manage")),
    version: int | None = None,
    variant: str | None = None,
) -> StreamingResponse:
    asset = _get(db, Asset, asset_id)
    if "personal-data" in asset.tags and not staff.can("careers.manage"):
        raise ApiError(403, "forbidden", "You do not have permission to open this file.")
    v = db.scalar(
        select(AssetVersion).where(
            AssetVersion.asset_id == asset.id, AssetVersion.version == (version or asset.current_version)
        )
    )
    if v is None:
        raise ApiError(404, "not_found", "Not found.")
    key = v.variants.get(variant) if variant else v.storage_key
    if key is None:
        raise ApiError(404, "not_found", "Not found.")
    if "personal-data" in asset.tags:
        audit.record(db, actor=staff, action="asset.download_personal", entity="asset", entity_id=asset.id)
        db.commit()
    disposition = "attachment" if "personal-data" in asset.tags else "inline"
    return StreamingResponse(
        get_storage().open(key),
        media_type="image/webp" if variant else asset.mime_type,
        headers={
            "Content-Disposition": f'{disposition}; filename="{v.filename}"',
            "Cache-Control": "private, no-store",
        },
    )


# ---------------------------------------------------------------- CRM


@router.get("/crm/board")
def crm_board(
    db: Db,
    _: Staff = Depends(require("crm.view")),
    pipeline_id: str | None = None,
    owner_id: str | None = None,
    segment: str | None = None,
) -> dict:
    pipeline = (
        db.get(Pipeline, uuid.UUID(pipeline_id))
        if pipeline_id
        else db.scalar(select(Pipeline).where(Pipeline.is_default.is_(True)))
    )
    if pipeline is None:
        return {"pipeline": None, "stages": []}
    q = select(Lead).where(Lead.pipeline_id == pipeline.id)
    if owner_id:
        q = q.where(Lead.owner_id == uuid.UUID(owner_id))
    if segment:
        q = q.where(Lead.segment == segment)
    leads = list(db.scalars(q.order_by(Lead.updated_at.desc()).limit(1000)).unique())
    return {
        "pipeline": {"id": str(pipeline.id), "name": pipeline.name},
        "pipelines": [{"id": str(p.id), "name": p.name} for p in db.scalars(select(Pipeline))],
        "stages": [
            {
                "id": str(s.id),
                "name": s.name,
                "outcome": s.outcome,
                "leads": [serialize(lead) for lead in leads if lead.stage_id == s.id],
            }
            for s in pipeline.stages
        ],
    }


class StageIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    outcome: Literal["won", "lost"] | None = None
    erp_status: str | None = Field(default=None, max_length=40)


@router.put("/crm/pipelines/{pipeline_id}/stages")
def set_stages(
    pipeline_id: str, stages: list[StageIn], db: Db, staff: Staff = Depends(require("settings.manage"))
):
    p = _get(db, Pipeline, pipeline_id)
    existing = {s.name: s for s in p.stages}
    keep = []
    for i, s in enumerate(stages):
        row = existing.get(s.name) or PipelineStage(pipeline_id=p.id, name=s.name, position=i)
        row.position, row.outcome, row.erp_status = i, s.outcome, s.erp_status
        keep.append(row)
    for name, row in existing.items():
        if name not in {s.name for s in stages}:
            if db.scalar(select(func.count()).select_from(Lead).where(Lead.stage_id == row.id)):
                raise ApiError(409, "in_use", f"Stage '{name}' still has leads. Move them first.")
            db.delete(row)
    p.stages = keep
    audit.record(db, actor=staff, action="pipeline.stages", entity="pipeline", entity_id=p.id)
    db.commit()
    return {"ok": True}


class MoveIn(BaseModel):
    stage_id: uuid.UUID
    lost_reason: str | None = Field(default=None, max_length=1000)


@router.post("/leads/{lead_id}/move")
def move_lead(lead_id: str, body: MoveIn, db: Db, staff: Staff = Depends(require("crm.manage"))) -> dict:
    lead = _get(db, Lead, lead_id)
    stage = db.get(PipelineStage, body.stage_id)
    if stage is None or stage.pipeline_id != lead.pipeline_id:
        raise ApiError(422, "validation_error", "That stage is not in this lead's pipeline.")
    if stage.outcome == "lost" and not body.lost_reason:
        raise ApiError(422, "validation_error", "Record why the lead was lost.")
    old = lead.stage.name
    lead.stage_id = stage.id
    lead.lost_reason = body.lost_reason if stage.outcome == "lost" else None
    lead.converted_at = now() if stage.outcome == "won" else None
    db.add(
        Activity(
            lead_id=lead.id,
            kind="system",
            body=f"Stage: {old} → {stage.name}",
            author_id=staff.id,
            author_label=staff.email,
        )
    )
    outbox.enqueue(
        db,
        "erp.lead.upsert",
        lead.id,
        {"lead_id": str(lead.id)},
        f"lead-upsert:{lead.id}:{uuid.uuid4().hex[:8]}",
    )
    audit.record(
        db, actor=staff, action="lead.move", entity="lead", entity_id=lead.id, detail={"to": stage.name}
    )
    db.commit()
    db.refresh(lead)
    return serialize(lead)


class ActivityIn(BaseModel):
    kind: Literal["note", "call", "email", "meeting", "task"]
    body: str = Field(min_length=1, max_length=5000)
    due_at: datetime | None = None


@router.get("/leads/{lead_id}/activities")
def lead_activities(lead_id: str, db: Db, _: Staff = Depends(require("crm.view"))) -> dict:
    lead = _get(db, Lead, lead_id)
    acts = db.scalars(
        select(Activity).where(Activity.lead_id == lead.id).order_by(Activity.created_at.desc())
    )
    enquiries = db.scalars(select(Enquiry).where(Enquiry.lead_id == lead.id))
    return {
        "lead": serialize(lead),
        "activities": [serialize(a) for a in acts],
        "enquiries": [
            serialize(e, ("fingerprint",)) | {"items": [serialize(i) for i in e.items]} for e in enquiries
        ],
    }


@router.post("/leads/{lead_id}/activities", status_code=201)
def add_activity(
    lead_id: str, body: ActivityIn, db: Db, staff: Staff = Depends(require("crm.manage"))
) -> dict:
    lead = _get(db, Lead, lead_id)
    a = Activity(
        lead_id=lead.id,
        kind=body.kind,
        body=body.body,
        due_at=body.due_at,
        author_id=staff.id,
        author_label=staff.email,
    )
    db.add(a)
    if body.due_at and (lead.next_follow_up_at is None or body.due_at < lead.next_follow_up_at):
        lead.next_follow_up_at = body.due_at
    db.commit()
    return serialize(a)


@router.post("/activities/{activity_id}/done")
def activity_done(
    activity_id: str, db: Db, staff: Staff = Depends(require_any("crm.manage", "support.manage"))
):
    a = _get(db, Activity, activity_id)
    a.done_at = now()
    if a.lead_id:
        lead = db.get(Lead, a.lead_id)
        nxt = db.scalar(
            select(func.min(Activity.due_at)).where(
                Activity.lead_id == lead.id, Activity.done_at.is_(None), Activity.due_at.is_not(None)
            )
        )
        lead.next_follow_up_at = nxt
    db.commit()
    return serialize(a)


@router.get("/crm/follow-ups")
def follow_ups(db: Db, staff: Staff = Depends(require("crm.view")), mine: bool = False) -> dict:
    q = select(Activity).where(
        Activity.done_at.is_(None), Activity.due_at.is_not(None), Activity.due_at < now() + timedelta(days=7)
    )
    if mine:
        q = q.join(Lead, Lead.id == Activity.lead_id).where(Lead.owner_id == staff.id)
    return {"items": [serialize(a) for a in db.scalars(q.order_by(Activity.due_at).limit(200))]}


@router.post("/leads/{lead_id}/assign")
def assign_lead(
    lead_id: str,
    db: Db,
    staff: Staff = Depends(require("crm.manage")),
    owner_id: Annotated[uuid.UUID | None, Body(embed=True)] = None,
) -> dict:
    lead = _get(db, Lead, lead_id)
    if owner_id and db.get(StaffUser, owner_id) is None:
        raise ApiError(422, "validation_error", "Unknown staff member.")
    lead.owner_id = owner_id
    db.add(
        Activity(
            lead_id=lead.id,
            kind="system",
            body="Owner changed.",
            author_id=staff.id,
            author_label=staff.email,
        )
    )
    audit.record(db, actor=staff, action="lead.assign", entity="lead", entity_id=lead.id)
    db.commit()
    return serialize(lead)


@router.get("/staff")
def staff_list(db: Db, _: Staff = Depends(current_staff)) -> dict:
    return {
        "items": [
            {
                "id": str(u.id),
                "name": u.full_name,
                "email": u.email,
                "department": u.department,
                "erp_roles": u.erp_roles,
                "active": u.is_active,
            }
            for u in db.scalars(select(StaffUser).order_by(StaffUser.full_name))
        ]
    }


# ---------------------------------------------------------------- support


class ReplyIn(BaseModel):
    body: str = Field(min_length=1, max_length=5000)
    internal: bool = False
    status: Literal["open", "pending", "resolved", "closed"] | None = None


@router.get("/tickets/{ticket_id}/thread")
def ticket_thread(ticket_id: str, db: Db, _: Staff = Depends(require("support.manage"))) -> dict:
    t = _get(db, Ticket, ticket_id)
    return serialize(t, ("access_hash", "fingerprint")) | {"messages": [serialize(m) for m in t.messages]}


@router.post("/tickets/{ticket_id}/reply")
def ticket_reply(
    ticket_id: str, body: ReplyIn, db: Db, staff: Staff = Depends(require("support.manage"))
) -> dict:
    t = _get(db, Ticket, ticket_id)
    # Outbound delivery (email/WhatsApp) waits for the notification decision: the reply is visible to the
    # visitor on the tracking page and marked "recorded".
    t.messages.append(
        TicketMessage(
            direction="internal" if body.internal else "outbound",
            body=body.body,
            author_label=staff.user.full_name,
        )
    )
    if body.status:
        t.status = body.status
    elif not body.internal:
        t.status = "pending"
    if t.assigned_to is None:
        t.assigned_to = staff.id
    outbox.enqueue(
        db, "erp.issue.upsert", t.id, {"ticket_id": str(t.id)}, f"issue-upsert:{t.id}:{uuid.uuid4().hex[:8]}"
    )
    audit.record(
        db,
        actor=staff,
        action="ticket.reply",
        entity="ticket",
        entity_id=t.id,
        detail={"internal": body.internal, "status": t.status},
    )
    db.commit()
    return ticket_thread(ticket_id, db, staff)


# ---------------------------------------------------------------- careers


@router.get("/applications/{app_id}/detail")
def application_detail(app_id: str, db: Db, staff: Staff = Depends(require("careers.manage"))) -> dict:
    a = _get(db, Application, app_id)
    audit.record(db, actor=staff, action="applications.view", entity="application", entity_id=a.id)
    db.commit()
    return serialize(a, ("fingerprint",))


# ---------------------------------------------------------------- settings (feature flags)

LOCKED_TRUE = {  # cannot be switched on from the admin: they need an explicit business decision + deployment change
    "commerce": {"cart", "checkout", "payments", "registration", "orders"},
    "loyalty": {"enabled", "enrolment", "transactions"},
    "promotions": {"enabled"},
    "customer_accounts": {"enabled"},
}


@router.get("/settings")
def settings_list(db: Db, _: Staff = Depends(require("settings.manage"))) -> dict:
    stored = {s.key: s.value for s in db.scalars(select(Setting))}
    return {
        "items": [
            {
                "key": k,
                "value": stored.get(k, default),
                "description": desc,
                "locked": sorted(LOCKED_TRUE.get(k, set())),
            }
            for k, (default, desc) in DEFAULT_SETTINGS.items()
        ]
    }


@router.put("/settings/{key}")
def settings_put(
    key: str, value: Annotated[dict, Body()], db: Db, staff: Staff = Depends(require("settings.manage"))
) -> dict:
    if key not in DEFAULT_SETTINGS:
        raise ApiError(404, "not_found", "Unknown setting.")
    for flag in LOCKED_TRUE.get(key, set()):
        if value.get(flag) is True:
            raise ApiError(
                409,
                "requires_business_approval",
                f"'{key}.{flag}' cannot be enabled from the admin. It needs a recorded business decision.",
            )
    if key == "notifications" and value.get("status") != "undecided":
        raise ApiError(
            409, "requires_business_approval", "The notification architecture has not been decided yet."
        )
    default = DEFAULT_SETTINGS[key][0]
    unknown = set(value) - set(default)
    if unknown:
        raise ApiError(422, "validation_error", f"Unknown fields: {', '.join(sorted(unknown))}")
    row = db.get(Setting, key) or Setting(key=key, value=default)
    row.value = {**default, **value}
    db.merge(row)
    audit.record(
        db,
        actor=staff,
        action="settings.update",
        entity="setting",
        entity_id=key,
        severity="notice",
        detail={"fields": sorted(value)},
    )
    db.commit()
    return {"key": key, "value": row.value}


# ---------------------------------------------------------------- dashboard, analytics and BI


@router.get("/dashboard")
def dashboard(db: Db, staff: Staff = Depends(require("dashboard.view"))) -> dict:
    since = now() - timedelta(days=30)
    count = lambda m, *w: db.scalar(select(func.count()).select_from(m).where(*w))  # noqa: E731
    out: dict = {"generated_at": now().isoformat(), "cards": []}
    if staff.can("crm.view"):
        out["cards"] += [
            {
                "key": "enquiries_30d",
                "label": "Enquiries · 30 days",
                "value": count(Enquiry, Enquiry.created_at >= since),
            },
            {
                "key": "new_enquiries",
                "label": "Awaiting first response",
                "value": count(Enquiry, Enquiry.status == "new"),
            },
            {
                "key": "follow_ups_due",
                "label": "Follow-ups due",
                "value": count(
                    Activity,
                    Activity.done_at.is_(None),
                    Activity.due_at.is_not(None),
                    Activity.due_at < now(),
                ),
            },
        ]
    if staff.can("support.manage"):
        out["cards"].append(
            {
                "key": "open_tickets",
                "label": "Open support tickets",
                "value": count(Ticket, Ticket.status.in_(["open", "pending"])),
            }
        )
    if staff.can("content.edit"):
        out["cards"].append(
            {
                "key": "in_review",
                "label": "Content awaiting review",
                "value": count(ContentEntry, ContentEntry.status == "in_review"),
            }
        )
    if staff.can("careers.manage"):
        out["cards"].append(
            {
                "key": "applications",
                "label": "New applications",
                "value": count(Application, Application.status == "received"),
            }
        )
    if staff.can("quality.manage"):
        out["cards"].append(
            {
                "key": "unverified_reports",
                "label": "Lab reports awaiting verification",
                "value": count(LabReport, LabReport.verified.is_(False)),
            }
        )
    if staff.can("products.edit"):
        out["cards"].append(
            {
                "key": "prices_pending",
                "label": "Prices awaiting approval",
                "value": count(Price, Price.approved.is_(False)),
            }
        )
    if staff.can("analytics.view"):
        out["cards"].append(
            {
                "key": "visitors_30d",
                "label": "Visitors · 30 days (daily unique, summed)",
                "value": db.scalar(
                    select(
                        func.count(
                            func.distinct(func.concat(AnalyticsEvent.visitor, cast(AnalyticsEvent.at, Date)))
                        )
                    ).where(AnalyticsEvent.at >= since, AnalyticsEvent.name == "pageview")
                ),
            }
        )
    if staff.can("sync.manage"):
        out["sync"] = sync_status(db, staff)
    if staff.can("audit.view"):
        out["security_open"] = count(
            SecurityEvent, SecurityEvent.status == "open", SecurityEvent.severity.in_(["medium", "high"])
        )
    return out


def _series(db: Session, name: str, days: int, distinct_visitors: bool = False) -> list[dict]:
    since = now() - timedelta(days=days)
    day = cast(AnalyticsEvent.at, Date)
    metric = func.count(func.distinct(AnalyticsEvent.visitor)) if distinct_visitors else func.count()
    rows = db.execute(
        select(day, metric)
        .where(AnalyticsEvent.name == name, AnalyticsEvent.at >= since)
        .group_by(day)
        .order_by(day)
    )
    return [{"date": d.isoformat(), "value": v} for d, v in rows]


@router.get("/analytics")
def analytics(
    db: Db, _: Staff = Depends(require("analytics.view")), days: Annotated[int, Query(ge=1, le=400)] = 30
) -> dict:
    since = now() - timedelta(days=days)
    base = AnalyticsEvent.at >= since

    def top(col, name="pageview", limit=10):
        rows = db.execute(
            select(col, func.count())
            .where(base, AnalyticsEvent.name == name, col.is_not(None))
            .group_by(col)
            .order_by(func.count().desc())
            .limit(limit)
        )
        return [{"key": k, "value": v} for k, v in rows]

    vitals = db.execute(
        select(
            AnalyticsEvent.props["metric"].astext,
            func.percentile_cont(0.75).within_group(AnalyticsEvent.props["value"].astext.cast(type_=Float)),
            func.count(),
        )
        .where(base, AnalyticsEvent.name == "web_vital")
        .group_by(AnalyticsEvent.props["metric"].astext)
    )
    funnel_names = ["pageview", "product_view", "enquiry_add", "enquiry_submit"]
    funnel = {
        n: db.scalar(
            select(func.count(func.distinct(AnalyticsEvent.visitor))).where(base, AnalyticsEvent.name == n)
        )
        for n in funnel_names
    }
    return {
        "note": "Actual first-party measurements. Visitors are counted per day without cookies.",
        "pageviews": _series(db, "pageview", days),
        "visitors": _series(db, "pageview", days, True),
        "top_pages": top(AnalyticsEvent.path),
        "referrers": top(AnalyticsEvent.referrer_host),
        "devices": top(AnalyticsEvent.device),
        "countries": top(AnalyticsEvent.country),
        "campaigns": top(AnalyticsEvent.utm["campaign"].astext),
        "products": top(AnalyticsEvent.path, "product_view"),
        "funnel": [{"step": n, "visitors": funnel[n]} for n in funnel_names],
        "web_vitals_p75": [{"metric": m, "p75": round(v or 0, 3), "samples": c} for m, v, c in vitals],
        "enquiries_by_kind": [
            {"key": k, "value": v}
            for k, v in db.execute(
                select(Enquiry.kind, func.count()).where(Enquiry.created_at >= since).group_by(Enquiry.kind)
            )
        ],
    }


@router.get("/bi/crm")
def bi_crm(db: Db, _: Staff = Depends(require("crm.view"))) -> dict:
    stages = db.execute(
        select(
            PipelineStage.name,
            PipelineStage.outcome,
            func.count(Lead.id),
            func.coalesce(func.sum(Lead.estimated_value), 0),
        )
        .join(Lead, Lead.stage_id == PipelineStage.id, isouter=True)
        .group_by(PipelineStage.id)
        .order_by(PipelineStage.position)
    )
    seg = db.execute(select(Lead.segment, func.count()).group_by(Lead.segment))
    total = db.scalar(select(func.count()).select_from(Lead)) or 0
    won = db.scalar(select(func.count()).select_from(Lead).where(Lead.converted_at.is_not(None))) or 0
    return {
        "stages": [
            {"stage": n, "outcome": o, "leads": c, "estimated_value": str(v)} for n, o, c, v in stages
        ],
        "segments": [{"key": k or "unknown", "value": v} for k, v in seg],
        "conversion_rate": round(won / total, 4) if total else None,
        "leads": total,
        "won": won,
        "note": "Estimated values are staff estimates, not sales figures.",
    }


def _erp_sum(
    db: Session, doctype: str, field: str, group: str | None = None, where=None
) -> list[dict] | float:
    rows = list(db.scalars(select(ErpRecord).where(ErpRecord.doctype == doctype)))
    if where:
        rows = [r for r in rows if where(r.data)]
    if group is None:
        return round(sum(float(r.data.get(field) or 0) for r in rows), 2)
    out: dict[str, float] = {}
    for r in rows:
        k = str(r.data.get(group) or "—")
        out[k] = out.get(k, 0) + float(r.data.get(field) or 0)
    return [{"key": k, "value": round(v, 2)} for k, v in sorted(out.items(), key=lambda x: -x[1])]


@router.get("/bi/operations")
def bi_operations(db: Db, _: Staff = Depends(require("bi.operations"))) -> dict:
    synced = {
        d: db.scalar(select(func.count()).select_from(ErpRecord).where(ErpRecord.doctype == d))
        for d in ("Item", "Bin", "Purchase Order", "Work Order", "Batch", "Quality Inspection")
    }
    qi = db.execute(
        select(
            func.coalesce(
                func.nullif(func.trim(func.cast(ErpRecord.data["status"].astext, type_=String)), ""), "—"
            ),
            func.count(),
        )
        .where(ErpRecord.doctype == "Quality Inspection")
        .group_by(1)
    )
    return {
        "source": "ERPNext (synced read model)",
        "records": synced,
        "stock_by_warehouse": _erp_sum(db, "Bin", "actual_qty", "warehouse"),
        "stock_by_item": _erp_sum(db, "Bin", "actual_qty", "item_code"),
        "open_purchase_orders": _erp_sum(
            db,
            "Purchase Order",
            "grand_total",
            "supplier",
            where=lambda d: d.get("docstatus") == 1 and d.get("status") not in {"Completed", "Closed"},
        ),
        "work_orders_by_status": _erp_sum(db, "Work Order", "qty", "status"),
        "quality_by_status": [{"key": k, "value": v} for k, v in qi],
    }


@router.get("/bi/finance")
def bi_finance(db: Db, _: Staff = Depends(require("bi.finance"))) -> dict:
    submitted = lambda d: d.get("docstatus") == 1  # noqa: E731
    month = lambda d: (d.get("posting_date") or "")[:7]  # noqa: E731
    by_month: dict[str, dict] = {}
    for r in db.scalars(select(ErpRecord).where(ErpRecord.doctype == "Sales Invoice")):
        if not submitted(r.data):
            continue
        m = by_month.setdefault(month(r.data), {"net": 0.0, "tax": 0.0, "grand": 0.0, "count": 0})
        m["net"] += float(r.data.get("base_net_total") or 0)
        m["tax"] += float(r.data.get("base_total_taxes_and_charges") or 0)
        m["grand"] += float(r.data.get("base_grand_total") or 0)
        m["count"] += 1
    return {
        "source": "ERPNext submitted Sales Invoices (synced read model)",
        "months": [
            {"month": k, **{kk: round(vv, 2) for kk, vv in v.items()}} for k, v in sorted(by_month.items())
        ],
        "by_customer": _erp_sum(db, "Sales Invoice", "base_grand_total", "customer", where=submitted),
        "gst_note": "Tax totals are as recorded in ERPNext. GST returns are prepared in ERPNext, not here.",
    }


@router.get("/bi/trends")
def bi_trends(db: Db, _: Staff = Depends(require("analytics.view"))) -> dict:
    """Simple trend with a clearly labelled projection, only when there is enough history."""
    series = _series(db, "pageview", 120, True)
    if len(series) < 28:
        return {
            "actual": series,
            "projection": None,
            "note": f"Not enough history for a projection ({len(series)} of 28 days needed).",
        }
    ys = [p["value"] for p in series[-28:]]
    n = len(ys)
    mean_x, mean_y = (n - 1) / 2, sum(ys) / n
    slope = sum((i - mean_x) * (y - mean_y) for i, y in enumerate(ys)) / sum(
        (i - mean_x) ** 2 for i in range(n)
    )
    return {
        "actual": series,
        "projection": {
            "method": "28-day linear trend",
            "label": "Estimate",
            "next_7_days_per_day": [round(mean_y + slope * (n - mean_x + i), 1) for i in range(7)],
        },
        "note": "Projection is an estimate from website traffic only.",
    }


# ---------------------------------------------------------------- sync, audit, security


@router.get("/sync")
def sync_status(db: Db, _: Staff = Depends(require_any("sync.manage", "dashboard.view"))) -> dict:
    counts = dict(db.execute(select(OutboxEvent.status, func.count()).group_by(OutboxEvent.status)).all())
    return {
        "cursors": [serialize(c) for c in db.scalars(select(SyncCursor).order_by(SyncCursor.doctype))],
        "outbox": counts,
        "conflicts_open": db.scalar(
            select(func.count()).select_from(SyncConflict).where(SyncConflict.resolved.is_(False))
        ),
    }


@router.get("/sync/events")
def sync_events(db: Db, _: Staff = Depends(require("sync.manage")), status: str | None = None) -> dict:
    q = select(OutboxEvent).order_by(OutboxEvent.created_at.desc()).limit(200)
    if status:
        q = q.where(OutboxEvent.status == status)
    return {
        "items": [serialize(e) for e in db.scalars(q)],
        "conflicts": [
            serialize(c)
            for c in db.scalars(select(SyncConflict).order_by(SyncConflict.created_at.desc()).limit(100))
        ],
    }


@router.post("/sync/events/{event_id}/retry")
def sync_retry(event_id: str, db: Db, staff: Staff = Depends(require("sync.manage"))) -> dict:
    e = _get(db, OutboxEvent, event_id)
    outbox.retry(db, e)
    audit.record(db, actor=staff, action="sync.retry", entity="outbox_event", entity_id=e.id)
    db.commit()
    return serialize(e)


@router.get("/audit")
def audit_list(
    db: Db,
    _: Staff = Depends(require("audit.view")),
    page: Annotated[int, Query(ge=1)] = 1,
    action: str | None = None,
    actor: str | None = None,
) -> dict:
    q = select(AuditLog)
    if action:
        q = q.where(AuditLog.action.like(f"{action.replace('%', '')}%"))
    if actor:
        q = q.where(AuditLog.actor_label == actor)
    rows = db.scalars(q.order_by(AuditLog.id.desc()).offset((page - 1) * 100).limit(100))
    return {"items": [serialize(r) for r in rows]}


@router.get("/audit/verify")
def audit_verify(db: Db, _: Staff = Depends(require("audit.view"))) -> dict:
    return audit.verify_chain(db)


@router.get("/security/events")
def security_events(db: Db, _: Staff = Depends(require("audit.view")), status: str | None = None) -> dict:
    q = select(SecurityEvent).order_by(SecurityEvent.id.desc()).limit(300)
    if status:
        q = q.where(SecurityEvent.status == status)
    rows = list(db.scalars(q))
    since = now() - timedelta(hours=24)
    by_kind = dict(
        db.execute(
            select(SecurityEvent.kind, func.count())
            .where(SecurityEvent.at >= since)
            .group_by(SecurityEvent.kind)
        ).all()
    )
    # Suspicious activity: many failures from one fingerprint within an hour.
    hot = db.execute(
        select(SecurityEvent.fingerprint, func.count())
        .where(
            and_(
                SecurityEvent.at >= now() - timedelta(hours=1),
                SecurityEvent.kind.in_(["login_failed", "reauth_failed"]),
            )
        )
        .group_by(SecurityEvent.fingerprint)
        .having(func.count() >= 5)
    )
    return {
        "items": [serialize(r) for r in rows],
        "last_24h": by_kind,
        "suspicious_sources": [{"fingerprint": f[:12], "failures": c} for f, c in hot],
    }


class ResolveIn(BaseModel):
    status: Literal["investigating", "resolved"]
    resolution: str | None = Field(default=None, max_length=2000)


@router.post("/security/events/{event_id}")
def security_resolve(
    event_id: int, body: ResolveIn, db: Db, staff: Staff = Depends(require("security.manage"))
):
    e = db.get(SecurityEvent, event_id)
    if e is None:
        raise ApiError(404, "not_found", "Not found.")
    e.status, e.resolution = body.status, body.resolution
    audit.record(
        db,
        actor=staff,
        action="security.event_update",
        entity="security_event",
        entity_id=e.id,
        detail={"status": body.status},
    )
    db.commit()
    return serialize(e)


@router.get("/products/{product_id}/overview")
def product_overview(product_id: str, db: Db, _: Staff = Depends(require("products.edit"))) -> dict:
    p = _get(db, Product, product_id)
    erp = db.get(ErpRecord, ("Item", p.erp_item_code)) if p.erp_item_code else None
    prices = db.scalars(select(Price).where(Price.product_id == p.id))
    return serialize(p) | {
        "translations": [serialize(t) for t in p.translations],
        "erp_item": erp.data if erp else None,
        "prices": [serialize(x) for x in prices],
        "batches": [serialize(b) for b in db.scalars(select(Batch).where(Batch.product_id == p.id))],
    }


@router.get("/seo/recommendations")
def seo_recommendations(db: Db, _: Staff = Depends(require("seo.manage"))) -> dict:
    """Automated, rule-based checks over published content and products."""
    issues = []
    for e in db.scalars(select(ContentEntry).where(ContentEntry.status == "published")).unique():
        title = (e.seo or {}).get("title") or e.title
        desc = (e.seo or {}).get("description") or e.excerpt or ""
        if len(title) > 60:
            issues.append(
                {
                    "target": f"{e.kind}/{e.slug}",
                    "issue": "Title longer than 60 characters",
                    "severity": "low",
                }
            )
        if not 70 <= len(desc) <= 160:
            issues.append(
                {
                    "target": f"{e.kind}/{e.slug}",
                    "issue": "Meta description should be 70–160 characters",
                    "severity": "medium",
                }
            )
        if e.kind == "article" and len((e.body or "").split()) < 300:
            issues.append(
                {
                    "target": f"{e.kind}/{e.slug}",
                    "issue": "Thin article (under 300 words)",
                    "severity": "medium",
                }
            )
        if e.kind == "article" and "](/" not in (e.body or ""):
            issues.append({"target": f"{e.kind}/{e.slug}", "issue": "No internal links", "severity": "low"})
        if e.kind == "article" and not e.cover_asset_id:
            issues.append(
                {"target": f"{e.kind}/{e.slug}", "issue": "No cover image (Open Graph)", "severity": "low"}
            )
    for p in db.scalars(select(Product).where(Product.status == "published")).unique():
        en = next((t for t in p.translations if t.locale == "en"), None)
        if not en or not en.seo_description:
            issues.append(
                {"target": f"product/{p.slug}", "issue": "Missing SEO description", "severity": "medium"}
            )
        if not p.hero_asset_id:
            issues.append(
                {"target": f"product/{p.slug}", "issue": "No approved product image", "severity": "low"}
            )
    searches = db.execute(
        select(AnalyticsEvent.props["query"].astext, func.count())
        .where(AnalyticsEvent.name == "search", AnalyticsEvent.props["results"].astext == "0")
        .group_by(1)
        .order_by(func.count().desc())
        .limit(20)
    )
    return {
        "issues": issues,
        "content_gaps": [{"query": q, "searches": c} for q, c in searches if q],
        "note": "Content gaps are on-site searches that returned no results.",
    }
