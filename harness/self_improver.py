"""Google Harness 2.0 self-improvement engine (Propose -> Probe -> Compose)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any


SIGNATURE_PATTERNS: list[tuple[str, str]] = [
    ("TrivialPassOnBase", r"TrivialPassOnBase|passed on unmodified"),
    ("PatchApplyError", r"PatchApplyError|patch failed|does not apply"),
    ("SyntaxError", r"SyntaxError|IndentationError"),
    ("ImportError", r"ImportError|ModuleNotFoundError"),
    ("AssertionError", r"AssertionError|assert "),
    ("AttributeError", r"AttributeError"),
    ("TypeError", r"TypeError"),
    ("ValueError", r"ValueError"),
    ("KeyError", r"KeyError"),
]

GUARDRAIL_TEMPLATES: dict[str, str] = {
    "TrivialPassOnBase": (
        "Ensure FAIL_TO_PASS tests assert new or changed behavior that raises or fails on unmodified main."
    ),
    "PatchApplyError": (
        "Generate unified git diffs strictly against current main line numbers and exact context lines."
    ),
    "SyntaxError": (
        "Validate generated Python code with ast.parse before emitting patches or test files."
    ),
    "ImportError": (
        "Only import modules, classes, and functions documented in wiki/MODULES.md or created in the patch."
    ),
    "AssertionError": (
        "Cross-check arithmetic, rounding, tax, and shipping formulas directly against pricing.py contracts."
    ),
    "AttributeError": (
        "Verify exact dataclass fields and method names in sample_shop_app/models.py and cart.py."
    ),
    "TypeError": (
        "Match exact function parameter names, types, and default arguments from wiki/MODULES.md."
    ),
    "ValueError": (
        "Include explicit boundary checks and match expected ValueError messages in tests and patches."
    ),
    "KeyError": (
        "Check SKU existence in Inventory or ShoppingCart before indexing internal dictionaries."
    ),
}


class SelfImprover:
    """Maintains failure_ledger.json and synthesizes learned_guardrails after rollbacks."""

    def __init__(self, ledger_path: Path | None = None) -> None:
        """Initialize SelfImprover targeting harness/failure_ledger.json."""
        repo_root = Path(__file__).resolve().parent.parent
        self.ledger_path = (ledger_path or repo_root / "harness" / "failure_ledger.json").resolve()
        self._ensure_ledger()

    def _ensure_ledger(self) -> None:
        """Create default ledger JSON if missing."""
        if not self.ledger_path.exists():
            self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
            self._write_ledger(
                {
                    "version": "2.0",
                    "loop": "Propose -> Probe -> Compose",
                    "learned_guardrails": [],
                    "failure_episodes": [],
                }
            )

    def load_ledger(self) -> dict[str, Any]:
        """Load the failure ledger JSON from disk."""
        self._ensure_ledger()
        return json.loads(self.ledger_path.read_text(encoding="utf-8"))

    def _write_ledger(self, data: dict[str, Any]) -> None:
        """Persist the failure ledger JSON cleanly."""
        self.ledger_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def probe_failure(self, output: str, stage: str) -> dict[str, str]:
        """Extract the root failure signature and concise diagnostic snippet from failure output."""
        signature = "UnknownFailure"
        for name, pattern in SIGNATURE_PATTERNS:
            if re.search(pattern, output or "", flags=re.IGNORECASE):
                signature = name
                break

        lines = [line.strip() for line in (output or "").splitlines() if line.strip()]
        snippet = lines[-1][:240] if lines else f"Failure during {stage}"
        return {"signature": signature, "stage": stage, "snippet": snippet}

    def compose_guardrail(self, signature: str, stage: str, snippet: str = "") -> str:
        """Compose a concrete anti-hallucination guardrail rule from a probed failure."""
        base_rule = GUARDRAIL_TEMPLATES.get(
            signature,
            f"Avoid {signature} during {stage}: inspect wiki/MODULES.md and verify types before patching.",
        )
        return f"[{signature}@{stage}] {base_rule}"

    def record_failure(
        self,
        task_id: str,
        stage: str,
        output: str,
        reason: str | None = None,
    ) -> dict[str, Any]:
        """Probe failure output, compose a guardrail, and persist to failure_ledger.json."""
        probed = self.probe_failure(output=output, stage=stage)
        signature = probed["signature"]
        guardrail = self.compose_guardrail(signature=signature, stage=stage, snippet=probed["snippet"])

        ledger = self.load_ledger()
        guardrails = list(ledger.get("learned_guardrails", []))
        if guardrail not in guardrails:
            guardrails.append(guardrail)
        ledger["learned_guardrails"] = guardrails

        episode = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "task_id": task_id,
            "stage": stage,
            "signature": signature,
            "reason": reason or signature,
            "snippet": probed["snippet"],
            "composed_guardrail": guardrail,
        }
        episodes = list(ledger.get("failure_episodes", []))
        episodes.append(episode)
        ledger["failure_episodes"] = episodes
        self._write_ledger(ledger)
        return episode

    def get_top_guardrails(self, n: int = 3) -> list[str]:
        """Return up to ``n`` most recent learned guardrails for prompt injection."""
        ledger = self.load_ledger()
        guardrails = list(ledger.get("learned_guardrails", []))
        if n <= 0:
            return []
        return guardrails[-n:]
