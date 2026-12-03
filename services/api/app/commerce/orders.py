"""Order lifecycle. All changes go through `transition`, which row-locks the order (SELECT ... FOR UPDATE), checks the
allowed move, writes an OrderEvent, queues ERPNext work in the same transaction (outbox) and bumps `version`.
Retried or concurrent requests therefore cannot leave order, payment and ERPNext states inconsistent."""

import secrets
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.commerce import notify
from app.commerce.pricing import Totals, money
from app.core import audit, security
from app.core.errors import ApiError
from app.core.util import now
from app.domain import outbox
from app.models import (
    Coupon,
    CustomerAccount,
    Order,
    OrderEvent,
    OrderItem,
    Payment,
    PaymentEvent,
    Refund,
    Shipment,
)

# action -> (allowed current statuses, new status)
TRANSITIONS: dict[str, tuple[set[str], str]] = {
    "mark_paid": ({"pending_payment"}, "paid"),
    "start_processing": ({"paid"}, "processing"),
    "pack": ({"paid", "processing"}, "packed"),
    "ship": ({"packed", "processing", "paid"}, "shipped"),
    "deliver": ({"shipped"}, "delivered"),
    "cancel": ({"pending_payment", "paid", "processing", "packed"}, "cancelled"),
    "return_received": ({"delivered", "shipped"}, "returned"),
}
CUSTOMER_LABEL = {
    "pending_payment": "Awaiting payment",
    "paid": "Paid",
    "processing": "Being prepared",
    "packed": "Packed",
    "shipped": "Shipped",
    "delivered": "Delivered",
    "cancelled": "Cancelled",
    "returned": "Returned",
}


def order_number(db: Session, when: datetime | None = None) -> str:
    year = (when or now()).year
    for _ in range(5):
        n = f"HON-{year}-{secrets.randbelow(900000) + 100000}"
        if not db.scalar(select(Order.id).where(Order.number == n)):
            return n
    raise ApiError(500, "internal_error", "Could not allocate an order number.")


def event(
    db: Session,
    order: Order,
    kind: str,
    message: str,
    actor: str = "system",
    visible: bool = True,
    at: datetime | None = None,
    **data,
) -> None:
    db.add(
        OrderEvent(
            order_id=order.id,
            kind=kind,
            message=message,
            actor=actor,
            data=data,
            customer_visible=visible,
            **({"at": at} if at else {}),
        )
    )


def locked(db: Session, order_id: uuid.UUID) -> Order:
    o = db.scalar(select(Order).where(Order.id == order_id).with_for_update(of=Order))
    if o is None:
        raise ApiError(404, "not_found", "Order not found.")
    return o


def create_order(
    db: Session,
    totals: Totals,
    *,
    customer: CustomerAccount | None,
    email: str,
    phone: str | None,
    shipping: dict,
    billing: dict | None,
    notes: str | None,
    idempotency_key: str,
    is_demo: bool = False,
    placed_at: datetime | None = None,
) -> tuple[Order, str]:
    existing = db.scalar(select(Order).where(Order.idempotency_key == idempotency_key))
    if existing:
        return existing, ""
    access = security.new_token()
    o = Order(
        number=order_number(db, placed_at),
        customer_id=customer.id if customer else None,
        email=email.lower(),
        phone=phone,
        customer_kind=customer.kind if customer else "retail",
        subtotal=totals.subtotal,
        discount_total=totals.discount,
        shipping_total=totals.shipping,
        tax_total=totals.tax,
        grand_total=totals.grand_total,
        tax_label=totals.tax_label,
        coupon_code=totals.coupon.code if totals.coupon else None,
        shipping_method=totals.shipping_method["code"],
        shipping_address=shipping,
        billing_address=billing or shipping,
        notes=notes,
        access_hash=security.token_digest(access),
        idempotency_key=idempotency_key,
        is_demo=is_demo,
        **({"placed_at": placed_at, "created_at": placed_at} if placed_at else {}),
    )
    for ln in totals.lines:
        o.items.append(
            OrderItem(
                product_id=ln.product.id,
                sku=ln.product.erp_item_code,
                name=_name(ln.product),
                flavour=ln.product.flavour.name,
                format=ln.product.family.name,
                unit_price=ln.unit_price,
                quantity=ln.quantity,
                line_total=ln.total,
            )
        )
    db.add(o)
    db.flush()
    if totals.coupon:
        db.execute(
            Coupon.__table__.update()
            .where(Coupon.id == totals.coupon.id)
            .values(used_count=Coupon.used_count + 1)
        )
    event(db, o, "placed", "Order placed.", actor=email, at=placed_at)
    outbox.enqueue(db, "erp.order.submit", o.id, {"order_id": str(o.id)}, f"order-submit:{o.id}")
    return o, access


