"""TDD tests for unified MCP bridge, chat orchestrator, and secret hygiene."""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

from fastapi.testclient import TestClient


JWT_PATTERN = re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")


def test_no_raw_jwt_in_git_tracked_files_and_mcp_config_sanitized() -> None:
    """Verify zero hardcoded JWT tokens exist in git-tracked files and mcp_config uses placeholder."""
    tracked = subprocess.check_output(["git", "ls-files"], text=True).splitlines()
    for rel_path in tracked:
        file_path = Path(rel_path)
        if not file_path.is_file():
            continue
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        assert not JWT_PATTERN.search(text), f"Raw JWT found in tracked file: {rel_path}"

    mcp_cfg = json.loads(Path(".agents/mcp_config.json").read_text(encoding="utf-8"))
    n8n_env = mcp_cfg["mcpServers"]["n8n-mcp"]["env"]
    assert n8n_env["N8N_MCP_TOKEN"] == "${N8N_MCP_TOKEN}"


def test_mcp_status_and_chat_routes() -> None:
    """GET /api/mcp/status and POST /api/chat route queries across FORGEBENCH tools."""
    from core.api import app

    client = TestClient(app)

    status_resp = client.get("/api/mcp/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    for key in ("n8n_cloud", "graphify_ast", "spatie_flare", "context7", "superpowers_v7"):
        assert key in status_data
    assert not JWT_PATTERN.search(json.dumps(status_data))

    prompts = [
        ("Check n8n MCP", "n8n_cloud_mcp"),
        ("Analyze Graphify AST", "graphify_ast"),
        ("Harvest Flare Crash", "spatie_flare"),
        ("Run Session Forensics", "superpowers_v7"),
    ]
    for prompt, expected_tool in prompts:
        resp = client.post("/api/chat", json={"message": prompt, "history": []})
        assert resp.status_code == 200
        payload = resp.json()
        assert isinstance(payload["reply"], str) and len(payload["reply"]) > 20
        assert payload["tool_used"] == expected_tool
        assert isinstance(payload["mcp_status"], dict)
        assert isinstance(payload["suggested_actions"], list) and len(payload["suggested_actions"]) >= 1
        assert not JWT_PATTERN.search(json.dumps(payload))
