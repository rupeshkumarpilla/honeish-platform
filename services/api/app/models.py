"""HONEISH-owned records. ERPNext-owned records appear only as read-model caches (erp_* tables) keyed by
their ERPNext names; they are never edited here (see docs/erpnext.md for the ownership rules)."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


def _id() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def _fk(target: str, *, nullable: bool = True, ondelete: str = "SET NULL") -> Mapped:
    return mapped_column(ForeignKey(target, ondelete=ondelete), nullable=nullable, index=True)


# ---------------------------------------------------------------- staff, sessions, audit, settings


class StaffUser(TimestampMixin, Base):
    """Authentication lives here; authorization (roles) is owned by ERPNext and synced into `erp_roles`."""

    __tablename__ = "staff_user"
    id: Mapped[uuid.UUID] = _id()
    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str | None] = mapped_column(String(255))
    totp_secret_enc: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_break_glass: Mapped[bool] = mapped_column(Boolean, default=False)
    erp_user: Mapped[str | None] = mapped_column(String(254), unique=True)
    erp_roles: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    department: Mapped[str | None] = mapped_column(String(120))
    roles_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StaffSession(Base):
    __tablename__ = "staff_session"
    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("staff_user.id", nullable=False, ondelete="CASCADE")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    elevated_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip_fingerprint: Mapped[str | None] = mapped_column(String(64))
    user: Mapped[StaffUser] = relationship(lazy="joined")


class RoleCapability(TimestampMixin, Base):
    """Maps an ERPNext Role name to HONEISH capabilities. Roles are granted in ERPNext only."""

    __tablename__ = "role_capability"
    id: Mapped[uuid.UUID] = _id()
    erp_role: Mapped[str] = mapped_column(String(140), unique=True)
    capabilities: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    description: Mapped[str | None] = mapped_column(Text)


class AuditLog(Base):
    """Append-only, hash-chained (each row's hash covers the previous hash): tampering breaks the chain."""

    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    actor_label: Mapped[str] = mapped_column(String(254))
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity: Mapped[str] = mapped_column(String(80))
    entity_id: Mapped[str | None] = mapped_column(String(120))
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)
    severity: Mapped[str] = mapped_column(String(16), default="info")
    ip_fingerprint: Mapped[str | None] = mapped_column(String(64))
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64), unique=True)


class SecurityEvent(Base):
    __tablename__ = "security_event"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    kind: Mapped[str] = mapped_column(String(60), index=True)
    severity: Mapped[str] = mapped_column(String(16), default="low")
    fingerprint: Mapped[str | None] = mapped_column(String(64), index=True)
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open, investigating, resolved
    resolution: Mapped[str | None] = mapped_column(Text)


class Setting(TimestampMixin, Base):
    __tablename__ = "setting"
    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONB)
    description: Mapped[str | None] = mapped_column(Text)


class RateCounter(Base):
    __tablename__ = "rate_counter"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    bucket: Mapped[str] = mapped_column(String(40))
    fingerprint: Mapped[str] = mapped_column(String(64))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (Index("ix_rate_counter_lookup", "bucket", "fingerprint", "at"),)


class IdempotencyKey(Base):
    __tablename__ = "idempotency_key"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    scope: Mapped[str] = mapped_column(String(40))
    response: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------- international


class Locale(TimestampMixin, Base):
    __tablename__ = "locale"
    code: Mapped[str] = mapped_column(String(10), primary_key=True)  # en, te, hi
    name: Mapped[str] = mapped_column(String(60))
    native_name: Mapped[str] = mapped_column(String(60))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    direction: Mapped[str] = mapped_column(String(3), default="ltr")


class Region(TimestampMixin, Base):
    """A market. `operating` stays false until the business confirms it may sell/ship there."""

    __tablename__ = "region"
    code: Mapped[str] = mapped_column(String(10), primary_key=True)  # IN, INTL
    name: Mapped[str] = mapped_column(String(80))
    currency: Mapped[str] = mapped_column(String(3))
    default_locale: Mapped[str] = mapped_column(String(10), default="en")
    countries: Mapped[list[str]] = mapped_column(ARRAY(String(2)), default=list)
    operating: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    commercial_policy: Mapped[dict] = mapped_column(JSONB, default=dict)


# ---------------------------------------------------------------- DAM


class AssetFolder(TimestampMixin, Base):
    __tablename__ = "asset_folder"
    id: Mapped[uuid.UUID] = _id()
    name: Mapped[str] = mapped_column(String(120))
    parent_id: Mapped[uuid.UUID | None] = _fk("asset_folder.id", ondelete="CASCADE")
    private: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (UniqueConstraint("parent_id", "name"),)


class Asset(TimestampMixin, Base):
    __tablename__ = "asset"
    id: Mapped[uuid.UUID] = _id()
    folder_id: Mapped[uuid.UUID | None] = _fk("asset_folder.id")
    title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(
        String(20), index=True
    )  # image, video, pdf, document, model, blend, texture
    mime_type: Mapped[str] = mapped_column(String(120))
    visibility: Mapped[str] = mapped_column(String(10), default="private")  # public | private
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft, in_review, approved, archived
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(60)), default=list)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)  # alt text, credits, dimensions, concept flag
    is_concept: Mapped[bool] = mapped_column(Boolean, default=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1)
    approved_by: Mapped[uuid.UUID | None] = mapped_column()
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column()
    versions: Mapped[list["AssetVersion"]] = relationship(
        back_populates="asset", order_by="AssetVersion.version", cascade="all, delete-orphan"
    )
    __table_args__ = (
        CheckConstraint("visibility in ('public','private')", name="visibility"),
        Index("ix_asset_tags", "tags", postgresql_using="gin"),
    )


