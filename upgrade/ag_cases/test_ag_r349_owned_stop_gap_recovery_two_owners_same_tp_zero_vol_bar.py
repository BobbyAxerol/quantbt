"""AG349 independent audit: Owned stop gap recovery — two owners (`alpha` qty 5,
`beta` qty 2) share the SAME TP (`0.10`). `alpha`'s stop (`0.05`) latches and
partially fills `1` lot on bar 2; two rebound waves are separated by a
zero-volume bar (`capacity=(0, 7, 1, wave1, 0, 7)`). Varies ONLY `wave1 in (1, 3, 5)`
across `python/rust`, `V4/V5`, and `side in (1, -1)`. Verifies owner OCO rights,
exact fill prices/qtys, fees (`1/256`), equity, and real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): backend in (python, rust), clock in (4, 5),
    side in (1, -1), wave1 in (1, 3, 5).
  - H2 [regression, ENGINE] (4 cases): `test_peer_take_profit_stays_live_when_another_owners_stop_latches`
    subset (backend in (python, rust), reverse in (False, True), clock=4, side=1, depth=4).
  - H3 [new, GUARD] (2 cases): `test_pending_policy_view_until_liquidity_returns`
    (backend in (python, rust), stop_hit=True, clip=0, TP=POLICY_DISABLED, SL=ACTIVE).

Seed: 20261349.
Route: event_driven_chronological (python & rust, V4/V5).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.owned_protection import OwnedProtectionV2, expand_owned_brackets, protection_ids
from tests.q12116.test_owned_amend_trigger_boundary import base
from tests.q12116.test_r3_b_chronology import FLAT, _commands, _market, _run

SEED = 20261349


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "owners", "final_pos", "fees", "equity"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("wave1", [1, 3, 5])
def test_ag349_h1_two_owners_same_tp_zero_vol_separator(
    request, backend: str, clock: int, side: int, wave1: int
):
    gap = 100 - side * 7
    recovery = 100 + side * 15
    frame = _market(FLAT, FLAT, (gap,) * 4, (recovery,) * 4, (recovery,) * 4, (recovery,) * 4)
    first = base(frame, side)
    peer = replace(
        first, order_id="peer", strategy_id="beta", qty=2,
        owned_protection=OwnedProtectionV2(0.10, 0.25),
    )
    out = _run(frame, [first, peer], clock, backend, capacity=(0, 7, 1, wave1, 0, 7), fee=1 / 256)
    sl_a = protection_ids(first)[1]
    tp_b = protection_ids(peer)[0]

    exp_fills = [
        [first.order_id, 5.0, 100.0],
        [peer.order_id, 2.0, 100.0],
        [sl_a, 1.0, float(gap)],
    ]
    exp_owners = ["alpha", "beta", "alpha"]
    owner_map = {sl_a: "alpha", tp_b: "beta"}
    lots = {sl_a: 4, tp_b: 2}
    for cap in (wave1, 7):
        for oid in (sl_a, tp_b):
            n = min(lots[oid], cap)
            if n:
                exp_fills.append([oid, float(n), float(recovery)])
                exp_owners.append(owner_map[oid])
                cap -= n
                lots[oid] -= n

    exp_fees = sum(q * px for _, q, px in exp_fills) / 256.0
    exp_eq = 1000.0 + sum(side * q * (px - 100.0) for _, q, px in exp_fills[2:]) - exp_fees
    got = {
        "fills": [[f.order_id, float(f.qty), float(f.price)] for f in out.fills],
        "owners": [f.metadata["strategy_id"] for f in out.fills],
        "final_pos": float(out.positions.iloc[-1, 0]),
        "fees": round(float(out.fees.sum()), 12),
        "equity": round(float(out.equity.iloc[-1]), 12),
    }
    exp = {
        "fills": exp_fills,
        "owners": exp_owners,
        "final_pos": 0.0,
        "fees": round(exp_fees, 12),
        "equity": round(exp_eq, 12),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["equity"] += 0.25
    assert _first_diff(bad, exp) == "equity"

    _record(
        {
            "round": "AG349",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "clock": f"V{clock}", "side": side, "wave1": wave1},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag349_h2_reg_peer_tp_stays_live(request, backend: str, reverse: bool):
    recovery = 115
    frame = _market(FLAT, FLAT, (93,) * 4, (recovery,) * 4, (recovery,) * 4)
    first = base(frame, 1)
    peer = replace(first, order_id="peer", strategy_id="beta", qty=2, owned_protection=OwnedProtectionV2(0.10, 0.25))
    ordered = [peer, first] if reverse else [first, peer]
    out = _run(frame, ordered, 4, backend, capacity=(0, 7, 1, 4, 7), fee=1 / 256)
    stop, profit = protection_ids(first)[1], protection_ids(peer)[0]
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
    _record(
        {
            "round": "AG349",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "reverse": reverse},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag349_h3_pending_policy_view_disabled_tp(request, backend: str):
    frame = _market(FLAT, FLAT, (95,) * 4, FLAT)
    e = base(frame, 1)
    tp, sl, _ = protection_ids(e)
    out = _run(frame, expand_owned_brackets([e]), 4, backend, capacity=(0, 5, 0, 0))
    orders = _commands(out)
    assert orders.loc[tp, "lifecycle_order_status"] == "POLICY_DISABLED"
    assert orders.loc[sl, "lifecycle_order_status"] == "ACTIVE"
    assert orders.loc[sl, "working_qty"] == 5
    _record(
        {
            "round": "AG349",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend},
        }
    )
