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
          Effective Date: December 5, 2026 · Local-First Architecture
        </p>

        <div className="mt-8 space-y-6 text-sm leading-relaxed text-forge-muted">
          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              1. Local-First Ollama &amp; Qdrant Zero-Code-Leakage Guarantee
            </h2>
            <p className="mt-2">
              By default, FORGEBENCH runs AST wiki compilation, embeddings (<code className="font-mono text-forge-ink">nomic-embed-text</code> or
              deterministic n-gram projections), Qdrant vector storage (<code className="font-mono text-forge-ink">localhost:6333</code>),
              and local Ollama inference (<code className="font-mono text-forge-ink">localhost:11434</code>) strictly
              within your local environment. Proprietary source code never leaves your machine in
              local or offline deterministic mode.
            </p>
          </section>

          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              2. Opt-In Cloud Routing (OpenRouter)
            </h2>
            <p className="mt-2">
              Cloud LLM routing via OpenRouter is strictly opt-in and activates only when you
              explicitly set <code className="font-mono text-forge-ink">OPENROUTER_API_KEY</code> and
              local Ollama is unavailable. Even when enabled, prompts are capped to a 4,000-token
              compiled <code className="font-mono text-forge-ink">wiki/*.md</code> slice rather than
              dumping raw repositories.
            </p>
          </section>

          <section className="rounded-xl border border-forge-border bg-forge-surface p-5">
            <h2 className="text-base font-semibold text-forge-ink">
              3. Telemetry &amp; Frontend Simulation Mode
            </h2>
            <p className="mt-2">
              Verification telemetry (<code className="font-mono text-forge-ink">analytics/telemetry.json</code>)
              and failure guardrails (<code className="font-mono text-forge-ink">harness/failure_ledger.json</code>)
              are stored locally in your workspace. The Vercel web studio does not collect user
              cookies or transmit code externally when operating in offline simulation mode.
            </p>
          </section>
        </div>
      </main>
      <Footer />
    </div>
  );
}
