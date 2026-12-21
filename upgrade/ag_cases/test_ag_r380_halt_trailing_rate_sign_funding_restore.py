"""AG380. Trigger at t9 versus one tick short, with signed funding.

Move 17 or 18, two sides, two rate signs, clips 1 or 4, cuts 10 or 13.
Require exact command time even when a missing command could have gone
unnoticed in the fills. This fixture uses a zero fee schedule.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import commands, observation, reports
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart, trial

SEED = 20261380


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


def _tape(side: int, clip: int, move: int, rate: str, cut: int = 100):
    req = trial(cut)
    f = req.financial
    b = f.order_bundle
    alg = b.algorithm_bundle
    (task,) = alg.tasks
    task = replace(task, template=replace(task.template, side=side))
    ticks = ((5, 0), (6, 10), (7, 22), (8, 18), (9, move), (11, 23), (13, 19), (17, 20))
    seen = tuple(
        observation(i, t, 100 + side * d) for i, (t, d) in enumerate(ticks, 1) if t <= cut
    )
    quotes = (
        _quote(11, 4, side, 5, 100),
        _quote(12, 7, -side, 5, 100 + side * 21),
        _quote(13, 14, -side, clip, 100 + side * 12),
        _quote(14, 20, -side, 5, 100 - side * 7),
    )
    book = replace(
        b,
        algorithm_bundle=replace(alg, tasks=(task,), observations=seen),
        opportunities=tuple(q for q in quotes if q.available_at <= cut),
    )
    events = tuple(
        replace(e, rate=rate) if e.kind == "funding_payment" else e
        for e in f.carry_bundle.events
    )
    return replace(req, financial=replace(f, order_bundle=book, carry_bundle=CarryBundle(events)))


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("rate", ["0.01", "-0.01"])
@pytest.mark.parametrize("move", [17, 18])
@pytest.mark.parametrize("clip", [1, 4])
@pytest.mark.parametrize("cut", [10, 13])
def test_ag380_h1_rate_sign_flip_and_post_fixing_restore(
    request, side: int, rate: str, move: int, clip: int, cut: int
):
    rate_sign = 1 if rate == "0.01" else -1
    full = _tape(side, clip, move, rate)
    direct = _simulate(full)
    cold = restart(_tape(side, clip, move, rate, cut), full)
    assert reports(direct) == reports(cold)

    for page in ("account.cash_postings", "account.position_postings", "carry.funding_payments", "carry.entitlements"):
        assert (
            direct.financial_audit_page(page, 0)["rows"]
            == cold.financial_audit_page(page, 0)["rows"]
        )

    assert commands(direct) == commands(cold)
    assert [c["requested_at"] for c in commands(cold) if c["reduce_only"]] == (
        [9] if move == 17 else []
    )
    assert cold.native.order_execution.report_fee_counts.tolist() == []
    assert cold.native.position_lots.tolist() == [0 if move == 17 else 5 * side]
    bill, = cold.financial_audit_page("carry.funding_payments", 0)["rows"]
    exp_funding = -side * rate_sign * 5
    assert Decimal(str(bill["amount"])) == exp_funding
    exp_fills = [[4, 7, 5, 100]]
    triggered = move <= 17
    if triggered:
        exp_fills.extend([[14, 17, clip, 100 + side * 12], [20, 23, 5 - clip, 100 - side * 7]])
        exp_nav = 20000 + 12 * clip - 7 * (5 - clip) + exp_funding
    else:
        # Untriggered position of 5 lots remains marked at entry/risk mark 100 (observations are triggers only).
        exp_nav = 20000 + exp_funding

    got = {
        "funding_amount": int(cold.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"]),
        "fills": [
            [int(r["economic_at"]), int(r["received_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
            for r in reports(cold) if r["fill_delta_lots"]
        ],
        "nav_exact": format(Decimal(str(cold.nav)).normalize(), "f"),
        "cold_matches_direct": reports(direct) == reports(cold),
    }
    exp = {
        "funding_amount": exp_funding,
        "fills": exp_fills,
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
        "cold_matches_direct": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["funding_amount"] *= -1
    assert _first_diff(bad, exp) == "funding_amount"

    _record(
        {
            "round": "AG380",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "rate": rate, "move": move, "clip": clip, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("move", [-9, 18])
def test_ag380_h2_reg_halt_trailing_baseline(request, side: int, move: int):
    full = _tape(side, 1, move, "0.01")
    direct = _simulate(full)
    cold = restart(_tape(side, 1, move, "0.01", 13), full)
    assert reports(direct) == reports(cold)
    assert cold.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"] == -side * 5
    _record(
        {
            "round": "AG380",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "move": move},
        }
    )


@pytest.mark.parametrize("rate", ["0.01", "-0.01"])
def test_ag380_h3_miss_by_one_tick_never_triggers_exit(request, rate: str):
    full = _tape(1, 2, 18, rate)
    out = _simulate(full)
    fill_rows = [r for r in reports(out) if r["fill_delta_lots"]]
    assert len(fill_rows) == 1
    assert fill_rows[0]["economic_at"] == 4
    _record(
        {
            "round": "AG380",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"rate": rate},
            "expected": "no_exit_when_move_18",
        }
    )
