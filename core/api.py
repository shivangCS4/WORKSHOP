"""FastAPI server exposing FORGEBENCH wiki, telemetry, task bundles, and live RL generation."""

from __future__ import annotations

import inspect
import json
import os
from pathlib import Path
import sys
from typing import Any

from fastapi import Body, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from analytics.metrics_engine import MetricsEngine  # noqa: E402
from core.chat_orchestrator import (  # noqa: E402
    ChatOrchestrator,
    build_export_jsonl_records,
    run_impeccable_audit,
)
from core.flare_harvester import FlareHarvester  # noqa: E402
from core.git_guard import GitGuard  # noqa: E402
from core.knowledge_graph import build_knowledge_graph  # noqa: E402
from core.mutation_tester import MutationTester  # noqa: E402
from core.repo_ingestor import (  # noqa: E402
    IngestionResult,
    ingest_code_snippet,
    ingest_github_repo,
)
from core.rl_orchestrator import RLOrchestrator  # noqa: E402
from core.skill_bridge import SkillBridge  # noqa: E402
from core.superpowers_engine import diagnose_session, dispatch_parallel_tasks  # noqa: E402
from core.verification_guard import (  # noqa: E402
    VerificationComponentReport,
    VerifyExternalRequest,
    verify_external_submission,
)
from harness.self_improver import SelfImprover  # noqa: E402

_fastapi_kwargs: dict[str, Any] = {
    "title": "FORGEBENCH API",
    "description": "Autonomous SWE-bench style task generation and FAIL_TO_PASS verification harness.",
    "version": "2.0.0",
}
if "telemetry" in inspect.signature(FastAPI.__init__).parameters:
    _fastapi_kwargs["telemetry"] = {
        "tracing": False,
        "metrics": False,
        "logs": False,
        "operation_spans": False,
    }

DEFAULT_CORS_ORIGINS = [
    "https://shivang.website",
    "https://www.shivang.website",
    "https://portfolio.shivang.website",
    "https://forgebench-frontend.vercel.app",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]


def _resolve_cors_origins() -> list[str]:
    """Return configured CORS origins from CORS_ORIGINS env var or safe production defaults."""
    raw = os.getenv("CORS_ORIGINS", "").strip()
    if raw:
        return [origin.strip() for origin in raw.split(",") if origin.strip()]
    return list(DEFAULT_CORS_ORIGINS)


app = FastAPI(**_fastapi_kwargs)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_resolve_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def create_orchestrator() -> RLOrchestrator:
    """Factory for building an RLOrchestrator instance (patchable in tests)."""
    return RLOrchestrator(repo_root=REPO_ROOT)


def _read_wiki_files(wiki_dir: Path) -> dict[str, str]:
    """Read compiled Markdown files inside wiki/ deterministically."""
    docs: dict[str, str] = {}
    for name in ("OVERVIEW.md", "MODULES.md", "DEPENDENCY_GRAPH.md", "LINT_REPORT.md"):
        path = wiki_dir / name
        if path.exists():
            docs[name] = path.read_text(encoding="utf-8")
    return docs


def _read_generated_tasks(tasks_dir: Path) -> list[dict[str, Any]]:
    """Load verified task bundle summaries from generated_tasks/."""
    if not tasks_dir.exists():
        return []
    tasks: list[dict[str, Any]] = []
    for bundle in sorted(p for p in tasks_dir.iterdir() if p.is_dir()):
        trace_path = bundle / "rl_trace.json"
        req_path = bundle / "requirements.md"
        test_path = bundle / "test_patch.py"
        diff_path = bundle / "reference_patch.diff"
        if not trace_path.exists():
            continue
        trace = json.loads(trace_path.read_text(encoding="utf-8"))
        tasks.append(
            {
                "task_id": bundle.name,
                "title": trace.get("title", bundle.name),
                "status": trace.get("status", "COMMITTED"),
                "reward": trace.get("reward", 1.0),
                "classification": trace.get("classification", {}),
                "observation": trace.get("observation", {}),
                "requirements": req_path.read_text(encoding="utf-8") if req_path.exists() else "",
                "test_patch": test_path.read_text(encoding="utf-8") if test_path.exists() else "",
                "reference_patch": diff_path.read_text(encoding="utf-8") if diff_path.exists() else "",
                "rl_trace": trace,
            }
        )
    return tasks


