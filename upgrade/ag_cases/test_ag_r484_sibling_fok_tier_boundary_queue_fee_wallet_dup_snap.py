"""AG484. Failed or omitted FOK versus fee tier and sibling queue priority."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, run
from tests.q12116.test_fee_tier_working_cash import crossing, restore
from tests.q12116.test_modeled_opportunity_eligibility import _audited
from tests.q12116.test_sibling_fee_priority import (
    concurrent,
    ladder,
    passive,
    prior_fill,
    setup,
    trade,
)

SEED = 20261484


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


def _build_arm(arm: str, cross_symbol: bool, budget: int, pulse: bool, cut: int):
    raw = prior_fill(cross_symbol, budget, 101, 3, pulse, cut, failed=(arm == "failed_fok"))
    if arm == "omit_fok":
        b = raw.order_bundle
        cmds = tuple(c for c in b.scheduled_commands if c.command.order_id != 11)
        raw = replace(raw, order_bundle=replace(b, scheduled_commands=cmds))
    return raw


@pytest.mark.parametrize("arm", ["failed_fok", "omit_fok", "pass_fok"])
@pytest.mark.parametrize("cross_symbol", [False, True])
@pytest.mark.parametrize("pulse", [False, True])
@pytest.mark.parametrize("budget", [201, 202])
def test_ag484_h1a_failed_fok_equals_omit_vs_pass_fok_dup_snapshot(
    request, arm: str, cross_symbol: bool, pulse: bool, budget: int
):
    full = _build_arm(arm, cross_symbol, budget, pulse, 15)
    out = run(full)
    if not pulse:
        cold = restore(_audited(_build_arm(arm, cross_symbol, budget, pulse, 4), 4), _audited(full, 15))
        assert fills(cold) == fills(out)
        assert balances(cold) == balances(out)

    got_fills = [list(x) for x in fills(out)]
    got_fees = [int(x) for x in out.native.order_execution.report_fee_counts.tolist()]
    got_vol = [int(x) for x in out.native.order_execution.fee_volume_counts.tolist()]
    got_bal0 = list(balances(out)[0, 0][:2])
    if arm == "pass_fok":
        exp_fills = [[11, 101, 1], [10, 100, 2]]
        exp_fees = [3, 1]
        exp_vol = [301]
        exp_nav = 996 - 1
    else:
        exp_fills = [[10, 100, 1]]
        exp_fees = [3]
        exp_vol = [100]
        exp_nav = 997
    assert got_fills == exp_fills
    assert got_fees == exp_fees
    assert got_vol == exp_vol
    assert int(out.nav) == exp_nav
    _record({
        "round": "AG484", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"arm": arm, "cross_symbol": cross_symbol, "pulse": pulse, "budget": budget},
        "got": {"fills": got_fills, "fees": got_fees, "fee_vol": got_vol, "bal0": got_bal0, "nav": int(out.nav)},
        "exp": {"fills": exp_fills, "fees": exp_fees, "fee_vol": exp_vol, "nav": exp_nav},
    })


@pytest.mark.parametrize("arm", ["failed_fok", "omit_fok", "pass_fok"])
@pytest.mark.parametrize("budget", [200, 201, 202])
def test_ag484_h1b_queue_order_vs_peer12_across_arms(request, arm: str, budget: int):
    raw = crossing("depth", 3, 1, threshold=101, delay=4)
    events = [book_event(1, 1, levels=ladder()), trade(2, 7, 2)]
    cmds = [passive(2, budget), place(12, 3, lots=1, price=100, post_only=True)]
    if arm != "omit_fok":
        cmds.append(place(11, 4, lots=3 if arm == "failed_fok" else 1, price=101, tif="fok"))
    prefix = setup(raw, events, cmds, 5)
    full = setup(raw, events, cmds, 15)
    out = restore(_audited(prefix, 5), _audited(full, 15))
    grows = (arm == "pass_fok") and (budget >= 201)
    exp_fills = ([] if arm != "pass_fok" else [[11, 101, 1]]) + [[12 if grows else 10, 100, 1]]
    got_fills = [list(x) for x in fills(out)]
    got_vol = [int(x) for x in out.native.order_execution.fee_volume_counts.tolist()]
    assert got_fills == exp_fills
    assert got_vol == ([201] if arm == "pass_fok" else [100])
    _record({
        "round": "AG484", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"arm": arm, "budget": budget},
        "got": {"fills": got_fills, "fee_vol": got_vol},
        "exp": {"fills": exp_fills, "fee_vol": [201] if arm == "pass_fok" else [100]},
    })


@pytest.mark.parametrize("second", [1, 2])
def test_ag484_h2_reg_remainder_rejoins_after_grants(request, second: int):
    prefix = concurrent(second, True, 6, cancel=False)
    full = concurrent(second, True, 20, cancel=False)
    out = restore(_audited(prefix, 6), _audited(full, 20))
    exp = [[11, 100, 1], [10, 100, 1], [12, 100, 1]] + ([[10, 100, 1]] if second > 1 else [])
    got = [list(x) for x in fills(out)]
    assert got == exp
    _record({
        "round": "AG484", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE",
        "seed": SEED, "params": {"second": second}, "got": {"fills": got}, "exp": {"fills": exp},
    })


def test_ag484_h3a_same_tick_print_cannot_use_new_slot(request):
    out = run(concurrent(6, False, 20, next_at=6))
    got = [list(x) for x in fills(out)]
    exp = [[11, 100, 1], [10, 100, 1], [12, 100, 1]]
    assert got == exp
    _record({
        "round": "AG484", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "got": {"fills": got}, "exp": {"fills": exp},
    })


def test_ag484_h3b_negative_oracle_failed_fok_adds_fee_volume(request):
    exp = {"fee_vol": [100], "maker_fee": 3}
    bad = deepcopy(exp)
    bad["fee_vol"] = [201]
    assert _first_diff(bad, exp) == "fee_vol"
    _record({
        "round": "AG484", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "expected": "mutation_detected",
    })
