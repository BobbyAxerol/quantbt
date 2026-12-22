"""AG593. hedge bar1m risk touch."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES

from tests.q12116 import test_hedge_bar1m as hedge
from tests.q12116.test_hedge_bar1m_risk_touch import RECHECK, _assert_matched, _case, _run_with_checkpoint

SEED = 20261593


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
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
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG593",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("earlier", (False, True))
def test_ag593_h1a_standing_and_bracket_share_touch(request, feedback, earlier: bool):
    req, mkt, sched = _case(earlier=earlier)
    res = _run_with_checkpoint(req, mkt, sched, feedback)
    _assert_matched(res, cash=1028)
    actual_fills = [[int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])] for r in hedge.fills(res)]
    (wal,) = hedge._rows(res, "account.terminal_balances")
    got = {"fills": actual_fills, "cash": int(wal["available"])}
    exp = {"fills": [[int(hedge.ENTRY), 100, 10], [int(hedge.SHORT), 110, 6], [int(hedge.COVER), 112, 2], [101, 112, 1]], "cash": 1028}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["cash"] += 1
    assert _first_diff(mut, exp) == "root.cash"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": str(feedback), "earlier": earlier},
        "clock": {"earlier": earlier},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"warm_eq_cold": True, "mut_check": "root.cash"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("kind", ("mark", "fx"))
def test_ag593_h1a_stale_touch_cancels_cover(request, feedback, kind: str):
    req, mkt, sched = _case(delay_kind=kind)
    res = _run_with_checkpoint(req, mkt, sched, feedback)
    (ordinary,) = [r for r in hedge.reports(res) if r["order_id"] == hedge.COVER and r["report_kind"] != 1]
    actual_fills = [[int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])] for r in hedge.fills(res)]
    got = {"report_kind": int(ordinary["report_kind"]), "reason": str(ordinary["reason"]), "unfilled": int(ordinary["terminal_unfilled_count"])}
    exp = {"report_kind": 7, "reason": "order risk valuation/profile unavailable", "unfilled": 2}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["unfilled"] += 1
    assert _first_diff(mut, exp) == "root.unfilled"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": str(feedback), "delay_kind": kind},
        "clock": {"stale": kind},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.unfilled"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag593_h1b_point_clock_shift_invariance(request, feedback):
    req0, m0, s0 = _case(earlier=False)
    req1, m1, s1 = _case(earlier=True)
    assert m0.active_maintenance.point_risk.source.rows != m1.active_maintenance.point_risk.source.rows
    r0 = _run_with_checkpoint(req0, m0, s0, feedback)
    r1 = _run_with_checkpoint(req1, m1, s1, feedback)
    g0 = {"fills": [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in hedge.fills(r0)], "cash": int(hedge._rows(r0, "account.terminal_balances")[0]["available"])}
    g1 = {"fills": [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in hedge.fills(r1)], "cash": int(hedge._rows(r1, "account.terminal_balances")[0]["available"])}
    assert _first_diff(g0, g1) is None
    mut = deepcopy(g0)
    mut["cash"] += 1
    assert _first_diff(mut, g1) == "root.cash"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"feedback": str(feedback)},
        "clock": {"earlier": [False, True]},
        "got": g0,
        "exp": g1,
        "fills": g0["fills"],
        "raw_row_count": len(g0["fills"]),
        "raw_total_lots": sum(r[1] for r in g0["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.cash"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag593_h2_regression_reductions_precede_recheck(request, feedback):
    req, mkt, sched = _case(earlier=True, recheck=True)
    res = _run_with_checkpoint(req, mkt, sched, feedback)
    actual_fills = [[int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])] for r in hedge.fills(res)]
    got_cash = int(hedge._rows(res, "account.terminal_balances")[0]["available"])
    assert all(r["order_id"] != RECHECK for r in hedge.reports(res))
    assert got_cash == 168
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"feedback": str(feedback)},
        "clock": {"regression": "touch_precedes_recheck"},
        "got": {"cash": got_cash, "recheck_absent": all(r["order_id"] != RECHECK for r in hedge.reports(res))},
        "exp": {"cash": 168, "recheck_absent": True},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("kind", ("mark", "fx"))
def test_ag593_h3_stale_cover_absent_guard(request, kind: str):
    req, mkt, sched = _case(delay_kind=kind)
    res = _run_with_checkpoint(req, mkt, sched, FEEDBACK_POLICIES[0])
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in hedge.fills(res)]
    cover_absent = all(r[0] != int(hedge.COVER) for r in actual_fills)
    assert cover_absent
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"delay_kind": kind},
        "clock": {"guard": f"stale_{kind}_blocks_cover"},
        "got": {"cover_absent": cover_absent},
        "exp": {"cover_absent": True},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"guard": f"stale_{kind}"},
    })
