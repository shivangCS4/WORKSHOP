"use client";

import React from "react";
import { Activity, Bot, Brain, ExternalLink, Terminal, UserCheck } from "lucide-react";
import { ACTIVE_FOUNDERS_TEAM } from "@/lib/founders";
import type { TelemetryPayload } from "@/lib/types";

interface TelemetryAndCoFoundersProps {
  telemetry: TelemetryPayload;
}

export function TelemetryAndCoFounders({
  telemetry,
}: TelemetryAndCoFoundersProps) {
  const { rl_state, confusion_matrix, dataset_split, harness_guardrails, mdp_history } =
    telemetry;

  const totalFiles =
    dataset_split.context.length +
    dataset_split.validation.length +
    dataset_split.holdout.length;

  const pct = (n: number) => (totalFiles > 0 ? Math.round((n / totalFiles) * 100) : 0);

  return (
    <>
      {/* RL Orchestrator & ML Telemetry */}
      <section id="telemetry" className="border-t border-forge-border py-16 sm:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
            <div>
              <h2 className="text-2xl font-bold tracking-tight text-forge-ink sm:text-3xl">
                RL Orchestrator &amp; ML Telemetry
              </h2>
              <p className="mt-2 max-w-2xl text-sm leading-relaxed text-forge-muted sm:text-base">
                Markov Decision Process state transitions, dynamic temperature schedule,
                70/15/15 split generalization, confusion matrix metrics, and Harness 2.0
                self-improving guardrails.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
              <span className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 font-semibold text-emerald-300">
                Pacing: {rl_state.pacing_mode} (batch={rl_state.batch_size})
              </span>
              <span className="rounded-lg border border-forge-border bg-forge-surface px-3 py-1.5 text-forge-ink tabular-nums">
                HEAD {rl_state.commit_hash}
              </span>
            </div>
          </div>

          {/* MDP State + Reward Ledger + Temperature */}
          <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="rounded-xl border border-forge-border bg-forge-surface p-5 lg:col-span-5">
              <div className="flex items-center gap-2 border-b border-forge-border pb-3">
                <Activity className="h-4 w-4 text-forge-amber" />
                <h3 className="text-sm font-semibold text-forge-ink">
                  MDP Policy &amp; Dynamic Temperature
                </h3>
              </div>

              <div className="mt-4 grid grid-cols-3 gap-3 text-center">
                <div className="rounded-lg border border-forge-border bg-forge-bg p-3">
                  <p className="text-xs text-forge-muted">PROPOSE_TASK</p>
                  <p className="mt-1 font-mono text-base font-bold text-forge-amber tabular-nums">
                    T = 0.75
                  </p>
                </div>
                <div className="rounded-lg border border-forge-border bg-forge-bg p-3">
                  <p className="text-xs text-forge-muted">GEN_TEST / PATCH</p>
                  <p className="mt-1 font-mono text-base font-bold text-sky-300 tabular-nums">
                    T = 0.05
                  </p>
                </div>
                <div className="rounded-lg border border-forge-border bg-forge-bg p-3">
                  <p className="text-xs text-forge-muted">POST-ROLLBACK</p>
                  <p className="mt-1 font-mono text-base font-bold text-red-300 tabular-nums">
                    T = 0.00
                  </p>
                </div>
              </div>

              <div className="mt-4 space-y-2 border-t border-forge-border pt-4 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-forge-muted">Verified FAIL_TO_PASS + Novel</span>
                  <span className="font-mono font-semibold text-emerald-300 tabular-nums">
                    +1.0 reward
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-forge-muted">Qdrant Cosine Duplicate (≥ 0.85)</span>
                  <span className="font-mono font-semibold text-amber-300 tabular-nums">
                    -0.5 reward
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-forge-muted">Broken Patch or Trivial Base Pass</span>
                  <span className="font-mono font-semibold text-red-300 tabular-nums">
                    -1.0 reward
                  </span>
                </div>
              </div>

              {/* 70 / 15 / 15 Dataset Split */}
              <div className="mt-5 border-t border-forge-border pt-4">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-forge-ink">
                    70 / 15 / 15 Dataset Split (Target Modules)
                  </span>
                  <span className="font-mono text-forge-muted tabular-nums">
                    {totalFiles} modules
                  </span>
                </div>
                <div className="mt-2.5 flex h-3 w-full overflow-hidden rounded-full bg-forge-bg">
                  <div
                    className="bg-forge-amber"
                    style={{ width: `${pct(dataset_split.context.length)}%` }}
                    title={`Context (${dataset_split.context.length})`}
                  />
                  <div
                    className="bg-sky-400"
                    style={{ width: `${pct(dataset_split.validation.length)}%` }}
                    title={`Validation (${dataset_split.validation.length})`}
                  />
                  <div
                    className="bg-emerald-400"
                    style={{ width: `${pct(dataset_split.holdout.length)}%` }}
                    title={`Holdout (${dataset_split.holdout.length})`}
                  />
                </div>
                <div className="mt-2.5 grid grid-cols-3 gap-2 font-mono text-[11px] text-forge-muted">
                  <div>
                    <span className="text-forge-amber">Context ({dataset_split.context.length})</span>
                  </div>
                  <div>
                    <span className="text-sky-300">Val ({dataset_split.validation.length})</span>
                  </div>
                  <div>
                    <span className="text-emerald-300">Holdout ({dataset_split.holdout.length})</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Live Confusion Matrix + Guardrails */}
            <div className="space-y-6 lg:col-span-7">
              <div className="rounded-xl border border-forge-border bg-forge-surface p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-forge-border pb-3">
                  <h3 className="text-sm font-semibold text-forge-ink">
                    Live Confusion Matrix &amp; Evaluation Precision
                  </h3>
                  <div className="flex gap-4 font-mono text-xs tabular-nums">
                    <span className="text-forge-muted">
                      Precision <strong className="text-forge-ink">{confusion_matrix.precision.toFixed(2)}</strong>
                    </span>
                    <span className="text-forge-muted">
                      Recall <strong className="text-forge-ink">{confusion_matrix.recall.toFixed(2)}</strong>
                    </span>
                    <span className="text-emerald-300">
                      F1 <strong>{confusion_matrix.f1_score.toFixed(2)}</strong>
                    </span>
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3">
                    <p className="font-mono text-xs text-emerald-300">TP (Verified)</p>
                    <p className="mt-1 font-mono text-2xl font-bold text-forge-ink tabular-nums">
                      {confusion_matrix.tp}
                    </p>
                  </div>
                  <div className="rounded-lg border border-forge-border bg-forge-bg p-3">
                    <p className="font-mono text-xs text-forge-muted">FP (Base Pass)</p>
                    <p className="mt-1 font-mono text-2xl font-bold text-forge-ink tabular-nums">
                      {confusion_matrix.fp}
                    </p>
                  </div>
                  <div className="rounded-lg border border-forge-border bg-forge-bg p-3">
                    <p className="font-mono text-xs text-forge-muted">FN (Filtered)</p>
                    <p className="mt-1 font-mono text-2xl font-bold text-forge-ink tabular-nums">
                      {confusion_matrix.fn}
                    </p>
                  </div>
                  <div className="rounded-lg border border-forge-border bg-forge-bg p-3">
                    <p className="font-mono text-xs text-forge-muted">TN (Caught)</p>
                    <p className="mt-1 font-mono text-2xl font-bold text-forge-ink tabular-nums">
                      {confusion_matrix.tn}
                    </p>
                  </div>
                </div>

                {/* Recent MDP Episode Ledger */}
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full text-left font-mono text-xs">
                    <thead>
                      <tr className="border-b border-forge-border text-forge-muted">
                        <th className="py-2 pr-3 font-medium">Task ID</th>
                        <th className="py-2 pr-3 font-medium">4-Check</th>
                        <th className="py-2 pr-3 font-medium">Kill Rate</th>
                        <th className="py-2 text-right font-medium">Reward</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-forge-border/60">
                      {mdp_history.slice(-4).map((ep, idx) => (
                        <tr key={`${ep.task_id}-${idx}`}>
                          <td className="py-2 pr-3 text-forge-ink">{ep.task_id}</td>
                          <td className="py-2 pr-3 text-emerald-300">
                            {ep["4_check_verified"] === false ? "FAIL" : "PASS"}
                          </td>
                          <td className="py-2 pr-3 text-forge-muted tabular-nums">
                            {ep.mutant_kill_rate !== undefined
                              ? `${Math.round(ep.mutant_kill_rate * 1000) / 10}%`
                              : "100%"}
                          </td>
                          <td className="py-2 text-right font-semibold text-emerald-300 tabular-nums">
                            {ep.reward >= 0 ? `+${ep.reward.toFixed(1)}` : ep.reward.toFixed(1)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Harness 2.0 Guardrails */}
              <div className="rounded-xl border border-forge-border bg-forge-surface p-5">
                <div className="flex items-center justify-between border-b border-forge-border pb-3">
                  <h3 className="text-sm font-semibold text-forge-ink">
                    Harness 2.0 Learned Guardrails ({harness_guardrails.loop})
                  </h3>
                  <span className="font-mono text-xs text-forge-muted">
                    harness/failure_ledger.json
                  </span>
                </div>
                <ul className="mt-3 space-y-2">
                  {harness_guardrails.learned_guardrails.slice(0, 4).map((rule, idx) => (
                    <li
                      key={idx}
                      className="rounded-lg border border-forge-border bg-forge-bg px-3 py-2 text-xs leading-relaxed text-forge-muted"
                    >
                      {rule}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Founders & Core Team Section */}
      <section
        id="team"
        className="border-t border-forge-border bg-forge-surface/40 py-16 sm:py-20"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-forge-ink sm:text-3xl">
              Founders &amp; Core Team
            </h2>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-forge-muted sm:text-base">
              Engineering leadership alongside the three strictly isolated harness roles behind
              FORGEBENCH’s deterministic benchmark verification.
            </p>
          </div>

          {/* Asymmetric 2-part layout: Human Founder(s) + 3 Deterministic Harness Roles */}
          <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-5">
              {ACTIVE_FOUNDERS_TEAM.map((member) => (
                <div
                  key={member.id}
                  className="flex flex-col justify-between rounded-xl border border-amber-500/40 bg-forge-surface p-6"
                >
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-2 rounded-md bg-amber-500/15 px-2.5 py-1 font-mono text-xs font-semibold text-amber-300">
                        <UserCheck className="h-3.5 w-3.5" />
                        {member.badge}
                      </span>
                      <span className="font-mono text-xs text-forge-muted">
                        FORGEBENCH Core
                      </span>
                    </div>
                    <h3 className="mt-4 text-2xl font-bold text-forge-ink">
                      {member.name}
                    </h3>
                    <p className="mt-1 text-sm font-medium text-forge-amber">
                      {member.role}
                    </p>
                    <p className="mt-4 text-sm leading-relaxed text-forge-muted">
                      {member.bio}
                    </p>
                    <div className="mt-5 flex flex-wrap gap-2.5">
                      {member.githubUrl && (
                        <a
                          href={member.githubUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1.5 rounded-lg border border-forge-border bg-forge-bg px-3 py-1.5 font-mono text-xs text-forge-ink transition-colors hover:border-forge-amber hover:text-amber-300"
                        >
                          GitHub
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                      {member.linkedinUrl && (
                        <a
                          href={member.linkedinUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1.5 rounded-lg border border-forge-border bg-forge-bg px-3 py-1.5 font-mono text-xs text-forge-ink transition-colors hover:border-forge-amber hover:text-amber-300"
                        >
                          LinkedIn
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                      {member.profileUrl && !member.profileUrl.includes("[CO_FOUNDER_") && (
                        <a
                          href={member.profileUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1.5 rounded-lg border border-forge-border bg-forge-bg px-3 py-1.5 font-mono text-xs text-forge-ink transition-colors hover:border-forge-amber hover:text-amber-300"
                        >
                          Profile
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </div>
                  </div>
                  <div className="mt-6 flex flex-wrap gap-2 border-t border-forge-border pt-4 font-mono text-xs text-forge-muted">
                    {member.highlights.map((item, idx) => (
                      <React.Fragment key={item}>
                        {idx > 0 && <span>·</span>}
                        <span>{item}</span>
                      </React.Fragment>
                    ))}
                  </div>
                </div>
              ))}
            </div>

            <div className="space-y-4 lg:col-span-7">
              <div className="rounded-xl border border-forge-border bg-forge-surface p-5">
                <div className="flex items-start gap-3.5">
                  <div className="rounded-lg border border-forge-border bg-forge-bg p-2.5 text-forge-amber">
                    <Brain className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-semibold text-forge-ink">
                        Proposer Architect
                      </h3>
                      <span className="font-mono text-xs text-forge-muted">
                        Autonomous Co-Founder · T=0.75
                      </span>
                    </div>
                    <p className="mt-1.5 text-sm leading-relaxed text-forge-muted">
                      Consumes 4,000-token Karpathy Wiki slices and AST graph context to propose
                      novel feature, pricing, and Flare regression tasks gated by Qdrant
                      similarity (&lt; 0.85).
                    </p>
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-forge-border bg-forge-surface p-5">
                <div className="flex items-start gap-3.5">
                  <div className="rounded-lg border border-forge-border bg-forge-bg p-2.5 text-emerald-400">
                    <Terminal className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-semibold text-forge-ink">
                        Deterministic Verifier &amp; Mutation Tester
                      </h3>
                      <span className="font-mono text-xs text-forge-muted">
                        Autonomous Co-Founder · /tmp/fb_wt_*
                      </span>
                    </div>
                    <p className="mt-1.5 text-sm leading-relaxed text-forge-muted">
                      Executes all 4 <code className="font-mono text-forge-ink">pytest</code>{" "}
                      checks inside disposable git worktrees and injects AST mutants to enforce a
                      ≥ 50% mutant kill rate before any task commits.
                    </p>
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-forge-border bg-forge-surface p-5">
                <div className="flex items-start gap-3.5">
                  <div className="rounded-lg border border-forge-border bg-forge-bg p-2.5 text-sky-400">
                    <Bot className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-semibold text-forge-ink">
                        Harness 2.0 Self-Improver
                      </h3>
                      <span className="font-mono text-xs text-forge-muted">
                        Autonomous Co-Founder · Propose → Probe → Compose
                      </span>
                    </div>
                    <p className="mt-1.5 text-sm leading-relaxed text-forge-muted">
                      Probes every rejected episode signature (<code className="font-mono text-forge-ink">ImportError</code>,{" "}
                      <code className="font-mono text-forge-ink">TrivialPassOnBase</code>,{" "}
                      <code className="font-mono text-forge-ink">WeakTestMutantSurvived</code>)
                      and composes reusable rules into <code className="font-mono text-forge-ink">failure_ledger.json</code>.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
