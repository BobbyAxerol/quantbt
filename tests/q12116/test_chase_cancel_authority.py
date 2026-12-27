"""Account cancels vs chase deadlines. All cash, fees and reserves are integers."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.algorithms_q12110.test_q12110_public import (
    balances,
    orders,
    reports,
    run,
)
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_algorithm_feedback_budget import counts, replay
from tests.q12116.test_chase_reopen_priority import opening, session, snap, trade
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_physical_action_durable_receipts import _advance


def race(
    s,
    at,
    *,
    ack=None,
    arrivals=(),
    feed=0,
    mode="incremental",
    qty=2,
    owner=30,
    child=100,
    delay=3,
):
    events = (
        *opening(s),
        snap(3, 5, s, [(0, 1), (-1, 1)]),
        trade(4, 10, s, 0, qty, epoch=1),
        trade(5, 20, s, 0, 6, epoch=1),
    )
    cmds = [place(owner, at, action="cancel", order_id=child)]
    for i, t in enumerate(arrivals):
        cmds.append(place(40 + i, t, lots=3, price=100, side=s, post_only=True))
    raw = session(
        s,
        events,
        cmds,
        latency=2 if ack is None else 0,
        cancel_latency=delay,
        ack=ack,
        mode=mode,
    )
    b = raw.order_bundle
    money = ((0, 0, (504, 0, 0, 0, 0, 0, 0)), (0, 1, (5, 0, 0, 0, 0, 0, 0)))
    return replace(
        raw,
        opening_balances=money,
        order_bundle=replace(b, profile=replace(b.profile, feedback_latency_ns=feed)),
    )


def check_ledger(out, s, qty, release, cut):
    # One lot ahead on each level. The first print always fills one.
    # The second either just clears the queue or adds a one-lot fill.
    tape = [(100, 100 - s, 1)]
    if cut >= 10 and qty == 2:
        tape.append((100, 100, 1))
    n = len(tape)
    if cut >= 20:
        tape.append((41, 100, 3))
    assert fills(out) == tape
    assert list(out.native.order_execution.report_fee_counts) == [1] * len(tape)
    quote = 504 - s * sum(px * q for _, px, q in tape) - len(tape)
    base = 5 + s * sum(q for _, _, q in tape)
    # At t9 the replacement starts working, even when ACK is delayed.
    leaves = 5 - n if cut < release else 3 if cut < 20 else 0
    limit = 100 - s if cut < 9 else 100
    held_quote = (limit + 1) * leaves if s == 1 else 0
    held_base = leaves if s == -1 else 0
    wallet = balances(out)
    assert wallet[0, 0][:2] == (quote - held_quote, held_quote)
    assert wallet[0, 1][:2] == (base - held_base, held_base)
    assert out.nav == quote + 100 * base
    if cut >= 20:
        assert counts(out, "actual") == counts(out, "known") == (qty, 0, 0, 0, 5 - qty)


def schedule(at, ack):
    # t8 collides with the amend. On ties the scheduled cancel is
    # admitted before the deadline. The winner is effective 3 ns later.
    deadline = max(12, ack or 9)
    owner = 9 <= at <= deadline
    return (at if owner else deadline) + 3, 30 if owner else 1002


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("ack", [None, 16])
@pytest.mark.parametrize("at", [8, 9, 10, 11, 12, 13, 14])
@pytest.mark.parametrize(
    "qty,edge",
    [(1, "before_ack"), (1, "before_cancel"), (2, "before_fill"), (2, "after_cancel")],
)
def test_competing_cancel_releases_exactly_once(s, mode, ack, at, qty, edge):
    release, winner = schedule(at, ack)
    cut = {
        "before_ack": (ack or 9) - 1,
        "before_fill": 9,
        "before_cancel": release - 1,
        "after_cancel": release,
    }[edge]
    raw = race(
        s, at, ack=ack, qty=qty, mode=mode, arrivals=(release - 1, release, release + 1)
    )
    with NativeFinancialStreamSessionV2(_audited(raw, cut)) as stream:
        _advance(stream)
        prefix = stream.result(finalize=False)
        check_ledger(prefix, s, qty, release, cut)
        child = next(row for row in orders(prefix) if row["order_id"] == 100)
        assert child["working"] == (
            5 - (qty if cut >= 10 else 1) if cut < release else 0
        )
    for out in replay(raw, cut):
        check_ledger(out, s, qty, release, 21)
        history = reports(out)
        assert [
            (
                r["command_id"],
                r["revision_id"],
                r["available_at"],
                r["terminal_unfilled_count"],
            )
            for r in history
            if r["report_kind"] == 7
        ] == [(winner, 3, release, 5 - qty)]
        assert [
            (r["command_id"], r["available_at"], r["reason"])
            for r in history
            if r["order_id"] in (40, 41, 42) and r["report_kind"] != 3
        ] == [
            (40, release - 1, "INSUFFICIENT_NATIVE_CURRENCY"),
            (41, release, None),
            (42, release + 1, "INSUFFICIENT_NATIVE_CURRENCY"),
        ]
        assert [
            (r["available_at"], r["received_at"])
            for r in history
            if r["report_kind"] == 9
        ] == [(9, ack or 9)]
        if winner != 30:
            assert any(
                r["command_id"] == 30 and r["reason"] == "ORDER_ACTION_ALREADY_PENDING"
                for r in history
            )


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("locus", ["native", "client"])
@pytest.mark.parametrize("at,delay", [(1, 3), (2, 3), (1, 6)])
@pytest.mark.parametrize("offset", [-1, 0])
def test_unbound_cancel_does_not_follow_a_reused_order_id(
    s, mode, locus, at, delay, offset
):
    # The child does not exist when this cancel is submitted. By the
    # time the rejection arrives, it has a real fill and a reserve.
    release = 12 if locus == "native" else 12 + delay
    raw = race(
        s, at, delay=delay, mode=mode, arrivals=(release - 1, release + 1, release + 2)
    )
    b = raw.order_bundle
    alg = b.algorithm_bundle
    spec = replace(alg.tasks[0], locus=locus)
    raw = replace(
        raw, order_bundle=replace(b, algorithm_bundle=replace(alg, tasks=(spec,)))
    )
    for out in replay(raw, at + delay + offset):
        check_ledger(out, s, 2, release, 21)
        history = reports(out)
        (reject,) = [r for r in history if r["command_id"] == 30]
        assert (
            reject["reason"],
            reject["task_id"],
            reject["revision_id"],
            reject["accepted_count"],
            reject["available_at"],
        ) == ("UNKNOWN_ORDER", None, 0, 0, at + delay)
        assert [
            (r["command_id"], r["available_at"])
            for r in history
            if r["report_kind"] == 7
        ] == [(1002, release)]


@pytest.mark.parametrize("owner", [1000, 1001, 1002, 1032])
def test_external_cancel_cannot_claim_algorithm_command(owner):
    with pytest.raises(ValueError, match="overlaps algorithm command range"):
        run(race(1, 11, owner=owner))
