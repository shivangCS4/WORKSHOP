import Link from "next/link";
import { ExternalLink } from "lucide-react";
import { ForgebenchLogo } from "./ForgebenchLogo";

export function Navbar() {
  return (
    <header className="sticky top-0 z-40 border-b border-forge-border bg-forge-bg/95">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3.5 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-3">
          <ForgebenchLogo size={34} />
          <div>
            <span className="block text-sm font-bold tracking-tight text-forge-ink">
              FORGEBENCH
            </span>
            <span className="hidden text-xs text-forge-muted sm:block">
              Open Harness Engineering
            </span>
          </div>
        </Link>

        <nav className="hidden items-center gap-6 text-sm font-medium text-forge-muted md:flex">
          <a href="/#verify-external" className="transition-colors hover:text-forge-ink">
            Verify Gate
          </a>
          <a href="/#studio" className="transition-colors hover:text-forge-ink">
            Studio
          </a>
          <a href="/#architecture" className="transition-colors hover:text-forge-ink">
            Graph &amp; Skills
          </a>
          <a href="/#telemetry" className="transition-colors hover:text-forge-ink">
            Telemetry
          </a>
          <a href="/#team" className="transition-colors hover:text-forge-ink">
            Founders
          </a>
        </nav>

        <div className="flex items-center gap-2.5">
          <a
            href="https://github.com/shivangCS4/WORKSHOP"
            target="_blank"
            rel="noopener noreferrer"
            className="hidden items-center gap-1.5 rounded-lg border border-forge-border bg-forge-surface px-3 py-1.5 text-xs font-medium text-forge-muted transition-colors hover:border-forge-muted hover:text-forge-ink sm:inline-flex"
          >
            Inspect Open Harness Code
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
          <a
            href="/#verify-external"
            className="inline-flex items-center rounded-lg bg-forge-amber px-3.5 py-1.5 text-xs font-semibold text-zinc-950 transition-colors hover:bg-amber-400"
          >
            Launch Gate
          </a>
        </div>
      </div>
    </header>
  );
}
