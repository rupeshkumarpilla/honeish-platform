"""Public, unauthenticated API used by the website. Read endpoints only return published/approved data."""

import re
import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Header, Query, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core import audit, security
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.storage import get_storage
from app.core.util import (
    check_rate,
    get_setting,
    idempotent_response,
    now,
    reference,
    remember_response,
    spam_score,
)
from app.db.session import get_db
from app.domain import outbox
from app.domain.assets import CV_MIME, ingest
from app.models import (
    Activity,
    AnalyticsEvent,
    Application,
    Asset,
    AssetVersion,
    Batch,
    Campaign,
    Category,
    ContentEntry,
    Enquiry,
    EnquiryItem,
    JobOpening,
    Lead,
    Locale,
    Pipeline,
    PipelineStage,
    Price,
    Product,
    Redirect,
    Region,
    Subscriber,
    Ticket,
    TicketMessage,
)

router = APIRouter(prefix="/v1/public", tags=["public"])
media = APIRouter(tags=["media"])
Db = Annotated[Session, Depends(get_db)]
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = _CONTROL.sub("", value).strip()
    return value or None


# ---------------------------------------------------------------- serialisers


def asset_url(asset_id) -> str | None:
    return f"{get_settings().public_media_base_url}/{asset_id}" if asset_id else None


def product_out(
    db: Session, p: Product, locale: str, region: str | None, pricing: dict, stock: dict | None
) -> dict:
    tr = next((t for t in p.translations if t.locale == locale and t.approved), None) or next(
        (t for t in p.translations if t.locale == "en"), None
    )
    prices = []
    if pricing.get("show_prices"):
        kinds = ["retail", "wholesale"] if pricing.get("show_wholesale_publicly") else ["retail"]
        q = select(Price).where(Price.product_id == p.id, Price.approved.is_(True), Price.kind.in_(kinds))
        if region:
            q = q.where(Price.region_code == region)
        today = date.today()
        prices = [
            {
                "kind": r.kind,
                "region": r.region_code,
                "currency": r.currency,
                "amount": str(r.amount),
                "min_qty": str(r.min_qty) if r.min_qty is not None else None,
            }
            for r in db.scalars(q)
            if (not r.valid_from or r.valid_from <= today) and (not r.valid_upto or r.valid_upto >= today)
        ]
    return {
        "id": str(p.id),
        "slug": p.slug,
        "name": tr.name if tr else p.slug,
        "summary": tr.summary if tr else None,
        "story": tr.story if tr else None,
        "seo_title": tr.seo_title if tr else None,
        "seo_description": tr.seo_description if tr else None,
        "locale": tr.locale if tr else "en",
        "family": {
            "slug": p.family.slug,
            "name": p.family.name,
            "model_key": p.family.model_key,
            "format_note": p.family.format_note,
        },
        "flavour": {
            "slug": p.flavour.slug,
            "name": p.flavour.name,
            "accent": p.flavour.accent_color,
            "approved": p.flavour.approved,
        },
        "size_label": p.size_label,
        "pack_label": p.pack_label,
        "is_concept": p.is_concept,
        "model_url": asset_url(p.model_asset_id),
        "image_url": asset_url(p.hero_asset_id),
        "gallery": [asset_url(a) for a in p.gallery],
        "prices": prices,
        "availability": (stock or {}).get(p.erp_item_code) if p.erp_item_code else None,
        "display": p.display,
        "enquirable": True,
        "shop": _shop(db, p),
    }


def _shop(db: Session, p: Product) -> dict | None:
    """Purchase data for the online shop, only while commerce is enabled and the product has an approved price."""
    from app.commerce import pricing as cp
    from app.core.config import get_settings

    if not get_settings().commerce_enabled or not p.erp_item_code:
        return None
    price = cp.unit_price(db, p)
    if price is None:
        return None
    cfg = cp.config(db)
    left = cp.stock(db, p)
    state = (
        "out_of_stock"
        if left <= 0
        else "low_stock"
        if left <= int(cfg["low_stock_threshold"])
        else "in_stock"
    )
    return {
        "price": str(price),
        "currency": cfg["currency"],
        "stock": state,
        "max_qty": max(0, min(left, int(cfg["max_qty_per_line"]))),
    }


