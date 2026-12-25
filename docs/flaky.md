# Flaky and Order-Dependent Tests

Status: Phase C, step 3. All outcomes below come from `tools/flaky/run_repeated.py` (`evidence/flaky/repeated/`) and from single runs captured with `tools/run_and_log.py` (`evidence/flaky/diagnosis/`, files `01_…` to `08_…`). All runs were made at commit `cf00f4c` with a clean tree. Local environment: Windows 11, Python 3.12.14, pytest 8.4.2.

## 1. Purpose and set-up

The brief asks for a separate demonstration of a flaky or order-dependent test. The demonstration must explain the cause, repair the test with isolation or controlled dependencies, and repeat it at least ten times before and after the repair. We demonstrate **two** causes, both on the real `Bookstore` API:

| Case | Cause | Repair technique | Before | After |
|---|---|---|---|---|
| 1 | order dependence through shared mutable state | isolation: a fresh object per test, each test arranges its own precondition | `flaky_demo/before_shared_state.py` | `flaky_demo/after_shared_state.py` |
| 2 | uncontrolled randomness | controlled dependency: an injected, deterministic ID generator | `flaky_demo/before_random_ids.py` | `flaky_demo/after_random_ids.py` |

The unstable files cannot leak into the real suite. Three things keep them out:
- They live in `flaky_demo/`, outside `tests/`, and `pytest.ini` sets `testpaths = tests`. Normal runs and CI never look there.
- Their names (`before_*.py`, `after_*.py`) do not match pytest's `test_*.py` pattern, so even `pytest flaky_demo` collects nothing. Run `05_flaky_demo_not_collected.txt` shows "no tests collected", exit code 5.
- A file runs only when its path is given explicitly.

The main suite still collects and passes 99 tests (`06_main_suite_unchanged.txt`).

**Controlled test order.** `flaky_demo/conftest.py` shuffles the collected tests with `random.Random(seed)` when `FLAKY_DEMO_SEED` is set, and prints the order it used. No plugin outside `requirements.txt` is needed.

The runner gives run *i* the seed *i* (*i* = 1..20). As a result:
- The before and after files run with exactly the same orders.
- Any run can be reproduced. Example: the runner's run 2 and a separate rerun with seed 2 gave the same order and the same failure (`02_before_shared_seed2_reproduced.txt`).

The shuffle uses its own `Random` instance, so it does not seed the global `random` module that case 2 uses.

**Runner.** Each run is a separate `python -m pytest -v -p no:cacheprovider --junitxml=…` process, so no state can carry over from one run to the next.
- The executed order and the failed tests are read from the JUnit report.
- Exit code 0 is recorded as passed and 1 as failed. Any other exit code aborts the experiment.
- The runner also checks that the exit code and the JUnit report agree.

## 2. Results: 20 runs before and 20 runs after each repair

| File | Runs | Passed | Failed | Failing runs | Evidence |
|---|---|---|---|---|---|
| `before_shared_state.py` | 20 | 2 | **18** | 90.0% | `evidence/flaky/repeated/` |
| `after_shared_state.py` | 20 | **20** | 0 | 0.0% | 〃 |
| `before_random_ids.py` | 20 | 11 | **9** | 45.0% | 〃 |
| `after_random_ids.py` | 20 | **20** | 0 | 0.0% | 〃 |

Per-run rows (seed, executed order, failed tests, first line of each failure) are in `results.csv`, the counts in `summary.txt`, and every run's console output and JUnit report in `raw/`.

## 3. Case 1: order dependence through shared state

### 3.1 The unstable tests

```python
SHOP = Bookstore({"A": 5})  # shared by every test in this module: the root cause

def test_initial_stock_is_full():          # I
    assert SHOP.stock == {"A": 5}

def test_place_reduces_stock():            # P
    SHOP.place("O1", "A", 2, 2000)
    assert SHOP.stock == {"A": 3}

def test_ship_keeps_stock():               # S
    SHOP.ship("O1")  # relies on P having placed O1 earlier
    assert SHOP.orders["O1"]["status"] == "SHIPPED"
    assert SHOP.stock == {"A": 3}
```

