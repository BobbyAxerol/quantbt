"""TWAP on a five-lot wallet with delayed cancellation and a second owner."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_algorithms import AlgorithmSlicing
from quantbt.core.order_business import OrderBusinessResponse as Response
from quantbt.core.order_business import OrderBusinessResponsePlan as Plan
from tests.algorithms_q12110.test_q12110_public import (
    balances,
    commands,
    orders,
    reports,
    request,
    run,
    task,
    template,
)
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_algorithm_feedback_budget import counts, replay
from tests.q12116.test_chase_reopen_priority import snap, trade
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_physical_action_durable_receipts import _advance


def race(s, ack, extra, *, mode="incremental", locus="client", peer=False):
    pol = AlgorithmSlicing(
        child_count=3, minimum_child_count=1, cadence_ns=6, twap=True
    )
    spec = task(
        pol, locus=locus, place=template(side=s, post_only=True), deadline_at=20
    )
    events = [snap(1, 1, s, [(0, 1)]), trade(2, 4, s, 0, 2, epoch=1)]
    if extra:
        events.append(trade(3, 9, s, 0, extra, epoch=1))
    for at in (12, 19):
        events.append(trade(len(events) + 1, at, s, 0, 6, epoch=1))
    cmds = (
        tuple(
            place(40 + i, at, lots=3, price=100, side=s, post_only=True)
            for i, at in enumerate((9, 10, 11))
        )
        if peer
        else ()
    )
    raw = charged(request(spec, books=tuple(events), commands=cmds, base=5), 1)
    reply = Response(
        event_id=600,
        source_id=600,
        source_sequence=1,
        economic_at=8,
        effective_at=10,
        available_at=10,
        received_at=ack,
        command_id=1001,
        order_id=100,
        revision_id=1,
        outcome="cancel_accepted",
    )
    b = raw.order_bundle
    money = ((0, 0, (505, 0, 0, 0, 0, 0, 0)), (0, 1, (5, 0, 0, 0, 0, 0, 0)))
    return replace(
        raw,
        opening_balances=money,
        order_bundle=replace(
            b,
            profile=replace(b.profile, report_mode=mode),
            business_response_plan=Plan(responses=(reply,)),
        ),
    )


def oracle(ack, extra, peer, locus):
    # Each interval is [placement, end). Orders matching a 6-lot print
    # must already be present. The first trade uses the one lot ahead.
    tape = [(4, 100, 1)]
    if extra:
        tape.append((9, 100, extra))
    remaining = 4 - extra
    release = 9 if extra == 2 else (10 if locus == "native" else ack)
    places = [(100, 2, 3), (101, release, min(3, remaining))]
    intervals = []
    if extra < 2:
        intervals.append((9, 10, 100, 2 - extra))
    if peer and extra < 2:
        # The competitor can afford three lots only at the first
        # effective cancel. All later child attempts lack capital.
        intervals.append((10, 12, 41, 3))
        tape.append((12, 41, 3))
        if release < 14:
            places.append((102, 14, 3))
    elif release < 12:
        n = min(3, remaining)
        intervals.append((release, 12, 101, n))
        tape.append((12, 101, n))
        if remaining > n:
            places.append((102, 14, remaining - n))
            intervals.append((14, 19, 102, remaining - n))
            tape.append((19, 102, remaining - n))
    else:
        # A skipped start-anchored slot cannot be replayed in a burst.
        if release < 14:
            intervals.append((release, 14, 101, 3))
            places.append((102, 14, 3))
        last, start, n = places[-1]
        intervals.append((start, 19 if start < 19 else 20, last, n))
        if start < 19:
            tape.append((19, last, n))
    return tape, places, intervals


def check_wallet(out, s, expected, cut):
    tape, places, intervals = expected
    trades = [(oid, 100, n) for at, oid, n in tape if at <= cut]
    assert fills(out) == trades
    assert list(out.native.order_execution.report_fee_counts) == [1] * len(trades)
    held = {oid: n for start, end, oid, n in intervals if start <= cut < end}
    assert {r["order_id"]: r["working"] for r in orders(out) if r["working"]} == held
    assert [
        (r["order_id"], r["requested_at"], r["demand_count"])
        for r in commands(out)
        if r["command_kind"] == 0 and r["order_id"] >= 100
    ] == [row for row in places if row[1] <= cut]
    lots = sum(q for _, _, q in trades)
    quote = 505 - 100 * s * lots - len(trades)
    base = 5 + s * lots
    reserved = sum(held.values())
    q = 101 * reserved if s == 1 else 0
    b = reserved if s == -1 else 0
    wallet = balances(out)
    assert wallet[0, 0][:2] == (quote - q, q)
    assert wallet[0, 1][:2] == (base - b, b)
    assert out.nav == quote + 100 * base
    done = sum(n for oid, _, n in trades if oid >= 100)
    assert done + sum(n for oid, n in held.items() if oid >= 100) <= 5
    if cut == 21:
        assert (
            counts(out, "known") == counts(out, "actual") == (done, 0, 0, 0, 5 - done)
        )


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("locus", ["client", "native"])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("peer", [False, True])
@pytest.mark.parametrize("extra", [0, 1, 2])
@pytest.mark.parametrize("ack", [10, 12, 13, 14, 15, 19])
@pytest.mark.parametrize("edge", ["before", "after"])
def test_twap_child_boundary(s, locus, mode, peer, extra, ack, edge):
    raw = race(s, ack, extra, mode=mode, locus=locus, peer=peer)
    # Check both sides of physical cancellation or the late receipt.
    cut = (ack if locus == "client" else 10) - int(edge == "before")
    expected = oracle(ack, extra, peer, locus)
    with NativeFinancialStreamSessionV2(_audited(raw, cut)) as session:
        _advance(session)
        out = session.result(finalize=False)
        check_wallet(out, s, expected, cut)
        if locus == "client" and cut < ack and extra < 2:
            assert counts(out, "known") == (1 + extra, 0, 2 - extra, 2, 0)
    for out in replay(raw, cut):
        check_wallet(out, s, expected, 21)
        history = reports(out)
        (response,) = [r for r in history if r["command_id"] == 1001]
        assert (
            response["order_id"],
            response["report_kind"],
            response["available_at"],
            response["received_at"],
            response["terminal_unfilled_count"],
        ) == (100, 7, 10, ack, 2 - extra)
        assert [
            (r["order_id"], r["available_at"], r["fill_delta_lots"])
            for r in history
            if r["report_kind"] == 3
        ] == [(oid, at, n) for at, oid, n in expected[0]]
        if peer:
            rejected = [40, 41, 42] if extra == 2 else [40, 42]
            assert [
                r["order_id"]
                for r in history
                if r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY" and r["order_id"] < 100
            ] == rejected


def change_ack(raw, changes):
    b = raw.order_bundle
    (reply,) = b.business_response_plan.responses
    replies = (replace(reply, **changes),) if changes else (reply, reply)
    return replace(
        raw, order_bundle=replace(b, business_response_plan=Plan(responses=replies))
    )


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize(
    "changes,reason",
    [
        (dict(order_id=101), "command identity/frontier"),
        (dict(order_id=99), "must belong to the command owner"),
        (dict(revision_id=2), "command identity/frontier"),
        (dict(command_id=1000), "command identity/frontier"),
        (dict(command_id=1002), "command identity/frontier"),
        (dict(revision_id=77), "exceeds the command owner"),
        (dict(command_id=1010), "requires locally admitted pending command"),
    ],
)
def test_wrong_cancel_binding(s, changes, reason):
    with pytest.raises(ValueError, match=reason):
        run(change_ack(race(s, 14, 1), changes))


@pytest.mark.parametrize("extra", [0, 1, 2])
@pytest.mark.parametrize("s", [1, -1])
def test_duplicate_ack_is_inert_across_restore(s, extra):
    raw = race(s, 14, extra)
    expected = run(raw)
    for out in replay(change_ack(raw, {}), 13):
        check_wallet(out, s, oracle(14, extra, False, "client"), 21)
        assert reports(out) == reports(expected)
        assert commands(out) == commands(expected)
