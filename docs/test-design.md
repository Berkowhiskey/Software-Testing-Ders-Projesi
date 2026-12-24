# Test Design — Bookstore

Status: **APPROVED v1** by the team on 2026-12-24 (Phase A, step 1). Tests in `tests/` are derived from this version.

This document derives test cases **only from the functional requirements** (REQ-P1…P8, REQ-O1…O4, REQ-L1…L5; see `CLAUDE.md` §5 / the course brief §4). The supplied implementation is *not* used as an oracle: every expected value below is computed by hand from the requirements, with the arithmetic shown where it is not obvious. Interpretations of ambiguous points are recorded in [`assumptions.md`](assumptions.md) and referenced as `A-NN`.

Conventions
- All money values are integer cents. `T` = True, `F` = False, `–` = don't care, `VE` = `ValueError`, `KE` = `KeyError`.
- Design item IDs: `EP-*` equivalence partition, `BV-*` boundary value, `DT-*` decision-table rule, `OT-*` order-total case, `ST-*` state transition. Every test will list at least one REQ ID and one design item ID in the first line of its docstring.
- Discount percentages are what `discount_rate` returns; the discount **amount** is `floor(subtotal × rate / 100)` (REQ-P7). Because subtotal ≥ 0 and rate ≥ 0, integer floor division gives exactly this value.

---

## 1. Pricing — equivalence partitioning (REQ-P1, P2, P3, P5)

The subtotal domain is split by the two thresholds in the requirements: **10,000** (discount, REQ-P2) and **15,000** (shipping, REQ-P5). The union of both splits gives four subtotal partitions. Each Boolean flag has two partitions; their combinations are covered exhaustively by the decision tables in §3.

| ID | Input | Partition | Valid? | Representative | Relevant to |
|----|-------|-----------|--------|----------------|-------------|
| EP-P-01 | subtotal | subtotal < 0 | invalid → VE | −500 | REQ-P1 (all three functions, A-02) |
| EP-P-02 | subtotal | 0 ≤ subtotal < 10,000 | valid | 5,000 | below both thresholds |
| EP-P-03 | subtotal | 10,000 ≤ subtotal < 15,000 | valid | 12,000 | ≥ discount threshold, < shipping threshold |
| EP-P-04 | subtotal | subtotal ≥ 15,000 | valid | 20,000 | above both thresholds |
| EP-P-05 | premium | T / F | valid | both | REQ-P2, P3, P5 |
| EP-P-06 | coupon | T / F | valid | both | REQ-P3, P4 |
| EP-P-07 | express | T / F | valid | both | REQ-P5 |

Expected results for the representatives. Most are exercised by the decision-table tests in §3, which use the same values; the two combinations the tables do not use (discount at 20,000 and shipping at 12,000) get their own EP tests, and −500 is used by the negative rules DT-D-N and DT-S-N.

| Representative | discount_rate (premium, coupon) | shipping_fee (premium, express) |
|---|---|---|
| 5,000 (EP-P-02) | (T,–)→10, (F,T)→5, (F,F)→0 | (T,–)→500, (F,T)→1500, (F,F)→1000 |
| 12,000 (EP-P-03) | (T,–)→15, (F,T)→5, (F,F)→0 | (T,–)→500, (F,T)→1500, (F,F)→1000 |
| 20,000 (EP-P-04) | (T,–)→15, (F,T)→5, (F,F)→0 | any → 0 |
| −500 (EP-P-01) | VE | VE |

## 2. Pricing — boundary value analysis (REQ-P1, P2, P3, P5)

Boundaries: the lower bound of the valid domain (0 / −1), the discount threshold (9,999 / 10,000 / 10,001) and the shipping threshold (14,999 / 15,000 / 15,001). "At least" in REQ-P2 and REQ-P5 means the threshold value itself is in the upper partition.

### 2.1 `discount_rate(subtotal, premium, coupon)`

