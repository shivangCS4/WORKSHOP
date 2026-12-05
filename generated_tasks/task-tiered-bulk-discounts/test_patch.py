"""FAIL_TO_PASS verification tests for tiered bulk quantity discounts."""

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
