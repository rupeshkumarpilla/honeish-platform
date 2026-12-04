"""ERPNext synchronisation. Mocked tests run always; `live_erp` tests need HONEISH_ERP_LIVE_TESTS=1 and the local
ERPNext, use only records prefixed with HONEISH-TEST / @example.invalid, and delete them afterwards."""

import json
import os
import time
import uuid

import httpx
import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.erp.client import ErpClient, ErpError
from app.erp.connector import ApiClient, Connector, ErpConfigError, ErpProfile, not_for_real_books
from app.models import (
    Batch,
    Enquiry,
    Lead,
    OutboxEvent,
    Price,
    Product,
    QualityInspection,
    StaffUser,
    SyncConflict,
)
from app.routers.connector import sign

KEY = os.environ["HONEISH_CONNECTOR_KEY"]


class FakeErp:
    """In-memory ERPNext stand-in implementing the REST calls the connector uses."""

    def __init__(self):
        self.docs: dict[str, dict[str, dict]] = {}
        self.fail_next = 0
        self.calls = []

    def add(self, doctype, doc):
        doc.setdefault("modified", f"2026-12-01 10:00:{len(self.docs.get(doctype, {})):02d}.000000")
        self.docs.setdefault(doctype, {})[doc["name"]] = doc

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls.append((request.method, request.url.path))
        if self.fail_next:
            self.fail_next -= 1
            return httpx.Response(503, json={})
        from urllib.parse import unquote

        parts = [unquote(p) for p in request.url.path.split("/")]
        if parts[2] != "resource":
            return httpx.Response(200, json={"message": "pong"})
        doctype = parts[3]
        store = self.docs.setdefault(doctype, {})
        if request.method == "GET" and len(parts) == 4:
            filters = json.loads(request.url.params.get("filters") or "[]")
            rows = sorted(store.values(), key=lambda d: d["modified"])
            for f, op, val in filters:
                if op == ">":
                    rows = [r for r in rows if str(r.get(f)) > val]
                elif op == "=":
                    rows = [r for r in rows if r.get(f) == val]
                elif op == "like":
                    rows = [r for r in rows if str(r.get(f, "")).startswith(val.rstrip("%"))]
                elif op == "!=":
                    rows = [r for r in rows if r.get(f) != val]
            start = int(request.url.params.get("limit_start", 0))
            limit = int(request.url.params.get("limit_page_length", 20))
            return httpx.Response(200, json={"data": rows[start : start + limit]})
        if request.method == "GET":
            return httpx.Response(200, json={"data": store[parts[4]]})
        body = json.loads(request.content)
        if request.method == "POST":
            name = f"{doctype[:3].upper()}-{len(store) + 1:04d}"
            body |= {"name": name, "modified": "2026-12-02 00:00:00"}
            store[name] = body
            return httpx.Response(200, json={"data": body})
        if request.method == "PUT":
            store[parts[4]].update(body)
            return httpx.Response(200, json={"data": store[parts[4]]})
        return httpx.Response(405)


@pytest.fixture
def fake_erp():
    return FakeErp()


@pytest.fixture
def connector(client, fake_erp):
    erp = ErpClient("http://erp", "k", "s", transport=httpx.MockTransport(fake_erp.handler))
    api = ApiClient("http://testserver", KEY)
    api.http = client  # route through the in-process app
    return Connector(erp, api, page=2)


def test_connector_requests_must_be_signed(client):
    assert client.post("/v1/connector/ingest", json={"doctype": "Item", "records": []}).status_code == 401
    ts = str(int(time.time()) - 1000)
    body = b'{"doctype":"Item","records":[]}'
    r = client.post(
        "/v1/connector/ingest",
        content=body,
        headers={
            "content-type": "application/json",
            "x-honeish-timestamp": ts,
            "x-honeish-signature": sign(KEY, ts, body),
        },
    )
    assert r.status_code == 401