| ID | subtotal | premium | coupon | Expected | Reason |
|----|---------:|:-------:|:------:|---------:|--------|
| BV-P-01 | −1 | F | F | VE | largest invalid value (REQ-P1) |
| BV-P-02 | 0 | F | F | 0 | smallest valid value, zero is valid (REQ-P1, P3) |
| BV-P-03 | 0 | T | F | 10 | 0 < 10,000 → premium 10% (REQ-P2) |
| BV-P-04 | 9,999 | T | F | 10 | just below threshold (REQ-P2) |
| BV-P-05 | 10,000 | T | F | 15 | **at** threshold, "at least" (REQ-P2) |
| BV-P-06 | 10,001 | T | F | 15 | just above threshold (REQ-P2) |
| BV-P-07 | 9,999 | F | T | 5 | threshold must not affect non-premium (REQ-P3) |
| BV-P-08 | 10,000 | F | T | 5 | threshold must not affect non-premium (REQ-P3) |

### 2.2 `shipping_fee(subtotal, premium, express)`

The threshold is checked for each of the three below-threshold fee categories, because each category is a separate rule in REQ-P5.

| ID | subtotal | premium | express | Expected | Reason |
|----|---------:|:-------:|:-------:|---------:|--------|
| BV-P-09 | −1 | F | F | VE | largest invalid value (REQ-P1, A-02) |
| BV-P-10 | 0 | F | F | 1000 | smallest valid value is below the threshold |
| BV-P-11 | 14,999 | F | F | 1000 | just below threshold, standard |
| BV-P-12 | 15,000 | F | F | 0 | **at** threshold, "at least" → free |
| BV-P-13 | 15,001 | F | F | 0 | just above threshold |
| BV-P-14 | 14,999 | T | F | 500 | just below threshold, premium |
| BV-P-15 | 15,000 | T | F | 0 | at threshold, premium |
| BV-P-16 | 14,999 | F | T | 1500 | just below threshold, non-premium express |
| BV-P-17 | 15,000 | F | T | 0 | at threshold, non-premium express |

### 2.3 `order_total(subtotal, premium, coupon, express)` — domain boundary

| ID | subtotal | premium | coupon | express | Expected | Arithmetic |
|----|---------:|:-------:|:------:|:-------:|---------:|------------|
| BV-P-18 | −1 | F | F | F | VE | REQ-P1 (A-02) |
| BV-P-19 | 0 | F | F | F | 1000 | 0 − floor(0×0/100) + 1000 = 1000 |

Threshold boundaries of `order_total` are covered in §4 (OT-01…OT-03, OT-06, OT-07).

## 3. Pricing — decision tables

Both tables use exactly the conditions required by the brief: the threshold condition plus two Boolean flags. The threshold condition is only defined for valid subtotals (subtotal ≥ 0); **negative subtotals are handled by a separate rule** (`-N`) that takes precedence over every other rule.

### 3.1 Discount (REQ-P2, P3, P4)

Conditions: C1 = subtotal ≥ 10,000 · C2 = premium · C3 = coupon. Precondition: subtotal ≥ 0.

**Complete table** (2³ = 8 rules)

| Rule | C1 ≥10,000 | C2 premium | C3 coupon | Action: rate | Test subtotal |
|------|:---:|:---:|:---:|---:|---:|
| DT-D-C1 | T | T | T | 15 | 12,000 |
| DT-D-C2 | T | T | F | 15 | 12,000 |
| DT-D-C3 | T | F | T | 5 | 12,000 |
| DT-D-C4 | T | F | F | 0 | 12,000 |
| DT-D-C5 | F | T | T | 10 | 5,000 |
| DT-D-C6 | F | T | F | 10 | 5,000 |
| DT-D-C7 | F | F | T | 5 | 5,000 |
| DT-D-C8 | F | F | F | 0 | 5,000 |
| DT-D-N | subtotal < 0 | – | – | VE | −500 |

**Reduced table** (8 → 4 rules, plus DT-D-N)

