"""A new decision cannot erase fills or release an activated stop."""

from dataclasses import replace

import pytest
from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from quantbt.core.owned_protection import OwnedProtectionV2
from .test_owned_amend_trigger_boundary import base
from .test_r3_b_chronology import _command, _market, _run
from .test_target_flat_bridge import assert_book


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("submitted", [1, 3])
@pytest.mark.parametrize("refill", [True, False])
@pytest.mark.parametrize("partial", ["tp", "sl"])
@pytest.mark.parametrize("outcome", [-1, 1])
def test_add_after_partial_is_bound_by_the_exit_latch(
    backend, version, side, submitted, refill, partial, outcome
):
    gap = 100 + side * (12 if partial == "tp" else -22)
    buyback = 100 - side * 8
    last = 100 + side * 30 * outcome
    frame = _market(*[(v,) * 4 for v in [100, 100, gap, 100, 100, buyback, last, last]])
    first = replace(
        base(frame, side),
        owned_protection=OwnedProtectionV2(0.1, 0.2, refill_after_partial_tp=refill),
    )
    add = replace(
        first,
        order_id="dca",
        timestamp=frame.index[submitted],
        qty=3,
        order_type=OrderType.LIMIT,
        price=buyback,
    )
    out = _run(
        frame,
        [first, add],
        version,
        backend,
        fee=1 / 256,
        capacity=(0, 5, 2, 0, 0, 3, 8, 8),
    )
    expected = [(side * 5, 100), (-side * 2, gap)]
    if partial == "sl":
        expected.append((-side * 3, buyback))
    else:
        if refill:
            expected.append((side * 3, buyback))
        expected.append((-side * (6 if refill else 3), last))
    assert_book(out, expected, last)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("mode", ["cancel", "replace", "failed_fok", "smaller"])
@pytest.mark.parametrize("slice_size", [1, 2, 4])
def test_partial_has_an_irreversible_cash_and_quantity_prefix(
    backend, version, side, mode, slice_size
):
    lower = 100 - 4 * side
    frame = _market(*[(v,) * 4 for v in [100, 100, 100, 100, lower, lower]])
    parent = _command(
        frame,
        1,
        "start",
        qty=5,
        side=OrderSide.BUY if side > 0 else OrderSide.SELL,
        kind=OrderType.LIMIT,
        price=100,
    )
    if mode == "cancel":
        from quantbt import OrderCommand

        decision = OrderCommand(
            timestamp=frame.index[2],
            symbol="X",
            action=OrderAction.CANCEL,
            target_order_id="start",
        )
    else:
        decision = replace(
            parent,
            order_id="new",
            timestamp=frame.index[2],
            action=OrderAction.REPLACE,
            target_order_id="start",
            price=lower,
            qty=1 if mode == "smaller" else 4,
            tif=TimeInForce.FOK if mode == "failed_fok" else TimeInForce.GTC,
        )
    out = _run(
        frame,
        [parent, decision],
        version,
        backend,
        fee=1 / 256,
        capacity=(0, slice_size, 0, 5, 2, 2),
    )
    expected = [(side * slice_size, 100)]
    if mode == "failed_fok":
        expected.append((side * (5 - slice_size), 100))
    if mode == "replace":
        expected.extend([(2 * side, lower)] * 2)
    if mode == "smaller":
        expected.append((side, lower))
    assert_book(out, expected, lower)
    assert [f.order_id for f in out.fills] == ["start"] + [
        "start" if mode == "failed_fok" else "new"
    ] * (len(expected) - 1)
