"""Independent public execution oracles for non-binary decimal lot grids."""
from decimal import Decimal
import math
from itertools import product

import pandas as pd
import pytest

from quantbt import (
    IntrabarIntentTape,
    ChronologicalOHLCV1, CloseIngressOHLCV1, OrderCommand, OrderSide, OrderType,
    QuantBTEndpoint, TimeInForce,
)
from quantbt.core.candle_capacity import CandleFillCapacityV1

CALENDAR = pd.date_range("2026-02-01", periods=5, freq="h", tz="UTC")
OPENS = tuple(map(int, (CALENDAR - pd.Timedelta("50min")).asi8))
RUNTIMES = tuple(product(("python", "rust"), (ChronologicalOHLCV1, CloseIngressOHLCV1)))
SYMBOL = "X"


def order(name, side, qty, tif=TimeInForce.GTC, **kwargs):
    return OrderCommand(timestamp=CALENDAR[1], order_id=name, symbol=SYMBOL, side=side,
                        order_type=OrderType.LIMIT, price=100., qty=float(qty), tif=tif, **kwargs)


def replay(runtime, orders, cap, step, **kwargs):
    backend, clock = runtime
    capacity = CandleFillCapacityV1(tuple((float(q),) for q in (0, cap, 20, 20, 20)))
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(OPENS, "OHLC", fill_capacity=capacity), input_mode="orders",
        backend=backend, profile="audit", initial_capital=1000., leverage=5.,
        maintenance_ratio=.05, fee_rate=.001, slippage_bps=0., use_funding=False,
        qty_step=step, **kwargs,
    )
    data = pd.DataFrame(100., index=CALENDAR, columns=["open", "high", "low", "close", "volume"])
    return endpoint.simulate(data=data, order_commands=orders, symbols=[SYMBOL])


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
def test_remaining_lot_at_exact_capacity(runtime, side):
    orders = (order("first", side, 10), order("last", side, .1, TimeInForce.FOK))
    result = replay(runtime, orders, 10.1, .1)
    assert [(f.order_id, f.qty, f.timestamp) for f in result.fills] == [
        ("first", 10., CALENDAR[1]), ("last", .1, CALENDAR[1])]
    assert result.equity.iloc[-1] == pytest.approx(998.99)


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
def test_minimum_at_decimal_boundary(runtime, side):
    result = replay(runtime, [order("min", side, .29)], 1, .01, min_notional=29.)
    assert [(f.order_id, f.qty) for f in result.fills] == [("min", .29)]


