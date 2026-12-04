from fractions import Fraction as F

import pytest

from tools.q121_runtime.cold164 import oracles as o


@pytest.mark.parametrize("growth,available,nav,delta", [(1, True, "1049.9", 1), (2, True, "1099.9", 2),
                                                       (2, False, "999.9", 0)])
def test_receipt_values_and_future_availability(growth, available, nav, delta):
    result = o.receipt_observation(cash="899.9", receipt_base=10, growth_base=growth, principal_base=8,
                                   hedge_base=-2, price=50, growth_available=available)
    assert result == (F(nav), F(delta))


def test_distribution_payment_moves_claim_once_without_new_income():
    assert o.claim_payment_counts(0, 100, 40) == (40, 60)
    assert o.claim_payment_counts(40, 60, 60) == (100, 0)
    with pytest.raises(ValueError):
        o.claim_payment_counts(100, 0, 40)


@pytest.mark.parametrize("form", ["distribution", "rebase", "share"])
@pytest.mark.parametrize("growth,expected_nav", [(1, "1049.9"), (2, "1099.9")])
def test_all_three_receipt_forms_have_same_declared_base_equivalent_not_same_postings(form, growth, expected_nav):
    if form == "distribution":
        receipt, claim = F(10), F(growth)
    elif form == "rebase":
        receipt, claim = F(10 + growth), F(0)
    else:
        receipt, claim = F(10) * (1 + F(growth, 10)), F(0)
    nav, delta = o.receipt_observation(cash="899.9", receipt_base=receipt, growth_base=claim,
                                      principal_base=8, hedge_base=-2, price=50, growth_available=True)
    assert (nav, delta) == (F(expected_nav), growth)
    assert (claim > 0) == (form == "distribution")


def test_funding_uses_separate_rounding_not_rounded_delta():
    assert o.funding_difference_counts(-3, 100, ".001", ".002", ".01", rounding="nearest_even") == 30
    assert o.funding_difference_counts(-1, 1, ".014", ".026", ".01", rounding="nearest_even") == 2
    assert o.book_count(F(".026") - F(".014"), ".01", rounding="nearest_even") == 1


def terms(**updates):
    return dict(principal=10000, free=2000, rate=".01", start=0, end=1, period=1,
                grace_until=2, terms_available=0, maximum_age=4, minimum=1,
                rounding="nearest_even") | updates


def test_quota_grace_and_explicit_zero():
    assert [o.per_period_interest_counts(**terms(start=d - 1, end=d)) for d in (1, 2, 3)] == [0, 0, 80]
    assert [o.per_period_interest_counts(**terms(principal=p, start=2, end=3)) for p in (1900, 2000, 2100)] == [0, 0, 1]
    assert o.per_period_interest_counts(**terms(rate="0", start=2, end=3)) == 0
    assert o.per_period_interest_counts(**terms(principal=2001, start=2, end=3)) == 1
    assert not o.within_borrow_capacity(10000, 1, 10000)
    assert o.within_borrow_capacity(9999, 1, 10000)


@pytest.mark.parametrize("updates", [{"rate": None}, {"rate": "-1"}, {"end": 5},
                                     {"terms_available": 1}, {"law": "tiered"}, {"minimum": True}])
def test_unknown_stale_or_unsupported_terms_do_not_become_free_credit(updates):
    with pytest.raises(ValueError):
        o.per_period_interest_counts(**terms(**updates))


@pytest.mark.parametrize("cash,deficit,cash_after", [(19, 1, 29), (20, 0, 30)])
def test_actual_option_order_expectations_not_double_counted_premium(cash, deficit, cash_after):
    margin, prospective_cash = o.short_option_projection(cash=cash, mark=10, shocked_mark=30)
    assert (margin.nav, margin.im, margin.mm, margin.im_deficit, margin.mm_deficit) == (cash, 20, 10, deficit, 0)
    assert prospective_cash == cash_after


def project(**updates):
    return o.linear_projection(**(dict(cash=7, principal=2, position=-2, entry=10, mark=10,
                                      paid_fees=0, im_rate=".1", mm_rate=".05") | updates))


