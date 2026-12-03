"""Operational commands.

uv run python -m app.cli seed                       # idempotent reference data + migrated drafts
uv run python -m app.cli create-admin EMAIL NAME    # break-glass administrator (password from stdin or generated)
uv run python -m app.cli set-password EMAIL         # set a staff password (stdin)
uv run python -m app.cli verify-audit               # verify the audit hash chain
"""

import argparse
import json
import secrets
import sys
from pathlib import Path

from sqlalchemy import select

from app.core import audit, security
from app.core.capabilities import HONEISH_ROLES
from app.core.config import REPO_ROOT
from app.db.session import get_sessionmaker
from app.domain.content import refresh_search_text
from app.models import (
    Category,
    ContentEntry,
    Flavour,
    Locale,
    Pipeline,
    PipelineStage,
    Product,
    ProductFamily,
    ProductTranslation,
    Region,
    RoleCapability,
    StaffUser,
)

SEED_DIR = Path(__file__).resolve().parents[1] / "seed"

FAMILIES = [
    (
        "snapcard",
        "SnapCard",
        "Single-serve honey card that breaks open at its middle, in a counter-top dispenser box of 15 × 12 g portions.",
        "snapcard",
        0,
    ),
    ("glass-jars", "Glass Jar", "Glass jar in 250 g, 500 g and 1 L sizes.", "jar", 1),
    (
        "honey-sticks",
        "Honey Sticks",
        "Cylindrical box with a removable top lid holding 20 × 8 g sticks.",
        "stick-tube",
        2,
    ),
    ("portion-packs", "Portion Packs", "Hygienic split-open box holding 30 × 8 g packs.", "portion-box", 3),
]
FLAVOURS = [
    ("original-honey", "Original", "#C99536"),
    ("ginger-honey", "Ginger", "#B96B43"),
    ("lemon-honey", "Lemon", "#D3B84F"),
    ("cinnamon-honey", "Cinnamon", "#965C47"),
    ("cardamom-honey", "Cardamom", "#7E8A5A"),
]
JAR_SIZES = [("250-g", "250 g"), ("500-g", "500 g"), ("1-l", "1 L")]
STAGES = [
    ("New", None, "Lead"),
    ("Contacted", None, "Open"),
    ("Qualified", None, "Interested"),
    ("Quotation", None, "Quotation"),
    ("Negotiation", None, "Opportunity"),
    ("Won", "won", "Converted"),
    ("Lost", "lost", "Do Not Contact"),
]
WEBSITE_FAQS = [
    (
        "do-i-need-an-account",
        "Do I need an account to enquire?",
        "No. You can browse the catalogue, request a quotation, look up a batch and contact support without creating an account.",
    ),
    (
        "how-do-i-request-a-quotation",
        "How do I request a quotation for several products?",
        "Add products to your enquiry list from any product page, set quantities and packaging preferences, then send one consolidated request from the Enquiry page. You will receive a reference number.",
    ),
    (
        "how-do-i-look-up-a-batch",
        "How do I look up a batch?",
        "Enter the batch number printed on the pack on the Lab Reports page, or scan the QR code on the batch sticker. Only batches that HONEISH has published can be found.",
    ),
    (
        "how-do-i-track-my-request",
        "How do I track a support request?",
        "When you open a support request you receive a reference and a private tracking code. Enter both on the Support page to see replies and add information.",
    ),
    (
        "are-the-3d-products-real",
        "Are the 3D products the final packaging?",
        "No. The 3D models on this website are concept presentations. Final packaging, labels and specifications may differ.",
    ),
    (
        "are-prices-shown",
        "Why are prices not shown?",
        "Prices appear only after HONEISH has approved them for your region. Until then, request a quotation.",
    ),
]


