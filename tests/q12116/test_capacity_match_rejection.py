"""A rejected fill leaves neither working nor cancelled lots in a capacity book."""

import pytest

from quantbt import OrderSide, OrderType, TimeInForce
from quantbt.core.event import REJECT_INSUFFICIENT_MARGIN

from .test_r3_b_chronology import FLAT, _command, _commands, _market, _run


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize("partial", [False, True])
def test_rejected_leaves_do_not_compete_with_peer(version, backend, side, partial):
    data = _market(*([FLAT] * 4))
    order = _command(
        data,
        1,
        "large",
        side=side,
        qty=101.0,
        kind=OrderType.LIMIT,
        price=100.0,
        tif=TimeInForce.GTC if partial else TimeInForce.IOC,
    )
    peer = _command(data, 2, "peer", side=side, qty=1.0, tif=TimeInForce.IOC)
    result = _run(
        data,
        [order, peer],
        version,
        backend,
        capacity=(0, 1 if partial else 101, 100, 0),
    )
    audit = _commands(result).loc["large"]
    assert audit.command_outcome == "ACCEPTED"
    assert audit.lifecycle_order_status == "REJECTED"
    assert audit.reject_code == REJECT_INSUFFICIENT_MARGIN
    assert audit.working_qty == audit.cancelled_qty == 0.0
    assert audit.fill_qty == float(partial)
    assert [(f.order_id, f.qty) for f in result.fills] == (
        ([("large", 1.0)] if partial else []) + [("peer", 1.0)]
    )
