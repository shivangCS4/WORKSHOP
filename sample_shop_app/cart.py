"""Shopping cart operations including item management, summaries, and checkout."""

from sample_shop_app.inventory import Inventory
from sample_shop_app.models import CartItem, Order
from sample_shop_app.pricing import calculate_order_totals


class ShoppingCart:
    """Manages customer cart items backed by an Inventory instance."""

    def __init__(self, inventory: Inventory, tax_rate: float = 0.08) -> None:
        """Create an empty shopping cart bound to ``inventory`` and ``tax_rate``."""
        self.inventory = inventory
        self.tax_rate = tax_rate
        self._items: dict[str, CartItem] = {}

    def add_item(self, sku: str, quantity: int = 1) -> CartItem:
        """Add ``quantity`` units of ``sku`` after checking available inventory."""
        if quantity <= 0:
            raise ValueError("Quantity must be positive.")
        product = self.inventory.get_product(sku)
        existing_qty = self._items[sku].quantity if sku in self._items else 0
        target_qty = existing_qty + quantity
        if not self.inventory.check_stock(sku, target_qty):
            raise ValueError(
                f"Insufficient stock for {sku}: requested {target_qty}, available {product.stock}."
            )
        if sku in self._items:
            self._items[sku].quantity = target_qty
        else:
            self._items[sku] = CartItem(product=product, quantity=quantity)
        return self._items[sku]

    def remove_item(self, sku: str, quantity: int | None = None) -> None:
        """Remove ``quantity`` units of ``sku``, or remove the line item entirely."""
        if sku not in self._items:
            raise KeyError(f"Item {sku} is not in the cart.")
        if quantity is None:
            del self._items[sku]
            return
        if quantity <= 0:
            raise ValueError("Removal quantity must be positive.")
        item = self._items[sku]
        if quantity >= item.quantity:
            del self._items[sku]
        else:
            item.quantity -= quantity

    def get_items(self) -> list[CartItem]:
        """Return a snapshot list of current items in the cart."""
        return list(self._items.values())

    def get_summary(self) -> dict[str, float | int]:
        """Compute item count and pricing breakdown for the current cart."""
        items = self.get_items()
        totals = calculate_order_totals(items, tax_rate=self.tax_rate)
        item_count = sum(item.quantity for item in items)
        return {
            "item_count": item_count,
            "subtotal": totals["subtotal"],
            "tax": totals["tax"],
            "shipping": totals["shipping"],
            "total": totals["total"],
        }

    def checkout(self, order_id: str) -> Order:
        """Validate stock, deduct inventory, clear the cart, and return an Order."""
        if not order_id or not order_id.strip():
            raise ValueError("Order ID must be non-empty.")
        items = self.get_items()
        if not items:
            raise ValueError("Cannot checkout an empty cart.")

        for item in items:
            if not self.inventory.check_stock(item.product.sku, item.quantity):
                raise ValueError(
                    f"Insufficient stock for {item.product.sku} during checkout."
                )

        totals = calculate_order_totals(items, tax_rate=self.tax_rate)
        for item in items:
            self.inventory.deduct_stock(item.product.sku, item.quantity)

        order_items = [
            CartItem(product=item.product, quantity=item.quantity) for item in items
        ]
        self._items.clear()
        return Order(
            order_id=order_id,
            items=order_items,
            subtotal=totals["subtotal"],
            tax=totals["tax"],
            shipping=totals["shipping"],
            total=totals["total"],
        )