class AssetVersion(Base):
    __tablename__ = "asset_version"
    id: Mapped[uuid.UUID] = _id()
    asset_id: Mapped[uuid.UUID] = _fk("asset.id", nullable=False, ondelete="CASCADE")
    version: Mapped[int] = mapped_column(Integer)
    storage_key: Mapped[str] = mapped_column(String(400))
    filename: Mapped[str] = mapped_column(String(255))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    variants: Mapped[dict] = mapped_column(JSONB, default=dict)  # e.g. {"w640.webp": key}
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[uuid.UUID | None] = mapped_column()
    asset: Mapped[Asset] = relationship(back_populates="versions")
    __table_args__ = (UniqueConstraint("asset_id", "version"),)


# ---------------------------------------------------------------- catalogue presentation (website-owned)


class ProductFamily(TimestampMixin, Base):
    __tablename__ = "product_family"
    id: Mapped[uuid.UUID] = _id()
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    format_note: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    model_key: Mapped[str | None] = mapped_column(String(80))  # 3D component used by the viewer


class Flavour(TimestampMixin, Base):
    __tablename__ = "flavour"
    id: Mapped[uuid.UUID] = _id()
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    accent_color: Mapped[str] = mapped_column(String(7))
    approved: Mapped[bool] = mapped_column(Boolean, default=False)  # false = proposed placeholder
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Product(TimestampMixin, Base):
    """Website presentation for one sellable configuration. Operational truth comes from the linked ERPNext Item."""

    __tablename__ = "product"
    id: Mapped[uuid.UUID] = _id()
    slug: Mapped[str] = mapped_column(String(160), unique=True)
    family_id: Mapped[uuid.UUID] = _fk("product_family.id", nullable=False, ondelete="RESTRICT")
    flavour_id: Mapped[uuid.UUID] = _fk("flavour.id", nullable=False, ondelete="RESTRICT")
    size_label: Mapped[str | None] = mapped_column(String(40))  # "250 g" etc. (declared net quantity label)
    pack_label: Mapped[str | None] = mapped_column(String(80))  # "20 x 8 g sticks"
    erp_item_code: Mapped[str | None] = mapped_column(String(140), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft, published, hidden
    is_concept: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    model_asset_id: Mapped[uuid.UUID | None] = _fk("asset.id")
    hero_asset_id: Mapped[uuid.UUID | None] = _fk("asset.id")
    gallery: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    regions: Mapped[list[str]] = mapped_column(ARRAY(String(10)), default=list)  # visible in; empty = all
    display: Mapped[dict] = mapped_column(JSONB, default=dict)  # website display switches
    family: Mapped[ProductFamily] = relationship(lazy="joined")
    flavour: Mapped[Flavour] = relationship(lazy="joined")
    translations: Mapped[list["ProductTranslation"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )


class ProductTranslation(TimestampMixin, Base):
    __tablename__ = "product_translation"
    id: Mapped[uuid.UUID] = _id()
    product_id: Mapped[uuid.UUID] = _fk("product.id", nullable=False, ondelete="CASCADE")
    locale: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str | None] = mapped_column(Text)
    story: Mapped[str | None] = mapped_column(Text)
    seo_title: Mapped[str | None] = mapped_column(String(70))
    seo_description: Mapped[str | None] = mapped_column(String(170))
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (UniqueConstraint("product_id", "locale"),)


class Price(TimestampMixin, Base):
    """A displayable price. Rows synced from ERPNext Item Price start unapproved; only approved rows are public."""

    __tablename__ = "price"
    id: Mapped[uuid.UUID] = _id()
    product_id: Mapped[uuid.UUID] = _fk("product.id", nullable=False, ondelete="CASCADE")
    price_list: Mapped[str] = mapped_column(String(140))
    kind: Mapped[str] = mapped_column(String(12))  # retail | wholesale
    region_code: Mapped[str] = mapped_column(String(10))
    currency: Mapped[str] = mapped_column(String(3))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    min_qty: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    source: Mapped[str] = mapped_column(String(10), default="erp")  # erp | manual
    erp_name: Mapped[str | None] = mapped_column(String(140), unique=True)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    approved_by: Mapped[uuid.UUID | None] = mapped_column()
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_upto: Mapped[date | None] = mapped_column(Date)
    __table_args__ = (CheckConstraint("kind in ('retail','wholesale')", name="kind"),)


# ---------------------------------------------------------------- quality & traceability


class Batch(TimestampMixin, Base):
    """Website view of an ERPNext Batch. ERP fields are overwritten by sync; `public` is website-owned."""

    __tablename__ = "batch"
    id: Mapped[uuid.UUID] = _id()
    batch_no: Mapped[str] = mapped_column(String(140), unique=True)
    product_id: Mapped[uuid.UUID | None] = _fk("product.id")
    erp_item_code: Mapped[str | None] = mapped_column(String(140), index=True)
    manufactured_on: Mapped[date | None] = mapped_column(Date)
    expires_on: Mapped[date | None] = mapped_column(Date)
    erp_modified: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    public: Mapped[bool] = mapped_column(Boolean, default=False)
    public_note: Mapped[str | None] = mapped_column(Text)
    qr_token: Mapped[str] = mapped_column(String(32), unique=True)
    product: Mapped[Product | None] = relationship(lazy="joined")
    reports: Mapped[list["LabReport"]] = relationship(back_populates="batch", lazy="selectin")
    inspections: Mapped[list["QualityInspection"]] = relationship(back_populates="batch", lazy="selectin")


class LabReport(TimestampMixin, Base):
    """Entered by staff from a real laboratory document. Public only when verified AND published."""

    __tablename__ = "lab_report"
    id: Mapped[uuid.UUID] = _id()
    batch_id: Mapped[uuid.UUID] = _fk("batch.id", nullable=False, ondelete="CASCADE")
    laboratory: Mapped[str] = mapped_column(String(200))
    report_number: Mapped[str] = mapped_column(String(120))
    issued_on: Mapped[date | None] = mapped_column(Date)
    file_asset_id: Mapped[uuid.UUID | None] = _fk("asset.id")
    results: Mapped[list[dict]] = mapped_column(
        JSONB, default=list
    )  # [{parameter, result, unit, method, limit}]
    summary: Mapped[str | None] = mapped_column(Text)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_by: Mapped[uuid.UUID | None] = mapped_column()
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published: Mapped[bool] = mapped_column(Boolean, default=False)
    batch: Mapped[Batch] = relationship(back_populates="reports")
    __table_args__ = (
        UniqueConstraint("laboratory", "report_number"),
        CheckConstraint("NOT published OR verified", name="publish_requires_verification"),
    )


class QualityInspection(Base):
    """Read model of ERPNext Quality Inspection (ERP-owned)."""

    __tablename__ = "quality_inspection"
    id: Mapped[uuid.UUID] = _id()
    erp_name: Mapped[str] = mapped_column(String(140), unique=True)
    batch_id: Mapped[uuid.UUID | None] = _fk("batch.id", ondelete="CASCADE")
    inspection_type: Mapped[str | None] = mapped_column(String(60))
    status: Mapped[str | None] = mapped_column(String(40))
    inspected_on: Mapped[date | None] = mapped_column(Date)
    readings: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    erp_modified: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    public: Mapped[bool] = mapped_column(Boolean, default=False)
    batch: Mapped[Batch | None] = relationship(back_populates="inspections")


class ErpRecord(Base):
    """Generic cache of ERP-owned documents used for display and BI (Item, Item Price, Bin, Sales Invoice...)."""

    __tablename__ = "erp_record"
    doctype: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(140), primary_key=True)
    data: Mapped[dict] = mapped_column(JSONB)
    erp_modified: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------- content (articles, pages, FAQs, legal, landing)