def _name(p) -> str:
    tr = next((t for t in p.translations if t.locale == "en"), None)
    return tr.name if tr else p.slug


def transition(
    db: Session,
    order_id: uuid.UUID,
    action: str,
    actor: str,
    note: str | None = None,
    at: datetime | None = None,
    **data,
) -> Order:
    o = locked(db, order_id)
    allowed, target = TRANSITIONS[action]
    if o.status == target:
        return o  # idempotent repeat
    if o.status not in allowed:
        raise ApiError(
            409,
            "invalid_transition",
            f"An order that is {CUSTOMER_LABEL.get(o.status, o.status).lower()} cannot be moved to {target}.",
        )
    prev = o.status
    o.status = target
    o.version += 1
    link = notify.link(f"/en/account/orders/{o.number}")
    if action == "mark_paid":
        o.payment_status = "paid"
        outbox.enqueue(db, "erp.order.paid", o.id, {"order_id": str(o.id)}, f"order-paid:{o.id}")
        notify.send(
            db,
            o.email,
            "order_confirmation",
            {"order": o.number, "demo": o.is_demo},
            number=o.number,
            total=f"₹{o.grand_total}",
            link=link,
        )
    elif action == "pack":
        o.fulfilment_status = "packed"
    elif action == "ship":
        o.fulfilment_status = "shipped"
        shp = Shipment(
            order_id=o.id,
            carrier=data.get("carrier") or "DEMO Courier",
            tracking_number=data.get("tracking_number") or data.get("tracking"),
            status="shipped",
            shipped_at=at or now(),
        )
        db.add(shp)
        outbox.enqueue(db, "erp.order.shipped", o.id, {"order_id": str(o.id)}, f"order-shipped:{o.id}")
        notify.send(
            db,
            o.email,
            "order_shipped",
            {"order": o.number, "demo": o.is_demo},
            number=o.number,
            carrier=shp.carrier,
            tracking=shp.tracking_number or "—",
            link=link,
        )
    elif action == "deliver":
        o.fulfilment_status = "delivered"
        for s in db.scalars(select(Shipment).where(Shipment.order_id == o.id, Shipment.status == "shipped")):
            s.status, s.delivered_at = "delivered", at or now()
        notify.send(db, o.email, "order_delivered", {"order": o.number, "demo": o.is_demo}, number=o.number)
    elif action == "cancel":
        outbox.enqueue(db, "erp.order.cancelled", o.id, {"order_id": str(o.id)}, f"order-cancelled:{o.id}")
        notify.send(
            db,
            o.email,
            "order_cancelled",
            {"order": o.number, "demo": o.is_demo},
            number=o.number,
            note="Any payment will be refunded." if o.payment_status == "paid" else "",
        )
    elif action == "return_received":
        o.fulfilment_status = "returned"
    event(
        db,
        o,
        action,
        note or f"{CUSTOMER_LABEL.get(prev, prev)} → {CUSTOMER_LABEL.get(target, target)}",
        actor=actor,
        at=at,
        **data,
    )
    audit.record(
        db,
        actor=actor,
        action=f"order.{action}",
        entity="order",
        entity_id=o.id,
        detail={"number": o.number, "to": target},
    )
    return o


