import Link from "next/link";
import { ForgeLogo } from "./ForgeLogo";

export function Navbar() {
  return (
    <header className="sticky top-0 z-40 border-b border-forge-border bg-forge-bg/95">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-3">
          <ForgeLogo size={34} />
          <div>
            <span className="block text-sm font-bold tracking-tight text-forge-ink">
              FORGEBENCH
            </span>
            <span className="hidden text-xs text-forge-muted sm:block">
              Autonomous SWE-Bench Harness
            </span>
          </div>
        </Link>

        <nav className="hidden items-center gap-7 text-sm font-medium text-forge-muted md:flex">
          <a href="/#studio" className="transition-colors hover:text-forge-ink">
            Studio
          </a>
          <a href="/#architecture" className="transition-colors hover:text-forge-ink">
            Graph &amp; Skills
          </a>
          <a href="/#telemetry" className="transition-colors hover:text-forge-ink">
            RL Telemetry
          </a>
          <a href="/#team" className="transition-colors hover:text-forge-ink">
            Co-Founders
          </a>
        </nav>

        <div className="flex items-center gap-3">
          <Link
            href="/security"
            className="hidden rounded-lg border border-forge-border bg-forge-surface px-3 py-1.5 text-xs font-medium text-forge-muted transition-colors hover:border-forge-muted hover:text-forge-ink sm:inline-flex"
          >
            Sandbox Policy
          </Link>
          <a
            href="/#studio"
            className="inline-flex items-center rounded-lg bg-forge-amber px-3.5 py-1.5 text-xs font-semibold text-zinc-950 transition-colors hover:bg-amber-400"
          >
            Launch Studio
          </a>
        </div>
      </div>
    </header>
  );
}
