"""Customer-facing shop API: accounts, addresses, wishlist, cart, checkout, payments and orders.

Security: customer sessions use an HttpOnly cookie (SameSite=Lax so payment-provider redirects keep the session).
Every state-changing request must be JSON and carry the `X-Honeish-Shop: 1` header, which cross-site forms cannot
send without a CORS preflight (blocked), so CSRF is not possible. Passwords use Argon2id; logins are rate limited and
accounts lock after repeated failures. Messages are recorded in the development mailbox, never sent."""

import re
import uuid
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.commerce import notify
from app.commerce.orders import CUSTOMER_LABEL, apply_payment_event, create_order, new_payment, transition
from app.commerce.payments import SimulatedProvider, provider
from app.commerce.pricing import compute, config, require_commerce, stock, unit_price
from app.core import audit, security
from app.core.errors import ApiError
from app.core.storage import get_storage
from app.core.util import check_rate, now
from app.db.session import get_db
from app.models import (
    AssetVersion,
    Cart,
    CartItem,
    CustomerAccount,
    CustomerAddress,
    CustomerToken,
    Order,
    Product,
    ReturnRequest,
    Shipment,
    WishlistItem,
)

router = APIRouter(prefix="/v1/shop", tags=["shop"])
webhooks = APIRouter(prefix="/v1/payments", tags=["payments"])
Db = Annotated[Session, Depends(get_db)]
SESSION, CART = "honeish_customer", "honeish_cart"
SESSION_DAYS = 30


def guard(x_honeish_shop: Annotated[str | None, Header()] = None) -> None:
    if x_honeish_shop != "1":
        raise ApiError(403, "forbidden", "Missing shop header.")


Write = Depends(guard)


def _cookie(resp: Response, name: str, value: str, days: int) -> None:
    from app.core.config import get_settings

    resp.set_cookie(
        name,
        value,
        httponly=True,
        secure=get_settings().cookie_secure,
        samesite="lax",
        max_age=days * 86400,
        path="/",
    )


def current_customer(request: Request, db: Db) -> CustomerAccount | None:
    tok = request.cookies.get(SESSION)
    if not tok:
        return None
    t = db.scalar(
        select(CustomerToken).where(
            CustomerToken.token_hash == security.token_digest(tok), CustomerToken.kind == "session"
        )
    )
    if t is None or t.used_at or t.expires_at <= now() or t.customer.status != "active":
        return None
    return t.customer


def require_customer(c: CustomerAccount | None = Depends(current_customer)) -> CustomerAccount:
    if c is None:
        raise ApiError(401, "unauthorized", "Sign in to continue.")
    return c


def _token(db: Session, c: CustomerAccount, kind: str, hours: int) -> str:
    raw = security.new_token()
    db.add(
        CustomerToken(
            customer_id=c.id,
            kind=kind,
            token_hash=security.token_digest(raw),
            expires_at=now() + timedelta(hours=hours),
        )
    )
    return raw


def _use_token(db: Session, raw: str, kind: str) -> CustomerAccount:
    t = db.scalar(
        select(CustomerToken)
        .where(CustomerToken.token_hash == security.token_digest(raw), CustomerToken.kind == kind)
        .with_for_update(of=CustomerToken)
    )
    if t is None or t.used_at or t.expires_at <= now():
        raise ApiError(400, "invalid_token", "This link is invalid or has expired.")
    t.used_at = now()
    return t.customer


def me_out(c: CustomerAccount) -> dict:
    return {
        "id": str(c.id),
        "email": c.email,
        "name": c.full_name,
        "phone": c.phone,
        "verified": bool(c.email_verified_at),
        "kind": c.kind,
        "company": c.company,
        "marketing_consent": c.marketing_consent,
        "preferences": c.preferences,
    }


# ---------------------------------------------------------------- accounts

PW = Field(min_length=10, max_length=200)


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = PW
    name: str = Field(min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=40, pattern=r"^[0-9+()\-\s.]{6,40}$")
    marketing_consent: bool = False
    accept_terms: bool


