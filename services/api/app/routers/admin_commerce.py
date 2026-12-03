"""Admin commerce: orders and fulfilment, refunds and returns, customers, inventory, sales KPIs, the dev mailbox and
commerce settings. Every state change goes through app.commerce.orders (row lock + event + audit + outbox)."""

import csv
import io
import re
import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth import Staff, require
from app.commerce import orders as ops
from app.commerce.pricing import DEFAULT_COMMERCE, config, money, stock, unit_price
from app.core import audit
from app.core.errors import ApiError
from app.core.storage import get_storage
from app.db.session import get_db
from app.models import (
    AssetVersion,
    CustomerAccount,
    CustomerAddress,
    MailMessage,
    Order,
    OrderEvent,
    OrderItem,
    Payment,
    Product,
    Refund,
    ReturnRequest,
    Setting,
    Shipment,
)

router = APIRouter(prefix="/v1/admin", tags=["admin-commerce"])
Db = Annotated[Session, Depends(get_db)]


def _order(db: Session, number: str) -> Order:
    o = db.scalar(select(Order).where(Order.number == number))
    if o is None:
        raise ApiError(404, "not_found", "Order not found.")
    return o


def _row(o: Order) -> dict:
    return {
        "number": o.number,
        "placed_at": o.placed_at,
        "email": o.email,
        "name": (o.shipping_address or {}).get("name"),
        "customer_kind": o.customer_kind,
        "status": o.status,
        "status_label": ops.CUSTOMER_LABEL.get(o.status, o.status),
        "payment_status": o.payment_status,
        "fulfilment_status": o.fulfilment_status,
        "grand_total": str(o.grand_total),
        "refunded_total": str(o.refunded_total),
        "items": sum(i.quantity for i in o.items),
        "sync_status": o.sync_status,
        "is_demo": o.is_demo,
    }


def _filtered(
    db: Session,
    status: str | None,
    q: str | None,
    kind: str | None,
    demo: bool | None,
    since: datetime | None,
    until: datetime | None,
):
    s = select(Order)
    if status:
        s = s.where(Order.status.in_(status.split(",")))
    if kind:
        s = s.where(Order.customer_kind == kind)
    if demo is not None:
        s = s.where(Order.is_demo.is_(demo))
    if since:
        s = s.where(Order.placed_at >= since)
    if until:
        s = s.where(Order.placed_at < until)
    if q:
        like = f"%{q.strip()[:80]}%"
        s = s.where(or_(Order.number.ilike(like), Order.email.ilike(like), Order.phone.ilike(like)))
    return s


@router.get("/orders")
def list_orders(
    db: Db,
    _: Staff = Depends(require("orders.view")),
    status: str | None = None,
    q: str | None = None,
    kind: Literal["retail", "wholesale"] | None = None,
    demo: bool | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=100),
) -> dict:
    base = _filtered(db, status, q, kind, demo, since, until)
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    rows = db.scalars(base.order_by(Order.placed_at.desc()).offset((page - 1) * size).limit(size)).unique()
    counts = dict(db.execute(select(Order.status, func.count()).group_by(Order.status)).all())
    return {"items": [_row(o) for o in rows], "total": total, "page": page, "size": size, "counts": counts}


@router.get("/orders.csv")
def export_orders(
    db: Db,
    staff: Staff = Depends(require("orders.view")),
    status: str | None = None,
    q: str | None = None,
    kind: Literal["retail", "wholesale"] | None = None,
    demo: bool | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> StreamingResponse:
    buf = io.StringIO()
    w = csv.writer(buf)
    cols = [
        "number",
        "placed_at",
        "status",
        "payment_status",
        "customer_kind",
        "email",
        "subtotal",
        "discount_total",
        "shipping_total",
        "tax_total",
        "grand_total",
        "refunded_total",
        "coupon_code",
        "erp_sales_order",
        "erp_sales_invoice",
        "is_demo",
    ]
    w.writerow(cols)
    for o in db.scalars(
        _filtered(db, status, q, kind, demo, since, until).order_by(Order.placed_at)
    ).unique():
        w.writerow([_csv_safe(getattr(o, c)) for c in cols])
    audit.record(db, actor=staff, action="orders.export", entity="order", detail={"status": status})
    db.commit()
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="honeish-orders.csv"'},
    )


