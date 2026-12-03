"""90 days of synthetic HONEISH business activity for the DEMO environment (development database + demo ERPNext site).

Everything created here is marked: `is_demo`, `DEMO` in names, `@example.com` emails, phone numbers that cannot be
dialled (+91 0…), addresses on "DEMO" streets. Orders go through the real order state machine with backdated
timestamps, so the timeline, notifications (suppressed for demo recipients), audit trail and ERPNext outbox are the same
as for real orders. Run the connector afterwards to create the ERPNext documents. Remove everything with `demo-reset`.
"""

import random
import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.commerce import orders as ops
from app.commerce.pricing import compute, money, stock
from app.core import audit, security
from app.core.util import reference
from app.db.session import get_sessionmaker
from app.demo import _guard
from app.domain import outbox
from app.models import (
    Activity,
    Campaign,
    Coupon,
    CustomerAccount,
    CustomerAddress,
    Enquiry,
    EnquiryItem,
    Lead,
    Order,
    Payment,
    Pipeline,
    Product,
    Refund,
    Ticket,
    TicketMessage,
)

FIRST = [
    "Asha",
    "Ravi",
    "Meera",
    "Arjun",
    "Kavya",
    "Vikram",
    "Nila",
    "Sameer",
    "Divya",
    "Karthik",
    "Lakshmi",
    "Rohan",
    "Priya",
    "Anil",
    "Sneha",
    "Farhan",
    "Ishita",
    "Manoj",
    "Tara",
    "Neel",
    "Pooja",
    "Suresh",
    "Gauri",
    "Imran",
]
CITIES = [
    ("Bengaluru", "Karnataka", "560001"),
    ("Hyderabad", "Telangana", "500001"),
    ("Chennai", "Tamil Nadu", "600001"),
    ("Mumbai", "Maharashtra", "400001"),
    ("Pune", "Maharashtra", "411001"),
    ("New Delhi", "Delhi", "110001"),
    ("Kochi", "Kerala", "682001"),
    ("Jaipur", "Rajasthan", "302001"),
    ("Visakhapatnam", "Andhra Pradesh", "530001"),
]
TRADE = [
    "DEMO Café Aurora",
    "DEMO Hotel Saffron Stay",
    "DEMO Gourmet Pantry",
    "DEMO Wellness Studio",
    "DEMO Corporate Gifts Co",
    "DEMO Bakehouse Twelve",
    "DEMO Tea Lounge",
    "DEMO Organic Mart",
]
COUPONS = [
    dict(
        code="DEMO-WELCOME10",
        description="DEMO 10% off a first order",
        kind="percent",
        value=Decimal(10),
        per_customer_limit=1,
    ),
    dict(
        code="DEMO-FREESHIP",
        description="DEMO free standard delivery over ₹499",
        kind="free_shipping",
        value=Decimal(0),
        min_subtotal=Decimal(499),
    ),
    dict(
        code="DEMO-TRADE5",
        description="DEMO 5% for trade accounts",
        kind="percent",
        value=Decimal(5),
        customer_kind="wholesale",
    ),
    dict(
        code="DEMO-FESTIVE15",
        description="DEMO festive 15% (expired)",
        kind="percent",
        value=Decimal(15),
        ends_offset=-20,
        starts_offset=-60,
    ),
]


def _at(day: datetime, rnd: random.Random, hour_lo: int = 8, hour_hi: int = 22) -> datetime:
    return day.replace(
        hour=rnd.randint(hour_lo, hour_hi - 1), minute=rnd.randint(0, 59), second=rnd.randint(0, 59)
    )


def _phone(n: int) -> str:
    return f"+91 0000 {n:06d}"  # leading zero: not a dialable Indian mobile number


def _address(rnd: random.Random, name: str, n: int) -> dict:
    city, state, pin = rnd.choice(CITIES)
    return {
        "name": name,
        "phone": _phone(n),
        "line1": f"DEMO {rnd.randint(1, 240)} Test Lane",
        "line2": None,
        "city": city,
        "state": state,
        "postal_code": pin,
        "country": "IN",
    }


