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
    token, dev_code = await otp_module.request_otp(session, email)
    assert dev_code == captured["code"]  # SMTP unset -> dev_code surfaced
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


async def test_embedded_verify_without_sidecar(session):
    text = b"%PDF-1.7\nA fake PDF body that ends with EOF marker.\n%%EOF"
    result = await certify_service.certify(
        session=session,
        file_bytes=text,
        filename="doc.pdf",
        mime_type="application/pdf",
        mode="auto_detect",
        issuer="test.local",
    )
    assert result["embed_supported"] is True
    assert result["embed_skip_reason"] is None
    embedded = result["embedded_bytes"]
    assert embedded.startswith(text), "trailer should be appended after the original bytes"

    verify = await certify_service.verify_file(session=session, file_bytes=embedded)
    assert verify["valid"] is True
    assert verify["source"] == "embedded"


async def test_text_file_skips_trailer(session):
    text = b"This is a plain text document. Trailer would show as garbage."
    result = await certify_service.certify(
        session=session,
        file_bytes=text,
        filename="note.txt",
        mime_type="text/plain",
        mode="auto_detect",
        issuer="test.local",
    )
    assert result["embed_supported"] is False
    assert result["embed_skip_reason"] == "text_format"
    # Embedded copy must equal the original — no extra bytes appended.
    assert result["embedded_bytes"] == text


async def test_embedded_then_tampered_fails(session):
    text = b"\xff\xd8\xff\xe0 fake jpeg \xff\xd9"
    result = await certify_service.certify(
        session=session,
        file_bytes=text,
        filename="img.jpg",
        mime_type="image/jpeg",
        mode="auto_detect",
        issuer="test.local",
    )
    embedded = bytearray(result["embedded_bytes"])
    embedded[0] ^= 0xAA  # flip a bit in the original data
    verify = await certify_service.verify_file(session=session, file_bytes=bytes(embedded))
    assert verify["valid"] is False
    assert verify["hash_match"] is False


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
