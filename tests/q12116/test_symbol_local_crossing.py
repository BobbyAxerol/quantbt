"""Rounded segment fractions must not swap either symbol's first OCO level."""

from dataclasses import replace
from math import inf, nextafter

import pytest

from quantbt import OrderType

from .test_r3_b_chronology import _command, _endpoint, _market


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("symbols", [("X", "Y"), ("Y", "X")])
@pytest.mark.parametrize("reverse", [True, False])
def test_independent_oco_books_do_not_share_their_threshold(
    backend, version, symbols, reverse
):
    data, tape = {}, []
    for symbol, scale in (("X", 1), ("Y", 2)):
        flat = (100 * scale,) * 4
        frame = _market(
            flat, flat, (100 * scale, 100 * scale, 5 * scale, 100 * scale), flat
        )
        data[symbol] = frame
        prices = [10.0 * scale, nextafter(10.0 * scale, inf)]
        for leg in (0, 1):
            order = _command(
                frame,
                1,
                f"{symbol}{leg}",
                kind=OrderType.LIMIT,
                price=prices[leg],
                qty=3 if leg == 0 else 1,
                oco_group_id=symbol,
            )
            tape.append(replace(order, symbol=symbol))
    if reverse:
        tape.reverse()
    out = _endpoint(data["X"], version, backend).simulate(
        data=data, symbols=list(symbols), order_commands=tape
    )
    assert sorted((f.order_id, f.price) for f in out.fills) == [
        ("X1", nextafter(10.0, inf)),
        ("Y1", nextafter(20.0, inf)),
    ]
    assert out.positions.iloc[-1].to_dict() == {"Position_X": 1, "Position_Y": 1}
    assert out.equity.iloc[-1] == 1270.0
