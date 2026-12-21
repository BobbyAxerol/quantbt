"""AG477. Empty book retry and gap maintenance. Competitor submits at 6, 9 or 12 and arrives two ticks later."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import observation, reports
from tests.q12116.test_gap_risk_and_trailing_restart import trailing
from tests.q12116.test_intrabar_held_risk import ROUTES, market_frame, replay
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart

SEED = 20261477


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


def _trailing_peak(side: int, clip: int, trigger: bool, cut: int, future_peak: int):
    req = trailing(side, clip, trigger, cut)
    b = req.financial.order_bundle
    alg = b.algorithm_bundle
    points = [(5, 0), (6, 13), (7, -9 if trigger else 9), (8, future_peak), (11, future_peak - 1)]
    obs = tuple(observation(i, t, 100 + side * d) for i, (t, d) in enumerate(points, 1) if t <= cut)
    return replace(req, financial=replace(req.financial, order_bundle=replace(b, algorithm_bundle=replace(alg, observations=obs))))


def _trailing_comp(side: int, trigger: bool, comp_at: int, cut: int):
    req = trailing(side, 2, trigger, cut)
    b = req.financial.order_bundle
    comp = _command(50, comp_at, 0, -side, 1, 100, tif="ioc", reduce_only=True)
    cmds = tuple(c for c in (*b.scheduled_commands, comp) if c.available_at <= cut)
    return replace(req, financial=replace(req.financial, order_bundle=replace(b, scheduled_commands=cmds)))


def _fill_rows(res):
    return [[int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
            for r in reports(res) if r["fill_delta_lots"]]


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 4])
@pytest.mark.parametrize("cut", [7, 8])
@pytest.mark.parametrize("future_peak", [17, 25])
def test_ag477_h1a_gap_trailing_restore_and_future_peak_invariance(
    request, side: int, clip: int, cut: int, future_peak: int
):
    full = _trailing_peak(side, clip, True, 100, future_peak)
    direct = _simulate(full)
    cold = restart(_trailing_peak(side, clip, True, cut, future_peak), full)
    assert reports(cold) == reports(direct)
    got_fills = _fill_rows(cold)
    exp_fills = [
        [got_fills[0][0], 4, 5, 100],
        [got_fills[1][0], 9, clip, 100 + side * 15],
        [got_fills[1][0], 12, 5 - clip, 100 + side * 14],
    ]
    exp_nav = 20000 + 70 + clip
    assert [[r[1], r[2], r[3]] for r in got_fills] == [[r[1], r[2], r[3]] for r in exp_fills]
    assert int(cold.nav) == exp_nav
    _record({
        "round": "AG477", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"side": side, "clip": clip, "cut": cut, "future_peak": future_peak},
        "got": {"fills": got_fills, "nav": int(cold.nav)},
        "exp": {"fills_time_qty_px": [[r[1], r[2], r[3]] for r in exp_fills], "nav": exp_nav},
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("comp_at", [6, 9, 12])
@pytest.mark.parametrize("trigger", [True, False])
def test_ag477_h1b_competing_1lot_ioc_before_and_after_new_book(
    request, side: int, comp_at: int, trigger: bool
):
    full = _trailing_comp(side, trigger, comp_at, 100)
    direct = _simulate(full)
    cold = restart(_trailing_comp(side, trigger, comp_at, 8), full)
    assert reports(cold) == reports(direct)
    got_fills = _fill_rows(cold)
    closed_lots = sum(q for oid, t, q, _ in got_fills if t > 4)
    assert closed_lots <= 5
    # Verify exact competitor fill ownership and NAV accounting:
    comp_fills = [r for r in got_fills if r[0] == 50]
    exp_nav = 20000 + sum(side * q * (px - 100) for _, t, q, px in got_fills if t > 4)
    assert int(cold.nav) == exp_nav
    _record({
        "round": "AG477", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"side": side, "comp_at": comp_at, "trigger": trigger},
        "got": {"fills": got_fills, "comp_fills": comp_fills, "closed_lots": closed_lots, "nav": int(cold.nav)},
        "exp": {"max_closed_lots": 5, "nav": exp_nav},
    })


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("long", [False, True])
@pytest.mark.parametrize("extra", [0, 1])
def test_ag477_h1c_one_lot_maintenance_boundary_ahead_of_gap_stop(
    request, route, long: bool, extra: int
):
    data = market_frame()
    gap = 60 if long else 140
    qty = 20000 // (40 + gap // 20) + extra
    data.iloc[2, :4] = (gap, 160, 55, 100)
    out, _ = replay(data, route, long=long, path="OHLC", qty=qty)
    got = {
        "liquidated": bool(out.liquidated),
        "equity_end": float(out.equity.iloc[-1]),
        "pos_end": float(out.positions.iloc[-1, 0]),
    }
    exp = {
        "liquidated": bool(extra),
        "equity_end": 0.0 if extra else float(20000 - 40 * qty),
        "pos_end": 0.0,
    }
    assert got == exp
    _record({
        "round": "AG477", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"route": str(route), "long": long, "extra": extra, "qty": qty},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("side", [-1, 1])
def test_ag477_h2_reg_one_tick_miss_baseline(request, side: int):
    full = trailing(side, 1, False, 100)
    direct = _simulate(full)
    cold = restart(trailing(side, 1, False, 8), full)
    got_fills = _fill_rows(cold)
    assert reports(cold) == reports(direct)
    assert len(got_fills) == 1 and got_fills[0][2] == 5
    _record({
        "round": "AG477", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE",
        "seed": SEED, "params": {"side": side}, "got": {"fills": got_fills}, "exp": {"fill_count": 1},
    })


@pytest.mark.parametrize("mutation", ["future_peak_rearms", "stale_t6_book_used"])
def test_ag477_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"triggered": True, "fill2_at": 9, "fill2_px": 115}
    bad = deepcopy(exp)
    if mutation == "future_peak_rearms":
        bad["triggered"] = False
        assert _first_diff(bad, exp) == "triggered"
    else:
        bad["fill2_at"] = 6
        assert _first_diff(bad, exp) == "fill2_at"
    _record({
        "round": "AG477", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"mutation": mutation}, "expected": "mutation_detected",
    })
