"""Actual public native replay, not a separate option equity simulator."""
from dataclasses import replace
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction
import json

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
    FinancialReplayRequest, run_financial_replay,
)
from quantbt.core.product_lifecycle import (
    ProductBundle, ProductEvent, ProductProfile, ProductFactor,
    ProductRiskRequest, ProductRiskScenario,
)
from quantbt.options.pricing import black76_price, inverse_black76_price_base
from quantbt.options.greeks import linear_black76_greeks, inverse_black76_greeks_base


def event(i, kind, payload=(), time=0, **kwargs):
    return ProductEvent(1000+i, kind, tuple(payload), time, time, 1, i, **kwargs)


def profile(kind="linear_future", **changes):
    return replace(ProductProfile(0, kind, 0, 0, 19, 20, 20, 20, 25,
        strike="0" if kind in ("linear_future", "inverse_future") else "100"), **changes)


def request(events=(), **changes):
    base = FinancialReplayRequest((0,), (FinancialCurrency("0.01"),), (), 10, 0,
        (FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
        instruments=(FinancialInstrument(0, "1", price_domain="nonnegative"),),
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 1, 100.0, 0),),
        marks=(FinancialPrice(110.0, 0, 0, maximum_age_ns=100),),
        product_bundle=ProductBundle(tuple(events)), retention="audit")
    return replace(base, **changes)


def fixing(i=1, time=10, value="110", final=False, available=None):
    row = event(i, "fixing", (0, time, time, int(final)), time, value=value)
    return replace(row, available_at=time if available is None else available)


def balances(result):
    return dict(zip(map(tuple, result.balance_keys.reshape(-1, 2)), result.balance_counts.reshape(-1, 7), strict=True))


@pytest.mark.parametrize("pending", [False, True])
@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_public_variation_preserves_value_and_separate_trade_basis(pending, retention):
    rows = [event(0, "definition", profile=profile()), fixing(),
            event(2, "variation", (0, 0, 1001, int(pending)), 10)]
    req = request(rows, retention=retention)
    result = run_financial_replay(req)
    assert result.nav == 1010
    assert result.position_lots.tolist() == [1]
    assert result.position_basis.tolist() == [110]
    assert result.product_trade_basis.tolist() == [100]
    b = balances(result)[(0, 0)]
    assert (b[0], b[5]) == ((100000, 1000) if pending else (101000, 0))
    later = run_financial_replay(replace(req, as_of=15, marks=(FinancialPrice(105.0, 15, 15, maximum_age_ns=100),)))
    assert later.nav == 1005
    if retention == "score":
        assert result.product_trace_metadata.size == 0
    else:
        assert result.product_trace_metadata.reshape(-1, 10)[-1, 5:7].tolist() == [1, 1]


def test_reference_price_does_not_replace_current_market_mark():
    rows = [event(0, "definition", profile=profile()), fixing(value="110"),
            event(2, "variation", (0, 0, 1001, 0), 10)]
    result = run_financial_replay(request(rows, marks=(FinancialPrice(105.0, 10, 10, maximum_age_ns=100),)))
    assert result.nav == 1005 and result.position_basis.tolist() == [110]


def test_pending_payment_partial_and_direct_generic_payment_cannot_steal_claim():
    rows = [event(0, "definition", profile=profile()), fixing(), event(2, "variation", (0, 0, 1001, 1), 10),
            event(3, "payment", (1002, 400), 11), event(4, "payment", (1002, 600), 12)]
    result = run_financial_replay(request(rows, as_of=11))
    assert balances(result)[(0, 0)].tolist() == [100400, 0, 0, 0, 0, 600, 0]
    assert result.nav == 1010
    final = run_financial_replay(request(rows, as_of=12))
    assert balances(final)[(0, 0)].tolist() == [101000, 0, 0, 0, 0, 0, 0]
    operation = FinancialOperation(1, 1, "settle_receivable", (0, 0, 1000), 11, 11)
    with pytest.raises(ValueError, match="lifecycle claim"):
        run_financial_replay(request(rows[:3], as_of=11, operations=(operation,)))


