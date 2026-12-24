"""Order placement tests: validation, inventory and stored total.

Derived from docs/test-design.md sections 5-7. Expected values come from the
requirements REQ-O1...REQ-O4 (pricing via REQ-P2...P8) and assumptions A-01, A-07, A-08.
The `shop` fixture is a fresh Bookstore({'A': 5, 'B': 3, 'Z': 0}) for every test.
Each parametrized row id starts with its design item ID.
"""
import pytest


# ---------------------------------------------------------------------------
# Valid orders (REQ-O1, REQ-O2, REQ-O4)
# ---------------------------------------------------------------------------

def test_place_valid_order_updates_stock_and_stores_order(shop):
    """REQ-O1, REQ-O4, A-01, A-07, EP-O-01, OI-01: a valid order reduces only its SKU's stock and is stored as PLACED with its total."""
    shop.place('O1', 'A', 2, 2500)

    # stock A: 5 - 2 = 3; B and Z untouched (A-07)
    assert shop.stock == {'A': 3, 'B': 3, 'Z': 0}
    # subtotal 2 x 2,500 = 5,000; no discount; standard shipping 1,000 -> 6,000
    assert shop.orders == {
        'O1': {'sku': 'A', 'quantity': 2, 'total': 6000, 'status': 'PLACED'},
    }


@pytest.mark.parametrize("quantity, unit_price, stock_after, total", [
    # total = qty x price - 0 + 1,000 (non-premium, no coupon, standard, all < 15,000)
    pytest.param(1, 1000, 4, 2000, id="BV-O-02_qty_1"),
    pytest.param(4, 1000, 1, 5000, id="BV-O-03_qty_stock_minus_1"),
    pytest.param(5, 1000, 0, 6000, id="BV-O-04_qty_equals_stock"),
    pytest.param(1, 1, 4, 1001, id="BV-O-07_price_1"),
])
def test_place_valid_boundaries(shop, quantity, unit_price, stock_after, total):
    """REQ-O1, REQ-O2, REQ-O4, A-01, A-07, BV-O-02, BV-O-03, BV-O-04, BV-O-07: smallest valid quantity and price, and ordering up to exactly the available stock, are accepted."""
    shop.place('O1', 'A', quantity, unit_price)

    assert shop.stock == {'A': stock_after, 'B': 3, 'Z': 0}
    assert shop.orders == {
        'O1': {'sku': 'A', 'quantity': quantity, 'total': total, 'status': 'PLACED'},
    }


@pytest.mark.parametrize("quantity, unit_price, premium, coupon, express, stock_after, total", [
    # subtotal 4 x 2,500 = 10,000 -> 15% = 1,500; premium shipping 500 -> 9,000
    pytest.param(4, 2500, True, False, False, 1, 9000, id="OI-02_premium_at_10000"),
    # subtotal 3 x 5,000 = 15,000 -> 5% = 750; free shipping on original subtotal -> 14,250
    pytest.param(3, 5000, False, True, True, 2, 14250, id="OI-03_coupon_express_15000"),
    # subtotal 1 x 1,999 = 1,999 -> floor(99.95) = 99; express 1,500 -> 3,400
    pytest.param(1, 1999, False, True, True, 4, 3400, id="OI-04_coupon_express_round_down"),
])
def test_place_stores_calculated_total(shop, quantity, unit_price, premium, coupon,
                                       express, stock_after, total):
    """REQ-O4, REQ-P2, REQ-P3, REQ-P5, REQ-P7, REQ-P8, A-01, OI-02, OI-03, OI-04: the stored total is the pricing total of quantity x unit price with the order's flags."""
    shop.place('O1', 'A', quantity, unit_price,
               premium=premium, coupon=coupon, express=express)

    assert shop.stock == {'A': stock_after, 'B': 3, 'Z': 0}
    assert shop.orders == {
        'O1': {'sku': 'A', 'quantity': quantity, 'total': total, 'status': 'PLACED'},
    }


# ---------------------------------------------------------------------------
# Invalid orders (REQ-O1, REQ-O3): ValueError and no change to stock or orders
# Each row violates exactly one condition (A-08).
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("sku, quantity, unit_price", [
    pytest.param('X', 1, 1000, id="EP-O-03_unknown_sku"),
    pytest.param('A', -1, 1000, id="EP-O-04_qty_negative"),
    pytest.param('A', 0, 1000, id="BV-O-01_EP-O-04_qty_0"),
    pytest.param('A', 6, 1000, id="BV-O-05_EP-O-05_qty_stock_plus_1"),
    pytest.param('A', 1, -1, id="EP-O-06_price_negative"),
    pytest.param('A', 1, 0, id="BV-O-06_EP-O-06_price_0"),
    pytest.param('Z', 1, 1000, id="BV-O-08_EP-O-07_sku_with_zero_stock"),
])
def test_place_invalid_order_is_rejected_without_change(shop, raises_without_change,
                                                        sku, quantity, unit_price):
    """REQ-O1, REQ-O3, A-08, EP-O-03, EP-O-04, EP-O-05, EP-O-06, EP-O-07, BV-O-01, BV-O-05, BV-O-06, BV-O-08: an invalid order raises ValueError and changes neither inventory nor orders."""
    with raises_without_change(shop, ValueError):
        shop.place('O1', sku, quantity, unit_price)


def test_place_duplicate_order_id_is_rejected_without_change(shop, raises_without_change):
    """REQ-O1, REQ-O3, EP-O-02: reusing the ID of a stored order raises ValueError; the first order and all stock stay unchanged."""
    shop.place('O1', 'A', 2, 1000)  # stock A 5 -> 3

    # second call is valid in every other respect (existing SKU B, qty 1 <= 3, price > 0)
    with raises_without_change(shop, ValueError):
        shop.place('O1', 'B', 1, 1000)

    # explicit values, independent of the snapshot: total 2,000 + 1,000 = 3,000
    assert shop.stock == {'A': 3, 'B': 3, 'Z': 0}
    assert shop.orders == {
        'O1': {'sku': 'A', 'quantity': 2, 'total': 3000, 'status': 'PLACED'},
    }


def test_place_after_stock_is_exhausted_is_rejected_without_change(shop, raises_without_change):
    """REQ-O1, REQ-O2, REQ-O3, BV-O-09: after ordering exactly all stock, a further order of 1 unit raises ValueError and changes nothing."""
    shop.place('O1', 'A', 5, 1000)  # exactly the stock: A 5 -> 0, total 5,000 + 1,000 = 6,000

    with raises_without_change(shop, ValueError):
        shop.place('O2', 'A', 1, 1000)

    assert shop.stock == {'A': 0, 'B': 3, 'Z': 0}
    assert shop.orders == {
        'O1': {'sku': 'A', 'quantity': 5, 'total': 6000, 'status': 'PLACED'},
    }
