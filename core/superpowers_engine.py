"""Superpowers v7.0.2 engine: two-stage review, systematic debugging, parallel worktrees, forensics."""

from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys
import time
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.git_guard import GitGuard  # noqa: E402
from core.llm_router import LLMRouter  # noqa: E402
from core.mutation_tester import MutationTester  # noqa: E402

PROTECTED_PREFIXES = (
    "Antigravity IDE/",
    "Docker/",
    "WSL/",
    "Tools/",
    "Volumes/",
    ".git/",
    "AGENTS.md",
    "core/",
    "harness/",
    "analytics/",
    "frontend/",
)


def _extract_patched_files(reference_patch: str) -> list[str]:
    """Extract modified repository-relative paths from a unified git diff."""
    paths: list[str] = []
    for line in (reference_patch or "").splitlines():
        if line.startswith("diff --git "):
            parts = line.split()
            if len(parts) >= 4 and parts[3].startswith("b/"):
                path = parts[3][2:]
                if path not in paths:
                    paths.append(path)
        elif line.startswith("+++ b/"):
            path = line[6:].strip()
            if path not in paths:
                paths.append(path)
    return paths


def _is_tautological_assert(node: ast.Assert) -> bool:
    """Return True if an assert statement is a trivial constant tautology like assert True."""
    test = node.test
    if isinstance(test, ast.Constant) and bool(test.value) is True:
        return True
    if (
        isinstance(test, ast.Compare)
        and len(test.ops) == 1
        and isinstance(test.ops[0], ast.Eq)
        and len(test.comparators) == 1
        and isinstance(test.left, ast.Constant)
        and isinstance(test.comparators[0], ast.Constant)
        and test.left.value == test.comparators[0].value
    ):
        return True
    return False


