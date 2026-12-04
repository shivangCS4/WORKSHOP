"""Inventory management for tracking and deducting product stock levels."""

from sample_shop_app.models import Product


class Inventory:
    """In-memory product catalog supporting stock checks, deductions, and restocks."""

    def __init__(self) -> None:
        """Initialize an empty SKU-indexed inventory."""
        self._products: dict[str, Product] = {}

    def add_product(self, product: Product) -> None:
        """Register or replace a product in the inventory catalog."""
        self._products[product.sku] = product

    def get_product(self, sku: str) -> Product:
        """Return a registered product by SKU or raise KeyError if missing."""
        if sku not in self._products:
            raise KeyError(f"Unknown product SKU: {sku}")
        return self._products[sku]

    def check_stock(self, sku: str, quantity: int) -> bool:
        """Return True if at least ``quantity`` units are available for ``sku``."""
        if quantity <= 0:
            raise ValueError("Requested quantity must be positive.")
        product = self.get_product(sku)
        return product.stock >= quantity

    def deduct_stock(self, sku: str, quantity: int) -> Product:
        """Deduct ``quantity`` units from ``sku`` stock and return the updated product."""
        if quantity <= 0:
            raise ValueError("Deduction quantity must be positive.")
        product = self.get_product(sku)
        if product.stock < quantity:
            raise ValueError(
                f"Insufficient stock for {sku}: requested {quantity}, available {product.stock}."
            )
        product.stock -= quantity
        return product

    def restock(self, sku: str, quantity: int) -> Product:
        """Increase available stock for ``sku`` by ``quantity`` units."""
        if quantity <= 0:
            raise ValueError("Restock quantity must be positive.")
        product = self.get_product(sku)
        product.stock += quantity
        return product
