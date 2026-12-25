"""Case 1, AFTER the repair: the same three checks, now independent of test order.

Repair by isolation:
  * Each test gets a fresh Bookstore from a function-scoped fixture, so no test can see
    another test's changes. This is the same pattern as tests/conftest.py.
  * test_ship_keeps_stock creates its own precondition (it places O1 itself) instead of
    relying on another test.

The assertions and expected values are unchanged from before_shared_state.py: only the
way the state is set up changed.

Run with:  python -m pytest flaky_demo/after_shared_state.py
"""
import pytest

from bookstore.orders import Bookstore


@pytest.fixture
def shop():
    """A fresh Bookstore for every test (function scope): nothing is shared."""
    return Bookstore({"A": 5})


def test_initial_stock_is_full(shop):
    """REQ-O4 precondition: an untouched shop holds 5 units of A."""
    assert shop.stock == {"A": 5}


def test_place_reduces_stock(shop):
    """REQ-O4: placing 2 of the 5 units leaves 3 in stock."""
    shop.place("O1", "A", 2, 2000)
    assert shop.stock == {"A": 3}


def test_ship_keeps_stock(shop):
    """REQ-L2: shipping O1 sets SHIPPED and leaves stock unchanged."""
    shop.place("O1", "A", 2, 2000)  # the test arranges its own precondition
    shop.ship("O1")
    assert shop.orders["O1"]["status"] == "SHIPPED"
    assert shop.stock == {"A": 3}
