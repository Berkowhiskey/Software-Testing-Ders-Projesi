"""Case 2, BEFORE the repair: a flaky test caused by uncontrolled randomness.

UNSTABLE ON PURPOSE. Demonstration only, not part of the test suite (outside tests/, and
the file name does not match test_*.py). Run explicitly with:
    python -m pytest flaky_demo/before_random_ids.py

The test places five orders whose IDs come from random.randint(1, 20). The random module
is not seeded, so every run draws different IDs. When two IDs collide, Bookstore.place
correctly rejects the second order as a duplicate (REQ-O1, REQ-O3: ValueError) and the test
fails. The product behaves as required: the defect is in the test.

Probability of a failing run (at least one collision among 5 draws from 20 values):
    P(all distinct) = (20 * 19 * 18 * 17 * 16) / 20**5 = 1,860,480 / 3,200,000 = 0.5814
    P(failure)      = 1 - 0.5814 = 0.4186, i.e. about 41.9% of runs
"""
import random

from bookstore.orders import Bookstore


def test_five_orders_each_reduce_stock():
    """REQ-O1, REQ-O4: five orders of 1 unit each reduce stock from 10 to 5."""
    shop = Bookstore({"A": 10})
    order_ids = [f"O{random.randint(1, 20)}" for _ in range(5)]  # uncontrolled dependency
    print("generated order ids:", order_ids)  # shown by pytest when the test fails
    for order_id in order_ids:
        shop.place(order_id, "A", 1, 1000)
    assert shop.stock == {"A": 5}
    assert len(shop.orders) == 5
