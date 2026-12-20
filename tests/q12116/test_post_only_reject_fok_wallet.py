"""Rejection leaves maker priority, fee cover and remaining visible depth intact."""

from dataclasses import replace

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
    run,
)
from tests.q12116.test_seeded_owner_priority import amend


def _scenario(cash, lots, printed, edit=True):
    levels = ((1, 99, 1), (-1, 100, 2), (-1, 101, 2))
    events = [
        book_event(1, 1, levels=((1, 99, 1), (-1, 102, 1))),
        book_event(2, 4, levels=levels, previous=1),
        book_event(
            3,
            8,
            kind="trade",
            trade_id=99,
            aggressor_side=-1,
            price_ticks=99,
            lots=printed,
            previous=2,
        ),
        book_event(4, 9, levels=levels, previous=3),
    ]
    orders = [place(i, i - 8, lots=1, price=99, post_only=True) for i in (10, 11)]
    if edit:
        orders.append(amend(12, 10, 5, 1, 101))
    orders.extend(
        [
            place(20, 6, price=101, lots=lots, tif="fok"),
            place(30, 7, price=100, lots=1, tif="ioc"),
            place(40, 10, price=101, lots=1, tif="ioc"),
        ]
    )
    req = request(events, orders, balances=cash)
    b = req.order_bundle

    def fee(q):
        return (
            OrderExecutionFee(
                currency=0, basis="quote_notional", rate="0", minimum_count=q
            ),
        )

    inst = replace(b.instruments[0], maker_fees=fee(1), taker_fees=fee(3))
    return replace(req, order_bundle=replace(b, instruments=(inst,)))


@pytest.mark.parametrize("lots", [4, 5])
@pytest.mark.parametrize("slack", [-1, 0, 1, 104])
@pytest.mark.parametrize("printed", [1, 2, 3])
def test_post_only_reject_preserves_fifo_across_fok(lots, slack, printed):
    # Two bids lock limit + worst fee each. The FOK must cover the worst
    # price and fee per lot before taking 2@100 and 2@101 (actual cost 408).
    maker_hold = 99 + 3
    initial = 2 * maker_hold + lots * (101 + 3) + slack
    takes = lots == 4 and slack >= 0
    # The trade print spends one external lot ahead of the two bidders.
    # The unchanged second snapshot cannot refill depleted ask depth.
    makers = printed - 1
    expected = [(20, 100, 2), (20, 101, 2)] if takes else [(30, 100, 1)]
    expected.extend((10 + i, 99, 1) for i in range(makers))
    if not takes:
        expected.append((40, 100, 1))
    reserve = (2 - makers) * maker_hold
    cost = (408 if takes else 206) + 100 * makers
    acquired = (4 if takes else 2) + makers
    for edit in (False, True):
        result = run(_scenario(initial, lots, printed, edit))
        assert fills(result) == expected
        assert balances(result)[0, 0][:2] == (initial - reserve - cost, reserve)
        assert balances(result)[0, 1][:2] == (acquired, 0)
        assert result.nav == initial - cost + 100 * acquired
        why = {r["order_id"]: r["reason"] for r in reports(result) if r["reason"]}
        assert why.get(10) == ("POST_ONLY_WOULD_TAKE" if edit else None)
        if takes:
            assert 20 not in why
            for i, free, limit in [
                (30, initial - 2 * maker_hold - cost + 100 * makers, 100),
                (40, initial - reserve - cost, 101),
            ]:
                assert why[i] == (
                    "INSUFFICIENT_NATIVE_CURRENCY"
                    if free < limit + 3
                    else "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY"
                )
        else:
            assert why[20] == (
                "INSUFFICIENT_NATIVE_CURRENCY"
                if slack < 0
                else "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
            )
        liquidity = result.native.order_execution.liquidity
        assert dict(zip(liquidity.counter_names, liquidity.counters, strict=True))[
            "lots_consumed"
        ] == (4 if takes else 2)
