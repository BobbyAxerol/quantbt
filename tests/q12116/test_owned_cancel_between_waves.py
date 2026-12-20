"""A raw cancel cannot release protected lots while a stop waits for capacity."""

from dataclasses import replace

import pytest

from quantbt import OrderAction, OrderCommand
from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids

from .test_owned_amend_trigger_boundary import base
from .test_r3_b_chronology import FLAT, _market, _run


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("before", [True, False])
@pytest.mark.parametrize("clip", [2, 4])
@pytest.mark.parametrize("peer_first", [True, False])
def test_cancel_managed_stop_before_or_after_first_recovery(
    backend, version, side, before, clip, peer_first
):
    gap = 100 - side * 7
    first = 100 + side * 15
    last = 100 + side * 12
    frame = _market(FLAT, FLAT, (gap,) * 4, (first,) * 4, FLAT, (last,) * 4)
    entry = base(frame, side)
    peer = replace(
        entry,
        order_id="peer",
        strategy_id="beta",
        qty=2,
        owned_protection=OwnedProtectionV2(0.10, 0.25),
    )
    stop = protection_ids(entry)[1]
    profit = protection_ids(peer)[0]
    cancel = OrderCommand(
        timestamp=frame.index[2 if before else 4],
        symbol="X",
        strategy_id="alpha",
        group_id="grid",
        order_id="drop",
        action=OrderAction.CANCEL,
        target_order_id=stop,
    )
    parents = [peer, entry] if peer_first else [entry, peer]
    out = _run(
        frame,
        [*parents, cancel],
        version,
        backend,
        fee=1 / 256,
        capacity=(0, 7, 0, clip, 0, 7),
    )
    events = out.metadata["chronology_lifecycle_v1"]
    assert events.loc[events.event_name == "reject", "reject_code"].tolist() == [12]
    expected = [(p.order_id, p.strategy_id, p.qty * side, 100) for p in parents]
    exits = [(stop, "alpha", 5), (profit, "beta", 2)]
    if peer_first:
        exits.reverse()
    # Partition the seven lots in priority order across two different prices.
    offset = 0
    for oid, owner, size in exits:
        early = min(size, max(clip - offset, 0))
        if early:
            expected.append((oid, owner, -side * early, first))
        if early < size:
            expected.append((oid, owner, -side * (size - early), last))
        offset += size
    assert [
        (f.order_id, f.metadata["strategy_id"], f.signed_qty, f.price)
        for f in out.fills
    ] == expected
    assert out.positions.iloc[:, 0].tolist() == [
        0,
        7 * side,
        7 * side,
        (7 - clip) * side,
        (7 - clip) * side,
        0,
    ]
    fees = (700 + first * clip + last * (7 - clip)) / 256
    assert out.fees.sum() == fees
    assert out.equity.iloc[-1] == 1000 + 15 * clip + 12 * (7 - clip) - fees