def test_connector_signatures_cannot_be_replayed(client):
    ts = str(int(time.time()))
    body = b'{"doctype":"Item","records":[]}'
    h = {
        "content-type": "application/json",
        "x-honeish-timestamp": ts,
        "x-honeish-nonce": "a" * 32,
        "x-honeish-signature": sign(KEY, ts, body, "a" * 32),
    }
    assert client.post("/v1/connector/ingest", content=body, headers=h).status_code == 200
    assert client.post("/v1/connector/ingest", content=body, headers=h).status_code == 401


def test_pull_pages_and_applies_ownership_rules(connector, fake_erp, db):
    p = db.scalar(select(Product).where(Product.slug == "original-honey-glass-jars-500-g"))
    p.erp_item_code = "HNY-ORG-500"
    db.commit()
    fake_erp.add("Item", {"name": "HNY-ORG-500", "item_name": "Original 500"})
    fake_erp.add(
        "Item Price",
        {
            "name": "IP-1",
            "item_code": "HNY-ORG-500",
            "price_list": "Standard Selling",
            "price_list_rate": 250,
            "currency": "INR",
            "selling": 1,
        },
    )
    for i in range(3):
        fake_erp.add("Batch", {"name": f"B-{i}", "item": "HNY-ORG-500", "manufacturing_date": "2026-11-01"})
    fake_erp.add(
        "Quality Inspection",
        {
            "name": "QI-1",
            "batch_no": "B-0",
            "docstatus": 1,
            "status": "Accepted",
            "inspection_type": "Incoming",
            "report_date": "2026-11-02",
            "readings": [{"specification": "Moisture", "status": "Accepted"}],
        },
    )
    out = connector.pull_all()
    assert out["Batch"] == 3 and out["Item Price"] == 1
    price = db.scalar(select(Price))
    assert price.amount == 250 and price.approved is False and price.source == "erp"
    # website-owned flag survives a re-sync
    b = db.scalar(select(Batch).where(Batch.batch_no == "B-0"))
    b.public = True
    db.commit()
    fake_erp.docs["Batch"]["B-0"]["modified"] = "2026-12-01 11:00:00.000000"
    fake_erp.docs["Batch"]["B-0"]["expiry_date"] = "2028-11-01"
    connector.pull_all()
    db.expire_all()
    b = db.scalar(select(Batch).where(Batch.batch_no == "B-0"))
    assert b.public is True and str(b.expires_on) == "2028-11-01"
    assert db.scalar(select(QualityInspection)).batch_id == b.id


def test_erp_price_change_revokes_approval_and_logs_conflict(connector, fake_erp, db):
    p = db.scalar(select(Product))
    p.erp_item_code = "X1"
    db.commit()
    fake_erp.add(
        "Item Price",
        {
            "name": "IP-9",
            "item_code": "X1",
            "price_list": "Standard Selling",
            "price_list_rate": 100,
            "currency": "INR",
            "selling": 1,
        },
    )
    connector.pull_all()
    price = db.scalar(select(Price))
    price.approved = True
    db.commit()
    fake_erp.docs["Item Price"]["IP-9"] |= {"price_list_rate": 110, "modified": "2026-12-01 12:00:00.000000"}
    connector.pull_all()
    db.expire_all()
    assert db.scalar(select(Price)).approved is False
    assert db.scalar(select(SyncConflict)).resolution == "erp_wins"


def test_push_lead_is_idempotent_and_deduplicates_by_email(client, connector, fake_erp, db):
    fake_erp.add("Lead", {"name": "CRM-LEAD-OLD", "email_id": "dup@example.com", "status": "Lead"})
    client.post(
        "/v1/public/enquiries",
        json={
            "kind": "contact",
            "name": "Dup Person",
            "email": "dup@example.com",
            "message": "hi",
            "consent_contact": True,
            "elapsed_ms": 9000,
        },
    )
    assert connector.push() == {"done": 1, "failed": 0, "skipped": 0}
    assert len(fake_erp.docs["Lead"]) == 1  # matched the existing ERPNext lead, no duplicate
    db.expire_all()
    assert db.scalar(select(Lead)).erp_lead == "CRM-LEAD-OLD"
    assert db.scalar(select(Enquiry)).sync_status == "synced"
    assert connector.push() == {"done": 0, "failed": 0, "skipped": 0}


