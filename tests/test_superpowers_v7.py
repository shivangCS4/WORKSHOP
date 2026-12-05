"""TDD test suite for FORGEBENCH Superpowers v7.0.2 integration."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

from fastapi.testclient import TestClient


def test_two_stage_review_rejects_bad_spec_and_test_antipatterns() -> None:
    """Stage 1 rejects protected paths; Stage 2 rejects assert True, empty tests, bare except, and mocks."""
    from core.llm_router import LLMRouter
    from core.superpowers_engine import run_two_stage_review

    router = LLMRouter(wiki_dir=Path("wiki"), offline_only=True)
    proposal = router.propose_task(task_index=0)
    good_test = router.generate_test(proposal)["test_code"]
    good_patch = router.generate_patch(proposal)

    ok = run_two_stage_review(
        proposal=proposal,
        reference_patch=good_patch,
        test_code=good_test,
    )
    assert ok["passed"] is True
    assert ok["spec_compliance"]["passed"] is True
    assert ok["code_quality"]["passed"] is True

    bad_spec_patch = (
        "diff --git a/AGENTS.md b/AGENTS.md\n"
        "--- a/AGENTS.md\n+++ b/AGENTS.md\n@@ -1 +1 @@\n-old\n+new\n"
    )
    bad_spec = run_two_stage_review(
        proposal=proposal,
        reference_patch=bad_spec_patch,
        test_code=good_test,
    )
    assert bad_spec["passed"] is False
    assert bad_spec["spec_compliance"]["passed"] is False

    tautology_test = "def test_always_true():\n    assert True\n"
    bad_quality = run_two_stage_review(
        proposal=proposal,
        reference_patch=good_patch,
        test_code=tautology_test,
    )
    assert bad_quality["passed"] is False
    assert bad_quality["code_quality"]["passed"] is False
    assert any("assert True" in issue for issue in bad_quality["code_quality"]["issues"])

    bare_except_test = (
        "def test_bare_except():\n"
        "    try:\n"
        "        x = 1\n"
        "    except:\n"
        "        pass\n"
        "    assert x == 1\n"
    )
    bad_except = run_two_stage_review(
        proposal=proposal,
        reference_patch=good_patch,
        test_code=bare_except_test,
    )
    assert bad_except["passed"] is False
    assert bad_except["code_quality"]["passed"] is False

    mock_sut_test = (
        "from unittest.mock import patch\n"
        "def test_mocked_target():\n"
        "    with patch('sample_shop_app.pricing.calculate_tax', return_value=1.0):\n"
        "        assert 1.0 == 1.0\n"
    )
    bad_mock = run_two_stage_review(
        proposal=proposal,
        reference_patch=good_patch,
        test_code=mock_sut_test,
    )
    assert bad_mock["passed"] is False
    assert bad_mock["code_quality"]["passed"] is False


def test_systematic_debug_hint_extracts_four_phase_diagnosis() -> None:
    """systematic_debug_hint extracts error_type, failing_line, root_cause, and targeted_fix_hint."""
    from core.superpowers_engine import systematic_debug_hint

    pytest_err = (
        "sample_shop_app/tests/test_coupon.py:24: in test_coupon_applies\n"
        "    assert order.total == 96.39\n"
        "E   AssertionError: assert 101.79 == 96.39\n"
    )
    diag = systematic_debug_hint(
        pytest_output=pytest_err,
        mutation_report={"passed": False, "mutant_kill_rate": 0.33, "survived_mutants": 2},
    )
    assert diag["error_type"] == "AssertionError"
    assert "test_coupon.py:24" in diag["failing_line"]
    assert len(diag["root_cause"]) > 10
    assert len(diag["targeted_fix_hint"]) > 10
    assert len(diag["phases"]) == 4


def test_parallel_worktree_dispatch_and_session_forensics(tmp_path: Path) -> None:
    """dispatch_parallel_tasks verifies 2 concurrent tracks cleanly; diagnose_session reads telemetry."""
    from core.superpowers_engine import diagnose_session, dispatch_parallel_tasks

    parallel = dispatch_parallel_tasks(repo_root=Path("."))
    assert parallel["parallel_count"] == 2
    assert parallel["all_passed"] is True
    assert parallel["worktree_clean"] is True
    assert len(parallel["results"]) == 2
    assert all(r["review"]["passed"] for r in parallel["results"])

    branches = subprocess.check_output(["git", "branch", "--list", "task/*"], text=True).strip()
    assert branches == ""

    # Test session forensics against real analytics/telemetry.json & generated_tasks/
    forensics = diagnose_session(repo_root=Path("."))
    assert forensics["health_verdict"] in {"HEALTHY", "DEGRADED", "NO_DATA"}
    assert "skills_triggered" in forensics
    assert "rollback_causes" in forensics
    assert "review_gate_stats" in forensics


def test_skill_bridge_exposes_15_superpowers_subskills() -> None:
    """SkillBridge discovers all 15 sub-skills in .agents/skills/superpowers/skills categorized."""
    from core.skill_bridge import SkillBridge

    inv = SkillBridge(repo_root=Path(".")).get_inventory()
    sp = inv["superpowers_v7"]
    assert sp["version"] == "7.0.2"
    assert sp["total_sub_skills"] == 15
    assert set(sp["categories"].keys()) == {"Testing", "Debugging", "Collaboration", "Meta"}
    all_names = {s["name"] for s in sp["sub_skills"]}
    assert {
        "test-driven-development",
        "systematic-debugging",
        "dispatching-parallel-agents",
        "diagnosing-superpowers",
        "verification-before-completion",
    }.issubset(all_names)


def test_superpowers_api_endpoints() -> None:
    """FastAPI exposes GET /api/superpowers/diagnose and POST /api/superpowers/parallel."""
    from core.api import app

    client = TestClient(app)
    diag_resp = client.get("/api/superpowers/diagnose")
    assert diag_resp.status_code == 200
    diag_json = diag_resp.json()
    assert "health_verdict" in diag_json
    assert "review_gate_stats" in diag_json

    par_resp = client.post("/api/superpowers/parallel")
    assert par_resp.status_code == 200
    par_json = par_resp.json()
    assert par_json["parallel_count"] == 2
    assert par_json["all_passed"] is True
