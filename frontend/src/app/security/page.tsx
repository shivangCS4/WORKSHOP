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
          Responsible AI &amp; Sandbox Safety Policy
        </h1>
        <p className="mt-2 font-mono text-xs text-forge-muted">
          Strict Role Separation · Zero Main-Branch Mutation
        </p>

        <div className="mt-8 space-y-6 text-sm leading-relaxed text-forge-muted">
          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              1. Disposable Git Worktree Sandboxes
            </h2>
            <p className="mt-2">
              FORGEBENCH never modifies or resets <code className="font-mono text-forge-ink">main</code> directly.
              Every evaluation episode spawns an isolated worktree at{" "}
              <code className="font-mono text-forge-ink">/tmp/fb_wt_&lt;task_id&gt;</code> on a
              temporary branch, runs all 4 deterministic <code className="font-mono text-forge-ink">pytest</code>{" "}
              checks, and guarantees removal and pruning in a <code className="font-mono text-forge-ink">finally</code> block.
            </p>
          </section>

          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              2. AST Mutation Verification Gate
            </h2>
            <p className="mt-2">
              Passing <code className="font-mono text-forge-ink">FAIL_TO_PASS</code> alone is not
              sufficient to commit a task. FORGEBENCH injects deterministic AST mutants
              (comparison flips, arithmetic inversions, early returns) inside an isolated copy
              and rejects any weak test whose <code className="font-mono text-forge-ink">mutant_kill_rate</code>{" "}
              falls below <code className="font-mono text-forge-ink">50%</code>.
            </p>
          </section>

          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              3. Protected Directories &amp; Zero Unapproved Pushes
            </h2>
            <p className="mt-2">
              Protected infrastructure paths (<code className="font-mono text-forge-ink">Antigravity IDE/</code>,{" "}
              <code className="font-mono text-forge-ink">Docker/</code>,{" "}
              <code className="font-mono text-forge-ink">WSL/</code>,{" "}
              <code className="font-mono text-forge-ink">Tools/</code>, and{" "}
              <code className="font-mono text-forge-ink">Volumes/</code>) are strictly off-limits
              to autonomous generation, and no automated episode ever pushes commits to remote
              branches without explicit human approval.
            </p>
          </section>
        </div>
      </main>
      <Footer />
    </div>
  );
}