| Rule | C1 | C2 | C3 | Rate | Merges | Justification of `–` |
|------|:---:|:---:|:---:|---:|---|---|
| DT-D-R1 | T | T | – | 15 | C1, C2 | REQ-P4: premium and coupon discounts do not stack, so for a premium customer the coupon cannot change the rate (A-03). |
| DT-D-R2 | F | T | – | 10 | C5, C6 | Same argument as DT-D-R1. |
| DT-D-R3 | – | F | T | 5 | C3, C7 | REQ-P3 gives non-premium customers 5% with a coupon with no reference to the subtotal; the 10,000 threshold belongs only to the premium rule (REQ-P2). |
| DT-D-R4 | – | F | F | 0 | C4, C8 | Same argument as DT-D-R3. |
| DT-D-N | <0 | – | – | VE | — | REQ-P1: a negative subtotal is invalid whatever the flags. |

### 3.2 Shipping (REQ-P5)

Conditions: C1 = subtotal ≥ 15,000 · C2 = premium · C3 = express. Precondition: subtotal ≥ 0.

**Complete table** (2³ = 8 rules)

| Rule | C1 ≥15,000 | C2 premium | C3 express | Action: fee | Test subtotal |
|------|:---:|:---:|:---:|---:|---:|
| DT-S-C1 | T | T | T | 0 | 20,000 |
| DT-S-C2 | T | T | F | 0 | 20,000 |
| DT-S-C3 | T | F | T | 0 | 20,000 |
| DT-S-C4 | T | F | F | 0 | 20,000 |
| DT-S-C5 | F | T | T | 500 | 5,000 |
| DT-S-C6 | F | T | F | 500 | 5,000 |
| DT-S-C7 | F | F | T | 1500 | 5,000 |
| DT-S-C8 | F | F | F | 1000 | 5,000 |
| DT-S-N | subtotal < 0 | – | – | VE | −500 |

**Reduced table** (8 → 4 rules, plus DT-S-N)

| Rule | C1 | C2 | C3 | Fee | Merges | Justification of `–` |
|------|:---:|:---:|:---:|---:|---|---|
| DT-S-R1 | T | – | – | 0 | C1–C4 | REQ-P5: shipping is free for subtotals of at least 15,000; customer type and express only matter "below this threshold". |
| DT-S-R2 | F | T | – | 500 | C5, C6 | REQ-P5: "premium shipping costs 500"; the express surcharge is defined only for *non-premium* customers. |
| DT-S-R3 | F | F | T | 1500 | C7 | no reduction possible |
| DT-S-R4 | F | F | F | 1000 | C8 | no reduction possible |
| DT-S-N | <0 | – | – | VE | — | REQ-P1 (A-02). |

### 3.3 How the tables become tests

Every **complete** rule (C1–C8) and the negative rule become test rows; each row also cites its reduced rule (e.g. `DT-D-C1, DT-D-R1`). With only three Boolean conditions this costs 8 + 8 rows, and it checks the reductions themselves: a don't-care is a claim about the specification, and testing both values of a `–` would reveal an implementation that wrongly depends on that condition. The negative rule is tested with all four flag combinations.

Test subtotals are mid-partition values (5,000 / 12,000 / 20,000) so that each decision-table test exercises the decision logic and not a threshold; thresholds are tested separately in §2.

## 4. Pricing — order total, rounding and shipping basis (REQ-P4, P6, P7, P8)

Formula (REQ-P6, P7): `total = subtotal − floor(subtotal × rate / 100) + fee`, where `fee` is computed from the **original** subtotal (REQ-P8).

Partitions used here: discount amount is a whole number of cents vs. fractional (must be rounded down); discounted subtotal on the same vs. the other side of the shipping threshold.

