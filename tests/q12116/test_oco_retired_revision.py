"""Fill-OCO retires the sibling at the first partial, before the next revision."""

import pytest

from quantbt import OrderAction, OrderCommand, OrderSide, OrderType
from quantbt.core.event import REJECT_INVALID_AMEND, REJECT_UNKNOWN_ORDER
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run
from tests.q12116.test_triggered_replace_contention import RATE, _ledger


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("partial", [1, 2])
@pytest.mark.parametrize(
    "edit", ["amend_dead", "replace_dead", "invalid_live", "one_left", "three_left"]
)
def test_retired_sibling_after_partial(version, backend, sign, partial, edit):
    side = OrderSide.BUY if sign > 0 else OrderSide.SELL
    px = 100 - sign * 4
    gap = 100 - sign * 8
    frame = _market(FLAT, FLAT, (px,) * 4, FLAT, (gap,) * 4, FLAT)
    linked = dict(side=side, kind=OrderType.LIMIT, qty=4, oco_group_id="pair")
    a = _command(frame, 1, "first", price=px, **linked)
    b = _command(frame, 1, "second", price=gap, **linked)
    target = "second" if edit.endswith("dead") else "first"
    if edit == "replace_dead":
        cmd = _command(
            frame,
            3,
            "edit",
            action=OrderAction.REPLACE,
            target_order_id=target,
            price=gap,
            **linked,
        )
    else:
        cmd = OrderCommand(
            timestamp=frame.index[3],
            order_id="edit",
            action=OrderAction.AMEND,
            target_order_id=target,
            qty={"invalid_live": 0.5, "one_left": 1}.get(edit, 3),
        )
    result = _run(
        frame,
        [a, b, cmd],
        version,
        backend,
        capacity=(0, 4, partial, 5, 8, 8),
        fee=RATE,
    )
    audit = _commands(result)
    exp = (
        REJECT_UNKNOWN_ORDER
        if target == "second"
        else (REJECT_INVALID_AMEND if edit == "invalid_live" else 0)
    )
    assert audit.loc["edit", "reject_code"] == exp
    # Candle AMEND sets leaves. Cumulative fills stay in the ledger.
    left = {"one_left": 1, "three_left": 3}.get(edit, 4 - partial)
    _ledger(
        result,
        frame,
        [(2, "first", sign * partial, px), (4, "first", sign * left, gap)],
    )
    assert audit.loc["second", "working_qty"] == 0
    with pytest.raises(AssertionError):
        _ledger(
            result,
            frame,
            [(2, "first", sign * partial, px), (4, "second", sign * left, gap)],
        )
