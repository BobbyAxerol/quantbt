"""Fixed-state public risk qualification; authored only, execution is owner-run.

Black76 supplies native marks/derivatives, never fills. Currency 0 is REPORT,
1 is QUOTE and 2 is BASE. All balances are exact 1e-12 counts. Price bumps
reprice the same positions, debts and claims, including both FX chain terms.
Tolerances below are registered before execution, by derivative unit; time
curvature is sourced from a declared 1e-3-year pricing difference.
"""

from dataclasses import replace
from decimal import Decimal, ROUND_HALF_EVEN
import json
import math

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice
from quantbt.core.product_lifecycle import ProductBundle, ProductFactor, ProductRiskRequest, ProductRiskScenario
from quantbt.options.greeks import inverse_black76_greeks_base, linear_black76_greeks
from quantbt.options.pricing import black76_price, inverse_black76_price_base

from .test_public_product_runtime import balances, event, profile, request


AT, S, K, VOL, TAU = 10, 100.0, 100.0, 0.3, 0.75
COUNT = 10**12
PRICE_BUMPS = tuple(S * relative for relative in (1e-3, 1e-4, 1e-5))
CURVATURE_BUMP = 0.001
FACTOR_IDS = {"price": 17, "volatility": 18, "time_year": 19, "fx": 20}
TOL = {
    "nav": dict(abs=2e-9, rel=2e-12),
    "chain": dict(abs=2e-11, rel=2e-12),
    "price_delta": dict(abs=1e-6, rel=1e-5),
    "price_gamma": dict(abs=1e-5, rel=1e-3),
    "volatility": dict(abs=1e-6, rel=1e-5),
    "time_year": dict(abs=1e-6, rel=1e-5),
}


def _price(value):
    return FinancialPrice(value, AT, AT, maximum_age_ns=100)


def _mark(inverse, right, spot=S, vol=VOL, elapsed=0.0):
    pricing = inverse_black76_price_base if inverse else black76_price
    return pricing(spot, K, TAU - elapsed, vol, right)


def _greeks(inverse, right):
    pricing = inverse_black76_greeks_base if inverse else linear_black76_greeks
    return pricing(S, K, TAU, VOL, right)


def _fx(spot):
    move = spot - S
    quote = 1.2 + 0.002 * move + 0.5 * 0.00003 * move * move
    return (1.0, quote, spot * quote)


def _scenario(identifier, inverse, right, spot=S, vol=VOL, elapsed=0.0):
    return ProductRiskScenario(identifier, AT, tuple(map(_price, _fx(spot))),
                               (_price(_mark(inverse, right, spot, vol, elapsed)),))


def _factor(inverse, right, unit="price"):
    source = _greeks(inverse, right)
    first_fx = second_fx = (0.0, 0.0, 0.0)
    if unit == "price":
        first, second = source.delta, source.gamma
        first_fx, second_fx = (0.0, 0.002, 1.4), (0.0, 0.00003, 0.007)
    elif unit == "fx":
        first = second = 0.0
        first_fx = (0.0, 1.0, S)
    else:
        first = source.vega if unit == "volatility" else source.theta
        def value(bump):
            return _mark(inverse, right, vol=VOL + bump) if unit == "volatility" else _mark(inverse, right, elapsed=bump)
        h = CURVATURE_BUMP
        second = (value(h) - 2.0 * value(0.0) + value(-h)) / (h * h)
    return ProductFactor(FACTOR_IDS[unit], unit, AT, AT, 100,
                         first_fx, second_fx, (first,), (second,))


