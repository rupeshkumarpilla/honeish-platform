"""Sync API used only by the ERPNext connector (HMAC-signed requests). ERPNext is never called from here: the
connector runs next to ERPNext and makes outbound calls only, so ERPNext never needs to be publicly reachable.

Ownership rules applied on ingest:
- Item, Item Price, Batch, Quality Inspection, Bin, invoices, orders: ERPNext owns every field; we overwrite caches.
- Price: amount/currency come from ERPNext; any change clears website approval (must be re-approved to show).
- Batch: dates and item come from ERPNext; `public` and `public_note` are website-owned and never overwritten.
- Lead: website owns pipeline stage; if ERPNext marks a lead Converted / Do Not Contact after our last change,
  ERPNext wins for that status and a SyncConflict row records the decision.
- Users/roles: ERPNext owns role assignments and the enabled flag.
"""

import hashlib
import hmac
import secrets
import time
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import audit
from app.core.capabilities import HONEISH_ROLES
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.util import get_setting, now
from app.db.session import get_db
from app.domain import outbox
from app.models import (
    Activity,
    Batch,
    Enquiry,
    ErpRecord,
    Lead,
    OrderEvent,
    PipelineStage,
    Price,
    Product,
    QualityInspection,
    Shipment,
    StaffUser,
    SyncConflict,
    SyncCursor,
    Ticket,
)

router = APIRouter(prefix="/v1/connector", tags=["connector"])
Db = Annotated[Session, Depends(get_db)]
MAX_SKEW = 300
CACHED_DOCTYPES = {
    "Item",
    "Item Price",
    "Batch",
    "Quality Inspection",
    "Bin",
    "Sales Invoice",
    "Sales Order",
    "Purchase Order",
    "Work Order",
    "Customer",
    "Lead",
    "User",
}


def sign(key: str, timestamp: str, body: bytes, nonce: str = "") -> str:
    return hmac.new(key.encode(), f"{timestamp}.{nonce}.".encode() + body, hashlib.sha256).hexdigest()


async def verify_connector(request: Request) -> None:
    ts = request.headers.get("x-honeish-timestamp", "")
    sig = request.headers.get("x-honeish-signature", "")
    nonce = request.headers.get("x-honeish-nonce", "")
    body = await request.body()
    if not 16 <= len(nonce) <= 64:
        raise ApiError(401, "unauthorized", "Missing nonce.")
    if not ts.isdigit() or abs(time.time() - int(ts)) > MAX_SKEW:
        raise ApiError(401, "unauthorized", "Stale or missing timestamp.")
    expected = sign(get_settings().connector_key, ts, body, nonce)
    if not hmac.compare_digest(expected, sig):
        raise ApiError(401, "unauthorized", "Invalid signature.")
    # Replay protection: each signature is accepted once within its validity window.
    from sqlalchemy.exc import IntegrityError

    from app.db.session import get_sessionmaker
    from app.models import IdempotencyKey

    with get_sessionmaker()() as db:
        db.add(IdempotencyKey(key=f"sig-{sig[:76]}", scope="connector-signature", response={}))
        try:
            db.commit()
        except IntegrityError:
            raise ApiError(401, "unauthorized", "Replayed request.") from None


Auth = Depends(verify_connector)


ERP_TZ = ZoneInfo("Asia/Kolkata")  # ERPNext stores naive timestamps in its system time zone


def _dt(v) -> datetime | None:
    if not v:
        return None
    try:
        parsed = datetime.fromisoformat(str(v))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=ERP_TZ)


def _ist_day(dt: datetime) -> str:
    """ERPNext posting dates are calendar days in the company's time zone (IST)."""
    return dt.astimezone(ERP_TZ).date().isoformat()


def _d(v) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


class IngestIn(BaseModel):
    doctype: str = Field(max_length=80)
    records: list[dict] = Field(max_length=500)
    cursor: str | None = Field(default=None, max_length=40)


def _cache(db: Session, doctype: str, rec: dict) -> None:
    db.execute(
        insert(ErpRecord)
        .values(
            doctype=doctype,
            name=rec["name"],
            data=rec,
            erp_modified=_dt(rec.get("modified")),
            synced_at=now(),
        )
        .on_conflict_do_update(
            index_elements=["doctype", "name"],
            set_={"data": rec, "erp_modified": _dt(rec.get("modified")), "synced_at": now()},
        )
    )


