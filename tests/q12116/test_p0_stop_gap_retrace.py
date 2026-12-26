"""Opening auction through a resting stop, with and without a later recovery."""

import pytest
from quantbt import OrderSide, OrderType
from tests.q12116.test_r3_b_chronology import FLAT, _market, _command, _run


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("retrace", [False, True])
def test_open_stop_is_final_even_if_the_later_wick_recovers(
    version, backend, path, side, retrace
):
    gap = 100 - 10 * side
    # The extra extreme occurs after the gap, when the stop has consumed inventory.
    rebound = 100 + 20 * side if retrace else gap
    bar = (
        gap,
        max(gap, rebound, 100 - 8 * side, 100 - 12 * side),
        min(gap, rebound, 100 - 8 * side, 100 - 12 * side),
        100 - 9 * side,
    )
    data = _market(FLAT, FLAT, bar, FLAT)
    entry, leave = (
        (OrderSide.BUY, OrderSide.SELL)
        if side == 1
        else (OrderSide.SELL, OrderSide.BUY)
    )
    orders = [
        _command(data, 1, "entry", side=entry),
        _command(
            data,
            1,
            "stop",
            side=leave,
            reduce_only=True,
            kind=OrderType.STOP_MARKET,
            trigger_price=100 - 5 * side,
        ),
    ]
    out = _run(data, orders, version, backend, path)
    assert [(f.order_id, f.signed_qty, f.price) for f in out.fills] == [
        ("entry", side, 100),
        ("stop", -side, gap),
    ]
    assert out.equity.iloc[-1] == 990 and out.positions.iloc[-1].eq(0).all()
