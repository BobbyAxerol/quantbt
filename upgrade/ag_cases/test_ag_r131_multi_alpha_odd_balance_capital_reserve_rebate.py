"""AG131 independent audit: Multi-alpha odd balances, exposure split across multiple intents
(1x4 vs 2x2 vs 1+1+2), capital withdrawal against active reserve at exact 1-minor boundary,
partial fill with maker rebate, and per-receipt root-vs-claims conservation.

Goal: RETEST_AG81_107_AND_AG130_133_VI.md.
Pinned runtime: 374ab03 / native fix2 ELF 6c2f5566.
Seed: 20261131.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio._capital import CapitalController, CapitalIntent, CapitalResources
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_depth_definition_epoch import _audited

SEED = 20261131


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _with_rebate(raw, *, maker_rate="-0.01", taker_rate="0.01", opening=1000):
    b = raw.order_bundle
    inst = replace(
        b.instruments[0],
        maker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate=maker_rate, minimum_count=0),),
        taker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate=taker_rate, minimum_count=0),),
    )
    return replace(raw, opening_balances=((0, 0, (opening, 0, 0, 0, 0, 0, 0)),), order_bundle=replace(b, instruments=(inst,)))


def test_ag131_h1_exposure_split_1x4_vs_2x2_vs_112_with_rebate():
    """H1: Splitting BUY 4 @ 100 across 1x4, 2x2, and 1+1+2 with maker rebate (-0.01) yields identical cash & base."""
    def _run_split(qtys):
        cmds = [place(10 + i, 2 + i, lots=q, price=100, tif="gtc") for i, q in enumerate(qtys)]
        raw = _with_rebate(request(
            [
                book_event(1, 1, levels=((1, 100, 1), (-1, 105, 5))),
                book_event(2, 10, kind="trade", trade_id=301, aggressor_side=-1, price_ticks=100, lots=5, previous=1),
            ],
            cmds,
        ), maker_rate="-0.01", opening=1000)
        return run(_audited(raw, 100).financial)

    r1 = _run_split([4])
    r2 = _run_split([2, 2])
    r3 = _run_split([1, 1, 2])
    # 4 lots @ 100 = 400 cost, maker rebate -1% = +4 -> cash = 1000 - 400 + 4 = 604, reserved = 0, base = 4
    for r in (r1, r2, r3):
        assert balances(r)[(0, 0)][0] == 604
        assert balances(r)[(0, 0)][1] == 0
        assert balances(r)[(0, 1)][0] == 4
    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert balances(r1)[(0, 0)][0] == 605
    _record({"round": "AG131", "case": "split_1x4_2x2_112_rebate", "cash": 604, "base": 4})


def test_ag131_h2_h3_capital_withdrawal_with_reserve_exact_1_minor_boundary():
    """H2/H3: Capital withdrawal & allocation against active reserve at exact 1-minor boundary + per-receipt conservation."""
    owners = ("alpha_1", "alpha_2", "alpha_3")
    ctrl = CapitalController(owners, 1001)  # odd total!
    # Step 1: Grant odd shares (334, 334, 333) -> treasury == 0
    res1 = CapitalResources(1, 1001, 1001, ())
    out1 = ctrl.apply((
        CapitalIntent(1, "grant", "alpha_1", 334),
        CapitalIntent(2, "grant", "alpha_2", 334),
        CapitalIntent(3, "grant", "alpha_3", 333),
    ), expected_version=0, resources=res1)
    assert all(o.status == "ACCEPTED" for o in out1)
    assert ctrl.view().treasury == 0 and sum(ctrl.view().claims.values()) == 1001

    # After 3 applied grants in one batch, version advances by 3 (per Codex REVIEW 10:03:21Z)
    v_after_grants = ctrl.view().version
    assert v_after_grants == 3

    # Step 2: alpha_1 has owner_margin=200 with claim=334 -> max recallable = 134!
    # Attempt recall of 135 (1 minor over!) on SAME owner alpha_1 -> WAIT/REJECTED with zero mutation!
    res2 = CapitalResources(2, 801, 801, (("alpha_1", 200),))
    before = (ctrl.view().treasury, dict(ctrl.view().claims), ctrl.view().version)
    out_over = ctrl.apply((CapitalIntent(4, "recall", "alpha_1", 135, allow_partial=False),), expected_version=v_after_grants, resources=res2)
    assert out_over[0].status in ("WAIT", "REJECTED")
    assert (ctrl.view().treasury, dict(ctrl.view().claims), ctrl.view().version) == before

    # Step 3: Recall exact free portion 134 on SAME owner alpha_1 -> ACCEPTED!
    res3 = CapitalResources(3, 801, 801, (("alpha_1", 200),))
    out_ok = ctrl.apply((CapitalIntent(5, "recall", "alpha_1", 134, allow_partial=False),), expected_version=v_after_grants, resources=res3)
    assert out_ok[0].status == "ACCEPTED"
    assert ctrl.view().treasury == 134 and dict(ctrl.view().claims) == {"alpha_1": 200, "alpha_2": 334, "alpha_3": 333}
    assert ctrl.view().treasury + sum(ctrl.view().claims.values()) == 1001
    _record({"round": "AG131", "case": "odd_balance_reserve_1minor_boundary", "version_after_grants": v_after_grants, "treasury": 134, "claims": dict(ctrl.view().claims)})
