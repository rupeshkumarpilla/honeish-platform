"""Prices, stock, coupons and totals. Prices come only from approved Price rows (synced from ERPNext); a product
without an approved price, an ERPNext item code or stock cannot be bought (customers can still enquire)."""

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.util import get_setting, now
from app.models import Coupon, CustomerAccount, ErpRecord, Order, OrderItem, Price, Product

CENT = Decimal("0.01")
DEFAULT_COMMERCE = {
    "currency": "INR",
    "region": "IN",
    "tax": {"rate": 5, "label": "DEMO tax 5% (synthetic, not the confirmed GST rate)"},
    "shipping": [
        {"code": "standard", "label": "Standard delivery (3–6 days)", "price": 60, "free_over": 999},
        {"code": "express", "label": "Express delivery (1–2 days)", "price": 150, "free_over": None},
    ],
    "low_stock_threshold": 12,
    "max_qty_per_line": 200,
}


def config(db: Session) -> dict:
    stored = get_setting(db, "commerce_config")
    return {**DEFAULT_COMMERCE, **stored}


def money(v) -> Decimal:
    return Decimal(str(v)).quantize(CENT, rounding=ROUND_HALF_UP)


def unit_price(db: Session, product: Product, kind: str = "retail", region: str = "IN") -> Decimal | None:
    today = date.today()
    q = select(Price).where(
        Price.product_id == product.id, Price.approved.is_(True), Price.region_code == region
    )
    rows = [
        p
        for p in db.scalars(q)
        if (not p.valid_from or p.valid_from <= today) and (not p.valid_upto or p.valid_upto >= today)
    ]
    pick = next((p for p in rows if p.kind == kind), None) or next(
        (p for p in rows if p.kind == "retail"), None
    )
    return money(pick.amount) if pick else None


def stock(db: Session, product: Product) -> int:
    """Units available to sell: ERPNext stock (actual - reserved) minus web orders not yet reserved in ERPNext."""
    if not product.erp_item_code:
        return 0
    bins = db.scalars(
        select(ErpRecord).where(
            ErpRecord.doctype == "Bin", ErpRecord.data["item_code"].astext == product.erp_item_code
        )
    )
    erp = sum(float(b.data.get("actual_qty") or 0) - float(b.data.get("reserved_qty") or 0) for b in bins)
    pending = (
        db.scalar(
            select(func.coalesce(func.sum(OrderItem.quantity), 0))
            .join(Order)
            .where(
                OrderItem.product_id == product.id,
                Order.erp_sales_order.is_(None),
                Order.status.in_(["pending_payment", "paid", "processing"]),
            )
        )
        or 0
    )
    return max(0, int(erp) - int(pending))


@dataclass
class Line:
    product: Product
    quantity: int
    unit_price: Decimal | None
    available: int
    problems: list[str] = field(default_factory=list)

    @property
    def total(self) -> Decimal:
        return money((self.unit_price or 0) * self.quantity)


@dataclass
class Totals:
    lines: list[Line]
    subtotal: Decimal
    discount: Decimal
    shipping: Decimal
    tax: Decimal
    grand_total: Decimal
    tax_label: str
    coupon: Coupon | None
    coupon_error: str | None
    shipping_method: dict
    ok: bool


def validate_coupon(
    db: Session, code: str | None, subtotal: Decimal, customer: CustomerAccount | None
) -> tuple[Coupon | None, str | None]:
    if not code:
        return None, None
    c = db.scalar(select(Coupon).where(func.upper(Coupon.code) == code.strip().upper()))
    t = now()
    if c is None or not c.active:
        return None, "This code is not valid."
    if (c.starts_at and c.starts_at > t) or (c.ends_at and c.ends_at < t):
        return None, "This code has expired or is not active yet."
    if c.max_uses is not None and c.used_count >= c.max_uses:
        return None, "This code has been fully used."
    if subtotal < money(c.min_subtotal):
        return None, f"Spend at least ₹{money(c.min_subtotal)} to use this code."
    if c.customer_kind and (customer is None or customer.kind != c.customer_kind):
        return None, "This code is for a different customer type."
    if c.per_customer_limit and customer is not None:
        used = db.scalar(
            select(func.count())
            .select_from(Order)
            .where(
                Order.customer_id == customer.id,
                func.upper(Order.coupon_code) == c.code.upper(),
                Order.status != "cancelled",
            )
        )
        if used >= c.per_customer_limit:
            return None, "You have already used this code."
    return c, None


def compute(
    db: Session,
    items: list[tuple[Product, int]],
    customer: CustomerAccount | None,
    coupon_code: str | None,
    shipping_code: str = "standard",
) -> Totals:
    cfg = config(db)
    kind = customer.kind if customer else "retail"
    lines = []
    for product, qty in items:
        price = unit_price(db, product, kind, cfg["region"])
        avail = stock(db, product)
        ln = Line(product, qty, price, avail)
        if product.status != "published":
            ln.problems.append("This product is no longer available.")
        if price is None:
            ln.problems.append("No approved price yet — request a quotation instead.")
        if qty > avail:
            ln.problems.append(f"Only {avail} available." if avail else "Out of stock.")
        if qty > cfg["max_qty_per_line"]:
            ln.problems.append(f"For more than {cfg['max_qty_per_line']} units, send a wholesale enquiry.")
        lines.append(ln)
    subtotal = money(sum((ln.total for ln in lines), Decimal(0)))
    coupon, coupon_error = validate_coupon(db, coupon_code, subtotal, customer)
    discount = Decimal(0)
    if coupon and coupon.kind == "percent":
        discount = money(subtotal * money(coupon.value) / 100)
    elif coupon and coupon.kind == "fixed":
        discount = min(subtotal, money(coupon.value))
    method = next((m for m in cfg["shipping"] if m["code"] == shipping_code), cfg["shipping"][0])
    free = (coupon and coupon.kind == "free_shipping") or (
        method.get("free_over") is not None and subtotal - discount >= method["free_over"]
    )
    shipping = money(0) if (free or not lines) else money(method["price"])
    tax = money((subtotal - discount) * Decimal(str(cfg["tax"]["rate"])) / 100)
    grand = money(subtotal - discount + shipping + tax)
    ok = bool(lines) and all(not ln.problems for ln in lines)
    return Totals(
        lines, subtotal, discount, shipping, tax, grand, cfg["tax"]["label"], coupon, coupon_error, method, ok
    )


def require_commerce() -> None:
    from app.core.config import get_settings

    if not get_settings().commerce_enabled:
        raise ApiError(404, "not_found", "Online ordering is not available yet. Please send an enquiry.")
