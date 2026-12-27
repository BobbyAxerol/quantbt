"""AG326 independent audit: Owned stop latched during zero-liquidity gap; peer B
holds a live TP while rebound liquidity returns in TWO waves (`wave1` then `7`).
Compares real `AMEND` (keyword `bar=edit_bar`, `leg=1`) at bar 2 vs bar 4
against real `OrderAction.CANCEL` on the stop leg at bar 2 vs bar 4 with the
same `wave1`, across V4/V5 and python/rust backends.

Hypotheses:
  - H1a [new, ENGINE] (32 cases): backend in (python, rust), clock in (4, 5),
    side in (1, -1), wave1 in (2, 4), edit_bar in (2, 4).
    Calls `amend(frame, first, 1, stop=0.20, bar=edit_bar)` (widening stop to
    20%). Verifies owner per fill, exit leg (`tp_a` on V4 bar 2, `sl_a`
    otherwise), `reject_code` (`[12]` on V5 bar 4, `[]` otherwise), fees
    (1/256), equity, final_pos=0, and mutates real `got["equity"]`.
  - H1b [new, GUARD] (32 cases): backend in (python, rust), clock in (4, 5),
    side in (1, -1), wave1 in (2, 4), cancel_bar in (2, 4).
    Sends real `OrderAction.CANCEL` targeting `sl_a` with the same `wave1`.
    Verifies profile guard `reject_code` (`[3]` on V5 bar 4 after fill, `[12]`
    otherwise), latched `sl_a` still fills `(wave1, 5 - wave1)` for `alpha`,
    `tp_b` fills `2` for `beta`, fees, equity, final_pos=0, and mutates real
    `got["reject_codes"]`.
  - H2 [regression, ENGINE] (4 cases): peer TP stays live when another owner's
    stop latches (backend in (python, rust), clock=4, side=1, reverse, depth=4).
  - H3 [new, GUARD] (2 cases): initially disabled TP rejects non-owner `beta`
    amend (backend in (python, rust)).

Seed: 20261326.
Route: event_driven_chronological (python & rust, V4/V5).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderCommand
from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids
from tests.q12116.test_owned_amend_trigger_boundary import amend, base
from tests.q12116.test_r3_b_chronology import FLAT, _market, _run

SEED = 20261326


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "owners", "final_pos", "fees", "equity", "reject_codes"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("wave1", [2, 4])
@pytest.mark.parametrize("edit_bar", [2, 4])
def test_ag326_h1a_amend_bar2_vs_bar4_v4_vs_v5_two_wave(
    request, backend: str, clock: int, side: int, wave1: int, edit_bar: int
):
    gap = 100 - side * 7
    recovery = 100 + side * 15
    frame = _market(FLAT, FLAT, (gap,) * 4, (recovery,) * 4, (recovery,) * 4)
    first = base(frame, side)
    peer = replace(
        first,
        order_id="peer",
        strategy_id="beta",
        qty=2,
        owned_protection=OwnedProtectionV2(0.10, 0.25),
    )
    cmds = [first, peer, amend(frame, first, 1, stop=0.20, bar=edit_bar)]

    out = _run(
        frame, cmds, clock, backend, capacity=(0, 7, 0, wave1, 7), fee=1 / 256
    )
    tp_a, sl_a, _ = protection_ids(first)
    tp_b = protection_ids(peer)[0]
    exit_leg = tp_a if (clock == 4 and edit_bar == 2) else sl_a
    exp_reject_codes = [12] if (clock == 5 and edit_bar == 4) else []

    expected_fills = [[first.order_id, 5.0, 100.0], [peer.order_id, 2.0, 100.0]]
    expected_owners = ["alpha", "beta"]
    lots = {exit_leg: 5, tp_b: 2}
    owner_map = {exit_leg: "alpha", tp_b: "beta"}
    for cap in (wave1, 7):
        for oid in (exit_leg, tp_b):
            n = min(lots[oid], cap)
            if n:
                expected_fills.append([oid, float(n), float(recovery)])
                expected_owners.append(owner_map[oid])
                cap -= n
                lots[oid] -= n

    exp_fees = sum(q * px for _, q, px in expected_fills) / 256.0
    exp_eq = 1000.0 + sum(side * q * (px - 100.0) for _, q, px in expected_fills[2:]) - exp_fees
    ev = out.metadata["chronology_lifecycle_v1"]
    got = {
        "fills": [[f.order_id, float(f.qty), float(f.price)] for f in out.fills],
        "owners": [f.metadata["strategy_id"] for f in out.fills],
        "final_pos": float(out.positions.iloc[-1, 0]),
        "fees": round(float(out.fees.sum()), 12),
        "equity": round(float(out.equity.iloc[-1]), 12),
        "reject_codes": [int(c) for c in ev.loc[ev.event_name == "reject", "reject_code"].tolist()],
    }
    exp = {
        "fills": expected_fills,
        "owners": expected_owners,
        "final_pos": 0.0,
        "fees": round(exp_fees, 12),
        "equity": round(exp_eq, 12),
        "reject_codes": exp_reject_codes,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["equity"] += 0.25
    assert _first_diff(bad, exp) == "equity"

    _record(
        {
            "round": "AG326",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "action": "amend",
                "backend": backend,
                "clock": f"V{clock}",
                "side": side,
                "wave1": wave1,
                "edit_bar": edit_bar,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("wave1", [2, 4])
@pytest.mark.parametrize("cancel_bar", [2, 4])
def test_ag326_h1b_cancel_leg_bar2_vs_bar4_guard_preserves_latched_stop(
    request, backend: str, clock: int, side: int, wave1: int, cancel_bar: int
):
    gap = 100 - side * 7
    recovery = 100 + side * 15
    frame = _market(FLAT, FLAT, (gap,) * 4, (recovery,) * 4, (recovery,) * 4)
    first = base(frame, side)
    peer = replace(
        first,
        order_id="peer",
        strategy_id="beta",
        qty=2,
        owned_protection=OwnedProtectionV2(0.10, 0.25),
    )
    sl_a = protection_ids(first)[1]
    tp_b = protection_ids(peer)[0]
    cancel_cmd = OrderCommand(
        timestamp=frame.index[cancel_bar],
        action=OrderAction.CANCEL,
        symbol="X",
        target_order_id=sl_a,
        strategy_id="alpha",
        group_id="grid",
    )
    out = _run(
        frame, [first, peer, cancel_cmd], clock, backend, capacity=(0, 7, 0, wave1, 7), fee=1 / 256
    )

    exp_reject_codes = [3] if (clock == 5 and cancel_bar == 4) else [12]
    expected_fills = [[first.order_id, 5.0, 100.0], [peer.order_id, 2.0, 100.0]]
    expected_owners = ["alpha", "beta"]
    lots = {sl_a: 5, tp_b: 2}
    owner_map = {sl_a: "alpha", tp_b: "beta"}
    for cap in (wave1, 7):
        for oid in (sl_a, tp_b):
            n = min(lots[oid], cap)
            if n:
                expected_fills.append([oid, float(n), float(recovery)])
                expected_owners.append(owner_map[oid])
                cap -= n
                lots[oid] -= n

    exp_fees = sum(q * px for _, q, px in expected_fills) / 256.0
    exp_eq = 1000.0 + sum(side * q * (px - 100.0) for _, q, px in expected_fills[2:]) - exp_fees
    ev = out.metadata["chronology_lifecycle_v1"]
    got = {
        "fills": [[f.order_id, float(f.qty), float(f.price)] for f in out.fills],
        "owners": [f.metadata["strategy_id"] for f in out.fills],
        "final_pos": float(out.positions.iloc[-1, 0]),
        "fees": round(float(out.fees.sum()), 12),
        "equity": round(float(out.equity.iloc[-1]), 12),
        "reject_codes": [int(c) for c in ev.loc[ev.event_name == "reject", "reject_code"].tolist()],
    }
    exp = {
        "fills": expected_fills,
        "owners": expected_owners,
        "final_pos": 0.0,
        "fees": round(exp_fees, 12),
        "equity": round(exp_eq, 12),
        "reject_codes": exp_reject_codes,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["reject_codes"] = [99]
    assert _first_diff(bad, exp) == "reject_codes"

    _record(
        {
            "round": "AG326",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {
                "action": "cancel",
                "backend": backend,
                "clock": f"V{clock}",
                "side": side,
                "wave1": wave1,
                "cancel_bar": cancel_bar,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag326_h2_reg_peer_tp_stays_live_after_stop_latch(request, backend: str, reverse: bool):
    recovery = 115
    frame = _market(FLAT, FLAT, (93,) * 4, (recovery,) * 4, (recovery,) * 4)
    first = base(frame, 1)
    peer = replace(first, order_id="peer", strategy_id="beta", qty=2, owned_protection=OwnedProtectionV2(0.10, 0.25))
    ordered = [peer, first] if reverse else [first, peer]
    out = _run(frame, ordered, 4, backend, capacity=(0, 7, 1, 4, 7), fee=1 / 256)
    stop = protection_ids(first)[1]
    profit = protection_ids(peer)[0]
    expected = [(e.order_id, e.qty, 100) for e in ordered] + [(stop, 1, 93)]
    lots = {stop: 4, profit: 2}
    for cap in (4, 7):
        for k in ([profit, stop] if reverse else [stop, profit]):
            n = min(lots[k], cap)
            if n:
                expected.append((k, n, recovery))
                cap -= n
                lots[k] -= n
    assert [(j.order_id, j.qty, j.price) for j in out.fills] == expected
    assert out.positions.iloc[-1, 0] == 0
    _record(
        {
            "round": "AG326",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "reverse": reverse},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag326_h3_non_owner_amend_on_disabled_tp_rejected(request, backend: str):
    frame = _market(FLAT, FLAT, FLAT, FLAT, (106,) * 4)
    entry = replace(base(frame, 1), owned_protection=OwnedProtectionV2(None, 0.05))
    edit = amend(frame, entry, 0, owner="beta", stop=0.05)
    out = _run(frame, [entry, edit], 4, backend, capacity=(0, 5, 0, 0, 5))
    assert [(f.order_id, f.signed_qty, f.price) for f in out.fills] == [("base", 5, 100)]
    events = out.metadata["chronology_lifecycle_v1"]
    assert events.event_name.tolist().count("reject") == 1
    assert out.positions.iloc[-1, 0] == 5
    _record(
        {
            "round": "AG326",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend},
        }
    )
