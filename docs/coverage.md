# Coverage Measurement and Interpretation

Status: Phase B, step 4. All numbers below come from the coverage.py XML reports listed in §2 and were recomputed by `tools/coverage_summary.py` (`evidence/coverage/05_summary.txt`). Nothing was estimated.

## 1. Metrics and how they are computed

Tool versions: coverage.py 7.18.0 through pytest-cov 7.1.0, Python 3.12.14. Every run used `--cov=bookstore --cov-branch`.

| Metric | Definition | Source in `coverage.xml` | Source in the terminal report |
|---|---|---|---|
| **Statement coverage** | executed statements / executable statements | `lines-covered / lines-valid` | (Stmts − Miss) / Stmts |
| **Branch coverage** | branch outcomes taken / possible branch outcomes | `branches-covered / branches-valid` | not shown directly; `BrPart` counts *lines* with a partly taken branch, not missed outcomes |

The code under test has **50 executable statements** (`orders.py` 27, `pricing.py` 23, `__init__.py` 0) and **13 two-way decisions**, so **26 branch outcomes**:

- `pricing.py` lines 2, 4, 6, 8, 14, 16, 18 and 20 (8 decisions, 16 outcomes)
- `orders.py` lines 10, 12, 14, 24 and 30 (5 decisions, 10 outcomes)

The terminal `Cover` column is **neither metric**. It is (covered statements + covered branch outcomes) / (statements + branch outcomes). For the baseline that is (30 + 11) / (50 + 26) = 41/76 = 53.95%, displayed as 54%. This report never quotes it as statement or branch coverage.

## 2. Measured configurations

| Run | Test suite | Code | Commit | Result | Statement | Branch | Evidence |
|---|---|---|---|---|---|---|---|
| **A: before** | starter (2 tests) | original | `57bbee3` `baseline-original` | 2 passed | 30/50 = **60.00%** | 11/26 = **42.31%** | `evidence/00_baseline/03_pytest_cov_xml.txt`, `coverage.xml` |
| B | starter (2 tests) | corrected | `ed7d6fc` `fixed` | 2 passed | 30/50 = 60.00% | 11/26 = 42.31% | `evidence/coverage/01_starter_on_fixed.txt`, `01_starter_on_fixed_coverage.xml` |
| C | expanded (99 tests) | original | `1293611` `tests-v1` | **8 failed**, 91 passed | 50/50 = 100.00% | 26/26 = 100.00% | `evidence/02_expanded_on_original/02_pytest_cov_xml.txt`, `coverage.xml` |
| **D: after** | expanded (99 tests) | corrected | `3760dba` | 99 passed | 50/50 = **100.00%** | 26/26 = **100.00%** | `evidence/03_after_fixes/pytest_cov_xml.txt`, `coverage.xml` |

"Expanded" means the whole `tests/` directory: the unchanged starter tests plus the 97 designed tests. Commits `3760dba` and `ed7d6fc` contain identical code; `ed7d6fc` only adds documentation and evidence.

### Per file, before (A) and after (D)

| File | Statement before | Statement after | Branch before | Branch after |
|---|---|---|---|---|
| `pricing.py` | 15/23 = 65.22% | 23/23 = 100.00% | 8/16 = 50.00% | 16/16 = 100.00% |
| `orders.py` | 15/27 = 55.56% | 27/27 = 100.00% | 3/10 = 30.00% | 10/10 = 100.00% |
| **Total** | **30/50 = 60.00%** | **50/50 = 100.00%** | **11/26 = 42.31%** | **26/26 = 100.00%** |

Change: statement coverage +40.00 percentage points (20 more statements); branch coverage +57.69 percentage points (15 more branch outcomes).

## 3. Gap analysis of the starter suite

The starter suite calls `shipping_fee(5000, False, False)` and places one order of 2 × 2,000 for a non-premium customer without coupon or express. Both tests stay on the "nothing special" path: positive subtotal below every threshold, no flags, a valid order, no lifecycle event. They missed **20 statements** and **15 branch outcomes** (run A).

The tests that execute each previously missed statement were taken from a run with per-test contexts (`--cov-context=test`, run on `ed7d6fc`: `evidence/coverage/06_contexts_on_fixed.txt`, `06_contexts_on_fixed.json`) and mapped by `tools/coverage_gap_map.py` (`evidence/coverage/08_gap_map.txt`). Each missed statement is the body of an `if`, or is reached only through one, so the statement being executed shows that the branch outcome into it was taken. The table names representative design items; the full lists are in the evidence file.

