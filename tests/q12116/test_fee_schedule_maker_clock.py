"""Fee schedule cutoffs for a resting maker without intervening fills."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution_rules import OrderExecutionFeeSchedule
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, run
from tests.q12116.test_fee_tier_working_cash import crossing, tier
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_sibling_fee_priority import ladder, passive, trade
from tests.q12116.test_spot_fee_debt_frontier import maker, wallet
from tests.q12116.test_spot_liability_frontier import replay, view
from tests.q12116.test_working_spot_transfers import transfer


def tape(
    *,
    before=3,
    changes=((7, 8, 1),),
    budget=204,
    partial=True,
    peer=False,
    pulse=None,
    prints=((9, 9, 3),),
    cash=600,
):
    raw = crossing("depth", before, before, delay=4, cash=cash)
    b = raw.order_bundle
    (old,) = b.fee_profiles
    schedules = tuple(
        OrderExecutionFeeSchedule(
            revision=i, effective_at=e, available_at=a, tiers=(tier(0, cost),)
        )
        for i, (e, a, cost) in enumerate(changes, 2)
    )
    profile = replace(old, schedules=(*old.schedules, *schedules))
    cmds = [passive(2, budget)]
    if peer:
        cmds.append(place(11, 3, price=100, lots=1, post_only=True))
    rows = [book_event(1, 1, levels=ladder())]
    if partial:
        rows.append(trade(2, 5, 2))
    if pulse is not None:
        rows.append(
            book_event(len(rows) + 1, pulse, levels=ladder(), previous=len(rows))
        )
    for economic, known, size in prints:
        rows.append(replace(trade(len(rows) + 1, known, size), economic_at=economic))
    return replace(
        raw,
        order_bundle=replace(
            b,
            fee_profiles=(profile,),
            scheduled_commands=tuple(cmds),
            liquidity_bundle=replace(b.liquidity_bundle, events=tuple(rows)),
        ),
    )


def assert_money(out, seq, cash=600, held=0):
    # All fills trade at the 100 mark, so NAV changes only by the fee.
    assert fills(out) == [(i, 100, n) for i, _, n, _ in seq]
    rows = [r for r in reports(out) if r["fill_delta_lots"]]
    assert [(r["economic_at"], r["received_at"]) for r in rows] == [
        (t, t + 4) for _, t, _, _ in seq
    ]
    count = sum(n for _, _, n, _ in seq)
    fees = [f for _, _, _, f in seq]
    native = out.native.order_execution
    assert native.report_fee_counts.tolist() == fees
    assert native.fee_volume_counts.tolist() == [100 * count]
    wallet = balances(out)
    assert wallet[0, 0] == (cash - count * 100 - sum(fees) - held, held, 0, 0, 0, 0, 0)
    assert wallet[0, 1] == (count, 0, 0, 0, 0, 0, 0)
    assert out.nav == cash - sum(fees)


@pytest.mark.parametrize("pulse,at", [(False, 7), (False, 8), (False, 9), (True, 9)])
@pytest.mark.parametrize("effective,available", [(7, 8), (8, 7), (8, 8)])
@pytest.mark.parametrize("cut", [5, 7, 8, 9])
def test_first_eligible_print_needs_no_repeated_snapshot(
    pulse, effective, available, at, cut
):
    raw = tape(
        changes=((effective, available, 1),),
        pulse=8 if pulse and at > 8 else None,
        prints=((at, at, 2),),
    )
    out = replay(raw, cut)
    # Minimum fee 3 leaves 101 of the initial 204. Once both
    # clocks reach the new schedule, one displayed lot is ahead.
    ready = at >= max(effective, available)
    expected = [(10, 5, 1, 3)] + ([(10, at, 1, 1)] if ready else [])
    assert_money(out, expected)
    assert orders(out)[0]["working"] == (0 if ready else 101)


@pytest.mark.parametrize("source", [7, 8, 9])
@pytest.mark.parametrize("size", [1, 2, 3])
@pytest.mark.parametrize("cut", [5, 7, 8, 9])
def test_late_print_cannot_consume_a_reentered_slot(source, size, cut):
    out = replay(tape(prints=((source, 9, size), (12, 12, 3))), cut)
    at = 9 if source >= 8 and size >= 2 else 12
    assert_money(out, [(10, 5, 1, 3), (10, at, 1, 1)])


@pytest.mark.parametrize("cut", [5, 7, 8, 9, 10, 13])
@pytest.mark.parametrize("size", [2, 3, 4])
@pytest.mark.parametrize("budget", [200, 201, 202])
def test_growth_loses_priority_unchanged_size_does_not(cut, size, budget):
    raw = tape(
        budget=budget, partial=False, peer=True, prints=((9, 9, size), (12, 12, 5))
    )
    out = replay(raw, cut)
    # With one external lot and the same two makers, the fee of 1
    # increases affordable size only at 201 and above. A size increase
    # moves behind 11. Split executions each incur the fee again.
    first = 11 if budget >= 201 else 10
    seq = [(first, 9, 1, 1)]
    if first == 10:
        seq.append((11, 12 if size == 2 else 9, 1, 1))
    elif size == 2:
        seq.append((10, 12, 2, 1))
    elif size == 3:
        seq.append((10, 9, 1, 1))
        if budget == 202:
            seq.append((10, 12, 1, 1))
    else:
        seq.append((10, 9, 2, 1))
    assert_money(out, seq)
    spent = sum(100 * n + cost for i, _, n, cost in seq if i == 10)
    assert orders(out)[0]["working"] == budget - spent


@pytest.mark.parametrize("cut", [5, 6, 7, 8, 9, 11, 13])
@pytest.mark.parametrize("source", [7, 8, 9, 10])
@pytest.mark.parametrize(
    "schedule,ready",
    [
        (((6, 6, 1), (7, 7, 3), (8, 8, 1)), 8),
        (((6, 10, 3), (7, 8, 1)), 8),
        (((6, 6, 1), (7, 9, 3), (8, 10, 1)), 10),
        (((6, 6, 1), (7, 11, 3), (8, 8, 1)), 6),
    ],
)
def test_intermediate_schedules_and_late_superseded_revision(
    cut, source, schedule, ready
):
    # Re-entering twice must update eligibility even if the final
    # rate equals the first reduction. An older publication cannot
    # displace a later effective revision that is already known.
    raw = tape(changes=schedule, prints=((source, 11, 3), (13, 13, 3)))
    out = replay(raw, cut)
    assert_money(out, [(10, 5, 1, 3), (10, 11 if source >= ready else 13, 1, 1)])


@pytest.mark.parametrize("cost", [1, 2, 3, 4])
@pytest.mark.parametrize("available", [7, 8, 9, 10])
@pytest.mark.parametrize("cut", [5, 7, 8, 9, 12])
def test_future_fee_cannot_change_the_first_fill_or_restore(cut, available, cost):
    raw = tape(changes=((8, available, cost),), prints=((9, 9, 2), (12, 12, 2)))
    out = replay(raw, cut)
    expected = [(10, 5, 1, 3)]
    if cost == 1:
        expected.append((10, 9 if available <= 9 else 12, 1, 1))
    assert_money(out, expected)
    assert orders(out)[0]["working"] == (0 if cost == 1 else 101)


@pytest.mark.parametrize("cost", [1, 3])
@pytest.mark.parametrize("available", [7, 8, 9, 10])
@pytest.mark.parametrize("decisions", [(4, 6, 7, 8, 9, 10, 12, 13, 14), (5, 14)])
def test_actor_pauses_do_not_refresh_a_bid_early_or_hide_an_eligible_trade(
    cost, available, decisions
):
    class Observer:
        def __init__(self):
            self.seen = []

        def on_order_event(self, context):
            self.seen.append(context.received_at)

    raw = tape(changes=((8, available, cost),), prints=((9, 9, 2), (12, 12, 2)))
    observer = Observer()
    result = run(
        replace(raw, order_bundle=replace(raw.order_bundle, decision_times=decisions)),
        observer,
    )
    assert set(decisions) <= set(observer.seen)
    seq = [(10, 5, 1, 3)]
    if cost == 1:
        seq.append((10, 9 if available <= 9 else 12, 1, 1))
    assert_money(result, seq)


@pytest.mark.parametrize("cut", [5, 7, 8, 9, 10, 12])
@pytest.mark.parametrize("at", [7, 8, 9, 10])
@pytest.mark.parametrize("cash", [204, 205, 206])
def test_reentry_checks_cash_before_consuming_the_grant(cut, at, cash):
    raw = tape(cash=cash)
    raw = replace(
        raw,
        accounts=(0, 1),
        opening_balances=(*raw.opening_balances, (1, 0, (1000, 0, 0, 0, 0, 0, 0))),
        carry_bundle=CarryBundle((transfer(71, at, "request", (0, 1, 0, 1)),)),
    )
    # A schedule change updates size. It does not post a new hold.
    if cut == 8:
        mid = _simulate(view(raw, 8))
        assert balances(mid)[0, 0] == (
            cash - 103 - int(at <= 8),
            0,
            0,
            0,
            0,
            int(at <= 8),
            0,
        )
        assert orders(mid)[0]["reservation_id"] is None
    out = replay(raw, cut)
    enough = cash - 103 - int(at <= 9) >= 101
    sent = int(at <= 9 or cash >= 205)
    assert fills(out) == [(10, 100, 1)] * (1 + int(enough))
    assert out.native.order_execution.report_fee_counts.tolist() == (
        [3, 1] if enough else [3]
    )
    assert out.native.order_execution.fee_volume_counts.tolist() == [
        100 * (1 + int(enough))
    ]
    assert balances(out)[0, 0] == (
        cash - 103 - 101 * int(enough) - sent,
        0,
        0,
        0,
        0,
        sent,
        0,
    )
    assert out.nav == cash + 1000 - 3 - int(enough)
    reasons = [r["reason"] for r in reports(out) if r["reason"]]
    assert reasons == ([] if enough else ["INSUFFICIENT_NATIVE_CURRENCY"])


@pytest.mark.parametrize("cut", [3, 7, 8, 9, 13])
@pytest.mark.parametrize("available", [7, 8, 9, 10])
@pytest.mark.parametrize("before,after", [(1, 2), (2, 1)])
@pytest.mark.parametrize("units", [201, 202])
def test_reduce_only_seller_charges_the_fee_in_base(
    cut, available, before, after, units
):
    # A lot delivers 100 units of base. With 201 available the last
    # unit pays a minimum fee of one, but cannot pay a minimum of two.
    raw = maker(units, 2, [(9, 2)], charge=before, tier=after, liability=None)
    b = raw.order_bundle
    (profile,) = b.fee_profiles
    (schedule,) = profile.schedules
    low, high = schedule.tiers
    updated = replace(
        schedule,
        revision=2,
        effective_at=8,
        available_at=available,
        tiers=(replace(high, minimum_committed_count=0),),
    )
    profile = replace(profile, schedules=(replace(schedule, tiers=(low,)), updated))
    out = replay(replace(raw, order_bundle=replace(b, fee_profiles=(profile,))), cut)
    cost = after if available <= 9 else before
    n = min(2, (units - cost) // 100)
    wallet(out, units, [(12, 101, n)], [cost], liability=None, volume=True)
