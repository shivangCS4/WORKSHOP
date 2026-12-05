# FORGEBENCH

**Autonomous SWE-Bench Task Factory & Self-Improving Agent Harness**

FORGEBENCH turns any Python codebase into verified `FAIL_TO_PASS` coding benchmarks using strict role separation, Karpathy-pattern AST wiki compilation, Qdrant semantic deduplication, disposable git worktree verification, AST mutation testing, and MDP reinforcement learning orchestration.

## Architecture Overview

- **`core/wiki_compiler.py`** — Deterministically compiles `sample_shop_app/` AST into `wiki/OVERVIEW.md`, `wiki/MODULES.md`, `wiki/DEPENDENCY_GRAPH.md`, and `wiki/LINT_REPORT.md`.
- **`core/knowledge_graph.py`** — Builds `analytics/code_graph.json` (`nodes` with cyclomatic complexity and `edges` for `imports`, `defines`, `calls`, `tests`).
- **`core/llm_router.py`** — Dual-brain router (local Ollama `llama3.1:8b` / OpenRouter / deterministic offline catalog) with dynamic temperature (`0.75` propose, `0.05` test/patch, `0.0` post-rollback), 4,000-token wiki budget, and `strict_json` / `founder_hinglish` style modes.
- **`core/vector_memory.py`** — Qdrant vector memory (`http://localhost:6333`, with local persisted fallback) rejecting proposals with cosine similarity `>= 0.85` as `SPAM_DUPLICATE`.
- **`core/git_guard.py`** — Executes 4-check `FAIL_TO_PASS` verification inside disposable `/tmp/fb_wt_<task_id>` worktrees (`baseline_before_pass`, `new_test_base_fail`, `new_test_patch_pass`, `baseline_after_pass`), keeping `main` 100% clean.
- **`core/mutation_tester.py`** — Injects deterministic AST mutants in a sandbox copy and rejects weak tests with `mutant_kill_rate < 0.50`.
- **`core/flare_harvester.py`** — Converts Spatie Flare crash payloads (3 built-in `sample_shop_app` traces + custom JSON) into `FAIL_TO_PASS` regression tasks.
- **`harness/self_improver.py`** — Google Harness 2.0 (`Propose -> Probe -> Compose`) failure signature extractor updating `harness/failure_ledger.json`.
- **`analytics/metrics_engine.py`** — Deterministic 70/15/15 module split, NLP/AST difficulty & category classifier, Confusion Matrix (`TP`/`FP`/`FN`/`TN`, Precision, Recall, F1), persisted to `analytics/telemetry.json`.
- **`core/rl_orchestrator.py`** — MDP loop (`ACCELERATE` / `NORMAL` / `THROTTLE` pacing, `+1.0` / `-0.5` / `-1.0` rewards) writing verified bundles to `generated_tasks/<task_id>/`.
- **`core/api.py`** — CORS-enabled FastAPI backend (`/api/health`, `/api/wiki`, `/api/telemetry`, `/api/tasks`, `/api/generate`, `/api/skills`, `/api/graph`, `/api/flare/harvest`, `/api/webhooks/n8n`).
- **`frontend/`** — Next.js App Router + Tailwind CSS studio, AST knowledge graph explorer, RL telemetry dashboard, and legal/governance routes (`/terms`, `/privacy`, `/security`).

## Setup & Verification (WSL Ubuntu)

### 1. Start Qdrant & Install Python Dependencies

```bash
docker compose up -d
pip install -r requirements.txt
```

### 2. Compile Wiki & Knowledge Graph

```bash
python3 core/wiki_compiler.py
python3 core/knowledge_graph.py
```

### 3. Run Unit & Integration Tests

```bash
PYTHONPATH=. python3 -m pytest tests/test_forgebench_phase2.py tests/test_forgebench_phase3.py sample_shop_app/tests -v
```

### 4. Execute Live RL Episodes

```bash
python3 core/rl_orchestrator.py
```

### 5. Run FastAPI Backend & Next.js Frontend

```bash
# Terminal 1: Backend API (port 8000)
python3 -m uvicorn core.api:app --host 0.0.0.0 --port 8000

# Terminal 2: Next.js Frontend (port 3000)
cd frontend
npm install
npm run dev
```

For production deployment on Vercel, set the Root Directory to `frontend/` (configured via `frontend/vercel.json`) and optionally configure `NEXT_PUBLIC_API_URL` to point at your FastAPI endpoint. When `NEXT_PUBLIC_API_URL` is unreachable, the studio automatically operates in built-in Simulation Mode using verified FORGEBENCH task bundles and telemetry.