def _price_map(db: Session) -> dict:
    """Setting `price_lists`: {"Standard Selling": {"region": "IN", "kind": "retail"}, ...}"""
    from app.models import Setting

    row = db.get(Setting, "price_lists")
    return row.value if row else {"Standard Selling": {"region": "IN", "kind": "retail"}}


def ingest_item_price(db: Session, rec: dict) -> None:
    product = db.scalar(select(Product).where(Product.erp_item_code == rec.get("item_code")))
    mapping = _price_map(db).get(rec.get("price_list"))
    if product is None or mapping is None or not rec.get("selling", 1):
        return
    row = db.scalar(select(Price).where(Price.erp_name == rec["name"]))
    amount = Decimal(str(rec.get("price_list_rate") or 0))
    currency = rec.get("currency") or "INR"
    if row is None:
        db.add(
            Price(
                product_id=product.id,
                price_list=rec["price_list"],
                kind=mapping["kind"],
                region_code=mapping["region"],
                currency=currency,
                amount=amount,
                source="erp",
                erp_name=rec["name"],
                valid_from=_d(rec.get("valid_from")),
                valid_upto=_d(rec.get("valid_upto")),
            )
        )
        return
    if row.amount != amount or row.currency != currency:
        if row.approved:
            db.add(
                SyncConflict(
                    doctype="Item Price",
                    name=rec["name"],
                    field="price_list_rate",
                    website_value={"approved_amount": str(row.amount)},
                    erp_value={"amount": str(amount)},
                    resolution="erp_wins",
                    resolved=True,
                )
            )
        row.amount, row.currency, row.approved, row.approved_by, row.approved_at = (
            amount,
            currency,
            False,
            None,
            None,
        )
    row.valid_from, row.valid_upto = _d(rec.get("valid_from")), _d(rec.get("valid_upto"))


def ingest_batch(db: Session, rec: dict) -> None:
    row = db.scalar(select(Batch).where(Batch.batch_no == rec["name"]))
    product = db.scalar(select(Product).where(Product.erp_item_code == rec.get("item")))
    if row is None:
        row = Batch(batch_no=rec["name"], qr_token=secrets.token_urlsafe(12)[:16])
        db.add(row)
    row.erp_item_code = rec.get("item")
    row.product_id = product.id if product else row.product_id
    row.manufactured_on = _d(rec.get("manufacturing_date"))
    row.expires_on = _d(rec.get("expiry_date"))
    row.erp_modified = _dt(rec.get("modified"))
    if rec.get("disabled"):
        row.public = False  # a disabled batch in ERPNext is withdrawn from the website


def ingest_quality(db: Session, rec: dict) -> None:
    if rec.get("docstatus") != 1:
        return  # only submitted inspections are records of fact
    batch = (
        db.scalar(select(Batch).where(Batch.batch_no == rec.get("batch_no"))) if rec.get("batch_no") else None
    )
    row = db.scalar(select(QualityInspection).where(QualityInspection.erp_name == rec["name"]))
    if row is None:
        row = QualityInspection(erp_name=rec["name"])
        db.add(row)
    row.batch_id = batch.id if batch else None
    row.inspection_type = rec.get("inspection_type")
    row.status = rec.get("status")
    row.inspected_on = _d(rec.get("report_date"))
    row.readings = [
        {
            "parameter": r.get("specification"),
            "status": r.get("status"),
            "reading": r.get("reading_1") or r.get("reading_value"),
            "min": r.get("min_value"),
            "max": r.get("max_value"),
        }
        for r in rec.get("readings", [])
    ]
    row.erp_modified = _dt(rec.get("modified"))


ERP_FINAL_STATUSES = {"Converted": "won", "Do Not Contact": "lost"}


