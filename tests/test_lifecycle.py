"""Order lifecycle tests: the complete state-transition table and multi-step paths.

Derived from docs/test-design.md section 8. Expected behaviour comes from
REQ-L1...REQ-L5 and REQ-O1/O3/O4, plus assumptions A-04 and A-05.
States: NONE (ID unknown), PLACED, SHIPPED, CANCELLED. Events: place, ship, cancel.
The `shop` fixture is a fresh Bookstore({'A': 5, 'B': 3, 'Z': 0}) for every test.
"""
import pytest

# Order used in every transition test: 2 units of A at 1,000.
# Stored total: 2 x 1,000 = 2,000, no discount, standard shipping 1,000 -> 3,000.
O1_TOTAL = 3000


def bring_o1_to(shop, state):
    """Place O1 (stock A 5 -> 3) and drive it to `state` with valid transitions only.

    The final assertion is a precondition guard: if the setup itself does not reach the
    intended state, the test fails here, clearly separated from the transition under test.
    """
    shop.place('O1', 'A', 2, 1000)
    if state == 'SHIPPED':
        shop.ship('O1')
    elif state == 'CANCELLED':
        shop.cancel('O1')
    assert shop.orders['O1']['status'] == state, f"precondition: O1 should be {state}"


def o1_record(status):
    return {'sku': 'A', 'quantity': 2, 'total': O1_TOTAL, 'status': status}


# ---------------------------------------------------------------------------
# Valid transitions: ST-01, ST-05, ST-06
# ---------------------------------------------------------------------------

def test_place_moves_unknown_id_to_placed(shop):
    """REQ-O1, REQ-O4, ST-01: NONE --place--> PLACED, stock of A decreases by 2."""
    assert 'O1' not in shop.orders

    shop.place('O1', 'A', 2, 1000)

    assert shop.orders == {'O1': o1_record('PLACED')}
    assert shop.stock == {'A': 3, 'B': 3, 'Z': 0}


def test_ship_moves_placed_to_shipped_without_changing_stock(shop):
    """REQ-L1, REQ-L2, ST-05: PLACED --ship--> SHIPPED; stock stays at 3, the rest of the record is unchanged."""
    bring_o1_to(shop, 'PLACED')

    shop.ship('O1')

    assert shop.orders == {'O1': o1_record('SHIPPED')}
    assert shop.stock == {'A': 3, 'B': 3, 'Z': 0}


def test_cancel_moves_placed_to_cancelled_and_restores_stock(shop):
    """REQ-L1, REQ-L3, ST-06: PLACED --cancel--> CANCELLED; the reserved 2 units return (A: 3 -> 5)."""
    bring_o1_to(shop, 'PLACED')

    shop.cancel('O1')

    assert shop.orders == {'O1': o1_record('CANCELLED')}
    assert shop.stock == {'A': 5, 'B': 3, 'Z': 0}


# ---------------------------------------------------------------------------
# Invalid transitions: ST-04, ST-07...ST-12
# ValueError, and neither state nor inventory changes (REQ-O3, REQ-L4).
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("from_state, event, stock_a", [
    pytest.param('PLACED', 'place', 3, id="ST-04_placed_place_same_id"),
    pytest.param('SHIPPED', 'place', 3, id="ST-07_shipped_place_same_id"),
    pytest.param('SHIPPED', 'ship', 3, id="ST-08_shipped_ship"),
    pytest.param('SHIPPED', 'cancel', 3, id="ST-09_shipped_cancel"),
    pytest.param('CANCELLED', 'place', 5, id="ST-10_cancelled_place_same_id"),
    pytest.param('CANCELLED', 'ship', 5, id="ST-11_cancelled_ship"),
    pytest.param('CANCELLED', 'cancel', 5, id="ST-12_cancelled_cancel"),
])
def test_invalid_transition_is_rejected_without_change(shop, raises_without_change,
                                                       from_state, event, stock_a):
    """REQ-L1, REQ-L3, REQ-L4, REQ-O1, REQ-O3, A-04, ST-04, ST-07, ST-08, ST-09, ST-10, ST-11, ST-12: every invalid transition raises ValueError and changes neither the order nor the inventory."""
    bring_o1_to(shop, from_state)
    events = {
        # re-placing O1 is valid in every other respect: existing SKU B, qty 1 <= 3, price > 0
        'place': lambda: shop.place('O1', 'B', 1, 1000),
        'ship': lambda: shop.ship('O1'),
        'cancel': lambda: shop.cancel('O1'),
    }

    with raises_without_change(shop, ValueError):
        events[event]()

    # explicit expected state, independent of the snapshot
    assert shop.orders == {'O1': o1_record(from_state)}
    assert shop.stock == {'A': stock_a, 'B': 3, 'Z': 0}


