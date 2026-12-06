import codeGraphRaw from "./codeGraphFallback.json";
import type {
  CodeGraphPayload,
  ImpeccableAuditPayload,
  ParallelDispatchPayload,
  SessionForensicsPayload,
  SkillsInventory,
  StudioTaskBundle,
  SuperpowersV7Inventory,
  TelemetryPayload,
  VerificationComponentReport,
} from "./types";

export const FALLBACK_CODE_GRAPH = codeGraphRaw as CodeGraphPayload;

export const FALLBACK_SKILLS: SkillsInventory = {
  skills_count: 6,
  mcp_count: 4,
  skills: [
    {
      name: "superpowers",
      display_name: "superpowers",
      description: "Strict TDD, brainstorming, and verification-before-completion workflow bundle (15 sub-skills).",
      path: ".agents/skills/superpowers",
      has_skill_md: false,
      sub_skill_count: 15,
    },
    {
      name: "impeccable",
      display_name: "impeccable",
      description: "Anti-slop UI craft, typography, color contrast, and layout discipline bundle (27 sub-skills).",
      path: ".agents/skills/impeccable",
      has_skill_md: false,
      sub_skill_count: 27,
    },
    {
      name: "understand-anything",
      display_name: "understand-anything",
      description: "AST codebase knowledge graph parser & dependency topology analyzer (9 sub-skills).",
      path: ".agents/skills/understand-anything",
      has_skill_md: false,
      sub_skill_count: 9,
    },
    {
      name: "mutation-testing",
      display_name: "mutation-testing",
      description: "Verify generated tests by injecting deterministic AST mutations and confirming mutant kill rate.",
      path: ".agents/skills/mutation-testing",
      has_skill_md: true,
      sub_skill_count: 0,
    },
    {
      name: "git-worktree-guard",
      display_name: "git-worktree-guard",
      description: "Enforce isolated git worktree execution so main working tree is never modified or reset.",
      path: ".agents/skills/git-worktree-guard",
      has_skill_md: true,
      sub_skill_count: 0,
    },
    {
      name: "flare-crash-harvester",
      display_name: "flare-crash-harvester",
      description: "Convert Spatie Flare production stack traces into reproducible FAIL_TO_PASS regression tasks.",
      path: ".agents/skills/flare-crash-harvester",
      has_skill_md: true,
      sub_skill_count: 0,
    },
  ],
  mcp_servers: [
    { name: "context7", command: "npx", args: ["-y", "@upstash/context7-mcp"], env_keys: [] },
    { name: "spatie-flare", command: "npx", args: ["-y", "@spatie/flare-mcp"], env_keys: [] },
    {
      name: "n8n-mcp",
      command: "npx",
      args: ["-y", "n8n-mcp"],
      env_keys: ["LOG_LEVEL", "MCP_MODE"],
    },
    {
      name: "sequential-thinking",
      command: "npx",
      args: ["-y", "@modelcontextprotocol/server-sequential-thinking"],
      env_keys: [],
    },
  ],
  superpowers_v7: {
    version: "7.0.2",
    total_sub_skills: 15,
    categories: {
      Testing: ["test-driven-development", "verification-before-completion"],
      Debugging: ["systematic-debugging", "diagnosing-superpowers"],
      Collaboration: [
        "brainstorming",
        "dispatching-parallel-agents",
        "executing-plans",
        "finishing-a-development-branch",
        "receiving-code-review",
        "requesting-code-review",
        "subagent-driven-development",
        "using-git-worktrees",
        "writing-plans",
      ],
      Meta: ["using-superpowers", "writing-skills"],
    },
    sub_skills: [
      { name: "test-driven-development", display_name: "test-driven-development", category: "Testing" },
      { name: "verification-before-completion", display_name: "verification-before-completion", category: "Testing" },
      { name: "systematic-debugging", display_name: "systematic-debugging", category: "Debugging" },
      { name: "diagnosing-superpowers", display_name: "diagnosing-superpowers", category: "Debugging" },
      { name: "brainstorming", display_name: "brainstorming", category: "Collaboration" },
      { name: "dispatching-parallel-agents", display_name: "dispatching-parallel-agents", category: "Collaboration" },
      { name: "executing-plans", display_name: "executing-plans", category: "Collaboration" },
      { name: "finishing-a-development-branch", display_name: "finishing-a-development-branch", category: "Collaboration" },
      { name: "receiving-code-review", display_name: "receiving-code-review", category: "Collaboration" },
      { name: "requesting-code-review", display_name: "requesting-code-review", category: "Collaboration" },
      { name: "subagent-driven-development", display_name: "subagent-driven-development", category: "Collaboration" },
      { name: "using-git-worktrees", display_name: "using-git-worktrees", category: "Collaboration" },
      { name: "writing-plans", display_name: "writing-plans", category: "Collaboration" },
      { name: "using-superpowers", display_name: "using-superpowers", category: "Meta" },
      { name: "writing-skills", display_name: "writing-skills", category: "Meta" },
    ],
  },
};

