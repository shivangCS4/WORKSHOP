import Link from "next/link";
import { Footer } from "@/components/Footer";
import { Navbar } from "@/components/Navbar";

export default function SecurityPage() {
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
          Security &amp; Sandbox Safety Policy
        </h1>
        <p className="mt-2 font-mono text-xs text-forge-muted">
          Isolated Execution · Diff Traversal Guards · Non-Root Containerization
        </p>

        <div className="mt-8 space-y-6 text-sm leading-relaxed text-forge-muted">
          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              1. Isolated Ephemeral Sandboxes &amp; Teardown Guarantees
            </h2>
            <p className="mt-2">
              External repositories and inline submissions run strictly inside disposable{" "}
              <code className="font-mono text-forge-ink">/tmp/fb_ingest/ws_*</code> or{" "}
              <code className="font-mono text-forge-ink">/tmp/fb_wt_*</code> directories using a
              context manager that removes the workspace in{" "}
              <code className="font-mono text-forge-ink">finally</code> on success, validation
              errors, or timeouts, while running the production container as a non-root user (
              <code className="font-mono text-forge-ink">forgebench</code>).
            </p>
          </section>

          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              2. Input Allowlists, Diff Path-Traversal Guards &amp; Timeouts
            </h2>
            <p className="mt-2">
              <code className="font-mono text-forge-ink">core/repo_ingestor.py</code> and{" "}
              <code className="font-mono text-forge-ink">core/verification_guard.py</code> enforce
              an explicit <code className="font-mono text-forge-ink">https://github.com/&lt;owner&gt;/&lt;repo&gt;</code>{" "}
              URL allowlist, disable <code className="font-mono text-forge-ink">GIT_TERMINAL_PROMPT</code>,
              reject <code className="font-mono text-forge-ink">../</code>, absolute paths, symlink
              escapes, and <code className="font-mono text-forge-ink">.git/</code> diff targets
              with HTTP <code className="font-mono text-forge-ink">400</code>, and enforce strict
              clone/pytest timeouts (HTTP <code className="font-mono text-forge-ink">504</code>).
            </p>
          </section>

          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              3. Deterministic Dual Verification (Zero Judge Fabrication)
            </h2>
            <p className="mt-2">
              Every verification report at{" "}
              <code className="font-mono text-forge-ink">POST /api/v1/verify-external</code> is
              computed by real subprocess <code className="font-mono text-forge-ink">pytest</code>{" "}
              exit codes (Bug-Proof Gate + Post-Patch Check) and deterministic AST mutations
              (boundary, boolean, arithmetic), never LLM opinion. Inspect the full source at{" "}
              <a
                href="https://github.com/shivangCS4/WORKSHOP"
                target="_blank"
                rel="noopener noreferrer"
                className="font-mono text-forge-amber hover:underline"
              >
                github.com/shivangCS4/WORKSHOP
              </a>{" "}
              or report issues to{" "}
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
