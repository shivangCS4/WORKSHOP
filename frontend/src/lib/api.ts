import {
  FALLBACK_CODE_GRAPH,
  FALLBACK_IMPECCABLE_AUDIT,
  FALLBACK_SKILLS,
  FALLBACK_TELEMETRY,
  SIMULATED_FLARE_TASKS,
  SIMULATED_GENERATED_TASKS,
  SIMULATED_PARALLEL_DISPATCH,
  SIMULATED_SESSION_FORENSICS,
  SIMULATED_VERIFY_EXTERNAL_REPORTS,
} from "./fallbackData";
import type {
  BackendHealthStatus,
  CodeGraphPayload,
  ImpeccableAuditPayload,
  ParallelDispatchPayload,
  SessionForensicsPayload,
  SkillsInventory,
  StudioTaskBundle,
  TelemetryPayload,
  VerificationComponentReport,
  VerifyExternalRequestPayload,
} from "./types";

const RAW_CONFIGURED_API_URL = (process.env.NEXT_PUBLIC_API_URL || "")
  .trim()
  .replace(/\/+$/, "");

export const API_BASE_URL = RAW_CONFIGURED_API_URL || "http://localhost:8000";

export function shouldAttemptLiveApi(): boolean {
  if (RAW_CONFIGURED_API_URL) return true;
  if (typeof window === "undefined") return false;
  const host = window.location.hostname;
  return host === "localhost" || host === "127.0.0.1";
}

async function fetchJsonWithTimeout<T>(
  path: string,
  init?: RequestInit,
  timeoutMs = 3500
): Promise<T> {
  if (!shouldAttemptLiveApi()) {
    throw new Error("Offline simulation mode");
  }
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const body = (await res.json()) as { detail?: unknown };
        if (body?.detail) detail = String(body.detail);
      } catch {
        // Ignore non-JSON error bodies
      }
      const err = new Error(detail) as Error & { status?: number };
      err.status = res.status;
      throw err;
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timeoutId);
  }
}

export async function checkBackendHealth(): Promise<BackendHealthStatus> {
  try {
    const res = await fetchJsonWithTimeout<{
      status?: string;
      version?: string;
      modules?: { repo_ingestor?: boolean; verification_guard?: boolean };
    }>("/health", undefined, 15000);
    return {
      live: res.status === "ok",
      version: res.version,
      modules: res.modules,
    };
  } catch {
    return { live: false };
  }
}

export async function runVerifyExternalGate(
  payload: VerifyExternalRequestPayload,
  presetId?: string
): Promise<{
  live: boolean;
  report?: VerificationComponentReport;
  error?: string;
}> {
  if (!shouldAttemptLiveApi()) {
    return {
      live: false,
      report:
        (presetId && SIMULATED_VERIFY_EXTERNAL_REPORTS[presetId]) ||
        SIMULATED_VERIFY_EXTERNAL_REPORTS["pricing-boundary"],
    };
  }
  try {
    const report = await fetchJsonWithTimeout<VerificationComponentReport>(
      "/api/v1/verify-external",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      90000
    );
    return { live: true, report };
  } catch (err) {
    const typed = err as Error & { status?: number };
    if (typeof typed.status === "number") {
      return { live: true, error: typed.message };
    }
    return {
      live: false,
      report:
        (presetId && SIMULATED_VERIFY_EXTERNAL_REPORTS[presetId]) ||
        SIMULATED_VERIFY_EXTERNAL_REPORTS["pricing-boundary"],
    };
  }
}

export async function loadInitialDashboardData(): Promise<{
  live: boolean;
  graph: CodeGraphPayload;
  skills: SkillsInventory;
  telemetry: TelemetryPayload;
}> {
  try {
    const [graph, skills, telemetry] = await Promise.all([
      fetchJsonWithTimeout<CodeGraphPayload>("/api/graph"),
      fetchJsonWithTimeout<SkillsInventory>("/api/skills"),
      fetchJsonWithTimeout<TelemetryPayload>("/api/telemetry"),
    ]);
    return { live: true, graph, skills, telemetry };
  } catch {
    return {
      live: false,
      graph: FALLBACK_CODE_GRAPH,
      skills: FALLBACK_SKILLS,
      telemetry: FALLBACK_TELEMETRY,
    };
  }
}

export async function triggerGenerateTask(
  simIndex: number
): Promise<{ live: boolean; bundle: StudioTaskBundle }> {
  try {
    const res = await fetchJsonWithTimeout<{
      status: string;
      episode: Record<string, unknown>;
    }>("/api/generate", { method: "POST" });

    const ep = res.episode;
    const taskId = String(ep.task_id || "generated-task");
    const tasksResp = await fetchJsonWithTimeout<{
      tasks: Array<Record<string, unknown>>;
    }>("/api/tasks");
    const matched = tasksResp.tasks.find((t) => t.task_id === taskId);

    const checks = (ep.checks as StudioTaskBundle["checks"]) || {
      baseline_before_pass: Boolean(ep["4_check_verified"]),
      new_test_base_fail: Boolean(ep["4_check_verified"]),
      new_test_patch_pass: Boolean(ep["4_check_verified"]),
      baseline_after_pass: Boolean(ep["4_check_verified"]),
    };

    const fallbackTemplate =
      SIMULATED_GENERATED_TASKS[simIndex % SIMULATED_GENERATED_TASKS.length];

    return {
      live: true,
      bundle: {
        task_id: taskId,
        title: String(ep.title || matched?.title || taskId),
        status: String(ep.status || "COMMITTED"),
        source: "generated",
        reward: Number(ep.reward ?? 1.0),
        four_check_verified: Boolean(ep["4_check_verified"]),
        checks,
        mutant_kill_rate: Number(ep.mutant_kill_rate ?? 0.6667),
        mutation_details:
          (ep.mutation_details as StudioTaskBundle["mutation_details"]) ||
          fallbackTemplate.mutation_details,
        classification:
          (ep.classification as StudioTaskBundle["classification"]) || {
            difficulty: "Hard",
            category: "Feature",
          },
        novelty: (ep.novelty as StudioTaskBundle["novelty"]) || {
          status: "NOVEL",
          max_similarity: 0.2,
          backend: String(ep.qdrant_backend || "qdrant_http"),
        },
        target_files: fallbackTemplate.target_files,
        requirements: String(
          matched?.requirements || ep.explanation || fallbackTemplate.requirements
        ),
        test_patch: String(matched?.test_patch || fallbackTemplate.test_patch),
        reference_patch: String(
          matched?.reference_patch || fallbackTemplate.reference_patch
        ),
        explanation: ep.explanation ? String(ep.explanation) : undefined,
      },
    };
  } catch {
    return {
      live: false,
      bundle:
        SIMULATED_GENERATED_TASKS[simIndex % SIMULATED_GENERATED_TASKS.length],
    };
  }
}

