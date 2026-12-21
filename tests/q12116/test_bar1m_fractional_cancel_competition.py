"""Two limit touches share a clock cell, but only one lot is available.

The deliberately wide synthetic price band makes the modeled path advance
three ticks per nanosecond. The two orders do not have the same path rank.
"""

from dataclasses import replace
from fractions import Fraction

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports
from tests.liquidity_q12109.test_public_depth import place

from .test_bar1m_rational_frontier import prices
from .test_oma_bar1m_lifecycle import (
    C2,
    C3,
    CANCELED,
    LATENCY,
    ORDER,
    PRE_RECEIPT,
    RECEIPT,
    SECOND,
    UPDATE,
    ZERO,
    execute,
    lifecycle_request,
    report_clock,
)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("first_is_nearer", [True, False])
@pytest.mark.parametrize("cancel_ns", [10, 11])
@pytest.mark.parametrize(
    "near_distance", [30, 31], ids=["exact-first", "both-fractional"]
)
def test_one_lot_two_touches_share_integer_ns(
    feedback, path, first_is_nearer, cancel_ns, near_distance
):
    # The first upward segment starts at Open on OHLC and Low on OLHC.
    segment, start = (0, 100) if path == "OHLC" else (1, 90)
    duration = 20 * SECOND
    high = start + 3 * duration
    near, far = start + near_distance, start + near_distance + 1
    touches = [
        Fraction((price - start) * duration, high - start) for price in (near, far)
    ]
    assert int(touches[0]) == int(touches[1]) == 10
    assert touches[0] < touches[1]
    near_wins = touches[0] <= cancel_ns
    effective = C2 + segment * duration + cancel_ns
    near_id, far_id = (ORDER, 31) if first_is_nearer else (31, ORDER)
    limits = {near_id: near, far_id: far}
    cancel = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=near_id)
    schedule = (
        (C2 - 4, place(ORDER, 0, side=-1, price=limits[ORDER], lots=1).command),
        (C2 - 2, place(31, 0, side=-1, price=limits[31], lots=1).command),
        (effective - LATENCY["cancel"], cancel),
    )
    req = lifecycle_request(schedule, base=2)
    body = req.financial
    book = body.order_bundle
    (instrument,) = book.instruments
    book = replace(book, instruments=(replace(instrument, upper_price_ticks=high),))
    req = replace(req, financial=replace(body, order_bundle=book))
    out, actor = execute(req, prices(path, high), schedule, feedback)

    winner = near_id if near_wins else far_id
    (fill,) = fills(out)
    assert (fill["order_id"], fill["fill_delta_lots"], fill["fill_price_ticks"]) == (
        winner,
        1,
        limits[winner],
    )
    (change,) = (r for r in reports(out) if r["command_id"] == UPDATE)
    assert (change["order_id"], change["report_kind"], change["filled_count"]) == (
        near_id,
        CANCELED,
        int(near_wins),
    )
    assert (fill["report_id"] < change["report_id"]) == near_wins
    assert report_clock(fill) == report_clock(change) == (C3, C3, RECEIPT)
    (touch,) = out.native.modeled_bar_path_fills_v1()["rows"]
    assert (touch["report_id"], touch["segment"], touch["distance_ticks"]) == (
        fill["report_id"],
        segment,
        limits[winner] - start,
    )
    cash = 20_000 + limits[winner]
    assert balances(out)[0, 0] == (cash, *ZERO[1:])
    # A surviving sell still holds one lot when the nearer order filled.
    assert balances(out)[0, 1] == (int(not near_wins), int(near_wins), *ZERO[2:])
    assert {q for t, _, q in actor.trace if t == PRE_RECEIPT} == {20_000}
    assert [q for t, _, q in actor.trace if t == RECEIPT][-1] == cash