def content_out(e: ContentEntry, full: bool = False) -> dict:
    out = {
        "id": str(e.id),
        "kind": e.kind,
        "slug": e.slug,
        "locale": e.locale,
        "title": e.title,
        "excerpt": e.excerpt,
        "tags": e.tags,
        "author": e.author_name,
        "category": {"slug": e.category.slug, "name": e.category.name} if e.category else None,
        "published_at": e.published_at.isoformat() if e.published_at else None,
        "updated_at": e.updated_at.isoformat() if e.updated_at else None,
        "cover_url": asset_url(e.cover_asset_id),
        "seo": e.seo,
        "translation_key": str(e.translation_key),
    }
    if full:
        out["body"] = e.body
        out["data"] = e.data
    return out


def _visible_content():
    t = now()
    return (ContentEntry.status == "published") & (
        (ContentEntry.unpublish_at.is_(None)) | (ContentEntry.unpublish_at > t)
    )


# ---------------------------------------------------------------- site, catalogue, traceability


@router.get("/site")
def site(db: Db, region: str | None = None) -> dict:
    t = now()
    banners = []
    for c in db.scalars(select(Campaign).where(Campaign.status == "active")):
        if (
            c.banner.get("text")
            and (not c.starts_at or c.starts_at <= t)
            and (not c.ends_at or c.ends_at > t)
            and (not c.regions or (region and region in c.regions))
        ):
            banners.append(
                {
                    "id": str(c.id),
                    "text": c.banner["text"],
                    "href": c.banner.get("href"),
                    "utm_campaign": c.utm_campaign,
                }
            )
    contact = get_setting(db, "contact")
    return {
        "contact": {k: v for k, v in contact.items() if v},
        "regions": [
            {"code": r.code, "name": r.name, "currency": r.currency, "operating": r.operating}
            for r in db.scalars(select(Region).where(Region.enabled.is_(True)).order_by(Region.code))
        ],
        "locales": [
            {"code": loc.code, "name": loc.native_name, "dir": loc.direction}
            for loc in db.scalars(select(Locale).where(Locale.enabled.is_(True)).order_by(Locale.code))
        ],
        "commerce": get_setting(db, "commerce"),
        "customer_accounts": get_setting(db, "customer_accounts"),
        "banners": banners,
    }


def _stock(db: Session) -> dict | None:
    if not get_setting(db, "inventory").get("show_availability"):
        return None
    from app.models import ErpRecord

    totals: dict[str, float] = {}
    for rec in db.scalars(select(ErpRecord).where(ErpRecord.doctype == "Bin")):
        code = rec.data.get("item_code")
        totals[code] = totals.get(code, 0) + float(rec.data.get("actual_qty") or 0)
    return {k: ("in_stock" if v > 0 else "out_of_stock") for k, v in totals.items()}


def _published_products(db: Session, region: str | None):
    q = select(Product).where(Product.status == "published").order_by(Product.sort_order, Product.slug)
    return [p for p in db.scalars(q).unique() if not p.regions or (region and region in p.regions)]


@router.get("/products")
def products(
    db: Db,
    locale: str = "en",
    region: str | None = None,
    family: str | None = None,
    flavour: str | None = None,
) -> dict:
    pricing, stock = get_setting(db, "pricing"), _stock(db)
    items = [
        product_out(db, p, locale, region, pricing, stock)
        for p in _published_products(db, region)
        if (not family or p.family.slug == family) and (not flavour or p.flavour.slug == flavour)
    ]
    return {"items": items, "total": len(items)}


@router.get("/products/{slug}")
def product(slug: str, db: Db, locale: str = "en", region: str | None = None) -> dict:
    p = db.scalar(select(Product).where(Product.slug == slug, Product.status == "published"))
    if p is None or (p.regions and region not in p.regions):
        raise ApiError(404, "not_found", "Product not found.")
    out = product_out(db, p, locale, region, get_setting(db, "pricing"), _stock(db))
    siblings = [
        s
        for s in _published_products(db, region)
        if s.id != p.id and (s.flavour_id == p.flavour_id or s.family_id == p.family_id)
    ]
    out["related"] = [
        {
            "slug": s.slug,
            "flavour": s.flavour.name,
            "family": s.family.name,
            "size": s.size_label,
            "pack": s.pack_label,
        }
        for s in siblings[:8]
    ]
    out["public_batches"] = db.scalar(
        select(func.count()).select_from(Batch).where(Batch.product_id == p.id, Batch.public.is_(True))
    )
    return out


