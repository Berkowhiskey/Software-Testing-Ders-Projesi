# Controlled Mutation Experiment

Status: Phase B, step 5. All numbers come from the runs listed in §2 and from `evidence/mutation/analysis.txt`, which recomputes them from the recorded CSV files. Nothing was estimated.

## 1. Set-up

**Baseline.** The corrected implementation (tag `fixed`) with a fully passing suite. The three runs were made on commits `bcef4bc`, `559143f` and `eb42df9`; in all three `bookstore/` and `tests/` are identical to `fixed` (checked with `git diff fixed <commit> -- bookstore/ tests/`). Before every run the runner checks that both suites pass on the unmutated code (exit code 0) and stops otherwise.

**Suites compared on the same mutants.**

- *starter*: `tests/test_starter.py`, 2 tests, unchanged.
- *expanded*: the whole `tests/` directory, 99 tests (the 2 starter tests plus 97 designed tests).

**Procedure** (`tools/mutation/run_mutants.py`, mutants in `tools/mutation/mutants.py`). For each mutant the runner does the following:

1. Backs up the target file and checks that the original expression occurs exactly once on the given line.
2. Applies the single change and compiles the result.
3. Deletes `bookstore/__pycache__` and runs both suites with `PYTHONDONTWRITEBYTECODE=1`, `--junitxml` and a 60 s timeout. The cache matters because some mutants (e.g. `-=` → `+=`) keep the file size, and Python's `.pyc` check uses only mtime and size, so stale bytecode could otherwise hide a mutant.
4. Restores the file in a `finally` block and verifies it by SHA-256 and by `git diff --exit-code -- bookstore/`. A failed restore aborts the experiment.

All 41 mutants were restored and verified clean. The abort paths were exercised before the real runs: a definition that does not match its line, a baseline that cannot pass, and a dirty `bookstore/` all stopped the runner before anything was mutated.

**Classification per suite.**

| Class | Meaning |
|---|---|
| killed | pytest exit code 1: at least one test failed or raised an error |
| survived | exit code 0: every test passed with the mutant in place |
| equivalent | survived, **and** a reviewed written argument shows no in-scope input distinguishes it from the original |
| invalid | the mutant does not compile, or pytest could not run (exit code 2–5) |
| timeout | the suite did not finish within 60 s |

The killing tests are read from the junit XML. **Mutation score = killed / (killed + non-equivalent survived) × 100**; equivalent, invalid and timeout mutants are excluded and counted separately.

## 2. Mutant set and runs

The mutant set was built in three batches. Each batch was agreed before it was run:

| Batch | Mutants | How the mutants were chosen | Run (commit) | Evidence |
|---|---|---|---|---|
| 1 | M01–M17 | 17 mutants over all four operator classes, aimed at the requirements, including the three defect locations (M01 and M04 re-create DEF-01 and DEF-02; M14 removes the cancel guard, like DEF-03) | `bcef4bc` | `evidence/mutation/iteration1/`, `iteration1_console.txt` |
| 2 | M18–M37 | Systematic: one change at **every** site batch 1 left unmutated (every remaining decision and sub-condition, return and threshold constant, arithmetic operator) | `559143f` | `evidence/mutation/iteration1_batch2/`, `iteration1_batch2_console.txt` |
| 3 | M38–M41 | Added after the analysis of batches 1–2 showed 18 designed tests that killed no mutant (§5.5); each mutant removes one guard completely | `eb42df9` | `evidence/mutation/iteration1_batch3/`, `iteration1_batch3_console.txt` |

**Operators over all 41 mutants:** relational (ROR) 6, arithmetic (AOR) 7, Boolean (BOOL) 14, constant replacement (CRP) 14.

**Sites deliberately not mutated:**

- `orders.py:20` `return total`. The return value of `place()` is not specified (assumption A-06), so a survivor there would show unspecified behaviour, not a weak test.
- `orders.py:5` `dict(stock)`. None of the four operator classes applies to it.
- The `KeyError` for unknown order IDs. It comes from the dictionary lookups on `orders.py:23` and `:29`, to which none of the four operator classes applies.

