"""Unit and integration tests for FORGEBENCH M2 Dual Verification Engine."""

from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from core.api import app
from core.verification_guard import (
    VerifyExternalRequest,
    generate_verification_mutants,
    verify_external_submission,
)


def test_generate_verification_mutants_covers_boundary_boolean_and_arith() -> None:
    """AST mutant generator emits boundary, boolean, and arithmetic mutations."""
    src = (
        "def compute(x: int, enabled: bool, active: bool) -> int:\n"
        "    if enabled and active and x >= 10:\n"
        "        return x + 5\n"
        "    if True:\n"
        "        return x * 2\n"
        "    return 0\n"
    )
    mutants = generate_verification_mutants(src, max_mutants=20)
    descriptions = [desc for _, desc, _ in mutants]
    assert any("boundary" in d for d in descriptions)
    assert any("boolean" in d and ("And -> Or" in d or "True -> False" in d) for d in descriptions)
    assert any("arithmetic" in d and ("Add -> Sub" in d or "Mult -> Div" in d) for d in descriptions)


def test_verify_external_inline_happy_path_diff_and_cleanup(tmp_path: Path) -> None:
    """Happy path: unpatched base fails, diff fixes bug, strong test kills AST mutants."""
    base_code = (
        "def shipping_fee(subtotal: float, vip: bool = False) -> float:\n"
        "    if vip or subtotal > 100.0:\n"
        "        return 0.0\n"
        "    return 10.0 + 2.0\n"
    )
    patch_diff = (
        "--- a/shipping.py\n"
        "+++ b/shipping.py\n"
        "@@ -1,4 +1,4 @@\n"
        " def shipping_fee(subtotal: float, vip: bool = False) -> float:\n"
        "-    if vip or subtotal > 100.0:\n"
        "+    if vip or subtotal >= 100.0:\n"
        "         return 0.0\n"
        "     return 10.0 + 2.0\n"
    )
    test_code = (
        "from shipping import shipping_fee\n\n"
        "def test_boundary_and_regular_rate() -> None:\n"
        "    assert shipping_fee(100.0, vip=False) == 0.0\n"
        "    assert shipping_fee(99.0, vip=False) == 12.0\n"
        "    assert shipping_fee(20.0, vip=True) == 0.0\n"
    )

    req = VerifyExternalRequest(
        filename="shipping.py",
        code=base_code,
        test_filename="test_shipping_fix.py",
        test_code=test_code,
        patch_diff=patch_diff,
        min_kill_rate=0.50,
    )
    report = verify_external_submission(req, base_dir=tmp_path)

    assert report.status == "PASS"
    assert report.stage == "complete"
    assert report.bug_reproduced is True
    assert report.post_patch_pass is True
    assert report.mutation_kill_rate >= 0.50
    assert report.total_mutants >= 3
    assert report.cleanup_ok is True
    assert list(tmp_path.glob("ws_*")) == []


def test_verify_external_rejects_unreproduced_bug(tmp_path: Path) -> None:
    """Bug-Proof Gate rejects submissions whose test already passes before the patch."""
    base_code = "def add(a: int, b: int) -> int:\n    return a + b\n"
    patched_code = "def add(a: int, b: int) -> int:\n    return a + b + 0\n"
    tautology_test = "def test_passes_already() -> None:\n    assert 1 + 1 == 2\n"

    req = VerifyExternalRequest(
        filename="calc.py",
        code=base_code,
        test_filename="test_calc.py",
        test_code=tautology_test,
        patched_code=patched_code,
    )
    report = verify_external_submission(req, base_dir=tmp_path)

    assert report.status == "FAIL"
    assert report.stage == "bug_proof"
    assert report.bug_reproduced is False
    assert report.post_patch_pass is False
    assert report.error_code == "BUG_NOT_REPRODUCED"
    assert report.cleanup_ok is True
    assert list(tmp_path.glob("ws_*")) == []


def test_verify_external_detects_post_patch_failure(tmp_path: Path) -> None:
    """When patched code still fails the reproducer test, report FAIL at post_patch stage."""
    base_code = "def mul(a: int, b: int) -> int:\n    return a + b\n"
    still_broken = "def mul(a: int, b: int) -> int:\n    return a - b\n"
    test_code = "from calc import mul\n\ndef test_mul() -> None:\n    assert mul(3, 4) == 12\n"

    req = VerifyExternalRequest(
        filename="calc.py",
        code=base_code,
        test_filename="test_calc.py",
        test_code=test_code,
        patched_code=still_broken,
    )
    report = verify_external_submission(req, base_dir=tmp_path)

    assert report.status == "FAIL"
    assert report.stage == "post_patch"
    assert report.bug_reproduced is True
    assert report.post_patch_pass is False
    assert report.error_code == "POST_PATCH_TEST_FAILED"
    assert report.cleanup_ok is True