@pytest.mark.parametrize("kind,product", [("premium_call", "premium"), ("premium_put", "premium"),
                                           ("futures_call", "linear"), ("futures_put", "linear"),
                                           ("inverse_call", "premium"), ("inverse_put", "premium"),
                                           ("inverse_futures_call", "linear"), ("inverse_futures_put", "linear")])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("spot", [80, 100, 120])
def test_cash_option_expiry_native_payoff_long_short_zero_and_style(kind, product, side, spot):
    inverse = kind.startswith("inverse_")
    ccy = 1 if inverse else 0
    quantum = Decimal("0.000000000001") if inverse else Decimal("0.01")
    profile_row = profile(kind, quote_currency=0, settlement_currency=ccy, strike="100")
    rows = [event(0, "definition", profile=profile_row), fixing(1, 20, str(spot), True, available=21),
            replace(event(2, "expiry", (0, 0, 1001, 1), 20), available_at=21),
            event(3, "payment", (1002, 1), 25)]
    q = Fraction(1)
    intrinsic = max(Fraction(spot-100) if "call" in kind else Fraction(100-spot), Fraction(0))
    payoff = intrinsic / spot if inverse else intrinsic
    basis = Fraction(6, 100) if inverse else Fraction(6)
    amount = side * q * (payoff - basis if product == "linear" else payoff)
    expected = int((Decimal(amount.numerator)/Decimal(amount.denominator)/quantum).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    start_cash = int(Decimal(10 if inverse else 1000)/quantum)
    currencies = (FinancialCurrency("0.01"), FinancialCurrency(str(quantum))) if inverse else (FinancialCurrency(str(quantum)),)
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(float(spot), 20, 20, maximum_age_ns=100)) if inverse else (FinancialPrice(1.0, 0, 0, maximum_age_ns=100),)
    req = request(rows[:3], as_of=21, currencies=currencies, fx=fx,
        instruments=(FinancialInstrument(ccy, "1", product=product, price_domain="nonnegative"),),
        opening_balances=((0, ccy, (start_cash, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, side, float(basis), 0),),
        marks=(FinancialPrice(float(payoff), 20, 20, maximum_age_ns=100),))
    result = run_financial_replay(req)
    b = balances(result)[(0, ccy)]
    assert result.position_lots.tolist() == [0]
    assert (b[0], b[5], b[6]) == (start_cash, max(expected, 0), max(-expected, 0))
    assert result.product_pending_claims.reshape(-1, 8)[0, 4:6].tolist() == [expected, expected]
    assert result.nav == pytest.approx(float(quantum*(start_cash+expected))*(spot if inverse else 1), abs=1e-8)
    if expected != 0:
        payment = replace(rows[3], payload=(1002, abs(expected)))
        paid = run_financial_replay(replace(req, product_bundle=ProductBundle(tuple(rows[:3]+[payment])), as_of=25))
        assert balances(paid)[(0, ccy)][0] == start_cash+expected
        assert paid.nav == pytest.approx(result.nav, abs=1e-8)


def test_inverse_settlement_and_harmonic_entry_average():
    q = Decimal("0.000000000001")
    rows = [event(0, "definition", profile=profile("inverse_future", quote_currency=0, settlement_currency=1)),
            fixing(), event(2, "variation", (0, 0, 1001, 0), 10)]
    req = request(rows, currencies=(FinancialCurrency("0.01"), FinancialCurrency(str(q))),
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(110.0, 10, 10, maximum_age_ns=100)),
        instruments=(FinancialInstrument(1, "1", multiplier="100", product="inverse"),),
        opening_balances=((0, 1, (10**12, 0, 0, 0, 0, 0, 0)),), opening_positions=((0, 0, -1, 100.0, 0),))
    result = run_financial_replay(req)
    expected = int(((-Decimal(1)/11)/q).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    assert balances(result)[(0, 1)][0] == 10**12+expected
    assert result.nav == pytest.approx(100, abs=1e-8)
    assert result.position_basis.tolist() == [110]
    fill = FinancialOperation(1, 1, "position_fill", (0, 0, -1), 1, 1, price="200")
    no_settle = run_financial_replay(replace(req, operations=(fill,), product_bundle=ProductBundle(tuple(rows[:1])), as_of=1))
    assert no_settle.position_basis[0] == pytest.approx(400/3)


@pytest.mark.parametrize("exercise,delivery,kind", [("american", "cash", "premium_call"),
    ("european", "physical", "premium_call"), ("european", "cash", "quanto_call")])
def test_unsupported_conventions_fail_before_execution(exercise, delivery, kind):
    row = event(0, "definition", profile=profile(kind, exercise_style=exercise, delivery_style=delivery))
    with pytest.raises(ValueError, match="unsupported product") as failure:
        run_financial_replay(request([row]))
    assert not hasattr(failure.value, "quantbt_financial_partial")


@pytest.mark.parametrize("advertised", [0, 2])
def test_product_schema_guard_prevents_older_native_silent_drop(monkeypatch, advertised):
    import sys
    from types import SimpleNamespace
    called = []
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(
        run_financial_account_v1=lambda row: called.append(row), FINANCIAL_PRODUCT_SCHEMA_VERSION=advertised))
    with pytest.raises(RuntimeError, match="product-lifecycle schema"):
        run_financial_replay(request([event(0, "definition", profile=profile())]))
    assert called == []


