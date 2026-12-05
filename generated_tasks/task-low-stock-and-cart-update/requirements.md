# Add inventory low-stock alerts and cart quantity updates

- **Task ID:** `task-low-stock-and-cart-update`
- **Category:** `Validation`
- **Difficulty:** `Hard`
- **Target Files:** `sample_shop_app/inventory.py`, `sample_shop_app/cart.py`

## Problem Statement

Add Inventory.get_low_stock_products(threshold=3) in sample_shop_app/inventory.py returning products at or below the threshold sorted by SKU, and add ShoppingCart.update_quantity(sku, quantity) in sample_shop_app/cart.py to update line quantity with stock validation or remove the item when quantity is 0.