def _csv_safe(v) -> str:
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@") and not re.fullmatch(r"-?[0-9.]+", s) else s


@router.get("/orders/{number}")
def order_detail(number: str, db: Db, _: Staff = Depends(require("orders.view"))) -> dict:
    o = _order(db, number)
    oid = o.id
    return {
        **_row(o),
        "phone": o.phone,
        "subtotal": str(o.subtotal),
        "discount_total": str(o.discount_total),
        "shipping_total": str(o.shipping_total),
        "tax_total": str(o.tax_total),
        "tax_label": o.tax_label,
        "coupon_code": o.coupon_code,
        "shipping_method": o.shipping_method,
        "shipping_address": o.shipping_address,
        "notes": o.notes,
        "version": o.version,
        "erp": {
            k: getattr(o, k)
            for k in (
                "erp_customer",
                "erp_sales_order",
                "erp_sales_invoice",
                "erp_payment_entry",
                "erp_delivery_note",
                "erp_credit_note",
            )
        },
        "has_invoice": o.invoice_asset_id is not None,
        "lines": [
            {
                "id": str(i.id),
                "sku": i.sku,
                "name": i.name,
                "flavour": i.flavour,
                "format": i.format,
                "unit_price": str(i.unit_price),
                "quantity": i.quantity,
                "line_total": str(i.line_total),
                "returned_qty": i.returned_qty,
            }
            for i in o.items
        ],
        "events": [
            {
                "at": e.at,
                "kind": e.kind,
                "message": e.message,
                "actor": e.actor,
                "customer_visible": e.customer_visible,
            }
            for e in db.scalars(select(OrderEvent).where(OrderEvent.order_id == oid).order_by(OrderEvent.at))
        ],
        "payments": [
            {
                "provider": p.provider,
                "ref": p.provider_ref,
                "amount": str(p.amount),
                "status": p.status,
                "reason": p.failure_reason,
                "at": p.created_at,
            }
            for p in db.scalars(select(Payment).where(Payment.order_id == oid).order_by(Payment.created_at))
        ],
        "refunds": [
            {
                "amount": str(r.amount),
                "reason": r.reason,
                "status": r.status,
                "actor": r.actor,
                "at": r.created_at,
            }
            for r in db.scalars(select(Refund).where(Refund.order_id == oid).order_by(Refund.created_at))
        ],
        "shipments": [
            {
                "carrier": s.carrier,
                "tracking_number": s.tracking_number,
                "status": s.status,
                "shipped_at": s.shipped_at,
                "delivered_at": s.delivered_at,
            }
            for s in db.scalars(select(Shipment).where(Shipment.order_id == oid))
        ],
        "returns": [
            {
                "id": str(r.id),
                "items": r.items,
                "reason": r.reason,
                "resolution": r.resolution,
                "status": r.status,
                "admin_note": r.admin_note,
                "at": r.created_at,
            }
            for r in db.scalars(select(ReturnRequest).where(ReturnRequest.order_id == oid))
        ],
    }


class ActionIn(BaseModel):
    action: Literal["start_processing", "pack", "ship", "deliver", "cancel"]
    version: int | None = None  # optimistic check: reject if someone else changed the order meanwhile
    note: str | None = Field(default=None, max_length=300)
    carrier: str | None = Field(default=None, max_length=80)
    tracking_number: str | None = Field(default=None, max_length=80, pattern=r"^[A-Za-z0-9\-]{4,80}$")


