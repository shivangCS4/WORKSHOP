"""Dual verification engine (Bug-Proof Gate + AST Mutation Guard) for FORGEBENCH M2."""

from __future__ import annotations

import ast
from collections.abc import Iterator
from contextlib import contextmanager
import copy
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from typing import Any, Literal

from pydantic import BaseModel, Field

from core.repo_ingestor import (
    DEFAULT_INGEST_ROOT,
    MAX_SNIPPET_BYTES,
    _safe_rmtree,
    _validate_snippet_filename,
    cleanup_stale_workspaces,
    ingest_code_snippet,
    ingest_github_repo,
)

COMPARE_FLIPS: dict[type[ast.cmpop], type[ast.cmpop]] = {
    ast.Lt: ast.LtE,
    ast.LtE: ast.Lt,
    ast.Gt: ast.GtE,
    ast.GtE: ast.Gt,
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.Is: ast.IsNot,
    ast.IsNot: ast.Is,
}

ARITH_FLIPS: dict[type[ast.operator], type[ast.operator]] = {
    ast.Add: ast.Sub,
    ast.Sub: ast.Add,
    ast.Mult: ast.Div,
    ast.Div: ast.Mult,
    ast.FloorDiv: ast.Mult,
    ast.Mod: ast.Add,
}


class SurvivingMutant(BaseModel):
    """Details of an AST mutant that survived the verification test suite."""

    file: str
    line: int
    mutation: str
    exit_code: int


class VerificationComponentReport(BaseModel):
    """Compact component-level verification report supporting targeted retries."""

    stage: Literal["bug_proof", "post_patch", "mutation_test", "complete"]
    status: Literal["PASS", "FAIL"]
    bug_reproduced: bool
    post_patch_pass: bool
    mutation_kill_rate: float = 0.0
    surviving_mutants: list[SurvivingMutant] = Field(default_factory=list)
    duration_ms: float
    cleanup_ok: bool
    total_mutants: int = 0
    killed_mutants: int = 0
    min_kill_rate: float = 0.50
    source_type: Literal["snippet", "github"]
    target_files: list[str] = Field(default_factory=list)
    error_code: str | None = None
    message: str = ""


class VerifyExternalRequest(BaseModel):
    """Request schema for POST /api/v1/verify-external."""

    repo_url: str | None = Field(
        default=None,
        description="Public GitHub HTTPS URL (mutually exclusive with `code`).",
    )
    filename: str = Field(
        default="snippet.py",
        description="Target filename when verifying inline `code`.",
    )
    code: str | None = Field(
        default=None,
        description="Inline unpatched Python module code (mutually exclusive with `repo_url`).",
    )
    test_filename: str = Field(
        default="test_verify.py",
        description="Isolated pytest filename written inside the verification workspace.",
    )
    test_code: str = Field(
        ...,
        min_length=1,
        description="Pytest reproducer suite that must FAIL before patch and PASS after patch.",
    )
    patch_diff: str | None = Field(
        default=None,
        description="Unified git diff patch to apply in the isolated workspace.",
    )
    patched_code: str | None = Field(
        default=None,
        description="Optional full patched replacement for `filename` (inline snippet flow).",
    )
    patched_files: dict[str, str] | None = Field(
        default=None,
        description="Optional mapping of relative file paths to full patched Python contents.",
    )
    target_files: list[str] | None = Field(
        default=None,
        description="Optional list of relative .py files to subject to AST mutation testing.",
    )
    min_kill_rate: float = Field(default=0.50, ge=0.0, le=1.0)
    max_mutants: int = Field(default=10, ge=1, le=50)
    timeout_seconds: int = Field(default=15, ge=1, le=120)
    clone_timeout_seconds: int = Field(default=20, ge=1, le=60)