export const FALLBACK_SUPERPOWERS_V7: SuperpowersV7Inventory =
  FALLBACK_SKILLS.superpowers_v7 as SuperpowersV7Inventory;

export const SIMULATED_PARALLEL_DISPATCH: ParallelDispatchPayload = {
  parallel_count: 2,
  all_passed: true,
  worktree_clean: true,
  elapsed_ms: 4820.4,
  results: [
    {
      track: 1,
      task_id: "task-promo-coupon-support",
      worktree_branch: "task/par-1-task-promo-coupon-support",
      passed: true,
      "4_check_verified": true,
      mutant_kill_rate: 1.0,
      review: {
        passed: true,
        spec_compliance: {
          passed: true,
          patched_files: [
            "sample_shop_app/models.py",
            "sample_shop_app/pricing.py",
            "sample_shop_app/cart.py",
          ],
          issues: [],
        },
        code_quality: { passed: true, issues: [] },
      },
    },
    {
      track: 2,
      task_id: "task-tiered-bulk-discounts",
      worktree_branch: "task/par-2-task-tiered-bulk-discounts",
      passed: true,
      "4_check_verified": true,
      mutant_kill_rate: 0.6667,
      review: {
        passed: true,
        spec_compliance: {
          passed: true,
          patched_files: ["sample_shop_app/pricing.py"],
          issues: [],
        },
        code_quality: { passed: true, issues: [] },
      },
    },
  ],
};

export const SIMULATED_SESSION_FORENSICS: SessionForensicsPayload = {
  health_verdict: "HEALTHY",
  skills_triggered: [
    "using-superpowers",
    "test-driven-development",
    "using-git-worktrees",
    "verification-before-completion",
    "mutation-testing",
    "dispatching-parallel-agents",
    "systematic-debugging",
    "diagnosing-superpowers",
  ],
  rollback_causes: {},
  review_gate_stats: {
    total_task_bundles: 4,
    four_check_verified_count: 4,
    avg_mutant_kill_rate: 0.75,
    confusion_matrix_f1: 1.0,
    mdp_episodes_logged: 4,
  },
  learned_guardrails_count: 6,
  evidence_citations: [
    "analytics/telemetry.json:1 (episodes=4, f1=1.0)",
    "harness/failure_ledger.json:1 (guardrails=6, failures=0)",
    "generated_tasks/task-promo-coupon-support/rl_trace.json:1 (status=COMMITTED)",
    "generated_tasks/task-tiered-bulk-discounts/rl_trace.json:1 (status=COMMITTED)",
  ],
};

