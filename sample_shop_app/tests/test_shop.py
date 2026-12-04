"""Unit tests for the sample_shop_app package."""

import pytest

from sample_shop_app.cart import ShoppingCart
from sample_shop_app.inventory import Inventory
from sample_shop_app.models import CartItem, Order, Product
from sample_shop_app.pricing import (
    calculate_order_totals,
    calculate_shipping,
    calculate_subtotal,
    calculate_tax,
)


def _build_inventory() -> Inventory:
    """Create a populated inventory fixture for shop tests."""
    inventory = Inventory()
    inventory.add_product(Product(sku="SKU-100", name="Mechanical Keyboard", price=60.00, stock=5))
    inventory.add_product(Product(sku="SKU-200", name="USB-C Mouse", price=25.00, stock=10))
    return inventory


def test_add_items_and_subtotal() -> None:
    """Adding items to the cart computes the expected line totals and subtotal."""
    inventory = _build_inventory()
    cart = ShoppingCart(inventory=inventory)

    cart.add_item("SKU-100", quantity=1)
    cart.add_item("SKU-200", quantity=2)

    summary = cart.get_summary()
    assert summary["item_count"] == 3
    assert summary["subtotal"] == 110.00


def test_remove_item_partial_and_full() -> None:
    """Removing a partial quantity decrements it; full removal drops the item."""
    inventory = _build_inventory()
    cart = ShoppingCart(inventory=inventory)
    cart.add_item("SKU-200", quantity=4)

    cart.remove_item("SKU-200", quantity=1)
    items = cart.get_items()
    assert len(items) == 1
    assert items[0].quantity == 3

    cart.remove_item("SKU-200")
    assert cart.get_items() == []


def test_pricing_tax_and_shipping_threshold() -> None:
    """Pricing applies 8% tax and waives shipping at or above the $100 threshold."""
    keyboard = Product(sku="SKU-100", name="Mechanical Keyboard", price=60.00, stock=5)
    mouse = Product(sku="SKU-200", name="USB-C Mouse", price=25.00, stock=10)

    low_subtotal = calculate_subtotal([CartItem(product=mouse, quantity=2)])
    assert low_subtotal == 50.00
    assert calculate_tax(low_subtotal, tax_rate=0.08) == 4.00
    assert calculate_shipping(low_subtotal) == 9.99

    high_totals = calculate_order_totals([CartItem(product=keyboard, quantity=2)])
    assert high_totals == {
        "subtotal": 120.00,
        "tax": 9.60,
        "shipping": 0.00,
        "total": 129.60,
    }


def test_inventory_stock_check_and_deduction() -> None:
    """Inventory verifies stock availability and raises on over-deduction."""
    inventory = _build_inventory()

    assert inventory.check_stock("SKU-100", 5) is True
    assert inventory.check_stock("SKU-100", 6) is False

    updated = inventory.deduct_stock("SKU-100", 3)
    assert updated.stock == 2

    with pytest.raises(ValueError, match="Insufficient stock"):
        inventory.deduct_stock("SKU-100", 3)


def test_add_item_exceeding_stock_raises() -> None:
    """Adding more units than available across repeated calls raises ValueError."""
    inventory = _build_inventory()
    cart = ShoppingCart(inventory=inventory)
    cart.add_item("SKU-100", quantity=3)

    with pytest.raises(ValueError, match="Insufficient stock"):
        cart.add_item("SKU-100", quantity=3)


def test_checkout_creates_order_deducts_inventory_and_clears_cart() -> None:
    """Checkout returns an Order, deducts stock, and clears the cart."""
    inventory = _build_inventory()
    cart = ShoppingCart(inventory=inventory, tax_rate=0.08)
    cart.add_item("SKU-100", quantity=1)
    cart.add_item("SKU-200", quantity=1)

    order = cart.checkout(order_id="ORD-001")

    assert isinstance(order, Order)
    assert order.order_id == "ORD-001"
    assert order.subtotal == 85.00
    assert order.tax == 6.80
    assert order.shipping == 9.99
    assert order.total == 101.79
    assert inventory.get_product("SKU-100").stock == 4
    assert inventory.get_product("SKU-200").stock == 9
    assert cart.get_items() == []
