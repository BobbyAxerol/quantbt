"""Which command and revision a native terminal report names. Hand table from emission.rs, sealed before the first run.

An explicit cancel ACK names the cancel command and the revision accepted at that time, with no reason.
Every other terminal (expiry, IOC remainder, ...) names the command that created the last ACCEPTED revision, place or amend.
A rejected or still pending amend never appears in a terminal report.
Correction after the first run (12/14): a cancel sent while an amend is in flight is refused, so that case moved to its own test.
order 10 = place 5 lots at t1 (live t3), 2 fill at t6. command 15 = amend to revision 2. command 20 = cancel.
"""
from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.outcome_source import OutcomeInvalid
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_p0_received_release import replay

# tif, amend (sent, total lots, latency), cancel sent -> kind, command, revision, filled, reason present
CASES = {
    "cancel_after_amend": ("gtc", (4, 4, 0), 7, ("Canceled", 20, 2, 2, False)),
    "expiry_after_amend": ("gtd", (4, 4, 0), None, ("Expired", 15, 2, 2, True)),
    "expiry_after_refused_amend": ("gtd", (7, 1, 0), None, ("Expired", 10, 1, 2, True)),
    "cancel_after_refused_amend": ("gtc", (7, 1, 0), 8, ("Canceled", 20, 1, 2, False)),
    "expiry_beats_pending_amend": ("gtd", (4, 4, 6), None, ("Expired", 10, 1, 2, True)),
    "ioc_remainder": ("ioc", None, None, ("Canceled", 10, 1, 0, True)),
}


def plan_for(side, tif, amend, cancelled, size=1, at_follow=40):
    base = replay(side)
    financial = base.financial_request.financial
    book = financial.order_bundle
    first = book.scheduled_commands[0]
    first = replace(first, command=replace(first.command, tif=tif, expires_at=9 if tif == "gtd" else None))
    follow = replace(book.scheduled_commands[2], economic_at=at_follow, available_at=at_follow, received_at=at_follow)
    follow = replace(follow, command=replace(follow.command, demand_count=size))
    rows, owners, latency = [first], [(10, "a")], 0
    if amend:
        at, total, latency = amend
        rows.append(replace(first, command=type(first.command)(
            command_id=15, action="amend", order_id=10, revision_id=2, demand_unit="lots", demand_count=total),
            event_id=10_015, source_id=20_015, economic_at=at, available_at=at, received_at=at))
        owners.append((15, "a"))
    if cancelled:
        rows.append(cancel(20, 10, cancelled))
        owners.append((20, "a"))
    book = replace(book, scheduled_commands=(*rows, follow), profile=replace(book.profile, amend_latency_ns=latency))
    return replace(base, command_owners=(*owners, (30, "a")),
                   financial_request=FinancialExecutionRequestV1(financial=replace(financial, order_bundle=book)))


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("name", CASES)
def test_terminal_names_the_accepted_revision(name, side):
    tif, amend, cancelled, expected = CASES[name]
    out = plan_for(side, tif, amend, cancelled).simulate()
    got = [(r.report.kind, r.report.command_id, r.report.revision_id, r.report.filled, r.reason is not None)
           for r in out.receipts if r.order_id == 10 and r.report.terminal and r.report.kind in ("Canceled", "Expired")]
    assert got == [expected]


@pytest.mark.parametrize("side", (-1, 1))
def test_cancel_sent_while_an_amend_is_in_flight_is_refused_and_refunds_nothing(side):
    with pytest.raises(OutcomeInvalid, match="insufficient received owner lots for order 30"):
        plan_for(side, "gtc", (4, 4, 6), 7).simulate()


@pytest.mark.parametrize("side", (-1, 1))
def test_owner_can_close_the_lot_left_after_an_amended_order_fills_completely(side):
    """Owner a: 5 lots. 5 -> 4 accepted at t4, 2 + 2 filled, last receipt t23. One lot is free, nothing is working at t40."""
    plan = plan_for(side, "gtc", (4, 4, 0), None)
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        plan.simulate()
    v2 = replace(plan, reduction_policy="received_release_v2")
    assert plan.identity != v2.identity
    out = v2.simulate()
    assert v2.reconcile(out.physical, expected_plan_identity=v2.identity).receipts == out.receipts
    last = [r.report for r in out.receipts if r.order_id == 10][-1]
    assert (last.kind, last.filled, last.working, last.received_at) == ("Filled", 4, 0, 23)
    assert out.received_lots(39)[0, 0, "net", "a"] == side


