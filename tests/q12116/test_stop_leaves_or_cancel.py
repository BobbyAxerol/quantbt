"""A partially executed stop's new quantity names the remaining lots."""

from math import ulp

import pytest

from quantbt import OrderAction, OrderCommand, OrderSide, OrderType
from quantbt.core.event import REJECT_INVALID_AMEND

from .test_r3_b_chronology import FLAT, _command, _commands, _market, _run
from .test_triggered_replace_contention import RATE, _ledger


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("route", ["orders", "strategy"])
@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("mode", ["cancel", "one", "two", "ulp1", "ulp8", "invalid"])
def test_armed_leaves_after_two_filled(version, backend, route, sign, mode):
    def px(level):
        return 100 + sign * (level - 100)

    enter, exit_side = (
        (OrderSide.BUY, OrderSide.SELL)
        if sign == 1
        else (OrderSide.SELL, OrderSide.BUY)
    )
    frame = _market(FLAT, FLAT, (px(95),) * 4, (px(94),) * 4, (px(98),) * 4)
    entry = _command(frame, 1, "entry", side=enter, qty=6)
    exit_fields = dict(side=exit_side, price=px(95), reduce_only=True)
    stop = _command(
        frame,
        1,
        "stop",
        qty=6,
        kind=OrderType.STOP_LIMIT,
        trigger_price=px(96),
        **exit_fields,
    )
    peer = _command(frame, 1, "peer", qty=3, kind=OrderType.LIMIT, **exit_fields)
    # Only cancellation releases all priority. An invalid size must
    # also reject the proposed price that would miss the next open.
    # The scale is the larger of requested and rounded quantity (1.0).
    # The spacing immediately below 1.0 is only half one ULP at 1.0.
    step = ulp(1.0)
    qty = {
        "cancel": None,
        "one": 1,
        "two": 2,
        "ulp1": 1 - step,
        "ulp8": 1 - 8 * step,
        "invalid": 1 - 9 * step,
    }[mode]
    edit = OrderCommand(
        timestamp=frame.index[3],
        order_id="edit",
        target_order_id="stop",
        action=OrderAction.CANCEL if mode == "cancel" else OrderAction.AMEND,
        qty=qty,
        price=px(105) if mode == "invalid" else None,
    )
    out = _run(
        frame,
        (entry, stop, peer, edit),
        version,
        backend,
        route=route,
        capacity=(0, 6, 2, 6, 3),
        fee=RATE,
    )
    audit = _commands(out)
    assert audit.loc["edit", "reject_code"] == (
        REJECT_INVALID_AMEND if mode == "invalid" else 0
    )
    journal = out.metadata["chronology_lifecycle_v1"]
    assert journal.loc[journal.event_name == "trigger", "bar"].tolist() == [2]
    left = {"cancel": 0, "one": 1, "two": 2, "ulp1": 1, "ulp8": 1, "invalid": 4}[mode]
    grant = min(3, left)
    expected = [(1, "entry", 6 * sign, 100), (2, "stop", -2 * sign, px(95))]
    if grant:
        expected.append((4, "stop", -grant * sign, px(98)))
    if grant < 3:
        expected.append((4, "peer", -(3 - grant) * sign, px(98)))
    _ledger(out, frame, expected)
    assert audit.loc["stop", "working_qty"] == left - grant
    assert audit.loc["peer", "working_qty"] == grant
