"""MDP Reinforcement Learning Orchestrator for FORGEBENCH."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from analytics.metrics_engine import MetricsEngine  # noqa: E402
from core.git_guard import GitGuard  # noqa: E402
from core.llm_router import LLMRouter  # noqa: E402
from core.mutation_tester import MutationTester  # noqa: E402
from core.vector_memory import SIMILARITY_SPAM_THRESHOLD, VectorMemory  # noqa: E402
from core.wiki_compiler import compile_wiki  # noqa: E402
from harness.self_improver import SelfImprover  # noqa: E402


class Action(str, Enum):
    """Explicit MDP actions executed during a task generation episode."""

    COMPILE_WIKI = "COMPILE_WIKI"
    PROPOSE_TASK = "PROPOSE_TASK"
    CHECK_NOVELTY = "CHECK_NOVELTY"
    GEN_TEST = "GEN_TEST"
    VERIFY_BASE_FAIL = "VERIFY_BASE_FAIL"
    GEN_PATCH = "GEN_PATCH"
    VERIFY_PATCH_PASS = "VERIFY_PATCH_PASS"
    ROLLBACK = "ROLLBACK"
    COMMIT_TASK = "COMMIT_TASK"


@dataclass
class RLState:
    """Current MDP state (S_t) governing temperature, pacing, and guardrails."""

    commit_hash: str
    wiki_lint_status: str = "PASS"
    novelty_score: float = 1.0
    consecutive_rollbacks: int = 0
    consecutive_successes: int = 0
    temperature: float = 0.75
    pacing_mode: str = "NORMAL"
    batch_size: int = 1
    active_guardrails: list[str] = field(default_factory=list)


@dataclass
class Observation:
    """Structured MDP observation (O_t) collected during verification."""

    base_exit_code: int | None
    patched_exit_code: int | None
    cosine_similarity: float
    ast_diff_complexity: int


class RLOrchestrator:
    """Runs Propose -> Probe -> Verify MDP episodes with adaptive pacing and Qdrant memory."""

    def __init__(
        self,
        repo_root: Path | None = None,
        tasks_dir: Path | None = None,
        llm_router: LLMRouter | None = None,
        vector_memory: VectorMemory | None = None,
        git_guard: GitGuard | None = None,
        mutation_tester: MutationTester | None = None,
        self_improver: SelfImprover | None = None,
        metrics_engine: MetricsEngine | None = None,
    ) -> None:
        """Initialize orchestrator subsystems and hydrate initial RL state."""
        self.repo_root = (repo_root or REPO_ROOT).resolve()
        self.tasks_dir = (tasks_dir or self.repo_root / "generated_tasks").resolve()
        self.wiki_dir = (self.repo_root / "wiki").resolve()
        self.source_dir = (self.repo_root / "sample_shop_app").resolve()

        self.llm_router = llm_router or LLMRouter(wiki_dir=self.wiki_dir, repo_root=self.repo_root)
        self.vector_memory = vector_memory or VectorMemory()
        self.git_guard = git_guard or GitGuard(repo_root=self.repo_root)
        self.mutation_tester = mutation_tester or MutationTester(repo_root=self.repo_root)
        self.self_improver = self_improver or SelfImprover(
            ledger_path=self.repo_root / "harness" / "failure_ledger.json"
        )
        self.metrics_engine = metrics_engine or MetricsEngine(
            telemetry_path=self.repo_root / "analytics" / "telemetry.json"
        )
        self.metrics_engine.split_dataset(self.source_dir)

        existing_count = len(list(self.tasks_dir.glob("*/rl_trace.json")))
        self.llm_router._fallback_cursor = existing_count

        self.state = RLState(
            commit_hash=self.git_guard.get_head_commit(),
            wiki_lint_status=self._read_wiki_lint_status(),
            temperature=self.llm_router.get_temperature("PROPOSE_TASK"),
            active_guardrails=self.self_improver.get_top_guardrails(3),
        )

    def _read_wiki_lint_status(self) -> str:
        """Read overall lint status from wiki/LINT_REPORT.md."""
        lint_path = self.wiki_dir / "LINT_REPORT.md"
        if not lint_path.exists():
            return "UNKNOWN"
        text = lint_path.read_text(encoding="utf-8")
        return "PASS" if "**Overall Status:** `PASS`" in text else "WARN"

    def _update_pacing_on_success(self) -> None:
        """Transition pacing to ACCELERATE (batch_size=2) after >= 2 consecutive +1.0 rewards."""
        self.state.consecutive_rollbacks = 0
        self.state.consecutive_successes += 1
        self.llm_router.clear_rollback()
        if self.state.consecutive_successes >= 2:
            self.state.pacing_mode = "ACCELERATE"
            self.state.batch_size = 2
        else:
            self.state.pacing_mode = "NORMAL"
            self.state.batch_size = 1
        self.state.temperature = self.llm_router.get_temperature("PROPOSE_TASK")
        self.state.active_guardrails = self.self_improver.get_top_guardrails(3)

    def _update_pacing_on_rollback(self) -> None:
        """Transition pacing to THROTTLE (temp=0.0 + top 3 guardrails) after rollback."""
        self.state.consecutive_successes = 0
        self.state.consecutive_rollbacks += 1
        self.llm_router.notify_rollback()
        self.state.pacing_mode = "THROTTLE"
        self.state.batch_size = 1
        self.state.temperature = 0.0
        self.state.active_guardrails = self.self_improver.get_top_guardrails(3)

    def _save_task_bundle(
        self,
        task_id: str,
        proposal: dict[str, Any],
        test_code: str,
        reference_patch: str,
        rl_trace: dict[str, Any],
    ) -> Path:
        """Write verified task bundle artifacts to generated_tasks/<task_id>/."""
        bundle_dir = self.tasks_dir / task_id
        bundle_dir.mkdir(parents=True, exist_ok=True)

        requirements_md = "\n".join(
            [
                f"# {proposal.get('title', task_id)}",
                "",
                f"- **Task ID:** `{task_id}`",
                f"- **Category:** `{rl_trace['classification']['category']}`",
                f"- **Difficulty:** `{rl_trace['classification']['difficulty']}`",
                f"- **Target Files:** {', '.join(f'`{f}`' for f in proposal.get('target_files', []))}",
                "",
                "## Problem Statement",
                "",
                str(proposal.get("problem_statement", "")),
                "",
            ]
        )
        (bundle_dir / "requirements.md").write_text(requirements_md, encoding="utf-8")
        (bundle_dir / "test_patch.py").write_text(test_code, encoding="utf-8")
        (bundle_dir / "reference_patch.diff").write_text(reference_patch, encoding="utf-8")
        (bundle_dir / "rl_trace.json").write_text(
            json.dumps(rl_trace, indent=2) + "\n",
            encoding="utf-8",
        )
        return bundle_dir

    def run_episode(self, task_index: int | None = None) -> dict[str, Any]:
        """Execute one full MDP episode on sample_shop_app and return the structured trace."""
        actions_taken: list[str] = []
        episode_ts = datetime.now(timezone.utc).isoformat()

        # 1. COMPILE_WIKI
        compile_wiki(self.source_dir, self.wiki_dir)
        actions_taken.append(Action.COMPILE_WIKI.value)
        self.state.commit_hash = self.git_guard.get_head_commit()
        self.state.wiki_lint_status = self._read_wiki_lint_status()

        # 2. PROPOSE_TASK
        guardrails = self.self_improver.get_top_guardrails(3)
        self.state.active_guardrails = guardrails
        proposal = self.llm_router.propose_task(
            style_mode="strict_json",
            guardrails=guardrails,
            task_index=task_index,
        )
        actions_taken.append(Action.PROPOSE_TASK.value)
        task_id = str(proposal["task_id"])
        problem_statement = str(proposal["problem_statement"])

        # 3. CHECK_NOVELTY
        novelty = self.vector_memory.check_novelty(
            problem_statement,
            threshold=SIMILARITY_SPAM_THRESHOLD,
        )
        actions_taken.append(Action.CHECK_NOVELTY.value)
        similarity = float(novelty["max_similarity"])
        self.state.novelty_score = round(max(0.0, 1.0 - similarity), 4)

        if novelty["is_duplicate"]:
            actions_taken.append(Action.ROLLBACK.value)
            obs = Observation(
                base_exit_code=None,
                patched_exit_code=None,
                cosine_similarity=similarity,
                ast_diff_complexity=0,
            )
            reward = -0.5
            self.self_improver.record_failure(
                task_id=task_id,
                stage=Action.CHECK_NOVELTY.value,
                output=f"SPAM_DUPLICATE: similarity={similarity} matched {novelty.get('matched_task_id')}",
                reason="SPAM_DUPLICATE",
            )
            self.metrics_engine.record_outcome("TN")
            self._update_pacing_on_rollback()
            trace = {
                "timestamp": episode_ts,
                "task_id": task_id,
                "status": "REJECTED_DUPLICATE",
                "actions": actions_taken,
                "reward": reward,
                "observation": asdict(obs),
                "state": asdict(self.state),
                "novelty": novelty,
                "explanation": self.llm_router.explain(
                    f"Task {task_id} rejected as duplicate (cosine={similarity}).",
                    style_mode="founder_hinglish",
                ),
            }
            self.metrics_engine.record_rl_step(asdict(self.state), trace)
            return trace

        # 4. GEN_TEST & 5. GEN_PATCH (before isolated FAIL_TO_PASS verification)
        test_payload = self.llm_router.generate_test(proposal, guardrails=guardrails)
        actions_taken.append(Action.GEN_TEST.value)
        test_rel_path = test_payload["test_rel_path"]
        test_code = test_payload["test_code"]

        reference_patch = self.llm_router.generate_patch(proposal, guardrails=guardrails)
        actions_taken.append(Action.GEN_PATCH.value)

        features = self.metrics_engine.extract_features(
            problem_statement=problem_statement,
            patch_diff=reference_patch,
            test_code=test_code,
        )
        classification = self.metrics_engine.classify_task(features, problem_statement)
        ast_complexity = (
            int(features["function_count"])
            + int(features["branch_depth"])
            + int(features["diff_added_lines"])
        )

        # 6. VERIFY_BASE_FAIL & VERIFY_PATCH_PASS in isolated branch
        verification = self.git_guard.verify_fail_to_pass(
            task_id=task_id,
            test_rel_path=test_rel_path,
            test_code=test_code,
            reference_patch=reference_patch,
        )
        actions_taken.append(Action.VERIFY_BASE_FAIL.value)
        if verification["stage"] == "VERIFY_PATCH_PASS":
            actions_taken.append(Action.VERIFY_PATCH_PASS.value)

        obs = Observation(
            base_exit_code=verification.get("base_exit_code"),
            patched_exit_code=verification.get("patched_exit_code"),
            cosine_similarity=similarity,
            ast_diff_complexity=ast_complexity,
        )

        if not verification["verified"]:
            actions_taken.append(Action.ROLLBACK.value)
            reward = -1.0
            reason = str(verification.get("failure_reason") or "VerificationFailed")
            self.self_improver.record_failure(
                task_id=task_id,
                stage=str(verification.get("stage")),
                output=str(verification.get("output", "")),
                reason=reason,
            )
            cm_label = "FP" if reason == "TrivialPassOnBase" else "TN"
            self.metrics_engine.record_outcome(cm_label)
            self._update_pacing_on_rollback()
            trace = {
                "timestamp": episode_ts,
                "task_id": task_id,
                "status": "ROLLED_BACK",
                "failure_reason": reason,
                "4_check_verified": bool(verification.get("4_check_verified", False)),
                "checks": verification.get("checks", {}),
                "mutant_kill_rate": 0.0,
                "actions": actions_taken,
                "reward": reward,
                "observation": asdict(obs),
                "state": asdict(self.state),
                "features": features,
                "classification": classification,
                "explanation": self.llm_router.explain(
                    f"Task {task_id} rollback ho gaya ({reason}), main branch safe hai.",
                    style_mode="founder_hinglish",
                ),
            }
            self.metrics_engine.record_rl_step(asdict(self.state), trace)
            return trace

        # 6b. AST Mutation Testing Gate (>= 0.50 mutant kill rate)
        target_files = [str(f) for f in proposal.get("target_files", [])]
        mutation_result = self.mutation_tester.verify_patch_mutations(
            target_files=target_files,
            reference_patch=reference_patch,
            test_rel_path=test_rel_path,
            test_code=test_code,
            min_kill_rate=0.50,
        )
        if not mutation_result["passed"]:
            actions_taken.append(Action.ROLLBACK.value)
            reward = -1.0
            reason = "WeakTestMutantSurvived"
            self.self_improver.record_failure(
                task_id=task_id,
                stage="MUTATION_TEST",
                output=(
                    f"Weak test rejected: mutant_kill_rate={mutation_result['mutant_kill_rate']} "
                    f"(< 0.50), killed={mutation_result['killed_mutants']}/{mutation_result['total_mutants']}"
                ),
                reason=reason,
            )
            self.metrics_engine.record_outcome("TN")
            self._update_pacing_on_rollback()
            trace = {
                "timestamp": episode_ts,
                "task_id": task_id,
                "status": "ROLLED_BACK",
                "failure_reason": reason,
                "4_check_verified": bool(verification.get("4_check_verified", True)),
                "checks": verification.get("checks", {}),
                "mutant_kill_rate": mutation_result["mutant_kill_rate"],
                "mutation_details": mutation_result,
                "actions": actions_taken,
                "reward": reward,
                "observation": asdict(obs),
                "state": asdict(self.state),
                "features": features,
                "classification": classification,
                "explanation": self.llm_router.explain(
                    f"Task {task_id} weak tests ke karan reject hua (kill_rate={mutation_result['mutant_kill_rate']}).",
                    style_mode="founder_hinglish",
                ),
            }
            self.metrics_engine.record_rl_step(asdict(self.state), trace)
            return trace

        # 7. COMMIT_TASK (verified 4-check FAIL_TO_PASS + mutation kill rate + novel)
        actions_taken.append(Action.COMMIT_TASK.value)
        reward = 1.0
        self.vector_memory.upsert_task(
            task_id=task_id,
            task_text=problem_statement,
            metadata={
                "title": proposal.get("title", ""),
                "category": classification["category"],
                "difficulty": classification["difficulty"],
            },
        )
        self.metrics_engine.record_outcome(
            "TP",
            task_summary={
                "task_id": task_id,
                "title": proposal.get("title", ""),
                **classification,
                "4_check_verified": bool(verification.get("4_check_verified", True)),
                "mutant_kill_rate": mutation_result["mutant_kill_rate"],
                "features": features,
            },
        )
        self._update_pacing_on_success()

        trace = {
            "timestamp": episode_ts,
            "task_id": task_id,
            "title": proposal.get("title", ""),
            "status": "COMMITTED",
            "4_check_verified": bool(verification.get("4_check_verified", True)),
            "checks": verification.get("checks", {}),
            "mutant_kill_rate": mutation_result["mutant_kill_rate"],
            "mutation_details": mutation_result,
            "actions": actions_taken,
            "reward": reward,
            "observation": asdict(obs),
            "state": asdict(self.state),
            "novelty": novelty,
            "features": features,
            "classification": classification,
            "llm_backend": self.llm_router.last_backend,
            "qdrant_backend": self.vector_memory.backend,
            "explanation": self.llm_router.explain(
                f"Task {task_id} verified 4-check FAIL_TO_PASS + kill_rate={mutation_result['mutant_kill_rate']} ({classification['category']}/{classification['difficulty']}).",
                style_mode="founder_hinglish",
            ),
        }
        bundle_dir = self._save_task_bundle(
            task_id=task_id,
            proposal=proposal,
            test_code=test_code,
            reference_patch=reference_patch,
            rl_trace=trace,
        )
        trace["bundle_dir"] = (
            bundle_dir.relative_to(self.repo_root).as_posix()
            if bundle_dir.is_relative_to(self.repo_root)
            else str(bundle_dir)
        )
        self.metrics_engine.record_rl_step(asdict(self.state), trace)
        return trace

    def run_episodes(self, count: int = 2) -> list[dict[str, Any]]:
        """Execute ``count`` sequential RL episodes and return all traces."""
        return [self.run_episode() for _ in range(count)]


def main() -> int:
    """CLI entrypoint to run live RL verification episodes."""
    parser = argparse.ArgumentParser(description="Run FORGEBENCH RL verification episodes.")
    parser.add_argument("--episodes", type=int, default=2, help="Number of episodes to run.")
    args = parser.parse_args()

    orchestrator = RLOrchestrator()
    results = orchestrator.run_episodes(count=args.episodes)
    for idx, res in enumerate(results, start=1):
        obs = res["observation"]
        print(
            f"[Episode {idx}] task={res['task_id']} status={res['status']} "
            f"reward={res['reward']} 4_check={res.get('4_check_verified', False)} "
            f"kill_rate={res.get('mutant_kill_rate', 0.0)} "
            f"base_exit={obs['base_exit_code']} patched_exit={obs['patched_exit_code']} "
            f"pacing={res['state']['pacing_mode']} qdrant={orchestrator.vector_memory.backend}"
        )
    print(f"Total Qdrant vectors in '{orchestrator.vector_memory.collection_name}': {orchestrator.vector_memory.count_tasks()}")
    print(f"Main protected path clean: {orchestrator.git_guard.is_clean()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
