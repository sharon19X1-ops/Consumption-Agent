"""SMS + WhatsApp delivery via Twilio.

A monthly report is too long for one SMS; we send a short summary with a
pointer to the full report (email / committed artifact).
"""
from __future__ import annotations

import httpx

from consumption_agent.config import env


def _summary(markdown: str, limit: int = 1400) -> str:
    # First lines up to the detail table, trimmed to SMS-friendly length.
    head = []
    for line in markdown.splitlines():
        if line.startswith("## Detail"):
            break
        head.append(line)
    text = "\n".join(head).strip()
    return text[:limit]


def _twilio_send(from_: str, to: str, body: str) -> str:
    sid = env("TWILIO_ACCOUNT_SID")
    resp = httpx.post(
        f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
        auth=(sid, env("TWILIO_AUTH_TOKEN")),
        data={"From": from_, "To": to, "Body": body},
        timeout=30,
    )
    resp.raise_for_status()
    return to


def send_sms(subject: str, markdown: str) -> str:
    to = _twilio_send(env("TWILIO_FROM"), env("REPORT_SMS_TO"),
                      f"{subject}\n\n{_summary(markdown)}")
    return f"sms: sent to {to} via Twilio"


def send_whatsapp(subject: str, markdown: str) -> str:
    from_ = env("TWILIO_FROM")
    if not from_.startswith("whatsapp:"):
        from_ = f"whatsapp:{from_}"
    to = _twilio_send(from_, env("REPORT_WHATSAPP_TO"),
                      f"{subject}\n\n{_summary(markdown)}")
    return f"whatsapp: sent to {to} via Twilio"