@router.post("/orders/{number}/action")
def order_action(
    number: str,
    body: ActionIn,
    db: Db,
    staff: Staff = Depends(require("orders.manage")),
) -> dict:
    o = _order(db, number)
    if body.version is not None and body.version != o.version:
        raise ApiError(409, "stale", "This order changed since you opened it. Reload and try again.")
    if body.action == "ship" and not body.carrier:
        raise ApiError(
            422, "validation_error", "Enter the carrier.", [{"field": "carrier", "message": "Required"}]
        )
    if body.action == "cancel" and o.payment_status in {"paid", "partially_refunded"}:
        if not staff.can("orders.refund"):
            raise ApiError(
                403, "forbidden", "Cancelling a paid order refunds it; that needs refund permission."
            )
    extra = (
        {"carrier": body.carrier, "tracking_number": body.tracking_number} if body.action == "ship" else {}
    )
    o = ops.transition(db, o.id, body.action, staff.email, body.note, **extra)
    if body.action == "cancel" and o.payment_status in {"paid", "partially_refunded"}:
        ops.refund(
            db,
            o.id,
            o.grand_total - o.refunded_total,
            "Order cancelled",
            staff.email,
            f"cancel-refund:{o.id}",
        )
    db.commit()
    return order_detail(number, db, staff)


class RefundIn(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    reason: str = Field(min_length=3, max_length=300)


@router.post("/orders/{number}/refund")
def order_refund(
    number: str,
    body: RefundIn,
    db: Db,
    staff: Staff = Depends(require("orders.refund")),
    idempotency_key: Annotated[str, Header(min_length=8, max_length=80)] = "",
) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,80}", idempotency_key or ""):
        raise ApiError(400, "bad_idempotency_key", "Idempotency-Key header is required.")
    o = _order(db, number)
    ops.refund(db, o.id, body.amount, body.reason, staff.email, f"admin:{idempotency_key}")
    db.commit()
    return order_detail(number, db, staff)


class ReturnDecisionIn(BaseModel):
    decision: Literal["approve", "reject", "received"]
    note: str | None = Field(default=None, max_length=500)
    refund_amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)


@router.post("/returns/{return_id}")
def decide_return(
    return_id: uuid.UUID,
    body: ReturnDecisionIn,
    db: Db,
    staff: Staff = Depends(require("orders.manage")),
) -> dict:
    r = db.get(ReturnRequest, return_id)
    if r is None:
        raise ApiError(404, "not_found", "Return not found.")
    o = db.get(Order, r.order_id)
    flow = {"approve": {"requested"}, "reject": {"requested"}, "received": {"approved"}}
    if r.status not in flow[body.decision]:
        raise ApiError(409, "invalid_transition", f"This return is already {r.status}.")
    r.admin_note = body.note
    if body.decision in {"approve", "reject"}:
        r.status = "approved" if body.decision == "approve" else "rejected"
        ops.event(
            db,
            o,
            f"return_{r.status}",
            f"Return {r.status}." + (f" {body.note}" if body.note else ""),
            staff.email,
        )
    else:
        if not staff.can("orders.refund"):
            raise ApiError(
                403, "forbidden", "Receiving a return issues a refund; that needs refund permission."
            )
        lines = {str(i.id): i for i in o.items}
        value = Decimal("0")
        for it in r.items:
            line = lines.get(str(it.get("order_item_id")))
            if line:
                qty = min(int(it.get("quantity", 0)), line.quantity - line.returned_qty)
                line.returned_qty += qty
                value += line.unit_price * qty
        # returned goods share of discount and tax, never more than what is left to refund
        if o.subtotal > 0:
            value = value * (o.subtotal - o.discount_total + o.tax_total) / o.subtotal
        amount = min(money(body.refund_amount or value), o.grand_total - o.refunded_total)
        r.status = "completed"
        if all(i.returned_qty >= i.quantity for i in o.items):
            ops.transition(db, o.id, "return_received", staff.email, body.note)
        if amount > 0 and r.resolution == "refund":
            ops.refund(db, o.id, amount, f"Return {str(r.id)[:8]}", staff.email, f"return:{r.id}")
    audit.record(db, actor=staff, action=f"return.{body.decision}", entity="return", entity_id=r.id)
    db.commit()
    return order_detail(o.number, db, staff)


@router.get("/orders/{number}/invoice")
def order_invoice(number: str, db: Db, _: Staff = Depends(require("orders.view"))) -> StreamingResponse:
    o = _order(db, number)
    if not o.invoice_asset_id:
        raise ApiError(404, "not_found", "The ERPNext invoice is not available yet.")
    v = db.scalar(
        select(AssetVersion)
        .where(AssetVersion.asset_id == o.invoice_asset_id)
        .order_by(AssetVersion.version.desc())
    )
    return StreamingResponse(
        get_storage().open(v.storage_key),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{o.number}-invoice.pdf"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/orders/{number}/packing-slip")
