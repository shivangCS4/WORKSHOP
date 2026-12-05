"""TDD tests for Impeccable UI audit, JSONL export, and chatbot routing."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient


def test_impeccable_audit_reads_skill_and_scores_frontend() -> None:
    """GET /api/impeccable/audit loads SKILL.src.md and returns real UI craft checks."""
    from core.api import app

    skill_path = Path(".agents/skills/impeccable/skill/SKILL.src.md")
    assert skill_path.exists()

    client = TestClient(app)
    resp = client.get("/api/impeccable/audit")
    assert resp.status_code == 200
    data = resp.json()

    assert data["skill_source"] == ".agents/skills/impeccable/skill/SKILL.src.md"
    assert data["skill_loaded"] is True
    assert isinstance(data["craft_score"], int) and 0 <= data["craft_score"] <= 100
    assert data["craft_score"] >= 80
    assert isinstance(data["passed_checks"], list) and len(data["passed_checks"]) >= 4
    assert isinstance(data["recommendations"], list)


def test_export_jsonl_packages_verified_tasks() -> None:
    """GET /api/export/jsonl returns valid NDJSON dataset with train/val/test splits."""
    from core.api import app

    client = TestClient(app)
    resp = client.get("/api/export/jsonl")
    assert resp.status_code == 200
    assert "forgebench_dataset.jsonl" in resp.headers.get("content-disposition", "")

    lines = [line for line in resp.text.strip().splitlines() if line.strip()]
    assert len(lines) >= 2
    records = [json.loads(line) for line in lines]
    splits = {rec["split"] for rec in records}
    assert splits.issubset({"train", "val", "test"})
    assert "train" in splits

    for rec in records:
        assert "task_id" in rec
        assert "prompt" in rec and len(rec["prompt"]) > 10
        assert "reference_patch" in rec
        assert "reward" in rec
        assert "metadata" in rec


def test_chat_orchestrator_routes_impeccable_and_jsonl() -> None:
    """POST /api/chat routes 'impeccable audit' and 'export jsonl' intents cleanly."""
    from core.api import app

    client = TestClient(app)

    audit_resp = client.post("/api/chat", json={"message": "Run impeccable audit", "history": []})
    assert audit_resp.status_code == 200
    assert audit_resp.json()["tool_used"] == "impeccable_audit"
    assert "craft" in audit_resp.json()["reply"].lower()

    export_resp = client.post("/api/chat", json={"message": "export jsonl dataset", "history": []})
    assert export_resp.status_code == 200
    assert export_resp.json()["tool_used"] == "export_jsonl"
    assert "jsonl" in export_resp.json()["reply"].lower()
