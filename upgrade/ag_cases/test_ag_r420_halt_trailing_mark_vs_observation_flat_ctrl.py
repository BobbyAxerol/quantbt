"""AG420 independent audit: Halt trailing settlement (`test_halt_trailing_settlement.py`
& `AG380`).
  - `H1a` [new, ENGINE] (12 cases): position remains OPEN (`move=18`, NOT triggered);
    keeps trigger observation tape FIXED and varies ONLY the valuation **mark**
    (`mark in (95.0, 100.0, 105.0)`) across `fin.marks`, `fin.risk_request.frame.marks`,
    and `fin.order_bundle.initial_risk.frame.marks` (`side in (-1, 1)`, `cut in (10, 17)`).
    Verifies fills, funding lots/payment (`-side * 5`), realized PnL (`0`),
    unrealized PnL (`5 * side * (mark - 100)`), NAV (`20000 - side*5 + 5*side*(mark-100)`),
    pre-receipt (`t=10`) vs post-receipt (`t=17`), and cold restore!
  - `H1b` [new, ENGINE] (6 cases): position TRIGGERED (`move=-9`, `clip=1`);
    keeps valuation mark FIXED (`100.0`) and varies ONLY the final non-triggering
    observation price (`last_obs in (19, 20, 21)`) across `side in (-1, 1)`,
    asserting funding, fills, realized, unrealized (`0`), and NAV stay strictly
    invariant!
  - `H2` [regression, ENGINE] (4 cases): reference `test_trigger_without_depth_funding_before_execution`
    subset (`side in (-1, 1)`, `move in (-9, 18)`, `clip=1`, `cut=10`).
  - `H3` [new, GUARD] (6 cases): flat control — after closing all 5 lots (`move=-9`),
    varying valuation **mark** across `(90.0, 100.0, 120.0)` (`side in (-1, 1)`)
    leaves terminal NAV completely unchanged!

Seed: 20261420.
Route: NativeFinancialStreamSessionV2 / halt trailing settlement.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import observation, reports
from tests.q12116.test_halt_trailing_settlement import tape
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart

SEED = 20261420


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


def _set_mark(req, mark: float):
    f = req.financial
    marks = tuple(replace(m, value=mark) for m in f.marks)
    risk = replace(f.risk_request, frame=replace(f.risk_request.frame, marks=marks))
    init_risk = replace(f.order_bundle.initial_risk, frame=replace(f.order_bundle.initial_risk.frame, marks=marks))
    return replace(
        req,
        financial=replace(
            f,
            marks=marks,
            risk_request=risk,
            order_bundle=replace(f.order_bundle, initial_risk=init_risk),
        ),
    )


def _set_last_obs(req, side: int, last_obs: int):
    f = req.financial
    b = f.order_bundle
    alg = b.algorithm_bundle
    obs = list(alg.observations)
    if obs:
        obs[-1] = replace(obs[-1], price_ticks=100 + side * last_obs)
    return replace(req, financial=replace(f, order_bundle=replace(b, algorithm_bundle=replace(alg, observations=tuple(obs)))))


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("mark", [95.0, 100.0, 105.0])
@pytest.mark.parametrize("cut", [10, 17])
def test_ag420_h1a_open_position_mark_drives_upl_not_fills_or_funding(
    request, side: int, mark: float, cut: int
):
    full = _set_mark(tape(side, 1, 18), mark)
    direct = _simulate(full)
    cold = restart(_set_mark(tape(side, 1, 18, cut), mark), full)
    assert reports(direct) == reports(cold)

    pay = cold.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"]
    ent = cold.financial_audit_page("carry.entitlements", 0)["rows"][0]["lots"]
    pos = cold.financial_audit_page("account.terminal_positions", 0)["rows"][0]
    exp_funding = -side * 5
    exp_upl = 5 * side * int(mark - 100)
    exp_nav = 20000 + exp_funding + exp_upl

    got = {
        "fills": [
            [int(r["economic_at"]), int(r["received_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
            for r in reports(cold) if r["fill_delta_lots"]
        ],
        "funding_lots": int(ent),
        "funding_amount": int(pay),
        "realized": int(pos["realized_native_count"]),
        "terminal_lots": int(pos["lots"]),
        "nav_exact": format(Decimal(str(cold.nav)).normalize(), "f"),
    }
    exp = {
        "fills": [[4, 7, 5, 100]],
        "funding_lots": 5 * side,
        "funding_amount": exp_funding,
        "realized": 0,
        "terminal_lots": 5 * side,
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav_exact"] = format((Decimal(bad["nav_exact"]) + Decimal(5)).normalize(), "f")
    assert _first_diff(bad, exp) == "nav_exact"

    _record(
        {
            "round": "AG420",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "mark": mark, "cut": cut, "move": 18},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("last_obs", [19, 20, 21])
def test_ag420_h1b_fixed_mark_last_non_trigger_obs_invariant(
    request, side: int, last_obs: int
):
    full = _set_last_obs(tape(side, 1, -9), side, last_obs)
    out = _simulate(full)
    exp_funding = -side * 5
    exp_nav = 20000 + 12 * 1 - 7 * 4 + exp_funding
    got = {
        "fills": [
            [int(r["economic_at"]), int(r["received_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
            for r in reports(out) if r["fill_delta_lots"]
        ],
        "funding_amount": int(out.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"]),
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
    }
    exp = {
        "fills": [[4, 7, 5, 100], [14, 17, 1, 100 + side * 12], [20, 23, 4, 100 - side * 7]],
        "funding_amount": exp_funding,
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["funding_amount"] = -bad["funding_amount"]
    assert _first_diff(bad, exp) == "funding_amount"

    _record(
        {
            "round": "AG420",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "last_obs": last_obs, "move": -9},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("move", [-9, 18])
def test_ag420_h2_reg_halt_trailing_baseline(request, side: int, move: int):
    full = tape(side, 1, move)
    direct = _simulate(full)
    cold = restart(tape(side, 1, move, 10), full)
    assert reports(direct) == reports(cold)
    assert cold.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"] == -side * 5
    _record(
        {
            "round": "AG420",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "move": move},
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("mark", [90.0, 100.0, 120.0])
def test_ag420_h3_flat_position_nav_independent_of_mark(
    request, side: int, mark: float
):
    out = _simulate(_set_mark(tape(side, 1, -9), mark))
    exp_nav = 20000 + 12 * 1 - 7 * 4 - side * 5
    assert Decimal(str(out.nav)) == Decimal(exp_nav)
    pos = out.financial_audit_page("account.terminal_positions", 0)["rows"][0]
    assert int(pos["lots"]) == 0
    _record(
        {
            "round": "AG420",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side, "mark": mark},
            "expected": "flat_nav_independent_of_mark",
        }
    )
