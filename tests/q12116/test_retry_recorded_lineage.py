"""Late delivery must not rewrite the accepted terms of an earlier trade."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import balances, commands, reports
from tests.orders_q12108 import test_public_recorded_reports as rec

from .test_physical_action_durable_receipts import _advance
from .test_recorded_cumulative_confirmation import audited
from .test_recorded_correction_group import spot

ENTRY = (1 << 53) + 1
UPDATE = ENTRY + 1


def recorded(action, available, mode, fee, cut=40):
    # The order trades at 1000 under revision 1. The venue applies the
    # change at 13. Revision 2 would not even allow that trade price.
    place = replace(rec.place(5), command_id=ENTRY)
    edit = OrderExecutionCommand(
        command_id=UPDATE,
        order_id=10,
        action=action,
        **(
            dict(revision_id=2, demand_unit="lots", demand_count=4, price_ticks=990)
            if action == "amend"
            else {}
        ),
    )
    order_rows = (
        rec.scheduled(place),
        rec.scheduled(edit, 2, 9),
        rec.scheduled(edit, 3, 11),
        rec.scheduled(edit, 4, 19),
    )
    op = replace(rec.fact(1000, 10, fees=((0, fee, 777),)), available_at=available)
    first = replace(
        rec.report(100, 10, 1, mode=mode, operation=op, received=22),
        available_at=available,
    )
    rows = (
        (first, replace(first, event_id=15, source_id=205)) if available <= cut else ()
    )
    base = audited((), horizon=cut)
    f = base.financial
    b = f.order_bundle
    b = replace(
        b,
        recorded_reports=rows,
        profile=replace(
            b.profile, report_mode=mode, amend_latency_ns=4, cancel_latency_ns=4
        ),
        scheduled_commands=tuple(row for row in order_rows if row.available_at <= cut),
    )
    return type(base)(financial=replace(f, order_bundle=b))


def resume(prefix, full):
    schema = "qbt.reconnect.order.v1"
    with NativeFinancialStreamSessionV2(
        prefix, execution_source="recorded_reports"
    ) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=schema, caller_state=b"resume")
    cold, caller = NativeFinancialStreamSessionV2.restore(
        prefix,
        packet,
        execution_source="recorded_reports",
        caller_schema=schema,
        expected_sha256=sha256(packet).hexdigest(),
    )
    with cold:
        assert caller == b"resume"
        cold.append(full, expected_generation=0)
        _advance(cold)
        return cold.result(finalize=True)


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("action", ["amend", "cancel"])
@pytest.mark.parametrize("available", [10, 14])
@pytest.mark.parametrize("fee", [5, -5])
@pytest.mark.parametrize("cut", [8, 9, 11, 13, 15, 21, 22])
def test_recorded_fill_uses_execution_revision_after_reconnect(
    mode, action, available, fee, cut
):
    case = action, available, mode, fee
    full = recorded(*case)
    direct = rec.endpoint().simulate(financial_request=full)
    cold = resume(recorded(*case, cut=cut), full)
    assert reports(cold) == reports(direct)

    # Stream appends allocate their own agenda IDs. Compare the
    # source operation in full and check every economic posting.
    def original(out):
        (op,) = [
            r
            for r in out.financial_audit_page("account.operations", 0)["rows"]
            if r["operation_id"] == 1000
        ]
        return op

    assert original(cold) == original(direct)
    for page in (
        "account.discrepancies",
        "account.cash_postings",
        "carry.execution_links",
    ):
        assert (
            cold.financial_audit_page(page, 0)["rows"]
            == direct.financial_audit_page(page, 0)["rows"]
        )
    assert len(commands(cold)) == 2
    assert cold.native.order_execution.original_fill_count == 1
    assert cold.native.order_execution.report_fee_counts.tolist() == [fee]
    # Recorded facts consume the funded token, never an implicit top-up.
    # A rebate credits cash. A later accepted edit re-reserves from scratch.
    amended = action == "amend"
    before = available < 13
    required = 4000 if before else (2970 if amended else 0)
    initial = 5000 if before else (3960 if amended else 0)
    funded = max(0, min(required, initial - 1000 - max(0, fee)))
    gaps = cold.financial_audit_page("account.discrepancies", 0)["rows"]
    if required:
        assert [(r["kind"], r["required"], r["funded"]) for r in gaps] == (
            [("UnfundedRemainder", required, funded)] if funded < required else []
        )
    held = (2970 if before else funded) if amended else 0
    assert balances(cold)[0, 0][:2] == (99000 - fee - held, held)
    assert balances(cold)[0, 1][:2] == (100, 0)
    assert cold.nav == pytest.approx(1000 - fee / 100)
    (fill,) = [row for row in reports(cold) if row["report_kind"] == 3]
    assert (fill["economic_at"], fill["available_at"], fill["received_at"]) == (
        10,
        available,
        22,
    )
    assert (fill["command_id"], fill["revision_id"], fill["fill_price_ticks"]) == (
        ENTRY,
        1,
        1000,
    )
    (edit,) = [row for row in reports(cold) if row["command_id"] == UPDATE]
    assert (edit["report_kind"], edit["economic_at"]) == (
        9 if action == "amend" else 7,
        13,
    )


@pytest.mark.parametrize("at", [14, 17])
@pytest.mark.parametrize("action", ["cancel", "amend"])
def test_correction_of_a_whole_prior_revision_keeps_its_command(at, action):
    req = spot()
    f = req.financial
    b = f.order_bundle
    edit = OrderExecutionCommand(
        command_id=UPDATE,
        order_id=10,
        action=action,
        **(
            dict(revision_id=2, demand_unit="lots", demand_count=4, price_ticks=990)
            if action == "amend"
            else {}
        ),
    )
    b = replace(
        b, scheduled_commands=(*b.scheduled_commands, rec.scheduled(edit, 4, at))
    )
    out = rec.endpoint().simulate(
        financial_request=replace(req, financial=replace(f, order_bundle=b))
    )
    assert out.native.order_execution.correction_count == 1
    assert out.native.order_execution.report_fee_counts.tolist() == [10, 10, -13]
    assert balances(out)[0, 1][:2] == (200, 0)
    assert sum(balances(out)[0, 0][:2]) == 98193
    (row,) = [r for r in reports(out) if r["received_at"] == 29]
    assert (row["command_id"], row["revision_id"]) == (10, 1)


@pytest.mark.parametrize("cross", [True, False])
@pytest.mark.parametrize("late", [True, False])
@pytest.mark.parametrize("at", [13, 15])
def test_expiry_is_not_acknowledgement_of_a_pending_cancel(cross, late, at):
    from .test_product_order_expiry import expiry_request, _run, _balances, _claim

    req, plan = expiry_request(21, cross=cross, late=late)
    f = req.financial
    b = f.order_bundle
    original = b.scheduled_commands[0].command
    update = OrderExecutionCommand(
        command_id=UPDATE, action="cancel", order_id=original.order_id
    )
    b = replace(
        b,
        profile=replace(b.profile, cancel_latency_ns=5),
        scheduled_commands=(*b.scheduled_commands, rec.scheduled(update, 777, at)),
    )
    out = _run(replace(req, financial=replace(f, order_bundle=b)), plan)
    (expired,) = [r for r in reports(out) if r["reason"] == "PRODUCT_EXPIRY_RETIREMENT"]
    (ack,) = [r for r in reports(out) if r["command_id"] == UPDATE]
    assert (expired["command_id"], expired["revision_id"], expired["economic_at"]) == (
        original.command_id,
        1,
        16,
    )
    # AlreadyTerminal resolves the pending cancel as an idempotent ACK.
    assert (ack["report_kind"], ack["economic_at"]) == (7, at + 5)
    for row in (expired, ack):
        assert (
            row["filled_count"],
            row["terminal_unfilled_count"],
            row["working_count"],
        ) == (2, 2, 0)
    releases = [
        r
        for r in out.financial_audit_page("account.operations", 0)["rows"]
        if r["kind"] == "Release"
    ]
    assert not any(r["available_at"] == at + 5 for r in releases)
    assert _balances(out)[0, 1] == (90, 0, 11, 0)
    assert _claim(out) == (16, 11, 0)