@pytest.mark.parametrize("backend,prepared", [
    ("reference", False), ("numba", False), ("rust", False), ("numba", True), ("rust", True),
])
@pytest.mark.parametrize("minimum,accepted", [(29., True), (29.000000000000004, False)])
def test_intrabar_minimum(backend, prepared, minimum, accepted):
    from tests.q12116.test_intrabar_literal_dual_touch import market_frame, SYMBOL as PERP

    endpoint = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OLHC", backend=backend, tick_size=1., qty_step=.01, min_notional=minimum,
        initial_capital=1000., leverage=1., fee_rate=.001, maintenance_ratio=0.,
        slippage_bps=0., use_funding=False,
    )
    intent = IntrabarIntentTape.from_arrays(entry_side=[1, 0, 0, 0], entry_size=[.29, 0, 0, 0])
    inputs = dict(data=market_frame(), symbols=[PERP])
    result = (endpoint.prepare_intrabar(**inputs).run(intent) if prepared
              else endpoint.simulate(**inputs, intent=intent))
    assert len(result.fills) == int(accepted)
    assert result.equity.iloc[-1] == pytest.approx(1000.261 if accepted else 1000.)


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("qty,step,min_qty,min_notional,accepted", [
    (.33, .03, .33, 0., True),
    (.3, .1, 0., 30.000000000000004, False),
    (.3, .1, .30000000000000004, 0., False),
])
def test_minimum_uses_lots_not_the_rounded_product(runtime, qty, step, min_qty, min_notional, accepted):
    result = replay(runtime, [order("edge", OrderSide.BUY, qty)], 1., step,
                    min_qty=min_qty, min_notional=min_notional)
    assert len(result.fills) == int(accepted)


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("cap", ["10.099999999", "10.1", "10.19", "10.2"])
def test_remaining_lots_split_across_ioc_and_rest(runtime, cap):
    orders = (order("first", OrderSide.SELL, 10.),
              order("partial", OrderSide.SELL, .3, TimeInForce.IOC),
              order("rest", OrderSide.SELL, .2))
    result = replay(runtime, orders, cap, .1)
    lots = (Decimal(cap) - 10) // Decimal(".1")
    filled = Decimal(".1") * lots
    expected = [("first", 1, 10.)]
    if lots:
        expected.append(("partial", 1, float(filled)))
    expected.append(("rest", 2, .2))
    assert [(f.order_id, CALENDAR.get_loc(f.timestamp), f.qty) for f in result.fills] == expected
    final = Decimal("10.2") + filled
    assert result.positions.iloc[-1, 0] == pytest.approx(float(-final))
    assert result.equity.iloc[-1] == pytest.approx(float(1000 - final / 10))


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("minimum,accepted", [(29., True), (29.000000000000004, False)])
def test_replacement_minimum_matches_commit_and_retains_old_on_rejection(runtime, minimum, accepted):
    from dataclasses import replace
    from quantbt.core.orders import OrderAction

    old = replace(order("old", OrderSide.BUY, 1.), price=95.)
    new = replace(order("new", OrderSide.BUY, .29, TimeInForce.FOK),
                  timestamp=CALENDAR[2], action=OrderAction.REPLACE, target_order_id="old")
    result = replay(runtime, (old, new), 1., .01, min_notional=minimum)
    assert [f.order_id for f in result.fills] == (["new"] if accepted else [])
    journal = result.metadata["chronology_lifecycle_v1"]
    assert ("replace" in set(journal.event_name)) == accepted


def test_decimal_minimum_sweep_across_scales_and_multipliers():
    from quantbt.core.intrabar_kernel import _quantize_requested_quantity_numba
    from quantbt.core.quantity_request import quantize_requested_quantity_v2

    for n, step, price, multiplier in product(
            (1, 3, 11, 29, 97), (".01", ".03", ".1", "1", ".000001"),
            ("1", "100", "25.7"), ("1", ".1", "10")):
        quantity = n * Decimal(step)
        minimum = float(quantity * Decimal(price) * Decimal(multiplier))
        args = (float(quantity), float(price), float(multiplier), float(step), float(quantity))
        for model in (quantize_requested_quantity_v2, _quantize_requested_quantity_numba):
            assert model(*args, minimum) == n * float(step)
            assert model(*args, math.nextafter(minimum, math.inf)) == 0.