class _DualSingleMutator(ast.NodeTransformer):
    """Deterministic AST transformer supporting boundary, boolean, and arithmetic flips."""

    def __init__(self, target_index: int, mutant_kind: str) -> None:
        self.target_index = target_index
        self.mutant_kind = mutant_kind
        self.seen = 0
        self.applied_line = 0
        self.applied_desc = ""

    def _match(self) -> bool:
        matched = self.seen == self.target_index
        self.seen += 1
        return matched

    def visit_Compare(self, node: ast.Compare) -> ast.AST:  # noqa: N802
        self.generic_visit(node)
        if self.mutant_kind == "boundary" and node.ops:
            op = node.ops[0]
            flip = COMPARE_FLIPS.get(type(op))
            if flip is not None and self._match():
                new_node = copy.deepcopy(node)
                new_node.ops[0] = flip()
                self.applied_line = getattr(node, "lineno", 0)
                self.applied_desc = (
                    f"L{self.applied_line}: boundary {type(op).__name__} -> {flip.__name__}"
                )
                return new_node
        return node

    def visit_BoolOp(self, node: ast.BoolOp) -> ast.AST:  # noqa: N802
        self.generic_visit(node)
        if self.mutant_kind == "bool_op":
            flip: type[ast.boolop] | None = None
            if isinstance(node.op, ast.And):
                flip = ast.Or
            elif isinstance(node.op, ast.Or):
                flip = ast.And
            if flip is not None and self._match():
                new_node = copy.deepcopy(node)
                new_node.op = flip()
                self.applied_line = getattr(node, "lineno", 0)
                self.applied_desc = (
                    f"L{self.applied_line}: boolean {type(node.op).__name__} -> {flip.__name__}"
                )
                return new_node
        return node

    def visit_Constant(self, node: ast.Constant) -> ast.AST:  # noqa: N802
        if self.mutant_kind == "bool_const" and type(node.value) is bool and self._match():
            flipped = not node.value
            self.applied_line = getattr(node, "lineno", 0)
            self.applied_desc = f"L{self.applied_line}: boolean {node.value} -> {flipped}"
            return ast.copy_location(ast.Constant(value=flipped), node)
        return node

    def visit_BinOp(self, node: ast.BinOp) -> ast.AST:  # noqa: N802
        self.generic_visit(node)
        if self.mutant_kind == "arith":
            flip = ARITH_FLIPS.get(type(node.op))
            if flip is not None and self._match():
                new_node = copy.deepcopy(node)
                new_node.op = flip()
                self.applied_line = getattr(node, "lineno", 0)
                self.applied_desc = (
                    f"L{self.applied_line}: arithmetic {type(node.op).__name__} -> {flip.__name__}"
                )
                return new_node
        return node


def generate_verification_mutants(
    source_code: str,
    preferred_lines: set[int] | None = None,
    max_mutants: int = 10,
) -> list[tuple[int, str, str]]:
    """Generate deterministic `(line, description, mutated_source)` triples for a module."""
    tree = ast.parse(source_code)
    candidates: list[tuple[int, int, str, str]] = []
    seen_sources = {source_code}

    def _matches_bool_const(node: ast.AST) -> bool:
        return isinstance(node, ast.Constant) and type(node.value) is bool

    specs: tuple[tuple[str, Any], ...] = (
        ("boundary", lambda n: isinstance(n, ast.Compare)),
        ("bool_op", lambda n: isinstance(n, ast.BoolOp)),
        ("bool_const", _matches_bool_const),
        ("arith", lambda n: isinstance(n, ast.BinOp)),
    )

    for kind, predicate in specs:
        total = sum(1 for node in ast.walk(tree) if predicate(node))
        for idx in range(total):
            mutator = _DualSingleMutator(target_index=idx, mutant_kind=kind)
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
            lineno = mutator.applied_line
            priority = 0 if (preferred_lines and lineno in preferred_lines) else 1
            candidates.append((priority, lineno, mutator.applied_desc, mutated_src))

    candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    return [(lineno, desc, src) for _, lineno, desc, src in candidates[:max_mutants]]


def _resolve_safe_workspace_path(ws_root: Path, rel_path: str) -> Path:
    """Resolve ``rel_path`` safely inside ``ws_root``, blocking traversal or symlink escapes."""
    if not rel_path or "\x00" in rel_path:
        raise ValueError("Empty or null-byte relative path is not allowed.")
    candidate = Path(rel_path)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ValueError(f"Unsafe path rejected (traversal/absolute): '{rel_path}'")
    if ".git" in candidate.parts:
        raise ValueError(f"Protected path rejected: '{rel_path}'")

    ws_resolved = ws_root.resolve()
    full_path = ws_root / candidate
    resolved = full_path.resolve()
    if not resolved.is_relative_to(ws_resolved):
        raise ValueError(f"Path resolves outside isolated workspace: '{rel_path}'")
    return full_path


