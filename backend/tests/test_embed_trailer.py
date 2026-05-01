from __future__ import annotations

import json

from app.crypto import canonical
from app.manifest.embed import trailer


def test_embed_extract_roundtrip():
    original = b"%PDF-1.7 fake content with binary \x00\x01\x02 bytes %%EOF"
    manifest = {"version": "1.0", "subject": {"sha256": "a" * 64}, "z": [1, 2, 3]}
    canon = canonical.canonicalize(manifest)
    signature = b"\xde\xad\xbe\xef" * 50

    embedded = trailer.embed(original, canon, signature)
    assert embedded.startswith(original)
    assert trailer.has_trailer(embedded)

    payload = trailer.extract(embedded)
    assert payload is not None
    assert payload.original == original
    assert payload.manifest_canonical == canon
    assert payload.signature == signature
    assert json.loads(payload.manifest_canonical.decode("utf-8")) == manifest


def test_extract_returns_none_for_unsigned():
    assert trailer.extract(b"plain bytes with no trailer") is None
    assert trailer.extract(b"") is None
    assert not trailer.has_trailer(b"AITRSTR1ENDish")


def test_extract_handles_truncation():
    original = b"hello"
    canon = canonical.canonicalize({"a": 1})
    sig = b"signed"
    embedded = trailer.embed(original, canon, sig)
    # Drop one byte → trailer_total_len no longer matches; extract must refuse.
    assert trailer.extract(embedded[:-1]) is None


def test_zip_family_detection():
    zip_bytes = b"PK\x03\x04" + b"rest of zip"
    assert trailer.is_zip_family(zip_bytes)
    assert not trailer.is_zip_family(b"plain text")
