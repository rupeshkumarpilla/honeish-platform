"""Admin business intelligence: one aggregated, cached reporting endpoint plus operational alerts and global search.

Data sources (see docs/ADMIN_ANALYTICS.md): website orders/customers/CRM tables for commerce activity; the ERPNext cache
(`erp_record`, filled by the connector) for stock, valuation, receivables and purchases. ERPNext is never queried live
from a dashboard request. Times are bucketed in Asia/Kolkata. Every block says where it came from and whether it is demo.
"""

import time
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, literal_column, or_, select
from sqlalchemy.orm import Session

from app.auth import Staff, require, require_any
from app.commerce.pricing import config, money
from app.db.session import get_db
from app.models import (
    AuditLog,
    CustomerAccount,
    Enquiry,
    ErpRecord,
    Lead,
    Order,
    OrderItem,
    OutboxEvent,
    Payment,
    PipelineStage,
    Product,
    Refund,
    ReturnRequest,
    SyncConflict,
    SyncCursor,
    Ticket,
)

router = APIRouter(prefix="/v1/admin", tags=["admin-analytics"])
Db = Annotated[Session, Depends(get_db)]
IST = ZoneInfo("Asia/Kolkata")
PAID = ("paid", "partially_refunded", "refunded")
_cache: dict[tuple, tuple[float, dict]] = {}
TTL = 60.0


def _f(v) -> float:
    return float(money(v or 0))


def _range(days: int | None, start: date | None, end: date | None) -> tuple[datetime, datetime]:
    today = datetime.now(IST).date()
    end = end or today
    start = start or end - timedelta(days=(days or 30) - 1)
    a = datetime.combine(start, datetime.min.time(), IST)
    b = datetime.combine(end + timedelta(days=1), datetime.min.time(), IST)
    return a, b


def _grain(a: datetime, b: datetime, grain: str | None) -> str:
    if grain:
        return grain
    span = (b - a).days
    return "day" if span <= 62 else "week" if span <= 200 else "month"


# ---------------------------------------------------------------- the overview


@router.get("/analytics/overview")
def overview(
    db: Db,
    staff: Staff = Depends(require_any("dashboard.view", "orders.view", "bi.finance", "bi.operations")),
    days: int | None = Query(30, ge=1, le=1100),
    start: date | None = None,
    end: date | None = None,
    grain: Literal["day", "week", "month", "year"] | None = None,
    demo: bool | None = None,
) -> dict:
    a, b = _range(days if not start else None, start, end)
    g = _grain(a, b, grain)
    caps = frozenset(staff.caps)
    key = (a, b, g, demo, caps)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < TTL:
        return hit[1] | {"cached": True}
    out = Report(db, a, b, g, demo, caps).build()
    _cache[key] = (time.monotonic(), out)
    if len(_cache) > 64:
        _cache.pop(next(iter(_cache)))
    return out | {"cached": False}