class Category(TimestampMixin, Base):
    __tablename__ = "category"
    id: Mapped[uuid.UUID] = _id()
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)


class ContentEntry(TimestampMixin, Base):
    """One localized piece of content. Workflow: draft -> in_review -> approved -> scheduled/published -> unpublished.
    `claims_verified` must be true before publishing anything that states facts about the company."""

    __tablename__ = "content_entry"
    id: Mapped[uuid.UUID] = _id()
    kind: Mapped[str] = mapped_column(String(20), index=True)  # article, page, faq, legal, landing
    slug: Mapped[str] = mapped_column(String(160))
    locale: Mapped[str] = mapped_column(String(10), default="en")
    translation_key: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, index=True)
    title: Mapped[str] = mapped_column(String(240))
    excerpt: Mapped[str | None] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text, default="")  # Markdown (rendered safely on the website)
    data: Mapped[dict] = mapped_column(JSONB, default=dict)  # structured blocks / FAQ answer / sources
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    publish_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    unpublish_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    category_id: Mapped[uuid.UUID | None] = _fk("category.id")
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(60)), default=list)
    cover_asset_id: Mapped[uuid.UUID | None] = _fk("asset.id")
    author_name: Mapped[str | None] = mapped_column(String(120))
    seo: Mapped[dict] = mapped_column(JSONB, default=dict)  # title, description, keywords, canonical, noindex
    regions: Mapped[list[str]] = mapped_column(ARRAY(String(10)), default=list)
    claims_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    fact_check_notes: Mapped[str | None] = mapped_column(Text)
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column()
    approved_by: Mapped[uuid.UUID | None] = mapped_column()
    version: Mapped[int] = mapped_column(Integer, default=1)
    search_text: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[Category | None] = relationship(lazy="joined")
    __table_args__ = (
        UniqueConstraint("kind", "locale", "slug"),
        CheckConstraint(
            "status in ('draft','in_review','approved','scheduled','published','unpublished','archived')",
            name="status",
        ),
    )


