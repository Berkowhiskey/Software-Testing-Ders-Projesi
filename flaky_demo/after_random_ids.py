"""Case 2, AFTER the repair: the order IDs come from a controlled, injected dependency.

Repair by controlling the dependency:
  * The test no longer calls the global random module. It receives an ID generator from a
    fixture, and the generator yields O1, O2, O3, ... from a counter. The IDs are unique by
    construction and identical in every run.
  * Seeding the random module (random.seed(n)) was rejected as a repair. It would make the
    test reproducible but not correct: for some seeds the five draws still collide, and that
    test would then fail every time. Uniqueness has to be guaranteed, not left to luck.

The assertions and expected values are unchanged from before_random_ids.py.

Run with:  python -m pytest flaky_demo/after_random_ids.py
"""
import itertools

import pytest

from bookstore.orders import Bookstore


@pytest.fixture
def next_order_id():
    """A deterministic order-ID source, fresh for each test: O1, O2, O3, ..."""
    counter = itertools.count(1)
    return lambda: f"O{next(counter)}"


def test_five_orders_each_reduce_stock(next_order_id):
    """REQ-O1, REQ-O4: five orders of 1 unit each reduce stock from 10 to 5."""
    shop = Bookstore({"A": 10})
    order_ids = [next_order_id() for _ in range(5)]  # controlled dependency
    print("generated order ids:", order_ids)
    for order_id in order_ids:
        shop.place(order_id, "A", 1, 1000)
    assert shop.stock == {"A": 5}
    assert len(shop.orders) == 5
