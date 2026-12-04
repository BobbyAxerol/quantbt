"""Hand-derived pure contracts, not native-output or observed-market certificates.

Only supplied fills/fixings/payments are exercised. The near/far example is
synthetic and asserts arithmetic, not scheduling, matching or lifecycle support.
Execution and the full gate belong to MAIN; no native fixtures are imported.
"""
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal, localcontext
from fractions import Fraction

import pytest

from tools.q121_runtime.spot164_math import Currency
from tools.q121_runtime.stage3164_linear_math import (
    CashSettlementClaim, LinearFill, LinearFillResult, LinearPosition,
    LinearSettlementResult, apply_fill, fix_cash_settlement, pay_claim, unrealized,
)


def terms(**changes):
    return dict(quantity_quantum=1, price_quantum=1, multiplier=1,
                currency=Currency("USD", ".01"), fee_rate=".001") | changes


def test_long_open_increase_partial_reduce_and_flat():
    original = LinearPosition()
    opened = apply_fill(original, LinearFill("open", 0, 3, 100), **terms())
    assert opened == LinearFillResult(LinearPosition(3, 100), 0, 30)
    increased = apply_fill(opened.position, LinearFill("add", 0, 1, 104), **terms())
    assert increased == LinearFillResult(LinearPosition(4, 101), 0, 10)
    partial = apply_fill(increased.position, LinearFill("reduce", 0, -2, 110), **terms())
    assert partial == LinearFillResult(LinearPosition(2, 101), 1_800, 22)
    closed = apply_fill(partial.position, LinearFill("flat", 0, -2, 95), **terms())
    assert closed == LinearFillResult(LinearPosition(), -1_200, 19)
    assert original == LinearPosition()
    assert increased.position == LinearPosition(4, 101)


def test_short_open_increase_partial_cover_and_flat():
    opened = apply_fill(LinearPosition(), LinearFill("open", 4, -3, 100), **terms())
    assert opened == LinearFillResult(LinearPosition(-3, 100), 0, 30)
    increased = apply_fill(opened.position, LinearFill("add", 4, -1, 104), **terms())
    assert increased == LinearFillResult(LinearPosition(-4, 101), 0, 10)
    partial = apply_fill(increased.position, LinearFill("cover", 4, 2, 90), **terms())
    assert partial == LinearFillResult(LinearPosition(-2, 101), 2_200, 18)
    closed = apply_fill(partial.position, LinearFill("flat", 4, 2, 108), **terms())
    assert closed == LinearFillResult(LinearPosition(), -1_400, 22)


@pytest.mark.parametrize("sign,exit_ticks,realized,fee", [
    (1, 90, -3_000, 45), (1, 110, 3_000, 55),
    (-1, 90, 3_000, 45), (-1, 110, -3_000, 55),
])
def test_reversal_closes_only_old_lots_and_fees_entire_fill(sign, exit_ticks, realized, fee):
    result = apply_fill(LinearPosition(3 * sign, 100),
                        LinearFill("reverse", 0, -5 * sign, exit_ticks), **terms())
    assert result == LinearFillResult(LinearPosition(-2 * sign, exit_ticks), realized, fee)


@pytest.mark.parametrize("sign,exit_ticks,realized", [(1, 101, 67), (-1, 99, 133)])
def test_weighted_basis_is_exact_and_survives_partial_close(sign, exit_ticks, realized):
    added = apply_fill(LinearPosition(2 * sign, 100),
                       LinearFill("add", 0, sign, 101), **terms(fee_rate=0))
    assert added.position == LinearPosition(3 * sign, Fraction(301, 3))
    reduced = apply_fill(added.position, LinearFill("reduce", 0, -sign, exit_ticks),
                         **terms(fee_rate=0))
    assert reduced == LinearFillResult(LinearPosition(2 * sign, Fraction(301, 3)), realized, 0)