class ContentRevision(Base):
    __tablename__ = "content_revision"
    id: Mapped[uuid.UUID] = _id()
    entry_id: Mapped[uuid.UUID] = _fk("content_entry.id", nullable=False, ondelete="CASCADE")
    version: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict] = mapped_column(JSONB)
    note: Mapped[str | None] = mapped_column(String(300))
    author_id: Mapped[uuid.UUID | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Redirect(TimestampMixin, Base):
    __tablename__ = "redirect"
    id: Mapped[uuid.UUID] = _id()
    source: Mapped[str] = mapped_column(String(300), unique=True)
    target: Mapped[str] = mapped_column(String(300))
    permanent: Mapped[bool] = mapped_column(Boolean, default=True)


# ---------------------------------------------------------------- enquiries, CRM, support


class Enquiry(TimestampMixin, Base):
    __tablename__ = "enquiry"
    id: Mapped[uuid.UUID] = _id()
    reference: Mapped[str] = mapped_column(String(20), unique=True)  # shown to the visitor, e.g. HQ-7KD2-9QX4
    kind: Mapped[str] = mapped_column(String(20), index=True)  # contact, quote, b2b, product
    status: Mapped[str] = mapped_column(String(20), default="new", index=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), index=True)
    phone: Mapped[str | None] = mapped_column(String(40))
    company: Mapped[str | None] = mapped_column(String(160))
    business_type: Mapped[str | None] = mapped_column(String(40))  # distributor, retailer, hospitality...
    country: Mapped[str | None] = mapped_column(String(2))
    city: Mapped[str | None] = mapped_column(String(120))
    tax_id: Mapped[str | None] = mapped_column(String(40))  # GSTIN or equivalent, if volunteered
    subject: Mapped[str | None] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text, default="")
    requirements: Mapped[dict] = mapped_column(
        JSONB, default=dict
    )  # B2B: volumes, frequency, private label...
    consent_contact: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_marketing: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[dict] = mapped_column(JSONB, default=dict)  # page, utm_* (attribution)
    locale: Mapped[str] = mapped_column(String(10), default="en")
    region_code: Mapped[str | None] = mapped_column(String(10))
    fingerprint: Mapped[str] = mapped_column(String(64))
    spam_score: Mapped[int] = mapped_column(Integer, default=0)
    lead_id: Mapped[uuid.UUID | None] = _fk("lead.id")
    erp_lead: Mapped[str | None] = mapped_column(String(140))
    erp_opportunity: Mapped[str | None] = mapped_column(String(140))
    sync_status: Mapped[str] = mapped_column(String(20), default="pending")
    items: Mapped[list["EnquiryItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class EnquiryItem(Base):
    __tablename__ = "enquiry_item"
    id: Mapped[uuid.UUID] = _id()
    enquiry_id: Mapped[uuid.UUID] = _fk("enquiry.id", nullable=False, ondelete="CASCADE")
    product_id: Mapped[uuid.UUID | None] = _fk("product.id")
    product_label: Mapped[str] = mapped_column(String(200))  # snapshot of the name at submission
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    unit: Mapped[str] = mapped_column(String(20), default="units")
    packaging_preference: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)


class Pipeline(TimestampMixin, Base):
    __tablename__ = "pipeline"
    id: Mapped[uuid.UUID] = _id()
    name: Mapped[str] = mapped_column(String(120), unique=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    stages: Mapped[list["PipelineStage"]] = relationship(
        order_by="PipelineStage.position", cascade="all, delete-orphan", lazy="selectin"
    )


class PipelineStage(Base):
    __tablename__ = "pipeline_stage"
    id: Mapped[uuid.UUID] = _id()
    pipeline_id: Mapped[uuid.UUID] = _fk("pipeline.id", nullable=False, ondelete="CASCADE")
    name: Mapped[str] = mapped_column(String(80))
    position: Mapped[int] = mapped_column(Integer)
    outcome: Mapped[str | None] = mapped_column(String(10))  # won | lost | None
    erp_status: Mapped[str | None] = mapped_column(String(40))  # mapped ERPNext Lead status


class Lead(TimestampMixin, Base):
    __tablename__ = "lead"
    id: Mapped[uuid.UUID] = _id()
    title: Mapped[str] = mapped_column(String(200))
    contact_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), index=True)
    phone: Mapped[str | None] = mapped_column(String(40))
    company: Mapped[str | None] = mapped_column(String(160))
    segment: Mapped[str | None] = mapped_column(String(40), index=True)  # b2c, retailer, distributor...
    country: Mapped[str | None] = mapped_column(String(2))
    pipeline_id: Mapped[uuid.UUID] = _fk("pipeline.id", nullable=False, ondelete="RESTRICT")
    stage_id: Mapped[uuid.UUID] = _fk("pipeline_stage.id", nullable=False, ondelete="RESTRICT")
    owner_id: Mapped[uuid.UUID | None] = _fk("staff_user.id")
    estimated_value: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2)
    )  # staff estimate, labelled as such
    currency: Mapped[str | None] = mapped_column(String(3))
    next_follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    converted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lost_reason: Mapped[str | None] = mapped_column(Text)
    source: Mapped[dict] = mapped_column(JSONB, default=dict)
    erp_lead: Mapped[str | None] = mapped_column(String(140), unique=True)
    erp_customer: Mapped[str | None] = mapped_column(String(140))
    erp_modified: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    stage: Mapped[PipelineStage] = relationship(lazy="joined")


