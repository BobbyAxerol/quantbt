"""At the second mandate, use the third wallet's actual funding and its own FX."""

from dataclasses import replace

import pytest

from tests.q12116.test_bar1m_pooled_trading import (
    END,
    FEEDBACK_POLICIES,
    FIXING_AT,
    PoolReader,
    _rows,
    _side_bound_pool,
    cold_result,
    endpoint,
    facts,
    fills,
    pool_case,
    prepare_bar1m_close,
)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("physical", [False, True])
@pytest.mark.parametrize("capital", [133, 134])
def test_wallet_three_funding_changes_second_mandate(
    feedback, reverse, physical, capital
):
    prefix = None
    for pct in (1, 2):
        req, market = pool_case(third_traded=True, funding=True, reverse=reverse)
        data = req.financial
        *others, (account, currency, amounts) = data.opening_balances
        assert (account, currency, amounts[0]) == (1, 3, 40)
        req = replace(
            req,
            financial=replace(
                data,
                opening_balances=(
                    *others,
                    (account, currency, (capital, *amounts[1:])),
                ),
            ),
        )
        active = market.active_maintenance
        second, third = active.additional_funding
        third = replace(third, payment=replace(third.payment, rate=f"0.0{pct}"))
        market = replace(
            market,
            active_maintenance=replace(active, additional_funding=(second, third)),
        )
        if physical:
            req, market = _side_bound_pool(req, market)
        result = endpoint().simulate(
            financial_request=req,
            market_inputs=market,
            strategy=PoolReader(),
            feedback_policy=feedback,
        )
        trades = [
            (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"])
            for r in fills(result)
        ]
        early = [r for r in trades if r[0] not in (301, 302)]
        assert len(early) == 4
        if prefix is not None:
            assert early == prefix
        prefix = early
        payments = [-9, 11, -6 * pct]
        assert [
            r["amount"] for r in _rows(result, "carry.funding_payments")
        ] == payments
        wallets = {
            (0, 1): 170 - 2 + payments[0],
            (1, 1): 40 - 2,
            (1, 2): 25 - 2 + payments[1],
            (1, 3): capital - 2 + payments[2],
        }
        left = 4
        expected = []
        for owner in (1, 0) if reverse else (0, 1):
            qty = min(2 + owner, left)
            wallets[owner, 1] -= 5 * qty + 2
            left -= qty
            expected.append((301 + owner, qty, 95))
            # Mark primary at 90, secondary at 110, third at 85. FX 2/3/4.
            primary = 10 + left
            nav = (
                2 * (wallets[0, 1] + wallets[1, 1] - 10 * primary)
                + 3 * (wallets[1, 2] - 100)
                + 4 * (wallets[1, 3] - 90)
            )
            exposure = 2 * 90 * primary + 3 * 110 * 10 + 4 * 85 * 6
            if nav * 100 >= exposure:
                break
        assert trades == early + expected
        assert {
            (r["account"], r["currency"]): r["available"]
            for r in _rows(result, "account.terminal_balances")
        } == wallets
        (pool,) = result.native.risk_summary()["actual"]["margin_pools"]
        assert pool["nav"] == nav
        assert pool["gross_exposure"] == exposure
        assert pool["maintenance_margin"] == pytest.approx(
            exposure / 100, rel=0, abs=1e-10
        )
        prepared = prepare_bar1m_close(req, market, feedback_policy=feedback)
        restored = cold_result(prepared, PoolReader, FIXING_AT + 5, END)
        assert facts(restored) == facts(result)
        assert _rows(restored, "carry.funding_payments") == _rows(
            result, "carry.funding_payments"
        )