### 3.2 Root cause

The module-level `SHOP` object is created once at import and shared by all three tests. Two kinds of dependency follow from it:

- **Polluter and victim.** P changes the shared state (stock 5 → 3, order O1 added). I assumes the state is untouched, so I fails whenever P ran before it.
- **Hidden precondition.** S does not create the order it ships. It works only if P ran earlier. Otherwise `SHOP.orders["O1"]` raises `KeyError` (REQ-L5: unknown order ID).

From these two dependencies, the outcome of each of the 3! = 6 orders can be predicted without running anything:

| Order | Predicted failing tests | Observed in the 20 runs | Runs with this order |
|---|---|---|---|
| I > P > S | none | passed | 2 |
| I > S > P | S (`KeyError: 'O1'`) | failed: S | 5 |
| P > I > S | I (`{'A': 3} == {'A': 5}`) | failed: I | 4 |
| P > S > I | I | failed: I | 6 |
| S > I > P | S | failed: S | 1 |
| S > P > I | S and I | failed: S and I | 2 |

All six orders occurred among the 20 seeds, and **every observed outcome matches the prediction**.
- Per test: I failed in 4 + 6 + 2 = 12 runs and S in 5 + 1 + 2 = 8 runs, as reported in `summary.txt`.
- With a uniformly random order the pass probability is 1/6 ≈ 16.7%. In this sample, 2 of 20 seeds (10%) produced the passing order. The exact count depends on which seeds are used; the outcome of each order does not.

**Why the defect stays hidden.** The only passing order, I > P > S, is the **file order**, which pytest uses by default. A normal run gives 3 passed (`01_before_shared_file_order.txt`). The dependence appears only when the order changes, for example when tests are added, reordered, run in parallel, or run selectively.

Running S on its own already fails with `KeyError: 'O1'` (`03_before_ship_test_alone.txt`).

### 3.3 Repair: isolation

```python
@pytest.fixture
def shop():
    return Bookstore({"A": 5})         # function scope: a fresh shop for every test

def test_ship_keeps_stock(shop):
    shop.place("O1", "A", 2, 2000)     # the test arranges its own precondition
    shop.ship("O1")
    assert shop.orders["O1"]["status"] == "SHIPPED"
    assert shop.stock == {"A": 3}
```

- No state is shared, so no test can see another test's changes.
- S creates its own order, so it no longer needs another test to run first.
- The assertions and expected values are **unchanged**. The repair changes only how the state is set up, not what is checked.

This is the same pattern the real suite uses (`tests/conftest.py`: function-scoped `shop` fixture).

**After the repair:** the same 20 seeds and the same six orders gave **20/20 passing runs**. S also passes on its own (`04_after_ship_test_alone.txt`).

## 4. Case 2: uncontrolled randomness

### 4.1 The unstable test

```python
def test_five_orders_each_reduce_stock():
    shop = Bookstore({"A": 10})
    order_ids = [f"O{random.randint(1, 20)}" for _ in range(5)]  # uncontrolled dependency
    for order_id in order_ids:
        shop.place(order_id, "A", 1, 1000)
    assert shop.stock == {"A": 5}
    assert len(shop.orders) == 5
```

### 4.2 Root cause

The order IDs come from the global `random` module, which is never seeded, so every run draws different IDs. When two IDs collide, `place` correctly rejects the second order: `ValueError: duplicate order` (REQ-O1 requires a unique order ID). **The product behaves as specified. The defect is in the test**, which does not control one of its inputs.

**Expected failure rate.** A run fails when at least one collision occurs among 5 draws from 20 values:

    P(all distinct) = (20 · 19 · 18 · 17 · 16) / 20^5 = 1,860,480 / 3,200,000 = 0.5814
    P(failure)      = 1 − 0.5814 = 0.4186   (41.86%)

**Observed:** 9 of 20 runs failed (45.0%).
- For n = 20 runs, the expected number of failures is 20 × 0.4186 = 8.37, with a standard deviation of √(20 × 0.4186 × 0.5814) = 2.21.
- So 9 failures is well within the expected variation.
- The exact count will differ on every repetition. This is what "flaky" means.