class Generator:
    def __init__(self, db: Session, days: int, seed: int) -> None:
        self.db, self.days, self.rnd = db, days, random.Random(seed)  # noqa: S311 - reproducible synthetic data, not security
        self.now = datetime.now(UTC)
        self.stats: dict[str, int] = {}
        self.products = [
            p for p in db.scalars(select(Product).where(Product.erp_item_code.like("DEMO-%"))).unique()
        ]
        if not self.products:
            raise SystemExit("Run `demo-map` and a connector cycle first (no DEMO products mapped).")
        # own running stock so the generated sales never exceed what ERPNext holds
        self.left = {p.id: stock(db, p) for p in self.products}

    def bump(self, k: str, n: int = 1) -> None:
        self.stats[k] = self.stats.get(k, 0) + n

    # ---------------------------------------------------------------- masters
    def coupons(self) -> None:
        for c in COUPONS:
            spec = dict(c)
            ends, starts = spec.pop("ends_offset", None), spec.pop("starts_offset", None)
            row = self.db.scalar(select(Coupon).where(Coupon.code == spec["code"]))
            if row is None:
                row = Coupon(**spec, used_count=0)
                self.db.add(row)
            row.is_demo, row.active = True, True
            row.starts_at = (
                self.now + timedelta(days=starts) if starts else self.now - timedelta(days=self.days + 5)
            )
            row.ends_at = self.now + timedelta(days=ends) if ends else None
        self.db.flush()

    def customers(self) -> list[CustomerAccount]:
        out = []
        pw = security.hash_password(secrets.token_urlsafe(24))  # nobody can sign in as a demo customer
        for i in range(1, 57):
            trade = i > 48
            first = self.rnd.choice(FIRST)
            name = f"DEMO {first} {chr(65 + (i % 26))}."
            email = f"demo.customer{i:03d}@example.com"
            c = self.db.scalar(select(CustomerAccount).where(CustomerAccount.email == email))
            if c is None:
                joined = self.now - timedelta(days=self.rnd.randint(self.days, self.days + 120))
                c = CustomerAccount(
                    email=email,
                    password_hash=pw,
                    full_name=name,
                    phone=_phone(i),
                    kind="wholesale" if trade else "retail",
                    company=TRADE[i - 49] if trade else None,
                    marketing_consent=self.rnd.random() < 0.45,
                    email_verified_at=joined,
                    is_demo=True,
                    created_at=joined,
                )
                self.db.add(c)
                self.db.flush()
                a = _address(self.rnd, c.company or name, i)
                self.db.add(
                    CustomerAddress(customer_id=c.id, label="Work" if trade else "Home", is_default=True, **a)
                )
                outbox.enqueue(
                    self.db,
                    "erp.customer.upsert",
                    c.id,
                    {"customer_id": str(c.id)},
                    f"customer-upsert:{c.id}",
                )
                self.bump("customers")
            out.append(c)
        self.db.flush()
        return out

    # ---------------------------------------------------------------- orders
    def basket(self, trade: bool, when: datetime) -> list[tuple[Product, int]]:
        # scarce items were only replenished ~28 days ago in ERPNext: do not sell them earlier
        pool = [p for p in self.products if self.left[p.id] >= 40 or (self.now - when).days <= 26]
        picks = self.rnd.sample(
            pool,
            k=min(
                len(pool), self.rnd.randint(2, 4) if trade else self.rnd.choices([1, 2, 3], [55, 32, 13])[0]
            ),
        )
        lines = []
        for p in picks:
            q = self.rnd.randint(12, 36) if trade else self.rnd.choices([1, 2, 3], [70, 22, 8])[0]
            q = min(q, self.left[p.id] - 2)  # keep a small safety margin
            if q > 0:
                lines.append((p, q))
        return lines

    def order(
        self, when: datetime, customer: CustomerAccount | None, outcome: str, coupon: str | None
    ) -> Order | None:
        trade = bool(customer and customer.kind == "wholesale")
        lines = self.basket(trade, when)
        if not lines:
            return None
        ship = "express" if (not trade and self.rnd.random() < 0.18) else "standard"
        t = compute(self.db, lines, customer, coupon, ship)
        if t.coupon_error:
            t = compute(self.db, lines, customer, None, ship)
        if not t.ok:
            return None
        n = self.stats.get("orders", 0) + 1000
        if customer:
            addr = self.db.scalar(select(CustomerAddress).where(CustomerAddress.customer_id == customer.id))
            snap = {
                k: getattr(addr, k)
                for k in ("name", "phone", "line1", "line2", "city", "state", "postal_code", "country")
            }
            email = customer.email
        else:
            email = f"demo.guest{n}@example.com"
            snap = _address(self.rnd, f"DEMO Guest {n}", n)
        o, _ = ops.create_order(
            self.db,
            t,
            customer=customer,
            email=email,
            phone=snap["phone"],
            shipping=snap,
            billing=None,
            notes=None,
            idempotency_key=f"demo-{secrets.token_hex(10)}",
            is_demo=True,
            placed_at=when,
        )
        self.bump("orders")
        if coupon and t.coupon:
            self.bump("coupon_orders")
        if outcome not in {"abandoned", "cancelled_unpaid"}:
            for p, q in lines:
                self.left[p.id] -= q
        self.lifecycle(o, when, outcome)
        return o

    def pay(self, o: Order, at: datetime, kind: str) -> Payment:
        pay = ops.new_payment(self.db, o, "simulated")
        pay.created_at = at
        ops.apply_payment_event(
            self.db,
            "simulated",
            f"evt_demo_{secrets.token_hex(8)}",
            pay.provider_ref,
            kind,
            {"demo": True, "reason": "Card declined (simulated)" if kind == "failed" else None},
            at=at,
        )
        return pay

    def lifecycle(self, o: Order, placed: datetime, outcome: str) -> None:
        r, mins = self.rnd, lambda a, b: timedelta(minutes=self.rnd.randint(a, b))
        hrs = lambda a, b: timedelta(hours=self.rnd.uniform(a, b))  # noqa: E731
        t = placed + mins(1, 12)
        cap = lambda at: min(at, self.now - timedelta(minutes=5))  # noqa: E731
        if outcome == "abandoned":
            if r.random() < 0.5:
                self.pay(o, t, "failed")
            self.bump("abandoned")
            return
        if outcome == "cancelled_unpaid":
            self.pay(o, t, "failed")
            ops.transition(
                self.db,
                o.id,
                "cancel",
                o.email,
                "Cancelled by the customer before payment.",
                at=cap(t + hrs(1, 20)),
            )
            self.bump("cancelled_unpaid")
            return
        if outcome == "retry":
            self.pay(o, t, "failed")
            t += mins(3, 50)
            self.bump("payment_retries")
        if outcome == "pending_bank":
            self.pay(o, t, "pending")
            self.bump("pending_bank")
            return
        self.pay(o, t, "captured")
        if outcome == "paid":
            return
        if outcome == "cancelled_paid":
            at = cap(t + hrs(1, 18))
            ops.transition(self.db, o.id, "cancel", o.email, "Cancelled by the customer.", at=at)
            self._refund(o, o.grand_total, "Customer cancellation", at, f"cancel-refund:{o.id}")
            self.bump("cancelled_refunded")
            return
        steps = [
            ("start_processing", hrs(2, 20)),
            ("pack", hrs(3, 26)),
            ("ship", hrs(4, 30)),
            ("deliver", hrs(30, 96)),
        ]
        stop = {"processing": 1, "packed": 2, "shipped": 3}.get(outcome, 4)
        for action, gap in steps[:stop]:
            t = t + gap
            if t >= self.now:
                return
            extra = (
                {
                    "carrier": r.choice(["DEMO Courier", "DEMO Express Logistics"]),
                    "tracking_number": f"DEMO{r.randint(10**7, 10**8 - 1)}",
                }
                if action == "ship"
                else {}
            )
            ops.transition(self.db, o.id, action, "demo-fulfilment@example.com", None, at=t, **extra)
        self.bump(outcome if stop < 4 else "delivered")
        if stop < 4:
            return
        if outcome == "returned":
            at = cap(t + hrs(30, 120))
            o.items[0].returned_qty = o.items[0].quantity
            ops.event(self.db, o, "return_requested", "Return requested (refund).", actor=o.email, at=at)
            if all(i.returned_qty >= i.quantity for i in o.items):
                ops.transition(
                    self.db,
                    o.id,
                    "return_received",
                    "demo-fulfilment@example.com",
                    "Goods received back.",
                    at=cap(at + hrs(48, 96)),
                )
            share = o.items[0].line_total * (o.subtotal - o.discount_total + o.tax_total) / o.subtotal
            self._refund(
                o,
                min(money(share), o.grand_total),
                "Return: damaged jar (synthetic)",
                cap(at + hrs(50, 100)),
                f"return:{o.id}",
            )
            self.bump("returns")
        elif outcome == "partial_refund":
            self._refund(
                o,
                money(o.grand_total * Decimal("0.2")),
                "Goodwill: late delivery (synthetic)",
                cap(t + hrs(10, 60)),
                f"goodwill:{o.id}",
            )
            self.bump("partial_refunds")

    def _refund(self, o: Order, amount: Decimal, reason: str, at: datetime, key: str) -> None:
        rf = ops.refund(self.db, o.id, amount, reason, "demo-finance@example.com", key)
        rf.created_at = at
        self.db.flush()

    # ---------------------------------------------------------------- CRM, support, marketing
    def crm(self) -> None:
        pipeline = self.db.scalar(select(Pipeline).where(Pipeline.is_default.is_(True)))
        for i in range(14):
            when = self.now - timedelta(days=self.rnd.randint(1, self.days))
            company = f"DEMO Prospect {i + 1:02d} Foods"
            email = f"demo.lead{i + 1:02d}@example.com"
            if self.db.scalar(select(Enquiry.id).where(Enquiry.email == email)):
                continue
            e = Enquiry(
                reference=reference("HQ"),
                kind=self.rnd.choice(["quote", "b2b", "b2b", "contact"]),
                status="new",
                name=f"DEMO {self.rnd.choice(FIRST)} Buyer",
                email=email,
                phone=_phone(500 + i),
                company=company,
                business_type=self.rnd.choice(
                    ["retailer", "hotel", "restaurant", "distributor", "corporate"]
                ),
                country="IN",
                city=self.rnd.choice(CITIES)[0],
                subject="DEMO bulk honey enquiry",
                message="DEMO synthetic enquiry: looking for monthly supply of glass jars and portion packs.",
                requirements={},
                source={"demo": True, "utm_campaign": "demo-trade"},
                locale="en",
                fingerprint="demo",
                spam_score=0,
                created_at=when,
            )
            p = self.rnd.choice(self.products)
            e.items.append(
                EnquiryItem(
                    product_id=p.id,
                    product_label=p.slug,
                    quantity=self.rnd.choice([50, 100, 200]),
                    unit="units",
                )
            )
            self.db.add(e)
            self.db.flush()
            if pipeline and pipeline.stages:
                stage = pipeline.stages[min(len(pipeline.stages) - 1, self.rnd.choice([0, 0, 1, 1, 2, 3]))]
                lead = Lead(
                    title=f"{e.kind.upper()} · {company}",
                    contact_name=e.name,
                    email=email,
                    phone=e.phone,
                    company=company,
                    segment="b2b",
                    country="IN",
                    pipeline_id=pipeline.id,
                    stage_id=stage.id,
                    estimated_value=Decimal(self.rnd.choice([15000, 40000, 90000, 150000])),
                    currency="INR",
                    source={"enquiry": e.reference, "demo": True},
                    created_at=when,
                )
                self.db.add(lead)
                self.db.flush()
                e.lead_id = lead.id
                self.db.add(
                    Activity(lead_id=lead.id, kind="system", body=f"Created from DEMO enquiry {e.reference}.")
                )
                outbox.enqueue(
                    self.db,
                    "erp.lead.upsert",
                    lead.id,
                    {"lead_id": str(lead.id), "enquiry_id": str(e.id)},
                    f"lead-upsert:{lead.id}:1",
                )
            self.bump("enquiries")
        topics = [
            ("order", "DEMO: where is my order?"),
            ("quality", "DEMO: jar lid was loose"),
            ("product", "DEMO: is the ginger honey spicy?"),
            ("wholesale", "DEMO: trade price list"),
            ("batch", "DEMO: batch code lookup"),
        ]
        for i in range(10):
            cat, subject = topics[i % len(topics)]
            email = f"demo.customer{(i * 5) % 48 + 1:03d}@example.com"
            if self.db.scalar(select(Ticket.id).where(Ticket.email == email, Ticket.subject == subject)):
                continue
            when = self.now - timedelta(days=self.rnd.randint(1, self.days))
            t = Ticket(
                reference=reference("HS"),
                access_hash=security.token_digest(security.new_token()),
                subject=subject,
                category=cat,
                name="DEMO Customer",
                email=email,
                fingerprint="demo",
                priority="high" if cat in {"quality", "batch"} else "normal",
                status=self.rnd.choice(["open", "open", "pending", "resolved"]),
                created_at=when,
            )
            t.messages.append(
                TicketMessage(
                    direction="inbound",
                    body=f"{subject} (synthetic DEMO ticket).",
                    author_label="DEMO Customer",
                )
            )
            self.db.add(t)
            self.db.flush()
            outbox.enqueue(
                self.db, "erp.issue.upsert", t.id, {"ticket_id": str(t.id)}, f"issue-upsert:{t.id}:1"
            )
            self.bump("tickets")
        for name, utm, start, end in [
            ("DEMO Monsoon wellness", "demo-monsoon", -80, -50),
            ("DEMO Festive gifting", "demo-festive", -45, -20),
            ("DEMO Trade outreach", "demo-trade", -30, 10),
        ]:
            if not self.db.scalar(select(Campaign.id).where(Campaign.utm_campaign == utm)):
                self.db.add(
                    Campaign(
                        name=name,
                        status="active" if end > 0 else "ended",
                        channel="email",
                        regions=["IN"],
                        starts_at=self.now + timedelta(days=start),
                        ends_at=self.now + timedelta(days=end),
                        utm_campaign=utm,
                        budget=Decimal(0),
                        banner={},
                        email={},
                        automation={},
                    )
                )
                self.bump("campaigns")

    # ---------------------------------------------------------------- run
    def run(self) -> dict:
        if self.db.scalar(
            select(func.count())
            .select_from(Order)
            .where(Order.is_demo.is_(True), Order.idempotency_key.like("demo-%"))
        ):
            raise SystemExit("Demo history already generated. Run `demo-reset` first to regenerate.")
        self.coupons()
        people = self.customers()
        retail, trade = (
            [c for c in people if c.kind == "retail"],
            [c for c in people if c.kind == "wholesale"],
        )
        loyal = self.rnd.sample(retail, 12)  # repeat buyers
        start = (self.now - timedelta(days=self.days)).replace(hour=0, minute=0, second=0, microsecond=0)
        for d in range(self.days + 1):
            day = start + timedelta(days=d)
            age = (self.now - day).days
            weekend = day.weekday() >= 5
            festive = 20 <= age <= 45  # the festive campaign window lifts demand
            count = self.rnd.choices(
                [0, 1, 2, 3, 4], [10, 30, 30, 20, 10] if not (weekend or festive) else [4, 18, 32, 28, 18]
            )[0]
            jobs = [("retail", None)] * count + ([("trade", None)] if self.rnd.random() < 0.16 else [])
            for kind, _ in jobs:
                when = _at(day, self.rnd)
                if when >= self.now - timedelta(minutes=20):
                    continue
                if kind == "trade":
                    cust: CustomerAccount | None = self.rnd.choice(trade)
                else:
                    roll = self.rnd.random()
                    cust = (
                        self.rnd.choice(loyal)
                        if roll < 0.35
                        else self.rnd.choice(retail)
                        if roll < 0.72
                        else None
                    )
                outcome = self.outcome(age)
                coupon = None
                if kind == "trade" and self.rnd.random() < 0.5:
                    coupon = "DEMO-TRADE5"
                elif cust is not None and self.rnd.random() < 0.12:
                    coupon = "DEMO-WELCOME10"
                elif self.rnd.random() < 0.1:
                    coupon = "DEMO-FREESHIP"
                self.order(when, cust, outcome, coupon)
            self.db.flush()
        self.crm()
        audit.record(self.db, actor="cli", action="demo.generate", entity="system", detail=self.stats)
        self.db.commit()
        return self.stats

    def outcome(self, age: int) -> str:
        if age <= 1:
            return self.rnd.choices(
                ["paid", "processing", "abandoned", "pending_bank", "retry"], [40, 25, 15, 10, 10]
            )[0]
        if age <= 4:
            return self.rnd.choices(
                ["packed", "shipped", "delivered", "cancelled_paid", "abandoned"], [20, 40, 30, 5, 5]
            )[0]
        return self.rnd.choices(
            [
                "delivered",
                "retry",
                "cancelled_unpaid",
                "abandoned",
                "cancelled_paid",
                "returned",
                "partial_refund",
            ],
            [70, 8, 5, 5, 5, 4, 3],
        )[0]


