import hashlib
import hmac
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Request

from app.core.config import get_settings

_hasher = PasswordHasher()  # Argon2id with library-maintained defaults
# Verifying against this keeps login timing similar whether or not the email exists.
_DUMMY_HASH = _hasher.hash("timing-equaliser-not-a-real-password")

MIN_PASSWORD_LENGTH = 12


def hash_password(password: str) -> str:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def derive_csrf_token(session_token: str) -> str:
    """CSRF token bound to the session (keyed HMAC). Re-derivable from the HttpOnly cookie, so the same-origin
    admin UI can recover it after a reload without storing it in the browser. Useless without the cookie."""
    key = get_settings().secret_key.encode()
    return hmac.new(key, b"csrf:" + session_token.encode(), hashlib.sha256).hexdigest()


def constant_time_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def client_ip(request: Request) -> str:
    """Client address. X-Forwarded-For is honoured only for the configured number of trusted proxies,
    reading from the right so a client cannot spoof its address by sending its own header."""
    proxies = get_settings().trusted_proxy_count
    if proxies:
        forwarded = [
            part.strip() for part in request.headers.get("x-forwarded-for", "").split(",") if part.strip()
        ]
        if len(forwarded) >= proxies:
            return forwarded[-proxies]
    return request.client.host if request.client else "unknown"


def client_fingerprint(request: Request) -> str:
    """Keyed HMAC of the client IP: usable for rate limiting and abuse review, not reversible to the IP."""
    key = get_settings().secret_key.encode()
    return hmac.new(key, client_ip(request).encode(), hashlib.sha256).hexdigest()


def derive_key(purpose: str) -> bytes:
    """Per-purpose 32-byte key derived from the app secret (HMAC-SHA256), urlsafe-b64 for Fernet."""
    import base64

    raw = hmac.new(get_settings().secret_key.encode(), f"key:{purpose}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(raw)


def encrypt(value: str, key: bytes) -> str:
    from cryptography.fernet import Fernet

    return Fernet(key).encrypt(value.encode()).decode()


def decrypt(token: str, key: bytes) -> str:
    from cryptography.fernet import Fernet

    return Fernet(key).decrypt(token.encode()).decode()


def visitor_hash(request: Request, day: str) -> str:
    """Cookie-less analytics visitor id: rotates daily, cannot be reversed or linked across days."""
    material = f"{day}|{client_ip(request)}|{request.headers.get('user-agent', '')[:200]}"
    return hmac.new(derive_key("analytics"), material.encode(), hashlib.sha256).hexdigest()