# ---------------------------------------------------------------------------
# Unknown order ID: ST-02, ST-03 (empty shop) and ST-S5 (non-empty shop)
# KeyError, and nothing changes (REQ-L5, A-05).
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("action", [
    pytest.param('ship', id="ST-02_none_ship"),
    pytest.param('cancel', id="ST-03_none_cancel"),
])
def test_unknown_id_in_empty_shop_raises_key_error(shop, raises_without_change, action):
    """REQ-L5, A-05, ST-02, ST-03: shipping or cancelling an unknown order ID raises KeyError and changes nothing."""
    with raises_without_change(shop, KeyError):
        getattr(shop, action)('NOPE')

    assert shop.orders == {}
    assert shop.stock == {'A': 5, 'B': 3, 'Z': 0}


@pytest.mark.parametrize("action", [
    pytest.param('ship', id="ST-S5_ship_unknown"),
    pytest.param('cancel', id="ST-S5_cancel_unknown"),
])
def test_unknown_id_in_non_empty_shop_raises_key_error(shop, raises_without_change, action):
    """REQ-L5, A-05, ST-S5: an unknown ID raises KeyError even when other orders exist; the existing order and stock are untouched."""
    bring_o1_to(shop, 'PLACED')

    with raises_without_change(shop, KeyError):
        getattr(shop, action)('NOPE')

    assert shop.orders == {'O1': o1_record('PLACED')}
    assert shop.stock == {'A': 3, 'B': 3, 'Z': 0}


# ---------------------------------------------------------------------------
# Multi-step paths: ST-S1...ST-S4
# ---------------------------------------------------------------------------

def test_cancel_twice_restores_stock_exactly_once(shop, raises_without_change):
    """REQ-L3, REQ-L4, ST-S1: place -> cancel -> cancel; the second cancel raises ValueError and stock is restored only once."""
    shop.place('O1', 'A', 2, 1000)
    assert shop.stock['A'] == 3          # 5 - 2

    shop.cancel('O1')
    assert shop.stock['A'] == 5          # 3 + 2, back to the initial stock

    with raises_without_change(shop, ValueError):
        shop.cancel('O1')

    assert shop.stock == {'A': 5, 'B': 3, 'Z': 0}   # not 7
    assert shop.orders == {'O1': o1_record('CANCELLED')}


def test_cancel_restores_only_its_own_quantity(shop):
    """REQ-L3, REQ-O4, ST-S2: with two orders on the same SKU, cancelling one returns only its quantity and leaves the other order untouched."""
    shop.place('O1', 'A', 2, 1000)       # A: 5 -> 3, total 2,000 + 1,000 = 3,000
    shop.place('O2', 'A', 1, 1000)       # A: 3 -> 2, total 1,000 + 1,000 = 2,000
    assert shop.stock['A'] == 2

    shop.cancel('O1')                    # A: 2 + 2 = 4

    assert shop.stock == {'A': 4, 'B': 3, 'Z': 0}
    assert shop.orders == {
        'O1': o1_record('CANCELLED'),
        'O2': {'sku': 'A', 'quantity': 1, 'total': 2000, 'status': 'PLACED'},
    }


def test_shipped_order_cannot_be_cancelled(shop, raises_without_change):
    """REQ-L2, REQ-L4, ST-S3: place -> ship -> cancel; shipping keeps the stock at 3, the later cancel raises ValueError and returns nothing."""
    shop.place('O1', 'A', 2, 1000)
    shop.ship('O1')
    assert shop.stock['A'] == 3          # shipping does not change stock (REQ-L2)

    with raises_without_change(shop, ValueError):
        shop.cancel('O1')

    assert shop.stock == {'A': 3, 'B': 3, 'Z': 0}
    assert shop.orders == {'O1': o1_record('SHIPPED')}


def test_restored_stock_can_be_ordered_again(shop):
    """REQ-O2, REQ-L3, ST-S4: order all 5 units, cancel, then order all 5 again; the restored stock is fully usable."""
    shop.place('O1', 'A', 5, 1000)       # A: 5 -> 0, total 5,000 + 1,000 = 6,000
    assert shop.stock['A'] == 0

    shop.cancel('O1')                    # A: 0 + 5 = 5
    assert shop.stock['A'] == 5

    shop.place('O2', 'A', 5, 1000)       # exactly the stock again: A: 5 -> 0

    assert shop.stock == {'A': 0, 'B': 3, 'Z': 0}
    assert shop.orders == {
        'O1': {'sku': 'A', 'quantity': 5, 'total': 6000, 'status': 'CANCELLED'},
        'O2': {'sku': 'A', 'quantity': 5, 'total': 6000, 'status': 'PLACED'},
    }