@router.post("/auth/register", status_code=201, dependencies=[Write])
def register(body: RegisterIn, request: Request, db: Db) -> dict:
    require_commerce()
    check_rate(db, "register", security.client_fingerprint(request), 6, 3600)
    if not body.accept_terms:
        raise ApiError(
            422,
            "validation_error",
            "Please accept the terms to create an account.",
            [{"field": "accept_terms", "message": "Required"}],
        )
    email = body.email.lower()
    if db.scalar(select(CustomerAccount.id).where(CustomerAccount.email == email)):
        db.commit()  # same answer as success: do not reveal which emails have accounts
        return {"status": "check_email"}
    c = CustomerAccount(
        email=email,
        password_hash=security.hash_password(body.password),
        full_name=body.name.strip(),
        phone=body.phone,
        marketing_consent=body.marketing_consent,
        is_demo=email.endswith("@example.com"),
    )
    db.add(c)
    db.flush()
    raw = _token(db, c, "verify", 48)
    notify.send(
        db,
        email,
        "verify_email",
        {"customer": str(c.id), "demo": c.is_demo},
        link=notify.link(f"/en/account/verify?token={raw}"),
    )
    audit.record(db, actor=email, action="customer.register", entity="customer", entity_id=c.id)
    db.commit()
    return {"status": "check_email"}


class TokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=100)


@router.post("/auth/verify", dependencies=[Write])
def verify(body: TokenIn, db: Db) -> dict:
    c = _use_token(db, body.token, "verify")
    c.email_verified_at = c.email_verified_at or now()
    from app.domain import outbox

    outbox.enqueue(db, "erp.customer.upsert", c.id, {"customer_id": str(c.id)}, f"customer-upsert:{c.id}:1")
    db.commit()
    return {"status": "verified"}


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


@router.post("/auth/login", dependencies=[Write])
def login(body: LoginIn, request: Request, response: Response, db: Db) -> dict:
    require_commerce()
    fp = security.client_fingerprint(request)
    check_rate(db, "customer_login", fp, 12, 900)
    db.commit()
    c = db.scalar(select(CustomerAccount).where(CustomerAccount.email == body.email.lower()))
    if c and c.locked_until and c.locked_until > now():
        raise ApiError(401, "invalid_credentials", "Email or password is incorrect.")
    if not (c and c.status == "active" and security.verify_password(c.password_hash, body.password)):
        if c:
            c.failed_logins += 1
            if c.failed_logins >= 8:
                c.locked_until = now() + timedelta(minutes=15)
                audit.security_event(db, "customer_locked", severity="medium", fingerprint=fp)
        db.commit()
        raise ApiError(401, "invalid_credentials", "Email or password is incorrect.")
    if not c.email_verified_at:
        raise ApiError(403, "unverified", "Confirm your email address first. We have sent you a link.")
    c.failed_logins, c.locked_until, c.last_login_at = 0, None, now()
    raw = _token(db, c, "session", SESSION_DAYS * 24)
    _merge_guest_cart(db, request, c)
    db.commit()
    _cookie(response, SESSION, raw, SESSION_DAYS)
    response.delete_cookie(CART, path="/")
    return me_out(c)


@router.post("/auth/logout", dependencies=[Write])
def logout(request: Request, response: Response, db: Db) -> dict:
    tok = request.cookies.get(SESSION)
    if tok:
        t = db.scalar(select(CustomerToken).where(CustomerToken.token_hash == security.token_digest(tok)))
        if t:
            t.used_at = now()
            db.commit()
    response.delete_cookie(SESSION, path="/")
    return {"ok": True}


class ForgotIn(BaseModel):
    email: EmailStr


@router.post("/auth/forgot", status_code=202, dependencies=[Write])
def forgot(body: ForgotIn, request: Request, db: Db) -> dict:
    check_rate(db, "forgot", security.client_fingerprint(request), 5, 3600)
    c = db.scalar(
        select(CustomerAccount).where(
            CustomerAccount.email == body.email.lower(), CustomerAccount.status == "active"
        )
    )
    if c:
        raw = _token(db, c, "reset", 2)
        notify.send(
            db,
            c.email,
            "password_reset",
            {"customer": str(c.id), "demo": c.is_demo},
            link=notify.link(f"/en/account/reset?token={raw}"),
        )
    db.commit()
    return {"status": "check_email"}


class ResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=100)
    password: str = PW


@router.post("/auth/reset", dependencies=[Write])
def reset(body: ResetIn, db: Db) -> dict:
    c = _use_token(db, body.token, "reset")
    c.password_hash = security.hash_password(body.password)
    c.failed_logins, c.locked_until = 0, None
    for t in db.scalars(
        select(CustomerToken).where(
            CustomerToken.customer_id == c.id,
            CustomerToken.kind == "session",
            CustomerToken.used_at.is_(None),
        )
    ):
        t.used_at = now()  # sign out everywhere
    audit.record(db, actor=c.email, action="customer.password_reset", entity="customer", entity_id=c.id)
    db.commit()
    return {"status": "reset"}


