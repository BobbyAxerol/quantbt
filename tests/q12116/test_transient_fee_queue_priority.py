"""A temporary fee change can move a bid behind a peer even after fees revert."""

import pytest

from tests.q12116.test_fee_schedule_maker_clock import assert_money, tape
from tests.q12116.test_spot_liability_frontier import replay


@pytest.mark.parametrize("budget", [200, 201, 202, 203])
@pytest.mark.parametrize("known", [6, 7, 8, 9])
@pytest.mark.parametrize("cut", [5, 7, 8, 9])
def test_temporary_growth_loses_priority_once(budget, known, cut):
    # 10 precedes 11. Revision 2 costs 1 from t6 when known. Revision 3
    # costs 3 again at t8. The first print consumes one external and one
    # maker lot, leaving the second maker for the next print.
    req = tape(
        partial=False,
        peer=True,
        budget=budget,
        changes=((6, known, 1), (8, 8, 3)),
        prints=((9, 9, 2), (12, 12, 4)),
    )
    out = replay(req, cut)
    # At 200 only one lot ever fits, at 203 two fit throughout. A late
    # publication already superseded at t8 never enlarges the bid.
    grew = 201 <= budget <= 202 and known < 8
    first, second = (11, 10) if grew else (10, 11)
    assert_money(out, [(first, 9, 1, 3), (second, 12, 1, 3)])
