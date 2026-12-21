"""Two equally marketable stops compete for one lot on a gap at the limit."""

import pytest

from quantbt import OrderSide, OrderType, TimeInForce
from .test_gap_stop_competition import candle
from .test_r3_b_chronology import FLAT, _command, _commands, _market, _run


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("tif", [TimeInForce.IOC, TimeInForce.FOK])
@pytest.mark.parametrize("peer_first", [False, True])
def test_same_open_exit_competition(backend, version, side, tif, peer_first):
    data = _market(FLAT, FLAT, candle(side, -5), candle(side, 4), FLAT)
    enter, leave = (
        (OrderSide.BUY, OrderSide.SELL)
        if side == 1
        else (OrderSide.SELL, OrderSide.BUY)
    )
    px, recovery = 100 - 5 * side, 100 + 4 * side
    stop = dict(
        kind=OrderType.STOP_LIMIT,
        side=leave,
        reduce_only=True,
        trigger_price=100 - 4 * side,
        price=px,
    )
    candidates = [
        _command(data, 1, "big", qty=2, tif=tif, **stop),
        _command(data, 1, "peer", qty=1, tif=TimeInForce.IOC, **stop),
    ]
    if peer_first:
        candidates.reverse()
    commands = [
        _command(data, 1, "enter", qty=3, side=enter),
        *candidates,
        _command(
            data, 3, "later", qty=1, side=leave, reduce_only=True, tif=TimeInForce.IOC
        ),
    ]
    winner = "peer" if peer_first or tif == TimeInForce.FOK else "big"
    for route in ("orders", "strategy"):
        for future in (0, 1):
            result = _run(
                data,
                commands,
                version,
                backend,
                route=route,
                capacity=(0, 3, 1, future, 3),
                fee=1 / 128,
            )
            expected = [("enter", 3 * side, 100), (winner, -side, px)]
            if future:
                expected.append(("later", -side, recovery))
            assert [
                (f.order_id, f.signed_qty, f.price) for f in result.fills
            ] == expected
            assert result.fills[1].metadata["phase"] == "OPEN"
            assert result.positions.iloc[:, 0].tolist() == [
                0,
                3 * side,
                2 * side,
                (2 - future) * side,
                (2 - future) * side,
            ]
            fees = (300 + px) / 128
            assert result.equity.iloc[2] == 1000 - 15 - fees
            fees += future * recovery / 128
            assert result.fees.sum() == fees
            assert result.equity.iloc[-1] == 1000 - 5 + 4 * future - fees
            assert (_commands(result).loc[["peer", "big"], "working_qty"] == 0).all()