@router.get("/session")
def session(c: CustomerAccount | None = Depends(current_customer)) -> dict:
    """Who is signed in, if anyone. 200 for guests too (no 401 noise on every public page); /me stays protected."""
    return {"customer": me_out(c) if c else None}


@router.get("/me")
def me(c: CustomerAccount = Depends(require_customer)) -> dict:
    return me_out(c)


class ProfileIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=40, pattern=r"^[0-9+()\-\s.]{6,40}$")
    marketing_consent: bool | None = None
    preferences: dict | None = None


@router.patch("/me", dependencies=[Write])
def update_me(body: ProfileIn, db: Db, c: CustomerAccount = Depends(require_customer)) -> dict:
    if body.name is not None:
        c.full_name = body.name.strip()
    if body.phone is not None:
        c.phone = body.phone
    if body.marketing_consent is not None:
        c.marketing_consent = body.marketing_consent
    if body.preferences is not None:
        allowed = {"email_order_updates", "email_newsletter", "language"}
        c.preferences = {k: v for k, v in body.preferences.items() if k in allowed}
    db.commit()
    return me_out(c)


@router.post("/me/delete", dependencies=[Write])
def delete_me(response: Response, db: Db, c: CustomerAccount = Depends(require_customer)) -> dict:
    """Account deletion request: personal data is anonymised; orders are kept (tax records) without contact details."""
    c.status, c.email, c.full_name, c.phone, c.password_hash = (
        "deleted",
        f"deleted-{c.id}@deleted.invalid",
        "Deleted customer",
        None,
        None,
    )
    for a in db.scalars(select(CustomerAddress).where(CustomerAddress.customer_id == c.id)):
        db.delete(a)
    db.query(WishlistItem).filter(WishlistItem.customer_id == c.id).delete()
    db.query(CustomerToken).filter(CustomerToken.customer_id == c.id).delete()  # ends every session
    for o in db.scalars(select(Order).where(Order.customer_id == c.id)):
        # tax records keep amounts and place of supply (city/state/PIN); name, street and contact details go
        keep = {k: (o.shipping_address or {}).get(k) for k in ("city", "state", "postal_code", "country")}
        o.email, o.phone, o.shipping_address, o.billing_address, o.notes = c.email, None, keep, None, None
    audit.record(
        db, actor="customer", action="customer.delete", entity="customer", entity_id=c.id, severity="notice"
    )
    db.commit()
    response.delete_cookie(SESSION, path="/")
    return {"status": "deleted"}


# ---------------------------------------------------------------- addresses & wishlist


class AddressIn(BaseModel):
    label: str | None = Field(default=None, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    phone: str = Field(pattern=r"^[0-9+()\-\s.]{6,40}$")
    line1: str = Field(min_length=3, max_length=200)
    line2: str | None = Field(default=None, max_length=200)
    city: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=120)
    postal_code: str = Field(pattern=r"^[0-9A-Za-z \-]{3,12}$")
    country: str = Field(default="IN", pattern=r"^[A-Z]{2}$")
    is_default: bool = False


def addr_out(a: CustomerAddress) -> dict:
    return {
        "id": str(a.id),
        "label": a.label,
        "name": a.name,
        "phone": a.phone,
        "line1": a.line1,
        "line2": a.line2,
        "city": a.city,
        "state": a.state,
        "postal_code": a.postal_code,
        "country": a.country,
        "is_default": a.is_default,
    }


@router.get("/addresses")
def addresses(db: Db, c: CustomerAccount = Depends(require_customer)) -> dict:
    return {
        "items": [
            addr_out(a)
            for a in db.scalars(
                select(CustomerAddress)
                .where(CustomerAddress.customer_id == c.id)
                .order_by(CustomerAddress.created_at)
            )
        ]
    }


def _default(db: Session, c: CustomerAccount, keep: CustomerAddress) -> None:
    for a in db.scalars(
        select(CustomerAddress).where(CustomerAddress.customer_id == c.id, CustomerAddress.id != keep.id)
    ):
        a.is_default = False


