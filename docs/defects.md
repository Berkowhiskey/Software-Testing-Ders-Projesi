# Defect Reports

Status: Phase B, step 3. All three defects were confirmed on the original implementation and are now **fixed**, one commit per defect (§5).

## 1. How the defects were found

The expanded suite (tag `tests-v1`, commit `1293611`) was run for the first time against the unmodified original implementation (`bookstore/` identical to tag `baseline-original`). Nothing was changed before the results were saved.

| Evidence | Content |
|---|---|
| `evidence/02_expanded_on_original/01_pytest_v.txt` | `python -m pytest -v`: **8 failed, 91 passed** (99 tests) |
| `evidence/02_expanded_on_original/02_pytest_cov_xml.txt`, `coverage.xml` | the same run with statement and branch coverage |
| `evidence/02_expanded_on_original/03_reproduce_defects.txt` | `tools/reproduce_defects.py`: the observed behaviour for the minimal input of each defect |

For comparison, the starter suite on the same code: 2 passed, 0 failed (`evidence/00_baseline/01_pytest_v.txt`).

## 2. Classification of every failing test

Each failure was checked against the requirement its test cites, to decide whether the test or the implementation is wrong. The expected values come from explicitly stated requirements; none of the eight failures depends on an assumption from `assumptions.md`.

| # | Failing test (node id) | Requirement | Expected (from requirement) | Observed | Decision |
|---|---|---|---|---|---|
| 1 | `tests/test_pricing.py::test_discount_rate_boundaries[BV-P-05_premium_10000_at_threshold]` | REQ-P2 | `discount_rate(10000, True, False) == 15` ("at least 10,000") | 10 | implementation defect → DEF-01 |
| 2 | `tests/test_pricing.py::test_order_total[OT-01_premium_10000_whole_discount]` | REQ-P2, REQ-P6 | 10,000 − 1,500 + 500 = 9,000 | 9,500 | implementation defect → DEF-01 |
| 3 | `tests/test_orders.py::test_place_stores_calculated_total[OI-02_premium_at_10000]` | REQ-O4, REQ-P2 | stored total 9,000 (4 × 2,500 = 10,000) | 9,500 | implementation defect → DEF-01 |
| 4 | `tests/test_orders.py::test_place_valid_boundaries[BV-O-04_qty_equals_stock]` | REQ-O2 | ordering exactly the stock (5 of 5) is accepted | `ValueError` | implementation defect → DEF-02 |
| 5 | `tests/test_orders.py::test_place_after_stock_is_exhausted_is_rejected_without_change` | REQ-O2 | setup step `place('O1','A',5,1000)` is accepted | `ValueError` in the setup step | implementation defect → DEF-02 |
| 6 | `tests/test_lifecycle.py::test_restored_stock_can_be_ordered_again` | REQ-O2 | first step `place('O1','A',5,1000)` is accepted | `ValueError` in the first step | implementation defect → DEF-02 |
| 7 | `tests/test_lifecycle.py::test_invalid_transition_is_rejected_without_change[ST-09_shipped_cancel]` | REQ-L1, REQ-L4 | `cancel` of a SHIPPED order raises `ValueError` | no exception | implementation defect → DEF-03 |
| 8 | `tests/test_lifecycle.py::test_shipped_order_cannot_be_cancelled` | REQ-L1, REQ-L4 | as above (path place → ship → cancel) | no exception | implementation defect → DEF-03 |

No failure was classified as a test bug. Tests 5 and 6 fail in a setup step, before reaching what they were designed to check (BV-O-09 and ST-S4); those checks can only be evaluated once DEF-02 is fixed.

Neighbouring boundary tests that **passed** narrow each defect down to a single boundary value:
- DEF-01: `BV-P-04` (9,999 → 10%) and `BV-P-06` (10,001 → 15%) pass; only the threshold value itself is wrong.
- DEF-02: `BV-O-03` (4 of 5) is accepted and `BV-O-05` (6 of 5) is rejected, as required; only quantity = stock is wrong.
- DEF-03: `ST-08` (ship a SHIPPED order), `ST-11` (ship a CANCELLED order) and `ST-12` (cancel a CANCELLED order) pass; only cancel from SHIPPED is wrong.

## 3. Defect reports

