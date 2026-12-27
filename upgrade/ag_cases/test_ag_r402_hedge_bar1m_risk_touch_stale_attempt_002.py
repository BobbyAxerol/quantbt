"""AG402 independent audit: Hedge BAR1M risk touch — places standing reduce-only
GTC and bracket TP on the same long side separated by 1 tick (`cover_px=112`
vs `tp_limit=112` vs `113`), testing mark/FX availability across touch
(`earlier in (False, True)`) and genuine stale-touch rejection (`delay_kind in
("mark", "fx")`) across both `FEEDBACK_POLICIES`. Checks remaining lots,
forced maintenance recheck, exact cash, fees, and checkpoint/restore!

Hypotheses:
  - H1 [new, ENGINE] (8 cases): feedback in FEEDBACK_POLICIES,
    earlier in (False, True), delay_kind in (None, "mark") — verifies exact
    fills, terminal positions per side, cash available/reserved, fees, and
    checkpoint/restore parity.
  - H2 [regression, ENGINE] (2 cases): reference `test_bar1m_touch_reductions_precede_maintenance_at_the_same_cursor`
    (`feedback in FEEDBACK_POLICIES`).
  - H3 [new, GUARD] (2 cases): genuinely stale `fx` at touch cancels ordinary
    reduction with `"order risk valuation/profile unavailable"` (`all` fills
    exclude `COVER`).

Seed: 20261402.
Route: Bar1MCloseStreamV1 checkpoint/restore / hedge BAR1M risk touch.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES
from tests.q12116 import test_hedge_bar1m as hedge
from tests.q12116.test_hedge_bar1m_risk_touch import RECHECK, _assert_matched, _case, _run_with_checkpoint

SEED = 20261402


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


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("earlier", [False, True])
@pytest.mark.parametrize("delay_kind", [None, "mark"])
def test_ag402_h1_shared_touch_point_and_stale_mark_restore(
    request, feedback: str, earlier: bool, delay_kind
):
    req, market, schedule = _case(earlier=earlier, delay_kind=delay_kind)
    res = _run_with_checkpoint(req, market, schedule, feedback)
    if delay_kind is None:
        _assert_matched(res, cash=1028)
        exp_fills = [[hedge.ENTRY, 100, 10], [hedge.SHORT, 110, 6], [hedge.COVER, 112, 2], [101, 112, 1]]
        exp_cover_rejected = False
        exp_pos = [["long", 7, 36], ["short", -6, 0]]
        exp_cash = 1028
        exp_fees = [2, 2, 2, 2]
    else:
        ordinary, = [r for r in hedge.reports(res) if r["order_id"] == hedge.COVER and r["report_kind"] != 1]
        assert ordinary["reason"] == "order risk valuation/profile unavailable"
        # Because mark is stale at t=112, COVER (2@112) is rejected; the bracket TP
        # executes its 3-lot limit leg (order 103 @ 114) once mark refreshes at 114!
        exp_fills = [[hedge.ENTRY, 100, 10], [hedge.SHORT, 110, 6], [103, 114, 3]]
        exp_cover_rejected = True
        exp_pos = [["long", 7, 42], ["short", -6, 0]]
        exp_cash = 1000 - 2 - 2 + 3 * (114 - 100) - 2
        exp_fees = [2, 2, 2]

    (wallet,) = hedge._rows(res, "account.terminal_balances")
    got = {
        "fills": [[int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])] for r in hedge.fills(res)],
        "cover_rejected": any(
            r["order_id"] == hedge.COVER and r["reason"] == "order risk valuation/profile unavailable"
            for r in hedge.reports(res)
        ),
        "positions": sorted([str(r["position_side"]), int(r["lots"]), int(r["realized_native_count"])] for r in hedge._rows(res, "account.terminal_positions")),
        "cash_avail": int(wallet["available"]),
        "fees": [int(r["count"]) for r in hedge._rows(res, "account.fees")],
    }
    exp = {
        "fills": exp_fills,
        "cover_rejected": exp_cover_rejected,
        "positions": sorted(exp_pos),
        "cash_avail": exp_cash,
        "fees": exp_fees,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["cash_avail"] += 1
    assert _first_diff(bad, exp) == "cash_avail"

    _record(
        {
            "round": "AG402",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "earlier": earlier, "delay_kind": delay_kind},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("earlier", [False, True])
def test_ag402_h1b_two_touch_distinct_prices_and_restore(
    request, feedback: str, earlier: bool
):
    from dataclasses import replace
    from quantbt.contracts.contingent import LevelSpecV1

    req, market, schedule = _case(earlier=earlier)
    # Keep standing reduce-only COVER limit at 112 (2 lots) and move bracket TP limit
    # from 112 -> 113 (trigger 12, limit 13) so both touches fill at DISTINCT prices
    # and path distances (12 vs 13 ticks)!
    f = req.financial
    orders = f.order_bundle
    (bracket,) = orders.algorithm_bundle.tasks
    (tp,) = bracket.policy.take_profits
    tp13 = replace(tp, trigger=LevelSpecV1("distance_ticks", 12), limit=LevelSpecV1("distance_ticks", 13))
    bracket13 = replace(bracket, policy=replace(bracket.policy, take_profits=(tp13,)))
    req13 = replace(
        req,
        financial=replace(
            f,
            order_bundle=replace(
                orders, algorithm_bundle=replace(orders.algorithm_bundle, tasks=(bracket13,))
            ),
        ),
    )
    res = _run_with_checkpoint(req13, market, schedule, feedback)
    (wallet,) = hedge._rows(res, "account.terminal_balances")
    audit_rows = res.native.modeled_bar_path_fills_v1()["rows"][2:]
    got = {
        "fills": sorted([int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])] for r in hedge.fills(res)),
        "audit_distances": sorted([int(r["distance_ticks"]), "protection" in r] for r in audit_rows),
        "positions": sorted([str(r["position_side"]), int(r["lots"]), int(r["realized_native_count"])] for r in hedge._rows(res, "account.terminal_positions")),
        "cash_avail": int(wallet["available"]),
        "fees": [int(r["count"]) for r in hedge._rows(res, "account.fees")],
    }
    exp = {
        "fills": sorted([[hedge.ENTRY, 100, 10], [hedge.SHORT, 110, 6], [hedge.COVER, 112, 2], [101, 113, 1]]),
        "audit_distances": sorted([[12, False], [13, True]]),
        "positions": sorted([["long", 7, 37], ["short", -6, 0]]),
        "cash_avail": 1029,
        "fees": [2, 2, 2, 2],
    }
    assert _first_diff(got, exp) is None
    bad = deepcopy(got)
    bad["audit_distances"][1][0] = 12
    assert _first_diff(bad, exp) == "audit_distances"
    _record(
        {
            "round": "AG402",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "earlier": earlier, "cover_px": 113, "tp_px": 112},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag402_h2_reg_touch_precedes_maintenance_cursor(request, feedback: str):
    req, market, schedule = _case(earlier=True, recheck=True)
    res = _run_with_checkpoint(req, market, schedule, feedback)
    assert all(r["order_id"] != RECHECK for r in hedge.reports(res))
    (wallet,) = hedge._rows(res, "account.terminal_balances")
    assert (wallet["available"], wallet["reserved"]) == (168, 0)
    _record(
        {
            "round": "AG402",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag402_h3_stale_fx_blocks_ordinary_cover(request, feedback: str):
    req, market, schedule = _case(delay_kind="fx")
    res = _run_with_checkpoint(req, market, schedule, feedback)
    assert all(r["order_id"] != hedge.COVER for r in hedge.fills(res))
    ordinary, = [r for r in hedge.reports(res) if r["order_id"] == hedge.COVER and r["report_kind"] != 1]
    assert ordinary["reason"] == "order risk valuation/profile unavailable"
    _record(
        {
            "round": "AG402",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback},
            "expected": "stale_fx_cancels_cover",
        }
    )
