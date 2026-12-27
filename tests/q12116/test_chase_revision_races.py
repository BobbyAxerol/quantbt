"""Chase FIFO, receipts and reserves across two edits and an in-flight cancel."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_business import OrderBusinessResponse as Response
from quantbt.core.order_business import OrderBusinessResponsePlan as Plan
from tests.algorithms_q12110.test_q12110_public import (
    orders,
    reports,
    run,
)
from tests.q12116.test_algorithm_feedback_budget import actions, counts, replay
from tests.q12116.test_chase_reopen_priority import (
    ledger,
    opening,
    peer,
    session,
    snap,
    trade,
)
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_physical_action_durable_receipts import _advance


def race(s, accepted, ack, print_at, mode="incremental", first_ack=9):
    events = (
        *opening(s),
        snap(3, 5, s, [(0, 1), (-1, 1)]),
        trade(4, 10, s, 0, 2, epoch=1),
        snap(5, 11, s, [(1, 1), (0, 1)]),
        trade(6, print_at, s, int(accepted), 4 if accepted else 3, epoch=1),
        trade(7, 21, s, 0, 4, epoch=1),
    )
    raw = session(s, events, [peer(s, 9, 0)], deadline=16, latency=0, mode=mode)

    def amend(i, at, received, ok):
        return Response(
            event_id=600 + i,
            source_id=600,
            source_sequence=i,
            economic_at=at,
            effective_at=at + 1,
            available_at=at + 1,
            received_at=received,
            command_id=1000 + i,
            order_id=100,
            revision_id=2 + i,
            outcome="amend_accepted" if ok else "amend_rejected",
        )

    plan = Plan(responses=(amend(1, 7, first_ack, True), amend(2, 12, ack, accepted)))
    return replace(
        raw, order_bundle=replace(raw.order_bundle, business_response_plan=plan)
    )


def expected_tape(s, accepted, ack, print_at):
    # One unit ahead at each new limit, then the earlier local order.
    # The cancel wins a tie at its effective time in this clock profile.
    effective = max(16, ack) + 2
    tape = [(3, 100, 100 - s, 1), (10, 100, 100, 1)]
    if print_at < effective:
        tape.append((print_at, 100, 100 + s * accepted, 3))
    peer_at = print_at if not accepted and print_at >= effective else 21
    tape.append((peer_at, 20, 100, 2))
    return tape


def check_snapshot(out, s, accepted, ack, print_at, cut):
    tape = expected_tape(s, accepted, ack, print_at)
    completed = [(oid, px, n) for at, oid, px, n in tape if at <= cut]
    remaining = 5 - sum(n for oid, _, n in completed if oid == 100)
    held = []
    if cut < max(16, ack) + 2:
        price = 100 - s if cut < 8 else 100 + s * int(accepted and cut >= 13)
        held.append((price, remaining))
    if cut >= 9 and all(oid != 20 for oid, _, _ in completed):
        held.append((100, 2))
    ledger(out, s, completed, held)
    child = next(row for row in orders(out) if row["order_id"] == 100)
    assert (child["revision_id"], child["price_ticks"]) == (
        (1, 100 - s)
        if cut < 8
        else (4, 100 + s)
        if accepted and cut >= 13
        else (3, 100)
    )
    assert child["working"] == (remaining if cut < max(16, ack) + 2 else 0)


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("accepted", [True, False])
@pytest.mark.parametrize("ack", [14, 18])
@pytest.mark.parametrize("delta", [-3, -2, -1, 0, 1])
@pytest.mark.parametrize("cut", [7, 8, 10, 12, 13, 16, 18, 20])
def test_two_amends_retain_or_move_priority_at_cancel_boundary(
    s, accepted, ack, delta, cut
):
    cancel = max(16, ack)
    print_at = cancel + 2 + delta
    mode = "cumulative" if cut % 3 == 1 else "incremental"
    raw = race(s, accepted, ack, print_at, mode, first_ack=11 if cut % 2 else 9)
    with NativeFinancialStreamSessionV2(_audited(raw, cut)) as stream:
        _advance(stream)
        prefix = stream.result(finalize=False)
    check_snapshot(prefix, s, accepted, ack, print_at, cut)
    tape = expected_tape(s, accepted, ack, print_at)
    for out in replay(raw, cut):
        check_snapshot(out, s, accepted, ack, print_at, 21)
        expected = 5 if delta < 0 else 2
        assert (
            counts(out, "actual")
            == counts(out, "known")
            == (expected, 0, 0, 0, 5 - expected)
        )
        assert actions(out) == [(0, 9), (0, 2), (2, 7), (2, 12)] + (
            [(1, cancel)] if print_at >= cancel else []
        )
        history = reports(out)
        assert [
            (row["available_at"], row["order_id"])
            for row in history
            if row["report_kind"] == 3
        ] == [(at, oid) for at, oid, _, _ in tape]
        # The second amend is answered on the accepted revision. A
        # rejected revision never owns a fill, even if its ACK is late.
        revision = 4 if accepted else 3
        assert [
            (r["report_kind"], r["revision_id"], r["available_at"], r["received_at"])
            for r in history
            if r["command_id"] == 1002 and r["report_kind"] != 3
        ] == [(9 if accepted else 2, revision, 13, ack)]
        assert [
            (r["command_id"], r["revision_id"])
            for r in history
            if r["report_kind"] == 3 and r["order_id"] == 100
        ] == [(1000, 1), (1001, 3)] + (
            [(1002 if accepted else 1001, revision)] if delta < 0 else []
        )
        if print_at >= cancel:
            (reply,) = [r for r in history if r["command_id"] == 1003]
            assert (
                reply["revision_id"],
                reply["working_count"],
                reply["terminal_unfilled_count"],
                reply["available_at"],
            ) == (revision, 0, 5 - expected, cancel + 2)


@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("revision_id", 3, "command identity/frontier"),
        ("command_id", 1001, "conflicting business response"),
        ("order_id", 20, "must belong to the command owner"),
        ("revision_id", 44, "exceeds the command owner"),
    ],
)
@pytest.mark.parametrize("accepted", [True, False])
def test_second_response_cannot_claim_first_or_peer(field, value, reason, accepted):
    raw = race(1, accepted, 14, 17)
    b = raw.order_bundle
    first, second = b.business_response_plan.responses
    with pytest.raises(ValueError, match=reason):
        plan = Plan(responses=(first, replace(second, **{field: value})))
        run(replace(raw, order_bundle=replace(b, business_response_plan=plan)))
