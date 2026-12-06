import Link from "next/link";
import { Footer } from "@/components/Footer";
import { Navbar } from "@/components/Navbar";

export default function PrivacyPage() {
  return (
    <div className="min-h-screen bg-forge-bg text-forge-ink">
      <Navbar />
      <main className="mx-auto max-w-3xl px-4 py-16 sm:px-6 lg:px-8">
        <Link
          href="/"
          className="font-mono text-xs text-forge-amber hover:underline"
        >
          ← Back to FORGEBENCH
        </Link>
        <h1 className="mt-4 text-3xl font-bold tracking-tight text-forge-ink">
          Privacy Policy
        </h1>
        <p className="mt-2 font-mono text-xs text-forge-muted">
          Effective Date: December 6, 2026 · FORGEBENCH (https://shivang.website)
        </p>

        <div className="mt-8 space-y-6 text-sm leading-relaxed text-forge-muted">
          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              1. Ephemeral Verification Workspaces &amp; Immediate Deletion
            </h2>
            <p className="mt-2">
              Public GitHub repository URLs and inline Python code snippets submitted to{" "}
              <code className="font-mono text-forge-ink">https://api.shivang.website/api/v1/verify-external</code>{" "}
              or <code className="font-mono text-forge-ink">/api/ingest/*</code> are processed
              exclusively inside ephemeral, isolated temporary directories under{" "}
              <code className="font-mono text-forge-ink">/tmp/fb_ingest</code>. Each workspace is
              automatically removed in a teardown <code className="font-mono text-forge-ink">finally</code>{" "}
              block immediately after execution (<code className="font-mono text-forge-ink">cleanup_ok</code>)
              and stale folders expire via TTL cleanup.
            </p>
          </section>

          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              2. Zero Persistent Source Storage, Tracking Cookies, or Resale
            </h2>
            <p className="mt-2">
              FORGEBENCH does not permanently store, index for resale, or train third-party models
              on submitted code snippets. The frontend studio on{" "}
              <code className="font-mono text-forge-ink">https://shivang.website</code> uses zero
              advertising or cross-site tracking cookies and runs in built-in Demo Fallback Mode
              without transmitting code when no live backend API is configured.
            </p>
          </section>

          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              3. Local-First Harness &amp; Contact
            </h2>
            <p className="mt-2">
              When self-hosting the open-source harness from{" "}
              <a
                href="https://github.com/shivangCS4/WORKSHOP"
                target="_blank"
                rel="noopener noreferrer"
                className="font-mono text-forge-amber hover:underline"
              >
                github.com/shivangCS4/WORKSHOP
              </a>
              , AST compilation, Qdrant storage, and optional local Ollama inference stay on your
              host unless you explicitly enable OpenRouter. For privacy questions, contact{" "}
              <a
                href="mailto:Shivang.titwaniacse2024@indoreinstitute.com"
                className="font-mono text-forge-ink hover:underline"
              >
                Shivang.titwaniacse2024@indoreinstitute.com
              </a>
              .
            </p>
          </section>
        </div>
      </main>
      <Footer />
    </div>
  );
}
