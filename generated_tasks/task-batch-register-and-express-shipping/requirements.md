# Add batch SKU duplicate guard and weight-based express shipping

- **Task ID:** `task-batch-register-and-express-shipping`
- **Category:** `Pricing`
- **Difficulty:** `Hard`
- **Target Files:** `sample_shop_app/inventory.py`, `sample_shop_app/pricing.py`

## Problem Statement

Add Inventory.register_products(products, allow_overwrite=False) in sample_shop_app/inventory.py to batch-register products while rejecting duplicate SKUs, and add calculate_express_shipping(subtotal, weight_kg) in sample_shop_app/pricing.py charging 14.99 + 2.50/kg and waiving the fee when subtotal >= 250.0.
