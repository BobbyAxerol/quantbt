"""Same-source controls for raw and explicitly modeled Nautilus executable prices."""

from dataclasses import replace
from decimal import Decimal

import pytest

from quantbt import BracketOrderSpec, OrderAction, OrderCommand, OrderSide, OrderType, QuantBTEndpoint
from quantbt.adapters.nautilus import owned_candle
from quantbt.metrics.performance import full_report
from tests.q12116.test_nautilus_package_authority import BTC, _bars, _vertex_profile


SIDES = (OrderSide.BUY, OrderSide.SELL)


def candle_case(side, leg, distance):
    data = _bars()
    tick = Decimal(".1")
    sign = int(side.sign)
    take, stop = (Decimal(100) + sign * 5, Decimal(100) - sign * 2)
    if leg == "take":
        field, level = ("high" if sign == 1 else "low"), take
        price = level + sign * distance
    else:
        field, level = ("low" if sign == 1 else "high"), stop
        price = level - sign * distance
    data.loc[data.index[2], field] = float(price)
    spec = BracketOrderSpec(
        BTC, data.index[1], side, 1., take_profit_price=float(take), stop_loss_price=float(stop),
    )
    return data, spec, field, level, price, tick


def run_bracket(data, spec, version, *, policy="strict", level="audit"):
    profile = replace(_vertex_profile(data.index, version), price_grid_policy=policy)
    return QuantBTEndpoint.nautilus_bracket_orders(
        spec=spec, execution_contract=profile, report_level=level, initial_capital=1000., use_funding=False,
    ).simulate(data=data)


def grid_receipt(result, version):
    key = "nautilus_candle_execution_v1" if version == 1 else "nautilus_candle_execution_v2"
    return result.metadata[key]["price_grid"]


@pytest.mark.parametrize("version", (1, 2))
@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("leg", ("take", "stop"))
def test_strict_refuses_off_tick_candle_before_constructing_the_owner(monkeypatch, version, side, leg):
    pytest.importorskip("nautilus_trader")
    actual = owned_candle.require_nautilus()

    def unexpected_account(*args, **kwargs):
        pytest.fail("invalid source quote reached native account construction")

    actual.BacktestEngine = unexpected_account
    monkeypatch.setattr(owned_candle, "require_nautilus", lambda: actual)
    data, spec, field, _, price, tick = candle_case(side, leg, Decimal("-.01"))
    with pytest.raises(ValueError, match="off the instrument tick") as caught:
        run_bracket(data, spec, version)
    receipt = caught.value.quantbt_preflight_refusal_v1
    assert (receipt["reason"], receipt["native_owner_started"]) == ("MARKET_PRICE_OFF_TICK", False)
    assert (receipt["symbol"], receipt["bar_index"], receipt["phase"]) == (BTC, 2, field.upper())
    assert Decimal(receipt["source_price"]) == price
    assert Decimal(receipt["tick_size"]) == tick


@pytest.mark.parametrize("version", (1, 2))
@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("leg", ("take", "stop"))
@pytest.mark.parametrize("case", ("miss", "touch", "through", "projected_miss"))
def test_price_grid_controls_native_effects_and_ledger(version, side, leg, case):
    pytest.importorskip("nautilus_trader")
    distance = {"miss": "-.1", "touch": "0", "through": ".1", "projected_miss": "-.01"}[case]
    data, spec, field, level, price, _ = candle_case(side, leg, Decimal(distance))
    projected = case == "projected_miss"
    policy = "round_to_tick" if projected else "strict"
    result = run_bracket(data, spec, version, policy=policy)
    expected = [(side, 1., 100.)]
    pnl, fees = Decimal(0), Decimal(".018")
    if case != "miss":
        # A resting TP executes at its limit. A stop uses the first executable quote.
        exit_price = price if case == "through" and leg == "stop" else level
        expected.append((OrderSide.SELL if side is OrderSide.BUY else OrderSide.BUY, 1., float(exit_price)))
        fees += exit_price * (Decimal(".0002") if leg == "take" else Decimal(".00018"))
        pnl = (exit_price - 100) * int(side.sign)
    assert [(fill.side, fill.qty, fill.price) for fill in result.fills] == expected
    assert result.fees.sum() == pytest.approx(float(fees))
    assert result.positions.iloc[-1, 0] == (side.sign if case == "miss" else 0.)
    assert result.equity.iloc[-1] == pytest.approx(float(Decimal(1000) + pnl - fees))
    receipt = grid_receipt(result, version)
    assert receipt["policy"] == policy and receipt["projected_vertex_count"] == int(projected)
    assumptions = full_report(result)["ohlcv_execution_assumptions_v1"]
    assert assumptions["price_grid_policy"] == policy
    assert not assumptions["pnl_bounds_established"]
    if projected:
        vertex, = receipt["projected_vertices"]
        assert (vertex["phase"], vertex["symbol"], vertex["bar_index"]) == (field.upper(), BTC, 2)
        assert Decimal(vertex["source_price"]) == price
        assert Decimal(vertex["effective_price"]) == level


