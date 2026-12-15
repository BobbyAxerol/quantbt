"""Independent price, time and cash oracles for native and received references."""

from dataclasses import replace

import pytest
from quantbt.core.order_algorithms import AlgorithmBbo, AlgorithmChase, AlgorithmSlicing
from tests.algorithms_q12110.test_q12110_public import (
    book,
    commands,
    orders,
    reference,
    reports,
    request,
    rows,
    run,
    task,
    template,
)
from tests.liquidity_q12109.test_public_depth import book_event, fills

from .test_depth_definition_epoch import _audited
from .test_native_maintenance_price_grid import _simulate
from .test_order_depth_cash_path import charged
from .test_order_funding_collisions import restart


def references(out):
    owner = out.native.order_execution.algorithms
    return [
        (r["at"], r["price_ticks"], r["source_known_at"], r["quote_age_ns"])
        for kind, r in zip(
            owner.trace_kinds, rows(owner, "trace_values", "trace_valid"), strict=True
        )
        if kind == "reference"
    ]


def policy(name, ref):
    if name == "bbo":
        return AlgorithmBbo(reference=ref)
    if name == "slice":
        return AlgorithmSlicing(
            reference=ref,
            child_count=1,
            minimum_child_count=1,
            cadence_ns=5,
            twap=False,
        )
    return AlgorithmChase(
        reference=ref, cadence_ns=5, max_attempts=3, max_distance_ticks=10
    )


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("name", ["bbo", "chase", "slice"])
@pytest.mark.parametrize(
    "locus,resolve",
    [
        ("client", "decision"),
        ("native", "decision"),
        ("client", "refresh"),
        ("native", "refresh"),
        ("native", "arrival"),
    ],
)
@pytest.mark.parametrize("observed", [3, 4, 5, 6])
def test_reference_at_its_own_resolution_clock(side, name, locus, resolve, observed):
    # Resolve at 7. A decision-fixed limit can outlive its reference.
    start, submit, latency = {
        "decision": (7, 9, 0),
        "refresh": (2, 7, 0),
        "arrival": (2, 2, 5),
    }[resolve]
    ref = reference(maximum_age_ns=3, resolve=resolve)
    spec = task(
        policy(name, ref),
        locus=locus,
        starts_at=start,
        submit_at=submit,
        place=template(side=side, demand_count=1),
        deadline_at=14,
    )
    delayed = replace(book(1, 6), economic_at=observed)
    raw = request(spec, books=(delayed,), base=2, submit_latency=latency)
    out = run(charged(raw, 1))
    fresh = 7 - observed <= 3
    price = 100 if side == 1 else 99
    assert fills(out) == ([(100, price, 1)] if fresh else [])
    assert references(out) == ([(7, price, 6, 7 - observed)] if fresh else [])
    if not fresh:
        assert not commands(out)
        assert out.native.order_execution.algorithms.reasons == [
            "REFERENCE_STALE_OR_UNAVAILABLE"
        ]
    assert out.native.order_execution.liquidity.counters[3] == int(fresh)


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("rank", [1, 2])
@pytest.mark.parametrize("locus", ["client", "native"])
@pytest.mark.parametrize("received", [6, 8])
@pytest.mark.parametrize("observed", [3, 4, 5])
def test_price_rank_keeps_its_clock_when_only_the_tail_updates(
    side, rank, locus, received, observed
):
    first = replace(
        book(1, 5, bids=((99, 3), (98, 3)), asks=((100, 3), (101, 3))),
        economic_at=observed,
    )
    update = book_event(
        2,
        6,
        previous=1,
        kind="absolute",
        levels=((-1, 101, 4), (1, 98, 4)),
        received=received,
    )
    spec = task(
        AlgorithmBbo(reference=reference(level=rank, maximum_age_ns=3)),
        locus=locus,
        starts_at=7,
        submit_at=7,
        place=template(side=side, demand_count=1),
    )
    out = run(request(spec, books=(first, update), base=2))
    renewed = rank == 2 and (locus == "native" or received <= 7)
    age = 7 - (6 if renewed else observed)
    best = 100 if side == 1 else 99
    assert fills(out) == ([(100, best, 1)] if age <= 3 else [])
    assert references(out) == (
        [(7, best + side * (rank - 1), 6 if renewed else 5, age)] if age <= 3 else []
    )


