"""Reproduce each confirmed defect with its minimal input and print the observed behaviour.

Usage (from the repository root):
    python tools/reproduce_defects.py

Used for the "Actual" column of docs/defects.md. Expected values come from the
requirements (see docs/defects.md), not from this script. Run it on the original code
(tag tests-v1) to observe the defects and on the corrected code to confirm the fixes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bookstore.orders import Bookstore  # noqa: E402
from bookstore.pricing import discount_rate, order_total  # noqa: E402


def attempt(label, action):
    try:
        result = action()
        print(f"  {label}: returned {result!r}")
    except Exception as exc:  # report any outcome, the script must not stop
        print(f"  {label}: raised {type(exc).__name__}({exc})")


def def01():
    print("DEF-01  REQ-P2  premium customer, subtotal exactly 10,000")
    print("  expected: discount_rate -> 15; order_total -> 10,000 - 1,500 + 500 = 9,000")
    attempt("discount_rate(10000, True, False)", lambda: discount_rate(10000, True, False))
    attempt("order_total(10000, True, False, False)", lambda: order_total(10000, True, False, False))


def def02():
    print("DEF-02  REQ-O2  order exactly the available stock (A has 5)")
    print("  expected: accepted; stock A 5 -> 0; order stored as PLACED")
    shop = Bookstore({'A': 5, 'B': 3, 'Z': 0})
    attempt("place('O1', 'A', 5, 1000)", lambda: shop.place('O1', 'A', 5, 1000))
    print(f"  stock after : {shop.stock}")
    print(f"  orders after: {shop.orders}")


def def03():
    print("DEF-03  REQ-L1, REQ-L4  cancel an order that is already SHIPPED")
    print("  expected: ValueError; status stays SHIPPED; stock A stays 3")
    shop = Bookstore({'A': 5, 'B': 3, 'Z': 0})
    shop.place('O1', 'A', 2, 1000)
    shop.ship('O1')
    print(f"  before cancel: status={shop.orders['O1']['status']}, stock A={shop.stock['A']}")
    attempt("cancel('O1')", lambda: shop.cancel('O1'))
    print(f"  after cancel : status={shop.orders['O1']['status']}, stock A={shop.stock['A']}")


if __name__ == "__main__":
    for reproduce in (def01, def02, def03):
        reproduce()
        print()
