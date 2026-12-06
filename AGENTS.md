# FORGEBENCH — Agent & Harness Engineering Contract

FORGEBENCH is an autonomous SWE-bench style coding task factory and `FAIL_TO_PASS` verification harness. Treat this file as a compact table of contents pointing to `docs/` and `wiki/` as the repository's system of record (`OVERVIEW.md`, `MODULES.md`, `DEPENDENCY_GRAPH.md`, `LINT_REPORT.md`).

## Repository Map

- `core/` — AST/wiki compiler, knowledge graph, LLM router, Qdrant vector memory, git worktree guard, AST mutation tester, Flare crash harvester, RL orchestrator, and FastAPI server.
- `harness/` — `Propose -> Probe -> Compose` loop and `failure_ledger.json` (`learned_guardrails`).
- `analytics/` — `metrics_engine.py`, `telemetry.json` (70/15/15 split, Confusion Matrix, RL trace), and `code_graph.json`.
- `wiki/` & `docs/` — Compiled Markdown architecture docs and repository records.
- `sample_shop_app/` — Pure-Python e-commerce target package and `pytest` suite.
- `generated_tasks/` — Verified `FAIL_TO_PASS` task bundles (`requirements.md`, `test_patch.py`, `reference_patch.diff`, `rl_trace.json`).
- `frontend/` — Next.js App Router + Tailwind CSS studio and telemetry dashboard.

## Startup Product Invariant (Option B — Auto-Verified PR & Test Guard)

- **"No Proof, No Comment."** Every reported bug MUST fail on unmodified base and pass after patch (`FAIL_TO_PASS` 4-check gate: `baseline_before_pass`, `new_test_base_fail`, `new_test_patch_pass`, `baseline_after_pass`).
- Every generated test suite MUST pass deterministic AST mutation testing (`mutant_kill_rate >= 0.50`).
- MVP scope is strictly locked to pure Python (`pytest`).

## Role Separation (Strict Isolation)

Never collapse these roles into one context or share hidden test/patch state:

1. **Task Proposer** — Reads `wiki/` and `harness/failure_ledger.json`; outputs problem statement, target files, isolated `FAIL_TO_PASS` test patch, and reference patch without weakening existing tests.
2. **Patch Solver** — Receives ONLY base repo state, problem statement, and compiled `wiki/` docs; never sees hidden test or reference patches.
3. **Deterministic Evaluator** — Executes commands in an isolated git worktree (`/tmp/fb_wt_*`); grades strictly by exit codes and mutation kill rate, never LLM judgment.

## OpenAI Harness Engineering Rules

- **Compact TOC:** Keep `AGENTS.md` short; rely on `wiki/` and `docs/` for deep reference.
- **Mechanical Verification Over Claims:** Never declare done without fresh terminal output (`pytest` pass counts, `npm run build` exit code `0`).
- **Isolation & Rollback:** Execute probes in disposable `/tmp/fb_wt_<task_id>` git worktrees; clean up and delete `task/*` branches in `finally`. Reject proposals with Qdrant cosine similarity `>= 0.85` and log failures to `harness/failure_ledger.json`.
- **Entropy Control:** Auto-clean temporary ingestion/worktree directories and reject dead code, bare `except:`, tautological `assert True`, or mocked SUTs.

## Andrej Karpathy LLM Coding & Wiki Rules

- **Think & Surface Assumptions:** State assumptions and trade-offs plainly before editing when requirements are ambiguous.
- **Simplicity First & Surgical Diffs:** Touch only required lines; zero speculative abstractions, unused helpers, or unsolicited refactors.
- **Goal-Driven Loop:** Define a verifiable failure condition first (TDD / reproducer) -> write minimal patch -> verify green.
- **LLM Wiki Discipline:** Recompile `wiki/` after structural changes so future sessions avoid blind full-repo scans.

## Protected Boundaries & Verification Commands

- **Protected Directories (NEVER modify):** `Antigravity IDE/`, `Docker/`, `WSL/`, `Tools/`, `Volumes/`.
- **Compile AST Wiki:** `python3 core/wiki_compiler.py`
- **Target App Tests:** `python3 -m pytest sample_shop_app/tests`
- **Full Verification Suite (WSL Ubuntu):** `PYTHONPATH=. python3 -m pytest tests/ sample_shop_app/tests -v`
- **Frontend Build (WSL Ubuntu):** `cd frontend && npm run build`
