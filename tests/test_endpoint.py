from __future__ import annotations

import re

import pandas as pd

from quantbt import (
    BasketLegSpec,
    BasketSpec,
    BracketOrderSpec,
    DcaGridSpec,
    BacktestResultV2,
    format_metrics_report,
    OrderIntent,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
    build_bracket_order_plan,
    build_dca_grid_order_plan,
)


def _bars():
    idx = pd.date_range("2024-01-01", periods=5, freq="1D", tz="UTC")
    return pd.DataFrame(
        {
            "open": [100.0, 100.0, 110.0, 120.0, 115.0],
            "high": [100.0, 101.0, 112.0, 121.0, 116.0],
            "low": [100.0, 99.0, 94.0, 113.0, 112.0],
            "close": [100.0, 100.0, 110.0, 120.0, 115.0],
            "volume": [1_000.0, 1_100.0, 1_200.0, 1_300.0, 1_400.0],
        },
        index=idx,
    )


def test_endpoint_pct_equity_uses_legacy_backtester():
    df = _bars()
    df["pos"] = [0.0, 1.0, 1.0, 0.0, 0.0]

    endpoint = QuantBTEndpoint.pct_equity(
        initial_capital=10_000.0,
        leverage=5.0,
        alloc_per_trade=0.5,
        fee=0.0004,
        use_funding=False,
    )
    result = endpoint.backtest(data=df, signal_col="pos")

    assert result.metadata["hedge_type"] == "%_equity"
    assert result.initial_capital == 10_000.0
    assert result.fills == ()
    assert result.metadata["order_report"].empty
    assert endpoint.full_report()["num_trades"] >= 2


def test_endpoint_signal_notional_vectorized_and_event_match():
    df = _bars()
    signal = pd.Series([0.0, 1.0, 1.0, 0.0, 0.0], index=df.index)
    common = dict(
        initial_capital=100_000.0,
        leverage=10.0,
        alloc_per_trade=100.0,
        fee_rate=0.0,
        use_funding=False,
    )

    vectorized = QuantBTEndpoint.signal_notional(backend="native_vectorized", **common)
    event = QuantBTEndpoint.signal_notional(backend="native_event", **common)

    r_vec = vectorized.backtest(data=df, signal=signal, symbols=["BTC"])
    r_evt = event.backtest(data=df, signal=signal, symbols=["BTC"])

    assert r_vec.fills == ()
    assert r_vec.metadata["order_report"].empty
    assert r_vec.equity.equals(r_evt.equity)
    assert len(r_evt.fills) == 2
    assert len(event.fills) == 2
    assert not event.order_report.empty
    assert r_evt.metadata["orders_report"].equals(r_evt.metadata["order_report"])


def test_endpoint_orders_simulation():
    df = _bars()
    order = OrderIntent(
        timestamp=df.index[1],
        symbol="BTC",
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        qty=10.0,
        price=99.0,
        tif=TimeInForce.GTC,
    )

    endpoint = QuantBTEndpoint.orders(initial_capital=10_000.0, leverage=10.0, use_funding=False)
    result = endpoint.simulate(data=df, orders=[order], symbols=["BTC"])

    assert result.metadata["backend"] == "native_event"
    assert len(result.fills) == 1
    assert result.fills[0].price == 99.0


