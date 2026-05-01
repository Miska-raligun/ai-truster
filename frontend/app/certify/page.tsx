"use client";

import { useState } from "react";
import { Dropzone } from "../../components/Dropzone";
import {
  certify,
  confirmOtp,
  CertifyResponse,
  downloadBase64,
  requestOtp,
} from "../../lib/api";

type Mode = "auto_detect" | "self_declared" | "mixed";
type OtpState =
  | { stage: "idle" }
  | { stage: "sent"; token: string; email: string; devCode?: string | null }
  | { stage: "verified"; voucher: string; email: string };

const claimOptions: Array<{ value: string; label: string }> = [
  { value: "human_authored_no_ai", label: "Human-authored — no AI used" },
  { value: "human_authored_with_ai_assist", label: "Human-authored with AI assistance" },
  { value: "other", label: "Other (describe in statement)" },
];

export default function CertifyPage() {
  const [mode, setMode] = useState<Mode>("auto_detect");
  const [file, setFile] = useState<File | null>(null);
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [claim, setClaim] = useState(claimOptions[0].value);
  const [statement, setStatement] = useState("");
  const [otp, setOtp] = useState<OtpState>({ stage: "idle" });
  const [otpCode, setOtpCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CertifyResponse | null>(null);

  const needsOtp = mode === "self_declared" || mode === "mixed";

  async function handleRequestOtp() {
    setError(null);
    setBusy(true);
    try {
      const r = await requestOtp(email);
      setOtp({ stage: "sent", token: r.token, email, devCode: r.dev_code });
      if (r.dev_code) setOtpCode(r.dev_code);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirmOtp() {
    if (otp.stage !== "sent") return;
    setError(null);
    setBusy(true);
    try {
      const voucher = await confirmOtp(otp.token, otpCode);
      setOtp({ stage: "verified", voucher, email: otp.email });
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleCertify() {
    if (!file) return;
    setError(null);
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("mode", mode);
      if (needsOtp) {
        if (otp.stage !== "verified") {
          throw new Error("Verify your email first");
        }
        fd.append("declarant_email", otp.email);
        fd.append("declarant_name", name || "anonymous");
        fd.append("claim", claim);
        fd.append("statement", statement);
        fd.append("voucher", otp.voucher);
      }
      const r = await certify(fd);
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
        <h1>Certify a file</h1>
        <p className="muted">
          Choose a mode below. The original file is never modified — you&apos;ll receive a{" "}
          <code>.truster.json</code> sidecar with the signed manifest.
        </p>

        <div className="tabs" role="tablist" style={{ marginTop: 18 }}>
          {(["auto_detect", "self_declared", "mixed"] as Mode[]).map((m) => (
            <button
              key={m}
              type="button"
              className={`tab${mode === m ? " active" : ""}`}
              onClick={() => {
                setMode(m);
                setResult(null);
              }}
            >
              {m === "auto_detect"
                ? "Auto-detect"
                : m === "self_declared"
                ? "Self-declared"
                : "Mixed"}
            </button>
          ))}
        </div>

        <Dropzone label="Drop a file to certify" file={file} onFile={setFile} />

        {needsOtp && (
          <>
            <div className="hr" />
            <h2>Verify your email</h2>
            <p className="muted" style={{ fontSize: 13 }}>
              We send a 6-digit code to confirm you control this address. Only a SHA-256 hash
              of the email is stored in the manifest.
            </p>

            {otp.stage === "idle" && (
              <div className="row">
                <div className="field" style={{ flex: 1, minWidth: 260 }}>
                  <label>Email</label>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="alice@example.com"
                  />
                </div>
                <button
                  className="btn"
                  type="button"
                  onClick={handleRequestOtp}
                  disabled={!email || busy}
                >
                  Send code
                </button>
              </div>
            )}

            {otp.stage === "sent" && (
              <>
                {otp.devCode && (
                  <div className="callout warn">
                    <strong>Dev mode:</strong> SMTP is not configured, so we&apos;re
                    showing the code here for testing. Code: <code>{otp.devCode}</code>
                  </div>
                )}
                <div className="row">
                  <div className="field" style={{ flex: 1, minWidth: 200 }}>
                    <label>Code sent to {otp.email}</label>
                    <input
                      type="text"
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      value={otpCode}
                      onChange={(e) => setOtpCode(e.target.value)}
                      placeholder="123456"
                    />
                  </div>
                  <button
                    className="btn"
                    type="button"
                    onClick={handleConfirmOtp}
                    disabled={otpCode.length < 4 || busy}
                  >
                    Verify
                  </button>
                  <button
                    className="btn secondary"
                    type="button"
                    onClick={() => setOtp({ stage: "idle" })}
                  >
                    Use a different email
                  </button>
                </div>
              </>
            )}

            {otp.stage === "verified" && (
              <div className="callout">
                <strong>Email verified.</strong> Voucher valid for 30 minutes.
              </div>
            )}

            <div className="field">
              <label>Display name (optional)</label>
              <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Alice" />
            </div>
            <div className="field">
              <label>Claim type</label>
              <select value={claim} onChange={(e) => setClaim(e.target.value)}>
                {claimOptions.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Your statement (will be signed verbatim)</label>
              <textarea
                value={statement}
                onChange={(e) => setStatement(e.target.value)}
                placeholder="I wrote this without AI assistance."
                maxLength={500}
              />
            </div>
          </>
        )}

        <div className="hr" />
        <button
          className="btn"
          type="button"
          onClick={handleCertify}
          disabled={
            !file ||
            busy ||
            (needsOtp && otp.stage !== "verified")
          }
        >
          {busy ? "Working…" : "Certify"}
        </button>
        {error && (
          <div className="callout warn" style={{ marginTop: 12 }}>
            {error}
          </div>
        )}
      </section>

      {result && <CertifyResult result={result} originalName={file?.name ?? "file"} />}
    </main>
  );
}

function CertifyResult({ result, originalName }: { result: CertifyResponse; originalName: string }) {
  const m = result.manifest;
  const sidecarName = `${originalName}.truster.json`;
  return (
    <section className="card">
      <h2>Certificate issued</h2>
      <div className="row" style={{ marginBottom: 12 }}>
        <span className="badge good">Signed — {m.alg}</span>
        {result.key.is_post_quantum ? (
          <span className="badge good">Post-quantum</span>
        ) : (
          <span className="badge warn">Fallback signer (not PQC)</span>
        )}
        <span className="badge muted">Mode: {m.mode.replace("_", " ")}</span>
      </div>

      <dl className="kvp">
        <dt>SHA-256</dt>
        <dd><code>{m.subject.sha256}</code></dd>
        <dt>Issued at</dt>
        <dd>{m.issued_at}</dd>
        <dt>Key id</dt>
        <dd>{m.key_id}</dd>
      </dl>

      {m.ai_detection && (
        <>
          <div className="hr" />
          <h3 style={{ fontSize: 16, margin: "0 0 8px" }}>AI detection</h3>
          <div className="row">
            <span className={`badge ${verdictBadge(m.ai_detection.verdict)}`}>
              {m.ai_detection.verdict.replace("_", " ")}
            </span>
            <span className="badge muted">
              ai-score {Number(m.ai_detection.score_ai ?? 0).toFixed(2)}
            </span>
            <span className="badge muted">
              confidence {Number(m.ai_detection.confidence ?? 0).toFixed(2)}
            </span>
          </div>
          {m.ai_detection.note && (
            <div className="callout" style={{ marginTop: 10 }}>{m.ai_detection.note}</div>
          )}
        </>
      )}

      {m.self_declaration && (
        <>
          <div className="hr" />
          <h3 style={{ fontSize: 16, margin: "0 0 8px" }}>Self-declaration</h3>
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
            The signature only proves the file hasn&apos;t changed since this declaration was
            made. It does <strong>not</strong> prove the declaration is true.
          </div>
        </>
      )}

      <div className="hr" />
      {result.embed_supported ? (
        <>
          <h3 style={{ fontSize: 16, margin: "0 0 8px" }}>Download signed file</h3>
          <p className="muted" style={{ fontSize: 13, marginTop: 0 }}>
            The signature is embedded as a trailer at the end of the file. The
            original bytes are preserved up front, so PDF / JPEG / PNG / MP4
            etc. open and look identical. Just share this file — verification
            doesn&apos;t need a separate sidecar.
          </p>
          <div className="row">
            <button
              className="btn"
              onClick={() =>
                downloadBase64(
                  result.embedded_filename,
                  result.embedded_b64,
                  m.subject.mime_type || "application/octet-stream"
                )
              }
            >
              Download {result.embedded_filename}
            </button>
            <button
              className="btn secondary"
              onClick={() => downloadBase64(sidecarName, result.sidecar_b64, "application/json")}
            >
              Sidecar (optional)
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="callout warn">
            {result.embed_skip_reason === "zip_archive" ? (
              <>
                This is a ZIP-based file (DOCX / XLSX / ZIP). Appending a
                signature would corrupt the archive&apos;s end-of-central-directory
                record, so we kept the file intact. Distribute the sidecar
                alongside it instead.
              </>
            ) : result.embed_skip_reason === "text_format" ? (
              <>
                This is a text file (TXT / Markdown / source code / JSON / …).
                Appending a signature would show up as garbage at the end of
                the document, so we kept the file byte-for-byte identical and
                emitted a sidecar. Verification needs both files.
              </>
            ) : (
              <>
                This format doesn&apos;t support invisible signature embedding.
                We kept the file intact and emitted a sidecar instead.
              </>
            )}
          </div>
          <div className="row">
            <button
              className="btn"
              onClick={() => downloadBase64(sidecarName, result.sidecar_b64, "application/json")}
            >
              Download {sidecarName}
            </button>
          </div>
        </>
      )}

      <details style={{ marginTop: 18 }}>
        <summary className="muted" style={{ cursor: "pointer" }}>
          Show signed manifest JSON
        </summary>
        <pre>{JSON.stringify(m, null, 2)}</pre>
      </details>
    </section>
  );
}

function verdictBadge(v: string): string {
  if (v === "likely_human") return "good";
  if (v === "likely_ai") return "bad";
  if (v === "mixed" || v === "inconclusive") return "warn";
  return "muted";
}