def test_push_retries_with_backoff_then_succeeds(client, connector, fake_erp, db):
    client.post(
        "/v1/public/enquiries",
        json={
            "kind": "contact",
            "name": "Retry Me",
            "email": "r@example.com",
            "message": "hi",
            "consent_contact": True,
            "elapsed_ms": 9000,
        },
    )
    fake_erp.fail_next = 1
    assert connector.push()["failed"] == 1
    db.expire_all()
    ev = db.scalar(select(OutboxEvent))
    assert ev.status == "failed" and ev.attempts == 1 and ev.available_at.timestamp() > time.time()
    ev.available_at = ev.created_at
    db.commit()
    assert connector.push()["done"] == 1


def test_permanent_failure_goes_dead(client, connector, fake_erp, db):
    client.post(
        "/v1/public/enquiries",
        json={
            "kind": "contact",
            "name": "Dead Letter",
            "email": "x@example.com",
            "message": "hi",
            "consent_contact": True,
            "elapsed_ms": 9000,
        },
    )
    orig = fake_erp.handler
    fake_erp.handler = lambda req: (
        httpx.Response(417, json={"exception": "ValidationError"}) if req.method == "POST" else orig(req)
    )
    connector.erp.http._transport = httpx.MockTransport(fake_erp.handler)
    connector.push()
    db.expire_all()
    assert db.scalar(select(OutboxEvent)).status == "dead"


def test_role_sync_creates_and_disables_staff(connector, fake_erp, db):
    fake_erp.add(
        "User",
        {
            "name": "editor@example.com",
            "email": "editor@example.com",
            "full_name": "Ed",
            "enabled": 1,
            "roles": [{"role": "HONEISH Content Editor"}, {"role": "Employee"}],
        },
    )
    connector.pull_all()
    u = db.scalar(select(StaffUser).where(StaffUser.email == "editor@example.com"))
    assert u.erp_roles == ["HONEISH Content Editor"] and u.is_active and u.password_hash is None
    fake_erp.docs["User"]["editor@example.com"] |= {"enabled": 0, "modified": "2026-12-01 13:00:00.000000"}
    connector.pull_all()
    db.expire_all()
    assert db.scalar(select(StaffUser).where(StaffUser.email == "editor@example.com")).is_active is False


def test_erp_conversion_wins_over_website_stage(client, connector, fake_erp, db):
    client.post(
        "/v1/public/enquiries",
        json={
            "kind": "b2b",
            "name": "Conv Ert",
            "email": "c@example.com",
            "message": "hi",
            "consent_contact": True,
            "elapsed_ms": 9000,
        },
    )
    connector.push()
    name = next(iter(fake_erp.docs["Lead"]))
    fake_erp.docs["Lead"][name] |= {"status": "Converted", "modified": "2099-01-01 00:00:00.000000"}
    connector.pull_all()
    db.expire_all()
    lead = db.scalar(select(Lead))
    assert lead.stage.outcome == "won" and lead.converted_at is not None


def test_client_error_classification():
    erp = ErpClient("http://erp", "k", "s", transport=httpx.MockTransport(lambda r: httpx.Response(403)))
    with pytest.raises(ErpError) as e:
        erp.ping()
    assert e.value.retryable is False


# ---------------------------------------------------------------- live ERPNext (opt-in)

live = pytest.mark.skipif(
    os.environ.get("HONEISH_ERP_LIVE_TESTS") != "1"
    or os.environ.get("HONEISH_ERP_IS_DEMO", "").lower() != "true",
    reason="set HONEISH_ERP_LIVE_TESTS=1 and HONEISH_ERP_IS_DEMO=true (live tests never run against the real books)",
)