def test_endpoint_orders_can_route_to_nautilus_adapter(monkeypatch):
    from quantbt.adapters.nautilus import NautilusBackendConfig
    import quantbt.adapters.nautilus as nautilus_module

    captured = {}

    class FakeNautilusBacktestEngine:
        def __init__(self, config):
            captured["config"] = config

        def run_order_packages(self, data, orders, symbols, params=None):
            captured["data"] = data
            captured["orders"] = tuple(orders)
            captured["symbols"] = list(symbols)
            captured["params"] = dict(params or {})
            idx = next(iter(data.values())).index
            equity = pd.Series(10_000.0, index=idx)
            return BacktestResultV2(
                equity=equity,
                returns=equity.pct_change().fillna(0.0),
                positions=pd.DataFrame({"Position_ETHUSDT-PERP.BINANCE": 0.0}, index=idx),
                closes=pd.DataFrame({"Close_ETHUSDT-PERP.BINANCE": data["ETHUSDT-PERP.BINANCE"]["close"]}, index=idx),
                symbols=["ETHUSDT-PERP.BINANCE"],
                initial_capital=10_000.0,
                metadata={
                    "backend": "nautilus",
                    "engine": "nautilus_package_orders",
                    "input_mode": captured["params"].get("input_mode"),
                    "order_count_input": captured["params"].get("order_count_input"),
                },
            )

    monkeypatch.setattr(nautilus_module, "NautilusBacktestEngine", FakeNautilusBacktestEngine)

    df = _bars()
    order = OrderIntent(
        timestamp=df.index[1],
        symbol="ETHUSDT-PERP.BINANCE",
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        qty=0.25,
        price=99.0,
        tif=TimeInForce.GTC,
        reduce_only=False,
        tag="entry-limit",
    )

    endpoint = QuantBTEndpoint.orders(
        backend="nautilus",
        initial_capital=10_000.0,
        use_funding=False,
        nautilus_config=NautilusBackendConfig(
            instrument_id="ETHUSDT-PERP.BINANCE",
            timeframe="1d",
            starting_balance=99_999.0,
        ),
    )
    result = endpoint.simulate(data=df, orders=[order], symbols=["ETHUSDT-PERP.BINANCE"])

    assert captured["config"].starting_balance == 10_000.0
    assert captured["config"].trade_notional == 0.0
    assert captured["config"].sizing_mode == "notional"
    assert captured["symbols"] == ["ETHUSDT-PERP.BINANCE"]
    assert captured["orders"] == (order,)
    assert list(captured["data"]["ETHUSDT-PERP.BINANCE"].columns) == ["open", "high", "low", "close", "volume"]
    assert captured["params"] == {
        "input_mode": "explicit_orders", "order_count_input": 1,
        "nautilus_funding_policy": "no_funding_postings",
    }
    assert result.metadata["input_mode"] == "explicit_orders"
    assert result.metadata["order_count_input"] == 1


def test_structured_dca_grid_compiler_uses_legacy_grid_spacing():
    df = _bars()
    spec = DcaGridSpec(
        symbol="ETHUSDT-PERP.BINANCE",
        entry_timestamp=df.index[1],
        side=OrderSide.BUY,
        base_notional=1_000.0,
        safety_notional=500.0,
        safety_order_count=2,
        step_pct=0.01,
        step_scale=2.0,
        volume_scale=1.5,
        take_profit_pct=0.01,
        stop_loss_pct=0.05,
    )

    plan = build_dca_grid_order_plan(spec, close=df["close"])

    assert plan.package_type == "dca_grid"
    assert len(plan.orders) == 5
    assert plan.orders[0].order_type is OrderType.MARKET
    assert plan.orders[1].order_type is OrderType.LIMIT
    assert plan.orders[1].price == 99.0
    assert plan.orders[2].price == 97.0
    assert plan.orders[-2].reduce_only is True
    assert plan.orders[-1].order_type is OrderType.STOP_MARKET
    assert plan.order_table["oco_group_id"].dropna().nunique() == 1


def test_structured_bracket_compiler_builds_oco_reduce_only_exits():
    df = _bars()
    spec = BracketOrderSpec(
        symbol="ETHUSDT-PERP.BINANCE",
        entry_timestamp=df.index[1],
        exit_timestamp=df.index[2],
        side=OrderSide.BUY,
        qty=0.25,
        take_profit_price=110.0,
        stop_loss_price=95.0,
    )

    plan = build_bracket_order_plan(spec)

    assert plan.package_type == "bracket_oco"
    assert [order.metadata["leg_role"] for order in plan.orders] == ["entry", "take_profit", "stop_loss"]
    assert plan.orders[1].side is OrderSide.SELL
    assert plan.orders[1].reduce_only is True
    assert plan.orders[2].trigger_price == 95.0
    assert plan.order_table["oco_group_id"].dropna().nunique() == 1


