"""Due currency, horizon/source identity and existing carry authority."""

import pytest

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.risk import RiskBorrowTerms, RiskCommitment, RiskCredit, RiskObligation, RiskPlanner

from .support import (
    AT, actual, balance, balances, liquidity, operation, public, request, values, with_risk,
)


def carry_event(identifier, kind, payload, time, **changes):
    return CarryEvent(identifier, kind, tuple(payload), time, time, 1, identifier, **changes)


def test_foreign_wallet_and_foreign_account_do_not_fund_missing_due_currency():
    req = request(accounts=(0, 1), fx=(1, 2),
        opening_balances=(balance(available=0), balance(currency=1, available=100),
                          balance(account=1, available=1000)),
        obligations=(RiskObligation(1, 0, 0, 1000, AT, AT),))
    result, risk = public(req)
    values(actual(risk, 0), nav=200, eligible_collateral=200, currency_shortfall_risk_value=10)
    values(actual(risk, 1), nav=1000, eligible_collateral=1000, currency_shortfall_risk_value=0)
    assert actual(risk, 0)["status"] == "SolventButCurrencyShortfall"
    assert actual(risk, 1)["status"] == "SolventAndLiquid"
    assert liquidity(actual(risk, 0))["liquidity_count"] == -1000
    assert balances(result.native)[(1, 0)][0] == 100000


def test_currency_exposures_retain_native_units_without_summing_different_factors():
    req = request(fx=(1, 2, 100), opening_balances=(balance(available=10),
        balance(currency=1, available=20, principal=5, interest=1, receivable=3, payable=2),
        balance(currency=2, available=1, principal="0.25")))
    _, risk = public(req)
    row = actual(risk)
    assert row["currency_exposures"] == [[0, 10.0], [1, 15.0], [2, 0.75]]
    values(row, nav=115, eligible_collateral=109)
    assert row["position_lots"] == []


def test_due_and_known_boundaries_use_exact_counts_at_each_horizon():
    due = RiskObligation(11, 0, 0, 5000, 20, AT)
    unknown = RiskObligation(12, 0, 0, 9000, AT, AT + 1)
    req = request(opening_balances=(balance(available=40),), obligations=(due, unknown), horizons=(AT, 19, 20))
    with pytest.raises(ValueError, match="obligation identity/count/knowledge"):
        public(req)
    req = with_risk(req, obligations=(due,))
    _, risk = public(req)
    row = actual(risk)
    for horizon, expected_due, expected_liquidity, expected_gap in ((AT, 0, 4000, 0), (19, 0, 4000, 0), (20, 5000, -1000, 1000)):
        item = liquidity(row, horizon=horizon)
        assert (item["due_outflow_count"], item["liquidity_count"], item["shortfall_count"]) == (expected_due, expected_liquidity, expected_gap)
    # A later horizon is not permission to know an obligation published after as_of.
    values(row, nav=40, eligible_collateral=40, currency_shortfall_risk_value=10)


@pytest.mark.parametrize("tagged", [False, True])
def test_payable_is_one_due_item_not_ledger_plus_source_tag_twice(tagged):
    due = (RiskObligation(21, 0, 0, 600, AT, AT, kind="payable"),) if tagged else ()
    result, risk = public(request(opening_balances=(balance(available=10, payable=6),), obligations=due))
    row = actual(risk)
    values(row, nav=4, eligible_collateral=4, currency_shortfall_risk_value=0)
    item = liquidity(row)
    assert item["due_outflow_count"] == 600 and item["liquidity_count"] == 400
    assert item["shortfall_count"] == 0
    assert balances(result.native)[(0, 0)] == [1000, 0, 0, 0, 0, 0, 600]


@pytest.mark.parametrize("paid", [False, True])
def test_yield_claim_becomes_collateral_and_liquidity_only_after_payment(paid):
    rows = [carry_event(3000, "yield_accrual", (0, 0, 0, 0, 0, 0), 1, rate="0.1")]
    if paid:
        rows.append(carry_event(3001, "claim_payment", (3000, 1000), AT))
    req = request(carry_bundle=CarryBundle(tuple(rows)),
                  obligations=(RiskObligation(31, 0, 0, 10500, AT, AT),))
    result, risk = public(req)
    row = actual(risk)
    values(row, nav=110, eligible_collateral=110 if paid else 100,
           currency_shortfall_risk_value=0 if paid else 5)
    item = liquidity(row)
    assert item["available_count"] == (11000 if paid else 10000)
    assert item["liquidity_count"] == (500 if paid else -500)
    assert item["shortfall_count"] == (0 if paid else 500)
    assert item["settlement_pending"] is (not paid)
    assert row["status"] == ("SolventAndLiquid" if paid else "SolventButCurrencyShortfall")
    assert balances(result.native)[(0, 0)][5] == (0 if paid else 1000)