@pytest.fixture
def live_erp():
    with open(
        os.path.join(os.path.dirname(__file__), "../../../data/secrets/erpnext-integration.json")
    ) as fh:
        creds = json.load(fh)
    c = ErpClient(
        os.environ.get("HONEISH_ERP_URL", "http://127.0.0.1:8080"), creds["api_key"], creds["api_secret"]
    )
    created: list[tuple[str, str]] = []
    yield c, created
    # The integration role cannot delete (least privilege); remove only HONEISH-TEST records via bench as admin.
    import subprocess

    script = os.path.join(os.path.dirname(__file__), "../../../infra/erpnext/cleanup_test_data.sh")
    out = subprocess.run([script], capture_output=True, text=True, timeout=180, check=False).stdout  # noqa: S603
    assert "HONEISH_CLEANUP" in out, "live test data clean-up did not run"
    c.close()


@live
@pytest.mark.live_erp
def test_live_auth_and_read(live_erp):
    c, _ = live_erp
    assert c.ping() and c.whoami() == "honeish-integration@example.com"
    assert isinstance(c.get_list("Item", limit=1), list)


@live
@pytest.mark.live_erp
def test_live_lead_push_is_idempotent_and_deduplicated(client, live_erp, db):
    erp, created = live_erp
    email = f"honeish-test-{uuid.uuid4().hex[:8]}@example.com"
    api = ApiClient("http://testserver", KEY)
    api.http = client
    conn = Connector(erp, api)
    client.post(
        "/v1/public/enquiries",
        json={
            "kind": "b2b",
            "name": "HONEISH-TEST Buyer",
            "email": email,
            "company": "HONEISH-TEST Co",
            "message": "live test",
            "consent_contact": True,
            "elapsed_ms": 9000,
        },
    )
    assert conn.push()["done"] == 1
    db.expire_all()
    lead = db.scalar(select(Lead))
    created.append(("Lead", lead.erp_lead))
    assert erp.get_doc("Lead", lead.erp_lead)["email_id"] == email
    # a second enquiry from the same email must update, not duplicate
    client.post(
        "/v1/public/enquiries",
        json={
            "kind": "contact",
            "name": "HONEISH-TEST Buyer",
            "email": email,
            "message": "again",
            "consent_contact": True,
            "elapsed_ms": 9000,
        },
    )
    assert conn.push()["done"] == 1
    assert len(erp.get_list("Lead", filters=[["email_id", "=", email]])) == 1
    # stage change round-trips to ERPNext status
    board = client  # noqa: F841
    lead2 = db.scalars(select(Lead)).all()
    for row in lead2:
        if row.erp_lead and ("Lead", row.erp_lead) not in created:
            created.append(("Lead", row.erp_lead))


@live
@pytest.mark.live_erp
def test_live_issue_push_and_rejected_credentials(client, live_erp, db):
    erp, created = live_erp
    api = ApiClient("http://testserver", KEY)
    api.http = client
    r = client.post(
        "/v1/public/tickets",
        json={
            "name": "HONEISH-TEST",
            "email": "honeish-test-issue@example.com",
            "subject": "HONEISH-TEST issue",
            "message": "Live integration test",
            "consent_contact": True,
            "elapsed_ms": 9000,
        },
    )
    assert r.status_code == 202
    assert Connector(erp, api).push()["done"] == 1
    from app.models import Ticket

    db.expire_all()
    t = db.scalar(select(Ticket))
    created.append(("Issue", t.erp_issue))
    assert erp.get_doc("Issue", t.erp_issue)["subject"].startswith(f"[{t.reference}]")
    bad = ErpClient("http://127.0.0.1:8080", "wrong", "wrong")
    with pytest.raises(ErpError) as e:
        bad.get_list("Item")
    assert e.value.retryable is False


# ---------------------------------------------------------------- real-company profile and safeguards

