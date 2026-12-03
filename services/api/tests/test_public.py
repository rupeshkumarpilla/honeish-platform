from datetime import date

from sqlalchemy import select

from app.models import (
    Asset,
    AssetVersion,
    Batch,
    Enquiry,
    LabReport,
    Lead,
    OutboxEvent,
    Price,
    Product,
    SecurityEvent,
    Ticket,
)

ENQ = {
    "kind": "quote",
    "name": "Asha Rao",
    "email": "asha@example.com",
    "company": "Cafe Test",
    "business_type": "hospitality",
    "country": "IN",
    "message": "Please quote.",
    "consent_contact": True,
    "items": [
        {
            "product_slug": "ginger-honey-portion-packs",
            "quantity": 40,
            "unit": "cases",
            "packaging_preference": "30 x 8 g",
        }
    ],
    "elapsed_ms": 9000,
}


def test_health(client):
    assert client.get("/v1/health/live").json()["status"] == "ok"
    assert client.get("/v1/health/ready").json()["status"] == "ready"


def test_catalogue_is_concept_and_has_no_unapproved_prices(client, db):
    r = client.get("/v1/public/products").json()
    assert r["total"] == 30  # 5 flavours x (SnapCard, 3 jar sizes, sticks, portion packs)
    assert all(p["is_concept"] and p["prices"] == [] for p in r["items"])
    assert all(not p["flavour"]["approved"] for p in r["items"])


def test_only_approved_prices_are_public(client, db):
    p = db.scalar(select(Product).where(Product.slug == "original-honey-glass-jars-500-g"))
    db.add_all(
        [
            Price(
                product_id=p.id,
                price_list="Std",
                kind="retail",
                region_code="IN",
                currency="INR",
                amount=100,
                approved=False,
            ),
            Price(
                product_id=p.id,
                price_list="Std",
                kind="retail",
                region_code="IN",
                currency="INR",
                amount=120,
                approved=True,
            ),
            Price(
                product_id=p.id,
                price_list="WS",
                kind="wholesale",
                region_code="IN",
                currency="INR",
                amount=80,
                approved=True,
            ),
        ]
    )
    db.commit()
    url = "/v1/public/products/original-honey-glass-jars-500-g?region=IN"
    assert client.get(url).json()["prices"] == []  # show_prices is off by default
    from app.models import Setting

    db.merge(Setting(key="pricing", value={"show_prices": True, "show_wholesale_publicly": False}))
    db.commit()
    prices = client.get(url).json()["prices"]
    assert [x["amount"] for x in prices] == ["120.00"]


def test_consolidated_enquiry_creates_lead_and_outbox_idempotently(client, db):
    h = {"Idempotency-Key": "abc12345-key"}
    r1 = client.post("/v1/public/enquiries", json=ENQ, headers=h)
    r2 = client.post("/v1/public/enquiries", json=ENQ, headers=h)
    assert r1.status_code == 202 and r1.json() == r2.json()
    enquiries = db.scalars(select(Enquiry)).all()
    assert len(enquiries) == 1 and enquiries[0].items[0].quantity == 40
    lead = db.scalar(select(Lead))
    assert lead.segment == "hospitality" and lead.stage.name == "New"
    assert db.scalar(select(OutboxEvent)).topic == "erp.lead.upsert"


def test_enquiry_requires_consent_and_items_for_quote(client):
    assert client.post("/v1/public/enquiries", json={**ENQ, "consent_contact": False}).status_code == 422
    assert client.post("/v1/public/enquiries", json={**ENQ, "items": []}).status_code == 422


def test_honeypot_is_silently_dropped(client, db):
    r = client.post("/v1/public/enquiries", json={**ENQ, "website": "http://spam"})
    assert r.status_code == 202
    assert db.scalar(select(Enquiry)) is None
    assert db.scalar(select(SecurityEvent)).kind == "spam_blocked"


def test_rate_limit(client):
    codes = [
        client.post("/v1/public/enquiries", json={**ENQ, "email": f"a{i}@example.com"}).status_code
        for i in range(10)
    ]
    assert codes.count(202) == 8 and codes[-1] == 429


