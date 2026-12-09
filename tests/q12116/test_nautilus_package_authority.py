from dataclasses import replace
from decimal import Decimal
from math import nextafter

import pandas as pd
import pytest

from quantbt import (
    BasketLegSpec,
    BasketSpec,
    BracketOrderSpec,
    ChronologicalOHLCV1,
    DcaGridSpec,
    NautilusCandleExecutionV1,
    NautilusCandleExecutionV2,
    NautilusExecutionDepthConfig,
    NautilusVertexLiquidityV1,
    OrderAction,
    OrderCommand,
    OrderIntent,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
    simulate_nautilus_order_package_depth,
)
from quantbt.adapters.nautilus import NautilusBackendConfig, NautilusBacktestEngine
from quantbt.core.execution_depth import require_resting_participation
from quantbt.core.owned_protection import OwnedProtectionV2
from quantbt.core.structured_orders import build_bracket_order_plan
from quantbt.reporting.parity import build_nautilus_depth_execution_report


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


@pytest.mark.parametrize("with_depth", [False, True])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
def test_market_bracket_requires_its_own_committed_parent_fill(with_depth, side):
    pytest.importorskip("nautilus_trader")
    bars = _bars().assign(volume=1e6)
    bars.loc[bars.index[3], "high" if side is OrderSide.BUY else "low"] = 100. + 10. * side.sign
    spec = BracketOrderSpec(
        symbol=BTC, side=side, entry_timestamp=bars.index[1], exit_timestamp=bars.index[1],
        qty=100_000., tag="reused", package_id="denied",
        take_profit_price=100. + 5. * side.sign, stop_loss_price=100. - 5. * side.sign,
        reduce_only_exits=False,
    )
    parent, tp, sl = build_bracket_order_plan(spec).orders
    denied = (parent, replace(tp, qty=1.), replace(sl, qty=1.))
    allowed = build_bracket_order_plan(replace(spec, qty=1., package_id="allowed")).orders
    data = {BTC: bars}

    def run(orders):
        if with_depth:
            orders = simulate_nautilus_order_package_depth(
                orders, data, NautilusExecutionDepthConfig(), _native_lifecycle=True,
            ).orders
        return _adapter().run_order_packages(data, orders)

    result = run(denied)
    assert result.metadata["orders_report"]["status"].tolist() == ["DENIED"]
    assert result.metadata["package_order_map"]["client_order_id"].notna().tolist() == [True, False, False]
    assert not result.fills and result.fees.sum() == 0.
    assert result.positions.iloc[-1, 0] == 0. and result.equity.iloc[-1] == 1000.

    # The admitted entry shares the instrument, timestamps and caller tags.
    # It can arm its own exits only.
    combined = run((*denied, *allowed))
    assert [(fill.timestamp, fill.side, fill.qty, fill.price) for fill in combined.fills] == [
        (bars.index[1], side, 1., 100.),
        (bars.index[3], OrderSide.SELL if side is OrderSide.BUY else OrderSide.BUY, 1., 100. + 5. * side.sign),
    ]
    plan = combined.metadata["package_order_map"].sort_values("package_order_index")
    assert not plan.loc[(plan.package_id == "denied") & (plan.leg_role != "entry"), "client_order_id"].notna().any()
    assert combined.positions.iloc[-1, 0] == 0.
    fees = .018 + (100. + 5. * side.sign) * .0002
    assert combined.fees.sum() == pytest.approx(fees)
    assert combined.equity.iloc[-1] == pytest.approx(1005. - fees)


@pytest.mark.parametrize("capacity", [nextafter(.3, 0.), .3, nextafter(.3, 1.)])
def test_legacy_depth_handles_exact_decimal_capacity_before_and_after_native_lot_conversion(capacity):
    pytest.importorskip("nautilus_trader")
    frame = _bars().assign(volume=capacity)
    data = {ETH: frame}
    orders = (
        OrderIntent(frame.index[1], ETH, OrderSide.BUY, OrderType.LIMIT, .1, price=95.),
        OrderIntent(frame.index[1], ETH, OrderSide.SELL, OrderType.LIMIT, .2, price=105.),
    )
    config = NautilusExecutionDepthConfig(max_participation_rate=1.)
    if capacity < .3:
        with pytest.raises(NotImplementedError, match="participation budget"):
            simulate_nautilus_order_package_depth(orders, data, config, _native_lifecycle=True)
        return
    prepared = simulate_nautilus_order_package_depth(orders, data, config, _native_lifecycle=True)
    result = _adapter().run_order_packages(data, prepared.orders)
    assert list(map(float, result.metadata["package_order_map"]["native_lot_quantity"])) == [.1, .2]


def test_resting_participation_expires_immediate_quantity_at_the_next_bar():
    frame = _bars().assign(volume=[1., 3., 1., 1., 1.])
    orders = [(frame.index[1], .1, tif) for tif in (TimeInForce.GTC, TimeInForce.IOC, TimeInForce.FOK)]
    require_resting_participation(frame, orders, frame.index[1], .1, ETH)
    frame.loc[frame.index[2], "volume"] = nextafter(1., 0.)
    with pytest.raises(NotImplementedError, match="participation budget"):
        require_resting_participation(frame, orders, frame.index[1], .1, ETH)


@pytest.mark.parametrize("tif", [TimeInForce.IOC, TimeInForce.FOK])
@pytest.mark.parametrize("parent_state", ["filled", "denied", "excluded", "later"])
def test_projected_brackets_use_actual_parent_at_the_due_clock(tif, parent_state):
    pytest.importorskip("nautilus_trader")
    frame = _bars().assign(volume=1e7)
    index = frame.index
    frame.loc[index[2], ["high", "close"]] = 110.
    spec = BracketOrderSpec(
        symbol=BTC, side=OrderSide.BUY, qty=100_000. if parent_state == "denied" else 1.,
        entry_timestamp=index[3 if parent_state == "later" else 1], exit_timestamp=index[2],
        take_profit_price=105., exit_tif=tif, reduce_only_exits=False,
    )
    parent, exit_order = build_bracket_order_plan(spec).orders
    if parent_state == "excluded":
        frame.loc[index[1], "volume"] = 0.
    data = {BTC: frame}
    projection = simulate_nautilus_order_package_depth(
        (parent, replace(exit_order, qty=1.)), data, NautilusExecutionDepthConfig(
            max_participation_rate=1., activate_oco_after_entry_fill=parent_state in {"filled", "denied"},
        ), _native_lifecycle=True,
    )
    accepted_exit = projection.orders[-1] if parent_state != "later" else projection.orders[0]
    assert accepted_exit.metadata["depth_status"] == "native_lifecycle"
    result = _adapter().run_order_packages(data, projection.orders)
    order_map = result.metadata["package_order_map"].set_index("leg_role")
    receipts = result.metadata["nautilus_order_refusals"]
    if parent_state == "filled":
        assert [(row.qty, row.price) for row in result.fills] == [(1., 100.), (1., 110.)]
        assert result.positions.iloc[-1, 0] == 0.
        assert result.equity.iloc[-1] == pytest.approx(1009.9622)
        assert order_map["client_order_id"].notna().all() and not receipts
        return
    refusal, = receipts
    assert refusal["reason"] == "parent_entry_not_filled"
    assert refusal["authority"] == "native_parent_fill_before_submission"
    assert refusal["timestamp_ns"] == index[2].value
    assert pd.isna(order_map.loc["take_profit", "client_order_id"])
    if parent_state == "later":
        assert [(row.timestamp, row.qty, row.price) for row in result.fills] == [(index[3], 1., 100.)]
        assert result.positions.iloc[-1, 0] == 1.
        assert result.equity.iloc[-1] == pytest.approx(999.982)
    else:
        assert not result.fills and result.fees.sum() == 0.
        assert result.positions.iloc[-1, 0] == 0. and result.equity.iloc[-1] == 1000.