def ingest_lead(db: Session, rec: dict) -> None:
    lead = db.scalar(select(Lead).where(Lead.erp_lead == rec["name"]))
    if lead is None:
        return  # leads created directly in ERPNext stay in ERPNext
    erp_mod = _dt(rec.get("modified"))
    lead.erp_modified = erp_mod
    outcome = ERP_FINAL_STATUSES.get(rec.get("status"))
    if (
        outcome
        and lead.stage.outcome != outcome
        and erp_mod
        and lead.updated_at
        and erp_mod > lead.updated_at
    ):
        stage = db.scalar(
            select(PipelineStage).where(
                PipelineStage.pipeline_id == lead.pipeline_id, PipelineStage.outcome == outcome
            )
        )
        if stage:
            db.add(
                SyncConflict(
                    doctype="Lead",
                    name=rec["name"],
                    field="status",
                    website_value={"stage": lead.stage.name},
                    erp_value={"status": rec.get("status")},
                    resolution="erp_wins",
                    resolved=True,
                )
            )
            db.add(
                Activity(
                    lead_id=lead.id, kind="system", body=f"ERPNext marked this lead {rec.get('status')}."
                )
            )
            lead.stage_id = stage.id
            if outcome == "won":
                lead.converted_at = now()
                lead.erp_customer = rec.get("customer") or lead.erp_customer


def ingest_user(db: Session, rec: dict) -> None:
    roles = sorted({r for r in rec.get("roles", []) if r in HONEISH_ROLES})
    user = db.scalar(select(StaffUser).where(StaffUser.erp_user == rec["name"]))
    if user is None:
        user = db.scalar(select(StaffUser).where(StaffUser.email == (rec.get("email") or "").lower()))
    if user is None:
        if not roles or not rec.get("enabled"):
            return
        user = StaffUser(
            email=(rec.get("email") or rec["name"]).lower(),
            full_name=rec.get("full_name") or rec["name"],
            erp_user=rec["name"],
            is_active=True,
        )  # no password until one is set (see cli)
        db.add(user)
    if user.erp_roles != roles or user.is_active != bool(rec.get("enabled")):
        audit.record(
            db,
            actor="erpnext-sync",
            action="staff.roles_synced",
            entity="staff_user",
            entity_id=user.id,
            detail={"roles": roles, "enabled": bool(rec.get("enabled"))},
            severity="notice",
        )
    user.erp_user = rec["name"]
    user.erp_roles = roles
    if not user.is_break_glass:
        user.is_active = bool(rec.get("enabled")) and bool(roles)
    user.department = rec.get("department") or user.department
    user.roles_synced_at = now()


HANDLERS = {
    "Item Price": ingest_item_price,
    "Batch": ingest_batch,
    "Quality Inspection": ingest_quality,
    "Lead": ingest_lead,
    "User": ingest_user,
}


@router.post("/ingest", dependencies=[Auth])
def ingest(body: IngestIn, db: Db) -> dict:
    if body.doctype not in CACHED_DOCTYPES:
        raise ApiError(422, "validation_error", "Unsupported doctype.")
    handler = HANDLERS.get(body.doctype)
    for rec in body.records:
        if not isinstance(rec.get("name"), str):
            continue
        if body.doctype != "User":  # user documents are not cached (personal data minimisation)
            _cache(db, body.doctype, rec)
        if handler:
            handler(db, rec)
        db.flush()
    cur = db.get(SyncCursor, body.doctype) or SyncCursor(doctype=body.doctype)
    if body.cursor:
        cur.last_modified = body.cursor
    cur.last_run_at, cur.last_status, cur.last_error = now(), "ok", None
    cur.records = (cur.records or 0) + len(body.records)
    db.merge(cur)
    db.commit()
    return {"accepted": len(body.records)}


class StatusIn(BaseModel):
    doctype: str
    status: str = Field(max_length=20)
    error: str | None = Field(default=None, max_length=2000)


@router.post("/status", dependencies=[Auth])
def report_status(body: StatusIn, db: Db) -> dict:
    cur = db.get(SyncCursor, body.doctype) or SyncCursor(doctype=body.doctype)
    cur.last_run_at, cur.last_status, cur.last_error = now(), body.status, body.error
    db.merge(cur)
    db.commit()
    return {"ok": True}


@router.get("/cursors", dependencies=[Auth])
def cursors(db: Db) -> dict:
    return {c.doctype: c.last_modified for c in db.scalars(select(SyncCursor))}


# ---------------------------------------------------------------- outbound (website -> ERPNext) work items

