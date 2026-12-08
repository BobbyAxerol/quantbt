from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint, QuantBTPreparedContext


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
