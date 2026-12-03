"""Generic, capability-checked CRUD for website-owned records. Every write is validated against the column type,
restricted to an allow-list of editable fields, and written to the audit trail. ERP-owned fields are read-only."""

import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy import ARRAY, Boolean, Date, DateTime, Integer, Numeric, String, Text, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from app.auth import Staff, current_staff
from app.core import audit
from app.core.errors import ApiError
from app.core.util import get_setting, slugify
from app.db.session import get_db
from app.domain.content import refresh_search_text, save_revision
from app.models import (
    Application,
    Asset,
    AssetFolder,
    Batch,
    Campaign,
    Category,
    ContentEntry,
    Coupon,
    Enquiry,
    Flavour,
    JobOpening,
    LabReport,
    Lead,
    Locale,
    LoyaltyRule,
    LoyaltyTier,
    Pipeline,
    Price,
    Product,
    ProductFamily,
    ProductTranslation,
    Promotion,
    Redirect,
    Region,
    RoleCapability,
    Segment,
    Subscriber,
    Ticket,
)

Db = Annotated[Session, Depends(get_db)]


@dataclass
class Resource:
    model: type
    read: str
    write: str | None
    editable: tuple[str, ...]
    search: tuple[str, ...] = ()
    filters: tuple[str, ...] = ()
    order: str = "created_at"
    hidden: tuple[str, ...] = ()
    create: bool = True
    delete: bool = False
    before_save: Callable[[Session, Any, dict, Staff, bool], None] | None = None
    extra: Callable[[Any], dict] | None = field(default=None)


def _content_before(db: Session, obj: ContentEntry, data: dict, staff: Staff, creating: bool) -> None:
    if (
        not creating
        and obj.status in {"published", "scheduled", "approved"}
        and set(data) - {"tags", "seo", "claims_verified", "fact_check_notes"}
    ):
        if not staff.can("content.publish"):
            raise ApiError(409, "locked", "Approved or published content can only be edited by a publisher.")
        obj.status = "draft" if obj.status == "approved" else obj.status
    if "claims_verified" in data and data["claims_verified"] and not staff.can("content.publish"):
        raise ApiError(403, "forbidden", "Only publishers can confirm the fact check.")
    if creating and not data.get("slug"):
        obj.slug = slugify(data.get("title", "entry"))


def _content_after(db: Session, obj: ContentEntry, staff: Staff) -> None:
    refresh_search_text(obj)
    obj.version = (obj.version or 0) + 1
    db.flush()
    save_revision(db, obj, staff, note="edit")


def _promotion_before(db: Session, obj: Promotion, data: dict, staff: Staff, creating: bool) -> None:
    if data.get("active") and not get_setting(db, "promotions").get("enabled"):
        raise ApiError(409, "inactive_feature", "Promotions are disabled until the business approves them.")


def _loyalty_before(db: Session, obj, data: dict, staff: Staff, creating: bool) -> None:
    if data.get("active") and not get_setting(db, "loyalty").get("enabled"):
        raise ApiError(409, "inactive_feature", "The loyalty programme is disabled until it is approved.")


def _job_before(db: Session, obj: JobOpening, data: dict, staff: Staff, creating: bool) -> None:
    if creating and not data.get("slug"):
        obj.slug = slugify(data.get("title", "opening"))
    if data.get("status") == "open":
        obj.approved_by = staff.id


def _price_before(db: Session, obj: Price, data: dict, staff: Staff, creating: bool) -> None:
    if obj.source == "erp" and not creating and set(data) - {"valid_from", "valid_upto"}:
        raise ApiError(409, "erp_owned", "This price comes from ERPNext. Change it there; approve it here.")
    if creating:
        obj.source = "manual"
    obj.approved, obj.approved_by, obj.approved_at = False, None, None  # every change needs fresh approval


def _lab_before(db: Session, obj: LabReport, data: dict, staff: Staff, creating: bool) -> None:
    if not creating and obj.verified and set(data) - {"summary"}:
        obj.verified = obj.published = False  # material edits withdraw verification and publication


def _product_before(db: Session, obj: Product, data: dict, staff: Staff, creating: bool) -> None:
    if creating and not data.get("slug"):
        raise ApiError(422, "validation_error", "Slug is required.")