@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize(("tif", "parent_volume", "closes"), [
    (TimeInForce.IOC, 1., True),
    (TimeInForce.FOK, 1., False),
    (TimeInForce.FOK, 2., True),
    (TimeInForce.GTC, 1., True),
])
@pytest.mark.parametrize("reduce_only", [False, True])
def test_public_legacy_bracket_exit_uses_the_actual_parent_quantity(side, tif, parent_volume, closes, reduce_only):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    entry_clock, exit_clock = frame.index[1:3]
    closing_price = 100. + side.sign * 10.
    frame.loc[entry_clock, "volume"] = parent_volume
    frame.loc[exit_clock:, "close"] = closing_price
    frame.loc[exit_clock:, "high" if side is OrderSide.BUY else "low"] = closing_price
    spec = BracketOrderSpec(
        symbol=BTC, side=side, entry_timestamp=entry_clock, exit_timestamp=exit_clock,
        qty=2., take_profit_price=100. + side.sign * 5., exit_tif=tif, reduce_only_exits=reduce_only,
    )
    result = QuantBTEndpoint.nautilus_bracket_orders(
        spec=spec, initial_capital=1000., use_funding=False,
        nautilus_depth_config=NautilusExecutionDepthConfig(
            max_participation_rate=1., allow_partial_fills=True,
        ),
    ).simulate(data=frame)
    exit_side = OrderSide.SELL if side is OrderSide.BUY else OrderSide.BUY
    expected = [(entry_clock, side, parent_volume, 100.)]
    if closes:
        expected.append((exit_clock, exit_side, parent_volume, closing_price))
    assert [(f.timestamp, f.side, f.qty, f.price) for f in result.fills] == expected
    fees = parent_volume * (.018 + (closing_price * .00018 if closes else 0.))
    assert result.fees.sum() == pytest.approx(fees)
    assert result.equity.iloc[-1] == pytest.approx(1000. + parent_volume * 10. - fees)
    assert result.positions.iloc[-1, 0] == (0. if closes else parent_volume * side.sign)
    mapping = result.metadata["package_order_map"].set_index("leg_role")
    exit_row = mapping.loc["take_profit"]
    assert Decimal(exit_row["native_lot_quantity"]) == 2
    report = build_nautilus_depth_execution_report(result)
    assert report.iloc[-1]["comparison_status"] == "native_lifecycle"
    if closes:
        assert Decimal(exit_row["native_submitted_quantity"]) == Decimal(str(parent_volume))
        assert pd.notna(exit_row["client_order_id"])
        assert not result.metadata["nautilus_order_refusals"]
    else:
        assert pd.isna(exit_row["client_order_id"])
        assert pd.isna(exit_row["native_submitted_quantity"])
        receipt, = result.metadata["nautilus_order_refusals"]
        assert receipt["reason"] == "fok_requires_full_parent_position"
        assert Decimal(receipt["requested_quantity"]) == 2 and Decimal(receipt["eligible_quantity"]) == 1
        assert receipt["timestamp_ns"] == exit_clock.value


@pytest.mark.parametrize("exit_qty", [1., 2.])
def test_legacy_bracket_fok_cannot_use_lots_opened_by_another_parent(exit_qty):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    frame.loc[frame.index[1], "volume"] = 1.
    frame.loc[frame.index[3]:, ["high", "close"]] = 110.
    common = BracketOrderSpec(
        symbol=BTC, side=OrderSide.BUY, entry_timestamp=frame.index[1], exit_timestamp=frame.index[3],
        qty=2., take_profit_price=105., exit_tif=TimeInForce.FOK, reduce_only_exits=False,
        package_id="partial", tag="shared",
    )
    partial_entry, partial_exit = build_bracket_order_plan(common).orders
    full = build_bracket_order_plan(replace(common, package_id="full", entry_timestamp=frame.index[2])).orders
    projection = simulate_nautilus_order_package_depth(
        (partial_entry, replace(partial_exit, qty=exit_qty), *full), {BTC: frame}, NautilusExecutionDepthConfig(
            max_participation_rate=1., allow_partial_fills=True,
        ), _native_lifecycle=True,
    )
    result = _adapter().run_order_packages({BTC: frame}, projection.orders)
    expected = [(OrderSide.BUY, 1., 100.), (OrderSide.BUY, 2., 100.)]
    binding = result.metadata["package_order_map"].set_index("package_order_index")
    if exit_qty == 1.:
        expected.append((OrderSide.SELL, 1., 110.))
        assert not result.metadata["nautilus_order_refusals"]
    else:
        receipt, = result.metadata["nautilus_order_refusals"]
        assert binding.loc[receipt["package_order_index"], "package_id"] == "partial"
        assert Decimal(receipt["eligible_quantity"]) == 1
    assert [(f.side, f.qty, f.price) for f in result.fills] == [*expected, (OrderSide.SELL, 2., 110.)]
    assert result.positions.iloc[-1, 0] == (0. if exit_qty == 1. else 1.)
    fees = .0936 + (.0198 if exit_qty == 1. else 0.)
    assert result.fees.sum() == pytest.approx(fees)
    assert result.equity.iloc[-1] == pytest.approx(1030. - fees)


