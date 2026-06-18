"""Email delivery — SendGrid if configured, else SMTP."""
from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import httpx

from consumption_agent.config import env


def send_email(subject: str, markdown: str, html: str) -> str:
    to_addr = env("REPORT_EMAIL_TO")
    from_addr = env("REPORT_EMAIL_FROM") or "consumption-agent@localhost"

    if env("SENDGRID_API_KEY"):
        return _send_sendgrid(subject, html, to_addr, from_addr)
    if env("SMTP_HOST"):
        return _send_smtp(subject, markdown, html, to_addr, from_addr)
    return "email: skipped (no SENDGRID_API_KEY or SMTP_HOST)"


def _send_sendgrid(subject: str, html: str, to_addr: str, from_addr: str) -> str:
    resp = httpx.post(
        "https://api.sendgrid.com/v3/mail/send",
        headers={"Authorization": f"Bearer {env('SENDGRID_API_KEY')}"},
        json={
            "personalizations": [{"to": [{"email": to_addr}]}],
            "from": {"email": from_addr},
            "subject": subject,
            "content": [{"type": "text/html", "value": html}],
        },
        timeout=30,
    )
    resp.raise_for_status()
    return f"email: sent to {to_addr} via SendGrid"


def _send_smtp(subject, markdown, html, to_addr, from_addr) -> str:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to_addr
    msg.attach(MIMEText(markdown, "plain"))
    msg.attach(MIMEText(html, "html"))

    host = env("SMTP_HOST")
    port = int(env("SMTP_PORT") or 587)
    with smtplib.SMTP(host, port, timeout=30) as server:
        server.starttls()
        if env("SMTP_USER"):
            server.login(env("SMTP_USER"), env("SMTP_PASS"))
        server.send_message(msg)
    return f"email: sent to {to_addr} via SMTP {host}:{port}"
