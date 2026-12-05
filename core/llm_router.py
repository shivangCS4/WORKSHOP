"""Dual-brain LLM router with dynamic temperature, 4k wiki budget, and style adapters."""

from __future__ import annotations

import difflib
import json
import os
from pathlib import Path
from typing import Any
import requests


MAX_ATTENTION_TOKENS = 4000
STAGE_TEMPERATURES: dict[str, float] = {
    "PROPOSE_TASK": 0.75,
    "GEN_TEST": 0.05,
    "GEN_PATCH": 0.05,
}
DEFAULT_OLLAMA_URL = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "llama3.1:8b"
DEFAULT_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_OPENROUTER_MODELS = [
    "google/gemma-4-26b-a4b-it:free",
    "openrouter/free",
]


def _estimate_tokens(text: str) -> int:
    """Estimate token count deterministically (~4 chars per token)."""
    return (len(text) + 3) // 4 if text else 0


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


class LLMRouter:
    """Routes prompts across local Ollama, cloud OpenRouter, and offline deterministic fallback."""

    def __init__(
        self,
        wiki_dir: Path | None = None,
        repo_root: Path | None = None,
        ollama_url: str | None = None,
        ollama_model: str | None = None,
        openrouter_api_key: str | None = None,
        openrouter_model: str | None = None,
        offline_only: bool = False,
    ) -> None:
        """Initialize router endpoints, temperature state, and wiki context path."""
        self.repo_root = (repo_root or Path(__file__).resolve().parent.parent).resolve()
        self.wiki_dir = (wiki_dir or self.repo_root / "wiki").resolve()
        self.ollama_url = (ollama_url or os.getenv("OLLAMA_URL") or DEFAULT_OLLAMA_URL).rstrip("/")
        self.ollama_model = ollama_model or os.getenv("OLLAMA_MODEL") or DEFAULT_OLLAMA_MODEL
        self.openrouter_api_key = openrouter_api_key or os.getenv("OPENROUTER_API_KEY", "")
        self.openrouter_model = (
            openrouter_model
            or os.getenv("OPENROUTER_MODEL")
            or DEFAULT_OPENROUTER_MODELS[0]
        )
        self.offline_only = offline_only
        self.rollback_frozen = False
        self.last_backend = "offline_deterministic"
        self._fallback_cursor = 0

    def notify_rollback(self) -> None:
        """Freeze dynamic temperature to 0.0 after a rollback event."""
        self.rollback_frozen = True

    def clear_rollback(self) -> None:
        """Restore stage-based dynamic temperature control after recovery."""
        self.rollback_frozen = False

    def get_temperature(self, stage: str) -> float:
        """Return stage temperature (0.75 propose, 0.05 gen), or 0.0 if rollback-frozen."""
        if self.rollback_frozen:
            return 0.0
        return STAGE_TEMPERATURES.get(stage, 0.05)

    def build_wiki_context(
        self,
        token_budget: int = MAX_ATTENTION_TOKENS,
        focus_files: list[str] | None = None,
    ) -> tuple[str, int]:
        """Slice compiled wiki/*.md files within a strict token attention budget."""
        priority_files = focus_files or [
            "OVERVIEW.md",
            "MODULES.md",
            "DEPENDENCY_GRAPH.md",
            "LINT_REPORT.md",
        ]
        max_chars = token_budget * 4
        chunks: list[str] = []
        used_chars = 0

        for filename in priority_files:
            path = self.wiki_dir / filename
            if not path.exists():
                continue
            content = path.read_text(encoding="utf-8").strip()
            if not content:
                continue
            header = f"\n<!-- {filename} -->\n"
            remaining = max_chars - used_chars
            if remaining <= len(header) + 32:
                break
            slice_limit = remaining - len(header)
            if len(content) > slice_limit:
                content = content[: max(0, slice_limit - 18)].rstrip() + "\n...[truncated]"
            block = f"{header}{content}"
            chunks.append(block)
            used_chars += len(block)

        combined = "\n".join(chunks).strip()
        return combined, _estimate_tokens(combined)

    def adapt_prompt(self, prompt: str, style_mode: str = "strict_json") -> str:
        """Apply style_mode instructions ('strict_json' or 'founder_hinglish')."""
        if style_mode == "strict_json":
            return (
                "SYSTEM: Output ONLY valid JSON with no markdown fences or commentary.\n"
                + prompt
            )
        if style_mode == "founder_hinglish":
            return (
                "SYSTEM: Respond crisply in founder-friendly Hinglish (Roman Hindi + English tech terms).\n"
                + prompt
            )
        return prompt

    def explain(self, message: str, style_mode: str = "founder_hinglish") -> str:
        """Format a human-facing status message using the requested style adapter."""
        if style_mode == "founder_hinglish":
            return f"[FORGEBENCH Update] Bhai, status clear hai: {message}"
        return message

    def _call_ollama(self, prompt: str, temperature: float) -> str | None:
        """Attempt generation via local Ollama /api/generate endpoint."""
        try:
            resp = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.ollama_model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": temperature},
                },
                timeout=8,
            )
            if resp.status_code == 200:
                text = resp.json().get("response", "").strip()
                if text:
                    self.last_backend = f"ollama:{self.ollama_model}"
                    return text
        except Exception:
            return None
        return None

    def _call_openrouter(self, prompt: str, temperature: float) -> str | None:
        """Attempt generation via OpenRouter chat completions when API key is set."""
        if not self.openrouter_api_key:
            return None
        models_to_try = [self.openrouter_model] + [
            m for m in DEFAULT_OPENROUTER_MODELS if m != self.openrouter_model
        ]
        for model in models_to_try:
            try:
                resp = requests.post(
                    DEFAULT_OPENROUTER_URL,
                    headers={
                        "Authorization": f"Bearer {self.openrouter_api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model,
                        "temperature": temperature,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                    timeout=12,
                )
                if resp.status_code == 200:
                    choices = resp.json().get("choices", [])
                    if choices:
                        content = choices[0].get("message", {}).get("content", "").strip()
                        if content:
                            self.last_backend = f"openrouter:{model}"
                            return content
            except Exception:
                continue
        return None

    def _complete_json(self, prompt: str, stage: str, style_mode: str = "strict_json") -> dict[str, Any] | None:
        """Try Ollama then OpenRouter and parse strict JSON if available."""
        if self.offline_only:
            return None
        temperature = self.get_temperature(stage)
        adapted = self.adapt_prompt(prompt, style_mode=style_mode)
        raw = self._call_ollama(adapted, temperature) or self._call_openrouter(adapted, temperature)
        if not raw:
            return None
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            cleaned = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])
        try:
            parsed = json.loads(cleaned)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None

    def _read_target_source(self, rel_path: str) -> str:
        """Read a source file relative to repo_root for deterministic diff generation."""
        path = self.repo_root / rel_path
        if path.exists():
            return path.read_text(encoding="utf-8")
        return ""

    def _offline_task_catalog(self) -> list[dict[str, Any]]:
        """Build deterministic, verified multi-task blueprints against sample_shop_app."""
        models_src = self._read_target_source("sample_shop_app/models.py")
        pricing_src = self._read_target_source("sample_shop_app/pricing.py")
        cart_src = self._read_target_source("sample_shop_app/cart.py")
        inventory_src = self._read_target_source("sample_shop_app/inventory.py")

        # --- Task 1: Promo / Coupon Code Support ---
        t1_models = models_src.replace(
            "from dataclasses import dataclass, field\n",
            "from dataclasses import dataclass, field\nfrom datetime import date\n",
            1,
        ).replace(
            "    shipping: float = 0.0\n    total: float = 0.0",
            "    shipping: float = 0.0\n    discount: float = 0.0\n    total: float = 0.0\n\n\n"
            "@dataclass\nclass Coupon:\n"
            '    """Represents a promotional discount coupon with expiry and minimum order subtotal."""\n\n'
            "    code: str\n"
            "    discount_percent: float\n"
            "    expires_on: date\n"
            "    min_order_total: float = 0.0\n\n"
            "    def __post_init__(self) -> None:\n"
            '        """Validate coupon fields on initialization."""\n'
            "        if not self.code or not self.code.strip():\n"
            '            raise ValueError("Coupon code must be non-empty.")\n'
            "        if self.discount_percent <= 0 or self.discount_percent > 100:\n"
            '            raise ValueError("Coupon discount_percent must be in (0, 100].")\n'
            "        if self.min_order_total < 0:\n"
            '            raise ValueError("Coupon min_order_total cannot be negative.")',
            1,
        )
        t1_pricing = pricing_src.replace(
            "from sample_shop_app.models import CartItem\n",
            "from datetime import date\n\nfrom sample_shop_app.models import CartItem, Coupon\n",
            1,
        ) + (
            "\n\ndef apply_coupon_discount(\n"
            "    subtotal: float,\n"
            "    coupon: Coupon,\n"
            "    today: date | None = None,\n"
            ") -> float:\n"
            '    """Validate coupon expiry and minimum order threshold, returning rounded discount."""\n'
            "    check_date = today or date.today()\n"
            "    if coupon.expires_on < check_date:\n"
            '        raise ValueError(f"Coupon {coupon.code} has expired.")\n'
            "    if subtotal < coupon.min_order_total:\n"
            "        raise ValueError(\n"
            '            f"Order subtotal {subtotal} is below minimum {coupon.min_order_total} for coupon {coupon.code}."\n'
            "        )\n"
            "    return round(subtotal * (coupon.discount_percent / 100.0), 2)\n"
        )
        t1_cart = (
            cart_src.replace(
                "from sample_shop_app.inventory import Inventory\n"
                "from sample_shop_app.models import CartItem, Order\n"
                "from sample_shop_app.pricing import calculate_order_totals\n",
                "from datetime import date\n\n"
                "from sample_shop_app.inventory import Inventory\n"
                "from sample_shop_app.models import CartItem, Coupon, Order\n"
                "from sample_shop_app.pricing import (\n"
                "    apply_coupon_discount,\n"
                "    calculate_order_totals,\n"
                "    calculate_shipping,\n"
                "    calculate_subtotal,\n"
                "    calculate_tax,\n"
                ")\n",
                1,
            )
            .replace(
                "        self._items: dict[str, CartItem] = {}\n",
                "        self._items: dict[str, CartItem] = {}\n        self._coupon: Coupon | None = None\n        self._coupon_date: date | None = None\n",
                1,
            )
            .replace(
                "    def get_items(self) -> list[CartItem]:\n",
                "    def apply_coupon(self, coupon: Coupon, today: date | None = None) -> float:\n"
                '        """Validate and attach a promotional coupon to the cart, returning discount amount."""\n'
                "        subtotal = calculate_subtotal(self.get_items())\n"
                "        discount = apply_coupon_discount(subtotal, coupon, today=today)\n"
                "        self._coupon = coupon\n"
                "        self._coupon_date = today\n"
                "        return discount\n\n"
                "    def get_items(self) -> list[CartItem]:\n",
                1,
            )
            .replace(
                "    def get_summary(self) -> dict[str, float | int]:\n"
                '        """Compute item count and pricing breakdown for the current cart."""\n'
                "        items = self.get_items()\n"
                "        totals = calculate_order_totals(items, tax_rate=self.tax_rate)\n"
                "        item_count = sum(item.quantity for item in items)\n"
                "        return {\n"
                '            "item_count": item_count,\n'
                '            "subtotal": totals["subtotal"],\n'
                '            "tax": totals["tax"],\n'
                '            "shipping": totals["shipping"],\n'
                '            "total": totals["total"],\n'
                "        }\n",
                "    def _compute_totals(self, items: list[CartItem]) -> dict[str, float]:\n"
                '        """Compute order totals factoring in any applied promotional coupon."""\n'
                "        if self._coupon is None:\n"
                "            totals = calculate_order_totals(items, tax_rate=self.tax_rate)\n"
                '            return {**totals, "discount": 0.0}\n'
                "        subtotal = calculate_subtotal(items)\n"
                "        discount = apply_coupon_discount(subtotal, self._coupon, today=self._coupon_date)\n"
                "        discounted_subtotal = round(max(0.0, subtotal - discount), 2)\n"
                "        tax = calculate_tax(discounted_subtotal, tax_rate=self.tax_rate)\n"
                "        shipping = calculate_shipping(discounted_subtotal)\n"
                "        total = round(discounted_subtotal + tax + shipping, 2)\n"
                "        return {\n"
                '            "subtotal": subtotal,\n'
                '            "discount": discount,\n'
                '            "tax": tax,\n'
                '            "shipping": shipping,\n'
                '            "total": total,\n'
                "        }\n\n"
                "    def get_summary(self) -> dict[str, float | int]:\n"
                '        """Compute item count and pricing breakdown for the current cart."""\n'
                "        items = self.get_items()\n"
                "        totals = self._compute_totals(items)\n"
                "        item_count = sum(item.quantity for item in items)\n"
                "        return {\n"
                '            "item_count": item_count,\n'
                '            "subtotal": totals["subtotal"],\n'
                '            "discount": totals["discount"],\n'
                '            "tax": totals["tax"],\n'
                '            "shipping": totals["shipping"],\n'
                '            "total": totals["total"],\n'
                "        }\n",
                1,
            )
            .replace(
                "        totals = calculate_order_totals(items, tax_rate=self.tax_rate)\n"
                "        for item in items:\n"
                "            self.inventory.deduct_stock(item.product.sku, item.quantity)\n\n"
                "        order_items = [\n"
                "            CartItem(product=item.product, quantity=item.quantity) for item in items\n"
                "        ]\n"
                "        self._items.clear()\n"
                "        return Order(\n"
                "            order_id=order_id,\n"
                "            items=order_items,\n"
                '            subtotal=totals["subtotal"],\n'
                '            tax=totals["tax"],\n'
                '            shipping=totals["shipping"],\n'
                '            total=totals["total"],\n'
                "        )",
                "        totals = self._compute_totals(items)\n"
                "        for item in items:\n"
                "            self.inventory.deduct_stock(item.product.sku, item.quantity)\n\n"
                "        order_items = [\n"
                "            CartItem(product=item.product, quantity=item.quantity) for item in items\n"
                "        ]\n"
                "        self._items.clear()\n"
                "        self._coupon = None\n"
                "        self._coupon_date = None\n"
                "        return Order(\n"
                "            order_id=order_id,\n"
                "            items=order_items,\n"
                '            subtotal=totals["subtotal"],\n'
                '            tax=totals["tax"],\n'
                '            shipping=totals["shipping"],\n'
                '            discount=totals["discount"],\n'
                '            total=totals["total"],\n'
                "        )",
                1,
            )
        )
        t1_diff = (
            _make_unified_diff("sample_shop_app/models.py", models_src, t1_models)
            + _make_unified_diff("sample_shop_app/pricing.py", pricing_src, t1_pricing)
            + _make_unified_diff("sample_shop_app/cart.py", cart_src, t1_cart)
        )
        t1_test = '''"""FAIL_TO_PASS verification tests for promo coupon code support."""

from datetime import date
import pytest

from sample_shop_app.cart import ShoppingCart
from sample_shop_app.inventory import Inventory
from sample_shop_app.models import Coupon, Product


def test_coupon_applies_valid_discount_and_checkout() -> None:
    """Valid non-expired coupon meeting min_order_total reduces checkout total."""
    inv = Inventory()
    inv.add_product(Product(sku="KB-1", name="Keyboard", price=100.0, stock=5))
    cart = ShoppingCart(inventory=inv, tax_rate=0.08)
    cart.add_item("KB-1", quantity=1)

    coupon = Coupon(code="SAVE20", discount_percent=20.0, expires_on=date(2030, 1, 1), min_order_total=50.0)
    discount = cart.apply_coupon(coupon, today=date(2026, 12, 4))
    assert discount == 20.00

    order = cart.checkout("ORD-COUPON-1")
    assert order.discount == 20.00
    assert order.tax == 6.40
    assert order.shipping == 9.99
    assert order.total == 96.39


def test_coupon_rejects_expired_and_below_minimum() -> None:
    """Expired coupons or subtotals below min_order_total raise ValueError."""
    inv = Inventory()
    inv.add_product(Product(sku="MS-1", name="Mouse", price=25.0, stock=5))
    cart = ShoppingCart(inventory=inv)
    cart.add_item("MS-1", quantity=1)

    expired = Coupon(code="OLD10", discount_percent=10.0, expires_on=date(2020, 1, 1))
    with pytest.raises(ValueError, match="expired"):
        cart.apply_coupon(expired, today=date(2026, 12, 4))

    high_min = Coupon(code="BIG50", discount_percent=10.0, expires_on=date(2030, 1, 1), min_order_total=50.0)
    with pytest.raises(ValueError, match="minimum"):
        cart.apply_coupon(high_min, today=date(2026, 12, 4))

    with pytest.raises(ValueError, match="discount_percent"):
        Coupon(code="ZERO", discount_percent=0.0, expires_on=date(2030, 1, 1))
    full_off = Coupon(code="FREE100", discount_percent=100.0, expires_on=date(2030, 1, 1))
    assert full_off.discount_percent == 100.0
'''

        # --- Task 2: Tiered Bulk Quantity Discounts ---
        t2_pricing = pricing_src + (
            "\n\ndef calculate_bulk_discount(items: list[CartItem]) -> float:\n"
            '    """Compute tiered bulk discount: 10% for 5-9 units, 20% for 10+ units per line."""\n'
            "    total_discount = 0.0\n"
            "    for item in items:\n"
            "        if item.quantity >= 10:\n"
            "            total_discount += item.line_total * 0.20\n"
            "        elif item.quantity >= 5:\n"
            "            total_discount += item.line_total * 0.10\n"
            "    return round(total_discount, 2)\n\n\n"
            "def calculate_discounted_order_totals(\n"
            "    items: list[CartItem],\n"
            "    tax_rate: float = 0.08,\n"
            "    free_shipping_threshold: float = 100.0,\n"
            "    flat_rate: float = 9.99,\n"
            ") -> dict[str, float]:\n"
            '    """Calculate order totals after applying tiered bulk quantity discounts."""\n'
            "    subtotal = calculate_subtotal(items)\n"
            "    bulk_discount = calculate_bulk_discount(items)\n"
            "    net_subtotal = round(max(0.0, subtotal - bulk_discount), 2)\n"
            "    tax = calculate_tax(net_subtotal, tax_rate=tax_rate)\n"
            "    shipping = calculate_shipping(\n"
            "        net_subtotal,\n"
            "        free_shipping_threshold=free_shipping_threshold,\n"
            "        flat_rate=flat_rate,\n"
            "    )\n"
            "    total = round(net_subtotal + tax + shipping, 2)\n"
            "    return {\n"
            '        "subtotal": subtotal,\n'
            '        "bulk_discount": bulk_discount,\n'
            '        "tax": tax,\n'
            '        "shipping": shipping,\n'
            '        "total": total,\n'
            "    }\n"
        )
        t2_diff = _make_unified_diff("sample_shop_app/pricing.py", pricing_src, t2_pricing)
        t2_test = '''"""FAIL_TO_PASS verification tests for tiered bulk quantity discounts."""

from sample_shop_app.models import CartItem, Product
from sample_shop_app.pricing import calculate_bulk_discount, calculate_discounted_order_totals


def test_tiered_bulk_discount_rates() -> None:
    """Bulk discount applies 0% (<5), 10% (5-9), and 20% (10+) per line item."""
    cable = Product(sku="CBL-1", name="USB Cable", price=10.0, stock=50)
    assert calculate_bulk_discount([CartItem(product=cable, quantity=4)]) == 0.00
    assert calculate_bulk_discount([CartItem(product=cable, quantity=5)]) == 5.00
    assert calculate_bulk_discount([CartItem(product=cable, quantity=10)]) == 20.00


def test_discounted_order_totals_with_bulk_tier() -> None:
    """Order totals deduct bulk discount before calculating tax and shipping."""
    cable = Product(sku="CBL-1", name="USB Cable", price=10.0, stock=50)
    totals = calculate_discounted_order_totals([CartItem(product=cable, quantity=10)], tax_rate=0.08)
    assert totals == {
        "subtotal": 100.00,
        "bulk_discount": 20.00,
        "tax": 6.40,
        "shipping": 9.99,
        "total": 96.39,
    }
'''

        # --- Task 3: Low-Stock Alerts & Cart Quantity Update ---
        t3_inventory = inventory_src + (
            "\n\n    def get_low_stock_products(self, threshold: int = 3) -> list[Product]:\n"
            '        """Return products whose stock is at or below ``threshold``, sorted by SKU."""\n'
            "        if threshold < 0:\n"
            '            raise ValueError("Low-stock threshold cannot be negative.")\n'
            "        return sorted(\n"
            "            (p for p in self._products.values() if p.stock <= threshold),\n"
            "            key=lambda p: p.sku,\n"
            "        )\n"
        )
        t3_cart = cart_src.replace(
            "    def get_items(self) -> list[CartItem]:\n",
            "    def update_quantity(self, sku: str, quantity: int) -> CartItem | None:\n"
            '        """Set cart line quantity for ``sku``, removing the item when quantity is 0."""\n'
            "        if sku not in self._items:\n"
            '            raise KeyError(f"Item {sku} is not in the cart.")\n'
            "        if quantity < 0:\n"
            '            raise ValueError("Quantity cannot be negative.")\n'
            "        if quantity == 0:\n"
            "            del self._items[sku]\n"
            "            return None\n"
            "        product = self.inventory.get_product(sku)\n"
            "        if not self.inventory.check_stock(sku, quantity):\n"
            "            raise ValueError(\n"
            '                f"Insufficient stock for {sku}: requested {quantity}, available {product.stock}."\n'
            "            )\n"
            "        self._items[sku].quantity = quantity\n"
            "        return self._items[sku]\n\n"
            "    def get_items(self) -> list[CartItem]:\n",
            1,
        )
        t3_diff = (
            _make_unified_diff("sample_shop_app/inventory.py", inventory_src, t3_inventory)
            + _make_unified_diff("sample_shop_app/cart.py", cart_src, t3_cart)
        )
        t3_test = '''"""FAIL_TO_PASS verification tests for inventory low-stock alerts and cart updates."""

import pytest

from sample_shop_app.cart import ShoppingCart
from sample_shop_app.inventory import Inventory
from sample_shop_app.models import Product


def test_inventory_low_stock_alert_filtering() -> None:
    """get_low_stock_products returns products at or below threshold sorted by SKU."""
    inv = Inventory()
    inv.add_product(Product(sku="SKU-B", name="Hub", price=30.0, stock=2))
    inv.add_product(Product(sku="SKU-A", name="Stand", price=40.0, stock=3))
    inv.add_product(Product(sku="SKU-C", name="Desk", price=200.0, stock=8))

    low = inv.get_low_stock_products(threshold=3)
    assert [p.sku for p in low] == ["SKU-A", "SKU-B"]


def test_cart_update_quantity_and_zero_removal() -> None:
    """update_quantity validates stock, updates quantity, and removes on zero."""
    inv = Inventory()
    inv.add_product(Product(sku="SKU-1", name="Webcam", price=50.0, stock=4))
    cart = ShoppingCart(inventory=inv)
    cart.add_item("SKU-1", quantity=1)

    updated = cart.update_quantity("SKU-1", 3)
    assert updated is not None and updated.quantity == 3

    with pytest.raises(ValueError, match="Insufficient stock"):
        cart.update_quantity("SKU-1", 5)

    assert cart.update_quantity("SKU-1", 0) is None
    assert cart.get_items() == []
'''

        # --- Task 4: Batch Inventory Registration & Express Shipping Calculation ---
        t4_inventory = inventory_src + (
            "\n\n    def register_products(self, products: list[Product], allow_overwrite: bool = False) -> int:\n"
            '        """Batch-register products, raising ValueError on duplicate SKUs unless allow_overwrite=True."""\n'
            "        count = 0\n"
            "        for product in products:\n"
            "            if not allow_overwrite and product.sku in self._products:\n"
            '                raise ValueError(f"Duplicate SKU registration rejected: {product.sku}")\n'
            "            self._products[product.sku] = product\n"
            "            count += 1\n"
            "        return count\n"
        )
        t4_pricing = pricing_src + (
            "\n\ndef calculate_express_shipping(subtotal: float, weight_kg: float) -> float:\n"
            '    """Compute weight-tiered express shipping fee, waived above $250 subtotal."""\n'
            "    if subtotal < 0 or weight_kg <= 0:\n"
            '        raise ValueError("Subtotal must be non-negative and weight_kg must be positive.")\n'
            "    if subtotal >= 250.0:\n"
            "        return 0.0\n"
            "    return round(14.99 + (weight_kg * 2.50), 2)\n"
        )
        t4_diff = (
            _make_unified_diff("sample_shop_app/inventory.py", inventory_src, t4_inventory)
            + _make_unified_diff("sample_shop_app/pricing.py", pricing_src, t4_pricing)
        )
        t4_test = '''"""FAIL_TO_PASS verification tests for batch product registration and express shipping."""

import pytest

from sample_shop_app.inventory import Inventory
from sample_shop_app.models import Product
from sample_shop_app.pricing import calculate_express_shipping


def test_inventory_register_products_duplicate_guard() -> None:
    """register_products enforces duplicate SKU protection unless allow_overwrite=True."""
    inv = Inventory()
    p1 = Product(sku="BATCH-1", name="Dock", price=120.0, stock=4)
    p2 = Product(sku="BATCH-2", name="Stand", price=45.0, stock=6)
    assert inv.register_products([p1, p2]) == 2

    dup = Product(sku="BATCH-1", name="Dock Pro", price=140.0, stock=2)
    with pytest.raises(ValueError, match="Duplicate SKU"):
        inv.register_products([dup])

    assert inv.register_products([dup], allow_overwrite=True) == 1
    assert inv.get_product("BATCH-1").price == 140.0


def test_express_shipping_weight_and_free_threshold() -> None:
    """Express shipping calculates base + weight rate and waives fee at >= $250."""
    assert calculate_express_shipping(subtotal=100.0, weight_kg=2.0) == 19.99
    assert calculate_express_shipping(subtotal=250.0, weight_kg=2.0) == 0.0
    with pytest.raises(ValueError):
        calculate_express_shipping(subtotal=100.0, weight_kg=0.0)
'''

        return [
            {
                "task_id": "task-promo-coupon-support",
                "title": "Add promo discount coupon support with expiry and minimum order rules",
                "problem_statement": (
                    "Extend sample_shop_app to support promotional discount coupons. "
                    "Add a Coupon dataclass in models.py (code, discount_percent, expires_on, min_order_total) "
                    "and an optional discount field on Order, implement apply_coupon_discount in pricing.py "
                    "checking expiry and minimum order subtotal, and add ShoppingCart.apply_coupon so "
                    "get_summary() and checkout() apply the discount before tax and shipping."
                ),
                "target_files": [
                    "sample_shop_app/models.py",
                    "sample_shop_app/pricing.py",
                    "sample_shop_app/cart.py",
                ],
                "test_rel_path": "sample_shop_app/tests/test_generated_coupon.py",
                "test_code": t1_test,
                "reference_patch": t1_diff,
            },
            {
                "task_id": "task-tiered-bulk-discounts",
                "title": "Add tiered bulk quantity discounts to pricing module",
                "problem_statement": (
                    "Add tiered bulk quantity discount support in sample_shop_app/pricing.py. "
                    "Implement calculate_bulk_discount(items) awarding 10% off line items with 5 to 9 units "
                    "and 20% off line items with 10 or more units, and implement calculate_discounted_order_totals "
                    "which subtracts bulk_discount before calculating tax and shipping."
                ),
                "target_files": ["sample_shop_app/pricing.py"],
                "test_rel_path": "sample_shop_app/tests/test_generated_bulk_discount.py",
                "test_code": t2_test,
                "reference_patch": t2_diff,
            },
            {
                "task_id": "task-low-stock-and-cart-update",
                "title": "Add inventory low-stock alerts and cart quantity updates",
                "problem_statement": (
                    "Add Inventory.get_low_stock_products(threshold=3) in sample_shop_app/inventory.py "
                    "returning products at or below the threshold sorted by SKU, and add "
                    "ShoppingCart.update_quantity(sku, quantity) in sample_shop_app/cart.py to update "
                    "line quantity with stock validation or remove the item when quantity is 0."
                ),
                "target_files": ["sample_shop_app/inventory.py", "sample_shop_app/cart.py"],
                "test_rel_path": "sample_shop_app/tests/test_generated_inventory_cart.py",
                "test_code": t3_test,
                "reference_patch": t3_diff,
            },
            {
                "task_id": "task-batch-register-and-express-shipping",
                "title": "Add batch SKU duplicate guard and weight-based express shipping",
                "problem_statement": (
                    "Add Inventory.register_products(products, allow_overwrite=False) in "
                    "sample_shop_app/inventory.py to batch-register products while rejecting duplicate SKUs, "
                    "and add calculate_express_shipping(subtotal, weight_kg) in sample_shop_app/pricing.py "
                    "charging 14.99 + 2.50/kg and waiving the fee when subtotal >= 250.0."
                ),
                "target_files": ["sample_shop_app/inventory.py", "sample_shop_app/pricing.py"],
                "test_rel_path": "sample_shop_app/tests/test_generated_batch_shipping.py",
                "test_code": t4_test,
                "reference_patch": t4_diff,
            },
        ]

    def propose_task(
        self,
        style_mode: str = "strict_json",
        guardrails: list[str] | None = None,
        task_index: int | None = None,
    ) -> dict[str, Any]:
        """Propose a realistic coding task using wiki context within the 4k token budget."""
        wiki_ctx, tokens = self.build_wiki_context(token_budget=MAX_ATTENTION_TOKENS)
        guardrail_text = "\n".join(f"- {g}" for g in (guardrails or [])[:3])
        prompt = (
            f"Wiki Context ({tokens} tokens):\n{wiki_ctx}\n\n"
            f"Active Guardrails:\n{guardrail_text}\n\n"
            "Propose one realistic coding task for sample_shop_app as JSON with keys: "
            "task_id, title, problem_statement, target_files."
        )
        remote = self._complete_json(prompt, stage="PROPOSE_TASK", style_mode=style_mode)
        catalog = self._offline_task_catalog()
        idx = self._fallback_cursor if task_index is None else task_index
        if task_index is None:
            self._fallback_cursor += 1
        fallback = catalog[idx % len(catalog)]

        if remote and {"task_id", "problem_statement"}.issubset(remote.keys()):
            return {**fallback, **remote, "_blueprint": fallback}
        self.last_backend = "offline_deterministic"
        return {**fallback, "_blueprint": fallback}

    def generate_test(
        self,
        proposal: dict[str, Any],
        guardrails: list[str] | None = None,
        style_mode: str = "strict_json",
    ) -> dict[str, str]:
        """Generate isolated FAIL_TO_PASS pytest code at low temperature."""
        blueprint = proposal.get("_blueprint") or {}
        if not self.offline_only:
            wiki_ctx, _ = self.build_wiki_context(token_budget=MAX_ATTENTION_TOKENS)
            prompt = (
                f"Wiki:\n{wiki_ctx}\nTask:\n{proposal.get('problem_statement')}\n"
                f"Guardrails:\n{guardrails or []}\n"
                "Return JSON with test_rel_path and test_code."
            )
            remote = self._complete_json(prompt, stage="GEN_TEST", style_mode=style_mode)
            if remote and remote.get("test_code") and remote.get("test_rel_path"):
                return {
                    "test_rel_path": str(remote["test_rel_path"]),
                    "test_code": str(remote["test_code"]),
                }
        return {
            "test_rel_path": str(proposal.get("test_rel_path") or blueprint["test_rel_path"]),
            "test_code": str(proposal.get("test_code") or blueprint["test_code"]),
        }

    def generate_patch(
        self,
        proposal: dict[str, Any],
        guardrails: list[str] | None = None,
        style_mode: str = "strict_json",
    ) -> str:
        """Generate a unified git diff reference patch at deterministic temperature."""
        blueprint = proposal.get("_blueprint") or {}
        if not self.offline_only:
            wiki_ctx, _ = self.build_wiki_context(token_budget=MAX_ATTENTION_TOKENS)
            prompt = (
                f"Wiki:\n{wiki_ctx}\nTask:\n{proposal.get('problem_statement')}\n"
                f"Guardrails:\n{guardrails or []}\n"
                "Return JSON with reference_patch (unified git diff)."
            )
            remote = self._complete_json(prompt, stage="GEN_PATCH", style_mode=style_mode)
            if remote and remote.get("reference_patch"):
                return str(remote["reference_patch"])
        return str(proposal.get("reference_patch") or blueprint["reference_patch"])
