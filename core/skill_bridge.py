"""Registry bridge exposing active .agents/skills and .agents/mcp_config.json servers."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Any


SUPERPOWERS_CATEGORIES: dict[str, str] = {
    "test-driven-development": "Testing",
    "verification-before-completion": "Testing",
    "systematic-debugging": "Debugging",
    "diagnosing-superpowers": "Debugging",
    "brainstorming": "Collaboration",
    "writing-plans": "Collaboration",
    "executing-plans": "Collaboration",
    "subagent-driven-development": "Collaboration",
    "dispatching-parallel-agents": "Collaboration",
    "requesting-code-review": "Collaboration",
    "receiving-code-review": "Collaboration",
    "finishing-a-development-branch": "Collaboration",
    "using-git-worktrees": "Collaboration",
    "using-superpowers": "Meta",
    "writing-skills": "Meta",
}


class SkillBridge:
    """Discovers installed agent skills and MCP servers for dashboard and API visibility."""

    def __init__(self, repo_root: Path | None = None) -> None:
        """Initialize SkillBridge targeting .agents/ under ``repo_root``."""
        self.repo_root = (repo_root or Path(__file__).resolve().parent.parent).resolve()
        self.skills_dir = self.repo_root / ".agents" / "skills"
        self.mcp_config_path = self.repo_root / ".agents" / "mcp_config.json"

    def list_superpowers_subskills(self) -> dict[str, Any]:
        """Introspect all sub-skills inside .agents/skills/superpowers/skills/ categorized."""
        sp_dir = self.skills_dir / "superpowers" / "skills"
        categories: dict[str, list[str]] = {
            "Testing": [],
            "Debugging": [],
            "Collaboration": [],
            "Meta": [],
        }
        sub_skills: list[dict[str, str]] = []
        if sp_dir.exists():
            for entry in sorted(p for p in sp_dir.iterdir() if p.is_dir()):
                skill_md = entry / "SKILL.md"
                parsed_name, desc = self._parse_skill_frontmatter(skill_md)
                category = SUPERPOWERS_CATEGORIES.get(entry.name, "Meta")
                categories.setdefault(category, []).append(entry.name)
                sub_skills.append(
                    {
                        "name": entry.name,
                        "display_name": parsed_name,
                        "category": category,
                        "description": desc,
                        "path": entry.relative_to(self.repo_root).as_posix(),
                    }
                )
        return {
            "version": "7.0.2",
            "total_sub_skills": len(sub_skills),
            "categories": categories,
            "sub_skills": sub_skills,
        }

    @staticmethod
    def _parse_skill_frontmatter(skill_md: Path) -> tuple[str, str]:
        """Extract name and description from YAML frontmatter in SKILL.md if present."""
        if not skill_md.exists():
            return skill_md.parent.name, ""
        text = skill_md.read_text(encoding="utf-8", errors="ignore")
        match = re.match(r"^---\s*\n(.*?)\n---", text, flags=re.S)
        if not match:
            return skill_md.parent.name, ""
        block = match.group(1)
        name_m = re.search(r"^name:\s*(.+)$", block, flags=re.M)
        desc_m = re.search(r"^description:\s*(.+)$", block, flags=re.M)
        name = name_m.group(1).strip().strip('"').strip("'") if name_m else skill_md.parent.name
        desc = desc_m.group(1).strip().strip('"').strip("'") if desc_m else ""
        return name, desc

    def list_skills(self) -> list[dict[str, Any]]:
        """List all installed skill directories in .agents/skills/."""
        if not self.skills_dir.exists():
            return []
        skip_dirs = {".git", "node_modules", "dist", "build", "homepage", "tests", "__pycache__"}
        skills: list[dict[str, Any]] = []
        for entry in sorted(p for p in self.skills_dir.iterdir() if p.is_dir()):
            skill_md = entry / "SKILL.md"
            sub_skills: list[str] = []
            for root_str, dirnames, filenames in os.walk(entry):
                dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
                if "SKILL.md" in filenames:
                    found = Path(root_str) / "SKILL.md"
                    if found != skill_md:
                        sub_skills.append(found.relative_to(entry).as_posix())
            parsed_name, desc = self._parse_skill_frontmatter(skill_md)
            if not desc:
                readme = entry / "README.md"
                if readme.exists():
                    desc = f"{entry.name} plugin bundle ({len(sub_skills)} sub-skills)"
            skills.append(
                {
                    "name": entry.name,
                    "display_name": parsed_name,
                    "description": desc,
                    "path": entry.relative_to(self.repo_root).as_posix(),
                    "has_skill_md": skill_md.exists(),
                    "sub_skill_count": len(sub_skills),
                }
            )
        return skills

    def list_mcp_servers(self) -> list[dict[str, Any]]:
        """List MCP servers configured in .agents/mcp_config.json."""
        if not self.mcp_config_path.exists():
            return []
        raw = json.loads(self.mcp_config_path.read_text(encoding="utf-8"))
        servers = raw.get("mcpServers", {})
        return [
            {
                "name": name,
                "command": cfg.get("command", ""),
                "args": cfg.get("args", []),
                "env_keys": sorted((cfg.get("env") or {}).keys()),
            }
            for name, cfg in sorted(servers.items())
        ]

    def get_inventory(self) -> dict[str, Any]:
        """Return combined skills, categorized Superpowers v7.0.2 sub-skills, and MCP servers."""
        skills = self.list_skills()
        mcp_servers = self.list_mcp_servers()
        superpowers_v7 = self.list_superpowers_subskills()
        return {
            "skills_count": len(skills),
            "mcp_count": len(mcp_servers),
            "skills": skills,
            "mcp_servers": mcp_servers,
            "superpowers_v7": superpowers_v7,
        }
