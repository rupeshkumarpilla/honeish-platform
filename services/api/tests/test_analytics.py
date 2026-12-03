"""Admin analytics: figures reconcile with the underlying orders, permissions trim sections, unavailable metrics stay null."""

import pytest
from sqlalchemy import select

from app.models import Order
from tests.conftest import login, make_staff
from tests.test_commerce import SLUG, H, catalogue, checkout, pay, shop_on  # noqa: F401 - fixtures


@pytest.fixture(autouse=True)
def _shop(shop_on):  # noqa: F811 - reuse the commerce switch
    yield


@pytest.fixture
def sales(client, db, catalogue):  # noqa: F811
    for i, qty in enumerate((1, 2)):
        client.cookies.clear()
        client.post("/v1/shop/cart/items", headers=H, json={"slug": SLUG, "quantity": qty})
        pay(client, checkout(client, email=f"an{i}@example.com"))
    client.cookies.clear()
    client.post("/v1/shop/cart/items", headers=H, json={"slug": SLUG, "quantity": 1})
    checkout(client, email="unpaid@example.com")  # unpaid: must not count as sales
    client.cookies.clear()


def test_overview_reconciles_with_orders(client, db, sales):
    make_staff(db, break_glass=True)
    login(client)
    d = client.get("/v1/admin/analytics/overview?days=7").json()
    paid = db.scalars(select(Order).where(Order.payment_status == "paid")).all()
    assert d["sales"]["current"]["orders"] == len(paid) == 2
    assert d["sales"]["current"]["gross_sales"] == float(sum(o.grand_total for o in paid))
    assert d["sales"]["current"]["net_sales"] == d["sales"]["current"]["gross_sales"]  # no refunds yet
    assert sum(p["orders"] for p in d["sales"]["series"]) == 2
    assert {r["key"] for r in d["sales"]["by_flavour"]} == {"Ginger"}
    assert d["operations"]["status"] == {"paid": 2, "pending_payment": 1}
    assert d["finance"]["profit"] is None and "profit" in d["finance"]["unavailable"]  # never estimated
    assert client.get("/v1/admin/analytics/overview?days=7").json()["cached"] is True
    att = {i["key"]: i["count"] for i in client.get("/v1/admin/analytics/attention").json()["items"]}
    assert att["payment_recon"] == 0
    assert client.get("/v1/admin/search?q=an0@").json()["items"][0]["type"] == "Order"


def test_sections_follow_capabilities(client, db, sales):
    make_staff(db, "ful@example.com", roles=["HONEISH Fulfilment"])
    login(client, "ful@example.com")
    d = client.get("/v1/admin/analytics/overview").json()
    assert "sales" in d and "inventory" in d and "finance" not in d  # finance needs bi.finance
    make_staff(db, "hr@example.com", roles=["HONEISH HR"])
    client.cookies.clear()
    login(client, "hr@example.com")
    assert client.get("/v1/admin/analytics/overview").status_code == 200
    assert "sales" in client.get("/v1/admin/analytics/overview").json()  # dashboard.view sees headline sales
    assert client.get("/v1/admin/search?q=an0").json()["items"] == []  # but no order/customer records