| ID | subtotal | prem | coup | expr | rate | discount (exact → floor) | fee | Expected total | Purpose |
|----|---:|:-:|:-:|:-:|---:|---|---:|---:|---|
| OT-01 | 10,000 | T | F | F | 15 | 1,500.00 → 1,500 | 500 | 10,000 − 1,500 + 500 = **9,000** | P6, whole discount, at threshold |
| OT-02 | 9,999 | T | F | F | 10 | 999.90 → 999 | 500 | 9,999 − 999 + 500 = **9,500** | P7 rounding down |
| OT-03 | 10,001 | T | F | F | 15 | 1,500.15 → 1,500 | 500 | 10,001 − 1,500 + 500 = **9,001** | P7 rounding down |
| OT-04 | 1,999 | F | T | F | 5 | 99.95 → 99 | 1,000 | 1,999 − 99 + 1,000 = **2,900** | P7, fraction close to 1 |
| OT-05 | 19 | F | T | F | 5 | 0.95 → 0 | 1,000 | 19 − 0 + 1,000 = **1,019** | P7, discount rounds to 0 |
| OT-06 | 14,999 | T | F | F | 15 | 2,249.85 → 2,249 | 500 | 14,999 − 2,249 + 500 = **13,250** | P7, just below free shipping |
| OT-07 | 15,000 | T | F | F | 15 | 2,250.00 → 2,250 | 0 | 15,000 − 2,250 + 0 = **12,750** | **P8**: discounted 12,750 < 15,000, yet shipping stays free |
| OT-08 | 15,000 | F | T | T | 5 | 750.00 → 750 | 0 | 15,000 − 750 + 0 = **14,250** | **P8** with coupon; express irrelevant above threshold |
| OT-09 | 16,000 | T | T | F | 15 | 2,400.00 → 2,400 | 0 | 16,000 − 2,400 + 0 = **13,600** | **P4** no stacking (not 20%), P8 |
| OT-10 | 5,000 | T | T | T | 10 | 500.00 → 500 | 500 | 5,000 − 500 + 500 = **5,000** | **P4** (not 15%) and premium fee (not express 1,500) |
| OT-11 | 5,000 | F | T | T | 5 | 250.00 → 250 | 1,500 | 5,000 − 250 + 1,500 = **6,250** | P3 + non-premium express |
| OT-12 | 0 | T | F | F | 10 | 0 → 0 | 500 | 0 − 0 + 500 = **500** | zero subtotal is valid (P1) |

## 5. Order placement — equivalence partitioning (REQ-O1…O4)

Fixture for all order tests: a fresh `Bookstore({'A': 5, 'B': 3, 'Z': 0})` per test.

| ID | Input / condition | Partition | Valid? | Representative |
|----|-------------------|-----------|--------|----------------|
| EP-O-01 | all inputs | new ID, existing SKU, 1 ≤ qty ≤ stock, price ≥ 1 | valid | `place('O1','A',2,2500)` |
| EP-O-02 | order ID | already used by a stored order (any status, A-04) | invalid → VE | `'O1'` twice |
| EP-O-03 | SKU | not a key of the stock | invalid → VE | `'X'` |
| EP-O-04 | quantity | qty ≤ 0 | invalid → VE | −1 |
| EP-O-05 | quantity vs stock | qty > available stock | invalid → VE | 6 for A (stock 5) |
| EP-O-06 | unit price | price ≤ 0 | invalid → VE | −1 |
| EP-O-07 | SKU stock | existing SKU whose stock is 0 (every positive qty is insufficient) | invalid → VE | `'Z'`, qty 1 |

For **every invalid partition** the test also asserts REQ-O3: `shop.stock` and `shop.orders` are deep-copied before the call and must be equal after `pytest.raises(ValueError)`. Each invalid test violates exactly one condition (A-08).

Expected results for a **valid** order (REQ-O4): stock of the ordered SKU decreases by the quantity, the other SKUs are unchanged (A-07), and `shop.orders[id] == {'sku': sku, 'quantity': qty, 'total': expected_total, 'status': 'PLACED'}`, where `expected_total = order_total(qty × price, …)` is computed by hand (A-01).

## 6. Order placement — boundary value analysis (REQ-O1, O2, O3, O4)

Stock of `'A'` is 5. Boundaries: quantity 0/1 (positive), quantity stock/stock+1 (sufficient stock), unit price 0/1 (positive), stock 0.
Totals for valid rows use non-premium, no coupon, standard shipping: `total = qty × price − 0 + 1,000` (all subtotals < 15,000).

