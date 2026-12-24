"""Pricing tests: discount_rate, shipping_fee and order_total.

Derived from docs/test-design.md sections 1-4. Expected values come from the
requirements REQ-P1...REQ-P8 (and assumptions A-02, A-03), never from the code.
Each parametrized row id starts with its design item ID.
"""
import pytest

from bookstore.pricing import discount_rate, order_total, shipping_fee

T, F = True, False


# ---------------------------------------------------------------------------
# Negative subtotal (REQ-P1, A-02): EP-P-01, BV-P-01/09/18, DT-D-N, DT-S-N
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("subtotal, premium, coupon", [
    pytest.param(-1, F, F, id="BV-P-01_minus1"),
    pytest.param(-500, T, T, id="DT-D-N_EP-P-01_premium_coupon"),
    pytest.param(-500, T, F, id="DT-D-N_EP-P-01_premium"),
    pytest.param(-500, F, T, id="DT-D-N_EP-P-01_coupon"),
    pytest.param(-500, F, F, id="DT-D-N_EP-P-01_no_flags"),
])
def test_discount_rate_rejects_negative_subtotal(subtotal, premium, coupon):
    """REQ-P1, EP-P-01, BV-P-01, DT-D-N: a negative subtotal raises ValueError whatever the flags."""
    with pytest.raises(ValueError):
        discount_rate(subtotal, premium, coupon)


@pytest.mark.parametrize("subtotal, premium, express", [
    pytest.param(-1, F, F, id="BV-P-09_minus1"),
    pytest.param(-500, T, T, id="DT-S-N_EP-P-01_premium_express"),
    pytest.param(-500, T, F, id="DT-S-N_EP-P-01_premium"),
    pytest.param(-500, F, T, id="DT-S-N_EP-P-01_express"),
    pytest.param(-500, F, F, id="DT-S-N_EP-P-01_no_flags"),
])
def test_shipping_fee_rejects_negative_subtotal(subtotal, premium, express):
    """REQ-P1, A-02, EP-P-01, BV-P-09, DT-S-N: a negative subtotal raises ValueError whatever the flags."""
    with pytest.raises(ValueError):
        shipping_fee(subtotal, premium, express)


@pytest.mark.parametrize("subtotal, premium, coupon, express", [
    pytest.param(-1, F, F, F, id="BV-P-18_minus1"),
    pytest.param(-500, T, T, T, id="EP-P-01_all_flags"),
])
def test_order_total_rejects_negative_subtotal(subtotal, premium, coupon, express):
    """REQ-P1, A-02, EP-P-01, BV-P-18: order_total raises ValueError for a negative subtotal."""
    with pytest.raises(ValueError):
        order_total(subtotal, premium, coupon, express)


# ---------------------------------------------------------------------------
# Boundary values (design section 2)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("subtotal, premium, coupon, expected", [
    pytest.param(0, F, F, 0, id="BV-P-02_zero_no_flags"),
    pytest.param(0, T, F, 10, id="BV-P-03_zero_premium"),
    pytest.param(9999, T, F, 10, id="BV-P-04_premium_9999"),
    pytest.param(10000, T, F, 15, id="BV-P-05_premium_10000_at_threshold"),
    pytest.param(10001, T, F, 15, id="BV-P-06_premium_10001"),
    pytest.param(9999, F, T, 5, id="BV-P-07_coupon_9999"),
    pytest.param(10000, F, T, 5, id="BV-P-08_coupon_10000"),
])
def test_discount_rate_boundaries(subtotal, premium, coupon, expected):
    """REQ-P1, REQ-P2, REQ-P3, BV-P-02, BV-P-03, BV-P-04, BV-P-05, BV-P-06, BV-P-07, BV-P-08: discount rate at 0 and around 10,000 ("at least" 10,000 gets 15%)."""
    assert discount_rate(subtotal, premium, coupon) == expected