export const FALLBACK_IMPECCABLE_AUDIT: ImpeccableAuditPayload = {
  skill_source: ".agents/skills/impeccable/skill/SKILL.src.md",
  skill_loaded: true,
  files_scanned: 14,
  craft_score: 100,
  passed_checks: [
    "Typography Hierarchy: Authored Schibsted Grotesk + JetBrains Mono (zero banned defaults)",
    "Anti-Slop Surfaces: Zero decorative gradient text or glass blur clutter",
    "Elevation Discipline: Consistent 1px hairline borders with zero side-stripe or hard-offset slop",
    "Contrast & Tokens: Semantic forge.* dark tokens, focus-visible ring, and WCAG-safe contrast",
    "Interactive States & Iconography: Custom ForgeLogo SVG, Lucide icons, aria-label, and disabled states",
  ],
  recommendations: [
    "All Impeccable craft-floor gates passed; verify responsive layout on mobile viewports during live demos.",
  ],
};

export const FALLBACK_TELEMETRY: TelemetryPayload = {
  rl_state: {
    commit_hash: "98f31fe",
    wiki_lint_status: "PASS",
    novelty_score: 0.654,
    consecutive_rollbacks: 0,
    consecutive_successes: 2,
    temperature: 0.75,
    pacing_mode: "ACCELERATE",
    batch_size: 2,
    active_guardrails: [
      "Reject task proposals whose embedding cosine similarity is >= 0.85 against previously generated tasks.",
      "Always restore a clean working tree via automatic git reset --hard after any failed probe or evaluation run.",
      "Keep generated patches minimal, deterministic, and free of unrequested external dependencies.",
    ],
  },
  confusion_matrix: {
    tp: 4,
    fp: 0,
    fn: 0,
    tn: 0,
    precision: 1.0,
    recall: 1.0,
    f1_score: 1.0,
  },
  dataset_split: {
    context: [
      "sample_shop_app/__init__.py",
      "sample_shop_app/cart.py",
      "sample_shop_app/inventory.py",
    ],
    validation: ["sample_shop_app/models.py"],
    holdout: ["sample_shop_app/pricing.py"],
  },
  mdp_history: [
    {
      timestamp: "2026-12-04T18:15:22Z",
      task_id: "task-promo-coupon-support",
      title: "Add promo discount coupon support with expiry and minimum order rules",
      status: "COMMITTED",
      reward: 1.0,
      "4_check_verified": true,
      mutant_kill_rate: 1.0,
      classification: { difficulty: "Hard", category: "Pricing" },
      observation: {
        base_exit_code: 2,
        patched_exit_code: 0,
        cosine_similarity: 0.0,
        ast_diff_complexity: 97,
      },
    },
    {
      timestamp: "2026-12-04T18:15:27Z",
      task_id: "task-tiered-bulk-discounts",
      title: "Add tiered bulk quantity discounts to pricing module",
      status: "COMMITTED",
      reward: 1.0,
      "4_check_verified": true,
      mutant_kill_rate: 0.6667,
      classification: { difficulty: "Hard", category: "Pricing" },
      observation: {
        base_exit_code: 2,
        patched_exit_code: 0,
        cosine_similarity: 0.2225,
        ast_diff_complexity: 44,
      },
    },
    {
      timestamp: "2026-12-05T04:05:05Z",
      task_id: "task-low-stock-and-cart-update",
      title: "Add inventory low-stock alerts and cart quantity updates",
      status: "COMMITTED",
      reward: 1.0,
      "4_check_verified": true,
      mutant_kill_rate: 0.6667,
      classification: { difficulty: "Hard", category: "Validation" },
      observation: {
        base_exit_code: 1,
        patched_exit_code: 0,
        cosine_similarity: 0.1754,
        ast_diff_complexity: 35,
      },
    },
    {
      timestamp: "2026-12-05T04:05:13Z",
      task_id: "task-batch-register-and-express-shipping",
      title: "Add batch SKU duplicate guard and weight-based express shipping",
      status: "COMMITTED",
      reward: 1.0,
      "4_check_verified": true,
      mutant_kill_rate: 0.6667,
      classification: { difficulty: "Hard", category: "Pricing" },
      observation: {
        base_exit_code: 2,
        patched_exit_code: 0,
        cosine_similarity: 0.346,
        ast_diff_complexity: 36,
      },
    },
  ],
  harness_guardrails: {
    version: "2.0",
    loop: "Propose -> Probe -> Compose",
    learned_guardrails: [
      "Only reference symbols, modules, classes, and function signatures verified in wiki/MODULES.md or direct AST inspection.",
      "Never propose a task whose verification tests already pass on the unmodified base commit (FAIL_TO_PASS violation).",
      "Never modify or delete existing passing unit tests to force a PASS outcome.",
      "Reject task proposals whose embedding cosine similarity is >= 0.85 against previously generated tasks.",
      "Always restore a clean working tree via automatic git reset --hard after any failed probe or evaluation run.",
      "Keep generated patches minimal, deterministic, and free of unrequested external dependencies.",
    ],
    failure_episodes: [],
  },
};

