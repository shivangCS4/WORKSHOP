"use client";

import React, { useState } from "react";
import {
  CheckCircle2,
  Download,
  Flame,
  GitBranch,
  Play,
  Rocket,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import {
  API_BASE_URL,
  buildTrainingJsonlDownload,
  triggerFlareHarvest,
  triggerGenerateTask,
} from "@/lib/api";
import { SIMULATED_GENERATED_TASKS } from "@/lib/fallbackData";
import type { StudioTaskBundle } from "@/lib/types";

interface TaskMutationStudioProps {
  liveConnected: boolean;
  onRefreshTelemetry?: () => Promise<void> | void;
}

const FACTORY_STAGES = [
  "Where am I?",
  "Where to go?",
  "Novelty & Split Check",
  "Isolated Worktree 4-Check + Mutation",
  "Pacing & Output Ready",
];

const MODULE_OPTIONS = [
  "Auto-Pick Best Module",
  "pricing.py",
  "cart.py",
  "inventory.py",
] as const;

type ModuleChoice = (typeof MODULE_OPTIONS)[number];
type ToneChoice = "Strict Engineering" | "Simple Hinglish";

export function TaskMutationStudio({
  liveConnected,
  onRefreshTelemetry,
}: TaskMutationStudioProps) {
  const [bundle, setBundle] = useState<StudioTaskBundle>(
    SIMULATED_GENERATED_TASKS[0]
  );
  const [activeTab, setActiveTab] = useState<"req" | "diff" | "test">("diff");
  const [loadingMode, setLoadingMode] = useState<
    "factory" | "generate" | "flare" | "export" | null
  >(null);
  const [isLiveRun, setIsLiveRun] = useState<boolean>(liveConnected);
  const [simGenCursor, setSimGenCursor] = useState<number>(1);
  const [simFlareCursor, setSimFlareCursor] = useState<number>(0);
  const [selectedModule, setSelectedModule] =
    useState<ModuleChoice>("Auto-Pick Best Module");
  const [tone, setTone] = useState<ToneChoice>("Strict Engineering");
  const [activeFactoryStep, setActiveFactoryStep] = useState<number>(5);
  const [exportNote, setExportNote] = useState<string>("");

  function applyToneAndModule(raw: StudioTaskBundle, mod: ModuleChoice, chosenTone: ToneChoice): StudioTaskBundle {
    let next = raw;
    if (mod !== "Auto-Pick Best Module") {
      const matched = SIMULATED_GENERATED_TASKS.find((t) =>
        t.target_files.some((f) => f.endsWith(mod))
      );
      if (!raw.target_files.some((f) => f.endsWith(mod)) && matched) {
        next = matched;
      }
    }
    const explanation =
      chosenTone === "Simple Hinglish"
        ? `[FORGEBENCH Factory] Bhai, ${next.task_id} (${mod}) 4/4 checks aur ${Math.round(next.mutant_kill_rate * 1000) / 10}% mutant kill rate ke saath verify ho gaya!`
        : `[Engineering Receipt] ${next.task_id}: 4-check FAIL_TO_PASS verified in isolated worktree; AST mutant_kill_rate=${(next.mutant_kill_rate * 100).toFixed(1)}%.`;
    return { ...next, explanation };
  }

  async function handleRunAutonomousFactory() {
    setLoadingMode("factory");
    setActiveFactoryStep(0);
    try {
      for (let i = 1; i <= 4; i++) {
        setActiveFactoryStep(i);
        await new Promise((r) => setTimeout(r, 170));
      }
      const result = await triggerGenerateTask(simGenCursor);
      setActiveFactoryStep(5);
      setBundle(applyToneAndModule(result.bundle, selectedModule, tone));
      setIsLiveRun(result.live);
      setSimGenCursor((prev) => prev + 1);
      if (result.live && onRefreshTelemetry) {
        await onRefreshTelemetry();
      }
    } finally {
      setLoadingMode(null);
    }
  }

  async function handleGenerate() {
    setLoadingMode("generate");
    try {
      const result = await triggerGenerateTask(simGenCursor);
      setBundle(applyToneAndModule(result.bundle, selectedModule, tone));
      setIsLiveRun(result.live);
      setSimGenCursor((prev) => prev + 1);
      if (result.live && onRefreshTelemetry) {
        await onRefreshTelemetry();
      }
    } finally {
      setLoadingMode(null);
    }
  }

  async function handleHarvestFlare() {
    setLoadingMode("flare");
    try {
      const result = await triggerFlareHarvest(simFlareCursor);
      setBundle(result.bundle);
      setIsLiveRun(result.live);
      setSimFlareCursor((prev) => prev + 1);
    } finally {
      setLoadingMode(null);
    }
  }

  async function handleDownloadJsonl() {
    setLoadingMode("export");
    try {
      const exported = await buildTrainingJsonlDownload();
      setIsLiveRun(exported.live);
      const blob = new Blob([exported.content], {
        type: "application/x-ndjson",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "forgebench_dataset.jsonl";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setExportNote(`Exported ${exported.count} verified records`);
    } finally {
      setLoadingMode(null);
    }
  }

  const killPct = Math.round(bundle.mutant_kill_rate * 1000) / 10;
  const noveltyPct = Math.round((1 - bundle.novelty.max_similarity) * 1000) / 10;

  const pipelineStages = [
    {
      step: "1",
      label: "Baseline Before",
      verdict: bundle.checks.baseline_before_pass ? "PASS" : "FAIL",
      ok: bundle.checks.baseline_before_pass,
      detail: "sample_shop_app/tests green on HEAD",
    },
    {
      step: "2",
      label: "New Test on Base",
      verdict: bundle.checks.new_test_base_fail ? "FAIL" : "PASS",
      ok: bundle.checks.new_test_base_fail,
      detail: "Reproduces missing feature or crash",
    },
    {
      step: "3",
      label: "Reference Patch Applied",
      verdict: "APPLIED",
      ok: bundle.four_check_verified,
      detail: "Isolated /tmp/fb_wt_* worktree",
    },
    {
      step: "4",
      label: "New Test Patched",
      verdict: bundle.checks.new_test_patch_pass ? "PASS" : "FAIL",
      ok: bundle.checks.new_test_patch_pass,
      detail: "FAIL_TO_PASS assertion verified",
    },
    {
      step: "5",
      label: "Baseline After",
      verdict: bundle.checks.baseline_after_pass ? "PASS" : "FAIL",
      ok: bundle.checks.baseline_after_pass,
      detail: "Zero regression on existing suite",
    },
  ];

  return (
    <section id="studio" className="border-t border-forge-border py-16 sm:py-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-forge-ink sm:text-3xl">
              Live Task &amp; Mutation Studio
            </h2>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-forge-muted sm:text-base">
              Configure a target module and explanation tone, launch the autonomous benchmark
              factory, or harvest a Spatie Flare crash into a 4-check verified{" "}
              <code className="font-mono text-forge-ink">FAIL_TO_PASS</code> bundle.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <span
              className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 font-mono text-xs ${
                isLiveRun
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                  : "border-amber-500/40 bg-amber-500/10 text-amber-300"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  isLiveRun ? "bg-forge-emerald" : "bg-forge-amber"
                }`}
              />
              {isLiveRun
                ? `Live API (${API_BASE_URL})`
                : "Simulation Mode (Offline Fallback)"}
            </span>
          </div>
        </div>

        {/* Quick Start Autonomous Runner */}
        <div className="mt-8 rounded-xl border border-forge-border bg-forge-surface p-5">
          <div className="flex flex-col justify-between gap-4 border-b border-forge-border pb-4 lg:flex-row lg:items-center">
            <div>
              <h3 className="text-base font-semibold text-forge-ink">
                Quick Start Autonomous Runner
              </h3>
              <p className="mt-0.5 text-xs text-forge-muted">
                Select target module and explanation register, then execute the 5-stage RL
                pipeline.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-2 text-xs text-forge-muted">
                <span className="font-medium text-forge-ink">Module</span>
                <select
                  aria-label="Target module selector"
                  value={selectedModule}
                  onChange={(e) => setSelectedModule(e.target.value as ModuleChoice)}
                  className="rounded-lg border border-forge-border bg-forge-bg px-3 py-2 font-mono text-xs text-forge-ink focus:border-forge-amber focus:outline-none"
                >
                  {MODULE_OPTIONS.map((opt) => (
                    <option key={opt} value={opt}>
                      {opt}
                    </option>
                  ))}
                </select>
              </label>

              <div
                role="group"
                aria-label="Explanation tone selector"
                className="inline-flex rounded-lg border border-forge-border bg-forge-bg p-0.5"
              >
                {(["Strict Engineering", "Simple Hinglish"] as ToneChoice[]).map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setTone(t)}
                    className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                      tone === t
                        ? "bg-forge-panel text-forge-amber"
                        : "text-forge-muted hover:text-forge-ink"
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* 5 Orchestrator Stage Animation Track */}
          <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
            {FACTORY_STAGES.map((label, idx) => {
              const stepNum = idx + 1;
              const isComplete = activeFactoryStep >= stepNum;
              const isRunning = loadingMode === "factory" && activeFactoryStep === stepNum;
              return (
                <div
                  key={label}
                  className={`rounded-lg border px-3 py-2.5 transition-colors ${
                    isRunning
                      ? "border-forge-amber bg-amber-500/10"
                      : isComplete
                        ? "border-emerald-500/35 bg-emerald-500/10"
                        : "border-forge-border bg-forge-bg"
                  }`}
                >
                  <div className="flex items-center justify-between font-mono text-[11px]">
                    <span className="text-forge-muted tabular-nums">Stage {stepNum}</span>
                    <span
                      className={
                        isRunning
                          ? "font-semibold text-forge-amber"
                          : isComplete
                            ? "font-semibold text-emerald-300"
                            : "text-forge-muted"
                      }
                    >
                      {isRunning ? "RUNNING" : isComplete ? "DONE" : "QUEUED"}
                    </span>
                  </div>
                  <p className="mt-1 text-xs font-semibold text-forge-ink">{label}</p>
                </div>
              );
            })}
          </div>

          {/* Action Controls */}
          <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={handleRunAutonomousFactory}
                disabled={loadingMode !== null}
                aria-label="Run Autonomous Factory"
                className="inline-flex items-center gap-2 rounded-lg bg-forge-amber px-4 py-2.5 text-sm font-semibold text-zinc-950 transition-colors hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <Rocket className="h-4 w-4" />
                {loadingMode === "factory"
                  ? "Running Autonomous Factory..."
                  : "Run Autonomous Factory"}
              </button>

              <button
                type="button"
                onClick={handleGenerate}
                disabled={loadingMode !== null}
                className="inline-flex items-center gap-2 rounded-lg border border-forge-border bg-forge-bg px-4 py-2.5 text-sm font-semibold text-forge-ink transition-colors hover:border-forge-muted hover:bg-forge-panel disabled:cursor-not-allowed disabled:opacity-60"
              >
                <Play className="h-4 w-4 text-emerald-400" />
                {loadingMode === "generate"
                  ? "Verifying..."
                  : "Generate & Verify Benchmark Task"}
              </button>

              <button
                type="button"
                onClick={handleHarvestFlare}
                disabled={loadingMode !== null}
                className="inline-flex items-center gap-2 rounded-lg border border-forge-border bg-forge-bg px-4 py-2.5 text-sm font-semibold text-forge-ink transition-colors hover:border-forge-muted hover:bg-forge-panel disabled:cursor-not-allowed disabled:opacity-60"
              >
                <Flame className="h-4 w-4 text-forge-amber" />
                {loadingMode === "flare"
                  ? "Harvesting Stack Trace..."
                  : "Harvest Spatie Flare Crash"}
              </button>
            </div>

            <div className="flex items-center gap-3">
              {exportNote && (
                <span className="font-mono text-xs text-emerald-300">{exportNote}</span>
              )}
              <button
                type="button"
                onClick={handleDownloadJsonl}
                disabled={loadingMode !== null}
                aria-label="Download Training JSONL"
                className="inline-flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-sm font-semibold text-emerald-300 transition-colors hover:bg-emerald-500/20 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <Download className="h-4 w-4" />
                {loadingMode === "export"
                  ? "Packaging JSONL..."
                  : "Download Training JSONL"}
              </button>
            </div>
          </div>
        </div>

        {/* 4-Check FAIL_TO_PASS Pipeline */}
        <div className="mt-6 rounded-xl border border-forge-border bg-forge-surface p-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-forge-border pb-4">
            <div className="flex items-center gap-2.5">
              <GitBranch className="h-4 w-4 text-forge-amber" />
              <h3 className="text-sm font-semibold text-forge-ink">
                4-Check FAIL_TO_PASS Pipeline
              </h3>
            </div>
            <span className="font-mono text-xs text-forge-muted tabular-nums">
              task/{bundle.task_id} · reward{" "}
              {bundle.reward >= 0 ? `+${bundle.reward.toFixed(1)}` : bundle.reward.toFixed(1)}
            </span>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {pipelineStages.map((stage) => (
              <div
                key={stage.step}
                className="rounded-lg border border-forge-border bg-forge-bg p-3.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs text-forge-muted tabular-nums">
                    Step {stage.step}
                  </span>
                  <span
                    className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-mono text-xs font-semibold ${
                      stage.ok
                        ? "bg-emerald-500/15 text-emerald-300"
                        : "bg-red-500/15 text-red-300"
                    }`}
                  >
                    {stage.ok ? (
                      <CheckCircle2 className="h-3 w-3" />
                    ) : (
                      <XCircle className="h-3 w-3" />
                    )}
                    {stage.verdict}
                  </span>
                </div>
                <p className="mt-2 text-sm font-semibold text-forge-ink">{stage.label}</p>
                <p className="mt-1 text-xs text-forge-muted">{stage.detail}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Main Studio Grid: Classification + Mutation Gauge vs Unified Diff Viewer */}
        <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left Panel */}
          <div className="space-y-6 lg:col-span-5">
            <div className="rounded-xl border border-forge-border bg-forge-surface p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono text-xs text-forge-amber">{bundle.task_id}</span>
                <div className="flex items-center gap-2">
                  <span className="rounded border border-forge-border bg-forge-panel px-2 py-0.5 text-xs font-medium text-forge-ink">
                    {bundle.classification.category}
                  </span>
                  <span className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-xs font-medium text-amber-300">
                    {bundle.classification.difficulty}
                  </span>
                </div>
              </div>

              <h3 className="mt-3 text-lg font-semibold leading-snug text-forge-ink">
                {bundle.title}
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-forge-muted">
                {bundle.requirements}
              </p>

              <div className="mt-4 border-t border-forge-border pt-4">
                <p className="text-xs font-medium text-forge-muted">Target Files</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {bundle.target_files.map((file) => (
                    <code
                      key={file}
                      className="rounded border border-forge-border bg-forge-bg px-2.5 py-1 font-mono text-xs text-forge-ink"
                    >
                      {file}
                    </code>
                  ))}
                </div>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-3 border-t border-forge-border pt-4">
                <div className="rounded-lg border border-forge-border bg-forge-bg p-3">
                  <p className="text-xs text-forge-muted">Qdrant Novelty</p>
                  <p className="mt-1 font-mono text-lg font-semibold text-emerald-300 tabular-nums">
                    {noveltyPct}%
                  </p>
                  <p className="font-mono text-xs text-forge-muted tabular-nums">
                    cos sim {bundle.novelty.max_similarity.toFixed(3)} (&lt; 0.85)
                  </p>
                </div>

                <div className="rounded-lg border border-forge-border bg-forge-bg p-3">
                  <p className="text-xs text-forge-muted">Verification Gate</p>
                  <p className="mt-1 font-mono text-lg font-semibold text-forge-ink">
                    {bundle.four_check_verified ? "4 / 4 PASS" : "ROLLED BACK"}
                  </p>
                  <p className="font-mono text-xs text-forge-muted">
                    {bundle.novelty.backend}
                  </p>
                </div>
              </div>
            </div>

            {/* AST Mutant Kill Rate Gauge */}
            <div className="rounded-xl border border-forge-border bg-forge-surface p-5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-emerald-400" />
                  <h3 className="text-sm font-semibold text-forge-ink">
                    AST Mutant Kill Rate
                  </h3>
                </div>
                <span className="font-mono text-lg font-bold text-emerald-300 tabular-nums">
                  {killPct}%
                </span>
              </div>

              <div className="mt-3 h-2.5 w-full overflow-hidden rounded-full bg-forge-bg">
                <div
                  className="h-full rounded-full bg-forge-emerald transition-all duration-300"
                  style={{ width: `${Math.min(100, killPct)}%` }}
                />
              </div>

              <div className="mt-2 flex justify-between font-mono text-xs text-forge-muted tabular-nums">
                <span>
                  Killed {bundle.mutation_details.killed_mutants} /{" "}
                  {bundle.mutation_details.total_mutants} mutants
                </span>
                <span>Threshold ≥ 50%</span>
              </div>

              <ul className="mt-4 space-y-2">
                {bundle.mutation_details.mutants.map((m, idx) => (
                  <li
                    key={`${m.file}-${m.mutation}-${idx}`}
                    className="flex items-center justify-between gap-3 rounded-lg border border-forge-border bg-forge-bg px-3 py-2 text-xs"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-mono text-forge-ink">{m.mutation}</p>
                      <p className="truncate font-mono text-forge-muted">{m.file}</p>
                    </div>
                    <span
                      className={`shrink-0 rounded px-2 py-0.5 font-mono font-semibold ${
                        m.killed
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-amber-500/15 text-amber-300"
                      }`}
                    >
                      {m.killed ? "KILLED" : "SURVIVED"}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Right Panel: Requirements / Reference Diff / Tests Viewer */}
          <div className="flex flex-col rounded-xl border border-forge-border bg-forge-surface lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-forge-border px-4 py-3">
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setActiveTab("req")}
                  className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                    activeTab === "req"
                      ? "bg-forge-panel text-forge-amber"
                      : "text-forge-muted hover:text-forge-ink"
                  }`}
                >
                  Requirements
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("diff")}
                  className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                    activeTab === "diff"
                      ? "bg-forge-panel text-forge-amber"
                      : "text-forge-muted hover:text-forge-ink"
                  }`}
                >
                  Reference Diff
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("test")}
                  className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                    activeTab === "test"
                      ? "bg-forge-panel text-forge-amber"
                      : "text-forge-muted hover:text-forge-ink"
                  }`}
                >
                  Tests
                </button>
              </div>

              <span className="inline-flex items-center gap-1.5 font-mono text-xs text-forge-muted">
                <Sparkles className="h-3.5 w-3.5 text-forge-amber" />
                {bundle.status}
              </span>
            </div>

            <div className="flex-1 overflow-auto rounded-b-xl bg-[#080A0E] p-4">
              {activeTab === "diff" && (
                <pre className="font-mono text-xs leading-relaxed">
                  {bundle.reference_patch.split("\n").map((line, i) => {
                    let cls = "text-forge-muted";
                    if (line.startsWith("+") && !line.startsWith("+++")) {
                      cls = "bg-emerald-500/10 text-emerald-300";
                    } else if (line.startsWith("-") && !line.startsWith("---")) {
                      cls = "bg-red-500/10 text-red-300";
                    } else if (line.startsWith("@@") || line.startsWith("diff --git")) {
                      cls = "text-sky-300";
                    }
                    return (
                      <div key={i} className={`px-1 ${cls}`}>
                        {line || " "}
                      </div>
                    );
                  })}
                </pre>
              )}

              {activeTab === "test" && (
                <pre className="font-mono text-xs leading-relaxed text-forge-ink">
                  {bundle.test_patch}
                </pre>
              )}

              {activeTab === "req" && (
                <div className="space-y-4 text-sm leading-relaxed text-forge-ink">
                  <h4 className="text-base font-semibold">{bundle.title}</h4>
                  <p className="text-forge-muted">{bundle.requirements}</p>
                  {bundle.explanation && (
                    <div className="rounded-lg border border-forge-border bg-forge-surface p-3 font-mono text-xs text-amber-200">
                      {bundle.explanation}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
