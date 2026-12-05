"""Deterministic AST mutation testing engine for verifying generated test strength."""

from __future__ import annotations

import ast
import copy
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any


class _SingleNodeMutator(ast.NodeTransformer):
    """AST transformer that mutates exactly one target node by index."""

    def __init__(self, target_index: int, mutant_kind: str) -> None:
        """Initialize single-site AST mutator."""
        self.target_index = target_index
        self.mutant_kind = mutant_kind
        self.seen = 0
        self.applied_desc = ""

    def _match(self) -> bool:
        """Return True when visiting the exact target AST node."""
        matched = self.seen == self.target_index
        self.seen += 1
        return matched

    def visit_Compare(self, node: ast.Compare) -> ast.AST:  # noqa: N802
        """Mutate comparison operators (>= -> >, <= -> <, == -> !=, etc.)."""
        self.generic_visit(node)
        if self.mutant_kind == "cmp" and node.ops:
            op = node.ops[0]
            flip = {
                ast.GtE: ast.Gt,
                ast.LtE: ast.Lt,
                ast.Gt: ast.GtE,
                ast.Lt: ast.LtE,
                ast.Eq: ast.NotEq,
                ast.NotEq: ast.Eq,
            }.get(type(op))
            if flip and self._match():
                new_node = copy.deepcopy(node)
                new_node.ops[0] = flip()
                self.applied_desc = f"L{getattr(node, 'lineno', 0)}: flip {type(op).__name__} -> {flip.__name__}"
                return new_node
        return node

    def visit_BinOp(self, node: ast.BinOp) -> ast.AST:  # noqa: N802
        """Mutate binary arithmetic operators (+ -> -, - -> +, * -> +)."""
        self.generic_visit(node)
        if self.mutant_kind == "binop":
            flip = {
                ast.Add: ast.Sub,
                ast.Sub: ast.Add,
                ast.Mult: ast.Add,
            }.get(type(node.op))
            if flip and self._match():
                new_node = copy.deepcopy(node)
                new_node.op = flip()
                self.applied_desc = f"L{getattr(node, 'lineno', 0)}: flip {type(node.op).__name__} -> {flip.__name__}"
                return new_node
        return node

    def visit_Return(self, node: ast.Return) -> ast.AST:  # noqa: N802
        """Mutate return statements to return None early."""
        if self.mutant_kind == "return" and node.value is not None and self._match():
            self.applied_desc = f"L{getattr(node, 'lineno', 0)}: early return None"
            return ast.copy_location(ast.Return(value=ast.Constant(value=None)), node)
        return node