FAULTS = {"peer_command": ("command_id", 30), "place_command": ("command_id", 10), "old_revision": ("revision_id", 1),
          "future_revision": ("revision_id", 3)}


@pytest.mark.parametrize("case,fault", [(c, f) for c in ("cancel_after_amend", "expiry_after_amend") for f in FAULTS])
def test_forged_terminal_identity_is_refused(case, fault):
    from quantbt.alpha_portfolio._reduction_rights import validate_received_rights

    plan = plan_for(1, *CASES[case][:3])
    _, (roots, _, initial, _, reductions, budgets) = plan._prepare()
    reports = {r.report.report_id: r for r in plan.simulate().receipts}
    args = plan.financial_request.financial.order_bundle.scheduled_commands, roots, initial
    validate_received_rights(*args, reports, reductions, budgets, release_terminal=True)
    row, = [r for r in reports.values() if r.report.kind in ("Canceled", "Expired")]
    name, value = FAULTS[fault]
    reports[row.report.report_id] = replace(row, report=replace(row.report, **{name: value}))
    with pytest.raises(OutcomeInvalid):
        validate_received_rights(*args, reports, reductions, budgets, release_terminal=True)


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("sent,total,receipt", [(4, 4, 23), (7, 2, 10), (7, 3, 23)])
def test_v2_completed_total_returns_only_unused_lots_after_receipt(side, sent, total, receipt):
    def execute(at, size):
        plan = plan_for(side, "gtc", (sent, total, 0), None, size=size, at_follow=at)
        return replace(plan, reduction_policy="received_release_v2").simulate()

    quantity = 5 - total
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        execute(receipt, quantity)
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        execute(receipt + 1, quantity + 1)
    out = execute(receipt + 1, quantity)
    assert out.received_lots(receipt) == {(0, 0, "net", "a"): side * quantity, (0, 0, "net", "b"): side * 3}
    assert out.received_lots(50)[0, 0, "net", "b"] == side * 3


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("amend,follow", [((7, 1, 0), 24), ((4, 4, 6), 9), ((4, 4, 0), 10)])
def test_v2_rejected_pending_or_still_working_cannot_return_lots(side, amend, follow):
    plan = plan_for(side, "gtc", amend, None, at_follow=follow)
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        replace(plan, reduction_policy="received_release_v2").simulate()


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("at,size", [(23, 1), (24, 1), (24, 2), (25, 1), (25, 2)])
def test_final_fill_beats_in_flight_cancel_and_releases_once(side, at, size):
    # Last fill at 20 (received 23) overtakes a cancel sent at 19
    # (effective 21, received 24). Only one of the five lots remains.
    plan = plan_for(side, "gtc", (4, 4, 0), 19, size=size, at_follow=at)
    plan = replace(plan, reduction_policy="received_release_v2")
    if at <= 23 or size > 1:
        with pytest.raises(OutcomeInvalid, match="insufficient received"):
            plan.simulate()
        return
    out = plan.simulate()
    assert [(r.report.kind, r.report.filled, r.report.received_at) for r in out.receipts
            if r.order_id == 10 and r.report.terminal] == [("Filled", 4, 23), ("Canceled", 4, 24)]
    assert out.received_lots(39)[0, 0, "net", "a"] == side


@pytest.mark.parametrize("policy", ["received_release_v1", "received_release_v2"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("at", [6, 7, 9])
@pytest.mark.parametrize("depth", [0, 1])
def test_fok_fails_before_pending_cancel_ack(side, policy, at, depth):
    from tests.q12116.test_modeled_immediate_match_frontier import _quote

    plan = plan_for(side, "fok", None, 3, size=5, at_follow=at)
    financial = plan.financial_request.financial
    book = financial.order_bundle
    if depth:
        book = replace(book, opportunities=(_quote(9, 3, -side, depth, 100), *book.opportunities))
    plan = replace(plan, reduction_policy=policy,
                   financial_request=FinancialExecutionRequestV1(financial=replace(financial, order_bundle=book)))
    if at == 6:
        with pytest.raises(OutcomeInvalid, match="insufficient received"):
            plan.simulate()
        return
    out = plan.simulate()
    assert [(r.report.command_id, r.report.received_at, r.report.kind) for r in out.receipts
            if r.order_id == 10 and r.report.kind != "Accepted"] == [
        (10, 6, "Canceled"), (20, 8, "Canceled" if depth else "Rejected"),
    ]
    assert out.received_lots(39) == {(0, 0, "net", "a"): 0, (0, 0, "net", "b"): side * 3}
