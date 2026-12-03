"""DEMO environment helpers (development database only). Maps the website catalogue to the synthetic ERPNext
items of HONEISH DEMO COMPANY and approves their synthetic prices so the shop can be exercised end to end.
Every change is reversible with `demo-unmap`; nothing here touches real company records."""

from datetime import UTC, datetime

from sqlalchemy import select

from app.core import audit
from app.core.config import get_settings
from app.db.session import get_sessionmaker
from app.models import Price, Product, Setting

FLAVOUR = {"original": "ORG", "ginger": "GIN", "lemon": "LEM", "cinnamon": "CIN", "cardamom": "CAR"}
FORMAT = {
    "glass-jars-250-g": "JAR-250G",
    "glass-jars-500-g": "JAR-500G",
    "glass-jars-1-l": "JAR-1L",
    "honey-sticks": "STK-20",
    "portion-packs": "PCK-30",
}
PRICE_LISTS = {
    "Standard Selling": {"region": "IN", "kind": "retail"},
    "DEMO Wholesale": {"region": "IN", "kind": "wholesale"},
}


def _guard() -> None:
    s = get_settings()
    if s.env in {"staging", "production"} or "demo" not in (s.erp_site or ""):
        raise SystemExit("demo helpers only run against the demo ERPNext site in development")


def demo_code(slug: str) -> str | None:
    flavour, _, rest = slug.partition("-honey-")
    if flavour in FLAVOUR and rest in FORMAT:
        return f"DEMO-{FLAVOUR[flavour]}-{FORMAT[rest]}"
    return None


def map_catalogue() -> None:
    _guard()
    with get_sessionmaker()() as db:
        n = 0
        for p in db.scalars(select(Product)):
            code = demo_code(p.slug)
            if code and p.erp_item_code != code:
                p.erp_item_code = code
                p.display = {**(p.display or {}), "demo_mapping": True}
                n += 1
        row = db.get(Setting, "price_lists")
        if row:
            row.value = PRICE_LISTS
        else:
            db.add(Setting(key="price_lists", value=PRICE_LISTS))
        audit.record(db, actor="cli", action="demo.map_catalogue", entity="product", detail={"mapped": n})
        db.commit()
    print(f"mapped {n} products to DEMO item codes")


def approve_prices() -> None:
    _guard()
    with get_sessionmaker()() as db:
        rows = db.scalars(
            select(Price)
            .join(Product, Product.id == Price.product_id)
            .where(Product.erp_item_code.like("DEMO-%"), Price.approved.is_(False))
        ).all()
        for r in rows:
            r.approved, r.approved_at = True, datetime.now(UTC)
        audit.record(
            db, actor="cli", action="demo.approve_prices", entity="price", detail={"approved": len(rows)}
        )
        db.commit()
    print(f"approved {len(rows)} DEMO prices")


def unmap_catalogue() -> None:
    with get_sessionmaker()() as db:
        n = 0
        for p in db.scalars(select(Product).where(Product.erp_item_code.like("DEMO-%"))):
            db.query(Price).filter(Price.product_id == p.id, Price.source == "erp").delete()
            p.erp_item_code = None
            p.display = {k: v for k, v in (p.display or {}).items() if k != "demo_mapping"}
            n += 1
        audit.record(db, actor="cli", action="demo.unmap_catalogue", entity="product", detail={"unmapped": n})
        db.commit()
    print(f"unmapped {n} products")
