"""Registry bridge exposing active .agents/skills and .agents/mcp_config.json servers."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any


class SkillBridge:
    """Discovers installed agent skills and MCP servers for dashboard and API visibility."""

    def __init__(self, repo_root: Path | None = None) -> None:
        """Initialize SkillBridge targeting .agents/ under ``repo_root``."""
        self.repo_root = (repo_root or Path(__file__).resolve().parent.parent).resolve()
        self.skills_dir = self.repo_root / ".agents" / "skills"
        self.mcp_config_path = self.repo_root / ".agents" / "mcp_config.json"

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
        skills: list[dict[str, Any]] = []
        for entry in sorted(p for p in self.skills_dir.iterdir() if p.is_dir()):
            skill_md = entry / "SKILL.md"
            sub_skills = sorted(
                p.relative_to(entry).as_posix()
                for p in entry.rglob("SKILL.md")
                if p != skill_md
            )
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
        """Return combined skills and MCP server inventory."""
        skills = self.list_skills()
        mcp_servers = self.list_mcp_servers()
        return {
            "skills_count": len(skills),
            "mcp_count": len(mcp_servers),
            "skills": skills,
            "mcp_servers": mcp_servers,
        }