## 3. Results

| ID | Batch | Location | Op. | Original → mutated | Starter | Expanded | Killing tests of the expanded suite (count: first design IDs) |
|---|---|---|---|---|---|---|---|
| M01 | 1 | `pricing.py:4` | ROR | `subtotal >= 10000` → `subtotal > 10000` | survived | killed | 3: BV-P-05, OT-01, OI-02 |
| M02 | 1 | `pricing.py:16` | ROR | `subtotal >= 15000` → `subtotal > 15000` | survived | killed | 6: BV-P-12, BV-P-15, BV-P-17, OT-07, OT-08, … |
| M03 | 1 | `pricing.py:2` | ROR | `subtotal < 0` → `subtotal <= 0` | survived | killed | 4: BV-P-02, BV-P-03, BV-P-19, OT-12 |
| M04 | 1 | `orders.py:14` | ROR | `quantity > self.stock[sku]` → `quantity >= self.stock[sku]` | survived | killed | 3: BV-O-04, BV-O-09, ST-S4 |
| M05 | 1 | `orders.py:12` | ROR | `quantity <= 0` → `quantity < 0` | survived | killed | 1: BV-O-01 |
| M06 | 1 | `pricing.py:26` | AOR | `// 100` → `/ 100` | survived | killed | 6: OT-02, OT-03, OT-04, OT-05, OT-06, … |
| M07 | 1 | `pricing.py:27` | AOR | `subtotal - discount` → `subtotal + discount` | survived | killed | 13: OT-01, OT-02, OT-03, OT-04, OT-06, … |
| M08 | 1 | `orders.py:16` | AOR | `quantity * unit_price` → `quantity + unit_price` | survived | killed | 25: BV-O-02, BV-O-03, BV-O-04, BV-O-07, BV-O-09, … |
| M09 | 1 | `orders.py:17` | AOR | `-= quantity` → `+= quantity` | killed (`test_order_reduces_stock`) | killed | 27: BV-O-02, BV-O-03, BV-O-04, BV-O-07, BV-O-09, … |
| M10 | 1 | `orders.py:32` | AOR | `+= order['quantity']` → `-= order['quantity']` | survived | killed | 7: ST-06, ST-10, ST-11, ST-12, ST-S1, … |
| M11 | 1 | `pricing.py:4` | BOOL | `premium and subtotal` → `premium or subtotal` | survived | killed | 13: BV-P-03, BV-P-04, BV-P-08, EP-P-04, DT-D-C3, … |
| M12 | 1 | `orders.py:12` | BOOL | `unit_price <= 0` → `False` | survived | killed | 1: BV-O-06 |
| M13 | 1 | `pricing.py:20` | BOOL | `if express:` → `if not express:` | killed (`test_standard_shipping`) | killed | 36: BV-O-02, BV-O-03, BV-O-04, BV-O-07, BV-O-09, … |
| M14 | 1 | `orders.py:30` | BOOL | `order['status'] != 'PLACED'` → `False` | survived | killed | 4: ST-09, ST-12, ST-S1, ST-S3 |
| M15 | 1 | `pricing.py:16` | CRP | `15000` → `10000` | survived | killed | 10: BV-P-11, BV-P-14, BV-P-16, EP-P-03, OT-01, … |
| M16 | 1 | `pricing.py:19` | CRP | `return 500` → `return 1000` | survived | killed | 11: BV-P-14, EP-P-03, DT-S-C5, DT-S-C6, OT-01, … |
| M17 | 1 | `orders.py:19` | CRP | `'PLACED'` → `'SHIPPED'` | survived | killed | 26: BV-O-02, BV-O-03, BV-O-04, BV-O-07, BV-O-09, … |
| M18 | 2 | `pricing.py:6` | BOOL | `if premium:` → `if not premium:` | survived | killed | 43: BV-O-02, BV-O-03, BV-O-04, BV-O-09, BV-P-02, … |
| M19 | 2 | `pricing.py:8` | BOOL | `if coupon:` → `if not coupon:` | survived | killed | 36: BV-O-02, BV-O-03, BV-O-04, BV-O-09, BV-P-02, … |
| M20 | 2 | `pricing.py:18` | BOOL | `if premium:` → `if not premium:` | killed (`test_standard_shipping`) | killed | 47: BV-O-02, BV-O-03, BV-O-04, BV-O-07, BV-O-09, … |
| M21 | 2 | `pricing.py:14` | ROR | `subtotal < 0` → `subtotal <= 0` | survived | killed | 3: BV-P-10, BV-P-19, OT-12 |
| M22 | 2 | `orders.py:10` | BOOL | `order_id in self.orders` → `False` | survived | killed | 4: EP-O-02, ST-04, ST-07, ST-10 |
| M23 | 2 | `orders.py:12` | BOOL | `sku not in self.stock` → `False` | survived | killed | 1: EP-O-03 |
| M24 | 2 | `orders.py:24` | BOOL | `order['status'] != 'PLACED'` → `False` | survived | killed | 2: ST-08, ST-11 |
| M25 | 2 | `pricing.py:4` | CRP | `10000` → `10001` | survived | killed | 3: BV-P-05, OT-01, OI-02 |
| M26 | 2 | `pricing.py:5` | CRP | `return 15` → `return 10` | survived | killed | 11: BV-P-05, BV-P-06, EP-P-04, DT-D-C1, DT-D-C2, … |
| M27 | 2 | `pricing.py:7` | CRP | `return 10` → `return 5` | survived | killed | 6: BV-P-03, BV-P-04, DT-D-C5, DT-D-C6, OT-02, … |
| M28 | 2 | `pricing.py:9` | CRP | `return 5` → `return 0` | survived | killed | 10: BV-P-07, BV-P-08, EP-P-04, DT-D-C3, DT-D-C7, … |
| M29 | 2 | `pricing.py:10` | CRP | `return 0` → `return 5` | survived | killed | 26: BV-O-02, BV-O-03, BV-O-04, BV-O-09, BV-P-02, … |
| M30 | 2 | `pricing.py:17` | CRP | `return 0` → `return 500` | survived | killed | 12: BV-P-12, BV-P-13, BV-P-15, BV-P-17, DT-S-C1, … |
| M31 | 2 | `pricing.py:21` | CRP | `return 1500` → `return 1000` | survived | killed | 5: BV-P-16, EP-P-03, DT-S-C7, OT-11, OI-04 |
| M32 | 2 | `pricing.py:22` | CRP | `return 1000` → `return 1500` | killed (`test_standard_shipping`) | killed | 31: BV-O-02, BV-O-03, BV-O-04, BV-O-07, BV-O-09, … |
| M33 | 2 | `pricing.py:26` | CRP | `// 100` → `// 10` | survived | killed | 14: OT-01, OT-02, OT-03, OT-04, OT-05, … |
| M34 | 2 | `orders.py:26` | CRP | `'SHIPPED'` → `'CANCELLED'` | survived | killed | 5: ST-05, ST-07, ST-08, ST-09, ST-S3 |
| M35 | 2 | `orders.py:33` | CRP | `'CANCELLED'` → `'SHIPPED'` | survived | killed | 7: ST-06, ST-10, ST-11, ST-12, ST-S1, … |
| M36 | 2 | `pricing.py:26` | AOR | `subtotal * discount_rate` → `subtotal + discount_rate` | survived | killed | 37: BV-O-02, BV-O-03, BV-O-04, BV-O-07, BV-O-09, … |
| M37 | 2 | `pricing.py:27` | AOR | `+ shipping_fee` → `- shipping_fee` | survived | killed | 35: BV-O-02, BV-O-03, BV-O-04, BV-O-07, BV-O-09, … |
| M38 | 3 | `pricing.py:2` | BOOL | `subtotal < 0` → `False` | survived | killed | 5: BV-P-01, DT-D-N |
| M39 | 3 | `pricing.py:14` | BOOL | `subtotal < 0` → `False` | survived | killed | 5: BV-P-09, DT-S-N |
| M40 | 3 | `orders.py:14` | BOOL | `quantity > self.stock[sku]` → `False` | survived | killed | 3: BV-O-05, BV-O-08, BV-O-09 |
| M41 | 3 | `orders.py:12` | BOOL | `quantity <= 0` → `False` | survived | killed | 1: BV-O-01 |