def batch_out(b: Batch, locale: str = "en") -> dict:
    tr = None
    if b.product:
        tr = next((t for t in b.product.translations if t.locale == locale), None) or next(
            iter(b.product.translations), None
        )
    return {
        "batch_no": b.batch_no,
        "product": {
            "slug": b.product.slug,
            "name": tr.name if tr else b.product.slug,
            "is_concept": b.product.is_concept,
        }
        if b.product
        else None,
        "manufactured_on": b.manufactured_on.isoformat() if b.manufactured_on else None,
        "expires_on": b.expires_on.isoformat() if b.expires_on else None,
        "note": b.public_note,
        "reports": [
            {
                "laboratory": r.laboratory,
                "report_number": r.report_number,
                "issued_on": r.issued_on.isoformat() if r.issued_on else None,
                "summary": r.summary,
                "results": r.results,
                "pdf_url": asset_url(r.file_asset_id),
            }
            for r in b.reports
            if r.published and r.verified
        ],
        "inspections": [
            {
                "type": q.inspection_type,
                "status": q.status,
                "date": q.inspected_on.isoformat() if q.inspected_on else None,
                "readings": q.readings,
            }
            for q in b.inspections
            if q.public
        ],
        "trace_path": f"/trace/{b.qr_token}",
    }


@router.get("/batches/{batch_no}")
def batch_lookup(batch_no: str, request: Request, db: Db, locale: str = "en") -> dict:
    check_rate(db, "batch_lookup", security.client_fingerprint(request), 120, 3600)
    b = db.scalar(
        select(Batch).where(func.upper(Batch.batch_no) == batch_no.strip().upper(), Batch.public.is_(True))
    )
    db.commit()
    if b is None:
        raise ApiError(404, "not_found", "No published batch matches that number.")
    return batch_out(b, locale)


@router.get("/trace/{token}")
def trace(token: str, db: Db, locale: str = "en") -> dict:
    b = db.scalar(select(Batch).where(Batch.qr_token == token, Batch.public.is_(True)))
    if b is None:
        raise ApiError(404, "not_found", "This code is not linked to a published batch.")
    return batch_out(b, locale)


@router.get("/lab-reports")
def lab_reports(db: Db, product: str | None = None) -> dict:
    q = select(Batch).where(Batch.public.is_(True)).order_by(Batch.manufactured_on.desc().nullslast())
    rows = [
        batch_out(b)
        for b in db.scalars(q).unique()
        if not product or (b.product and b.product.slug == product)
    ]
    return {"items": [r for r in rows if r["reports"] or r["inspections"]]}


# ---------------------------------------------------------------- content


