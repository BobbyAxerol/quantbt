"""Two spot books share cash, never a reconnect cursor or a receipt clock."""

from dataclasses import replace

import pytest

from tests.algorithms_q12110.test_q12110_public import (
    AlgorithmBbo,
    balances,
    reference,
    reports,
    request as algorithm,
    task,
    template,
)
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
    run,
)
from .test_algorithm_depth_age import references
from .test_order_depth_cash_path import charged
from .test_spot_liability_frontier import replay

LATE = ("snapshot", "reset", "absolute", "delta", "trade", "gap", "market_halt")


def recovery(kind, receipt=9, *, side=1, reset_at=6):
    extra = {}
    if kind in ("snapshot", "reset", "absolute", "delta"):
        extra["levels"] = ((-side, 100 + 2 * side, 2),)
    if kind == "trade":
        extra.update(trade_id=101, aggressor_side=side, price_ticks=100 + side, lots=1)
    return (
        book_event(1, 1, levels=((-side, 100 + side, 2),)),
        book_event(
            2,
            3,
            kind="snapshot" if kind == "reset" else kind,
            previous=None if kind == "reset" else 1,
            epoch=2 if kind == "reset" else 1,
            reset=kind == "reset",
            received=receipt,
            **extra,
        ),
        book_event(
            3, 5, epoch=3, reset=True, levels=((-side, 100, 3),), received=reset_at
        ),
    )


def algo_tape(kind, *, side=1, locus="client", receipt=9, age=5, reset_at=6):
    spec = task(
        AlgorithmBbo(reference=reference(maximum_age_ns=age, resolve="refresh")),
        locus=locus,
        starts_at=2,
        submit_at=10,
        deadline_at=17,
        place=template(side=side, demand_count=1),
    )
    return charged(
        algorithm(
            spec,
            books=recovery(kind, receipt, side=side, reset_at=reset_at),
            base=1,
            feedback_latency=2,
        ),
        1,
    )


@pytest.mark.parametrize("kind", LATE)
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("locus", ["client", "native"])
@pytest.mark.parametrize("receipt", [6, 9, 10, 11])
def test_reconnect_uses_reset_even_if_old_receipt_collides_with_decision(
    kind, side, locus, receipt
):
    out = run(algo_tape(kind, side=side, locus=locus, receipt=receipt))
    assert references(out) == [(10, 100, 5, 5)]
    assert fills(out) == [(100, 100, 1)]
    assert balances(out).get((0, 1), (0,))[0] == 1 + side
    assert balances(out)[0, 0][:2] == (20000 - side * 100 - 1, 0)
    assert out.nav == 20099


@pytest.mark.parametrize("kind", LATE)
@pytest.mark.parametrize("age,reset_at", [(4, 6), (5, 11)])
def test_old_receipt_cannot_refresh_or_publish_a_reset_early(kind, age, reset_at):
    out = run(algo_tape(kind, age=age, reset_at=reset_at))
    # At 10 even the newest pre-reset price (at 3) is stale.
    assert references(out) == []
    assert fills(out) == []
    assert out.nav == 20100


@pytest.mark.parametrize("kind", ["gap", "reset", "trade", "delta"])
@pytest.mark.parametrize("cut", [2, 3, 5, 6, 8, 9, 10, 11, 12])
def test_resume_around_both_receipts_and_delayed_fill_report(kind, cut):
    out = replay(algo_tape(kind), cut)
    assert references(out) == [(10, 100, 5, 5)]
    assert fills(out) == [(100, 100, 1)]
    assert list(out.native.order_execution.report_fee_counts) == [1]
    assert out.nav == 20099


def two_books(events, commands, **kwargs):
    raw = charged(request((events[0],), [], **kwargs), 1)
    b = raw.order_bundle
    return replace(
        raw,
        currencies=(*raw.currencies, raw.currencies[1]),
        fx=(*raw.fx, raw.fx[1]),
        order_bundle=replace(
            b,
            scheduled_commands=tuple(commands),
            liquidity_bundle=replace(b.liquidity_bundle, events=events),
            instruments=(*b.instruments, replace(b.instruments[0], symbol=1, base=2)),
        ),
    )