def _validate_python_code(code: str, label: str) -> None:
    """Ensure Python code is non-empty, <= 200 KB, and syntactically valid AST."""
    if not isinstance(code, str) or not code.strip():
        raise ValueError(f"{label} must not be empty.")
    if len(code.encode("utf-8")) > MAX_SNIPPET_BYTES:
        raise ValueError(f"{label} exceeds maximum size of 200 KB ({MAX_SNIPPET_BYTES} bytes).")
    try:
        ast.parse(code, filename=label)
    except SyntaxError as exc:
        raise ValueError(f"SyntaxError in {label} at line {exc.lineno}: {exc.msg}") from exc


def _extract_diff_metadata(patch_diff: str) -> tuple[list[str], dict[str, set[int]]]:
    """Validate unified diff paths and extract modified `.py` files + added line numbers."""
    files: list[str] = []
    added_lines: dict[str, set[int]] = {}
    current_file: str | None = None
    new_lineno = 0

    for line in patch_diff.splitlines():
        if line.startswith("--- ") or line.startswith("+++ "):
            raw_target = line[4:].strip().split("\t")[0]
            if raw_target == "/dev/null":
                continue
            rel = raw_target[2:] if raw_target.startswith(("a/", "b/")) else raw_target
            if Path(rel).is_absolute() or ".." in Path(rel).parts or ".git" in Path(rel).parts:
                raise ValueError(f"Unsafe diff path rejected: '{raw_target}'")
            if line.startswith("+++ "):
                current_file = rel
                if rel not in files:
                    files.append(rel)
                added_lines.setdefault(rel, set())
        elif line.startswith("@@ "):
            match = re.search(r"\+(\d+)", line)
            new_lineno = int(match.group(1)) if match else 1
        elif current_file is not None:
            if line.startswith("+") and not line.startswith("+++"):
                added_lines[current_file].add(new_lineno)
                new_lineno += 1
            elif line.startswith("-") and not line.startswith("---"):
                continue
            else:
                new_lineno += 1

    if not files:
        raise ValueError("Unified patch_diff does not reference any valid target files.")
    return files, added_lines


