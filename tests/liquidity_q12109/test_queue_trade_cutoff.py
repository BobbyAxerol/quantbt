"""Only the eligible part of a restored bid queue may use a delayed sell."""

from dataclasses import replace

import pytest

from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
    run,
)


@pytest.mark.parametrize("economic", [5, 6, 7, 8])
@pytest.mark.parametrize("volume", [1, 3, 6])
def test_late_sell_respects_reset_and_younger_bid(economic, volume):
    levels = ((1, 100, 2), (-1, 101, 4))
    events = (
        book_event(1, 1, levels=levels),
        book_event(2, 4, kind="gap", previous=1),
        book_event(3, 6, epoch=2, reset=True, levels=levels),
        replace(
            book_event(
                4,
                10,
                epoch=2,
                previous=3,
                kind="trade",
                trade_id=81,
                aggressor_side=-1,
                price_ticks=100,
                lots=volume,
            ),
            economic_at=economic,
        ),
        book_event(
            5,
            11,
            epoch=2,
            previous=4,
            kind="trade",
            trade_id=82,
            aggressor_side=-1,
            price_ticks=100,
            lots=3,
        ),
    )
    bids = (place(10, 2, price=100, lots=2), place(11, 8, price=100, lots=3))
    out = run(request(events, bids, feedback_latency=2))
    # External two, older two, younger three. Discard any excess after
    # the last order already in the queue when the trade occurred.
    left = [2, 2, 3]
    expected = []
    clocks = []
    for at, eligible, size in ((10, economic, volume), (11, 11, 3)):
        for index, start in enumerate((6, 6, 8)):
            if eligible < start:
                break
            n = min(left[index], size)
            left[index] -= n
            size -= n
            if index and n:
                expected.append((9 + index, 100, n))
                clocks.append((at, at + 2))
    assert fills(out) == expected
    orders = out.native.order_execution
    assert [
        (int(t[0]), int(t[2]))
        for t, code in zip(
            orders.report_times.reshape(-1, 3),
            orders.report_codes.reshape(-1, 2),
            strict=True,
        )
        if code[0] == 3
    ] == clocks
    assert list(orders.liquidity.queue_counters[2:4]) == [
        5 - sum(left[1:]),
        2 - left[0],
    ]