@router.post("/addresses", status_code=201, dependencies=[Write])
def add_address(body: AddressIn, db: Db, c: CustomerAccount = Depends(require_customer)) -> dict:
    if (
        db.scalar(
            select(func.count()).select_from(CustomerAddress).where(CustomerAddress.customer_id == c.id)
        )
        >= 20
    ):
        raise ApiError(422, "validation_error", "You can save up to 20 addresses.")
    a = CustomerAddress(customer_id=c.id, **body.model_dump())
    first = not db.scalar(select(CustomerAddress.id).where(CustomerAddress.customer_id == c.id))
    a.is_default = body.is_default or first
    db.add(a)
    db.flush()
    if a.is_default:
        _default(db, c, a)
    db.commit()
    return addr_out(a)


@router.put("/addresses/{address_id}", dependencies=[Write])
def edit_address(
    address_id: uuid.UUID, body: AddressIn, db: Db, c: CustomerAccount = Depends(require_customer)
) -> dict:
    a = db.get(CustomerAddress, address_id)
    if a is None or a.customer_id != c.id:
        raise ApiError(404, "not_found", "Address not found.")
    for k, v in body.model_dump().items():
        setattr(a, k, v)
    if a.is_default:
        _default(db, c, a)
    db.commit()
    return addr_out(a)


@router.delete("/addresses/{address_id}", dependencies=[Write])
def delete_address(address_id: uuid.UUID, db: Db, c: CustomerAccount = Depends(require_customer)) -> dict:
    a = db.get(CustomerAddress, address_id)
    if a is None or a.customer_id != c.id:
        raise ApiError(404, "not_found", "Address not found.")
    db.delete(a)
    db.commit()
    return {"ok": True}


@router.get("/wishlist")
def wishlist(db: Db, c: CustomerAccount = Depends(require_customer)) -> dict:
    rows = db.scalars(
        select(WishlistItem).where(WishlistItem.customer_id == c.id).order_by(WishlistItem.created_at.desc())
    )
    return {"items": [_product_brief(db, db.get(Product, w.product_id), c) for w in rows]}


class SlugIn(BaseModel):
    slug: str = Field(max_length=160)


@router.post("/wishlist", dependencies=[Write])
def wishlist_add(body: SlugIn, db: Db, c: CustomerAccount = Depends(require_customer)) -> dict:
    p = _product(db, body.slug)
    if not db.scalar(
        select(WishlistItem.id).where(WishlistItem.customer_id == c.id, WishlistItem.product_id == p.id)
    ):
        db.add(WishlistItem(customer_id=c.id, product_id=p.id))
        db.commit()
    return {"ok": True}


@router.delete("/wishlist/{slug}", dependencies=[Write])
def wishlist_remove(slug: str, db: Db, c: CustomerAccount = Depends(require_customer)) -> dict:
    p = _product(db, slug)
    w = db.scalar(
        select(WishlistItem).where(WishlistItem.customer_id == c.id, WishlistItem.product_id == p.id)
    )
    if w:
        db.delete(w)
        db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- cart


def _product(db: Session, slug: str) -> Product:
    p = db.scalar(select(Product).where(Product.slug == slug, Product.status == "published"))
    if p is None:
        raise ApiError(404, "not_found", "Product not found.")
    return p


def _product_brief(db: Session, p: Product, c: CustomerAccount | None) -> dict:
    tr = next((t for t in p.translations if t.locale == "en"), None)
    price = unit_price(db, p, c.kind if c else "retail")
    return {
        "slug": p.slug,
        "name": tr.name if tr else p.slug,
        "flavour": p.flavour.name,
        "flavour_slug": p.flavour.slug,
        "format": p.family.name,
        "model": p.family.model_key,
        "size": p.size_label,
        "pack": p.pack_label,
        "price": str(price) if price is not None else None,
        "available": stock(db, p),
        "is_concept": p.is_concept,
    }


def _cart(
    db: Session,
    request: Request,
    c: CustomerAccount | None,
    create: bool = False,
    response: Response | None = None,
) -> Cart | None:
    if c:
        cart = db.scalar(select(Cart).where(Cart.customer_id == c.id, Cart.status == "active"))
        if cart is None and create:
            cart = Cart(customer_id=c.id, email=c.email, is_demo=c.is_demo)
            db.add(cart)
            db.flush()
        return cart
    raw = request.cookies.get(CART)
    cart = (
        db.scalar(select(Cart).where(Cart.token_hash == security.token_digest(raw), Cart.status == "active"))
        if raw
        else None
    )
    if cart is None and create:
        raw = security.new_token()
        cart = Cart(token_hash=security.token_digest(raw))
        db.add(cart)
        db.flush()
        if response is not None:
            _cookie(response, CART, raw, 30)
    return cart


