"""A failed FOK must preserve prior consumption, even across a book refresh."""

from dataclasses import replace

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request

from .test_order_depth_cash_path import charged
from .test_spot_liability_frontier import replay


def scenario(side, displayed, kind, fee):
    initial = ((-side, 100, 3), (-side, 100 + side, 2), (-side, 100 + 2 * side, 3))
    best = (-side, 100, displayed - 3 if kind == "delta" else displayed)
    update = (best, *initial[1:]) if kind == "snapshot" else (best,)
    raw = request(
        [
            book_event(1, 1, levels=initial),
            book_event(2, 3, kind=kind, levels=update, previous=1),
        ],
        [
            place(10, 2, side=side, tif="ioc", price=100, lots=2),
            place(11, 4, side=side, tif="fok", price=100 + side, lots=3),
            place(12, 5, side=side, tif="ioc", price=100 + 2 * side, lots=2),
        ],
        feedback_latency=4,
        fidelity="observed_l2",
    )
    opening = (*raw.opening_balances, (0, 1, (12, 0, 0, 0, 0, 0, 0)))
    return charged(replace(raw, opening_balances=opening), fee)


def check(out, side, displayed, fee):
    # In price order. Two lots have been taken from the original three.
    # The updated best level therefore has 0, 1 or 2 lots left.
    a, b, c = 100, 100 + side, 100 + 2 * side
    second = {
        2: [(12, b, 2)],
        3: [(11, a, 1), (11, b, 2), (12, c, 2)],
        4: [(11, a, 2), (11, b, 1), (12, b, 1), (12, c, 1)],
    }
    expected = [(10, a, 2), *second[displayed]]
    assert fills(out) == expected
    times = {10: 2, 11: 4, 12: 5}
    rows = reports(out)
    assert [
        (r["order_id"], r["side"], r["economic_at"], r["received_at"])
        for r in rows
        if r["fill_delta_lots"]
    ] == [(i, side, times[i], times[i] + 4) for i, _, _ in expected]
    assert [(r["order_id"], r["reason"]) for r in rows if r["reason"]] == (
        [(11, "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY")] if displayed == 2 else []
    )
    assert [
        (r["order_id"], r["working"], r["terminal_remainder"]) for r in orders(out)
    ] == [(10, 0, 0), (11, 0, 3 if displayed == 2 else 0), (12, 0, 0)]
    owner = out.native.order_execution
    assert owner.report_fee_counts.tolist() == [fee] * len(expected)
    book = owner.liquidity
    tail = {2: 0, 3: 2, 4: 1}[displayed]
    levels = sorted(
        tuple(map(int, row[:4])) for row in book.level_values.reshape(-1, 5)
    )
    assert levels == sorted(
        [(a, displayed, displayed, 0), (b, 2, 2, 0), (c, 3, tail, 3 - tail)]
    )
    qty = sum(n for _, _, n in expected)
    assert (
        dict(zip(book.counter_names, book.counters, strict=True))["lots_consumed"]
        == qty
    )
    cash = 20000 - side * sum(p * n for _, p, n in expected) - fee * len(expected)
    base = 12 + side * qty
    assert balances(out) == {
        (0, 0): (cash, 0, 0, 0, 0, 0, 0),
        (0, 1): (base, 0, 0, 0, 0, 0, 0),
    }
    assert out.nav == cash + 100 * base


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("displayed", [2, 3, 4])
@pytest.mark.parametrize("kind", ["absolute", "delta", "snapshot"])
@pytest.mark.parametrize("fee", [1, 2])
@pytest.mark.parametrize("cut", [2, 3, 4])
def test_fok_after_depletion_and_refresh(side, displayed, kind, fee, cut):
    check(replay(scenario(side, displayed, kind, fee), cut), side, displayed, fee)


@pytest.mark.parametrize("side", [1, -1])
def test_equal_nav_cannot_hide_different_fee_and_depth(side):
    first, other = [replay(scenario(side, n, "absolute", 2), 4) for n in (3, 4)]
    assert balances(first) == balances(other)
    assert first.nav == other.nav == 21186
    check(first, side, 3, 2)
    check(other, side, 4, 2)
    with pytest.raises(AssertionError):
        check(other, side, 3, 2)
