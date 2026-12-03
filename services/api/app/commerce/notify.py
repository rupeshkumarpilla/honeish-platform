"""Provider-independent notifications. The only active channel is the development mailbox (MailMessage rows):
nothing is sent to anyone until the owner approves a delivery provider. Demo recipients are always suppressed."""

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import MailMessage

TEMPLATES = {
    "verify_email": (
        "Confirm your HONEISH account",
        "Confirm your email address to finish creating your account:\n{link}\n\nThis link expires in 48 hours.",
    ),
    "password_reset": (
        "Reset your HONEISH password",
        "Use this link to choose a new password:\n{link}\n\nIf you did not ask for this, ignore this email.",
    ),
    "order_confirmation": (
        "Order {number} received",
        "Thank you. We have received order {number} for {total}.\nTrack it here: {link}",
    ),
    "payment_failed": (
        "Payment for order {number} did not go through",
        "Your payment for order {number} was not completed. You can try again: {link}",
    ),
    "order_shipped": (
        "Order {number} is on its way",
        "Your order {number} has been dispatched with {carrier}. Tracking number: {tracking}.\n{link}",
    ),
    "order_delivered": (
        "Order {number} delivered",
        "Your order {number} has been delivered. We hope you enjoy it.",
    ),
    "order_cancelled": ("Order {number} cancelled", "Order {number} has been cancelled. {note}"),
    "refund_processed": (
        "Refund for order {number}",
        "We have processed a refund of {amount} for order {number}.",
    ),
}


def send(db: Session, to: str, template: str, related: dict | None = None, **vars: str) -> MailMessage:
    subject, body = TEMPLATES[template]
    demo = to.endswith("@example.com") or to.endswith(".invalid") or (related or {}).get("demo")
    msg = MailMessage(
        to=to,
        subject=subject.format(**vars),
        body=body.format(**vars),
        template=template,
        status="suppressed" if demo else "recorded",
        provider="dev-mailbox",
        related=related or {},
    )
    db.add(msg)
    return msg


def link(path: str) -> str:
    return f"{get_settings().site_url.rstrip('/')}{path}"
