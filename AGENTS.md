# FORGEBENCH — Agent & Harness Engineering Guide

FORGEBENCH is an autonomous SWE-bench style coding task generation and `FAIL_TO_PASS` verification harness.

## Repository Map

- `core/` — AST/wiki compiler, task embedding & deduplication, and core orchestration utilities.
- `harness/` — `Propose -> Probe -> Compose` loop, git sandbox, deterministic test runner, and `failure_ledger.json`.
- `analytics/` — Verification metrics, pass/fail telemetry, and benchmark reporting.
- `wiki/` — Deterministically compiled Markdown knowledge base (`OVERVIEW.md`, `MODULES.md`, `DEPENDENCY_GRAPH.md`, `LINT_REPORT.md`).
- `sample_shop_app/` — Target Python e-commerce package and pytest suite used for task generation.
- `generated_tasks/` — Verified SWE-bench style task specs, base/patch diffs, and test patches.
- `frontend/` — UI dashboard for inspecting tasks, wiki health, and verification runs.

## Role Separation (Strict Isolation)

Never collapse these three roles into a single context or let them share hidden state:

1. **Task Proposer**
   - Reads `wiki/` and `harness/failure_ledger.json` (`learned_guardrails`) to propose realistic feature/bugfix tasks.
   - Outputs a problem statement, target files, and an isolated `FAIL_TO_PASS` test patch plus reference solution patch.
   - Must NOT weaken existing tests or leak reference patch details into the problem statement.
2. **Patch Solver**
   - Receives ONLY the base repository state and the problem statement (plus compiled `wiki/` docs if permitted).
   - Never sees the hidden `FAIL_TO_PASS` test patch or reference patch.
   - Produces a candidate unified diff against the base commit.
3. **Deterministic Evaluator**
   - Executes commands in a clean git-tracked sandbox; never uses LLM judgment to grade correctness.
   - Runs tests strictly against the base commit and patched state and records structured exit codes.

## Non-Negotiable Invariants

1. **FAIL_TO_PASS Mandate**: Every generated task MUST fail on the base commit (`FAIL`) when the task's verification tests are applied, and MUST pass (`PASS`) along with all existing regression tests after the reference patch is applied. Any task that passes on base or fails after reference patch is rejected.
2. **Semantic Deduplication**: Task proposals with embedding cosine similarity `>= 0.85` against existing tasks in Qdrant are rejected immediately as duplicate spam.
3. **Clean Workspace Rollback**: Any failed probe, verification error, or aborted run MUST trigger an automatic `git reset --hard` (and clean untracked artifacts) before the next episode begins.
4. **Ledger Feedback Loop**: Rejected/failed episodes are appended to `harness/failure_ledger.json` (`Propose -> Probe -> Compose`) so future proposals obey `learned_guardrails`.
5. **Protected Directories**: Never modify `Antigravity IDE/`, `Docker/`, `WSL/`, `Tools/`, or `Volumes/`.

## Verification Commands

- Compile AST wiki: `python3 core/wiki_compiler.py`
- Run target app tests: `pytest sample_shop_app/tests`