class Activity(Base):
    """Notes, calls, emails, meetings, tasks and system events on a lead or ticket (communication history)."""

    __tablename__ = "activity"
    id: Mapped[uuid.UUID] = _id()
    lead_id: Mapped[uuid.UUID | None] = _fk("lead.id", ondelete="CASCADE")
    ticket_id: Mapped[uuid.UUID | None] = _fk("ticket.id", ondelete="CASCADE")
    kind: Mapped[str] = mapped_column(String(20))  # note, call, email, meeting, task, system
    body: Mapped[str] = mapped_column(Text)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    author_id: Mapped[uuid.UUID | None] = mapped_column()
    author_label: Mapped[str] = mapped_column(String(160), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Ticket(TimestampMixin, Base):
    __tablename__ = "ticket"
    id: Mapped[uuid.UUID] = _id()
    reference: Mapped[str] = mapped_column(String(20), unique=True)
    access_hash: Mapped[str] = mapped_column(String(64))  # hash of the visitor's tracking code
    subject: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(40), default="general")
    channel: Mapped[str] = mapped_column(String(20), default="web")  # web, email, whatsapp, phone
    status: Mapped[str] = mapped_column(
        String(20), default="open", index=True
    )  # open, pending, resolved, closed
    priority: Mapped[str] = mapped_column(String(10), default="normal")
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), index=True)
    phone: Mapped[str | None] = mapped_column(String(40))
    batch_no: Mapped[str | None] = mapped_column(String(140))
    assigned_to: Mapped[uuid.UUID | None] = _fk("staff_user.id")
    enquiry_id: Mapped[uuid.UUID | None] = _fk("enquiry.id")
    erp_issue: Mapped[str | None] = mapped_column(String(140))
    fingerprint: Mapped[str] = mapped_column(String(64))
    messages: Mapped[list["TicketMessage"]] = relationship(
        order_by="TicketMessage.created_at", cascade="all, delete-orphan", lazy="selectin"
    )


class TicketMessage(Base):
    __tablename__ = "ticket_message"
    id: Mapped[uuid.UUID] = _id()
    ticket_id: Mapped[uuid.UUID] = _fk("ticket.id", nullable=False, ondelete="CASCADE")
    direction: Mapped[str] = mapped_column(String(10))  # inbound | outbound | internal
    body: Mapped[str] = mapped_column(Text)
    author_label: Mapped[str] = mapped_column(String(160))
    delivery_status: Mapped[str] = mapped_column(String(20), default="recorded")  # recorded (no provider yet)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------- careers


class JobOpening(TimestampMixin, Base):
    __tablename__ = "job_opening"
    id: Mapped[uuid.UUID] = _id()
    slug: Mapped[str] = mapped_column(String(160), unique=True)
    title: Mapped[str] = mapped_column(String(200))
    department: Mapped[str | None] = mapped_column(String(120))
    location: Mapped[str | None] = mapped_column(String(160))
    employment_type: Mapped[str | None] = mapped_column(String(40))
    description: Mapped[str] = mapped_column(Text, default="")
    requirements: Mapped[str] = mapped_column(Text, default="")
    compensation: Mapped[str | None] = mapped_column(String(200))  # only when approved by the business
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft, open, closed
    closes_on: Mapped[date | None] = mapped_column(Date)
    approved_by: Mapped[uuid.UUID | None] = mapped_column()


class Application(TimestampMixin, Base):
    __tablename__ = "application"
    id: Mapped[uuid.UUID] = _id()
    opening_id: Mapped[uuid.UUID | None] = _fk("job_opening.id")
    reference: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(40))
    location: Mapped[str | None] = mapped_column(String(160))
    links: Mapped[list[str]] = mapped_column(ARRAY(String(300)), default=list)
    cover_letter: Mapped[str | None] = mapped_column(Text)
    cv_asset_id: Mapped[uuid.UUID | None] = _fk("asset.id")
    status: Mapped[str] = mapped_column(String(20), default="received")
    rating: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)
    consent_processing: Mapped[bool] = mapped_column(Boolean, default=False)
    retain_until: Mapped[date | None] = mapped_column(Date)
    fingerprint: Mapped[str] = mapped_column(String(64))


# ---------------------------------------------------------------- marketing & loyalty (loyalty/promotions inactive)


class Subscriber(TimestampMixin, Base):
    __tablename__ = "subscriber"
    id: Mapped[uuid.UUID] = _id()
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, subscribed, unsubscribed
    consent_text: Mapped[str] = mapped_column(Text)
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    unsubscribed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    unsubscribe_token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    locale: Mapped[str] = mapped_column(String(10), default="en")
    region_code: Mapped[str | None] = mapped_column(String(10))
    attributes: Mapped[dict] = mapped_column(JSONB, default=dict)


class Segment(TimestampMixin, Base):
    __tablename__ = "segment"
    id: Mapped[uuid.UUID] = _id()
    name: Mapped[str] = mapped_column(String(120), unique=True)
    source: Mapped[str] = mapped_column(String(20), default="leads")  # leads | subscribers
    rules: Mapped[dict] = mapped_column(JSONB, default=dict)  # {"all": [{"field","op","value"}]}