def test_definition_at_same_timestamp_precedes_fill_without_one_ns_workaround():
    fill = FinancialOperation(1, 1, "position_fill", (0, 0, 1), 0, 0, price="100")
    result = run_financial_replay(request([event(0, "definition", profile=profile())],
        operations=(fill,), opening_positions=()))
    assert result.position_lots.tolist() == [1]
    assert result.nav == 1010


def test_expiry_unknown_fixing_and_delayed_publication_do_not_backfill():
    definition = event(0, "definition", profile=profile())
    final = fixing(1, 20, "120", True, available=23)
    expiry = replace(event(2, "expiry", (0, 0, 1001, 1), 20), available_at=23)
    rows = [definition, final, expiry]
    for cutoff in (20, 22):
        a = run_financial_replay(request(rows, as_of=cutoff))
        b = run_financial_replay(request([definition, replace(final, value="180"), expiry], as_of=cutoff))
        assert a.nav is None and b.nav is None
        np.testing.assert_array_equal(a.balance_counts, b.balance_counts)
        np.testing.assert_array_equal(a.position_lots, b.position_lots)
        assert a.position_lots.tolist() == [1]
    settled = run_financial_replay(request(rows, as_of=23))
    assert settled.nav == 1020 and settled.position_lots.tolist() == [0]
    with pytest.raises(ValueError, match="missing official fixing"):
        run_financial_replay(request([definition, expiry], as_of=23))


def test_late_variation_rejects_intervening_position_change_not_current_holdings():
    rows = [event(0, "definition", profile=profile()), fixing(1, 10, available=12),
            replace(event(2, "variation", (0, 0, 1001, 1), 10), available_at=12)]
    assert run_financial_replay(request(rows, as_of=12)).nav == 1010
    fill = FinancialOperation(1, 1, "position_fill", (0, 0, 1), 11, 11, price="110")
    with pytest.raises(ValueError, match="position vintage"):
        run_financial_replay(request(rows, as_of=12, operations=(fill,)))


