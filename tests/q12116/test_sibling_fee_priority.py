"""A change in a sibling's tier must respect existing and future print budgets."""

from dataclasses import replace

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, run

from .test_fee_tier_working_cash import crossing, restore
from .test_modeled_opportunity_eligibility import _audited


def passive(at, budget):
    cmd = place(10, at, price=100, post_only=True)
    return replace(
        cmd,
        command=replace(
            cmd.command, demand_unit="quote_fee_inclusive", demand_count=budget
        ),
    )


def trade(seq, t, lots):
    return book_event(
        seq,
        t,
        kind="trade",
        trade_id=70 + seq,
        aggressor_side=-1,
        price_ticks=100,
        lots=lots,
        previous=seq - 1,
    )


def setup(raw, events, cmds, cut):
    b = raw.order_bundle
    depth = replace(
        b.liquidity_bundle, events=tuple(e for e in events if e.available_at <= cut)
    )
    return replace(
        raw,
        as_of=cut,
        order_bundle=replace(
            b,
            liquidity_bundle=depth,
            scheduled_commands=tuple(c for c in cmds if c.available_at <= cut),
        ),
    )


def ladder():
    return ((1, 100, 1), (-1, 101, 2))


def prior_fill(cross_symbol, budget, threshold, first_size, pulse, cut, failed=False):
    raw = crossing("depth", 3, 1, threshold=threshold, delay=4)
    events = [book_event(1, 1, levels=ladder())]
    take = place(11, 3, price=101, lots=3 if failed else 1, tif="fok")
    if cross_symbol:
        b = raw.order_bundle
        other = replace(b.instruments[0], symbol=1, base=2)
        raw = replace(
            raw,
            currencies=(*raw.currencies, raw.currencies[-1]),
            fx=(*raw.fx, raw.fx[-1]),
            order_bundle=replace(b, instruments=(*b.instruments, other)),
        )
        events.append(
            replace(
                book_event(51, 1, levels=ladder()),
                symbol=1,
                source_id=72,
                source_sequence=1,
                sequence=1,
            )
        )
        take = replace(take, command=replace(take.command, symbol=1))
    if pulse:
        events.append(book_event(2, 5, levels=ladder(), previous=1))
    events.append(trade(2 + int(pulse), 7, first_size))
    return setup(raw, events, [passive(2, budget), take], cut)


@pytest.mark.parametrize("cross_symbol", [False, True])
@pytest.mark.parametrize("first_size", [2, 3, 6])
@pytest.mark.parametrize("threshold", [100, 101, 102])
@pytest.mark.parametrize("budget", [201, 202])
def test_committed_volume_before_print_is_independent_of_duplicate_snapshot(
    cross_symbol, first_size, threshold, budget
):
    # External queue has one lot. The 101-count taker trade is in
    # the same fee scope even if it was executed on another symbol.
    eligible = 101 >= threshold
    lots = min(first_size - 1, 2 if eligible else 1)
    cost = 100 * lots + (1 if eligible else 3)
    held = 101 if budget - cost >= 101 else 0
    for pulse in (False, True):

        def tape(cut):
            return prior_fill(cross_symbol, budget, threshold, first_size, pulse, cut)

        full = tape(15)
        results = [run(full)]
        if first_size == 3 and threshold == 101 and not pulse:
            results.append(restore(_audited(tape(4), 4), _audited(full, 15)))
        for out in results:
            assert fills(out) == [(11, 101, 1), (10, 100, lots)]
            assert balances(out)[0, 0][:2] == (1000 - 104 - cost - held, held)
            assert balances(out)[0, 1][:2] == (lots + int(not cross_symbol), 0)
            if cross_symbol:
                assert balances(out)[0, 2][:2] == (1, 0)
            assert out.native.order_execution.report_fee_counts.tolist() == [
                3,
                cost - 100 * lots,
            ]
            assert out.native.order_execution.fee_volume_counts.tolist() == [
                101 + 100 * lots
            ]
            assert out.nav == 996 - (cost - 100 * lots)