def test_asymmetric_quanta_multiplier_and_low_decimal_precision():
    inputs = terms(quantity_quantum=Decimal(".2"), price_quantum=".25",
                   multiplier=Fraction(7, 2), currency=Currency("CASH", ".05"),
                   fee_rate=".01")
    with localcontext() as context:
        context.prec = 2
        first = apply_fill(LinearPosition(), LinearFill("first", 0, 4, 41), **inputs)
        assert first == LinearFillResult(LinearPosition(4, Fraction(41, 4)), 0, 6)
        # 4 * 10.25 + 2 * 10.75, divided by 6: basis = 125/12.
        added = apply_fill(first.position, LinearFill("add", 0, 2, 43), **inputs)
        assert added == LinearFillResult(LinearPosition(6, Fraction(125, 12)), 0, 3)
        reduced = apply_fill(added.position, LinearFill("reduce", 0, -3, 45), **inputs)
        # (11.25 - 125/12) * 3 * .2 * 3.5 = 1.75, or 35 nickel counts.
        assert reduced == LinearFillResult(LinearPosition(3, Fraction(125, 12)), 35, 5)
        assert unrealized(reduced.position, "11.5", quantity_quantum=".2",
                          multiplier=Fraction(7, 2)) == Fraction(91, 40)
        settled = fix_cash_settlement(reduced.position, "11.5", quantity_quantum=".2",
                                      multiplier=Fraction(7, 2), currency=inputs["currency"],
                                      available_at=10)
        assert settled.position == LinearPosition()
        assert settled.claim.fixed_count == 46  # 2.275 / .05 = 45.5 -> even 46.


@pytest.mark.parametrize("lots,mark,expected", [
    (3, 110, 30), (3, 90, -30), (-3, 110, -30), (-3, 90, 30),
])
def test_unrealized_is_signed_price_unit_pnl(lots, mark, expected):
    assert unrealized(LinearPosition(lots, 100), mark,
                      quantity_quantum=".5", multiplier=2) == Fraction(expected)
    assert unrealized(LinearPosition(), mark, quantity_quantum=".5", multiplier=2) == 0


@pytest.mark.parametrize("ticks,expected", [(125, 2), (135, 4), (75, -2), (65, -4)])
def test_realized_signed_half_even_counts_use_shared_currency(ticks, expected):
    result = apply_fill(LinearPosition(1, 1), LinearFill("close", 0, -1, ticks),
                        **terms(quantity_quantum=".1", price_quantum=".01", fee_rate=0))
    assert result == LinearFillResult(LinearPosition(), expected, 0)


@pytest.mark.parametrize("rate,expected", [(".25", 2), (".35", 4)])
def test_fee_half_even_counts_are_positive_debits_on_both_sides(rate, expected):
    for signed_lots in (1, -1):
        result = apply_fill(LinearPosition(), LinearFill("open", 0, signed_lots, 1),
                            **terms(quantity_quantum=".1", fee_rate=rate))
        assert result.fee_count == expected
        assert result.realized_count == 0


@pytest.mark.parametrize("ticks,split,joined", [(125, 4, 5), (75, -4, -5)])
def test_realized_rounds_per_fill_not_after_aggregation(ticks, split, joined):
    inputs = terms(quantity_quantum=".1", price_quantum=".01", fee_rate=0)
    original = LinearPosition(2, 1)
    first = apply_fill(original, LinearFill("one", 0, -1, ticks), **inputs)
    second = apply_fill(first.position, LinearFill("two", 0, -1, ticks), **inputs)
    combined = apply_fill(original, LinearFill("joined", 0, -2, ticks), **inputs)
    assert first.realized_count + second.realized_count == split
    assert combined.realized_count == joined
    assert second.position == combined.position == LinearPosition()


def test_fees_round_per_fill_and_separately_from_realized_pnl():
    inputs = terms(quantity_quantum=".1", fee_rate=".25")
    first = apply_fill(LinearPosition(), LinearFill("one", 0, 1, 1), **inputs)
    second = apply_fill(first.position, LinearFill("two", 0, 1, 1), **inputs)
    joined = apply_fill(LinearPosition(), LinearFill("joined", 0, 2, 1), **inputs)
    assert first.fee_count == second.fee_count == 2
    assert joined.fee_count == 5
    # Gross PnL .025 -> 2 cents; fee .035 -> 4 cents. Net-rounding gives -1,
    # which must not replace the separately rounded 2 - 4 = -2 cents.
    closed = apply_fill(LinearPosition(1, 1), LinearFill("close", 0, -1, 125),
                        **terms(quantity_quantum=".1", price_quantum=".01", fee_rate=".28"))
    assert (closed.realized_count, closed.fee_count) == (2, 4)


