"""FAIL_TO_PASS verification tests for batch product registration and express shipping."""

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