def test_endpoint_nautilus_dca_grid_routes_structured_package(monkeypatch):
    from quantbt.adapters.nautilus import NautilusBackendConfig
    import quantbt.adapters.nautilus as nautilus_module

    captured = {}

    class FakeNautilusBacktestEngine:
        def __init__(self, config):
            captured["config"] = config

        def run_order_packages(self, data, orders, symbols, params=None):
            captured["orders"] = tuple(orders)
            captured["symbols"] = list(symbols)
            captured["params"] = dict(params or {})
            idx = next(iter(data.values())).index
            return BacktestResultV2(
                equity=pd.Series(10_000.0, index=idx),
                returns=pd.Series(0.0, index=idx),
                positions=pd.DataFrame({f"Position_{symbols[0]}": 0.0}, index=idx),
                closes=pd.DataFrame({f"Close_{symbols[0]}": data[symbols[0]]["close"]}, index=idx),
                symbols=list(symbols),
                initial_capital=10_000.0,
                metadata={"backend": "nautilus", "engine": "nautilus_package_orders", **captured["params"]},
            )

    monkeypatch.setattr(nautilus_module, "NautilusBacktestEngine", FakeNautilusBacktestEngine)

    df = _bars()
    symbol = "ETHUSDT-PERP.BINANCE"
    endpoint = QuantBTEndpoint.nautilus_dca_grid(
        symbol=symbol,
        entry_timestamp=df.index[1],
        side=OrderSide.BUY,
        base_notional=1_000.0,
        safety_notional=500.0,
        safety_order_count=1,
        step_pct=0.01,
        take_profit_pct=0.02,
        stop_loss_pct=0.05,
        initial_capital=10_000.0,
        use_funding=False,
        nautilus_config=NautilusBackendConfig(instrument_id=symbol, timeframe="1d"),
    )
    result = endpoint.simulate(data=df)

    assert captured["config"].starting_balance == 10_000.0
    assert captured["symbols"] == [symbol]
    assert len(captured["orders"]) == 4
    assert captured["orders"][1].price == 99.0
    assert captured["orders"][-1].metadata["leg_role"] == "stop_loss"
    assert captured["params"]["input_mode"] == "dca_grid"
    assert captured["params"]["package_type"] == "dca_grid"
    assert result.metadata["engine"] == "nautilus_dca_grid"


def test_endpoint_nautilus_bracket_routes_structured_package(monkeypatch):
    from quantbt.adapters.nautilus import NautilusBackendConfig
    import quantbt.adapters.nautilus as nautilus_module

    captured = {}

    class FakeNautilusBacktestEngine:
        def __init__(self, config):
            captured["config"] = config

        def run_order_packages(self, data, orders, symbols, params=None):
            captured["orders"] = tuple(orders)
            captured["symbols"] = list(symbols)
            captured["params"] = dict(params or {})
            idx = next(iter(data.values())).index
            return BacktestResultV2(
                equity=pd.Series(10_000.0, index=idx),
                returns=pd.Series(0.0, index=idx),
                positions=pd.DataFrame({f"Position_{symbols[0]}": 0.0}, index=idx),
                closes=pd.DataFrame({f"Close_{symbols[0]}": data[symbols[0]]["close"]}, index=idx),
                symbols=list(symbols),
                initial_capital=10_000.0,
                metadata={"backend": "nautilus", "engine": "nautilus_package_orders", **captured["params"]},
            )

    monkeypatch.setattr(nautilus_module, "NautilusBacktestEngine", FakeNautilusBacktestEngine)

    df = _bars()
    symbol = "ETHUSDT-PERP.BINANCE"
    endpoint = QuantBTEndpoint.nautilus_bracket_orders(
        symbol=symbol,
        entry_timestamp=df.index[1],
        exit_timestamp=df.index[2],
        side=OrderSide.BUY,
        qty=0.25,
        take_profit_price=110.0,
        stop_loss_price=95.0,
        initial_capital=10_000.0,
        use_funding=False,
        nautilus_config=NautilusBackendConfig(instrument_id=symbol, timeframe="1d"),
    )
    result = endpoint.simulate(data=df)

    assert captured["symbols"] == [symbol]
    assert len(captured["orders"]) == 3
    assert captured["orders"][1].metadata["oco_group_id"] == captured["orders"][2].metadata["oco_group_id"]
    assert captured["orders"][1].reduce_only is True
    assert captured["params"]["input_mode"] == "bracket_oco"
    assert result.metadata["engine"] == "nautilus_bracket_oco"