@pytest.mark.parametrize("primary_fills", [False, True])
@pytest.mark.parametrize("same_clock", [False, True])
def test_legacy_depth_oco_and_gross_capacity_follow_actual_immediate_fills(primary_fills, same_clock):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    entry_clock, exit_clock = frame.index[1:3]
    if same_clock:
        entry_clock = exit_clock
    frame.loc[exit_clock, ["high", "close", "volume"]] = (
        110., 110. if primary_fills else 100., 80. if same_clock else 40.,
    )
    entry, primary, stop = build_bracket_order_plan(BracketOrderSpec(
        symbol=BTC, side=OrderSide.BUY, entry_timestamp=entry_clock, exit_timestamp=exit_clock,
        qty=1., take_profit_price=105., stop_loss_price=95., exit_tif=TimeInForce.IOC,
    )).orders
    sibling = replace(stop, order_type=OrderType.LIMIT, price=95., trigger_price=None)
    next_order = OrderIntent(exit_clock, BTC, OrderSide.BUY, OrderType.MARKET, 1.,
                             tif=TimeInForce.IOC, tag="next")
    orders = (entry, primary, sibling, next_order)
    depth = NautilusExecutionDepthConfig(max_participation_rate=.025)
    projection = simulate_nautilus_order_package_depth(orders, {BTC: frame}, depth, _native_lifecycle=True)
    assert len(projection.orders) == 4
    assert projection.order_report["status"].tolist()[-3:] == ["native_lifecycle"] * 3
    result = _adapter().run_order_packages({BTC: frame}, projection.orders)
    entry_price = 110. if same_clock and primary_fills else 100.
    exit_price = 110. if primary_fills else 100.
    assert [(f.side, f.qty, f.price) for f in result.fills] == [
        (OrderSide.BUY, 1., entry_price), (OrderSide.SELL, 1., exit_price),
    ]
    mapping = result.metadata["package_order_map"].set_index("tag")
    assert pd.isna(mapping.loc["next", "client_order_id"])
    if primary_fills:
        assert pd.isna(mapping.loc[sibling.tag, "client_order_id"])
    else:
        primary_id = mapping.loc[primary.tag, "client_order_id"]
        assert result.metadata["orders_report"].loc[primary_id, "status"] == "CANCELED"
        assert pd.notna(mapping.loc[sibling.tag, "client_order_id"])
    refusal, = result.metadata["nautilus_order_refusals"]
    assert refusal["tag"] == "next" and refusal["reason"] == "no_queue_capacity"
    assert refusal["timestamp_ns"] == exit_clock.value
    fees = (entry_price + exit_price) * .00018
    assert result.fees.sum() == pytest.approx(fees)
    assert result.equity.iloc[-1] == pytest.approx(1000. + exit_price - entry_price - fees)
    assert result.positions.iloc[-1, 0] == 0.


def test_legacy_depth_oco_preserves_synthetic_depth_after_unfilled_or_denied_order():
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    close = frame.index[2]
    frame.loc[close, ["high", "volume"]] = 110., 1e6
    entry, primary, stop = build_bracket_order_plan(BracketOrderSpec(
        symbol=BTC, side=OrderSide.BUY, entry_timestamp=frame.index[1], exit_timestamp=close,
        qty=1., take_profit_price=105., stop_loss_price=95., exit_tif=TimeInForce.IOC,
    )).orders
    alternate = replace(stop, order_type=OrderType.LIMIT, price=95., trigger_price=None)
    denied = OrderIntent(close, BTC, OrderSide.SELL, OrderType.MARKET, 100_000., tag="denied", tif=TimeInForce.IOC)
    next_order = replace(denied, tag="would_exceed_remaining_book")
    projection = simulate_nautilus_order_package_depth(
        (entry, denied, primary, alternate, next_order), {BTC: frame},
        NautilusExecutionDepthConfig(
            depth_model="synthetic_book", synthetic_base_depth_qty=100_000.25, synthetic_levels=1,
            queue_ahead_qty=.25,
        ), _native_lifecycle=True,
    )
    result = _adapter().run_order_packages({BTC: frame}, projection.orders)
    mapping = result.metadata["package_order_map"].set_index("tag")
    report = result.metadata["orders_report"]
    assert report.loc[mapping.loc["denied", "client_order_id"], "status"] == "DENIED"
    assert pd.notna(mapping.loc[alternate.tag, "client_order_id"])
    assert pd.isna(mapping.loc["would_exceed_remaining_book", "client_order_id"])
    assert [(r["tag"], r["reason"]) for r in result.metadata["nautilus_order_refusals"]] == [
        (primary.tag, "no_queue_capacity"),
        ("would_exceed_remaining_book", "insufficient_queue_capacity"),
    ]
    assert [(f.timestamp, f.side, f.qty) for f in result.fills] == [
        (frame.index[1], OrderSide.BUY, 1.), (close, OrderSide.SELL, 1.),
    ]
    assert result.positions.iloc[-1, 0] == 0.
    assert result.equity.iloc[-1] == pytest.approx(999.964)


def test_legacy_bracket_ioc_misses_its_clock_and_cannot_use_a_later_wick():
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    frame.loc[frame.index[2], ["high", "low"]] = 110., 90.
    frame.loc[frame.index[3], ["high", "low"]] = 110., 90.
    spec = BracketOrderSpec(
        symbol=BTC, side=OrderSide.BUY, entry_timestamp=frame.index[1], exit_timestamp=frame.index[2],
        qty=1., take_profit_price=105., stop_loss_price=95., exit_tif=TimeInForce.IOC,
    )
    result = QuantBTEndpoint.nautilus_bracket_orders(
        spec=spec, initial_capital=1000., use_funding=False,
        nautilus_depth_config=NautilusExecutionDepthConfig(),
    ).simulate(data=frame)
    assert [(f.timestamp, f.qty, f.price) for f in result.fills] == [(frame.index[1], 1., 100.)]
    assert not result.metadata["oco_cancellations"]
    assert result.positions.iloc[-1, 0] == 1.
    assert result.equity.iloc[-1] == pytest.approx(999.982)


