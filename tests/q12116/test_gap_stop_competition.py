"""Stop activation and remaining quantity after a discontinuous opening auction."""

import pytest

from quantbt import OrderSide, OrderType, TimeInForce

from .test_r3_b_chronology import FLAT, _command, _commands, _market, _run


def candle(side, *ticks):
    points = [100 + side * t for t in ticks]
    return points[0], max(points), min(points), points[-1]


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("limit", [True, False])
@pytest.mark.parametrize("budget", [0, 1, 3])
@pytest.mark.parametrize("recovery", [-5, -4, -3])
def test_stop_through_gap_and_recovery(backend, version, side, limit, budget, recovery):
    # Trigger is four ticks adverse, limit is three. The discontinuity
    # skips both. A zero-volume bar must still latch activation.
    data = _market(
        FLAT,
        FLAT,
        candle(side, -10, -13, recovery, -6),
        candle(side, 3, 5, -2, 0),
        FLAT,
    )
    enter, leave = (
        (OrderSide.BUY, OrderSide.SELL)
        if side == 1
        else (OrderSide.SELL, OrderSide.BUY)
    )
    stop = dict(kind=OrderType.STOP_MARKET)
    if limit:
        stop = dict(kind=OrderType.STOP_LIMIT, price=100 - 3 * side)
    orders = [
        _command(data, 1, "entry", qty=3, side=enter),
        _command(
            data,
            1,
            "exit",
            qty=3,
            side=leave,
            reduce_only=True,
            trigger_price=100 - 4 * side,
            **stop,
        ),
    ]
    out = _run(
        data, orders, version, backend, capacity=(0, 3, budget, 3, 3), fee=1 / 128
    )
    n = budget if not limit or recovery >= -3 else 0
    px = 100 - side * (3 if limit else 10)
    rebound = 100 + side * 3
    expected = [("entry", 3, 100)]
    if n:
        expected.append(("exit", n, px))
    if n < 3:
        expected.append(("exit", 3 - n, rebound))
    assert [(f.order_id, f.qty, f.price) for f in out.fills] == expected
    assert out.positions.iloc[-1, 0] == 0
    fees = sum(q * p for _, q, p in expected) / 128
    assert out.fees.sum() == fees
    assert (
        out.equity.iloc[-1]
        == 1000 + side * (n * (px - 100) + (3 - n) * (rebound - 100)) - fees
    )
    assert _commands(out).loc["exit", "working_qty"] == 0


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("tif", [TimeInForce.IOC, TimeInForce.FOK])
@pytest.mark.parametrize("budget", [1, 2, 3])
def test_conditional_tif_at_gap_never_steals_a_later_retouch(
    backend, version, side, tif, budget
):
    data = _market(FLAT, FLAT, candle(side, -10, -5, 0), candle(side, 4), FLAT)
    enter, leave = (
        (OrderSide.BUY, OrderSide.SELL)
        if side == 1
        else (OrderSide.SELL, OrderSide.BUY)
    )
    orders = [
        _command(data, 1, "entry", qty=3, side=enter),
        _command(
            data,
            1,
            "stop",
            qty=3,
            side=leave,
            reduce_only=True,
            kind=OrderType.STOP_LIMIT,
            price=100 - 5 * side,
            trigger_price=100 - 4 * side,
            tif=tif,
        ),
        _command(
            data,
            1,
            "peer",
            qty=3,
            side=leave,
            reduce_only=True,
            kind=OrderType.LIMIT,
            price=100 + side * 4,
        ),
    ]
    out = _run(
        data, orders, version, backend, capacity=(0, 3, budget, 3, 3), fee=1 / 128
    )
    assert [(f.order_id, f.qty, f.price) for f in out.fills] == [
        ("entry", 3, 100),
        ("peer", 3, 100 + side * 4),
    ]
    assert out.positions.iloc[-1, 0] == 0
