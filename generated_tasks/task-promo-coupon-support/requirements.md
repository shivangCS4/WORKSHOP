# Add promo discount coupon support with expiry and minimum order rules

- **Task ID:** `task-promo-coupon-support`
- **Category:** `Pricing`
- **Difficulty:** `Hard`
- **Target Files:** `sample_shop_app/models.py`, `sample_shop_app/pricing.py`, `sample_shop_app/cart.py`

## Problem Statement

Extend sample_shop_app to support promotional discount coupons. Add a Coupon dataclass in models.py (code, discount_percent, expires_on, min_order_total) and an optional discount field on Order, implement apply_coupon_discount in pricing.py checking expiry and minimum order subtotal, and add ShoppingCart.apply_coupon so get_summary() and checkout() apply the discount before tax and shipping.