@pytest.mark.parametrize("version", (1, 2))
@pytest.mark.parametrize("score", (False, True))
def test_projected_close_is_the_single_mark_for_open_inventory(version, score):
    pytest.importorskip("nautilus_trader")
    data = _bars()
    data.loc[data.index[-1], ["close", "high"]] = [100.06, 101.]
    spec = BracketOrderSpec(BTC, data.index[1], OrderSide.BUY, 1., take_profit_price=105.)
    result = run_bracket(data, spec, version, policy="round_to_tick", level="score" if score else "audit")
    receipt = grid_receipt(result, version)
    assert receipt["projected_vertex_count"] == 1
    assert result.closes.iloc[-1, 0] == 100.1
    assert result.equity.iloc[-1] == pytest.approx(1000.082)
    assert result.positions.iloc[-1, 0] == 1.
    if score:
        assert receipt["projected_vertices"] is None
    else:
        vertex, = receipt["projected_vertices"]
        assert (vertex["phase"], Decimal(vertex["source_price"]), Decimal(vertex["effective_price"])) == (
            "CLOSE", Decimal("100.06"), Decimal("100.1"),
        )


@pytest.mark.parametrize("version", (1, 2))
@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("action", (OrderAction.PLACE, OrderAction.AMEND, OrderAction.REPLACE))
@pytest.mark.parametrize("policy", ("strict", "round_to_tick"))
def test_supplied_order_price_cannot_silently_reprice_or_cancel_working_order(version, side, action, policy):
    pytest.importorskip("nautilus_trader")
    data = _bars()
    resting, off_tick = (90., 99.99) if side is OrderSide.BUY else (110., 100.01)
    if side is OrderSide.BUY:
        data.loc[data.index[-1], "low"] = 89.
    else:
        data.loc[data.index[-1], "high"] = 111.
    first = OrderCommand(
        data.index[1], symbol=BTC, side=side, order_type=OrderType.LIMIT, qty=1., price=resting, order_id="old",
    )
    if action is OrderAction.PLACE:
        commands = (replace(first, price=off_tick, order_id="new"),)
    elif action is OrderAction.AMEND:
        commands = (first, OrderCommand(data.index[2], action=action, target_order_id="old", price=off_tick))
    else:
        commands = (first, replace(first, timestamp=data.index[2], action=action,
                                   target_order_id="old", order_id="new", price=off_tick))
    profile = replace(_vertex_profile(data.index, version), price_grid_policy=policy)
    result = QuantBTEndpoint.orders(
        backend="nautilus", execution_contract=profile, initial_capital=2500., report_level="audit", use_funding=False,
    ).simulate(data={BTC: data}, symbols=[BTC], order_commands=commands)
    lifecycle = result.metadata["owned_cycle_lifecycle_v1"]
    events = lifecycle["events"]
    if policy == "strict":
        rejection, = [e for e in events if e.get("reason") == "ORDER_PRICE_OFF_TICK"]
        assert rejection["field"] == "price"
        assert Decimal(rejection["requested_price"]) == Decimal(str(off_tick))
        assert "old" not in lifecycle["cancel_requests"]
        expected = [] if action is OrderAction.PLACE else [("old", resting)]
    else:
        projection, = [e for e in events if e["kind"] == "price_projection"]
        assert {field: Decimal(value) for field, value in projection["prices"]["price"].items()} == {
            "requested_price": Decimal(str(off_tick)), "effective_price": Decimal(100), "tick_size": Decimal(".1"),
        }
        expected = [("old" if action is OrderAction.AMEND else "new", 100.)]
    assert grid_receipt(result, version)["projected_command_count"] == int(policy == "round_to_tick")
    assert [(fill.order_id, fill.price) for fill in result.fills] == expected
    assert result.positions.iloc[-1, 0] == len(expected) * side.sign
    if not expected:
        assert result.fees.sum() == 0 and result.equity.iloc[-1] == 2500.


@pytest.mark.parametrize("version", (1, 2))
@pytest.mark.parametrize("side", SIDES)
def test_off_tick_stop_trigger_cannot_activate_on_the_rounding_boundary(version, side):
    pytest.importorskip("nautilus_trader")
    data = _bars()
    sign = side.sign
    stop = OrderCommand(
        data.index[1], symbol=BTC, side=side, qty=1., order_type=OrderType.STOP_LIMIT,
        order_id="stop", price=100. + sign, trigger_price=100. + sign * .01,
    )
    profile = _vertex_profile(data.index, version)
    result = QuantBTEndpoint.orders(
        backend="nautilus", execution_contract=profile, initial_capital=2500., report_level="audit", use_funding=False,
    ).simulate(data={BTC: data}, symbols=[BTC], order_commands=(stop,))
    rejected, = [e for e in result.metadata["owned_cycle_lifecycle_v1"]["events"] if e["status"] == "REJECTED"]
    assert (rejected["order_id"], rejected["field"], rejected["reason"]) == (
        "stop", "trigger_price", "ORDER_PRICE_OFF_TICK",
    )
    assert not result.fills and result.equity.iloc[-1] == 2500.


def test_precision_alone_does_not_authorize_off_tick_prices():
    pytest.importorskip("nautilus_trader")
    from types import SimpleNamespace
    from nautilus_trader.model.objects import Price
    from quantbt.adapters.nautilus.price_grid import native_grid_price

    instrument = SimpleNamespace(
        price_increment=Price.from_str(".05"), make_price=lambda value: Price.from_str(str(value)),
    )
    exact, price = native_grid_price(instrument, "104.95")
    assert exact == price.as_decimal() == Decimal("104.95")
    with pytest.raises(ValueError, match="multiple of the instrument tick"):
        native_grid_price(instrument, "104.99")