class Report:
    def __init__(
        self, db: Session, a: datetime, b: datetime, grain: str, demo: bool | None, caps: frozenset
    ) -> None:
        self.db, self.a, self.b, self.grain, self.demo, self.caps = db, a, b, grain, demo, caps
        self.pa, self.pb = a - (b - a), a  # previous period of equal length

    def scope(self, q, a=None, b=None):
        q = q.where(Order.placed_at >= (a or self.a), Order.placed_at < (b or self.b))
        return q.where(Order.is_demo.is_(self.demo)) if self.demo is not None else q

    def bucket(self, col):
        return func.date_trunc(
            literal_column(f"'{self.grain}'"), func.timezone(literal_column("'Asia/Kolkata'"), col)
        )  # literals, not bind params: SELECT and GROUP BY must match

    def build(self) -> dict:
        can = lambda *c: any(x in self.caps for x in c)  # noqa: E731
        demo_rows = (
            self.db.scalar(select(func.count()).select_from(Order).where(Order.is_demo.is_(True))) or 0
        )
        out = {
            "range": {
                "start": self.a.date().isoformat(),
                "end": (self.b - timedelta(days=1)).date().isoformat(),
                "grain": self.grain,
                "previous": {
                    "start": self.pa.date().isoformat(),
                    "end": (self.pb - timedelta(days=1)).date().isoformat(),
                },
            },
            "demo": {
                "filter": self.demo,
                "demo_orders_exist": demo_rows > 0,
                "note": "Includes clearly labelled synthetic DEMO records."
                if demo_rows and self.demo is not False
                else None,
            },
            "generated_at": datetime.now(UTC).isoformat(),
        }
        if can("orders.view", "dashboard.view", "bi.finance"):
            out["sales"] = self.sales()
            out["operations"] = self.operations()
            out["geography"] = self.geography()
        if can("customers.view", "orders.view", "dashboard.view"):
            out["customers"] = self.customers()
        if can("inventory.view", "bi.operations", "dashboard.view"):
            out["inventory"] = self.inventory()
        if can("bi.finance"):
            out["finance"] = self.finance()
        return out

    # ---- sales
    def kpis(self, a, b) -> dict:
        r = self.db.execute(
            self.scope(
                select(
                    func.count(),
                    func.coalesce(func.sum(Order.grand_total), 0),
                    func.coalesce(func.sum(Order.refunded_total), 0),
                    func.coalesce(func.sum(Order.tax_total), 0),
                    func.coalesce(func.sum(Order.shipping_total), 0),
                    func.coalesce(func.sum(Order.discount_total), 0),
                ).where(Order.payment_status.in_(PAID)),
                a,
                b,
            )
        ).one()
        n, gross, refunds, tax, ship, disc = r
        net = gross - refunds
        return {
            "orders": n,
            "gross_sales": _f(gross),
            "refunds": _f(refunds),
            "net_sales": _f(net),
            "aov": _f(net / n) if n else 0.0,
            "tax_collected": _f(tax),
            "shipping_charged": _f(ship),
            "discounts": _f(disc),
        }

    def sales(self) -> dict:
        cur, prev = self.kpis(self.a, self.b), self.kpis(self.pa, self.pb)
        growth = {
            k: (round((cur[k] - prev[k]) / prev[k] * 100, 1) if prev[k] else None)
            for k in ("net_sales", "orders", "aov", "gross_sales")
        }
        bk = self.bucket(Order.placed_at)
        series = [
            {"t": t.date().isoformat(), "orders": n, "gross": _f(gr), "net": _f(gr - rf)}
            for t, n, gr, rf in self.db.execute(
                self.scope(
                    select(bk, func.count(), func.sum(Order.grand_total), func.sum(Order.refunded_total))
                    .where(Order.payment_status.in_(PAID))
                    .group_by(bk)
                    .order_by(bk)
                )
            )
        ]
        prev_series = [
            {"t": t.date().isoformat(), "net": _f(gr - rf)}
            for t, gr, rf in self.db.execute(
                self.scope(
                    select(
                        self.bucket(Order.placed_at),
                        func.sum(Order.grand_total),
                        func.sum(Order.refunded_total),
                    )
                    .where(Order.payment_status.in_(PAID))
                    .group_by(self.bucket(Order.placed_at))
                    .order_by(self.bucket(Order.placed_at)),
                    self.pa,
                    self.pb,
                )
            )
        ]
        live = Order.payment_status.in_(("paid", "partially_refunded"))

        def by(col, limit=None):
            q = self.scope(
                select(col, func.sum(OrderItem.quantity), func.sum(OrderItem.line_total))
                .join(Order, Order.id == OrderItem.order_id)
                .where(live)
                .group_by(col)
                .order_by(func.sum(OrderItem.line_total).desc())
            )
            rows = [{"key": k, "units": int(u), "revenue": _f(v)} for k, u, v in self.db.execute(q)]
            return rows[:limit] if limit else rows

        # packaging format per period (stacked)
        fk = self.bucket(Order.placed_at)
        stacked: dict[str, dict] = defaultdict(dict)
        for t, fmt, v in self.db.execute(
            self.scope(
                select(fk, OrderItem.format, func.sum(OrderItem.line_total))
                .join(Order, Order.id == OrderItem.order_id)
                .where(live)
                .group_by(fk, OrderItem.format)
            )
        ):
            stacked[t.date().isoformat()][fmt] = _f(v)
        seg = [
            {"key": k, "orders": n, "net": _f(v)}
            for k, n, v in self.db.execute(
                self.scope(
                    select(
                        Order.customer_kind, func.count(), func.sum(Order.grand_total - Order.refunded_total)
                    )
                    .where(Order.payment_status.in_(PAID))
                    .group_by(Order.customer_kind)
                )
            )
        ]
        rk = self.bucket(Refund.created_at)
        refund_series = defaultdict(lambda: {"refunds": 0.0, "refund_count": 0, "cancellations": 0})
        rq = (
            select(rk, func.count(), func.sum(Refund.amount))
            .join(Order, Order.id == Refund.order_id)
            .where(Refund.created_at >= self.a, Refund.created_at < self.b)
        )
        if self.demo is not None:
            rq = rq.where(Order.is_demo.is_(self.demo))
        for t, n, v in self.db.execute(rq.group_by(rk)):
            refund_series[t.date().isoformat()] |= {"refunds": _f(v), "refund_count": n}
        for t, n in self.db.execute(
            self.scope(select(bk, func.count()).where(Order.status == "cancelled").group_by(bk))
        ):
            refund_series[t.date().isoformat()]["cancellations"] = n
        return {
            "source": "Website orders (placed date, IST). Gross = paid order totals incl. tax and shipping; net = gross − refunds. Revenue, not profit.",
            "current": cur,
            "previous": prev,
            "growth_pct": growth,
            "series": series,
            "previous_series": prev_series,
            "by_product": by(OrderItem.name, 10),
            "by_flavour": by(OrderItem.flavour),
            "by_format": by(OrderItem.format),
            "format_stacked": [{"t": t, **v} for t, v in sorted(stacked.items())],
            "by_segment": seg,
            "refunds_cancellations": [{"t": t, **v} for t, v in sorted(refund_series.items())],
        }

    # ---- operations
    def operations(self) -> dict:
        status = dict(
            self.db.execute(self.scope(select(Order.status, func.count()).group_by(Order.status))).all()
        )
        pay = dict(
            self.db.execute(
                self.scope(select(Order.payment_status, func.count()).group_by(Order.payment_status))
            ).all()
        )
        failed = (
            self.db.scalar(
                select(func.count())
                .select_from(Payment)
                .join(Order, Order.id == Payment.order_id)
                .where(Payment.status == "failed", Payment.created_at >= self.a, Payment.created_at < self.b)
            )
            or 0
        )
        refund_pending = (
            self.db.scalar(
                select(func.count())
                .select_from(ReturnRequest)
                .where(ReturnRequest.status.in_(("requested", "approved")))
            )
            or 0
        )
        manual_cn = (
            self.db.scalar(
                select(func.count()).select_from(SyncConflict).where(SyncConflict.resolved.is_(False))
            )
            or 0
        )
        return {
            "source": "Website orders in range (status now) and payments.",
            "status": status,
            "payment_status": pay,
            "payment_failures": failed,
            "refund_pending": refund_pending,
            "manual_credit_notes": manual_cn,
        }

    def geography(self) -> dict:
        st = Order.shipping_address["state"].astext
        rows = self.db.execute(
            self.scope(
                select(st, func.count(), func.sum(Order.grand_total - Order.refunded_total))
                .where(Order.payment_status.in_(PAID))
                .group_by(st)
                .order_by(func.sum(Order.grand_total).desc())
            )
        )
        return {
            "source": "Delivery address state on paid orders (Indian states; a map is not used because only state-level data is reliable).",
            "by_state": [{"key": k or "Unknown", "orders": n, "net": _f(v)} for k, n, v in rows],
        }

    # ---- customers
    def customers(self) -> dict:
        acct = select(CustomerAccount).where(CustomerAccount.status != "deleted")
        if self.demo is not None:
            acct = acct.where(CustomerAccount.is_demo.is_(self.demo))
        sub = acct.subquery()
        total = self.db.scalar(select(func.count()).select_from(sub)) or 0
        kinds = dict(self.db.execute(select(sub.c.kind, func.count()).group_by(sub.c.kind)).all())
        new = (
            self.db.scalar(
                select(func.count())
                .select_from(sub)
                .where(sub.c.created_at >= self.a, sub.c.created_at < self.b)
            )
            or 0
        )
        ck = self.bucket(sub.c.created_at)
        acq = [
            {"t": t.date().isoformat(), "new": n}
            for t, n in self.db.execute(
                select(ck, func.count())
                .where(sub.c.created_at >= self.a, sub.c.created_at < self.b)
                .group_by(ck)
                .order_by(ck)
            )
        ]
        # buyers by email (covers guests); "returning" = bought in range and also before the range
        buyers_q = self.scope(select(Order.email).where(Order.payment_status.in_(PAID)).distinct()).subquery()
        buyers = self.db.scalar(select(func.count()).select_from(buyers_q)) or 0
        before = select(Order.email).where(Order.payment_status.in_(PAID), Order.placed_at < self.a)
        returning = (
            self.db.scalar(select(func.count()).select_from(buyers_q).where(buyers_q.c.email.in_(before)))
            or 0
        )
        per = select(
            Order.email,
            func.count().label("n"),
            func.sum(Order.grand_total - Order.refunded_total).label("v"),
        ).where(Order.payment_status.in_(PAID))
        if self.demo is not None:
            per = per.where(Order.is_demo.is_(self.demo))
        per = per.group_by(Order.email).subquery()
        allb, repeat, value = self.db.execute(
            select(func.count(), func.count().filter(per.c.n > 1), func.coalesce(func.sum(per.c.v), 0))
        ).one()
        return {
            "source": "Website accounts (registered) and paid orders by email (includes guests). CLV = all-time net sales ÷ buyers; shown only with ≥ 20 buyers.",
            "total_accounts": total,
            "by_kind": kinds,
            "new_accounts": new,
            "acquisition": acq,
            "buyers_in_range": buyers,
            "returning_buyers": returning,
            "new_buyers": buyers - returning,
            "repeat_purchase_rate": round(repeat / allb * 100, 1) if allb else None,
            "avg_lifetime_value": _f(value / allb) if allb >= 20 else None,
        }

    # ---- inventory (ERPNext cache)
    def inventory(self) -> dict:
        prods = {
            p.erp_item_code: p
            for p in self.db.scalars(select(Product).where(Product.erp_item_code.is_not(None))).unique()
        }
        bins = [
            r.data
            for r in self.db.scalars(select(ErpRecord).where(ErpRecord.doctype == "Bin"))
            if r.data.get("item_code") in prods
        ]
        wh, item = (
            defaultdict(lambda: {"qty": 0.0, "value": 0.0}),
            defaultdict(lambda: {"qty": 0.0, "reserved": 0.0, "value": 0.0}),
        )
        has_value = any(b.get("stock_value") is not None for b in bins)
        for x in bins:
            q, v = float(x.get("actual_qty") or 0), float(x.get("stock_value") or 0)
            w = x.get("warehouse") or "Unassigned"
            wh[w]["qty"] += q
            wh[w]["value"] += v
            it = item[x["item_code"]]
            it["qty"] += q
            it["reserved"] += float(x.get("reserved_qty") or 0)
            it["value"] += v
        threshold = int(config(self.db)["low_stock_threshold"])
        # movement: units sold in range per item (website orders) → fast/slow movers and days of cover
        sold = dict(
            self.db.execute(
                self.scope(
                    select(OrderItem.sku, func.sum(OrderItem.quantity))
                    .join(Order, Order.id == OrderItem.order_id)
                    .where(Order.payment_status.in_(("paid", "partially_refunded")))
                    .group_by(OrderItem.sku)
                )
            ).all()
        )
        span = max(1, (self.b - self.a).days)
        rows = []
        for code, it in item.items():
            avail = it["qty"] - it["reserved"]
            units = int(sold.get(code, 0))
            daily = units / span
            rows.append(
                {
                    "sku": code,
                    "name": prods[code].slug,
                    "on_hand": it["qty"],
                    "available": avail,
                    "value": round(it["value"], 2) if has_value else None,
                    "sold": units,
                    "days_of_cover": round(avail / daily) if daily else None,
                    "state": "out" if avail <= 0 else "low" if avail <= threshold else "ok",
                }
            )
        rows.sort(key=lambda r: r["available"])
        movers = sorted(rows, key=lambda r: -r["sold"])
        # ageing: batch age by creation/manufacturing date (ERPNext Batch)
        ages = {"0-30": 0, "31-60": 0, "61-90": 0, "90+": 0}
        today = datetime.now(IST).date()
        for r in self.db.scalars(select(ErpRecord).where(ErpRecord.doctype == "Batch")):
            d = r.data
            if d.get("item") not in prods or not float(d.get("batch_qty") or 0):
                continue
            made = d.get("manufacturing_date") or (d.get("creation") or "")[:10]
            if not made:
                continue
            age = (today - date.fromisoformat(made[:10])).days
            ages["0-30" if age <= 30 else "31-60" if age <= 60 else "61-90" if age <= 90 else "90+"] += int(
                float(d["batch_qty"])
            )
        dk = self.bucket(Order.placed_at)
        movement = [
            {"t": t.date().isoformat(), "units_out": int(u)}
            for t, u in self.db.execute(
                self.scope(
                    select(dk, func.sum(OrderItem.quantity))
                    .join(Order, Order.id == OrderItem.order_id)
                    .where(Order.fulfilment_status.in_(("shipped", "delivered")))
                    .group_by(dk)
                    .order_by(dk)
                )
            )
        ]
        cursor = self.db.get(SyncCursor, "Bin")
        return {
            "source": "ERPNext Bin/Batch cache (last pull "
            + (cursor.last_run_at.isoformat() if cursor and cursor.last_run_at else "unknown")
            + "); sales velocity from website orders. Valuation = ERPNext stock value (moving average/FIFO as configured).",
            "threshold": threshold,
            "by_warehouse": [
                {"key": k, **{kk: round(vv, 2) for kk, vv in v.items()}} for k, v in sorted(wh.items())
            ],
            "items": rows,
            "low": [r for r in rows if r["state"] != "ok"],
            "fast_movers": movers[:5],
            "slow_movers": [r for r in movers if r["on_hand"] > 0][-5:][::-1],
            "valuation": round(sum(v["value"] for v in item.values()), 2) if has_value else None,
            "ageing_units": ages,
            "movement": movement,
        }

    # ---- finance (ERPNext cache; privileged)
    def finance(self) -> dict:
        def erp_sum(doctype, field, datefield, a, b, extra=lambda d: True):
            tot = 0.0
            for r in self.db.scalars(select(ErpRecord).where(ErpRecord.doctype == doctype)):
                d = r.data
                if d.get("docstatus") != 1 or not extra(d):
                    continue
                day = (d.get(datefield) or "")[:10]
                if day and a.date().isoformat() <= day < b.date().isoformat():
                    tot += float(d.get(field) or 0)
            return round(tot, 2)

        receivable = round(
            sum(
                float(r.data.get("outstanding_amount") or 0)
                for r in self.db.scalars(select(ErpRecord).where(ErpRecord.doctype == "Sales Invoice"))
                if r.data.get("docstatus") == 1
            ),
            2,
        )
        invoiced = erp_sum(
            "Sales Invoice",
            "base_grand_total",
            "posting_date",
            self.a,
            self.b,
            lambda d: not d.get("is_return"),
        )
        credit = erp_sum(
            "Sales Invoice",
            "base_grand_total",
            "posting_date",
            self.a,
            self.b,
            lambda d: bool(d.get("is_return")),
        )
        tax = erp_sum("Sales Invoice", "base_total_taxes_and_charges", "posting_date", self.a, self.b)
        purchases = erp_sum("Purchase Order", "grand_total", "transaction_date", self.a, self.b)
        # purchase vs sales trend by month (ERPNext documents)
        trend: dict[str, dict] = defaultdict(lambda: {"sales": 0.0, "purchases": 0.0})
        for r in self.db.scalars(
            select(ErpRecord).where(ErpRecord.doctype.in_(("Sales Invoice", "Purchase Order")))
        ):
            d = r.data
            if d.get("docstatus") != 1:
                continue
            day = (d.get("posting_date") or d.get("transaction_date") or "")[:10]
            if not day or not (self.a.date().isoformat() <= day < self.b.date().isoformat()):
                continue
            k = day[:7]
            if r.doctype == "Sales Invoice":
                trend[k]["sales"] += float(d.get("base_grand_total") or 0)
            else:
                trend[k]["purchases"] += float(d.get("grand_total") or 0)
        return {
            "source": "ERPNext Sales Invoice / Purchase Order cache (DEMO company in development). Taxes and charges include shipping-charge rows; website tax collected is under sales.",
            "sales_invoiced": invoiced,
            "credit_notes": credit,
            "tax_on_invoices": tax,
            "purchases_ordered": purchases,
            "receivables_outstanding": receivable,
            "payables": None,
            "expenses": None,
            "profit": None,
            "cash_flow": None,
            "unavailable": {
                "payables": "Purchase Invoices are not synced yet.",
                "expenses": "Expense entries (Journal/Purchase Invoices) are not synced.",
                "profit": "Needs cost of goods sold and expenses from ERPNext accounts; not shown rather than estimated.",
                "cash_flow": "Needs bank/payment ledger data; not shown.",
            },
            "trend": [
                {"t": k, **{kk: round(vv, 2) for kk, vv in v.items()}} for k, v in sorted(trend.items())
            ],
        }


