"""Pricing calculations for cart subtotals, taxes, shipping, and order totals."""

from sample_shop_app.models import CartItem


def calculate_subtotal(items: list[CartItem]) -> float:
    """Compute the rounded pre-tax, pre-shipping subtotal across cart items."""
    return round(sum(item.line_total for item in items), 2)


def calculate_tax(subtotal: float, tax_rate: float = 0.08) -> float:
    """Compute rounded sales tax on the given subtotal."""
    if subtotal < 0:
        raise ValueError("Subtotal cannot be negative.")
    if tax_rate < 0:
        raise ValueError("Tax rate cannot be negative.")
    return round(subtotal * tax_rate, 2)


def calculate_shipping(
    subtotal: float,
    free_shipping_threshold: float = 100.0,
    flat_rate: float = 9.99,
) -> float:
    """Return 0.0 when subtotal meets the threshold, otherwise return the flat shipping rate."""
    if subtotal < 0:
        raise ValueError("Subtotal cannot be negative.")
    if subtotal == 0 or subtotal >= free_shipping_threshold:
        return 0.0
    return round(flat_rate, 2)


def calculate_order_totals(
    items: list[CartItem],
    tax_rate: float = 0.08,
    free_shipping_threshold: float = 100.0,
    flat_rate: float = 9.99,
) -> dict[str, float]:
    """Calculate subtotal, tax, shipping, and grand total for a list of cart items."""
    subtotal = calculate_subtotal(items)
    tax = calculate_tax(subtotal, tax_rate=tax_rate)
    shipping = calculate_shipping(
        subtotal,
        free_shipping_threshold=free_shipping_threshold,
        flat_rate=flat_rate,
    )
    total = round(subtotal + tax + shipping, 2)
    return {
        "subtotal": subtotal,
        "tax": tax,
        "shipping": shipping,
        "total": total,
    }
