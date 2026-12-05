"""ML dataset splitting, NLP/AST feature classifier, confusion matrix, and telemetry store."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import re
from typing import Any


DOMAIN_KEYWORDS = (
    "coupon",
    "discount",
    "bulk",
    "promo",
    "expiry",
    "minimum",
    "tax",
    "shipping",
    "stock",
    "inventory",
    "cart",
    "order",
    "validation",
    "bug",
    "fix",
    "error",
    "threshold",
    "alert",
)


class MetricsEngine:
    """Computes codebase 70/15/15 splits, task classifications, and confusion-matrix metrics."""

    def __init__(self, telemetry_path: Path | None = None) -> None:
        """Initialize MetricsEngine and load existing telemetry if present."""
        repo_root = Path(__file__).resolve().parent.parent
        self.telemetry_path = (telemetry_path or repo_root / "analytics" / "telemetry.json").resolve()
        self.data = self._load_or_init()

    def _default_data(self) -> dict[str, Any]:
        """Return initial telemetry payload structure."""
        return {
            "dataset_split": {"context": [], "validation": [], "holdout": []},
            "confusion_matrix": {
                "tp": 0,
                "fp": 0,
                "fn": 0,
                "tn": 0,
                "precision": 0.0,
                "recall": 0.0,
                "f1_score": 0.0,
            },
            "rl_state": {},
            "mdp_history": [],
            "classified_tasks": [],
        }

    def _load_or_init(self) -> dict[str, Any]:
        """Load persisted telemetry.json or initialize a clean structure."""
        if self.telemetry_path.exists():
            try:
                loaded = json.loads(self.telemetry_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    base = self._default_data()
                    base.update(loaded)
                    return base
            except json.JSONDecodeError:
                pass
        data = self._default_data()
        self.save(data)
        return data

    def save(self, data: dict[str, Any] | None = None) -> None:
        """Write telemetry state to analytics/telemetry.json."""
        if data is not None:
            self.data = data
        self.telemetry_path.parent.mkdir(parents=True, exist_ok=True)
        self.telemetry_path.write_text(json.dumps(self.data, indent=2) + "\n", encoding="utf-8")

    def split_dataset(self, source_dir: Path) -> dict[str, list[str]]:
        """Deterministically split Python source modules into 70% context / 15% val / 15% holdout."""
        resolved = source_dir.resolve()
        py_files = sorted(
            p.relative_to(resolved.parent).as_posix()
            for p in resolved.rglob("*.py")
            if "__pycache__" not in p.parts and "tests" not in p.parts
        )
        n = len(py_files)
        if n == 0:
            split = {"context": [], "validation": [], "holdout": []}
        elif n == 1:
            split = {"context": py_files, "validation": [], "holdout": []}
        elif n == 2:
            split = {"context": [py_files[0]], "validation": [py_files[1]], "holdout": []}
        else:
            val_count = max(1, round(n * 0.15))
            hold_count = max(1, round(n * 0.15))
            ctx_count = max(1, n - val_count - hold_count)
            split = {
                "context": py_files[:ctx_count],
                "validation": py_files[ctx_count : ctx_count + val_count],
                "holdout": py_files[ctx_count + val_count :],
            }

        self.data["dataset_split"] = split
        self.save()
        return split

    @staticmethod
    def _ast_stats(code: str) -> tuple[int, int]:
        """Return (function_count, max_branch_depth) from valid Python source via AST."""
        if not code.strip():
            return 0, 0
        try:
            tree = ast.parse(code)
        except SyntaxError:
            return 0, 0

        fn_count = 0
        max_depth = 0
        branch_nodes = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith)

        def visit(node: ast.AST, depth: int) -> None:
            nonlocal fn_count, max_depth
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_count += 1
            next_depth = depth + (1 if isinstance(node, branch_nodes) else 0)
            if next_depth > max_depth:
                max_depth = next_depth
            for child in ast.iter_child_nodes(node):
                visit(child, next_depth)

        visit(tree, 0)
        return fn_count, max_depth

    @staticmethod
    def _diff_added_code(patch_diff: str) -> str:
        """Extract added lines from a unified diff (excluding +++ headers)."""
        added: list[str] = []
        for line in patch_diff.splitlines():
            if line.startswith("+++") or line.startswith("---"):
                continue
            if line.startswith("+"):
                added.append(line[1:])
        return "\n".join(added)

    def extract_features(
        self,
        problem_statement: str,
        patch_diff: str = "",
        test_code: str = "",
    ) -> dict[str, Any]:
        """Extract NLP and AST complexity features for task classification."""
        added_code = self._diff_added_code(patch_diff)
        patch_fns, patch_depth = self._ast_stats(added_code)
        if patch_fns == 0 and added_code:
            patch_fns = len(re.findall(r"^\s*(?:async\s+)?def\s+\w+", added_code, flags=re.M))
            patch_depth = max(
                patch_depth,
                len(re.findall(r"^\s*(?:if|elif|for|while|try|except)\b", added_code, flags=re.M)),
            )

        test_fns, test_depth = self._ast_stats(test_code)
        combined_text = f"{problem_statement}\n{added_code}\n{test_code}"
        tokens = re.findall(r"[A-Za-z0-9_]+", combined_text)
        lowered = problem_statement.lower()
        matched_keywords = [kw for kw in DOMAIN_KEYWORDS if kw in lowered]

        return {
            "function_count": patch_fns + test_fns,
            "patch_function_count": patch_fns,
            "branch_depth": max(patch_depth, test_depth),
            "token_count": len(tokens),
            "domain_keywords": matched_keywords,
            "diff_added_lines": len(added_code.splitlines()) if added_code else 0,
        }

    def classify_task(self, features: dict[str, Any], problem_statement: str) -> dict[str, str]:
        """Classify a task into Difficulty (Easy/Medium/Hard) and Category."""
        fn_count = int(features.get("function_count", 0))
        branch_depth = int(features.get("branch_depth", 0))
        token_count = int(features.get("token_count", 0))
        complexity_score = fn_count * 2 + branch_depth * 2 + (token_count // 60)

        if complexity_score >= 12:
            difficulty = "Hard"
        elif complexity_score >= 6:
            difficulty = "Medium"
        else:
            difficulty = "Easy"

        lowered = problem_statement.lower()
        if any(w in lowered for w in ("bug", "fix", "broken", "race", "incorrect")):
            category = "Bugfix"
        elif any(w in lowered for w in ("coupon", "discount", "bulk", "tax", "shipping", "price", "pricing")):
            category = "Pricing"
        elif any(w in lowered for w in ("validat", "guard", "reject", "expiry", "threshold", "duplicate")):
            category = "Validation"
        else:
            category = "Feature"

        return {"difficulty": difficulty, "category": category}

    def _recompute_rates(self) -> None:
        """Recompute precision, recall, and F1 score from confusion matrix counts."""
        cm = self.data["confusion_matrix"]
        tp = int(cm["tp"])
        fp = int(cm["fp"])
        fn = int(cm["fn"])
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        cm["precision"] = round(precision, 4)
        cm["recall"] = round(recall, 4)
        cm["f1_score"] = round(f1, 4)

    def record_outcome(
        self,
        label: str,
        task_summary: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Increment confusion matrix bucket ('TP', 'FP', 'FN', 'TN') and persist telemetry."""
        key = label.lower()
        if key not in {"tp", "fp", "fn", "tn"}:
            raise ValueError(f"Unsupported confusion matrix label: {label}")
        self.data["confusion_matrix"][key] += 1
        self._recompute_rates()
        if task_summary is not None:
            classified = list(self.data.get("classified_tasks", []))
            classified.append(task_summary)
            self.data["classified_tasks"] = classified
        self.save()
        return self.get_confusion_matrix()

    def record_rl_step(
        self,
        rl_state: dict[str, Any],
        episode_record: dict[str, Any],
    ) -> None:
        """Persist latest RL state and append an MDP episode trace to telemetry.json."""
        self.data["rl_state"] = rl_state
        history = list(self.data.get("mdp_history", []))
        history.append(episode_record)
        self.data["mdp_history"] = history
        self.save()

    def get_confusion_matrix(self) -> dict[str, Any]:
        """Return a copy of the current confusion matrix and scores."""
        return dict(self.data["confusion_matrix"])
