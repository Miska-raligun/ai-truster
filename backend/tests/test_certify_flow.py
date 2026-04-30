from __future__ import annotations

import pytest

from app.db import SessionLocal, init_db
from app.declarations import otp as otp_module
from app.services import certify_service


@pytest.fixture
async def session():
    await init_db()
    async with SessionLocal() as s:
        yield s


async def test_auto_detect_certifies_text_file(session):
    text = b"This is a short test document. It has more than one sentence. Variation matters."
    result = await certify_service.certify(
        session=session,
        file_bytes=text,
        filename="sample.txt",
        mime_type="text/plain",
        mode="auto_detect",
        issuer="test.local",
    )
    manifest = result["manifest"]
    assert manifest["mode"] == "auto_detect"
    assert manifest["subject"]["filename"] == "sample.txt"
    assert "ai_detection" in manifest
    assert "self_declaration" not in manifest
    assert result["signature_b64"]
    verify = await certify_service.verify_with_sidecar(
        session=session, file_bytes=text, sidecar_bytes=result["sidecar_bytes"]
    )
    assert verify["valid"] is True
    assert verify["signature_valid"] is True
    assert verify["hash_match"] is True


async def test_self_declared_requires_voucher(session):
    text = b"Self-declared content."
    with pytest.raises(certify_service.CertifyError):
        await certify_service.certify(
            session=session,
            file_bytes=text,
            filename="x.txt",
            mime_type="text/plain",
            mode="self_declared",
            issuer="test.local",
            declarant_email="alice@example.com",
            claim="human_authored_no_ai",
            statement="Mine.",
            voucher=None,
        )


async def test_self_declared_full_flow(session, monkeypatch):
    captured = {}

    def fake_send(to_email: str, code: str) -> None:
        captured["email"] = to_email
        captured["code"] = code

    from app.declarations import mailer

    monkeypatch.setattr(mailer, "send_otp_email", fake_send)

    email = "alice@example.com"
    token = await otp_module.request_otp(session, email)
    voucher = await otp_module.confirm_otp(session, token, captured["code"])

    text = b"My original writing, certified human-authored."
    result = await certify_service.certify(
        session=session,
        file_bytes=text,
        filename="essay.txt",
        mime_type="text/plain",
        mode="self_declared",
        issuer="test.local",
        declarant_email=email,
        declarant_name="Alice",
        claim="human_authored_no_ai",
        statement="Written entirely by me.",
        voucher=voucher,
    )
    manifest = result["manifest"]
    assert manifest["mode"] == "self_declared"
    assert manifest["self_declaration"]["claim"] == "human_authored_no_ai"
    assert "ai_detection" not in manifest

    verify = await certify_service.verify_with_sidecar(
        session=session, file_bytes=text, sidecar_bytes=result["sidecar_bytes"]
    )
    assert verify["valid"] is True


async def test_tampered_file_fails_verification(session):
    text = b"Original payload one two three."
    result = await certify_service.certify(
        session=session,
        file_bytes=text,
        filename="t.txt",
        mime_type="text/plain",
        mode="auto_detect",
        issuer="test.local",
    )
    tampered = text + b" appended"
    verify = await certify_service.verify_with_sidecar(
        session=session, file_bytes=tampered, sidecar_bytes=result["sidecar_bytes"]
    )
    assert verify["valid"] is False
    assert verify["hash_match"] is False