def chasing(observed, locus, received, cross):
    chase = policy("chase", reference(same_side=True, maximum_age_ns=3))
    spec = task(chase, locus=locus, place=template(post_only=True), deadline_at=11)

    def trade(i, at, px, qty):
        return book_event(
            i,
            at,
            kind="trade",
            trade_id=i,
            previous=i - 1,
            aggressor_side=-1,
            price_ticks=px,
            lots=qty,
        )

    events = (
        book(1, 1, bids=((99, 1),), asks=((102, 5),)),
        trade(2, 3, 99, 2),
        replace(
            book(3, 6, bids=((100, 1),), asks=((102, 5),), received_at=received),
            economic_at=observed,
        ),
        trade(4, 8, 99, 1),
        book(
            5, 9, bids=((98 if cross else 100, 1),), asks=((100 if cross else 102, 5),)
        ),
        trade(6, 10, 99 if cross else 100, 1 if cross else 2),
    )
    return charged(request(spec, books=events, amend_latency=2, cancel_latency=2), 1)


@pytest.mark.parametrize("cut", [3, 6, 7, 8, 9, 10, 12])
@pytest.mark.parametrize("observed", [3, 4, 5])
@pytest.mark.parametrize(
    "locus,received,cross",
    [
        ("client", 6, False),
        ("client", 6, True),
        ("client", 8, True),
        ("native", 6, False),
        ("native", 8, False),
    ],
)
def test_chase_partial_cancel_or_amend_at_reference_expiry(
    cut, observed, locus, received, cross
):
    raw = chasing(observed, locus, received, cross)
    full = _audited(raw, 15)
    warm = _simulate(full)
    cold = restart(_audited(raw, cut), full)
    client = locus == "client"
    amend = 7 - observed <= 3 and (not client or received <= 7)
    # The first print consumes one external lot before one own lot.
    # Client cancellation/amendment reaches the book at 9. At 8 the old
    # price still has priority. Native action is already effective at 7.
    expected = [(100, 99, 1)]
    if client:
        expected.append((100, 99, 1))
    if amend:
        expected.append((100, 99 if cross else 100, 1))
    assert fills(cold) == fills(warm) == expected
    assert commands(cold) == commands(warm)
    assert reports(cold) == reports(warm)
    assert [r["command_kind"] for r in commands(warm)] == (
        [0, 2, 1] if amend else [0, 1]
    )
    assert [r["reason"] for r in reports(warm) if r["reason"]] == (
        ["POST_ONLY_WOULD_TAKE"] if amend and cross else []
    )
    refs = [(2, 99, 1, 1)]
    if amend:
        refs.append((7, 100, 6, 7 - observed))
    assert references(warm) == references(cold) == refs
    for out in (cold, warm):
        (order,) = orders(out)
        assert (order["price_ticks"], order["revision_id"]) == (
            (100, 3) if amend and not cross else (99, 1)
        )
        assert order["working"] == 0
        owner = out.native.order_execution.algorithms
        assert owner.reasons == [
            "DEADLINE_INCOMPLETE" if amend else "REFERENCE_STALE_OR_UNAVAILABLE"
        ]
        assert list(out.native.order_execution.report_fee_counts) == [1] * len(expected)
        assert cash(out) == [
            (20000 - sum(px + 1 for _, px, _ in expected), 0),
            (len(expected), 0),
        ]
    for name in ("terminal_balances", "cash_postings", "fees"):
        assert (
            cold.financial_audit_page("account." + name, 0)["rows"]
            == warm.financial_audit_page("account." + name, 0)["rows"]
        )


def cash(out):
    return [
        (r["available"], r["reserved"])
        for r in out.financial_audit_page("account.terminal_balances", 0)["rows"]
    ]


@pytest.mark.parametrize("at", [3, 6, 7, 8, 9, 10, 11, 12, 13])
@pytest.mark.parametrize("observed", [3, 4])
@pytest.mark.parametrize("cross", [True, False])
def test_hold_while_partial_chase_change_in_flight(at, observed, cross):
    out = _simulate(_audited(chasing(observed, "client", 6, cross), at))
    amend = observed == 4
    prices = [99]
    if at >= 8:
        prices.append(99)
    if amend and at >= 10:
        prices.append(99 if cross else 100)
    working = at < (13 if amend else 9)
    limit = 100 if amend and not cross and at >= 9 else 99
    reserve = (5 - len(prices)) * (limit + 1) if working else 0
    assert cash(out) == [
        (20000 - sum(px + 1 for px in prices) - reserve, reserve),
        (len(prices), 0),
    ]