def _merge_guest_cart(db: Session, request: Request, c: CustomerAccount) -> None:
    raw = request.cookies.get(CART)
    guest = (
        db.scalar(select(Cart).where(Cart.token_hash == security.token_digest(raw), Cart.status == "active"))
        if raw
        else None
    )
    if not guest or not guest.items:
        return
    mine = _cart(db, request, c, create=True)
    for it in guest.items:
        ex = next((x for x in mine.items if x.product_id == it.product_id), None)
        if ex:
            ex.quantity = max(ex.quantity, it.quantity)
        else:
            mine.items.append(CartItem(product_id=it.product_id, quantity=it.quantity))
    mine.coupon_code = mine.coupon_code or guest.coupon_code
    guest.status = "merged"


def cart_out(db: Session, cart: Cart | None, c: CustomerAccount | None, shipping: str = "standard") -> dict:
    cfg = config(db)
    if cart is None or not cart.items:
        return {
            "items": [],
            "count": 0,
            "subtotal": "0.00",
            "discount": "0.00",
            "shipping": "0.00",
            "tax": "0.00",
            "total": "0.00",
            "tax_label": cfg["tax"]["label"],
            "coupon": None,
            "coupon_error": None,
            "ok": False,
            "shipping_methods": cfg["shipping"],
        }
    t = compute(db, [(i.product, i.quantity) for i in cart.items], c, cart.coupon_code, shipping)
    items = []
    for i, ln in zip(cart.items, t.lines, strict=True):
        items.append(
            {
                "id": str(i.id),
                **_product_brief(db, i.product, c),
                "quantity": i.quantity,
                "line_total": str(ln.total),
                "problems": ln.problems,
            }
        )
    return {
        "items": items,
        "count": sum(i.quantity for i in cart.items),
        "subtotal": str(t.subtotal),
        "discount": str(t.discount),
        "shipping": str(t.shipping),
        "tax": str(t.tax),
        "total": str(t.grand_total),
        "tax_label": t.tax_label,
        "coupon": cart.coupon_code if t.coupon else None,
        "coupon_error": t.coupon_error,
        "ok": t.ok and not t.coupon_error,
        "shipping_method": t.shipping_method["code"],
        "shipping_methods": cfg["shipping"],
    }


@router.get("/cart")
def get_cart(
    request: Request,
    db: Db,
    shipping: str = "standard",
    c: CustomerAccount | None = Depends(current_customer),
) -> dict:
    require_commerce()
    return cart_out(db, _cart(db, request, c), c, shipping)


class AddIn(BaseModel):
    slug: str = Field(max_length=160)
    quantity: int = Field(default=1, ge=1, le=500)


@router.post("/cart/items", dependencies=[Write])
def add_item(
    body: AddIn,
    request: Request,
    response: Response,
    db: Db,
    c: CustomerAccount | None = Depends(current_customer),
) -> dict:
    require_commerce()
    p = _product(db, body.slug)
    if unit_price(db, p, c.kind if c else "retail") is None:
        raise ApiError(
            409, "not_purchasable", "This product cannot be ordered online yet. Request a quotation instead."
        )
    cart = _cart(db, request, c, create=True, response=response)
    ex = next((x for x in cart.items if x.product_id == p.id), None)
    if ex:
        ex.quantity = min(500, ex.quantity + body.quantity)
    else:
        cart.items.append(CartItem(product_id=p.id, quantity=body.quantity))
    cart.updated_at = now()
    db.commit()
    db.refresh(cart)
    return cart_out(db, cart, c)


class QtyIn(BaseModel):
    quantity: int = Field(ge=0, le=500)
    slug: str | None = Field(default=None, max_length=160)  # change variant


@router.patch("/cart/items/{item_id}", dependencies=[Write])
def update_item(
    item_id: uuid.UUID,
    body: QtyIn,
    request: Request,
    db: Db,
    c: CustomerAccount | None = Depends(current_customer),
) -> dict:
    cart = _cart(db, request, c)
    it = next((x for x in (cart.items if cart else []) if x.id == item_id), None)
    if it is None:
        raise ApiError(404, "not_found", "Item not in cart.")
    if body.quantity == 0:
        cart.items.remove(it)
    elif body.slug and body.slug != it.product.slug:
        p = _product(db, body.slug)
        other = next((x for x in cart.items if x.product_id == p.id), None)
        if other:
            other.quantity += body.quantity
            cart.items.remove(it)
        else:
            it.product_id, it.quantity = p.id, body.quantity
    else:
        it.quantity = body.quantity
    db.commit()
    db.refresh(cart)
    return cart_out(db, cart, c)


