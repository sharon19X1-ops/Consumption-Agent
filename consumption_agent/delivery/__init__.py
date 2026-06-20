"""Report delivery channels."""
from __future__ import annotations

from consumption_agent.config import env
from consumption_agent.delivery.email import send_email
from consumption_agent.delivery.sms import send_sms, send_whatsapp


def deliver(subject: str, markdown: str, html: str) -> list[str]:
    """Deliver via every channel that has credentials. Returns status lines."""
    status: list[str] = []

    if env("REPORT_EMAIL_TO"):
        status.append(send_email(subject, markdown, html))
    if env("TWILIO_ACCOUNT_SID") and env("REPORT_SMS_TO"):
        status.append(send_sms(subject, markdown))
    if env("TWILIO_ACCOUNT_SID") and env("REPORT_WHATSAPP_TO"):
        status.append(send_whatsapp(subject, markdown))

    if not status:
        status.append("No delivery channel configured — report saved to disk only.")
    return status
