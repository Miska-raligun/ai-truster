import Link from "next/link";

export default function Home() {
  return (
    <main>
      <section className="card">
        <h1>Sign anything you create. Prove it didn&apos;t change.</h1>
        <p className="muted">
          AI Truster issues a post-quantum signature (ML-DSA-65 / FIPS-204) for any file you
          upload. The original file is never altered &mdash; you receive a small{" "}
          <code>.truster.json</code> sidecar that anyone can use to verify the file&apos;s
          integrity, the issuance time, and any AI-detection result or self-declaration you
          chose to attach.
        </p>
        <div className="row" style={{ marginTop: 18 }}>
          <Link href="/certify" className="btn">Certify a file →</Link>
          <Link href="/verify" className="btn secondary">Verify a sidecar</Link>
        </div>
      </section>

      <section className="card">
        <h2>Three ways to certify</h2>
        <div className="row" style={{ alignItems: "stretch", gap: 12 }}>
          <div style={{ flex: 1, minWidth: 240 }}>
            <h3 style={{ fontSize: 15, margin: "0 0 6px" }}>Auto-detect</h3>
            <p className="muted" style={{ fontSize: 13 }}>
              Run AI-generation detectors. The verdict is recorded in the signed manifest.
            </p>
          </div>
          <div style={{ flex: 1, minWidth: 240 }}>
            <h3 style={{ fontSize: 15, margin: "0 0 6px" }}>Self-declared</h3>
            <p className="muted" style={{ fontSize: 13 }}>
              Verify your email, attach a personal claim (&ldquo;I authored this&rdquo;), and have
              the manifest sign your statement.
            </p>
          </div>
          <div style={{ flex: 1, minWidth: 240 }}>
            <h3 style={{ fontSize: 15, margin: "0 0 6px" }}>Mixed</h3>
            <p className="muted" style={{ fontSize: 13 }}>
              Run detectors and attach a personal claim. Both go into the manifest.
            </p>
          </div>
        </div>
        <div className="callout warn" style={{ marginTop: 16 }}>
          A signature proves a file hasn&apos;t changed since it was issued. It does
          <strong> not </strong>prove that any attached claim is true. Treat self-declarations
          as exactly that: a declaration the issuer said, recorded immutably.
        </div>
      </section>
    </main>
  );
}