class Campaign(TimestampMixin, Base):
    __tablename__ = "campaign"
    id: Mapped[uuid.UUID] = _id()
    name: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(
        String(20), default="draft"
    )  # draft, scheduled, active, paused, ended
    channel: Mapped[str] = mapped_column(String(20), default="web")  # web, email, social, offline
    segment_id: Mapped[uuid.UUID | None] = _fk("segment.id")
    regions: Mapped[list[str]] = mapped_column(ARRAY(String(10)), default=list)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    utm_campaign: Mapped[str | None] = mapped_column(String(120), unique=True)
    landing_slug: Mapped[str | None] = mapped_column(String(160))
    banner: Mapped[dict] = mapped_column(JSONB, default=dict)  # {"text","href","tone"} shown when active
    email: Mapped[dict] = mapped_column(JSONB, default=dict)  # subject/body drafts (sending needs a provider)
    budget: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    automation: Mapped[dict] = mapped_column(JSONB, default=dict)


class Promotion(TimestampMixin, Base):
    """Coupons/discounts. Cannot be activated while the `promotions.enabled` setting is false."""

    __tablename__ = "promotion"
    id: Mapped[uuid.UUID] = _id()
    code: Mapped[str | None] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    rules: Mapped[dict] = mapped_column(JSONB, default=dict)
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    approved_by: Mapped[uuid.UUID | None] = mapped_column()


class LoyaltyTier(TimestampMixin, Base):
    __tablename__ = "loyalty_tier"
    id: Mapped[uuid.UUID] = _id()
    name: Mapped[str] = mapped_column(String(80), unique=True)
    min_points: Mapped[int] = mapped_column(Integer, default=0)
    benefits: Mapped[dict] = mapped_column(JSONB, default=dict)


class LoyaltyRule(TimestampMixin, Base):
    __tablename__ = "loyalty_rule"
    id: Mapped[uuid.UUID] = _id()
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(20))  # earn, redeem, referral, campaign
    config: Mapped[dict] = mapped_column(JSONB, default=dict)
    active: Mapped[bool] = mapped_column(Boolean, default=False)


class LoyaltyAccount(TimestampMixin, Base):
    __tablename__ = "loyalty_account"
    id: Mapped[uuid.UUID] = _id()
    erp_customer: Mapped[str] = mapped_column(String(140), unique=True)
    tier_id: Mapped[uuid.UUID | None] = _fk("loyalty_tier.id")
    referral_code: Mapped[str] = mapped_column(String(20), unique=True)
    balance: Mapped[int] = mapped_column(Integer, default=0)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)


class LoyaltyTransaction(Base):
    __tablename__ = "loyalty_transaction"
    id: Mapped[uuid.UUID] = _id()
    account_id: Mapped[uuid.UUID] = _fk("loyalty_account.id", nullable=False, ondelete="RESTRICT")
    points: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(200))
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------- analytics (first-party, privacy-preserving)


class AnalyticsEvent(Base):
    __tablename__ = "analytics_event"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    name: Mapped[str] = mapped_column(
        String(40), index=True
    )  # pageview, product_view, enquiry_submit, web_vital...
    path: Mapped[str] = mapped_column(String(300))
    visitor: Mapped[str] = mapped_column(String(64), index=True)  # daily-rotating salted hash, no cookies
    referrer_host: Mapped[str | None] = mapped_column(String(200))
    utm: Mapped[dict] = mapped_column(JSONB, default=dict)
    props: Mapped[dict] = mapped_column(JSONB, default=dict)
    device: Mapped[str | None] = mapped_column(String(10))
    country: Mapped[str | None] = mapped_column(String(2))
    locale: Mapped[str | None] = mapped_column(String(10))


# ---------------------------------------------------------------- jobs, outbox and ERP sync


class OutboxEvent(Base):
    """Transactional outbox: written in the same transaction as the business change, delivered by workers."""

    __tablename__ = "outbox_event"
    id: Mapped[uuid.UUID] = _id()
    topic: Mapped[str] = mapped_column(String(60), index=True)  # erp.lead.upsert, erp.issue.upsert, ...
    aggregate_id: Mapped[str] = mapped_column(String(120))
    payload: Mapped[dict] = mapped_column(JSONB)
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True)
    status: Mapped[str] = mapped_column(
        String(12), default="pending", index=True
    )  # pending, leased, done, failed, dead
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    leased_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    result: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SyncCursor(Base):
    __tablename__ = "sync_cursor"
    doctype: Mapped[str] = mapped_column(String(80), primary_key=True)
    last_modified: Mapped[str | None] = mapped_column(String(40))
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_status: Mapped[str | None] = mapped_column(String(20))
    last_error: Mapped[str | None] = mapped_column(Text)
    records: Mapped[int] = mapped_column(Integer, default=0)


class SyncConflict(Base):
    __tablename__ = "sync_conflict"
    id: Mapped[uuid.UUID] = _id()
    doctype: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(String(140))
    field: Mapped[str] = mapped_column(String(80))
    website_value: Mapped[dict | None] = mapped_column(JSONB)
    erp_value: Mapped[dict | None] = mapped_column(JSONB)
    resolution: Mapped[str] = mapped_column(String(40))  # erp_wins, website_wins, manual
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)


# ================================================================ commerce (website-owned workflow; ERPNext owns invoices/stock)


