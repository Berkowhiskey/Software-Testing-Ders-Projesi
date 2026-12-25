"""Case 1, BEFORE the repair: order-dependent tests caused by shared mutable state.

UNSTABLE ON PURPOSE. This file is a demonstration only and is not part of the test suite:
  * it lives outside tests/ (pytest.ini: testpaths = tests), and
  * its name does not match test_*.py, so pytest never collects it unless the path is
    given explicitly, e.g.  python -m pytest flaky_demo/before_shared_state.py

Root cause: the three tests share one module-level Bookstore object (SHOP).
  * test_place_reduces_stock changes SHOP (stock 5 -> 3, order O1 added): it is a
    "polluter" for the other tests.
  * test_initial_stock_is_full assumes SHOP is untouched: it fails if the polluter ran first.
  * test_ship_keeps_stock does not create its own order. It relies on O1 having been placed
    by another test, and raises KeyError (REQ-L5) if that test has not run yet.

Only one of the 3! = 6 possible orders passes completely: initial -> place -> ship. That
happens to be the file order, which is why such a defect stays hidden in a normal run.
"""
from bookstore.orders import Bookstore

SHOP = Bookstore({"A": 5})  # shared by every test in this module: the root cause


def test_initial_stock_is_full():
    """REQ-O4 precondition: an untouched shop holds 5 units of A."""
    assert SHOP.stock == {"A": 5}


def test_place_reduces_stock():
    """REQ-O4: placing 2 of the 5 units leaves 3 in stock."""
    SHOP.place("O1", "A", 2, 2000)
    assert SHOP.stock == {"A": 3}


def test_ship_keeps_stock():
    """REQ-L2: shipping O1 sets SHIPPED and leaves stock unchanged."""
    SHOP.ship("O1")  # relies on test_place_reduces_stock having placed O1 earlier
    assert SHOP.orders["O1"]["status"] == "SHIPPED"
    assert SHOP.stock == {"A": 3}
