"""FastAPI server exposing FORGEBENCH wiki, telemetry, task bundles, and live RL generation."""

from __future__ import annotations

import inspect
import json
from pathlib import Path
import sys
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from analytics.metrics_engine import MetricsEngine  # noqa: E402
from core.rl_orchestrator import RLOrchestrator  # noqa: E402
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

app = FastAPI(**_fastapi_kwargs)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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


@app.get("/api/health")
def get_health() -> dict[str, Any]:
    """Return service health and workspace readiness."""
    return {
        "status": "ok",
        "service": "forgebench",
        "version": "2.0.0",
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
