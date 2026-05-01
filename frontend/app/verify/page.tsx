"use client";

import { useState } from "react";
import { Dropzone } from "../../components/Dropzone";
import { verify, VerifyResponse } from "../../lib/api";

export default function VerifyPage() {
  const [file, setFile] = useState<File | null>(null);
  const [sidecar, setSidecar] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<VerifyResponse | null>(null);

  async function handleVerify() {
    if (!file) return;
    setError(null);
    setResult(null);
    setBusy(true);
    try {
      const r = await verify(file, sidecar);
      setResult(r);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <section className="card">
        <h1>Verify a file</h1>
        <p className="muted">
          Upload the file you want to check. If it was signed with a trailer
          (PDF / JPEG / PNG / MP4 / TXT…), that&apos;s all we need. For
          ZIP-based formats (DOCX, XLSX, ZIP) you&apos;ll also need the
          sidecar that was issued at signing time.
        </p>

        <div className="row" style={{ marginTop: 16, alignItems: "stretch", gap: 12 }}>
          <div style={{ flex: 1, minWidth: 280 }}>
            <Dropzone label="Signed file" file={file} onFile={setFile} />
          </div>
          <div style={{ flex: 1, minWidth: 280 }}>
            <Dropzone
              label="Sidecar (optional)"
              accept="application/json,.json"
              file={sidecar}
              onFile={setSidecar}
            />
          </div>
        </div>

        <div className="hr" />
        <button className="btn" onClick={handleVerify} disabled={!file || busy}>
          {busy ? "Verifying…" : "Verify"}
        </button>
        {error && (
          <div className="callout warn" style={{ marginTop: 12 }}>
            {error}
          </div>
        )}
      </section>

      {result && <VerifyResult r={result} />}
    </main>
  );
}

function VerifyResult({ r }: { r: VerifyResponse }) {
  const m = r.manifest;
  return (
    <section className="card">
      <h2>Result</h2>
      <div className="row" style={{ marginBottom: 16 }}>
        <span className={`badge ${r.valid ? "good" : "bad"}`}>
          {r.valid ? "Valid" : "Invalid"}
        </span>
        {r.signature_valid !== undefined && (
          <span className={`badge ${r.signature_valid ? "good" : "bad"}`}>
            Signature {r.signature_valid ? "OK" : "BAD"}
          </span>
        )}
        {r.hash_match !== undefined && (
          <span className={`badge ${r.hash_match ? "good" : "bad"}`}>
            Hash {r.hash_match ? "matches" : "MISMATCH"}
          </span>
        )}
        {r.source && r.source !== "none" && (
          <span className="badge muted">via {r.source}</span>
        )}
        {r.key && (
          <span className={`badge ${r.key.is_post_quantum ? "good" : "warn"}`}>
            {r.key.alg}
          </span>
        )}
      </div>

      {!r.hash_match && (
        <div className="callout warn">
          The file you uploaded does not match the SHA-256 recorded at signing time. Either
          the file changed, or this sidecar belongs to a different file.
        </div>
      )}
      {r.reason && (
        <div className="callout warn">
          <strong>Reason:</strong> {r.reason}
        </div>
      )}

      {m && (
        <>
          <div className="hr" />
          <dl className="kvp">
            <dt>Filename (at signing)</dt>
            <dd>{m.subject.filename}</dd>
            <dt>SHA-256 (manifest)</dt>
            <dd><code>{m.subject.sha256}</code></dd>
            <dt>SHA-256 (your file)</dt>
            <dd><code>{r.actual_sha256}</code></dd>
            <dt>Issued at</dt>
            <dd>{m.issued_at}</dd>
            <dt>Issuer</dt>
            <dd>{(m as any).issuer ?? "—"}</dd>
            <dt>Mode</dt>
            <dd>{m.mode.replace("_", " ")}</dd>
          </dl>

          {m.ai_detection && (
            <>
              <div className="hr" />
              <h3 style={{ fontSize: 16, margin: "0 0 8px" }}>AI detection (algorithmic)</h3>
              <div className="row">
                <span className={`badge ${verdictBadge(m.ai_detection.verdict)}`}>
                  {m.ai_detection.verdict.replace("_", " ")}
                </span>
                <span className="badge muted">
                  ai-score {Number(m.ai_detection.score_ai ?? 0).toFixed(2)}
                </span>
              </div>
            </>
          )}

          {m.self_declaration && (
            <>
              <div className="hr" />
              <h3 style={{ fontSize: 16, margin: "0 0 8px" }}>User declaration</h3>
              <blockquote className="callout">
                <strong>{m.self_declaration.declarant.display_name}</strong>{" "}
                <span className="muted">
                  (verified by {m.self_declaration.declarant.verified_via.replace("_", " ")})
                </span>{" "}
                declared on {m.self_declaration.claimed_at}:
                <p style={{ margin: "8px 0 0" }}>
                  <em>&ldquo;{m.self_declaration.statement}&rdquo;</em>
                </p>
                <p className="muted" style={{ fontSize: 12, marginTop: 8 }}>
                  Claim type: <code>{m.self_declaration.claim}</code>
                </p>
              </blockquote>
              <div className="callout warn">
                The signature only proves this declaration was attached to this file. It does
                <strong> not </strong>prove the declaration is true.
              </div>
            </>
          )}

          <details style={{ marginTop: 18 }}>
            <summary className="muted" style={{ cursor: "pointer" }}>
              Show signed manifest JSON
            </summary>
            <pre>{JSON.stringify(m, null, 2)}</pre>
          </details>
        </>
      )}
    </section>
  );
}

function verdictBadge(v: string): string {
  if (v === "likely_human") return "good";
  if (v === "likely_ai") return "bad";
  if (v === "mixed" || v === "inconclusive") return "warn";
  return "muted";
}
