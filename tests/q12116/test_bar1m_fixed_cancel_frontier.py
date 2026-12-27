"""A single cancellation clock separates two one-tick-apart BAR1M peaks."""

from fractions import Fraction
from math import ceil

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand

from .test_bar1m_rational_frontier import prices
from .test_oma_bar1m_lifecycle import (
    C2,
    C3,
    ORDER,
    PRE_RECEIPT,
    RECEIPT,
    SECOND,
    UPDATE,
    ZERO,
    balances,
    execute,
    fill_rows,
    lifecycle_request,
    schedule,
)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("limit,slow", [(103, 111), (108, 114), (109, 115)])
@pytest.mark.parametrize("edge", ["first_eligible", "last_distinct"])
def test_one_tick_peak_changes_priority_at_fixed_cancel(
    feedback, path, limit, slow, edge
):
    # Interpolate the ascending segment directly, without visit() or
    # the engine's tick projection. Hold the cancel and limit constant.
    start = 100 if path == "OHLC" else 90
    width = 20 * SECOND
    origin = C2 + (0 if path == "OHLC" else width)
    fast = slow + 1
    early = origin + Fraction(width * (limit - start), fast - start)
    late = origin + Fraction(width * (limit - start), slow - start)
    effect = ceil(early) if edge == "first_eligible" else ceil(late) - 1
    assert early <= effect < late
    cancel = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER)
    commands = schedule(cancel, effect, limit=limit)
    for high, hit in ((slow, 0), (fast, 1)):
        result, actor = execute(
            lifecycle_request(commands), prices(path, high), commands, feedback
        )
        assert fill_rows(result) == [(1, limit, 1, C3, C3, RECEIPT)] * hit
        assert balances(result)[0, 0] == (20000 + hit * limit, *ZERO[1:])
        assert balances(result)[0, 1] == (1 - hit, *ZERO[1:])
        assert {q for at, _, q in actor.trace if at == PRE_RECEIPT} == {20000}
