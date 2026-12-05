"""TDD test suite for FORGEBENCH Phase 3 upgrades."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

from fastapi.testclient import TestClient
import pytest


def test_git_guard_four_check_worktree_verification() -> None:
    """GitGuard executes all 4 checks in disposable /tmp/fb_wt_* worktrees and cleans up."""
    from core.git_guard import GitGuard
    from core.llm_router import LLMRouter

    guard = GitGuard(repo_root=Path("."))
    router = LLMRouter(wiki_dir=Path("wiki"), offline_only=True)
    proposal = router.propose_task(task_index=0)
    test_payload = router.generate_test(proposal)
    patch_diff = router.generate_patch(proposal)

    result = guard.verify_fail_to_pass(
        task_id="phase3-four-check",
        test_rel_path=test_payload["test_rel_path"],
        test_code=test_payload["test_code"],
        reference_patch=patch_diff,
    )
    assert result["4_check_verified"] is True
    assert result["checks"] == {
        "baseline_before_pass": True,
        "new_test_base_fail": True,
        "new_test_patch_pass": True,
        "baseline_after_pass": True,
    }
    branches = subprocess.check_output(["git", "branch", "--list", "task/*"], text=True).strip()
    assert branches == ""


def test_mutation_tester_kills_strong_and_rejects_weak(tmp_path: Path) -> None:
    """MutationTester computes mutant_kill_rate and rejects weak tests (< 0.50)."""
    from core.llm_router import LLMRouter
    from core.mutation_tester import MutationTester

    router = LLMRouter(wiki_dir=Path("wiki"), offline_only=True)
    proposal = router.propose_task(task_index=1)  # tiered bulk discounts in pricing.py
    test_payload = router.generate_test(proposal)
    patch_diff = router.generate_patch(proposal)

    tester = MutationTester(repo_root=Path("."))
    strong = tester.verify_patch_mutations(
        target_files=proposal["target_files"],
        reference_patch=patch_diff,
        test_rel_path=test_payload["test_rel_path"],
        test_code=test_payload["test_code"],
        min_kill_rate=0.50,
    )
    assert strong["total_mutants"] >= 2
    assert strong["mutant_kill_rate"] >= 0.50
    assert strong["passed"] is True

    weak_test = "def test_weak_placeholder():\n    assert True\n"
    weak = tester.verify_patch_mutations(
        target_files=proposal["target_files"],
        reference_patch=patch_diff,
        test_rel_path="sample_shop_app/tests/test_weak.py",
        test_code=weak_test,
        min_kill_rate=0.50,
    )
    assert weak["mutant_kill_rate"] < 0.50
    assert weak["passed"] is False


def test_knowledge_graph_parses_sample_shop_app(tmp_path: Path) -> None:
    """KnowledgeGraph parses sample_shop_app AST into nodes and edges JSON."""
    from core.knowledge_graph import build_knowledge_graph

    out_path = tmp_path / "code_graph.json"
    graph = build_knowledge_graph(source_dir=Path("sample_shop_app"), output_path=out_path)
    assert out_path.exists()
    assert len(graph["nodes"]) >= 5
    assert len(graph["edges"]) >= 5
    assert any("complexity" in node for node in graph["nodes"])
    edge_types = {edge["type"] for edge in graph["edges"]}
    assert "imports" in edge_types


def test_flare_harvester_converts_builtin_and_custom_crashes() -> None:
    """FlareHarvester converts built-in and custom Flare payloads into FAIL_TO_PASS tasks."""
    from core.flare_harvester import FlareHarvester
    from core.git_guard import GitGuard

    harvester = FlareHarvester(repo_root=Path("."))
    builtin = harvester.list_builtin_crashes()
    assert len(builtin) == 3

    task = harvester.harvest(trace_id=builtin[0]["trace_id"])
    assert task["task_id"].startswith("flare-")
    assert "test_code" in task and "reference_patch" in task

    guard = GitGuard(repo_root=Path("."))
    ver = guard.verify_fail_to_pass(
        task_id=task["task_id"],
        test_rel_path=task["test_rel_path"],
        test_code=task["test_code"],
        reference_patch=task["reference_patch"],
    )
    assert ver["4_check_verified"] is True

    custom = harvester.harvest(
        payload={
            "exception_class": "ValueError",
            "message": "Invalid flat_rate -5.0 in calculate_shipping",
            "file": "sample_shop_app/pricing.py",
            "line": 20,
            "frames": [{"file": "sample_shop_app/pricing.py", "line": 28, "method": "calculate_shipping"}],
        }
    )
    assert custom["crash_metadata"]["exception_class"] == "ValueError"
    assert "sample_shop_app/pricing.py" in custom["target_files"]


def test_skill_bridge_exposes_skills_and_mcp_servers() -> None:
    """SkillBridge lists all .agents/skills and .agents/mcp_config.json servers."""
    from core.skill_bridge import SkillBridge

    bridge = SkillBridge(repo_root=Path("."))
    inv = bridge.get_inventory()
    skill_names = {s["name"] for s in inv["skills"]}
    for expected in (
        "superpowers",
        "impeccable",
        "understand-anything",
        "mutation-testing",
        "git-worktree-guard",
        "flare-crash-harvester",
    ):
        assert expected in skill_names

    mcp_names = {m["name"] for m in inv["mcp_servers"]}
    assert {"context7", "spatie-flare", "n8n-mcp", "sequential-thinking"}.issubset(mcp_names)


def test_phase3_api_endpoints_and_n8n_workflow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """New Phase 3 API endpoints and n8n workflow JSON are valid and operational."""
    from analytics.metrics_engine import MetricsEngine
    from core import api as api_module
    from core.llm_router import LLMRouter
    from core.rl_orchestrator import RLOrchestrator
    from core.vector_memory import VectorMemory
    from harness.self_improver import SelfImprover

    workflow_path = Path("workflows/forgebench_n8n_pipeline.json")
    assert workflow_path.exists()
    wf = json.loads(workflow_path.read_text(encoding="utf-8"))
    assert "nodes" in wf and "connections" in wf and len(wf["nodes"]) >= 4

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
                collection_name="test_phase3_api",
            ),
            self_improver=SelfImprover(ledger_path=ledger_path),
            metrics_engine=MetricsEngine(telemetry_path=tmp_path / "telemetry.json"),
        )

    monkeypatch.setattr(api_module, "create_orchestrator", _fake_orchestrator)

    client = TestClient(api_module.app)
    skills_resp = client.get("/api/skills")
    assert skills_resp.status_code == 200
    assert len(skills_resp.json()["skills"]) >= 6

    graph_resp = client.get("/api/graph")
    assert graph_resp.status_code == 200
    assert len(graph_resp.json()["nodes"]) >= 5

    flare_resp = client.post("/api/flare/harvest", json={"verify": True})
    assert flare_resp.status_code == 200
    assert flare_resp.json()["verification"]["4_check_verified"] is True

    n8n_resp = client.post("/api/webhooks/n8n", json={"action": "generate"})
    assert n8n_resp.status_code == 200
    assert n8n_resp.json()["episode"]["4_check_verified"] is True
    assert n8n_resp.json()["episode"]["mutant_kill_rate"] >= 0.50