| Field | DEF-01 | DEF-02 | DEF-03 |
|---|---|---|---|
| **Summary** | Premium customers with a subtotal of exactly 10,000 get 10% instead of 15% | Ordering exactly the available stock is rejected | A SHIPPED order can be cancelled |
| **Requirement** | REQ-P2 (15% for subtotals **of at least** 10,000) | REQ-O2 (ordering exactly the available stock is permitted) | REQ-L1 (only PLACED orders can be cancelled), REQ-L4 (SHIPPED is terminal; invalid transitions raise `ValueError` and change neither state nor inventory) |
| **Reproducing tests** | `test_discount_rate_boundaries[BV-P-05_premium_10000_at_threshold]`, `test_order_total[OT-01_premium_10000_whole_discount]`, `test_place_stores_calculated_total[OI-02_premium_at_10000]` | `test_place_valid_boundaries[BV-O-04_qty_equals_stock]`, `test_place_after_stock_is_exhausted_is_rejected_without_change`, `test_restored_stock_can_be_ordered_again` | `test_invalid_transition_is_rejected_without_change[ST-09_shipped_cancel]`, `test_shipped_order_cannot_be_cancelled` |
| **Input** | `discount_rate(10000, True, False)`; `order_total(10000, True, False, False)` | `Bookstore({'A': 5, ...}).place('O1', 'A', 5, 1000)` | `place('O1', 'A', 2, 1000)`, `ship('O1')`, then `cancel('O1')` |
| **Expected** | rate 15; total 10,000 − 1,500 + 500 = **9,000** | order accepted; stock A 5 → 0; O1 stored as PLACED with total 5,000 + 1,000 = 6,000 | `ValueError`; status stays SHIPPED; stock A stays 3 |
| **Actual** (`03_reproduce_defects.txt`) | rate **10**; total **9,500** | `ValueError('insufficient stock')`; stock unchanged; no order stored | no exception; status becomes **CANCELLED**; stock A becomes **5** |
| **Impact** | The customer is overcharged by 500 cents (5% of 10,000), and the wrong total is stored with the order. | The last units of an item can never be sold, and stock can never reach 0 through orders. | Goods that have already left the shop are added back to inventory (stock shows 5 units, only 3 are on hand), and the terminal SHIPPED status is overwritten. |
| **Root cause** | `bookstore/pricing.py:4`: `if premium and subtotal > 10000:` uses a strict comparison, so the threshold value falls into the 10% branch. | `bookstore/orders.py:14`: `if quantity >= self.stock[sku]:` rejects `quantity == stock`, which REQ-O2 allows. | `bookstore/orders.py:30`: `if order['status'] == 'CANCELLED':` only blocks CANCELLED orders; it does not enforce that **only PLACED** orders can be cancelled. |
| **Mutation type** (for later comparison) | relational operator (`>=` → `>`) | relational operator (`>` → `>=`) | wrong condition (blacklist of one state instead of whitelist of PLACED) |
| **Proposed correction** | `subtotal >= 10000` | `quantity > self.stock[sku]` | `if order['status'] != 'PLACED':`, the same guard `ship` uses |
| **Fix commit** | `a4bd000` fix(DEF-01): apply premium 15% discount at exactly 10,000 (REQ-P2) | `5b89e4c` fix(DEF-02): allow ordering exactly the available stock (REQ-O2) | `3760dba` fix(DEF-03): reject cancellation of non-PLACED orders (REQ-L1, REQ-L4) |
| **Status** | fixed, verified (§5) | fixed, verified (§5) | fixed, verified (§5) |

## 4. Why the starter suite did not reveal them

The starter suite has two tests: standard shipping at 5,000 and an order of 2 out of 5 units. Neither uses a threshold value, an order of the full stock, or any lifecycle transition, so none of the three faulty conditions is exercised with an input that exposes it. All three defects sit exactly on a boundary or in an invalid transition: the input classes that boundary value analysis and the state-transition table are designed to cover.

## 5. Correction and verification

Each defect was corrected in its own commit, changing one line of `bookstore/`. No test or expected value was changed. After each fix commit the full suite was run on that commit (the evidence header shows the commit and `tracked changes vs HEAD: none`).

| Step | Commit | Change | Full suite result | Evidence |
|---|---|---|---|---|
| original code | `1293611` (`tests-v1`) | none | 8 failed, 91 passed | `evidence/02_expanded_on_original/01_pytest_v.txt` |
| DEF-01 fixed | `a4bd000` | `pricing.py:4` `subtotal > 10000` → `subtotal >= 10000` | 5 failed, 94 passed | `evidence/03_after_fixes/DEF-01_pytest_v.txt` |
| DEF-02 fixed | `5b89e4c` | `orders.py:14` `quantity >= self.stock[sku]` → `quantity > self.stock[sku]` | 2 failed, 97 passed | `evidence/03_after_fixes/DEF-02_pytest_v.txt` |
| DEF-03 fixed | `3760dba` | `orders.py:30` `order['status'] == 'CANCELLED'` → `order['status'] != 'PLACED'` | **99 passed** | `evidence/03_after_fixes/DEF-03_pytest_v.txt` |

At each step exactly the reproducing tests of the fixed defect changed from failed to passed, and no previously passing test failed. The neighbouring boundary tests (`BV-P-04`, `BV-P-06`, `BV-O-03`, `BV-O-05`, `BV-O-08`) and the other invalid transitions (`ST-08`, `ST-10`, `ST-11`, `ST-12`) passed before and after the fixes.

The reproduction script was run again on `3760dba` (`evidence/03_after_fixes/reproduce_defects_after_fixes.txt`). For every defect the observed behaviour now equals the expected behaviour in §3:

| Defect | Observed after the fix |
|---|---|
| DEF-01 | `discount_rate(10000, True, False)` returned 15; `order_total(10000, True, False, False)` returned 9,000 |
| DEF-02 | `place('O1', 'A', 5, 1000)` returned 6,000; stock A 5 → 0; O1 stored as PLACED |
| DEF-03 | `cancel('O1')` on a SHIPPED order raised `ValueError`; status stayed SHIPPED; stock A stayed 3 |

The original implementation stays reachable through the tag `baseline-original`; each correction can be inspected on its own with `git show <commit>`.