def packing_slip(number: str, db: Db, _: Staff = Depends(require("orders.view"))) -> dict:
    o = _order(db, number)
    return {
        "number": o.number,
        "placed_at": o.placed_at,
        "ship_to": o.shipping_address,
        "shipping_method": o.shipping_method,
        "notes": o.notes,
        "lines": [{"sku": i.sku, "name": i.name, "quantity": i.quantity} for i in o.items],
        "is_demo": o.is_demo,
    }


# ---------------------------------------------------------------- customers


@router.get("/customers")
def list_customers(
    db: Db,
    _: Staff = Depends(require("customers.view")),
    q: str | None = None,
    kind: Literal["retail", "wholesale"] | None = None,
    demo: bool | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=100),
) -> dict:
    stats = (
        select(
            Order.customer_id.label("cid"),
            func.count().label("orders"),
            func.coalesce(func.sum(Order.grand_total - Order.refunded_total), 0).label("spent"),
            func.max(Order.placed_at).label("last"),
        )
        .where(Order.payment_status.in_(["paid", "partially_refunded", "refunded"]))
        .group_by(Order.customer_id)
        .subquery()
    )
    s = select(CustomerAccount, stats.c.orders, stats.c.spent, stats.c.last).outerjoin(
        stats, stats.c.cid == CustomerAccount.id
    )
    s = s.where(CustomerAccount.status != "deleted")
    if q:
        like = f"%{q.strip()[:80]}%"
        s = s.where(or_(CustomerAccount.email.ilike(like), CustomerAccount.full_name.ilike(like)))
    if kind:
        s = s.where(CustomerAccount.kind == kind)
    if demo is not None:
        s = s.where(CustomerAccount.is_demo.is_(demo))
    total = db.scalar(select(func.count()).select_from(s.subquery()))
    rows = db.execute(s.order_by(CustomerAccount.created_at.desc()).offset((page - 1) * size).limit(size))
    return {
        "items": [
            {
                "id": str(c.id),
                "email": c.email,
                "name": c.full_name,
                "kind": c.kind,
                "status": c.status,
                "verified": c.email_verified_at is not None,
                "orders": n or 0,
                "spent": str(money(spent or 0)),
                "last_order": last,
                "created_at": c.created_at,
                "is_demo": c.is_demo,
            }
            for c, n, spent, last in rows
        ],
        "total": total,
        "page": page,
        "size": size,
    }


@router.get("/customers/{customer_id}")
def customer_detail(
    customer_id: uuid.UUID, db: Db, staff: Staff = Depends(require("customers.view"))
) -> dict:
    c = db.get(CustomerAccount, customer_id)
    if c is None:
        raise ApiError(404, "not_found", "Customer not found.")
    audit.record(db, actor=staff, action="customer.view", entity="customer", entity_id=c.id)
    db.commit()
    return {
        "id": str(c.id),
        "email": c.email,
        "name": c.full_name,
        "phone": c.phone,
        "kind": c.kind,
        "company": c.company,
        "status": c.status,
        "verified": c.email_verified_at is not None,
        "marketing_consent": c.marketing_consent,
        "erp_customer": c.erp_customer,
        "last_login_at": c.last_login_at,
        "created_at": c.created_at,
        "notes": c.notes,
        "is_demo": c.is_demo,
        "addresses": [
            {"label": a.label, "city": a.city, "state": a.state, "postal_code": a.postal_code}
            for a in db.scalars(select(CustomerAddress).where(CustomerAddress.customer_id == c.id))
        ],
        "orders": [
            _row(o)
            for o in db.scalars(
                select(Order).where(Order.customer_id == c.id).order_by(Order.placed_at.desc()).limit(50)
            ).unique()
        ],
    }


