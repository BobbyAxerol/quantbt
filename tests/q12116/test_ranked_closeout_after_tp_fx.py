"""A real partial TP, a wallet FX update and two IOCs share one BAR1M run."""

from dataclasses import replace
from decimal import Decimal

import pytest

from tests.q12116 import test_bar1m_pooled_composition as pool
from tests.q12116.test_partial_tp_before_pool_closeout import _case
from tests.q12116.test_pool_fx_reassessment import pooled_breach, setup as fx_setup


def _combined(reverse, fx, shift):
    req, market = _case(volume=1, capital=170)
    _, ranked = pool.ranked_shared_depth(depth=5, reverse=reverse)
    _, index = fx_setup(170, fx, "0.01", delay=shift)
    # Only take the cross-market price stream, not the funding policy.
    return req, replace(
        market,
        cross_market=index.cross_market,
        active_maintenance=ranked.active_maintenance,
    )


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("fx", ["2.5", "3", "3.5"])
@pytest.mark.parametrize("shift", [-1, 0])
def test_partial_tp_precedes_fx_and_ranked_shared_iocs(feedback, reverse, fx, shift):
    req, m = _combined(reverse, fx, shift)
    plan = pool.prepare_bar1m_close(req, m, feedback_policy=feedback)
    live = pool.endpoint().simulate(
        financial_request=req,
        market_inputs=m,
        strategy=pool.CrossActor(),
        feedback_policy=feedback,
    )
    cold = pool.cold_result(plan, pool.CrossActor, pool.C4 + 19, pool.CROSS_END)
    assert pool.facts(live) == pool.facts(cold)
    cash, lots, depth = 170 - 2 + 51 - 2, 9, 5
    expected = [(101, 1, 151, pool.C4)]
    mandates = [(301, 4), (302, 3)]
    rate = Decimal(fx)

    def risk():
        nav = 2 * (cash + 10 - 10 * lots) + rate * (23 - 100)
        mm = (180 * lots + rate * 1100) / 100
        return nav, mm

    for order, limit in reversed(mandates) if reverse else mandates:
        nav, mm = risk()
        if not depth or not pooled_breach(nav, mm):
            break
        size = min(limit, depth, lots)
        expected.append((order, size, 95, pool.C5))
        cash -= 5 * size + 2
        lots -= size
        depth -= size
    nav, mm = risk()
    for result in (live, cold):
        assert [
            (
                r["order_id"],
                r["fill_delta_lots"],
                r["fill_price_ticks"],
                pool._clock(r)[0],
            )
            for r in pool.fills(result)
            if r["order_id"] in (101, 301, 302)
        ] == expected
        assert {
            (r["account"], r["currency"]): r["available"]
            for r in pool._rows(result, "account.terminal_balances")
        } == {(0, 1): cash, (1, 1): 10, (0, 2): 23}
        assert sum(r["count"] for r in pool._rows(result, "account.fees")) == 2 * (
            2 + len(expected)
        )
        (summary,) = result.native.risk_summary()["actual"]["margin_pools"]
        assert (
            summary["nav"],
            summary["maintenance_margin"],
            summary["maintenance_shortfall"],
        ) == pytest.approx((float(nav), float(mm), float(max(0, mm - nav))))


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
def test_ioc_cannot_require_a_future_wallet_rate_after_tp(feedback):
    req, m = _combined(False, "3.5", 1)
    with pytest.raises(ValueError, match="BAR1M_RISK_CAUSAL_ORDER"):
        pool.prepare_bar1m_close(req, m, feedback_policy=feedback)
