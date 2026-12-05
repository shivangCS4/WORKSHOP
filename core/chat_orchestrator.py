"""Unified MCP bridge and chat orchestrator for FORGEBENCH Copilot."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Any

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.flare_harvester import FlareHarvester  # noqa: E402
from core.knowledge_graph import build_knowledge_graph  # noqa: E402
from core.skill_bridge import SkillBridge  # noqa: E402
from core.superpowers_engine import diagnose_session  # noqa: E402


def _load_env_file(env_path: Path) -> None:
    """Load key=value pairs from .env without overriding already-set process env vars."""
    if not env_path.exists():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(dotenv_path=env_path, override=False)
        return
    except ImportError:
        pass

    for raw in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


class ChatOrchestrator:
    """Routes user chat messages across n8n MCP, Graphify AST, Spatie Flare, Context7, and Superpowers."""

    def __init__(self, repo_root: Path | None = None) -> None:
        """Initialize ChatOrchestrator and load environment configuration from .env."""
        self.repo_root = (repo_root or REPO_ROOT).resolve()
        _load_env_file(self.repo_root / ".env")
        self.n8n_mcp_url = (os.getenv("N8N_MCP_URL") or "").strip()
        self.n8n_mcp_token = (os.getenv("N8N_MCP_TOKEN") or "").strip()

    def probe_n8n_mcp(self, timeout: float = 4.0) -> dict[str, Any]:
        """Send an authenticated JSON-RPC MCP probe to N8N_MCP_URL with clean fallback."""
        workflow_file = "workflows/forgebench_n8n_pipeline.json"
        if not self.n8n_mcp_url or not self.n8n_mcp_token:
            return {
                "configured": bool(self.n8n_mcp_token),
                "reachable": False,
                "status": "fallback",
                "status_code": None,
                "tools_count": 0,
                "workflow_file": workflow_file,
                "detail": (
                    "N8N_MCP_URL not set; using local workflow blueprint fallback."
                    if not self.n8n_mcp_url
                    else "N8N_MCP_TOKEN not set; using local workflow blueprint fallback."
                ),
            }

        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/list",
            "params": {},
        }
        headers = {
            "Authorization": f"Bearer {self.n8n_mcp_token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        try:
            resp = requests.post(
                self.n8n_mcp_url,
                headers=headers,
                json=payload,
                timeout=timeout,
            )
            tools_count = 0
            if resp.status_code == 200:
                text = resp.text.strip()
                data: dict[str, Any] = {}
                if text.startswith("{"):
                    data = resp.json()
                else:
                    for line in text.splitlines():
                        if line.startswith("data:"):
                            candidate = line[5:].strip()
                            if candidate.startswith("{"):
                                data = json.loads(candidate)
                                break
                tools = (data.get("result") or {}).get("tools") or []
                tools_count = len(tools)
                return {
                    "configured": True,
                    "reachable": True,
                    "status": "connected",
                    "status_code": resp.status_code,
                    "tools_count": tools_count,
                    "workflow_file": workflow_file,
                    "detail": f"n8n Cloud MCP authenticated (HTTP 200, {tools_count} tools).",
                }
            return {
                "configured": True,
                "reachable": False,
                "status": "fallback",
                "status_code": resp.status_code,
                "tools_count": 0,
                "workflow_file": workflow_file,
                "detail": f"n8n Cloud MCP returned HTTP {resp.status_code}; fallback active.",
            }
        except Exception as exc:
            return {
                "configured": True,
                "reachable": False,
                "status": "fallback",
                "status_code": None,
                "tools_count": 0,
                "workflow_file": workflow_file,
                "detail": f"n8n Cloud MCP unreachable ({type(exc).__name__}); fallback active.",
            }

    def _load_graph(self) -> dict[str, Any]:
        """Load analytics/code_graph.json or build it if missing."""
        graph_path = self.repo_root / "analytics" / "code_graph.json"
        if graph_path.exists():
            return json.loads(graph_path.read_text(encoding="utf-8"))
        return build_knowledge_graph(
            source_dir=self.repo_root / "sample_shop_app",
            output_path=graph_path,
        )

    def get_mcp_status(self) -> dict[str, Any]:
        """Return unified health & configuration status across all 5 MCP/tool bridges."""
        n8n = self.probe_n8n_mcp(timeout=4.0)
        graph = self._load_graph()
        graph_summary = graph.get("summary", {})
        crashes = FlareHarvester(repo_root=self.repo_root).list_builtin_crashes()
        bridge = SkillBridge(repo_root=self.repo_root)
        mcp_servers = bridge.list_mcp_servers()
        sp_v7 = bridge.list_superpowers_subskills()
        forensics = diagnose_session(repo_root=self.repo_root)

        return {
            "n8n_cloud": n8n,
            "graphify_ast": {
                "status": "active",
                "nodes": graph_summary.get("total_nodes", 0),
                "edges": graph_summary.get("total_edges", 0),
                "avg_complexity": graph_summary.get("avg_complexity", 0.0),
            },
            "spatie_flare": {
                "status": "active",
                "builtin_traces": len(crashes),
                "mcp_configured": any(
                    m.get("name") == "spatie-flare" for m in mcp_servers
                ),
            },
            "context7": {
                "status": "active",
                "mcp_configured": any(
                    m.get("name") == "context7" for m in mcp_servers
                ),
                "wiki_present": (self.repo_root / "wiki" / "OVERVIEW.md").exists(),
            },
            "superpowers_v7": {
                "status": "active",
                "version": sp_v7.get("version", "7.0.2"),
                "sub_skills": sp_v7.get("total_sub_skills", 15),
                "health_verdict": forensics.get("health_verdict", "HEALTHY"),
            },
        }

    def handle_chat(
        self,
        message: str,
        history: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Route user prompt to the appropriate FORGEBENCH tool and return structured reply."""
        _ = history or []
        lowered = (message or "").strip().lower()
        mcp_status = self.get_mcp_status()

        # 1. n8n Cloud MCP
        if any(k in lowered for k in ("n8n", "workflow", "webhook", "pipeline")):
            n8n = mcp_status["n8n_cloud"]
            wf_path = self.repo_root / "workflows" / "forgebench_n8n_pipeline.json"
            node_count = 0
            if wf_path.exists():
                wf = json.loads(wf_path.read_text(encoding="utf-8"))
                node_count = len(wf.get("nodes", []))
            reply = (
                f"n8n Cloud MCP status: `{n8n['status']}` — {n8n['detail']} "
                f"Local pipeline blueprint (`{n8n['workflow_file']}`) defines {node_count} nodes "
                "connecting `/api/wiki` -> `/api/webhooks/n8n` -> 4-check + mutant kill rate gate -> "
                "`/api/telemetry` or `/api/flare/harvest`."
            )
            return {
                "reply": reply,
                "tool_used": "n8n_cloud_mcp",
                "mcp_status": mcp_status,
                "suggested_actions": [
                    "Analyze Graphify AST",
                    "Run Session Forensics",
                    "Harvest Flare Crash",
                ],
            }

        # 2. Graphify AST Knowledge Graph
        if any(
            k in lowered
            for k in ("graph", "graphify", "ast", "module", "depend", "hotspot", "complexity", "node", "edge")
        ):
            graph = self._load_graph()
            summary = graph.get("summary", {})
            nodes = graph.get("nodes", [])
            hotspots = sorted(
                (n for n in nodes if n.get("type") in {"module", "class", "method", "function"}),
                key=lambda n: int(n.get("complexity", 0)),
                reverse=True,
            )[:3]
            hotspot_str = ", ".join(
                f"{h['name']} (C{h['complexity']} at {h['file']}:{h['lineno']})"
                for h in hotspots
            )
            reply = (
                f"Graphify AST (`analytics/code_graph.json`) indexed {summary.get('total_nodes', 0)} nodes "
                f"and {summary.get('total_edges', 0)} edges across {summary.get('modules', 0)} modules "
                f"(avg complexity {summary.get('avg_complexity', 0.0)}). "
                f"Top complexity hotspots: {hotspot_str}."
            )
            return {
                "reply": reply,
                "tool_used": "graphify_ast",
                "mcp_status": mcp_status,
                "suggested_actions": [
                    "Harvest Flare Crash",
                    "Check n8n MCP",
                    "Run Session Forensics",
                ],
            }

        # 3. Spatie Flare Crash Harvester
        if any(k in lowered for k in ("flare", "crash", "harvest", "exception", "stack", "trace")):
            harvester = FlareHarvester(repo_root=self.repo_root)
            crashes = harvester.list_builtin_crashes()
            sample = harvester.harvest(trace_id=crashes[0]["trace_id"])
            reply = (
                f"Spatie Flare Harvester is active with {len(crashes)} built-in `sample_shop_app` crash traces "
                f"plus custom JSON ingestion. Primary regression task: `{sample['task_id']}` "
                f"({sample['crash_metadata']['exception_class']} at `{sample['crash_metadata']['file']}:{sample['crash_metadata']['line']}`) "
                "— ready for 4-check `FAIL_TO_PASS` + AST mutation verification via `POST /api/flare/harvest`."
            )
            return {
                "reply": reply,
                "tool_used": "spatie_flare",
                "mcp_status": mcp_status,
                "suggested_actions": [
                    "Run Session Forensics",
                    "Analyze Graphify AST",
                    "Check n8n MCP",
                ],
            }

        # 4. Superpowers v7.0.2 & Forensics
        if any(
            k in lowered
            for k in ("forensic", "diagnose", "superpower", "review", "telemetry", "health", "skill", "parallel")
        ):
            forensics = diagnose_session(repo_root=self.repo_root)
            stats = forensics["review_gate_stats"]
            avg_kill = round(float(stats["avg_mutant_kill_rate"]) * 100, 1)
            reply = (
                f"Superpowers v7.0.2 Session Forensics verdict: `{forensics['health_verdict']}`. "
                f"Verified bundles: {stats['four_check_verified_count']}/{stats['total_task_bundles']} "
                f"(avg AST mutant kill rate {avg_kill}%, F1={stats['confusion_matrix_f1']}). "
                f"Active skills ({mcp_status['superpowers_v7']['sub_skills']} total) enforce Two-Stage Review, "
                "disposable `/tmp/fb_wt_*` worktrees, and 4-phase systematic debugging."
            )
            return {
                "reply": reply,
                "tool_used": "superpowers_v7",
                "mcp_status": mcp_status,
                "suggested_actions": [
                    "Check n8n MCP",
                    "Analyze Graphify AST",
                    "Harvest Flare Crash",
                ],
            }

        # 5. Context7 / Docs / Default Overview
        overview_path = self.repo_root / "wiki" / "OVERVIEW.md"
        wiki_note = "compiled `wiki/OVERVIEW.md` ready" if overview_path.exists() else "wiki compiler available"
        reply = (
            f"FORGEBENCH Copilot online with Context7 docs bridge ({wiki_note}), "
            f"Graphify AST ({mcp_status['graphify_ast']['nodes']} nodes/{mcp_status['graphify_ast']['edges']} edges), "
            f"Spatie Flare ({mcp_status['spatie_flare']['builtin_traces']} traces), "
            f"n8n Cloud MCP ({mcp_status['n8n_cloud']['status']}), and Superpowers v7.0.2 "
            f"({mcp_status['superpowers_v7']['sub_skills']} skills). Ask me to inspect any bridge!"
        )
        return {
            "reply": reply,
            "tool_used": "context7_docs",
            "mcp_status": mcp_status,
            "suggested_actions": [
                "Check n8n MCP",
                "Analyze Graphify AST",
                "Harvest Flare Crash",
                "Run Session Forensics",
            ],
        }
