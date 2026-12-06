"""Safe external repository and Python snippet ingestor for FORGEBENCH M1."""

from __future__ import annotations

import ast
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Literal
import uuid

from pydantic import BaseModel, Field

DEFAULT_INGEST_ROOT = Path(tempfile.gettempdir()) / "fb_ingest"
DEFAULT_TTL_SECONDS = 1800
MAX_SNIPPET_BYTES = 200 * 1024
MAX_WORKSPACE_BYTES_NO_GIT = 15 * 1024 * 1024
MAX_WORKSPACE_BYTES_TOTAL = 25 * 1024 * 1024
MAX_PYTHON_FILES = 60

SNIPPET_FILENAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\.py\Z")
GITHUB_URL_RE = re.compile(
    r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?\Z"
)
STDLIB_MODULES: frozenset[str] = frozenset(sys.stdlib_module_names) | {"__future__"}
IGNORED_DIR_NAMES: frozenset[str] = frozenset({".git", "__pycache__"})


class IngestionResult(BaseModel):
    """Structured JSON-serializable result returned by workspace ingestion and analysis."""

    workspace_id: str
    source_type: Literal["snippet", "github"]
    workspace_path: str
    runnable_files: list[str] = Field(default_factory=list)
    skipped_files: list[dict[str, Any]] = Field(default_factory=list)
    ast_summary: list[dict[str, Any]] = Field(default_factory=list)
    detected_dependencies: dict[str, list[str]] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    cleaned_stale_count: int = 0


def _safe_rmtree(path: Path) -> None:
    """Remove a directory tree, clearing read-only bits when needed."""
    if not path.exists() and not path.is_symlink():
        return

    def _on_error(func: Any, target: str, _exc: Any) -> None:
        os.chmod(target, 0o700)
        func(target)

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_on_error)
    else:
        shutil.rmtree(path, onerror=_on_error)


def cleanup_stale_workspaces(
    base_dir: Path | str | None = None,
    max_age_seconds: int = DEFAULT_TTL_SECONDS,
) -> int:
    """Safely remove ``ws_*`` workspaces inside ``base_dir`` older than ``max_age_seconds``."""
    root = Path(base_dir) if base_dir is not None else DEFAULT_INGEST_ROOT
    if not root.exists() or not root.is_dir():
        return 0

    now = time.time()
    removed = 0
    for entry in root.iterdir():
        if not entry.name.startswith("ws_"):
            continue
        if entry.is_symlink() or not entry.is_dir():
            continue
        try:
            age_seconds = now - entry.stat().st_mtime
            if age_seconds >= max_age_seconds:
                _safe_rmtree(entry)
                if not entry.exists():
                    removed += 1
        except OSError:
            continue
    return removed


def _validate_snippet_filename(filename: str) -> str:
    """Validate snippet filename against a strict Python identifier + .py allowlist."""
    if not isinstance(filename, str) or "\x00" in filename or not SNIPPET_FILENAME_RE.match(filename):
        raise ValueError(
            "Invalid snippet filename. Must match ^[A-Za-z_][A-Za-z0-9_]*\\.py$ without paths or null bytes."
        )
    return filename


def _validate_github_url(repo_url: str) -> str:
    """Validate public GitHub HTTPS repository URL and reject unsafe schemes or flags."""
    if not isinstance(repo_url, str) or "\x00" in repo_url:
        raise ValueError("Invalid GitHub repository URL.")
    match = GITHUB_URL_RE.match(repo_url)
    if not match:
        raise ValueError(
            "Invalid GitHub URL. Only https://github.com/<owner>/<repo>[.git] is allowed."
        )
    owner, repo = match.group(1), match.group(2)
    if owner in {".", ".."} or repo in {".", "..", ""}:
        raise ValueError("Invalid GitHub owner or repository name.")
    return repo_url


