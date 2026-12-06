"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ArrowRight, CheckCircle2, Code2, ExternalLink, ShieldAlert } from "lucide-react";
import { loadInitialDashboardData } from "@/lib/api";
import {
  FALLBACK_CODE_GRAPH,
  FALLBACK_SKILLS,
  FALLBACK_TELEMETRY,
} from "@/lib/fallbackData";
import type {
  CodeGraphPayload,
  SkillsInventory,
  TelemetryPayload,
} from "@/lib/types";
import { ForgebenchLogo } from "./ForgebenchLogo";
import { KnowledgeGraphAndSkills } from "./KnowledgeGraphAndSkills";
import { LiveVerificationPanel } from "./LiveVerificationPanel";
import { SuperpowersPipelinePanel } from "./SuperpowersPipelinePanel";
import { TaskMutationStudio } from "./TaskMutationStudio";
import { TelemetryAndCoFounders } from "./TelemetryAndCoFounders";

const ARCHITECTURE_PILLS = [
  "OpenAI Harness",
  "Google Harness 2.0",
  "Karpathy Wiki",
  "Qdrant Vector DB",
  "AST Mutation Testing",
];

export function ForgeWorkbench() {
  const [liveConnected, setLiveConnected] = useState(false);
  const [graph, setGraph] = useState<CodeGraphPayload>(FALLBACK_CODE_GRAPH);
  const [skills, setSkills] = useState<SkillsInventory>(FALLBACK_SKILLS);
  const [telemetry, setTelemetry] = useState<TelemetryPayload>(FALLBACK_TELEMETRY);

  const refreshAll = useCallback(async () => {
    const data = await loadInitialDashboardData();
    setLiveConnected(data.live);
    setGraph(data.graph);
    setSkills(data.skills);
    setTelemetry(data.telemetry);
  }, []);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  return (
    <main>
      {/* Hero Section */}
      <section className="relative py-16 sm:py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-12">
            {/* Left Editorial Thesis */}
            <div className="lg:col-span-7">
              <div className="inline-flex items-center gap-2.5 rounded-full border border-forge-border bg-forge-surface px-3.5 py-1.5 text-xs font-medium text-forge-muted">
                <ForgebenchLogo size={20} />
                <span>Open-Source Dual Verification &amp; SWE-Bench Harness</span>
              </div>

              <h1 className="mt-6 text-4xl font-extrabold tracking-tight text-forge-ink sm:text-5xl lg:text-[3.25rem] lg:leading-[1.08]">
                Verify Real Bug Fixes &amp; Test Strength Before Merge
              </h1>

              <p className="mt-5 max-w-2xl text-base leading-relaxed text-forge-muted sm:text-lg">
                Prove every bug fails unpatched, confirm the fix passes in an isolated{" "}
                <code className="font-mono text-forge-ink">/tmp/fb_ingest</code> sandbox,
                and enforce deterministic AST mutation kill rates across Python repositories.
              </p>

              {/* Architecture Stack Pills */}
              <div className="mt-6 flex flex-wrap gap-2">
                {ARCHITECTURE_PILLS.map((pill) => (
                  <span
                    key={pill}
                    className="rounded-md border border-forge-border bg-forge-surface px-3 py-1 text-xs font-medium text-forge-ink"
                  >
                    {pill}
                  </span>
                ))}
              </div>

              {/* Primary CTAs */}
              <div className="mt-8 flex flex-wrap items-center gap-3.5">
                <a
                  href="#verify-external"
                  className="inline-flex items-center gap-2 rounded-lg bg-forge-amber px-5 py-3 text-sm font-semibold text-zinc-950 transition-colors hover:bg-amber-400"
                >
                  Run Live Verification Gate
                  <ArrowRight className="h-4 w-4" />
                </a>

                <a
                  href="https://github.com/shivangCS4/WORKSHOP"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-2 rounded-lg border border-forge-border bg-forge-surface px-5 py-3 text-sm font-semibold text-forge-ink transition-colors hover:border-forge-muted hover:bg-forge-panel"
                >
                  <Code2 className="h-4 w-4 text-forge-amber" />
                  Inspect Open Harness Code
                  <ExternalLink className="h-3.5 w-3.5 text-forge-muted" />
                </a>
              </div>

              {/* Direct Core Harness Links */}
              <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1.5 font-mono text-xs text-forge-muted">
                <span>Core engine:</span>
                <a
                  href="https://github.com/shivangCS4/WORKSHOP/blob/main/core/verification_guard.py"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-forge-ink transition-colors hover:text-forge-amber hover:underline"
                >
                  core/verification_guard.py
                </a>
                <a
                  href="https://github.com/shivangCS4/WORKSHOP/blob/main/core/repo_ingestor.py"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-forge-ink transition-colors hover:text-forge-amber hover:underline"
                >
                  core/repo_ingestor.py
                </a>
              </div>
            </div>

            {/* Right Deterministic Verification Receipt */}
            <div className="lg:col-span-5">
              <div className="rounded-xl border border-forge-border bg-forge-surface p-5">
                <div className="flex items-center justify-between border-b border-forge-border pb-3">
                  <span className="font-mono text-xs font-semibold text-forge-amber">
                    HARNESS EXECUTION RECEIPT
                  </span>
                  <span className="inline-flex items-center gap-1.5 font-mono text-xs text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    main protected
                  </span>
                </div>

                <div className="mt-4 space-y-3 font-mono text-xs">
                  <div className="flex items-center justify-between rounded-lg border border-forge-border bg-forge-bg px-3.5 py-2.5">
                    <span className="text-forge-muted">Target Package</span>
                    <span className="text-forge-ink">{graph.package}</span>
                  </div>
                  <div className="flex items-center justify-between rounded-lg border border-forge-border bg-forge-bg px-3.5 py-2.5">
                    <span className="text-forge-muted">Verified Benchmarks</span>
                    <span className="text-emerald-300 tabular-nums">
                      {telemetry.confusion_matrix.tp} TP · F1 {telemetry.confusion_matrix.f1_score.toFixed(2)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between rounded-lg border border-forge-border bg-forge-bg px-3.5 py-2.5">
                    <span className="text-forge-muted">AST Knowledge Graph</span>
                    <span className="text-forge-ink tabular-nums">
                      {graph.summary.total_nodes} nodes · {graph.summary.total_edges} edges
                    </span>
                  </div>
                  <div className="flex items-center justify-between rounded-lg border border-forge-border bg-forge-bg px-3.5 py-2.5">
                    <span className="text-forge-muted">RL Pacing Policy</span>
                    <span className="text-amber-300">
                      {telemetry.rl_state.pacing_mode} (batch={telemetry.rl_state.batch_size})
                    </span>
                  </div>
                  <div className="flex items-center justify-between rounded-lg border border-forge-border bg-forge-bg px-3.5 py-2.5">
                    <span className="text-forge-muted">Active Skills &amp; MCPs</span>
                    <span className="text-forge-ink tabular-nums">
                      {skills.skills_count} skills · {skills.mcp_count} MCPs
                    </span>
                  </div>
                </div>

                <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-forge-border bg-forge-bg p-3 text-xs text-forge-muted">
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-forge-amber" />
                  <span>
                    Every task executes inside a disposable <code className="font-mono text-forge-ink">/tmp/fb_wt_*</code>{" "}
                    worktree with 4 pytest checks and ≥ 50% AST mutant kill verification.
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <LiveVerificationPanel />

      <TaskMutationStudio
        liveConnected={liveConnected}
        onRefreshTelemetry={refreshAll}
      />

      <SuperpowersPipelinePanel superpowers={skills.superpowers_v7} />

      <KnowledgeGraphAndSkills graph={graph} skills={skills} />

      <TelemetryAndCoFounders telemetry={telemetry} />
    </main>
  );
}
