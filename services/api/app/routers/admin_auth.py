"""Staff sign-in, MFA enrolment, re-authentication for privileged actions, and session management."""

from datetime import timedelta
from typing import Annotated

import pyotp
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import (
    ELEVATION_MINUTES,
    SESSION_COOKIE,
    Staff,
    _totp_key,
    authenticate,
    current_staff,
    open_session,
    require,
    verify_totp,
)
from app.core import audit, security
from app.core.capabilities import CAPABILITIES, PRIVILEGED
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.util import check_rate, now
from app.db.session import get_db
from app.models import StaffSession

router = APIRouter(prefix="/v1/admin/auth", tags=["admin-auth"])
Db = Annotated[Session, Depends(get_db)]


class LoginIn(BaseModel):
    # Plain string: staff identifiers may use internal domains (e.g. .local) that public email validation rejects.
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)
    otp: str | None = Field(default=None, max_length=10)


def _set_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        secure=s.cookie_secure,
        samesite="strict",
        max_age=s.session_ttl_minutes * 60,
        path="/",
    )


def session_payload(staff: Staff, token: str | None = None) -> dict:
    u = staff.user
    return {
        "user": {
            "id": str(u.id),
            "email": u.email,
            "name": u.full_name,
            "erp_user": u.erp_user,
            "erp_roles": u.erp_roles,
            "break_glass": u.is_break_glass,
            "mfa": bool(u.totp_secret_enc),
            "roles_synced_at": u.roles_synced_at.isoformat() if u.roles_synced_at else None,
        },
        "capabilities": sorted(staff.caps),
        "privileged": sorted(PRIVILEGED),
        "elevated_until": staff.session.elevated_until.isoformat() if staff.session.elevated_until else None,
        "csrf_token": security.derive_csrf_token(token) if token else None,
    }


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Db) -> dict:
    s = get_settings()
    check_rate(
        db, "login", security.client_fingerprint(request), s.login_rate_limit, s.login_rate_window_seconds
    )
    db.commit()
    user = authenticate(db, request, body.email, body.password, body.otp)
    if security.needs_rehash(user.password_hash):
        user.password_hash = security.hash_password(body.password)
    token, record = open_session(db, request, user)
    audit.record(
        db,
        actor=user,
        action="auth.login",
        entity="staff_user",
        entity_id=user.id,
        fingerprint=record.ip_fingerprint,
    )
    db.commit()
    _set_cookie(response, token)
    from app.auth import capabilities_for

    return session_payload(Staff(record, capabilities_for(db, user)), token)


@router.get("/session")
def session(request: Request, staff: Staff = Depends(current_staff)) -> dict:
    return session_payload(staff, request.cookies.get(SESSION_COOKIE))


@router.post("/logout")
def logout(response: Response, db: Db, staff: Staff = Depends(current_staff)) -> dict:
    staff.session.revoked_at = now()
    audit.record(db, actor=staff, action="auth.logout", entity="staff_user", entity_id=staff.id)
    db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


class ReauthIn(BaseModel):
    password: str = Field(min_length=1, max_length=256)
    otp: str | None = None


@router.post("/reauth")
def reauth(body: ReauthIn, request: Request, db: Db, staff: Staff = Depends(current_staff)) -> dict:
    check_rate(db, "reauth", security.client_fingerprint(request), 10, 900)
    if not security.verify_password(staff.user.password_hash, body.password) or not verify_totp(
        staff.user, body.otp
    ):
        audit.security_event(
            db, "reauth_failed", severity="medium", fingerprint=security.client_fingerprint(request)
        )
        db.commit()
        raise ApiError(401, "invalid_credentials", "Password or code is incorrect.")
    staff.session.elevated_until = now() + timedelta(minutes=ELEVATION_MINUTES)
    audit.record(db, actor=staff, action="auth.elevate", entity="staff_session", entity_id=staff.session.id)
    db.commit()
    return {"elevated_until": staff.session.elevated_until.isoformat()}


@router.post("/mfa/begin")
def mfa_begin(db: Db, staff: Staff = Depends(current_staff)) -> dict:
    if staff.user.totp_secret_enc:
        raise ApiError(409, "conflict", "Two-factor authentication is already enabled.")
    secret = pyotp.random_base32()
    uri = pyotp.TOTP(secret).provisioning_uri(name=staff.email, issuer_name="HONEISH Admin")
    return {"secret": secret, "otpauth_uri": uri}


class MfaConfirmIn(BaseModel):
    secret: str = Field(min_length=16, max_length=64)
    otp: str = Field(min_length=6, max_length=8)


@router.post("/mfa/confirm")
def mfa_confirm(body: MfaConfirmIn, db: Db, staff: Staff = Depends(current_staff)) -> dict:
    if not pyotp.TOTP(body.secret).verify(body.otp, valid_window=1):
        raise ApiError(422, "invalid_code", "That code did not match. Check your authenticator's clock.")
    staff.user.totp_secret_enc = security.encrypt(body.secret, _totp_key())
    audit.record(
        db, actor=staff, action="auth.mfa_enabled", entity="staff_user", entity_id=staff.id, severity="notice"
    )
    db.commit()
    return {"mfa": True}


@router.get("/sessions")
def my_sessions(db: Db, staff: Staff = Depends(require("security.manage"))) -> dict:
    rows = db.scalars(
        select(StaffSession)
        .where(StaffSession.revoked_at.is_(None), StaffSession.expires_at > now())
        .order_by(StaffSession.created_at.desc())
        .limit(200)
    )
    return {
        "items": [
            {
                "id": str(r.id),
                "user": r.user.email,
                "created_at": r.created_at.isoformat(),
                "expires_at": r.expires_at.isoformat(),
                "current": r.id == staff.session.id,
            }
            for r in rows
        ]
    }


@router.post("/sessions/{session_id}/revoke")
def revoke(session_id: str, db: Db, staff: Staff = Depends(require("security.manage"))) -> dict:
    r = db.get(StaffSession, session_id)
    if r is None:
        raise ApiError(404, "not_found", "Session not found.")
    r.revoked_at = now()
    audit.record(
        db,
        actor=staff,
        action="auth.revoke_session",
        entity="staff_session",
        entity_id=r.id,
        severity="notice",
    )
    db.commit()
    return {"ok": True}


@router.get("/capabilities")
def capabilities(_: Staff = Depends(current_staff)) -> dict:
    return {"items": [{"key": k, "label": v, "privileged": k in PRIVILEGED} for k, v in CAPABILITIES.items()]}