@pytest.mark.parametrize("tagged", [False, True])
@pytest.mark.parametrize("available,extra_wallet,status,gap", [
    (150, 0, "BorrowRecallPending", 0),
    (50, 100, "SolventButCurrencyShortfall", 51),
    (50, 0, "BankruptOrUnresolvedDeficit", 51),
])
def test_carry_recall_includes_accrued_interest_once_with_status_priority(tagged, available, extra_wallet, status, gap):
    # Exact per-period expense100*.01*(10/10)=1. Recall principal100+interest1.
    rows = (carry_event(3100, "borrow_terms", (0, 0, 10, 0, 1000000, 0, 100), 0, rate="0.01"),
            carry_event(3101, "accrue", (0, 0, 0), AT),
            carry_event(3102, "recall", (0, 0), AT))
    obligations = (RiskObligation(41, 0, 0, 10100, AT, AT, kind="borrow_recall"),) if tagged else ()
    req = request(fx=(1, 1), opening_balances=(balance(available=available, principal=100),
        balance(currency=1, available=extra_wallet)), carry_bundle=CarryBundle(rows),
        obligations=obligations, planner=RiskPlanner(2))
    result, risk = public(req)
    row = actual(risk)
    values(row, nav=available + extra_wallet - 101, eligible_collateral=available + extra_wallet - 101,
           currency_shortfall_risk_value=gap)
    item = liquidity(row)
    assert item["due_outflow_count"] == 10100
    assert item["liquidity_count"] == (available - 101) * 100
    assert item["shortfall_count"] == gap * 100 and item["recalled"] is True
    assert row["status"] == status and row["flags"]["borrow_recall_pending"] is True
    assert row["flags"]["currency_shortfall"] is (gap > 0)
    assert row["flags"]["negative_nav"] is (available + extra_wallet < 101)
    assert balances(result.native)[(0, 0)] == [available * 100, 0, 0, 10000, 100, 0, 0]
    # An empty planner does not settle the recalled principal or accrued expense.
    assert risk["planner"]["attempted"] == 0 and risk["planner"]["ranked_action_ids"] == []


def test_unpaid_claim_without_other_deficit_reports_settlement_pending():
    req = request(opening_balances=(balance(available=100, receivable=10),))
    _, risk = public(req)
    row = actual(risk)
    values(row, nav=110, eligible_collateral=100, currency_shortfall_risk_value=0)
    assert row["status"] == "SettlementPending"
    assert row["flags"]["settlement_pending"] is True
    assert liquidity(row)["available_count"] == 10000


def test_unaccepted_credit_and_pending_conversion_are_not_actual_payment_funds():
    pending = operation(3200, "spot_fill", (0, 0, 1, 1000), price_value=1)
    credit = RiskCredit(0, 0, RiskBorrowTerms("0", "per_period", 10, 0, 1000, 0, AT, 100))
    req = request(fx=(1, 1), opening_balances=(balance(available=0), balance(currency=1, available=100)),
        obligations=(RiskObligation(51, 0, 0, 1000, AT, AT),),
        commitments=(RiskCommitment(52, 0, (pending,)),), planner=RiskPlanner(0, credit=(credit,)))
    result, risk = public(req)
    values(actual(risk), nav=100, currency_shortfall_risk_value=10)
    assert liquidity(actual(risk))["available_count"] == 0
    values(risk["projected"]["snapshot"]["units"][0], nav=100, currency_shortfall_risk_value=0)
    assert balances(result.native)[(0, 0)] == [0, 0, 0, 0, 0, 0, 0]


def test_missing_due_currency_fx_cannot_report_zero_risk_shortfall():
    req = request(fx=(1, None), opening_balances=(balance(), balance(currency=1, available=0)),
                  obligations=(RiskObligation(61, 0, 1, 1000, AT, AT),))
    _, risk = public(req)
    row = actual(risk)
    assert row["status"] == "Unavailable" and row["flags"]["unavailable"] is True
    assert row["currency_shortfall_risk_value"] is None and row["issues"]
    assert liquidity(row, currency=1)["shortfall_count"] == 1000