class CustomerPatch(BaseModel):
    status: Literal["active", "disabled"] | None = None
    kind: Literal["retail", "wholesale"] | None = None
    notes: str | None = Field(default=None, max_length=2000)


@router.patch("/customers/{customer_id}")
def customer_update(
    customer_id: uuid.UUID, body: CustomerPatch, db: Db, staff: Staff = Depends(require("customers.manage"))
) -> dict:
    c = db.get(CustomerAccount, customer_id)
    if c is None or c.status == "deleted":
        raise ApiError(404, "not_found", "Customer not found.")
    changes = body.model_dump(exclude_none=True)
    for k, v in changes.items():
        setattr(c, k, v)
    audit.record(db, actor=staff, action="customer.update", entity="customer", entity_id=c.id, detail=changes)
    db.commit()
    return customer_detail(customer_id, db, staff)


# ---------------------------------------------------------------- inventory + sales


@router.get("/inventory")
def inventory(db: Db, _: Staff = Depends(require("inventory.view"))) -> dict:
    threshold = int(config(db)["low_stock_threshold"])
    items = []
    for p in db.scalars(
        select(Product).where(Product.status == "published").order_by(Product.sort_order)
    ).unique():
        qty = stock(db, p) if p.erp_item_code else None
        price = unit_price(db, p)
        items.append(
            {
                "slug": p.slug,
                "name": ops._name(p),
                "sku": p.erp_item_code,
                "flavour": p.flavour.slug,
                "format": p.family.slug,
                "available": qty,
                "price": str(price) if price is not None else None,
                "state": "unmapped"
                if qty is None
                else "out"
                if qty <= 0
                else "low"
                if qty <= threshold
                else "ok",
            }
        )
    return {
        "threshold": threshold,
        "items": items,
        "low": sum(i["state"] in {"low", "out"} for i in items),
        "source": "ERPNext Bin (actual - reserved) minus web orders not yet reserved",
    }


PAID = ("paid", "partially_refunded", "refunded")


@router.get("/sales/summary")
def sales_summary(
    db: Db,
    _: Staff = Depends(require("orders.view")),
    days: int = Query(30, ge=1, le=366),
    demo: bool | None = None,
) -> dict:
    end = datetime.now(UTC)
    start = end - timedelta(days=days)
    prev = start - timedelta(days=days)

    def scope(s, a, b):
        s = s.where(Order.placed_at >= a, Order.placed_at < b)
        return s.where(Order.is_demo.is_(demo)) if demo is not None else s

    def kpis(a, b) -> dict:
        net = Order.grand_total - Order.refunded_total
        r = db.execute(
            scope(
                select(
                    func.count(), func.coalesce(func.sum(net), 0), func.count(func.distinct(Order.email))
                ).where(Order.payment_status.in_(PAID)),
                a,
                b,
            )
        ).one()
        all_orders = db.scalar(scope(select(func.count()).select_from(Order), a, b)) or 0
        refunds = db.scalar(
            select(func.coalesce(func.sum(Refund.amount), 0)).where(
                Refund.created_at >= a, Refund.created_at < b
            )
        )
        return {
            "orders": r[0],
            "revenue": str(money(r[1])),
            "customers": r[2],
            "aov": str(money(r[1] / r[0])) if r[0] else "0.00",
            "refunds": str(money(refunds)),
            "unpaid_or_failed": all_orders - r[0],
        }

    day = func.date_trunc("day", func.timezone("Asia/Kolkata", Order.placed_at))
    series = [
        {"day": d.date().isoformat(), "orders": n, "revenue": str(money(v))}
        for d, n, v in db.execute(
            scope(
                select(day, func.count(), func.sum(Order.grand_total - Order.refunded_total))
                .where(Order.payment_status.in_(PAID))
                .group_by(day)
                .order_by(day),
                start,
                end,
            )
        )
    ]

    def by(col) -> list[dict]:
        q = scope(
            select(col, func.sum(OrderItem.quantity), func.sum(OrderItem.line_total))
            .join(Order, Order.id == OrderItem.order_id)
            .where(Order.payment_status.in_(("paid", "partially_refunded")))  # fully refunded sales excluded
            .group_by(col)
            .order_by(func.sum(OrderItem.line_total).desc()),
            start,
            end,
        )
        return [{"key": k, "units": int(u), "revenue": str(money(v))} for k, u, v in db.execute(q)]

    kind = defaultdict(lambda: {"orders": 0, "revenue": Decimal(0)})
    for k, n, v in db.execute(
        scope(
            select(Order.customer_kind, func.count(), func.sum(Order.grand_total - Order.refunded_total))
            .where(Order.payment_status.in_(PAID))
            .group_by(Order.customer_kind),
            start,
            end,
        )
    ):
        kind[k] = {"orders": n, "revenue": v}
    status = dict(
        db.execute(scope(select(Order.status, func.count()).group_by(Order.status), start, end)).all()
    )
    repeat = db.scalar(
        select(func.count()).select_from(
            scope(
                select(Order.email)
                .where(Order.payment_status.in_(PAID))
                .group_by(Order.email)
                .having(func.count() > 1),
                start,
                end,
            ).subquery()
        )
    )
    return {
        "days": days,
        "current": kpis(start, end),
        "previous": kpis(prev, start),
        "series": series,
        "by_flavour": by(OrderItem.flavour),
        "by_format": by(OrderItem.format),
        "top_products": by(OrderItem.name)[:10],
        "by_kind": {k: {"orders": v["orders"], "revenue": str(money(v["revenue"]))} for k, v in kind.items()},
        "status": status,
        "repeat_customers": repeat,
        "sync_pending": db.scalar(
            select(func.count()).select_from(Order).where(Order.sync_status != "synced")
        ),
    }