def on_symbol(event, symbol):
    return replace(
        event,
        symbol=symbol,
        source_id=71 + symbol,
        event_id=event.event_id + 50 * symbol,
    )


class Watch:
    def __init__(self):
        self.snapshots = {}

    def on_order_event(self, context):
        o = context.observations
        self.snapshots[context.received_at] = {
            int(key[0]): (tuple(key[1:]), tuple(value), bool(valid))
            for key, value, valid in zip(
                o.known_liquidity_keys.reshape(-1, 3),
                o.known_liquidity_values.reshape(-1, 3),
                o.known_liquidity_valid,
                strict=True,
            )
        }


def pair(kind, live):
    peer = (
        book_event(1, 1, levels=((-1, 101, 2),)),
        book_event(2, 3, kind="gap", previous=1, received=7),
    )
    return tuple(
        on_symbol(row, s)
        for s in [0, 1]
        for row in (recovery(kind) if live == s else peer)
    )


@pytest.mark.parametrize("kind", LATE)
@pytest.mark.parametrize("live", [0, 1])
def test_receipt_frontiers_are_symbol_local(kind, live):
    watch = Watch()
    run(
        two_books(pair(kind, live), [], decisions=(4, 5, 6, 7, 8, 9, 10)),
        watch,
    )
    for at in (4, 5, 6, 7, 8, 9, 10):
        rows = watch.snapshots[at]
        assert rows[live] == (
            ((3, 3), (100, 3, 5), True) if at >= 6 else ((1, 1), (101, 2, 1), True)
        )
        assert rows[1 - live][1:] == ((101, 2, 1), at < 7)


def buy(i, at, symbol, *, tif="ioc", price=100):
    row = place(i, at, lots=1, price=price, tif=tif)
    return replace(row, command=replace(row.command, symbol=symbol))


@pytest.mark.parametrize("delay", [0, 1])
@pytest.mark.parametrize("live", [0, 1])
@pytest.mark.parametrize("first", [0, 1])
@pytest.mark.parametrize("cut", [3, 5, 6, 7, 9, 10, 12])
def test_only_recovered_symbol_spends_the_last_fee_inclusive_lot(
    live, first, cut, delay
):
    cmds = [buy(10, 10, first), buy(11, 10 + delay, 1 - first)]
    raw = two_books(pair("gap", live), cmds, balances=101, feedback_latency=2)
    out = replay(raw, cut)
    # Simultaneous admission holds cash before either IOC expires. A
    # second arrival a tick later may use the released hold, never both.
    spent = first == live or delay == 1
    assert fills(out) == ([(10 + int(first != live), 100, 1)] if spent else [])
    assert balances(out)[0, 0][:2] == (0 if spent else 101, 0)
    assert balances(out).get((0, live + 1), (0, 0))[:2] == (int(spent), 0)
    assert balances(out).get((0, 2 - live), (0, 0))[:2] == (0, 0)
    assert list(out.native.order_execution.report_fee_counts) == ([1] if spent else [])
    assert out.nav == 101 - int(spent)
    reasons = [r["reason"] for r in reports(out)]
    assert reasons.count("INSUFFICIENT_NATIVE_CURRENCY") == int(
        first == live or not delay
    )
    assert reasons.count("NO_ELIGIBLE_IMMEDIATE_LIQUIDITY") == int(first != live)


@pytest.mark.parametrize("kind", LATE)
def test_new_gap_stays_invalid_until_next_explicit_reset(kind):
    events = (
        *recovery(kind),
        book_event(4, 7, kind="gap", previous=3, epoch=3),
        book_event(5, 8, previous=4, epoch=3, levels=((-1, 100, 7),)),
        book_event(6, 11, reset=True, epoch=4, levels=((-1, 99, 1),)),
    )
    watch = Watch()
    run(request(events, [], decisions=(6, 8, 9, 10, 12)), watch)
    assert [watch.snapshots[at][0][-1] for at in (6, 8, 9, 10, 12)] == [
        True,
        False,
        False,
        False,
        True,
    ]
    out = run(request(events, [buy(10, 10, 0), buy(11, 12, 0)]))
    assert fills(out) == [(11, 99, 1)]