All 41 mutants are **killed** by the expanded suite. The classes equivalent, invalid and timeout did not occur.

## 4. Mutation scores

| Suite | Batch 1 | Batch 2 | Batch 3 | **All 41** |
|---|---|---|---|---|
| starter | 2 / (2 + 15) = 11.76% | 2 / (2 + 18) = 10.00% | 0 / (0 + 4) = 0.00% | **4 / (4 + 37) × 100 = 9.76%** |
| expanded | 17 / (17 + 0) = 100.00% | 20 / (20 + 0) = 100.00% | 4 / (4 + 0) = 100.00% | **41 / (41 + 0) × 100 = 100.00%** |

Equivalent 0, invalid 0, timeout 0 for both suites, so nothing was excluded from either score.

| Operator class | Starter | Expanded |
|---|---|---|
| ROR (6) | 0 / 6 = 0.00% | 6 / 6 = 100.00% |
| AOR (7) | 1 / 7 = 14.29% | 7 / 7 = 100.00% |
| BOOL (14) | 2 / 14 = 14.29% | 14 / 14 = 100.00% |
| CRP (14) | 1 / 14 = 7.14% | 14 / 14 = 100.00% |

The starter suite kills four mutants:

- **M09** (stock increases instead of decreasing): the only starter assertion on stock, in `test_order_reduces_stock`, catches it.
- **M13, M20 and M32**: all three change the standard shipping fee of 1,000 for a non-premium, non-express order, the single value `test_standard_shipping` checks.