def test_endpoint_basket_simulation():
    df = _bars()
    signal = pd.Series([0.0, 1.0, 1.0, 0.0, 0.0], index=df.index)
    basket = BasketSpec(
        basket_id="PAIR-001",
        legs=(
            BasketLegSpec(symbol="BASE", ratio=1.0),
            BasketLegSpec(symbol="HEDGE", ratio=-0.5),
        ),
        gross_notional=1_000.0,
    )
    data = {"BASE": df, "HEDGE": df.assign(close=df["close"] * 2.0)}

    endpoint = QuantBTEndpoint.basket(basket=basket, initial_capital=10_000.0, leverage=10.0, use_funding=False)
    result = endpoint.simulate(data=data, signal=signal)

    assert result.metadata["backend"] == "native_event"
    assert "basket_target_units" in result.metadata


def test_endpoint_basket_can_route_to_nautilus_package_orders(monkeypatch):
    from quantbt.adapters.nautilus import NautilusBackendConfig
    import quantbt.adapters.nautilus as nautilus_module

    captured = {}

    class FakeNautilusBacktestEngine:
        def __init__(self, config):
            captured["config"] = config

        def run_order_packages(self, data, orders, symbols, params=None, *,
                               _valuation_closes, _resolve_market_targets):
            captured["data"] = data
            captured["orders"] = tuple(orders)
            captured["symbols"] = list(symbols)
            captured["params"] = dict(params or {})
            assert _resolve_market_targets
            idx = _valuation_closes[symbols[0]].index
            return BacktestResultV2(
                equity=pd.Series(10_000.0, index=idx),
                returns=pd.Series(0.0, index=idx),
                positions=pd.DataFrame({f"Position_{symbol}": 0.0 for symbol in symbols}, index=idx),
                closes=pd.DataFrame({f"Close_{symbol}": _valuation_closes[symbol] for symbol in symbols}, index=idx),
                symbols=list(symbols),
                initial_capital=10_000.0,
                metadata={"backend": "nautilus", "engine": "nautilus_package_orders", **captured["params"]},
            )

    monkeypatch.setattr(nautilus_module, "NautilusBacktestEngine", FakeNautilusBacktestEngine)

    df = _bars()
    btc = "BTCUSDT-PERP.BINANCE"
    eth = "ETHUSDT-PERP.BINANCE"
    signal = pd.Series([0.0, 1.0, 1.0, 0.0, 0.0], index=df.index)
    data = {btc: df, eth: df.assign(close=df["close"] * 2.0)}
    basket = BasketSpec(
        basket_id="PAIR-NAUTILUS",
        legs=(BasketLegSpec(symbol=btc, ratio=1.0), BasketLegSpec(symbol=eth, ratio=-0.5)),
        gross_notional=1_000.0,
    )

    endpoint = QuantBTEndpoint.basket(
        basket=basket,
        backend="nautilus",
        initial_capital=10_000.0,
        use_funding=False,
        nautilus_config=NautilusBackendConfig(instrument_id=btc, timeframe="1d"),
    )
    result = endpoint.simulate(data=data, signal=signal)

    assert captured["config"].starting_balance == 10_000.0
    assert captured["config"].sizing_mode == "notional"
    assert captured["symbols"] == [btc, eth]
    assert len(captured["orders"]) == 4
    assert captured["orders"][0].symbol == btc
    assert captured["orders"][1].symbol == eth
    assert captured["params"]["input_mode"] == "basket_package"
    assert captured["params"]["basket_id"] == "PAIR-NAUTILUS"
    assert captured["params"]["order_count_input"] == 4
    assert "basket_target_units" in result.metadata
    assert result.metadata["engine"] == "nautilus_basket_package"


def test_endpoint_portfolio_accepts_positions_dataframe_and_data_dict():
    df = _bars()
    positions = pd.DataFrame(
        {
            "BTC": [0.0, 1.0, 1.0, 0.0, 0.0],
            "ETH": [0.0, -1.0, -1.0, 0.0, 0.0],
        },
        index=df.index,
    )
    data = {"BTC": df, "ETH": df.assign(close=df["close"] * 0.1)}

    endpoint = QuantBTEndpoint.portfolio(
        portfolio_mode="market_neutral",
        initial_capital=10_000.0,
        leverage=10.0,
        alloc_per_trade=1_000.0,
        use_funding=False,
    )
    result = endpoint.backtest(data=data, positions=positions)

    assert result.metadata["backend"] == "native_portfolio"
    assert "Position_BTC" in result.positions.columns