class CustomerAccount(TimestampMixin, Base):
    __tablename__ = "customer_account"
    id: Mapped[uuid.UUID] = _id()
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(160))
    phone: Mapped[str | None] = mapped_column(String(40))
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | disabled | deleted
    kind: Mapped[str] = mapped_column(String(16), default="retail")  # retail | wholesale
    company: Mapped[str | None] = mapped_column(String(160))
    tax_id: Mapped[str | None] = mapped_column(String(40))
    marketing_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    preferences: Mapped[dict] = mapped_column(JSONB, default=dict)
    notes: Mapped[str | None] = mapped_column(Text)
    erp_customer: Mapped[str | None] = mapped_column(String(140), index=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True)


class CustomerToken(Base):
    """Session, email-verification and password-reset tokens (only hashes are stored)."""

    __tablename__ = "customer_token"
    id: Mapped[uuid.UUID] = _id()
    customer_id: Mapped[uuid.UUID] = _fk("customer_account.id", nullable=False, ondelete="CASCADE")
    kind: Mapped[str] = mapped_column(String(12))  # session | verify | reset
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    customer: Mapped[CustomerAccount] = relationship(lazy="joined")


class CustomerAddress(TimestampMixin, Base):
    __tablename__ = "customer_address"
    id: Mapped[uuid.UUID] = _id()
    customer_id: Mapped[uuid.UUID] = _fk("customer_account.id", nullable=False, ondelete="CASCADE")
    label: Mapped[str | None] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(160))
    phone: Mapped[str] = mapped_column(String(40))
    line1: Mapped[str] = mapped_column(String(200))
    line2: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str] = mapped_column(String(120))
    state: Mapped[str] = mapped_column(String(120))
    postal_code: Mapped[str] = mapped_column(String(12))
    country: Mapped[str] = mapped_column(String(2), default="IN")
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)


class WishlistItem(Base):
    __tablename__ = "wishlist_item"
    id: Mapped[uuid.UUID] = _id()
    customer_id: Mapped[uuid.UUID] = _fk("customer_account.id", nullable=False, ondelete="CASCADE")
    product_id: Mapped[uuid.UUID] = _fk("product.id", nullable=False, ondelete="CASCADE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("customer_id", "product_id"),)


class Cart(TimestampMixin, Base):
    __tablename__ = "cart"
    id: Mapped[uuid.UUID] = _id()
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)  # guest carts
    customer_id: Mapped[uuid.UUID | None] = _fk("customer_account.id", ondelete="CASCADE")
    status: Mapped[str] = mapped_column(String(12), default="active")  # active | converted | merged
    coupon_code: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(254))  # for abandoned-cart reporting only
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    items: Mapped[list["CartItem"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="CartItem.created_at"
    )


class CartItem(Base):
    __tablename__ = "cart_item"
    id: Mapped[uuid.UUID] = _id()
    cart_id: Mapped[uuid.UUID] = _fk("cart.id", nullable=False, ondelete="CASCADE")
    product_id: Mapped[uuid.UUID] = _fk("product.id", nullable=False, ondelete="CASCADE")
    quantity: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    product: Mapped[Product] = relationship(lazy="joined")
    __table_args__ = (UniqueConstraint("cart_id", "product_id"), CheckConstraint("quantity > 0", name="qty"))


class Coupon(TimestampMixin, Base):
    __tablename__ = "coupon"
    id: Mapped[uuid.UUID] = _id()
    code: Mapped[str] = mapped_column(String(40), unique=True)
    description: Mapped[str | None] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(16))  # percent | fixed | free_shipping
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    min_subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    max_uses: Mapped[int | None] = mapped_column(Integer)
    used_count: Mapped[int] = mapped_column(Integer, default=0)
    per_customer_limit: Mapped[int | None] = mapped_column(Integer)
    customer_kind: Mapped[str | None] = mapped_column(String(16))  # restrict to retail / wholesale
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (CheckConstraint("kind in ('percent','fixed','free_shipping')", name="kind"),)