@router.get("/content")
def content_list(
    db: Db,
    kind: Literal["article", "page", "faq", "legal", "landing"] = "article",
    locale: str = "en",
    category: str | None = None,
    tag: str | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    size: Annotated[int, Query(ge=1, le=50)] = 12,
) -> dict:
    stmt = select(ContentEntry).where(
        _visible_content(), ContentEntry.kind == kind, ContentEntry.locale == locale
    )
    if category:
        stmt = stmt.join(Category).where(Category.slug == category)
    if tag:
        stmt = stmt.where(ContentEntry.tags.any(tag))
    if q:
        like = f"%{q.replace('%', '').replace('_', '')}%"
        stmt = stmt.where(or_(ContentEntry.search_text.ilike(like), ContentEntry.title.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(
        stmt.order_by(ContentEntry.published_at.desc().nullslast(), ContentEntry.title)
        .offset((page - 1) * size)
        .limit(size)
    ).unique()
    return {
        "items": [content_out(e, full=(kind == "faq")) for e in rows],
        "total": total,
        "page": page,
        "size": size,
    }


@router.get("/content/{kind}/{slug}")
def content_detail(kind: str, slug: str, db: Db, locale: str = "en") -> dict:
    e = db.scalar(
        select(ContentEntry).where(
            _visible_content(),
            ContentEntry.kind == kind,
            ContentEntry.slug == slug,
            ContentEntry.locale == locale,
        )
    )
    if e is None:
        raise ApiError(404, "not_found", "Not found.")
    out = content_out(e, full=True)
    alternates = db.scalars(
        select(ContentEntry).where(_visible_content(), ContentEntry.translation_key == e.translation_key)
    )
    out["alternates"] = [{"locale": a.locale, "slug": a.slug} for a in alternates]
    if kind == "article":
        related_q = select(ContentEntry).where(
            _visible_content(),
            ContentEntry.kind == "article",
            ContentEntry.locale == locale,
            ContentEntry.id != e.id,
        )
        candidates = list(db.scalars(related_q.limit(60)).unique())
        scored = sorted(
            candidates,
            key=lambda c: (
                -(
                    len(set(c.tags) & set(e.tags)) * 2
                    + (c.category_id == e.category_id and e.category_id is not None)
                ),
                -(c.published_at.timestamp() if c.published_at else 0),
            ),
        )
        out["related"] = [content_out(c) for c in scored[:3]]
    return out


@router.get("/categories")
def categories(db: Db) -> dict:
    return {
        "items": [
            {"slug": c.slug, "name": c.name, "description": c.description}
            for c in db.scalars(select(Category).order_by(Category.name))
        ]
    }


@router.get("/jobs")
def jobs(db: Db) -> dict:
    rows = db.scalars(
        select(JobOpening).where(JobOpening.status == "open").order_by(JobOpening.created_at.desc())
    )
    return {"items": [job_out(j) for j in rows if not j.closes_on or j.closes_on >= date.today()]}


def job_out(j: JobOpening, full: bool = False) -> dict:
    out = {
        "slug": j.slug,
        "title": j.title,
        "department": j.department,
        "location": j.location,
        "employment_type": j.employment_type,
        "closes_on": j.closes_on.isoformat() if j.closes_on else None,
        "posted_at": j.created_at.isoformat() if j.created_at else None,
    }
    if full:
        out |= {"description": j.description, "requirements": j.requirements, "compensation": j.compensation}
    return out


@router.get("/jobs/{slug}")
def job(slug: str, db: Db) -> dict:
    j = db.scalar(select(JobOpening).where(JobOpening.slug == slug, JobOpening.status == "open"))
    if j is None or (j.closes_on and j.closes_on < date.today()):
        raise ApiError(404, "not_found", "This opening is not available.")
    return job_out(j, full=True)


@router.get("/sitemap")
def sitemap(db: Db) -> dict:
    content = db.scalars(
        select(ContentEntry).where(
            _visible_content(),
            ContentEntry.kind != "faq",
            ~ContentEntry.seo["noindex"].as_boolean().is_(True),
        )
    )
    return {
        "products": [
            {"slug": p.slug, "updated_at": p.updated_at.isoformat()} for p in _published_products(db, None)
        ],
        "content": [
            {"kind": e.kind, "slug": e.slug, "locale": e.locale, "updated_at": e.updated_at.isoformat()}
            for e in content
        ],
        "jobs": [{"slug": j["slug"], "updated_at": j["posted_at"]} for j in jobs(db)["items"]],
        "categories": [c["slug"] for c in categories(db)["items"]],
    }


@router.get("/redirects")
def redirects(db: Db) -> dict:
    return {
        "items": [
            {"source": r.source, "target": r.target, "permanent": r.permanent}
            for r in db.scalars(select(Redirect))
        ]
    }


# ---------------------------------------------------------------- enquiries (consolidated quotation requests)


class EnquiryItemIn(BaseModel):
    product_slug: str | None = Field(default=None, max_length=160)
    label: str | None = Field(default=None, max_length=200)
    quantity: Decimal = Field(gt=0, le=10_000_000)
    unit: Literal["units", "cases", "kg", "litres"] = "units"
    packaging_preference: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=1000)


class EnquiryIn(BaseModel):
    kind: Literal["contact", "quote", "b2b", "product"] = "contact"
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=40, pattern=r"^[0-9+()\-\s.]{6,40}$")
    company: str | None = Field(default=None, max_length=160)
    business_type: (
        Literal[
            "individual",
            "distributor",
            "retailer",
            "hospitality",
            "institution",
            "corporate_gifting",
            "importer",
            "other",
        ]
        | None
    ) = None
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    city: str | None = Field(default=None, max_length=120)
    tax_id: str | None = Field(default=None, max_length=40)
    subject: str | None = Field(default=None, max_length=200)
    message: str = Field(default="", max_length=5000)
    requirements: dict = Field(default_factory=dict)
    items: list[EnquiryItemIn] = Field(default_factory=list, max_length=50)
    consent_contact: bool
    consent_marketing: bool = False
    locale: str = Field(default="en", max_length=10)
    region: str | None = Field(default=None, max_length=10)
    source: dict = Field(default_factory=dict)
    website: str | None = Field(default=None, max_length=200)  # honeypot: humans never fill it
    elapsed_ms: int | None = Field(default=None, ge=0)

    @field_validator("requirements", "source")
    @classmethod
    def small_dict(cls, v: dict) -> dict:
        if len(str(v)) > 4000:
            raise ValueError("too large")
        return {
            str(k)[:60]: (str(val)[:500] if not isinstance(val, bool | int | float) else val)
            for k, val in list(v.items())[:30]
        }