It kills none of the six relational mutants. Every boundary in the code is invisible to it.

## 5. Analysis

### 5.1 Iteration and surviving mutants

- **Batch 1 (iteration 1):** the expanded suite left **no surviving non-equivalent mutant**.
- **Batch 2:** following the plan agreed for this case, the experiment was repeated with a systematic second batch, to search for weaknesses rather than stop at a hand-picked set. Again nothing survived.
- **Batch 3:** the kill matrix then showed which tests had killed nothing. That finding was a weakness of the **mutant set**, not of the tests (§5.5), and led to the third batch. Again nothing survived.

Since no non-equivalent mutant survived the expanded suite at any point, **no additional test had to be designed, and no equivalence argument was needed**. The test files were not changed during the experiment.

The starter suite left 37 non-equivalent survivors. The expanded suite is exactly the starter suite plus the designed tests, and it kills all 37. So the designed tests close every gap the starter suite leaves, and the comparison of the two suites in §4 is the before/after comparison on the same mutants. To be precise: the designed tests come from the requirements (`docs/test-design.md`, approved before any mutant existed). They were not written in response to the survivors.

### 5.2 The real defects as mutants

| Mutant | Corresponds to | Killing tests in the experiment | Tests that exposed the real defect (`docs/defects.md`) |
|---|---|---|---|
| M01 | DEF-01 (`>=` → `>` on line 4), identical change | BV-P-05, OT-01, OI-02 | BV-P-05, OT-01, OI-02 (the same three) |
| M04 | DEF-02 (`>` → `>=` on line 14), identical change | BV-O-04, BV-O-09, ST-S4 | the same three |
| M14 | DEF-03 region: the cancel guard removed entirely | ST-09, ST-12, ST-S1, ST-S3 | ST-09, ST-S3 |

For the two identical changes the experiment reproduces the defect-detection result exactly, which supports the kill data. M14 is broader than DEF-03: DEF-03 still blocked CANCELLED → cancel, so ST-12 and ST-S1 passed on the original code, while M14 lets that transition through too. The starter suite misses all three mutants, just as it missed the real defects.

### 5.3 Weakly killed mutants: why boundary values matter

Six mutants are killed by only one or two tests:

