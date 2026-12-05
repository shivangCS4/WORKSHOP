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
          Effective Date: December 5, 2026 · FORGEBENCH v2.0
        </p>

        <div className="mt-8 space-y-6 text-sm leading-relaxed text-forge-muted">
          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              1. Open-Source Benchmark Usage
            </h2>
            <p className="mt-2">
              FORGEBENCH is provided for deterministic software engineering benchmark generation,
              agent evaluation, and automated verification research. Generated task specifications,
              unified patches, and verification traces are intended for reproducible evaluation
              workflows.
            </p>
          </section>

          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              2. Synthetic Task Licensing &amp; Provenance
            </h2>
            <p className="mt-2">
              Every synthetic benchmark bundle (<code className="font-mono text-forge-ink">requirements.md</code>,{" "}
              <code className="font-mono text-forge-ink">test_patch.py</code>,{" "}
              <code className="font-mono text-forge-ink">reference_patch.diff</code>, and{" "}
              <code className="font-mono text-forge-ink">rl_trace.json</code>) inherits the license
              and provenance rules of the target repository under evaluation. Users are responsible
              for ensuring they hold rights to evaluate any external codebase or crash payload.
            </p>
          </section>

          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              3. Isolated Worktree Execution Boundaries
            </h2>
            <p className="mt-2">
              All generated test and patch executions must remain confined to disposable git
              worktree sandboxes (<code className="font-mono text-forge-ink">/tmp/fb_wt_*</code>).
              FORGEBENCH provides no warranty for unverified patches applied directly outside its
              4-check verification and AST mutation testing gates.
            </p>
          </section>
        </div>
      </main>
      <Footer />
    </div>
  );
}