Every failing run failed with `ValueError: duplicate order`. The test prints its IDs, and pytest shows that output for failing tests, so each failure log shows the collision:

| Run | Generated IDs | Duplicate |
|---|---|---|
| 2 | O19, O3, O7, O19, O2 | O19 |
| 3 | O17, O20, O14, O20, O17 | O20, O17 |
| 11 | O17, O13, O11, O2, O11 | O11 |
| 12 | O15, O9, O6, O1, O15 | O15 |
| 15 | O19, O19, O18, O7, O18 | O19, O18 |
| 16 | O5, O10, O5, O6, O11 | O5 |
| 18 | O16, O1, O20, O8, O8 | O8 |
| 19 | O5, O3, O3, O20, O8 | O3 |
| 20 | O10, O1, O1, O17, O2 | O1 |

The `FLAKY_DEMO_SEED` value does **not** reproduce these runs, because the test uses the unseeded global generator. This loss of reproducibility is itself part of the problem.

### 4.3 Repair: a controlled, injected dependency

```python
@pytest.fixture
def next_order_id():
    counter = itertools.count(1)
    return lambda: f"O{next(counter)}"      # O1, O2, O3, ...

def test_five_orders_each_reduce_stock(next_order_id):
    shop = Bookstore({"A": 10})
    order_ids = [next_order_id() for _ in range(5)]
    ...                                      # assertions unchanged
```

The test now receives its ID source from a fixture instead of calling the global generator. The IDs are **unique by construction** and identical in every run.

**After the repair:** 20/20 passing runs.

**Why not simply call `random.seed(…)`?** Seeding would make the test *reproducible* but not *correct*. With five draws from 20 values, about 42% of seeds still produce a collision. A seeded test that happens to use such a seed fails every time, and changing the seed or the number of draws would silently move the test between passing and failing. The requirement the test depends on is uniqueness, so uniqueness must be guaranteed, not left to chance.

## 5. Conclusions and relation to the real suite

- **A green run does not prove independence.** In case 1 the default order passes, and the defect appears only under a different order. Executing the tests in several controlled orders, with a logged seed so that failures can be reproduced, is a cheap way to expose such dependencies.
- **Flaky tests erode trust in CI.** A 45%-failing test turns red builds into noise. Developers learn to rerun instead of investigating, and a real regression such as CI run 2 (`docs/ci.md`) could be dismissed as "just flaky".
- **The real suite was designed against both causes.**
  - Every test gets fresh state from function-scoped fixtures (`tests/conftest.py`). No module-level mutable object exists in `tests/`.
  - No test uses randomness, time or external resources. All inputs are fixed literals from the test design.
  - This was checked, not just claimed:
    - `git grep -nE "random|time|datetime|sleep|os\.environ" -- tests/` finds no match (exit code 1, `07_suite_no_randomness_or_time.txt`).
    - The only module-level assignment in `tests/` is the immutable integer constant `O1_TOTAL = 3000` in `tests/test_lifecycle.py:12` (`08_suite_module_level_assignments.txt`).
- **Limitation.** We did not run the real suite under many random orders, because a plugin like `pytest-randomly` is not in `requirements.txt`. The `flaky_demo/conftest.py` hook applies only to `flaky_demo/`. Running the real suite under several shuffled orders is a possible follow-up.

## 6. Reproduction

```powershell
# repeat all four files 20 times each (seed i for run i)
.venv\Scripts\python tools\flaky\run_repeated.py --runs 20 --out evidence/flaky/<new-dir>

# reproduce a single order of case 1, e.g. seed 2
$env:FLAKY_DEMO_SEED = "2"; .venv\Scripts\python -m pytest -v flaky_demo/before_shared_state.py; Remove-Item Env:FLAKY_DEMO_SEED

# default (file) order, which hides the dependence
.venv\Scripts\python -m pytest -v flaky_demo/before_shared_state.py
```