def seed() -> None:
    with get_sessionmaker()() as db:
        for code, name, native, enabled in [
            ("en", "English", "English", True),
            ("te", "Telugu", "తెలుగు", False),
            ("hi", "Hindi", "हिन्दी", False),
        ]:
            if not db.get(Locale, code):
                db.add(Locale(code=code, name=name, native_name=native, enabled=enabled))
        if not db.get(Region, "IN"):
            db.add(Region(code="IN", name="India", currency="INR", countries=["IN"], operating=False))
        if not db.get(Region, "INTL"):
            db.add(Region(code="INTL", name="International", currency="USD", countries=[], operating=False))
        for role, caps in HONEISH_ROLES.items():
            row = db.scalar(select(RoleCapability).where(RoleCapability.erp_role == role))
            if not row:
                db.add(RoleCapability(erp_role=role, capabilities=caps))
            elif role in {
                "System Manager",
                "HONEISH Administrator",
            }:  # full-access roles gain new capabilities
                row.capabilities = sorted(set(row.capabilities) | set(caps))
        if not db.scalar(select(Pipeline).where(Pipeline.is_default.is_(True))):
            p = Pipeline(name="Sales", is_default=True)
            p.stages = [
                PipelineStage(name=n, position=i, outcome=o, erp_status=s)
                for i, (n, o, s) in enumerate(STAGES)
            ]
            db.add(p)
            b2b = Pipeline(name="B2B & Wholesale")
            b2b.stages = [
                PipelineStage(name=n, position=i, outcome=o, erp_status=s)
                for i, (n, o, s) in enumerate(STAGES)
            ]
            db.add(b2b)
        fam = {}
        for slug, name, note, model, order in FAMILIES:
            fam[slug] = db.scalar(select(ProductFamily).where(ProductFamily.slug == slug)) or ProductFamily(
                slug=slug, name=name, format_note=note, model_key=model, sort_order=order
            )
            db.add(fam[slug])
        flv = {}
        for i, (slug, name, color) in enumerate(FLAVOURS):
            # match by slug, then by name: an admin may have renamed a flavour's slug
            flv[slug] = (
                db.scalar(select(Flavour).where(Flavour.slug == slug))
                or db.scalar(select(Flavour).where(Flavour.name == name))
                or Flavour(slug=slug, name=name, accent_color=color, approved=False, sort_order=i)
            )
            db.add(flv[slug])
        db.flush()
        order = 0
        for fslug, f in flv.items():
            configs = (
                [("snapcard", None, None, "15 × 12 g snap-open portions")]
                + [("glass-jars", s, label, None) for s, label in JAR_SIZES]
                + [
                    ("honey-sticks", None, None, "20 × 8 g sticks"),
                    ("portion-packs", None, None, "30 × 8 g packs"),
                ]
            )
            for family, size_id, size_label, pack in configs:
                order += 1
                slug = f"{fslug}-{family}" + (f"-{size_id}" if size_id else "")
                if db.scalar(select(Product).where(Product.slug == slug)):
                    continue
                p = Product(
                    slug=slug,
                    family_id=fam[family].id,
                    flavour_id=f.id,
                    size_label=size_label,
                    pack_label=pack,
                    status="published",
                    is_concept=True,
                    sort_order=order
                    if family != "snapcard"
                    else -100 + order,  # SnapCard leads the catalogue
                    regions=[],
                    display={},
                )
                fam_name = fam[family].name
                fmt = (
                    fam_name if family == "snapcard" else fam_name.lower()
                )  # a brand name keeps its capitals
                name = {
                    "snapcard": f"{f.name} Honey SnapCard",
                    "glass-jars": f"{f.name} Honey Glass Jar, {size_label}",
                    "honey-sticks": f"{f.name} Honey Sticks",
                    "portion-packs": f"{f.name} Honey Portion Packs",
                }[family]
                p.translations = [
                    ProductTranslation(
                        locale="en",
                        name=name,
                        approved=False,
                        summary=f"{f.name} is a proposed flavour direction presented in the {fmt} format. "
                        "Formulation, ingredients and specifications are awaiting confirmation.",
                        seo_title=f"{name} | HONEISH"[:70],
                        seo_description=f"HONEISH {f.name.lower()} honey concept in the {fmt} format"
                        + (f" ({size_label})" if size_label else f" ({pack})")
                        + ". Request a quotation or follow the collection."[:170],
                    )
                ]
                db.add(p)
        # Migrated editorial drafts (never published automatically).
        articles = json.loads((SEED_DIR / "legacy-articles.json").read_text())
        cats = {}
        for a in articles:
            cslug = a["category"].lower().replace(" ", "-")
            cats[cslug] = (
                cats.get(cslug)
                or db.scalar(select(Category).where(Category.slug == cslug))
                or Category(slug=cslug, name=a["category"])
            )
            db.add(cats[cslug])
            db.flush()
            if db.scalar(
                select(ContentEntry).where(ContentEntry.kind == "article", ContentEntry.slug == a["slug"])
            ):
                continue
            e = ContentEntry(
                kind="article",
                slug=a["slug"],
                locale="en",
                title=a["title"],
                excerpt=a["excerpt"],
                body=a["body"],
                data={"sources": a["sources"]},
                status="draft",
                category_id=cats[cslug].id,
                tags=[],
                author_name="HONEISH Editorial",
                seo={},
                fact_check_notes="Migrated draft from the previous website. Sources listed; review before publishing.",
            )
            refresh_search_text(e)
            db.add(e)
        for slug, q, a in WEBSITE_FAQS:
            if not db.scalar(
                select(ContentEntry).where(ContentEntry.kind == "faq", ContentEntry.slug == slug)
            ):
                e = ContentEntry(
                    kind="faq",
                    slug=slug,
                    locale="en",
                    title=q,
                    body=a,
                    status="published",
                    data={"topic": "Using this website"},
                    tags=["website"],
                    fact_check_notes="Describes website functionality only.",
                )
                refresh_search_text(e)
                from app.core.util import now

                e.published_at = now()
                db.add(e)
        for slug, title, path in LEGAL_DRAFTS:
            if not db.scalar(
                select(ContentEntry).where(ContentEntry.kind == "legal", ContentEntry.slug == slug)
            ):
                body = (SEED_DIR / "legal" / path).read_text() if (SEED_DIR / "legal" / path).exists() else ""
                e = ContentEntry(
                    kind="legal",
                    slug=slug,
                    locale="en",
                    title=title,
                    body=body,
                    status="in_review",
                    seo={"noindex": False},
                    fact_check_notes="DRAFT prepared for professional legal review. Not reviewed. "
                    "Placeholders in [brackets] need business details.",
                )
                refresh_search_text(e)
                db.add(e)
        audit.record(db, actor="cli", action="system.seed", entity="system")
        db.commit()
    print("seed complete")


