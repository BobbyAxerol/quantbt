"""Exhaustion, post-only crossing and exact/failed FOK on one finite book."""

from dataclasses import replace

import pytest

from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
    run,
)


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("first", [1, 3, 4])
@pytest.mark.parametrize("miss", [0, 1])
def test_partial_consumption_rejected_post_only_and_fok_preserve_residual(
    side, first, miss
):
    ladder = [(100, 3), (100 + side, 2), (100 + 3 * side, 4)]
    event = book_event(
        1, 1, levels=tuple([(-side, p, n) for p, n in ladder] + [(side, 100 - side, 8)])
    )
    orders = (
        place(1, 2, lots=first, price=100 + side, side=side, tif="ioc"),
        place(2, 4, lots=1, price=100 + side, side=side, post_only=True),
        place(3, 6, lots=5 - first + miss, price=100 + side, side=side, tif="fok"),
        place(4, 8, lots=10, price=100 + 3 * side, side=side, tif="ioc"),
    )
    req = request([event], orders, fidelity="observed_l2", feedback_latency=5)
    req = replace(
        req, opening_balances=(*req.opening_balances, (0, 1, (15, 0, 0, 0, 0, 0, 0)))
    )
    result = run(audited(req))
    expected = []
    for order, want in [(1, first), (3, 0 if miss else 5 - first), (4, 10)]:
        for i, (px, remain) in enumerate(ladder):
            taken = min(remain, want)
            if taken:
                expected.append((order, px, taken))
            ladder[i] = (px, remain - taken)
            want -= taken
    assert fills(result) == expected
    # Four lots at a distance of three ticks, two at a distance of one.
    assert result.nav == 20000 + 1500 - 14
    wallets = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert {w["currency"]: (w["available"], w["reserved"]) for w in wallets} == {
        0: (20000 - 900 * side - 14, 0),
        1: (15 + side * 9, 0),
    }


def test_unfunded_sell_after_fok_miss_preserves_depth_for_sized_retry():
    event = book_event(1, 1, levels=((1, 100, 3), (1, 99, 2), (1, 97, 4), (-1, 101, 5)))
    orders = [
        place(1, 2, lots=3, price=100, side=-1, tif="ioc"),
        place(2, 3, lots=3, price=99, side=-1, tif="fok"),
        place(3, 4, lots=7, price=97, side=-1, tif="ioc"),
        place(4, 5, lots=6, price=97, side=-1, tif="ioc"),
    ]
    base = request([event], orders, fidelity="observed_l2", feedback_latency=6)
    req = replace(
        base, opening_balances=(*base.opening_balances, (0, 1, (9, 0, 0, 0, 0, 0, 0)))
    )
    result = run(audited(req))
    assert fills(result) == [(1, 100, 3), (4, 99, 2), (4, 97, 4)]
    assert result.nav == 20886
    assert all(
        w["reserved"] == 0
        for w in result.financial_audit_page("account.terminal_balances", 0)["rows"]
    )
