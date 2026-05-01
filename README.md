# AI Truster

Sign any file with a **post-quantum signature** (ML-DSA-65 / FIPS-204).
Optionally run AI-generation detection or attach a verified self-declaration.
Anyone can later verify that the file hasn't changed since signing.

The signature is embedded as a tiny **trailer** at the end of the file —
`PDF` / `JPEG` / `PNG` / `MP4` / `MP3` / `TXT` etc. open and look identical
because their parsers stop at their own end-of-file marker. Verification
needs a single file upload; no companion sidecar is required.

For ZIP-based formats (`DOCX`, `XLSX`, `ZIP`) the trailer would corrupt the
End Of Central Directory, so the signer keeps the original file intact and
emits a `.truster.json` **sidecar** instead. Verification accepts either path.

---

## Three certification modes

| Mode | What's signed | When to use |
|---|---|---|
| **Auto-detect** | File hashes + AI-detector verdicts | You want an algorithmic opinion baked in |
| **Self-declared** | File hashes + your verified email + your written claim | You're the author and want to attest, no detector |
| **Mixed** | Both of the above | Maximum context |

> A signature only proves the file is unchanged since issuance. It does **not**
> prove that any attached self-declaration is true. The verifier UI says so.

---

## Architecture

```
ai-truster/
├── backend/      FastAPI + SQLAlchemy + ML-DSA-65 (pqcrypto)
└── frontend/     Next.js 14 (App Router, no CSS framework — single stylesheet)
```

- **Signing:** ML-DSA-65 from `pqcrypto` (NIST FIPS-204). If the wheel can't be
  loaded, the signer falls back to HMAC-SHA512 and clearly advertises this in
  `alg` so verifiers cannot mistake it for a real PQC signature.
- **Canonicalization:** RFC-8785-flavoured JCS (sorted keys, no whitespace,
  ECMAScript number formatting). Required so signatures are reproducible.
- **Sidecar format:** `ai-truster/sidecar/1.0` — JSON document containing the
  manifest plus a base64-encoded detached signature. Always emitted.
- **OTP:** 6-digit code mailed to the declarant, exchanged for a 30-minute
  voucher. Only the SHA-256 of the email lands in the manifest.

---

## One-shot deploy

The frontend is prebuilt as a **static export** under `frontend/out/` and
committed to the repo. FastAPI serves both the API and the static UI on a
single port — no separate Node process, no CORS, no rewrites.

```bash
./scripts/deploy.sh           # install python deps, start :8000
./scripts/deploy.sh status
./scripts/deploy.sh logs
./scripts/deploy.sh stop
```

Override port / host via env: `PORT`, `HOST`. Pass `REBUILD=1` to rerun
`next build` (requires npm). PID and logs live under `./.run/`.

---

## Quick start (manual)

### 1. Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (only if you're modifying it)

```bash
cd frontend
npm install
npm run dev          # runs on :3000 against backend on :8000
# or, to rebuild the committed static export:
./node_modules/.bin/next build
```

In production the `out/` directory is served by FastAPI directly, so you don't
need a Node process at all.

### 3. Tests

```bash
cd backend
.venv/bin/pytest -q
```

Twelve tests cover the PQC roundtrip, the canonical encoder, the certify
service for all three modes, and tampered-file rejection.

---

## API

| Method & path | Purpose |
|---|---|
| `GET  /api/health` | Reports active signing algorithm & PQC status |
| `POST /api/otp/request` `{email}` | Mails a 6-digit code, returns `{token}` |
| `POST /api/otp/confirm` `{token, code}` | Returns a `{voucher}` valid for 30 min |
| `POST /api/certify` (multipart) | `file`, `mode`, optional `declarant_email`, `declarant_name`, `claim`, `statement`, `voucher` |
| `POST /api/verify` (multipart) | `file` + `sidecar`. Returns `{valid, signature_valid, hash_match, manifest, key}` |
| `GET  /api/manifest/{sha256}` | Latest manifest stored for a file hash |
| `GET  /api/keys/active` / `GET /api/pubkey/{key_id}` | Public key for verification |

A worked example is in `docs/manifest-spec.md`.

---

## Manifest shape

```json
{
  "version": "1.0",
  "issuer": "ai-truster.example.com",
  "mode": "auto_detect | self_declared | mixed",
  "subject": {
    "filename": "report.pdf",
    "mime_type": "application/pdf",
    "size_bytes": 12345,
    "sha256": "...",
    "sha3_256": "..."
  },
  "ai_detection": { "verdict": "...", "confidence": 0.92, "providers": [...] },
  "self_declaration": {
    "declarant": { "display_name": "Alice", "email_hash_sha256": "...", "verified_via": "email_otp" },
    "claim": "human_authored_no_ai",
    "statement": "...",
    "claimed_at": "2026-04-30T10:00:00Z"
  },
  "issued_at": "2026-04-30T10:00:00Z",
  "key_id": "trust-root-2026-04",
  "alg": "ML-DSA-65"
}
```

Either `ai_detection` or `self_declaration` (or both) appear, never neither.

---

## Status

MVP. Sidecar verification is fully wired; embedded-metadata writers (XMP, mp4
udta, docx props) are scaffolded but not implemented yet. The bundled text
detector is a heuristic — replace with a real provider via `GPTZERO_API_KEY`.
