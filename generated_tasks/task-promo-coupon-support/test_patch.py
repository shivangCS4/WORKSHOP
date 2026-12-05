"""FAIL_TO_PASS verification tests for promo coupon code support."""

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
