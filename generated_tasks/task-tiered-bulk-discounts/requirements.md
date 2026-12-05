# Add tiered bulk quantity discounts to pricing module

- **Task ID:** `task-tiered-bulk-discounts`
- **Category:** `Pricing`
- **Difficulty:** `Hard`
- **Target Files:** `sample_shop_app/pricing.py`

## Problem Statement

Add tiered bulk quantity discount support in sample_shop_app/pricing.py. Implement calculate_bulk_discount(items) awarding 10% off line items with 5 to 9 units and 20% off line items with 10 or more units, and implement calculate_discounted_order_totals which subtracts bulk_discount before calculating tax and shipping.
