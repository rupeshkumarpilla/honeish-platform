"""Staff authentication (sessions, MFA, re-auth for privileged actions) and capability checks.

Capabilities are derived from the ERPNext roles synced onto the staff user, mapped via `role_capability`.
The break-glass account (bootstrap) holds every capability and must use MFA once enrolled.
"""

from collections.abc import Callable
from datetime import timedelta

import pyotp
from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit, security
from app.core.capabilities import ALL, PRIVILEGED
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.util import now
from app.db.session import get_db
from app.models import RoleCapability, StaffSession, StaffUser

SESSION_COOKIE = "honeish_staff"
CSRF_HEADER = "x-csrf-token"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
ELEVATION_MINUTES = 15
LOCKOUT_THRESHOLD = 8
LOCKOUT_MINUTES = 15


def capabilities_for(db: Session, user: StaffUser) -> set[str]:
    if user.is_break_glass:
        return set(ALL)
    if not user.erp_roles:
        return set()
    rows = db.scalars(select(RoleCapability).where(RoleCapability.erp_role.in_(user.erp_roles)))
    caps: set[str] = set()
    for row in rows:
        caps.update(row.capabilities)
    return caps


def _totp_key() -> bytes:
    return security.derive_key("totp")


def verify_totp(user: StaffUser, code: str | None) -> bool:
    if not user.totp_secret_enc:
        return True
    secret = security.decrypt(user.totp_secret_enc, _totp_key())
    return bool(code) and pyotp.TOTP(secret).verify(code, valid_window=1)


def authenticate(db: Session, request: Request, email: str, password: str, otp: str | None) -> StaffUser:
    fp = security.client_fingerprint(request)
    user = db.scalar(select(StaffUser).where(StaffUser.email == email.lower()))
    if user and user.locked_until and user.locked_until > now():
        audit.security_event(db, "login_locked", severity="medium", fingerprint=fp)
        db.commit()
        raise ApiError(401, "invalid_credentials", "Email, password or code is incorrect.")
    ok = security.verify_password(user.password_hash if user else None, password)
    if ok and user and user.is_active and verify_totp(user, otp):
        user.failed_logins = 0
        user.locked_until = None
        user.last_login_at = now()
        return user
    if user:
        user.failed_logins += 1
        if user.failed_logins >= LOCKOUT_THRESHOLD:
            user.locked_until = now() + timedelta(minutes=LOCKOUT_MINUTES)
            audit.security_event(
                db, "account_locked", severity="high", fingerprint=fp, detail={"user": str(user.id)}
            )
    audit.security_event(db, "login_failed", fingerprint=fp)
    db.commit()
    raise ApiError(401, "invalid_credentials", "Email, password or code is incorrect.")


def open_session(db: Session, request: Request, user: StaffUser) -> tuple[str, StaffSession]:
    token = security.new_token()
    record = StaffSession(
        user_id=user.id,
        token_hash=security.token_digest(token),
        expires_at=now() + timedelta(minutes=get_settings().session_ttl_minutes),
        elevated_until=now() + timedelta(minutes=ELEVATION_MINUTES),
        ip_fingerprint=security.client_fingerprint(request),
    )
    db.add(record)
    return token, record


def current_session(request: Request, db: Session = Depends(get_db)) -> StaffSession:
    token = request.cookies.get(SESSION_COOKIE)
    record = None
    if token:
        record = db.scalar(
            select(StaffSession).where(StaffSession.token_hash == security.token_digest(token))
        )
    if (
        record is None
        or record.revoked_at is not None
        or record.expires_at <= now()
        or not record.user.is_active
    ):
        raise ApiError(401, "unauthorized", "Sign in to continue.")
    if request.method not in SAFE_METHODS:
        sent = request.headers.get(CSRF_HEADER, "")
        if not sent or not security.constant_time_equal(sent, security.derive_csrf_token(token)):
            raise ApiError(403, "csrf_failed", "Missing or invalid CSRF token.")
    return record


class Staff:
    """The signed-in staff member plus their effective capabilities for this request."""

    def __init__(self, session: StaffSession, caps: set[str]) -> None:
        self.session = session
        self.user = session.user
        self.caps = caps
        self.id = self.user.id
        self.email = self.user.email

    def can(self, cap: str) -> bool:
        return cap in self.caps


def current_staff(record: StaffSession = Depends(current_session), db: Session = Depends(get_db)) -> Staff:
    return Staff(record, capabilities_for(db, record.user))


def require(*caps: str) -> Callable[..., Staff]:
    """All listed capabilities are required. Privileged ones also need an elevated (recently re-authenticated) session."""

    def checker(staff: Staff = Depends(current_staff)) -> Staff:
        missing = [c for c in caps if not staff.can(c)]
        if missing:
            raise ApiError(403, "forbidden", "You do not have permission to do this.", {"missing": missing})
        if PRIVILEGED.intersection(caps):
            until = staff.session.elevated_until
            if until is None or until <= now():
                raise ApiError(403, "reauth_required", "Confirm your password to continue.")
        return staff

    return checker


def require_any(*caps: str) -> Callable[..., Staff]:
    def checker(staff: Staff = Depends(current_staff)) -> Staff:
        if not any(staff.can(c) for c in caps):
            raise ApiError(403, "forbidden", "You do not have permission to do this.")
        return staff

    return checker
