"""Mutant definitions for the controlled mutation experiment.

Every mutant is a single change to the corrected implementation (tag `fixed`):
`original` must occur exactly once on the given line and is replaced by `mutated`.
The runner (run_mutants.py) refuses to apply a mutant whose `original` text is not
found exactly once, so a definition cannot silently drift away from the code.

Operator classes:
  ROR  relational operator replacement
  AOR  arithmetic operator replacement (including augmented assignment)
  BOOL Boolean / logical replacement (connective swap, negation, condition -> False)
  CRP  constant replacement

`equivalence_argument` stays None unless a mutant survived every test and a written
argument shows that no in-scope input can distinguish it from the original. Such an
argument is added only after the run and after review; it is never assumed.
"""

MUTANTS = [
    # ---- relational operator replacement -------------------------------------
    dict(id="M01", file="bookstore/pricing.py", line=4, operator="ROR",
         original="subtotal >= 10000", mutated="subtotal > 10000",
         intent="REQ-P2: premium 15% must start at exactly 10,000 (re-creates DEF-01)"),
    dict(id="M02", file="bookstore/pricing.py", line=16, operator="ROR",
         original="subtotal >= 15000", mutated="subtotal > 15000",
         intent="REQ-P5: free shipping must start at exactly 15,000"),
    dict(id="M03", file="bookstore/pricing.py", line=2, operator="ROR",
         original="subtotal < 0", mutated="subtotal <= 0",
         intent="REQ-P1: zero is a valid subtotal"),
    dict(id="M04", file="bookstore/orders.py", line=14, operator="ROR",
         original="quantity > self.stock[sku]", mutated="quantity >= self.stock[sku]",
         intent="REQ-O2: ordering exactly the available stock is permitted (re-creates DEF-02)"),
    dict(id="M05", file="bookstore/orders.py", line=12, operator="ROR",
         original="quantity <= 0", mutated="quantity < 0",
         intent="REQ-O1: quantity 0 is not positive and must be rejected"),

    # ---- arithmetic operator replacement -------------------------------------
    dict(id="M06", file="bookstore/pricing.py", line=26, operator="AOR",
         original="// 100", mutated="/ 100",
         intent="REQ-P7: the discount is rounded down to whole cents"),
    dict(id="M07", file="bookstore/pricing.py", line=27, operator="AOR",
         original="subtotal - discount", mutated="subtotal + discount",
         intent="REQ-P6: total = subtotal - discount + shipping"),
    dict(id="M08", file="bookstore/orders.py", line=16, operator="AOR",
         original="quantity * unit_price", mutated="quantity + unit_price",
         intent="A-01: subtotal = quantity x unit price"),
    dict(id="M09", file="bookstore/orders.py", line=17, operator="AOR",
         original="-= quantity", mutated="+= quantity",
         intent="REQ-O4: a successful order decreases stock by its quantity"),
    dict(id="M10", file="bookstore/orders.py", line=32, operator="AOR",
         original="+= order['quantity']", mutated="-= order['quantity']",
         intent="REQ-L3: cancellation restores the reserved stock"),

    # ---- Boolean / logical replacement ---------------------------------------
    dict(id="M11", file="bookstore/pricing.py", line=4, operator="BOOL",
         original="premium and subtotal", mutated="premium or subtotal",
         intent="REQ-P2/P3: the 15% rate needs premium AND the threshold"),
    dict(id="M12", file="bookstore/orders.py", line=12, operator="BOOL",
         original="unit_price <= 0", mutated="False",
         intent="REQ-O1: unit price must be positive (one sub-condition of a compound decision removed)"),
    dict(id="M13", file="bookstore/pricing.py", line=20, operator="BOOL",
         original="if express:", mutated="if not express:",
         intent="REQ-P5: 1,500 only for non-premium express below 15,000"),
    dict(id="M14", file="bookstore/orders.py", line=30, operator="BOOL",
         original="order['status'] != 'PLACED'", mutated="False",
         intent="REQ-L1/L4: only PLACED orders can be cancelled (cancel guard removed)"),

    # ---- constant replacement ------------------------------------------------
    dict(id="M15", file="bookstore/pricing.py", line=16, operator="CRP",
         original="15000", mutated="10000",
         intent="REQ-P5: free-shipping threshold constant"),
    dict(id="M16", file="bookstore/pricing.py", line=19, operator="CRP",
         original="return 500", mutated="return 1000",
         intent="REQ-P5: premium shipping fee below 15,000 is 500"),
    dict(id="M17", file="bookstore/orders.py", line=19, operator="CRP",
         original="'PLACED'", mutated="'SHIPPED'",
         intent="REQ-O4: a new order enters PLACED status"),
]

for _m in MUTANTS:
    _m["batch"] = 1