LEAD_STATUS_DEFAULT = "Lead"


def _unit_price(db: Session, prod: Product):
    from app.commerce.pricing import unit_price

    return unit_price(db, prod)


def lead_payload(db: Session, lead: Lead) -> dict:
    first, _, last = lead.contact_name.partition(" ")
    doc = {
        "first_name": first[:140],
        "last_name": last[:140] or None,
        "email_id": lead.email,
        "mobile_no": lead.phone,
        "company_name": lead.company,
        "status": lead.stage.erp_status or LEAD_STATUS_DEFAULT,
        "type": "Client"
        if lead.segment == "b2c"
        else "Channel Partner"
        if lead.segment in {"distributor", "retailer"}
        else "Client",
    }
    enquiries = list(db.scalars(select(Enquiry).where(Enquiry.lead_id == lead.id)))
    items = []
    for e in enquiries:
        for it in e.items:
            prod = db.get(Product, it.product_id) if it.product_id else None
            if prod and prod.erp_item_code:
                items.append(
                    {
                        "item_code": prod.erp_item_code,
                        "qty": float(it.quantity),
                        "enquiry": e.reference,
                        # indicative rate for the Opportunity (ERPNext requires one): approved list price or 0
                        "rate": float(_unit_price(db, prod) or 0),
                    }
                )
    return {
        "lead": {k: v for k, v in doc.items() if v is not None},
        "items": items,
        "references": [e.reference for e in enquiries],
        "erp_lead": lead.erp_lead,
        "erp_opportunity": next((e.erp_opportunity for e in enquiries if e.erp_opportunity), None),
    }


def issue_payload(db: Session, t: Ticket) -> dict:
    first = next((m.body for m in t.messages if m.direction == "inbound"), "")
    status = {"open": "Open", "pending": "Replied", "resolved": "Resolved", "closed": "Closed"}[t.status]
    return {
        "issue": {
            "subject": f"[{t.reference}] {t.subject}"[:140],
            "raised_by": t.email,
            "description": first[:5000],
            "status": status,
        },
        "erp_issue": t.erp_issue,
        "reference": t.reference,
    }


@router.post("/outbox/lease", dependencies=[Auth])
def lease(db: Db) -> dict:
    events = outbox.lease(db, ["erp.lead.upsert", "erp.issue.upsert", *ORDER_TOPICS], limit=20)
    out = []
    for e in events:
        try:
            if e.topic == "erp.lead.upsert":
                lead = db.get(Lead, uuid.UUID(e.payload["lead_id"]))
                body = lead_payload(db, lead) if lead else None
            elif e.topic in ORDER_TOPICS:
                body = commerce_payload(db, e)
            else:
                t = db.get(Ticket, uuid.UUID(e.payload["ticket_id"]))
                body = issue_payload(db, t) if t else None
        except (KeyError, ValueError):
            body = None
        if body is None:
            outbox.fail(db, e, "Source record no longer exists", permanent=True)
            continue
        out.append({"id": str(e.id), "topic": e.topic, "attempt": e.attempts, "body": body})
    db.commit()
    return {"events": out}


class AckIn(BaseModel):
    ok: bool
    result: dict = Field(default_factory=dict)
    error: str | None = Field(default=None, max_length=2000)
    retryable: bool = True


