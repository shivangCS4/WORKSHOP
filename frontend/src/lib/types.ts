export interface FourChecks {
  baseline_before_pass: boolean;
  new_test_base_fail: boolean;
  new_test_patch_pass: boolean;
  baseline_after_pass: boolean;
}

export interface MutantRecord {
  file: string;
  mutation: string;
  killed: boolean;
  exit_code: number;
}

export interface MutationDetails {
  passed: boolean;
  total_mutants: number;
  killed_mutants: number;
  survived_mutants: number;
  mutant_kill_rate: number;
  threshold: number;
  mutants: MutantRecord[];
}

export interface StudioTaskBundle {
  task_id: string;
  title: string;
  status: string;
  source: "generated" | "flare";
  reward: number;
  four_check_verified: boolean;
  checks: FourChecks;
  mutant_kill_rate: number;
  mutation_details: MutationDetails;
  classification: {
    difficulty: string;
    category: string;
  };
  novelty: {
    status: string;
    max_similarity: number;
    backend: string;
  };
  target_files: string[];
  requirements: string;
  test_patch: string;
  reference_patch: string;
  explanation?: string;
}

export interface GraphNode {
  id: string;
  type: "module" | "test_module" | "class" | "method" | "function" | "test";
  name: string;
  file: string;
  lineno: number;
  loc?: number;
  complexity: number;
  docstring: string;
}

export interface GraphEdge {
  source: string;
  target: string;
  type: "imports" | "defines" | "calls" | "tests";
}

export interface CodeGraphPayload {
  package: string;
  summary: {
    total_nodes: number;
    total_edges: number;
    modules: number;
    classes: number;
    functions_and_methods: number;
    avg_complexity: number;
  };
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface SkillEntry {
  name: string;
  display_name: string;
  description: string;
  path: string;
  has_skill_md: boolean;
  sub_skill_count: number;
}

export interface McpServerEntry {
  name: string;
  command: string;
  args: string[];
  env_keys: string[];
}

export interface SuperpowersSubSkill {
  name: string;
  display_name: string;
  category: "Testing" | "Debugging" | "Collaboration" | "Meta";
  description?: string;
  path?: string;
}

export interface SuperpowersV7Inventory {
  version: string;
  total_sub_skills: number;
  categories: {
    Testing: string[];
    Debugging: string[];
    Collaboration: string[];
    Meta: string[];
  };
  sub_skills: SuperpowersSubSkill[];
}

export interface ParallelTrackResult {
  track: number;
  task_id: string;
  worktree_branch: string;
  passed: boolean;
  "4_check_verified": boolean;
  mutant_kill_rate: number;
  review: {
    passed: boolean;
    spec_compliance: { passed: boolean; patched_files: string[]; issues: string[] };
    code_quality: { passed: boolean; issues: string[] };
  };
}

export interface ParallelDispatchPayload {
  parallel_count: number;
  all_passed: boolean;
  worktree_clean: boolean;
  elapsed_ms: number;
  results: ParallelTrackResult[];
}

export interface SessionForensicsPayload {
  health_verdict: "HEALTHY" | "DEGRADED" | "NO_DATA" | string;
  skills_triggered: string[];
  rollback_causes: Record<string, number>;
  review_gate_stats: {
    total_task_bundles: number;
    four_check_verified_count: number;
    avg_mutant_kill_rate: number;
    confusion_matrix_f1: number;
    mdp_episodes_logged: number;
  };
  learned_guardrails_count: number;
  evidence_citations: string[];
}

export interface SkillsInventory {
  skills_count: number;
  mcp_count: number;
  skills: SkillEntry[];
  mcp_servers: McpServerEntry[];
  superpowers_v7?: SuperpowersV7Inventory;
}

export interface ImpeccableAuditPayload {
  skill_source: string;
  skill_loaded: boolean;
  files_scanned: number;
  craft_score: number;
  passed_checks: string[];
  recommendations: string[];
}

export interface TelemetryPayload {
  rl_state: {
    commit_hash: string;
    wiki_lint_status: string;
    novelty_score: number;
    consecutive_rollbacks: number;
    consecutive_successes: number;
    temperature: number;
    pacing_mode: "ACCELERATE" | "NORMAL" | "THROTTLE" | string;
    batch_size: number;
    active_guardrails: string[];
  };
  confusion_matrix: {
    tp: number;
    fp: number;
    fn: number;
    tn: number;
    precision: number;
    recall: number;
    f1_score: number;
  };
  dataset_split: {
    context: string[];
    validation: string[];
    holdout: string[];
  };
  mdp_history: Array<{
    timestamp: string;
    task_id: string;
    title?: string;
    status: string;
    reward: number;
    "4_check_verified"?: boolean;
    mutant_kill_rate?: number;
    classification?: { difficulty: string; category: string };
    observation?: {
      base_exit_code: number | null;
      patched_exit_code: number | null;
      cosine_similarity: number;
      ast_diff_complexity: number;
    };
  }>;
  harness_guardrails: {
    version: string;
    loop: string;
    learned_guardrails: string[];
    failure_episodes: Array<Record<string, unknown>>;
  };
}

export interface SurvivingMutant {
  file: string;
  line: number;
  mutation: string;
  exit_code: number;
}

export interface VerificationComponentReport {
  stage: "bug_proof" | "post_patch" | "mutation_test" | "complete" | string;
  status: "PASS" | "FAIL" | string;
  bug_reproduced: boolean;
  post_patch_pass: boolean;
  mutation_kill_rate: number;
  surviving_mutants: SurvivingMutant[];
  duration_ms: number;
  cleanup_ok: boolean;
  total_mutants: number;
  killed_mutants: number;
  min_kill_rate: number;
  source_type: "snippet" | "github" | string;
  target_files: string[];
  error_code: string | null;
  message: string;
}

export interface VerifyExternalRequestPayload {
  repo_url?: string;
  filename?: string;
  code?: string;
  test_filename?: string;
  test_code: string;
  patch_diff?: string;
  patched_code?: string;
  target_files?: string[];
  min_kill_rate?: number;
  max_mutants?: number;
  timeout_seconds?: number;
}

export interface BackendHealthStatus {
  live: boolean;
  version?: string;
  modules?: {
    repo_ingestor?: boolean;
    verification_guard?: boolean;
  };
}
