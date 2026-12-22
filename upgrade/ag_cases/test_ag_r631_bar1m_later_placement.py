"""AG631 independent audit: BAR1M later placement inside a sealed minute —
a later order arrives before receipt of the first IOC fill without rewriting
or blocking the first close, verified across both feedback policies, delta
boundaries around `MANDATE_AT`, retry marks, and warm/cold checkpoint restore!

Source fixture: `test_bar1m_later_placement.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (20 cases): `feedback in FEEDBACK_POLICIES` x
    `delta in (-1, 0, 1, 10s, 10s+1)` x `(retry_minute, mark, extra)` in
    `((0, "65", 2), (1, "80", 0))` at `cut=PRE_RECEIPT`, verifying exact fills,
    reply order 30 report ordering vs first fill, fees, terminal position/realized,
    cash available/reserved, and cold==warm postings!
  - H1b [new, ENGINE] (4 cases): `feedback in FEEDBACK_POLICIES` x
    `cut in (C3-1, PRE_RECEIPT)` at `delta=1, retry_minute=1, mark="65", extra=2`
    verifying exact restore across sealed minute boundary.
  - H2 [regression, ENGINE] (2 cases): `delta=0` tie at `MANDATE_AT` for both
    feedback policies checking `first["report_id"] > reply["report_id"]`.
  - H3 [new, GUARD] (2 cases): Future mark recovery (`"80"` vs `"65"`) only alters
    retry fill without touching the first close + `_first_diff` mutation check.

Seed: 20261631.
Route: prepare_bar1m_close + endpoint().simulate + cold_result.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.q12116 import test_oma_bar1m_active_maintenance as m
from tests.q12116.test_bar1m_later_placement import at_cursor
from tests.q12116.test_bar1m_pooled_composition import cold_result

SEED = 20261631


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
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG631",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _check_case(feedback, delta: int, retry_minute: int, mark: str, extra: int, cut: int):
    req, actor_type = at_cursor(delta)
    inputs = m.repeated_inputs(minute_offset=retry_minute, future_mark=mark)
    prepared = m.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    out = m.endpoint().simulate(financial_request=req, market_inputs=inputs, strategy=actor_type(), feedback_policy=feedback)
    cold = cold_result(prepared, actor_type, cut, m.END)
    assert m.reports(out) == m.reports(cold)
    for page in ("account.cash_postings", "account.position_postings", "account.fees"):
        assert m._rows(out, page) == m._rows(cold, page)
    exp_fills = [[100, 100, 10], [300, 66, 4]] + ([[301, 67, extra]] if extra else [])
    reply, = [r for r in m.reports(out) if r["order_id"] == 30]
    first = m.fills(out)[1]
    fees = [int(row["count"]) for row in m._rows(out, "account.fees")]
    pnl = -34 * 4 - 33 * extra
    pos, = m._rows(out, "account.terminal_positions")
    cash, = [row for row in m._rows(out, "account.terminal_balances") if row["currency"] == 1]
    got = {
        "fills": [[int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])] for r in m.fills(out)],
        "reply_kind": int(reply["report_kind"]),
        "reply_working": int(reply["working_count"]),
        "first_before_reply": bool(first["report_id"] < reply["report_id"]),
        "fees": fees,
        "pos_lots": int(pos["lots"]),
        "realized": int(pos["realized_native_count"]),
        "cash_avail": int(cash["available"]),
        "cash_res": int(cash["reserved"]),
    }
    exp = {
        "fills": exp_fills,
        "reply_kind": 2,
        "reply_working": 0,
        "first_before_reply": bool(delta > 0),
        "fees": [2] * len(exp_fills),
        "pos_lots": 6 - extra,
        "realized": pnl,
        "cash_avail": 300 + pnl - sum(fees),
        "cash_res": 0,
    }
    return got, exp


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("delta", [-1, 0, 1, 10 * m.SECOND, 10 * m.SECOND + 1])
@pytest.mark.parametrize("retry_minute,mark,extra", [(0, "65", 2), (1, "80", 0)])
def test_ag631_h1a_later_placement_preserves_first_close(request, feedback, delta: int, retry_minute: int, mark: str, extra: int):
    got, exp = _check_case(feedback, delta, retry_minute, mark, extra, m.PRE_RECEIPT)
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": feedback, "delta": delta, "retry_minute": retry_minute, "mark": mark},
        "clock": {"cut": m.PRE_RECEIPT},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "branch_evidence": {"first_before_reply": got["first_before_reply"]},
    })


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("cut", [m.C3 - 1, m.PRE_RECEIPT])
def test_ag631_h1b_restore_cuts(request, feedback, cut: int):
    got, exp = _check_case(feedback, 1, 1, "65", 2, cut)
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"feedback": feedback, "cut": cut},
        "clock": {"restore": True},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "branch_evidence": {"warm_cold_parity": True},
    })


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
def test_ag631_h2_regression_delta_zero_tie(request, feedback):
    got, exp = _check_case(feedback, 0, 1, "65", 2, m.PRE_RECEIPT)
    assert _first_diff(got, exp) is None
    assert got["first_before_reply"] is False
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"feedback": feedback, "delta": 0},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"tie_order_ok": True},
    })


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
def test_ag631_h3_future_mark_and_mutation_guard(request, feedback):
    g65, _ = _check_case(feedback, 1, 1, "65", 2, m.PRE_RECEIPT)
    g80, _ = _check_case(feedback, 1, 1, "80", 0, m.PRE_RECEIPT)
    assert g65["fills"][:2] == g80["fills"][:2] == [[100, 100, 10], [300, 66, 4]]
    assert g65["pos_lots"] == 4 and g80["pos_lots"] == 6
    mut = deepcopy(g80)
    mut["pos_lots"] = 4
    assert _first_diff(mut, g80) == "root.pos_lots"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"feedback": feedback},
        "clock": {"guard": "future_mark_isolation"},
        "got": {"pos_65": g65["pos_lots"], "pos_80": g80["pos_lots"]},
        "exp": {"pos_65": 4, "pos_80": 6},
        "branch_evidence": {"mut_check": "root.pos_lots"},
    })
