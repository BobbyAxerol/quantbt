"""An L2 quote can authorize a new taker without executing a resting maker."""

from dataclasses import replace

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from tests.q12116.test_spot_liability_frontier import replay


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("printed", [0, 1, 2, 3])
@pytest.mark.parametrize("book", ["absent", "touch", "queued"])
@pytest.mark.parametrize("cut", [3, 6])
def test_touch_is_not_a_print_after_rejected_post_only(side, printed, book, cut):
    passive = 100 - side
    # Only the third tape shows our price on our own side. One external
    # lot precedes us. A print alone cannot create a missing queue rank.
    ahead = ((side, passive, 1),) if book == "queued" else ()
    events = [
        book_event(1, 1, levels=((-side, 100, 2), *ahead)),
        book_event(
            2,
            6,
            levels=((-side, passive if book == "touch" else 100, 2), *ahead),
            previous=1,
        ),
    ]
    if printed:
        events.append(
            book_event(
                3,
                7,
                kind="trade",
                trade_id=51,
                aggressor_side=-side,
                price_ticks=passive,
                lots=printed,
                previous=2,
            )
        )
    commands = [
        place(10, 2, side=side, lots=2, price=passive),
        place(11, 3, side=side, lots=1, price=100, post_only=True),
        place(12, 4, side=side, lots=2, price=100, tif="ioc"),
    ]
    raw = request(events, commands)
    raw = replace(
        raw, opening_balances=(*raw.opening_balances, (0, 1, (10, 0, 0, 0, 0, 0, 0)))
    )
    result = replay(raw, cut)
    assert [(r["order_id"], r["reason"]) for r in reports(result) if r["reason"]] == [
        (11, "POST_ONLY_WOULD_TAKE")
    ]
    taken = max(printed - 1, 0) if ahead else 0
    expected = [(12, 100, 2)]
    if taken:
        expected.append((10, passive, taken))
    assert fills(result) == expected
    assert [r["economic_at"] for r in reports(result) if r["fill_delta_lots"]] == (
        [4, 7] if taken else [4]
    )
    units = 10 + side * (2 + taken)
    cash = 20000 - side * (200 + passive * taken)
    base_hold = 2 - taken if side < 0 else 0
    quote_hold = (2 - taken) * passive if side > 0 else 0
    assert balances(result)[0, 1][:2] == (units - base_hold, base_hold)
    assert balances(result)[0, 0][:2] == (cash - quote_hold, quote_hold)
    assert result.nav == 21000 + taken