| ID | Call | Expected | Stock A after | Stored total |
|----|------|----------|---:|---:|
| BV-O-01 | `place('O1','A',0,1000)` | VE, no change | 5 | — |
| BV-O-02 | `place('O1','A',1,1000)` | PLACED | 4 | 1,000 + 1,000 = 2,000 |
| BV-O-03 | `place('O1','A',4,1000)` | PLACED | 1 | 4,000 + 1,000 = 5,000 |
| BV-O-04 | `place('O1','A',5,1000)` — exactly the stock (REQ-O2) | PLACED | 0 | 5,000 + 1,000 = 6,000 |
| BV-O-05 | `place('O1','A',6,1000)` — stock + 1 | VE, no change | 5 | — |
| BV-O-06 | `place('O1','A',1,0)` | VE, no change | 5 | — |
| BV-O-07 | `place('O1','A',1,1)` | PLACED | 4 | 1 + 1,000 = 1,001 |
| BV-O-08 | `place('O1','Z',1,1000)` — stock 0 | VE, no change | (Z stays 0) | — |
| BV-O-09 | `place('O1','A',5,1000)` then `place('O2','A',1,1000)` — stock exhausted | 2nd call VE, O1 unchanged | 0 | O1: 6,000 |

## 7. Order placement — stored total integrates pricing (REQ-O4, A-01)

These check that the total stored by `place` is the requirement-defined total of `qty × price`, including flags passed through `place`.

| ID | Call | Subtotal | Expected total (arithmetic) |
|----|------|---:|---|
| OI-01 | `place('O1','A',2,2500)` | 5,000 | 5,000 − 0 + 1,000 = **6,000** |
| OI-02 | `place('O1','A',4,2500, premium=True)` | 10,000 | 10,000 − 1,500 + 500 = **9,000** (15% at threshold) |
| OI-03 | `place('O1','A',3,5000, coupon=True, express=True)` | 15,000 | 15,000 − 750 + 0 = **14,250** (free shipping on original subtotal) |
| OI-04 | `place('O1','A',1,1999, coupon=True, express=True)` | 1,999 | 1,999 − floor(99.95)=99 + 1,500 = **3,400** |

## 8. Order lifecycle — state-transition table (REQ-L1…L5, REQ-O1)

States: `NONE` (order ID unknown to the shop), `PLACED`, `SHIPPED`, `CANCELLED`.
Events: `place(id, …)` with otherwise valid arguments, `ship(id)`, `cancel(id)`.
Setup for each row: fresh `Bookstore({'A': 5, 'B': 3, 'Z': 0})`, order `'O1'` = `place('O1','A',2,1000)` (stock A becomes 3), then the events needed to reach the *From* state.

### 8.1 Complete state × event table (4 states × 3 events = 12 cells)

| ID | From | Event | Expected | Next state | Stock A afterwards | Req. |
|----|------|-------|----------|-----------|---:|---|
| ST-01 | NONE | place (valid) | ok | PLACED | 5 → 3 | O1, O4 |
| ST-02 | NONE | ship | **KE** | NONE | 5 (unchanged, A-05) | L5 |
| ST-03 | NONE | cancel | **KE** | NONE | 5 (unchanged, A-05) | L5 |
| ST-04 | PLACED | place same ID | VE | PLACED | 3 (unchanged) | O1, O3 |
| ST-05 | PLACED | ship | ok | SHIPPED | 3 (unchanged) | L1, L2 |
| ST-06 | PLACED | cancel | ok | CANCELLED | 3 → 5 (restored) | L1, L3 |
| ST-07 | SHIPPED | place same ID | VE | SHIPPED | 3 | O1, O3, A-04 |
| ST-08 | SHIPPED | ship | VE | SHIPPED | 3 | L1, L4 |
| ST-09 | SHIPPED | cancel | VE | SHIPPED | 3 (not restored) | L1, L4 |
| ST-10 | CANCELLED | place same ID | VE | CANCELLED | 5 | O1, O3, A-04 |
| ST-11 | CANCELLED | ship | VE | CANCELLED | 5 | L1, L4 |
| ST-12 | CANCELLED | cancel | VE | CANCELLED | 5 (restored only once) | L3, L4 |