def test_native_partial_exit_charges_only_the_committed_quantity_to_gross_depth():
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    exit_clock = frame.index[2]
    frame.loc[exit_clock, ["high", "volume"]] = 110., 1.
    entry, primary, stop = build_bracket_order_plan(BracketOrderSpec(
        symbol=BTC, side=OrderSide.BUY, entry_timestamp=frame.index[1], exit_timestamp=exit_clock,
        qty=1., take_profit_price=105., stop_loss_price=95., exit_tif=TimeInForce.IOC,
    )).orders
    sibling = replace(stop, order_type=OrderType.LIMIT, price=95., trigger_price=None)
    after_partial = OrderIntent(exit_clock, BTC, OrderSide.BUY, OrderType.MARKET, .75,
                                tif=TimeInForce.IOC, tag="uses_remainder")
    projection = simulate_nautilus_order_package_depth(
        (entry, primary, sibling, after_partial), {BTC: frame},
        NautilusExecutionDepthConfig(max_participation_rate=1.), _native_lifecycle=True,
    )
    result = _adapter().run_order_packages({BTC: frame}, projection.orders)
    mapping = result.metadata["package_order_map"].set_index("tag")
    assert Decimal(mapping.loc[sibling.tag, "native_submitted_quantity"]) == 1
    assert Decimal(mapping.loc["uses_remainder", "native_submitted_quantity"]) == Decimal(".75")
    sold, = [f for f in result.fills if f.side is OrderSide.SELL]
    assert (sold.qty, sold.price, sold.timestamp) == (.25, 100., exit_clock)
    at_exit = [f for f in result.fills if f.timestamp == exit_clock]
    assert sum(f.qty for f in at_exit) <= 1.
    assert result.positions.iloc[-1, 0] == pytest.approx(1. + sum(f.qty * f.side.sign for f in at_exit))
    assert result.equity.iloc[-1] == pytest.approx(1000. - sum(f.fee for f in result.fills))


def test_immediate_bracket_and_projected_package_share_actual_gross_capacity():
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    exit_clock = frame.index[2]
    frame.loc[exit_clock, ["high", "volume"]] = 110., 80.
    entry, primary, stop = build_bracket_order_plan(BracketOrderSpec(
        symbol=BTC, side=OrderSide.BUY, entry_timestamp=frame.index[1], exit_timestamp=exit_clock,
        qty=1., take_profit_price=105., stop_loss_price=95., exit_tif=TimeInForce.IOC,
    )).orders
    sibling = replace(stop, order_type=OrderType.LIMIT, price=95., trigger_price=None)
    market = OrderIntent(exit_clock, BTC, OrderSide.BUY, OrderType.MARKET, 1.,
                         tif=TimeInForce.IOC, tag="independent")
    atomic_candidate = replace(market, tag="grouped", metadata={
        "package_type": "basket_package", "package_id": "grouped",
    })
    projection = simulate_nautilus_order_package_depth(
        (entry, primary, sibling, market, atomic_candidate), {BTC: frame},
        NautilusExecutionDepthConfig(all_or_none_packages=True, max_participation_rate=.025),
        _native_lifecycle=True,
    )
    assert projection.package_report["status"].tolist() == ["accepted"]
    result = _adapter().run_order_packages({BTC: frame}, projection.orders)
    assert [(f.timestamp, f.side, f.qty, f.price) for f in result.fills] == [
        (frame.index[1], OrderSide.BUY, 1., 100.),
        (exit_clock, OrderSide.BUY, 1., 100.),
        (exit_clock, OrderSide.SELL, 1., 100.),
    ]
    refusal, = result.metadata["nautilus_order_refusals"]
    assert (refusal["tag"], refusal["reason"]) == ("independent", "no_queue_capacity")
    assert result.positions.iloc[-1, 0] == 1.
    assert result.equity.iloc[-1] == pytest.approx(999.946)


def _manual_legacy_ioc_bracket(frame):
    entry, primary, stop = build_bracket_order_plan(BracketOrderSpec(
        symbol=BTC, side=OrderSide.BUY, entry_timestamp=frame.index[1], exit_timestamp=frame.index[2],
        qty=1., take_profit_price=105., stop_loss_price=95., exit_tif=TimeInForce.IOC,
    )).orders
    return entry, primary, replace(stop, order_type=OrderType.LIMIT, price=95., trigger_price=None)


@pytest.mark.parametrize("base_depth", [None, 100_000.])
def test_live_depth_keeps_admitted_package_book_after_native_denial(base_depth):
    pytest.importorskip("nautilus_trader")
    frame = _bars().assign(volume=1e8)
    frame.loc[frame.index[2], "high"] = 110.
    def sell(tag, quantity):
        return OrderIntent(frame.index[2], BTC, OrderSide.SELL, OrderType.MARKET, quantity,
                           tif=TimeInForce.IOC, tag=tag,
                           metadata={"package_type": "basket_package", "package_id": tag})

    grouped = (sell("denied", 100_000.), sell("small", 1.), sell("later", 3.))
    projection = simulate_nautilus_order_package_depth(
        (*_manual_legacy_ioc_bracket(frame), *grouped), {BTC: frame},
        NautilusExecutionDepthConfig(
            all_or_none_packages=True, depth_model="synthetic_book", synthetic_levels=3,
            synthetic_base_depth_qty=base_depth,
        ), _native_lifecycle=True,
    )
    assert projection.package_report["status"].tolist() == ["accepted"] * 3
    result = _adapter().run_order_packages({BTC: frame}, projection.orders)
    binding = result.metadata["package_order_map"].set_index("tag")
    denied = binding.loc["denied", "client_order_id"]
    assert result.metadata["orders_report"].loc[denied, "status"] == "DENIED"
    assert [(f.side, f.qty, f.price) for f in result.fills] == [
        (OrderSide.BUY, 1., 100.), (OrderSide.SELL, 1., 100.), (OrderSide.SELL, 3., 100.),
    ]
    assert result.positions.iloc[-1, 0] == -3.
    assert result.equity.iloc[-1] == pytest.approx(999.91)


@pytest.mark.parametrize("resting", [False, True])
def test_unbound_order_cannot_join_an_active_package_depth_budget(resting):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    frame.loc[frame.index[2], ["high", "volume"]] = (110., 160. if resting else 40.)
    bracket = _manual_legacy_ioc_bracket(frame)
    config = NautilusExecutionDepthConfig(max_participation_rate=.025)
    planned = simulate_nautilus_order_package_depth(
        bracket, {BTC: frame}, config, _native_lifecycle=True,
    ).orders
    raw = OrderIntent(
        frame.index[1 if resting else 2], BTC, OrderSide.BUY, OrderType.LIMIT if resting else OrderType.MARKET,
        1., price=90. if resting else None, tif=TimeInForce.GTC if resting else TimeInForce.IOC,
    )
    with pytest.raises(ValueError, match="common package preflight") as refusal:
        _adapter().run_order_packages({BTC: frame}, (*planned, raw))
    assert not hasattr(refusal.value, "quantbt_nautilus_partial")
    bound = simulate_nautilus_order_package_depth(
        (*bracket, raw), {BTC: frame}, config, _native_lifecycle=True,
    )
    result = _adapter().run_order_packages({BTC: frame}, bound.orders)
    assert result.positions.iloc[-1, 0] == 0.
    assert result.equity.iloc[-1] == pytest.approx(999.964)


