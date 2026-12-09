import pandas as pd
import pytest

from quantbt import (
    BasketLegSpec,
    BasketSpec,
    BracketOrderSpec,
    DcaGridSpec,
    NautilusExecutionDepthConfig,
    OrderIntent,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
    simulate_nautilus_order_package_depth,
)
from quantbt.adapters.nautilus import NautilusBackendConfig, NautilusBacktestEngine
from quantbt.core.structured_orders import build_bracket_order_plan


BTC, ETH = "BTCUSDT-PERP.BINANCE", "ETHUSDT-PERP.BINANCE"


def _bars(price=100.):
    index = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    return pd.DataFrame(dict(open=price, high=price, low=price, close=price, volume=1000.), index=index)


def _adapter():
    return NautilusBacktestEngine(NautilusBackendConfig(starting_balance=1000.))


def _entry(frame, symbol, qty=1.):
    return OrderIntent(frame.index[1], symbol, OrderSide.BUY, OrderType.MARKET, qty, tif=TimeInForce.IOC)


@pytest.mark.parametrize("route", ["portfolio", "basket", "adapter"])
@pytest.mark.parametrize("alias_price", [100., 120.])
def test_duplicate_native_instrument_aliases_refuse_before_account(monkeypatch, route, alias_price):
    import quantbt.endpoint as endpoint_module
    import quantbt.adapters.nautilus as nautilus

    def unexpected_account(*_args, **_kwargs):
        pytest.fail("an ambiguous native instrument reached an account owner")

    monkeypatch.setattr(endpoint_module, "PortfolioBacktestEngine", unexpected_account)
    monkeypatch.setattr(nautilus, "NautilusBacktestEngine", unexpected_account)
    data = {"BTC": _bars(), BTC: _bars(alias_price)}
    label = data["BTC"].index
    with pytest.raises(ValueError, match="duplicate canonical Nautilus instrument"):
        if route == "adapter":
            _adapter().run_order_packages(data, [_entry(data["BTC"], "BTC")])
        elif route == "portfolio":
            positions = pd.DataFrame({"BTC": [0., 1., 1., 1., 1.], BTC: [0., 2., 2., 2., 2.]}, index=label)
            QuantBTEndpoint.portfolio(backend="nautilus", use_funding=False, sizing="target_units").simulate(
                data=data, positions=positions,
            )
        else:
            basket = BasketSpec(
                "duplicate", (BasketLegSpec("BTC", 1.), BasketLegSpec(BTC, -1.)), gross_notional=220.,
            )
            QuantBTEndpoint.basket(basket=basket, backend="nautilus", use_funding=False).simulate(
                data=data, signal=pd.Series([0., 1., 1., 1., 1.], index=label),
            )


def test_a_single_alias_uses_the_canonical_native_instrument():
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    shorthand = _adapter().run_order_packages({"BTC": frame}, [_entry(frame, "BTC")])
    canonical = _adapter().run_order_packages({BTC: frame}, [_entry(frame, BTC)])
    assert shorthand.symbols == canonical.symbols == [BTC]
    pd.testing.assert_series_equal(shorthand.equity, canonical.equity)
    pd.testing.assert_frame_equal(shorthand.positions, canonical.positions)
    assert [(fill.symbol, fill.qty, fill.price) for fill in shorthand.fills] == [(BTC, 1., 100.)]