Valid transitions: ST-01, ST-05, ST-06. All other cells are invalid transitions. For every invalid cell the test snapshots `copy.deepcopy(shop.stock)` and `copy.deepcopy(shop.orders)` and asserts both are unchanged after the exception (REQ-O3, REQ-L4; A-05 for the KeyError cells).

### 8.2 Transition sequences (multi-step paths)

| ID | Steps | Expected | Req. |
|----|-------|----------|---|
| ST-S1 | place O1 (2 of A) → cancel O1 → cancel O1 | 2nd cancel VE; stock A = 5 (= initial, restored exactly once); status CANCELLED | L3, L4 |
| ST-S2 | place O1 (2 of A) → place O2 (1 of A) → cancel O1 | stock A: 5 → 3 → 2 → 4; O2 still PLACED with its data unchanged | L3, O4 |
| ST-S3 | place O1 → ship O1 → cancel O1 | cancel VE; status SHIPPED; stock A = 3 | L2, L4 |
| ST-S4 | place O1 (5 of A, exact stock) → cancel O1 → place O2 (5 of A) | stock 5 → 0 → 5 → 0; O2 PLACED (restored stock is usable) | O2, L3 |
| ST-S5 | place O1 → ship `'NOPE'` / cancel `'NOPE'` | KE; O1 and stock unchanged (unknown ID in a non-empty shop) | L5, A-05 |

## 9. Planned test files

| File | Content |
|------|---------|
| `tests/conftest.py` | function-scoped `shop` fixture returning a fresh `Bookstore({'A': 5, 'B': 3, 'Z': 0})`; snapshot helper |
| `tests/test_pricing.py` | §1–§4: EP, BV-P, DT-D, DT-S, OT |
| `tests/test_orders.py` | §5–§7: EP-O, BV-O, OI |
| `tests/test_lifecycle.py` | §8: ST-01…ST-12, ST-S1…ST-S5 |

## 10. Requirement coverage by design items (summary)

| Requirement | Design items |
|---|---|
| REQ-P1 | EP-P-01, BV-P-01/02/03/09/10/18/19, DT-D-N, DT-S-N, OT-12 |
| REQ-P2 | EP-P-02…05, BV-P-03…06, DT-D-C1/C2/C5/C6, DT-D-R1/R2, OI-02 |
| REQ-P3 | EP-P-02…06, BV-P-02/07/08, DT-D-C3/C4/C7/C8, DT-D-R3/R4, OT-11, OI-03/04 |
| REQ-P4 | EP-P-06, DT-D-C1/C5, DT-D-R1/R2, OT-09, OT-10 |
| REQ-P5 | EP-P-02…05, EP-P-07, BV-P-10…17, DT-S-C1…C8, DT-S-R1…R4, OT-10/11, OI-02…04 |
| REQ-P6 | OT-01…OT-12, BV-P-19 |
| REQ-P7 | OT-02…OT-06, OI-04 |
| REQ-P8 | OT-07, OT-08, OT-09, OI-03 |
| REQ-O1 | EP-O-01…07, BV-O-01…09, ST-01/04/07/10 |
| REQ-O2 | BV-O-04, BV-O-09, ST-S4 |
| REQ-O3 | EP-O-02…07, BV-O-01/05/06/08/09, ST-04/07/10 |
| REQ-O4 | EP-O-01, BV-O-02/03/04/07, OI-01…04, ST-01, ST-S2 |
| REQ-L1 | ST-05, ST-06, ST-08, ST-09, ST-11, ST-12 |
| REQ-L2 | ST-05, ST-S3 |
| REQ-L3 | ST-06, ST-12, ST-S1, ST-S2, ST-S4 |
| REQ-L4 | ST-08, ST-09, ST-11, ST-12, ST-S1, ST-S3 |
| REQ-L5 | ST-02, ST-03, ST-S5 |

The full requirement ↔ design item ↔ test mapping will be generated into `docs/traceability.md` once the tests exist.
