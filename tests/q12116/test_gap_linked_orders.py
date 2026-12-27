"""A price jump is one point. A new child cannot see the path before activation."""

import pytest

from quantbt import OrderSide, OrderType, TimeInForce
from .test_r3_b_chronology import FLAT, _market, _command, _run
from .test_gap_stop_competition import candle


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("depth", [2, 3, 5])
@pytest.mark.parametrize("retrace", [False, True])
def test_gap_skips_stop_entry_limit_then_children_see_only_remaining_ticks(
    backend, version, side, path, depth, retrace
):
    # Open is already past both the stop (104) and its limit (105).
    # A favorable extreme before the first eligible entry is unusable.
    entry, exit_side = (
        (OrderSide.BUY, OrderSide.SELL) if side > 0 else (OrderSide.SELL, OrderSide.BUY)
    )
    frame = _market(
        FLAT, FLAT, candle(side, 11, 16, 4 if retrace else 6, 7), candle(side, -4), FLAT
    )
    orders = [
        _command(
            frame,
            1,
            "break",
            side=entry,
            kind=OrderType.STOP_LIMIT,
            qty=2,
            trigger_price=100 + side * 4,
            price=100 + side * 5,
        )
    ]
    opts = dict(
        side=exit_side,
        qty=2,
        reduce_only=True,
        parent_order_id="break",
        activation_policy="on_parent_full_fill",
        oco_group_id="child",
    )
    orders += [
        _command(frame, 1, "tp", kind=OrderType.LIMIT, price=100 + side * 12, **opts),
        _command(
            frame, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=100 - side, **opts
        ),
    ]
    out = _run(
        frame, orders, version, backend, path, capacity=(0, 0, depth, 5, 5), fee=1 / 256
    )
    open3 = 100 - 4 * side
    profit_first = (path == "OLHC") == (side > 0)
    taken = min(2, depth - 2) if profit_first and retrace else 0
    expected = [("break", side * 2, 100 + 5 * side if retrace else open3)]
    if taken:
        expected.append(("tp", -side * taken, 100 + side * 12))
    else:
        expected.append(("sl", -side * 2, open3))
    assert [(f.order_id, f.signed_qty, f.price) for f in out.fills] == expected
    # Explicit fill-OCO retires the sibling on the first partial fill.
    assert out.positions.iloc[-1, 0] == sum(q for _, q, _ in expected)
    assert out.equity.iloc[-1] == 1000 + sum(
        (100 - p) * q - abs(q) * p / 256 for _, q, p in expected
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("capacity", [1, 2, 3, 4])
def test_gap_fok_cannot_take_a_partial_or_block_the_oco_peer(
    backend, clock, side, reverse, capacity
):
    px = 100 + side * 12
    data = _market(FLAT, FLAT, (px,) * 4, (px,) * 4)
    common = dict(
        side=OrderSide.BUY if side > 0 else OrderSide.SELL, oco_group_id="breakout"
    )
    orders = [
        _command(
            data,
            1,
            "big",
            qty=3,
            trigger_price=100 + side * 7,
            kind=OrderType.STOP_MARKET,
            tif=TimeInForce.FOK,
            **common,
        ),
        _command(
            data,
            1,
            "small",
            qty=2,
            trigger_price=100 + side * 3,
            price=100 + side * 13,
            kind=OrderType.STOP_LIMIT,
            **common,
        ),
    ]
    out = _run(
        data,
        orders[::-1] if reverse else orders,
        clock,
        backend,
        capacity=(0, 0, capacity, 4),
        fee=1 / 256,
    )
    big = not reverse and capacity >= 3
    expected = [("big", 3, px)] if big else [("small", min(2, capacity), px)]
    if capacity == 1:
        expected.append(("small", 1, px))
    assert [(r.order_id, r.qty, r.price) for r in out.fills] == expected
    assert out.equity.iloc[-1] == 1000 - (3 if big else 2) * px / 256
