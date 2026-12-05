"""Disposable git worktree isolation and 4-check FAIL_TO_PASS verification guard."""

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
    """Executes 4-check FAIL_TO_PASS verification in /tmp/fb_wt_<id> without mutating main."""

    def __init__(self, repo_root: Path | None = None, base_ref: str = "HEAD") -> None:
        """Initialize GitGuard bound to ``repo_root`` and base ref ``HEAD``."""
        self.repo_root = (repo_root or Path(__file__).resolve().parent.parent).resolve()
        self.base_ref = base_ref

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
        """Sanitize task_id for safe git branch and worktree naming."""
        return re.sub(r"[^a-zA-Z0-9._-]+", "-", task_id).strip("-") or "episode"

    def _create_isolated_worktree(self, task_id: str) -> tuple[str, Path]:
        """Create a disposable git worktree at /tmp/fb_wt_<task_id> on branch task/<task_id>."""
        safe_id = self._sanitize_branch_suffix(task_id)
        branch_name = f"task/{safe_id}"
        wt_dir = Path(tempfile.gettempdir()) / f"fb_wt_{safe_id}"

        self._run_git(["worktree", "prune"])
        if wt_dir.exists():
            self._run_git(["worktree", "remove", "--force", str(wt_dir)])
            shutil.rmtree(wt_dir, ignore_errors=True)
        self._run_git(["branch", "-D", branch_name])

        proc = self._run_git(
            ["worktree", "add", "-b", branch_name, str(wt_dir), self.base_ref]
        )
        if proc.returncode != 0:
            shutil.rmtree(wt_dir, ignore_errors=True)
            raise RuntimeError(f"Failed to create isolated worktree {branch_name}: {proc.stderr}")
        return branch_name, wt_dir

    def rollback_and_cleanup(self, branch_name: str, wt_dir: Path) -> None:
        """Remove disposable worktree, prune git metadata, and delete task branch (never touching main)."""
        if wt_dir.exists():
            self._run_git(["worktree", "remove", "--force", str(wt_dir)])
            shutil.rmtree(wt_dir, ignore_errors=True)
        self._run_git(["worktree", "prune"])
        self._run_git(["branch", "-D", branch_name])

    def _run_pytest(self, wt_dir: Path, targets: list[str] | None = None) -> subprocess.CompletedProcess[str]:
        """Run pytest via python3 -m pytest inside the isolated worktree."""
        env = os.environ.copy()
        env["PYTHONPATH"] = str(wt_dir)
        test_args = targets or ["sample_shop_app/tests"]
        return subprocess.run(
            [sys.executable, "-m", "pytest", *test_args, "-v"],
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
        """Verify that generated test_code fails on the unmodified base commit."""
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

            proc = self._run_pytest(wt_dir, targets=[test_rel_path])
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
        """Run all 4 deterministic checks in a disposable /tmp/fb_wt_<id> worktree."""
        checks = {
            "baseline_before_pass": False,
            "new_test_base_fail": False,
            "new_test_patch_pass": False,
            "baseline_after_pass": False,
        }
        syntax_err = self._validate_python_syntax(test_code, filename=test_rel_path)
        if syntax_err:
            return {
                "verified": False,
                "4_check_verified": False,
                "checks": checks,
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
            baseline_tests = sorted(
                p.relative_to(wt_dir).as_posix()
                for p in (wt_dir / "sample_shop_app" / "tests").glob("test_*.py")
            ) or ["sample_shop_app/tests"]

            # Check 1: baseline_before_pass
            base_before = self._run_pytest(wt_dir, targets=baseline_tests)
            if base_before.returncode != 0:
                return {
                    "verified": False,
                    "4_check_verified": False,
                    "checks": checks,
                    "stage": "BASELINE_BEFORE",
                    "failure_reason": "BaselineBeforeFailed",
                    "base_exit_code": base_before.returncode,
                    "patched_exit_code": None,
                    "output": (base_before.stdout + "\n" + base_before.stderr).strip(),
                    "rolled_back": True,
                    "branch": branch_name,
                }
            checks["baseline_before_pass"] = True

            # Check 2: new_test_base_fail
            test_dest = (wt_dir / test_rel_path).resolve()
            test_dest.parent.mkdir(parents=True, exist_ok=True)
            test_dest.write_text(test_code, encoding="utf-8")

            base_proc = self._run_pytest(wt_dir, targets=[test_rel_path])
            base_output = (base_proc.stdout + "\n" + base_proc.stderr).strip()
            if base_proc.returncode == 0:
                return {
                    "verified": False,
                    "4_check_verified": False,
                    "checks": checks,
                    "stage": "VERIFY_BASE_FAIL",
                    "failure_reason": "TrivialPassOnBase",
                    "base_exit_code": 0,
                    "patched_exit_code": None,
                    "output": "TrivialPassOnBase: generated test passed on unmodified base.\n" + base_output,
                    "rolled_back": True,
                    "branch": branch_name,
                }
            checks["new_test_base_fail"] = True

            # Apply patch & syntax-check
            applied, apply_err = self._apply_patch(
                wt_dir,
                reference_patch=reference_patch,
                file_patches=file_patches,
            )
            if not applied:
                return {
                    "verified": False,
                    "4_check_verified": False,
                    "checks": checks,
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
                    "4_check_verified": False,
                    "checks": checks,
                    "stage": "VERIFY_PATCH_PASS",
                    "failure_reason": "SyntaxError",
                    "base_exit_code": base_proc.returncode,
                    "patched_exit_code": 2,
                    "output": wt_syntax_err,
                    "rolled_back": True,
                    "branch": branch_name,
                }

            # Check 3: new_test_patch_pass
            new_patch_proc = self._run_pytest(wt_dir, targets=[test_rel_path])
            new_patch_out = (new_patch_proc.stdout + "\n" + new_patch_proc.stderr).strip()
            if new_patch_proc.returncode != 0:
                return {
                    "verified": False,
                    "4_check_verified": False,
                    "checks": checks,
                    "stage": "VERIFY_PATCH_PASS",
                    "failure_reason": "PatchTestsFailed",
                    "base_exit_code": base_proc.returncode,
                    "patched_exit_code": new_patch_proc.returncode,
                    "output": new_patch_out,
                    "base_output": base_output,
                    "rolled_back": True,
                    "branch": branch_name,
                }
            checks["new_test_patch_pass"] = True

            # Check 4: baseline_after_pass (zero regression)
            base_after_targets = [t for t in baseline_tests if t != test_rel_path] or baseline_tests
            base_after_proc = self._run_pytest(wt_dir, targets=base_after_targets)
            base_after_out = (base_after_proc.stdout + "\n" + base_after_proc.stderr).strip()
            if base_after_proc.returncode != 0:
                return {
                    "verified": False,
                    "4_check_verified": False,
                    "checks": checks,
                    "stage": "VERIFY_PATCH_PASS",
                    "failure_reason": "BaselineRegressionFailed",
                    "base_exit_code": base_proc.returncode,
                    "patched_exit_code": base_after_proc.returncode,
                    "output": base_after_out,
                    "base_output": base_output,
                    "rolled_back": True,
                    "branch": branch_name,
                }
            checks["baseline_after_pass"] = True

            return {
                "verified": True,
                "4_check_verified": True,
                "checks": checks,
                "stage": "VERIFY_PATCH_PASS",
                "failure_reason": None,
                "base_exit_code": base_proc.returncode,
                "patched_exit_code": 0,
                "output": new_patch_out,
                "base_output": base_output,
                "rolled_back": False,
                "branch": branch_name,
            }
        finally:
            self.rollback_and_cleanup(branch_name, wt_dir)