def _apply_workspace_changes(
    ws_dir: Path,
    filename: str,
    patch_diff: str | None,
    patched_code: str | None,
    patched_files: dict[str, str] | None,
) -> tuple[list[str], dict[str, set[int]]]:
    """Apply diff and/or direct file replacements in ``ws_dir``; return modified `.py` paths + lines."""
    modified: list[str] = []
    preferred_lines: dict[str, set[int]] = {}

    if patch_diff is not None and patch_diff.strip():
        diff_files, diff_lines = _extract_diff_metadata(patch_diff)
        for rel in diff_files:
            _resolve_safe_workspace_path(ws_dir, rel)
        proc = subprocess.run(
            ["git", "apply", "--whitespace=nowarn", "-"],
            input=patch_diff,
            cwd=str(ws_dir),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode != 0:
            detail = proc.stderr.strip() or proc.stdout.strip() or "git apply failed"
            raise ValueError(f"Failed to apply unified patch_diff: {detail}")
        for rel in diff_files:
            if rel.endswith(".py") and rel not in modified:
                modified.append(rel)
        preferred_lines.update(diff_lines)

    direct_map: dict[str, str] = {}
    if patched_code is not None:
        direct_map[filename] = patched_code
    if patched_files:
        direct_map.update(patched_files)

    for rel, content in direct_map.items():
        _validate_python_code(content, label=rel)
        dest = _resolve_safe_workspace_path(ws_dir, rel)
        before_lines = (
            dest.read_text(encoding="utf-8").splitlines() if dest.exists() else []
        )
        after_lines = content.splitlines()
        changed_set = {
            idx + 1
            for idx, line in enumerate(after_lines)
            if idx >= len(before_lines) or before_lines[idx] != line
        }
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        if rel.endswith(".py") and rel not in modified:
            modified.append(rel)
        if changed_set:
            preferred_lines.setdefault(rel, set()).update(changed_set)

    # Verify AST syntax on all modified Python files inside workspace
    for rel in modified:
        target = _resolve_safe_workspace_path(ws_dir, rel)
        if target.exists():
            _validate_python_code(target.read_text(encoding="utf-8"), label=rel)

    return modified, preferred_lines


def _build_pythonpath(ws_dir: Path) -> str:
    """Build PYTHONPATH including workspace root and src/ layout when present."""
    paths = [str(ws_dir)]
    src_dir = ws_dir / "src"
    if src_dir.is_dir() and not src_dir.is_symlink():
        paths.insert(0, str(src_dir))
    return os.pathsep.join(paths)


def _run_pytest(
    ws_dir: Path,
    test_rel_path: str,
    timeout_seconds: int = 15,
) -> subprocess.CompletedProcess[str]:
    """Execute pytest inside ``ws_dir`` with strict timeout and isolated environment."""
    env = os.environ.copy()
    env["PYTHONPATH"] = _build_pythonpath(ws_dir)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        return subprocess.run(
            [sys.executable, "-m", "pytest", test_rel_path, "-q", "--tb=short"],
            cwd=str(ws_dir),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(
            f"pytest execution timed out after {timeout_seconds}s on {test_rel_path}"
        ) from exc


@contextmanager
def _isolated_verification_workspace(
    repo_url: str | None,
    code: str | None,
    filename: str,
    base_dir: Path | str | None,
    clone_timeout_seconds: int,
) -> Iterator[dict[str, Any]]:
    """Context manager guaranteeing isolated workspace creation and teardown on any exit."""
    root = Path(base_dir) if base_dir is not None else DEFAULT_INGEST_ROOT
    cleanup_stale_workspaces(base_dir=root)

    if repo_url:
        ingestion = ingest_github_repo(
            repo_url=repo_url,
            base_dir=root,
            timeout_seconds=clone_timeout_seconds,
        )
    elif code is not None:
        ingestion = ingest_code_snippet(
            code=code,
            filename=filename,
            base_dir=root,
        )
    else:
        raise ValueError("Provide either `repo_url` or inline `code`.")

    ws_path = Path(ingestion.workspace_path)
    state: dict[str, Any] = {
        "ingestion": ingestion,
        "ws_dir": ws_path,
        "cleanup_ok": False,
    }
    try:
        yield state
    finally:
        _safe_rmtree(ws_path)
        state["cleanup_ok"] = not ws_path.exists()


def verify_external_submission(
    request: VerifyExternalRequest,
    base_dir: Path | str | None = None,
) -> VerificationComponentReport:
    """Execute M2 Dual Verification (Bug-Proof Gate + AST Mutation Guard) in isolation."""
    started = time.perf_counter()

    has_repo = bool(request.repo_url and request.repo_url.strip())
    has_code = request.code is not None
    if has_repo == has_code:
        raise ValueError("Provide exactly one source: either `repo_url` or inline `code`.")

    has_patch = any(
        [
            bool(request.patch_diff and request.patch_diff.strip()),
            request.patched_code is not None,
            bool(request.patched_files),
        ]
    )
    if not has_patch:
        raise ValueError(
            "Provide a fix patch via `patch_diff`, `patched_code`, or `patched_files`."
        )

    safe_test_name = _validate_snippet_filename(request.test_filename)
    safe_code_name = _validate_snippet_filename(request.filename)
    if not has_repo and safe_test_name == safe_code_name:
        raise ValueError("`test_filename` must differ from `filename`.")
    _validate_python_code(request.test_code, label=safe_test_name)

    source_type: Literal["snippet", "github"] = "github" if has_repo else "snippet"
    report_kwargs: dict[str, Any] = {}
    ctx_state: dict[str, Any] | None = None

    with _isolated_verification_workspace(
        repo_url=request.repo_url.strip() if has_repo and request.repo_url else None,
        code=request.code,
        filename=safe_code_name,
        base_dir=base_dir,
        clone_timeout_seconds=request.clone_timeout_seconds,
    ) as state:
        ctx_state = state
        ws_dir: Path = state["ws_dir"]
        ingestion = state["ingestion"]

        test_dest = _resolve_safe_workspace_path(ws_dir, safe_test_name)
        test_dest.write_text(request.test_code, encoding="utf-8")

        # Stage 1a: Bug-Proof Gate (test MUST fail on unmodified base)
        base_proc = _run_pytest(ws_dir, safe_test_name, timeout_seconds=request.timeout_seconds)
        bug_reproduced = base_proc.returncode != 0
        if not bug_reproduced:
            report_kwargs = {
                "stage": "bug_proof",
                "status": "FAIL",
                "bug_reproduced": False,
                "post_patch_pass": False,
                "mutation_kill_rate": 0.0,
                "surviving_mutants": [],
                "min_kill_rate": request.min_kill_rate,
                "source_type": source_type,
                "target_files": request.target_files or ingestion.runnable_files[:1],
                "error_code": "BUG_NOT_REPRODUCED",
                "message": "Bug-Proof Gate failed: reproducer test passed on unmodified base code.",
            }
        else:
            # Stage 1b: Apply patch & verify test passes
            modified_files, preferred_lines = _apply_workspace_changes(
                ws_dir=ws_dir,
                filename=safe_code_name,
                patch_diff=request.patch_diff,
                patched_code=request.patched_code,
                patched_files=request.patched_files,
            )
            post_proc = _run_pytest(
                ws_dir,
                safe_test_name,
                timeout_seconds=request.timeout_seconds,
            )
            post_patch_pass = post_proc.returncode == 0

            effective_targets = (
                list(request.target_files)
                if request.target_files
                else (
                    [f for f in modified_files if f != safe_test_name]
                    or [f for f in ingestion.runnable_files if f != safe_test_name][:1]
                )
            )
            for rel in effective_targets:
                _resolve_safe_workspace_path(ws_dir, rel)

            if not post_patch_pass:
                tail = (post_proc.stdout or post_proc.stderr).strip().splitlines()[-8:]
                report_kwargs = {
                    "stage": "post_patch",
                    "status": "FAIL",
                    "bug_reproduced": True,
                    "post_patch_pass": False,
                    "mutation_kill_rate": 0.0,
                    "surviving_mutants": [],
                    "min_kill_rate": request.min_kill_rate,
                    "source_type": source_type,
                    "target_files": effective_targets,
                    "error_code": "POST_PATCH_TEST_FAILED",
                    "message": "Post-patch verification failed: " + " | ".join(tail),
                }
            else:
                # Stage 2: Deterministic AST Mutation Guard
                total_mutants = 0
                killed_mutants = 0
                surviving: list[SurvivingMutant] = []
                remaining = request.max_mutants

                for rel in effective_targets:
                    if remaining <= 0:
                        break
                    file_path = _resolve_safe_workspace_path(ws_dir, rel)
                    if not file_path.is_file() or file_path.suffix != ".py":
                        continue
                    original_src = file_path.read_text(encoding="utf-8")
                    mutants = generate_verification_mutants(
                        original_src,
                        preferred_lines=preferred_lines.get(rel),
                        max_mutants=remaining,
                    )
                    for lineno, desc, mutated_src in mutants:
                        try:
                            file_path.write_text(mutated_src, encoding="utf-8")
                            mut_proc = _run_pytest(
                                ws_dir,
                                safe_test_name,
                                timeout_seconds=request.timeout_seconds,
                            )
                        finally:
                            file_path.write_text(original_src, encoding="utf-8")

                        total_mutants += 1
                        remaining -= 1
                        if mut_proc.returncode != 0:
                            killed_mutants += 1
                        else:
                            surviving.append(
                                SurvivingMutant(
                                    file=rel,
                                    line=lineno,
                                    mutation=desc,
                                    exit_code=mut_proc.returncode,
                                )
                            )
                        if remaining <= 0:
                            break

                kill_rate = round(killed_mutants / total_mutants, 4) if total_mutants > 0 else 0.0
                if total_mutants == 0:
                    status: Literal["PASS", "FAIL"] = "FAIL"
                    stage: Literal["bug_proof", "post_patch", "mutation_test", "complete"] = "mutation_test"
                    err_code: str | None = "NO_MUTANTS_GENERATED"
                    msg = "No eligible AST mutation sites found in target files."
                elif kill_rate < request.min_kill_rate:
                    status = "FAIL"
                    stage = "mutation_test"
                    err_code = "WEAK_TEST_MUTATION_SURVIVED"
                    msg = (
                        f"Mutation kill rate {kill_rate:.2%} is below threshold "
                        f"{request.min_kill_rate:.2%}."
                    )
                else:
                    status = "PASS"
                    stage = "complete"
                    err_code = None
                    msg = (
                        f"Bug reproduced, fix verified, and {killed_mutants}/{total_mutants} "
                        f"AST mutants killed ({kill_rate:.2%})."
                    )

                report_kwargs = {
                    "stage": stage,
                    "status": status,
                    "bug_reproduced": True,
                    "post_patch_pass": True,
                    "mutation_kill_rate": kill_rate,
                    "surviving_mutants": surviving,
                    "total_mutants": total_mutants,
                    "killed_mutants": killed_mutants,
                    "min_kill_rate": request.min_kill_rate,
                    "source_type": source_type,
                    "target_files": effective_targets,
                    "error_code": err_code,
                    "message": msg,
                }

    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
    cleanup_ok = bool(ctx_state and ctx_state.get("cleanup_ok", False))
    return VerificationComponentReport(
        **report_kwargs,
        duration_ms=elapsed_ms,
        cleanup_ok=cleanup_ok,
    )