@pytest.mark.parametrize("subtotal, premium, express, expected", [
    pytest.param(0, F, F, 1000, id="BV-P-10_zero_standard"),
    pytest.param(14999, F, F, 1000, id="BV-P-11_standard_14999"),
    pytest.param(15000, F, F, 0, id="BV-P-12_standard_15000_at_threshold"),
    pytest.param(15001, F, F, 0, id="BV-P-13_standard_15001"),
    pytest.param(14999, T, F, 500, id="BV-P-14_premium_14999"),
    pytest.param(15000, T, F, 0, id="BV-P-15_premium_15000_at_threshold"),
    pytest.param(14999, F, T, 1500, id="BV-P-16_express_14999"),
    pytest.param(15000, F, T, 0, id="BV-P-17_express_15000_at_threshold"),
])
def test_shipping_fee_boundaries(subtotal, premium, express, expected):
    """REQ-P1, REQ-P5, BV-P-10, BV-P-11, BV-P-12, BV-P-13, BV-P-14, BV-P-15, BV-P-16, BV-P-17: shipping fee at 0 and around 15,000 ("at least" 15,000 is free) for each fee category."""
    assert shipping_fee(subtotal, premium, express) == expected


# ---------------------------------------------------------------------------
# Decision tables (design section 3): every complete rule, tagged with its reduced rule
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("subtotal, premium, coupon, expected", [
    # C1 = subtotal >= 10,000 (12,000 is EP-P-03), C2 = premium, C3 = coupon
    pytest.param(12000, T, T, 15, id="DT-D-C1_R1_EP-P-03_premium_coupon"),
    pytest.param(12000, T, F, 15, id="DT-D-C2_R1_EP-P-03_premium"),
    pytest.param(12000, F, T, 5, id="DT-D-C3_R3_EP-P-03_coupon"),
    pytest.param(12000, F, F, 0, id="DT-D-C4_R4_EP-P-03_no_flags"),
    # C1 false (5,000 is EP-P-02)
    pytest.param(5000, T, T, 10, id="DT-D-C5_R2_EP-P-02_premium_coupon"),
    pytest.param(5000, T, F, 10, id="DT-D-C6_R2_EP-P-02_premium"),
    pytest.param(5000, F, T, 5, id="DT-D-C7_R3_EP-P-02_coupon"),
    pytest.param(5000, F, F, 0, id="DT-D-C8_R4_EP-P-02_no_flags"),
])
def test_discount_decision_table(subtotal, premium, coupon, expected):
    """REQ-P2, REQ-P3, REQ-P4, A-03, DT-D-C1, DT-D-C2, DT-D-C3, DT-D-C4, DT-D-C5, DT-D-C6, DT-D-C7, DT-D-C8, DT-D-R1, DT-D-R2, DT-D-R3, DT-D-R4, EP-P-02, EP-P-03, EP-P-05, EP-P-06: complete discount decision table."""
    assert discount_rate(subtotal, premium, coupon) == expected


@pytest.mark.parametrize("subtotal, premium, express, expected", [
    # C1 = subtotal >= 15,000 (20,000 is EP-P-04), C2 = premium, C3 = express
    pytest.param(20000, T, T, 0, id="DT-S-C1_R1_EP-P-04_premium_express"),
    pytest.param(20000, T, F, 0, id="DT-S-C2_R1_EP-P-04_premium"),
    pytest.param(20000, F, T, 0, id="DT-S-C3_R1_EP-P-04_express"),
    pytest.param(20000, F, F, 0, id="DT-S-C4_R1_EP-P-04_no_flags"),
    # C1 false (5,000 is EP-P-02)
    pytest.param(5000, T, T, 500, id="DT-S-C5_R2_EP-P-02_premium_express"),
    pytest.param(5000, T, F, 500, id="DT-S-C6_R2_EP-P-02_premium"),
    pytest.param(5000, F, T, 1500, id="DT-S-C7_R3_EP-P-02_express"),
    pytest.param(5000, F, F, 1000, id="DT-S-C8_R4_EP-P-02_no_flags"),
])
def test_shipping_decision_table(subtotal, premium, express, expected):
    """REQ-P5, DT-S-C1, DT-S-C2, DT-S-C3, DT-S-C4, DT-S-C5, DT-S-C6, DT-S-C7, DT-S-C8, DT-S-R1, DT-S-R2, DT-S-R3, DT-S-R4, EP-P-02, EP-P-04, EP-P-05, EP-P-07: complete shipping decision table."""
    assert shipping_fee(subtotal, premium, express) == expected