class MutationTester:
    """Injects deterministic AST mutants into patched target files and measures kill rate."""

    def __init__(self, repo_root: Path | None = None) -> None:
        """Initialize MutationTester bound to ``repo_root``."""
        self.repo_root = (repo_root or Path(__file__).resolve().parent.parent).resolve()

    @staticmethod
    def _extract_added_lines_by_file(reference_patch: str | None) -> dict[str, set[int]]:
        """Parse unified diff hunks to identify newly added line numbers per file."""
        changed: dict[str, set[int]] = {}
        if not reference_patch:
            return changed
        current_file: str | None = None
        new_lineno = 0
        for line in reference_patch.splitlines():
            if line.startswith("+++ b/"):
                current_file = line[6:].strip()
                changed.setdefault(current_file, set())
            elif line.startswith("@@ "):
                match = re.search(r"\+(\d+)", line)
                new_lineno = int(match.group(1)) if match else 1
            elif current_file is not None:
                if line.startswith("+") and not line.startswith("+++"):
                    changed[current_file].add(new_lineno)
                    new_lineno += 1
                elif line.startswith("-") and not line.startswith("---"):
                    continue
                else:
                    new_lineno += 1
        return changed

    @classmethod
    def generate_mutants(
        cls,
        source_code: str,
        preferred_lines: set[int] | None = None,
        max_mutants: int = 3,
    ) -> list[tuple[str, str]]:
        """Generate up to ``max_mutants`` deterministic (description, mutated_source) pairs."""
        tree = ast.parse(source_code)
        candidates: list[tuple[int, str, str]] = []
        seen_sources = {source_code}

        for kind, node_types in (
            ("cmp", (ast.Compare,)),
            ("binop", (ast.BinOp,)),
            ("return", (ast.Return,)),
        ):
            total_of_kind = sum(1 for n in ast.walk(tree) if isinstance(n, node_types))
            for idx in range(total_of_kind):
                mutator = _SingleNodeMutator(target_index=idx, mutant_kind=kind)
                mutated_tree = mutator.visit(copy.deepcopy(tree))
                ast.fix_missing_locations(mutated_tree)
                if not mutator.applied_desc:
                    continue
                try:
                    mutated_src = ast.unparse(mutated_tree) + "\n"
                    ast.parse(mutated_src)
                except SyntaxError:
                    continue
                if mutated_src in seen_sources:
                    continue
                seen_sources.add(mutated_src)

                line_match = re.match(r"L(\d+):", mutator.applied_desc)
                lineno = int(line_match.group(1)) if line_match else 0
                priority = 0 if (preferred_lines and lineno in preferred_lines) else 1
                candidates.append((priority, mutator.applied_desc, mutated_src))

        candidates.sort(key=lambda item: (item[0], item[1]))
        return [(desc, src) for _, desc, src in candidates[:max_mutants]]

    def _create_sandbox(
        self,
        reference_patch: str | None,
        test_rel_path: str,
        test_code: str,
    ) -> Path:
        """Create an isolated temporary copy of sample_shop_app with patch and test applied."""
        sandbox = Path(tempfile.mkdtemp(prefix="fb_mut_"))
        shutil.copytree(
            self.repo_root / "sample_shop_app",
            sandbox / "sample_shop_app",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        if reference_patch and reference_patch.strip():
            # Apply unified diff cleanly inside sandbox using git apply in --unsafe-paths mode
            proc = subprocess.run(
                ["git", "apply", "--whitespace=nowarn", "-"],
                input=reference_patch,
                cwd=str(sandbox),
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                shutil.rmtree(sandbox, ignore_errors=True)
                raise RuntimeError(f"Mutation sandbox failed to apply patch: {proc.stderr}")

        test_dest = sandbox / test_rel_path
        test_dest.parent.mkdir(parents=True, exist_ok=True)
        test_dest.write_text(test_code, encoding="utf-8")
        return sandbox

    def _run_pytest_in_sandbox(self, sandbox: Path, test_rel_path: str) -> int:
        """Execute python3 -m pytest on the test file inside the mutation sandbox."""
        env = os.environ.copy()
        env["PYTHONPATH"] = str(sandbox)
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", test_rel_path, "-q"],
            cwd=str(sandbox),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        return proc.returncode

    def verify_patch_mutations(
        self,
        target_files: list[str],
        reference_patch: str | None,
        test_rel_path: str,
        test_code: str,
        min_kill_rate: float = 0.50,
        max_mutants: int = 3,
    ) -> dict[str, Any]:
        """Inject up to 3 AST mutants into patched files and compute mutant_kill_rate."""
        sandbox = self._create_sandbox(
            reference_patch=reference_patch,
            test_rel_path=test_rel_path,
            test_code=test_code,
        )
        try:
            changed_lines = self._extract_added_lines_by_file(reference_patch)
            mutant_records: list[dict[str, Any]] = []
            remaining = max_mutants

            for rel_path in target_files:
                if remaining <= 0:
                    break
                file_path = sandbox / rel_path
                if not file_path.exists() or file_path.suffix != ".py":
                    continue
                original_src = file_path.read_text(encoding="utf-8")
                preferred = changed_lines.get(rel_path)
                mutants = self.generate_mutants(
                    original_src,
                    preferred_lines=preferred,
                    max_mutants=remaining,
                )
                for desc, mutated_src in mutants:
                    file_path.write_text(mutated_src, encoding="utf-8")
                    exit_code = self._run_pytest_in_sandbox(sandbox, test_rel_path)
                    killed = exit_code != 0
                    mutant_records.append(
                        {
                            "file": rel_path,
                            "mutation": desc,
                            "killed": killed,
                            "exit_code": exit_code,
                        }
                    )
                    file_path.write_text(original_src, encoding="utf-8")
                    remaining -= 1
                    if remaining <= 0:
                        break

            total = len(mutant_records)
            killed_count = sum(1 for m in mutant_records if m["killed"])
            kill_rate = round(killed_count / total, 4) if total > 0 else 0.0
            passed = total > 0 and kill_rate >= min_kill_rate
            return {
                "passed": passed,
                "total_mutants": total,
                "killed_mutants": killed_count,
                "survived_mutants": total - killed_count,
                "mutant_kill_rate": kill_rate,
                "threshold": min_kill_rate,
                "mutants": mutant_records,
            }
        finally:
            shutil.rmtree(sandbox, ignore_errors=True)
