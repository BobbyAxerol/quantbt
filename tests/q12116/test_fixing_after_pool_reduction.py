"""Two funding fixings around partial pooled liquidation on the modeled minute path."""

from dataclasses import replace

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills

from .test_bar1m_pooled_composition import cold_result, multi_minute_pool_funding
from .test_oma_bar1m_coherent_cross_market import CrossActor, _execute
from .test_oma_bar1m_cross_pool_delayed_maintenance import (
    ARRIVAL_AT,
    ARRIVAL_ORDER,
    C4,
    C5,
    END,
    SECOND,
)
from .test_oma_bar1m_cross_pool_funding import PAYMENT, RECEIPT_AT
from .test_oma_joint_funding_risk import _clock, _rows


def _case(offset, rate):
    request, market = multi_minute_pool_funding()
    active = market.active_maintenance
    (pair,) = active.additional_funding
    (arrival,) = active.additional_checks
    ts = ARRIVAL_AT + offset
    fixing = replace(
        pair.entitlement,
        payload=(0, 0, 97),
        reference="100",
        economic_at=ts,
        available_at=ts,
        received_at=ts + 1,
    )
    payment = replace(
        pair.payment,
        economic_at=ARRIVAL_AT + SECOND - 1,
        available_at=ARRIVAL_AT + SECOND,
        rate=rate,
    )
    # A future payment cannot be a cause of this IOC.
    causes = tuple(event for event in arrival.causes if event != PAYMENT)
    active = replace(
        active,
        additional_checks=(replace(arrival, causes=causes),),
        additional_funding=(replace(pair, entitlement=fixing, payment=payment),),
    )
    return request, replace(market, active_maintenance=active)


def _check(result, lots, amount):
    (exit_fill,) = [r for r in fills(result) if r["order_id"] == ARRIVAL_ORDER]
    assert (exit_fill["fill_delta_lots"], exit_fill["fill_price_ticks"]) == (4, 95)
    assert _clock(exit_fill) == (C5, C5, RECEIPT_AT)
    assert sorted(
        (row["requested_lots"], row["lots"], row["paid"])
        for row in _rows(result, "carry.entitlements")
    ) == [(10, 10, True), (97, lots, True)]
    assert sorted(
        (row["payment_id"], row["amount"], row["revision"])
        for row in _rows(result, "carry.funding_payments")
    ) == [(PAYMENT, amount, 0), (931, -9, 0)]
    assert [
        (row["correlation_id"], row["count"], row["economic_at"], row["available_at"])
        for row in _rows(result, "account.operations")
        if row.get("channel") == "Funding"
    ] == [(931, -9, C4, C4), (PAYMENT, amount, C5, C5)]
    assert sorted(
        (row["account"], row["currency"], row["available"])
        for row in _rows(result, "account.terminal_balances")
    ) == [(0, 1, 170 - 2 - 9 - 4 * 5 - 2 + amount), (0, 2, 25 - 2), (1, 1, 10)]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("rate,per_lot", [("0.01", -1), ("-0.01", 1)])
@pytest.mark.parametrize("offset,lots", [(-1, 10), (0, 10), (1, 6)])
@pytest.mark.parametrize("cut", [ARRIVAL_AT, C5 + 19])
def test_fixing_lots_follow_position_at_cursor(
    feedback, rate, per_lot, offset, lots, cut
):
    request, market = _case(offset, rate)
    result, _ = _execute(request, market, feedback)
    _check(result, lots, lots * per_lot)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    _check(cold_result(prepared, CrossActor, cut, END), lots, lots * per_lot)