# ---------------------------------------------------------------------------
# Equivalence-partition representatives not already used by the decision tables
# (design section 1): discount in EP-P-04, shipping in EP-P-03
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("subtotal, premium, coupon, expected", [
    pytest.param(20000, T, F, 15, id="EP-P-04_premium"),
    pytest.param(20000, F, T, 5, id="EP-P-04_coupon"),
    pytest.param(20000, F, F, 0, id="EP-P-04_no_flags"),
])
def test_discount_rate_partition_above_both_thresholds(subtotal, premium, coupon, expected):
    """REQ-P2, REQ-P3, EP-P-04: discount rates for a subtotal above both thresholds."""
    assert discount_rate(subtotal, premium, coupon) == expected


@pytest.mark.parametrize("subtotal, premium, express, expected", [
    pytest.param(12000, T, F, 500, id="EP-P-03_premium"),
    pytest.param(12000, F, T, 1500, id="EP-P-03_express"),
    pytest.param(12000, F, F, 1000, id="EP-P-03_standard"),
])
def test_shipping_fee_partition_between_thresholds(subtotal, premium, express, expected):
    """REQ-P5, EP-P-03: a subtotal at or above 10,000 but below 15,000 still pays shipping."""
    assert shipping_fee(subtotal, premium, express) == expected


# ---------------------------------------------------------------------------
# Order total, rounding and shipping basis (design section 4)
# total = subtotal - floor(subtotal * rate / 100) + fee(original subtotal)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("subtotal, premium, coupon, express, expected", [
    # 10,000 - 1,500 (15% exact) + 500
    pytest.param(10000, T, F, F, 9000, id="OT-01_premium_10000_whole_discount"),
    # 9,999 - floor(999.90)=999 + 500
    pytest.param(9999, T, F, F, 9500, id="OT-02_premium_9999_round_down"),
    # 10,001 - floor(1,500.15)=1,500 + 500
    pytest.param(10001, T, F, F, 9001, id="OT-03_premium_10001_round_down"),
    # 1,999 - floor(99.95)=99 + 1,000
    pytest.param(1999, F, T, F, 2900, id="OT-04_coupon_1999_round_down"),
    # 19 - floor(0.95)=0 + 1,000
    pytest.param(19, F, T, F, 1019, id="OT-05_coupon_19_discount_rounds_to_0"),
    # 14,999 - floor(2,249.85)=2,249 + 500
    pytest.param(14999, T, F, F, 13250, id="OT-06_premium_14999_round_down"),
    # 15,000 - 2,250 + 0: discounted 12,750 < 15,000 but shipping uses the original subtotal
    pytest.param(15000, T, F, F, 12750, id="OT-07_premium_15000_free_on_original"),
    # 15,000 - 750 + 0: express is irrelevant at or above the threshold
    pytest.param(15000, F, T, T, 14250, id="OT-08_coupon_express_15000_free_on_original"),
    # 16,000 - 2,400 (15%, not 15% + 5%) + 0
    pytest.param(16000, T, T, F, 13600, id="OT-09_premium_coupon_16000_no_stacking"),
    # 5,000 - 500 (10%, not 15%) + 500 (premium fee, not express 1,500)
    pytest.param(5000, T, T, T, 5000, id="OT-10_premium_coupon_express_5000"),
    # 5,000 - 250 (5%) + 1,500 (non-premium express)
    pytest.param(5000, F, T, T, 6250, id="OT-11_coupon_express_5000"),
    # 0 - 0 + 500: zero is a valid subtotal
    pytest.param(0, T, F, F, 500, id="OT-12_premium_zero"),
    # 0 - 0 + 1,000
    pytest.param(0, F, F, F, 1000, id="BV-P-19_zero_no_flags"),
])
def test_order_total(subtotal, premium, coupon, express, expected):
    """REQ-P1, REQ-P3, REQ-P4, REQ-P5, REQ-P6, REQ-P7, REQ-P8, A-03, OT-01, OT-02, OT-03, OT-04, OT-05, OT-06, OT-07, OT-08, OT-09, OT-10, OT-11, OT-12, BV-P-19: total = subtotal - rounded-down discount + shipping on the original subtotal."""
    assert order_total(subtotal, premium, coupon, express) == expected
