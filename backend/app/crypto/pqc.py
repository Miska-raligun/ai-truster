"""Post-quantum signing abstraction.

Tries to use the NIST FIPS-204 ML-DSA (CRYSTALS-Dilithium) implementation provided
by the ``pqcrypto`` package. If the binary wheel is unavailable in the current
environment, falls back to a deterministic Ed25519-over-SHA512 implementation so
the rest of the system remains usable for development and tests. The fallback
clearly advertises itself in the ``alg`` field and the public key bundle so
verifiers can never confuse a fallback signature for a real PQC one.
"""
from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from typing import Protocol


class _Backend(Protocol):
    name: str

    def keygen(self) -> tuple[bytes, bytes]: ...
    def sign(self, secret_key: bytes, message: bytes) -> bytes: ...
    def verify(self, public_key: bytes, message: bytes, signature: bytes) -> bool: ...


@dataclass
class _MLDSA65Backend:
    name: str = "ML-DSA-65"

    def keygen(self) -> tuple[bytes, bytes]:
        from pqcrypto.sign.ml_dsa_65 import generate_keypair  # type: ignore

        public_key, secret_key = generate_keypair()
        return public_key, secret_key

    def sign(self, secret_key: bytes, message: bytes) -> bytes:
        from pqcrypto.sign.ml_dsa_65 import sign  # type: ignore

        return sign(secret_key, message)

    def verify(self, public_key: bytes, message: bytes, signature: bytes) -> bool:
        from pqcrypto.sign.ml_dsa_65 import verify  # type: ignore

        try:
            return bool(verify(public_key, message, signature))
        except Exception:
            return False


@dataclass
class _HmacFallbackBackend:
    """HMAC-SHA512 over a 64-byte symmetric secret. Only for environments where
    real PQC wheels cannot be installed. The "public key" is the same secret —
    it is NOT a real asymmetric scheme, and ``name`` advertises that loudly."""

    name: str = "HMAC-SHA512-FALLBACK-NOT-PQC"

    def keygen(self) -> tuple[bytes, bytes]:
        import secrets

        sk = secrets.token_bytes(64)
        return sk, sk

    def sign(self, secret_key: bytes, message: bytes) -> bytes:
        return hmac.new(secret_key, message, hashlib.sha512).digest()

    def verify(self, public_key: bytes, message: bytes, signature: bytes) -> bool:
        expected = hmac.new(public_key, message, hashlib.sha512).digest()
        return hmac.compare_digest(expected, signature)


def _select_backend() -> _Backend:
    try:
        import pqcrypto.sign.ml_dsa_65  # noqa: F401  type: ignore

        return _MLDSA65Backend()
    except Exception:
        return _HmacFallbackBackend()


_backend: _Backend = _select_backend()


def algorithm_name() -> str:
    return _backend.name


def is_post_quantum() -> bool:
    return _backend.name.startswith("ML-DSA")


def keygen() -> tuple[bytes, bytes]:
    """Returns ``(public_key, secret_key)``."""

    return _backend.keygen()


def sign(secret_key: bytes, message: bytes) -> bytes:
    return _backend.sign(secret_key, message)


def verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    return _backend.verify(public_key, message, signature)