def _state(inverse, futures, right="call", side=1, factors=(), scenarios=()):
    kind = ("inverse_futures_" if futures else "inverse_") if inverse else ("futures_" if futures else "premium_")
    settlement = 2 if inverse else 1
    rows = (event(0, "definition", profile=profile(kind + right, quote_currency=1, settlement_currency=settlement)),
            event(1, "risk", time=AT, risk=ProductRiskRequest(tuple(factors), tuple(scenarios))))
    # QUOTE net=1000-40-5+15-2.5=967.5; BASE net=1-.4-.05+.15-.025=.675.
    opening = ((0, 0, (500 * COUNT, 0, 0, 0, 0, 0, 0)),
               (0, 1, (1000 * COUNT, 0, 0, 40 * COUNT, 5 * COUNT, 15 * COUNT, 5 * COUNT // 2)),
               (0, 2, (COUNT, 0, 0, 4 * COUNT // 10, COUNT // 20, 15 * COUNT // 100, COUNT // 40)))
    frame = _scenario(0, inverse, right)
    return request(rows, as_of=AT, reporting_currency=0,
        currencies=tuple(FinancialCurrency("0.000000000001", principal_limit=10**16) for _ in range(3)),
        fx=frame.fx, marks=frame.marks, opening_balances=opening,
        instruments=(FinancialInstrument(settlement, "0.5", multiplier="2", product="linear" if futures else "premium", price_domain="nonnegative"),),
        opening_positions=((0, 0, 3 * side, 0.75 * _mark(inverse, right), 0),), retention="audit")


def _value(inverse, futures, right="call", side=1, spot=S, vol=VOL, elapsed=0.0):
    fx = _fx(spot)
    basis = 0.75 * _mark(inverse, right) if futures else 0.0
    native = 3 * side * (_mark(inverse, right, spot, vol, elapsed) - basis)
    return 500.0 + 967.5 * fx[1] + 0.675 * fx[2] + native * fx[2 if inverse else 1]


def _chain(inverse, futures, right, side=1):
    g = _greeks(inverse, right)
    value = g.price - (0.75 * g.price if futures else 0.0)
    fx, d1, d2 = (120.0, 1.4, 0.007) if inverse else (1.2, 0.002, 0.00003)
    delta = 967.5 * 0.002 + 0.675 * 1.4 + 3 * side * (g.delta * fx + value * d1)
    gamma = 967.5 * 0.00003 + 0.675 * 0.007 + 3 * side * (g.gamma * fx + 2 * g.delta * d1 + value * d2)
    return delta, gamma


def _public(req):
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    result = endpoint.simulate(financial_request=req)
    assert result.metadata["backend"] == "rust"
    assert result.metadata["financial_contract"] == "native_currency_v1"
    assert result.metadata["retention"] == "audit" and not result.metadata["matching_certified"]
    report = endpoint.full_report()
    assert report == result.summary()
    assert json.loads(json.dumps(report, allow_nan=False)) == report
    return result.native, report


def _frozen(native, req):
    actual = balances(native)
    for account, currency, fields in req.opening_balances:
        assert actual[(account, currency)].tolist() == list(fields)
    assert native.position_lots.tolist() == [row[2] for row in req.opening_positions]
    assert native.position_basis.tolist() == pytest.approx([row[3] for row in req.opening_positions], **TOL["chain"])


def _scenario_values(report):
    return dict(zip(report["product_scenario_ids"], report["product_scenario_nav"], strict=True))


@pytest.mark.parametrize("inverse", [False, True])
@pytest.mark.parametrize("futures", [False, True])
@pytest.mark.parametrize("right", ["call", "put"])
@pytest.mark.parametrize("side", [-1, 1])
def test_public_whole_nav_price_chain_and_three_bump_delta_gamma(inverse, futures, right, side):
    scenarios = tuple(_scenario(100 + 2 * i + sign, inverse, right, spot=S + (1 if sign == 0 else -1) * h)
                      for i, h in enumerate(PRICE_BUMPS) for sign in (0, 1))
    req = _state(inverse, futures, right, side, (_factor(inverse, right), _factor(inverse, right, "fx")), scenarios)
    native, report = _public(req)
    base = _value(inverse, futures, right, side)
    delta, gamma = report["product_risk_values"][0]
    assert report["product_risk_metadata"] == [[17, 0, 0], [20, 3, 0]]
    assert report["product_risk_valid"] == [True, True]
    assert report["product_risk_base_nav"] == pytest.approx(base, **TOL["nav"])
    assert report["nav"] == pytest.approx(base, **TOL["nav"])
    assert (delta, gamma) == pytest.approx(_chain(inverse, futures, right, side), **TOL["chain"])
    assert report["product_risk_values"][1] == pytest.approx([(base - 500) / 1.2, 0.0], **TOL["chain"])
    values = _scenario_values(report)
    assert report["product_scenario_ids"] == [row.scenario_id for row in scenarios]
    for i, h in enumerate(PRICE_BUMPS):
        up, down = values[100 + 2 * i], values[101 + 2 * i]
        assert up == pytest.approx(_value(inverse, futures, right, side, spot=S + h), **TOL["nav"])
        assert down == pytest.approx(_value(inverse, futures, right, side, spot=S - h), **TOL["nav"])
        assert (up - down) / (2 * h) == pytest.approx(delta, **TOL["price_delta"])
        assert (up - 2 * base + down) / h**2 == pytest.approx(gamma, **TOL["price_gamma"])
    _frozen(native, req)


@pytest.mark.parametrize("inverse", [False, True])
@pytest.mark.parametrize("futures", [False, True])
@pytest.mark.parametrize("right", ["call", "put"])
@pytest.mark.parametrize("unit", ["volatility", "time_year"])
def test_public_absolute_vega_and_year_theta_fixed_state(inverse, futures, right, unit):
    factor = _factor(inverse, right, unit)
    bumps = tuple((VOL if unit == "volatility" else TAU) * relative for relative in (1e-3, 1e-4, 1e-5))
    def shock(bump):
        return dict(vol=VOL + bump) if unit == "volatility" else dict(elapsed=bump)
    scenarios = tuple(_scenario(200 + 2 * i + sign, inverse, right, **shock((1 if sign == 0 else -1) * h))
                      for i, h in enumerate(bumps) for sign in (0, 1))
    req = _state(inverse, futures, right, factors=(factor,), scenarios=scenarios)
    native, report = _public(req)
    g, fx = _greeks(inverse, right), _fx(S)[2 if inverse else 1]
    expected = 3 * fx * (g.vega if unit == "volatility" else g.theta)
    delta, gamma = report["product_risk_values"][0]
    assert report["product_risk_metadata"] == [[FACTOR_IDS[unit], 1 if unit == "volatility" else 2, 0]]
    assert delta == pytest.approx(expected, **TOL["chain"])
    assert gamma == pytest.approx(3 * fx * factor.mark_d2[0], **TOL["chain"])
    if unit == "volatility":
        assert delta == pytest.approx(100 * 3 * fx * g.vega_per_vol_point, **TOL["chain"])
    else:
        assert delta < 0  # elapsed YEAR increases while maturity decreases; not theta/day.
    values, base = _scenario_values(report), _value(inverse, futures, right)
    for i, h in enumerate(bumps):
        up, down = values[200 + 2 * i], values[201 + 2 * i]
        assert up == pytest.approx(_value(inverse, futures, right, **shock(h)), **TOL["nav"])
        assert down == pytest.approx(_value(inverse, futures, right, **shock(-h)), **TOL["nav"])
        assert (up - down) / (2 * h) == pytest.approx(delta, **TOL[unit])
        # This supplied time/vol curvature is a model input, not an analytic
        # higher-order Greek certificate. Price gamma is independently FD-tested.
    assert all(row.as_of == AT and row.fx == req.fx for row in scenarios)
    _frozen(native, req)


@pytest.mark.parametrize("inverse", [False, True])
@pytest.mark.parametrize("futures", [False, True])
def test_public_actual_local_zero_hedge_retains_finite_shock_pnl(inverse, futures):
    delta, gamma = _chain(inverse, futures, "call")
    lots = int((Decimal(str(-delta / 1.2)) * COUNT).to_integral_value(rounding=ROUND_HALF_EVEN))
    hedge = lots / COUNT
    factor = _factor(inverse, "call")
    factor = replace(factor, mark_d1=factor.mark_d1 + (1.0,), mark_d2=factor.mark_d2 + (0.0,))
    scenarios = tuple(replace(_scenario(i, inverse, "call", spot=spot),
                              marks=(_price(_mark(inverse, "call", spot=spot)), _price(spot)))
                      for i, spot in ((301, 75.0), (302, 125.0)))
    req = _state(inverse, futures, factors=(factor,), scenarios=scenarios)
    req = replace(req, instruments=req.instruments + (FinancialInstrument(1, "0.000000000001"),),
                  opening_positions=req.opening_positions + ((0, 1, lots, S, 0),), marks=req.marks + (_price(S),))
    native, report = _public(req)
    local_delta, local_gamma = report["product_risk_values"][0]
    assert local_delta == pytest.approx(0.0, abs=2e-11)
    assert local_gamma == pytest.approx(gamma + 2 * hedge * 0.002, **TOL["chain"])
    assert local_gamma > 0
    for identifier, spot in ((301, 75.0), (302, 125.0)):
        expected = _value(inverse, futures, spot=spot) + hedge * (spot - S) * _fx(spot)[1]
        actual = _scenario_values(report)[identifier]
        assert actual == pytest.approx(expected, **TOL["nav"])
        assert abs(actual - report["product_risk_base_nav"]) > 0.1
    _frozen(native, req)


@pytest.mark.parametrize("inverse", [False, True])
@pytest.mark.parametrize("condition,status", [("missing_mark", 1), ("missing_fx", 1), ("future", 2), ("stale", 3), ("kink", 4)])
def test_public_factor_statuses_are_absent_not_zero_and_strict_json(inverse, condition, status):
    factor = _factor(inverse, "call")
    changes = {"missing_mark": dict(mark_d2=(None,)), "missing_fx": dict(fx_d1=(0.0, 0.002, None)),
               "future": dict(economic_at=AT + 1, available_at=AT + 1),
               "stale": dict(economic_at=0, available_at=0, maximum_age_ns=AT - 1),
               "kink": dict(smooth=False, mark_d1=(None,), mark_d2=(None,))}
    req = _state(inverse, False, factors=(replace(factor, **changes[condition]),),
                 scenarios=(_scenario(401, inverse, "call"),))
    native, report = _public(req)
    assert report["product_risk_metadata"] == [[17, 0, status]]
    assert report["product_risk_valid"] == [False]
    assert report["product_risk_values"] == [[None, None]]
    assert all(math.isnan(value) for value in native.product_risk_values.tolist())
    assert report["product_risk_base_nav"] == pytest.approx(_value(inverse, False), **TOL["nav"])
    assert report["product_scenario_nav"][0] == pytest.approx(report["product_risk_base_nav"], **TOL["nav"])
    _frozen(native, req)


@pytest.mark.parametrize("inverse", [False, True])
@pytest.mark.parametrize("slot", ["mark", "fx"])
@pytest.mark.parametrize("condition,status", [("missing", 1), ("future", 2), ("stale", 3)])
def test_public_unqualified_frames_and_scenarios_keep_null_nav(inverse, slot, condition, status):
    good = _scenario(502, inverse, "call")
    original = good.marks[0] if slot == "mark" else good.fx[2]
    invalid = None if condition == "missing" else replace(original,
        economic_at=AT + 1 if condition == "future" else 0,
        available_at=AT + 1 if condition == "future" else 0,
        maximum_age_ns=100 if condition == "future" else AT - 1)
    bad = replace(good, scenario_id=501, marks=(invalid,)) if slot == "mark" else replace(good, scenario_id=501, fx=good.fx[:2] + (invalid,))
    req = _state(inverse, False, factors=(_factor(inverse, "call"),), scenarios=(bad, good))
    native, report = _public(replace(req, fx=bad.fx, marks=bad.marks))
    assert report["nav"] is None and report["product_risk_base_nav"] is None
    assert report["product_risk_metadata"] == [[17, 0, status]]
    assert report["product_risk_valid"] == [False] and report["product_risk_values"] == [[None, None]]
    assert report["product_scenario_ids"] == [501, 502]
    assert report["product_scenario_nav"][0] is None
    assert report["product_scenario_nav"][1] == pytest.approx(_value(inverse, False), **TOL["nav"])
    assert native.product_scenario_valid.tolist() == [False, True]
    assert math.isnan(native.product_scenario_values[0])
    _frozen(native, req)


@pytest.mark.parametrize("inverse", [False, True])
@pytest.mark.parametrize("future_mark", [False, True])
def test_public_risk_provenance_is_snapshot_not_terminal_nav(inverse, future_mark):
    req = _state(inverse, False, factors=(_factor(inverse, "call"),), scenarios=(_scenario(601, inverse, "call"),))
    risk = replace(req.product_bundle.events[1], economic_at=AT - 2, available_at=AT)
    income = FinancialOperation(9001, 9001, "income_cashflow", (0, 0, 7 * COUNT), 15, 15)
    req = replace(req, as_of=15, operations=(income,), product_bundle=ProductBundle((req.product_bundle.events[0], risk)))
    if future_mark:
        req = replace(req, marks=(replace(req.marks[0], economic_at=AT + 1, available_at=AT + 1),))
    native, report = _public(req)
    _, prefix = _public(replace(req, as_of=AT))
    base = _value(inverse, False)
    assert report["nav"] == pytest.approx(base + 7, **TOL["nav"])
    assert report["product_risk_as_of"] == AT != req.as_of
    assert report["product_risk_event_id"] == risk.event_id == 1001
    if future_mark:
        assert report["product_risk_base_nav"] is None
        assert report["product_risk_metadata"] == [[17, 0, 2]]
        assert report["product_risk_values"] == [[None, None]]
    else:
        assert report["product_risk_base_nav"] == pytest.approx(base, **TOL["nav"])
        assert report["product_risk_base_nav"] != report["nav"]
    assert report["product_scenario_nav"] == pytest.approx([base], **TOL["nav"])
    for key in ("product_risk_as_of", "product_risk_event_id", "product_risk_base_nav", "product_risk_metadata",
                "product_risk_values", "product_risk_valid", "product_scenario_ids", "product_scenario_nav"):
        assert report[key] == prefix[key]
    assert balances(native)[(0, 0)][0] == 507 * COUNT