export const SIMULATED_GENERATED_TASKS: StudioTaskBundle[] = [
  {
    task_id: "task-low-stock-and-cart-update",
    title: "Add inventory low-stock alerts and cart quantity updates",
    status: "COMMITTED",
    source: "generated",
    reward: 1.0,
    four_check_verified: true,
    checks: {
      baseline_before_pass: true,
      new_test_base_fail: true,
      new_test_patch_pass: true,
      baseline_after_pass: true,
    },
    mutant_kill_rate: 0.6667,
    mutation_details: {
      passed: true,
      total_mutants: 3,
      killed_mutants: 2,
      survived_mutants: 1,
      mutant_kill_rate: 0.6667,
      threshold: 0.5,
      mutants: [
        { file: "sample_shop_app/inventory.py", mutation: "L53: flip Lt -> LtE", killed: false, exit_code: 0 },
        { file: "sample_shop_app/inventory.py", mutation: "L55: early return None", killed: true, exit_code: 1 },
        { file: "sample_shop_app/inventory.py", mutation: "L21: early return None", killed: true, exit_code: 1 },
      ],
    },
    classification: { difficulty: "Hard", category: "Validation" },
    novelty: { status: "NOVEL", max_similarity: 0.1754, backend: "qdrant_http" },
    target_files: ["sample_shop_app/inventory.py", "sample_shop_app/cart.py"],
    requirements:
      "Add Inventory.get_low_stock_products(threshold=3) in sample_shop_app/inventory.py returning products at or below the threshold sorted by SKU, and add ShoppingCart.update_quantity(sku, quantity) in sample_shop_app/cart.py to update line quantity with stock validation or remove the item when quantity is 0.",
    test_patch: `"""FAIL_TO_PASS verification tests for inventory low-stock alerts and cart updates."""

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
    assert cart.get_items() == []`,
    reference_patch: `diff --git a/sample_shop_app/inventory.py b/sample_shop_app/inventory.py
--- a/sample_shop_app/inventory.py
+++ b/sample_shop_app/inventory.py
@@ -46,3 +46,13 @@
         product = self.get_product(sku)
         product.stock += quantity
         return product
+
+
+    def get_low_stock_products(self, threshold: int = 3) -> list[Product]:
+        """Return products whose stock is at or below \`\`threshold\`\`, sorted by SKU."""
+        if threshold < 0:
+            raise ValueError("Low-stock threshold cannot be negative.")
+        return sorted(
+            (p for p in self._products.values() if p.stock <= threshold),
+            key=lambda p: p.sku,
+        )
diff --git a/sample_shop_app/cart.py b/sample_shop_app/cart.py
--- a/sample_shop_app/cart.py
+++ b/sample_shop_app/cart.py
@@ -46,6 +46,23 @@
         else:
             item.quantity -= quantity
 
+    def update_quantity(self, sku: str, quantity: int) -> CartItem | None:
+        """Set cart line quantity for \`\`sku\`\`, removing the item when quantity is 0."""
+        if sku not in self._items:
+            raise KeyError(f"Item {sku} is not in the cart.")
+        if quantity < 0:
+            raise ValueError("Quantity cannot be negative.")
+        if quantity == 0:
+            del self._items[sku]
+            return None
+        product = self.inventory.get_product(sku)
+        if not self.inventory.check_stock(sku, quantity):
+            raise ValueError(
+                f"Insufficient stock for {sku}: requested {quantity}, available {product.stock}."
+            )
+        self._items[sku].quantity = quantity
+        return self._items[sku]`,
    explanation:
      "[FORGEBENCH Update] Bhai, status clear hai: Task task-low-stock-and-cart-update verified 4-check FAIL_TO_PASS + kill_rate=0.6667.",
  },
  {
    task_id: "task-batch-register-and-express-shipping",
    title: "Add batch SKU duplicate guard and weight-based express shipping",
    status: "COMMITTED",
    source: "generated",
    reward: 1.0,
    four_check_verified: true,
    checks: {
      baseline_before_pass: true,
      new_test_base_fail: true,
      new_test_patch_pass: true,
      baseline_after_pass: true,
    },
    mutant_kill_rate: 0.6667,
    mutation_details: {
      passed: true,
      total_mutants: 3,
      killed_mutants: 2,
      survived_mutants: 1,
      mutant_kill_rate: 0.6667,
      threshold: 0.5,
      mutants: [
        { file: "sample_shop_app/inventory.py", mutation: "L61: flip Add -> Sub", killed: false, exit_code: 0 },
        { file: "sample_shop_app/inventory.py", mutation: "L62: early return None", killed: true, exit_code: 1 },
        { file: "sample_shop_app/pricing.py", mutation: "L59: flip GtE -> Gt", killed: true, exit_code: 1 },
      ],
    },
    classification: { difficulty: "Hard", category: "Pricing" },
    novelty: { status: "NOVEL", max_similarity: 0.346, backend: "qdrant_http" },
    target_files: ["sample_shop_app/inventory.py", "sample_shop_app/pricing.py"],
    requirements:
      "Add Inventory.register_products(products, allow_overwrite=False) in sample_shop_app/inventory.py to batch-register products while rejecting duplicate SKUs, and add calculate_express_shipping(subtotal, weight_kg) in sample_shop_app/pricing.py charging 14.99 + 2.50/kg and waiving the fee when subtotal >= 250.0.",
    test_patch: `"""FAIL_TO_PASS verification tests for batch product registration and express shipping."""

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
        calculate_express_shipping(subtotal=100.0, weight_kg=0.0)`,
    reference_patch: `diff --git a/sample_shop_app/inventory.py b/sample_shop_app/inventory.py
--- a/sample_shop_app/inventory.py
+++ b/sample_shop_app/inventory.py
@@ -46,3 +46,14 @@
         product = self.get_product(sku)
         product.stock += quantity
         return product
+
+
+    def register_products(self, products: list[Product], allow_overwrite: bool = False) -> int:
+        """Batch-register products, raising ValueError on duplicate SKUs unless allow_overwrite=True."""
+        count = 0
+        for product in products:
+            if not allow_overwrite and product.sku in self._products:
+                raise ValueError(f"Duplicate SKU registration rejected: {product.sku}")
+            self._products[product.sku] = product
+            count += 1
+        return count
diff --git a/sample_shop_app/pricing.py b/sample_shop_app/pricing.py
--- a/sample_shop_app/pricing.py
+++ b/sample_shop_app/pricing.py
@@ -51,3 +51,12 @@
         "shipping": shipping,
         "total": total,
     }
+
+
+def calculate_express_shipping(subtotal: float, weight_kg: float) -> float:
+    """Compute weight-tiered express shipping fee, waived above $250 subtotal."""
+    if subtotal < 0 or weight_kg <= 0:
+        raise ValueError("Subtotal must be non-negative and weight_kg must be positive.")
+    if subtotal >= 250.0:
+        return 0.0
+    return round(14.99 + (weight_kg * 2.50), 2)`,
    explanation:
      "[FORGEBENCH Update] Bhai, status clear hai: Task task-batch-register-and-express-shipping verified 4-check FAIL_TO_PASS + kill_rate=0.6667.",
  },
];