SEGMENT_FOR = {
    "individual": "b2c",
    "distributor": "distributor",
    "retailer": "retailer",
    "hospitality": "hospitality",
    "institution": "institutional",
    "corporate_gifting": "corporate",
    "importer": "distributor",
    "other": "other",
}


@router.post("/enquiries", status_code=202)
def create_enquiry(
    body: EnquiryIn, request: Request, db: Db, idempotency_key: Annotated[str | None, Header()] = None
) -> dict:
    if (prior := idempotent_response(db, "enquiry", idempotency_key)) is not None:
        return prior
    if not body.consent_contact:
        raise ApiError(
            422,
            "validation_error",
            "Consent to be contacted is required.",
            [{"field": "consent_contact", "message": "Required"}],
        )
    if body.kind in {"quote", "b2b"} and not body.items and body.kind == "quote":
        raise ApiError(
            422,
            "validation_error",
            "Add at least one product to request a quotation.",
            [{"field": "items", "message": "Required"}],
        )
    s = get_settings()
    fp = security.client_fingerprint(request)
    check_rate(db, "enquiry", fp, s.public_rate_limit, s.public_rate_window_seconds)
    spam_cfg = get_setting(db, "spam")
    score = spam_score(
        f"{body.message} {body.subject or ''}",
        body.elapsed_ms,
        body.website,
        spam_cfg.get("min_seconds_on_form", 3),
    )
    ref = reference("HQ")
    if score >= 100:
        # Looks automated: answer exactly like a success, store nothing, record the event.
        audit.security_event(db, "spam_blocked", fingerprint=fp, detail={"score": score})
        db.commit()
        return {"reference": ref, "status": "received"}

    enquiry = Enquiry(
        reference=ref,
        kind=body.kind,
        name=clean(body.name),
        email=body.email.lower(),
        phone=clean(body.phone),
        company=clean(body.company),
        business_type=body.business_type,
        country=body.country,
        city=clean(body.city),
        tax_id=clean(body.tax_id),
        subject=clean(body.subject),
        message=clean(body.message) or "",
        requirements=body.requirements,
        consent_contact=True,
        consent_marketing=body.consent_marketing,
        source=body.source,
        locale=body.locale,
        region_code=body.region,
        fingerprint=fp,
        spam_score=score,
        status="new" if score < 50 else "review",
    )
    for it in body.items:
        prod = db.scalar(select(Product).where(Product.slug == it.product_slug)) if it.product_slug else None
        label = it.label or (
            f"{prod.flavour.name} {prod.family.name} {prod.size_label or prod.pack_label or ''}".strip()
            if prod
            else "Unlisted product"
        )
        enquiry.items.append(
            EnquiryItem(
                product_id=prod.id if prod else None,
                product_label=clean(label)[:200],
                quantity=it.quantity,
                unit=it.unit,
                packaging_preference=clean(it.packaging_preference),
                notes=clean(it.notes),
            )
        )
    db.add(enquiry)
    db.flush()

    pipeline = db.scalar(select(Pipeline).where(Pipeline.is_default.is_(True)))
    existing = db.scalar(
        select(Lead)
        .join(Lead.stage)
        .where(Lead.email == enquiry.email, PipelineStage.outcome.is_(None))
        .order_by(Lead.created_at.desc())
        .limit(1)
    )
    if existing and enquiry.status == "new":
        # Same person, open lead: attach the enquiry instead of creating a duplicate (here and in ERPNext).
        enquiry.lead_id = existing.id
        db.add(Activity(lead_id=existing.id, kind="system", body=f"New website enquiry {ref} ({body.kind})."))
        outbox.enqueue(
            db,
            "erp.lead.upsert",
            existing.id,
            {"lead_id": str(existing.id), "enquiry_id": str(enquiry.id)},
            f"lead-upsert:{existing.id}:{enquiry.id}",
        )
    elif pipeline and pipeline.stages and enquiry.status == "new":
        lead = Lead(
            title=f"{body.kind.upper()} · {enquiry.company or enquiry.name}",
            contact_name=enquiry.name,
            email=enquiry.email,
            phone=enquiry.phone,
            company=enquiry.company,
            segment=SEGMENT_FOR.get(body.business_type or "", "b2c" if body.kind == "contact" else "other"),
            country=enquiry.country,
            pipeline_id=pipeline.id,
            stage_id=pipeline.stages[0].id,
            source={"enquiry": ref, **body.source},
        )
        db.add(lead)
        db.flush()
        enquiry.lead_id = lead.id
        db.add(Activity(lead_id=lead.id, kind="system", body=f"Created from website enquiry {ref}."))
        outbox.enqueue(
            db,
            "erp.lead.upsert",
            lead.id,
            {"lead_id": str(lead.id), "enquiry_id": str(enquiry.id)},
            f"lead-upsert:{lead.id}:1",
        )
    response = {"reference": ref, "status": "received"}
    remember_response(db, "enquiry", idempotency_key, response)
    db.commit()
    return response


