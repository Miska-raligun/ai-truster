from __future__ import annotations

from app.crypto.canonical import canonicalize


def test_object_keys_are_sorted():
    a = canonicalize({"b": 1, "a": 2})
    b = canonicalize({"a": 2, "b": 1})
    assert a == b == b'{"a":2,"b":1}'


def test_nested_objects_are_canonical():
    payload = {"outer": {"z": 1, "a": [3, 2, 1]}}
    assert canonicalize(payload) == b'{"outer":{"a":[3,2,1],"z":1}}'


def test_string_escapes():
    out = canonicalize({"k": 'hi "x"\n'})
    assert out == b'{"k":"hi \\"x\\"\\n"}'


def test_booleans_and_null():
    assert canonicalize({"a": True, "b": False, "c": None}) == b'{"a":true,"b":false,"c":null}'
