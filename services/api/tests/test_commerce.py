"""Commerce: accounts, cart, checkout idempotency, payments (exactly-once webhooks), order state machine, refunds,
coupons, stock, permissions and privacy. Uses the simulated provider; nothing leaves the test database."""

import re
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select, update

from app.commerce.payments import SimulatedProvider
from app.models import (
    Coupon,
    CustomerAccount,
    ErpRecord,
    MailMessage,
    Order,
    OutboxEvent,
    Payment,
    Price,
    Product,
    Refund,
    StaffSession,
)
from tests.conftest import login, make_staff

H = {"x-honeish-shop": "1"}
ADDR = {
    "name": "DEMO Test",
    "phone": "+91 0000 000001",
    "line1": "DEMO 1 Test Lane",
    "city": "Bengaluru",
    "state": "Karnataka",
    "postal_code": "560001",
}
SLUG = "ginger-honey-glass-jars-500-g"


@pytest.fixture(autouse=True)
def shop_on(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("HONEISH_COMMERCE_ENABLED", "true")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def catalogue(db):
    """Map two products to items with an approved price and ERPNext stock."""
    out = {}
    for slug, code, price, qty in (
        (SLUG, "T-GIN-500", "449.00", 50),
        ("original-honey-honey-sticks", "T-ORG-STK", "299.00", 3),
    ):
        p = db.scalar(select(Product).where(Product.slug == slug))
        p.erp_item_code = code
        db.add(
            Price(
                product_id=p.id,
                price_list="Standard Selling",
                kind="retail",
                region_code="IN",
                currency="INR",
                amount=Decimal(price),
                approved=True,
                source="manual",
            )
        )
        db.add(
            Price(
                product_id=p.id,
                price_list="Wholesale",
                kind="wholesale",
                region_code="IN",
                currency="INR",
                amount=Decimal(price) * Decimal("0.8"),
                approved=True,
                source="manual",
            )
        )
        db.add(
            ErpRecord(
                doctype="Bin",
                name=f"bin-{code}",
                data={"item_code": code, "actual_qty": qty, "reserved_qty": 0},
            )
        )
        out[slug] = p
    db.commit()
    return out


def mailbox_token(db, email: str, template: str) -> str:
    body = db.scalar(
        select(MailMessage.body)
        .where(MailMessage.to == email, MailMessage.template == template)
        .order_by(MailMessage.created_at.desc())
    )
    return re.search(r"token=([A-Za-z0-9_\-]+)", body).group(1)


def signed_in(client, db, email="buyer@example.com", password="long-enough-password"):
    assert (
        client.post(
            "/v1/shop/auth/register",
            headers=H,
            json={"email": email, "password": password, "name": "Buyer", "accept_terms": True},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/v1/shop/auth/verify", headers=H, json={"token": mailbox_token(db, email, "verify_email")}
        ).status_code
        == 200
    )
    r = client.post("/v1/shop/auth/login", headers=H, json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def checkout(client, key=None, total=None, **extra):
    cart = client.get("/v1/shop/cart").json()
    body = {"address": ADDR, "accept_terms": True, "expected_total": total or cart["total"], **extra}
    return client.post(
        "/v1/shop/checkout", headers={**H, "Idempotency-Key": key or uuid.uuid4().hex}, json=body
    )


def pay(client, r, outcome="captured"):
    ref = r.json()["payment"]["redirect"].rsplit("/", 1)[1]
    return client.post(f"/v1/shop/pay/simulated/{ref}", headers=H, json={"outcome": outcome})


def topics(db, order_number):
    o = db.scalar(select(Order).where(Order.number == order_number))
    return sorted(db.scalars(select(OutboxEvent.topic).where(OutboxEvent.aggregate_id == str(o.id))))


# ---------------------------------------------------------------- accounts


def test_register_verify_login_and_unverified_block(client, db, catalogue):
    client.post(
        "/v1/shop/auth/register",
        headers=H,
        json={
            "email": "a@example.com",
            "password": "long-enough-password",
            "name": "Ann",
            "accept_terms": True,
        },
    )
    r = client.post(
        "/v1/shop/auth/login", headers=H, json={"email": "a@example.com", "password": "long-enough-password"}
    )
    assert r.status_code == 403 and r.json()["error"]["code"] == "unverified"
    assert (
        db.scalar(select(MailMessage.status).where(MailMessage.to == "a@example.com")) == "suppressed"
    )  # demo domain
    me = signed_in(client, db, "b@example.com")
    assert me["verified"] and client.get("/v1/shop/me").json()["email"] == "b@example.com"
    # a verify token works once
    tok = mailbox_token(db, "b@example.com", "verify_email")
    assert client.post("/v1/shop/auth/verify", headers=H, json={"token": tok}).status_code == 400


def test_duplicate_registration_does_not_reveal_accounts(client, db):
    body = {
        "email": "dup@example.com",
        "password": "long-enough-password",
        "name": "Dee",
        "accept_terms": True,
    }
    a = client.post("/v1/shop/auth/register", headers=H, json=body)
    b = client.post("/v1/shop/auth/register", headers=H, json=body)
    assert a.json() == b.json() == {"status": "check_email"}
    assert (
        db.scalar(
            select(func.count())
            .select_from(CustomerAccount)
            .where(CustomerAccount.email == "dup@example.com")
        )
        == 1
    )


def test_password_reset(client, db):
    signed_in(client, db, "r@example.com")
    client.post("/v1/shop/auth/logout", headers=H)
    assert client.post("/v1/shop/auth/forgot", headers=H, json={"email": "r@example.com"}).status_code == 202
    tok = mailbox_token(db, "r@example.com", "password_reset")
    assert (
        client.post(
            "/v1/shop/auth/reset", headers=H, json={"token": tok, "password": "brand-new-password"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/v1/shop/auth/login",
            headers=H,
            json={"email": "r@example.com", "password": "brand-new-password"},
        ).status_code
        == 200
    )


def test_shop_writes_require_custom_header(client, catalogue):
    assert client.post("/v1/shop/cart/items", json={"slug": SLUG, "quantity": 1}).status_code == 403


# ---------------------------------------------------------------- checkout + payments


def test_full_paid_order_flow(client, db, catalogue):
    signed_in(client, db)
    client.post("/v1/shop/cart/items", headers=H, json={"slug": SLUG, "quantity": 2})
    cart = client.get("/v1/shop/cart").json()
    assert (
        cart["subtotal"] == "898.00"
        and cart["shipping"] == "60.00"
        and cart["tax"] == "44.90"
        and cart["total"] == "1002.90"
    )
    r = checkout(client)
    assert r.status_code == 200, r.text
    number = r.json()["number"]
    assert pay(client, r).json()["status"] == "paid"
    o = client.get(f"/v1/shop/orders/{number}").json()
    assert o["payment_status"] == "paid" and [t["kind"] for t in o["timeline"]][:2] == ["placed", "mark_paid"]
    assert topics(db, number) == ["erp.order.paid", "erp.order.submit"]
    assert client.get("/v1/shop/cart").json()["count"] == 0  # cart converted


def test_checkout_is_idempotent_and_checks_total(client, db, catalogue):
    client.post("/v1/shop/cart/items", headers=H, json={"slug": SLUG, "quantity": 1})
    assert checkout(client, total="1.00", email="g@example.com").json()["error"]["code"] == "price_changed"
    a = checkout(client, key="same-key-123", email="g@example.com")
    b = client.post(
        "/v1/shop/checkout",
        headers={**H, "Idempotency-Key": "same-key-123"},
        json={"address": ADDR, "accept_terms": True, "expected_total": "0", "email": "g@example.com"},
    )
    assert a.json()["number"] == b.json()["number"]
    assert db.scalar(select(func.count()).select_from(Order)) == 1
    assert checkout(client, key="missing-header-x").status_code in (409, 422)  # cart already converted


def test_webhook_exactly_once_and_signature(client, db, catalogue):
    client.post("/v1/shop/cart/items", headers=H, json={"slug": SLUG, "quantity": 1})
    r = checkout(client, email="w@example.com")
    pay_row = db.scalar(select(Payment))
    sim = SimulatedProvider()
    raw, sig = sim.event(pay_row, "captured")
    hdr = {"x-simulated-signature": sig, "content-type": "application/json"}
    assert client.post("/v1/payments/webhook/simulated", content=raw, headers=hdr).status_code == 200
    assert (
        client.post("/v1/payments/webhook/simulated", content=raw, headers=hdr).status_code == 200
    )  # replay
    assert (
        client.post(
            "/v1/payments/webhook/simulated", content=raw, headers={**hdr, "x-simulated-signature": "0" * 64}
        ).status_code
        == 401
    )
    db.expire_all()
    o = db.scalar(select(Order).where(Order.number == r.json()["number"]))
    assert o.status == "paid" and topics(db, o.number).count("erp.order.paid") == 1
    assert (
        db.scalar(
            select(func.count()).select_from(MailMessage).where(MailMessage.template == "order_confirmation")
        )
        == 1
    )


def test_failed_payment_then_retry(client, db, catalogue):
    client.post("/v1/shop/cart/items", headers=H, json={"slug": SLUG, "quantity": 1})
    r = checkout(client, email="f@example.com")
    number, access = r.json()["number"], r.json()["access"]
    assert pay(client, r, "failed").json()["status"] == "pending_payment"
    retry = client.post(f"/v1/shop/orders/{number}/retry-payment?access={access}", headers=H).json()
    ref = retry["payment"]["redirect"].rsplit("/", 1)[1]
    assert (
        client.post(f"/v1/shop/pay/simulated/{ref}", headers=H, json={"outcome": "captured"}).json()["status"]
        == "paid"
    )
    assert client.get(f"/v1/shop/orders/{number}?access=wrong-token-value").status_code == 404


def test_capture_after_cancel_is_refunded(client, db, catalogue):
    client.post("/v1/shop/cart/items", headers=H, json={"slug": SLUG, "quantity": 1})
    r = checkout(client, email="c@example.com")
    number, access = r.json()["number"], r.json()["access"]
    assert (
        client.post(f"/v1/shop/orders/{number}/cancel?access={access}", headers=H).json()["status"]
        == "cancelled"
    )
    pay(client, r, "captured")
    db.expire_all()
    o = db.scalar(select(Order).where(Order.number == number))
    assert o.status == "cancelled" and o.payment_status == "refunded" and o.refunded_total == o.grand_total


# ---------------------------------------------------------------- state machine, refunds, permissions


@pytest.fixture
def paid_order(client, db, catalogue):
    client.post("/v1/shop/cart/items", headers=H, json={"slug": SLUG, "quantity": 1})
    r = checkout(client, email="p@example.com")
    pay(client, r)
    client.cookies.clear()
    return r.json()["number"]


def test_admin_fulfilment_and_invalid_transition(client, db, paid_order):
    make_staff(db, break_glass=True)
    login(client)
    assert client.post(f"/v1/admin/orders/{paid_order}/action", json={"action": "deliver"}).status_code == 409
    assert (
        client.post(f"/v1/admin/orders/{paid_order}/action", json={"action": "ship"}).status_code == 422
    )  # carrier required
    d = client.post(
        f"/v1/admin/orders/{paid_order}/action",
        json={"action": "ship", "carrier": "DEMO", "tracking_number": "TRK12345"},
    ).json()
    assert d["status"] == "shipped" and d["shipments"][0]["tracking_number"] == "TRK12345"
    stale = client.post(f"/v1/admin/orders/{paid_order}/action", json={"action": "deliver", "version": 1})
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "stale"
    assert (
        client.post(f"/v1/admin/orders/{paid_order}/action", json={"action": "deliver"}).json()["status"]
        == "delivered"
    )


def test_refunds_need_permission_reauth_and_are_idempotent(client, db, paid_order):
    make_staff(db, "ops@example.com", roles=["HONEISH Fulfilment"])
    login(client, "ops@example.com")
    assert client.get("/v1/admin/orders").status_code == 200
    assert (
        client.post(
            f"/v1/admin/orders/{paid_order}/refund",
            headers={"Idempotency-Key": "rf-000001"},
            json={"amount": "10.00", "reason": "test"},
        ).status_code
        == 403
    )
    client.cookies.clear()
    make_staff(db, break_glass=True)
    login(client)
    db.execute(update(StaffSession).values(elevated_until=datetime.now(UTC) - timedelta(minutes=1)))
    db.commit()
    r = client.post(
        f"/v1/admin/orders/{paid_order}/refund",
        headers={"Idempotency-Key": "rf-000002"},
        json={"amount": "10.00", "reason": "test"},
    )
    assert r.status_code == 403 and r.json()["error"]["code"] == "reauth_required"
    client.post("/v1/admin/auth/reauth", json={"password": "correct-horse-battery-staple"})
    for _ in range(2):
        r = client.post(
            f"/v1/admin/orders/{paid_order}/refund",
            headers={"Idempotency-Key": "rf-000002"},
            json={"amount": "10.00", "reason": "test"},
        )
        assert r.status_code == 200, r.text
    assert db.scalar(select(func.count()).select_from(Refund)) == 1
    assert r.json()["payment_status"] == "partially_refunded"
    too_much = client.post(
        f"/v1/admin/orders/{paid_order}/refund",
        headers={"Idempotency-Key": "rf-000003"},
        json={"amount": "99999.00", "reason": "x"},
    )
    assert too_much.status_code == 422


def test_customer_cannot_see_others_orders(client, db, paid_order):
    signed_in(client, db, "other@example.com")
    assert client.get(f"/v1/shop/orders/{paid_order}").status_code == 404
    assert client.get("/v1/shop/orders").json()["items"] == []


# ---------------------------------------------------------------- coupons + stock


def test_coupons(client, db, catalogue):
    now = datetime.now(UTC)
    db.add_all(
        [
            Coupon(
                code="TEN", kind="percent", value=Decimal(10), active=True, per_customer_limit=1, used_count=0
            ),
            Coupon(
                code="OLD",
                kind="percent",
                value=Decimal(10),
                active=True,
                ends_at=now - timedelta(days=1),
                used_count=0,
            ),
            Coupon(
                code="TRADE",
                kind="percent",
                value=Decimal(5),
                active=True,
                customer_kind="wholesale",
                used_count=0,
            ),
            Coupon(
                code="SHIPFREE",
                kind="free_shipping",
                value=Decimal(0),
                active=True,
                min_subtotal=Decimal(400),
                used_count=0,
            ),
        ]
    )
    db.commit()
    signed_in(client, db)
    client.post("/v1/shop/cart/items", headers=H, json={"slug": SLUG, "quantity": 1})
    assert client.post("/v1/shop/cart/coupon", headers=H, json={"code": "old"}).json()["coupon_error"]
    assert client.post("/v1/shop/cart/coupon", headers=H, json={"code": "trade"}).json()["coupon_error"]
    c = client.post("/v1/shop/cart/coupon", headers=H, json={"code": "shipfree"}).json()
    assert c["shipping"] == "0.00" and c["coupon"] == "SHIPFREE"
    c = client.post("/v1/shop/cart/coupon", headers=H, json={"code": "ten"}).json()
    assert c["discount"] == "44.90" and c["tax"] == "20.21"
    pay(client, checkout(client))
    assert db.scalar(select(Coupon.used_count).where(Coupon.code == "TEN")) == 1
    client.post("/v1/shop/cart/items", headers=H, json={"slug": SLUG, "quantity": 1})
    assert (
        "already used"
        in client.post("/v1/shop/cart/coupon", headers=H, json={"code": "ten"}).json()["coupon_error"]
    )


def test_stock_limits_cart_and_checkout(client, db, catalogue):
    r = client.post(
        "/v1/shop/cart/items", headers=H, json={"slug": "original-honey-honey-sticks", "quantity": 5}
    ).json()
    assert r["ok"] is False and "Only 3 available." in r["items"][0]["problems"]
    assert checkout(client, email="s@example.com").json()["error"]["code"] == "cart_changed"
    item = r["items"][0]["id"]
    client.patch(f"/v1/shop/cart/items/{item}", headers=H, json={"quantity": 3})
    assert checkout(client, email="s@example.com").status_code == 200
    # the open web order holds the stock until ERPNext reserves it
    client.cookies.clear()
    r = client.post(
        "/v1/shop/cart/items", headers=H, json={"slug": "original-honey-honey-sticks", "quantity": 1}
    ).json()
    assert r["ok"] is False


# ---------------------------------------------------------------- privacy


def test_account_deletion_anonymises_orders(client, db, catalogue):
    signed_in(client, db, "gone@example.com")
    client.post("/v1/shop/cart/items", headers=H, json={"slug": SLUG, "quantity": 1})
    number = checkout(client).json()["number"]
    assert client.post("/v1/shop/me/delete", headers=H, json={}).status_code == 200
    db.expire_all()
    o = db.scalar(select(Order).where(Order.number == number))
    assert o.email.endswith("@deleted.invalid") and o.phone is None and "name" not in o.shipping_address
    assert o.shipping_address["postal_code"] == "560001"  # place of supply kept for tax records
    assert client.get("/v1/shop/me").status_code == 401


def test_session_is_200_for_guests_and_returns_the_customer(client, db):
    assert client.get("/v1/shop/session").json() == {"customer": None}
    assert client.get("/v1/shop/me").status_code == 401  # protected endpoint unchanged
    signed_in(client, db, "sess@example.com")
    assert client.get("/v1/shop/session").json()["customer"]["email"] == "sess@example.com"
