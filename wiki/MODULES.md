# Module & API Reference

Extracted deterministically from AST definitions (no LLM inference).

## `sample_shop_app`

- **File:** `sample_shop_app/__init__.py` (23 LOC)
- **Docstring:** Sample e-commerce shop package used as the FORGEBENCH task target codebase.
- **Internal Imports:** `sample_shop_app.cart`, `sample_shop_app.inventory`, `sample_shop_app.models`, `sample_shop_app.pricing`
- **External Imports:** None

## `sample_shop_app.cart`

- **File:** `sample_shop_app/cart.py` (95 LOC)
- **Docstring:** Shopping cart operations including item management, summaries, and checkout.
- **Internal Imports:** `sample_shop_app.inventory`, `sample_shop_app.models`, `sample_shop_app.pricing`
- **External Imports:** None

### Classes

#### `class ShoppingCart` (line 8)

Manages customer cart items backed by an Inventory instance.

- `def __init__(self, inventory: Inventory, tax_rate: float = 0.08) -> None` (L11) — Create an empty shopping cart bound to ``inventory`` and ``tax_rate``.
- `def add_item(self, sku: str, quantity: int = 1) -> CartItem` (L17) — Add ``quantity`` units of ``sku`` after checking available inventory.
- `def remove_item(self, sku: str, quantity: int | None = None) -> None` (L34) — Remove ``quantity`` units of ``sku``, or remove the line item entirely.
- `def get_items(self) -> list[CartItem]` (L49) — Return a snapshot list of current items in the cart.
- `def get_summary(self) -> dict[str, float | int]` (L53) — Compute item count and pricing breakdown for the current cart.
- `def checkout(self, order_id: str) -> Order` (L66) — Validate stock, deduct inventory, clear the cart, and return an Order.

## `sample_shop_app.inventory`

- **File:** `sample_shop_app/inventory.py` (48 LOC)
- **Docstring:** Inventory management for tracking and deducting product stock levels.
- **Internal Imports:** `sample_shop_app.models`
- **External Imports:** None

### Classes

#### `class Inventory` (line 6)

In-memory product catalog supporting stock checks, deductions, and restocks.

- `def __init__(self) -> None` (L9) — Initialize an empty SKU-indexed inventory.
- `def add_product(self, product: Product) -> None` (L13) — Register or replace a product in the inventory catalog.
- `def get_product(self, sku: str) -> Product` (L17) — Return a registered product by SKU or raise KeyError if missing.
- `def check_stock(self, sku: str, quantity: int) -> bool` (L23) — Return True if at least ``quantity`` units are available for ``sku``.
- `def deduct_stock(self, sku: str, quantity: int) -> Product` (L30) — Deduct ``quantity`` units from ``sku`` stock and return the updated product.
- `def restock(self, sku: str, quantity: int) -> Product` (L42) — Increase available stock for ``sku`` by ``quantity`` units.

## `sample_shop_app.models`

- **File:** `sample_shop_app/models.py` (54 LOC)
- **Docstring:** Domain models for products, shopping cart items, and completed orders.
- **Internal Imports:** None
- **External Imports:** `dataclasses`

### Classes

#### `class Product` (line 7)

Represents a sellable catalog product with unit price and available stock.

- `def __post_init__(self) -> None` (L15) — Validate product attributes on initialization.

#### `class CartItem` (line 28)

Represents a line item inside a shopping cart.

- `def __post_init__(self) -> None` (L34) — Validate line item quantity.
- `def line_total(self) -> float` (L40) — Return the rounded extended price for this cart line.

#### `class Order` (line 46)

Represents a finalized customer order produced at checkout.

## `sample_shop_app.pricing`

- **File:** `sample_shop_app/pricing.py` (53 LOC)
- **Docstring:** Pricing calculations for cart subtotals, taxes, shipping, and order totals.
- **Internal Imports:** `sample_shop_app.models`
- **External Imports:** None

### Functions

- `def calculate_subtotal(items: list[CartItem]) -> float` (L6) — Compute the rounded pre-tax, pre-shipping subtotal across cart items.
- `def calculate_tax(subtotal: float, tax_rate: float = 0.08) -> float` (L11) — Compute rounded sales tax on the given subtotal.
- `def calculate_shipping(subtotal: float, free_shipping_threshold: float = 100.0, flat_rate: float = 9.99) -> float` (L20) — Return 0.0 when subtotal meets the threshold, otherwise return the flat shipping rate.
- `def calculate_order_totals(items: list[CartItem], tax_rate: float = 0.08, free_shipping_threshold: float = 100.0, flat_rate: float = 9.99) -> dict[str, float]` (L33) — Calculate subtotal, tax, shipping, and grand total for a list of cart items.

## `sample_shop_app.tests.test_shop`

- **File:** `sample_shop_app/tests/test_shop.py` (112 LOC)
- **Docstring:** Unit tests for the sample_shop_app package.
- **Internal Imports:** `sample_shop_app.cart`, `sample_shop_app.inventory`, `sample_shop_app.models`, `sample_shop_app.pricing`
- **External Imports:** `pytest`

### Functions

- `def _build_inventory() -> Inventory` (L16) — Create a populated inventory fixture for shop tests.
- `def test_add_items_and_subtotal() -> None` (L24) — Adding items to the cart computes the expected line totals and subtotal.
- `def test_remove_item_partial_and_full() -> None` (L37) — Removing a partial quantity decrements it; full removal drops the item.
- `def test_pricing_tax_and_shipping_threshold() -> None` (L52) — Pricing applies 8% tax and waives shipping at or above the $100 threshold.
- `def test_inventory_stock_check_and_deduction() -> None` (L71) — Inventory verifies stock availability and raises on over-deduction.
- `def test_add_item_exceeding_stock_raises() -> None` (L85) — Adding more units than available across repeated calls raises ValueError.
- `def test_checkout_creates_order_deducts_inventory_and_clears_cart() -> None` (L95) — Checkout returns an Order, deducts stock, and clears the cart.
