"""AG402. Same-price GTC and bracket with delayed mark, plus guards."""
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
