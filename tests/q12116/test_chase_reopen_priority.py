"""Post-only chase on both sides of a resetting spot book."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_algorithms import AlgorithmChase
from quantbt.core.order_business import (
    OrderBusinessResponse as Response,
)
from quantbt.core.order_business import (
    OrderBusinessResponsePlan as Plan,
)
from tests.algorithms_q12110.test_q12110_public import (
    balances,
    orders,
    reference,
    reports,
    request,
    task,
    template,
)
from tests.liquidity_q12109.test_public_depth import book_event, fills, place
from tests.q12116.test_algorithm_depth_age import references
from tests.q12116.test_algorithm_feedback_budget import actions, counts, replay
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_physical_action_durable_receipts import _advance


def snap(i, at, s, levels, *, epoch=1, reset=False, received=None, cross=False):
    return book_event(
        i,
        at,
        epoch=epoch,
        reset=reset,
        received=received,
        levels=tuple((s, 100 + s * k, n) for k, n in levels)
        + ((-s, 100 if cross else 100 + s * 3, 5),),
    )


def trade(i, at, s, k, n, *, epoch=2):
    return replace(
        book_event(
            i,
            at,
            epoch=epoch,
            kind="trade",
            trade_id=i,
            previous=i - 1,
            aggressor_side=-s,
            price_ticks=100 + s * k,
            lots=n,
        ),
        economic_at=at,
    )


def session(
    s,
    events,
    cmds=(),
    *,
    latency=2,
    cancel_latency=2,
    deadline=12,
    ack=None,
    mode="incremental",
):
    spec = task(
        AlgorithmChase(
            reference=reference(same_side=True),
            cadence_ns=5,
            max_attempts=4,
            max_distance_ticks=10,
        ),
        locus="client",
        place=template(side=s, post_only=True),
        deadline_at=deadline,
    )
    raw = charged(
        request(
            spec,
            books=tuple(events),
            commands=tuple(cmds),
            base=10,
            amend_latency=latency,
            cancel_latency=cancel_latency,
        ),
        1,
    )
    b = raw.order_bundle
    plan = None
    if ack is not None:
        response = Response(
            event_id=600,
            source_id=600,
            source_sequence=1,
            economic_at=7,
            effective_at=9,
            available_at=9,
            received_at=ack,
            command_id=1001,
            order_id=100,
            revision_id=3,
            outcome="amend_accepted",
        )
        plan = Plan(responses=(response,))
    return replace(
        raw,
        order_bundle=replace(
            b, profile=replace(b.profile, report_mode=mode), business_response_plan=plan
        ),
    )


def opening(s):
    return (snap(1, 1, s, [(-1, 1)]), trade(2, 3, s, -1, 2, epoch=1))


def peer(s, at=4, k=-1):
    return place(20, at, lots=2, side=s, price=100 + s * k, post_only=True)


def retry(event):
    # A second transport replays the same economic print from epoch 1.
    return replace(
        event,
        event_id=50,
        source_id=888,
        source_sequence=1,
        available_at=10,
        received_at=12,
    )


def ledger(out, s, expected, holds=()):
    assert fills(out) == expected
    assert list(out.native.order_execution.report_fee_counts) == [1] * len(expected)
    quote = 20000 - s * sum(px * n for _, px, n in expected) - len(expected)
    base = 10 + s * sum(n for _, _, n in expected)
    reserved_quote = sum((px + 1) * n for px, n in holds) if s == 1 else 0
    reserved_base = sum(n for _, n in holds) if s == -1 else 0
    money = balances(out)
    assert money[0, 0][:2] == (quote - reserved_quote, reserved_quote)
    assert money[0, 1][:2] == (base - reserved_base, reserved_base)
    assert out.nav == quote + 100 * base


def settled(out, s, expected, revision):
    ledger(out, s, expected)
    child = next(row for row in orders(out) if row["order_id"] == 100)
    assert (child["revision_id"], child["price_ticks"], child["working"]) == (
        revision,
        100 if revision == 3 else 100 - s,
        0,
    )
    n = sum(n for order, _, n in expected if order == 100)
    assert counts(out, "known") == counts(out, "actual") == (n, 0, 0, 0, 5 - n)


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("hide", [True, False])
@pytest.mark.parametrize("cross", [8, 9, 10])
@pytest.mark.parametrize("cut", [3, 5, 6, 7, 8, 9, 10, 11, 12, 14])
def test_post_only_retests_at_effective_amend_after_epoch_change(s, hide, cross, cut):
    old = 100 - s
    events = (
        *opening(s),
        book_event(3, 5, kind="gap", previous=2, received=9),
        snap(4, 6, s, [(0, 1)] + ([] if hide else [(-1, 2)]), epoch=2, reset=True),
        snap(5, cross, s, [(-1, 2)], epoch=2, cross=True),
        trade(6, 11, s, -1, 3),
        trade(7, 15, s, -1, 2),
    )
    raw = session(s, (*events, retry(events[1])), [peer(s)])
    # Two external lots precede the oldest surviving local at the old price.
    rejected = cross <= 9
    expected = [
        (100, old, 1),
        (100 if rejected else 20, old, 1),
        (20, old, 2 if rejected else 1),
    ]
    for out in replay(raw, cut):
        settled(out, s, expected, 1 if rejected else 3)
        assert [r["reason"] for r in reports(out) if r["reason"]] == (
            ["POST_ONLY_WOULD_TAKE"] if rejected else []
        )
        assert actions(out) == [(0, 4), (0, 2), (2, 7), (1, 12)]


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("hide", [True, False])
@pytest.mark.parametrize("cut", [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15])
def test_cancel_in_flight_across_missing_level_and_duplicate_print(s, hide, cut):
    old = 100 - s
    events = (
        *opening(s),
        book_event(3, 5, kind="gap", previous=2, received=9),
        snap(4, 6, s, [(-2, 1)] if hide else [(-1, 2)], epoch=2, reset=True),
        trade(5, 8, s, -1, 3),
        snap(6, 9, s, [(-1, 2)], epoch=2),
        trade(7, 11, s, -1, 3),
        trade(8, 15, s, -1, 2),
    )
    raw = session(
        s, (*events, retry(events[1])), [peer(s)], deadline=7, cancel_latency=7
    )
    # Restoring an absent level places the external size ahead. Refreshing
    # an existing level adds new displayed quantity behind resting locals.
    tape = [(3, 100, 1)]
    if not hide:
        tape.append((8, 100, 1))
    tape.extend([(11, 100, 1 if hide else 3), (15, 20, 2)])
    before = [(oid, old, n) for t, oid, n in tape if t <= cut]
    held = (5 - sum(n for oid, _, n in before if oid == 100) if cut < 14 else 0) + (
        2 if 4 <= cut < 15 else 0
    )
    ledger(_simulate(_audited(raw, cut)), s, before, [(old, held)])
    for out in replay(raw, cut):
        settled(out, s, [(oid, old, n) for _, oid, n in tape], 1)
        assert actions(out) == [(0, 4), (0, 2), (1, 7)]


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("ack", [9, 11, 15, 17])
@pytest.mark.parametrize("last", [1, 3])
@pytest.mark.parametrize("cut", [8, 9, 10, 12, 15, 17])
def test_overtaking_fill_on_reopened_chase_does_not_resurrect_leaves(
    s, mode, ack, last, cut
):
    old = 100 - s
    events = (
        *opening(s),
        book_event(3, 5, kind="gap", previous=2, received=10),
        snap(4, 6, s, [(0, 1), (-1, 2)], epoch=2, reset=True),
        trade(5, 8, s, -1, 3),
        trade(6, 10, s, 0, last + 1),
    )
    raw = session(s, events, ack=ack, latency=0, mode=mode)
    cancel = max(12, ack)
    expected = [(100, old, 1)] * 2 + [(100, 100, last)]
    holds = 3 if cut < 10 else 3 - last if cut < cancel + 2 else 0
    # A prefix can have an in-flight response outside its horizon.
    with NativeFinancialStreamSessionV2(_audited(raw, cut)) as stream:
        _advance(stream)
        prefix = stream.result(finalize=False)
    ledger(
        prefix,
        s,
        expected[:2] if cut < 10 else expected,
        [(old if cut < 9 else 100, holds)],
    )
    for out in replay(raw, cut):
        settled(out, s, expected, 3)
        assert actions(out) == [(0, 2), (2, 7)] + ([] if last == 3 else [(1, cancel)])
        assert references(out) == [(2, old, 1, 1), (7, 100, 6, 1)]


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("reset", [8, 9, 10])
@pytest.mark.parametrize("deadline", [7, 12])
@pytest.mark.parametrize("cut", [6, 7, 9, 10, 11, 12])
def test_reset_either_side_of_inflight_command(s, reset, deadline, cut):
    old = 100 - s
    events = (
        *opening(s),
        snap(3, 4, s, [(0, 1), (-1, 1)]),
        book_event(4, 6, kind="gap", previous=3, received=11),
        snap(5, reset, s, [(0, 2), (-1, 1)], epoch=2, reset=True),
        trade(6, 11, s, 0, 3),
        trade(7, 12, s, -1, 2),
    )
    # At t7 the client still sees t4. Reset races the effective command at t9.
    raw = session(s, events, deadline=deadline)
    amend = deadline == 12
    expected = [(100, old, 1)] + ([(100, 100, 1)] if amend else [])
    for out in replay(raw, cut):
        settled(out, s, expected, 3 if amend else 1)
        assert references(out) == [(2, old, 1, 1)] + ([(7, 100, 4, 3)] if amend else [])
        assert actions(out) == [(0, 2)] + ([(2, 7), (1, 12)] if amend else [(1, 7)])
