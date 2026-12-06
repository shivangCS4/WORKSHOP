import Link from "next/link";
import { Footer } from "@/components/Footer";
import { Navbar } from "@/components/Navbar";

export default function TermsPage() {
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
          Terms &amp; Conditions
        </h1>
        <p className="mt-2 font-mono text-xs text-forge-muted">
          Effective Date: December 6, 2026 · FORGEBENCH · MIT License
        </p>

        <div className="mt-8 space-y-6 text-sm leading-relaxed text-forge-muted">
          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              1. MIT Open-Source Software &amp; &ldquo;As-Is&rdquo; Disclaimer
            </h2>
            <p className="mt-2">
              FORGEBENCH is open-source software released under the MIT License (
              <a
                href="https://github.com/shivangCS4/WORKSHOP/blob/main/LICENSE"
                target="_blank"
                rel="noopener noreferrer"
                className="font-mono text-forge-amber hover:underline"
              >
                LICENSE
              </a>
              ). Both the repository source code and the hosted demonstration interface at{" "}
              <code className="font-mono text-forge-ink">https://shivang.website</code> and{" "}
              <code className="font-mono text-forge-ink">https://api.shivang.website</code> are
              provided &ldquo;AS IS&rdquo;, without warranty of any kind, express or implied.
            </p>
          </section>

          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              2. Authorized Submissions &amp; Content Responsibility
            </h2>
            <p className="mt-2">
              You represent that you are authorized to submit any inline Python code, unified diff,
              or public GitHub repository URL verified through the service. Submitted payloads must
              remain public, lawful, and free of abusive workloads or unauthorized private keys.
            </p>
          </section>

          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              3. Fair-Use Limits &amp; Enforcement Caps
            </h2>
            <p className="mt-2">
              To preserve deterministic execution on shared free-tier infrastructure, FORGEBENCH
              enforces strict fair-use limits: max <code className="font-mono text-forge-ink">200 KB</code>{" "}
              per snippet, max <code className="font-mono text-forge-ink">60</code> Python files and{" "}
              <code className="font-mono text-forge-ink">15 MB</code> working-tree /{" "}
              <code className="font-mono text-forge-ink">25 MB</code> total repository size per
              GitHub clone, and strict subprocess timeouts (<code className="font-mono text-forge-ink">15–20s</code>).
              Questions may be directed to{" "}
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
