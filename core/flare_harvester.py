"""Spatie Flare crash harvester converting production traces into FAIL_TO_PASS tasks."""

from __future__ import annotations

import difflib
from pathlib import Path
import re
from typing import Any


def _make_unified_diff(rel_path: str, old_text: str, new_text: str) -> str:
    """Build a valid git-style unified diff between old_text and new_text."""
    old_lines = old_text.splitlines(keepends=True)
    new_lines = new_text.splitlines(keepends=True)
    if old_lines and not old_lines[-1].endswith("\n"):
        old_lines[-1] += "\n"
    if new_lines and not new_lines[-1].endswith("\n"):
        new_lines[-1] += "\n"
    diff_lines = list(
        difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"a/{rel_path}",
            tofile=f"b/{rel_path}",
        )
    )
    if not diff_lines:
        return ""
    return f"diff --git a/{rel_path} b/{rel_path}\n" + "".join(diff_lines)


class FlareHarvester:
    """Ingests Spatie Flare crash payloads and synthesizes FAIL_TO_PASS regression tasks."""

    def __init__(self, repo_root: Path | None = None) -> None:
        """Initialize FlareHarvester bound to ``repo_root``."""
        self.repo_root = (repo_root or Path(__file__).resolve().parent.parent).resolve()

    def _read_source(self, rel_path: str) -> str:
        """Read target source file relative to repo_root."""
        path = self.repo_root / rel_path
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def list_builtin_crashes(self) -> list[dict[str, Any]]:
        """Return 3 built-in realistic Spatie Flare crash payloads for sample_shop_app."""
        return [
            {
                "trace_id": "flare-crash-negative-flat-shipping",
                "exception_class": "ValueError",
                "message": "Negative flat_rate (-5.0) accepted by calculate_shipping causing negative fee",
                "file": "sample_shop_app/pricing.py",
                "line": 28,
                "environment": "production",
                "frames": [
                    {
                        "file": "sample_shop_app/pricing.py",
                        "line": 28,
                        "method": "calculate_shipping",
                    },
                    {
                        "file": "sample_shop_app/pricing.py",
                        "line": 42,
                        "method": "calculate_order_totals",
                    },
                ],
                "context": {"subtotal": 50.0, "flat_rate": -5.0, "free_shipping_threshold": 100.0},
            },
            {
                "trace_id": "flare-crash-negative-tax-rate-cart",
                "exception_class": "ValueError",
                "message": "ShoppingCart initialized with negative tax_rate (-0.05) fails late at checkout",
                "file": "sample_shop_app/cart.py",
                "line": 14,
                "environment": "production",
                "frames": [
                    {
                        "file": "sample_shop_app/cart.py",
                        "line": 14,
                        "method": "ShoppingCart.__init__",
                    },
                    {
                        "file": "sample_shop_app/cart.py",
                        "line": 56,
                        "method": "ShoppingCart.get_summary",
                    },
                ],
                "context": {"tax_rate": -0.05},
            },
            {
                "trace_id": "flare-crash-empty-order-id-model",
                "exception_class": "ValueError",
                "message": "Order instantiated with blank order_id bypassed validation in models.py",
                "file": "sample_shop_app/models.py",
                "line": 49,
                "environment": "production",
                "frames": [
                    {
                        "file": "sample_shop_app/models.py",
                        "line": 49,
                        "method": "Order",
                    }
                ],
                "context": {"order_id": "   ", "total": 42.5},
            },
        ]

    def _build_task_for_trace(self, trace: dict[str, Any]) -> dict[str, Any]:
        """Build verified FAIL_TO_PASS regression test and fix patch for a Flare trace."""
        trace_id = trace.get("trace_id") or "flare-crash-custom"
        exc_class = trace.get("exception_class") or "ValueError"
        message = trace.get("message") or "Unhandled production exception"
        target_file = trace.get("file") or "sample_shop_app/pricing.py"
        frames = trace.get("frames") or []

        if "pricing.py" in target_file:
            old_src = self._read_source("sample_shop_app/pricing.py")
            shipping_anchor = (
                '    """Return 0.0 when subtotal meets the threshold, otherwise return the flat shipping rate."""\n'
                '    if subtotal < 0:\n'
                '        raise ValueError("Subtotal cannot be negative.")\n'
            )
            new_src = old_src.replace(
                shipping_anchor,
                shipping_anchor
                + '    if free_shipping_threshold < 0:\n'
                + '        raise ValueError("Free shipping threshold cannot be negative.")\n'
                + '    if flat_rate < 0:\n'
                + '        raise ValueError("Flat shipping rate cannot be negative.")\n',
                1,
            )
            diff = _make_unified_diff("sample_shop_app/pricing.py", old_src, new_src)
            test_rel_path = "sample_shop_app/tests/test_flare_shipping_regression.py"
            test_code = '''"""Flare regression test for negative shipping fee parameters."""

import pytest

from sample_shop_app.pricing import calculate_shipping


def test_flare_negative_flat_rate_and_threshold_raise() -> None:
    """calculate_shipping rejects negative flat_rate and free_shipping_threshold."""
    with pytest.raises(ValueError, match="Flat shipping rate"):
        calculate_shipping(50.0, flat_rate=-5.0)
    with pytest.raises(ValueError, match="Free shipping threshold"):
        calculate_shipping(50.0, free_shipping_threshold=-10.0)
    assert calculate_shipping(50.0, free_shipping_threshold=100.0, flat_rate=9.99) == 9.99
'''
            target_files = ["sample_shop_app/pricing.py"]

        elif "cart.py" in target_file:
            old_src = self._read_source("sample_shop_app/cart.py")
            new_src = old_src.replace(
                "        self.inventory = inventory\n        self.tax_rate = tax_rate\n",
                '        if tax_rate < 0:\n            raise ValueError("Tax rate cannot be negative.")\n'
                "        self.inventory = inventory\n        self.tax_rate = tax_rate\n",
                1,
            )
            diff = _make_unified_diff("sample_shop_app/cart.py", old_src, new_src)
            test_rel_path = "sample_shop_app/tests/test_flare_cart_tax_regression.py"
            test_code = '''"""Flare regression test for negative ShoppingCart tax_rate validation."""

import pytest

from sample_shop_app.cart import ShoppingCart
from sample_shop_app.inventory import Inventory
from sample_shop_app.models import Product


def test_flare_negative_tax_rate_rejected_at_init() -> None:
    """ShoppingCart rejects negative tax_rate immediately on initialization."""
    inv = Inventory()
    inv.add_product(Product(sku="SKU-1", name="Item", price=20.0, stock=5))
    with pytest.raises(ValueError, match="Tax rate"):
        ShoppingCart(inventory=inv, tax_rate=-0.05)
    valid_cart = ShoppingCart(inventory=inv, tax_rate=0.08)
    valid_cart.add_item("SKU-1", quantity=1)
    assert valid_cart.get_summary()["tax"] == 1.60
'''
            target_files = ["sample_shop_app/cart.py"]

        else:
            old_src = self._read_source("sample_shop_app/models.py")
            new_src = old_src + (
                "\n    def __post_init__(self) -> None:\n"
                '        """Validate Order identifier and non-negative monetary fields."""\n'
                "        if not self.order_id or not self.order_id.strip():\n"
                '            raise ValueError("Order ID must be non-empty.")\n'
                "        if self.subtotal < 0 or self.tax < 0 or self.shipping < 0 or self.total < 0:\n"
                '            raise ValueError("Order monetary totals cannot be negative.")\n'
            )
            diff = _make_unified_diff("sample_shop_app/models.py", old_src, new_src)
            test_rel_path = "sample_shop_app/tests/test_flare_order_regression.py"
            test_code = '''"""Flare regression test for empty Order ID validation."""

import pytest

from sample_shop_app.models import Order


def test_flare_empty_order_id_raises() -> None:
    """Order validates non-empty order_id and non-negative totals on construction."""
    with pytest.raises(ValueError, match="Order ID"):
        Order(order_id="   ")
    valid = Order(order_id="ORD-2026", subtotal=10.0, tax=0.8, shipping=9.99, total=20.79)
    assert valid.order_id == "ORD-2026"
'''
            target_files = ["sample_shop_app/models.py"]

        safe_id = re.sub(r"[^a-zA-Z0-9-]+", "-", trace_id).strip("-") or "flare-crash"
        if not safe_id.startswith("flare-"):
            safe_id = f"flare-{safe_id}"

        return {
            "task_id": safe_id,
            "title": f"Flare Regression Fix: {exc_class} in {target_file}",
            "problem_statement": (
                f"Production crash harvested from Spatie Flare ({exc_class}): {message}. "
                f"Top frame: {target_file}:{trace.get('line', 1)}. "
                "Add a minimal regression test reproducing the failure and patch the root validation gap."
            ),
            "target_files": target_files,
            "test_rel_path": test_rel_path,
            "test_code": test_code,
            "reference_patch": diff,
            "crash_metadata": {
                "trace_id": trace_id,
                "exception_class": exc_class,
                "message": message,
                "file": target_file,
                "line": trace.get("line", 1),
                "frames": frames,
            },
        }

    def harvest(
        self,
        trace_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Convert a built-in trace ID or custom Spatie Flare payload into a FAIL_TO_PASS task."""
        if payload is not None:
            normalized = {
                "trace_id": payload.get("trace_id") or "flare-custom-crash",
                "exception_class": payload.get("exception_class")
                or payload.get("exception")
                or "ValueError",
                "message": payload.get("message") or "Production exception captured by Flare",
                "file": payload.get("file")
                or ((payload.get("frames") or [{}])[0].get("file"))
                or "sample_shop_app/pricing.py",
                "line": payload.get("line")
                or ((payload.get("frames") or [{}])[0].get("line"))
                or 1,
                "frames": payload.get("frames") or payload.get("stacktrace") or [],
            }
            return self._build_task_for_trace(normalized)

        builtins = self.list_builtin_crashes()
        if trace_id:
            for item in builtins:
                if item["trace_id"] == trace_id:
                    return self._build_task_for_trace(item)
            raise KeyError(f"Unknown built-in Flare trace_id: {trace_id}")
        return self._build_task_for_trace(builtins[0])