def _coupon_before(db: Session, obj, data: dict, staff: Staff, creating: bool) -> None:
    if "code" in data:
        obj.code = str(data["code"]).strip().upper()
    kind, value = data.get("kind", obj.kind), data.get("value", obj.value)
    if kind == "percent" and value is not None and not (0 < float(value) <= 90):
        raise ApiError(422, "validation_error", "A percentage coupon must be between 1 and 90%.")


def _staff_extra(obj) -> dict:
    return {}


RESOURCES: dict[str, Resource] = {
    "coupons": Resource(
        Coupon,
        "coupons.manage",
        "coupons.manage",
        (
            "code",
            "description",
            "kind",
            "value",
            "min_subtotal",
            "max_uses",
            "per_customer_limit",
            "customer_kind",
            "starts_at",
            "ends_at",
            "active",
        ),
        search=("code", "description"),
        filters=("active", "kind", "is_demo"),
        before_save=_coupon_before,
    ),
    "products": Resource(
        Product,
        "products.edit",
        "products.edit",
        (
            "slug",
            "family_id",
            "flavour_id",
            "size_label",
            "pack_label",
            "erp_item_code",
            "status",
            "is_concept",
            "sort_order",
            "model_asset_id",
            "hero_asset_id",
            "gallery",
            "regions",
            "display",
        ),
        search=("slug", "erp_item_code"),
        filters=("status", "family_id", "flavour_id"),
        order="sort_order",
        before_save=_product_before,
    ),
    "product-translations": Resource(
        ProductTranslation,
        "products.edit",
        "products.edit",
        ("product_id", "locale", "name", "summary", "story", "seo_title", "seo_description", "approved"),
        search=("name",),
        filters=("product_id", "locale"),
        delete=True,
    ),
    "families": Resource(
        ProductFamily,
        "products.edit",
        "products.edit",
        ("slug", "name", "format_note", "sort_order", "model_key"),
        order="sort_order",
    ),
    "flavours": Resource(
        Flavour,
        "products.edit",
        "products.edit",
        ("slug", "name", "accent_color", "approved", "sort_order"),
        order="sort_order",
    ),
    "prices": Resource(
        Price,
        "products.edit",
        "products.edit",
        (
            "product_id",
            "price_list",
            "kind",
            "region_code",
            "currency",
            "amount",
            "min_qty",
            "valid_from",
            "valid_upto",
        ),
        filters=("product_id", "approved", "kind", "region_code"),
        before_save=_price_before,
        delete=True,
    ),
    "batches": Resource(
        Batch,
        "quality.manage",
        "quality.manage",
        ("product_id", "public", "public_note"),
        search=("batch_no", "erp_item_code"),
        filters=("public", "product_id"),
        create=False,
    ),
    "lab-reports": Resource(
        LabReport,
        "quality.manage",
        "quality.manage",
        ("batch_id", "laboratory", "report_number", "issued_on", "file_asset_id", "results", "summary"),
        search=("laboratory", "report_number"),
        filters=("batch_id", "verified", "published"),
        before_save=_lab_before,
    ),
    "content": Resource(
        ContentEntry,
        "content.edit",
        "content.edit",
        (
            "kind",
            "slug",
            "locale",
            "translation_key",
            "title",
            "excerpt",
            "body",
            "data",
            "publish_at",
            "unpublish_at",
            "category_id",
            "tags",
            "cover_asset_id",
            "author_name",
            "seo",
            "regions",
            "claims_verified",
            "fact_check_notes",
        ),
        search=("title", "slug"),
        filters=("kind", "status", "locale", "category_id"),
        order="updated_at",
        hidden=("search_text",),
        before_save=_content_before,
    ),
    "categories": Resource(
        Category,
        "content.edit",
        "content.publish",
        ("slug", "name", "description"),
        order="name",
        delete=True,
    ),
    "redirects": Resource(
        Redirect,
        "seo.manage",
        "seo.manage",
        ("source", "target", "permanent"),
        search=("source", "target"),
        delete=True,
    ),
    "jobs": Resource(
        JobOpening,
        "careers.manage",
        "careers.manage",
        (
            "slug",
            "title",
            "department",
            "location",
            "employment_type",
            "description",
            "requirements",
            "compensation",
            "status",
            "closes_on",
        ),
        search=("title",),
        filters=("status",),
        before_save=_job_before,
    ),
    "applications": Resource(
        Application,
        "careers.manage",
        "careers.manage",
        ("status", "rating", "notes"),
        search=("name", "email", "reference"),
        filters=("status", "opening_id"),
        create=False,
        hidden=("fingerprint",),
    ),
    "enquiries": Resource(
        Enquiry,
        "crm.view",
        "crm.manage",
        ("status",),
        search=("reference", "name", "email", "company"),
        filters=("kind", "status", "sync_status"),
        create=False,
        hidden=("fingerprint",),
    ),
    "leads": Resource(
        Lead,
        "crm.view",
        "crm.manage",
        (
            "title",
            "contact_name",
            "email",
            "phone",
            "company",
            "segment",
            "country",
            "pipeline_id",
            "stage_id",
            "owner_id",
            "estimated_value",
            "currency",
            "next_follow_up_at",
            "lost_reason",
        ),
        search=("title", "contact_name", "email", "company"),
        filters=("pipeline_id", "stage_id", "owner_id", "segment"),
        order="updated_at",
    ),
    "pipelines": Resource(Pipeline, "crm.view", "settings.manage", ("name", "is_default")),
    "tickets": Resource(
        Ticket,
        "support.manage",
        "support.manage",
        ("status", "priority", "category", "assigned_to"),
        search=("reference", "subject", "email", "name"),
        filters=("status", "priority", "assigned_to"),
        create=False,
        hidden=("access_hash", "fingerprint"),
        order="updated_at",
    ),
    "assets": Resource(
        Asset,
        "assets.manage",
        "assets.manage",
        ("title", "folder_id", "tags", "meta", "is_concept", "visibility"),
        search=("title",),
        filters=("kind", "status", "folder_id", "visibility"),
        create=False,
        order="updated_at",
    ),
    "folders": Resource(
        AssetFolder,
        "assets.manage",
        "assets.manage",
        ("name", "parent_id", "private"),
        order="name",
        delete=True,
    ),
    "campaigns": Resource(
        Campaign,
        "marketing.manage",
        "marketing.manage",
        (
            "name",
            "status",
            "channel",
            "segment_id",
            "regions",
            "starts_at",
            "ends_at",
            "utm_campaign",
            "landing_slug",
            "banner",
            "email",
            "budget",
            "automation",
        ),
        search=("name", "utm_campaign"),
        filters=("status", "channel"),
    ),
    "segments": Resource(
        Segment, "marketing.manage", "marketing.manage", ("name", "source", "rules"), delete=True
    ),
    "subscribers": Resource(
        Subscriber,
        "marketing.manage",
        "marketing.manage",
        ("name", "attributes"),
        search=("email",),
        filters=("status",),
        create=False,
        hidden=("unsubscribe_token_hash",),
    ),
    "promotions": Resource(
        Promotion,
        "marketing.manage",
        "marketing.manage",
        ("code", "name", "rules", "active"),
        before_save=_promotion_before,
    ),
    "loyalty-tiers": Resource(
        LoyaltyTier, "marketing.manage", "marketing.manage", ("name", "min_points", "benefits")
    ),
    "loyalty-rules": Resource(
        LoyaltyRule,
        "marketing.manage",
        "marketing.manage",
        ("name", "kind", "config", "active"),
        before_save=_loyalty_before,
    ),
    "regions": Resource(
        Region,
        "settings.manage",
        "settings.manage",
        (
            "code",
            "name",
            "currency",
            "default_locale",
            "countries",
            "enabled",
            "commercial_policy",
            "operating",
        ),
        order="code",
    ),
    "locales": Resource(
        Locale,
        "settings.manage",
        "settings.manage",
        ("code", "name", "native_name", "enabled", "direction"),
        order="code",
    ),
    "role-capabilities": Resource(
        RoleCapability,
        "settings.manage",
        "settings.manage",
        ("erp_role", "capabilities", "description"),
        order="erp_role",
        delete=True,
    ),
}