@pytest.mark.parametrize("receipt", [8, 9, 10])
def test_missing_predecessor_in_current_epoch_cannot_be_healed_by_a_late_patch(receipt):
    events = (
        *recovery("gap", receipt=4),
        book_event(
            4,
            6,
            kind="absolute",
            previous=3,
            epoch=3,
            received=receipt,
            levels=((-1, 100, 4),),
        ),
        book_event(5, 7, kind="delta", previous=4, epoch=3, levels=((-1, 100, 1),)),
    )
    watch = Watch()
    run(request(events, [], decisions=(11,)), watch)
    assert not watch.snapshots[11][0][-1]
    out = run(request(events, [place(10, 11, lots=5, price=100, tif="fok")]))
    assert fills(out) == [(10, 100, 5)]


@pytest.mark.parametrize("kind", ["gap", "snapshot", "absolute"])
def test_exchange_rejects_new_source_regression_after_recovery(kind):
    levels = () if kind == "gap" else ((-1, 100, 9),)
    events = (
        *recovery("gap", receipt=4),
        book_event(4, 7, epoch=1, kind=kind, levels=levels),
    )
    watch = Watch()
    run(request(events, [], decisions=(8,)), watch)
    assert not watch.snapshots[8][0][-1]
    out = run(request(events, [buy(10, 10, 0)]))
    assert fills(out) == []


@pytest.mark.parametrize("late", [8, 10, 12])
@pytest.mark.parametrize("retry", [False, True])
def test_retry_does_not_refill_consumed_depth_or_change_client_display(late, retry):
    events = recovery("gap", receipt=late)
    if retry:
        events = (
            *events,
            replace(
                events[-1],
                event_id=4,
                source_sequence=4,
                economic_at=7,
                available_at=7,
                received_at=9,
            ),
        )
    out = run(
        request(
            events,
            [
                place(10, 7, lots=2, price=100, tif="ioc"),
                place(11, 11, lots=2, price=100, tif="ioc"),
            ],
        )
    )
    assert fills(out) == [(10, 100, 2), (11, 100, 1)]
    watch = Watch()
    run(request(events, [], decisions=(13,)), watch)
    assert watch.snapshots[13][0] == ((3, 3), (100, 3, 5), True)


def with_events(raw, events):
    b = raw.order_bundle
    return replace(
        raw,
        order_bundle=replace(
            b, liquidity_bundle=replace(b.liquidity_bundle, events=tuple(events))
        ),
    )


@pytest.mark.parametrize("which", ["old", "reset"])
@pytest.mark.parametrize("retry_at", [8, 10, 13])
@pytest.mark.parametrize("cut", [6, 7, 8, 9, 12])
def test_exchange_duplicate_never_reschedules_the_original_receipt(
    which, retry_at, cut
):
    # The second transport envelope has a new ID but repeats a committed
    # exchange identity. It cannot make the reset visible before t12.
    old = which == "old"
    raw = algo_tape("gap", receipt=9 if old else 4, reset_at=6 if old else 12)
    events = raw.order_bundle.liquidity_bundle.events
    retry = replace(
        events[1 if old else 2],
        event_id=4,
        source_sequence=4,
        economic_at=7,
        available_at=7,
        received_at=retry_at,
    )
    out = replay(with_events(raw, (*events, retry)), cut)
    assert references(out) == ([(10, 100, 5, 5)] if old else [])
    assert fills(out) == ([(100, 100, 1)] if old else [])
    assert out.nav == 20100 - int(old)


@pytest.mark.parametrize("after", [False, True])
@pytest.mark.parametrize("cut", [5, 6, 8, 9, 10])
@pytest.mark.parametrize("reverse_ids", [False, True])
def test_tied_source_reset_uses_dispatch_order_even_when_feedback_is_reversed(
    after, cut, reverse_ids
):
    raw = algo_tape("gap", receipt=4 if after else 9)
    events = list(raw.order_bundle.liquidity_bundle.events)
    if after:
        events.append(book_event(4, 5, kind="gap", epoch=1, received=9))
    else:
        events[1] = replace(events[1], economic_at=5, available_at=5)
    if reverse_ids:
        events = [replace(e, event_id=60 - e.event_id) for e in events]
    out = replay(with_events(raw, events), cut)
    assert references(out) == ([] if after else [(10, 100, 5, 5)])
    assert fills(out) == ([] if after else [(100, 100, 1)])
    assert out.nav == 20099 + int(after)