@pytest.mark.parametrize("padding", [0, 3])
def test_joining_preflight_outputs_cannot_bypass_a_bound_depth_roster(padding):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    clock = frame.index[2]
    frame.loc[clock, ["high", "volume"]] = (110., 40.)
    data = {BTC: frame}
    bracket = _manual_legacy_ioc_bracket(frame)
    follow = OrderIntent(clock, BTC, OrderSide.BUY, OrderType.MARKET, 1., tif=TimeInForce.IOC)
    config = NautilusExecutionDepthConfig(max_participation_rate=.025)
    main = simulate_nautilus_order_package_depth(bracket, data, config, _native_lifecycle=True)
    before_history = replace(follow, timestamp=frame.index[0] - pd.Timedelta(hours=1))
    independent = simulate_nautilus_order_package_depth(
        (before_history,) * padding + (follow,), data, config, _native_lifecycle=True,
    )
    assert independent.orders[0].metadata["depth_order_index"] == padding
    with pytest.raises(ValueError, match="same roster and bars") as refusal:
        _adapter().run_order_packages(data, main.orders + independent.orders)
    assert not hasattr(refusal.value, "quantbt_nautilus_partial")

    joined = simulate_nautilus_order_package_depth((*bracket, follow), data, config, _native_lifecycle=True)
    result = _adapter().run_order_packages(data, joined.orders)
    assert result.positions.iloc[-1, 0] == 0.
    assert result.equity.iloc[-1] == pytest.approx(999.964)


@pytest.mark.parametrize("change_bound_volume", [False, True])
def test_shared_depth_preflight_binds_the_observed_bar_before_posting(change_bound_volume):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    frame.loc[frame.index[2], ["high", "volume"]] = (110., 80.)
    group = OrderIntent(
        frame.index[2], BTC, OrderSide.BUY, OrderType.MARKET, 2., tif=TimeInForce.IOC,
        metadata={"package_type": "basket_package", "package_id": "group"},
    )
    admitted = simulate_nautilus_order_package_depth(
        (*_manual_legacy_ioc_bracket(frame), group), {BTC: frame},
        NautilusExecutionDepthConfig(max_participation_rate=.025, all_or_none_packages=True),
        _native_lifecycle=True,
    )
    assert admitted.package_report["status"].tolist() == ["accepted"]
    updated = frame.copy()
    updated.loc[updated.index[2 if change_bound_volume else 4], "volume"] = 40.
    if change_bound_volume:
        with pytest.raises(ValueError, match="same roster and bars") as refusal:
            _adapter().run_order_packages({BTC: updated}, admitted.orders)
        assert not hasattr(refusal.value, "quantbt_nautilus_partial")
    else:
        result = _adapter().run_order_packages({BTC: updated}, admitted.orders)
        assert result.positions.iloc[-1, 0] == 3.
        assert result.equity.iloc[-1] == pytest.approx(999.946)


def test_projected_groups_cannot_drop_the_orders_that_bind_their_shared_depth():
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    frame.loc[frame.index[2], ["high", "volume"]] = (110., 80.)
    group = OrderIntent(
        frame.index[2], BTC, OrderSide.BUY, OrderType.MARKET, 2., tif=TimeInForce.IOC,
        metadata={"package_type": "basket_package", "package_id": "group"},
    )
    admitted = simulate_nautilus_order_package_depth(
        (*_manual_legacy_ioc_bracket(frame), group), {BTC: frame},
        NautilusExecutionDepthConfig(max_participation_rate=.025, all_or_none_packages=True),
        _native_lifecycle=True,
    )
    projected_only = tuple(order for order in admitted.orders if order.metadata["depth_status"] == "filled")
    assert len(projected_only) == 2
    with pytest.raises(ValueError, match="same roster and bars") as refusal:
        _adapter().run_order_packages({BTC: frame}, projected_only)
    assert not hasattr(refusal.value, "quantbt_nautilus_partial")


@pytest.mark.parametrize("kind", [OrderType.STOP_MARKET, OrderType.STOP_LIMIT])
@pytest.mark.parametrize("tif", [TimeInForce.IOC, TimeInForce.FOK, TimeInForce.GTC])
def test_projected_conditional_tif_respects_the_effective_bar(kind, tif):
    pytest.importorskip("nautilus_trader")
    frame = _bars().assign(volume=1e8)
    frame.loc[frame.index[2:4], "low"] = 89.
    order = OrderIntent(frame.index[2], BTC, OrderSide.SELL, kind, 1.,
                        trigger_price=95., price=90. if kind is OrderType.STOP_LIMIT else None, tif=tif)
    planned = simulate_nautilus_order_package_depth(
        (_entry(frame, BTC), order), {BTC: frame}, _native_lifecycle=True,
    ).orders
    result = _adapter().run_order_packages({BTC: frame}, planned)
    if tif is TimeInForce.GTC:
        assert [(f.timestamp, f.side) for f in result.fills] == [
            (frame.index[1], OrderSide.BUY), (frame.index[3], OrderSide.SELL),
        ]
        assert result.positions.iloc[-1, 0] == 0.
    else:
        assert [(f.timestamp, f.side) for f in result.fills] == [(frame.index[1], OrderSide.BUY)]
        assert result.positions.iloc[-1, 0] == 1.
        assert result.equity.iloc[-1] == pytest.approx(999.982)
        assert result.metadata["orders_report"]["status"].tolist() == ["FILLED", "CANCELED"]


@pytest.mark.parametrize("tif", [TimeInForce.IOC, TimeInForce.FOK, TimeInForce.GTC])
@pytest.mark.parametrize("later", [False, True])
def test_depth_readback_uses_bound_tif_to_verify_the_receipt_clock(tif, later):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    frame.loc[frame.index[2], ["high", "close"]] = 110.
    source, tp, _ = _manual_legacy_ioc_bracket(frame)
    projected = simulate_nautilus_order_package_depth(
        (source, replace(tp, tif=tif)), {BTC: frame}, _native_lifecycle=True,
    )
    result = _adapter().run_order_packages(
        {BTC: frame}, projected.orders, params={"nautilus_depth_order_report": projected.order_report},
    )
    if later:
        facts = result.metadata["nautilus_execution_facts_v1"]
        entry, exit_order = facts.rows
        # Change just the reader's clock witness in the copy under test.
        result = replace(result, metadata={
            **result.metadata, "nautilus_execution_facts_v1": replace(
                facts, rows=(entry, replace(exit_order, timestamp_ns=frame.index[3].value)),
            ),
        })
    report = build_nautilus_depth_execution_report(result)
    exit_status = "clock_diff" if later and tif is not TimeInForce.GTC else "native_lifecycle"
    assert report["comparison_status"].tolist() == ["matched", exit_status]


