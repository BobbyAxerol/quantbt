"""Pool IM predicted before reading fills, including fees on both long entries."""

from dataclasses import replace
from fractions import Fraction

import pytest

from tests.q12116.test_bar1m_joint_margin import (
    C3,
    FEEDBACK_POLICIES,
    LATER,
    PoolActor,
    _clock,
    _rows,
    case,
    endpoint,
    fills,
)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize(
    "shock,capital", [(20, 109), (20, 110), (21, 109), (25, 102), (25, 103), (25, 104)]
)
def test_admission_across_second_long_fee_boundary(feedback, shock, capital):
    # Account 1 enters one lot. Order 100 then wants another ten at 100.
    # Two quote units per fill, joint IM 12%, FX cancels at admission.
    needed = Fraction(12, 100) * 11 * (100 - shock)
    admitted = capital - 4 >= needed
    earlier = None
    for future in ("65", "100"):
        req, market = case(shock, future=future)
        first, second = req.financial.opening_balances
        account, currency, counts = first
        assert (account, currency, second[2][0]) == (0, 1, 24)
        opening = ((account, currency, (capital - 24, *counts[1:])), second)
        req = replace(req, financial=replace(req.financial, opening_balances=opening))
        out = endpoint().simulate(
            financial_request=req,
            market_inputs=market,
            strategy=PoolActor(),
            feedback_policy=feedback,
        )
        early = [
            (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"])
            for r in fills(out)
            if _clock(r)[0] == C3
        ]
        assert early == [(29, 1, 100)] + [(100, 10, 100)] * admitted + [(31, 6, 110)], (
            needed,
            early,
        )
        if earlier is not None:
            assert earlier == early
        earlier = early
        reduce = admitted and future == "65"
        assert [
            (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"])
            for r in fills(out)
            if _clock(r)[0] > C3
        ] == [(LATER, 2, 83)] * reduce
        cash = capital - 2 * len(early) - 36 * reduce
        assert (
            sum(r["available"] for r in _rows(out, "account.terminal_balances")) == cash
        )
        net = 1 + 10 * admitted - 6 - 2 * reduce
        mark = int(future)
        nav = 2 * (cash + 60 + net * (mark - 100))
        loss = max(0, 2 * net * (mark - shock))
        (pool,) = out.native.risk_summary()["actual"]["margin_pools"]
        assert pool["nav"] == nav
        assert pool["initial_margin"] == pytest.approx(loss * 0.12, abs=1e-10, rel=0)
        assert pool["maintenance_margin"] == pytest.approx(loss * 0.1, abs=1e-10, rel=0)