# ---------------------------------------------------------------- support tickets


class TicketIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=40, pattern=r"^[0-9+()\-\s.]{6,40}$")
    category: Literal["general", "product", "order", "quality", "batch", "wholesale", "privacy", "other"] = (
        "general"
    )
    subject: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=10, max_length=5000)
    batch_no: str | None = Field(default=None, max_length=140)
    consent_contact: bool
    website: str | None = None
    elapsed_ms: int | None = None


@router.post("/tickets", status_code=202)
def create_ticket(
    body: TicketIn, request: Request, db: Db, idempotency_key: Annotated[str | None, Header()] = None
) -> dict:
    if (prior := idempotent_response(db, "ticket", idempotency_key)) is not None:
        return {k: v for k, v in prior.items() if k != "tracking_code"} | {"tracking_code": None}
    if not body.consent_contact:
        raise ApiError(422, "validation_error", "Consent to be contacted is required.")
    s = get_settings()
    fp = security.client_fingerprint(request)
    check_rate(db, "ticket", fp, s.public_rate_limit, s.public_rate_window_seconds)
    score = spam_score(
        body.message, body.elapsed_ms, body.website, get_setting(db, "spam").get("min_seconds_on_form", 3)
    )
    ref, code = reference("HS"), security.new_token()[:16]
    if score >= 100:
        audit.security_event(db, "spam_blocked", fingerprint=fp, detail={"score": score})
        db.commit()
        return {"reference": ref, "tracking_code": code, "status": "open"}
    t = Ticket(
        reference=ref,
        access_hash=security.token_digest(code),
        subject=clean(body.subject),
        category=body.category,
        name=clean(body.name),
        email=body.email.lower(),
        phone=clean(body.phone),
        batch_no=clean(body.batch_no),
        fingerprint=fp,
        priority="high" if body.category in {"quality", "batch"} else "normal",
    )
    t.messages.append(
        TicketMessage(direction="inbound", body=clean(body.message), author_label=clean(body.name))
    )
    db.add(t)
    db.flush()
    outbox.enqueue(db, "erp.issue.upsert", t.id, {"ticket_id": str(t.id)}, f"issue-upsert:{t.id}:1")
    response = {"reference": ref, "tracking_code": code, "status": "open"}
    remember_response(db, "ticket", idempotency_key, {"reference": ref, "status": "open"})
    db.commit()
    return response


class TrackIn(BaseModel):
    reference: str = Field(max_length=20)
    tracking_code: str = Field(max_length=40)
    reply: str | None = Field(default=None, min_length=2, max_length=5000)


