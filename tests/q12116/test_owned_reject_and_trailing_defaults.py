"""Measure rejection authority and distinguish disabled trailing updates from active stops."""

from dataclasses import replace

import numpy as np
import pytest

from quantbt import (
    IntrabarIntentTape,
    OrderAction,
    OrderCommand,
    OrderSide,
    QuantBTEndpoint,
)
from quantbt.core.intrabar_reference import IntrabarLevelMode
from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids

from .test_r3_b_chronology import FLAT, _command, _market, _run
from .test_resolution_chronology import COSTS, RUNTIMES, SYMBOL, reduced, tape


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("owner", ["peer", "stale", "allowed"])
@pytest.mark.parametrize("s", [-1, 1])
def test_owned_reject_has_actual_event(backend, version, owner, s):
    basis = 100 - 4 * s
    stop = basis * (1 - s / 16)
    later = 100 - 30 * s
    frame = _market(
        FLAT,
        FLAT,
        *[
            (v,) * 4
            for v in (100 - 8 * s, basis * (1 + s / 4), basis, basis, stop, later)
        ],
    )
    old = OwnedProtectionV2(0.25, 0.25, refill_after_partial_tp=True)
    new = OwnedProtectionV2(0.3, 1 / 16, refill_after_partial_tp=True)
    entry = _command(
        frame,
        1,
        "A",
        side=OrderSide.BUY if s > 0 else OrderSide.SELL,
        qty=2,
        strategy_id="a",
        group_id="book",
        owned_protection=old,
    )
    other = replace(
        entry,
        order_id="B",
        strategy_id="b",
        owned_protection=OwnedProtectionV2(0.4, 0.25),
    )
    add = replace(entry, timestamp=frame.index[2], order_id="A2")
    change = OrderCommand(
        timestamp=frame.index[4],
        symbol="X",
        target_order_id=protection_ids(entry)[0],
        strategy_id="b" if owner == "peer" else "a",
        group_id="book",
        action=OrderAction.AMEND,
        owned_protection=new,
    )
    commands = [entry, other, add, change]
    if owner != "peer":
        commands.append(
            replace(
                entry,
                timestamp=frame.index[4],
                order_id="A3",
                owned_protection=old if owner == "stale" else new,
            )
        )
    out = _run(
        frame,
        commands,
        version,
        backend,
        capacity=(0, 4, 2, 1, 4, 4, 6, 6),
        fee=1 / 256,
    )
    events = out.metadata["chronology_lifecycle_v1"]
    # Stale parent and both automatically generated children are rejected.
    rejects = events.loc[events.event_name == "reject", "reject_code"].tolist()
    assert rejects == {"peer": [11], "stale": [12, 12, 12], "allowed": []}[owner]
    audit = out.metadata["chronological_command_outcomes_v1"]
    code = {"peer": 11, "stale": 12, "allowed": 0}[owner]
    amendments = audit.loc[audit.action == "amend"]
    assert len(amendments) == 1
    row = (
        amendments.iloc[0]
        if owner == "peer"
        else audit.loc[audit.order_id == "A3"].iloc[0]
    )
    assert row.reject_code == code
    assert row.command_outcome == ("REJECTED" if code else "ACCEPTED")
    if code:
        assert (
            row.reject_reason
            == {
                11: "STRATEGY_INVENTORY_LIFECYCLE_OWNER_CONFLICT",
                12: "OWNED_PROTECTION_POLICY_OR_LIFECYCLE_CONFLICT",
            }[code]
        )
    assert amendments.iloc[0].command_outcome == (
        "REJECTED" if owner == "peer" else "ACCEPTED"
    )
    expected = [
        ("a", 2 * s, 100),
        ("b", 2 * s, 100),
        ("a", 2 * s, 100 - 8 * s),
        ("a", -s, basis * (1 + s / 4)),
    ]
    if owner == "allowed":
        expected.append(("a", 2 * s, basis))
    expected.extend(
        [
            (
                "a",
                -(3 + 2 * (owner == "allowed")) * s,
                later if owner == "peer" else stop,
            ),
            ("b", -2 * s, later),
        ]
    )
    assert [
        (f.metadata["strategy_id"], f.signed_qty, f.price) for f in out.fills
    ] == expected
    assert out.positions.iloc[-1, 0] == 0
    assert out.fees.sum() == sum(abs(q) * price for _, q, price in expected) / 256


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("update", [np.nan, -1.0, 0.0, 2.0])
@pytest.mark.parametrize("step", [0.0, 1.0])
def test_update_on_close_and_optional_quantity_grid(runtime, side, update, step):
    frame = reduced(tape(((100, 105), (105, 102)), side), 60)
    mode = IntrabarLevelMode.PRICE_DISTANCE
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, 0],
        entry_size=[1.5, 0, 0],
        trailing_value=[np.nan, update, np.nan],
        level_mode=mode,
    )
    out = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OHLC",
        backend=runtime,
        level_mode=mode,
        tick_size=1.0,
        qty_step=step,
        maintenance_ratio=0.0,
        slippage_bps=0.0,
        **dict(COSTS, fee_rate=1 / 256),
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
    qty = 1 if step else 1.5
    expected = [(qty * side, 100)]
    if update > 0:
        expected.append((-qty * side, 100 + 3 * side))
    assert [(f.side * f.qty, f.price) for f in out.fills] == expected
    assert out.positions.iloc[-1, 0] == (0 if update > 0 else qty * side)
    fee = sum(abs(q) * px for q, px in expected) / 256
    assert out.fees.sum() == fee
    assert out.equity.iloc[-1] == 1000 + qty * (3 if update > 0 else 2) - fee
