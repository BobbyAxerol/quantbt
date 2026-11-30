"""Literal OMA matching cases through the existing native account owner."""
from dataclasses import replace
from fractions import Fraction

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_algorithms import AlgorithmBbo
from tests.algorithms_q12110.test_q12110_public import (
    balances, book, commands, reference, reports, request as algorithm_request, task,
)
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


@pytest.mark.parametrize("level", (1, 5))
def test_l1_shape_does_not_supply_a_fifth_observed_price_level(level):
    raw = algorithm_request(task(AlgorithmBbo(reference=reference(level=level))), books=(book(1, 1),))
    liquidity = raw.order_bundle.liquidity_bundle
    liquidity = replace(liquidity, profile=replace(liquidity.profile, fidelity="observed_l1", maximum_levels=1))
    result = run(replace(raw, order_bundle=replace(raw.order_bundle, liquidity_bundle=liquidity)))
    assert result.metadata["economic_fidelity"] == "observed_l1"
    if level == 1:
        assert fills(result) == [(100, 100, 5)]
    else:
        assert commands(result) == []
        assert fills(result) == []
        assert balances(result)[(0, 0)][:2] == (20000, 0)


@pytest.mark.parametrize("tif,expected", [
    ("ioc", [(10, 100, 3)]), ("fok", []), ("gtc", [(10, 100, 3), (10, 100, 7)]),
])
def test_declared_minute_path_splits_arrival_and_later_passive_capacity(tif, expected):
    second = 1_000_000_000
    minute = 60 * second
    arrival = 10 * second
    print_at = 40 * second
    tape = (
        book_event(1, arrival, levels=((1, 99, 1), (-1, 100, 3)), received=minute),
        book_event(2, 30 * second, levels=((1, 100, 1), (-1, 101, 97)), previous=1, received=minute),
        book_event(3, print_at, kind="trade", trade_id=7, aggressor_side=-1, price_ticks=100,
                   lots=97, previous=2, received=minute),
    )
    request_at_arrival = place(10, arrival, price=100, lots=10, tif=tif)
    raw = request(tape, (request_at_arrival,), age=minute)
    raw = replace(raw, as_of=minute, fx=tuple(replace(price, maximum_age_ns=minute) for price in raw.fx))
    result = run(raw)
    assert result.metadata["economic_fidelity"] == "synthetic"
    assert fills(result) == expected
    fill_clocks = [row["economic_at"] for row in reports(result) if row["report_kind"] == 3]
    assert fill_clocks == {"ioc": [arrival], "fok": [], "gtc": [arrival, print_at]}[tif]
    assert _order_state(result, 10)[1] == 0


def test_two_same_clock_orders_share_one_five_lot_opportunity():
    tape = (book_event(1, 1, levels=((-1, 100, 5),)),)
    pair = (place(10, 2, price=100, lots=4, tif="ioc"), place(11, 2, price=100, lots=4, tif="ioc"))
    result = run(request(tape, pair))
    assert fills(result) == [(10, 100, 4), (11, 100, 1)]
    assert balances(result)[(0, 0)][:2] == (19500, 0)


@pytest.mark.parametrize("tif", ("ioc", "fok"))
@pytest.mark.parametrize("same_account", (True, False))
def test_legacy_stp_uses_physical_account_identity_before_external_depth(tif, same_account):
    tape = (book_event(1, 1, levels=((1, 99, 1), (-1, 100, 2), (-1, 102, 3))),)
    maker = place(10, 2, side=-1, price=101, lots=2, post_only=True)
    taker = place(20, 3, price=102, lots=5, tif=tif)
    if not same_account:
        taker = replace(taker, command=replace(taker.command, account=1))
    raw = request(tape, (maker, taker))
    opening = (*raw.opening_balances, (0, 1, (2, 0, 0, 0, 0, 0, 0)),
               (1, 0, (20000, 0, 0, 0, 0, 0, 0)))
    result = run(replace(raw, accounts=(0, 1), opening_balances=opening))
    assert _order_state(result, 10) == (0, 2, "Working", "None")
    resources = balances(result)
    assert resources[(0, 1)][:2] == (0, 2)
    assert resources[(0, 0)][:2] == (20000, 0)
    if same_account:
        assert fills(result) == []
        assert "STP_CANCEL_TAKER" in result.native.order_execution.report_reasons
        assert resources[(1, 0)][:2] == (20000, 0)
    else:
        assert fills(result) == [(20, 100, 2), (20, 102, 3)]
        assert resources[(1, 0)][:2] == (19494, 0)
        assert resources[(1, 1)][0] == 5
