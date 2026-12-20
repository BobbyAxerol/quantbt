"""AG173 amendment (attempt-002): Closes Codex REVIEW AG173 (2026-12-19T17:00:32Z).
Preserves sealed r173/attempt-001 untouched!
Reuses tests/q12116/test_pool_fx_reassessment.py with NEW economic variants (capital=200,
fx in ('2', '2.75', '3.5'), rate in ('-0.02', '0.02')) checking two successive IOC mandates,
depth consumption, exact cash, NAV, MM, and maintenance_shortfall by independent Decimal oracle!

Goal: quantbt-ag-a535935-r171-r175 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261173.
"""
from __future__ import annotations

from decimal import Decimal as D
import json
import os
from pathlib import Path

import pytest

from tests.q12116 import test_bar1m_pooled_composition as pool
from tests.q12116.test_pool_fx_reassessment import setup

SEED = 20261173


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_pool_fx(got_sold, got_risk, exp_sold, exp_risk) -> None:
    assert got_sold == exp_sold, f"IOC fills mismatch: {got_sold} != {exp_sold}"
    assert got_risk == pytest.approx(exp_risk, abs=1e-9), f"risk mismatch: {got_risk} != {exp_risk}"


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("fx", ("2", "2.75", "3.5"))
@pytest.mark.parametrize("rate", ("-0.02", "0.02"))
def test_ag173b_pool_fx_reassessment_two_iocs_new_variant(feedback: str, fx: str, rate: str):
    """Independent Decimal oracle across two successive IOC mandates on pooled cross-margin."""
    capital = 200
    request, market = setup(capital, fx, rate)
    prepared = pool.prepare_bar1m_close(request, market, feedback_policy=feedback)
    result = pool.cold_result(prepared, pool.CrossActor, pool.C4 + 20, pool.CROSS_END)

    fx_d = D(fx)
    amount = int(-900 * D(rate))
    cash = capital - 2 + amount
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

    got_sold = [
        (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in pool.fills(result)
        if r["order_id"] in (pool.ARRIVAL_ORDER, 302)
    ]
    (risk,) = result.native.risk_summary()["actual"]["margin_pools"]
    got_risk = (risk["nav"], risk["maintenance_margin"], risk["maintenance_shortfall"])
    exp_risk = (float(nav), float(mm), float(max(0, mm - nav)))
    _assert_pool_fx(got_sold, got_risk, sold, exp_risk)

    assert [r["amount"] for r in pool._rows(result, "carry.funding_payments")] == [amount]
    assert {
        (r["account"], r["currency"]): r["available"]
        for r in pool._rows(result, "account.terminal_balances")
    } == {(0, 1): cash, (0, 2): 23, (1, 1): 10}

    with pytest.raises(AssertionError, match="risk mismatch"):
        _assert_pool_fx(got_sold, (got_risk[0] + 1.0, *got_risk[1:]), sold, exp_risk)

    _record({"round": "AG173", "attempt": "002", "feedback": feedback, "fx": fx, "rate": rate, "sold": got_sold, "risk": list(got_risk), "seed": SEED})