@app.get("/health")
@app.get("/api/health")
def get_health() -> dict[str, Any]:
    """Return service health, readiness flags, and workspace path."""
    return {
        "status": "ok",
        "service": "forgebench",
        "version": "2.0.0",
        "modules": {
            "repo_ingestor": True,
            "verification_guard": True,
        },
        "repo_root": str(REPO_ROOT),
    }


@app.get("/api/wiki")
def get_wiki() -> dict[str, Any]:
    """Return compiled wiki Markdown documents and overall lint status."""
    wiki_dir = REPO_ROOT / "wiki"
    docs = _read_wiki_files(wiki_dir)
    lint_text = docs.get("LINT_REPORT.md", "")
    lint_status = "PASS" if "**Overall Status:** `PASS`" in lint_text else "WARN"
    return {
        "lint_status": lint_status,
        "documents": docs,
    }


@app.get("/api/telemetry")
def get_telemetry() -> dict[str, Any]:
    """Return RL state, MDP history, confusion matrix, dataset split, and Harness 2.0 ledger."""
    metrics = MetricsEngine(telemetry_path=REPO_ROOT / "analytics" / "telemetry.json")
    improver = SelfImprover(ledger_path=REPO_ROOT / "harness" / "failure_ledger.json")
    ledger = improver.load_ledger()
    return {
        "rl_state": metrics.data.get("rl_state", {}),
        "mdp_history": metrics.data.get("mdp_history", []),
        "confusion_matrix": metrics.get_confusion_matrix(),
        "dataset_split": metrics.data.get("dataset_split", {}),
        "classified_tasks": metrics.data.get("classified_tasks", []),
        "harness_guardrails": {
            "version": ledger.get("version", "2.0"),
            "loop": ledger.get("loop", "Propose -> Probe -> Compose"),
            "learned_guardrails": ledger.get("learned_guardrails", []),
            "failure_episodes": ledger.get("failure_episodes", []),
        },
    }


@app.get("/api/tasks")
def get_tasks() -> dict[str, Any]:
    """List verified SWE-bench style task bundles stored under generated_tasks/."""
    tasks = _read_generated_tasks(REPO_ROOT / "generated_tasks")
    return {
        "count": len(tasks),
        "tasks": tasks,
    }


@app.post("/api/generate")
def generate_task() -> dict[str, Any]:
    """Run one full RL task generation and FAIL_TO_PASS verification episode."""
    orchestrator = create_orchestrator()
    episode = orchestrator.run_episode()
    return {
        "status": episode.get("status"),
        "episode": episode,
        "confusion_matrix": orchestrator.metrics_engine.get_confusion_matrix(),
    }


@app.get("/api/skills")
def get_skills() -> dict[str, Any]:
    """Expose active skills in .agents/skills/ and MCP servers in .agents/mcp_config.json."""
    bridge = SkillBridge(repo_root=REPO_ROOT)
    return bridge.get_inventory()


@app.get("/api/graph")
def get_code_graph() -> dict[str, Any]:
    """Return AST knowledge graph from analytics/code_graph.json (building if missing)."""
    graph_path = REPO_ROOT / "analytics" / "code_graph.json"
    if graph_path.exists():
        return json.loads(graph_path.read_text(encoding="utf-8"))
    return build_knowledge_graph(
        source_dir=REPO_ROOT / "sample_shop_app",
        output_path=graph_path,
    )