| Mutant | Change | Only killer(s) | Why the other tests do not kill it |
|---|---|---|---|
| M05 | `quantity <= 0` → `quantity < 0` | BV-O-01 (quantity 0) | With quantity −1 (EP-O-04) the mutated guard lets the order through, but `quantity × price` is negative and `order_total` raises `ValueError` before stock is touched. The observable behaviour still satisfies REQ-O3. Only quantity 0 tells them apart. |
| M41 | `quantity <= 0` → `False` | BV-O-01 | same reason |
| M12 | `unit_price <= 0` → `False` | BV-O-06 (price 0) | same reason, with price −1 (EP-O-06) |
| M23 | `sku not in self.stock` → `False` | EP-O-03 (unknown SKU) | Only this test uses an unknown SKU. It kills the mutant because it asserts the exception **type**: the mutant raises `KeyError` on `self.stock[sku]` instead of `ValueError` (REQ-O3). |
| M24 | ship guard → `False` | ST-08, ST-11 | Only these two tests try to ship an order that is not PLACED. |

The guards in `place()` are partly protected by a second line of defence: pricing rejects negative subtotals. As a result the representative negative values of the invalid partitions cannot detect a weakened guard; **only the boundary value 0 can**. This is the clearest evidence in the experiment that boundary value analysis adds fault detection beyond equivalence partitioning.

### 5.4 Contribution of each design technique

From the kill matrix (`analysis.txt` §3). "Survive without" lists the mutants whose every killing test carries that technique; they would survive if those tests were removed. Every test builds its own fresh `Bookstore`, so removing tests does not change the outcome of the others, and this can be read directly from the recorded kill sets without another run.

| Technique | Mutants killed by ≥ 1 of its tests | Mutants that survive without its tests |
|---|---|---|
| Boundary value analysis (BV) | 31 / 41 | 4: M05, M12, M40, M41 |
| Equivalence partitioning (EP) | 27 / 41 | 4: M05, M12, M23, M41 |
| State-transition (ST) | 18 / 41 | 5: M10, M14, M24, M34, M35 |
| Order integration (OI) | 24 / 41 | 0 |
| Order totals (OT) | 23 / 41 | 0 |
| Decision tables (DT) | 15 / 41 | 0 |
| starter | 4 / 41 | 0 |

The BV and EP rows overlap because the boundary rows of the invalid partitions (e.g. `BV-O-01_EP-O-04`) carry both IDs; §5.3 shows that within these rows it is the boundary value that kills.

The state-transition tests are indispensable for the lifecycle code: no other test calls `ship()` or `cancel()`. Decision tables, OT and OI add no unique kills here: every mutant they kill is also killed by at least one test of another technique. They remain the systematic argument that every combination of conditions and every pricing path through an order is covered.

### 5.5 Which tests were most effective

- **Most mutants per test.** The lifecycle tests kill 13–14 mutants each: `test_cancel_twice_restores_stock_exactly_once`, ST-10, ST-11, ST-12, `test_restored_stock_can_be_ordered_again` and others. They place real orders and then assert the whole record (stock, stored total, status) after several operations. A pricing, stock or status mutant therefore shows up in them as well.
- **Unique kills.** The tests that alone, or almost alone, kill a mutant are BV-O-01, BV-O-06, EP-O-03, ST-08/ST-11 and the boundary tests at 10,000.
- **A small killing subset.** A greedy set cover finds **15 tests** that together kill all 41 mutants (an upper bound, not necessarily minimal). The other tests are still needed:
  - Each one is traced to a requirement and a design row.
  - A failing boundary test points directly to its threshold, while a failing ST-S4 does not.
  - Faults outside this mutant set are not measured by the score at all.