def _run_git(args: list[str], cwd: Path | None = None, timeout: int = 15) -> subprocess.CompletedProcess[str]:
    """Execute a git subprocess with interactive prompts disabled."""
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd is not None else None,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _init_git_repo(ws_dir: Path, filename: str, commit_message: str) -> None:
    """Initialize a local git repository and create the initial baseline commit."""
    commands = [
        ["init"],
        ["config", "user.name", "ForgeBench Ingestor"],
        ["config", "user.email", "ingestor@forgebench.local"],
        ["add", "--", filename],
        ["commit", "-m", commit_message],
    ]
    for cmd in commands:
        proc = _run_git(cmd, cwd=ws_dir)
        if proc.returncode != 0:
            raise RuntimeError(f"Git initialization failed ({' '.join(cmd)}): {proc.stderr.strip()}")


def _clone_repository(repo_url: str, target_dir: Path, timeout_seconds: int = 15) -> None:
    """Shallow-clone a repository safely without recursion or terminal prompts."""
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        proc = subprocess.run(
            [
                "git",
                "clone",
                "--depth",
                "1",
                "--single-branch",
                "--no-recurse-submodules",
                "--",
                repo_url,
                str(target_dir),
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(f"git clone timed out after {timeout_seconds}s") from exc

    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or "unknown git clone error"
        raise ValueError(f"Failed to clone repository: {detail}")


def _check_workspace_size(ws_dir: Path) -> None:
    """Enforce hard disk-size caps (<=15 MB working tree excluding .git, <=25 MB total)."""
    no_git_bytes = 0
    total_bytes = 0

    for dirpath, dirnames, filenames in os.walk(ws_dir, followlinks=False):
        rel_parts = Path(dirpath).relative_to(ws_dir).parts
        in_git = ".git" in rel_parts
        for name in [*dirnames, *filenames]:
            entry_path = Path(dirpath) / name
            try:
                size = entry_path.lstat().st_size
            except OSError:
                continue
            total_bytes += size
            if not in_git and name != ".git":
                no_git_bytes += size

    if no_git_bytes > MAX_WORKSPACE_BYTES_NO_GIT:
        mb = no_git_bytes / (1024 * 1024)
        raise ValueError(
            f"Workspace size excluding .git ({mb:.2f} MB) exceeds the 15 MB cap. "
            "Please paste a single file or ingest a smaller repository."
        )
    if total_bytes > MAX_WORKSPACE_BYTES_TOTAL:
        mb = total_bytes / (1024 * 1024)
        raise ValueError(
            f"Total cloned repository size ({mb:.2f} MB) exceeds the 25 MB cap. "
            "Please paste a single file or ingest a smaller repository."
        )


def _discover_local_modules(ws_root: Path, ws_resolved: Path) -> set[str]:
    """Collect top-level local module/package names from workspace root and src/ layout."""
    local_modules: set[str] = set()
    search_roots = [ws_root]
    for sub in ("src", "tests"):
        sub_dir = ws_root / sub
        if sub_dir.is_dir() and not sub_dir.is_symlink() and sub_dir.resolve().is_relative_to(ws_resolved):
            search_roots.append(sub_dir)

    for base in search_roots:
        for entry in base.iterdir():
            if entry.name in IGNORED_DIR_NAMES or entry.is_symlink():
                continue
            if entry.is_file() and entry.suffix == ".py":
                local_modules.add(entry.stem)
            elif entry.is_dir() and (
                (entry / "__init__.py").is_file() or any(entry.glob("*.py"))
            ):
                local_modules.add(entry.name)
    return local_modules


def _count_args(args: ast.arguments) -> int:
    """Count declared positional and keyword-only arguments of a function AST node."""
    return len(args.posonlyargs) + len(args.args) + len(args.kwonlyargs)


def _extract_ast_summary(tree: ast.Module, rel_path: str) -> dict[str, Any]:
    """Extract compact top-level class and function metadata from a parsed module."""
    classes: list[dict[str, Any]] = []
    functions: list[dict[str, Any]] = []

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = [
                {
                    "name": item.name,
                    "line_start": item.lineno,
                    "line_end": item.end_lineno or item.lineno,
                    "arg_count": _count_args(item.args),
                }
                for item in node.body
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            classes.append(
                {
                    "name": node.name,
                    "line_start": node.lineno,
                    "line_end": node.end_lineno or node.lineno,
                    "methods": methods,
                }
            )
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(
                {
                    "name": node.name,
                    "line_start": node.lineno,
                    "line_end": node.end_lineno or node.lineno,
                    "arg_count": _count_args(node.args),
                    "is_async": isinstance(node, ast.AsyncFunctionDef),
                }
            )

    return {
        "file": rel_path,
        "classes": classes,
        "functions": functions,
    }


def _is_installed_module(module_name: str) -> bool:
    """Check whether a top-level module is importable in the current Python runtime."""
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ImportError, ValueError):
        return False


def _extract_imports(tree: ast.Module) -> tuple[list[str], list[str]]:
    """Return sorted absolute top-level imports and relative local import labels."""
    absolute_mods: set[str] = set()
    relative_mods: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top:
                    absolute_mods.add(top)
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                label = f"{'.' * node.level}{node.module or ''}"
                relative_mods.add(label)
            elif node.module:
                top = node.module.split(".")[0]
                if top:
                    absolute_mods.add(top)

    return sorted(absolute_mods), sorted(relative_mods)


def analyze_workspace(
    workspace_dir: Path | str,
    source_type: Literal["snippet", "github"] = "github",
    workspace_id: str | None = None,
    cleaned_stale_count: int = 0,
) -> IngestionResult:
    """Scan Python files in ``workspace_dir``, build AST summary, and classify dependencies."""
    ws_root = Path(workspace_dir)
    if not ws_root.is_dir():
        raise ValueError(f"Workspace directory does not exist: {ws_root}")

    ws_resolved = ws_root.resolve()
    py_files: list[Path] = []

    for dirpath, dirnames, filenames in os.walk(ws_root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_DIR_NAMES)
        for fname in sorted(filenames):
            if not fname.endswith(".py"):
                continue
            file_path = Path(dirpath) / fname
            resolved_file = file_path.resolve()
            if not resolved_file.is_relative_to(ws_resolved):
                rel_bad = file_path.relative_to(ws_root).as_posix()
                raise ValueError(
                    f"Symlink escape detected: '{rel_bad}' resolves outside workspace root."
                )
            py_files.append(file_path)

    py_files.sort()
    if len(py_files) > MAX_PYTHON_FILES:
        raise ValueError(
            f"Workspace contains {len(py_files)} Python files, exceeding the {MAX_PYTHON_FILES}-file cap. "
            "Please paste a single file or ingest a smaller repository."
        )

    local_modules = _discover_local_modules(ws_root, ws_resolved)
    runnable_files: list[str] = []
    skipped_files: list[dict[str, Any]] = []
    ast_summary: list[dict[str, Any]] = []
    warnings: list[str] = []

    deps: dict[str, set[str]] = {
        "stdlib": set(),
        "local_module": set(),
        "installed_runtime": set(),
        "missing_third_party": set(),
    }

    for py_file in py_files:
        rel_path = py_file.relative_to(ws_root).as_posix()
        try:
            source = py_file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            skipped_files.append(
                {
                    "file": rel_path,
                    "reason": f"Unreadable file: {exc}",
                    "missing_imports": [],
                }
            )
            continue

        try:
            tree = ast.parse(source, filename=rel_path)
        except SyntaxError as exc:
            skipped_files.append(
                {
                    "file": rel_path,
                    "reason": f"SyntaxError at line {exc.lineno}: {exc.msg}",
                    "missing_imports": [],
                }
            )
            continue

        ast_summary.append(_extract_ast_summary(tree, rel_path))
        abs_imports, rel_imports = _extract_imports(tree)
        for rel_mod in rel_imports:
            deps["local_module"].add(rel_mod)

        file_missing: list[str] = []
        for mod in abs_imports:
            if mod in STDLIB_MODULES:
                deps["stdlib"].add(mod)
            elif (
                mod in local_modules
                or (py_file.parent / f"{mod}.py").is_file()
                or (py_file.parent / mod / "__init__.py").is_file()
            ):
                deps["local_module"].add(mod)
            elif _is_installed_module(mod):
                deps["installed_runtime"].add(mod)
            else:
                deps["missing_third_party"].add(mod)
                file_missing.append(mod)

        if file_missing:
            skipped_files.append(
                {
                    "file": rel_path,
                    "reason": f"Missing third-party dependencies: {', '.join(file_missing)}",
                    "missing_imports": file_missing,
                }
            )
        else:
            runnable_files.append(rel_path)

    if not py_files:
        warnings.append("No Python (.py) files found in workspace.")
    elif not runnable_files:
        warnings.append("No runnable Python files found without missing dependencies or syntax errors.")
    if skipped_files:
        warnings.append(
            f"{len(skipped_files)} Python file(s) skipped due to missing dependencies or parse errors."
        )

    return IngestionResult(
        workspace_id=workspace_id or ws_root.name,
        source_type=source_type,
        workspace_path=str(ws_resolved),
        runnable_files=runnable_files,
        skipped_files=skipped_files,
        ast_summary=ast_summary,
        detected_dependencies={k: sorted(v) for k, v in deps.items()},
        warnings=warnings,
        cleaned_stale_count=cleaned_stale_count,
    )


def ingest_code_snippet(
    code: str,
    filename: str = "snippet.py",
    base_dir: Path | str | None = None,
) -> IngestionResult:
    """Validate a Python snippet, initialize an isolated Git workspace, and analyze AST."""
    root = Path(base_dir) if base_dir is not None else DEFAULT_INGEST_ROOT
    cleaned = cleanup_stale_workspaces(base_dir=root)

    safe_name = _validate_snippet_filename(filename)
    if not isinstance(code, str) or not code.strip():
        raise ValueError("Code snippet must not be empty.")
    if len(code.encode("utf-8")) > MAX_SNIPPET_BYTES:
        raise ValueError(f"Code snippet exceeds maximum size of 200 KB ({MAX_SNIPPET_BYTES} bytes).")

    try:
        ast.parse(code, filename=safe_name)
    except SyntaxError as exc:
        raise ValueError(f"SyntaxError in {safe_name} at line {exc.lineno}: {exc.msg}") from exc

    root.mkdir(parents=True, exist_ok=True)
    ws_id = f"ws_{uuid.uuid4().hex[:12]}"
    ws_dir = root / ws_id
    ws_dir.mkdir(parents=True, exist_ok=False)

    try:
        (ws_dir / safe_name).write_text(code, encoding="utf-8")
        _init_git_repo(ws_dir, safe_name, commit_message="chore: baseline snippet")
        return analyze_workspace(
            ws_dir,
            source_type="snippet",
            workspace_id=ws_id,
            cleaned_stale_count=cleaned,
        )
    except Exception:
        _safe_rmtree(ws_dir)
        raise


def ingest_github_repo(
    repo_url: str,
    base_dir: Path | str | None = None,
    timeout_seconds: int = 15,
) -> IngestionResult:
    """Shallow-clone a public GitHub repo, enforce safety caps, and analyze Python files."""
    if timeout_seconds < 1:
        raise ValueError("timeout_seconds must be at least 1.")
    root = Path(base_dir) if base_dir is not None else DEFAULT_INGEST_ROOT
    cleaned = cleanup_stale_workspaces(base_dir=root)
    valid_url = _validate_github_url(repo_url)

    root.mkdir(parents=True, exist_ok=True)
    ws_id = f"ws_{uuid.uuid4().hex[:12]}"
    ws_dir = root / ws_id

    try:
        _clone_repository(valid_url, ws_dir, timeout_seconds=timeout_seconds)
        _check_workspace_size(ws_dir)
        return analyze_workspace(
            ws_dir,
            source_type="github",
            workspace_id=ws_id,
            cleaned_stale_count=cleaned,
        )
    except Exception:
        _safe_rmtree(ws_dir)
        raise
