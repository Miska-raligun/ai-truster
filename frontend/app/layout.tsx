import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Truster — post-quantum content authenticity",
  description:
    "Sign any file with a post-quantum signature. Optionally run AI-generation detection or attach a verified self-declaration. Then anyone can verify the file hasn't changed.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="container">
          <nav className="nav">
            <Link href="/" className="brand">
              AI Truster
            </Link>
            <div>
              <Link href="/certify">Certify</Link>
              <Link href="/verify">Verify</Link>
            </div>
          </nav>
          {children}
        </div>
      </body>
    </html>
  );
}