@pytest.mark.parametrize("tif", [TimeInForce.IOC, TimeInForce.FOK, TimeInForce.GTC])
@pytest.mark.parametrize("quantity", [1., .5, 1.25])
def test_depth_readback_validates_actual_quantity_against_the_native_submission(tif, quantity):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    frame.loc[frame.index[2], ["high", "close"]] = 110.
    entry, tp, _ = _manual_legacy_ioc_bracket(frame)
    projected = simulate_nautilus_order_package_depth(
        (entry, replace(tp, tif=tif)), {BTC: frame}, _native_lifecycle=True,
    )
    result = _adapter().run_order_packages(
        {BTC: frame}, projected.orders, params={"nautilus_depth_order_report": projected.order_report},
    )
    facts = result.metadata["nautilus_execution_facts_v1"]
    filled_entry, filled_exit = facts.rows
    readback = replace(result, metadata={
        **result.metadata, "nautilus_execution_facts_v1": replace(
            facts, rows=(filled_entry, replace(filled_exit, signed_quantity=-quantity)),
        ),
    })
    report = build_nautilus_depth_execution_report(readback)
    mismatch = quantity > 1. or (tif is TimeInForce.FOK and quantity != 1.)
    assert report["comparison_status"].tolist() == [
        "matched", "quantity_diff" if mismatch else "native_lifecycle",
    ]


def test_depth_readback_adds_multiple_exact_fok_receipts_on_the_native_lattice():
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    frame.loc[frame.index[2], ["high", "close"]] = 110.
    entry, tp, _ = _manual_legacy_ioc_bracket(frame)
    projected = simulate_nautilus_order_package_depth(
        (entry, replace(tp, qty=.3, tif=TimeInForce.FOK)), {BTC: frame}, _native_lifecycle=True,
    )
    result = _adapter().run_order_packages(
        {BTC: frame}, projected.orders, params={"nautilus_depth_order_report": projected.order_report},
    )
    facts = result.metadata["nautilus_execution_facts_v1"]
    filled_entry, filled_exit = facts.rows
    split = replace(facts, rows=(filled_entry, replace(filled_exit, signed_quantity=-.1),
                    replace(filled_exit, signed_quantity=-.2, trade_id=filled_exit.trade_id + "-next")),
                    observed_count=3)
    readback = replace(result, metadata={**result.metadata, "nautilus_execution_facts_v1": split})
    report = build_nautilus_depth_execution_report(readback)
    assert report["comparison_status"].tolist() == ["matched", "native_lifecycle"]
    assert report["receipt_count"].tolist() == [1, 2]


def _vertex_profile(index, version, *, symbols=1, first_open_size=10.):
    opening = tuple((index - pd.Timedelta(hours=1)).as_unit("ns").asi8)
    clock = ChronologicalOHLCV1(opening, "OHLC")
    if version == 1:
        return NautilusCandleExecutionV1(clock, price_ceiling=250., quote_size=16.)
    snapshots = [(10., 10.)] * (symbols * (1 + 4 * (len(index) - 1)))
    snapshots[symbols] = (first_open_size, first_open_size)
    return NautilusCandleExecutionV2(
        clock, price_ceiling=250., liquidity=NautilusVertexLiquidityV1(sizes=tuple(snapshots)),
    )


def _vertex_orders(data, commands, version, *, first_open_size=10.):
    index = next(iter(data.values())).index
    profile = _vertex_profile(index, version, symbols=len(data), first_open_size=first_open_size)
    return QuantBTEndpoint.orders(
        backend="nautilus", execution_contract=profile, report_level="audit", initial_capital=2500.,
        leverage=10., slippage_bps=0., use_funding=False,
    ).simulate(data=data, symbols=list(data), order_commands=commands)


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("expired", [False, True])
def test_vertex_expired_gtd_replacement_leaves_working_order(version, expired):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    frame.loc[frame.index[3], "low"] = 89.
    working = OrderCommand(frame.index[1], symbol=BTC, side=OrderSide.BUY, qty=1., price=90.,
                           order_type=OrderType.LIMIT, order_id="working", tif=TimeInForce.GTC)
    expiry = (frame.index[1] - pd.Timedelta(microseconds=1) if expired
              else frame.index[-1] + pd.Timedelta(microseconds=1))
    replacement = replace(working, timestamp=frame.index[2], order_id="replacement", target_order_id="working",
                          action=OrderAction.REPLACE, price=95., tif=TimeInForce.GTD, expires_at=expiry)
    result = _vertex_orders({BTC: frame}, (working, replacement), version)
    audit = result.metadata["owned_cycle_lifecycle_v1"]
    if expired:
        refusal, = [e for e in audit["events"] if e["status"] == "REJECTED"]
        assert refusal["reason"] == "GTD_EXPIRED_BEFORE_REPLACE"
        assert "working" not in audit["cancel_requests"]
        expected = ("working", 1., 90.)
        assert result.equity.iloc[-1] == pytest.approx(2509.982)
    else:
        assert audit["cancel_requests"]["working"] == "ACK_CANCELED"
        expected = ("replacement", 1., 95.)
        assert result.equity.iloc[-1] == pytest.approx(2504.981)
    assert [(f.order_id, f.qty, f.price) for f in result.fills] == [expected]
    assert result.positions.iloc[-1, 0] == 1.


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("cause", [
    "policy-conflict", "same-policy", "closed-group", "adoption-required",
    "reversal-forbidden", "dormant-change", "dormant-with-peer",
])
def test_vertex_replace_runs_owned_admission_before_canceling(version, cause):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    frame.loc[frame.index[4], "low"] = 89.
    policy = OwnedProtectionV2(take_profit_pct=.30)
    other_policy = OwnedProtectionV2(take_profit_pct=.40)
    entry = OrderCommand(frame.index[1], symbol=BTC, side=OrderSide.BUY, qty=1., order_type=OrderType.MARKET,
                         order_id="entry", tif=TimeInForce.IOC, strategy_id="owner", group_id="cycle",
                         owned_protection=policy)
    working = replace(entry, timestamp=frame.index[2], price=90., order_id="working",
                      order_type=OrderType.LIMIT, tif=TimeInForce.GTC, group_id="fresh", owned_protection=None)
    replacement = replace(working, timestamp=frame.index[3], price=95., order_id="revision",
                          target_order_id="working", action=OrderAction.REPLACE, owned_protection=policy)
    flatten = replace(entry, timestamp=frame.index[2], order_id="flatten", side=OrderSide.SELL,
                      reduce_only=True, owned_protection=None)
    peer = replace(working, price=80., order_id="peer")
    tapes = {
        "policy-conflict": (entry, working, replace(replacement, owned_protection=other_policy)),
        "same-policy": (entry, working, replacement),
        "closed-group": (entry, flatten, working, replace(replacement, group_id="cycle")),
        "adoption-required": (replace(entry, owned_protection=None), working, replacement),
        "reversal-forbidden": (entry, working, replace(replacement, side=OrderSide.SELL, price=105.)),
        "dormant-change": (replace(working, owned_protection=policy), replace(replacement, owned_protection=other_policy)),
        "dormant-with-peer": (replace(working, owned_protection=policy), peer,
                              replace(replacement, owned_protection=other_policy)),
    }
    expected_refusals = {
        "policy-conflict": "POLICY_CONFLICT", "closed-group": "CLOSED_CYCLE",
        "adoption-required": "ADOPTION_REQUIRED", "reversal-forbidden": "REVERSAL_NOT_ALLOWED",
        "dormant-with-peer": "POLICY_CONFLICT",
    }
    result = _vertex_orders({BTC: frame}, tapes[cause], version)
    lifecycle = result.metadata["owned_cycle_lifecycle_v1"]
    last = result.fills[-1]
    if cause in expected_refusals:
        refusal, = [e for e in lifecycle["events"] if e["status"] == "REJECTED"]
        assert (refusal["order_id"], refusal["reason"]) == ("revision", expected_refusals[cause])
        assert "working" not in lifecycle["cancel_requests"]
        assert (last.order_id, last.qty, last.price) == ("working", 1., 90.)
    else:
        assert lifecycle["cancel_requests"]["working"] == "ACK_CANCELED"
        assert (last.order_id, last.qty, last.price) == ("revision", 1., 95.)
    assert result.equity.iloc[-1] == pytest.approx(
        2500. + sum((100. - f.price) * f.qty * f.side.sign - f.fee for f in result.fills)
    )


