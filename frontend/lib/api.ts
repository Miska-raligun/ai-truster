export interface CertifyResponse {
  manifest: Record<string, unknown> & {
    mode: "auto_detect" | "self_declared" | "mixed";
    subject: { sha256: string; filename: string; size_bytes: number; mime_type: string };
    ai_detection?: {
      verdict: string;
      confidence: number;
      score_ai: number;
      providers: Array<{ name: string; verdict: string; score_ai: number; raw: unknown }>;
      note?: string;
    };
    self_declaration?: {
      declarant: { display_name: string; email_hash_sha256: string; verified_via: string };
      claim: string;
      statement: string;
      claimed_at: string;
    };
    issued_at: string;
    key_id: string;
    alg: string;
  };
  signature_b64: string;
  sidecar_b64: string;
  embedded_b64: string;
  embed_supported: boolean;
  embed_skip_reason?: "zip_archive" | "text_format" | null;
  embedded_filename: string;
  key: { key_id: string; alg: string; public_key_b64: string; is_post_quantum: boolean };
}

export interface VerifyResponse {
  valid: boolean;
  signature_valid?: boolean;
  hash_match?: boolean;
  reason?: string;
  source?: "embedded" | "sidecar" | "none";
  actual_sha256?: string;
  manifest?: CertifyResponse["manifest"];
  key?: { key_id: string; alg: string; is_post_quantum: boolean };
}

export interface OtpRequestResult {
  token: string;
  dev_code?: string | null;
}

export async function requestOtp(email: string): Promise<OtpRequestResult> {
  const r = await fetch("/api/otp/request", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  if (!r.ok) throw new Error(`OTP request failed: ${r.status}`);
  return (await r.json()) as OtpRequestResult;
}

export async function confirmOtp(token: string, code: string): Promise<string> {
  const r = await fetch("/api/otp/confirm", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, code }),
  });
  if (!r.ok) {
    const detail = await r.text();
    throw new Error(`OTP confirm failed: ${detail}`);
  }
  return (await r.json()).voucher as string;
}

export async function certify(form: FormData): Promise<CertifyResponse> {
  const r = await fetch("/api/certify", { method: "POST", body: form });
  if (!r.ok) {
    const detail = await r.text();
    throw new Error(`Certify failed: ${detail}`);
  }
  return r.json();
}

export async function verify(file: File, sidecar?: File | null): Promise<VerifyResponse> {
  const fd = new FormData();
  fd.append("file", file);
  if (sidecar) fd.append("sidecar", sidecar);
  const r = await fetch("/api/verify", { method: "POST", body: fd });
  if (!r.ok) {
    const detail = await r.text();
    throw new Error(`Verify failed: ${detail}`);
  }
  return r.json();
}

export function downloadBase64(filename: string, b64: string, mime = "application/json") {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const blob = new Blob([bytes], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