- **Idle tests.** After batches 1–2, **18 designed tests had killed no mutant**. All of them guard behaviour that no mutant violated: earlier mutants made the negative-subtotal and stock guards only *stricter* (M03, M21, M04). Batch 3 removed those guards (M38–M41), and 12 of the 18 then killed mutants:
  - M38: BV-P-01, DT-D-N ×4
  - M39: BV-P-09, DT-S-N ×4
  - M40: BV-O-05, BV-O-08, BV-O-09
  - M41: BV-O-01

  **6 tests still kill no mutant**, and the reasons are structural:
  - ST-02, ST-03: the `KeyError` comes from a dictionary lookup to which no operator class applies.
  - EP-O-04, EP-O-06: masked by pricing (§5.3).
  - BV-P-18, EP-P-01: negative subtotal through `order_total`. It calls `discount_rate` and then `shipping_fee`, and **both** reject negatives. Removing one guard (M38 or M39) still leaves the other to raise, so only a second-order mutant removing both could break this behaviour. Single-change mutants cannot.

  An idle test is therefore not evidence of a useless test. It shows what a given mutant set does not probe.

## 6. Coverage versus mutation score

| Suite (corrected code) | Statement coverage | Branch coverage | Mutation score |
|---|---|---|---|
| starter | 30/50 = 60.00% | 11/26 = 42.31% | 4/41 = 9.76% |
| expanded | 50/50 = 100.00% | 26/26 = 100.00% | 41/41 = 100.00% |

Coverage values from `docs/coverage.md` (runs B and D).

The two measures answer different questions. **Coverage counts what the tests execute; the mutation score counts what the tests would notice.** The gap is clearest in the starter suite: 30 of the 41 mutants lie on lines the starter suite executes, yet it kills only 4 of them (`analysis.txt` §6). The remaining 11 lie on lines it never executes, and it kills none of those. Executing a mutated line is necessary but far from sufficient. A test kills a mutant only if three things hold:

1. its input reaches the mutated line;
2. its input makes the mutated expression behave differently (for M01 only a subtotal of exactly 10,000 does);
3. it asserts the affected result exactly (M17 changes the stored status, which the starter test executes but never checks).

The same lesson appeared with the real defects: on the original code the expanded suite already had 100% statement and branch coverage while 8 tests failed (`docs/coverage.md` §5). For the expanded suite, both measures are at their maximum here, but they measure different things. 100% coverage is a property of the code that was executed. 100% mutation score is a property of this particular mutant set (§7).

## 7. Limitations

- **The score is relative to the mutant set.** 41 first-order mutants, chosen by hand and then systematically (one operator per site in batch 2, plus the guard removals of batch 3). Other operators, other replacement values or higher-order mutants could survive; §5.5 shows one behaviour only a second-order mutant could break.
- **No equivalent mutants arose.** The equivalence procedure (written argument, reviewed, never assumed) was therefore not exercised. The runner would also reject an equivalence argument for a mutant that some test kills.
- **"Killed" includes test errors.** M23, for example, makes `place()` raise `KeyError` where a `ValueError` is required. This is correctly a kill, because the behaviour violates REQ-O3, but it depends on the tests asserting exception types exactly.
- **Small code base.** 50 statements, so a few mutants per site already cover it densely. The results do not transfer directly to larger systems.
- **Local only.** The experiment ran locally on Windows (Python 3.12.14). CI runs the unmutated suite only.

## 8. Reproduction

From the repository root with the virtual environment active:

```
python tools/mutation/run_mutants.py --list
python tools/mutation/run_mutants.py --batch 1 --out evidence/mutation/iteration1 --force
python tools/mutation/run_mutants.py --batch 2 --out evidence/mutation/iteration1_batch2 --force
python tools/mutation/run_mutants.py --batch 3 --out evidence/mutation/iteration1_batch3 --force
python tools/mutation/analyze_mutants.py evidence/mutation/iteration1/results.csv evidence/mutation/iteration1_batch2/results.csv evidence/mutation/iteration1_batch3/results.csv --coverage evidence/coverage/01_starter_on_fixed_coverage.xml
```

Notes:

- The batch-1 run used the runner version of commit `bcef4bc`, which had no `--batch` option and ran all mutants defined at the time (M01–M17). `--batch 1` reproduces the same set.
- Every run leaves `bookstore/` unchanged; check with `git diff --exit-code -- bookstore/`.
- Each evidence directory contains `results.csv`, `summary.txt` and, under `raw/`, the pytest output and junit XML of every suite run.
