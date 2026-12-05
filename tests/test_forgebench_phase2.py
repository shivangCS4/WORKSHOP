"""TDD test suite for FORGEBENCH Phase 2 components."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

from fastapi.testclient import TestClient
import pytest


def test_llm_router_temperature_budget_and_style(tmp_path: Path) -> None:
    """LLMRouter enforces dynamic temperature, 4000-token wiki budget, and style modes."""
    from core.llm_router import LLMRouter

    wiki_dir = tmp_path / "wiki"
    wiki_dir.mkdir()
    (wiki_dir / "OVERVIEW.md").write_text("# Overview\n" + ("word " * 5000), encoding="utf-8")

    router = LLMRouter(wiki_dir=wiki_dir, offline_only=True)
    assert router.get_temperature("PROPOSE_TASK") == 0.75
    assert router.get_temperature("GEN_TEST") == 0.05
    assert router.get_temperature("GEN_PATCH") == 0.05

    router.notify_rollback()
    assert router.get_temperature("PROPOSE_TASK") == 0.0
    assert router.get_temperature("GEN_PATCH") == 0.0

    context, est_tokens = router.build_wiki_context(token_budget=4000)
    assert est_tokens <= 4000
    assert "# Overview" in context

    proposal = router.propose_task(style_mode="strict_json", task_index=0)
    assert "task_id" in proposal
    assert "problem_statement" in proposal

    hinglish = router.explain("Task verified successfully.", style_mode="founder_hinglish")
    assert isinstance(hinglish, str) and len(hinglish) > 0


def test_vector_memory_spam_detection_with_local_fallback(tmp_path: Path) -> None:
    """VectorMemory flags >= 0.85 cosine similarity as SPAM_DUPLICATE."""
    from core.vector_memory import VectorMemory

    memory = VectorMemory(
        url="http://127.0.0.1:59999",
        local_path=tmp_path / "qdrant_local",
        collection_name="test_tasks",
        vector_size=768,
    )
    text_a = "Add promo discount coupon code support with expiry and minimum order rules in cart and pricing."
    emb = memory.embed(text_a)
    assert len(emb) == 768

    first = memory.check_novelty(text_a, threshold=0.85)
    assert first["is_duplicate"] is False
    assert first["status"] == "NOVEL"

    memory.upsert_task("task-coupon-001", text_a, {"category": "Pricing"})

    dup = memory.check_novelty(text_a, threshold=0.85)
    assert dup["is_duplicate"] is True
    assert dup["status"] == "SPAM_DUPLICATE"
    assert dup["max_similarity"] >= 0.85


def test_self_improver_probe_and_compose(tmp_path: Path) -> None:
    """SelfImprover extracts failure signatures and appends learned guardrails."""
    from harness.self_improver import SelfImprover

    ledger_path = tmp_path / "failure_ledger.json"
    ledger_path.write_text(
        json.dumps({"version": "2.0", "learned_guardrails": [], "failure_episodes": []}),
        encoding="utf-8",
    )
    improver = SelfImprover(ledger_path=ledger_path)

    sig = improver.probe_failure("E   ImportError: cannot import name 'Coupon'", stage="VERIFY_BASE_FAIL")
    assert sig["signature"] == "ImportError"

    episode = improver.record_failure(
        task_id="task-bad-1",
        stage="VERIFY_PATCH_PASS",
        output="E   AssertionError: expected 10.0, got 12.0",
    )
    assert episode["signature"] == "AssertionError"
    top = improver.get_top_guardrails(3)
    assert len(top) >= 1
    saved = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert len(saved["failure_episodes"]) == 1


def test_metrics_engine_split_classifier_and_confusion_matrix(tmp_path: Path) -> None:
    """MetricsEngine performs 70/15/15 split, classifies tasks, and tracks F1."""
    from analytics.metrics_engine import MetricsEngine

    telemetry_path = tmp_path / "telemetry.json"
    engine = MetricsEngine(telemetry_path=telemetry_path)

    split = engine.split_dataset(Path("sample_shop_app"))
    total = len(split["context"]) + len(split["validation"]) + len(split["holdout"])
    assert total >= 5
    assert len(split["context"]) >= len(split["validation"]) >= 1
    assert len(split["holdout"]) >= 1

    features = engine.extract_features(
        "Add promo coupon discount code validation with expiry date",
        patch_diff="+def apply_coupon(total, code):\n+    if total <= 0:\n+        raise ValueError()\n",
    )
    classified = engine.classify_task(features, "Add promo coupon discount code validation")
    assert classified["difficulty"] in {"Easy", "Medium", "Hard"}
    assert classified["category"] in {"Feature", "Bugfix", "Validation", "Pricing"}

    engine.record_outcome("TP")
    engine.record_outcome("TN")
    cm = engine.get_confusion_matrix()
    assert cm["tp"] == 1
    assert cm["tn"] == 1
    assert cm["precision"] == 1.0
    assert cm["recall"] == 1.0
    assert cm["f1_score"] == 1.0
    assert telemetry_path.exists()


def test_git_guard_isolated_branch_and_rollback(tmp_path: Path) -> None:
    """GitGuard runs FAIL_TO_PASS in isolated branch/worktree and keeps main clean."""
    from core.git_guard import GitGuard

    guard = GitGuard(repo_root=Path("."))
    bad_test = "def test_always_passes_on_base():\n    assert 1 + 1 == 2\n"
    result = guard.verify_base_fail(
        task_id="test-trivial-pass",
        test_rel_path="sample_shop_app/tests/test_generated_probe.py",
        test_code=bad_test,
    )
    assert result["base_failed"] is False
    assert result["exit_code"] == 0

    branches = subprocess.check_output(["git", "branch", "--list", "task/*"], text=True).strip()
    assert branches == ""


def test_rl_orchestrator_rewards_and_pacing(tmp_path: Path) -> None:
    """RLOrchestrator runs MDP episode, saves bundle, and updates pacing mode."""
    from analytics.metrics_engine import MetricsEngine
    from core.llm_router import LLMRouter
    from core.rl_orchestrator import RLOrchestrator
    from core.vector_memory import VectorMemory
    from harness.self_improver import SelfImprover

    ledger_path = tmp_path / "failure_ledger.json"
    ledger_path.write_text(
        json.dumps({"version": "2.0", "learned_guardrails": ["Check imports."], "failure_episodes": []}),
        encoding="utf-8",
    )
    orch = RLOrchestrator(
        repo_root=Path("."),
        tasks_dir=tmp_path / "generated_tasks",
        llm_router=LLMRouter(wiki_dir=Path("wiki"), offline_only=True),
        vector_memory=VectorMemory(
            url="http://127.0.0.1:59999",
            local_path=tmp_path / "qdrant_local",
            collection_name="test_rl_tasks",
        ),
        self_improver=SelfImprover(ledger_path=ledger_path),
        metrics_engine=MetricsEngine(telemetry_path=tmp_path / "telemetry.json"),
    )

    ep1 = orch.run_episode()
    assert ep1["reward"] == 1.0
    assert ep1["status"] == "COMMITTED"
    assert (tmp_path / "generated_tasks" / ep1["task_id"] / "requirements.md").exists()
    assert (tmp_path / "generated_tasks" / ep1["task_id"] / "test_patch.py").exists()
    assert (tmp_path / "generated_tasks" / ep1["task_id"] / "reference_patch.diff").exists()
    assert (tmp_path / "generated_tasks" / ep1["task_id"] / "rl_trace.json").exists()

    ep2 = orch.run_episode()
    assert ep2["reward"] == 1.0
    assert orch.state.pacing_mode == "ACCELERATE"
    assert orch.state.batch_size == 2


def test_fastapi_endpoints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """FastAPI server exposes health, wiki, telemetry, tasks, and generate endpoints."""
    from analytics.metrics_engine import MetricsEngine
    from core import api as api_module
    from core.llm_router import LLMRouter
    from core.rl_orchestrator import RLOrchestrator
    from core.vector_memory import VectorMemory
    from harness.self_improver import SelfImprover

    ledger_path = tmp_path / "failure_ledger.json"
    ledger_path.write_text(
        json.dumps({"version": "2.0", "learned_guardrails": [], "failure_episodes": []}),
        encoding="utf-8",
    )

    def _fake_orchestrator() -> RLOrchestrator:
        return RLOrchestrator(
            repo_root=Path("."),
            tasks_dir=tmp_path / "generated_tasks",
            llm_router=LLMRouter(wiki_dir=Path("wiki"), offline_only=True),
            vector_memory=VectorMemory(
                url="http://127.0.0.1:59999",
                local_path=tmp_path / "qdrant_local",
                collection_name="test_api_tasks",
            ),
            self_improver=SelfImprover(ledger_path=ledger_path),
            metrics_engine=MetricsEngine(telemetry_path=tmp_path / "telemetry.json"),
        )

    monkeypatch.setattr(api_module, "create_orchestrator", _fake_orchestrator)

    client = TestClient(api_module.app)
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/wiki").status_code == 200
    assert client.get("/api/telemetry").status_code == 200
    assert client.get("/api/tasks").status_code == 200

    gen_resp = client.post("/api/generate")
    assert gen_resp.status_code == 200
    payload = gen_resp.json()
    assert payload["status"] == "COMMITTED"
    assert payload["episode"]["reward"] == 1.0
