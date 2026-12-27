"""Funding and debt service compete for the last spendable unit at UTC midnight."""

from dataclasses import replace

import pytest

from quantbt.core.financial_replay import FinancialOperation
from tests.q12116.test_ag_funding_cutoff import _funding_case, _rows, _run_fill_replay

DAY = 86_400_000_000_000


def _request(cash, funding_delay, interest_delay):
    base = _funding_case(90, True)
    trade = base.order_bundle.recorded_reports[1].operation
    fixing, bill = base.carry_bundle.events
    events = (
        replace(
            fixing,
            economic_at=DAY - 3,
            available_at=DAY - 3,
            causes=(trade.operation_id,),
        ),
        replace(bill, economic_at=DAY, available_at=DAY + funding_delay),
    )
    operations = (
        trade,
        FinancialOperation(70, 70, "borrow", (0, 0, 5), DAY - 10, DAY - 10),
        FinancialOperation(71, 71, "accrue_interest", (0, 0, 5), DAY - 9, DAY - 9),
        FinancialOperation(
            72, 72, "pay_interest", (0, 0, 5), DAY + 1, DAY + 1 + interest_delay
        ),
    )
    return replace(
        base,
        as_of=DAY + 10,
        risk_request=None,
        order_bundle=None,
        currencies=(replace(base.currencies[0], principal_limit=10),),
        fx=(replace(base.fx[0], maximum_age_ns=2 * DAY),),
        marks=(replace(base.marks[0], maximum_age_ns=2 * DAY),),
        opening_balances=((0, 0, (cash - 5, 0, 0, 0, 0, 0, 0)),),
        operations=operations,
        carry_bundle=replace(base.carry_bundle, events=events),
    )


@pytest.mark.parametrize("delay", [0, 1, 2, 5])
@pytest.mark.parametrize("cash", [9, 10])
@pytest.mark.parametrize("mode", ["model_proposal", "recorded_fact"])
def test_midnight_funding_competes_with_interest(delay, cash, mode):
    req = replace(_request(cash, delay, 0), admission=mode)
    # Five lots at 100, one percent paid once, plus five units of interest.
    # The carry payment precedes the local operation on an availability tie.
    if cash < 10 and mode == "model_proposal":
        with pytest.raises(ValueError, match="InsufficientSpendable") as error:
            _run_fill_replay(req)
        partial = error.value.quantbt_financial_partial
        assert partial.status == "INCOMPLETE"
        assert error.value.failed_operation == (72 if delay <= 1 else 502)
        unpaid_interest = 5 if delay <= 1 else 0
        assert partial.balance_counts.tolist() == [
            cash - 5,
            0,
            0,
            5,
            unpaid_interest,
            0,
            0,
        ]
        return
    out = _run_fill_replay(req)
    assert out.native.balance_counts.tolist() == [cash - 10, 0, 0, 5, 0, 0, 0]
    assert out.native.position_lots.tolist() == [5]
    assert [(x["lots"], x["paid"]) for x in _rows(out, "carry.entitlements")] == [
        (5, True)
    ]
    assert [
        (x["entitlement"], x["amount"]) for x in _rows(out, "carry.funding_payments")
    ] == [(501, -5)]


@pytest.mark.parametrize("mode", ["model_proposal", "recorded_fact"])
def test_nonlocal_interest_clock_rejected_in_carry_bundle(mode):
    with pytest.raises(ValueError, match="carry requires local economic fill clock"):
        _run_fill_replay(replace(_request(10, 2, 2), admission=mode))