def _ticket_for(db: Session, request: Request, body: TrackIn) -> Ticket:
    check_rate(db, "ticket_track", security.client_fingerprint(request), 30, 3600)
    t = db.scalar(select(Ticket).where(Ticket.reference == body.reference.strip().upper()))
    if t is None or not security.constant_time_equal(
        t.access_hash, security.token_digest(body.tracking_code.strip())
    ):
        db.commit()
        raise ApiError(404, "not_found", "No request matches that reference and code.")
    return t


@router.post("/tickets/track")
def track_ticket(body: TrackIn, request: Request, db: Db) -> dict:
    t = _ticket_for(db, request, body)
    if body.reply:
        if t.status == "closed":
            raise ApiError(409, "closed", "This request is closed. Please open a new one.")
        t.messages.append(TicketMessage(direction="inbound", body=clean(body.reply), author_label=t.name))
        t.status = "open"
    db.commit()
    return {
        "reference": t.reference,
        "subject": t.subject,
        "status": t.status,
        "category": t.category,
        "created_at": t.created_at.isoformat(),
        "messages": [
            {
                "from": "you" if m.direction == "inbound" else "HONEISH",
                "body": m.body,
                "at": m.created_at.isoformat(),
            }
            for m in t.messages
            if m.direction != "internal"
        ],
    }


# ---------------------------------------------------------------- careers applications (multipart, CV upload)


@router.post("/applications", status_code=202)
async def apply(
    request: Request,
    db: Db,
    name: Annotated[str, Form(min_length=2, max_length=120)],
    email: Annotated[EmailStr, Form()],
    consent_processing: Annotated[bool, Form()],
    cv: Annotated[UploadFile, File()],
    opening: Annotated[str | None, Form(max_length=160)] = None,
    phone: Annotated[str | None, Form(max_length=40)] = None,
    location: Annotated[str | None, Form(max_length=160)] = None,
    links: Annotated[str | None, Form(max_length=1000)] = None,
    cover_letter: Annotated[str | None, Form(max_length=6000)] = None,
    website: Annotated[str | None, Form()] = None,
) -> dict:
    if not consent_processing:
        raise ApiError(422, "validation_error", "Consent to process your application is required.")
    s = get_settings()
    fp = security.client_fingerprint(request)
    check_rate(db, "application", fp, 5, 3600)
    ref = reference("HC")
    if website:
        audit.security_event(db, "spam_blocked", fingerprint=fp, detail={"form": "application"})
        db.commit()
        return {"reference": ref, "status": "received"}
    job = None
    if opening:
        job = db.scalar(select(JobOpening).where(JobOpening.slug == opening, JobOpening.status == "open"))
        if job is None:
            raise ApiError(404, "not_found", "This opening is no longer accepting applications.")
    asset = await ingest(
        db,
        cv,
        title=f"CV {ref}",
        visibility="private",
        tags=["cv", "personal-data"],
        max_bytes=s.max_cv_bytes,
        allowed_mime=CV_MIME,
    )
    link_list = [u.strip() for u in (links or "").split() if re.match(r"^https://[^\s]{4,290}$", u.strip())][
        :5
    ]
    db.add(
        Application(
            opening_id=job.id if job else None,
            reference=ref,
            name=clean(name),
            email=str(email).lower(),
            phone=clean(phone),
            location=clean(location),
            links=link_list,
            cover_letter=clean(cover_letter),
            cv_asset_id=asset.id,
            consent_processing=True,
            fingerprint=fp,
            retain_until=date(date.today().year + 1, date.today().month, 1),
        )
    )
    db.commit()
    return {"reference": ref, "status": "received"}


# ---------------------------------------------------------------- newsletter consent


class SubscribeIn(BaseModel):
    email: EmailStr
    consent: bool
    locale: str = "en"
    region: str | None = None


CONSENT_TEXT = "I agree to receive occasional emails from HONEISH. I can unsubscribe at any time."


@router.post("/subscribe", status_code=202)
def subscribe(body: SubscribeIn, request: Request, db: Db) -> dict:
    if not body.consent:
        raise ApiError(422, "validation_error", "Consent is required.")
    check_rate(db, "subscribe", security.client_fingerprint(request), 5, 3600)
    existing = db.scalar(select(Subscriber).where(Subscriber.email == body.email.lower()))
    if existing is None:
        token = security.new_token()
        # Stays "pending" until a confirmation channel exists (notification architecture undecided).
        db.add(
            Subscriber(
                email=body.email.lower(),
                consent_text=CONSENT_TEXT,
                locale=body.locale,
                region_code=body.region,
                unsubscribe_token_hash=security.token_digest(token),
            )
        )
    db.commit()
    return {"status": "received"}


