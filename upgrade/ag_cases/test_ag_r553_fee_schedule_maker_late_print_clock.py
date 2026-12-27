"""AG553. fee schedule maker late print clock."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution_rules import OrderExecutionFeeSchedule
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills

from tests.q12116.test_fee_schedule_maker_clock import assert_money, tape
from tests.q12116.test_fee_tier_working_cash import tier
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261553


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
            "round": "AG553",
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


def _measure(out):
    rows = [r for r in reports(out) if r["fill_delta_lots"]]
    fees = out.native.order_execution.report_fee_counts.tolist()
    bal = balances(out)
    return {
        "fills": [[int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"]), int(f)] for r, f in zip(rows, fees, strict=True)],
        "cash_avail": int(bal[0, 0][0]),
        "base_avail": int(bal[0, 1][0]),
        "nav": int(out.nav),
        "working_final": int(orders(out)[0]["working"]),
    }


@pytest.mark.parametrize("source", [7, 8, 9])
@pytest.mark.parametrize("schedule_mode", ["eff7_avail8", "eff8_avail7"])
@pytest.mark.parametrize("cut", [5, 7, 9])
def test_ag553_h1a_maker_fee_schedule_late_print_clock(
    request, source: int, schedule_mode: str, cut: int
):
    chg = ((7, 8, 1),) if schedule_mode == "eff7_avail8" else ((8, 7, 1),)
    raw = tape(changes=chg, prints=((source, 9, 2), (12, 12, 3)))
    out = replay(raw, cut)
    got = _measure(out)
    # First fill @ t=5 costs fee=3 (NEVER reset!).
    # New schedule (fee=1) becomes active at max(7, 8) = 8!
    # Second print (econ=source, known=9, size=2) consumes second lot iff source >= 8; else filled at t=12!
    at2 = 9 if source >= 8 else 12
    exp_seq = [(10, 5, 1, 3), (10, at2, 1, 1)]
    assert_money(out, exp_seq)
    exp = {
        "fills": [[i, t, n, f] for i, t, n, f in exp_seq],
        "cash_avail": 600 - 200 - 4,
        "base_avail": 2,
        "nav": 596,
        "working_final": 0,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["fills"][0][3] += 1
    assert _first_diff(mut, exp) == "root.fills[0][3]"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"source": source, "schedule_mode": schedule_mode, "cut": cut},
        "clock": {"partial_at": 5, "ready": 8, "print_econ": source, "print_known": 9, "final_print": 12},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": 2,
        "branch_evidence": {"first_fee_preserved": 3, "mut_check": "root.fills[0][3]"},
    })


@pytest.mark.parametrize("schedule_mode", ["eff7_avail8", "eff8_avail7"])
@pytest.mark.parametrize("source", [7, 9])
def test_ag553_h1b_future_schedule_divergence_invariance(request, schedule_mode: str, source: int):
    base_chg = (7, 8, 1) if schedule_mode == "eff7_avail8" else (8, 7, 1)
    r_lo = tape(changes=(base_chg, (15, 15, 9)), prints=((source, 9, 2), (12, 12, 3)))
    r_hi = tape(changes=(base_chg, (15, 15, 19)), prints=((source, 9, 2), (12, 12, 3)))
    assert r_lo.order_bundle.fee_profiles[0].schedules[-1].tiers != r_hi.order_bundle.fee_profiles[0].schedules[-1].tiers

    got_lo = _measure(replay(r_lo, 7))
    got_hi = _measure(replay(r_hi, 7))
    assert _first_diff(got_lo, got_hi) is None
    mut = deepcopy(got_lo)
    mut["nav"] += 1
    assert _first_diff(mut, got_hi) == "root.nav"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"schedule_mode": schedule_mode, "source": source},
        "clock": {"future_schedule_at": 15},
        "got": got_lo,
        "exp": got_hi,
        "fills": got_lo["fills"],
        "raw_row_count": len(got_lo["fills"]),
        "raw_total_lots": 2,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("source", [7, 8])
def test_ag553_h2_regression_intermediate_schedules(request, source: int):
    schedule = ((6, 6, 1), (7, 7, 3), (8, 8, 1))
    raw = tape(changes=schedule, prints=((source, 11, 3), (13, 13, 3)))
    out = replay(raw, 7)
    exp_seq = [(10, 5, 1, 3), (10, 11 if source >= 8 else 13, 1, 1)]
    assert_money(out, exp_seq)
    got = _measure(out)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"source": source},
        "clock": {"regression": "test_intermediate_schedules_and_late_superseded_revision"},
        "got": got,
        "exp": {"at2": exp_seq[1][1]},
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": 2,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("source", [6, 7])
def test_ag553_h3_late_superseded_revision_guard(request, source: int):
    # (7, 11, 3) arrives at 11 AFTER (8, 8, 1) is already known -> MUST NOT displace (8, 8, 1)!
    schedule = ((6, 6, 1), (7, 11, 3), (8, 8, 1))
    raw = tape(changes=schedule, prints=((source, 11, 3), (13, 13, 3)))
    out = replay(raw, 7)
    assert_money(out, [(10, 5, 1, 3), (10, 11, 1, 1)])
    got = _measure(out)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"source": source},
        "clock": {"guard": "superseded_late_revision"},
        "got": got,
        "exp": {"at2": 11},
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": 2,
        "branch_evidence": {"superseded_ignored": True},
    })