@pytest.mark.parametrize(("version", "entry_request", "kind"), [
    (1, 1., OrderType.LIMIT), (2, 2., OrderType.MARKET),
])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
def test_vertex_reduce_only_fok_preserves_the_full_lattice_request(version, entry_request, kind, side):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    side_out = OrderSide.SELL if side is OrderSide.BUY else OrderSide.BUY
    entry = OrderCommand(frame.index[1], symbol=BTC, side=side, order_type=OrderType.MARKET, qty=entry_request,
                         order_id="entry", tif=TimeInForce.IOC)
    closing = OrderCommand(frame.index[2], symbol=BTC, side=side_out, order_type=kind, qty=2.,
                           price=100. if kind is OrderType.LIMIT else None,
                           order_id="exit", tif=TimeInForce.FOK, reduce_only=True)
    for requested in (2., 1.):
        result = _vertex_orders({BTC: frame}, (entry, replace(closing, qty=requested)), version, first_open_size=1.)
        if requested == 2.:
            assert [(row.order_id, row.qty) for row in result.fills] == [("entry", 1.)]
            assert result.positions.iloc[-1, 0] == side.sign
            assert result.equity.iloc[-1] == pytest.approx(2499.982)
            refusal, = (event for event in result.metadata["owned_cycle_lifecycle_v1"]["events"]
                        if event["status"] == "REJECTED")
            assert refusal["reason"] == "FOK_REQUIRES_FULL_REDUCE_ONLY_POSITION"
            assert (refusal["requested_quantity"], refusal["eligible_quantity"]) == (2., 1.)
        else:
            assert [(row.order_id, row.qty) for row in result.fills] == [("entry", 1.), ("exit", 1.)]
            assert result.positions.iloc[-1, 0] == 0.
            assert result.equity.iloc[-1] == pytest.approx(2499.964)


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("kind", [OrderType.STOP_MARKET, OrderType.STOP_LIMIT])
def test_vertex_conditional_reduce_only_fok_requires_trigger_authority(version, kind):
    from quantbt.adapters.nautilus.owned_candle import prepare_commands

    index = _bars().index
    close = OrderCommand(index[2], symbol=BTC, side=OrderSide.SELL, qty=2., order_type=kind,
                         price=95. if kind is OrderType.STOP_LIMIT else None, trigger_price=95.,
                         reduce_only=True, tif=TimeInForce.FOK)
    with pytest.raises(NotImplementedError, match="requires MARKET or LIMIT") as error:
        prepare_commands((close,), index, [BTC], {}, _vertex_profile(index, version))
    assert error.value.quantbt_preflight_refusal_v1["native_owner_started"] is False


@pytest.mark.parametrize("model", ["ohlcv_volume_cap", "synthetic_book"])
@pytest.mark.parametrize("cap", [nextafter(.3, 0.), .3, nextafter(.3, 1.)])
def test_immediate_fok_respects_exact_capacity_and_leaves_failed_depth_available(model, cap):
    frame = _bars().assign(volume=cap)
    at = frame.index[1]
    requested = _entry(frame, BTC, .3)
    first = replace(requested, tif=TimeInForce.FOK)
    second = replace(first, qty=.1)
    options = (dict(max_participation_rate=1.) if model == "ohlcv_volume_cap" else
               dict(synthetic_base_depth_qty=cap, synthetic_levels=1))
    projected = simulate_nautilus_order_package_depth((first, second), {BTC: frame},
        NautilusExecutionDepthConfig(depth_model=model, **options))
    assert projected.order_report["timestamp"].tolist() == [at, at]
    if Decimal(str(cap)) < Decimal("0.3"):
        assert projected.order_report["reject_reason"].tolist() == ["fok_requires_full_quantity", ""]
        assert [item.qty for item in projected.orders] == [.1]
    else:
        assert [item.qty for item in projected.orders] == [.3]
        assert projected.order_report.iloc[1]["filled_qty"] == 0.