@pytest.mark.parametrize("cross_symbol", [False, True])
def test_failed_sibling_fok_does_not_move_a_maker(cross_symbol):
    out = run(prior_fill(cross_symbol, 202, 100, 4, False, 15, True))
    assert fills(out) == [(10, 100, 1)]
    assert balances(out)[0, 0][:2] == (897, 0)
    assert out.native.order_execution.fee_volume_counts.tolist() == [100]


def concurrent(second, pulse, cut, *, next_at=10, cancel=False):
    raw = crossing("depth", 3, 1, threshold=100, delay=4)
    cmds = [
        place(11, 2, price=100, lots=1, post_only=True),
        passive(3, 202),
        place(12, 4, price=100, lots=1, post_only=True),
    ]
    if cancel:
        cmds.append(place(13, 8, action="cancel", order_id=10))
    events = [book_event(1, 1, levels=ladder()), trade(2, 6, 8)]
    if pulse:
        events.append(book_event(3, 7, levels=ladder(), previous=2))
    events.append(trade(3 + int(pulse), next_at, second))
    return setup(raw, events, cmds, cut)


@pytest.mark.parametrize("second", [1, 2, 4])
@pytest.mark.parametrize("pulse", [False, True])
@pytest.mark.parametrize("cancel", [False, True])
def test_newly_affordable_remainder_rejoins_after_existing_grants(
    second, pulse, cancel
):
    def tape(cut):
        return concurrent(second, pulse, cut, cancel=cancel)

    prior = [(11, 100, 1), (10, 100, 1), (12, 100, 1)]
    expected = prior + ([(10, 100, 1)] if second > 1 and not cancel else [])
    prefix = tape(6)
    observed = run(prefix)
    assert fills(observed) == prior
    assert balances(observed)[0, 0][:2] == (594, 101)
    full = tape(20)
    for out in (run(full), restore(_audited(prefix, 6), _audited(full, 20))):
        assert fills(out) == expected
        assert [r["economic_at"] for r in reports(out) if r["report_kind"] == 3] == [
            6,
            6,
            6,
        ] + [10] * (len(expected) - 3)
        remaining = int(not cancel and second == 1)
        assert balances(out)[0, 0][:2] == (695 if cancel else 594, 101 * remaining)
        assert sum(r["working"] for r in orders(out)) == 101 * remaining
        assert out.nav == 1000 - 2 - len(expected)


def test_second_print_already_qualified_cannot_use_new_queue_slot():
    out = run(concurrent(6, False, 20, next_at=6))
    assert fills(out) == [(11, 100, 1), (10, 100, 1), (12, 100, 1)]
    assert balances(out)[0, 0][:2] == (594, 101)


@pytest.mark.parametrize("failed", [False, True])
@pytest.mark.parametrize("budget", [200, 201, 202])
@pytest.mark.parametrize("threshold", [100, 102])
def test_growth_alone_moves_the_maker_behind_a_resting_peer(failed, budget, threshold):
    raw = crossing("depth", 3, 1, threshold=threshold, delay=4)
    events = [book_event(1, 1, levels=ladder()), trade(2, 7, 2)]
    cmds = [
        passive(2, budget),
        place(12, 3, lots=1, price=100, post_only=True),
        place(11, 4, lots=3 if failed else 1, price=101, tif="fok"),
    ]
    cost = 0 if failed else 104
    tier = not failed and threshold <= 101
    grows = tier and budget >= 201
    fee = 1 if tier else 3
    prefix = setup(raw, events, cmds, 5)
    full = setup(raw, events, cmds, 15)
    for out in (run(full), restore(_audited(prefix, 5), _audited(full, 15))):
        assert fills(out) == ([] if failed else [(11, 101, 1)]) + [
            (12 if grows else 10, 100, 1)
        ]
        available, reserved = balances(out)[0, 0][:2]
        assert available + reserved == 1000 - cost - 100 - fee
        assert out.native.order_execution.fee_volume_counts.tolist() == [
            100 if failed else 201
        ]
