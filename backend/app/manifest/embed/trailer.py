"""Embed an AI Truster manifest + PQC signature as a trailer at the end of any file.

Layout (appended verbatim to the original bytes):

    \\nAITRSTR1                             (8 bytes magic header)
    uint32 BE: manifest_len  (= N)
    N bytes : canonical-JSON manifest (RFC 8785 / JCS)
    uint32 BE: signature_len (= M)
    M bytes : detached PQC signature
    uint32 BE: trailer_total_len (= 31 + N + M)   <- self-check
    AITRSTR1END                              (11 bytes magic footer)

Total trailer length = 31 + N + M.

The original file is kept *unchanged* before the magic header. This works
silently for PDF, JPEG, PNG, MP4/MOV, MP3, WAV, OGG and most "structured"
formats whose parsers stop at their own end-of-file marker. For text files
the trailer is visible at the end of the document but the original content
is fully preserved at the start.

For ZIP-based formats (DOCX, XLSX, PPTX, ZIP itself) the End Of Central
Directory record must sit at the very end, so trailer-embedding will break
the archive — callers should fall back to the sidecar in that case.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Optional

MAGIC_HEAD = b"\nAITRSTR1"  # 9 bytes
MAGIC_FOOT = b"AITRSTR1END"  # 11 bytes

assert len(MAGIC_HEAD) == 9
assert len(MAGIC_FOOT) == 11

_FOOTER_FIXED_LEN = 4 + len(MAGIC_FOOT)  # uint32 trailer_total_len + magic_foot


def _u32(n: int) -> bytes:
    return struct.pack(">I", n)


def _read_u32(b: bytes, offset: int) -> int:
    return struct.unpack(">I", b[offset : offset + 4])[0]


@dataclass
class TrailerPayload:
    original: bytes
    manifest_canonical: bytes
    signature: bytes


# ZIP-family magic. End Of Central Directory record's "EOCD" signature
# must be near the end of the file; appending breaks discovery.
_ZIP_MAGIC = b"PK\x03\x04"


def is_zip_family(file_bytes: bytes) -> bool:
    return file_bytes.startswith(_ZIP_MAGIC)


# MIME types whose canonical viewer is a text editor — trailer bytes would
# be visible as garbage. Includes structured text (json/xml/yaml) and
# image/svg+xml because users routinely view its source.
_TEXT_MIMES = {
    "application/json",
    "application/xml",
    "application/javascript",
    "application/x-javascript",
    "application/x-yaml",
    "application/yaml",
    "application/x-toml",
    "image/svg+xml",
}

# Filename extensions for text formats — used when MIME is unreliable.
_TEXT_EXTENSIONS = {
    "txt", "md", "markdown", "rst", "csv", "tsv", "log", "json", "jsonl",
    "yaml", "yml", "toml", "ini", "cfg", "conf", "properties",
    "xml", "html", "htm", "svg",
    "py", "js", "ts", "tsx", "jsx", "mjs", "cjs", "css", "scss", "less",
    "rs", "go", "c", "h", "cpp", "cc", "hpp", "java", "kt", "scala", "swift",
    "rb", "php", "pl", "lua", "sh", "bash", "zsh", "fish", "ps1",
    "sql", "graphql", "gql", "dockerfile", "tf", "hcl",
}


def is_text_format(*, mime_type: str | None, filename: str | None) -> bool:
    mt = (mime_type or "").lower()
    if mt.startswith("text/"):
        return True
    if mt in _TEXT_MIMES:
        return True
    if filename:
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext in _TEXT_EXTENSIONS:
            return True
    return False


def reason_to_skip_trailer(*, file_bytes: bytes, mime_type: str | None, filename: str | None) -> str | None:
    """Returns a short reason string if trailer-embedding is unsafe, else None."""
    if is_zip_family(file_bytes):
        return "zip_archive"
    if is_text_format(mime_type=mime_type, filename=filename):
        return "text_format"
    return None


def embed(original: bytes, manifest_canonical: bytes, signature: bytes) -> bytes:
    """Return ``original`` with the trailer appended."""

    n, m = len(manifest_canonical), len(signature)
    trailer_body = MAGIC_HEAD + _u32(n) + manifest_canonical + _u32(m) + signature
    trailer_total_len = len(trailer_body) + _FOOTER_FIXED_LEN
    return original + trailer_body + _u32(trailer_total_len) + MAGIC_FOOT


def has_trailer(file_bytes: bytes) -> bool:
    """Cheap check: file ends with the magic footer."""
    return len(file_bytes) >= len(MAGIC_FOOT) and file_bytes.endswith(MAGIC_FOOT)


def extract(file_bytes: bytes) -> Optional[TrailerPayload]:
    """Parse and return the trailer payload, or ``None`` if not present / malformed."""
    if not has_trailer(file_bytes):
        return None

    total_len = len(file_bytes)
    foot_off = total_len - len(MAGIC_FOOT)
    len_off = foot_off - 4
    if len_off < 0:
        return None

    trailer_total_len = _read_u32(file_bytes, len_off)
    if trailer_total_len <= _FOOTER_FIXED_LEN + len(MAGIC_HEAD):
        return None
    if trailer_total_len > total_len:
        return None

    head_off = total_len - trailer_total_len
    if file_bytes[head_off : head_off + len(MAGIC_HEAD)] != MAGIC_HEAD:
        return None

    cur = head_off + len(MAGIC_HEAD)
    if cur + 4 > len_off:
        return None
    manifest_len = _read_u32(file_bytes, cur)
    cur += 4
    if cur + manifest_len + 4 > len_off:
        return None
    manifest_bytes = file_bytes[cur : cur + manifest_len]
    cur += manifest_len
    sig_len = _read_u32(file_bytes, cur)
    cur += 4
    if cur + sig_len != len_off:
        return None
    signature = file_bytes[cur : cur + sig_len]

    original = file_bytes[:head_off]
    return TrailerPayload(original=original, manifest_canonical=manifest_bytes, signature=signature)
