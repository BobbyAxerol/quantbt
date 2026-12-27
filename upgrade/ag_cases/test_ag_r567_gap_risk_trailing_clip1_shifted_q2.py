"""AG567. gap risk trailing clip1 shifted q2."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports

from tests.q12116.test_gap_risk_and_trailing_restart import trailing
from tests.q12116.test_intrabar_held_risk import ROUTES, market_frame, replay
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart

SEED = 20261567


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
            "round": "AG567",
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


def _build_q2(side: int, trigger: bool, q2_at: int, cut: int, *, future_px: int | None = None):
    req = trailing(side, 1, trigger, cut)
    f = req.financial
    b = f.order_bundle
    opps = []
    for q in b.opportunities:
        if q.liquidity_id == 14:
            if q2_at <= cut:
                opps.append(replace(q, economic_at=q2_at, available_at=q2_at, received_at=q2_at))
        else:
            opps.append(q)
    if future_px is not None and 20 <= cut:
        opps.append(_quote(15, 20, -side, 5, 100 + side * future_px))
    return replace(req, financial=replace(f, order_bundle=replace(b, opportunities=tuple(opps))))


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("trigger", [True, False])
@pytest.mark.parametrize("q2_at", [12, 14])
@pytest.mark.parametrize("cut", [7, 9, 11])
def test_ag567_h1a_gap_stop_clip1_shifted_second_quote_restore(
    request, side: int, trigger: bool, q2_at: int, cut: int
):
    full = _build_q2(side, trigger, q2_at, 100)
    direct = _simulate(full)
    cold = restart(_build_q2(side, trigger, q2_at, cut), full)
    assert reports(cold) == reports(direct)
    got_fills = [[int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in reports(cold) if r["fill_delta_lots"]]
    exp_fills = [[4, 5, 100]]
    if trigger:
        exp_fills.extend([[9, 1, 100 + side * 15], [q2_at, 4, 100 + side * 14]])
    got = {"fills": got_fills, "nav": int(cold.nav)}
    exp = {"fills": exp_fills, "nav": 20071 if trigger else 20000}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "trigger": trigger, "q2_at": q2_at, "cut": cut},
        "clock": {"trigger_at": 7, "clip1_at": 9, "q2_at": q2_at, "cut": cut},
        "got": got,
        "exp": exp,
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[1] for r in got_fills),
        "branch_evidence": {"no_dup_activation": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("q2_at", [12, 14])
def test_ag567_h1b_future_quote_divergence_invariance(request, side: int, q2_at: int):
    f_a = _build_q2(side, True, q2_at, 100, future_px=14)
    f_b = _build_q2(side, True, q2_at, 100, future_px=16)
    assert f_a.financial.order_bundle.opportunities[-1].price_ticks != f_b.financial.order_bundle.opportunities[-1].price_ticks
    r_a, r_b = _simulate(f_a), _simulate(f_b)
    g_a = {"nav": int(r_a.nav), "n_fills": sum(1 for r in reports(r_a) if r["fill_delta_lots"])}
    g_b = {"nav": int(r_b.nav), "n_fills": sum(1 for r in reports(r_b) if r["fill_delta_lots"])}
    assert _first_diff(g_a, g_b) is None
    mut = deepcopy(g_a)
    mut["n_fills"] += 1
    assert _first_diff(mut, g_b) == "root.n_fills"
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in reports(r_a) if r["fill_delta_lots"]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "q2_at": q2_at},
        "clock": {"future_quote_at": 20},
        "got": g_a,
        "exp": g_b,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.n_fills"},
    })


@pytest.mark.parametrize("extra", [0, 1])
def test_ag567_h2_regression_gap_maintenance(request, extra: int):
    data = market_frame()
    qty = 20000 // (40 + 60 // 20) + extra
    data.iloc[2, :4] = (60, 160, 55, 100)
    out, _ = replay(data, ROUTES[0], long=True, path="OHLC", qty=qty)
    assert bool(out.liquidated) == bool(extra)
    actual_fills = [[int(f.side * f.qty), float(f.price)] for f in out.fills]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"extra": extra},
        "clock": {"regression": "gap_maintenance"},
        "got": {"liquidated": bool(out.liquidated)},
        "exp": {"liquidated": bool(extra)},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[0]) for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("extra", [0, 1])
def test_ag567_h3_short_side_maintenance_boundary(request, extra: int):
    data = market_frame()
    qty = 20000 // (40 + 140 // 20) + extra
    data.iloc[2, :4] = (140, 160, 55, 100)
    out, _ = replay(data, ROUTES[0], long=False, path="OHLC", qty=qty)
    assert bool(out.liquidated) == bool(extra)
    assert out.equity.iloc[-1] == (0 if extra else 20000 - 40 * qty)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"extra": extra},
        "clock": {"boundary": "short_side_1lot"},
        "got": {"liquidated": bool(out.liquidated)},
        "exp": {"liquidated": bool(extra)},
        "fills": [],
        "raw_row_count": len(out.fills),
        "raw_total_lots": int(qty),
        "branch_evidence": {"boundary_verified": True},
    })
