"""Native amount/flow-to-score oracles, not a WFO or strategy study."""
from dataclasses import replace

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_wfo_adapter import execute_financial_wfo_account
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.metrics.financial_wfo import FinancialWfoStatus, score_financial_wfo

DAY = 86_400_000_000_000
GRID = (DAY, 2 * DAY)


def request(level="score", *, operations=()):
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("1"),),
        operations=operations, as_of=GRID[-1], reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=3*DAY),),
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),), retention=level,
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=GRID, capture_events=True))


def execute(value):
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level=value.retention)
    result = execute_financial_wfo_account(endpoint, value)
    return result, score_financial_wfo(result, value, GRID, 0)


@pytest.mark.parametrize("level", ["score", "compact", "audit"])
def test_exact_flow_does_not_turn_deposit_into_return(level):
    value = request(level, operations=(
        FinancialOperation(1, 11, "accrue_receivable", (0, 0, 100), DAY//4, DAY//4),
        FinancialOperation(2, 12, "capital", (-1, 0, 0, 100), DAY//2, DAY//2),
        FinancialOperation(3, 13, "accrue_interest", (0, 0, 12), DAY+DAY//2, DAY+DAY//2),
    ))
    result, score = execute(value)
    assert result.nav == 1188
    assert score.status is FinancialWfoStatus.VALID
    np.testing.assert_array_equal(score.nav, [1200., 1188.])
    np.testing.assert_allclose(score.returns, [0.1, -0.01], rtol=0, atol=2e-16)
    np.testing.assert_allclose(score.unit_nav, [1100., 1089.], rtol=0, atol=3e-13)
    expected = np.sqrt(365.) * np.mean([0.1, -0.01]) / np.std([0.1, -0.01], ddof=1)
    assert score.raw_sharpe == pytest.approx(expected, rel=1e-13)
    assert score.original_fill_count is None and score.activity_status == "UNAVAILABLE"
    assert result.summary()["performance_status"] == "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL"


def test_first_day_loss_not_dropped_and_interest_not_external_capital():
    value = request(operations=(
        FinancialOperation(1, 11, "accrue_interest", (0, 0, 100), DAY//2, DAY//2),
        FinancialOperation(2, 12, "accrue_receivable", (0, 0, 90), DAY+DAY//2, DAY+DAY//2),
    ))
    _, score = execute(value)
    np.testing.assert_allclose(score.returns, [-0.1, 0.1], rtol=0, atol=2e-16)
    assert score.sample_count == 2
    assert score.total_return == pytest.approx(-0.01)


@pytest.mark.parametrize("fee", [1, -1])
def test_attached_deposit_fee_and_rebate_are_investment_return_once(fee):
    value = request(operations=(FinancialOperation(1, 11, "capital", (-1, 0, 0, 100),
        DAY//2, DAY//2, fees=((0, fee, 99),)),))
    result, score = execute(value)
    assert result.nav == 1100-fee and score.status is FinancialWfoStatus.VALID
    np.testing.assert_allclose(score.returns, [-fee/1100., 0.], atol=2e-16)


def test_withdrawal_fee_is_paid_after_units_redeemed():
    value = request(operations=(FinancialOperation(1, 11, "capital", (0, -1, 0, 100),
        DAY//2, DAY//2, fees=((0, 1, 99),)),))
    result, score = execute(value)
    assert result.nav == 899 and score.status is FinancialWfoStatus.VALID
    np.testing.assert_allclose(score.returns, [-1/900., 0.], atol=2e-16)


def test_nonpositive_native_nav_is_retained_not_a_finite_meta_label():
    result, score = execute(request(operations=(
        FinancialOperation(1, 11, "accrue_interest", (0, 0, 1100), DAY//2, DAY//2),)))
    assert result.nav == -100
    assert score.status is FinancialWfoStatus.BANKRUPT and score.raw_sharpe is None
    assert score.nav.tolist() == [-100., -100.]
    assert score.returns[0] == pytest.approx(-1.1) and np.isnan(score.returns[1])


def test_stale_native_mark_never_becomes_flat_return():
    value = replace(request(), instruments=(FinancialInstrument(0, "1"),),
        opening_positions=((0, 0, 1, 100., 0),),
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=DAY),))
    result, score = execute(value)
    assert result.nav is None
    assert score.status is FinancialWfoStatus.INVALID and score.raw_sharpe is None
    assert np.isnan(score.nav[-1]) and not score.valid[-1]


def test_standalone_result_is_not_silently_rebound_and_request_swap_fails():
    value = request()
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="score")
    standalone = endpoint.simulate(financial_request=value)
    assert "financial_wfo_request_identity" not in standalone.metadata
    score = score_financial_wfo(standalone, value, GRID, 0)
    assert score.status is FinancialWfoStatus.INVALID
    bound, _ = execute(value)
    with pytest.raises(ValueError, match="signatures differ"):
        score_financial_wfo(bound, replace(value, profile_revision=2), GRID, 0)