def test_endpoint_portfolio_can_route_to_native_portfolio_backend():
    df = _bars()
    positions = pd.DataFrame(
        {
            "BTC": [0.0, 1.0, 1.0, 0.0, 0.0],
            "ETH": [0.0, -1.0, -1.0, 0.0, 0.0],
        },
        index=df.index,
    )
    data = {"BTC": df, "ETH": df.assign(close=df["close"] * 0.1)}

    endpoint = QuantBTEndpoint.portfolio(
        portfolio_mode="market_neutral",
        backend="native_portfolio",
        hedge_type="signal_notional",
        initial_capital=100_000.0,
        leverage=10.0,
        alloc_per_trade=100.0,
        use_funding=False,
    )
    result = endpoint.backtest(data=data, positions=positions)

    assert result.metadata["backend"] == "native_portfolio"
    assert result.metadata["portfolio_contract_report"]["passed"] is True
    assert "Position_BTC" in result.positions.columns


def test_endpoint_portfolio_can_route_to_nautilus_package_orders(monkeypatch):
    from quantbt.adapters.nautilus import NautilusBackendConfig
    import quantbt.adapters.nautilus as nautilus_module

    captured = {}

    class FakeNautilusBacktestEngine:
        def __init__(self, config):
            captured["config"] = config

        def run_order_packages(self, data, orders, symbols, params=None, *,
                               _valuation_closes, _resolve_market_targets):
            captured["data"] = data
            captured["orders"] = tuple(orders)
            captured["symbols"] = list(symbols)
            captured["params"] = dict(params or {})
            assert _resolve_market_targets
            idx = _valuation_closes[symbols[0]].index
            return BacktestResultV2(
                equity=pd.Series(10_000.0, index=idx),
                returns=pd.Series(0.0, index=idx),
                positions=pd.DataFrame({f"Position_{symbol}": 0.0 for symbol in symbols}, index=idx),
                closes=pd.DataFrame({f"Close_{symbol}": _valuation_closes[symbol] for symbol in symbols}, index=idx),
                symbols=list(symbols),
                initial_capital=10_000.0,
                metadata={"backend": "nautilus", "engine": "nautilus_package_orders", **captured["params"]},
            )

    monkeypatch.setattr(nautilus_module, "NautilusBacktestEngine", FakeNautilusBacktestEngine)

    df = _bars()
    btc = "BTCUSDT-PERP.BINANCE"
    eth = "ETHUSDT-PERP.BINANCE"
    data = {btc: df, eth: df.assign(close=df["close"] * 2.0)}
    positions = pd.DataFrame(
        {
            btc: [0.0, 1.0, 1.0, 0.0, 0.0],
            eth: [0.0, -1.0, -1.0, 0.0, 0.0],
        },
        index=df.index,
    )

    endpoint = QuantBTEndpoint.portfolio(
        portfolio_mode="market_neutral",
        backend="nautilus",
        initial_capital=10_000.0,
        use_funding=False,
        hedge_type="signal_notional",
        alloc_per_trade={btc: 1_000.0, eth: 500.0},
        nautilus_config=NautilusBackendConfig(instrument_id=btc, timeframe="1d"),
    )
    result = endpoint.simulate(data=data, positions=positions, symbols=[btc, eth])

    assert captured["config"].starting_balance == 10_000.0
    assert captured["symbols"] == [btc, eth]
    assert [(order.timestamp, order.symbol) for order in captured["orders"]] == [
        (timestamp, symbol) for timestamp in df.index[1:] for symbol in (btc, eth)
    ]
    assert all(order.tif is TimeInForce.IOC for order in captured["orders"])
    assert captured["orders"][0].symbol == btc
    assert captured["orders"][1].symbol == eth
    assert captured["params"]["input_mode"] == "portfolio_matrix"
    assert captured["params"]["order_count_input"] == 8
    assert captured["params"]["portfolio_target_policy"] == "maintain_at_observed_close"
    assert [order.metadata["target_units"] for order in captured["orders"]] == [
        7.5, -3.75, 7.5, -3.75, 0., 0., 0., 0.,
    ]
    assert [order.reduce_only for order in captured["orders"]] == [False] * 4 + [True] * 4
    assert captured["orders"][0].qty == 7.5
    assert captured["orders"][1].qty == 3.75
    assert "portfolio_target_units" in result.metadata
    assert result.metadata["portfolio_target_units"][btc].iloc[1] == 7.5
    assert result.metadata["portfolio_target_units"][eth].iloc[1] == -3.75
    assert result.metadata["portfolio_nautilus_validation_report"]["checks"]["target_units_match"] is True
    assert result.metadata["portfolio_nautilus_validation_report"]["expected_order_count"] == 4
    assert result.metadata["engine"] == "nautilus_portfolio_matrix"