export const SIMULATED_FLARE_TASKS: StudioTaskBundle[] = [
  {
    task_id: "flare-crash-negative-flat-shipping",
    title: "Flare Regression Fix: ValueError in sample_shop_app/pricing.py",
    status: "HARVESTED_VERIFIED",
    source: "flare",
    reward: 1.0,
    four_check_verified: true,
    checks: {
      baseline_before_pass: true,
      new_test_base_fail: true,
      new_test_patch_pass: true,
      baseline_after_pass: true,
    },
    mutant_kill_rate: 1.0,
    mutation_details: {
      passed: true,
      total_mutants: 2,
      killed_mutants: 2,
      survived_mutants: 0,
      mutant_kill_rate: 1.0,
      threshold: 0.5,
      mutants: [
        { file: "sample_shop_app/pricing.py", mutation: "L30: flip Lt -> LtE", killed: true, exit_code: 1 },
        { file: "sample_shop_app/pricing.py", mutation: "L34: early return None", killed: true, exit_code: 1 },
      ],
    },
    classification: { difficulty: "Medium", category: "Bugfix" },
    novelty: { status: "NOVEL", max_similarity: 0.142, backend: "qdrant_http" },
    target_files: ["sample_shop_app/pricing.py"],
    requirements:
      "Production crash harvested from Spatie Flare (ValueError): Negative flat_rate (-5.0) accepted by calculate_shipping causing negative fee. Top frame: sample_shop_app/pricing.py:28.",
    test_patch: `"""Flare regression test for negative shipping fee parameters."""

import pytest

from sample_shop_app.pricing import calculate_shipping


def test_flare_negative_flat_rate_and_threshold_raise() -> None:
    """calculate_shipping rejects negative flat_rate and free_shipping_threshold."""
    with pytest.raises(ValueError, match="Flat shipping rate"):
        calculate_shipping(50.0, flat_rate=-5.0)
    with pytest.raises(ValueError, match="Free shipping threshold"):
        calculate_shipping(50.0, free_shipping_threshold=-10.0)
    assert calculate_shipping(50.0, free_shipping_threshold=100.0, flat_rate=9.99) == 9.99`,
    reference_patch: `diff --git a/sample_shop_app/pricing.py b/sample_shop_app/pricing.py
--- a/sample_shop_app/pricing.py
+++ b/sample_shop_app/pricing.py
@@ -25,6 +25,10 @@
     """Return 0.0 when subtotal meets the threshold, otherwise return the flat shipping rate."""
     if subtotal < 0:
         raise ValueError("Subtotal cannot be negative.")
+    if free_shipping_threshold < 0:
+        raise ValueError("Free shipping threshold cannot be negative.")
+    if flat_rate < 0:
+        raise ValueError("Flat shipping rate cannot be negative.")
     if subtotal == 0 or subtotal >= free_shipping_threshold:
         return 0.0
     return round(flat_rate, 2)`,
    explanation:
      "Spatie Flare stack trace converted into a 4-check verified FAIL_TO_PASS regression task.",
  },
];