def test_cross_premium_currency_does_not_add_unlike_currency_realized_counts():
    rows = [event(0, "definition", profile=profile("premium_call")),
            fixing(1, 20, "120", True, available=21),
            replace(event(2, "expiry", (0, 0, 1001, 1), 20), available_at=21)]
    result = run_financial_replay(request(rows, as_of=21,
        currencies=(FinancialCurrency("0.01"), FinancialCurrency("0.001")),
        fx=(FinancialPrice(1, 0, 0, maximum_age_ns=100), FinancialPrice(100, 0, 0, maximum_age_ns=100)),
        instruments=(FinancialInstrument(1, "1", product="premium", price_domain="nonnegative"),),
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)), (0, 1, (10, 0, 0, 0, 0, 0, 0))),
        opening_positions=((0, 0, 1, .06, 0),)))
    assert result.nav == 1021
    assert balances(result)[(0, 0)][5] == 2000
    # Realized counter remains in premium currency: -0.06, not 20-0.06.
    assert result.position_realized_counts.tolist() == [-60]


@pytest.mark.parametrize("kind", ["futures_call", "inverse_future"])
def test_dimensionally_invalid_product_currency_binding_rejected(kind):
    definition = profile(kind, quote_currency=0, settlement_currency=1)
    result_request = request([event(0, "definition", profile=definition)],
        currencies=(FinancialCurrency(".01"), FinancialCurrency(".01")),
        fx=(FinancialPrice(1, 0, 0, maximum_age_ns=100), FinancialPrice(100, 0, 0, maximum_age_ns=100)),
        instruments=(FinancialInstrument(0, "1", product="inverse" if kind=="inverse_future" else "linear"),))
    with pytest.raises(ValueError, match="unit binding"):
        run_financial_replay(result_request)


def test_read_only_buffers_public_summary_and_unavailable_performance():
    rows = [event(0, "definition", profile=profile()), fixing(), event(2, "variation", (0, 0, 1001, 1), 10)]
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    result = endpoint.simulate(financial_request=request(rows))
    summary = result.summary()
    assert summary["nav"] == 1010
    assert summary["performance_status"] == "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL"
    json.dumps(summary, allow_nan=False)
    for name in ("product_trace_metadata", "product_trace_basis", "product_pending_claims", "product_trade_basis"):
        value = getattr(result.native, name)
        assert not value.flags.writeable
        with pytest.raises(ValueError):
            value.flags.writeable = True


@pytest.mark.parametrize("side", [-1, 1])
def test_option_quantity_quantum_multiplier_and_third_currency_fee(side):
    rows = [event(0, "definition", profile=profile("premium_call")),
        fixing(1, 20, "120", True, available=21),
        replace(event(2, "expiry", (0, 0, 1001, 1), 20, fees=((1, 5, 80),)), available_at=21)]
    result = run_financial_replay(request(rows, as_of=21,
        currencies=(FinancialCurrency(".01"), FinancialCurrency(".1")),
        fx=(FinancialPrice(1, 0, 0, maximum_age_ns=100), FinancialPrice(4, 0, 0, maximum_age_ns=100)),
        instruments=(FinancialInstrument(0, ".5", multiplier="10", product="premium", price_domain="nonnegative"),),
        opening_positions=((0, 0, side*2, 6., 0),),
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)), (0, 1, (20, 0, 0, 0, 0, 0, 0)))))
    assert balances(result)[(0, 1)][0] == 15
    assert result.product_pending_claims.reshape(-1, 8)[0, 4] == side*20000
    assert result.nav == 1006+side*200


def test_bounded_early_termination_retains_payment_and_cannot_be_reopened():
    rows = [event(0, "definition", profile=profile(allow_early_termination=True)),
        fixing(), event(2, "terminate", (0, 0, 1001, 1), 10)]
    result = run_financial_replay(request(rows))
    assert result.position_lots.tolist() == [0] and result.nav == 1010
    assert balances(result)[(0, 0)][5] == 1000
    assert result.product_pending_claims.reshape(-1, 8)[0, 6] == 25
    invalid = [replace(rows[0], profile=profile()), *rows[1:]]
    with pytest.raises(ValueError, match="lifecycle contract"):
        run_financial_replay(request(invalid))
    fill = FinancialOperation(1, 1, "position_fill", (0, 0, 1), 11, 11, price="110")
    with pytest.raises(ValueError, match="not tradable"):
        run_financial_replay(request(rows, as_of=11, operations=(fill,)))
