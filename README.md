# FORGEBENCH

**Open-Source Autonomous SWE-Bench Task Factory & Dual Verification Harness**

- **Live Studio:** https://shivang.website
- **Backend API:** https://api.shivang.website (`/health`, `/api/v1/verify-external`)
- **Open Source License:** [MIT License](LICENSE)
- **Repository:** https://github.com/shivangCS4/WORKSHOP

FORGEBENCH proves bug reproductions and verifies patches deterministically inside isolated temporary sandboxes (`/tmp/fb_ingest` and `/tmp/fb_wt_*`) using a **Dual Verification Engine** (**Bug-Proof `FAIL_TO_PASS` Gate** + **AST Mutation Test Guard**) rather than LLM-as-a-judge guesswork.

## Open Harness Engineering Architecture

### Core Verification & Ingestion Pipeline (M1–M4)

- **[`core/verification_guard.py`](core/verification_guard.py)** — M2 Dual Verification Engine:
  - **Bug-Proof Gate:** Runs the reproducer test against unpatched base code (must fail to prove the bug exists), applies unified `patch_diff` or patched replacement safely in isolation, and re-runs `pytest` (must pass).
  - **AST Mutation Test Guard:** Injects deterministic boundary (`<`/`<=`, `>`/`>=`, `==`/`!=`), boolean (`True`/`False`, `and`/`or`), and arithmetic (`+`/`-`, `*`/`/`, `//`, `%`) AST mutations and emits structured component telemetry (`stage`, `status`, `bug_reproduced`, `post_patch_pass`, `mutation_kill_rate`, `surviving_mutants`, `duration_ms`, `cleanup_ok`).
  - **Containment & Cleanup:** Context-manager teardown guarantees deletion of temp workspaces even on exceptions or subprocess timeouts, plus unified diff path-traversal guards (`../` and `.git/` rejected).
- **[`core/repo_ingestor.py`](core/repo_ingestor.py)** — M1 Safe External Repo & Snippet Ingestor:
  - Validates public GitHub HTTPS URLs (`https://github.com/<owner>/<repo>[.git]`), clones shallowly with `GIT_TERMINAL_PROMPT=0` and strict timeouts, enforces 60-file / 15 MB working-tree caps, rejects symlink escapes, extracts top-level AST summaries, classifies stdlib vs local vs third-party dependencies, and prunes stale `/tmp/fb_ingest/ws_*` folders by TTL.
- **[`core/api.py`](core/api.py)** — FastAPI service with production CORS origins and OpenAPI contracts:
  - `GET /health` & `GET /api/health` — Service & module readiness (`repo_ingestor`, `verification_guard`).
  - `POST /api/v1/verify-external` — Executes Dual Verification against an inline Python snippet or public GitHub repository URL (`200`, `400`, `504`).
  - `POST /api/ingest/snippet` & `POST /api/ingest/github` — Safe AST ingestion endpoints.
  - Additional endpoints: `/api/wiki`, `/api/telemetry`, `/api/tasks`, `/api/generate`, `/api/skills`, `/api/graph`, `/api/flare/harvest`, `/api/webhooks/n8n`.
- **[`wiki/CORE_MODULES.md`](wiki/CORE_MODULES.md)** — Compact compiled module map & endpoint contracts.

### Task Factory, RL Harness & Target Sandbox

- **`core/wiki_compiler.py`** — Compiles AST documentation (`wiki/OVERVIEW.md`, `wiki/MODULES.md`, `wiki/DEPENDENCY_GRAPH.md`, `wiki/LINT_REPORT.md`).
- **`core/knowledge_graph.py`** — Builds `analytics/code_graph.json` dependency topology and complexity graph.
- **`core/llm_router.py`** — Local Ollama / opt-in OpenRouter / deterministic offline router with dynamic temperature (`0.75` / `0.05` / `0.0`).
- **`core/vector_memory.py`** — Qdrant deduplication rejecting proposals with cosine similarity `>= 0.85`.
- **`core/git_guard.py`** & **`core/mutation_tester.py`** — Disposable `/tmp/fb_wt_<task_id>` 4-check `FAIL_TO_PASS` gate and AST mutation verification on `sample_shop_app/`.
- **`core/flare_harvester.py`** — Spatie Flare crash stack trace harvester into `FAIL_TO_PASS` regression tasks.
- **`harness/self_improver.py`** — Failure signature learner (`harness/failure_ledger.json`).
- **`analytics/metrics_engine.py`** & **`core/rl_orchestrator.py`** — Confusion matrix (`TP`/`FP`/`FN`/`TN`) and MDP pacing controller.
- **`frontend/`** — Next.js 14 App Router + Tailwind CSS studio featuring `<LiveVerificationPanel />`, AST graph explorer, RL telemetry, and transparent `/privacy`, `/terms`, `/security` pages.

## Quick Verification & Deployment

### Run Full Verification Suite (`pytest`)

```bash
pip install -r requirements.txt
PYTHONPATH=. python3 -m pytest tests/ sample_shop_app/tests -v
```

### Run Backend & Frontend Locally

```bash
# Terminal 1: FastAPI backend (port 8000)
uvicorn core.api:app --host 0.0.0.0 --port 8000

# Terminal 2: Next.js frontend (port 3000)
cd frontend
npm install
npm run dev
```

### Production Container (`Dockerfile` + `render.yaml`)

- Build container: `docker build -t forgebench-api .`
- Deploy on Render using [`render.yaml`](render.yaml) (non-root `forgebench` user, `git` installed, writable `/tmp/fb_ingest`, `healthCheckPath: /health`).
- Set **`NEXT_PUBLIC_API_URL`** (e.g., `https://api.shivang.website`) in Vercel Project Environment Variables for `frontend/`.