# ---------------------------------------------------------------- mailbox + settings


@router.get("/mailbox")
def mailbox(
    db: Db,
    _: Staff = Depends(require("customers.view")),
    q: str | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=100),
) -> dict:
    s = select(MailMessage)
    if q:
        like = f"%{q.strip()[:80]}%"
        s = s.where(
            or_(MailMessage.to.ilike(like), MailMessage.subject.ilike(like), MailMessage.template.ilike(like))
        )
    total = db.scalar(select(func.count()).select_from(s.subquery()))
    rows = db.scalars(s.order_by(MailMessage.created_at.desc()).offset((page - 1) * size).limit(size))
    return {
        "provider": "dev-mailbox (nothing is sent; @example.com recipients are suppressed)",
        "items": [
            {
                "id": str(m.id),
                "to": m.to,
                "subject": m.subject,
                "template": m.template,
                "status": m.status,
                "created_at": m.created_at,
                "body": re.sub(r"token=[A-Za-z0-9_\-]+", "token=…", m.body),
            }
            for m in rows
        ],
        "total": total,
    }


@router.get("/commerce/settings")
def commerce_settings(db: Db, _: Staff = Depends(require("settings.manage"))) -> dict:
    return {"value": config(db), "defaults": DEFAULT_COMMERCE}


class ShippingIn(BaseModel):
    code: str = Field(pattern=r"^[a-z_]{2,20}$")
    label: str = Field(min_length=2, max_length=80)
    price: Decimal = Field(ge=0, max_digits=8, decimal_places=2)
    free_over: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)


class TaxIn(BaseModel):
    rate: Decimal = Field(ge=0, le=40, max_digits=5, decimal_places=2)
    label: str = Field(min_length=2, max_length=120)


class CommerceSettingsIn(BaseModel):
    tax: TaxIn
    shipping: list[ShippingIn] = Field(min_length=1, max_length=6)
    low_stock_threshold: int = Field(ge=0, le=10000)
    max_qty_per_line: int = Field(ge=1, le=500)


@router.put("/commerce/settings")
def update_commerce_settings(
    body: CommerceSettingsIn, db: Db, staff: Staff = Depends(require("settings.manage"))
) -> dict:
    value = body.model_dump(mode="json")
    row = db.get(Setting, "commerce_config")
    if row:
        row.value = value
    else:
        db.add(Setting(key="commerce_config", value=value))
    audit.record(
        db, actor=staff, action="commerce.settings", entity="setting", detail=value, severity="warning"
    )
    db.commit()
    return {"value": config(db)}