@pytest.mark.parametrize("sign", [1, -1])
def test_synthetic_near_expiry_far_survival_and_partial_payment_no_double_pnl(sign):
    inputs = terms(quantity_quantum=".5", multiplier=2)
    cash = 100_000
    near = apply_fill(LinearPosition(), LinearFill("near", 0, 3 * sign, 100), **inputs)
    far = apply_fill(LinearPosition(), LinearFill("far", 1, -3 * sign, 104), **inputs)
    assert (near.fee_count, far.fee_count) == (30, 31)
    cash -= near.fee_count + far.fee_count
    assert cash == 99_939
    near_upl = unrealized(near.position, 110, quantity_quantum=".5", multiplier=2)
    far_upl = unrealized(far.position, 108, quantity_quantum=".5", multiplier=2)
    assert (near_upl, far_upl) == (Fraction(30 * sign), Fraction(-12 * sign))
    assert cash + inputs["currency"].count(near_upl + far_upl) == 99_939 + 1_800 * sign

    settled = fix_cash_settlement(near.position, 110, quantity_quantum=".5",
                                  multiplier=2, currency=inputs["currency"], available_at=20)
    assert settled.position == LinearPosition()
    assert (settled.claim.fixed_count, settled.claim.remaining_count) == (3_000 * sign,) * 2
    assert settled.claim.available_at == 20
    assert far.position == LinearPosition(-3 * sign, 104)
    far_count = inputs["currency"].count(far_upl)
    assert cash + settled.claim.remaining_count + far_count == 99_939 + 1_800 * sign
    with pytest.raises(ValueError, match="not yet available"):
        pay_claim(settled.claim, "early", 1_200 * sign, at=19)

    partial = pay_claim(settled.claim, "partial", 1_200 * sign, at=20)
    cash += 1_200 * sign
    assert partial.remaining_count == 1_800 * sign
    assert settled.claim.remaining_count == 3_000 * sign
    assert cash + partial.remaining_count + far_count == 99_939 + 1_800 * sign
    paid = pay_claim(partial, "rest", 1_800 * sign, at=21)
    cash += 1_800 * sign
    assert paid.remaining_count == 0
    assert cash + paid.remaining_count + far_count == 99_939 + 1_800 * sign
    assert unrealized(settled.position, 999, quantity_quantum=".5", multiplier=2) == 0
    assert unrealized(far.position, 109, quantity_quantum=".5", multiplier=2) == -15 * sign

    closed = apply_fill(far.position, LinearFill("far-exit", 1, 3 * sign, 106), **inputs)
    assert closed == LinearFillResult(LinearPosition(), -600 * sign, 32)
    assert cash + closed.realized_count - closed.fee_count == 100_000 + 2_400 * sign - 93
    with pytest.raises(ValueError, match="nonflat"):
        fix_cash_settlement(settled.position, 110, quantity_quantum=".5", multiplier=2,
                            currency=inputs["currency"], available_at=20)


@pytest.mark.parametrize("sign", [1, -1])
def test_claim_rejects_duplicate_wrong_sign_zero_and_excess_payments(sign):
    claim = CashSettlementClaim(Currency("USD", ".01"), 10 * sign, 7)
    partial = pay_claim(claim, "part", 4 * sign, at=7)
    assert partial.remaining_count == 6 * sign
    with pytest.raises(ValueError, match="already applied"):
        pay_claim(partial, "part", sign, at=8)
    for count in (0, -sign):
        with pytest.raises(ValueError, match="claim sign"):
            pay_claim(partial, "bad-sign", count, at=8)
    with pytest.raises(ValueError, match="exceeds"):
        pay_claim(partial, "too-much", 7 * sign, at=8)
    paid = pay_claim(partial, "rest", 6 * sign, at=8)
    assert paid.remaining_count == 0
    with pytest.raises(ValueError, match="exceeds"):
        pay_claim(paid, "extra", sign, at=9)
    with pytest.raises(ValueError, match="already applied"):
        pay_claim(paid, "rest", 6 * sign, at=9)


