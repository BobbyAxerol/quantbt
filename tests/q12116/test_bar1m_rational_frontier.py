"""Enumerate each modeled visit at a rational clock, independently of the native segment solver."""

from dataclasses import replace
from fractions import Fraction
from math import ceil

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from tests.contracts.test_oma_minute_resolution import bundle
from tests.q12116.test_oma_bar1m_lifecycle import (
    AMENDED,
    C2,
    C3,
    ORDER,
    PRE_RECEIPT,
    RECEIPT,
    SECOND,
    UPDATE,
    ZERO,
    amend,
    balances,
    execute,
    fill_rows,
    lifecycle_market,
    lifecycle_request,
    observed_update,
    schedule,
)
from tests.q12116.test_oma_bar1m_modeled_suffix import (
    sell_actor,
    sell_fill,
    suffix_request,
)
from tests.q12116.test_oma_bar1m_multi_close import fill_facts
from tests.q12116.test_oma_bar1m_public_close import ASSETS, endpoint


def visit(path, high, limit):
    points = [100, high, 90, 100] if path == "OHLC" else [100, 90, high, 100]
    for segment, (a, b) in enumerate(zip(points, points[1:])):
        for i in range(1, abs(b - a) + 1):
            tick = a + i * (1 if b > a else -1)
            if tick >= limit:
                return C2 + 20 * SECOND * (segment + Fraction(i, abs(b - a)))
    raise AssertionError("limit not visited")


def prices(path, high):
    market = lifecycle_market(path)
    bars = [source.to_dict() for source in market.execution_minutes.rows]
    bars[0]["payload"]["high"] = str(high)
    return replace(
        market, execution_minutes=bundle("rational-clock", (bars,), assets=ASSETS)
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("high,limit", [(110, 108), (113, 108), (113, 113), (117, 101)])
@pytest.mark.parametrize("shift", (-1, 0, 1))
def test_cancel_on_both_sides_of_rational_touch(feedback, path, high, limit, shift):
    touch = visit(path, high, limit)
    effect = ceil(touch) + shift
    cancel = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER)
    submitted = schedule(cancel, effect, limit=limit)
    result, actor = execute(
        lifecycle_request(submitted), prices(path, high), submitted, feedback
    )
    hit = int(touch <= effect)
    assert fill_rows(result) == ([(1, limit, 1, C3, C3, RECEIPT)] if hit else [])
    assert balances(result)[0, 0] == (20_000 + limit * hit, *ZERO[1:])
    assert balances(result)[0, 1] == (1 - hit, *ZERO[1:])
    assert {quote for at, _, quote in actor.trace if at == PRE_RECEIPT} == {20_000}


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("shift", (-1, 0, 1))
def test_arrival_needs_a_strictly_later_tick_at_turning_point(feedback, path, shift):
    arrival = int(visit(path, 113, 113)) + shift
    result = endpoint().simulate(
        financial_request=suffix_request(arrival),
        market_inputs=prices(path, 113),
        strategy=sell_actor(arrival, price=113),
        feedback_policy=feedback,
    )
    assert fill_facts(result) == (sell_fill(113) if shift < 0 else [])


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("shift", (-1, 0, 1))
def test_amend_at_turning_point_cannot_inherit_touch(feedback, path, shift):
    arrival = int(visit(path, 113, 113)) + shift
    submitted = schedule(amend(price=113), arrival, limit=114)
    result, actor = execute(
        lifecycle_request(submitted), prices(path, 113), submitted, feedback
    )
    observed_update(result, actor, submitted, AMENDED, revision=2, filled=0, working=1)
    hit = int(shift < 0)
    assert fill_rows(result) == ([(2, 113, 1, C3, C3, RECEIPT)] if hit else [])
    assert balances(result)[0, 0] == (20_000 + 113 * hit, *ZERO[1:])
    assert balances(result)[0, 1] == (0, 1 - hit, *ZERO[2:])