export interface VerifyPresetSpec {
  id: "pricing-boundary" | "weak-test-survivor";
  label: string;
  summary: string;
  filename: string;
  code: string;
  test_filename: string;
  test_code: string;
  patch_diff: string;
  patched_code?: string;
  min_kill_rate: number;
}

export const VERIFY_EXTERNAL_PRESETS: VerifyPresetSpec[] = [
  {
    id: "pricing-boundary",
    label: "Pricing Rule Boundary Bug",
    summary: "Fixes > 100.0 boundary to >= 100.0 and kills boundary + arithmetic AST mutants.",
    filename: "pricing_rule.py",
    code: `def calc_total(subtotal: float, is_vip: bool = False) -> float:
    if is_vip or subtotal > 100.0:
        return subtotal
    return subtotal + 10.0
`,
    test_filename: "test_pricing_rule.py",
    test_code: `from pricing_rule import calc_total

def test_calc_total_boundary_and_vip() -> None:
    assert calc_total(100.0, False) == 100.0
    assert calc_total(99.0, False) == 109.0
    assert calc_total(50.0, True) == 50.0
`,
    patch_diff: `--- a/pricing_rule.py
+++ b/pricing_rule.py
@@ -1,4 +1,4 @@
 def calc_total(subtotal: float, is_vip: bool = False) -> float:
-    if is_vip or subtotal > 100.0:
+    if is_vip or subtotal >= 100.0:
         return subtotal
     return subtotal + 10.0
`,
    min_kill_rate: 0.5,
  },
  {
    id: "weak-test-survivor",
    label: "Weak Test / Surviving Mutant Demo",
    summary: "Bug reproduces and post-patch passes, but weak test lets AST mutants survive.",
    filename: "tier_scorer.py",
    code: `def score(val: int, bonus: bool = False) -> int:
    return 0
`,
    test_filename: "test_tier_scorer.py",
    test_code: `from tier_scorer import score

def test_only_non_zero_smoke() -> None:
    assert score(5, bonus=False) != 0
`,
    patch_diff: "",
    patched_code: `def score(val: int, bonus: bool = False) -> int:
    if val < 10 and bonus:
        return val + 5
    if val >= 20:
        return val + 10
    return val + 1
`,
    min_kill_rate: 0.85,
  },
];

