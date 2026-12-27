"""First passage must not collapse two distinct prices to one queue instant."""

from math import inf, nextafter

import pandas as pd
import pytest

from quantbt import OrderAction, OrderSide, OrderType
from quantbt.core.funding_clock import FundingEventRates

from .test_r3_b_chronology import FLAT, _command, _market, _run


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("route", ["orders", "strategy"])
@pytest.mark.parametrize("first", ["near", "far"])
@pytest.mark.parametrize("floor", [10.0, 5.0])
def test_first_limit_wins_even_if_fractions_round_together(
    version, backend, route, first, floor
):
    frame = _market(FLAT, FLAT, (100, 100, floor, 100), FLAT)
    near = nextafter(10.0, inf)
    assert (100 - near) / (100 - floor) == 90 / (100 - floor)
    orders = [
        _command(
            frame,
            1,
            name,
            kind=OrderType.LIMIT,
            price=price,
            qty=3 if name == "far" else 1,
            oco_group_id="pair",
        )
        for name, price in [("far", 10.0), ("near", near)]
    ]
    if first == "near":
        orders.reverse()
    out = _run(frame, orders, version, backend, route=route)
    assert [(f.order_id, f.price) for f in out.fills] == [("near", near)]
    assert out.positions.iloc[-1, 0] == 1
    assert out.equity.iloc[-1] == 1090


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("route", ["orders", "strategy"])
@pytest.mark.parametrize("sell", [False, True])
@pytest.mark.parametrize("equal", [False, True])
@pytest.mark.parametrize("oco", [True, False])
def test_price_priority_precedes_fifo_on_a_single_lot(
    backend, version, route, sell, equal, oco
):
    start, end, far = (10.0, 150.0, 28.0) if sell else (100.0, 5.0, 10.0)
    near = far if equal else nextafter(far, start)
    assert (near - start) / (end - start) == (far - start) / (end - start)
    flat = (start,) * 4
    frame = _market(flat, flat, (start, max(start, end), min(start, end), start), flat)
    orders = [
        _command(
            frame,
            1,
            name,
            kind=OrderType.LIMIT,
            price=price,
            side=OrderSide.SELL if sell else OrderSide.BUY,
            oco_group_id="pair" if oco else None,
        )
        for name, price in [("far", far), ("near", near)]
    ]
    out = _run(
        frame, orders, version, backend, route=route, capacity=(0, 0, 1, 1), fee=1 / 256
    )
    assert [(f.order_id, f.price) for f in out.fills] == [
        ("far" if equal else "near", near)
    ]
    assert out.fees.sum() == near / 256
    assert out.positions.iloc[-1, 0] == (-1 if sell else 1)
    assert out.equity.iloc[-1] == pytest.approx(1000 + abs(start - near) - near / 256)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("route", ["orders", "strategy"])
@pytest.mark.parametrize("early", [False, True])
@pytest.mark.parametrize("version", [4, 5])
def test_stop_limit_armed_after_low_crosses_before_or_at_funding(
    backend, route, early, version
):
    # The low precedes activation. On the return from 100 to 10, the
    # exact close touch follows funding. A standing order still precedes
    # the incoming V5 cancel at the same close.
    frame = _market((20,) * 4, (20,) * 4, (20, 100, 8, 10), (20,) * 4)
    price = nextafter(10.0, inf) if early else 10.0
    orders = [
        _command(
            frame, 1, "entry", kind=OrderType.STOP_LIMIT, trigger_price=90, price=price
        )
    ]
    if version == 5:
        orders.append(
            _command(
                frame, 2, "cancel", action=OrderAction.CANCEL, target_order_id="entry"
            )
        )
    rate = FundingEventRates(pd.Series([0.01], index=frame.index[2:3]))
    out = _run(frame, orders, version, backend, "OLHC", route=route, funding=rate)
    assert [(f.order_id, f.price, f.metadata["phase"]) for f in out.fills] == [
        ("entry", price, "PATH" if early else "CLOSE")
    ]
    assert out.positions.iloc[-1, 0] == 1
    assert out.funding.iloc[2] == (0.1 if early else 0.0)
    assert out.equity.iloc[-1] == (1009.9 if early else 1010.0)
