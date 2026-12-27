"""Two owners share a symbol and same group spelling, never a protection lease."""

from dataclasses import replace

import pytest

from quantbt import OrderAction, OrderCommand, OrderSide
from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids

from .test_r3_b_chronology import FLAT, _command, _market, _run


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("partial", [1, 2, 3])
@pytest.mark.parametrize("leg", [0, 1])
@pytest.mark.parametrize("action", ["amend", "cancel", "replace"])
def test_revise_after_profit_only_on_eligible_inventory(
    backend, version, side, partial, leg, action
):
    entry = OrderSide.BUY if side == 1 else OrderSide.SELL
    basis = 100 - 4 * side
    scale = 100 - 8 * side
    profit = basis * (1 + side * 0.25)
    stop = basis * (1 - side / 16)
    later = 100 - 30 * side
    frame = _market(
        FLAT, FLAT, (scale,) * 4, (profit,) * 4, FLAT, (stop,) * 4, (later,) * 4, FLAT
    )
    first = _command(
        frame,
        1,
        "A",
        side=entry,
        qty=2,
        strategy_id="a",
        group_id="book",
        owned_protection=OwnedProtectionV2(0.25, 0.25),
    )
    add = replace(first, timestamp=frame.index[2], order_id="A2")
    peer = replace(
        first,
        order_id="B",
        strategy_id="b",
        owned_protection=OwnedProtectionV2(0.4, 0.25),
    )
    target = protection_ids(first)[leg]
    args = dict(
        timestamp=frame.index[4],
        symbol="X",
        target_order_id=target,
        strategy_id="a",
        group_id="book",
    )
    if action == "amend":
        change = OrderCommand(
            **args,
            action=OrderAction.AMEND,
            owned_protection=OwnedProtectionV2(0.3, 1 / 16),
        )
    elif action == "cancel":
        change = OrderCommand(**args, action=OrderAction.CANCEL)
    else:
        change = OrderCommand(
            **args,
            action=OrderAction.REPLACE,
            side=entry,
            order_type=first.order_type,
            qty=1,
            order_id="other",
        )
    out = _run(
        frame,
        [first, peer, add, change],
        version,
        backend,
        capacity=(0, 4, 2, partial, 4, 4, 6, 6),
        fee=1 / 256,
    )
    expected = [
        ("a", 2 * side, 100),
        ("b", 2 * side, 100),
        ("a", 2 * side, scale),
        ("a", -partial * side, profit),
        ("a", -(4 - partial) * side, stop if action == "amend" else later),
        ("b", -2 * side, later),
    ]
    assert [
        (f.metadata["strategy_id"], f.signed_qty, f.price) for f in out.fills
    ] == expected
    assert out.positions.iloc[:, 0].tolist() == [
        0,
        side * 4,
        side * 6,
        side * (6 - partial),
        side * (6 - partial),
        side * (2 if action == "amend" else 6 - partial),
        0,
        0,
    ]
    fees = sum(abs(n) * p for _, n, p in expected) / 256
    assert out.fees.sum() == fees
    assert out.equity.iloc[-1] == 1000 - sum(n * p for _, n, p in expected) - fees