class CouponIn(BaseModel):
    code: str | None = Field(default=None, max_length=40)


@router.post("/cart/coupon", dependencies=[Write])
def set_coupon(
    body: CouponIn,
    request: Request,
    response: Response,
    db: Db,
    c: CustomerAccount | None = Depends(current_customer),
) -> dict:
    check_rate(db, "coupon", security.client_fingerprint(request), 30, 3600)
    cart = _cart(db, request, c, create=True, response=response)
    cart.coupon_code = (body.code or "").strip().upper() or None
    db.commit()
    db.refresh(cart)
    out = cart_out(db, cart, c)
    if out["coupon_error"]:
        cart.coupon_code = None
        db.commit()
    return out


# ---------------------------------------------------------------- checkout


class AddrSnap(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    phone: str = Field(pattern=r"^[0-9+()\-\s.]{6,40}$")
    line1: str = Field(min_length=3, max_length=200)
    line2: str | None = Field(default=None, max_length=200)
    city: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=120)
    postal_code: str = Field(pattern=r"^[0-9A-Za-z \-]{3,12}$")
    country: Literal["IN"] = "IN"  # shipping limited to India until other regions are approved


class CheckoutIn(BaseModel):
    email: EmailStr | None = None
    address_id: uuid.UUID | None = None
    address: AddrSnap | None = None
    save_address: bool = False
    shipping_method: str = Field(default="standard", max_length=40)
    notes: str | None = Field(default=None, max_length=500)
    accept_terms: bool
    expected_total: str = Field(max_length=20)  # what the customer saw; must still be true


@router.post("/checkout", dependencies=[Write])
def checkout(
    body: CheckoutIn,
    request: Request,
    response: Response,
    db: Db,
    c: CustomerAccount | None = Depends(current_customer),
    idempotency_key: Annotated[str, Header(min_length=8, max_length=80)] = "",
) -> dict:
    require_commerce()
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,80}", idempotency_key or ""):
        raise ApiError(400, "bad_idempotency_key", "Idempotency-Key header is required.")
    existing = db.scalar(select(Order).where(Order.idempotency_key == idempotency_key))
    if existing:  # retried request: same order, same payment
        pay = new_payment(db, existing, provider().name) if existing.status == "pending_payment" else None
        db.commit()
        return {
            "number": existing.number,
            "status": existing.status,
            "payment": provider().checkout(existing, pay) if pay else None,
        }
    if not body.accept_terms:
        raise ApiError(
            422,
            "validation_error",
            "Please accept the terms of sale.",
            [{"field": "accept_terms", "message": "Required"}],
        )
    check_rate(db, "checkout", security.client_fingerprint(request), 20, 3600)
    cart = _cart(db, request, c)
    if cart is None or not cart.items:
        raise ApiError(409, "empty_cart", "Your cart is empty.")
    email = c.email if c else (body.email or "").lower()
    if not email:
        raise ApiError(
            422, "validation_error", "Enter your email address.", [{"field": "email", "message": "Required"}]
        )
    if body.address_id and c:
        a = db.get(CustomerAddress, body.address_id)
        if a is None or a.customer_id != c.id:
            raise ApiError(422, "validation_error", "Choose a delivery address.")
        snap = {
            k: getattr(a, k)
            for k in ("name", "phone", "line1", "line2", "city", "state", "postal_code", "country")
        }
    elif body.address:
        snap = body.address.model_dump()
        if c and body.save_address:
            db.add(
                CustomerAddress(
                    customer_id=c.id,
                    **snap,
                    is_default=not db.scalar(
                        select(CustomerAddress.id).where(CustomerAddress.customer_id == c.id)
                    ),
                )
            )
    else:
        raise ApiError(
            422,
            "validation_error",
            "Enter a delivery address.",
            [{"field": "address", "message": "Required"}],
        )
    # lock the cart rows so two checkouts of the same cart cannot both succeed
    db.execute(select(Cart.id).where(Cart.id == cart.id).with_for_update())
    totals = compute(
        db, [(i.product, i.quantity) for i in cart.items], c, cart.coupon_code, body.shipping_method
    )
    if not totals.ok or totals.coupon_error:
        raise ApiError(
            409,
            "cart_changed",
            "Some items changed. Review your cart.",
            {"cart": cart_out(db, cart, c, body.shipping_method)},
        )
    if str(totals.grand_total) != body.expected_total:
        raise ApiError(
            409,
            "price_changed",
            f"The total is now ₹{totals.grand_total}. Please review and confirm.",
            {"total": str(totals.grand_total)},
        )
    order, access = create_order(
        db,
        totals,
        customer=c,
        email=email,
        phone=snap["phone"],
        shipping=snap,
        billing=None,
        notes=body.notes,
        idempotency_key=idempotency_key,
        is_demo=bool(c and c.is_demo) or email.endswith("@example.com"),
    )
    cart.status = "converted"
    pay = new_payment(db, order, provider().name)
    db.commit()
    return {
        "number": order.number,
        "status": order.status,
        "access": access,
        "payment": provider().checkout(order, pay),
    }


