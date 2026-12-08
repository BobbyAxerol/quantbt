"""Regression oracles for the NEXT-07 event and legacy stat-arb audit."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig, ArbitrageLeg, ChronologicalOHLCV1, CloseIngressOHLCV1, ExecutionConfig,
    HedgePolicy, HedgePolicyKind, NativeEventBackend, NativeEventConfig, OrderCommand, OrderSide,
    OrderType, QuantBTEndpoint, SizingPolicy, SizingPolicyKind, StatArbPairSpec, TimeInForce,
)
from quantbt.core.orders import OrderIntent


INDEX = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")


def backend(runtime="python", *, capital=1000., maintenance=.005, fee=0.):
    return NativeEventBackend(NativeEventConfig(
        account=AccountConfig(initial_capital=capital, leverage=10., maintenance_ratio=maintenance),
        execution=ExecutionConfig(slippage_bps=0.), fee_rate=fee,
        native_backend=runtime, use_funding=False,
    ))


def market(values=100., index=INDEX):
    return {"A": pd.Series(values, index=index)}


def order(version, bar, qty=1., *, order_id="order", side=OrderSide.BUY,
          tif=TimeInForce.IOC, order_type=OrderType.MARKET, **kw):
    cls = OrderIntent if version == "v1" else OrderCommand
    return cls(timestamp=INDEX[bar], symbol="A", side=side, order_type=order_type, qty=qty,
               tif=tif, order_id=order_id, **kw)


def execute(owner, version, rows, closes, *, index=INDEX, **options):
    if version == "v1":
        return owner.run_orders(index, rows, closes, **options)
    if version in ("v4", "v5"):
        profile = ChronologicalOHLCV1 if version == "v4" else CloseIngressOHLCV1
        options["execution_contract"] = profile(tuple((index - pd.Timedelta(minutes=30)).asi8), path="OHLC")
        options.setdefault("opens", closes)
        options.setdefault("highs", closes)
        options.setdefault("lows", closes)
    return owner.run_order_commands(index, rows, closes, **options)


@pytest.mark.parametrize(("version", "runtime"), (("v1", "python"), ("v2", "python"), ("v2", "rust")))
def test_compiled_orders_bind_every_calendar_timestamp(version, runtime):
    owner = backend(runtime)
    index = INDEX[[0, 1, 2, 4]]
    stale = INDEX[[0, 2, 3, 4]]
    prices = market([100., 90., 100., 110.], index=index)
    rows = (order(version, 2),)
    if version == "v1":
        compiler = owner.compile_orders
        name = "compiled_orders"
    else:
        compiler = owner.compile_order_commands
        name = "compiled_commands"
    normal = execute(owner, version, rows, prices, index=index, **{name: compiler(index, rows, ["A"])})
    assert [(fill.timestamp, fill.price) for fill in normal.fills] == [(INDEX[2], 100.)]
    assert normal.equity.iloc[-1] == 1010.
    with pytest.raises(ValueError, match="compiled .* do not match"):
        execute(owner, version, rows, prices, index=index, **{name: compiler(stale, rows, ["A"])})


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("route", ("direct", "prepared", "endpoint"))
def test_v2_order_lifetimes_wait_only_for_observed_candles(runtime, route):
    flat = market()
    closes = {"A": flat["A"].mask(INDEX == INDEX[2])}
    rows = tuple(order("v2", 2, order_id=tif.value, tif=tif, order_type=OrderType.LIMIT, price=100.)
                 for tif in (TimeInForce.GTC, TimeInForce.IOC, TimeInForce.FOK))
    owner = backend(runtime)
    if route == "endpoint":
        endpoint = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit", backend=runtime,
                                                initial_capital=1000., fee_rate=0., use_funding=False)
        data = {"A": pd.DataFrame({"open": flat["A"], "high": flat["A"], "low": flat["A"], "close": closes["A"]})}
        result = endpoint.simulate(data=data, symbols=["A"], order_commands=rows)
    else:
        prepared = owner.prepare_market_arrays(INDEX, closes, flat, flat) if route == "prepared" else None
        result = execute(owner, "v2", rows, closes, highs=flat, lows=flat, market_arrays=prepared)
    assert [(f.order_id, f.timestamp, f.price) for f in result.fills] == [("gtc", INDEX[3], 100.)]
    assert result.positions.iloc[:, 0].tolist() == [0., 0., 0., 1., 1.]
    assert result.equity.tolist() == [1000.] * 5


@pytest.mark.parametrize("version", ("v4", "v5"))
@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_chronology_prepared_input_cannot_turn_a_missing_close_into_an_observation(version, runtime):
    owner = backend(runtime)
    flat = market()
    close = {"A": flat["A"].mask(INDEX == INDEX[2])}
    rows = (order(version, 2),)
    prepared = owner.prepare_market_arrays(INDEX, close, flat, flat)
    assert prepared.closes[2, 0] == 100. and not prepared.observed_close[2, 0]
    with pytest.raises(ValueError, match="finite positive numeric"):
        execute(owner, version, rows, close, opens=flat, highs=flat, lows=flat)
    with pytest.raises(ValueError, match="prepared market requires an observed OHLC"):
        execute(owner, version, rows, flat, market_arrays=prepared)
    assert len(execute(owner, version, rows, flat).fills) == 1


ROUTES = (("v1", "python"), *((v, r) for v in ("v2", "v4", "v5") for r in ("python", "rust")))


@pytest.mark.parametrize(("version", "runtime"), ROUTES)
@pytest.mark.parametrize("capital", (100.99, 101., 101.01))
def test_event_admission_requires_positive_headroom_after_the_fee(version, runtime, capital):
    result = execute(backend(runtime, capital=capital, maintenance=.1, fee=.001), version,
                     (order(version, 1, qty=10.),), market())
    admitted = capital > 101.
    assert len(result.fills) == int(admitted)
    assert result.equity.iloc[-1] == pytest.approx(capital - int(admitted))
    assert result.fees.sum() == int(admitted)
    assert result.positions.iloc[-1, 0] == (10. if admitted else 0.)
    assert not result.liquidated


@pytest.mark.parametrize(("version", "runtime"), (("v1", "python"), ("v2", "python"), ("v2", "rust")))
@pytest.mark.parametrize("level", ("audit", "score"))
def test_zero_maintenance_deficit_keeps_signed_nav_and_accepts_reduce_only(version, runtime, level):
    owner = backend(runtime, capital=200., maintenance=0.)
    rows = (
        order(version, 1, qty=8., order_id="entry"),
        order(version, 2, qty=8., order_id="exit", side=OrderSide.SELL, reduce_only=True),
        order(version, 2, qty=1., order_id="increase"),
    )
    options = {} if version == "v1" else {"report_level": level}
    result = execute(owner, version, rows, market([100., 100., 60., 60., 120.]), **options)
    assert result.equity.tolist() == [200., 200., -120., -120., -120.]
    assert result.positions.iloc[:, 0].tolist() == [0., 8., 0., 0., 0.]
    assert result.fees.sum() == 0.
    assert not result.liquidated
    np.testing.assert_allclose(result.returns, [0., 0., -1.6, np.nan, np.nan], equal_nan=True)
    assert result.metadata["return_contract"] == "positive_capital_prefix_v1"
    if runtime == "rust":
        metric = result.metadata["native_metric_v2"]
        assert metric["final_equity"] == -120.
        assert metric["total_return"] == -1.6


def pair(gross, *, multiplier=1., funding=False):
    return StatArbPairSpec(
        arb_id="audit-stat-pair",
        legs=(ArbitrageLeg("A", ratio=1., contract_size=multiplier, funding_enabled=funding),
              ArbitrageLeg("B", ratio=-1.)),
        hedge_policy=HedgePolicy(HedgePolicyKind.BETA_NEUTRAL),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=gross),
    )


def frame(prices, index=INDEX):
    return pd.DataFrame({column: prices for column in ("open", "high", "low", "close")}, index=index)


def pair_run(runtime, spec, data, values, *, hedge_ratios=None, **kwargs):
    params = dict(initial_capital=1000., leverage=10., use_funding=False, fee_rate=0., slippage_bps=0.)
    params.update(kwargs)
    endpoint = QuantBTEndpoint.arbitrage("stat_arb_pair", spec, backend=runtime, **params)
    return endpoint.simulate(data=data, datetime_index=INDEX, signal=pd.Series(values, index=INDEX),
                             hedge_ratios=hedge_ratios)


@pytest.mark.parametrize("runtime", ("native_event", "native_vectorized"))
def test_stat_arb_waits_for_both_observed_leg_prices(runtime):
    b = frame([100., 120., 120., 120.], INDEX[[0, 2, 3, 4]])
    results = [pair_run(runtime, pair(220.), {"A": frame(100.), "B": leg}, [0., 1., 1., 0., 0.])
               for leg in (b, b.reindex(INDEX))]
    for result in results:
        assert result.positions.to_numpy().tolist() == [[0., 0.], [0., 0.], [1., -1.], [0., 0.], [0., 0.]]
        assert result.equity.iloc[-1] == 1000.


@pytest.mark.parametrize("runtime", ("native_event", "native_vectorized"))
@pytest.mark.parametrize("explicit", (False, True))
def test_stat_arb_budget_and_ledger_use_the_same_multiplier(runtime, explicit):
    sizing = {"contract_size": {"A": 10., "B": 1.}} if explicit else {}
    result = pair_run(runtime, pair(2200., multiplier=10.),
                      {"A": frame([100., 100., 100., 110., 110.]), "B": frame(100.)},
                      [0., 1., 1., 0., 0.], initial_capital=20000., **sizing)
    assert result.positions.iloc[1].tolist() == [2., -2.]
    assert result.margin["initial_margin"].iloc[1] == 220.
    assert result.equity.iloc[-1] == 20200.


@pytest.mark.parametrize("runtime", ("native_event", "native_vectorized"))
def test_stat_arb_package_preflights_after_funding_and_flattens(runtime):
    data = {"A": frame(100.), "B": frame([100., 100., 100., 100., 130.])}
    for rate in (0., 1.):
        result = pair_run(runtime, pair(200., funding=True), data, [0., 1., 2., 0., 0.],
                          initial_capital=450., leverage=1., use_funding=True, funding_rate={"A": rate, "B": 0.})
        expected = [1., -1.] if rate else [2., -2.]
        assert result.positions.iloc[2].tolist() == result.metadata["package_target_units"].iloc[2].tolist() == expected
        assert result.positions.iloc[-1].tolist() == [0., 0.]
        assert result.funding.iloc[2] == 100. * rate
        assert result.equity.iloc[-1] == 450. - 100. * rate
        rejection = result.metadata["package_rejection_report"]
        if rate:
            assert rejection["reason"].tolist() == ["insufficient_margin_atomic"]
        else:
            assert rejection.empty


def test_stat_arb_event_flatten_uses_fills_when_a_leg_rejects_after_preflight():
    # A needs 50 more margin while only 20 is free. B later releases its own
    # 50, so the compatibility package's net admission projection can pass.
    spec = replace(pair(200.), hedge_policy=HedgePolicy(HedgePolicyKind.BETA_NEUTRAL, rebalance_threshold=.25))
    ratios = {"B": pd.Series([-1., -1., -1. / 3., -1. / 3., -1. / 3.], index=INDEX)}
    result = pair_run("native_event", spec, {"A": frame(100.), "B": frame(100.)}, [0., 1., 1., 0., 0.],
                      initial_capital=220., leverage=1., hedge_ratios=ratios)
    assert result.metadata["package_target_units"].iloc[2].tolist() == pytest.approx([1.5, -.5], rel=0., abs=1e-12)
    assert result.positions.iloc[2].tolist() == [1., -.5]
    assert [(fill.symbol, fill.signed_qty) for fill in result.fills if fill.timestamp == INDEX[3]] == [
        ("A", -1.), ("B", .5),
    ]
    assert result.positions.iloc[-1].tolist() == [0., 0.]
    assert result.equity.iloc[-1] == 220.