def generate(days: int = 90, seed: int = 7) -> None:
    _guard()
    with get_sessionmaker()() as db:
        stats = Generator(db, days, seed).run()
    print("generated", stats)


def reset() -> None:
    """Remove every DEMO commerce/CRM record from the website database (ERPNext demo data stays on the demo site)."""
    _guard()
    from sqlalchemy import String, delete, or_

    from app.models import MailMessage, OutboxEvent, WishlistItem

    with get_sessionmaker()() as db:
        demo_orders = select(Order.id).where(Order.is_demo.is_(True))
        as_text = lambda q: select(func.cast(q.subquery().c.id, String))  # noqa: E731 - outbox ids are text
        n_orders = db.scalar(select(func.count()).select_from(demo_orders.subquery()))
        db.execute(delete(Refund).where(Refund.order_id.in_(demo_orders)))
        db.execute(delete(OutboxEvent).where(OutboxEvent.aggregate_id.in_(as_text(demo_orders))))
        db.execute(delete(Order).where(Order.is_demo.is_(True)))
        demo_customers = select(CustomerAccount.id).where(CustomerAccount.is_demo.is_(True))
        db.execute(delete(OutboxEvent).where(OutboxEvent.aggregate_id.in_(as_text(demo_customers))))
        db.execute(delete(WishlistItem).where(WishlistItem.customer_id.in_(demo_customers)))
        n_cust = db.execute(delete(CustomerAccount).where(CustomerAccount.is_demo.is_(True))).rowcount
        db.execute(delete(Coupon).where(Coupon.is_demo.is_(True)))
        demo_leads = select(Lead.id).where(Lead.email.like("demo.%@example.com"))
        db.execute(delete(OutboxEvent).where(OutboxEvent.aggregate_id.in_(as_text(demo_leads))))
        db.execute(delete(Enquiry).where(Enquiry.email.like("demo.%@example.com")))
        db.execute(delete(Activity).where(Activity.lead_id.in_(demo_leads)))
        db.execute(delete(Lead).where(Lead.email.like("demo.%@example.com")))
        demo_tickets = select(Ticket.id).where(Ticket.email.like("demo.%@example.com"))
        db.execute(delete(OutboxEvent).where(OutboxEvent.aggregate_id.in_(as_text(demo_tickets))))
        db.execute(delete(Ticket).where(Ticket.email.like("demo.%@example.com")))
        db.execute(delete(Campaign).where(Campaign.utm_campaign.like("demo-%")))
        db.execute(
            delete(MailMessage).where(
                or_(MailMessage.to.like("%@example.com"), MailMessage.to.like("%@deleted.invalid"))
            )
        )
        audit.record(
            db,
            actor="cli",
            action="demo.reset",
            entity="system",
            detail={"orders": n_orders, "customers": n_cust},
        )
        db.commit()
    print(
        f"removed demo orders={n_orders} customers={n_cust} (+ coupons, enquiries, leads, tickets, campaigns, messages)"
    )