router = APIRouter(prefix="/v1/admin/r", tags=["admin-resources"])


def _get_res(name: str) -> Resource:
    res = RESOURCES.get(name)
    if res is None:
        raise ApiError(404, "not_found", "Unknown resource.")
    return res


def _pk(model):
    return list(model.__table__.primary_key.columns)[0]


def serialize(obj, hidden: tuple[str, ...] = ()) -> dict:
    out = {}
    for col in obj.__table__.columns:
        if col.key in hidden:
            continue
        v = getattr(obj, col.key)
        if isinstance(v, uuid.UUID):
            v = str(v)
        elif isinstance(v, datetime | date):
            v = v.isoformat()
        elif isinstance(v, Decimal):
            v = str(v)
        out[col.key] = v
    return out


def coerce(col, value):
    if value is None or value == "":
        if not col.nullable and not isinstance(col.type, ARRAY | JSONB):
            raise ValueError("required")
        return (
            []
            if isinstance(col.type, ARRAY)
            else ({} if isinstance(col.type, JSONB) and not col.nullable else None)
        )
    t = col.type
    try:
        if isinstance(t, Boolean):
            if not isinstance(value, bool):
                raise ValueError("must be true or false")
            return value
        if isinstance(t, Integer):
            return int(value)
        if isinstance(t, Numeric):
            return Decimal(str(value))
        if isinstance(t, DateTime):
            return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if isinstance(t, Date):
            return date.fromisoformat(str(value)[:10])
        if isinstance(t, ARRAY):
            if not isinstance(value, list) or len(value) > 200:
                raise ValueError("must be a list")
            return [str(x).strip()[:300] for x in value if str(x).strip()]
        if isinstance(t, JSONB):
            if not isinstance(value, dict | list) or len(str(value)) > 200_000:
                raise ValueError("must be an object")
            return value
        if isinstance(t, String | Text):
            s = str(value)
            if "\x00" in s:
                raise ValueError("invalid characters")
            if isinstance(t, String) and t.length and len(s) > t.length:
                raise ValueError(f"at most {t.length} characters")
            return s
        if col.type.python_type is uuid.UUID:
            return uuid.UUID(str(value))
    except (ValueError, InvalidOperation, TypeError, NotImplementedError) as exc:
        raise ValueError(str(exc) or "invalid value") from exc
    return value


SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def apply(obj, res: Resource, data: dict) -> dict:
    errors, applied = [], {}
    cols = obj.__table__.columns
    for key, value in data.items():
        if key not in res.editable:
            errors.append({"field": key, "message": "not editable"})
            continue
        if key == "slug" and value is not None and not SLUG_RE.fullmatch(str(value)):
            errors.append(
                {"field": key, "message": "use lowercase letters, numbers and hyphens (e.g. ginger-honey)"}
            )
            continue
        try:
            applied[key] = coerce(cols[key], value)
        except ValueError as exc:
            errors.append({"field": key, "message": str(exc)})
    if errors:
        raise ApiError(422, "validation_error", "Some fields are invalid.", errors)
    for k, v in applied.items():
        setattr(obj, k, v)
    return applied


def _check(staff: Staff, cap: str | None) -> None:
    if cap is None or not staff.can(cap):
        raise ApiError(403, "forbidden", "You do not have permission to do this.")


@router.get("/{name}")
def list_items(
    name: str,
    db: Db,
    staff: Staff = Depends(current_staff),
    q: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=200)] = 50,
    sort: str | None = None,
    filters: Annotated[str | None, Query(alias="f", max_length=500)] = None,
) -> dict:
    res = _get_res(name)
    _check(staff, res.read)
    m = res.model
    stmt = select(m)
    if q and res.search:
        like = f"%{q.replace('%', '')}%"
        stmt = stmt.where(or_(*[getattr(m, c).ilike(like) for c in res.search]))
    for pair in (filters or "").split(","):
        if ":" in pair:
            k, v = pair.split(":", 1)
            if k in res.filters:
                col = m.__table__.columns[k]
                try:
                    stmt = stmt.where(
                        getattr(m, k) == coerce(col, v == "true" if isinstance(col.type, Boolean) else v)
                    )
                except ValueError:
                    raise ApiError(422, "validation_error", f"Invalid filter {k}.") from None
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    order_col = sort.lstrip("-") if sort else res.order
    if order_col not in m.__table__.columns:
        order_col = res.order
    col = getattr(m, order_col)
    desc = (sort or "").startswith("-") or (not sort and order_col in {"created_at", "updated_at"})
    rows = db.scalars(
        stmt.order_by(col.desc() if desc else col).offset((page - 1) * size).limit(size)
    ).unique()
    return {
        "items": [serialize(r, res.hidden) for r in rows],
        "total": total,
        "page": page,
        "size": size,
        "editable": list(res.editable),
        "can_write": bool(res.write and staff.can(res.write)),
        "can_create": res.create,
        "can_delete": res.delete,
    }