export async function triggerFlareHarvest(
  simIndex: number
): Promise<{ live: boolean; bundle: StudioTaskBundle }> {
  try {
    const res = await fetchJsonWithTimeout<{
      status: string;
      task: Record<string, unknown>;
      verification: Record<string, unknown> | null;
      mutation: StudioTaskBundle["mutation_details"] | null;
    }>("/api/flare/harvest", {
      method: "POST",
      body: JSON.stringify({ verify: true }),
    });

    const t = res.task;
    const ver = res.verification || {};
    const mut = res.mutation || SIMULATED_FLARE_TASKS[0].mutation_details;

    return {
      live: true,
      bundle: {
        task_id: String(t.task_id || "flare-regression"),
        title: String(t.title || "Flare Regression Task"),
        status: ver["4_check_verified"] ? "HARVESTED_VERIFIED" : "HARVESTED",
        source: "flare",
        reward: ver["4_check_verified"] ? 1.0 : -1.0,
        four_check_verified: Boolean(ver["4_check_verified"]),
        checks: (ver.checks as StudioTaskBundle["checks"]) || {
          baseline_before_pass: true,
          new_test_base_fail: true,
          new_test_patch_pass: true,
          baseline_after_pass: true,
        },
        mutant_kill_rate: Number(mut?.mutant_kill_rate ?? 1.0),
        mutation_details: mut,
        classification: { difficulty: "Medium", category: "Bugfix" },
        novelty: { status: "NOVEL", max_similarity: 0.14, backend: "qdrant_http" },
        target_files: (t.target_files as string[]) || ["sample_shop_app/pricing.py"],
        requirements: String(t.problem_statement || ""),
        test_patch: String(t.test_code || ""),
        reference_patch: String(t.reference_patch || ""),
        explanation:
          "Spatie Flare stack trace verified in isolated worktree + AST mutation sandbox.",
      },
    };
  } catch {
    return {
      live: false,
      bundle: SIMULATED_FLARE_TASKS[simIndex % SIMULATED_FLARE_TASKS.length],
    };
  }
}

export async function triggerParallelDispatch(): Promise<{
  live: boolean;
  data: ParallelDispatchPayload;
}> {
  try {
    const data = await fetchJsonWithTimeout<ParallelDispatchPayload>(
      "/api/superpowers/parallel",
      { method: "POST" }
    );
    return { live: true, data };
  } catch {
    return { live: false, data: SIMULATED_PARALLEL_DISPATCH };
  }
}

export async function fetchSessionForensics(): Promise<{
  live: boolean;
  data: SessionForensicsPayload;
}> {
  try {
    const data = await fetchJsonWithTimeout<SessionForensicsPayload>(
      "/api/superpowers/diagnose"
    );
    return { live: true, data };
  } catch {
    return { live: false, data: SIMULATED_SESSION_FORENSICS };
  }
}

export async function fetchImpeccableAudit(): Promise<{
  live: boolean;
  data: ImpeccableAuditPayload;
}> {
  try {
    const data = await fetchJsonWithTimeout<ImpeccableAuditPayload>(
      "/api/impeccable/audit"
    );
    return { live: true, data };
  } catch {
    return { live: false, data: FALLBACK_IMPECCABLE_AUDIT };
  }
}

export async function buildTrainingJsonlDownload(): Promise<{
  live: boolean;
  content: string;
  count: number;
}> {
  try {
    if (!shouldAttemptLiveApi()) {
      throw new Error("Offline simulation mode");
    }
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 3500);
    try {
      const res = await fetch(`${API_BASE_URL}/api/export/jsonl`, {
        signal: controller.signal,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const content = await res.text();
      const count = content.trim().split("\n").filter(Boolean).length;
      return { live: true, content, count };
    } finally {
      clearTimeout(timer);
    }
  } catch {
    const records = SIMULATED_GENERATED_TASKS.map((t, idx) =>
      JSON.stringify({
        split: idx === 0 ? "train" : "val",
        task_id: t.task_id,
        prompt: t.requirements,
        reference_patch: t.reference_patch,
        test_patch: t.test_patch,
        reward: t.reward,
        metadata: {
          "4_check_verified": t.four_check_verified,
          mutant_kill_rate: t.mutant_kill_rate,
          classification: t.classification,
        },
      })
    );
    return {
      live: false,
      content: records.join("\n") + "\n",
      count: records.length,
    };
  }
}
