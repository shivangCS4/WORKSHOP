"""Fast, offline, deterministic TDD tests for M1 Repo & Code Snippet Ingestor."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import time

from fastapi.testclient import TestClient
import pytest


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run a git command inside a test directory."""
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=True,
    )


def test_ingest_valid_python_snippet_creates_git_repo_and_ast_summary(tmp_path: Path) -> None:
    """Valid Python snippet ingestion creates a committed git repo, extracts AST, and marks runnable."""
    from core.repo_ingestor import ingest_code_snippet

    code = (
        "import json\n"
        "from dataclasses import dataclass\n\n"
        "@dataclass\n"
        "class DiscountRule:\n"
        "    rate: float\n\n"
        "    def apply(self, amount: float) -> float:\n"
        "        return round(amount * (1.0 - self.rate), 2)\n\n"
        "def compute_total(subtotal: float, tax_rate: float = 0.08) -> float:\n"
        "    return round(subtotal * (1.0 + tax_rate), 2)\n"
    )
    result = ingest_code_snippet(code=code, filename="pricing.py", base_dir=tmp_path)

    ws_path = Path(result.workspace_path)
    assert result.source_type == "snippet"
    assert result.workspace_id.startswith("ws_")
    assert ws_path.is_dir()
    assert (ws_path / "pricing.py").is_file()
    assert (ws_path / ".git").is_dir()

    # Baseline git commit exists with clean working tree
    log = _git(ws_path, "log", "-1", "--pretty=%s")
    assert log.stdout.strip() == "chore: baseline snippet"
    status = _git(ws_path, "status", "--porcelain")
    assert status.stdout.strip() == ""

    # AST summary & dependency classification
    assert result.runnable_files == ["pricing.py"]
    assert result.skipped_files == []
    assert len(result.ast_summary) == 1
    file_ast = result.ast_summary[0]
    assert file_ast["file"] == "pricing.py"
    assert [c["name"] for c in file_ast["classes"]] == ["DiscountRule"]
    assert [f["name"] for f in file_ast["functions"]] == ["compute_total"]
    assert file_ast["functions"][0]["arg_count"] == 2
    assert "json" in result.detected_dependencies["stdlib"]
    assert "dataclasses" in result.detected_dependencies["stdlib"]


@pytest.mark.parametrize(
    "bad_filename",
    [
        "../../evil.py",
        "../secret.py",
        "subdir/file.py",
        "bad\\file.py",
        "evil.py\x00.txt",
        "123invalid.py",
        "not_python.txt",
        "pricing.py\n",
        "",
    ],
)
def test_ingest_snippet_rejects_unsafe_filenames(tmp_path: Path, bad_filename: str) -> None:
    """Snippet ingestor rejects path traversal, slashes, null bytes, and non-.py names."""
    from core.repo_ingestor import ingest_code_snippet

    with pytest.raises(ValueError):
        ingest_code_snippet(code="x = 1\n", filename=bad_filename, base_dir=tmp_path)


def test_ingest_snippet_rejects_syntax_error_empty_and_oversized(tmp_path: Path) -> None:
    """Snippet ingestor rejects empty code, >200KB payloads, and Python syntax errors with line numbers."""
    from core.repo_ingestor import ingest_code_snippet

    with pytest.raises(ValueError, match="empty"):
        ingest_code_snippet(code="   \n\t ", filename="empty.py", base_dir=tmp_path)

    oversized = "x = 1\n" * 40000  # > 200 KB
    with pytest.raises(ValueError, match="200"):
        ingest_code_snippet(code=oversized, filename="big.py", base_dir=tmp_path)

    bad_syntax = "def broken(:\n    pass\n"
    with pytest.raises(ValueError, match="line 1"):
        ingest_code_snippet(code=bad_syntax, filename="broken.py", base_dir=tmp_path)


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "ssh://git@github.com/owner/repo.git",
        "http://github.com/owner/repo",
        "https://gitlab.com/owner/repo",
        "https://github.com/a/b; rm -rf /",
        "--upload-pack=evil",
        "https://github.com/owner/repo --upload-pack=evil",
        "https://github.com/owner/repo\n",
        "https://github.com/owner",
        "",
    ],
)
def test_ingest_github_rejects_unsafe_urls(tmp_path: Path, bad_url: str) -> None:
    """GitHub ingestor enforces strict HTTPS GitHub URL allowlist."""
    from core.repo_ingestor import ingest_github_repo

    with pytest.raises(ValueError):
        ingest_github_repo(repo_url=bad_url, base_dir=tmp_path)