# Batch 2 (added after iteration 1, agreed before it was run): one single change at
# every site batch 1 did not mutate -- every remaining decision and sub-condition,
# every remaining return and threshold constant, every remaining arithmetic operator.
# Deliberately not mutated:
#   orders.py:20 `return total` -- the return value of place() is not specified by
#       the requirements (assumption A-06), so a surviving mutant there would show an
#       unspecified behaviour, not a weakness of the tests;
#   orders.py:5 `dict(stock)` -- no relational, arithmetic, Boolean or constant
#       replacement applies to this statement.
BATCH2 = [
    # ---- remaining decisions and sub-conditions ------------------------------
    dict(id="M18", file="bookstore/pricing.py", line=6, operator="BOOL",
         original="if premium:", mutated="if not premium:",
         intent="REQ-P2: premium below 10,000 gets 10%"),
    dict(id="M19", file="bookstore/pricing.py", line=8, operator="BOOL",
         original="if coupon:", mutated="if not coupon:",
         intent="REQ-P3: non-premium gets 5% only with a coupon"),
    dict(id="M20", file="bookstore/pricing.py", line=18, operator="BOOL",
         original="if premium:", mutated="if not premium:",
         intent="REQ-P5: premium shipping below 15,000 is 500"),
    dict(id="M21", file="bookstore/pricing.py", line=14, operator="ROR",
         original="subtotal < 0", mutated="subtotal <= 0",
         intent="REQ-P1: zero is a valid subtotal for shipping"),
    dict(id="M22", file="bookstore/orders.py", line=10, operator="BOOL",
         original="order_id in self.orders", mutated="False",
         intent="REQ-O1: the order ID must be unique (duplicate guard removed)"),
    dict(id="M23", file="bookstore/orders.py", line=12, operator="BOOL",
         original="sku not in self.stock", mutated="False",
         intent="REQ-O1/O3: an unknown SKU raises ValueError (sub-condition removed)"),
    dict(id="M24", file="bookstore/orders.py", line=24, operator="BOOL",
         original="order['status'] != 'PLACED'", mutated="False",
         intent="REQ-L1/L4: only PLACED orders can be shipped (ship guard removed)"),

    # ---- remaining constants -------------------------------------------------
    dict(id="M25", file="bookstore/pricing.py", line=4, operator="CRP",
         original="10000", mutated="10001",
         intent="REQ-P2: discount threshold constant"),
    dict(id="M26", file="bookstore/pricing.py", line=5, operator="CRP",
         original="return 15", mutated="return 10",
         intent="REQ-P2: premium rate at or above 10,000 is 15%"),
    dict(id="M27", file="bookstore/pricing.py", line=7, operator="CRP",
         original="return 10", mutated="return 5",
         intent="REQ-P2: premium rate below 10,000 is 10%"),
    dict(id="M28", file="bookstore/pricing.py", line=9, operator="CRP",
         original="return 5", mutated="return 0",
         intent="REQ-P3: coupon rate is 5%"),
    dict(id="M29", file="bookstore/pricing.py", line=10, operator="CRP",
         original="return 0", mutated="return 5",
         intent="REQ-P3: no discount without premium or coupon"),
    dict(id="M30", file="bookstore/pricing.py", line=17, operator="CRP",
         original="return 0", mutated="return 500",
         intent="REQ-P5: shipping is free at or above 15,000"),
    dict(id="M31", file="bookstore/pricing.py", line=21, operator="CRP",
         original="return 1500", mutated="return 1000",
         intent="REQ-P5: non-premium express shipping is 1,500"),
    dict(id="M32", file="bookstore/pricing.py", line=22, operator="CRP",
         original="return 1000", mutated="return 1500",
         intent="REQ-P5: standard shipping is 1,000"),
    dict(id="M33", file="bookstore/pricing.py", line=26, operator="CRP",
         original="// 100", mutated="// 10",
         intent="REQ-P6/P7: the rate is a percentage of the subtotal"),
    dict(id="M34", file="bookstore/orders.py", line=26, operator="CRP",
         original="'SHIPPED'", mutated="'CANCELLED'",
         intent="REQ-L2: shipping sets status SHIPPED"),
    dict(id="M35", file="bookstore/orders.py", line=33, operator="CRP",
         original="'CANCELLED'", mutated="'SHIPPED'",
         intent="REQ-L3: cancelling sets status CANCELLED"),

    # ---- remaining arithmetic operators --------------------------------------
    dict(id="M36", file="bookstore/pricing.py", line=26, operator="AOR",
         original="subtotal * discount_rate", mutated="subtotal + discount_rate",
         intent="REQ-P6: discount = subtotal x rate / 100"),
    dict(id="M37", file="bookstore/pricing.py", line=27, operator="AOR",
         original="+ shipping_fee", mutated="- shipping_fee",
         intent="REQ-P6: shipping is added to the total"),
]
for _m in BATCH2:
    _m["batch"] = 2
MUTANTS += BATCH2

# Batch 3 (added after the analysis of batches 1 and 2, agreed before it was run).
# The analysis showed 18 designed tests that killed no mutant. Each of them guards a
# behaviour that no earlier mutant violated: earlier mutants changed the negative-
# subtotal and stock guards only in the stricter direction (M03, M21, M04), so a
# negative subtotal or an over-sized order was never accepted. Each batch-3 mutant
# removes one such guard completely (condition -> False), i.e. tests the opposite
# direction. The KeyError for unknown IDs (ST-02, ST-03) comes from a dictionary
# lookup to which none of the four operator classes applies, so it gets no mutant.
BATCH3 = [
    dict(id="M38", file="bookstore/pricing.py", line=2, operator="BOOL",
         original="subtotal < 0", mutated="False",
         intent="REQ-P1: discount_rate must reject a negative subtotal (guard removed)"),
    dict(id="M39", file="bookstore/pricing.py", line=14, operator="BOOL",
         original="subtotal < 0", mutated="False",
         intent="REQ-P1: shipping_fee must reject a negative subtotal (guard removed)"),
    dict(id="M40", file="bookstore/orders.py", line=14, operator="BOOL",
         original="quantity > self.stock[sku]", mutated="False",
         intent="REQ-O1/O3: an order larger than the stock must be rejected (guard removed)"),
    dict(id="M41", file="bookstore/orders.py", line=12, operator="BOOL",
         original="quantity <= 0", mutated="False",
         intent="REQ-O1/O3: a non-positive quantity must be rejected (sub-condition removed)"),
]
for _m in BATCH3:
    _m["batch"] = 3
MUTANTS += BATCH3

for _m in MUTANTS:
    _m.setdefault("equivalence_argument", None)