# ---------------------------------------------------------------- payment simulator + webhook


@router.get("/pay/simulated/{ref}")
def sim_info(ref: str, db: Db) -> dict:
    from app.models import Payment

    p = db.scalar(select(Payment).where(Payment.provider_ref == ref, Payment.provider == "simulated"))
    if p is None:
        raise ApiError(404, "not_found", "Payment not found.")
    o = db.get(Order, p.order_id)
    return {
        "ref": ref,
        "amount": str(p.amount),
        "currency": p.currency,
        "status": p.status,
        "order": o.number,
        "order_status": o.status,
    }


class SimIn(BaseModel):
    outcome: Literal["captured", "failed", "pending"]


@router.post("/pay/simulated/{ref}", dependencies=[Write])
def sim_complete(ref: str, body: SimIn, db: Db) -> dict:
    """The simulator page posts the chosen outcome; we turn it into a signed provider event and run it through the
    same webhook path a real provider would use."""
    from app.models import Payment

    p = db.scalar(select(Payment).where(Payment.provider_ref == ref, Payment.provider == "simulated"))
    if p is None:
        raise ApiError(404, "not_found", "Payment not found.")
    sim = SimulatedProvider()
    raw, sig = sim.event(p, body.outcome, "Card declined (simulated)" if body.outcome == "failed" else None)
    for e in sim.verify(raw, {"x-simulated-signature": sig}):
        apply_payment_event(db, "simulated", e["event_id"], e["ref"], e["kind"], e["payload"])
    db.commit()
    o = db.get(Order, p.order_id)
    return {"order": o.number, "status": o.status, "payment_status": o.payment_status}


@webhooks.post("/webhook/{name}")
async def webhook(name: Literal["simulated", "razorpay"], request: Request, db: Db) -> dict:
    body = await request.body()
    events = provider(name).verify(body, {k.lower(): v for k, v in request.headers.items()})
    results = [
        apply_payment_event(db, name, e["event_id"], e["ref"], e["kind"], e["payload"]) for e in events
    ]
    db.commit()
    return {"results": results}


@router.post("/orders/{number}/retry-payment", dependencies=[Write])
def retry_payment(
    number: str,
    request: Request,
    db: Db,
    c: CustomerAccount | None = Depends(current_customer),
    access: str | None = None,
) -> dict:
    o = _order_for(db, number, c, access)
    if o.status != "pending_payment":
        raise ApiError(409, "conflict", "This order does not need payment.")
    pay = new_payment(db, o, provider().name)
    db.commit()
    return {"payment": provider().checkout(o, pay)}


# ---------------------------------------------------------------- orders


def _order_for(db: Session, number: str, c: CustomerAccount | None, access: str | None) -> Order:
    o = db.scalar(select(Order).where(Order.number == number))
    ok = o is not None and (
        (c is not None and o.customer_id == c.id)
        or (access and security.constant_time_equal(o.access_hash, security.token_digest(access)))
    )
    if not ok:
        raise ApiError(404, "not_found", "Order not found.")
    return o