@pytest.mark.parametrize("fixing,expected", [("1.25", 2), ("1.35", 4), (".75", -2), (".65", -4)])
def test_fixing_quantizes_once_and_payment_never_revalues(fixing, expected):
    settled = fix_cash_settlement(LinearPosition(1, 1), fixing, quantity_quantum=".1",
                                  multiplier=1, currency=Currency("USD", ".01"), available_at=0)
    assert settled.position == LinearPosition()
    assert settled.claim.fixed_count == expected
    paid = pay_claim(settled.claim, "full", expected, at=0)
    assert paid.fixed_count == expected
    assert paid.remaining_count == 0
    assert settled.claim.remaining_count == expected


def test_zero_pnl_claim_is_fixed_without_inventing_a_payment():
    settled = fix_cash_settlement(LinearPosition(-2, 100), 100, quantity_quantum=1,
                                  multiplier=1, currency=Currency("USD", ".01"), available_at=5)
    assert settled == LinearSettlementResult(LinearPosition(),
                                              CashSettlementClaim(Currency("USD", ".01"), 0, 5))
    with pytest.raises(ValueError, match="claim sign"):
        pay_claim(settled.claim, "zero", 0, at=5)


@pytest.mark.parametrize("value", [True, False, .1, float("nan"), float("inf"), None, object()])
def test_wrong_exact_numeric_types_rejected_everywhere(value):
    with pytest.raises(TypeError):
        LinearPosition(1, value)
    for field in ("quantity_quantum", "price_quantum", "multiplier", "fee_rate"):
        with pytest.raises(TypeError):
            apply_fill(LinearPosition(), LinearFill("f", 0, 1, 1), **terms(**{field: value}))
    for field in ("mark", "quantity_quantum", "multiplier"):
        values = dict(mark=1, quantity_quantum=1, multiplier=1) | {field: value}
        with pytest.raises(TypeError):
            unrealized(LinearPosition(1, 1), **values)


@pytest.mark.parametrize("value", [0, -1, "0", "-.1", "NaN", "Infinity",
                                  Decimal("NaN"), Decimal("sNaN"), Decimal("-Infinity")])
def test_nonpositive_or_nonfinite_basis_prices_and_scales_rejected(value):
    with pytest.raises(ValueError):
        LinearPosition(1, value)
    for field in ("quantity_quantum", "price_quantum", "multiplier"):
        with pytest.raises(ValueError):
            apply_fill(LinearPosition(), LinearFill("f", 0, 1, 1), **terms(**{field: value}))
    for field in ("mark", "quantity_quantum", "multiplier"):
        values = dict(mark=1, quantity_quantum=1, multiplier=1) | {field: value}
        with pytest.raises(ValueError):
            unrealized(LinearPosition(1, 1), **values)
    with pytest.raises(ValueError):
        fix_cash_settlement(LinearPosition(1, 1), value, quantity_quantum=1,
                            multiplier=1, currency=Currency("USD", ".01"), available_at=0)


@pytest.mark.parametrize("value", [-1, "-.1", "NaN", "Infinity", Decimal("NaN")])
def test_negative_or_nonfinite_fee_rate_rejected(value):
    with pytest.raises(ValueError):
        apply_fill(LinearPosition(), LinearFill("f", 0, 1, 1), **terms(fee_rate=value))


@pytest.mark.parametrize("field,value", [
    ("fill_id", ""), ("fill_id", " f"), ("fill_id", "f "), ("fill_id", True),
    ("instrument", -1), ("instrument", True), ("instrument", 1.0),
    ("signed_lots", 0), ("signed_lots", True), ("signed_lots", Decimal("1")),
    ("price_ticks", 0), ("price_ticks", -1), ("price_ticks", False),
    ("price_ticks", Fraction(1)),
])
def test_invalid_fill_fields_not_coerced(field, value):
    with pytest.raises((TypeError, ValueError)):
        replace(LinearFill("fill", 0, 1, 1), **{field: value})


@pytest.mark.parametrize("value", [True, False, 1.0, Decimal("1"), Fraction(1), "1"])
def test_position_lots_require_actual_signed_integers(value):
    with pytest.raises(TypeError):
        LinearPosition(value, 1)


def test_flat_basis_is_canonical_zero_not_stale_entry_price():
    assert LinearPosition(0, "0").basis == Fraction(0)
    for basis in (1, -1):
        with pytest.raises(ValueError, match="zero basis"):
            LinearPosition(0, basis)


