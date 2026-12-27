"""AG590. protection after parent change."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_replay import FinancialOperation
from tests.algorithms_q12110.test_q12110_public import balances, commands, fills, run

from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_protection_after_parent_change import bracket
from tests.q12116.test_recorded_algorithm_contract import bundle, report

SEED = 20261590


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
            "round": "AG590",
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


@pytest.mark.parametrize("oco", ["trigger", "fill"])
@pytest.mark.parametrize("locus", ["native", "client"])
@pytest.mark.parametrize("late", [0, 2])
@pytest.mark.parametrize("partial", [1, 4])
def test_ag590_h1a_partial_profit_and_parent_fill(
    request, oco: str, locus: str, late: int, partial: int
):
    out = run(charged(bracket(oco, locus, 2, late, partial, split=False), 1))
    rows = fills(out)
    inv = 0
    entry = 10 + (late if locus == "client" else 0)
    for r in rows:
        inv += r["side"] * r["fill_delta_lots"]
        assert 0 <= inv <= entry
    profits = sum(r["fill_delta_lots"] for r in rows if r["fill_price_ticks"] == 110)
    stops = sum(r["fill_delta_lots"] for r in rows if r["fill_price_ticks"] == 90)
    assert all(r["reduce_only"] for r in commands(out) if r["command_kind"] == 0 and r["side"] == -1)
    assert list(out.native.order_execution.report_fee_counts) == [1] * len(rows)
    exp_nav = 20000 + 10 * (2 * partial - entry) - len(rows)
    got = {
        "entry": int(sum(r["fill_delta_lots"] for r in rows if r["side"] == 1)),
        "profits": int(profits),
        "stops": int(stops),
        "end_inv": int(inv),
        "nav": int(out.nav),
    }
    exp = {"entry": entry, "profits": partial, "stops": entry - partial, "end_inv": 0, "nav": exp_nav}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    actual_fills = [[int(r["order_id"]), int(r["side"] * r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in rows]
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"oco": oco, "locus": locus, "late": late, "partial": partial},
        "clock": {"feedback": 2, "cancel_latency": 4},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"mut_check": "root.nav"},
    })


@pytest.mark.parametrize("oco", ["trigger", "fill"])
@pytest.mark.parametrize("locus", ["native", "client"])
def test_ag590_h1b_feedback_latency_invariance(request, oco: str, locus: str):
    r0 = charged(bracket(oco, locus, 0, 2, 4, split=False), 1)
    r2 = charged(bracket(oco, locus, 2, 2, 4, split=False), 1)
    assert r0.order_bundle.profile.feedback_latency_ns != r2.order_bundle.profile.feedback_latency_ns
    o0, o2 = run(r0), run(r2)
    g0 = {"nav": int(o0.nav), "n_fills": len(fills(o0))}
    g2 = {"nav": int(o2.nav), "n_fills": len(fills(o2))}
    assert _first_diff(g0, g2) is None
    mut = deepcopy(g0)
    mut["nav"] += 1
    assert _first_diff(mut, g2) == "root.nav"
    actual_fills = [[int(r["order_id"]), int(r["side"] * r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in fills(o0)]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"oco": oco, "locus": locus},
        "clock": {"feedback": [0, 2]},
        "got": g0,
        "exp": g2,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("oco", ["trigger", "fill"])
def test_ag590_h2_regression_split_stops(request, oco: str):
    out = run(charged(bracket(oco, "native", 0, 1, 4, split=True), 1))
    actual_fills = [[int(r["order_id"]), int(r["side"] * r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in fills(out)]
    assert balances(out)[0, 1][:2] == (0, 0)
    exp_nav = 20000 + 10 * (8 - 10) - len(actual_fills)
    assert int(out.nav) == exp_nav
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"oco": oco},
        "clock": {"regression": "split_true"},
        "got": {"nav": int(out.nav), "base_avail": int(balances(out)[0, 1][0])},
        "exp": {"nav": exp_nav, "base_avail": 0},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_ag590_h3_recorded_profile_rejects_revision_guard(request, mode: str):
    original = report(order_id=100)
    if mode == "cumulative":
        original = replace(original, mode=mode, fill_id=None, price_ticks=None, cumulative_sequence=1)
    op = original.operation
    new = replace(op, revision=1, available_at=30, payload=(0, 0, 2))
    corr = FinancialOperation(31, op.source_event_id, "correction", (op.operation_id,), op.economic_at, 30, revision=1, replacement=new)
    revised = replace(original, report_id=18, report_revision=1, previous_report_id=17, quantity_lots=2, event_id=32, source_id=32, available_at=30, received_at=35, operation=corr)
    with pytest.raises(ValueError, match="does not support report corrections") as exc:
        bundle(profile=replace(bundle().profile, report_mode=mode), recorded_reports=(original, revised))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"mode": mode},
        "clock": {"guard": "does_not_support_report_corrections"},
        "got": {"error_type": type(exc.value).__name__},
        "exp": {"error_type": "ValueError"},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": "recorded_revision_rejected"},
    })
