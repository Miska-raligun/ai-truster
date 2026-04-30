"""SMTP delivery of OTP codes. Falls back to stdout when SMTP_HOST is empty —
useful in dev and CI; never in production."""
from __future__ import annotations

import smtplib
from email.message import EmailMessage

from ..settings import get_settings


def send_otp_email(to_email: str, code: str) -> None:
    settings = get_settings()
    body = (
        f"Your AI Truster verification code is: {code}\n\n"
        f"It expires in {settings.otp_ttl_seconds // 60} minutes.\n"
        "If you did not request this, you can ignore the message.\n"
    )

    if not settings.smtp_host:
        # Dev fallback — print to stdout so the developer can grab it.
        print(f"[otp:dev] to={to_email} code={code}")
        return

    msg = EmailMessage()
    msg["Subject"] = "Your AI Truster verification code"
    msg["From"] = settings.smtp_from
    msg["To"] = to_email
    msg.set_content(body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as smtp:
        smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(msg)
