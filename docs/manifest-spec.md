# Manifest specification (v1.0)

This document defines the JSON manifest that the signer canonicalises and
signs. Verifiers reproduce the exact byte string and check the signature with
the public key advertised in `key_id`.

## Top-level fields

| Field | Type | Notes |
|---|---|---|
| `version` | string | Always `"1.0"` for now |
| `issuer` | string | Hostname of the signing service |
| `mode` | enum | `auto_detect` \| `self_declared` \| `mixed` |
| `subject` | object | File identity (see below) |
| `issued_at` | RFC3339 (UTC, second precision, `Z`) | When the manifest was created |
| `key_id` | string | Identifier of the keypair used to sign |
| `alg` | string | Algorithm name (`ML-DSA-65` or `HMAC-SHA512-FALLBACK-NOT-PQC`) |
| `ai_detection` | object | Present iff `mode ∈ {auto_detect, mixed}` |
| `self_declaration` | object | Present iff `mode ∈ {self_declared, mixed}` |

### `subject`

```json
{
  "filename": "report.pdf",
  "mime_type": "application/pdf",
  "size_bytes": 12345,
  "sha256": "<64 hex chars>",
  "sha3_256": "<64 hex chars>"
}
```

### `ai_detection`

```json
{
  "verdict": "likely_human|likely_ai|mixed|inconclusive",
  "confidence": 0.92,
  "score_ai": 0.05,
  "providers": [
    { "name": "ai-truster/text-heuristic@1", "verdict": "likely_human", "score_ai": 0.03, "raw": { ... } }
  ]
}
```

If no detector handles the MIME type, `verdict` is `inconclusive` and a
`note` field explains why.

### `self_declaration`

```json
{
  "declarant": {
    "display_name": "Alice",
    "email_hash_sha256": "<sha256 of lowercased email>",
    "verified_via": "email_otp"
  },
  "claim": "human_authored_no_ai|human_authored_with_ai_assist|other",
  "statement": "Free-text statement, ≤500 chars, signed verbatim.",
  "claimed_at": "2026-04-30T10:00:00Z"
}
```

The cleartext email never leaves the signer.

## Canonicalisation

Implemented in `app/crypto/canonical.py`. Rules:

1. Object keys are sorted lexicographically by their UTF-8 code-point sequence.
2. No insignificant whitespace.
3. Strings use minimal JSON escaping (`\"`, `\\`, `\b`, `\f`, `\n`, `\r`, `\t`,
   `\uXXXX` for control bytes).
4. Numbers use the shortest faithful ECMAScript-style representation.
5. UTF-8 with no BOM.

The resulting byte sequence is signed; the same bytes are recomputed at
verification time.

## Sidecar wrapper

```json
{
  "format": "ai-truster/sidecar/1.0",
  "manifest": { ... },
  "signature_b64": "<base64 of detached signature>"
}
```

Verifier algorithm:

1. Parse the sidecar, decode `signature_b64`.
2. Canonicalise `manifest` and call `pqc.verify(public_key, canonical, sig)`.
3. Hash the user-supplied original file with SHA-256 and compare to
   `manifest.subject.sha256`.
4. Both must succeed for the file to be considered valid.
