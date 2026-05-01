"""Email OTP issuance + verification for self-declared certifications.

Flow:
  1. POST /api/otp/request {email}    -> creates a 6-digit code, mails it, returns a {token}.
  2. POST /api/otp/confirm {token, code}  -> consumes the challenge if code matches, returns a
     short-lived bearer voucher the certify endpoint accepts as proof of email ownership.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import OtpChallenge
from ..settings import get_settings
from . import mailer

CLAIM_VOUCHER_VERSION = "v1"


def _hash(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def email_hash(email: str) -> str:
    return _hash(email.strip().lower())


async def request_otp(session: AsyncSession, email: str) -> tuple[str, str | None]:
    """Issue an OTP. Returns ``(token, dev_code)``.

    ``dev_code`` is None in production. If the server has no SMTP configured
    (i.e. local dev), we surface the code in the response so testers don't
    need to scrape stdout.
    """

    settings = get_settings()
    code = f"{secrets.randbelow(1_000_000):06d}"
    token = secrets.token_urlsafe(24)
    challenge = OtpChallenge(
        email=email.strip().lower(),
        code_hash=_hash(code),
        token=token,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.otp_ttl_seconds),
    )
    session.add(challenge)
    await session.commit()
    mailer.send_otp_email(email, code)
    dev_code = code if not settings.smtp_host else None
    return token, dev_code


async def confirm_otp(session: AsyncSession, token: str, code: str) -> str:
    """Consume the OTP and return a voucher string proving ownership of the email.

    Voucher format: ``<email_hash>.<expires_unix>.<hmac_hex>``. The HMAC binds
    the voucher to the active signing key id so vouchers can't cross instances.
    """

    settings = get_settings()
    challenge = await session.scalar(select(OtpChallenge).where(OtpChallenge.token == token))
    if challenge is None:
        raise ValueError("Unknown OTP token")
    if challenge.consumed_at is not None:
        raise ValueError("OTP token already used")
    expires_at = challenge.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise ValueError("OTP token expired")
    if not hmac.compare_digest(challenge.code_hash, _hash(code)):
        raise ValueError("Incorrect code")

    challenge.consumed_at = datetime.now(timezone.utc)
    await session.commit()

    voucher_expires = int((datetime.now(timezone.utc) + timedelta(minutes=30)).timestamp())
    payload = f"{email_hash(challenge.email)}.{voucher_expires}"
    secret = (settings.active_key_id + "voucher").encode("utf-8")
    sig = hmac.new(secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{CLAIM_VOUCHER_VERSION}.{payload}.{sig}"


def verify_voucher(voucher: str, email: str) -> bool:
    """Confirm a voucher matches a given email and is not expired."""

    settings = get_settings()
    try:
        version, hashed_email, expires_str, sig = voucher.split(".")
    except ValueError:
        return False
    if version != CLAIM_VOUCHER_VERSION:
        return False
    if hashed_email != email_hash(email):
        return False
    try:
        expires = int(expires_str)
    except ValueError:
        return False
    if expires < int(datetime.now(timezone.utc).timestamp()):
        return False
    payload = f"{hashed_email}.{expires_str}"
    secret = (settings.active_key_id + "voucher").encode("utf-8")
    expected = hmac.new(secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)
