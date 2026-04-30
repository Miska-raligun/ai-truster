"""Build the manifest dict that gets canonicalized and signed."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_manifest(
    *,
    issuer: str,
    mode: str,
    key_id: str,
    alg: str,
    subject: dict[str, Any],
    detection: dict[str, Any] | None = None,
    declaration: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if mode not in {"auto_detect", "self_declared", "mixed"}:
        raise ValueError(f"Invalid mode: {mode}")
    if mode in {"auto_detect", "mixed"} and detection is None:
        raise ValueError("detection required for this mode")
    if mode in {"self_declared", "mixed"} and declaration is None:
        raise ValueError("declaration required for this mode")

    manifest: dict[str, Any] = {
        "version": "1.0",
        "issuer": issuer,
        "mode": mode,
        "subject": subject,
        "issued_at": _now_iso(),
        "key_id": key_id,
        "alg": alg,
    }
    if detection is not None:
        manifest["ai_detection"] = detection
    if declaration is not None:
        manifest["self_declaration"] = declaration
    return manifest