@pytest.mark.parametrize("retry_seq", [2, 3])
@pytest.mark.parametrize("cut", [3, 4, 5, 7])
def test_repeated_print_is_not_a_repeated_source_sequence(retry_seq, cut):
    # Same trade under a NEW sequence must advance the predecessor chain.
    # It cannot consume another unit of external or account liquidity.
    print_row = book_event(
        2,
        3,
        kind="trade",
        trade_id=93,
        aggressor_side=1,
        price_ticks=101,
        lots=1,
        previous=1,
    )
    events = (
        book_event(1, 1, levels=((-1, 101, 3),)),
        print_row,
        replace(
            print_row,
            event_id=3,
            source_sequence=3,
            sequence=retry_seq,
            previous_sequence=retry_seq - 1,
            economic_at=4,
            available_at=4,
            received_at=4,
        ),
        replace(
            book_event(
                4, 5, kind="absolute", levels=((-1, 100, 1),), previous=retry_seq
            ),
            sequence=retry_seq + 1,
        ),
    )
    out = replay(request(events, [buy(10, 7, 0)]), cut)
    assert fills(out) == [(10, 100, 1)]
    assert out.nav == 20000
    watch = Watch()
    run(request(events, [], decisions=(6,)), watch)
    assert watch.snapshots[6][0][0] == (1, retry_seq + 1)
    assert watch.snapshots[6][0][-1]


@pytest.mark.parametrize("live", [0, 1])
@pytest.mark.parametrize("cut", [2, 3, 5, 6, 7, 9, 10, 11, 12, 14])
def test_gap_and_peer_recovery_cannot_release_a_resting_bid(live, cut):
    # At t2 reserve 99 + 1 for the soon disconnected symbol. A peer IOC
    # at t10 needs 101. Only the cancel at t11 makes the t12 retry affordable.
    hold = buy(10, 2, 1 - live, tif="gtc", price=99)
    cancel = place(12, 11, action="cancel", order_id=10)
    cmds = [hold, buy(11, 10, live), cancel, buy(13, 12, live)]
    raw = two_books(pair("gap", live), cmds, balances=200, feedback_latency=2)
    out = replay(raw, cut)
    assert fills(out) == [(13, 100, 1)]
    assert balances(out)[0, 0][:2] == (99, 0)
    assert balances(out)[0, live + 1][:2] == (1, 0)
    assert out.nav == 199
    assert [r["reason"] for r in reports(out)].count(
        "INSUFFICIENT_NATIVE_CURRENCY"
    ) == 1


@pytest.mark.parametrize("bad", ["predecessor", "stale", "same_epoch"])
@pytest.mark.parametrize("cut", [5, 7, 8, 9, 10, 11, 12])
def test_failed_reset_does_not_become_a_recovery_cursor_on_restore(bad, cut):
    events = list(recovery("gap"))
    if bad == "predecessor":
        events[2] = replace(events[2], previous_sequence=2)
    elif bad == "same_epoch":
        events[2] = replace(events[2], epoch=1)
    else:
        # Client has already received the next gap before seeing this reset.
        events[2] = replace(events[2], received_at=8)
        events.append(book_event(4, 7, kind="gap", epoch=3, previous=3))
    events.append(book_event(5, 11, reset=True, epoch=4, levels=((-1, 99, 2),)))
    raw = request(events, [buy(10, 10, 0), buy(11, 12, 0)])
    out = replay(raw, cut)
    assert fills(out) == [(11, 99, 1)]
    assert out.nav == 20001
    watch = Watch()
    run(request(events, [], decisions=(10, 12)), watch)
    assert not watch.snapshots[10][0][-1]
    assert watch.snapshots[12][0] == ((4, 5), (99, 2, 11), True)