@router.post("/outbox/{event_id}/ack", dependencies=[Auth])
def ack(event_id: uuid.UUID, body: AckIn, db: Db) -> dict:
    from app.models import OutboxEvent

    e = db.get(OutboxEvent, event_id)
    if e is None or e.status != "leased":
        raise ApiError(409, "conflict", "Event is not leased.")
    if not body.ok:
        outbox.fail(db, e, body.error or "unknown error", permanent=not body.retryable)
        db.commit()
        return {"status": e.status}
    outbox.complete(db, e, body.result)
    if e.topic == "erp.lead.upsert":
        lead = db.get(Lead, uuid.UUID(e.payload["lead_id"]))
        if lead and body.result.get("erp_lead"):
            holder = db.scalar(
                select(Lead).where(Lead.erp_lead == body.result["erp_lead"], Lead.id != lead.id)
            )
            if holder is None:
                lead.erp_lead = body.result["erp_lead"]
            else:  # ERPNext de-duplicated two website leads onto one record: keep one owner, link the other.
                db.add(
                    SyncConflict(
                        doctype="Lead",
                        name=body.result["erp_lead"],
                        field="email_id",
                        website_value={"lead": str(lead.id)},
                        erp_value={"lead": str(holder.id)},
                        resolution="linked_to_existing",
                        resolved=True,
                    )
                )
                db.add(
                    Activity(
                        lead_id=lead.id,
                        kind="system",
                        body=f"Matched existing ERPNext lead {body.result['erp_lead']} (same email).",
                    )
                )
            for enq in db.scalars(select(Enquiry).where(Enquiry.lead_id == lead.id)):
                enq.erp_lead, enq.sync_status = body.result["erp_lead"], "synced"
                if body.result.get("erp_opportunity"):
                    enq.erp_opportunity = enq.erp_opportunity or body.result["erp_opportunity"]
    elif e.topic == "erp.issue.upsert":
        t = db.get(Ticket, uuid.UUID(e.payload["ticket_id"]))
        if t and body.result.get("erp_issue"):
            t.erp_issue = body.result["erp_issue"]
    elif e.topic in ORDER_TOPICS:
        apply_commerce_result(db, e, body.result)
    db.commit()
    return {"status": e.status}


# ---------------------------------------------------------------- commerce (website orders -> ERPNext documents)

ORDER_TOPICS = [
    "erp.customer.upsert",
    "erp.order.submit",
    "erp.order.paid",
    "erp.order.shipped",
    "erp.order.cancelled",
    "erp.order.refunded",
]
ERP_ORDER_FIELDS = (
    "erp_customer",
    "erp_sales_order",
    "erp_sales_invoice",
    "erp_payment_entry",
    "erp_delivery_note",
    "erp_credit_note",
)


def _customer_doc(email: str, name: str, phone: str | None, kind: str, demo: bool) -> dict:
    return {
        "email": email,
        "name": name,
        "phone": phone,
        "group": "DEMO Wholesale" if kind == "wholesale" else "DEMO Retail",
        "type": "Company" if kind == "wholesale" else "Individual",
        "demo": demo,
    }


def commerce_payload(db: Session, e) -> dict | None:
    from app.models import CustomerAccount, Order, Payment, Refund

    if e.topic == "erp.customer.upsert":
        c = db.get(CustomerAccount, uuid.UUID(e.payload["customer_id"]))
        if c is None or c.status != "active":
            return None
        return {
            "customer": _customer_doc(c.email, c.company or c.full_name, c.phone, c.kind, c.is_demo),
            "erp_customer": c.erp_customer,
        }
    o = db.get(Order, uuid.UUID(e.payload["order_id"]))
    if o is None:
        return None
    acct = db.get(CustomerAccount, o.customer_id) if o.customer_id else None
    pay = db.scalar(
        select(Payment).where(
            Payment.order_id == o.id, Payment.status.in_(["captured", "refunded", "partially_refunded"])
        )
    )
    shp = db.scalar(select(Shipment).where(Shipment.order_id == o.id).order_by(Shipment.created_at))
    body = {
        "number": o.number,
        "posting_date": _ist_day(o.placed_at),
        "kind": o.customer_kind,
        "demo": o.is_demo,
        "customer": _customer_doc(
            o.email,
            (acct.company or acct.full_name) if acct else o.shipping_address.get("name", o.email),
            o.phone,
            o.customer_kind,
            o.is_demo,
        ),
        "erp_customer": o.erp_customer or (acct.erp_customer if acct else None),
        "items": [{"item_code": i.sku, "qty": i.quantity, "rate": float(i.unit_price)} for i in o.items],
        "discount": float(o.discount_total),
        "shipping": float(o.shipping_total),
        "tax": float(o.tax_total),
        "grand_total": float(o.grand_total),
        "address": o.shipping_address,
        "payment_ref": pay.provider_ref if pay else None,
        "paid_on": _ist_day(paid_at)
        if (
            paid_at := db.scalar(
                select(OrderEvent.at).where(OrderEvent.order_id == o.id, OrderEvent.kind == "mark_paid")
            )
        )
        else None,
        "ship_date": _ist_day(shp.shipped_at) if shp and shp.shipped_at else None,
        **{f: getattr(o, f) for f in ERP_ORDER_FIELDS},
        "invoice_pdf": o.invoice_asset_id is not None,
    }
    if e.topic == "erp.order.refunded":
        r = db.get(Refund, uuid.UUID(e.payload["refund_id"]))
        body["refund"] = (
            {
                "amount": float(r.amount),
                "full": r.amount >= o.grand_total,
                "date": _ist_day(r.created_at),
            }
            if r
            else None
        )
    if any(not it["item_code"] for it in body["items"]):
        return None  # cannot represent products without an ERPNext item
    return body


