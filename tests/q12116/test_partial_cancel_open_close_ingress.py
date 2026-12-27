"""A close-ingress cancel cannot retroactively consume an opening gap."""

import pytest

from quantbt import OrderAction, OrderSide, OrderType
from tests.q12116.test_r3_b_chronology import (
    FLAT,
    _command,
    _market,
    _run,
)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("pause", [0, 1])
def test_partial_cancel_relative_to_next_marketable_open(backend, version, pause):
    # Include an optional bar below the sell limit to let close ingress win.
    flat = (104.0, 105.0, 103.0, 104.0)
    frame = _market(
        FLAT,
        FLAT,
        FLAT,
        (105.0, 107.0, 104.0, 105.0),
        *((flat,) * pause),
        (109.0, 112.0, 108.0, 110.0),
    )
    orders = (
        _command(frame, 1, "enter", qty=3),
        _command(
            frame,
            2,
            "exit",
            side=OrderSide.SELL,
            qty=3,
            kind=OrderType.LIMIT,
            price=106.0,
            reduce_only=True,
        ),
        _command(frame, 4, "cancel", action=OrderAction.CANCEL, target_order_id="exit"),
    )
    out = _run(
        frame,
        orders,
        version,
        backend,
        capacity=(0, 3, 3, 2, 3) + ((3,) if pause else ()),
    )
    late = version == 5 and not pause
    expected = [("enter", 3.0, 100.0), ("exit", 2.0, 106.0)] + (
        [("exit", 1.0, 109.0)] if late else []
    )
    assert [(r.order_id, r.qty, r.price) for r in out.fills] == expected
    assert out.equity.iloc[-1] == 1022 - int(late)
    assert out.positions.iloc[-1, 0] == 1 - int(late)