export const SIMULATED_VERIFY_EXTERNAL_REPORTS: Record<
  string,
  VerificationComponentReport
> = {
  "pricing-boundary": {
    stage: "complete",
    status: "PASS",
    bug_reproduced: true,
    post_patch_pass: true,
    mutation_kill_rate: 0.75,
    surviving_mutants: [
      {
        file: "pricing_rule.py",
        line: 1,
        mutation: "L1: boolean False -> True",
        exit_code: 0,
      },
    ],
    duration_ms: 3142.75,
    cleanup_ok: true,
    total_mutants: 4,
    killed_mutants: 3,
    min_kill_rate: 0.5,
    source_type: "snippet",
    target_files: ["pricing_rule.py"],
    error_code: null,
    message: "Bug reproduced, fix verified, and 3/4 AST mutants killed (75.00%).",
  },
  "weak-test-survivor": {
    stage: "mutation_test",
    status: "FAIL",
    bug_reproduced: true,
    post_patch_pass: true,
    mutation_kill_rate: 0.25,
    surviving_mutants: [
      {
        file: "tier_scorer.py",
        line: 2,
        mutation: "L2: boundary Lt -> LtE",
        exit_code: 0,
      },
      {
        file: "tier_scorer.py",
        line: 2,
        mutation: "L2: boolean And -> Or",
        exit_code: 0,
      },
      {
        file: "tier_scorer.py",
        line: 4,
        mutation: "L4: boundary GtE -> Gt",
        exit_code: 0,
      },
    ],
    duration_ms: 2890.1,
    cleanup_ok: true,
    total_mutants: 4,
    killed_mutants: 1,
    min_kill_rate: 0.85,
    source_type: "snippet",
    target_files: ["tier_scorer.py"],
    error_code: "WEAK_TEST_MUTATION_SURVIVED",
    message: "Mutation kill rate 25.00% is below threshold 85.00%.",
  },
};