def apply_commerce_result(db: Session, e, result: dict) -> None:
    from app.commerce.orders import event
    from app.models import CustomerAccount, Order

    if e.topic == "erp.customer.upsert":
        c = db.get(CustomerAccount, uuid.UUID(e.payload["customer_id"]))
        if c and result.get("erp_customer"):
            c.erp_customer = result["erp_customer"]
        return
    o = db.get(Order, uuid.UUID(e.payload["order_id"]))
    if o is None:
        return
    changed = [f for f in ERP_ORDER_FIELDS if result.get(f) and getattr(o, f) != result[f]]
    for f in changed:
        setattr(o, f, result[f])
    if o.customer_id and result.get("erp_customer"):
        acct = db.get(CustomerAccount, o.customer_id)
        if acct and not acct.erp_customer:
            acct.erp_customer = result["erp_customer"]
    o.sync_status = "synced"
    if result.get("manual"):
        db.add(
            SyncConflict(
                doctype="Sales Invoice",
                name=o.erp_sales_invoice or o.number,
                field="refund",
                website_value={"order": o.number},
                erp_value={"note": result["manual"]},
                resolution="manual",
            )
        )
    if changed:
        event(
            db,
            o,
            "erp_synced",
            "Recorded in ERPNext: "
            + ", ".join(f"{f.replace('erp_', '').replace('_', ' ')} {result[f]}" for f in changed),
            actor="erpnext-sync",
            visible=False,
        )


@router.post("/orders/{number}/invoice", dependencies=[Auth])
async def upload_invoice(number: str, request: Request, db: Db) -> dict:
    """The connector uploads the ERPNext invoice PDF so customers can download it without reaching ERPNext."""
    import io

    from app.core.storage import get_storage
    from app.models import Asset, AssetVersion, Order

    o = db.scalar(select(Order).where(Order.number == number))
    if o is None:
        raise ApiError(404, "not_found", "Order not found.")
    data = await request.body()
    boundary_free = data.split(b"\r\n\r\n", 1)[-1].rsplit(b"\r\n--", 1)[0] if data.startswith(b"--") else data
    if not boundary_free.startswith(b"%PDF-") or len(boundary_free) > 5_000_000:
        raise ApiError(415, "unsupported_file", "Expected a PDF.")
    asset = db.get(Asset, o.invoice_asset_id) if o.invoice_asset_id else None
    if asset is None:
        asset = Asset(
            title=f"Invoice {o.number}",
            kind="pdf",
            mime_type="application/pdf",
            visibility="private",
            status="approved",
            tags=["invoice", "personal-data", *(["demo"] if o.is_demo else [])],
            meta={"order": o.number},
            current_version=0,
        )
        db.add(asset)
        db.flush()
    version = asset.current_version + 1
    key = f"private/invoices/{o.number}/v{version}.pdf"
    size, sha = get_storage().put(key, io.BytesIO(boundary_free))
    db.add(
        AssetVersion(
            asset_id=asset.id,
            version=version,
            storage_key=key,
            filename=f"{o.number}.pdf",
            size_bytes=size,
            sha256=sha,
        )
    )
    asset.current_version = version
    o.invoice_asset_id = asset.id
    db.commit()
    return {"ok": True}


@router.get("/config", dependencies=[Auth])
def config(db: Db) -> dict:
    """What the connector should pull, so behaviour is controlled centrally."""
    return {
        "doctypes": sorted(CACHED_DOCTYPES - {"Lead"}) + ["Lead"],
        "honeish_roles": sorted(HONEISH_ROLES),
        "inventory": get_setting(db, "inventory"),
    }
