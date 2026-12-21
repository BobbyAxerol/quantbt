"""A first-contact tie after two different fills on a shared margin account."""

from dataclasses import replace
from fractions import Fraction
from math import nextafter

import pytest

from quantbt import OrderSide, OrderType

from .test_r3_b_chronology import FLAT, _Schedule, _command, _endpoint, _market


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("route", ["orders", "strategy"])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("symbols", ["XYZW", "WZYX"])
@pytest.mark.parametrize("tape", ["ZWXY", "WZYX"])
@pytest.mark.parametrize("early_size, accepted", [(12, 4), (30, 3), (40, 2)])
def test_two_passages_then_shared_fifo(
    backend, version, route, path, side, symbols, tape, early_size, accepted
):
    # One ULP towards the open advances Y twice as far as X in path time.
    # W and Z tie exactly at 2/3. Vary only the earlier commitment.
    distances = {"X": 3, "Y": 1.5, "Z": 0.75, "W": 0.375}
    data, prices, times = {}, {}, {}
    for symbol in symbols:
        distance = distances[symbol]
        extreme = 100 - side * distance
        price = 100 - side * (distance * 2 / 3)
        prices[symbol] = nextafter(price, 100) if symbol in "XY" else price
        times[symbol] = (100 - Fraction(prices[symbol])) / (100 - Fraction(extreme))
        bar = (100, max(100, extreme), min(100, extreme), 100)
        data[symbol] = _market(FLAT, FLAT, bar, FLAT)
    assert times["Y"] < times["X"] < times["W"] == times["Z"] == Fraction(2, 3)
    lots = {"X": early_size, "Y": early_size, "Z": 30, "W": 30}
    commands = []
    for symbol in tape:
        command = _command(
            data[symbol],
            1,
            symbol,
            kind=OrderType.LIMIT,
            price=prices[symbol],
            qty=lots[symbol],
            side=OrderSide.BUY if side == 1 else OrderSide.SELL,
        )
        commands.append(replace(command, symbol=symbol))
    args = (
        {"order_commands": commands}
        if route == "orders"
        else {"strategy": _Schedule(commands, data["X"].index)}
    )
    rate = Fraction(1, 10_000)
    result = _endpoint(
        data["X"], version, backend, path, route=route, fee=float(rate)
    ).simulate(data=data, symbols=list(symbols), **args)
    winners = sorted(tape, key=times.get)[:accepted]
    assert [(f.order_id, f.price, f.side.sign * f.qty) for f in result.fills] == [
        (s, prices[s], side * lots[s]) for s in winners
    ]
    nav = Fraction(1000)
    for symbol, fill in zip(winners, result.fills, strict=True):
        price = Fraction(prices[symbol])
        fee = lots[symbol] * price * rate
        assert fill.fee == pytest.approx(float(fee), rel=0, abs=1e-12)
        nav += side * lots[symbol] * (100 - price) - fee
    assert result.equity.iloc[-1] == pytest.approx(float(nav), rel=0, abs=1e-10)
