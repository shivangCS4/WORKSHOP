"use client";

import React, { useState } from "react";
import {
  CheckCircle2,
  GitFork,
  SearchCheck,
  ShieldCheck,
  Workflow,
  XCircle,
} from "lucide-react";
import { fetchSessionForensics, triggerParallelDispatch } from "@/lib/api";
import {
  FALLBACK_SUPERPOWERS_V7,
  SIMULATED_PARALLEL_DISPATCH,
  SIMULATED_SESSION_FORENSICS,
} from "@/lib/fallbackData";
import type {
  ParallelDispatchPayload,
  SessionForensicsPayload,
  SuperpowersV7Inventory,
} from "@/lib/types";

interface SuperpowersPipelinePanelProps {
  superpowers?: SuperpowersV7Inventory;
}

export function SuperpowersPipelinePanel({
  superpowers,
}: SuperpowersPipelinePanelProps) {
  const inventory = superpowers ?? FALLBACK_SUPERPOWERS_V7;
  const [parallelResult, setParallelResult] = useState<ParallelDispatchPayload>(
    SIMULATED_PARALLEL_DISPATCH
  );
  const [forensics, setForensics] = useState<SessionForensicsPayload>(
    SIMULATED_SESSION_FORENSICS
  );
  const [busy, setBusy] = useState<"parallel" | "diagnose" | null>(null);
  const [lastMode, setLastMode] = useState<"live" | "sim">("sim");

  async function handleParallelDispatch() {
    setBusy("parallel");
    try {
      const res = await triggerParallelDispatch();
      setParallelResult(res.data);
      setLastMode(res.live ? "live" : "sim");
    } finally {
      setBusy(null);
    }
  }

  async function handleRunForensics() {
    setBusy("diagnose");
    try {
      const res = await fetchSessionForensics();
      setForensics(res.data);
      setLastMode(res.live ? "live" : "sim");
    } finally {
      setBusy(null);
    }
  }

  const primaryTrack = parallelResult.results[0];
  const specOk = primaryTrack?.review.spec_compliance.passed ?? true;
  const qualityOk = primaryTrack?.review.code_quality.passed ?? true;

  return (
    <section
      id="superpowers"
      className="border-t border-forge-border bg-forge-bg py-14 sm:py-16"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-forge-ink sm:text-3xl">
              Superpowers v7.0.2 Execution Pipeline
            </h2>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-forge-muted sm:text-base">
              Native <code className="font-mono text-forge-ink">obra/superpowers</code>{" "}
              integration enforcing Two-Stage Review, 4-phase systematic debugging, concurrent
              worktree dispatch, and session forensics across all {inventory.total_sub_skills}{" "}
              installed skills.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={handleParallelDispatch}
              disabled={busy !== null}
              className="inline-flex items-center gap-2 rounded-lg bg-forge-amber px-4 py-2.5 text-sm font-semibold text-zinc-950 transition-colors hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-60"
            >
              <GitFork className="h-4 w-4" />
              {busy === "parallel"
                ? "Dispatching 2x Worktrees..."
                : "Dispatch Parallel Worktrees (2x)"}
            </button>

            <button
              type="button"
              onClick={handleRunForensics}
              disabled={busy !== null}
              className="inline-flex items-center gap-2 rounded-lg border border-forge-border bg-forge-surface px-4 py-2.5 text-sm font-semibold text-forge-ink transition-colors hover:border-forge-muted hover:bg-forge-panel disabled:cursor-not-allowed disabled:opacity-60"
            >
              <SearchCheck className="h-4 w-4 text-sky-400" />
              {busy === "diagnose"
                ? "Auditing Session..."
                : "Run Session Forensics"}
            </button>
          </div>
        </div>

        {/* Two-Stage Review Gate */}
        <div className="mt-8 rounded-xl border border-forge-border bg-forge-surface p-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-forge-border pb-4">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-emerald-400" />
              <h3 className="text-sm font-semibold text-forge-ink">
                Two-Stage Subagent Review Gate
              </h3>
            </div>
            <span className="font-mono text-xs text-forge-muted tabular-nums">
              {lastMode === "live" ? "Live API" : "Simulation Fallback"} ·{" "}
              {parallelResult.elapsed_ms} ms · worktree_clean={String(parallelResult.worktree_clean)}
            </span>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="flex items-center justify-between rounded-lg border border-forge-border bg-forge-bg p-4">
              <div>
                <p className="font-mono text-xs text-forge-muted">Stage 1 · Spec Compliance</p>
                <p className="mt-1 text-sm font-semibold text-forge-ink">
                  Diff bounded to <code className="font-mono">sample_shop_app/</code> &amp;
                  protected paths untouched
                </p>
              </div>
              <span
                className={`inline-flex shrink-0 items-center gap-1.5 rounded px-2.5 py-1 font-mono text-xs font-semibold ${
                  specOk
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-red-500/15 text-red-300"
                }`}
              >
                {specOk ? (
                  <CheckCircle2 className="h-3.5 w-3.5" />
                ) : (
                  <XCircle className="h-3.5 w-3.5" />
                )}
                Spec Compliance: {specOk ? "PASS" : "FAIL"}
              </span>
            </div>

            <div className="flex items-center justify-between rounded-lg border border-forge-border bg-forge-bg p-4">
              <div>
                <p className="font-mono text-xs text-forge-muted">Stage 2 · Code Quality Audit</p>
                <p className="mt-1 text-sm font-semibold text-forge-ink">
                  Zero <code className="font-mono">assert True</code>, empty tests, bare{" "}
                  <code className="font-mono">except:</code>, or SUT mocks
                </p>
              </div>
              <span
                className={`inline-flex shrink-0 items-center gap-1.5 rounded px-2.5 py-1 font-mono text-xs font-semibold ${
                  qualityOk
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-red-500/15 text-red-300"
                }`}
              >
                {qualityOk ? (
                  <CheckCircle2 className="h-3.5 w-3.5" />
                ) : (
                  <XCircle className="h-3.5 w-3.5" />
                )}
                Code Quality Audit: {qualityOk ? "PASS" : "FAIL"}
              </span>
            </div>
          </div>

          {/* Parallel 2x Track Readout */}
          <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
            {parallelResult.results.map((track) => (
              <div
                key={track.track}
                className="rounded-lg border border-forge-border bg-forge-bg px-4 py-3 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-forge-amber">
                    Track {track.track} · {track.task_id}
                  </span>
                  <span className="font-mono text-emerald-300 tabular-nums">
                    kill {Math.round(track.mutant_kill_rate * 1000) / 10}% ·{" "}
                    {track["4_check_verified"] ? "4/4 PASS" : "FAIL"}
                  </span>
                </div>
                <p className="mt-1 truncate font-mono text-[11px] text-forge-muted">
                  branch: {track.worktree_branch} (pruned)
                </p>
              </div>
            ))}
          </div>
        </div>

        {/* Categorized 15 Skills + Session Forensics */}
        <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* 15 Superpowers Skills Breakdown */}
          <div className="rounded-xl border border-forge-border bg-forge-surface p-5 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-forge-border pb-3">
              <div className="flex items-center gap-2">
                <Workflow className="h-4 w-4 text-forge-amber" />
                <h3 className="text-sm font-semibold text-forge-ink">
                  Superpowers v{inventory.version} Skill Matrix ({inventory.total_sub_skills}{" "}
                  Skills)
                </h3>
              </div>
              <span className="break-all font-mono text-xs text-forge-muted">
                .agents/skills/superpowers/skills/
              </span>
            </div>

            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
              {(
                Object.entries(inventory.categories) as Array<
                  [keyof SuperpowersV7Inventory["categories"], string[]]
                >
              ).map(([category, items]) => (
                <div
                  key={category}
                  className="rounded-lg border border-forge-border bg-forge-bg p-3.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-forge-ink">
                      {category}
                    </span>
                    <span className="font-mono text-[11px] text-forge-muted tabular-nums">
                      {items.length}
                    </span>
                  </div>
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {items.map((skillName) => (
                      <span
                        key={skillName}
                        className="rounded border border-forge-border bg-forge-surface px-2 py-0.5 font-mono text-[11px] text-forge-ink"
                      >
                        {skillName}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Session Forensics Report */}
          <div className="rounded-xl border border-forge-border bg-forge-surface p-5 lg:col-span-5">
            <div className="flex items-center justify-between border-b border-forge-border pb-3">
              <h3 className="text-sm font-semibold text-forge-ink">
                Session Forensics (`diagnosing-superpowers`)
              </h3>
              <span
                className={`rounded px-2 py-0.5 font-mono text-xs font-semibold ${
                  forensics.health_verdict === "HEALTHY"
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-amber-500/15 text-amber-300"
                }`}
              >
                {forensics.health_verdict}
              </span>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3 font-mono text-xs tabular-nums">
              <div className="rounded-lg border border-forge-border bg-forge-bg p-3">
                <p className="text-forge-muted">4-Check Bundles</p>
                <p className="mt-1 text-base font-bold text-forge-ink">
                  {forensics.review_gate_stats.four_check_verified_count} /{" "}
                  {forensics.review_gate_stats.total_task_bundles}
                </p>
              </div>
              <div className="rounded-lg border border-forge-border bg-forge-bg p-3">
                <p className="text-forge-muted">Avg Mutant Kill</p>
                <p className="mt-1 text-base font-bold text-emerald-300">
                  {Math.round(forensics.review_gate_stats.avg_mutant_kill_rate * 1000) / 10}%
                </p>
              </div>
            </div>

            <div className="mt-4">
              <p className="text-xs font-semibold text-forge-ink">
                Evidence Citations (path:line)
              </p>
              <ul className="mt-2 space-y-1.5">
                {forensics.evidence_citations.slice(0, 4).map((cite, idx) => (
                  <li
                    key={idx}
                    className="truncate rounded border border-forge-border bg-forge-bg px-2.5 py-1.5 font-mono text-[11px] text-forge-muted"
                  >
                    {cite}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
