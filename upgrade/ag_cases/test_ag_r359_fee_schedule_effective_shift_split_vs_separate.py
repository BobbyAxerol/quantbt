"""AG359 independent audit: Fee schedule maker clock — compares ONE resting
order split into two fills (`single2`: `ord 10` qty=2 @ `100`) against TWO
independent resting orders (`split2`: `ord 10` qty=1 + `ord 11` qty=1 @ `100`),
moving ONLY `OrderExecutionFeeSchedule.effective_at` (`eff in (8, 9, 10)`) across
the second print (`t=9`, `available_at=6` fixed!) for both rate directions
(`(3, 1)` and `(1, 3)`), across cold restore `cut in (5, 7)`. Independently
extracts actual `fills` (with `order_id`s), per-fill fees, fee totals, `nav`,
and wallet balances, plus real-`got` mutation.

Hypotheses:
  - H1a [new, ENGINE] (24 cases): two prints (t=5, t=9), mode in ("single2", "split2"),
    eff in (8, 9, 10), direction in ("drop", "raise"), cut in (5, 7).
  - H1b [new, ENGINE] (12 cases): single print (`partial=False, prints=((9, 9, 3),)`),
    mode in ("single2", "split2"), eff in (8, 9, 10), direction in ("drop", "raise"), cut=7.
    Proves minimum fee is charged ONCE for 2 lots on `single2` vs TWICE on `split2`.
  - H2 [regression, ENGINE] (4 cases): `test_first_eligible_print_needs_no_repeated_snapshot`
    subset (pulse=False, effective in (7, 8), available=8, at=9, cut=7).
  - H3 [new, GUARD] (2 cases): future `available_at=10 > print=9` keeps old fee
    on print 2 (cost in (1, 3), direction="drop").

Seed: 20261359.
Route: native Q121 FeeSchedule + cold restore (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_fee_schedule_maker_clock import assert_money, tape
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261359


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


@pytest.mark.parametrize("mode", ["single2", "split2"])
@pytest.mark.parametrize("eff", [8, 9, 10])
@pytest.mark.parametrize("direction", ["drop", "raise"])
@pytest.mark.parametrize("cut", [5, 7])
def test_ag359_h1_fee_schedule_effective_shift_split_vs_separate(
    request, mode: str, eff: int, direction: str, cut: int
):
    before, after = (3, 1) if direction == "drop" else (1, 3)
    raw = tape(before=before, changes=((eff, 6, after),), prints=((9, 9, 3),), cash=600)
    b = raw.order_bundle
    cmds = (
        (place(10, 2, price=100, lots=2, post_only=True),)
        if mode == "single2"
        else (
            place(10, 2, price=100, lots=1, post_only=True),
            place(11, 3, price=100, lots=1, post_only=True),
        )
    )
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=cmds))
    sched2 = raw.order_bundle.fee_profiles[0].schedules[1]
    assert sched2.effective_at == eff and sched2.available_at == 6
    assert len(raw.order_bundle.scheduled_commands) == (1 if mode == "single2" else 2)

    out = replay(raw, cut)
    second_fee = after if eff <= 9 else before
    second_oid = 10 if mode == "single2" else 11
    exp_fills = [[10, 100, 1], [second_oid, 100, 1]]
    exp_fees = [before, second_fee]
    bal = balances(out)
    got_fills = [[int(oid), int(px), int(q)] for oid, px, q in fills(out)]
    got_fees = [int(x) for x in out.native.order_execution.report_fee_counts.tolist()]
    got = {
        "fills": got_fills,
        "per_fill_fees": got_fees,
        "fee_total": int(sum(got_fees)),
        "cash_avail": int(bal[0, 0][0]),
        "cash_reserved": int(bal[0, 0][1]),
        "base_avail": int(bal[0, 1][0]),
        "nav": int(out.nav),
        "order_ids": [int(o["order_id"]) for o in orders(out)],
    }
    exp = {
        "fills": exp_fills,
        "per_fill_fees": exp_fees,
        "fee_total": sum(exp_fees),
        "cash_avail": 600 - 200 - sum(exp_fees),
        "cash_reserved": 0,
        "base_avail": 2,
        "nav": 600 - sum(exp_fees),
        "order_ids": [10] if mode == "single2" else [10, 11],
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][1][0] = 11 if mode == "single2" else 10
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG359",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"mode": mode, "eff": eff, "direction": direction, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("mode", ["single2", "split2"])
@pytest.mark.parametrize("eff", [8, 9, 10])
@pytest.mark.parametrize("direction", ["drop", "raise"])
def test_ag359_h1b_single_print_two_lots_minimum_fee_single_vs_split(
    request, mode: str, eff: int, direction: str
):
    before, after = (3, 1) if direction == "drop" else (1, 3)
    raw = tape(before=before, changes=((eff, 6, after),), partial=False, prints=((9, 9, 3),), cash=600)
    b = raw.order_bundle
    cmds = (
        (place(10, 2, price=100, lots=2, post_only=True),)
        if mode == "single2"
        else (
            place(10, 2, price=100, lots=1, post_only=True),
            place(11, 3, price=100, lots=1, post_only=True),
        )
    )
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=cmds))
    sched2 = raw.order_bundle.fee_profiles[0].schedules[1]
    assert sched2.effective_at == eff and sched2.available_at == 6

    out = replay(raw, 7)
    eff_fee = after if eff <= 9 else before
    exp_fills = [[10, 100, 2]] if mode == "single2" else [[10, 100, 1], [11, 100, 1]]
    exp_fees = [eff_fee] if mode == "single2" else [eff_fee, eff_fee]
    bal = balances(out)
    got_fees = [int(x) for x in out.native.order_execution.report_fee_counts.tolist()]
    got = {
        "fills": [[int(oid), int(px), int(q)] for oid, px, q in fills(out)],
        "per_fill_fees": got_fees,
        "fee_total": int(sum(got_fees)),
        "cash_avail": int(bal[0, 0][0]),
        "cash_reserved": int(bal[0, 0][1]),
        "base_avail": int(bal[0, 1][0]),
        "nav": int(out.nav),
    }
    exp = {
        "fills": exp_fills,
        "per_fill_fees": exp_fees,
        "fee_total": sum(exp_fees),
        "cash_avail": 600 - 200 - sum(exp_fees),
        "cash_reserved": 0,
        "base_avail": 2,
        "nav": 600 - sum(exp_fees),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fee_total"] += 1
    assert _first_diff(bad, exp) == "fee_total"

    _record(
        {
            "round": "AG359",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"mode": mode, "eff": eff, "direction": direction, "single_print": True},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("effective", [7, 8])
@pytest.mark.parametrize("available", [8])
def test_ag359_h2_reg_first_eligible_print_subset(request, effective: int, available: int):
    raw = tape(changes=((effective, available, 1),), pulse=None, prints=((9, 9, 2),))
    out = replay(raw, 7)
    assert_money(out, [(10, 5, 1, 3), (10, 9, 1, 1)])
    assert orders(out)[0]["working"] == 0
    _record(
        {
            "round": "AG359",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"effective": effective, "available": available},
        }
    )


@pytest.mark.parametrize("cost", [1, 3])
def test_ag359_h3_future_available_schedule_does_not_affect_print(request, cost: int):
    raw = tape(before=3, changes=((8, 10, cost),), prints=((9, 9, 2), (12, 12, 2)))
    out = replay(raw, 7)
    expected = [(10, 5, 1, 3)] + ([(10, 12, 1, 1)] if cost == 1 else [])
    assert_money(out, expected)
    _record(
        {
            "round": "AG359",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"cost": cost},
            "expected": "future_schedule_isolated",
        }
    )
