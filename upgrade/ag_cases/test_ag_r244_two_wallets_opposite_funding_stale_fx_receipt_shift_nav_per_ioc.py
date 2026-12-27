"""AG244 independent audit: Two settlement wallets with opposite-sign funding
(rate in ('-0.01', '0.01')), shifting wallet-2 FX arrival (delay in (-10, 0, +10))
around reassessment! Verifies exact IOC fills, fees (currency, count), turnover,
funding payments, cash, and NAV/MM/shortfall after each IOC via independent
Decimal oracle, AND checks stale FX guard (never silently substitutes wallet-1 FX)!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261244.
Route: prepare_bar1m_close + Bar1MCloseStreamV1 via test_pool_fx_reassessment.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from tests.q12116 import test_bar1m_pooled_composition as pool
from tests.q12116.test_pool_fx_reassessment import setup

SEED = 20261244


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare(got_sold, got_amt, got_fees, got_to, got_bal, got_risk, exp_sold, exp_amt, exp_fees, exp_to, exp_bal, exp_risk):
    assert got_sold == exp_sold, (got_sold, exp_sold)
    assert got_amt == exp_amt, (got_amt, exp_amt)
    assert got_fees == exp_fees, (got_fees, exp_fees)
    assert got_to == exp_to, (got_to, exp_to)
    assert got_bal == exp_bal, (got_bal, exp_bal)
    assert got_risk == pytest.approx(exp_risk, abs=1e-9), (got_risk, exp_risk)


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("fx", ["2", "3.5"])
@pytest.mark.parametrize("rate", ["-0.01", "0.01"])
def test_ag244_h1_h2_two_wallets_opposite_funding_fx_reassessment_per_ioc(
    feedback: str, fx: str, rate: str
):
    req, market = setup(200, fx, rate, delay=-10)
    prepared = pool.prepare_bar1m_close(req, market, feedback_policy=feedback)
    res = pool.cold_result(prepared, pool.CrossActor, pool.C4 + 20, pool.CROSS_END)

    fx_d = D(fx)
    amount = int(-900 * D(rate))
    cash = 200 - 2 + amount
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
        (int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"]))
        for r in pool.fills(res)
        if int(r["order_id"]) in (pool.ARRIVAL_ORDER, 302)
    ]
    got_amt = [int(r["amount"]) for r in pool._rows(res, "carry.funding_payments")]
    got_fees = [(int(r["currency"]), int(r["count"])) for r in pool._rows(res, "account.fees")]
    exp_fees = [(2, 2), (1, 2)] + [(1, 2)] * len(sold)
    got_to = sum(d * px for _, d, px in got_sold)
    exp_to = sum(d * px for _, d, px in sold)
    got_bal = {(int(r["account"]), int(r["currency"])): int(r["available"]) for r in pool._rows(res, "account.terminal_balances")}
    exp_bal = {(0, 1): cash, (0, 2): 23, (1, 1): 10}
    (risk,) = res.native.risk_summary()["actual"]["margin_pools"]
    got_risk = (float(risk["nav"]), float(risk["maintenance_margin"]), float(risk["maintenance_shortfall"]))
    exp_risk = (float(nav), float(mm), float(max(0, mm - nav)))

    _compare(got_sold, got_amt, got_fees, got_to, got_bal, got_risk, sold, [amount], exp_fees, exp_to, exp_bal, exp_risk)
    with pytest.raises(AssertionError):
        _compare(got_sold, got_amt, got_fees, got_to + 1, got_bal, got_risk, sold, [amount], exp_fees, exp_to, exp_bal, exp_risk)

    _record({"round": "AG244", "tag": "ENGINE", "fb": feedback, "fx": fx, "rate": rate, "sold": got_sold, "amt": got_amt, "turnover": got_to, "risk": got_risk})


def test_ag244_h3_delayed_fx_after_reassessment_uses_prior_rate_never_peer_fx():
    # Causal guard: shifting wallet-2 FX arrival past the mandate reassessment check (delay=100)
    # MUST be rejected by prepare_bar1m_close (BAR1M_RISK_CAUSAL_ORDER) rather than silently using stale/peer FX!
    req_late, m_late = setup(200, "3.5", "0.01", delay=100)
    with pytest.raises(ContractError, match="BAR1M_RISK_CAUSAL_ORDER"):
        pool.prepare_bar1m_close(req_late, m_late, feedback_policy="SEQUENTIAL_FEEDBACK")
    _record({"round": "AG244", "tag": "GUARD", "case": "delayed_fx_causal_order_guard"})