class Order(TimestampMixin, Base):
    """State is changed only through app.commerce.orders.transition (row-locked, versioned, evented)."""

    __tablename__ = "shop_order"
    id: Mapped[uuid.UUID] = _id()
    number: Mapped[str] = mapped_column(String(24), unique=True)
    customer_id: Mapped[uuid.UUID | None] = _fk("customer_account.id")
    email: Mapped[str] = mapped_column(String(254), index=True)
    phone: Mapped[str | None] = mapped_column(String(40))
    customer_kind: Mapped[str] = mapped_column(String(16), default="retail")
    status: Mapped[str] = mapped_column(String(20), default="pending_payment", index=True)
    payment_status: Mapped[str] = mapped_column(String(20), default="unpaid", index=True)
    fulfilment_status: Mapped[str] = mapped_column(String(20), default="unfulfilled", index=True)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    discount_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    shipping_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    tax_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    grand_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    refunded_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    tax_label: Mapped[str | None] = mapped_column(String(60))
    coupon_code: Mapped[str | None] = mapped_column(String(40))
    shipping_method: Mapped[str] = mapped_column(String(40))
    shipping_address: Mapped[dict] = mapped_column(JSONB)
    billing_address: Mapped[dict] = mapped_column(JSONB)
    notes: Mapped[str | None] = mapped_column(Text)
    access_hash: Mapped[str] = mapped_column(String(64))  # guest order-tracking link
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    placed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    erp_customer: Mapped[str | None] = mapped_column(String(140))
    erp_sales_order: Mapped[str | None] = mapped_column(String(140))
    erp_sales_invoice: Mapped[str | None] = mapped_column(String(140))
    erp_payment_entry: Mapped[str | None] = mapped_column(String(140))
    erp_delivery_note: Mapped[str | None] = mapped_column(String(140))
    erp_credit_note: Mapped[str | None] = mapped_column(String(140))
    invoice_asset_id: Mapped[uuid.UUID | None] = _fk("asset.id")
    sync_status: Mapped[str] = mapped_column(String(16), default="pending")
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    items: Mapped[list["OrderItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    events: Mapped[list["OrderEvent"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="OrderEvent.at"
    )


class OrderItem(Base):
    __tablename__ = "shop_order_item"
    id: Mapped[uuid.UUID] = _id()
    order_id: Mapped[uuid.UUID] = _fk("shop_order.id", nullable=False, ondelete="CASCADE")
    product_id: Mapped[uuid.UUID | None] = _fk("product.id")
    sku: Mapped[str | None] = mapped_column(String(140))
    name: Mapped[str] = mapped_column(String(200))
    flavour: Mapped[str | None] = mapped_column(String(80))
    format: Mapped[str | None] = mapped_column(String(80))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    quantity: Mapped[int] = mapped_column(Integer)
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    returned_qty: Mapped[int] = mapped_column(Integer, default=0)


class OrderEvent(Base):
    __tablename__ = "shop_order_event"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[uuid.UUID] = _fk("shop_order.id", nullable=False, ondelete="CASCADE")
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    kind: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(Text, default="")
    actor: Mapped[str] = mapped_column(String(160), default="system")
    data: Mapped[dict] = mapped_column(JSONB, default=dict)
    customer_visible: Mapped[bool] = mapped_column(Boolean, default=True)


class Payment(TimestampMixin, Base):
    __tablename__ = "payment"
    id: Mapped[uuid.UUID] = _id()
    order_id: Mapped[uuid.UUID] = _fk("shop_order.id", nullable=False, ondelete="CASCADE")
    provider: Mapped[str] = mapped_column(String(20))  # simulated | razorpay | cashfree
    provider_ref: Mapped[str] = mapped_column(String(120), unique=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3))
    status: Mapped[str] = mapped_column(
        String(24), default="created"
    )  # created|pending|captured|failed|refunded|partially_refunded
    failure_reason: Mapped[str | None] = mapped_column(String(200))
    raw: Mapped[dict] = mapped_column(JSONB, default=dict)


class PaymentEvent(Base):
    """Provider events are stored once (unique id) so webhook retries can never apply twice."""

    __tablename__ = "payment_event"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(20))
    provider_event_id: Mapped[str] = mapped_column(String(120))
    payment_id: Mapped[uuid.UUID | None] = _fk("payment.id", ondelete="CASCADE")
    type: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("provider", "provider_event_id"),)


class Refund(TimestampMixin, Base):
    __tablename__ = "refund"
    id: Mapped[uuid.UUID] = _id()
    order_id: Mapped[uuid.UUID] = _fk("shop_order.id", nullable=False, ondelete="CASCADE")
    payment_id: Mapped[uuid.UUID | None] = _fk("payment.id")
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    reason: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(16), default="processed")  # requested | processed | failed
    provider_ref: Mapped[str | None] = mapped_column(String(120))
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    actor: Mapped[str] = mapped_column(String(160))


class ReturnRequest(TimestampMixin, Base):
    __tablename__ = "return_request"
    id: Mapped[uuid.UUID] = _id()
    order_id: Mapped[uuid.UUID] = _fk("shop_order.id", nullable=False, ondelete="CASCADE")
    items: Mapped[list[dict]] = mapped_column(JSONB, default=list)  # [{order_item_id, quantity}]
    reason: Mapped[str] = mapped_column(Text)
    resolution: Mapped[str] = mapped_column(String(16), default="refund")  # refund | replacement
    status: Mapped[str] = mapped_column(
        String(16), default="requested"
    )  # requested|approved|rejected|received|completed
    admin_note: Mapped[str | None] = mapped_column(Text)


class Shipment(TimestampMixin, Base):
    __tablename__ = "shipment"
    id: Mapped[uuid.UUID] = _id()
    order_id: Mapped[uuid.UUID] = _fk("shop_order.id", nullable=False, ondelete="CASCADE")
    carrier: Mapped[str] = mapped_column(String(80))
    tracking_number: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(
        String(16), default="packed"
    )  # packed | shipped | delivered | returned
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MailMessage(Base):
    """Notification outbox. Until a delivery provider is approved, messages are recorded here (development mailbox)
    and never sent. Demo recipients are never contacted by any provider."""

    __tablename__ = "mail_message"
    id: Mapped[uuid.UUID] = _id()
    to: Mapped[str] = mapped_column(String(254), index=True)
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    template: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(
        String(16), default="recorded"
    )  # recorded | sent | failed | suppressed
    provider: Mapped[str] = mapped_column(String(30), default="dev-mailbox")
    related: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
