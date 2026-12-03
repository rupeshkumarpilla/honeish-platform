"""Pure ASGI middleware: request id + access log, security headers, JSON-only writes, body-size limit."""

import json
import logging
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("honeish.access")

SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"cross-origin-opener-policy", b"same-origin"),
    (b"cross-origin-resource-policy", b"same-site"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=(), payment=()"),
    (b"cache-control", b"no-store"),
]
# JSON API: nothing may load or frame.
API_CSP = b"default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
DOCS_PATHS = {"/docs", "/docs/oauth2-redirect"}  # development only; these routes do not exist in production


MEDIA_CSP = b"default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; frame-ancestors 'self'"


def headers_for_path(path: str) -> list[tuple[bytes, bytes]]:
    if path.startswith("/media/"):
        return [(b"content-security-policy", MEDIA_CSP)]
    if path in DOCS_PATHS:
        return []  # Swagger UI loads its assets from a CDN
    return [(b"content-security-policy", API_CSP)]


HSTS = (b"strict-transport-security", b"max-age=31536000; includeSubDomains")
WRITE_METHODS = {"POST", "PUT", "PATCH"}
# Only these endpoints accept multipart uploads (each validates type and size itself).
UPLOAD_PATHS = ("/v1/admin/assets/upload", "/v1/public/applications", "/v1/connector/orders/")


def is_upload(path: str, method: str) -> bool:
    return method == "POST" and (
        path.startswith(UPLOAD_PATHS[0])
        or path == UPLOAD_PATHS[1]
        or (path.startswith("/v1/admin/assets/") and path.endswith("/versions"))
        or (path.startswith(UPLOAD_PATHS[2]) and path.endswith("/invoice"))
    )


async def _send_error(send: Send, status: int, code: str, message: str) -> None:
    body = json.dumps({"error": {"code": code, "message": message}}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
        }
    )
    await send({"type": "http.response.body", "body": body})


class _BodyTooLarge(Exception):
    pass


class ApiGuardMiddleware:
    def __init__(self, app: ASGIApp, *, max_body_bytes: int, max_upload_bytes: int, hsts: bool) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes
        self.max_upload_bytes = max_upload_bytes
        self.hsts = hsts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        started = time.perf_counter()
        status_holder = {"status": 500}
        headers = {k.decode().lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                status_holder["status"] = message["status"]
                existing = {k.lower() for k, _ in message.get("headers", [])}
                media = scope["path"].startswith("/media/")
                base = [
                    (k, b"SAMEORIGIN" if media and k == b"x-frame-options" else v)
                    for k, v in SECURITY_HEADERS
                    if k not in existing and not (media and k == b"cross-origin-resource-policy")
                ]
                extra = [
                    *base,
                    *headers_for_path(scope["path"]),
                    (b"x-request-id", request_id.encode()),
                ]
                if self.hsts:
                    extra.append(HSTS)
                message["headers"] = [*message.get("headers", []), *extra]
            await send(message)

        upload = is_upload(scope["path"], scope["method"])
        limit = self.max_upload_bytes if upload else self.max_body_bytes
        try:
            has_body = headers.get("content-length", "0") != "0" or "transfer-encoding" in headers
            if scope["method"] in WRITE_METHODS and has_body:
                media_type = headers.get("content-type", "").split(";")[0].strip().lower()
                allowed = {"application/json", "multipart/form-data"} if upload else {"application/json"}
                if media_type not in allowed:
                    await _send_error(
                        send_wrapper,
                        415,
                        "unsupported_media_type",
                        "Send JSON with Content-Type: application/json.",
                    )
                    return
                declared = headers.get("content-length")
                if declared and declared.isdigit() and int(declared) > limit:
                    await _send_error(
                        send_wrapper, 413, "payload_too_large", "The request body is too large."
                    )
                    return

            received = 0

            async def limited_receive() -> Message:
                nonlocal received
                message = await receive()
                if message["type"] == "http.request":
                    received += len(message.get("body", b""))
                    if received > limit:
                        raise _BodyTooLarge
                return message

            try:
                await self.app(scope, limited_receive, send_wrapper)
            except _BodyTooLarge:
                await _send_error(send_wrapper, 413, "payload_too_large", "The request body is too large.")
        finally:
            # Method, path (no query string), status, duration, request id. Never bodies, cookies or headers.
            logger.info(
                "%s %s %s %.1fms id=%s",
                scope["method"],
                scope["path"],
                status_holder["status"],
                (time.perf_counter() - started) * 1000,
                request_id,
            )
