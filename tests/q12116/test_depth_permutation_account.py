"""C08–C10. Walk an independent integer book and account for each clip."""

from dataclasses import replace
from itertools import permutations

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
    run,
)
from tests.q12116.test_depth_quote_fok_residual import _assert_book, _run


def _walk(levels, requests):
    remaining = dict(levels)
    result = []
    for oid, tif, size, limit in requests:
        prices = [p for p in sorted(remaining) if p <= limit]
        if tif == "fok" and sum(remaining[p] for p in prices) < size:
            continue
        for p in prices:
            take = min(size, remaining[p])
            if take:
                result.append((oid, p, take))
                remaining[p] -= take
                size -= take
    return result


def _input(levels, requests, fee, retention="audit"):
    commands = [
        place(oid, i, lots=size, price=limit, tif=tif)
        for i, (oid, tif, size, limit) in enumerate(requests, 2)
    ]
    snapshot = book_event(1, 1, levels=tuple((-1, p, n) for p, n in levels))
    raw = request([snapshot], commands, retention=retention)
    if not fee:
        return raw
    component = OrderExecutionFee(
        currency=0, basis="quote_notional", rate="0", minimum_count=fee
    )
    orders = raw.order_bundle
    inst = replace(
        orders.instruments[0], taker_fees=(component,), maker_fees=(component,)
    )
    return replace(raw, order_bundle=replace(orders, instruments=(inst,)))


def _account(expected, fee):
    lots = sum(q for _, _, q in expected)
    return (
        len(expected),
        lots,
        20_000 + sum((100 - p) * q - fee for _, p, q in expected),
    )


def _assert_summary(out, expected, fee):
    execution = out.native.order_execution
    book = execution.liquidity
    consumed = dict(zip(book.counter_names, book.counters, strict=True))[
        "lots_consumed"
    ]
    assert (execution.original_fill_count, consumed, out.nav) == _account(expected, fee)


@pytest.mark.parametrize("priority", list(permutations((10, 11, 12))))
@pytest.mark.parametrize("near", [1, 2, 3])
@pytest.mark.parametrize("limit", [102, 103, 109])
def test_c08_no_consumption_by_failed_block(priority, near, limit):
    levels = [(98, near), (103, 2), (109, 3)]
    legs = {10: ("fok", 4, limit), 11: ("ioc", 2, 103), 12: ("fok", 3, 109)}
    requests = [(oid, *legs[oid]) for oid in priority] + [(13, "ioc", 10, 109)]
    expected = _walk(levels, requests)
    out = run(_input(levels, requests, 0))
    assert fills(out) == expected
    _assert_summary(out, expected, 0)
    with pytest.raises(AssertionError):
        _assert_summary(out, fills(out)[:-1], 0)


@pytest.mark.parametrize("first", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("fee", [1, 3])
def test_c09_minimum_fee_counts_consumed_levels(first, fee):
    levels = [(98, 2), (103, 2), (109, 2)]
    # Only a split *inside* a price level incurs an extra fee.
    for parts in ((first, 6 - first), (6,)):
        requests = [(10 + i, "ioc", q, 109) for i, q in enumerate(parts)]
        expected = _walk(levels, requests)
        out = _run(_input(levels, requests, fee))
        _assert_book(out, expected, fee)
        assert len(expected) == 3 + int(len(parts) > 1 and first % 2 == 1)
        _assert_summary(out, expected, fee)
        with pytest.raises(AssertionError):
            _assert_book(out, fills(out), fee + 1)


@pytest.mark.parametrize("retention", ["audit", "compact", "score"])
@pytest.mark.parametrize("tail", [105, 113, 140])
@pytest.mark.parametrize("tif", ["ioc", "fok"])
def test_c10_far_ask_only_moves_second_order(retention, tail, tif):
    levels = [(98, 2), (103, 2), (tail, 3)]
    requests = [(10, tif, 5, 104), (11, "ioc", 7, 140)]
    expected = _walk(levels, requests)
    out = run(_input(levels, requests, 2, retention))
    _assert_summary(out, expected, 2)
    if retention == "audit":
        assert fills(out) == expected
        assert [row for row in fills(out) if row[0] == 10] == (
            [(10, 98, 2), (10, 103, 2)] if tif == "ioc" else []
        )
    with pytest.raises(AssertionError):
        _assert_summary(out, expected, 1)