def _uses_pytest_raises(func_node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Check whether a test function asserts an exception via pytest.raises."""
    for child in ast.walk(func_node):
        if isinstance(child, ast.Call):
            fn = child.func
            if isinstance(fn, ast.Attribute) and fn.attr == "raises":
                return True
            if isinstance(fn, ast.Name) and fn.id == "raises":
                return True
    return False


def _mocks_system_under_test(tree: ast.AST) -> list[str]:
    """Detect mocking calls targeting sample_shop_app modules/functions under test."""
    issues: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func_name = ""
            if isinstance(node.func, ast.Name):
                func_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                func_name = node.func.attr
            if func_name in {"patch", "setattr"}:
                for arg in list(node.args) + [kw.value for kw in node.keywords]:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        if "sample_shop_app" in arg.value:
                            issues.append(
                                f"L{getattr(node, 'lineno', 0)}: mocks target under test ({arg.value})"
                            )
    return issues


def run_two_stage_review(
    proposal: dict[str, Any],
    reference_patch: str,
    test_code: str,
) -> dict[str, Any]:
    """Run Superpowers Two-Stage Review: Stage 1 (spec compliance) + Stage 2 (code quality)."""
    # Stage 1: Spec Compliance
    spec_issues: list[str] = []
    patched_files = _extract_patched_files(reference_patch)
    if not patched_files:
        spec_issues.append("Unified diff modifies zero target files.")

    for path in patched_files:
        if any(path.startswith(prefix) or path == prefix for prefix in PROTECTED_PREFIXES):
            spec_issues.append(f"Patch modifies protected path: {path}")
        elif not path.startswith("sample_shop_app/"):
            spec_issues.append(f"Patch escapes target package boundary: {path}")

    expected_targets = set(proposal.get("target_files") or [])
    if expected_targets and patched_files and not (expected_targets & set(patched_files)):
        spec_issues.append(
            f"Patch files {patched_files} do not overlap expected targets {sorted(expected_targets)}."
        )

    spec_passed = len(spec_issues) == 0

    # Stage 2: Code & Test Quality Audit
    quality_issues: list[str] = []
    try:
        test_tree = ast.parse(test_code or "")
    except SyntaxError as exc:
        quality_issues.append(f"Test SyntaxError at L{exc.lineno}: {exc.msg}")
        test_tree = None

    if test_tree is not None:
        test_funcs = [
            n
            for n in test_tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            and n.name.startswith("test_")
        ]
        if not test_funcs:
            quality_issues.append("Generated test file contains zero test_* functions.")

        for node in ast.walk(test_tree):
            if isinstance(node, ast.ExceptHandler) and node.type is None:
                quality_issues.append(f"L{node.lineno}: bare except: clause is forbidden.")
            elif isinstance(node, ast.Assert) and _is_tautological_assert(node):
                quality_issues.append(
                    f"L{node.lineno}: tautological assertion (assert True / constant equality) rejected."
                )

        for fn in test_funcs:
            asserts = [n for n in ast.walk(fn) if isinstance(n, ast.Assert)]
            if not asserts and not _uses_pytest_raises(fn):
                quality_issues.append(
                    f"Function {fn.name} (L{fn.lineno}) has empty assertions (no assert or pytest.raises)."
                )

        quality_issues.extend(_mocks_system_under_test(test_tree))

    for line_no, raw_line in enumerate((reference_patch or "").splitlines(), start=1):
        if raw_line.startswith("+") and not raw_line.startswith("+++"):
            if re.match(r"^\+\s*except\s*:\s*$", raw_line):
                quality_issues.append(f"Diff line {line_no}: bare except: in reference patch.")

    quality_passed = len(quality_issues) == 0
    return {
        "passed": spec_passed and quality_passed,
        "spec_compliance": {
            "passed": spec_passed,
            "patched_files": patched_files,
            "issues": spec_issues,
        },
        "code_quality": {
            "passed": quality_passed,
            "issues": quality_issues,
        },
    }


def systematic_debug_hint(
    pytest_output: str,
    mutation_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Produce a 4-phase systematic debugging root-cause diagnosis before rollback."""
    text = pytest_output or ""
    error_type = "UnknownError"
    for candidate in (
        "TrivialPassOnBase",
        "PatchApplyError",
        "SyntaxError",
        "ImportError",
        "ModuleNotFoundError",
        "AssertionError",
        "AttributeError",
        "TypeError",
        "ValueError",
        "KeyError",
    ):
        if re.search(rf"\b{candidate}\b", text):
            error_type = candidate
            break

    if error_type == "UnknownError" and mutation_report and not mutation_report.get("passed", True):
        error_type = "WeakTestMutantSurvived"

    line_match = re.search(r"([^\s:]+\.py:\d+)", text)
    failing_line = line_match.group(1) if line_match else "unknown:0"

    error_line_match = re.search(r"^E\s+(.+)$", text, flags=re.M)
    symptom = error_line_match.group(1).strip() if error_line_match else "Test suite returned non-zero exit code."

    hints = {
        "AssertionError": "Verify expected numeric rounding (2 decimals) and boundary comparisons in pricing/cart.",
        "ImportError": "Cross-check symbol names and module paths against wiki/MODULES.md.",
        "ModuleNotFoundError": "Ensure imports resolve under sample_shop_app.* without extra external packages.",
        "SyntaxError": "Run ast.parse on both test_patch and patched files before worktree execution.",
        "ValueError": "Align validation exception messages and boundary inequalities (< vs <=).",
        "WeakTestMutantSurvived": "Add explicit boundary and negative-case assertions so AST mutants fail.",
        "TrivialPassOnBase": "Assert behavior that raises or fails on unmodified HEAD before patching.",
    }
    fix_hint = hints.get(
        error_type,
        "Inspect stack frame at failing_line, reproduce in isolated worktree, and patch root cause.",
    )
    root_cause = f"{error_type} observed at {failing_line}: {symptom}"

    return {
        "error_type": error_type,
        "failing_line": failing_line,
        "root_cause": root_cause,
        "targeted_fix_hint": fix_hint,
        "phases": {
            "1_root_cause_investigation": f"Inspected failure at {failing_line} ({symptom}).",
            "2_pattern_analysis": f"Classified root failure signature as {error_type}.",
            "3_hypothesis_and_testing": (
                f"Mutation kill rate={mutation_report.get('mutant_kill_rate')}"
                if mutation_report
                else "Single-hypothesis check against FAIL_TO_PASS contract."
            ),
            "4_implementation_fix": fix_hint,
        },
    }


def _verify_single_parallel_track(
    repo_root: Path,
    proposal: dict[str, Any],
    test_rel_path: str,
    test_code: str,
    reference_patch: str,
    track_idx: int,
) -> dict[str, Any]:
    """Execute one isolated worktree + 2-stage review + AST mutation track."""
    guard = GitGuard(repo_root=repo_root)
    tester = MutationTester(repo_root=repo_root)
    unique_id = f"par-{track_idx}-{proposal['task_id']}"

    review = run_two_stage_review(
        proposal=proposal,
        reference_patch=reference_patch,
        test_code=test_code,
    )
    verification = guard.verify_fail_to_pass(
        task_id=unique_id,
        test_rel_path=test_rel_path,
        test_code=test_code,
        reference_patch=reference_patch,
    )
    mutation = tester.verify_patch_mutations(
        target_files=[str(f) for f in proposal.get("target_files", [])],
        reference_patch=reference_patch,
        test_rel_path=test_rel_path,
        test_code=test_code,
        min_kill_rate=0.50,
    )
    passed = bool(
        review["passed"]
        and verification.get("4_check_verified")
        and mutation.get("passed")
    )
    return {
        "track": track_idx,
        "task_id": proposal["task_id"],
        "worktree_branch": verification.get("branch"),
        "passed": passed,
        "4_check_verified": bool(verification.get("4_check_verified")),
        "checks": verification.get("checks", {}),
        "mutant_kill_rate": mutation.get("mutant_kill_rate", 0.0),
        "review": review,
    }


def dispatch_parallel_tasks(
    repo_root: Path | None = None,
    task_indices: tuple[int, int] = (0, 1),
    max_workers: int = 2,
) -> dict[str, Any]:
    """Dispatch 2 independent verification tracks concurrently in isolated worktrees."""
    root = (repo_root or REPO_ROOT).resolve()
    router = LLMRouter(wiki_dir=root / "wiki", repo_root=root, offline_only=True)
    started = time.perf_counter()

    tracks = []
    for slot, idx in enumerate(task_indices, start=1):
        proposal = router.propose_task(task_index=idx)
        test_payload = router.generate_test(proposal)
        patch_diff = router.generate_patch(proposal)
        tracks.append(
            (
                slot,
                proposal,
                test_payload["test_rel_path"],
                test_payload["test_code"],
                patch_diff,
            )
        )

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [
            pool.submit(
                _verify_single_parallel_track,
                root,
                proposal,
                test_rel_path,
                test_code,
                patch_diff,
                slot,
            )
            for slot, proposal, test_rel_path, test_code, patch_diff in tracks
        ]
        for fut in futures:
            results.append(fut.result())

    results.sort(key=lambda r: r["track"])
    guard = GitGuard(repo_root=root)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    return {
        "parallel_count": len(results),
        "all_passed": all(r["passed"] for r in results),
        "worktree_clean": guard.is_clean("sample_shop_app"),
        "elapsed_ms": elapsed_ms,
        "results": results,
    }


def diagnose_session(repo_root: Path | None = None) -> dict[str, Any]:
    """Run diagnosing-superpowers style forensics across telemetry, ledger, and task traces."""
    root = (repo_root or REPO_ROOT).resolve()
    telemetry_path = root / "analytics" / "telemetry.json"
    ledger_path = root / "harness" / "failure_ledger.json"
    tasks_dir = root / "generated_tasks"

    telemetry = (
        json.loads(telemetry_path.read_text(encoding="utf-8"))
        if telemetry_path.exists()
        else {}
    )
    ledger = (
        json.loads(ledger_path.read_text(encoding="utf-8"))
        if ledger_path.exists()
        else {}
    )

    traces: list[tuple[Path, dict[str, Any]]] = []
    if tasks_dir.exists():
        for trace_file in sorted(tasks_dir.glob("*/rl_trace.json")):
            try:
                traces.append((trace_file, json.loads(trace_file.read_text(encoding="utf-8"))))
            except json.JSONDecodeError:
                continue

    kill_rates = [
        float(t["mutant_kill_rate"])
        for _, t in traces
        if "mutant_kill_rate" in t and t["mutant_kill_rate"] is not None
    ]
    four_check_count = sum(1 for _, t in traces if t.get("4_check_verified") is True)
    avg_kill = round(sum(kill_rates) / len(kill_rates), 4) if kill_rates else 0.0

    rollback_causes: dict[str, int] = {}
    for ep in ledger.get("failure_episodes", []):
        sig = str(ep.get("signature") or "UnknownFailure")
        rollback_causes[sig] = rollback_causes.get(sig, 0) + 1

    cm = telemetry.get("confusion_matrix", {})
    f1 = float(cm.get("f1_score", 0.0))
    total_episodes = len(telemetry.get("mdp_history", []))

    if total_episodes == 0 and not traces:
        health_verdict = "NO_DATA"
    elif f1 >= 0.8 and (not kill_rates or avg_kill >= 0.5):
        health_verdict = "HEALTHY"
    else:
        health_verdict = "DEGRADED"

    skills_triggered = [
        "using-superpowers",
        "test-driven-development",
        "using-git-worktrees",
        "verification-before-completion",
        "mutation-testing",
        "dispatching-parallel-agents",
        "systematic-debugging",
        "diagnosing-superpowers",
    ]
    citations = [
        f"analytics/telemetry.json:1 (episodes={total_episodes}, f1={f1})",
        f"harness/failure_ledger.json:1 (guardrails={len(ledger.get('learned_guardrails', []))}, failures={len(ledger.get('failure_episodes', []))})",
    ]
    for tf, tr in traces[:4]:
        citations.append(
            f"{tf.relative_to(root).as_posix()}:1 (task={tr.get('task_id')}, status={tr.get('status')})"
        )

    return {
        "health_verdict": health_verdict,
        "skills_triggered": skills_triggered,
        "rollback_causes": rollback_causes,
        "review_gate_stats": {
            "total_task_bundles": len(traces),
            "four_check_verified_count": four_check_count,
            "avg_mutant_kill_rate": avg_kill,
            "confusion_matrix_f1": f1,
            "mdp_episodes_logged": total_episodes,
        },
        "learned_guardrails_count": len(ledger.get("learned_guardrails", [])),
        "evidence_citations": citations,
    }
