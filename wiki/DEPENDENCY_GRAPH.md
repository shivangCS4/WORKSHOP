# Dependency Graph

```mermaid
flowchart LR
    sample_shop_app["sample_shop_app"]
    sample_shop_app_cart["sample_shop_app.cart"]
    sample_shop_app_inventory["sample_shop_app.inventory"]
    sample_shop_app_models["sample_shop_app.models"]
    sample_shop_app_pricing["sample_shop_app.pricing"]
    sample_shop_app_tests_test_shop["sample_shop_app.tests.test_shop"]
    sample_shop_app --> sample_shop_app_cart
    sample_shop_app --> sample_shop_app_inventory
    sample_shop_app --> sample_shop_app_models
    sample_shop_app --> sample_shop_app_pricing
    sample_shop_app_cart --> sample_shop_app_inventory
    sample_shop_app_cart --> sample_shop_app_models
    sample_shop_app_cart --> sample_shop_app_pricing
    sample_shop_app_inventory --> sample_shop_app_models
    sample_shop_app_pricing --> sample_shop_app_models
    sample_shop_app_tests_test_shop --> sample_shop_app_cart
    sample_shop_app_tests_test_shop --> sample_shop_app_inventory
    sample_shop_app_tests_test_shop --> sample_shop_app_models
    sample_shop_app_tests_test_shop --> sample_shop_app_pricing
```

## Adjacency Matrix

| Module | Depends On (Internal) | Imported By | External Dependencies |
| --- | --- | --- | --- |
| `sample_shop_app` | `sample_shop_app.cart`, `sample_shop_app.inventory`, `sample_shop_app.models`, `sample_shop_app.pricing` | None | None |
| `sample_shop_app.cart` | `sample_shop_app.inventory`, `sample_shop_app.models`, `sample_shop_app.pricing` | `sample_shop_app`, `sample_shop_app.tests.test_shop` | None |
| `sample_shop_app.inventory` | `sample_shop_app.models` | `sample_shop_app`, `sample_shop_app.cart`, `sample_shop_app.tests.test_shop` | None |
| `sample_shop_app.models` | None | `sample_shop_app`, `sample_shop_app.cart`, `sample_shop_app.inventory`, `sample_shop_app.pricing`, `sample_shop_app.tests.test_shop` | `dataclasses` |
| `sample_shop_app.pricing` | `sample_shop_app.models` | `sample_shop_app`, `sample_shop_app.cart`, `sample_shop_app.tests.test_shop` | None |
| `sample_shop_app.tests.test_shop` | `sample_shop_app.cart`, `sample_shop_app.inventory`, `sample_shop_app.models`, `sample_shop_app.pricing` | None | `pytest` |