def test_endpoint_dca_ladder_requires_high_low_and_runs():
    df = _bars()
    signal = pd.Series([0, 2, 2, 0, 0], index=df.index)

    endpoint = QuantBTEndpoint.dca_ladder(
        initial_capital=20_000.0,
        leverage=5.0,
        alloc_per_trade=1_000.0,
        dca_max_safety_orders=1,
        dca_step_pct=0.01,
        use_funding=False,
    )
    result = endpoint.backtest(data=df, signal=signal)

    assert result.metadata["hedge_type"] == "dca_ladder"
    assert result.metadata["dca_actual_level"] is not None


def test_endpoint_show_metrics_uses_legacy_text_format(capsys):
    df = _bars()
    signal = pd.Series([0.0, 1.0, 1.0, 0.0, 0.0], index=df.index)

    endpoint = QuantBTEndpoint.signal_notional(
        backend="native_vectorized",
        initial_capital=20_000.0,
        leverage=5.0,
        alloc_per_trade=1_000.0,
        fee_rate=0.0,
        use_funding=False,
    )
    endpoint.backtest(data=df, signal=signal, symbols=["BTC"])
    report = endpoint.show_metrics()
    output = capsys.readouterr().out

    assert report["initial_capital"] == 20_000.0
    assert report["final_equity"] == 20_200.0
    assert report["total_return_pct"] == 1.0
    assert report["num_trades"] == report["position_state_count"] == 3
    assert "expectancy_pct" in report
    assert output == format_metrics_report(report) + "\n"
    legacy_text = format_metrics_report(report, display_version="legacy_v1")
    assert output.startswith(legacy_text + "\n")
    assert "Closed Position Episodes (Net)" in output
    assert "typed executed-outcome source authority unavailable" in output
    lines = legacy_text.strip("\n").splitlines()
    assert all(line.startswith("  ") for line in lines)
    fields = dict(re.split(r"\s{2,}", line.strip(), maxsplit=1) for line in lines)
    assert len(fields) == len(lines) == 19
    assert fields["Initial Capital"] == "$        20,000"
    assert fields["Final Equity"] == "$     20,200.00"
    assert fields["Total Return"] == "+1.00%"
    labels = {
        "max_dd_duration_days": "Max Underwater Daily Closes",
        "avg_loss_pct": "Mean Negative Period Return",
        "period_expected_return_pct": "Mean Period Return",
        "num_trades": "Position State Count",
    }
    for key, label in labels.items():
        assert report["metric_population"][key]["label"] == label
        assert label in fields
    assert fields["Position State Count"] == "3"
    assert fields["Liquidated"] == "No"
    assert {"Max DD Duration", "Avg Loss", "Expectancy", "Number of Trades"}.isdisjoint(fields)
    assert "initial_capital:" not in output

    legacy = dict(report)
    for key in ("metric_population", "period_expected_return_pct", "position_state_count"):
        legacy.pop(key)
    legacy_fields = dict(re.split(r"\s{2,}", line.strip(), maxsplit=1)
        for line in format_metrics_report(legacy, display_version="legacy_v1").strip("\n").splitlines())
    assert legacy_fields["Initial Capital"] == fields["Initial Capital"]
    assert legacy_fields["Final Equity"] == fields["Final Equity"]
    assert {"Max DD Duration", "Avg Loss", "Expectancy", "Number of Trades"} <= legacy_fields.keys()
    assert set(labels.values()).isdisjoint(legacy_fields)


