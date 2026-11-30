"""Literal OMA matching cases through the existing native account owner."""
from dataclasses import replace
from fractions import Fraction

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run

from .test_physical_action_partial_cancel import _order_state


def three_level_book(commands):
    book = book_event(1, 1, levels=((-1, 100, 2), (-1, 101, 3), (-1, 103, 4)))
    value = request((book,), commands, feedback_latency=3)
    binding, = value.order_bundle.instruments
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1)
    bundle = replace(value.order_bundle, instruments=(replace(binding, taker_fees=(fee,)),))
    return replace(value, order_bundle=bundle)


def assert_five_eligible_lots(result, order, matched_at):
    assert fills(result) == [(order, 100, 2), (order, 101, 3)]
    fills_seen = [row for row in reports(result) if row["report_kind"] == 3]
    assert Fraction(sum(row["fill_price_ticks"] * row["fill_delta_lots"] for row in fills_seen), 5) == Fraction(503, 5)
    assert [(row["economic_at"], row["received_at"], row["liquidity_role"]) for row in fills_seen] == [
        (matched_at, matched_at + 3, 1), (matched_at, matched_at + 3, 1)]
    output = result.native.order_execution
    assert output.report_fee_counts.tolist() == [1, 1]
    assert dict(zip(output.liquidity.counter_names, output.liquidity.counters, strict=True))["lots_consumed"] == 5
    terminal = balances(result)
    assert sum(terminal[(0, 0)][:3]) == 19495
    assert terminal[(0, 1)][0] == 5


@pytest.mark.parametrize("tif,working,lifecycle", [("gtc", 1, "PartiallyFilled"), ("ioc", 0, "Terminal")])
def test_limit_six_walks_only_five_eligible_lots_and_accounts_for_working_remainder(tif, working, lifecycle):
    result = run(three_level_book((place(10, 2, lots=6, price=101, tif=tif),)))
    assert_five_eligible_lots(result, 10, 2)
    assert _order_state(result, 10) == (5, working, lifecycle, "None")
    if tif == "ioc":
        assert balances(result)[(0, 0)][:2] == (19495, 0)


@pytest.mark.parametrize("tif,post_only,reason", [
    ("fok", False, "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"), ("gtc", True, "POST_ONLY_WOULD_TAKE"),
])
def test_unexecutable_order_leaves_book_and_cash_for_the_exact_later_fok(tif, post_only, reason):
    first = place(10, 2, lots=6, price=101, tif=tif, post_only=post_only)
    stopped = run(three_level_book((first,)))
    assert fills(stopped) == []
    assert balances(stopped)[(0, 0)][:2] == (20000, 0)
    output = stopped.native.order_execution
    assert output.report_fee_counts.tolist() == []
    assert dict(zip(output.liquidity.counter_names, output.liquidity.counters, strict=True))["lots_consumed"] == 0
    assert reason in output.report_reasons

    followup = place(11, 4, lots=5, price=101, tif="fok")
    actual = run(three_level_book((first, followup)))
    assert_five_eligible_lots(actual, 11, 4)
    assert _order_state(actual, 10) == (0, 0, "Terminal", "None")
    assert _order_state(actual, 11) == (5, 0, "Terminal", "None")
