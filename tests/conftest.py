"""Shared fixtures for the expanded test suite.

Every test gets its own fresh objects (function-scoped fixtures); nothing mutable is
shared between tests, so the suite does not depend on test order.
"""
import copy
from contextlib import contextmanager

import pytest

from bookstore.orders import Bookstore


@pytest.fixture
def shop():
    """A fresh Bookstore for one test: A has 5 units, B has 3, Z exists with stock 0.

    The dict literal is built inside the fixture on purpose, so no stock dict object
    is ever shared between tests.
    """
    return Bookstore({'A': 5, 'B': 3, 'Z': 0})


@contextmanager
def _raises_without_change(store, exception):
    """Assert that the block raises `exception` and leaves stock and orders unchanged.

    Implements the "must not change inventory or orders / state" checks of REQ-O3 and
    REQ-L4 (and A-05 for KeyError): deep copies are taken before the call and compared
    after pytest.raises.
    """
    stock_before = copy.deepcopy(store.stock)
    orders_before = copy.deepcopy(store.orders)
    with pytest.raises(exception):
        yield
    assert store.stock == stock_before
    assert store.orders == orders_before


@pytest.fixture
def raises_without_change():
    """Usage: ``with raises_without_change(shop, ValueError): shop.place(...)``."""
    return _raises_without_change
