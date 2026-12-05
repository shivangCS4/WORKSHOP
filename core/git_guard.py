"""Automated git branch/worktree isolation and zero-rollback safety guard."""

from __future__ import annotations

import ast
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any


class GitGuard:
    """Executes FAIL_TO_PASS verification on isolated task/<id> branches without mutating main."""

    def __init__(self, repo_root: Path | None = None, base_branch: str = "main") -> None:
        """Initialize GitGuard bound to ``repo_root`` and protected ``base_branch``."""
        self.repo_root = (repo_root or Path(__file__).resolve().parent.parent).resolve()
        self.base_branch = base_branch

    def _run_git(self, args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        """Run a git command and capture output."""
        return subprocess.run(
            ["git", *args],
            cwd=str(cwd or self.repo_root),
            capture_output=True,
            text=True,
            check=False,
        )

    def get_head_commit(self) -> str:
        """Return the short commit hash of HEAD."""
        proc = self._run_git(["rev-parse", "--short", "HEAD"])
        return proc.stdout.strip() or "unknown"

    def is_clean(self, path_filter: str = "sample_shop_app") -> bool:
        """Check whether the protected path in the main workspace has no uncommitted changes."""
        proc = self._run_git(["status", "--porcelain", "--", path_filter])
        return proc.stdout.strip() == ""

    @staticmethod
    def _sanitize_branch_suffix(task_id: str) -> str:
        """Sanitize task_id for safe git branch naming."""
        return re.sub(r"[^a-zA-Z0-9._-]+", "-", task_id).strip("-") or "episode"

    def _create_isolated_worktree(self, task_id: str) -> tuple[str, Path]:
        """Create a fresh isolated git worktree on branch task/<task_id> from base_branch."""
        branch_name = f"task/{self._sanitize_branch_suffix(task_id)}"
        self._run_git(["worktree", "prune"])
        self._run_git(["branch", "-D", branch_name])

        wt_dir = Path(tempfile.mkdtemp(prefix="forgebench_wt_"))
        proc = self._run_git(
            ["worktree", "add", "-b", branch_name, str(wt_dir), self.base_branch]
        )
        if proc.returncode != 0:
            shutil.rmtree(wt_dir, ignore_errors=True)
            raise RuntimeError(f"Failed to create isolated worktree {branch_name}: {proc.stderr}")
        return branch_name, wt_dir

    def rollback_and_cleanup(self, branch_name: str, wt_dir: Path) -> None:
        """Execute git reset --hard inside worktree, remove worktree, and delete task branch."""
        if wt_dir.exists():
            self._run_git(["reset", "--hard", "HEAD"], cwd=wt_dir)
            self._run_git(["clean", "-fd"], cwd=wt_dir)
            self._run_git(["worktree", "remove", "--force", str(wt_dir)])
            shutil.rmtree(wt_dir, ignore_errors=True)
        self._run_git(["worktree", "prune"])
        self._run_git(["branch", "-D", branch_name])

    def _run_pytest(self, wt_dir: Path) -> subprocess.CompletedProcess[str]:
        """Run sample_shop_app/tests using python3 -m pytest inside the isolated worktree."""
        env = os.environ.copy()
        env["PYTHONPATH"] = str(wt_dir)
        return subprocess.run(
            [sys.executable, "-m", "pytest", "sample_shop_app/tests", "-v"],
            cwd=str(wt_dir),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    @staticmethod
    def _validate_python_syntax(code: str, filename: str = "<generated>") -> str | None:
        """Return SyntaxError description if Python code fails AST parsing, else None."""
        try:
            ast.parse(code, filename=filename)
            return None
        except SyntaxError as exc:
            return f"SyntaxError in {filename} line {exc.lineno}: {exc.msg}"

    def _validate_worktree_python_files(self, wt_dir: Path) -> str | None:
        """Parse all Python files under sample_shop_app in the worktree to catch syntax errors."""
        target = wt_dir / "sample_shop_app"
        for py_file in sorted(target.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            err = self._validate_python_syntax(
                py_file.read_text(encoding="utf-8"),
                filename=py_file.relative_to(wt_dir).as_posix(),
            )
            if err:
                return err
        return None

    def _apply_patch(
        self,
        wt_dir: Path,
        reference_patch: str | None = None,
        file_patches: dict[str, str] | None = None,
    ) -> tuple[bool, str]:
        """Apply unified git diff and/or direct file replacements in the isolated worktree."""
        if reference_patch and reference_patch.strip():
            proc = subprocess.run(
                ["git", "apply", "--whitespace=nowarn", "-"],
                input=reference_patch,
                cwd=str(wt_dir),
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                return False, f"PatchApplyError: {proc.stderr.strip()}"

        if file_patches:
            for rel_path, content in file_patches.items():
                dest = (wt_dir / rel_path).resolve()
                if not str(dest).startswith(str(wt_dir.resolve())):
                    return False, f"PatchApplyError: unsafe path {rel_path}"
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(content, encoding="utf-8")

        return True, ""

    def verify_base_fail(
        self,
        task_id: str,
        test_rel_path: str,
        test_code: str,
    ) -> dict[str, Any]:
        """Verify that generated test_code fails on the unmodified base branch."""
        syntax_err = self._validate_python_syntax(test_code, filename=test_rel_path)
        if syntax_err:
            return {
                "base_failed": False,
                "exit_code": 2,
                "output": syntax_err,
                "branch": f"task/{self._sanitize_branch_suffix(task_id)}",
                "rolled_back": True,
            }

        branch_name, wt_dir = self._create_isolated_worktree(task_id)
        try:
            test_dest = (wt_dir / test_rel_path).resolve()
            test_dest.parent.mkdir(parents=True, exist_ok=True)
            test_dest.write_text(test_code, encoding="utf-8")

            proc = self._run_pytest(wt_dir)
            output = (proc.stdout + "\n" + proc.stderr).strip()
            return {
                "base_failed": proc.returncode != 0,
                "exit_code": proc.returncode,
                "output": output,
                "branch": branch_name,
                "rolled_back": True,
            }
        finally:
            self.rollback_and_cleanup(branch_name, wt_dir)

    def verify_fail_to_pass(
        self,
        task_id: str,
        test_rel_path: str,
        test_code: str,
        reference_patch: str | None = None,
        file_patches: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Run full FAIL_TO_PASS verification on an isolated branch and clean up."""
        syntax_err = self._validate_python_syntax(test_code, filename=test_rel_path)
        if syntax_err:
            return {
                "verified": False,
                "stage": "GEN_TEST",
                "failure_reason": "SyntaxError",
                "base_exit_code": 2,
                "patched_exit_code": None,
                "output": syntax_err,
                "rolled_back": True,
                "branch": f"task/{self._sanitize_branch_suffix(task_id)}",
            }

        branch_name, wt_dir = self._create_isolated_worktree(task_id)
        try:
            test_dest = (wt_dir / test_rel_path).resolve()
            test_dest.parent.mkdir(parents=True, exist_ok=True)
            test_dest.write_text(test_code, encoding="utf-8")

            base_proc = self._run_pytest(wt_dir)
            base_output = (base_proc.stdout + "\n" + base_proc.stderr).strip()
            if base_proc.returncode == 0:
                return {
                    "verified": False,
                    "stage": "VERIFY_BASE_FAIL",
                    "failure_reason": "TrivialPassOnBase",
                    "base_exit_code": 0,
                    "patched_exit_code": None,
                    "output": "TrivialPassOnBase: generated test passed on unmodified main.\n" + base_output,
                    "rolled_back": True,
                    "branch": branch_name,
                }

            applied, apply_err = self._apply_patch(
                wt_dir,
                reference_patch=reference_patch,
                file_patches=file_patches,
            )
            if not applied:
                return {
                    "verified": False,
                    "stage": "GEN_PATCH",
                    "failure_reason": "PatchApplyError",
                    "base_exit_code": base_proc.returncode,
                    "patched_exit_code": 1,
                    "output": apply_err,
                    "rolled_back": True,
                    "branch": branch_name,
                }

            wt_syntax_err = self._validate_worktree_python_files(wt_dir)
            if wt_syntax_err:
                return {
                    "verified": False,
                    "stage": "VERIFY_PATCH_PASS",
                    "failure_reason": "SyntaxError",
                    "base_exit_code": base_proc.returncode,
                    "patched_exit_code": 2,
                    "output": wt_syntax_err,
                    "rolled_back": True,
                    "branch": branch_name,
                }

            patch_proc = self._run_pytest(wt_dir)
            patch_output = (patch_proc.stdout + "\n" + patch_proc.stderr).strip()
            verified = patch_proc.returncode == 0
            return {
                "verified": verified,
                "stage": "VERIFY_PATCH_PASS",
                "failure_reason": None if verified else "PatchTestsFailed",
                "base_exit_code": base_proc.returncode,
                "patched_exit_code": patch_proc.returncode,
                "output": patch_output,
                "base_output": base_output,
                "rolled_back": not verified,
                "branch": branch_name,
            }
        finally:
            self.rollback_and_cleanup(branch_name, wt_dir)
