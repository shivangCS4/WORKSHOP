"""Domain models for products, shopping cart items, and completed orders."""

from dataclasses import dataclass, field


@dataclass
class Product:
    """Represents a sellable catalog product with unit price and available stock."""

    sku: str
    name: str
    price: float
    stock: int = 0

    def __post_init__(self) -> None:
        """Validate product attributes on initialization."""
        if not self.sku or not self.sku.strip():
            raise ValueError("Product SKU must be non-empty.")
        if not self.name or not self.name.strip():
            raise ValueError("Product name must be non-empty.")
        if self.price < 0:
            raise ValueError("Product price cannot be negative.")
        if self.stock < 0:
            raise ValueError("Product stock cannot be negative.")


@dataclass
class CartItem:
    """Represents a line item inside a shopping cart."""

    product: Product
    quantity: int

    def __post_init__(self) -> None:
        """Validate line item quantity."""
        if self.quantity <= 0:
            raise ValueError("CartItem quantity must be positive.")

    @property
    def line_total(self) -> float:
        """Return the rounded extended price for this cart line."""
        return round(self.product.price * self.quantity, 2)


@dataclass
class Order:
    """Represents a finalized customer order produced at checkout."""

    order_id: str
    items: list[CartItem] = field(default_factory=list)
    subtotal: float = 0.0
    tax: float = 0.0
    shipping: float = 0.0
    total: float = 0.0
