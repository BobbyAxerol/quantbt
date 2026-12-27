"""A foreign reduction cannot claim a gap survivor or spend its owner's depth."""

import pytest

from quantbt import OrderSide, OrderType, TimeInForce

from .test_gap_stop_competition import candle
from .test_r3_b_chronology import FLAT, _command, _market, _run


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("expiry", [None, 2, 3], ids=["ioc", "gtd2", "gtd3"])
@pytest.mark.parametrize("depth", [1, 2])
@pytest.mark.parametrize("owner_exits", [False, True])
def test_foreign_reduce_cannot_take_residual(
    backend, version, side, expiry, depth, owner_exits
):
    data = _market(FLAT, FLAT, candle(side, -10, -5, 0), candle(side, 4), FLAT)
    buy, sell = OrderSide.BUY, OrderSide.SELL
    enter, leave = (buy, sell) if side == 1 else (sell, buy)
    tif = (
        dict(tif=TimeInForce.IOC)
        if expiry is None
        else dict(tif=TimeInForce.GTD, expires_at=data.index[expiry])
    )
    orders = [
        _command(data, 1, "entry", side=enter, qty=3, strategy_id="alpha"),
        _command(
            data,
            1,
            "stop",
            side=leave,
            qty=3,
            strategy_id="alpha",
            kind=OrderType.STOP_LIMIT,
            reduce_only=True,
            trigger_price=100 - 4 * side,
            price=100 - 5 * side,
            **tif,
        ),
    ]
    for owner in ["beta", "alpha"] if owner_exits else ["beta"]:
        orders.append(
            _command(
                data,
                1,
                owner,
                side=leave,
                qty=3,
                strategy_id=owner,
                kind=OrderType.LIMIT,
                reduce_only=True,
                price=100 + 4 * side,
            )
        )
    # Capacity on the rebound is exactly the outstanding amount. If beta
    # consumes depth even without a fill, alpha misses the last lot.
    recovered = depth if expiry else 0
    left = 3 - recovered
    out = _run(
        data, orders, version, backend, capacity=(0, 3, depth, left, 3), fee=1 / 128
    )
    expected = [("entry", 3 * side, 100)]
    if recovered:
        expected.append(("stop", -recovered * side, 100 - 5 * side))
    closed = left if expiry == 3 or owner_exits else 0
    if closed:
        expected.append(
            ("stop" if expiry == 3 else "alpha", -side * closed, 100 + 4 * side)
        )
    assert [(f.order_id, f.signed_qty, f.price) for f in out.fills] == expected
    assert out.positions.iloc[:, 0].tolist() == [
        0,
        3 * side,
        left * side,
        (left - closed) * side,
        (left - closed) * side,
    ]
    fees = [
        0,
        300 / 128,
        recovered * (100 - 5 * side) / 128,
        closed * (100 + 4 * side) / 128,
        0,
    ]
    assert out.fees.tolist() == fees
    realized = -5 * recovered + 4 * closed
    assert out.equity.iloc[-1] == 1000 + realized - sum(fees)
