"""AG583. fee tier working cash."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, run

from tests.q12116.test_fee_tier_working_cash import crossing
from tests.q12116.test_modeled_opportunity_eligibility import _quote

SEED = 20261583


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
            "round": "AG583",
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


@pytest.mark.parametrize("path", ["depth", "quote"])
@pytest.mark.parametrize("threshold", [199, 200, 201])
@pytest.mark.parametrize("gap", [-1, 0, 1])
def test_ag583_h1a_crossing_tier_and_next_order_cash(
    request, path: str, threshold: int, gap: int
):
    before, after = 3, 1
    unit = 100 + (after if 200 >= threshold else before)
    cash = 200 + before + 4 * unit + gap
    out = run(crossing(path, before, after, cash=cash, threshold=threshold, second=True))
    held = (3 + int(gap >= 0)) * unit
    got = {
        "fills": [list(x) for x in fills(out)],
        "fees": [int(x) for x in out.native.order_execution.report_fee_counts.tolist()],
        "volume": [int(x) for x in out.native.order_execution.fee_volume_counts.tolist()],
        "cash": [int(x) for x in balances(out)[0, 0][:2]],
        "working": int(sum(r["working"] for r in orders(out))),
        "rejected": any(r["command_id"] == 11 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY" for r in reports(out)),
        "nav": int(out.nav),
    }
    exp = {
        "fills": [[10, 100, 2]],
        "fees": [before],
        "volume": [200],
        "cash": [cash - 200 - before - held, held],
        "working": 3 + int(gap >= 0),
        "rejected": gap < 0,
        "nav": cash - before,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["working"] += 1
    assert _first_diff(mut, exp) == "root.working"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"path": path, "threshold": threshold, "gap": gap},
        "clock": {"before": before, "after": after},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": 2,
        "branch_evidence": {"mut_check": "root.working"},
    })


@pytest.mark.parametrize("path", ["depth", "quote"])
@pytest.mark.parametrize("threshold", [199, 201])
def test_ag583_h1b_future_noncrossing_event_invariance(request, path: str, threshold: int):
    def build(px: int):
        raw = crossing(path, 3, 1, threshold=threshold, second=True)
        b = raw.order_bundle
        if path == "depth":
            snap = book_event(2, 12, levels=((-1, px, 2),), previous=1)
            return replace(raw, order_bundle=replace(b, liquidity_bundle=replace(b.liquidity_bundle, events=(*b.liquidity_bundle.events, snap))))
        q = replace(_quote(55, 12, age=1, lots=1, role="taker"), price_ticks=px, side=-1)
        return replace(raw, order_bundle=replace(b, opportunities=(*b.opportunities, q)))

    r1, r2 = build(105), build(107)
    assert r1.order_bundle != r2.order_bundle
    o1, o2 = run(r1), run(r2)
    g1 = {"fills": [list(x) for x in fills(o1)], "volume": [int(x) for x in o1.native.order_execution.fee_volume_counts.tolist()], "nav": int(o1.nav)}
    g2 = {"fills": [list(x) for x in fills(o2)], "volume": [int(x) for x in o2.native.order_execution.fee_volume_counts.tolist()], "nav": int(o2.nav)}
    assert _first_diff(g1, g2) is None
    mut = deepcopy(g1)
    mut["nav"] += 1
    assert _first_diff(mut, g2) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"path": path, "threshold": threshold},
        "clock": {"future_at": 12},
        "got": g1,
        "exp": g2,
        "fills": g1["fills"],
        "raw_row_count": len(g1["fills"]),
        "raw_total_lots": sum(x[2] for x in g1["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("path", ["depth", "quote"])
def test_ag583_h2_regression_unfunded_partial_leaves_depth(request, path: str):
    raw = crossing(path, 1, 3, cash=509)
    b = raw.order_bundle
    second = place(11, 5, price=100, lots=2, tif="fok")
    out = run(replace(raw, order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, second))))
    got_fills = [list(x) for x in fills(out)]
    assert got_fills == [[11, 100, 2]]
    assert balances(out)[0, 0][:2] == (308, 0)
    assert int(out.nav) == 508
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"path": path},
        "clock": {"regression": "unfunded_partial_leaves_depth"},
        "got": {"fills": got_fills, "nav": int(out.nav)},
        "exp": {"fills": [[11, 100, 2]], "nav": 508},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[2] for r in got_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("path", ["depth", "quote"])
def test_ag583_h3_unfunded_tier_rollback_guard(request, path: str):
    out = run(crossing(path, 1, 3, cash=509))
    got_fills = [list(x) for x in fills(out)]
    got_vol = [int(x) for x in out.native.order_execution.fee_volume_counts.tolist()]
    reasons = [r["reason"] for r in reports(out) if r["reason"]]
    assert got_fills == []
    assert got_vol == [0]
    assert balances(out)[0, 0][:2] == (509, 0)
    assert "INSUFFICIENT_NATIVE_CURRENCY" in reasons
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"path": path},
        "clock": {"guard": "INSUFFICIENT_NATIVE_CURRENCY"},
        "got": {"fill_count": len(got_fills), "volume": got_vol[0], "reasons": reasons},
        "exp": {"fill_count": 0, "volume": 0, "reason": "INSUFFICIENT_NATIVE_CURRENCY"},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[2] for r in got_fills),
        "branch_evidence": {"guard": "INSUFFICIENT_NATIVE_CURRENCY"},
    })