def test_partial_recovery_and_unresolved_deficit_have_exact_surviving_state():
    initial = project();assert (initial.nav, initial.im, initial.mm) == (5, 2, 1)
    shock = project(im_rate=".5", mm_rate=".4")
    assert (shock.im, shock.mm, shock.im_deficit, shock.mm_deficit) == (10, 8, 5, 3)
    partial = project(position=-1, paid_fees=".25", im_rate=".5", mm_rate=".4")
    assert (partial.nav, partial.im, partial.mm, partial.im_deficit, partial.mm_deficit) == (F("4.75"), 5, 4, F(".25"), 0)
    later = project(position=-1, mark=15, paid_fees=".25", im_rate=".5", mm_rate=".4")
    assert (later.nav, later.im, later.mm, later.im_deficit, later.mm_deficit) == (F("-.25"), F("7.5"), 6, F("7.75"), F("6.25"))
    assert o.fee_reserve_counts(opening_cash=700, paid_fee=0, remaining_lots=2, per_lot_fee=25) == (650, 50)
    assert o.fee_reserve_counts(opening_cash=700, paid_fee=25, remaining_lots=1, per_lot_fee=25) == (650, 25)


@pytest.mark.parametrize("position,fees,im,expected", [
    (2, 2, ".1", (23, 20, 10, 0)), (3, 3, ".1", (22, 30, 15, 8)),
    (1, 1, ".1", (24, 10, 5, 0)), (1, 1, ".12", (24, 12, 5, 0)),
    (2, 3, ".12", (22, 24, 10, 2)), (2, 3, ".1", (22, 20, 10, 0)),
])
def test_dynamic_admission_table_is_derived_from_committed_fees(position, fees, im, expected):
    result = o.linear_projection(cash=25, principal=0, position=position, entry=100, mark=100,
                                 paid_fees=fees, im_rate=im, mm_rate=".05")
    assert (result.nav, result.im, result.mm, result.im_deficit) == expected


@pytest.mark.parametrize("paid,remaining,fee,expected", [
    (0, 2, 100, (2300, 200)), (0, 1, 100, (2400, 100)),
    (100, 1, 100, (2300, 100)), (100, 0, 200, (2400, 0)),
    (300, 0, 200, (2200, 0)),
])
def test_dynamic_fee_buckets_do_not_charge_reservation_twice(paid, remaining, fee, expected):
    assert o.fee_reserve_counts(opening_cash=2500, paid_fee=paid, remaining_lots=remaining,
                                per_lot_fee=fee) == expected


def test_denomination_of_reporting_base_is_not_blind_price_x100():
    fields = {"base_quantum": ".0001", "quote_per_base": 2, "report_nav": 100, "lots": 1000000, "rate": ".01"}
    units = {"base_quantum": (("A", 1),), "quote_per_base": (("B", 1), ("A", -1)),
             "report_nav": (("A", 1),), "lots": (), "rate": ()}
    scaled = o.scale_exact_fields(fields, units, {"A": 100, "B": 1})
    assert scaled == {"base_quantum": F(".01"), "quote_per_base": F(".02"), "report_nav": 10000,
                      "lots": 1000000, "rate": F(".01")}
    assert scaled["base_quantum"] * scaled["quote_per_base"] == F(fields["base_quantum"]) * fields["quote_per_base"]
    assert o.scale_exact_fields(scaled, units, {"A": F(1, 100), "B": 1}) == {k: F(v) for k, v in fields.items()}


@pytest.mark.parametrize("values,units,scales", [({"x": 1}, {}, {"A": 100}),
    ({"x": 1}, {"x": (("unknown", 1),)}, {"A": 100}),
    ({"x": 1}, {"x": (("A", True),)}, {"A": 100}),
    ({"x": 1.}, {"x": ()}, {"A": 100})])
def test_unknown_or_implicit_dimensions_reject(values, units, scales):
    with pytest.raises(ValueError):
        o.scale_exact_fields(values, units, scales)


def test_bijection_and_semantic_tie_order_are_required():
    assert o.rename_ids((2, 1, 2), {1: 10, 2: 20}) == (20, 10, 20)
    for mapping in ({1: 10}, {1: 10, 2: 10}, {1: 20, 2: 10}):
        with pytest.raises(ValueError):
            o.rename_ids((1, 2), mapping)


@pytest.mark.parametrize("value", [True, 0.1, "NaN", "Infinity"])
def test_inexact_or_nonfinite_fixture_inputs_reject(value):
    with pytest.raises(ValueError):
        o.exact(value)
