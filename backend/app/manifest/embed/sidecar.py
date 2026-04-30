"""Generic .truster.json sidecar.

Always emitted (in addition to any embedded copy) so verifiers never need to
parse the original file format. The sidecar is a JSON document containing the
manifest and its detached PQC signature, both base64-encoded where binary.
"""
from __future__ import annotations

import base64
import json
from typing import Any


def build_sidecar(*, manifest: dict[str, Any], signature: bytes) -> bytes:
    payload = {
        "format": "ai-truster/sidecar/1.0",
        "manifest": manifest,
        "signature_b64": base64.b64encode(signature).decode("ascii"),
    }
    return json.dumps(payload, indent=2, sort_keys=False).encode("utf-8")


def parse_sidecar(blob: bytes) -> tuple[dict[str, Any], bytes]:
    data = json.loads(blob.decode("utf-8"))
    if data.get("format") != "ai-truster/sidecar/1.0":
        raise ValueError("Unrecognised sidecar format")
    if "manifest" not in data or "signature_b64" not in data:
        raise ValueError("Sidecar is missing required fields")
    signature = base64.b64decode(data["signature_b64"].encode("ascii"))
    return data["manifest"], signature
