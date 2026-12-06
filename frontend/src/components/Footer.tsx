import Link from "next/link";
import { ForgebenchLogo } from "./ForgebenchLogo";

export function Footer() {
  return (
    <footer className="border-t border-forge-border bg-forge-surface">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-8 md:flex-row md:items-center">
          <div className="flex items-start gap-3.5">
            <ForgebenchLogo size={36} className="shrink-0" />
            <div>
              <p className="text-sm font-bold tracking-tight text-forge-ink">FORGEBENCH</p>
              <p className="mt-1 max-w-md text-sm text-forge-muted">
                Open-Source SWE-Bench Task Factory &amp; Dual Verification Harness.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-forge-muted">
            <Link href="/terms" className="transition-colors hover:text-forge-ink">
              Terms &amp; Conditions
            </Link>
            <Link href="/privacy" className="transition-colors hover:text-forge-ink">
              Privacy Policy
            </Link>
            <Link href="/security" className="transition-colors hover:text-forge-ink">
              Security &amp; Sandbox Policy
            </Link>
            <a
              href="https://github.com/shivangCS4/WORKSHOP"
              target="_blank"
              rel="noopener noreferrer"
              className="transition-colors hover:text-forge-ink"
            >
              Inspect Open Harness Code
            </a>
            <a
              href="https://github.com/shivangCS4/WORKSHOP/blob/main/LICENSE"
              target="_blank"
              rel="noopener noreferrer"
              className="transition-colors hover:text-forge-ink"
            >
              MIT License
            </a>
          </div>
        </div>

        <div className="mt-8 flex flex-col justify-between gap-3 border-t border-forge-border pt-6 text-xs text-forge-muted sm:flex-row sm:items-center">
          <p>
            Built by{" "}
            <a
              href="https://www.linkedin.com/in/shivang-titwania-166a72315"
              target="_blank"
              rel="noopener noreferrer"
              className="text-forge-ink hover:underline"
            >
              Shivang Titwania
            </a>{" "}
            &amp; FORGEBENCH Contributors · Contact:{" "}
            <a
              href="mailto:Shivang.titwaniacse2024@indoreinstitute.com"
              className="font-mono text-forge-ink hover:underline"
            >
              Shivang.titwaniacse2024@indoreinstitute.com
            </a>
          </p>
          <p className="font-mono tabular-nums">
            MIT Licensed · Bug-Proof + AST Mutation Gate
          </p>
        </div>
      </div>
    </footer>
  );
}