def test_json_only_and_body_limits(client):
    assert (
        client.post(
            "/v1/public/enquiries", data="x=1", headers={"content-type": "application/x-www-form-urlencoded"}
        ).status_code
        == 415
    )
    assert (
        client.post(
            "/v1/public/enquiries",
            content=b"{" + b" " * 70000 + b"}",
            headers={"content-type": "application/json"},
        ).status_code
        == 413
    )


def test_ticket_tracking_requires_code(client, db):
    r = client.post(
        "/v1/public/tickets",
        json={
            "name": "Ravi",
            "email": "r@example.com",
            "subject": "Batch question",
            "message": "Where is my batch report?",
            "category": "batch",
            "consent_contact": True,
            "elapsed_ms": 9000,
        },
    ).json()
    ok = client.post(
        "/v1/public/tickets/track",
        json={"reference": r["reference"], "tracking_code": r["tracking_code"], "reply": "More details here"},
    )
    assert ok.status_code == 200 and len(ok.json()["messages"]) == 2
    bad = client.post(
        "/v1/public/tickets/track", json={"reference": r["reference"], "tracking_code": "wrong-code-x"}
    )
    assert bad.status_code == 404
    assert db.scalar(select(Ticket)).priority == "high"


def test_batch_visibility_and_report_gate(client, db):
    b = Batch(batch_no="HB-001", qr_token="tok123", public=False, manufactured_on=date(2026, 11, 1))
    db.add(b)
    db.flush()
    db.add(LabReport(batch_id=b.id, laboratory="Lab", report_number="R1", verified=False, published=False))
    db.commit()
    assert client.get("/v1/public/batches/HB-001").status_code == 404
    b.public = True
    db.commit()
    body = client.get("/v1/public/batches/hb-001").json()
    assert body["reports"] == []  # unverified reports never show
    assert client.get("/v1/public/trace/tok123").json()["batch_no"] == "HB-001"


def test_report_cannot_be_published_unverified_db_constraint(db):
    import pytest
    from sqlalchemy.exc import IntegrityError

    b = Batch(batch_no="HB-2", qr_token="t2")
    db.add(b)
    db.flush()
    db.add(LabReport(batch_id=b.id, laboratory="L", report_number="R", verified=False, published=True))
    with pytest.raises(IntegrityError):
        db.commit()


def test_private_assets_are_never_served_publicly(client, db):
    a = Asset(
        title="cv",
        kind="pdf",
        mime_type="application/pdf",
        visibility="private",
        status="approved",
        tags=["personal-data"],
    )
    db.add(a)
    db.flush()
    db.add(
        AssetVersion(
            asset_id=a.id,
            version=1,
            storage_key="private/x.pdf",
            filename="x.pdf",
            size_bytes=1,
            sha256="0" * 64,
        )
    )
    db.commit()
    assert client.get(f"/media/{a.id}").status_code == 404


def test_application_upload_sniffs_type(client, db):
    form = {"name": "Meera", "email": "m@example.com", "consent_processing": "true"}
    bad = client.post(
        "/v1/public/applications",
        data=form,
        files={"cv": ("cv.pdf", b"MZ\x90\x00 not a pdf", "application/pdf")},
    )
    assert bad.status_code == 415
    good = client.post(
        "/v1/public/applications",
        data=form,
        files={"cv": ("cv.pdf", b"%PDF-1.7\n%test\n", "application/pdf")},
    )
    assert good.status_code == 202
    a = db.scalar(select(Asset))
    assert a.visibility == "private" and "personal-data" in a.tags


def test_analytics_respects_gpc(client, db):
    from app.models import AnalyticsEvent

    ev = {"events": [{"name": "pageview", "path": "/en?x=secret"}]}
    assert client.post("/v1/public/events", json=ev, headers={"sec-gpc": "1"}).status_code == 204
    assert db.scalar(select(AnalyticsEvent)) is None
    client.post("/v1/public/events", json=ev)
    assert db.scalar(select(AnalyticsEvent)).path == "/en"


def test_security_headers(client):
    r = client.get("/v1/public/site")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"
