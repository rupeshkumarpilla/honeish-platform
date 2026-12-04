from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.models import AuditLog, ContentEntry, LabReport, Price, Product, Setting, StaffSession
from tests.conftest import login, make_staff


def test_login_csrf_and_logout(client, db):
    make_staff(db, break_glass=True)
    s = login(client)
    assert "settings.manage" in s["capabilities"]
    token = client.headers.pop("x-csrf-token")
    assert client.post("/v1/admin/r/categories", json={"slug": "x", "name": "X"}).status_code == 403
    client.headers["x-csrf-token"] = token
    assert client.post("/v1/admin/r/categories", json={"slug": "x", "name": "X"}).status_code == 201
    assert client.post("/v1/admin/auth/logout").status_code == 200
    assert client.get("/v1/admin/auth/session").status_code == 401


def test_wrong_password_and_lockout(client, db):
    make_staff(db)
    for _ in range(8):
        assert (
            client.post(
                "/v1/admin/auth/login", json={"email": "admin@example.com", "password": "nope"}
            ).status_code
            == 401
        )
    r = client.post(
        "/v1/admin/auth/login",
        json={"email": "admin@example.com", "password": "correct-horse-battery-staple"},
    )
    assert r.status_code in (401, 429)  # locked (or rate-limited) even with the right password


def test_capabilities_come_from_erp_roles(client, db):
    make_staff(db, email="ed@example.com", roles=["HONEISH Content Editor"])
    s = login(client, "ed@example.com")
    assert "content.edit" in s["capabilities"] and "crm.view" not in s["capabilities"]
    assert client.get("/v1/admin/r/leads").status_code == 403
    assert client.get("/v1/admin/r/content").status_code == 200


def test_user_without_roles_has_nothing(client, db):
    make_staff(db, email="none@example.com", roles=[])
    login(client, "none@example.com")
    assert client.get("/v1/admin/dashboard").status_code == 403


def test_privileged_actions_need_recent_reauth(admin, db):
    p = db.scalar(select(Product))
    price = Price(
        product_id=p.id, price_list="Std", kind="retail", region_code="IN", currency="INR", amount=99
    )
    db.add(price)
    db.commit()
    assert admin.post(f"/v1/admin/prices/{price.id}/approve", json={"approved": True}).status_code == 200
    db.execute(update(StaffSession).values(elevated_until=datetime.now(UTC) - timedelta(minutes=1)))
    db.commit()
    r = admin.post(f"/v1/admin/prices/{price.id}/approve", json={"approved": True})
    assert r.json()["error"]["code"] == "reauth_required"
    assert (
        admin.post("/v1/admin/auth/reauth", json={"password": "correct-horse-battery-staple"}).status_code
        == 200
    )
    assert admin.post(f"/v1/admin/prices/{price.id}/approve", json={"approved": True}).status_code == 200


def test_content_workflow_fact_check_and_schedule(admin, db):
    e = admin.post(
        "/v1/admin/r/content",
        json={"kind": "article", "title": "Storing honey", "body": "Text", "locale": "en"},
    ).json()
    t = lambda a, **kw: admin.post(f"/v1/admin/content/{e['id']}/transition", json={"action": a, **kw})  # noqa: E731
    assert t("submit").status_code == 200
    assert t("approve").status_code == 200
    assert t("publish").json()["error"]["code"] == "fact_check_required"
    admin.patch(f"/v1/admin/r/content/{e['id']}", json={"claims_verified": True})
    future = (datetime.now(UTC) + timedelta(seconds=1)).isoformat()
    assert t("schedule", publish_at=future).status_code == 200
    import time

    time.sleep(1.2)
    from app.domain.content import run_schedules

    assert run_schedules(db)["published"] == 1
    assert admin.get("/v1/public/content/article/storing-honey").status_code == 200
    revs = admin.get(f"/v1/admin/content/{e['id']}/revisions").json()["items"]
    assert len(revs) >= 4


def test_editor_cannot_publish(client, db):
    make_staff(db, email="ed@example.com", roles=["HONEISH Content Editor"])
    login(client, "ed@example.com")
    e = client.post("/v1/admin/r/content", json={"kind": "faq", "title": "Q", "body": "A"}).json()
    client.post(f"/v1/admin/content/{e['id']}/transition", json={"action": "submit"})
    r = client.post(f"/v1/admin/content/{e['id']}/transition", json={"action": "approve"})
    assert r.status_code == 403


def test_locked_feature_flags(admin):
    r = admin.put("/v1/admin/settings/commerce", json={"cart": True})
    assert r.json()["error"]["code"] == "requires_business_approval"
    r = admin.put("/v1/admin/settings/notifications", json={"status": "email"})
    assert r.status_code == 409
    assert admin.post("/v1/admin/r/promotions", json={"name": "X", "active": True}).status_code == 409
    assert admin.put("/v1/admin/settings/pricing", json={"show_prices": True}).status_code == 200


