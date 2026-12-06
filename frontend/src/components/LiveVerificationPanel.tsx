"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  ExternalLink,
  FolderCheck,
  GitPullRequest,
  Play,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import {
  API_BASE_URL,
  checkBackendHealth,
  runVerifyExternalGate,
} from "@/lib/api";
import {
  SIMULATED_VERIFY_EXTERNAL_REPORTS,
  VERIFY_EXTERNAL_PRESETS,
} from "@/lib/fallbackData";
import type {
  BackendHealthStatus,
  VerificationComponentReport,
} from "@/lib/types";

type InputMode = "inline" | "github";

export function LiveVerificationPanel() {
  const initialPreset = VERIFY_EXTERNAL_PRESETS[0];

  const [health, setHealth] = useState<BackendHealthStatus>({ live: false });
  const [checkingHealth, setCheckingHealth] = useState(false);

  const [activePresetId, setActivePresetId] = useState<string>(initialPreset.id);
  const [inputMode, setInputMode] = useState<InputMode>("inline");
  const [repoUrl, setRepoUrl] = useState("https://github.com/pallets/itsdangerous");
  const [filename, setFilename] = useState(initialPreset.filename);
  const [code, setCode] = useState(initialPreset.code);
  const [testFilename, setTestFilename] = useState(initialPreset.test_filename);
  const [testCode, setTestCode] = useState(initialPreset.test_code);
  const [patchDiff, setPatchDiff] = useState(initialPreset.patch_diff);
  const [patchedCode, setPatchedCode] = useState(initialPreset.patched_code ?? "");
  const [targetFilesCsv, setTargetFilesCsv] = useState("");
  const [minKillRate, setMinKillRate] = useState(initialPreset.min_kill_rate);

  const [running, setRunning] = useState(false);
  const [runLive, setRunLive] = useState(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [report, setReport] = useState<VerificationComponentReport>(
    SIMULATED_VERIFY_EXTERNAL_REPORTS[initialPreset.id]
  );
  const [showRawJson, setShowRawJson] = useState(false);

  async function refreshHealth() {
    setCheckingHealth(true);
    try {
      const status = await checkBackendHealth();
      setHealth(status);
      setRunLive(status.live);
    } finally {
      setCheckingHealth(false);
    }
  }

  useEffect(() => {
    void refreshHealth();
  }, []);

  function applyPreset(presetId: string) {
    const found = VERIFY_EXTERNAL_PRESETS.find((p) => p.id === presetId);
    if (!found) return;
    setActivePresetId(found.id);
    setInputMode("inline");
    setFilename(found.filename);
    setCode(found.code);
    setTestFilename(found.test_filename);
    setTestCode(found.test_code);
    setPatchDiff(found.patch_diff);
    setPatchedCode(found.patched_code ?? "");
    setMinKillRate(found.min_kill_rate);
    setErrorBanner(null);
    setReport(SIMULATED_VERIFY_EXTERNAL_REPORTS[found.id]);
  }

  async function handleRunVerification() {
    setRunning(true);
    setErrorBanner(null);
    try {
      const parsedTargets = targetFilesCsv
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);

      const payload =
        inputMode === "github"
          ? {
              repo_url: repoUrl.trim(),
              test_filename: testFilename.trim() || "test_verify.py",
              test_code: testCode,
              patch_diff: patchDiff.trim() ? patchDiff : undefined,
              target_files: parsedTargets.length ? parsedTargets : undefined,
              min_kill_rate: minKillRate,
            }
          : {
              filename: filename.trim() || "snippet.py",
              code,
              test_filename: testFilename.trim() || "test_verify.py",
              test_code: testCode,
              patch_diff: patchDiff.trim() ? patchDiff : undefined,
              patched_code: patchedCode.trim() ? patchedCode : undefined,
              min_kill_rate: minKillRate,
            };

      const res = await runVerifyExternalGate(
        payload,
        inputMode === "inline" ? activePresetId : undefined
      );
      setRunLive(res.live);
      if (res.live) {
        setHealth((prev) => ({ ...prev, live: true }));
      }
      if (res.error) {
        setErrorBanner(res.error);
      } else if (res.report) {
        setReport(res.report);
      }
    } finally {
      setRunning(false);
    }
  }

  const killPct = Math.round(report.mutation_kill_rate * 1000) / 10;
  const isPass = report.status === "PASS";
  const isConnected = health.live || runLive;

  return (
    <section
      id="verify-external"
      className="border-t border-forge-border bg-forge-surface/30 py-14 sm:py-16"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-forge-ink sm:text-3xl">
              Live Verification Gate
            </h2>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-forge-muted sm:text-base">
              Execute M2 Dual Verification against{" "}
              <code className="font-mono text-forge-ink">POST /api/v1/verify-external</code>: prove
              the bug fails on base, confirm the patch fixes it, and enforce AST mutation kill
              strength inside an isolated sandbox.{" "}
              <a
                href="https://github.com/shivangCS4/WORKSHOP/blob/main/core/verification_guard.py"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-mono text-xs text-forge-amber hover:underline"
              >
                Inspect verification_guard.py
                <ExternalLink className="h-3 w-3" />
              </a>
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <span
              className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 font-mono text-xs ${
                isConnected
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                  : "border-amber-500/40 bg-amber-500/10 text-amber-300"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  isConnected ? "bg-forge-emerald" : "bg-forge-amber"
                }`}
              />
              {isConnected
                ? `Live Engine Connected (${API_BASE_URL})`
                : "Demo Fallback Mode"}
            </span>

            <button
              type="button"
              onClick={() => void refreshHealth()}
              disabled={checkingHealth}
              aria-label="Check backend health"
              className="inline-flex items-center gap-1.5 rounded-lg border border-forge-border bg-forge-surface px-3 py-1.5 font-mono text-xs text-forge-ink transition-colors hover:border-forge-muted disabled:cursor-not-allowed disabled:opacity-60"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${checkingHealth ? "animate-spin" : ""}`}
              />
              Check /health
            </button>
          </div>
        </div>

        {/* Presets & Source Mode Selector */}
        <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left: Submission Controls */}
          <div className="rounded-xl border border-forge-border bg-forge-surface p-5 lg:col-span-6">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-forge-border pb-4">
              <div>
                <h3 className="text-sm font-semibold text-forge-ink">
                  1-Click Hackathon Presets &amp; Input
                </h3>
                <p className="mt-0.5 text-xs text-forge-muted">
                  Load a ready reproducer or switch to custom GitHub / inline verification.
                </p>
              </div>

              <div
                role="group"
                aria-label="Verification input mode"
                className="inline-flex rounded-lg border border-forge-border bg-forge-bg p-0.5"
              >
                <button
                  type="button"
                  onClick={() => setInputMode("inline")}
                  aria-label="Inline code mode"
                  className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                    inputMode === "inline"
                      ? "bg-forge-panel text-forge-amber"
                      : "text-forge-muted hover:text-forge-ink"
                  }`}
                >
                  Inline Code
                </button>
                <button
                  type="button"
                  onClick={() => setInputMode("github")}
                  aria-label="GitHub repo mode"
                  className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                    inputMode === "github"
                      ? "bg-forge-panel text-forge-amber"
                      : "text-forge-muted hover:text-forge-ink"
                  }`}
                >
                  GitHub URL
                </button>
              </div>
            </div>

            {/* Preset Buttons */}
            <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {VERIFY_EXTERNAL_PRESETS.map((preset) => {
                const selected =
                  inputMode === "inline" && activePresetId === preset.id;
                return (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => applyPreset(preset.id)}
                    aria-label={`Load preset ${preset.label}`}
                    className={`rounded-lg border p-3 text-left transition-colors ${
                      selected
                        ? "border-forge-amber bg-amber-500/10"
                        : "border-forge-border bg-forge-bg hover:border-forge-muted"
                    }`}
                  >
                    <p className="text-xs font-semibold text-forge-ink">
                      {preset.label}
                    </p>
                    <p className="mt-1 text-[11px] leading-relaxed text-forge-muted">
                      {preset.summary}
                    </p>
                  </button>
                );
              })}
            </div>

            {/* Inputs */}
            <div className="mt-4 space-y-3">
              {inputMode === "github" ? (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <label className="block text-xs text-forge-muted sm:col-span-2">
                    <span className="font-medium text-forge-ink">
                      Public GitHub Repo URL
                    </span>
                    <input
                      type="url"
                      value={repoUrl}
                      onChange={(e) => setRepoUrl(e.target.value)}
                      placeholder="https://github.com/owner/repo"
                      className="mt-1 w-full rounded-lg border border-forge-border bg-forge-bg px-3 py-2 font-mono text-xs text-forge-ink focus:border-forge-amber focus:outline-none"
                    />
                  </label>
                  <label className="block text-xs text-forge-muted sm:col-span-2">
                    <span className="font-medium text-forge-ink">
                      Target Files (comma-separated, optional)
                    </span>
                    <input
                      type="text"
                      value={targetFilesCsv}
                      onChange={(e) => setTargetFilesCsv(e.target.value)}
                      placeholder="src/itsdangerous/signer.py"
                      className="mt-1 w-full rounded-lg border border-forge-border bg-forge-bg px-3 py-2 font-mono text-xs text-forge-ink focus:border-forge-amber focus:outline-none"
                    />
                  </label>
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <label className="block text-xs text-forge-muted">
                    <span className="font-medium text-forge-ink">Module Filename</span>
                    <input
                      type="text"
                      value={filename}
                      onChange={(e) => setFilename(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-forge-border bg-forge-bg px-3 py-2 font-mono text-xs text-forge-ink focus:border-forge-amber focus:outline-none"
                    />
                  </label>
                  <label className="block text-xs text-forge-muted">
                    <span className="font-medium text-forge-ink">Test Filename</span>
                    <input
                      type="text"
                      value={testFilename}
                      onChange={(e) => setTestFilename(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-forge-border bg-forge-bg px-3 py-2 font-mono text-xs text-forge-ink focus:border-forge-amber focus:outline-none"
                    />
                  </label>
                  <label className="block text-xs text-forge-muted sm:col-span-2">
                    <span className="font-medium text-forge-ink">
                      Unpatched Base Python Code
                    </span>
                    <textarea
                      rows={4}
                      value={code}
                      onChange={(e) => setCode(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-forge-border bg-forge-bg p-2.5 font-mono text-xs text-forge-ink focus:border-forge-amber focus:outline-none"
                    />
                  </label>
                </div>
              )}

              <label className="block text-xs text-forge-muted">
                <span className="font-medium text-forge-ink">
                  Unified Patch Diff (or Patched Code below)
                </span>
                <textarea
                  rows={4}
                  value={patchDiff}
                  onChange={(e) => setPatchDiff(e.target.value)}
                  placeholder="--- a/pricing_rule.py&#10;+++ b/pricing_rule.py"
                  className="mt-1 w-full rounded-lg border border-forge-border bg-forge-bg p-2.5 font-mono text-xs text-forge-ink focus:border-forge-amber focus:outline-none"
                />
              </label>

              {inputMode === "inline" && !patchDiff.trim() && (
                <label className="block text-xs text-forge-muted">
                  <span className="font-medium text-forge-ink">
                    Patched Code Replacement
                  </span>
                  <textarea
                    rows={4}
                    value={patchedCode}
                    onChange={(e) => setPatchedCode(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-forge-border bg-forge-bg p-2.5 font-mono text-xs text-forge-ink focus:border-forge-amber focus:outline-none"
                  />
                </label>
              )}

              <label className="block text-xs text-forge-muted">
                <span className="font-medium text-forge-ink">
                  Pytest Reproducer Snippet
                </span>
                <textarea
                  rows={4}
                  value={testCode}
                  onChange={(e) => setTestCode(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-forge-border bg-forge-bg p-2.5 font-mono text-xs text-forge-ink focus:border-forge-amber focus:outline-none"
                />
              </label>
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-forge-border pt-4">
              <label className="flex items-center gap-2 font-mono text-xs text-forge-muted">
                <span>Min Kill Rate</span>
                <input
                  type="number"
                  min={0}
                  max={1}
                  step={0.05}
                  value={minKillRate}
                  onChange={(e) => setMinKillRate(Number(e.target.value) || 0.5)}
                  className="w-20 rounded-md border border-forge-border bg-forge-bg px-2 py-1 text-forge-ink focus:border-forge-amber focus:outline-none"
                />
              </label>

              <button
                type="button"
                onClick={() => void handleRunVerification()}
                disabled={running}
                aria-label="Run Verification Gate"
                className="inline-flex items-center gap-2 rounded-lg bg-forge-amber px-4 py-2.5 text-sm font-semibold text-zinc-950 transition-colors hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <Play className="h-4 w-4" />
                {running ? "Running Dual Verification..." : "Run Verification Gate"}
              </button>
            </div>
          </div>

          {/* Right: Structured VerificationComponentReport */}
          <div className="flex flex-col space-y-5 rounded-xl border border-forge-border bg-forge-surface p-5 lg:col-span-6">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-forge-border pb-4">
              <div className="flex items-center gap-2">
                <GitPullRequest className="h-4 w-4 text-forge-amber" />
                <h3 className="text-sm font-semibold text-forge-ink">
                  VerificationComponentReport
                </h3>
              </div>

              <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
                <span className="inline-flex items-center gap-1 text-forge-muted tabular-nums">
                  <Clock className="h-3.5 w-3.5" />
                  {report.duration_ms.toFixed(1)} ms
                </span>
                <span
                  className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1 font-semibold ${
                    isPass
                      ? "bg-emerald-500/15 text-emerald-300"
                      : "bg-red-500/15 text-red-300"
                  }`}
                >
                  {isPass ? (
                    <CheckCircle2 className="h-3.5 w-3.5" />
                  ) : (
                    <XCircle className="h-3.5 w-3.5" />
                  )}
                  {report.status}
                  {report.error_code ? ` · ${report.error_code}` : ""}
                </span>
              </div>
            </div>

            {errorBanner && (
              <div className="flex items-start gap-2.5 rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-200">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
                <span className="break-words">{errorBanner}</span>
              </div>
            )}

            {/* 3 Gate Checks */}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="rounded-lg border border-forge-border bg-forge-bg p-3.5">
                <p className="font-mono text-[11px] text-forge-muted">Gate 1</p>
                <p className="mt-1 text-xs font-semibold text-forge-ink">
                  Bug Reproduced
                </p>
                <p
                  className={`mt-2 inline-flex items-center gap-1 font-mono text-xs font-semibold ${
                    report.bug_reproduced ? "text-emerald-300" : "text-red-300"
                  }`}
                >
                  {report.bug_reproduced ? (
                    <CheckCircle2 className="h-3.5 w-3.5" />
                  ) : (
                    <XCircle className="h-3.5 w-3.5" />
                  )}
                  {report.bug_reproduced ? "FAIL -> PROVEN" : "NOT REPRODUCED"}
                </p>
              </div>

              <div className="rounded-lg border border-forge-border bg-forge-bg p-3.5">
                <p className="font-mono text-[11px] text-forge-muted">Gate 2</p>
                <p className="mt-1 text-xs font-semibold text-forge-ink">
                  Post-Patch Passed
                </p>
                <p
                  className={`mt-2 inline-flex items-center gap-1 font-mono text-xs font-semibold ${
                    report.post_patch_pass ? "text-emerald-300" : "text-red-300"
                  }`}
                >
                  {report.post_patch_pass ? (
                    <CheckCircle2 className="h-3.5 w-3.5" />
                  ) : (
                    <XCircle className="h-3.5 w-3.5" />
                  )}
                  {report.post_patch_pass ? "PASS" : "FAILED"}
                </p>
              </div>

              <div className="rounded-lg border border-forge-border bg-forge-bg p-3.5">
                <p className="font-mono text-[11px] text-forge-muted">Isolation</p>
                <p className="mt-1 text-xs font-semibold text-forge-ink">
                  Workspace Cleanup
                </p>
                <p
                  className={`mt-2 inline-flex items-center gap-1 font-mono text-xs font-semibold ${
                    report.cleanup_ok ? "text-emerald-300" : "text-amber-300"
                  }`}
                >
                  <FolderCheck className="h-3.5 w-3.5" />
                  cleanup_ok={String(report.cleanup_ok)}
                </p>
              </div>
            </div>

            {/* AST Mutation Kill-Rate Gauge */}
            <div className="rounded-lg border border-forge-border bg-forge-bg p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-emerald-400" />
                  <span className="text-sm font-semibold text-forge-ink">
                    AST Mutation Kill-Rate
                  </span>
                </div>
                <span
                  className={`font-mono text-lg font-bold tabular-nums ${
                    report.mutation_kill_rate >= report.min_kill_rate
                      ? "text-emerald-300"
                      : "text-amber-300"
                  }`}
                >
                  {killPct}%
                </span>
              </div>

              <div className="mt-2.5 h-2.5 w-full overflow-hidden rounded-full bg-forge-surface">
                <div
                  className={`h-full rounded-full transition-all duration-300 ${
                    report.mutation_kill_rate >= report.min_kill_rate
                      ? "bg-forge-emerald"
                      : "bg-forge-amber"
                  }`}
                  style={{ width: `${Math.min(100, killPct)}%` }}
                />
              </div>

              <div className="mt-2 flex flex-wrap justify-between gap-2 font-mono text-xs text-forge-muted tabular-nums">
                <span>
                  Killed {report.killed_mutants} / {report.total_mutants} mutants
                </span>
                <span>
                  Stage: {report.stage} · Threshold ≥{" "}
                  {Math.round(report.min_kill_rate * 100)}%
                </span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-forge-muted">
                {report.message}
              </p>
            </div>

            {/* Surviving Mutants Table */}
            <div className="rounded-lg border border-forge-border bg-forge-bg p-4">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-semibold text-forge-ink">
                  Surviving Mutants ({report.surviving_mutants.length})
                </h4>
                <span className="font-mono text-[11px] text-forge-muted">
                  {report.target_files.join(", ") || "inline"}
                </span>
              </div>

              {report.surviving_mutants.length === 0 ? (
                <p className="mt-3 font-mono text-xs text-emerald-300">
                  Zero surviving mutants — all generated AST mutants killed.
                </p>
              ) : (
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full text-left font-mono text-xs">
                    <thead>
                      <tr className="border-b border-forge-border text-forge-muted">
                        <th className="py-1.5 pr-3 font-medium">File</th>
                        <th className="py-1.5 pr-3 font-medium">Line</th>
                        <th className="py-1.5 font-medium">Mutation</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-forge-border/60">
                      {report.surviving_mutants.map((m, idx) => (
                        <tr key={`${m.file}-${m.line}-${idx}`}>
                          <td className="py-1.5 pr-3 text-forge-ink">{m.file}</td>
                          <td className="py-1.5 pr-3 text-amber-300 tabular-nums">
                            L{m.line}
                          </td>
                          <td className="py-1.5 text-forge-muted">{m.mutation}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Expandable Raw JSON Report */}
            <div className="rounded-lg border border-forge-border bg-forge-bg">
              <button
                type="button"
                onClick={() => setShowRawJson((prev) => !prev)}
                aria-expanded={showRawJson}
                aria-label="Toggle raw JSON report"
                className="flex w-full items-center justify-between px-4 py-2.5 font-mono text-xs text-forge-muted transition-colors hover:text-forge-ink"
              >
                <span>Raw JSON Execution Report</span>
                {showRawJson ? (
                  <ChevronUp className="h-4 w-4" />
                ) : (
                  <ChevronDown className="h-4 w-4" />
                )}
              </button>
              {showRawJson && (
                <pre className="max-h-60 overflow-auto border-t border-forge-border p-3 font-mono text-[11px] leading-relaxed text-forge-ink">
                  {JSON.stringify(report, null, 2)}
                </pre>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
