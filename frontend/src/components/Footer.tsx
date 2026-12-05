import Link from "next/link";
import { ForgeLogo } from "./ForgeLogo";

export function Footer() {
  return (
    <footer className="border-t border-forge-border bg-forge-surface">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-8 md:flex-row md:items-center">
          <div className="flex items-start gap-3.5">
            <ForgeLogo size={36} className="shrink-0" />
            <div>
              <p className="text-sm font-bold tracking-tight text-forge-ink">FORGEBENCH</p>
              <p className="mt-1 max-w-md text-sm text-forge-muted">
                Autonomous SWE-Bench Task Factory &amp; Self-Improving Agent Harness.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-6 text-sm text-forge-muted">
            <Link href="/terms" className="transition-colors hover:text-forge-ink">
              Terms &amp; Conditions
            </Link>
            <Link href="/privacy" className="transition-colors hover:text-forge-ink">
              Privacy Policy
            </Link>
            <Link href="/security" className="transition-colors hover:text-forge-ink">
              Responsible AI &amp; Sandbox Safety
            </Link>
          </div>
        </div>

        <div className="mt-8 flex flex-col justify-between gap-3 border-t border-forge-border pt-6 text-xs text-forge-muted sm:flex-row sm:items-center">
          <p>Built by Shivang &amp; Autonomous Harness Co-Founders. Open-source SWE-bench verification.</p>
          <p className="font-mono tabular-nums">v2.0.0 · main branch protected · 4-check + AST mutation gate</p>
        </div>
      </div>
    </footer>
  );
}