# ---------------------------------------------------------------- operational intelligence


@router.get("/analytics/attention")
def attention(db: Db, staff: Staff = Depends(require_any("dashboard.view", "orders.view"))) -> dict:
    now = datetime.now(UTC)
    caps = staff.caps
    items: list[dict] = []

    def add(key, label, count, href, tone="warn", cap=None, detail=None):
        if cap and cap not in caps:
            return
        items.append(
            {
                "key": key,
                "label": label,
                "count": int(count or 0),
                "href": href,
                "tone": tone if count else "ok",
                "detail": detail,
            }
        )

    c = lambda q: db.scalar(select(func.count()).select_from(q.subquery())) or 0  # noqa: E731
    add(
        "paid_unprocessed",
        "Paid orders waiting over 24 h",
        c(select(Order.id).where(Order.status == "paid", Order.placed_at < now - timedelta(hours=24))),
        "/admin/orders?status=paid",
        cap="orders.view",
    )
    add(
        "packed_unshipped",
        "Packed orders not shipped in 48 h",
        c(select(Order.id).where(Order.status == "packed", Order.placed_at < now - timedelta(hours=48))),
        "/admin/orders?status=packed",
        cap="orders.view",
    )
    add(
        "unpaid_old",
        "Orders awaiting payment over 24 h",
        c(
            select(Order.id).where(
                Order.status == "pending_payment", Order.placed_at < now - timedelta(hours=24)
            )
        ),
        "/admin/orders?status=pending_payment",
        tone="info",
        cap="orders.view",
    )
    add(
        "returns",
        "Return requests to decide",
        c(select(ReturnRequest.id).where(ReturnRequest.status.in_(("requested", "approved")))),
        "/admin/orders?status=delivered",
        cap="orders.view",
    )
    # payment reconciliation: captured payment on an order not marked paid, or paid order without a captured payment
    mismatch = c(
        select(Order.id)
        .join(Payment, Payment.order_id == Order.id)
        .where(Payment.status == "captured", Order.payment_status.in_(("unpaid", "failed", "pending")))
    )
    mismatch += c(
        select(Order.id).where(
            Order.payment_status == "paid",
            ~Order.id.in_(
                select(Payment.order_id).where(
                    Payment.status.in_(("captured", "partially_refunded", "refunded"))
                )
            ),
        )
    )
    add(
        "payment_recon",
        "Payment reconciliation issues",
        mismatch,
        "/admin/orders?status=paid",
        tone="bad",
        cap="orders.view",
    )
    add(
        "manual_credit",
        "Partial refunds needing a manual ERPNext credit note",
        c(select(SyncConflict.id).where(SyncConflict.resolved.is_(False))),
        "/admin/sync",
        cap="sync.manage",
    )
    add(
        "dead_sync",
        "Failed ERPNext sync jobs",
        c(select(OutboxEvent.id).where(OutboxEvent.status == "dead")),
        "/admin/sync",
        tone="bad",
        cap="sync.manage",
    )
    add(
        "pending_sync",
        "Unprocessed ERPNext sync jobs",
        c(select(OutboxEvent.id).where(OutboxEvent.status.in_(("pending", "leased", "failed")))),
        "/admin/sync",
        tone="info",
        cap="sync.manage",
    )
    from app.commerce.pricing import stock as sellable

    low = 0
    threshold = int(config(db)["low_stock_threshold"])
    for p in db.scalars(
        select(Product).where(Product.erp_item_code.is_not(None), Product.status == "published")
    ).unique():
        low += sellable(db, p) <= threshold
    add(
        "low_stock",
        "Products at or below the low-stock threshold",
        low,
        "/admin/inventory",
        cap="inventory.view",
    )
    add(
        "quotes",
        "Wholesale quotation requests not yet answered",
        c(
            select(Enquiry.id).where(
                Enquiry.kind.in_(("quote", "b2b")), Enquiry.status.in_(("new", "review"))
            )
        ),
        "/admin/crm",
        cap="crm.view",
    )
    add(
        "enquiries",
        "Unanswered enquiries",
        c(select(Enquiry.id).where(Enquiry.status == "new")),
        "/admin/crm",
        cap="crm.view",
    )
    add(
        "followups",
        "Overdue lead follow-ups",
        c(
            select(Lead.id)
            .join(PipelineStage, PipelineStage.id == Lead.stage_id)
            .where(Lead.next_follow_up_at < now, PipelineStage.outcome.is_(None))
        ),
        "/admin/crm",
        cap="crm.view",
    )
    add(
        "tickets",
        "Unresolved support tickets",
        c(select(Ticket.id).where(Ticket.status.in_(("open", "pending")))),
        "/admin/support",
        cap="support.manage",
    )

    health = {"database": "ok"}
    cur = db.scalar(select(func.max(SyncCursor.last_run_at)))
    health["erp_last_sync"] = cur.isoformat() if cur else None
    health["erp_sync_stale"] = bool(cur is None or cur < now - timedelta(minutes=30))
    health["outbox_oldest_pending_min"] = None
    oldest = db.scalar(
        select(func.min(OutboxEvent.created_at)).where(OutboxEvent.status.in_(("pending", "failed")))
    )
    if oldest:
        health["outbox_oldest_pending_min"] = int((now - oldest).total_seconds() // 60)
    activity = []
    if "audit.view" in caps:
        activity = [
            {
                "at": r.at.isoformat() if r.at else None,
                "actor": r.actor_label,
                "action": r.action,
                "entity": r.entity,
            }
            for r in db.scalars(
                select(AuditLog)
                .where(~AuditLog.actor_label.in_(("cli", "system")))
                .order_by(AuditLog.id.desc())
                .limit(12)
            )
        ]
    return {"items": items, "health": health, "activity": activity}


# ---------------------------------------------------------------- global search


@router.get("/search")
def search(
    db: Db, staff: Staff = Depends(require("dashboard.view")), q: str = Query(min_length=2, max_length=80)
) -> dict:
    like = f"%{q.strip()}%"
    caps, res = staff.caps, []
    if "orders.view" in caps:
        res += [
            {
                "type": "Order",
                "label": o.number,
                "sub": f"{o.email} · {o.status}",
                "href": f"/admin/orders?q={o.number}",
            }
            for o in db.scalars(
                select(Order)
                .where(or_(Order.number.ilike(like), Order.email.ilike(like)))
                .order_by(Order.placed_at.desc())
                .limit(6)
            ).unique()
        ]
    if "customers.view" in caps:
        res += [
            {
                "type": "Customer",
                "label": c.full_name,
                "sub": c.email,
                "href": f"/admin/customers?q={c.email}",
            }
            for c in db.scalars(
                select(CustomerAccount)
                .where(
                    CustomerAccount.status != "deleted",
                    or_(CustomerAccount.email.ilike(like), CustomerAccount.full_name.ilike(like)),
                )
                .limit(6)
            )
        ]
    if "crm.view" in caps:
        res += [
            {
                "type": "Enquiry",
                "label": e.reference,
                "sub": f"{e.name} · {e.company or ''}",
                "href": "/admin/crm",
            }
            for e in db.scalars(
                select(Enquiry)
                .where(
                    or_(Enquiry.reference.ilike(like), Enquiry.email.ilike(like), Enquiry.company.ilike(like))
                )
                .limit(5)
            )
        ]
    if "support.manage" in caps:
        res += [
            {"type": "Ticket", "label": t.reference, "sub": t.subject, "href": "/admin/support"}
            for t in db.scalars(
                select(Ticket)
                .where(
                    or_(Ticket.reference.ilike(like), Ticket.subject.ilike(like), Ticket.email.ilike(like))
                )
                .limit(5)
            )
        ]
    if "products.edit" in caps or "inventory.view" in caps:
        res += [
            {
                "type": "Product",
                "label": p.slug,
                "sub": p.erp_item_code or "not linked",
                "href": "/admin/inventory",
            }
            for p in db.scalars(
                select(Product)
                .where(or_(Product.slug.ilike(like), Product.erp_item_code.ilike(like)))
                .limit(5)
            ).unique()
        ]
    return {"items": res}
