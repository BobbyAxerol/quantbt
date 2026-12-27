"""A market stop already triggered cannot be supplanted by a better limit."""

from dataclasses import replace

import pytest

from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids

from .test_owned_amend_trigger_boundary import base, amend
from .test_r3_b_chronology import FLAT, _market, _run


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("clip", [0, 2, 4])
@pytest.mark.parametrize("edit", [None, 0, 1])
@pytest.mark.parametrize("rebound", [True, False])
def test_only_the_latched_stop_can_claim_rebound_capacity(
    backend, clock, side, clip, edit, rebound
):
    gap = 100 - side * 9
    recovery = (114 if side == 1 else 87) if rebound else 100
    frame = _market(FLAT, FLAT, (gap,) * 4, FLAT, (recovery,) * 4, FLAT)
    entry = base(frame, side)
    orders = [entry]
    if edit is not None:
        orders.append(amend(frame, entry, edit, stop=0.20))
    out = _run(
        frame,
        orders,
        clock,
        backend,
        capacity=(0, 5, clip, 0, 3, 5),
        fee=1 / 256,
        slippage_bps=312.5,
    )
    tp, sl, _ = protection_ids(entry)
    # The stop has become a market order. Unlike a TP, its adverse
    # slippage is not capped when the next open jumps past both legs.
    expected = [("base", 5 * side, 100 * (1 + side / 32))]
    for n, price in [
        (clip, gap),
        (min(5 - clip, 3), recovery),
        (max(0, 2 - clip), 100),
    ]:
        if n:
            expected.append((sl, -side * n, price * (1 - side / 32)))
    assert [(j.order_id, j.signed_qty, j.price) for j in out.fills] == expected
    events = out.metadata["chronology_lifecycle_v1"]
    assert "reject" not in events.event_name.tolist()
    assert events.loc[events.event_name == "trigger", "order_id"].tolist() == [sl]
    assert tp not in events.loc[events.event_name == "fill", "order_id"].tolist()
    assert out.positions.iloc[-1, 0] == 0
    fees = sum(abs(q) * p for _, q, p in expected) / 256
    assert out.fees.sum() == fees
    assert out.equity.iloc[-1] == 1000 - sum(q * p for _, q, p in expected) - fees


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("depth", [1, 4, 6])
def test_peer_take_profit_stays_live_when_another_owners_stop_latches(
    backend, clock, side, reverse, depth
):
    recovery = 100 + side * 15
    frame = _market(FLAT, FLAT, (100 - side * 7,) * 4, (recovery,) * 4, (recovery,) * 4)
    first = base(frame, side)
    peer = replace(
        first,
        order_id="peer",
        strategy_id="beta",
        qty=2,
        owned_protection=OwnedProtectionV2(0.10, 0.25),
    )
    ordered = [peer, first] if reverse else [first, peer]
    out = _run(
        frame, ordered, clock, backend, capacity=(0, 7, 1, depth, 7), fee=1 / 256
    )
    stop = protection_ids(first)[1]
    profit = protection_ids(peer)[0]
    expected = [(e.order_id, e.qty, 100) for e in ordered] + [(stop, 1, 100 - side * 7)]
    lots = {stop: 4, profit: 2}
    for capacity in [depth, 7]:
        for k in [profit, stop] if reverse else [stop, profit]:
            n = min(lots[k], capacity)
            if n:
                expected.append((k, n, recovery))
                capacity -= n
                lots[k] -= n
    assert [(j.order_id, j.qty, j.price) for j in out.fills] == expected
    assert out.positions.iloc[-1, 0] == 0
    assert out.equity.iloc[-1] == 1083 - sum(q * p for _, q, p in expected) / 256


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("clip", [0, 2])
@pytest.mark.parametrize("stop_hit", [True, False])
def test_pending_policy_view_until_liquidity_returns(
    backend, clock, side, clip, stop_hit
):
    from quantbt.core.owned_protection import expand_owned_brackets
    from .test_r3_b_chronology import _commands

    p = 100 - side * (5 if stop_hit else 4)
    frame = _market(FLAT, FLAT, (p,) * 4, FLAT)
    e = base(frame, side)
    tp, sl, _ = protection_ids(e)
    out = _run(
        frame, expand_owned_brackets([e]), clock, backend, capacity=(0, 5, clip, 0)
    )
    orders = _commands(out)
    assert orders.loc[tp, "lifecycle_order_status"] == (
        "POLICY_DISABLED" if stop_hit else "ACTIVE"
    )
    assert orders.loc[sl, "lifecycle_order_status"] == "ACTIVE"
    remaining = 5 - (clip if stop_hit else 0)
    assert orders.loc[sl, "working_qty"] == remaining
    assert orders.loc[tp, "fill_qty"] == 0
    assert out.positions.iloc[-1, 0] == side * remaining


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("owner", ["alpha", "beta"])
def test_initially_disabled_tp_accepts_only_its_owner_before_stop(
    backend, clock, side, owner
):
    frame = _market(FLAT, FLAT, FLAT, FLAT, (100 + side * 6,) * 4)
    entry = replace(base(frame, side), owned_protection=OwnedProtectionV2(None, 0.05))
    edit = amend(frame, entry, 0, owner=owner, stop=0.05)
    out = _run(frame, [entry, edit], clock, backend, capacity=(0, 5, 0, 0, 5))
    expected = [("base", 5 * side, 100)]
    if owner == "alpha":
        expected.append((protection_ids(entry)[0], -5 * side, 100 + side * 6))
    assert [(f.order_id, f.signed_qty, f.price) for f in out.fills] == expected
    events = out.metadata["chronology_lifecycle_v1"]
    assert events.event_name.tolist().count("reject") == int(owner != "alpha")
    assert out.positions.iloc[-1, 0] == (0 if owner == "alpha" else side * 5)