def refund(
    db: Session, order_id: uuid.UUID, amount: Decimal, reason: str, actor: str, idempotency_key: str
) -> Refund:
    existing = db.scalar(select(Refund).where(Refund.idempotency_key == idempotency_key))
    if existing:
        return existing
    o = locked(db, order_id)
    amount = money(amount)
    if o.payment_status not in {"paid", "partially_refunded"}:
        raise ApiError(409, "not_refundable", "Only paid orders can be refunded.")
    if amount <= 0 or amount > o.grand_total - o.refunded_total:
        raise ApiError(
            422, "validation_error", f"Refund must be between ₹0.01 and ₹{o.grand_total - o.refunded_total}."
        )
    pay = db.scalar(
        select(Payment).where(
            Payment.order_id == o.id, Payment.status.in_(["captured", "partially_refunded"])
        )
    )
    r = Refund(
        order_id=o.id,
        payment_id=pay.id if pay else None,
        amount=amount,
        reason=reason,
        actor=actor,
        idempotency_key=idempotency_key,
        provider_ref=f"{pay.provider}-refund-{secrets.token_hex(6)}" if pay else None,
    )
    db.add(r)
    o.refunded_total = money(o.refunded_total + amount)
    full = o.refunded_total >= o.grand_total
    o.payment_status = "refunded" if full else "partially_refunded"
    if pay:
        pay.status = "refunded" if full else "partially_refunded"
    o.version += 1
    db.flush()
    outbox.enqueue(
        db,
        "erp.order.refunded",
        o.id,
        {"order_id": str(o.id), "refund_id": str(r.id)},
        f"order-refund:{r.id}",
    )
    event(db, o, "refund", f"Refund of ₹{amount} processed.", actor=actor, amount=str(amount), reason=reason)
    notify.send(
        db,
        o.email,
        "refund_processed",
        {"order": o.number, "demo": o.is_demo},
        number=o.number,
        amount=f"₹{amount}",
    )
    audit.record(
        db,
        actor=actor,
        action="order.refund",
        entity="order",
        entity_id=o.id,
        detail={"amount": str(amount)},
        severity="notice",
    )
    return r


# ---------------------------------------------------------------- payments (provider events are applied exactly once)


def apply_payment_event(
    db: Session,
    provider: str,
    event_id: str,
    provider_ref: str,
    kind: str,
    payload: dict,
    at: datetime | None = None,
) -> str:
    """kind: captured | failed | pending. Returns 'applied' or 'duplicate'."""
    if db.scalar(
        select(PaymentEvent.id).where(
            PaymentEvent.provider == provider, PaymentEvent.provider_event_id == event_id
        )
    ):
        return "duplicate"
    pay = db.scalar(select(Payment).where(Payment.provider_ref == provider_ref).with_for_update(of=Payment))
    if pay is None:
        raise ApiError(404, "not_found", "Unknown payment.")
    db.add(
        PaymentEvent(
            provider=provider, provider_event_id=event_id, payment_id=pay.id, type=kind, payload=payload
        )
    )
    order = locked(db, pay.order_id)
    if kind == "captured":
        if pay.status != "captured":
            pay.status = "captured"
            if order.status == "pending_payment":
                transition(
                    db,
                    order.id,
                    "mark_paid",
                    actor=f"payment:{provider}",
                    note=f"Payment captured ({provider}).",
                    at=at,
                )
            elif (
                order.status == "cancelled"
            ):  # paid after cancellation: refund automatically to stay consistent
                order.payment_status = "paid"
                db.flush()
                refund(
                    db,
                    order.id,
                    order.grand_total,
                    "Payment received after cancellation",
                    f"payment:{provider}",
                    f"late-capture:{pay.id}",
                )
    elif kind == "failed":
        if pay.status not in {"captured", "refunded"}:
            pay.status, pay.failure_reason = "failed", str(payload.get("reason") or "Payment declined")[:200]
            order.payment_status = "failed"
            event(
                db, order, "payment_failed", "Payment did not go through.", actor=f"payment:{provider}", at=at
            )
            notify.send(
                db,
                order.email,
                "payment_failed",
                {"order": order.number, "demo": order.is_demo},
                number=order.number,
                link=notify.link(f"/en/account/orders/{order.number}"),
            )
    elif kind == "pending":
        if pay.status == "created":
            pay.status = "pending"
            order.payment_status = "pending"
            event(
                db,
                order,
                "payment_pending",
                "Payment is being confirmed by the bank.",
                actor=f"payment:{provider}",
                at=at,
            )
    return "applied"


def new_payment(db: Session, order: Order, provider: str) -> Payment:
    open_pay = db.scalar(
        select(Payment).where(Payment.order_id == order.id, Payment.status.in_(["created", "pending"]))
    )
    if open_pay:
        return open_pay
    p = Payment(
        order_id=order.id,
        provider=provider,
        provider_ref=f"{'sim' if provider == 'simulated' else provider}_{secrets.token_urlsafe(12)}",
        amount=order.grand_total,
        currency=order.currency,
        status="created",
    )
    db.add(p)
    db.flush()
    return p


def utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