### `pricing.py` (8 statements, 8 branch outcomes missed)

| Missed branch outcome → statement | Meaning | Why the starter missed it | Now executed by (design items) |
|---|---|---|---|
| 2→3 `raise ValueError` | negative subtotal, discount | no negative input | BV-P-01, DT-D-N (4 flag combinations), BV-P-18, EP-P-01 (7 tests) |
| 4→5 `return 15` | premium, subtotal ≥ 10,000 | no premium customer | BV-P-05, BV-P-06, DT-D-C1/C2, EP-P-04, OT-01, OI-02, … (11 tests) |
| 6→7 `return 10` | premium, subtotal < 10,000 | no premium customer | BV-P-03, BV-P-04, DT-D-C5/C6, OT-02, OT-10, OT-12 (7 tests) |
| 8→9 `return 5` | coupon, non-premium | no coupon | BV-P-07, BV-P-08, DT-D-C3/C7, OT-04, OT-05, OI-03, OI-04, … (11 tests) |
| 14→15 `raise ValueError` | negative subtotal, shipping | no negative input | BV-P-09, DT-S-N (4 flag combinations) (5 tests) |
| 16→17 `return 0` | free shipping, subtotal ≥ 15,000 | subtotals were 5,000 and 4,000 | BV-P-12, BV-P-13, BV-P-15, BV-P-17, DT-S-C1…C4, OT-07/08/09, OI-03 (12 tests) |
| 18→19 `return 500` | premium shipping | no premium customer | BV-P-14, DT-S-C5/C6, EP-P-03, OT-01/02/03/06/10/12, OI-02 (11 tests) |
| 20→21 `return 1500` | express shipping | no express flag | BV-P-16, DT-S-C7, EP-P-03, OT-11, OI-04 (5 tests) |

### `orders.py` (12 statements, 7 branch outcomes missed)

| Missed branch outcome → statement | Meaning | Why the starter missed it | Now executed by (design items) |
|---|---|---|---|
| 10→11 `raise` (duplicate) | order ID already used | only one order placed | EP-O-02, ST-04, ST-07, ST-10 (4 tests) |
| 12→13 `raise` (invalid) | unknown SKU, quantity ≤ 0 or price ≤ 0 | only a valid order | EP-O-03, EP-O-04, BV-O-01, EP-O-06, BV-O-06 (5 tests) |
| 14→15 `raise` (insufficient stock) | quantity > stock | 2 of 5 units only | BV-O-05, BV-O-08, BV-O-09 (3 tests) |
| lines 23–26: `ship()` with 24→25 (reject) and 24→26 (PLACED → SHIPPED) | ship and its guard | `ship()` never called | ST-05, ST-08, ST-11, ST-S3, ST-02/ST-S5 (unknown ID, line 23 only) |
| lines 29–33: `cancel()` with 30→31 (reject) and 30→32 (PLACED → CANCELLED) | cancel and its guard | `cancel()` never called | ST-06, ST-09, ST-12, ST-S1, ST-S2, ST-S3, ST-S4, ST-03/ST-S5 (unknown ID, line 29 only) |

### Targeted tests for the gaps

**No coverage-driven tests had to be added.** Every gap had already been closed by a test derived from the design in `docs/test-design.md` before coverage was measured on the expanded suite. The design techniques map directly onto the gaps: boundary value analysis and decision tables onto the pricing branches, equivalence partitioning of invalid orders onto the three `raise` statements of `place()`, and the state-transition table onto `ship()` and `cancel()`. Coverage was therefore used as a **check of the design**, not as its source, and it found no missing class or transition.

## 4. Contribution of each test file

Each designed test file run on its own on the corrected code (`evidence/coverage/02_…04_*_only_on_fixed.txt`, summarised in `05_summary.txt`):

| Run | Tests | Statement | Branch | Outcomes not taken |
|---|---|---|---|---|
| `test_pricing.py` only | 62 | 29/50 = 58.00% | 16/26 = 61.54% | all 10 outcomes of `orders.py` (it never constructs a `Bookstore`); `pricing.py` 16/16 |
| `test_orders.py` only | 17 | 38/50 = 76.00% | 19/26 = 73.08% | 2→3 and 14→15 (no negative subtotal reaches pricing through `place`), 6→7 (no premium order below 10,000); 24→25, 24→26, 30→31, 30→32 (no lifecycle events) |
| `test_lifecycle.py` only | 18 | 40/50 = 80.00% | 16/26 = 61.54% | 12→13, 14→15 (no invalid order), all 8 "special" outcomes of `pricing.py` |
| all of `tests/` (run D) | 99 | 50/50 = 100.00% | 26/26 = 100.00% | none |

