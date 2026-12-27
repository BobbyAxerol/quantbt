from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint, QuantBTPreparedContext


def _close_market(index, values):
    return pd.DataFrame({field: values for field in ("open", "high", "low", "close")}, index=index)


def _close_portfolio(data, positions, route, *, datetime_index=None, **overrides):
    config = dict(initial_capital=1000., alloc_per_trade=100., fee_rate=0., use_funding=False,
                  hedge_type="signal_notional")
    config.update(overrides)
    backend = {"legacy": "legacy_portfolio", "vectorized": "native_vectorized"}.get(route, "native_portfolio")
    endpoint = QuantBTEndpoint.portfolio(backend=backend, **config)
    if route == "prepared":
        return endpoint.prepare_service_context(data=data, datetime_index=datetime_index).backtest(positions=positions)
    if route == "vectorized":
        with pytest.warns(RuntimeWarning, match="sequential symbol-order admission"):
            return endpoint.backtest(data=data, datetime_index=datetime_index, positions=positions)
    return endpoint.backtest(data=data, datetime_index=datetime_index, positions=positions)


def test_phase16_prepared_single_signal_context_matches_normal_endpoint_and_updates_latest_result():
    idx = pd.date_range("2024-01-01", periods=80, freq="1h", tz="UTC")
    close = pd.Series(100.0 + np.sin(np.linspace(0.0, 12.0, len(idx))).cumsum() * 0.05, index=idx)
    data = pd.DataFrame(
        {
            "open": close,
            "high": close * 1.002,
            "low": close * 0.998,
            "close": close,
            "volume": 1_000.0,
        },
        index=idx,
    )
    signal = pd.Series(np.sign(np.sin(np.linspace(0.0, 8.0, len(idx)))), index=idx)

    normal_endpoint = QuantBTEndpoint.signal_notional(
        initial_capital=20_000.0,
        leverage=3.0,
        alloc_per_trade=5_000.0,
        fee_rate=0.0002,
        use_funding=False,
        slippage=0.0001,
        use_pyramiding=True,
    )
    normal = normal_endpoint.backtest(data=data, signal=signal, symbols=["BTC"])

    prepared_endpoint = QuantBTEndpoint.signal_notional(
        initial_capital=20_000.0,
        leverage=3.0,
        alloc_per_trade=5_000.0,
        fee_rate=0.0002,
        use_funding=False,
        slippage=0.0001,
        use_pyramiding=True,
    )
    context = prepared_endpoint.prepare_service_context(data=data, symbols=["BTC"])
    prepared = context.backtest(signal=signal)

    assert isinstance(context, QuantBTPreparedContext)
    assert prepared_endpoint.result is prepared
    assert prepared.metadata["prepared_service_context"]["runs"] == 1
    np.testing.assert_allclose(prepared.equity.to_numpy(), normal.equity.to_numpy(), rtol=0.0, atol=1e-10)
    np.testing.assert_allclose(prepared.positions.to_numpy(), normal.positions.to_numpy(), rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(prepared.fees.to_numpy(), normal.fees.to_numpy(), rtol=0.0, atol=1e-12)


def test_phase16_prepared_portfolio_context_matches_normal_endpoint_core_accounting():
    idx = pd.date_range("2024-01-01", periods=90, freq="1h", tz="UTC")
    symbols = ["BTC", "ETH", "SOL"]
    data = {}
    positions = {}
    for j, symbol in enumerate(symbols):
        close = pd.Series(100.0 + j * 20.0 + np.sin(np.linspace(0.0, 10.0, len(idx)) + j), index=idx)
        data[symbol] = pd.DataFrame(
            {
                "open": close,
                "high": close * 1.002,
                "low": close * 0.998,
                "close": close,
                "volume": 1_000.0,
            },
            index=idx,
        )
        positions[symbol] = np.sign(np.sin(np.linspace(0.0, 6.0, len(idx)) + j))
    positions_df = pd.DataFrame(positions, index=idx)

    kwargs = dict(
        portfolio_mode="market_neutral",
        backend="native_portfolio",
        hedge_type="signal_notional",
        initial_capital=100_000.0,
        leverage=4.0,
        alloc_per_trade={symbol: 5_000.0 for symbol in symbols},
        fee=0.0004,
        use_funding=False,
        report_level="minimal",
    )
    normal_endpoint = QuantBTEndpoint.portfolio(**kwargs)
    normal = normal_endpoint.backtest(data=data, positions=positions_df, symbols=symbols)

    prepared_endpoint = QuantBTEndpoint.portfolio(**kwargs)
    context = prepared_endpoint.prepare_service_context(data=data, symbols=symbols)
    prepared = context.backtest(positions=positions_df)

    assert prepared.metadata["prepared_service_context"]["runs"] == 1
    np.testing.assert_allclose(prepared.equity.to_numpy(), normal.equity.to_numpy(), rtol=0.0, atol=1e-10)
    np.testing.assert_allclose(prepared.returns.to_numpy(), normal.returns.to_numpy(), rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(prepared.positions.to_numpy(), normal.positions.to_numpy(), rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(prepared.fees.to_numpy(), normal.fees.to_numpy(), rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(prepared.margin.to_numpy(), normal.margin.to_numpy(), rtol=0.0, atol=1e-10)


def _directional_portfolio_market():
    index = pd.date_range("2024-01-01", periods=4, freq="h", tz="UTC")
    data = {
        symbol: pd.DataFrame({field: [100., 100., price, price] for field in ("close", "high", "low")}, index=index)
        for symbol, price in (("B", 90.), ("A", 110.))
    }
    positions = pd.DataFrame({"B": [0., 1., 0., 0.], "A": [0., 1., 0., 0.]}, index=index)
    return data, positions


@pytest.mark.parametrize("representation", ("frame", "mapping"))
@pytest.mark.parametrize("configured,requested,order,expected_nav", (
    (None, None, ["A", "B"], 1010.),
    (["B", "A"], None, ["B", "A"], 990.),
    (["B", "A"], ["A", "B"], ["A", "B"], 1010.),
))
def test_portfolio_directional_tie_obeys_same_universe_direct_and_prepared(
    representation, configured, requested, order, expected_nav,
):
    data, positions = _directional_portfolio_market()
    if representation == "mapping":
        positions = {symbol: positions[symbol] for symbol in reversed(positions.columns)}
    endpoint = QuantBTEndpoint.portfolio(
        portfolio_mode="directional", initial_capital=1000., alloc_per_trade=100.,
        fee_rate=0., use_funding=False, symbols=configured,
    )
    direct = endpoint.backtest(data=data, positions=positions, symbols=requested)
    prepared = endpoint.prepare_service_context(data=data, symbols=requested).backtest(positions=positions)
    for result in (direct, prepared):
        assert list(result.symbols) == order
        assert result.positions.iloc[1].to_dict() == {f"Position_{order[0]}": 1., f"Position_{order[1]}": 0.}
        assert result.equity.iloc[-1] == expected_nav
    pd.testing.assert_frame_equal(direct.metadata["accepted_units_report"], prepared.metadata["accepted_units_report"])
    pd.testing.assert_series_equal(direct.equity, prepared.equity)


@pytest.mark.parametrize("representation,columns,message", (
    ("frame", ["A", "B", "UNDECLARED"], "same keys"),
    ("mapping", ["A", "B", "UNDECLARED"], "same keys"),
    ("frame", ["A"], "same keys"),
    ("mapping", ["A"], "same keys"),
    ("frame", ["A", "B", "A"], "unique symbol IDs"),
    ("frame", [1, "1"], "unique symbol IDs"),
    ("mapping", [1, "1"], "unique symbol IDs"),
))
def test_portfolio_universe_rejects_extra_missing_and_duplicate_target_symbols(representation, columns, message):
    data, original = _directional_portfolio_market()
    data["UNDECLARED"] = data["A"]
    positions = pd.DataFrame(0., columns=columns, index=original.index)
    if representation == "mapping":
        positions = {symbol: positions[symbol] for symbol in columns}
    endpoint = QuantBTEndpoint.portfolio(use_funding=False, symbols=["A", "B"])
    with pytest.raises(ValueError, match=message):
        endpoint.backtest(data=data, positions=positions)
    context = endpoint.prepare_service_context(data=data)
    with pytest.raises(ValueError, match=message):
        context.backtest(positions=positions)
    valid = context.backtest(positions=original)
    assert list(valid.symbols) == ["A", "B"]


def test_direct_portfolio_can_infer_position_universe_from_superset_of_markets():
    data, positions = _directional_portfolio_market()
    endpoint = QuantBTEndpoint.portfolio(use_funding=False)
    assert list(endpoint.backtest(data=data, positions=positions[["A"]]).symbols) == ["A"]
    prepared = endpoint.prepare_service_context(data=data, symbols=["A"])
    assert list(prepared.backtest(positions=positions[["A"]]).symbols) == ["A"]
    with pytest.raises(ValueError, match="unique symbol IDs"):
        endpoint.prepare_service_context(data=data, symbols=["A", "A"])
    with pytest.raises(ValueError, match="unique symbol IDs"):
        endpoint.backtest(data=data, positions=positions[["A"]], symbols=["A", "A"])


def test_phase16_prepared_context_rejects_unsupported_legacy_pct_equity():
    idx = pd.date_range("2024-01-01", periods=5, freq="1h", tz="UTC")
    data = pd.DataFrame({"close": 100.0}, index=idx)
    endpoint = QuantBTEndpoint.pct_equity(initial_capital=20_000.0)

    with pytest.raises(NotImplementedError, match="prepared service context"):
        endpoint.prepare_service_context(data=data)


@pytest.mark.parametrize("route", ("direct", "prepared", "legacy", "vectorized"))
@pytest.mark.parametrize("explicit_nan", (False, True))
@pytest.mark.parametrize("signal,at_gap,ending_nav", (
    ([0., 0., 1., 0.], 0., 1000.),
    ([0., 1., 0., 0.], 1., 1020.),
))
def test_portfolio_market_gap_blocks_entry_and_exit(route, explicit_nan, signal, at_gap, ending_nav):
    index = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC")
    prices = _close_market(index, [100., 100., 120., 120.])
    if explicit_nan:
        prices.loc[index[2]] = np.nan
    else:
        prices = prices.drop(index[2])
    positions = pd.DataFrame({"A": 0., "B": signal}, index=index)
    result = _close_portfolio({"A": _close_market(index, 100.), "B": prices}, positions, route)
    turnover = result.diagnostics["turnover"] if route == "vectorized" else result.metadata["turnover_series"]
    assert result.positions["Position_B"].iloc[2] == at_gap
    assert turnover.iloc[2] == 0.
    assert result.equity.iloc[-1] == ending_nav


@pytest.mark.parametrize("route,sizing,signal", (
    ("direct", "signal_notional", 1.),
    ("prepared", "target_weight", 4.),
    ("legacy", "signal_notional", 1.),
    ("vectorized", "notional", 1.),
))
@pytest.mark.parametrize("observed_breach", (False, True))
def test_portfolio_market_gap_cannot_replay_an_old_liquidation_range(route, sizing, signal, observed_breach):
    index = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC")
    b = _close_market(index, 100.)
    b.loc[index[1], "low"] = 70.
    if observed_breach:
        b.loc[index[2], "low"] = 70.
    else:
        b = b.drop(index[2])
    positions = pd.DataFrame({"A": 0., "B": [0., signal, signal, 0.]}, index=index)
    result = _close_portfolio(
        {"A": _close_market(index, 100.), "B": b}, positions, route,
        hedge_type=sizing, initial_capital=200., alloc_per_trade=800., leverage=10., maintenance_ratio=.1,
    )
    assert result.positions["Position_B"].iloc[1] == 8.
    assert bool(result.liquidated) is observed_breach
    assert result.equity.iloc[-1] == (0. if observed_breach else 200.)


def test_portfolio_can_value_off_grid_observation_without_executing_at_it():
    index = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC")
    observed = index[:2].append(pd.DatetimeIndex([index[2] - pd.Timedelta(minutes=30), index[3]]))
    data = {"A": _close_market(index, 100.), "B": _close_market(observed, [100., 100., 104., 110.])}
    positions = pd.DataFrame({"A": 0., "B": [0., 1., 0., 0.]}, index=index)
    result = _close_portfolio(data, positions, "prepared", datetime_index=index)
    assert result.equity.index.equals(index)
    np.testing.assert_allclose(result.positions["Position_B"], [0., 1., 1., 0.])
    np.testing.assert_allclose(result.equity, [1000., 1000., 1004., 1010.])


@pytest.mark.parametrize("route", ("direct", "prepared", "legacy"))
def test_portfolio_unit_anchors_at_first_eligible_mark(route):
    index = pd.date_range("2026-01-01", periods=5, freq="h", tz="UTC")
    observed = pd.DatetimeIndex([index[0] - pd.Timedelta(minutes=30), *index[2:]])
    data = {"A": _close_market(index, 100.), "B": _close_market(observed, [80., 100., 110., 110.])}
    targets = pd.DataFrame({"A": 0., "B": [1., 1., 1., 1., 0.]}, index=index)
    result = _close_portfolio(
        data, targets, route, datetime_index=index, hedge_type="unit", contract_size={"A": 1., "B": 2.}
    )
    assert result.equity.index.equals(index)
    np.testing.assert_allclose(result.positions["Position_B"], [0., 0., .5, .5, 0.])
    np.testing.assert_allclose(result.equity, [1000., 1000., 1000., 1010., 1010.])
    assert result.closes["Close_B"].iloc[0] == 80.


@pytest.mark.parametrize("route", ("direct", "prepared"))
@pytest.mark.parametrize("reverse", (False, True))
def test_portfolio_inferred_calendar_preserves_independent_mark(route, reverse):
    index = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC")
    extra = index[1] + pd.Timedelta(minutes=30)
    observed = pd.DatetimeIndex([index[0], index[1], extra, index[3]])
    data = {"A": _close_market(index, 100.), "B": _close_market(observed, [100., 100., 104., 110.])}
    targets = pd.DataFrame({"A": 0., "B": [0., 1., 0., 0.]}, index=index)
    if reverse:
        data = {"B": data["B"], "A": data["A"]}
        targets = targets[["B", "A"]]
    result = _close_portfolio(data, targets, route)
    assert result.equity.index.equals(index.insert(2, extra))
    np.testing.assert_allclose(result.positions["Position_B"], [0., 1., 1., 1., 0.])
    np.testing.assert_allclose(result.equity, [1000., 1000., 1004., 1004., 1010.])
    np.testing.assert_allclose(result.metadata["turnover_series"], [0., 100., 0., 0., 110.])


@pytest.mark.parametrize("route", ("direct", "prepared"))
@pytest.mark.parametrize("reverse", (False, True))
@pytest.mark.parametrize("first", (80., 125.))
def test_portfolio_unit_uses_first_mark_on_inferred_calendar(route, reverse, first):
    index = pd.date_range("2026-01-01", periods=5, freq="h", tz="UTC")
    start = index[0] - pd.Timedelta(minutes=30)
    observed = pd.DatetimeIndex([start, *index[2:]])
    data = {"A": _close_market(index, 100.), "B": _close_market(observed, [first, 100., 110., 110.])}
    targets = pd.DataFrame({"A": 0., "B": [1., 1., 1., 1., 0.]}, index=index)
    if reverse:
        data = {"B": data["B"], "A": data["A"]}
        targets = targets[["B", "A"]]
    result = _close_portfolio(data, targets, route, hedge_type="unit", contract_size={"A": 1., "B": 2.})
    assert result.equity.index.equals(index.insert(0, start))
    lots = 100 / (2 * first)
    end = 1000 + lots * 2 * (110 - 100)
    np.testing.assert_allclose(result.positions["Position_B"], [0., 0., 0., lots, lots, 0.])
    np.testing.assert_allclose(result.equity, [1000., 1000., 1000., 1000., end, end])
    np.testing.assert_allclose(result.metadata["turnover_series"], [0., 0., 0., lots * 200, 0., lots * 220])


@pytest.mark.parametrize("representation", ("frame", "mapping"))
def test_portfolio_nan_target_is_flat_on_direct_and_prepared_routes(representation):
    index = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC")
    a = _close_market(index, [100., 100., 110., 120.])
    data = {"A": a, "B": _close_market(index, 100.)}
    positions = pd.DataFrame({"A": [0., 1., 0., 0.], "B": [0., 0., np.nan, 0.]}, index=index)
    source = positions if representation == "frame" else {name: positions[name] for name in positions}
    direct = _close_portfolio(data, source, "direct", hedge_type="target_units")
    prepared = _close_portfolio(data, source, "prepared", hedge_type="target_units")
    np.testing.assert_allclose(direct.positions["Position_A"], [0., 1., 0., 0.])
    assert direct.equity.iloc[-1] == 1010.
    pd.testing.assert_frame_equal(prepared.positions, direct.positions)
    pd.testing.assert_series_equal(prepared.equity, direct.equity)
    assert pd.isna(positions.loc[index[2], "B"])


@pytest.mark.parametrize("route", ("direct", "prepared", "legacy"))
def test_portfolio_rejects_infinite_targets(route):
    index = pd.date_range("2026-01-01", periods=3, freq="h", tz="UTC")
    targets = pd.DataFrame({"A": [0., np.inf, 0.]}, index=index)
    with pytest.raises(ValueError, match="positions must be finite"):
        _close_portfolio({"A": _close_market(index, 100.)}, targets, route)


@pytest.mark.parametrize("route,sizing,signal", (
    ("direct", "signal_notional", 1.),
    ("prepared", "signal_notional", 1.),
    ("direct", "target_weight", .1),
    ("legacy", "signal_notional", 1.),
))
def test_market_neutral_rejects_one_sided_open_after_quantization(route, sizing, signal):
    index = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC")
    markets = {symbol: _close_market(index, [100., 100., 110., 110.]) for symbol in ("A", "B")}
    targets = pd.DataFrame({"A": [0., signal, 0., 0.], "B": [0., -signal, 0., 0.]}, index=index)
    config = dict(hedge_type=sizing, portfolio_mode="market_neutral", fee_rate=.001)
    clipped = _close_portfolio(markets, targets, route, qty_step={"A": 1., "B": 2.}, **config)
    assert clipped.metadata["target_units_report"].iloc[1].to_dict() == {"A": 1., "B": 0.}
    np.testing.assert_allclose(clipped.positions, 0.)
    np.testing.assert_allclose(clipped.fees, 0.)
    np.testing.assert_allclose(clipped.metadata["turnover_series"], 0.)
    np.testing.assert_allclose(clipped.equity, 1000.)
    admitted = _close_portfolio(markets, targets, route, qty_step=1., **config)
    assert admitted.positions.iloc[1].to_dict() == {"Position_A": 1., "Position_B": -1.}


def test_market_neutral_allows_pure_reductions_with_residual_lot_exposure():
    index = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC")
    markets = {symbol: _close_market(index, 100.) for symbol in ("A", "B")}
    targets = pd.DataFrame({"A": [0., 2., 1., 0.], "B": [0., -2., -1., 0.]}, index=index)
    result = _close_portfolio(markets, targets, "direct", portfolio_mode="market_neutral",
                              qty_step={"A": 1., "B": 2.})
    assert result.positions.iloc[2].to_dict() == {"Position_A": 1., "Position_B": 0.}
    assert result.metadata["turnover_series"].iloc[2] == 300.


def test_portfolio_prepared_backend_rejects_same_length_and_endpoints_with_wrong_interior():
    from quantbt.backends.native_portfolio import NativePortfolioBackend, NativePortfolioConfig
    from quantbt.core.schema import AccountConfig

    index = pd.date_range("2026-01-01", periods=5, freq="h", tz="UTC")
    first, second = index.delete(2), index.delete(1)
    closes = {"A": pd.Series([100., 130., 105., 110., 110.], index=index)}
    backend = NativePortfolioBackend(NativePortfolioConfig(AccountConfig(initial_capital=1000.), use_funding=False))
    prepared = backend.prepare_market_arrays(first, closes)
    positions = {"A": pd.Series([0., 1., 0., 0.], index=second)}
    with pytest.raises(ValueError, match="do not match datetime_index"):
        backend.run_signals(positions, closes, second, market_arrays=prepared, hedge_type="target_units")
    correct = backend.prepare_market_arrays(second, closes)
    result = backend.run_signals(positions, None, second, market_arrays=correct, hedge_type="target_units")
    assert result.metadata["turnover_series"].iloc[1] == 105.
    assert result.equity.iloc[-1] == 1005.


@pytest.mark.parametrize("changed,expected_error", (
    ("closes", "closes"),
    ("observation", "portfolio_tradable"),
    ("highs", "highs"),
    ("lows", "lows"),
    ("funding_rate", "funding"),
))
def test_portfolio_prepared_backend_rejects_different_supplied_inputs_on_same_calendar(changed, expected_error):
    from quantbt.backends.native_portfolio import NativePortfolioBackend, NativePortfolioConfig
    from quantbt.core.schema import AccountConfig

    index = pd.date_range("2026-01-01T06:00Z", periods=4, freq="h")
    backend = NativePortfolioBackend(NativePortfolioConfig(AccountConfig(initial_capital=1000.)))
    signal = {"A": pd.Series([0., 1., 0., 0.], index=index)}
    close = {"A": pd.Series(100., index=index)}
    args = dict(closes=close, highs=close, lows=close, funding_rate=.02)
    state = backend.prepare_market_arrays(index, **args)
    normal = backend.run_signals(signal, datetime_index=index, hedge_type="target_units", market_arrays=state, **args)
    snapshot = backend.run_signals(signal, None, index, hedge_type="target_units", market_arrays=state)
    pd.testing.assert_series_equal(snapshot.equity, normal.equity)
    assert snapshot.equity.iloc[-1] == 998.
    if changed == "funding_rate":
        args[changed] = .01
    elif changed == "observation":
        args["closes"] = {"A": close["A"].drop(index[2])}
    else:
        quote = close["A"].copy()
        quote.iloc[1] = 95. if changed == "lows" else 105.
        args[changed] = {"A": quote}
    with pytest.raises(ValueError, match=f"do not match supplied {expected_error}"):
        backend.run_signals(signal, datetime_index=index, hedge_type="target_units", market_arrays=state, **args)


def test_portfolio_wfo_cache_keys_use_full_window_calendar():
    from types import SimpleNamespace

    from quantbt.endpoint import _WalkForwardEndpointScorer

    index = pd.date_range("2026-01-01", periods=5, freq="h", tz="UTC")
    first, second = index.delete(2), index.delete(1)
    market = {"A": _close_market(index, [100., 130., 105., 110., 110.])}
    endpoint = QuantBTEndpoint.portfolio(
        initial_capital=1000., hedge_type="target_units", use_funding=False, fee_rate=0.,
    )
    scorer = _WalkForwardEndpointScorer(endpoint.config, "portfolio", market_data=market)
    try:
        nav = []
        for calendar in (first, second, first):
            signals = pd.DataFrame({"A": [0., 1., 0., 0.]}, index=calendar)
            result = scorer._score_portfolio_prepared(signals, calendar, trading_days=365)
            nav.append(result.final_equity)
        assert nav == [980., 1005., 980.]
        assert scorer.prepared_cache_metadata()["market_cache_misses"] == 2
        assert scorer.prepared_cache_metadata()["market_cache_hits"] == 1
        corrected = {"A": _close_market(index, [100., 130., 102., 110., 110.])}
        scorer.bind_walkforward_context(SimpleNamespace(data=corrected, datetime_index=index, signature="rebound"))
        signals = pd.DataFrame({"A": [0., 1., 0., 0.]}, index=second)
        result = scorer._score_portfolio_prepared(signals, second, trading_days=365)
        assert result.final_equity == 1008.
        assert scorer.prepared_cache_metadata()["market_cache_misses"] == 3
    finally:
        scorer.release_prepared_state()


def test_nautilus_portfolio_retains_the_declared_calendar_for_flat_targets():
    index = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC")
    calendar = index[1:3]
    symbol = "BTCUSDT-PERP.BINANCE"
    endpoint = QuantBTEndpoint.portfolio(backend="nautilus", use_funding=False)
    result = endpoint.backtest(
        data={symbol: _close_market(index, 100.)},
        positions=pd.DataFrame({symbol: 0.}, index=calendar),
        datetime_index=calendar,
    )
    assert result.metadata["orders_count"] == 0
    assert result.equity.index.equals(calendar)


def _portfolio_scalar_score(endpoint, data, positions):
    from quantbt.endpoint import _WalkForwardEndpointScorer

    scorer = _WalkForwardEndpointScorer(endpoint.config, "portfolio", market_data=data)
    try:
        return scorer._score_portfolio_prepared(positions, positions.index, trading_days=365)
    finally:
        scorer.release_prepared_state()


@pytest.mark.parametrize(("multiplier_config", "effective_multiplier"), (
    ({}, 1.0),
    ({"contract_size": None}, 100.0),
    ({"contract_size": 10.0}, 10.0),
    ({"contract_size": {"A": 10.0}}, 10.0),
))
def test_portfolio_multiplier_is_resolved_identically_for_direct_prepared_and_wfo(multiplier_config, effective_multiplier):
    index = pd.date_range("2026-01-01T06:00Z", periods=5, freq="h")
    data = {"A": _close_market(index, [100., 100., 101., 101., 101.])}
    positions = pd.DataFrame({"A": [0., 1., 0., 0., 0.]}, index=index)
    endpoint = QuantBTEndpoint.portfolio(
        asset_type="stock", initial_capital=20_000., fee_rate=0., use_funding=False,
        hedge_type="target_units", **multiplier_config,
    )
    for result in (
        endpoint.backtest(data=data, positions=positions),
        endpoint.prepare_service_context(data=data).backtest(positions=positions),
    ):
        assert result.metadata["contract_size"]["A"] == effective_multiplier
        assert result.equity.iloc[-1] == 20_000. + effective_multiplier
    assert _portfolio_scalar_score(endpoint, data, positions).final_equity == 20_000. + effective_multiplier


@pytest.mark.parametrize(("funding_config", "expected_cost"), (
    ({"use_funding": True}, 0.0),
    ({"use_funding": True, "funding_rate": None}, 0.01),
    ({"use_funding": True, "funding_rate": 0.0}, 0.0),
    ({"use_funding": True, "funding_rate": 0.0002}, 0.02),
    ({"use_funding": True, "funding_rate": {"A": 0.0002}}, 0.02),
    ({"use_funding": False, "funding_rate": None}, 0.0),
))
def test_portfolio_funding_default_and_override_match_prepared_and_wfo(funding_config, expected_cost):
    index = pd.date_range("2026-01-01T06:00Z", periods=5, freq="h")
    data = {"A": _close_market(index, 100.)}
    positions = pd.DataFrame({"A": [0., 1., 0., 0., 0.]}, index=index)
    endpoint = QuantBTEndpoint.portfolio(initial_capital=1000., fee_rate=0., hedge_type="target_units", **funding_config)
    for result in (
        endpoint.backtest(data=data, positions=positions),
        endpoint.prepare_service_context(data=data).backtest(positions=positions),
    ):
        np.testing.assert_array_equal(result.funding, [0., 0., expected_cost, 0., 0.])
        assert result.metadata["funding_rates_report"].iloc[2]["A"] == expected_cost / 100.0
        assert result.equity.iloc[-1] == 1000. - expected_cost
    assert _portfolio_scalar_score(endpoint, data, positions).final_equity == 1000. - expected_cost


@pytest.mark.parametrize("freq", ("h", "D"))
@pytest.mark.parametrize(("prices", "nav", "terminating_return"), (
    ([100., 100., 60., 50., 50.], [200., 200., -120., -200., -200.], -1.6),
    ([100., 100., 75., 80., 80.], [200., 200., 0., 40., 40.], -1.0),
))
def test_portfolio_returns_stop_at_capital_exhaustion_while_ledger_continues(freq, prices, nav, terminating_return):
    from quantbt.metrics.performance import avg_win_loss, cagr, hitrate
    from quantbt.optimization.meta_selection.observer import ResultMetricAdapter, canonical_metric_contract, economics_identity
    from quantbt.optimization.meta_selection.records import OutcomeStatus

    index = pd.date_range("2026-01-01", periods=5, freq=freq, tz="UTC")
    data = {"A": _close_market(index, prices)}
    positions = pd.DataFrame({"A": [0., 1., 1., 1., 0.]}, index=index)
    config = dict(initial_capital=200., alloc_per_trade=800., leverage=10., maintenance_ratio=0.,
                  use_funding=False, fee_rate=0., hedge_type="signal_notional")
    for route in ("direct", "prepared", "legacy"):
        result = _close_portfolio(data, positions, route, **config)
        np.testing.assert_array_equal(result.equity, nav)
        np.testing.assert_array_equal(result.positions["Position_A"], [0., 8., 8., 8., 0.])
        np.testing.assert_array_equal(result.returns, [0., 0., terminating_return, np.nan, np.nan])
        if freq == "D":
            np.testing.assert_array_equal(result.daily_returns, [0., terminating_return])
        exposure = result.metadata["exposure_report"]
        assert exposure["gross_notional"].iloc[2] == 8. * prices[2]
        assert np.isnan(exposure["gross_leverage"].iloc[2])
        assert np.isnan(exposure["net_exposure_pct"].iloc[2])
        if nav[3] > 0:
            assert exposure["gross_leverage"].iloc[3] == 8. * prices[3] / nav[3]
        assert avg_win_loss(result) == (0., 100. * terminating_return)
        assert hitrate(result) == (0., 0.)
        report = result.full_report()
        assert report["metric_population"]["avg_win_pct"]["sample_count"] == 0
        assert report["metric_population"]["avg_loss_pct"]["sample_count"] == 1
        assert report["avg_loss_pct"] == 100. * terminating_return
        assert report["final_equity"] == nav[-1]
        expected_cagr = terminating_return if freq == "h" else -1.
        assert report["cagr_pct"] == 100. * expected_cagr
        assert cagr(result) == expected_cagr

    endpoint = QuantBTEndpoint.portfolio(**config)
    scalar = _portfolio_scalar_score(endpoint, data, positions)
    assert scalar.final_equity == nav[-1]
    assert scalar.full_report()["avg_win_pct"] == 0.
    assert scalar.full_report()["avg_loss_pct"] == 100. * terminating_return
    assert scalar.full_report()["long_hitrate_pct"] == 0.
    assert scalar.full_report()["cagr_pct"] == 100. * expected_cagr
    result = endpoint.backtest(data=data, positions=positions)
    observed = ResultMetricAdapter(canonical_metric_contract()).observe(
        result, expected_index=index, economics_id=economics_identity(endpoint.config, symbols=["A"]),
        input_signature="0" * 64,
    )
    assert observed.status == OutcomeStatus.CENSORED
    assert observed.sample_count == (3 if freq == "h" else 2)


@pytest.mark.parametrize("route", ("direct", "prepared", "legacy", "vectorized"))
@pytest.mark.parametrize("hedge_type", ("signal_notional", "signal"))
def test_portfolio_signal_notional_locks_on_first_executable_close(route, hedge_type):
    index = pd.date_range("2026-01-01", periods=6, freq="h", tz="UTC")
    data = {"A": _close_market(index, 100.),
            "B": _close_market(index, [100., 100., 110., 120., 125., 126.]).drop(index[2])}
    positions = pd.DataFrame({"A": 0., "B": [0., 0., 1., 1., 1., 0.]}, index=index)
    result = _close_portfolio(data, positions, route, hedge_type=hedge_type)
    units = 100. / 120.
    turnover = result.diagnostics["turnover"] if route == "vectorized" else result.metadata["turnover_series"]
    np.testing.assert_allclose(result.positions["Position_B"], [0., 0., 0., units, units, 0.])
    np.testing.assert_array_equal(turnover.iloc[2:5], [0., 100., 0.])
    assert result.equity.iloc[-1] == pytest.approx(1005.)

    if route in ("direct", "prepared"):
        literal = _close_portfolio(data, positions, route, hedge_type="target_units")
        np.testing.assert_array_equal(literal.positions["Position_B"], [0., 0., 0., 1., 1., 0.])
        assert literal.metadata["turnover_series"].iloc[3] == 120.


@pytest.mark.parametrize("missing", (False, True))
@pytest.mark.parametrize("reverse", (False, True))
def test_nautilus_portfolio_orders_wait_for_own_observed_close(missing, reverse):
    pytest.importorskip("nautilus_trader")
    from quantbt.adapters.nautilus import NautilusBackendConfig

    index = pd.date_range("2026-01-01T06:00Z", periods=5, freq="h")
    btc, eth = "BTCUSDT-PERP.BINANCE", "ETHUSDT-PERP.BINANCE"
    data = {btc: _close_market(index, 100.), eth: _close_market(index, [100., 100., 120., 125., 125.])}
    if missing:
        data[eth] = data[eth].drop(index[2])
    else:
        data[btc] = data[btc].drop(index[3])
    symbols = [eth, btc] if reverse else [btc, eth]
    positions = pd.DataFrame({btc: 0., eth: [0., 0., .001, .001, 0.]}, index=index)[symbols]
    endpoint = QuantBTEndpoint.portfolio(
        backend="nautilus", use_funding=False, hedge_type="target_units", initial_capital=20_000.,
        nautilus_config=NautilusBackendConfig(bypass_risk=True),
    )
    result = endpoint.backtest(data=data, positions=positions, symbols=symbols, datetime_index=index)
    assert result.equity.index.equals(index)
    assert len(result.fills) == 2
    entry, exit_fill = result.fills
    assert entry.symbol == exit_fill.symbol == eth
    assert entry.timestamp == index[3 if missing else 2]
    assert entry.qty == .001
    assert entry.price == (125. if missing else 120.)
    assert exit_fill.timestamp == index[-1] and exit_fill.price == 125.
    assert result.closes[f"Close_{eth}"].iloc[2] == (100. if missing else 120.)


@pytest.mark.parametrize("route", ("direct", "prepared", "legacy", "vectorized"))
@pytest.mark.parametrize("leading_gap", (False, True))
def test_portfolio_signal_notional_skips_the_initialization_bar(route, leading_gap):
    index = pd.date_range("2026-02-01", periods=5, freq="h", tz="UTC")
    prices = _close_market(index, [80., 100., 110., 120., 120.])
    if leading_gap:
        prices.loc[index[1]] = np.nan
    data = {"X": prices}
    positions = pd.DataFrame({"X": [1., 1., 1., 0., 0.]}, index=index)
    result = _close_portfolio(data, positions, route)
    expected = [0., 0., 100. / 110., 0., 0.] if leading_gap else [0., 1., 1., 0., 0.]
    expected_nav = 1000. + 100. / 11. if leading_gap else 1020.
    np.testing.assert_allclose(result.positions.iloc[:, 0], expected)
    assert result.equity.iloc[-1] == pytest.approx(expected_nav)
    if route == "prepared":
        endpoint = QuantBTEndpoint.portfolio(initial_capital=1000., alloc_per_trade=100., fee_rate=0.,
                                             use_funding=False, hedge_type="signal_notional")
        assert _portfolio_scalar_score(endpoint, data, positions).final_equity == pytest.approx(expected_nav)


def test_nautilus_portfolio_normalizes_calendar_and_preserves_own_bar_volume():
    pytest.importorskip("nautilus_trader")
    from quantbt.adapters.nautilus import NautilusBackendConfig

    index = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    btc, eth = "BTCUSDT-PERP.BINANCE", "ETHUSDT-PERP.BINANCE"
    data = {btc: _close_market(index, 100.).assign(volume=1000.),
            eth: _close_market(index, [100., 100., 120., 125., 130.]).assign(volume=1000.)}
    positions = pd.DataFrame({btc: 0., eth: [0., 0., 1., 1., 0.]}, index=index)
    endpoint = QuantBTEndpoint.portfolio(
        backend="nautilus", use_funding=False, hedge_type="target_units", initial_capital=20_000.,
        nautilus_config=NautilusBackendConfig(bypass_risk=True),
    )
    shuffled = index[[0, 1, 3, 2, 2, 4]]
    result = endpoint.backtest(data=data, positions=positions, symbols=[btc, eth], datetime_index=shuffled)
    assert result.equity.index.equals(index)
    assert [(fill.timestamp, fill.signed_qty, fill.price) for fill in result.fills] == [
        (index[2], 1., 120.), (index[4], -1., 130.),
    ]
    np.testing.assert_allclose(result.fees, [0., 0., .048, 0., .052])
    assert result.equity.iloc[-1] == pytest.approx(20009.90, abs=1e-9)
    assert result.metadata["nautilus_bar_volume_source"] == {btc: "observed", eth: "observed"}


def test_nautilus_portfolio_rejects_multiplier_different_from_the_matching_instrument():
    pytest.importorskip("nautilus_trader")
    index = pd.date_range("2026-02-01T06:00Z", periods=4, freq="h")
    symbol = "BTCUSDT-PERP.BINANCE"
    data = {symbol: _close_market(index, [100., 100., 101., 101.]).assign(volume=1000.)}
    positions = pd.DataFrame({symbol: [0., 1., 0., 0.]}, index=index)
    endpoint = QuantBTEndpoint.portfolio(
        backend="nautilus", use_funding=False, hedge_type="target_units", contract_size={symbol: 10.},
    )
    with pytest.raises(ValueError, match="Nautilus portfolio requires.*unit contract multipliers"):
        endpoint.backtest(data=data, positions=positions)


@pytest.mark.parametrize(("target", "step", "minimum", "fills"), [
    (1., 2., 0., []), (1., 1., 150., []), (2., 2., 150., [2., -2.]),
])
def test_nautilus_portfolio_target_admission_uses_declared_quantity_rules(target, step, minimum, fills, tmp_path):
    pytest.importorskip("nautilus_trader")
    index = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    symbol = "BTCUSDT-PERP.BINANCE"
    positions = pd.DataFrame({symbol: [0., target, target, 0., 0.]}, index=index)
    market = {symbol: _close_market(index, 100.).assign(volume=1000.)}
    result = QuantBTEndpoint.portfolio(
        backend="nautilus", sizing="target_units", use_funding=False, initial_capital=1_000.,
        qty_step=step, min_notional=minimum, fee=.02,
    ).simulate(data=market, positions=positions)
    assert [row.signed_qty for row in result.fills] == fills
    if fills:
        config = result.metadata["run_config"]
        assert config["requested_generic_fees"]["one_way_fee_rate"] == .01
        assert config["fees"]["applied_fee_source"] == "native_instrument_maker_taker"
        taker = config["fees"]["native_instruments"][symbol]["taker"]
        assert float(result.fees.sum()) == pytest.approx(400. * taker)
        assert float(result.equity.iloc[-1]) == pytest.approx(1_000. - 400. * taker)
        import json
        from quantbt import export_nautilus_report_bundle

        bundle = export_nautilus_report_bundle(result, tmp_path, "applied-fees", make_quantstats=False)
        exported = json.loads((bundle / "config.json").read_text())
        assert exported["effective_fees"]["requested_fee_rate"] == .01
        assert exported["effective_fees"]["native_instruments"] == config["fees"]["native_instruments"]
        assert exported["funding"]["use_funding"] is False


@pytest.mark.parametrize("embedded", [False, True])
def test_nautilus_portfolio_funding_fails_closed_and_disabled_run_is_labeled(embedded):
    pytest.importorskip("nautilus_trader")
    from quantbt.contracts._shared import ContractError

    index = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    symbol = "BTCUSDT-PERP.BINANCE"
    frame = _close_market(index, 100.).assign(volume=1000.)
    if embedded:
        frame = frame.assign(funding_rate=.01, funding_event_mask=index == index[2])
    positions = pd.DataFrame({symbol: [0., 1., 1., 0., 0.]}, index=index)
    options = dict(backend="nautilus", sizing="target_units", initial_capital=1_000.,
                   funding_rate=0. if embedded else .01)
    with pytest.raises(ContractError) as failure:
        QuantBTEndpoint.portfolio(use_funding=True, **options).simulate(data={symbol: frame}, positions=positions)
    assert failure.value.code == "NAUTILUS_PORTFOLIO_FUNDING_UNSUPPORTED"
    result = QuantBTEndpoint.portfolio(use_funding=False, **options).simulate(data={symbol: frame}, positions=positions)
    assert float(result.funding.sum()) == 0.
    assert result.metadata["run_config"]["funding"]["use_funding"] is False


def test_nautilus_portfolio_separates_requested_and_applied_slippage(tmp_path):
    import json

    from quantbt import export_nautilus_report_bundle

    pytest.importorskip("nautilus_trader")
    index = pd.date_range("2026-02-01T06:00Z", periods=4, freq="h")
    symbol = "BTCUSDT-PERP.BINANCE"
    data = {symbol: _close_market(index, [100., 100., 110., 110.]).assign(volume=1000.)}
    positions = pd.DataFrame({symbol: [0., 1., 1., 0.]}, index=index)

    def run(bps):
        return QuantBTEndpoint.portfolio(
            backend="nautilus", sizing="target_units", initial_capital=1000.,
            use_funding=False, report_level="full", slippage_bps=bps,
        ).simulate(data=data, positions=positions)

    baseline, requested = run(0.), run(100.)
    assert [(fill.signed_qty, fill.price) for fill in requested.fills] == [(1., 100.), (-1., 110.)]
    np.testing.assert_array_equal(requested.equity, baseline.equity)
    np.testing.assert_array_equal(requested.fees, baseline.fees)
    config = requested.metadata["run_config"]
    assert config["requested_execution"]["slippage_bps"] == 100.
    assert config["execution"]["slippage_bps"] == requested.metadata["slippage_bps"] == 0.
    assert config["execution"]["slippage_policy"] == "nautilus_matcher_prices"

    bundle = export_nautilus_report_bundle(requested, tmp_path, "slippage", make_quantstats=False)
    exported = json.loads((bundle / "config.json").read_text())["effective_execution"]
    assert exported["requested_slippage_bps"] == 100.
    assert exported["applied_external_slippage_bps"] == 0.
    assert not exported["custom_slippage_applied_to_nautilus"]
    manifest = json.loads((bundle / "run_manifest.json").read_text())
    assert manifest["effective_execution"] == exported


def test_nautilus_weight_targets_ignore_unapplied_generic_costs():
    pytest.importorskip("nautilus_trader")
    index = pd.date_range("2026-02-01T06:00Z", periods=6, freq="h")
    symbol = "BTCUSDT-PERP.BINANCE"
    data = {symbol: _close_market(index, [100., 100., 125., 110., 105., 105.]).assign(volume=1000.)}
    positions = pd.DataFrame({symbol: [0., .5, .5, .5, .5, 0.]}, index=index)

    def run(fee, bps):
        return QuantBTEndpoint.portfolio(
            backend="nautilus", sizing="target_weight", initial_capital=1000., alloc_per_trade=500.,
            leverage=1., use_funding=False, fee_rate=fee, slippage_bps=bps,
        ).simulate(data=data, positions=positions)

    result, bumped = run(0., 0.), run(.01, 100.)
    pd.testing.assert_frame_equal(result.metadata["portfolio_target_units"], bumped.metadata["portfolio_target_units"])
    pd.testing.assert_series_equal(result.equity, bumped.equity)
    assert [(fill.signed_qty, fill.price) for fill in result.fills[:2]] == [(5., 100.), (-.5, 125.)]
    assert result.metadata["portfolio_target_source"] == "native_close_targets_zero_cost_reference"
    assert result.equity.iloc[-1] == pytest.approx(1033.2675108)