def test_local_bare_repo_clone_and_workspace_analysis(tmp_path: Path) -> None:
    """Local bare-repo clone + analyze_workspace catches missing deps, >60 file cap, and symlink escapes."""
    from core.repo_ingestor import _clone_repository, analyze_workspace

    # 1. Create a local bare repo with runnable, syntax-broken, and missing-dep files
    src_repo = tmp_path / "src_repo"
    src_repo.mkdir()
    _git(src_repo, "init")
    _git(src_repo, "config", "user.name", "Test")
    _git(src_repo, "config", "user.email", "test@example.com")

    (src_repo / "pkg").mkdir()
    (src_repo / "pkg" / "__init__.py").write_text('"""Sample pkg."""\n', encoding="utf-8")
    (src_repo / "pkg" / "core.py").write_text(
        "import math\nfrom pkg import helper\n\ndef area(r: float) -> float:\n    return math.pi * r * r\n",
        encoding="utf-8",
    )
    (src_repo / "pkg" / "helper.py").write_text("VALUE = 42\n", encoding="utf-8")
    (src_repo / "needs_ext.py").write_text(
        "import nonexistent_pkg_xyz_999\n\ndef run() -> None:\n    pass\n",
        encoding="utf-8",
    )
    (src_repo / "bad_syntax.py").write_text("def oops(:\n    pass\n", encoding="utf-8")

    _git(src_repo, "add", ".")
    _git(src_repo, "commit", "-m", "init")

    bare_repo = tmp_path / "bare.git"
    subprocess.run(
        ["git", "clone", "--bare", str(src_repo), str(bare_repo)],
        capture_output=True,
        text=True,
        check=True,
    )

    cloned_ws = tmp_path / "ws_cloned"
    _clone_repository(str(bare_repo), cloned_ws, timeout_seconds=10)
    analysis = analyze_workspace(cloned_ws, source_type="github")

    assert sorted(analysis.runnable_files) == [
        "pkg/__init__.py",
        "pkg/core.py",
        "pkg/helper.py",
    ]
    skipped_map = {item["file"]: item for item in analysis.skipped_files}
    assert "needs_ext.py" in skipped_map
    assert "nonexistent_pkg_xyz_999" in skipped_map["needs_ext.py"]["missing_imports"]
    assert "bad_syntax.py" in skipped_map
    assert "SyntaxError" in skipped_map["bad_syntax.py"]["reason"]
    assert "math" in analysis.detected_dependencies["stdlib"]
    assert "pkg" in analysis.detected_dependencies["local_module"]
    assert "nonexistent_pkg_xyz_999" in analysis.detected_dependencies["missing_third_party"]

    # 2. >60 Python file cap rejection
    cap_ws = tmp_path / "ws_too_many"
    cap_ws.mkdir()
    for idx in range(61):
        (cap_ws / f"mod_{idx}.py").write_text(f"X = {idx}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="60"):
        analyze_workspace(cap_ws, source_type="github")

    # 3. Symlink escape detection
    outside_secret = tmp_path / "outside_secret.py"
    outside_secret.write_text("SECRET = 'leak'\n", encoding="utf-8")
    sym_ws = tmp_path / "ws_symlink"
    sym_ws.mkdir()
    escape_link = sym_ws / "escape.py"
    try:
        os.symlink(outside_secret, escape_link)
    except OSError:
        pytest.skip("Symlinks not supported in this environment")
    with pytest.raises(ValueError, match="[Ss]ymlink"):
        analyze_workspace(sym_ws, source_type="github")


def test_cleanup_stale_workspaces_respects_ttl(tmp_path: Path) -> None:
    """Stale ws_* directories older than TTL are removed while fresh and non-ws dirs stay."""
    from core.repo_ingestor import cleanup_stale_workspaces

    stale_dir = tmp_path / "ws_old001"
    fresh_dir = tmp_path / "ws_new001"
    other_dir = tmp_path / "keep_me"
    for d in (stale_dir, fresh_dir, other_dir):
        d.mkdir()
        (d / "dummy.py").write_text("x = 1\n", encoding="utf-8")

    old_ts = time.time() - 3600
    os.utime(stale_dir, (old_ts, old_ts))

    removed = cleanup_stale_workspaces(base_dir=tmp_path, max_age_seconds=1800)
    assert removed == 1
    assert not stale_dir.exists()
    assert fresh_dir.exists()
    assert other_dir.exists()


def test_api_ingest_snippet_and_github_endpoints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """FastAPI endpoints /api/ingest/snippet and /api/ingest/github return expected 200/400/504."""
    from core import api
    from core import repo_ingestor

    monkeypatch.setattr(repo_ingestor, "DEFAULT_INGEST_ROOT", tmp_path)
    client = TestClient(api.app)

    ok_resp = client.post(
        "/api/ingest/snippet",
        json={"filename": "calc.py", "code": "def add(a: int, b: int) -> int:\n    return a + b\n"},
    )
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert body["source_type"] == "snippet"
    assert body["runnable_files"] == ["calc.py"]

    bad_resp = client.post(
        "/api/ingest/snippet",
        json={"filename": "../evil.py", "code": "x = 1\n"},
    )
    assert bad_resp.status_code == 400
    assert "detail" in bad_resp.json()

    syntax_resp = client.post(
        "/api/ingest/snippet",
        json={"filename": "bad.py", "code": "def x(:\n    pass\n"},
    )
    assert syntax_resp.status_code == 400
    assert "line 1" in syntax_resp.json()["detail"].lower()

    gh_bad = client.post(
        "/api/ingest/github",
        json={"repo_url": "file:///etc/passwd"},
    )
    assert gh_bad.status_code == 400
    assert "detail" in gh_bad.json()

    def _fake_timeout(repo_url: str, target_dir: Path, timeout_seconds: int = 15) -> None:
        raise TimeoutError(f"git clone timed out after {timeout_seconds}s")

    monkeypatch.setattr(repo_ingestor, "_clone_repository", _fake_timeout)
    gh_timeout = client.post(
        "/api/ingest/github",
        json={"repo_url": "https://github.com/pallets/markupsafe"},
    )
    assert gh_timeout.status_code == 504
    assert "timed out" in gh_timeout.json()["detail"].lower()

    def _fake_clone_ok(repo_url: str, target_dir: Path, timeout_seconds: int = 15) -> None:
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / "mod.py").write_text("def greet(name: str) -> str:\n    return name\n", encoding="utf-8")

    monkeypatch.setattr(repo_ingestor, "_clone_repository", _fake_clone_ok)
    gh_ok = client.post(
        "/api/ingest/github",
        json={"repo_url": "https://github.com/pallets/markupsafe"},
    )
    assert gh_ok.status_code == 200
    assert gh_ok.json()["source_type"] == "github"
    assert gh_ok.json()["runnable_files"] == ["mod.py"]


def test_ingest_github_cleans_up_on_size_cap_violation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """GitHub ingestor deletes temp workspace immediately when >15 MB size cap is violated."""
    from core import repo_ingestor

    def _fake_huge_clone(repo_url: str, target_dir: Path, timeout_seconds: int = 15) -> None:
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / "big.bin").write_bytes(b"0" * (15 * 1024 * 1024 + 1024))
        (target_dir / "app.py").write_text("x = 1\n", encoding="utf-8")

    monkeypatch.setattr(repo_ingestor, "_clone_repository", _fake_huge_clone)

    with pytest.raises(ValueError, match="15 MB"):
        repo_ingestor.ingest_github_repo(
            repo_url="https://github.com/example/huge",
            base_dir=tmp_path,
        )

    assert list(tmp_path.glob("ws_*")) == []