No single file reaches 100%; the three files are complementary and each one covers the module or the behaviour it was designed for. `test_orders.py` reaches part of `pricing.py` only indirectly through `order_total`, which is why the negative-subtotal guards stay unexecuted there: `place` rejects non-positive quantities and prices first (REQ-O1), so a negative subtotal can never reach pricing through an order.

## 5. Interpretation

**1. Coverage measures the test suite, not the correctness of the code.** Correcting the three defects did not change coverage at all: A = B (60.00% / 42.31%) and C = D (100% / 100%). Each fix changed one comparison operator or condition inside a line that was already executed, so the set of statements and branch outcomes did not change.

**2. 100% coverage did not mean the code was correct.** Run C reached 100% statement and 100% branch coverage on the original code while 8 tests were failing because of three real defects. All three faulty lines (`pricing.py:4`, `orders.py:14`, `orders.py:30`) were executed, and both outcomes of each were taken. What revealed the defects was the choice of **input values** (exactly 10,000; exactly the available stock; cancel after ship) together with **exact expected values** taken from the requirements. Coverage records neither. A premium test at 12,000 alone would take the 4→5 outcome and yet never expose DEF-01.

**3. What branch coverage, as measured here, does not see:**

- **Individual conditions in compound decisions.** `orders.py:12` (`sku not in self.stock or quantity <= 0 or unit_price <= 0`) and `pricing.py:4` (`premium and subtotal >= 10000`) each count as one decision with two outcomes. A single unknown-SKU test would already mark 12→13 as taken while the quantity and price conditions were never evaluated as true. Our suite exercises each sub-condition with its own test (EP-O-03, BV-O-01/EP-O-04, BV-O-06/EP-O-06), but the 26/26 figure does not prove that.
- **Boundaries.** Whether a comparison is `>` or `>=` makes no difference to which outcomes are taken by inputs away from the threshold; only boundary inputs distinguish them (see point 2).
- **Implicit exception paths.** REQ-L5 (`KeyError` for unknown IDs) is implemented by the dictionary lookup on lines 23 and 29, with no `if`. The unknown-ID tests (ST-02, ST-03, ST-S5) execute line 23 or 29 and then leave, but coverage.py counts no branch for this. The behaviour is checked only because those tests assert the exception type and that nothing changed.
- **Assertion strength.** Coverage counts a statement as covered even when no test checks its effect. The starter test `test_order_reduces_stock` executes lines 16–20 of `place()`, including the stored total and status, but asserts only the stock. The expanded suite checks the stored total and status exactly (EP-O-01, OI-01…04).

**4. Consequence for the next step.** Since coverage cannot tell a suite that executes the code apart from one that checks it, the mutation experiment (`docs/mutation.md`) measures fault detection directly: mutants of exactly the kinds above (relational operator at a boundary, a removed condition, a changed constant) are injected into lines that are 100% covered, and the experiment records which suite kills them.

## 6. Remaining gaps

After the expanded suite, no statement and no branch outcome is left unexecuted (run D: 50/50, 26/26), so there is nothing left to explain at the level of these two metrics. The remaining limitations are the ones listed in §5.3, which these metrics cannot measure.

## 7. Reproduction

From the repository root with the virtual environment (see `README.md`):

```
python -m pytest --cov=bookstore --cov-branch --cov-report=term-missing --cov-report=xml
python -m pytest tests/test_starter.py --cov=bookstore --cov-branch --cov-report=term-missing --cov-report=xml
python -m pytest --cov=bookstore --cov-branch --cov-context=test --cov-report=term
python -m coverage json --show-contexts -o evidence/coverage/06_contexts_on_fixed.json
python tools/coverage_gap_map.py evidence/00_baseline/coverage.xml evidence/coverage/06_contexts_on_fixed.json
python tools/coverage_summary.py A=evidence/00_baseline/coverage.xml D=evidence/03_after_fixes/coverage.xml
```

Run A is reproduced with `git checkout baseline-original` followed by the second command. Run C is reproduced with `git checkout tests-v1` followed by the first command. All runs in this report were captured through `tools/run_and_log.py`, so every evidence file starts with the command, time, commit and Python version.