LEGAL_DRAFTS = [
    ("privacy-policy", "Privacy Notice", "privacy-policy.md"),
    ("terms-of-use", "Terms of Use", "terms-of-use.md"),
    ("cookie-notice", "Cookie and Analytics Notice", "cookie-notice.md"),
    ("grievance-redressal", "Grievance Redressal", "grievance-redressal.md"),
    ("disclaimer", "Product Information Disclaimer", "disclaimer.md"),
]


def _read_password(generate: bool, label: str) -> str:
    if generate:
        pw = secrets.token_urlsafe(18)
        target = REPO_ROOT / "data" / "secrets" / f"{label}.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.touch(mode=0o600, exist_ok=True)
        target.write_text(pw + "\n")
        target.chmod(0o600)
        print(f"generated password written to {target} (mode 600)")
        return pw
    pw = sys.stdin.readline().strip()
    if len(pw) < security.MIN_PASSWORD_LENGTH:
        raise SystemExit(f"password must be at least {security.MIN_PASSWORD_LENGTH} characters")
    return pw


def create_admin(email: str, name: str, generate: bool) -> None:
    with get_sessionmaker()() as db:
        if db.scalar(select(StaffUser).where(StaffUser.email == email.lower())):
            raise SystemExit("a staff user with that email already exists")
        user = StaffUser(
            email=email.lower(),
            full_name=name,
            is_break_glass=True,
            is_active=True,
            password_hash=security.hash_password(_read_password(generate, "break-glass-admin")),
        )
        db.add(user)
        db.flush()
        audit.record(
            db,
            actor="cli",
            action="staff.create_break_glass",
            entity="staff_user",
            entity_id=user.id,
            severity="high",
        )
        db.commit()
    print("break-glass administrator created; enrol MFA after first sign-in")


