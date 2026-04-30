"""Orchestrates the full certify pipeline: hash -> (detect|declare) -> sign -> persist."""
from __future__ import annotations

import base64
import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from ..crypto import canonical, keystore, pqc
from ..declarations import otp as otp_module
from ..detectors import router as detector_router
from ..manifest import builder as manifest_builder
from ..manifest.embed import sidecar as sidecar_mod
from ..models import DeclarationRecord, DetectionRecord, FileRecord, ManifestRecord


class CertifyError(Exception):
    pass


def _hashes(data: bytes) -> tuple[str, str]:
    return hashlib.sha256(data).hexdigest(), hashlib.sha3_256(data).hexdigest()


async def certify(
    *,
    session: AsyncSession,
    file_bytes: bytes,
    filename: str,
    mime_type: str,
    mode: str,
    issuer: str,
    declarant_email: str | None = None,
    declarant_name: str | None = None,
    claim: str | None = None,
    statement: str | None = None,
    voucher: str | None = None,
) -> dict[str, Any]:
    if mode not in {"auto_detect", "self_declared", "mixed"}:
        raise CertifyError(f"Unknown mode: {mode}")

    sha256, sha3 = _hashes(file_bytes)
    subject = {
        "filename": filename,
        "mime_type": mime_type,
        "size_bytes": len(file_bytes),
        "sha256": sha256,
        "sha3_256": sha3,
    }

    detection_dict: dict | None = None
    detection_outcomes = []
    if mode in {"auto_detect", "mixed"}:
        detection_outcomes = await detector_router.run_detectors(
            file_bytes=file_bytes, mime_type=mime_type, filename=filename
        )
        detection_dict = detector_router.aggregate(detection_outcomes)

    declaration_dict: dict | None = None
    if mode in {"self_declared", "mixed"}:
        if not declarant_email or not voucher or not claim:
            raise CertifyError("self_declared mode requires declarant_email, claim, and OTP voucher")
        if not otp_module.verify_voucher(voucher, declarant_email):
            raise CertifyError("OTP voucher is invalid or expired — verify your email again")
        if claim not in {"human_authored_no_ai", "human_authored_with_ai_assist", "other"}:
            raise CertifyError("claim must be one of: human_authored_no_ai, human_authored_with_ai_assist, other")
        declaration_dict = {
            "declarant": {
                "display_name": declarant_name or "anonymous",
                "email_hash_sha256": otp_module.email_hash(declarant_email),
                "verified_via": "email_otp",
            },
            "claim": claim,
            "statement": (statement or "").strip(),
            "claimed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }

    key_record = await keystore.ensure_active_key(session)
    manifest = manifest_builder.build_manifest(
        issuer=issuer,
        mode=mode,
        key_id=key_record.key_id,
        alg=key_record.alg,
        subject=subject,
        detection=detection_dict,
        declaration=declaration_dict,
    )

    payload = canonical.canonicalize(manifest)
    secret_key = keystore.load_secret_key(key_record)
    signature = pqc.sign(secret_key, payload)
    signature_b64 = base64.b64encode(signature).decode("ascii")

    file_row = await session.get(FileRecord, sha256)
    if file_row is None:
        file_row = FileRecord(
            sha256=sha256,
            sha3_256=sha3,
            mime_type=mime_type,
            size=len(file_bytes),
            original_filename=filename,
        )
        session.add(file_row)

    session.add(
        ManifestRecord(
            file_sha256=sha256,
            mode=mode,
            manifest_json=json.dumps(manifest, sort_keys=True),
            signature_b64=signature_b64,
            key_id=key_record.key_id,
            alg=key_record.alg,
        )
    )

    for outcome in detection_outcomes:
        session.add(
            DetectionRecord(
                file_sha256=sha256,
                provider=outcome.provider,
                verdict=outcome.verdict,
                confidence=str(outcome.confidence),
                raw_json=json.dumps(outcome.raw, sort_keys=True),
            )
        )

    if declaration_dict is not None and declarant_email is not None:
        session.add(
            DeclarationRecord(
                file_sha256=sha256,
                declarant_name=declarant_name or "anonymous",
                declarant_email_hash=otp_module.email_hash(declarant_email),
                verified_via="email_otp",
                claim=claim or "",
                statement=(statement or "").strip(),
            )
        )

    await session.commit()

    sidecar_bytes = sidecar_mod.build_sidecar(manifest=manifest, signature=signature)
    return {
        "manifest": manifest,
        "signature_b64": signature_b64,
        "sidecar_bytes": sidecar_bytes,
        "key": {
            "key_id": key_record.key_id,
            "alg": key_record.alg,
            "public_key_b64": key_record.public_key_b64,
            "is_post_quantum": pqc.is_post_quantum(),
        },
    }


async def verify_with_sidecar(
    *, session: AsyncSession, file_bytes: bytes, sidecar_bytes: bytes
) -> dict[str, Any]:
    manifest, signature = sidecar_mod.parse_sidecar(sidecar_bytes)
    actual_sha = hashlib.sha256(file_bytes).hexdigest()
    subject = manifest.get("subject") or {}
    sha_match = actual_sha == subject.get("sha256")

    key_id = manifest.get("key_id")
    if not key_id:
        return {"valid": False, "reason": "manifest is missing key_id"}

    key_record = await keystore.get_key(session, key_id)
    if key_record is None:
        return {"valid": False, "reason": f"unknown signing key: {key_id}"}

    public_key = keystore.load_public_key(key_record)
    payload = canonical.canonicalize(manifest)
    sig_ok = pqc.verify(public_key, payload, signature)

    return {
        "valid": bool(sig_ok and sha_match),
        "signature_valid": sig_ok,
        "hash_match": sha_match,
        "actual_sha256": actual_sha,
        "manifest": manifest,
        "key": {
            "key_id": key_record.key_id,
            "alg": key_record.alg,
            "is_post_quantum": pqc.is_post_quantum() and key_record.alg.startswith("ML-DSA"),
        },
    }