def test_endpoint_result_objects_expose_metrics_helpers(capsys):
    df = _bars()
    df["pos"] = [0.0, 1.0, 1.0, 0.0, 0.0]

    legacy = QuantBTEndpoint.pct_equity(
        initial_capital=10_000.0,
        leverage=5.0,
        alloc_per_trade=0.5,
        fee=0.0,
        use_funding=False,
    ).backtest(data=df, signal_col="pos")
    v2 = QuantBTEndpoint.signal_notional(
        backend="native_event",
        initial_capital=10_000.0,
        leverage=5.0,
        alloc_per_trade=1_000.0,
        fee_rate=0.0,
        use_funding=False,
    ).simulate(data=df, signal_col="pos", symbols=["BTC"])

    assert legacy.show_metrics()["initial_capital"] == 10_000.0
    assert v2.show_metrics()["initial_capital"] == 10_000.0
    output = capsys.readouterr().out

    assert output.count("Initial Capital") == 2
    assert "Final Equity" in output


def test_endpoint_direct_constructor_accepts_account_kwargs():
    endpoint = QuantBTEndpoint(
        mode="single_signal",
        backend="native_vectorized",
        sizing="signal_notional",
        initial_capital=20_000.0,
        leverage=3.0,
        alloc_per_trade=1_000.0,
        use_funding=False,
    )

    assert endpoint.config.account.initial_capital == 20_000.0
    assert endpoint.config.account.leverage == 3.0
    assert format_metrics_report(
        {
            "initial_capital": 20_000.0,
            "final_equity": 21_000.0,
            "total_return_pct": 5.0,
            "cagr_pct": 5.0,
            "sharpe": 1.0,
            "sortino": 1.0,
            "calmar": 1.0,
            "omega": 1.0,
            "max_drawdown_pct": 1.0,
            "avg_drawdown_pct": 0.5,
            "max_dd_duration_days": 3,
            "profit_factor": 1.2,
            "long_hitrate_pct": 50.0,
            "short_hitrate_pct": 0.0,
            "avg_win_pct": 1.0,
            "avg_loss_pct": -1.0,
            "expectancy_pct": 0.1,
            "num_trades": 2,
            "liquidated": False,
        }
    ).startswith("\n  Initial Capital")


def test_endpoint_arbitrage_support_matrix_exposes_supported_and_schema_only_specs():
    matrix = QuantBTEndpoint.arbitrage_support_matrix()

    assert matrix["StatArbPairSpec"]["status"] == "supported"
    assert "native_vectorized" in matrix["BasisArbitrageSpec"]["backends"]
    assert matrix["TriangularArbSpec"]["status"] == "schema_only"
    assert matrix["OptionsVolArbSpec"]["backends"] == "native_option"
    assert matrix["OptionsVolArbSpec"]["status"] == "specialized_route"


def test_endpoint_nautilus_support_matrix_declares_supported_and_planned_routes():
    matrix = QuantBTEndpoint.nautilus_support_matrix()

    assert matrix["signal_series"]["status"] == "supported"
    assert matrix["explicit_orders"]["endpoint"] == "QuantBTEndpoint.orders(backend='nautilus', ...)"
    assert matrix["explicit_orders"]["status"] == "supported"
    assert matrix["explicit_orders"]["order_types"] == "market, limit, stop_market, stop_limit"
    assert matrix["parity_audit"]["status"] == "supported"
    assert matrix["dca_grid"]["status"] == "experimental"
    assert matrix["bracket_oco"]["status"] == "experimental"
    assert matrix["basket_pair"]["status"] == "experimental"
    assert matrix["multi_symbol_portfolio"]["status"] == "experimental"
    assert matrix["arbitrage_package_orders"]["status"] == "experimental"


def test_nautilus_endpoint_accepts_legacy_hedge_type_alias():
    endpoint = QuantBTEndpoint.nautilus_validation(
        hedge_type="%_equity",
        initial_capital=20_000.0,
        leverage=5.0,
        alloc_per_trade=0.5,
        use_funding=False,
    )

    assert endpoint.config.backend == "nautilus"
    assert endpoint.config.sizing == "%_equity"


