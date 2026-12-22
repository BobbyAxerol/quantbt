"""AG599. inverted correction receipts."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports

from tests.q12116.test_inverted_correction_receipts import (
    balances,
    chain,
    check_physical,
    check_snapshot,
    run,
    simulate,
    stream,
)

SEED = 20261599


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
            "round": "AG599",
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


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cancel", [False, True])
@pytest.mark.parametrize("q1,q2", [(0, 3), (3, 0), (3, 2), (4, 1)])
def test_ag599_h1a_inverted_receipts_across_gaps(
    request, mode: str, cancel: bool, q1: int, q2: int
):
    times = (20, 14, 18)
    batch, baseline = run(chain(q1, q2, times, mode, cancel=cancel))
    cold, continued = stream(q1, q2, times, mode, cancel, (9, 11, 13, 15, 19, 21, 27))
    assert cold == batch
    for snap in batch:
        if snap[0] >= 14:
            check_snapshot(snap, q1, q2, times, cancel)
    check_physical(baseline, q1, q2, cancel)
    check_physical(continued, q1, q2, cancel)
    assert reports(baseline) == reports(continued)
    got = {"nav": int(continued.nav), "bal": [int(x) for x in balances(continued.native)]}
    exp = {"nav": 800 + 3 * q2, "bal": [int(x) for x in balances(baseline.native)]}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"mode": mode, "cancel": cancel, "q1": q1, "q2": q2},
        "clock": {"times": list(times)},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"batch_eq_cold": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cancel", [False, True])
def test_ag599_h1b_final_revision_prefix_invariance(request, mode: str, cancel: bool):
    r0 = chain(2, 0, (20, 14, 18), mode, cancel=cancel)
    r3 = chain(2, 3, (20, 14, 18), mode, cancel=cancel)
    assert r0.order_bundle.recorded_reports != r3.order_bundle.recorded_reports
    v0, o0 = run(r0)
    v3, o3 = run(r3)
    p0 = [v for v in v0 if v[0] < 18]
    p3 = [v for v in v3 if v[0] < 18]
    assert p0 == p3
    g0 = {"prefix_len": len(p0), "nav": int(o0.nav)}
    g3 = {"prefix_len": len(p3), "nav": int(o3.nav)}
    assert g0["prefix_len"] == g3["prefix_len"]
    assert (g0["nav"], g3["nav"]) == (800, 809)
    mut = deepcopy(g0)
    mut["prefix_len"] += 1
    assert _first_diff(mut, {"prefix_len": len(p3), "nav": 800}) == "root.prefix_len"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"mode": mode, "cancel": cancel},
        "clock": {"q2": [0, 3]},
        "got": g0,
        "exp": {"prefix_len": g3["prefix_len"], "nav": 800},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.prefix_len"},
    })


@pytest.mark.parametrize("q1,q2,known,lots,accepted", [(0, 3, 498, 3, False), (3, 0, 204, 4, True)])
def test_ag599_h2_regression_physical_cash_admission(
    request, q1: int, q2: int, known: int, lots: int, accepted: bool
):
    raw = chain(q1, q2, (20, 14, 18), "incremental", cancel=True)
    cmd = replace(raw.order_bundle.scheduled_commands[0].command, order_id=13, command_id=13, demand_count=lots)
    views, out = run(raw, cmd)
    got_known = int(next(book for t, book, _ in views if t == 15)[0])
    (resp,) = [r for r in reports(out) if r["order_id"] == 13]
    assert got_known == known
    assert int(resp["report_kind"]) == (1 if accepted else 2)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"q1": q1, "q2": q2, "lots": lots},
        "clock": {"regression": "physical_cash_admission"},
        "got": {"known": got_known, "report_kind": int(resp["report_kind"])},
        "exp": {"known": known, "report_kind": 1 if accepted else 2},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("mutation", ["absent", "fork"])
def test_ag599_h3_broken_revision_chain_guard(request, mutation: str):
    raw = chain(3, 2, (20, 18, 14), "incremental")
    b = raw.order_bundle
    initial, peer, first, last = b.recorded_reports
    rows = [initial, peer, first]
    if mutation == "absent":
        rows.pop()
    else:
        last = replace(last, previous_report_id=initial.report_id)
    with pytest.raises(ValueError) as err:
        simulate(replace(raw, order_bundle=replace(b, recorded_reports=(*rows, last), decision_times=())))
    corr = int(err.value.quantbt_financial_partial.order_execution.correction_count)
    exp_corr = 0 if mutation == "absent" else 1
    assert corr == exp_corr
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"mutation": mutation},
        "clock": {"guard": f"broken_chain_{mutation}"},
        "got": {"correction_count": corr, "error_type": type(err.value).__name__},
        "exp": {"correction_count": exp_corr, "error_type": "ValueError"},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": mutation},
    })