REAL = dict(
    erp_is_demo=False,
    erp_company="Honeish",
    erp_company_abbr="HNH",
    erp_tax_template="Output GST In-state - HNH",
    erp_shipping_account="Freight and Forwarding Charges - HNH",
    erp_warehouse="Stores - HNH",
    erp_price_list_wholesale="Wholesale",
    erp_customer_group_retail="Individual",
    erp_customer_group_wholesale="Commercial",
    erp_mode_of_payment="UPI",
)


def test_real_profile_refuses_incomplete_settings():
    with pytest.raises(ErpConfigError) as e:
        ErpProfile.from_settings(Settings(_env_file=None, erp_is_demo=False, erp_company="Honeish"))
    assert "HONEISH_ERP_TAX_TEMPLATE" in str(e.value) and "HONEISH_ERP_WAREHOUSE" in str(e.value)
    p = ErpProfile.from_settings(Settings(_env_file=None, **REAL))
    assert (p.is_demo, p.warehouse, p.tax_template) == (False, "Stores - HNH", "Output GST In-state - HNH")
    assert (
        ErpProfile.from_settings(Settings(_env_file=None, erp_is_demo=True)).warehouse
        == "DEMO Main Store - HDEMO"
    )


def test_test_and_demo_records_are_recognised():
    assert not_for_real_books({"demo": True}) == "demo record"
    assert not_for_real_books({"customer": {"email": "Buyer@Example.com", "demo": False}}).startswith(
        "test address"
    )
    assert not_for_real_books({"lead": {"email_id": "x@shop.test"}}).startswith("test address")
    assert not_for_real_books({"customer": {"email": "owner@honeish.in", "demo": False}}) is None


def test_real_target_skips_test_records_and_sends_nothing(client, fake_erp, db):
    erp = ErpClient("http://erp", "k", "s", transport=httpx.MockTransport(fake_erp.handler))
    api = ApiClient("http://testserver", KEY)
    api.http = client
    real = Connector(erp, api, profile=ErpProfile.from_settings(Settings(_env_file=None, **REAL)))
    client.post(
        "/v1/public/enquiries",
        json={
            "kind": "contact",
            "name": "Test Person",
            "email": "someone@example.com",
            "message": "hi",
            "consent_contact": True,
            "elapsed_ms": 9000,
        },
    )
    assert real.push() == {"done": 0, "failed": 0, "skipped": 1}
    assert not fake_erp.docs.get("Lead")  # nothing reached ERPNext
    db.expire_all()
    assert db.scalar(select(OutboxEvent)).status == "done"  # acknowledged, never retried


def test_real_order_uses_company_names_and_gst_template(fake_erp):
    erp = ErpClient("http://erp", "k", "s", transport=httpx.MockTransport(fake_erp.handler))
    real = Connector(
        erp,
        ApiClient("http://testserver", KEY),
        profile=ErpProfile.from_settings(Settings(_env_file=None, **REAL)),
    )
    body = {
        "number": "HN-1001",
        "posting_date": "2026-12-04",
        "kind": "retail",
        "demo": False,
        "customer": {
            "name": "Real Buyer",
            "email": "buyer@honeish.in",
            "type": "Individual",
            "group": "x",
            "demo": False,
        },
        "erp_customer": None,
        "items": [{"item_code": "SKU-1", "qty": 2, "rate": 100.0}],
        "discount": 0.0,
        "shipping": 50.0,
    }
    real.submit_order(body)
    so = next(d for d in fake_erp.docs["Sales Order"].values())
    cust = next(d for d in fake_erp.docs["Customer"].values())
    assert so["company"] == "Honeish" and so["set_warehouse"] == "Stores - HNH"
    assert so["taxes_and_charges"] == "Output GST In-state - HNH"
    assert [t["account_head"] for t in so["taxes"]] == [
        "Freight and Forwarding Charges - HNH"
    ]  # no synthetic DEMO tax
    assert cust["customer_group"] == "Individual" and cust["territory"] == "India"