def test_public_helpers_reject_wrong_record_and_currency_types():
    position, fill = LinearPosition(1, 1), LinearFill("f", 0, -1, 1)
    for wrong_position, wrong_fill in ((None, fill), (position, None)):
        with pytest.raises(TypeError):
            apply_fill(wrong_position, wrong_fill, **terms())
    with pytest.raises(TypeError, match="Currency"):
        apply_fill(position, fill, **terms(currency="USD"))
    with pytest.raises(TypeError, match="LinearPosition"):
        unrealized(None, 1, quantity_quantum=1, multiplier=1)
    with pytest.raises(TypeError, match="LinearPosition"):
        fix_cash_settlement(None, 1, quantity_quantum=1, multiplier=1,
                            currency=Currency("USD", 1), available_at=0)
    with pytest.raises(TypeError, match="Currency"):
        fix_cash_settlement(position, 1, quantity_quantum=1, multiplier=1,
                            currency=None, available_at=0)
    with pytest.raises(TypeError, match="CashSettlementClaim"):
        pay_claim(None, "p", 1, at=0)
    with pytest.raises(TypeError, match="Currency"):
        CashSettlementClaim(None, 1, 0)


@pytest.mark.parametrize("value", [True, False, 1.0, Decimal("1"), "1", None])
def test_claim_counts_and_clocks_require_actual_integers(value):
    currency = Currency("USD", ".01")
    claim = CashSettlementClaim(currency, 10, 1)
    with pytest.raises(TypeError):
        CashSettlementClaim(currency, value, 1)
    with pytest.raises(TypeError):
        CashSettlementClaim(currency, 10, value)
    with pytest.raises(TypeError):
        pay_claim(claim, "p", value, at=1)
    with pytest.raises(TypeError):
        pay_claim(claim, "p", 1, at=value)
    with pytest.raises(TypeError):
        fix_cash_settlement(LinearPosition(1, 1), 2, quantity_quantum=1,
                            multiplier=1, currency=currency, available_at=value)


def test_claim_constructor_validates_supplied_payment_evidence():
    currency = Currency("USD", ".01")
    with pytest.raises(ValueError, match="available_at"):
        CashSettlementClaim(currency, 10, -1)
    with pytest.raises(ValueError, match="payment time"):
        pay_claim(CashSettlementClaim(currency, 10, 0), "p", 1, at=-1)
    for payments, message in (
        ((("p", 1, 4), ("p", 2, 4)), "already applied"),
        ((("p", 0, 1),), "not yet available"),
        ((("p", 1, -1),), "claim sign"),
        ((("p", 1, 11),), "exceeds"),
        (((" p", 1, 1),), "identifier"),
    ):
        with pytest.raises(ValueError, match=message):
            CashSettlementClaim(currency, 10, 1, payments)


def test_results_and_nested_claim_evidence_are_immutable():
    position, fill = LinearPosition(1, "1.25"), LinearFill("f", 0, -1, 2)
    result = apply_fill(position, fill, **terms())
    rows = [["p", 3, 2]]
    claim = CashSettlementClaim(Currency("USD", ".01"), 5, 3, rows)
    rows[0][2] = 99
    rows.clear()
    assert claim.payments == (("p", 3, 2),)
    assert claim.remaining_count == 3
    settled = LinearSettlementResult(LinearPosition(), claim)
    for record, field, value in (
        (position, "lots", 99), (fill, "signed_lots", 99),
        (result, "realized_count", 99), (claim, "fixed_count", 99),
        (claim, "payments", ()), (settled, "position", position),
    ):
        with pytest.raises(FrozenInstanceError):
            setattr(record, field, value)


def test_result_records_reject_invalid_counts_and_nonflat_settlement():
    with pytest.raises(TypeError):
        LinearFillResult(None, 0, 0)
    with pytest.raises(TypeError):
        LinearFillResult(LinearPosition(), True, 0)
    with pytest.raises(ValueError):
        LinearFillResult(LinearPosition(), 0, -1)
    claim = CashSettlementClaim(Currency("USD", ".01"), 0, 0)
    with pytest.raises(ValueError, match="flat LinearPosition"):
        LinearSettlementResult(LinearPosition(1, 1), claim)
    with pytest.raises(TypeError, match="CashSettlementClaim"):
        LinearSettlementResult(LinearPosition(), None)