def test_nautilus_endpoint_forwards_use_pyramiding_to_adapter(monkeypatch):
    from quantbt.adapters.nautilus import NautilusBackendConfig
    import quantbt.adapters.nautilus as nautilus_module

    captured = {}

    class FakeNautilusBacktestEngine:
        def __init__(self, config):
            captured["config"] = config

        def run_signal_series(self, data, signal):
            idx = data.index
            equity = pd.Series(10_000.0, index=idx)
            positions = pd.DataFrame({"Position_ETHUSDT-PERP.BINANCE": 0.0}, index=idx)
            closes = pd.DataFrame({"Close_ETHUSDT-PERP.BINANCE": data["close"]}, index=idx)
            return BacktestResultV2(
                equity=equity,
                returns=equity.pct_change().fillna(0.0),
                positions=positions,
                closes=closes,
                symbols=["ETHUSDT-PERP.BINANCE"],
                initial_capital=10_000.0,
                metadata={
                    "instrument_id": captured["config"].instrument_id,
                    "sizing_mode": captured["config"].sizing_mode,
                    "trade_notional": captured["config"].trade_notional,
                    "use_pyramiding": captured["config"].use_pyramiding,
                },
            )

    monkeypatch.setattr(nautilus_module, "NautilusBacktestEngine", FakeNautilusBacktestEngine)

    df = _bars()
    signal = pd.Series([0.0, 1.4, 1.4, 0.0, 0.0], index=df.index)
    endpoint = QuantBTEndpoint.nautilus_validation(
        hedge_type="%_equity",
        initial_capital=10_000.0,
        alloc_per_trade=0.5,
        use_pyramiding=False,
        use_funding=False,
        nautilus_config=NautilusBackendConfig(
            instrument_id="ETHUSDT-PERP.BINANCE",
            timeframe="1h",
            use_pyramiding=True,
        ),
    )

    result = endpoint.simulate(data=df, signal=signal, symbols=["ETHUSDT-PERP.BINANCE"])

    assert captured["config"].use_pyramiding is False
    assert captured["config"].sizing_mode == "%_equity"
    assert captured["config"].trade_notional == 0.5
    assert result.metadata["use_pyramiding"] is False
    assert result.metadata["run_config"]["nautilus"]["sizing_mode"] == "%_equity"
    assert result.metadata["run_config"]["nautilus"]["trade_notional"] == 0.5
    assert result.metadata["run_config"]["nautilus"]["use_pyramiding"] is False


def test_simulate_can_print_bounded_nautilus_order_logs(monkeypatch, capsys):
    from quantbt.adapters.nautilus import NautilusBackendConfig
    import quantbt.adapters.nautilus as nautilus_module

    class FakeNautilusBacktestEngine:
        def __init__(self, config):
            self.config = config

        def run_signal_series(self, data, signal):
            idx = data.index
            equity = pd.Series(10_000.0, index=idx)
            positions = pd.DataFrame({"Position_ETHUSDT-PERP.BINANCE": [0.0, 1.0, 1.0, 0.0, 0.0]}, index=idx)
            closes = pd.DataFrame({"Close_ETHUSDT-PERP.BINANCE": data["close"]}, index=idx)
            fills = pd.DataFrame(
                {
                    "instrument_id": ["ETHUSDT-PERP.BINANCE", "ETHUSDT-PERP.BINANCE"],
                    "side": ["BUY", "SELL"],
                    "filled_qty": [1.0, 1.0],
                    "avg_px": [100.0, 102.0],
                    "commissions": ["0.1 USDT", "0.1 USDT"],
                    "ts_last": [idx[1], idx[3]],
                }
            )
            return BacktestResultV2(
                equity=equity,
                returns=equity.pct_change().fillna(0.0),
                positions=positions,
                closes=closes,
                symbols=["ETHUSDT-PERP.BINANCE"],
                initial_capital=10_000.0,
                metadata={"backend": "nautilus", "fills_report": fills, "orders_report": fills},
            )

    monkeypatch.setattr(nautilus_module, "NautilusBacktestEngine", FakeNautilusBacktestEngine)

    endpoint = QuantBTEndpoint.nautilus_validation(
        initial_capital=10_000.0,
        alloc_per_trade=1_000.0,
        use_funding=False,
        nautilus_config=NautilusBackendConfig(instrument_id="ETHUSDT-PERP.BINANCE", timeframe="1h"),
    )

    result = endpoint.simulate(
        data=_bars(),
        signal=pd.Series([0.0, 1.0, 1.0, 0.0, 0.0], index=_bars().index),
        symbols=["ETHUSDT-PERP.BINANCE"],
        show_order_logs=True,
        order_log_limit=1,
    )

    out = capsys.readouterr().out
    assert "FILL BUY" in out
    assert "SELL" not in out
    assert result.metadata["run_config"]["account"]["initial_capital"] == 10_000.0
    assert result.metadata["run_config"]["nautilus"]["timeframe"] == "1h"