def order_out(db: Session, o: Order, full: bool = False) -> dict:
    out = {
        "number": o.number,
        "placed_at": o.placed_at.isoformat(),
        "status": o.status,
        "status_label": CUSTOMER_LABEL.get(o.status, o.status),
        "payment_status": o.payment_status,
        "fulfilment_status": o.fulfilment_status,
        "total": str(o.grand_total),
        "currency": o.currency,
        "items": [
            {
                "name": i.name,
                "quantity": i.quantity,
                "unit_price": str(i.unit_price),
                "line_total": str(i.line_total),
            }
            for i in o.items
        ],
    }
    if full:
        ships = db.scalars(select(Shipment).where(Shipment.order_id == o.id))
        out |= {
            "subtotal": str(o.subtotal),
            "discount": str(o.discount_total),
            "shipping": str(o.shipping_total),
            "tax": str(o.tax_total),
            "tax_label": o.tax_label,
            "refunded": str(o.refunded_total),
            "coupon": o.coupon_code,
            "shipping_method": o.shipping_method,
            "address": o.shipping_address,
            "invoice_available": bool(o.invoice_asset_id),
            "can_cancel": o.status in {"pending_payment", "paid", "processing"},
            "can_return": o.status == "delivered" and o.placed_at > now() - timedelta(days=30),
            "shipments": [
                {
                    "carrier": s.carrier,
                    "tracking": s.tracking_number,
                    "status": s.status,
                    "shipped_at": s.shipped_at.isoformat() if s.shipped_at else None,
                }
                for s in ships
            ],
            "timeline": [
                {"at": e.at.isoformat(), "kind": e.kind, "message": e.message}
                for e in o.events
                if e.customer_visible
            ],
        }
    return out


@router.get("/orders")
def my_orders(db: Db, c: CustomerAccount = Depends(require_customer)) -> dict:
    rows = db.scalars(
        select(Order).where(Order.customer_id == c.id).order_by(Order.placed_at.desc()).limit(100)
    )
    return {"items": [order_out(db, o) for o in rows]}


@router.get("/orders/{number}")
def order_detail(
    number: str, db: Db, c: CustomerAccount | None = Depends(current_customer), access: str | None = None
) -> dict:
    return order_out(db, _order_for(db, number, c, access), full=True)


@router.post("/orders/{number}/cancel", dependencies=[Write])
def cancel_order(
    number: str, db: Db, c: CustomerAccount | None = Depends(current_customer), access: str | None = None
) -> dict:
    o = _order_for(db, number, c, access)
    if o.status not in {"pending_payment", "paid", "processing"}:
        raise ApiError(409, "conflict", "This order can no longer be cancelled online. Contact support.")
    transition(db, o.id, "cancel", actor=o.email, note="Cancelled by the customer.")
    if o.payment_status == "paid":
        from app.commerce.orders import refund

        refund(db, o.id, o.grand_total, "Customer cancellation", o.email, f"cancel-refund:{o.id}")
    db.commit()
    return order_out(db, o, full=True)


class ReturnIn(BaseModel):
    reason: str = Field(min_length=10, max_length=2000)
    resolution: Literal["refund", "replacement"] = "refund"


@router.post("/orders/{number}/return", dependencies=[Write])
def request_return(
    number: str, body: ReturnIn, db: Db, c: CustomerAccount = Depends(require_customer)
) -> dict:
    o = _order_for(db, number, c, None)
    if o.status != "delivered":
        raise ApiError(409, "conflict", "Returns can be requested after delivery.")
    db.add(
        ReturnRequest(
            order_id=o.id,
            items=[{"order_item_id": str(i.id), "quantity": i.quantity} for i in o.items],
            reason=body.reason,
            resolution=body.resolution,
        )
    )
    from app.commerce.orders import event

    event(db, o, "return_requested", f"Return requested ({body.resolution}).", actor=o.email)
    db.commit()
    return {"status": "requested"}


@router.get("/orders/{number}/invoice")
def invoice(
    number: str, db: Db, c: CustomerAccount | None = Depends(current_customer), access: str | None = None
) -> StreamingResponse:
    o = _order_for(db, number, c, access)
    if not o.invoice_asset_id:
        raise ApiError(404, "not_found", "The invoice is not available yet.")
    v = db.scalar(
        select(AssetVersion)
        .where(AssetVersion.asset_id == o.invoice_asset_id)
        .order_by(AssetVersion.version.desc())
    )
    return StreamingResponse(
        get_storage().open(v.storage_key),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{o.number}-invoice.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/config")
def shop_config(db: Db) -> dict:
    from app.core.config import get_settings

    cfg = config(db)
    return {
        "enabled": get_settings().commerce_enabled,
        "currency": cfg["currency"],
        "shipping": cfg["shipping"],
        "tax": cfg["tax"],
        "provider": get_settings().payment_provider,
    }