@router.get("/{name}/{item_id}")
def get_item(name: str, item_id: str, db: Db, staff: Staff = Depends(current_staff)) -> dict:
    res = _get_res(name)
    _check(staff, res.read)
    pk_is_uuid = _pk(res.model).type.python_type is uuid.UUID
    obj = db.get(res.model, _uuid(item_id) if pk_is_uuid else item_id)
    if obj is None:
        raise ApiError(404, "not_found", "Not found.")
    if name in {"applications", "enquiries"}:
        audit.record(
            db, actor=staff, action=f"{name}.view", entity=name, entity_id=item_id
        )  # personal data access
        db.commit()
    return serialize(obj, res.hidden)


def _uuid(v: str) -> uuid.UUID:
    try:
        return uuid.UUID(v)
    except ValueError:
        raise ApiError(404, "not_found", "Not found.") from None


@router.post("/{name}", status_code=201)
def create_item(
    name: str, db: Db, data: Annotated[dict, Body()], staff: Staff = Depends(current_staff)
) -> dict:
    res = _get_res(name)
    _check(staff, res.write)
    if not res.create:
        raise ApiError(405, "method_not_allowed", "Records of this type are not created here.")
    obj = res.model()
    applied = apply(obj, res, data)
    if res.before_save:
        res.before_save(db, obj, data, staff, True)
    if name == "content":
        obj.author_name = obj.author_name or staff.user.full_name
        db.add(obj)
        db.flush()
        _content_after(db, obj, staff)
    db.add(obj)
    _flush_or_conflict(db)
    audit.record(
        db,
        actor=staff,
        action=f"{name}.create",
        entity=name,
        entity_id=getattr(obj, _pk(res.model).key),
        detail={"fields": sorted(applied)},
    )
    db.commit()
    return serialize(obj, res.hidden)


@router.patch("/{name}/{item_id}")
def update_item(
    name: str, item_id: str, db: Db, data: Annotated[dict, Body()], staff: Staff = Depends(current_staff)
) -> dict:
    res = _get_res(name)
    _check(staff, res.write)
    pk_is_uuid = _pk(res.model).type.python_type is uuid.UUID
    obj = db.get(res.model, _uuid(item_id) if pk_is_uuid else item_id)
    if obj is None:
        raise ApiError(404, "not_found", "Not found.")
    if res.before_save:
        res.before_save(db, obj, data, staff, False)
    applied = apply(obj, res, data)
    if name == "content":
        _content_after(db, obj, staff)
    _flush_or_conflict(db)
    audit.record(
        db,
        actor=staff,
        action=f"{name}.update",
        entity=name,
        entity_id=item_id,
        detail={"fields": sorted(applied)},
    )
    db.commit()
    return serialize(obj, res.hidden)


@router.delete("/{name}/{item_id}")
def delete_item(name: str, item_id: str, db: Db, staff: Staff = Depends(current_staff)) -> dict:
    res = _get_res(name)
    _check(staff, res.write)
    if not res.delete:
        raise ApiError(405, "method_not_allowed", "Records of this type are archived, not deleted.")
    pk_is_uuid = _pk(res.model).type.python_type is uuid.UUID
    obj = db.get(res.model, _uuid(item_id) if pk_is_uuid else item_id)
    if obj is None:
        raise ApiError(404, "not_found", "Not found.")
    db.delete(obj)
    _flush_or_conflict(db)
    audit.record(db, actor=staff, action=f"{name}.delete", entity=name, entity_id=item_id, severity="notice")
    db.commit()
    return {"ok": True}


def _flush_or_conflict(db: Session) -> None:
    from sqlalchemy.exc import IntegrityError

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "conflict", "This conflicts with an existing record or a required link.") from exc
