"""Regression oracles for the NEXT-07 event and legacy stat-arb audit."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig, ArbitrageLeg, BasisArbitrageSpec, CalendarSpreadSpec, ChronologicalOHLCV1,
    CloseIngressOHLCV1, ExecutionConfig, FundingArbitrageSpec, HedgePolicy, HedgePolicyKind,
    IndexBasketArbSpec, NativeEventBackend, NativeEventConfig, NativeVectorizedBackend,
    NativeVectorizedConfig, OrderCommand, OrderSide, OrderType, QuantBTEndpoint, SizingPolicy,
    SizingPolicyKind, StatArbPairSpec, TimeInForce, UnorderedOHLCVWarning,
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
def test_prepared_execution_rejects_same_calendar_with_different_prices(version, runtime):
    owner = backend(runtime)
    stale = market()
    prices = market([100., 100., 110., 120., 120.])
    highs, lows = market(125.), market(95.)
    clock = {"opens": stale} if version in ("v4", "v5") else {}
    prepared = owner.prepare_market_arrays(INDEX, stale, highs, lows)
    rows = (order(version, 2),)
    with pytest.raises(ValueError, match=r"prepared market arrays contradict .*\(closes\)"):
        execute(owner, version, rows, prices, highs=highs, lows=lows, market_arrays=prepared, **clock)
    exact = owner.prepare_market_arrays(INDEX, prices, highs, lows)
    result = execute(owner, version, rows, prices, highs=highs, lows=lows, market_arrays=exact, **clock)
    fill_price = 100. if version == "v4" else 110.
    assert [(fill.timestamp, fill.price) for fill in result.fills] == [(INDEX[2], fill_price)]
    assert result.equity.iloc[-1] == 1120. - fill_price


def test_prepared_execution_binds_ranges_funding_and_observation_mask():
    owner = backend()
    owner = NativeEventBackend(replace(owner.config, use_funding=True))
    prices = market()
    prepared = owner.prepare_market_arrays(INDEX, prices, prices, prices, funding_rate=0.001)
    rows = (order("v1", 2),)
    worse_low = market([100., 100., 90., 100., 100.])
    with pytest.raises(ValueError, match=r"contradict .*\(lows\)"):
        execute(owner, "v1", rows, prices, lows=worse_low, market_arrays=prepared)
    with pytest.raises(ValueError, match=r"contradict .*\(funding\)"):
        execute(owner, "v1", rows, prices, funding_rate=0., market_arrays=prepared)
    missing = {"A": prices["A"].drop(INDEX[2])}
    with pytest.raises(ValueError, match=r"contradict .*\(observed_close\)"):
        execute(owner, "v1", rows, missing, market_arrays=prepared)
    exact = owner.prepare_market_arrays(INDEX, missing, prices, prices)
    assert not execute(owner, "v1", rows, {}, symbols=["A"], market_arrays=exact).fills


@pytest.mark.parametrize(("version", "runtime"), ROUTES)
def test_prepared_execution_checks_range_and_funding_without_raw_close(version, runtime):
    owner = backend(runtime)
    owner = NativeEventBackend(replace(owner.config, use_funding=True))
    prices = market()
    lows = market([100., 100., 85., 100., 100.])
    prepared = owner.prepare_market_arrays(INDEX, prices, prices, lows, funding_rate=.02)
    rows = (order(version, 1, order_type=OrderType.LIMIT, price=90., tif=TimeInForce.GTC),)
    clock = {"opens": prices} if version in ("v4", "v5") else {}
    with pytest.raises(ValueError, match=r"contradict .*\(lows\)"):
        execute(owner, version, rows, {}, lows=prices, market_arrays=prepared, **clock)
    with pytest.raises(ValueError, match=r"contradict .*\(funding\)"):
        execute(owner, version, rows, {}, funding_rate=0., market_arrays=prepared, **clock)
    result = execute(owner, version, rows, {}, lows=lows, funding_rate=.02, market_arrays=prepared, **clock)
    assert [(fill.qty, fill.price) for fill in result.fills] == [(1., 90.)]


def test_prepared_execution_can_verify_bounds_for_only_the_supplied_symbols():
    owner = backend()
    prices = {"A": market()["A"], "B": market(120.)["A"]}
    lows = {"A": market(90.)["A"], "B": market(110.)["A"]}
    prepared = owner.prepare_market_arrays(INDEX, prices, prices, lows)
    rows = (order("v1", 1, order_type=OrderType.LIMIT, price=90., tif=TimeInForce.GTC),)
    result = execute(owner, "v1", rows, {}, lows={"A": lows["A"]}, market_arrays=prepared)
    assert [(fill.symbol, fill.price) for fill in result.fills] == [("A", 90.)]


@pytest.mark.parametrize("runtime", ("numba", "rust"))
def test_vectorized_signal_preparation_checks_live_snapshot(runtime):
    owner = NativeVectorizedBackend(NativeVectorizedConfig(
        account=AccountConfig(initial_capital=1000.), target_runtime=runtime, use_funding=False,
    ))
    prices = market()
    prepared = owner.prepare_market_arrays(INDEX, prices, prices, prices)
    different = market([100., 100., 110., 100., 100.])
    with pytest.raises(ValueError, match=r"contradict .*\(closes\)"):
        owner.run_signals(INDEX, market(1.), different, highs=different, lows=different,
                          alloc_per_trade=100., market_arrays=prepared)


@pytest.mark.parametrize("runtime", ("numba", "rust"))
@pytest.mark.parametrize("mode", ("unit", "notional"))
def test_fixed_sizing_uses_observation_mask_range_and_funding_from_prepared(runtime, mode):
    owner = NativeVectorizedBackend(NativeVectorizedConfig(
        account=AccountConfig(initial_capital=200., leverage=10., maintenance_ratio=.1),
        execution=ExecutionConfig(slippage_bps=0.),
        target_runtime=runtime, fee_rate=0., use_funding=True,
    ))
    close = market([100., 100., 100., np.nan, 100.])
    low = market([100., 100., 100., 30., 60.])
    signals = market([0., 1., 1., 1., 1.])
    prepared = owner.prepare_market_arrays(INDEX, close, close, low, funding_rate=.02)
    args = dict(hedge_type=mode, alloc_per_trade=800.)
    direct = owner.run_signals(INDEX, signals, close, highs=close, lows=low, funding_rate=.02, **args)
    cached = owner.run_signals(INDEX, signals, None, market_arrays=prepared, **args)
    assert direct.positions.iloc[:, 0].tolist() == [0., 8., 8., 8., 0.]
    assert direct.funding.tolist() == [0., 0., 16., 0., 0.]
    assert direct.liquidated and direct.liquidation_bar == 4
    pd.testing.assert_series_equal(direct.equity, cached.equity)
    pd.testing.assert_frame_equal(direct.positions, cached.positions)
    pd.testing.assert_series_equal(direct.funding, cached.funding)
    assert cached.liquidated and cached.liquidation_bar == 4
    with pytest.raises(ValueError, match=r"contradict .*\(funding\)"):
        owner.run_signals(INDEX, signals, None, market_arrays=prepared, funding_rate=0., **args)


@pytest.mark.parametrize("runtime", ("numba", "rust"))
def test_target_maintenance_previews_other_symbols_and_reversals(runtime):
    owner = NativeVectorizedBackend(NativeVectorizedConfig(
        account=AccountConfig(initial_capital=151., leverage=20., maintenance_ratio=.1),
        target_runtime=runtime, fee_rate=.001, use_funding=False,
    ))
    prices = {"A": market()["A"], "B": market()["A"]}
    targets = {"A": market([0., 5., 5., -15., 0.])["A"], "B": market([0., 10., 0., 0., 0.])["A"]}
    result = owner.run_target_units(INDEX, targets, prices, highs=prices, lows=prices)
    assert result.positions.to_numpy().tolist() == [[0., 0.], [5., 0.], [5., 0.], [5., 0.], [0., 0.]]
    assert result.diagnostics["rejected_orders"].tolist() == [0, 1, 0, 1, 0]
    assert result.fees.tolist() == [0., .5, 0., 0., .5]
    assert not result.liquidated and result.equity.iloc[-1] == 150.


@pytest.mark.parametrize(("method", "kwargs"), (
    ("run_target_weights", {}),
    ("run_equity_fraction_targets", {"equity_fraction": 1.}),
))
def test_nonzero_equity_target_cannot_flip_a_position_in_deficit(method, kwargs):
    owner = NativeVectorizedBackend(NativeVectorizedConfig(
        account=AccountConfig(initial_capital=200., leverage=10., maintenance_ratio=0.),
        target_runtime="rust", fee_rate=0., use_funding=False,
    ))
    prices = market([100., 100., 260., 260., 100.])
    result = getattr(owner, method)(
        INDEX, market([0., -1., -1., 0., 0.]), prices, highs=prices, lows=prices, **kwargs,
    )
    assert result.positions.iloc[:, 0].tolist() == [0., -2., -2., 0., 0.]
    assert result.diagnostics["rejected_orders"].tolist() == [0, 0, 1, 0, 0]
    assert result.equity.iloc[-1] == -120.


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


@pytest.mark.parametrize(("version", "runtime"), ROUTES)
@pytest.mark.parametrize("prepared", (False, True))
@pytest.mark.parametrize(("side", "invalid_wick"), (
    (OrderSide.BUY, 0.), (OrderSide.BUY, -1.), (OrderSide.SELL, np.inf),
))
def test_unusable_wick_cannot_fill_but_legacy_gtc_can_wait(version, runtime, prepared, side, invalid_wick):
    closes, highs, lows = market(), market(), market()
    if side is OrderSide.BUY:
        lows["A"].iloc[2:4] = [invalid_wick, 80.]
        limit = 90.
    else:
        highs["A"].iloc[2:4] = [invalid_wick, 120.]
        limit = 110.
    rows = tuple(order(version, 2, order_id=tif.value, tif=tif, side=side,
                       order_type=OrderType.LIMIT, price=limit)
                 for tif in (TimeInForce.GTC, TimeInForce.IOC))
    owner = backend(runtime)
    arrays = owner.prepare_market_arrays(INDEX, closes, highs, lows) if prepared else None
    if version in ("v4", "v5"):
        if prepared:
            with pytest.raises(ValueError, match="prepared market requires an observed OHLC"):
                execute(owner, version, rows, closes, market_arrays=arrays)
        else:
            with pytest.raises(ValueError, match="finite positive numeric"):
                execute(owner, version, rows, closes, highs=highs, lows=lows)
        return
    result = execute(owner, version, rows, closes, highs=highs, lows=lows, market_arrays=arrays)
    assert [(fill.order_id, fill.timestamp, fill.price) for fill in result.fills] == [("gtc", INDEX[3], limit)]
    assert result.equity.tolist() == [1000., 1000., 1000., 1010., 1010.]
    assert result.fees.sum() == 0.


def dca_run(data, levels, *, capital=200., base=1000., fee=0., tp=0., same_bar=False):
    with pytest.warns(UnorderedOHLCVWarning, match="Legacy DCA"):
        endpoint = QuantBTEndpoint.dca_ladder(
            initial_capital=capital, leverage=10., maintenance_ratio=.1, fee=2. * fee, slippage=0.,
            use_funding=False, dca_base_notional=base, dca_safety_notional=base,
            dca_step_pct=.1, dca_max_safety_orders=1, dca_take_profit_pct=tp,
            dca_allow_same_bar_exit=same_bar,
        )
    return endpoint.simulate(data=data, signal=pd.Series(levels, index=INDEX))


@pytest.mark.parametrize("side", (-1., 1.))
def test_dca_close_entry_does_not_inherit_earlier_liquidation_range(side):
    data = frame(100.)
    data.loc[INDEX[1], ["low", "high"]] = (40., 160.)
    result = dca_run(data, [0., side, 0., 0., 0.])
    assert result.positions.iloc[:, 0].tolist() == [0., 10. * side, 0., 0., 0.]
    assert result.equity.tolist() == [200.] * 5
    assert not result.liquidated
    assert result.metadata["execution_contract_id"] == "dca_ladder_close_ingress_v2"
    assert not result.metadata["ohlcv_execution_assumptions_v1"]["joint_sequence_certified"]


@pytest.mark.parametrize("capital", (100.99, 101., 101.01))
def test_dca_increase_requires_equity_strictly_above_maintenance_after_costs(capital):
    result = dca_run(frame(100.), [0., 1., 1., 1., 1.], capital=capital, fee=.001)
    admitted = capital > 101.
    assert result.positions.iloc[-1, 0] == 10. * admitted
    assert result.equity.iloc[-1] == pytest.approx(capital - int(admitted))
    assert not result.liquidated


@pytest.mark.parametrize("same_bar", (False, True))
def test_dca_tp_only_uses_range_of_an_existing_ladder(same_bar):
    data = frame(100.)
    data.loc[INDEX[1:3], "high"] = 115.
    result = dca_run(data, [0., 1., 0., 0., 0.], capital=1000., base=100., tp=.1, same_bar=same_bar)
    assert result.positions.iloc[:, 0].tolist() == [0., 1., 0., 0., 0.]
    assert result.equity.tolist() == pytest.approx([1000., 1000., 1010., 1010., 1010.])


def test_dca_cap_at_close_neither_reuses_nor_cancels_an_earlier_safety_touch():
    data = frame(100.)
    data.loc[INDEX[2:4], "low"] = 85.
    result = dca_run(data, [0., 1., 2., 0., 0.], capital=1000.)
    assert result.positions.iloc[:, 0].tolist() == [0., 10., 10., 0., 0.]
    assert result.equity.tolist() == pytest.approx([1000., 1000., 1000., 1000. + 1000. / 9., 1000. + 1000. / 9.])


def test_dca_standing_safety_admission_uses_trigger_equity_before_close_recovery():
    data = frame(100.)
    data.loc[INDEX[2], "low"] = 90.
    result = dca_run(data, [0., 2., 2., 0., 0.], capital=21., base=100.)
    assert result.positions.iloc[:, 0].tolist() == [0., 1., 1., 0., 0.]
    assert result.equity.tolist() == [21.] * 5
    assert not result.liquidated


@pytest.mark.parametrize("same_bar", (False, True))
def test_dca_opt_in_tp_can_follow_a_standing_safety_fill(same_bar):
    data = frame(100.)
    data.loc[INDEX[2], ["low", "high"]] = [85., 106.]
    result = dca_run(data, [0., 2., 0., 0., 0.], capital=1000., base=100., tp=.1, same_bar=same_bar)
    assert result.positions.iloc[:, 0].tolist() == [0., 1., 0., 0., 0.]
    assert result.equity.iloc[-1] == pytest.approx(1020. if same_bar else 1000. + 100. / 9.)


@pytest.mark.parametrize("runtime", ("native_event", "native_vectorized", "rust_targets"))
@pytest.mark.parametrize("fee", (0., .01))
def test_stat_arb_funding_deficit_allows_costed_exit_but_refuses_reversal(runtime, fee):
    spec = pair(200., funding=True)
    data = {"A": frame(100.), "B": frame([100., 100., 100., 100., 130.])}
    values = [0., 1., -1., 0., 0.]
    rates = {"A": 3., "B": 0.}
    if runtime == "rust_targets":
        runner = NativeVectorizedBackend(NativeVectorizedConfig(
            account=AccountConfig(initial_capital=230., leverage=1., maintenance_ratio=0.),
            target_runtime="rust", use_funding=True, fee_rate=fee,
        ))
        result = runner.run_stat_arb_pair_arbitrage(
            INDEX, spec, pd.Series(values, index=INDEX), {key: bar["close"] for key, bar in data.items()},
            funding_rate=rates,
        )
        assert result.metadata["target_runtime"] == "rust_direct_target_v1"
    else:
        result = pair_run(runtime, spec, data, values, initial_capital=230., leverage=1.,
                          maintenance_ratio=0., use_funding=True, funding_rate=rates, fee_rate=fee)
    assert result.positions.to_numpy().tolist() == [[0., 0.], [1., -1.], [1., -1.], [0., 0.], [0., 0.]]
    assert result.funding.tolist() == [0., 0., 300., 0., 0.]
    assert result.fees.tolist() == pytest.approx([0., 200. * fee, 0., 200. * fee, 0.])
    assert result.equity.iloc[-1] == -70. - 400. * fee
    assert result.full_report()["final_equity"] == result.equity.iloc[-1]
    if runtime == "rust_targets":
        metrics = result.metadata["native_target_execution"]
        assert metrics["native_metric_final_equity"] == result.equity.iloc[-1]
        assert metrics["native_metric_total_fee"] == pytest.approx(400. * fee)
        assert metrics["native_metric_total_funding"] == 300.
    assert result.returns.iloc[-2:].isna().all()
    assert result.metadata["package_rejection_report"]["timestamp"].tolist() == [INDEX[2]]
    np.testing.assert_allclose(result.metadata["package_pnl_report"]["pnl_residual"], 0., atol=1e-12)


@pytest.mark.parametrize("runtime", ("native_event", "native_vectorized"))
@pytest.mark.parametrize("family", ("basis", "calendar", "funding", "index"))
def test_linear_package_defers_entire_rebalance_with_a_missing_leg(runtime, family):
    legs = (ArbitrageLeg("A", -1., role="perp", funding_enabled=True),
            ArbitrageLeg("B", 1., role="quarterly"))
    common = {
        "arb_id": "sparse-package",
        "hedge_policy": HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL),
        "sizing_policy": SizingPolicy(SizingPolicyKind.TARGET_BASE_QTY, base_qty=2.),
    }
    if family == "basis":
        spec = BasisArbitrageSpec(legs=legs, **common)
    elif family == "calendar":
        legs = (replace(legs[0], role="near", expiry="2026-03-27", funding_enabled=False),
                replace(legs[1], role="far", expiry="2026-06-26"))
        spec = CalendarSpreadSpec(legs=legs, **common)
    elif family == "funding":
        spec = FundingArbitrageSpec(legs=legs, **common)
    else:
        legs += (ArbitrageLeg("C", 1.),)
        common["hedge_policy"] = HedgePolicy(HedgePolicyKind.NOTIONAL_NEUTRAL)
        common["sizing_policy"] = SizingPolicy(SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=640.)
        spec = IndexBasketArbSpec(legs=legs, **common)
    sparse = frame([100., 120., 120., 120.], INDEX[[0, 2, 3, 4]])
    for b in (sparse, sparse.reindex(INDEX)):
        data = {leg.symbol: b if leg.symbol == "B" else frame(100.) for leg in legs}
        endpoint = QuantBTEndpoint.arbitrage(spec.arb_type.value, spec, backend=runtime,
                                            initial_capital=5000., fee_rate=.001, slippage_bps=0.,
                                            use_funding=False)
        result = endpoint.simulate(data=data, datetime_index=INDEX,
                                   signal=pd.Series([0., 1., 1., 0., 0.], index=INDEX))
        assert not result.positions.iloc[1].any()
        assert result.positions.iloc[2].tolist() == [-2., *([2.] * (len(legs) - 1))]
        assert not result.positions.iloc[-1].any()
        assert result.closes["Close_B"].iloc[1] == 100.
        fee = .64 if len(legs) == 3 else .44
        assert result.fees.tolist() == pytest.approx([0., 0., fee, fee, 0.])
        assert result.equity.iloc[-1] == pytest.approx(5000. - 2. * fee)
        assert result.metadata["package_rejection_report"]["failed_legs"].tolist() == ["B"]
        np.testing.assert_allclose(result.metadata["package_pnl_report"]["pnl_residual"], 0., atol=1e-10)