class UnsubscribeIn(BaseModel):
    token: str = Field(min_length=10, max_length=80)


@router.post("/unsubscribe")
def unsubscribe(body: UnsubscribeIn, db: Db) -> dict:
    sub = db.scalar(
        select(Subscriber).where(Subscriber.unsubscribe_token_hash == security.token_digest(body.token))
    )
    if sub and sub.status != "unsubscribed":
        sub.status, sub.unsubscribed_at = "unsubscribed", now()
        db.commit()
    return {"status": "unsubscribed"}


# ---------------------------------------------------------------- first-party analytics + RUM


class EventIn(BaseModel):
    name: Literal[
        "pageview",
        "product_view",
        "enquiry_add",
        "enquiry_submit",
        "batch_lookup",
        "showroom_enter",
        "model_interact",
        "search",
        "web_vital",
        "outbound",
        "download",
        "empty_state_click",
    ]
    path: str = Field(max_length=300)
    referrer: str | None = Field(default=None, max_length=500)
    utm: dict = Field(default_factory=dict)
    props: dict = Field(default_factory=dict)
    locale: str | None = Field(default=None, max_length=10)


class EventsIn(BaseModel):
    events: list[EventIn] = Field(max_length=20)


@router.post("/events", status_code=204)
def events(
    body: EventsIn,
    request: Request,
    db: Db,
    dnt: Annotated[str | None, Header(alias="dnt")] = None,
    gpc: Annotated[str | None, Header(alias="sec-gpc")] = None,
) -> None:
    if dnt == "1" or gpc == "1" or not get_setting(db, "analytics").get("enabled", True):
        return None
    check_rate(db, "events", security.client_fingerprint(request), 600, 3600)
    visitor = security.visitor_hash(request, date.today().isoformat())
    ua = request.headers.get("user-agent", "").lower()
    device = "mobile" if "mobi" in ua else "tablet" if "ipad" in ua or "tablet" in ua else "desktop"
    country = (request.headers.get("cf-ipcountry") or request.headers.get("x-country") or "")[
        :2
    ].upper() or None
    for e in body.events:
        ref_host = None
        if e.referrer:
            m = re.match(r"^https?://([^/:]+)", e.referrer)
            ref_host = m.group(1)[:200] if m else None
        utm = {
            k: str(v)[:120]
            for k, v in e.utm.items()
            if k in {"source", "medium", "campaign", "term", "content"}
        }
        props = {
            str(k)[:40]: (v if isinstance(v, int | float | bool) else str(v)[:120])
            for k, v in list(e.props.items())[:12]
        }
        db.add(
            AnalyticsEvent(
                name=e.name,
                path=e.path.split("?")[0],
                visitor=visitor,
                referrer_host=ref_host,
                utm=utm,
                props=props,
                device=device,
                country=country,
                locale=e.locale,
            )
        )
    db.commit()
    return None


# ---------------------------------------------------------------- media delivery (public, approved assets only)


@media.get("/media/{asset_id}")
@media.get("/media/{asset_id}/{variant}")
def media_file(asset_id: uuid.UUID, db: Db, variant: str | None = None) -> StreamingResponse:
    a = db.get(Asset, asset_id)
    if a is None or a.visibility != "public" or a.status != "approved":
        raise ApiError(404, "not_found", "Not found.")
    v = db.scalar(
        select(AssetVersion).where(AssetVersion.asset_id == a.id, AssetVersion.version == a.current_version)
    )
    key, mime = v.storage_key, a.mime_type
    if variant:
        if variant not in v.variants:
            raise ApiError(404, "not_found", "Not found.")
        key, mime = v.variants[variant], "image/webp"
    headers = {
        "Cache-Control": "public, max-age=31536000, immutable" if variant else "public, max-age=3600",
        "ETag": f'"{v.sha256[:32]}{variant or ""}"',
        "Content-Disposition": f'inline; filename="{v.filename}"',
        "Cross-Origin-Resource-Policy": "cross-origin",
    }
    return StreamingResponse(get_storage().open(key), media_type=mime, headers=headers)
