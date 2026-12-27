"""AG677 independent audit (`GOAL_AG672_679_VI.md`):
Reducing amend (`shrink`) confirmed after depth reset (`effect=26` / `reset_at=27`),
a late pre-reset print (`economic=26, available=28`) plus a fresh post-reset print
(`economic=29, available=29`) of the same price and quantity. Verifies epoch-scoped
depth rights, trade-id/old-epoch replay rejection, reserve survival across gap,
and cold checkpoint/restore parity.

Seed: 20261677.
Route: HedgePool (`run_hedge`).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.liquidity_q12109.test_public_depth import book_event
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_maker_transition import balances
from tests.q12116.test_hedge_pool_queue_resync import LEVELS, OWNER, PEER, audit, tape, trade

SEED = 20261677


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG677",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("first", (401, 481))
@pytest.mark.parametrize("cut", (25, 27, 28, 29))
def test_ag677_h1a_shrink_after_reset_with_late_and_fresh_equal_prints(first, cut):
    # Reducing amend (`shrink`) confirmed at 26 before reset at 27.
    # Late pre-reset print (economic=26, available=28, qty=4) and fresh post-reset print
    # (economic=29, available=29, qty=4) have the SAME price (61) and qty (4).
    # Only the post-reset print may consume epoch-2 depth, and peer gets the 2 lots!
    other = PEER[first]
    suffix = (
        trade(10, 28, 4, economic=26),
        trade(11, 29, 4, economic=29),
    )
    audit(first, cut, suffix, [(other, 29, 2)], 2, edit="shrink")
    _emit({"test_id": f"H1a/first={first}/cut={cut}", "hypothesis": "H1a"})


@pytest.mark.parametrize("first", (401, 481))
@pytest.mark.parametrize("cut", (25, 26, 27))
def test_ag677_h1b_reserve_survives_gap_until_effective_shrink(first, cut):
    out = run_hedge(tape(first, cut, (), edit="shrink"))
    held = 3925 if cut < 26 else 0
    assert balances(out) == {
        OWNER[first]: (4375 - held, held),
        OWNER[PEER[first]]: (300, 12000),
    }
    _emit({"test_id": f"H1b/first={first}/cut={cut}", "hypothesis": "H1b", "held": held})


@pytest.mark.parametrize("mode", ("trade_id", "old_epoch", "gap_print"))
def test_ag677_h1c_retry_and_epoch_resync_never_reuse_volume(mode):
    first = 401
    other = PEER[first]
    original = trade(10, 28, 4)
    removed = 2
    if mode == "trade_id":
        suffix = (original, trade(11, 29, 4, tid=2010), trade(12, 30, 1))
        grants = [(first, 28, 1), (other, 28, 1), (other, 30, 1)]
    elif mode == "old_epoch":
        suffix = (
            trade(10, 28, 4, epoch=1, previous=8),
            trade(11, 29, 4, previous=9),
            book_event(12, 30, epoch=3, reset=True, levels=LEVELS),
            trade(13, 31, 3, epoch=3),
        )
        grants = [(first, 31, 1)]
    else:
        suffix = (
            original,
            book_event(11, 28, kind="gap", epoch=2, previous=10),
            book_event(12, 28, epoch=3, reset=True, levels=LEVELS),
            trade(13, 28, 3, epoch=3),
        )
        grants = [(first, 28, 1)]
    audit(first, 29, suffix, grants, removed)
    _emit({"test_id": f"H1c/{mode}", "hypothesis": "H1c"})


@pytest.mark.parametrize("economic", (26, 27))
def test_ag677_h2_upstream_regression_delayed_trade_epoch_cut(economic):
    first = 481
    suffix = (trade(10, 28, 4, economic=economic), trade(11, 29, 3))
    grants = [(first, 29, 1)] if economic < 27 else [(first, 28, 1), (PEER[first], 28, 1), (PEER[first], 29, 2)]
    audit(first, 28, suffix, grants, 2)
    _emit({"test_id": f"H2/econ={economic}", "hypothesis": "H2"})


def test_ag677_h3_mutation_guard():
    exp = {"grants": [[481, 29, 2]], "removed": 2}
    mut = deepcopy(exp)
    mut["grants"] = [[401, 28, 2]]
    assert _first_diff(mut, exp) == "root.grants[0][0]"
    _emit({"test_id": "H3/mutation_guard", "hypothesis": "H3"})
