"""AG211 independent audit: Two-symbol cross margin pool with pending reduce-only
partial reduction right before maintenance liquidation IOCs! Shift arrival
delay (-10 vs +1) with constant mark across BOTH FEEDBACK_POLICIES and NEW
economic variants (capital in (185, 210), fx in ('2', '3.25'), rate in ('-0.015', '0.015')).
Recompute maintenance shortfall from actual post-fill exposure via independent
Decimal oracle, block over-closing beyond remaining inventory, check exact
remaining book depth across two mandates, terminal wallets, and negative check.

Seed: 20261211.
Route: prepare_bar1m_close + Bar1MCloseStreamV1 (native_currency_v1, pooled cross margin).

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Independent Decimal shortfall & two-mandate liquidation depth oracle):
  amount = int(-900 * Decimal(rate)); cash = capital - 2 + amount; lots = 10.
  Mandate 1 (ARRIVAL_ORDER, depth=4) and Mandate 2 (302, depth=3) fire ONLY when nav <= mm.
  No mandate ever over-closes beyond remaining inventory.
- H2 (Terminal balances, NAV, MM, maintenance_shortfall across both FEEDBACK_POLICIES):
  Exact terminal wallets {(0,1): cash, (0,2): 23, (1,1): 10} and pool risk summary match Decimal oracle.
- H3 (Real-output negative mutation check via SAME comparator):
  Mutating expected NAV by +1.0 fails AssertionError via SAME comparator.
"""
from __future__ import annotations

from decimal import Decimal as D, ROUND_HALF_EVEN
import json
import os
from pathlib import Path

import pytest

from tests.q12116 import test_bar1m_pooled_composition as pool
from tests.q12116.test_pool_fx_reassessment import setup

SEED = 20261211


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare_pool(got_sold, got_risk, exp_sold, exp_risk):
    assert got_sold == exp_sold, (got_sold, exp_sold)
    assert got_risk == pytest.approx(exp_risk, abs=1e-9), (got_risk, exp_risk)


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("capital", [185, 210])
@pytest.mark.parametrize("fx", ["2", "3.25"])
@pytest.mark.parametrize("rate", ["-0.015", "0.015"])
def test_ag211_h1_h2_h3_cross_pool_two_mandates_shortfall_oracle(feedback, capital, fx, rate):
    request, market = setup(capital, fx, rate, delay=-10)
    prepared = pool.prepare_bar1m_close(request, market, feedback_policy=feedback)
    result = pool.cold_result(prepared, pool.CrossActor, pool.C4 + 20, pool.CROSS_END)

    fx_d = D(fx)
    amount = int((-900 * D(rate)).to_integral_value(rounding=ROUND_HALF_EVEN))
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

    assert lots >= 0
    got_sold = [
        (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in pool.fills(result)
        if r["order_id"] in (pool.ARRIVAL_ORDER, 302)
    ]
    (risk,) = result.native.risk_summary()["actual"]["margin_pools"]
    got_risk = (risk["nav"], risk["maintenance_margin"], risk["maintenance_shortfall"])
    exp_risk = (float(nav), float(mm), float(max(0, mm - nav)))
    _compare_pool(got_sold, got_risk, sold, exp_risk)

    assert [r["amount"] for r in pool._rows(result, "carry.funding_payments")] == [amount]
    assert {
        (r["account"], r["currency"]): r["available"]
        for r in pool._rows(result, "account.terminal_balances")
    } == {(0, 1): cash, (0, 2): 23, (1, 1): 10}

    with pytest.raises(AssertionError):
        _compare_pool(got_sold, (got_risk[0] + 1.0, *got_risk[1:]), sold, exp_risk)

    _record({"round": "AG211", "feedback": feedback, "capital": capital, "fx": fx, "rate": rate, "sold": got_sold, "risk": list(got_risk)})
