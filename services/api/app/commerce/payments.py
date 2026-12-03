"""Payment providers behind one interface. `simulated` is used for development and demos: it never moves money.
`razorpay` is implemented for sandbox use but stays inactive until the owner approves it and keys are configured.

Events from any provider arrive as signed webhooks and are applied exactly once (see orders.apply_payment_event)."""

import hashlib
import hmac
import json
import secrets
from typing import Protocol

import httpx

from app.core import security
from app.core.config import get_settings
from app.core.errors import ApiError
from app.models import Order, Payment


class Provider(Protocol):
    name: str

    def checkout(self, order: Order, payment: Payment) -> dict: ...
    def verify(self, body: bytes, headers: dict) -> list[dict]: ...


class SimulatedProvider:
    """Sandbox that mimics a hosted payment page + webhook. Outcomes are chosen on the simulator page."""

    name = "simulated"

    def checkout(self, order: Order, payment: Payment) -> dict:
        return {"provider": self.name, "redirect": f"/en/checkout/pay/{payment.provider_ref}"}

    def sign(self, body: bytes) -> str:
        return hmac.new(security.derive_key("simulated-payments"), body, hashlib.sha256).hexdigest()

    def event(self, payment: Payment, outcome: str, reason: str | None = None) -> tuple[bytes, str]:
        payload = {
            "id": f"evt_{secrets.token_hex(10)}",
            "type": f"payment.{outcome}",
            "payment_ref": payment.provider_ref,
            "amount": str(payment.amount),
            "currency": payment.currency,
            "reason": reason,
        }
        body = json.dumps(payload, separators=(",", ":")).encode()
        return body, self.sign(body)

    def verify(self, body: bytes, headers: dict) -> list[dict]:
        if not hmac.compare_digest(self.sign(body), headers.get("x-simulated-signature", "")):
            raise ApiError(401, "unauthorized", "Invalid signature.")
        e = json.loads(body)
        kind = {"payment.captured": "captured", "payment.failed": "failed", "payment.pending": "pending"}.get(
            e["type"]
        )
        return [{"event_id": e["id"], "ref": e["payment_ref"], "kind": kind, "payload": e}] if kind else []


class RazorpayProvider:  # pragma: no cover - requires sandbox keys and owner approval
    name = "razorpay"

    def __init__(self) -> None:
        s = get_settings()
        if not (s.razorpay_key_id and s.razorpay_key_secret and s.razorpay_webhook_secret):
            raise ApiError(503, "provider_unavailable", "Razorpay is not configured.")
        self.key, self.secret, self.whsec = (
            s.razorpay_key_id,
            s.razorpay_key_secret,
            s.razorpay_webhook_secret,
        )

    def checkout(self, order: Order, payment: Payment) -> dict:
        r = httpx.post(
            "https://api.razorpay.com/v1/orders",
            auth=(self.key, self.secret),
            timeout=15,
            json={
                "amount": int(payment.amount * 100),
                "currency": payment.currency,
                "receipt": order.number,
                "notes": {"payment_ref": payment.provider_ref},
            },
        )
        r.raise_for_status()
        return {
            "provider": self.name,
            "key_id": self.key,
            "razorpay_order_id": r.json()["id"],
            "amount": int(payment.amount * 100),
        }

    def verify(self, body: bytes, headers: dict) -> list[dict]:
        sig = hmac.new(self.whsec.encode(), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, headers.get("x-razorpay-signature", "")):
            raise ApiError(401, "unauthorized", "Invalid signature.")
        e = json.loads(body)
        ent = e.get("payload", {}).get("payment", {}).get("entity", {})
        kind = {
            "payment.captured": "captured",
            "payment.failed": "failed",
            "payment.authorized": "pending",
        }.get(e.get("event"))
        ref = (ent.get("notes") or {}).get("payment_ref")
        return (
            [
                {
                    "event_id": headers.get("x-razorpay-event-id") or ent.get("id"),
                    "ref": ref,
                    "kind": kind,
                    "payload": e,
                }
            ]
            if kind and ref
            else []
        )


def provider(name: str | None = None) -> Provider:
    name = name or get_settings().payment_provider
    return RazorpayProvider() if name == "razorpay" else SimulatedProvider()
