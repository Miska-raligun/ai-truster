"""RFC 8785 JSON Canonicalization (subset).

Provides a stable byte representation for signing. Implements the rules that
matter for our manifests: lexicographic sort of object keys, no insignificant
whitespace, ECMAScript-style number serialization for the integers/finite
floats we actually emit, and UTF-8 encoding without BOM.
"""
from __future__ import annotations

import math
from typing import Any


def _encode_string(s: str) -> str:
    out = ['"']
    for ch in s:
        cp = ord(ch)
        if ch == "\\" or ch == '"':
            out.append("\\" + ch)
        elif ch == "\b":
            out.append("\\b")
        elif ch == "\f":
            out.append("\\f")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif cp < 0x20:
            out.append(f"\\u{cp:04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _encode_number(n: float | int) -> str:
    if isinstance(n, bool):  # bool is a subclass of int — must short-circuit
        return "true" if n else "false"
    if isinstance(n, int):
        return str(n)
    if not math.isfinite(n):
        raise ValueError("Cannot canonicalize non-finite number")
    if n == 0:
        return "0"
    if n.is_integer() and abs(n) < 1e16:
        return str(int(n))
    return repr(n)


def _encode(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return _encode_number(value)
    if isinstance(value, str):
        return _encode_string(value)
    if isinstance(value, list):
        return "[" + ",".join(_encode(v) for v in value) + "]"
    if isinstance(value, dict):
        items = sorted(value.items(), key=lambda kv: kv[0])
        parts = [f"{_encode_string(k)}:{_encode(v)}" for k, v in items]
        return "{" + ",".join(parts) + "}"
    raise TypeError(f"Unsupported type for canonical JSON: {type(value).__name__}")


def canonicalize(value: Any) -> bytes:
    return _encode(value).encode("utf-8")