@pytest.mark.parametrize('runtime', [*RUNTIMES, "reference", "numba", "rust"])
@pytest.mark.parametrize("qty,step,notional", [(.3, .1, 30.), (.29, .01, 29.)])
@pytest.mark.parametrize('cost', [0., .001])
@pytest.mark.parametrize("funded", [True, False])
def test_margin_on_decimal_lattice(runtime, qty, step, notional, cost, funded):
    cash = notional + notional * cost
    config = dict(initial_capital=cash if funded else math.nextafter(cash, 0.), leverage=1.,
                  maintenance_ratio=.05, fee_rate=cost, slippage_bps=0., use_funding=False, qty_step=step)
    data = pd.DataFrame(100., index=CALENDAR, columns=["open", "high", "low", "close", "volume"])
    if isinstance(runtime, tuple):
        backend, clock = runtime
        endpoint = QuantBTEndpoint.event_driven_chronological(
            chronology=clock(OPENS, "OHLC"), input_mode="orders", backend=backend, profile="audit", **config)
        result = endpoint.simulate(data=data, order_commands=[order("test", OrderSide.BUY, qty)], symbols=[SYMBOL])
    else:
        endpoint = QuantBTEndpoint.intrabar_bracket_chronological(path="OHLC", backend=runtime, **config)
        intent = IntrabarIntentTape.from_arrays(entry_side=[1,0,0,0,0],entry_size=[qty,0,0,0,0])
        result = endpoint.simulate(data=data, symbols=[SYMBOL], intent=intent)
    assert len(result.fills) == int(funded)
    assert result.equity.iloc[-1] == pytest.approx(notional if funded else config["initial_capital"])
    assert result.fees.sum() == pytest.approx(notional * cost if funded else 0.)


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("funded", [True, False])
def test_fok_replacement_margin_changes_only_if_full_volume_is_admitted(runtime, funded):
    from dataclasses import replace
    from quantbt.core.orders import OrderAction

    old = replace(order("rest", OrderSide.BUY, .1), price=90.)
    new = replace(order("replace", OrderSide.BUY, .3, TimeInForce.FOK), timestamp=CALENDAR[2],
                  action=OrderAction.REPLACE, target_order_id="rest")
    backend, clock = runtime
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(OPENS, "OLHC"), input_mode="orders", backend=backend, profile="audit",
        initial_capital=30. if funded else math.nextafter(30., 0.), leverage=1.,
        maintenance_ratio=.05, fee_rate=0., slippage_bps=0., use_funding=False, qty_step=.1)
    data = pd.DataFrame(100., index=CALENDAR, columns=["open", "high", "low", "close", "volume"])
    data.loc[CALENDAR[3], "low"] = 90.
    result = endpoint.simulate(data=data, order_commands=[old, new], symbols=[SYMBOL])
    assert [(f.order_id, f.price) for f in result.fills] == (
        [("replace", 100.)] if funded else [("rest", 90.)])
    assert result.equity.iloc[-1] == pytest.approx(30. if funded else 31.)


@pytest.mark.parametrize("runtime", [*RUNTIMES, "reference", "numba", "rust"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("funded", [False, True])
@pytest.mark.parametrize("qty,step,slip_bps,rate", [
    (.29, .01, 0, 0.), (.3, .1, 0, 0.), (1., 1., 100, 1/64),
])
def test_first_mark_must_survive_maintenance(runtime, side, funded, qty, step, slip_bps, rate):
    """A flat candle cannot move a funded account into liquidation by changing math."""
    q = Decimal(str(qty))
    trade_price = Decimal(100) + Decimal(side * slip_bps) / 100
    mm = q * 100 / 8
    fee = trade_price * q * Decimal(rate)
    required = float(mm + fee + side * q * (trade_price - 100))
    cash = math.nextafter(required, math.inf) if funded else required
    config = dict(initial_capital=cash, leverage=10., maintenance_ratio=.125, fee_rate=rate,
                  slippage_bps=slip_bps, use_funding=False, qty_step=step)
    data = pd.DataFrame(100., index=CALENDAR, columns=["open", "high", "low", "close", "volume"])
    if isinstance(runtime, tuple):
        backend, clock = runtime
        endpoint = QuantBTEndpoint.event_driven_chronological(
            chronology=clock(OPENS, "OLHC"), input_mode="orders", backend=backend,
            profile="audit", **config)
        entry = OrderCommand(timestamp=CALENDAR[1], symbol=SYMBOL, order_id="mm-edge",
                             side=OrderSide.BUY if side > 0 else OrderSide.SELL,
                             order_type=OrderType.MARKET, qty=qty)
        result = endpoint.simulate(data=data, order_commands=[entry], symbols=[SYMBOL])
    else:
        endpoint = QuantBTEndpoint.intrabar_bracket_chronological(path="OLHC", backend=runtime, **config)
        intent = IntrabarIntentTape.from_arrays(entry_side=[side,0,0,0,0], entry_size=[qty,0,0,0,0])
        result = endpoint.simulate(data=data, symbols=[SYMBOL], intent=intent)
    assert len(result.fills) == int(funded)
    assert result.fees.sum() == (float(fee) if funded else 0.)
    expected = cash - float(fee) - float(side*q*(trade_price-100)) if funded else cash
    assert result.equity.iloc[-1] == expected
    assert expected > float(mm) if funded else expected == required
