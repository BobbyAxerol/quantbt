"""Shared capital must follow first contact on synchronous V4/V5 paths."""

from dataclasses import replace
from fractions import Fraction
from math import inf, nextafter

import pytest

from quantbt import OrderType

from .test_r3_b_chronology import _Schedule, _command, _endpoint, _market


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("symbols", ["XY", "YX"])
@pytest.mark.parametrize("tape", ["XY", "YX"])
@pytest.mark.parametrize("route", ["orders", "strategy"])
@pytest.mark.parametrize("first", ["X", "Y"])
@pytest.mark.parametrize("case", ["collision", "interpolation", "tie"])
def test_intermarket_priority(backend, version, symbols, tape, route, first, case):
    other = "Y" if first == "X" else "X"
    flat = (100,) * 4
    if case == "collision":
        prices = {first: nextafter(10.0, inf), other: 10.0}
        lows = dict.fromkeys(symbols, 9.5)
        quantity = {"X": 600, "Y": 700}
        close = 11
    else:
        prices = {first: 99.0 if case == "tie" else nextafter(99.0, inf), other: 99.75}
        lows = {first: 98.0, other: 99.5}
        quantity = {"X": 60, "Y": 70}
        close = 100
    data = {
        s: _market(flat, flat, (100, 100, lows[s], close), (close,) * 4)
        for s in symbols
    }
    times = {s: (100 - Fraction(p)) / (100 - Fraction(lows[s])) for s, p in prices.items()}
    if case == "tie":
        assert times[first] == times[other]
        winner = tape[0]
    else:
        assert times[first] < times[other]
        winner = first
    commands = [
        replace(
            _command(data[s], 1, s, kind=OrderType.LIMIT, price=prices[s], qty=quantity[s]),
            symbol=s,
        )
        for s in tape
    ]
    selected = (
        {"order_commands": commands}
        if route == "orders"
        else {"strategy": _Schedule(commands, data[first].index)}
    )
    out = _endpoint(data[first], version, backend, route=route).simulate(
        data=data, symbols=list(symbols), **selected
    )
    assert [(f.order_id, f.qty, f.price) for f in out.fills] == [
        (winner, quantity[winner], prices[winner])
    ]
    assert out.equity.iloc[-1] == pytest.approx(
        1000 + quantity[winner] * (close - prices[winner]), abs=1e-10
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("symbols", ["XYZ", "ZYX"])
@pytest.mark.parametrize("tape", ["XYZ", "XZY", "YZX", "ZYX"])
@pytest.mark.parametrize("side", [1, -1])
def test_first_fill_does_not_break_a_later_shared_tie(backend, version, symbols, tape, side):
    from quantbt import OrderSide

    # X touches just before halfway. Y and Z both touch at halfway.
    # Rounding their intermediate marks cannot change their FIFO order.
    distances = {"X": 2.0, "Y": 0.5, "Z": 1.0}
    flat = (100,) * 4
    data, prices = {}, {}
    for s in symbols:
        extreme = 100 - side * distances[s]
        prices[s] = (100 + extreme) / 2
        bar = (100, max(100, extreme), min(100, extreme), 100)
        data[s] = _market(flat, flat, bar, flat)
    prices["X"] = nextafter(prices["X"], 100)
    commands = []
    for s in tape:
        order = _command(
            data[s], 1, s, kind=OrderType.LIMIT, price=prices[s], qty=40,
            side=OrderSide.BUY if side == 1 else OrderSide.SELL,
        )
        commands.append(replace(order, symbol=s))
    out = _endpoint(data["X"], version, backend).simulate(
        data=data, symbols=list(symbols), order_commands=commands
    )
    winners = ["X", next(s for s in tape if s != "X")]
    assert [(f.order_id, f.price) for f in out.fills] == [(s, prices[s]) for s in winners]
    expected = sum(Fraction(side * 40) * (100 - Fraction(prices[s])) for s in winners)
    assert out.equity.iloc[-1] == pytest.approx(float(1000 + expected), abs=1e-10)
