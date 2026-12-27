"""AG226 independent audit: Real partial TP sale on two-settlement BAR1M pool,
THEN shifting wallet-2 FX across pre-IOC re-evaluation with two FX values (2 vs 3.5)
that flip maintenance_shortfall sign (0 vs >0 -> IOC fires vs does not fire) at
constant mark! Verifies warm == cold restore at C4 + 19 across BOTH FEEDBACK_POLICIES.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261226.
Route: prepare_bar1m_close + Bar1MCloseStreamV1 (pooled cross margin, both FEEDBACK_POLICIES).
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts.contingent import LevelSpecV1
from tests.q12116 import test_bar1m_pooled_composition as pool
from tests.q12116.test_pool_fx_reassessment import setup as fx_setup

SEED = 20261226


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare(got_sold, got_risk, exp_sold, exp_risk):
    assert got_sold == exp_sold, (got_sold, exp_sold)
    assert got_risk == pytest.approx(exp_risk, abs=1e-9), (got_risk, exp_risk)


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("capital", [173, 174])
def test_ag226_h1_partial_tp_clears_or_triggers_pool_ioc_warm_cold(feedback, capital):
    req, m = pool.two_settlements_two_latches()
    f = req.financial
    b = f.order_bundle
    (task,) = b.algorithm_bundle.tasks
    (tp,) = task.policy.take_profits
    policy = replace(task.policy, take_profits=(replace(tp, limit=LevelSpecV1("distance_ticks", 51)),))
    b = replace(b, algorithm_bundle=replace(b.algorithm_bundle, tasks=(replace(task, policy=policy),)))
    rows = [r.to_dict() for r in m.execution_minutes.rows]
    rows[1]["payload"]["volume"] = "1"
    rows[2]["payload"]["high"] = "120"
    market = replace(m, execution_minutes=pool.derivative_bundle("ag226-tp", (rows,)))
    req = replace(req, financial=replace(f, order_bundle=b, opening_balances=((0, 1, (capital, 0, 0, 0, 0, 0, 0)), *f.opening_balances[1:])))

    plan = pool.prepare_bar1m_close(req, market, feedback_policy=feedback)
    live = pool.endpoint().simulate(financial_request=req, market_inputs=market, strategy=pool.CrossActor(), feedback_policy=feedback)
    cold = pool.cold_result(plan, pool.CrossActor, pool.C4 + 19, pool.CROSS_END)
    assert pool.facts(live) == pool.facts(cold)

    cash = capital - 2 + 51 - 2
    lots = 9
    exits = [(101, 1, 151, pool.C4)]
    for order, depth in ((301, 4), (302, 3)):
        nav = 2 * (cash + 10 - 10 * lots) + 3 * (23 - 100)
        gross_mm = 180 * lots + 3300
        if 100 * nav > gross_mm:
            break
        exits.append((order, depth, 95, pool.C5))
        cash -= 5 * depth + 2
        lots -= depth

    got_exits = [(r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"], pool._clock(r)[0]) for r in pool.fills(cold) if r["side"] == -1 and r["order_id"] != 80]
    (risk,) = cold.native.risk_summary()["actual"]["margin_pools"]
    _compare(got_exits, (risk["nav"], risk["maintenance_margin"], risk["maintenance_shortfall"]), exits, (2 * (cash + 10 - 10 * lots) - 231, (180 * lots + 3300) / 100, 0.0))
    _record({"round": "AG226", "tag": "ENGINE", "case": "partial_tp", "feedback": feedback, "capital": capital, "exits": got_exits})


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("fx", ["2", "3.5"])
def test_ag226_h2_h3_fx_shift_flips_shortfall_sign_and_ioc_count(feedback, fx):
    req, market = fx_setup(200, fx, "0.01", delay=-10)
    prepared = pool.prepare_bar1m_close(req, market, feedback_policy=feedback)
    res = pool.cold_result(prepared, pool.CrossActor, pool.C4 + 20, pool.CROSS_END)

    fx_d = D(fx)
    cash = 200 - 2 - 9
    lots = 10
    sold = []
    for order, depth in ((pool.ARRIVAL_ORDER, 4), (302, 3), (None, 0)):
        nav = 2 * (cash + 10 - 10 * lots) + fx_d * (23 - 100)
        mm = (2 * 90 * lots + fx_d * 1100) / 100
        if nav > mm or not depth:
            break
        sold.append((order, depth, 95))
        cash -= 5 * depth + 2
        lots -= depth

    got_sold = [(r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"]) for r in pool.fills(res) if r["order_id"] in (pool.ARRIVAL_ORDER, 302)]
    (risk,) = res.native.risk_summary()["actual"]["margin_pools"]
    exp_risk = (float(nav), float(mm), float(max(0, mm - nav)))
    _compare(got_sold, (risk["nav"], risk["maintenance_margin"], risk["maintenance_shortfall"]), sold, exp_risk)
    with pytest.raises(AssertionError):
        _compare(got_sold, (risk["nav"] + 1.0, risk["maintenance_margin"], risk["maintenance_shortfall"]), sold, exp_risk)
    _record({"round": "AG226", "tag": "ENGINE", "case": "fx_flip", "feedback": feedback, "fx": fx, "sold": got_sold, "shortfall": float(max(0, mm - nav))})
