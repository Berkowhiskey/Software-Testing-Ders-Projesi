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
    _m.setdefault("equivalence_argument", None)