def set_password(email: str, generate: bool) -> None:
    with get_sessionmaker()() as db:
        user = db.scalar(select(StaffUser).where(StaffUser.email == email.lower()))
        if user is None:
            raise SystemExit("no such staff user (users appear after the ERPNext role sync)")
        user.password_hash = security.hash_password(_read_password(generate, f"staff-{user.id}"))
        user.failed_logins, user.locked_until = 0, None
        audit.record(
            db,
            actor="cli",
            action="staff.set_password",
            entity="staff_user",
            entity_id=user.id,
            severity="notice",
        )
        db.commit()
    print("password set")


def purge_test_data() -> None:
    """Removes records created by automated tests (e2e-*/honeish-test-* addresses at example.com) and their queued
    ERPNext events. Never touches other records."""
    from sqlalchemy import delete, or_

    from app.models import Enquiry, Lead, OutboxEvent, Subscriber, Ticket

    pattern = or_(Enquiry.email.like("e2e-%@example.com"), Enquiry.email.like("honeish-test%@example.com"))
    with get_sessionmaker()() as db:
        leads = {e.lead_id for e in db.scalars(select(Enquiry).where(pattern)) if e.lead_id}
        tickets = [
            t.id
            for t in db.scalars(
                select(Ticket).where(
                    or_(
                        Ticket.email.like("e2e-%@example.com"), Ticket.email.like("honeish-test%@example.com")
                    )
                )
            )
        ]
        ids = [str(x) for x in [*leads, *tickets]]
        n_out = (
            db.execute(delete(OutboxEvent).where(OutboxEvent.aggregate_id.in_(ids))).rowcount if ids else 0
        )
        n_enq = db.execute(delete(Enquiry).where(pattern)).rowcount
        n_lead = db.execute(delete(Lead).where(Lead.id.in_(leads))).rowcount if leads else 0
        n_t = db.execute(delete(Ticket).where(Ticket.id.in_(tickets))).rowcount if tickets else 0
        db.execute(delete(Subscriber).where(Subscriber.email.like("e2e-%@example.com")))
        from app.models import ContentEntry

        db.execute(delete(ContentEntry).where(ContentEntry.title.like("E2E draft %")))
        audit.record(
            db,
            actor="cli",
            action="system.purge_test_data",
            entity="system",
            detail={"enquiries": n_enq, "leads": n_lead, "tickets": n_t, "outbox": n_out},
        )
        db.commit()
    print(f"purged enquiries={n_enq} leads={n_lead} tickets={n_t} outbox={n_out}")


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed")
    ca = sub.add_parser("create-admin")
    ca.add_argument("email")
    ca.add_argument("name")
    ca.add_argument("--generate", action="store_true")
    sp = sub.add_parser("set-password")
    sp.add_argument("email")
    sp.add_argument("--generate", action="store_true")
    sub.add_parser("verify-audit")
    sub.add_parser("purge-test-data")
    for c in ("demo-map", "demo-approve-prices", "demo-unmap", "demo-reset"):
        sub.add_parser(c)
    dg = sub.add_parser("demo-generate")
    dg.add_argument("--days", type=int, default=90)
    dg.add_argument("--seed", type=int, default=7)
    a = p.parse_args()
    if a.cmd == "seed":
        seed()
    elif a.cmd == "create-admin":
        create_admin(a.email, a.name, a.generate)
    elif a.cmd == "set-password":
        set_password(a.email, a.generate)
    elif a.cmd == "purge-test-data":
        purge_test_data()
    elif a.cmd in {"demo-generate", "demo-reset"}:
        from app import demo_generate

        demo_generate.generate(a.days, a.seed) if a.cmd == "demo-generate" else demo_generate.reset()
    elif a.cmd.startswith("demo-"):
        from app import demo

        {
            "demo-map": demo.map_catalogue,
            "demo-approve-prices": demo.approve_prices,
            "demo-unmap": demo.unmap_catalogue,
        }[a.cmd]()
    elif a.cmd == "verify-audit":
        with get_sessionmaker()() as db:
            print(audit.verify_chain(db))


if __name__ == "__main__":
    main()