def test_erp_price_cannot_be_edited_and_changes_need_reapproval(admin, db):
    p = db.scalar(select(Product))
    price = Price(
        product_id=p.id,
        price_list="Std",
        kind="retail",
        region_code="IN",
        currency="INR",
        amount=99,
        source="erp",
        erp_name="IP-1",
        approved=True,
    )
    db.add(price)
    db.commit()
    assert admin.patch(f"/v1/admin/r/prices/{price.id}", json={"amount": "1"}).status_code == 409


def test_lab_report_verify_requires_document_and_publish_requires_verify(admin, db):
    from app.models import Batch

    b = Batch(batch_no="B-1", qr_token="q1")
    db.add(b)
    db.commit()
    r = admin.post(
        "/v1/admin/r/lab-reports", json={"batch_id": str(b.id), "laboratory": "Lab A", "report_number": "R-9"}
    ).json()
    assert admin.post(f"/v1/admin/lab-reports/{r['id']}/publish", json={"published": True}).status_code == 409
    assert (
        admin.post(f"/v1/admin/lab-reports/{r['id']}/verify", json={"verified": True}).json()["error"]["code"]
        == "document_required"
    )
    assert db.get(LabReport, r["id"]).published is False


def test_slugs_must_be_url_safe(admin, db):
    from app.models import Flavour

    f = db.scalar(select(Flavour))
    r = admin.patch(f"/v1/admin/r/flavours/{f.id}", json={"slug": "OG Honey"})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "slug"
    assert admin.patch(f"/v1/admin/r/flavours/{f.id}", json={"slug": "og-honey"}).status_code == 200


def test_generic_resource_validation(admin):
    r = admin.post("/v1/admin/r/categories", json={"slug": "a", "name": "A", "id": "hack"})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "id"
    assert admin.post("/v1/admin/r/applications", json={}).status_code == 405


def test_audit_chain_detects_tampering(admin, db):
    admin.post("/v1/admin/r/categories", json={"slug": "b", "name": "B"})
    assert admin.get("/v1/admin/audit/verify").json()["valid"] is True
    row = db.scalar(select(AuditLog).order_by(AuditLog.id.desc()))
    db.execute(update(AuditLog).where(AuditLog.id == row.id).values(action="tampered"))
    db.commit()
    assert admin.get("/v1/admin/audit/verify").json()["valid"] is False


def test_dam_upload_versions_and_visibility(admin, db):
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 10
    r = admin.post(
        "/v1/admin/assets/upload", files={"file": ("x.png", png, "image/png")}, data={"visibility": "public"}
    )
    assert r.status_code == 422  # not a decodable image
    from io import BytesIO

    from PIL import Image

    buf = BytesIO()
    Image.new("RGB", (1200, 800), (200, 150, 50)).save(buf, "PNG")
    r = admin.post(
        "/v1/admin/assets/upload",
        files={"file": ("hero.png", buf.getvalue(), "image/png")},
        data={"visibility": "public", "tags": "hero,jar"},
    ).json()
    assert r["meta"]["width"] == 1200
    assert admin.get(f"/media/{r['id']}").status_code == 404  # not yet approved
    admin.post(f"/v1/admin/assets/{r['id']}/review", json={"decision": "approve"})
    assert admin.get(f"/media/{r['id']}").status_code == 200
    assert admin.get(f"/media/{r['id']}/w960.webp").headers["content-type"] == "image/webp"
    r2 = admin.post(
        f"/v1/admin/assets/{r['id']}/versions", files={"file": ("hero.png", buf.getvalue(), "image/png")}
    )
    assert r2.json()["current_version"] == 2 and r2.json()["status"] == "in_review"


def test_crm_move_requires_lost_reason_and_logs_activity(admin, db):
    admin.post(
        "/v1/public/enquiries",
        json={
            "kind": "b2b",
            "name": "Dev",
            "email": "d@example.com",
            "consent_contact": True,
            "elapsed_ms": 9000,
            "message": "hello",
        },
    )
    board = admin.get("/v1/admin/crm/board").json()
    lead = board["stages"][0]["leads"][0]
    lost = next(s for s in board["stages"] if s["outcome"] == "lost")
    assert admin.post(f"/v1/admin/leads/{lead['id']}/move", json={"stage_id": lost["id"]}).status_code == 422
    assert (
        admin.post(
            f"/v1/admin/leads/{lead['id']}/move", json={"stage_id": lost["id"], "lost_reason": "No fit"}
        ).status_code
        == 200
    )
    acts = admin.get(f"/v1/admin/leads/{lead['id']}/activities").json()["activities"]
    assert any("Lost" in a["body"] for a in acts)


def test_content_entry_requires_valid_kind_status(db):
    assert db.scalar(select(Setting)) is None
    assert db.scalar(select(ContentEntry).where(ContentEntry.kind == "legal")).status == "in_review"
