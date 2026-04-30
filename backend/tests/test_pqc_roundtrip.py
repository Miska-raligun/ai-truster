from __future__ import annotations

from app.crypto import pqc


def test_keygen_sign_verify_roundtrip():
    public_key, secret_key = pqc.keygen()
    msg = b"the quick brown fox jumps over the lazy dog"
    signature = pqc.sign(secret_key, msg)
    assert pqc.verify(public_key, msg, signature)


def test_signature_rejects_tampered_message():
    public_key, secret_key = pqc.keygen()
    msg = b"original payload"
    signature = pqc.sign(secret_key, msg)
    assert not pqc.verify(public_key, msg + b"!", signature)


def test_signature_rejects_wrong_key():
    public_key_a, secret_key_a = pqc.keygen()
    public_key_b, _ = pqc.keygen()
    msg = b"payload"
    sig = pqc.sign(secret_key_a, msg)
    if public_key_a == public_key_b:
        # Astronomically unlikely; skip rather than create a false positive.
        return
    assert not pqc.verify(public_key_b, msg, sig)


def test_algorithm_name_advertises_backend():
    name = pqc.algorithm_name()
    assert name in {"ML-DSA-65", "HMAC-SHA512-FALLBACK-NOT-PQC"}
