"""AG568. halt trailing shifted quote funding."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports

from tests.q12116.test_halt_trailing_settlement import tape
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart

SEED = 20261568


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
            "round": "AG568",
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


def _build_q1(side: int, clip: int, move: int, q1_at: int, cut: int = 100, *, future_px: int | None = None):
    req = tape(side, clip, move, cut)
    f = req.financial
    b = f.order_bundle
    opps = []
    for q in b.opportunities:
        if q.liquidity_id == 13:
            if q1_at <= cut:
                opps.append(replace(q, economic_at=q1_at, available_at=q1_at, received_at=q1_at))
        else:
            opps.append(q)
    if future_px is not None and 25 <= cut:
        opps.append(_quote(15, 25, -side, 5, 100 + side * future_px))
    return replace(req, financial=replace(f, order_bundle=replace(b, opportunities=tuple(opps))))


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("move", [-9, 17, 18])
@pytest.mark.parametrize("q1_at", [14, 16, 18])
def test_ag568_h1a_halt_trailing_shifted_quote_and_funding(
    request, side: int, move: int, q1_at: int
):
    clip = 1
    full = _build_q1(side, clip, move, q1_at, 100)
    direct = _simulate(full)
    cold = restart(_build_q1(side, clip, move, q1_at, 13), full)
    assert reports(direct) == reports(cold)
    for page in ("account.cash_postings", "account.position_postings", "carry.funding_payments", "carry.entitlements"):
        assert direct.financial_audit_page(page, 0)["rows"] == cold.financial_audit_page(page, 0)["rows"]
    amt = int(cold.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"])
    got_fills = [[int(r["economic_at"]), int(r["received_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in reports(cold) if r["fill_delta_lots"]]
    exp_fills = [[4, 7, 5, 100]]
    if move <= 17:
        exp_fills.extend([[q1_at, q1_at + 3, clip, 100 + side * 12], [20, 23, 5 - clip, 100 - side * 7]])
    got = {"funding_amt": amt, "fills": got_fills}
    exp = {"funding_amt": -side * 5, "fills": exp_fills}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    if move <= 17:
        assert int(cold.nav) == 20000 + 12 * clip - 7 * (5 - clip) - side * 5
    mut = deepcopy(got)
    mut["funding_amt"] += 1
    assert _first_diff(mut, exp) == "root.funding_amt"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "move": move, "q1_at": q1_at},
        "clock": {"peak": 7, "drop": 9, "q1_at": q1_at, "q2_at": 20},
        "got": got,
        "exp": exp,
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[2] for r in got_fills),
        "branch_evidence": {"warm_eq_cold": True, "mut_check": "root.funding_amt"},
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("q1_at", [14, 16])
def test_ag568_h1b_future_quote_divergence_invariance(request, side: int, q1_at: int):
    f_a = _build_q1(side, 1, 17, q1_at, 100, future_px=5)
    f_b = _build_q1(side, 1, 17, q1_at, 100, future_px=15)
    assert f_a.financial.order_bundle.opportunities[-1].price_ticks != f_b.financial.order_bundle.opportunities[-1].price_ticks
    r_a, r_b = _simulate(f_a), _simulate(f_b)
    g_a = {"nav": int(r_a.nav), "n_fills": sum(1 for r in reports(r_a) if r["fill_delta_lots"])}
    g_b = {"nav": int(r_b.nav), "n_fills": sum(1 for r in reports(r_b) if r["fill_delta_lots"])}
    assert _first_diff(g_a, g_b) is None
    mut = deepcopy(g_a)
    mut["nav"] += 1
    assert _first_diff(mut, g_b) == "root.nav"
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in reports(r_a) if r["fill_delta_lots"]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "q1_at": q1_at},
        "clock": {"future_quote_at": 25},
        "got": g_a,
        "exp": g_b,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("side", [-1, 1])
def test_ag568_h2_regression_halt_settlement(request, side: int):
    full = tape(side, 4, 17)
    direct = _simulate(full)
    cold = restart(tape(side, 4, 17, 10), full)
    assert reports(direct) == reports(cold)
    assert int(cold.nav) == 20000 + 48 - 7 - side * 5
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in reports(cold) if r["fill_delta_lots"]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"side": side},
        "clock": {"regression": "clip4_move17_cut10"},
        "got": {"nav": int(cold.nav)},
        "exp": {"nav": 20041 - side * 5},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("side", [-1, 1])
def test_ag568_h3_1tick_miss_vs_hit_boundary(request, side: int):
    miss = _simulate(tape(side, 1, 18))
    hit = _simulate(tape(side, 1, 17))
    miss_rows = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in reports(miss) if r["fill_delta_lots"]]
    hit_rows = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in reports(hit) if r["fill_delta_lots"]]
    assert len(miss_rows) == 1
    assert len(hit_rows) == 3
    all_rows = miss_rows + hit_rows
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"side": side},
        "clock": {"boundary": "move_17_vs_18"},
        "got": {"miss_fills": len(miss_rows), "hit_fills": len(hit_rows)},
        "exp": {"miss_fills": 1, "hit_fills": 3},
        "fills": all_rows,
        "raw_row_count": len(all_rows),
        "raw_total_lots": sum(r[1] for r in all_rows),
        "branch_evidence": {"boundary_verified": True},
    })