@pytest.mark.parametrize("model", ["ohlcv_volume_cap", "synthetic_book"])
@pytest.mark.parametrize(("quantity", "capacity", "next_quantity"), [
    (Decimal("0.30000000000000000001"), 1., .8),
    (9_007_199_254_740_993, 1e16, 2e15),
])
@pytest.mark.parametrize("tif", [TimeInForce.FOK, TimeInForce.IOC])
def test_immediate_full_quantity_policy_checks_representable_amount(model, quantity, capacity, next_quantity, tif):
    frame = _bars().assign(volume=capacity)
    first = replace(_entry(frame, BTC, quantity), tif=tif, tag="exact_request")
    second = replace(first, qty=next_quantity, tag="next")
    options = (dict(max_participation_rate=1.) if model == "ohlcv_volume_cap" else
               dict(synthetic_base_depth_qty=capacity, synthetic_levels=1))
    projected = simulate_nautilus_order_package_depth(
        (first, second), {BTC: frame},
        NautilusExecutionDepthConfig(depth_model=model, allow_partial_fills=False, **options),
    )
    assert projected.order_report["status"].tolist() == ["rejected", "filled"]
    reason = "fok_requires_full_quantity" if tif is TimeInForce.FOK else "insufficient_queue_capacity"
    assert projected.order_report["reject_reason"].tolist() == [reason, ""]
    assert [(row.tag, row.qty) for row in projected.orders] == [("next", next_quantity)]


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("invalid_parent", ["foreign", "working", "child", "grandchild", None])
def test_vertex_replace_checks_parent_before_canceling_the_working_order(version, invalid_parent):
    pytest.importorskip("nautilus_trader")
    frame, other = _bars(), _bars(200.)
    frame.loc[frame.index[3], "low"] = 89.
    working = OrderCommand(frame.index[1], symbol=BTC, side=OrderSide.BUY, qty=1., price=90.,
                           order_type=OrderType.LIMIT, order_id="working", tif=TimeInForce.GTC)
    foreign = replace(working, symbol=ETH, order_id="foreign", price=150.)
    child = replace(working, side=OrderSide.SELL, price=105., order_id="child",
                    reduce_only=True, parent_order_id="working", activation_policy="on_parent_first_fill")
    grandchild = replace(child, price=110., order_id="grandchild", parent_order_id="child")
    replacement = replace(
        working, timestamp=frame.index[2], order_id="replacement", target_order_id="working",
        action=OrderAction.REPLACE, price=95., parent_order_id=invalid_parent,
        activation_policy="on_parent_first_fill" if invalid_parent else "immediate",
    )
    result = _vertex_orders({BTC: frame, ETH: other}, (working, foreign, child, grandchild, replacement), version)
    lifecycle = result.metadata["owned_cycle_lifecycle_v1"]
    if invalid_parent:
        rejected, = [e for e in lifecycle["events"] if e["status"] == "REJECTED"]
        reason = ("PARENT_DEPENDENCY_CYCLE" if invalid_parent in {"child", "grandchild"}
                  else "PARENT_OWNER_OR_ID")
        assert (rejected["order_id"], rejected["reason"]) == ("replacement", reason)
        assert "working" not in lifecycle["cancel_requests"]
        assert [(row.order_id, row.qty, row.price) for row in result.fills] == [("working", 1., 90.)]
    else:
        assert lifecycle["cancel_requests"]["working"] == "ACK_CANCELED"
        assert [(row.order_id, row.qty, row.price) for row in result.fills] == [("replacement", 1., 95.)]


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("quantity", [1., 2.])
def test_vertex_replace_fok_refusal_leaves_the_working_protection(version, quantity):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    frame.loc[frame.index[3], "high"] = 111.
    entry = OrderCommand(frame.index[1], symbol=BTC, side=OrderSide.BUY,
                         order_type=OrderType.MARKET, order_id="entry", qty=1., tif=TimeInForce.IOC)
    working = replace(entry, side=OrderSide.SELL, order_id="tp", reduce_only=True,
                      order_type=OrderType.LIMIT, price=105., tif=TimeInForce.GTC)
    replacement = replace(working, timestamp=frame.index[2], order_id="close", target_order_id="tp",
                          action=OrderAction.REPLACE, order_type=OrderType.MARKET, price=None,
                          tif=TimeInForce.FOK, qty=quantity)
    result = _vertex_orders({BTC: frame}, (entry, working, replacement), version)
    lifecycle = result.metadata["owned_cycle_lifecycle_v1"]
    if quantity == 2.:
        refusal, = [e for e in lifecycle["events"] if e["status"] == "REJECTED"]
        assert refusal["reason"] == "FOK_REQUIRES_FULL_REDUCE_ONLY_POSITION"
        assert (refusal["requested_quantity"], refusal["eligible_quantity"]) == (2., 1.)
        assert "tp" not in lifecycle["cancel_requests"]
        assert result.equity.iloc[-1] == pytest.approx(2505. - .018 - .021)
        expected_close = ("tp", 1., 105.)
    else:
        assert lifecycle["cancel_requests"]["tp"] == "ACK_CANCELED"
        assert result.equity.iloc[-1] == pytest.approx(2499.964)
        expected_close = ("close", 1., 100.)
    assert [(fill.order_id, fill.qty, fill.price) for fill in result.fills] == [
        ("entry", 1., 100.), expected_close,
    ]
    assert result.positions.iloc[-1, 0] == 0.


@pytest.mark.parametrize("version", [1, 2])
def test_vertex_replace_waiting_fok_uses_inventory_at_actual_activation(version):
    pytest.importorskip("nautilus_trader")
    frame = _bars()
    frame.loc[frame.index[3], "low"] = 89.
    working = OrderCommand(frame.index[1], symbol=BTC, side=OrderSide.BUY, qty=1., price=80.,
                           order_type=OrderType.LIMIT, order_id="working", tif=TimeInForce.GTC)
    parent = replace(working, price=90., order_id="parent")
    replacement = replace(working, timestamp=frame.index[2], order_id="close", target_order_id="working",
                          action=OrderAction.REPLACE, side=OrderSide.SELL, reduce_only=True,
                          order_type=OrderType.MARKET, price=None, tif=TimeInForce.FOK,
                          parent_order_id="parent", activation_policy="on_parent_first_fill")
    result = _vertex_orders({BTC: frame}, (working, parent, replacement), version)
    lifecycle = result.metadata["owned_cycle_lifecycle_v1"]
    assert lifecycle["cancel_requests"]["working"] == "ACK_CANCELED"
    assert not [event for event in lifecycle["events"] if event["status"] == "REJECTED"]
    assert [(fill.order_id, fill.qty) for fill in result.fills] == [("parent", 1.), ("close", 1.)]
    assert result.fills[0].timestamp == result.fills[1].timestamp
    assert result.fees.sum() > 0.
    assert result.positions.iloc[-1, 0] == 0.
