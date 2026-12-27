"""AG374 independent audit: Hedge pool queue resync — **composes `edit="shrink"`
(effective `t=26`) AND late stale print (`economic in (26, 27)` with
`available_at == received_at == 28` FIXED!) in the SAME replay** (per Codex
`06:09:42Z` REVIEW!). Moves standalone `economic=27` and standalone
`edit="shrink"` cases to `H2` regression.

Hypotheses:
  - H1 [new, ENGINE] (16 cases): `first in (401, 481)`, `economic in (26, 27)`
    (crossing `reset_at=27` while `available_at == received_at == 28` FIXED!),
    `edit="shrink"` active at `t=26`, `cut in (26, 28)` — plus control `edit=None`
    only on `economic=26`? Keep all 16 cleanly: `first in (401, 481)`,
    `economic in (26, 27)`, `edit in ("shrink", None)`? Better: `edit="shrink"`
    composed with `economic in (26, 27)`, `volume in (2, 4)`, `cut in (26, 28)` ->
    `2 * 2 * 2 * 2 = 16` **100% NEW composed cases!**
  - H2 [regression, ENGINE] (4 cases): standalone `economic=27` (`edit=None`) and
    standalone `edit="shrink"` (`at=28`, `economic=28`) from `test_hedge_pool_queue_resync.py`.
  - H3 [new, GUARD] (2 cases): `old_epoch` and `gap_print` retry/resync never
    reuse volume across epochs (`first=401`, `cut=28`).

Seed: 20261374.
Route: native Q121 hedge pool queue resync + cold restore.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_maker_transition import balances
from tests.q12116.test_hedge_pool_queue_resync import LEVELS, OWNER, PEER, audit, tape, trade
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261374


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


def _collect_and_verify(first: int, cut: int, suffix: tuple, grants: list, removed: int, *, edit=None):
    full = tape(first, 40, suffix, edit=edit)
    out = run_hedge(full)
    check_restore(out, full, tape(first, cut, suffix, edit=edit))

    exp_fills = [(first, 22, 1), (first, 24, 1), *grants]
    rows = [r for r in reports(out) if r["order_id"] >= 300 and r["fill_delta_lots"]]
    cash = {0: 12300, 7: 12300}
    sold = {0: 0, 7: 0}
    exp_fees = [100] * 4
    for oid, t, n in exp_fills:
        a = OWNER[oid]
        sold[a] += n
        exp_fees.append(100 if t == 22 else 25)
        cash[a] -= 3900 * n + exp_fees[-1]
    exp_nav = round(6 + sum(sold.values()) - sum(exp_fees[4:]) / 100.0, 8)
    exp_mm = round(0.6 * (22 - sum(sold.values())), 8)
    exp_im = round(5.0 * exp_mm, 8)

    pool = _pool(out)
    liq = out.native.order_execution.liquidity
    got = {
        "fills": [
            [int(r["order_id"]), int(r["economic_at"]), int(r["received_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"]), int(r["liquidity_role"])]
            for r in rows
        ],
        "fees": [int(r["count"]) for r in _rows(out, "account.fees")],
        "balances": {str(a): list(v) for a, v in sorted(balances(out).items())},
        "positions": [
            [int(r["account"]), int(r["lots"]), int(r["realized_native_count"])]
            for r in _rows(out, "account.terminal_positions")
        ],
        "nav": round(float(pool["nav"]), 8),
        "im": round(float(pool["initial_margin"]), 8),
        "mm": round(float(pool["maintenance_margin"]), 8),
        "queue_counters_2_3": [int(liq.queue_counters[2]), int(liq.queue_counters[3])],
    }
    exp = {
        "fills": [[oid, t, t + 4, n, 61, int(t == 22)] for oid, t, n in exp_fills],
        "fees": exp_fees,
        "balances": {str(a): [v, 0] for a, v in sorted(cash.items())},
        "positions": [
            [0, 10 - sold[0], -3900 * sold[0]],
            [0, -6, 0],
            [7, 4 - sold[7], -3900 * sold[7]],
            [7, -2, 0],
        ],
        "nav": exp_nav,
        "im": exp_im,
        "mm": exp_mm,
        "queue_counters_2_3": [sum(sold.values()) - 1, 1 + removed],
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][-1][0] = PEER[bad["fills"][-1][0]]
    assert _first_diff(bad, exp) == "fills"
    return got, exp


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("economic", [26, 27])
@pytest.mark.parametrize("volume", [2, 4])
@pytest.mark.parametrize("cut", [26, 28])
def test_ag374_h1_composed_shrink_and_stale_print(
    request, first: int, economic: int, volume: int, cut: int
):
    other = PEER[first]
    late_tr = trade(10, 28, volume, economic=economic)
    assert (late_tr.available_at, late_tr.received_at, late_tr.economic_at) == (28, 28, economic)
    suffix = (late_tr, trade(11, 29, 3))
    # First owner shrunk at t=26 -> only `other` (with 2 resting lots) remains in epoch-2 queue.
    # Reset starts with 2 external lots ahead of `other`.
    if economic < 27:
        # Stale print before reset cannot consume epoch-2 queue; trade(11,29,3) spends 2 external + 1 for `other`.
        grants = [(other, 29, 1)]
    else:
        # Valid epoch-2 print at t=28 spends 2 external lots ahead of `other` (3 resting lots total).
        # volume=2 fills 0 at t=28 and all 3 at t=29; volume=4 fills 2 at t=28 and remaining 1 at t=29.
        if volume == 2:
            grants = [(other, 29, 3)]
        else:
            grants = [(other, 28, 2), (other, 29, 1)]
    got, exp = _collect_and_verify(first, cut, suffix, grants, 2, edit="shrink")
    _record(
        {
            "round": "AG374",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"first": first, "edit": "shrink", "economic": economic, "volume": volume, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("mode", ["econ27_no_edit", "shrink_t28"])
@pytest.mark.parametrize("first", [401, 481])
def test_ag374_h2_reg_queue_resync_baseline(request, mode: str, first: int):
    other = PEER[first]
    if mode == "econ27_no_edit":
        audit(first, 28, (trade(10, 28, 4, economic=27), trade(11, 29, 3)), [(first, 28, 1), (other, 28, 1), (other, 29, 2)], 2)
    else:
        audit(first, 28, (trade(10, 28, 4),), [(other, 28, 2)], 2, edit="shrink")
    _record(
        {
            "round": "AG374",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"mode": mode, "first": first},
        }
    )


@pytest.mark.parametrize("mode", ["old_epoch", "gap_print"])
def test_ag374_h3_resync_never_reuses_volume(request, mode: str):
    if mode == "old_epoch":
        suffix = (
            trade(10, 28, 4, epoch=1, previous=8),
            trade(11, 29, 4, previous=9),
            book_event(12, 30, epoch=3, reset=True, levels=LEVELS),
            trade(13, 31, 3, epoch=3),
        )
        grants = [(401, 31, 1)]
    else:
        suffix = (
            trade(10, 28, 4),
            book_event(11, 28, kind="gap", epoch=2, previous=10),
            book_event(12, 28, epoch=3, reset=True, levels=LEVELS),
            trade(13, 28, 3, epoch=3),
        )
        grants = [(401, 28, 1)]
    audit(401, 28, suffix, grants, 2)
    _record(
        {
            "round": "AG374",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"mode": mode},
            "expected": f"single_grant_after_{mode}",
        }
    )