@app.post("/api/flare/harvest")
def harvest_flare_crash(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    """Ingest a Spatie Flare crash payload and optionally verify FAIL_TO_PASS + mutation score."""
    harvester = FlareHarvester(repo_root=REPO_ROOT)
    task = harvester.harvest(
        trace_id=body.get("trace_id"),
        payload=body.get("payload"),
    )
    should_verify = bool(body.get("verify", True))
    verification = None
    mutation = None
    if should_verify:
        guard = GitGuard(repo_root=REPO_ROOT)
        verification = guard.verify_fail_to_pass(
            task_id=task["task_id"],
            test_rel_path=task["test_rel_path"],
            test_code=task["test_code"],
            reference_patch=task["reference_patch"],
        )
        if verification.get("4_check_verified"):
            mutation = MutationTester(repo_root=REPO_ROOT).verify_patch_mutations(
                target_files=task["target_files"],
                reference_patch=task["reference_patch"],
                test_rel_path=task["test_rel_path"],
                test_code=task["test_code"],
            )
    return {
        "status": "HARVESTED",
        "task": task,
        "verification": verification,
        "mutation": mutation,
    }


@app.post("/api/webhooks/n8n")
def n8n_webhook(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    """Handle n8n pipeline webhook triggers ('generate', 'flare_harvest', or 'status')."""
    action = str(body.get("action") or "generate").lower()
    if action == "flare_harvest":
        return harvest_flare_crash(body)
    if action == "status":
        return {
            "health": get_health(),
            "skills": get_skills(),
            "telemetry": get_telemetry(),
        }
    orchestrator = create_orchestrator()
    episode = orchestrator.run_episode()
    return {
        "status": episode.get("status"),
        "action": action,
        "episode": episode,
        "confusion_matrix": orchestrator.metrics_engine.get_confusion_matrix(),
    }


@app.post("/api/superpowers/parallel")
def superpowers_parallel() -> dict[str, Any]:
    """Dispatch 2 independent verification tracks concurrently in isolated worktrees."""
    return dispatch_parallel_tasks(repo_root=REPO_ROOT)


@app.get("/api/superpowers/diagnose")
def superpowers_diagnose() -> dict[str, Any]:
    """Run diagnosing-superpowers session forensics across telemetry, ledger, and traces."""
    return diagnose_session(repo_root=REPO_ROOT)


class ChatRequest(BaseModel):
    """Payload schema for FORGEBENCH Copilot chat requests."""

    message: str = Field(..., min_length=1)
    history: list[dict[str, Any]] = Field(default_factory=list)


@app.get("/api/mcp/status")
def get_mcp_status() -> dict[str, Any]:
    """Return live status across n8n Cloud MCP, Graphify AST, Spatie Flare, Context7, and Superpowers."""
    return ChatOrchestrator(repo_root=REPO_ROOT).get_mcp_status()


@app.post("/api/chat")
def post_chat(req: ChatRequest) -> dict[str, Any]:
    """Route user chat query across FORGEBENCH MCPs and deterministic tools."""
    return ChatOrchestrator(repo_root=REPO_ROOT).handle_chat(
        message=req.message,
        history=req.history,
    )


@app.get("/api/impeccable/audit")
def impeccable_audit() -> dict[str, Any]:
    """Run Impeccable SKILL.src.md UI craft audit across frontend/src/."""
    return run_impeccable_audit(repo_root=REPO_ROOT)


@app.get("/api/export/jsonl")
def export_jsonl() -> Response:
    """Export verified generated_tasks/* bundles as a train/val/test .jsonl dataset."""
    records = build_export_jsonl_records(repo_root=REPO_ROOT)
    jsonl_body = "\n".join(json.dumps(rec) for rec in records) + ("\n" if records else "")
    return Response(
        content=jsonl_body,
        media_type="application/x-ndjson",
        headers={
            "Content-Disposition": 'attachment; filename="forgebench_dataset.jsonl"'
        },
    )


class SnippetIngestRequest(BaseModel):
    """Payload schema for ingesting a single Python code snippet."""

    filename: str = "snippet.py"
    code: str


class GitHubIngestRequest(BaseModel):
    """Payload schema for ingesting a public GitHub Python repository."""

    repo_url: str


@app.post("/api/ingest/snippet", response_model=IngestionResult)
def ingest_snippet_endpoint(req: SnippetIngestRequest) -> IngestionResult:
    """Ingest and AST-analyze a pasted Python snippet inside an isolated git workspace."""
    try:
        return ingest_code_snippet(code=req.code, filename=req.filename)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/ingest/github", response_model=IngestionResult)
def ingest_github_endpoint(req: GitHubIngestRequest) -> IngestionResult:
    """Shallow-clone, validate caps, and AST-analyze a public GitHub Python repository."""
    try:
        return ingest_github_repo(repo_url=req.repo_url)
    except TimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/verify-external", response_model=VerificationComponentReport)
def verify_external_endpoint(req: VerifyExternalRequest) -> VerificationComponentReport:
    """Run M2 Dual Verification (Bug-Proof Gate + AST Mutation Guard) in an isolated workspace."""
    try:
        return verify_external_submission(req)
    except TimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
