"""FAIL_TO_PASS verification tests for inventory low-stock alerts and cart updates."""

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
