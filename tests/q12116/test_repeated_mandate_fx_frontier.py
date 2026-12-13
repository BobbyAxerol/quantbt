"""Change hedge-wallet FX and available depth at the recovery boundary."""
from dataclasses import replace
from decimal import Decimal

import pytest
from .test_pool_fx_reassessment import pool, setup


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", [1, 2, 4])
@pytest.mark.parametrize("fx", ["2.00", "2.25", "2.50", "2.75", "3.00"])
def test_repeated_reduction_uses_remaining_lots_per_wallet(feedback, depth, fx):
    # Opening capital 219, fees 2 in each wallet, funding debit 9.
    # A sale at 95 realizes a loss of 5/lot, with a flat fee of 2.
    req, inputs = setup(219, fx, "0.01")
    active = inputs.active_maintenance
    first, second = active.executable_quotes
    first = replace(first, event=replace(first.event, lots=depth))
    inputs = replace(inputs, active_maintenance=replace(active, executable_quotes=(first, second)))
    prepared = pool.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    cold = pool.cold_result(prepared, pool.CrossActor, pool.C4 + 20, pool.CROSS_END)
    index = Decimal(fx)
    cash, lots = 208, 10
    expected = []
    for order, available in [(pool.ARRIVAL_ORDER, depth), (302, 3)]:
        if 2 * (cash + 10 - 10 * lots) - 77 * index <= (180 * lots + 1100 * index) / 100:
            expected.append((order, available, 95))
            cash -= available * 5 + 2
            lots -= available
    assert [(r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"]) for r in pool.fills(cold)
            if r["order_id"] in (302, pool.ARRIVAL_ORDER)] == expected
    assert {(r["account"], r["currency"]): (r["available"], r["reserved"])
            for r in pool._rows(cold, "account.terminal_balances")} == {
                (0, 1): (cash, 0), (0, 2): (23, 0), (1, 1): (10, 0)}
    assert [r["amount"] for r in pool._rows(cold, "carry.funding_payments")] == [-9]
    risk, = cold.native.risk_summary()["actual"]["margin_pools"]
    nav = 2 * (cash + 10 - 10 * lots) - 77 * index
    mm = (180 * lots + 1100 * index) / 100
    assert [risk["nav"], risk["maintenance_margin"]] == pytest.approx([float(nav), float(mm)])