@pytest.mark.parametrize("depth", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_structured_oco_scopes_default_ids_by_instrument(depth, reverse):
    pytest.importorskip("nautilus_trader")
    btc, eth = _bars(), _bars(200.)
    btc.loc[btc.index[3], "high"] = 111.
    eth.loc[eth.index[4], "high"] = 211.
    data = {BTC: btc, ETH: eth}
    symbols = [ETH, BTC] if reverse else [BTC, ETH]
    plans = [
        build_bracket_order_plan(BracketOrderSpec(
            symbol=symbol, entry_timestamp=data[symbol].index[1], exit_timestamp=data[symbol].index[2],
            side=OrderSide.BUY, qty=1., take_profit_price=price + 10., stop_loss_price=price - 10.,
        ))
        for symbol, price in [(BTC, 100.), (ETH, 200.)]
    ]
    orders = tuple(order for plan in plans for order in plan.orders)
    if depth:
        orders = simulate_nautilus_order_package_depth(
            orders, data, NautilusExecutionDepthConfig(max_participation_rate=1.), _native_lifecycle=True,
        ).orders
    result = _adapter().run_order_packages(data, orders, symbols=symbols)
    assert [(f.symbol, f.qty, f.price) for f in result.fills if f.side is OrderSide.SELL] == [
        (BTC, 1., 110.), (ETH, 1., 210.),
    ]
    assert result.positions.iloc[-1].tolist() == [0., 0.]
    assert result.fees.sum() == pytest.approx(.162)
    assert result.equity.iloc[-1] == pytest.approx(1019.838)
    canceled = result.metadata["oco_cancellations"]
    assert len(canceled) == 2
    by_client_id = result.metadata["orders_report"]["instrument_id"]
    for row in canceled:
        assert by_client_id.loc[row["filled_client_order_id"]] == by_client_id.loc[row["canceled_client_order_id"]]


def test_structured_oco_refuses_two_entries_for_the_same_instrument_scope():
    bars = _bars()
    first, second = [
        build_bracket_order_plan(BracketOrderSpec(
            symbol=BTC, entry_timestamp=bars.index[bar], side=OrderSide.BUY,
            qty=1., take_profit_price=110.,
        ))
        for bar in (1, 2)
    ]
    with pytest.raises(ValueError, match="ambiguous structured OCO entries"):
        _adapter().run_order_packages({BTC: bars}, (*first.orders, *second.orders))


def _dca_exit(side, safety_fill, tif, depth):
    frame = _bars()
    price = 110. if side is OrderSide.BUY else 90.
    if safety_fill:
        frame.loc[frame.index[2], "low" if side is OrderSide.BUY else "high"] = 90. if side is OrderSide.BUY else 110.
    frame.loc[frame.index[3]:, ["open", "high", "low", "close"]] = price
    spec = DcaGridSpec(
        symbol=ETH, entry_timestamp=frame.index[1], exit_timestamp=frame.index[3],
        side=side, entry_price=100., base_qty=1., safety_order_count=1, safety_qty=2.,
        step_pct=.05, take_profit_price=price, exit_tif=tif,
    )
    config = NautilusExecutionDepthConfig(max_participation_rate=1.) if depth else None
    endpoint = QuantBTEndpoint.nautilus_dca_grid(
        spec=spec, initial_capital=1000., use_funding=False, nautilus_depth_config=config,
    )
    return endpoint.simulate(data=frame)


@pytest.mark.parametrize("depth", [False, True])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize(("tif", "safety_fill", "closed"), [
    (TimeInForce.FOK, False, 0.), (TimeInForce.FOK, True, 3.), (TimeInForce.IOC, False, 1.),
])
def test_reduce_only_fok_checks_actual_inventory_and_keeps_original_quantity(depth, side, tif, safety_fill, closed):
    pytest.importorskip("nautilus_trader")
    result = _dca_exit(side, safety_fill, tif, depth)
    exits = [f for f in result.fills if f.side is not side]
    assert sum(f.qty for f in exits) == closed
    refusals = result.metadata["nautilus_order_refusals"]
    if closed == 0.:
        receipt, = refusals
        assert receipt["reason"] == "fok_requires_full_reduce_only_position"
        assert receipt["status"] == "REJECTED"
        assert float(receipt["requested_quantity"]) == 3.
        assert float(receipt["eligible_quantity"]) == 1.
        assert receipt["timestamp_ns"] == result.equity.index[3].value
        assert result.positions.iloc[-1, 0] == side.sign
        assert result.fees.sum() == pytest.approx(.04)
        assert result.equity.iloc[-1] == pytest.approx(1009.96)
    else:
        assert not refusals
        assert result.positions.iloc[-1, 0] == 0.


def test_later_fok_at_same_submission_clock_sees_earlier_actual_fill():
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    orders = [
        _entry(frame, ETH, 3.),
        OrderIntent(frame.index[2], ETH, OrderSide.SELL, OrderType.MARKET, 2., tif=TimeInForce.IOC, reduce_only=True),
        OrderIntent(frame.index[2], ETH, OrderSide.SELL, OrderType.LIMIT, 2., price=100.,
                    tif=TimeInForce.FOK, reduce_only=True),
    ]
    result = _adapter().run_order_packages({ETH: frame}, orders)
    assert [(f.side, f.qty) for f in result.fills] == [(OrderSide.BUY, 3.), (OrderSide.SELL, 2.)]
    refusal, = result.metadata["nautilus_order_refusals"]
    assert float(refusal["eligible_quantity"]) == 1.
    assert result.positions.iloc[-1, 0] == 1.


def test_legacy_reduce_only_conditional_fok_requires_trigger_time_authority():
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    stop = OrderIntent(
        frame.index[2], ETH, OrderSide.SELL, OrderType.STOP_MARKET, 1.,
        trigger_price=95., tif=TimeInForce.FOK, reduce_only=True,
    )
    with pytest.raises(NotImplementedError, match="reduce-only FOK requires MARKET or LIMIT"):
        _adapter().run_order_packages({ETH: frame}, [_entry(frame, ETH), stop])


@pytest.mark.parametrize("two_sides", [False, True])
@pytest.mark.parametrize("capacity", [1.9997, 2.0001])
def test_native_resting_depth_checks_lattice_quantity_across_both_sides(two_sides, capacity):
    pytest.importorskip("nautilus_trader")
    bars = _bars()
    bars.loc[bars.index[2], ["high", "low", "volume"]] = (110., 90., capacity)
    qty = .9996 if two_sides else 1.9996
    orders = [
        OrderIntent(bars.index[1], ETH, OrderSide.BUY, OrderType.LIMIT, qty, price=95.),
    ]
    if two_sides:
        orders.append(OrderIntent(bars.index[1], ETH, OrderSide.SELL, OrderType.LIMIT, qty, price=105.))
    data = {ETH: bars}
    prepared = simulate_nautilus_order_package_depth(
        orders, data, NautilusExecutionDepthConfig(max_participation_rate=1.), _native_lifecycle=True,
    )
    assert len(prepared.orders) == len(orders)
    if capacity < 2.:
        with pytest.raises(NotImplementedError, match="participation budget"):
            _adapter().run_order_packages(data, prepared.orders)
    else:
        result = _adapter().run_order_packages(data, prepared.orders)
        assert {f.timestamp for f in result.fills} == {bars.index[2]}
        assert sum(f.qty for f in result.fills) == 2.
        assert list(map(float, result.metadata["package_order_map"]["native_lot_quantity"])) == (
            [1., 1.] if two_sides else [2.]
        )
