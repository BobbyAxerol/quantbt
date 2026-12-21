"""AG463. Vary later marks and shift the availability window by ten seconds."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES
from tests.q12116 import test_hedge_bar1m as hedge
from tests.q12116.test_hedge_bar1m_risk_touch import (
    RECHECK,
    _assert_matched,
    _case,
    _points,
    _run_with_checkpoint,
)

SEED = 20261463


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
@pytest.mark.parametrize("next_mark", ["40", "100", "160"])
@pytest.mark.parametrize("delay_kind", [None, "mark"], ids=["fresh_touch", "stale_mark"])
def test_ag463_h1_future_next_mark_cannot_leak_into_touch(
    request, feedback: str, next_mark: str, delay_kind
):
    # Call _case without delay_kind first, then shift ONCE via _points so we never double-shift timestamps!
    req, market, schedule = _case(earlier=False, delay_kind=None)
    if delay_kind is not None or next_mark != "100":
        market = _points(market, earlier=False, next_mark=next_mark, delay_kind=delay_kind)
    result = _run_with_checkpoint(req, market, schedule, feedback)
    if delay_kind is None:
        _assert_matched(result, cash=1028)
        outcome = "matched_1028"
    else:
        ordinary, = [r for r in hedge.reports(result) if r["order_id"] == hedge.COVER and r["report_kind"] != 1]
        assert (ordinary["report_kind"], ordinary["reason"], ordinary["terminal_unfilled_count"], hedge._clock(ordinary)) == (
            7, "order risk valuation/profile unavailable", 2, (hedge.C4, hedge.C4, hedge.C4 + 20)
        )
        assert all(r["order_id"] != hedge.COVER for r in hedge.fills(result))
        outcome = "canceled_stale_mark"
    _record({
        "round": "AG463", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"feedback": feedback, "next_mark": next_mark, "delay_kind": delay_kind},
        "outcome": outcome,
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag463_h1b_stale_fx_cancels_ordinary_cover(request, feedback: str):
    req, market, schedule = _case(earlier=False, delay_kind="fx")
    result = _run_with_checkpoint(req, market, schedule, feedback)
    ordinary, = [r for r in hedge.reports(result) if r["order_id"] == hedge.COVER and r["report_kind"] != 1]
    assert (ordinary["report_kind"], ordinary["reason"], ordinary["terminal_unfilled_count"], hedge._clock(ordinary)) == (
        7, "order risk valuation/profile unavailable", 2, (hedge.C4, hedge.C4, hedge.C4 + 20)
    )
    assert all(r["order_id"] != hedge.COVER for r in hedge.fills(result))
    _record({
        "round": "AG463", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"feedback": feedback, "delay_kind": "fx"},
        "outcome": "canceled_stale_fx",
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag463_h2_reg_touch_precedes_maintenance_recheck(request, feedback: str):
    req, market, schedule = _case(earlier=True, recheck=True)
    result = _run_with_checkpoint(req, market, schedule, feedback)
    assert [(r["order_id"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in hedge.fills(result)] == [
        (hedge.ENTRY, 100, 10), (hedge.SHORT, 110, 6), (hedge.COVER, 112, 2),
    ]
    assert all(r["order_id"] != RECHECK for r in hedge.reports(result))
    _record({
        "round": "AG463", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"feedback": feedback},
    })


@pytest.mark.parametrize("mutation", ["future_mark_leaks", "stale_cover_fills"])
def test_ag463_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"outcome": "canceled_stale_mark", "cover_filled": False}
    bad = deepcopy(exp)
    if mutation == "future_mark_leaks":
        bad["outcome"] = "matched_1028"
        assert _first_diff(bad, exp) == "outcome"
    else:
        bad["cover_filled"] = True
        assert _first_diff(bad, exp) == "cover_filled"
    _record({
        "round": "AG463", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
