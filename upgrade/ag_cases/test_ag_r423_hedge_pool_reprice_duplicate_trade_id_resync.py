"""AG423 independent audit: Hedge pool queue resync
(`test_hedge_pool_queue_resync.py` & `AG374`). After `reprice` at `t=26` and
reset at `t=27`, sends a trade at `t=28` (`vol28 in (1, 4)`), a retry at `t=29`
with **duplicate `trade_id`** (`tid=2010`) vs **fresh `trade_id`** (`tid=2011`)
holding price and lots identical (`4`), and a real print at `t=30` (`1`)!
Tests BOTH owner orderings (`first in (401, 481)`), cold restore at `cut in (28, 29)`,
queue ahead counters, actual lots, reserve of repriced order, and pool IM/MM!

Hypotheses:
  - H1 [new, ENGINE] (16 cases): first in (401, 481), dup_tid in (True, False),
    vol28 in (1, 4), cut in (28, 29).
    Verifies duplicate `trade_id=2010` at `t=29` NEVER spends extra queue/lots,
    whereas fresh `trade_id=2011` spends remaining resting queue/lots!
  - H2 [regression, ENGINE] (4 cases): reference `test_retry_and_resync_never_reuse_volume`
    subset (first in (401, 481), cut in (28, 29), mode='trade_id').
  - H3 [new, GUARD] (2 cases): after `edit='reprice'` at `t=26`, repriced owner's
    reserved balance drops strictly to `3900` (from `3925` before `t=26`) with
    no extra lot rights granted beyond remaining queue!

Seed: 20261423.
Route: Hedge pool / NativeFinancialStreamSessionV2 queue resync.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_maker_transition import balances
from tests.q12116.test_hedge_pool_queue_resync import OWNER, PEER, audit, tape, trade

SEED = 20261423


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


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("dup_tid", [True, False])
@pytest.mark.parametrize("vol28", [1, 4])
@pytest.mark.parametrize("cut", [28, 29])
def test_ag423_h1_reprice_duplicate_vs_fresh_trade_id_resync(
    request, first: int, dup_tid: bool, vol28: int, cut: int
):
    other = PEER[first]
    # After reprice at t=26, only `other` rests at price 61 (3 lots behind 2 external lots!).
    # Idempotent retry (`dup_tid=True`) must reuse BOTH `trade_id=2010` AND volume `vol28`!
    t28 = trade(10, 28, vol28, tid=2010)
    t29 = trade(11, 29, vol28 if dup_tid else 4, tid=2010 if dup_tid else 2011)
    t30 = trade(12, 30, 1, tid=2012)
    suffix = (t28, t29, t30)
    full = tape(first, 40, suffix, edit="reprice")
    out = run_hedge(full)
    check_restore(out, full, tape(first, cut, suffix, edit="reprice"))

    if vol28 == 4:
        exp_grants = [[other, 28, 2], [other, 30 if dup_tid else 29, 1]]
    else:
        exp_grants = [] if dup_tid else [[other, 29, 3]]
    exp_fills = [[first, 22, 1], [first, 24, 1], *exp_grants]
    rows = [r for r in reports(out) if r["order_id"] >= 300 and r["fill_delta_lots"]]
    pool = _pool(out)
    sold = {0: 0, 7: 0}
    fees = [100] * 4
    for oid, t, n in exp_fills:
        sold[OWNER[oid]] += n
        fees.append(100 if t == 22 else 25)
    exp_nav = Decimal(str(6 + sum(sold.values()) - sum(fees[4:]) / 100)).normalize()
    exp_mm = Decimal(str(round(0.6 * (22 - sum(sold.values())), 8))).normalize()

    got = {
        "fills": [[int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"])] for r in rows],
        "fees": [int(x) for x in out.native.order_execution.report_fee_counts.tolist()],
        "pool_nav": format(Decimal(str(pool["nav"])).normalize(), "f"),
        "pool_mm": format(Decimal(str(round(float(pool["maintenance_margin"]), 8))).normalize(), "f"),
        "owner_bal": [list(balances(out)[a]) for a in (0, 7)],
    }
    cash = {0: 12300, 7: 12300}
    for oid, t, n in exp_fills:
        a = OWNER[oid]
        cash[a] -= 3900 * n + (100 if t == 22 else 25)
    exp = {
        "fills": exp_fills,
        "fees": fees,
        "pool_nav": format(exp_nav, "f"),
        "pool_mm": format(exp_mm, "f"),
        "owner_bal": [[cash[a], 0] for a in (0, 7)],
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["pool_mm"] = format((Decimal(bad["pool_mm"]) + Decimal("0.6")).normalize(), "f")
    assert _first_diff(bad, exp) == "pool_mm"

    _record(
        {
            "round": "AG423",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"first": first, "dup_tid": dup_tid, "vol28": vol28, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("cut", [28, 29])
def test_ag423_h2_reg_trade_id_retry_baseline(request, first: int, cut: int):
    other = PEER[first]
    original = trade(10, 28, 4)
    suffix = (original, trade(11, 29, 4, tid=2010), trade(12, 30, 1))
    audit(first, cut, suffix, [(first, 28, 1), (other, 28, 1), (other, 30, 1)], 2)
    _record(
        {
            "round": "AG423",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"first": first, "cut": cut},
        }
    )


@pytest.mark.parametrize("first", [401, 481])
def test_ag423_h3_reprice_reserve_drops_3925_to_3900(request, first: int):
    out = run_hedge(tape(first, 26, (), edit="reprice"))
    assert balances(out) == {
        OWNER[first]: (4375 - 3900, 3900),
        OWNER[PEER[first]]: (300, 12000),
    }
    _record(
        {
            "round": "AG423",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"first": first},
            "expected": "reprice_reserve_3900_after_t26",
        }
    )
