# Assumptions and Interpretations

Status: **APPROVED** by the team on 2026-12-24 (Phase A, step 1).

The requirements (course brief §4) are the only test oracle. Where they leave a point open, the interpretation used by the test design is recorded here, with the reasoning. Each assumption is referenced as `A-NN` in [`test-design.md`](test-design.md) and in test docstrings. A test whose expected result depends on an assumption cites it, so a failing test can be traced to either a requirement or an assumption.

| ID | Topic | Interpretation used | Reasoning | Status |
|----|-------|---------------------|-----------|--------|
| A-01 | Order subtotal | The subtotal of an order is `quantity × unit_price`, and the stored total is the order total of that subtotal with the order's `premium`, `coupon` and `express` flags (REQ-P6…P8). | REQ-O4 says "stores its calculated total" without naming the formula; the only total defined by the requirements is the pricing total, and `quantity` and `unit_price` are the only amount inputs. | approved |
| A-02 | Scope of REQ-P1 | A negative subtotal raises `ValueError` in **all three** pricing functions: `discount_rate`, `shipping_fee` and `order_total`. | REQ-P1 is stated for "subtotals" in the Pricing section without restricting it to one function; all three take a subtotal. | approved |
| A-03 | "Do not stack" (REQ-P4) | A premium customer receives only the premium rate (10% or 15%); the coupon has no effect on the rate. | Not stacking means the two discounts are never added (no 15 + 5 = 20 or 10 + 5 = 15). Reading it instead as "the larger discount applies" gives the same result, because the premium rate (≥ 10%) is always larger than the coupon rate (5%). | approved |
| A-04 | Order-ID uniqueness | An order ID is unique among **all stored orders, whatever their status**. Reusing the ID of a `SHIPPED` or `CANCELLED` order raises `ValueError` and changes nothing. | REQ-O1 requires "a unique order ID"; shipped and cancelled orders remain stored (terminal states, REQ-L4), so their IDs are still in use. | approved |
| A-05 | Unknown ID has no side effects | When `ship`/`cancel` raises `KeyError` for an unknown ID (REQ-L5), `stock` and `orders` are unchanged. | REQ-L5 only names the exception. A failed operation on an order that does not exist has nothing it could legitimately change; this matches the "must not change" rule that REQ-O3 and REQ-L4 give for every other failure. | approved |
| A-06 | Return values | The return values of `place`, `ship` and `cancel` are not specified and are **not asserted**. Effects are checked through `shop.stock` and `shop.orders`. | The requirements describe only state changes and exceptions. | approved |
| A-07 | Other SKUs | An order changes the stock of its own SKU only; the stock of every other SKU is unchanged. | REQ-O4: "decreases stock by its quantity", i.e. the stock of the ordered item. | approved |
| A-08 | Several invalid conditions | The validation order is not specified. Each negative test violates exactly one condition of REQ-O1 and asserts only the exception type. | Avoids depending on an unspecified precedence. Error messages are not specified either, so they are never matched. | approved |

Out of scope (brief §4): inputs of other types (non-Boolean flags, non-integer amounts, non-string IDs/SKUs, negative initial stock). Behaviour for such inputs is not tested and not reported as a defect.