def test_verify_external_flags_surviving_mutants_on_weak_test(tmp_path: Path) -> None:
    """Weak reproducer passes post-patch but fails Mutation Test Guard with surviving details."""
    base_code = (
        "def score(val: int, bonus: bool = False) -> int:\n"
        "    return 0\n"
    )
    patched_code = (
        "def score(val: int, bonus: bool = False) -> int:\n"
        "    if val < 10 and bonus:\n"
        "        return val + 5\n"
        "    if val >= 20:\n"
        "        return val + 10\n"
        "    return val + 1\n"
    )
    weak_test = (
        "from scorer import score\n\n"
        "def test_only_one_case() -> None:\n"
        "    assert score(5, bonus=False) != 0\n"
    )

    req = VerifyExternalRequest(
        filename="scorer.py",
        code=base_code,
        test_filename="test_scorer.py",
        test_code=weak_test,
        patched_code=patched_code,
        min_kill_rate=0.90,
        max_mutants=8,
    )
    report = verify_external_submission(req, base_dir=tmp_path)

    assert report.status == "FAIL"
    assert report.stage == "mutation_test"
    assert report.bug_reproduced is True
    assert report.post_patch_pass is True
    assert len(report.surviving_mutants) >= 1
    assert report.mutation_kill_rate < 0.90
    assert report.error_code == "WEAK_TEST_MUTATION_SURVIVED"
    assert report.cleanup_ok is True


def test_verify_external_blocks_diff_traversal_and_cleans_workspace(tmp_path: Path) -> None:
    """Unified diff attempting ../ path escape is rejected and workspace is deleted."""
    base_code = "def ok() -> int:\n    return 0\n"
    evil_diff = "--- a/../evil.py\n+++ b/../evil.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n"
    test_code = "from mod import ok\n\ndef test_ok() -> None:\n    assert ok() == 1\n"

    req = VerifyExternalRequest(
        filename="mod.py",
        code=base_code,
        test_filename="test_mod.py",
        test_code=test_code,
        patch_diff=evil_diff,
    )
    with pytest.raises(ValueError, match="Unsafe diff path rejected"):
        verify_external_submission(req, base_dir=tmp_path)
    assert list(tmp_path.glob("ws_*")) == []


def test_verify_external_timeout_cleans_workspace(tmp_path: Path) -> None:
    """Timeout during pytest execution raises TimeoutError and guarantees workspace teardown."""
    base_code = "import time\n\ndef slow() -> int:\n    time.sleep(3)\n    return 1\n"
    patched_code = "def slow() -> int:\n    return 1\n"
    test_code = "from slow_mod import slow\n\ndef test_slow() -> None:\n    assert slow() == 1\n"

    req = VerifyExternalRequest(
        filename="slow_mod.py",
        code=base_code,
        test_filename="test_slow.py",
        test_code=test_code,
        patched_code=patched_code,
        timeout_seconds=1,
    )
    with pytest.raises(TimeoutError, match="timed out"):
        verify_external_submission(req, base_dir=tmp_path)
    assert list(tmp_path.glob("ws_*")) == []


def test_api_v1_verify_external_endpoint_contracts() -> None:
    """FastAPI POST /api/v1/verify-external returns structured report and validates errors."""
    client = TestClient(app)

    good_payload = {
        "filename": "discount.py",
        "code": "def apply_discount(price: float) -> float:\n    return price\n",
        "test_filename": "test_discount.py",
        "test_code": (
            "from discount import apply_discount\n\n"
            "def test_apply_discount() -> None:\n"
            "    assert apply_discount(100.0) == 90.0\n"
            "    assert apply_discount(50.0) == 45.0\n"
        ),
        "patched_code": "def apply_discount(price: float) -> float:\n    return price * 0.9\n",
        "min_kill_rate": 0.50,
    }
    resp = client.post("/api/v1/verify-external", json=good_payload)
    assert resp.status_code == 200
    data = resp.json()
    for key in (
        "stage",
        "status",
        "bug_reproduced",
        "post_patch_pass",
        "mutation_kill_rate",
        "surviving_mutants",
        "duration_ms",
        "cleanup_ok",
    ):
        assert key in data
    assert data["status"] == "PASS"
    assert data["stage"] == "complete"
    assert data["bug_reproduced"] is True
    assert data["post_patch_pass"] is True
    assert data["cleanup_ok"] is True

    bad_url = client.post(
        "/api/v1/verify-external",
        json={
            "repo_url": "http://127.0.0.1:8080/internal/repo",
            "test_code": "def test_x():\n    assert 1 == 2\n",
            "patched_files": {"a.py": "x = 1\n"},
        },
    )
    assert bad_url.status_code == 400

    missing_patch = client.post(
        "/api/v1/verify-external",
        json={
            "filename": "a.py",
            "code": "x = 1\n",
            "test_code": "def test_x():\n    assert 1 == 2\n",
        },
    )
    assert missing_patch.status_code == 400


def test_health_readiness_and_cors_preflight_headers() -> None:
    """GET /health returns readiness flags and CORS allows production & localhost origins."""
    client = TestClient(app)

    for path in ("/health", "/api/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["version"] == "2.0.0"
        assert body["modules"] == {
            "repo_ingestor": True,
            "verification_guard": True,
        }

    for origin in (
        "https://shivang.website",
        "https://www.shivang.website",
        "https://portfolio.shivang.website",
        "https://forgebench-frontend.vercel.app",
        "http://localhost:3000",
    ):
        preflight = client.options(
            "/api/v1/verify-external",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers.get("access-control-allow-origin") == origin

    disallowed = client.options(
        "/api/v1/verify-external",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in disallowed.headers
