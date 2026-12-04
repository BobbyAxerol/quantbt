"""Exercise native reserve reconciliation when an exchange corrects a working fill."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee, OrderExecutionInstrument,
    OrderExecutionProfile, OrderExecutionScheduledCommand,
)
from quantbt.core.order_recorded import OrderExecutionRecordedReport


def make_request(initial_cash, total, revised_lots, revised_fee):
    entry = OrderExecutionCommand(action="place", command_id=10, revision_id=1, order_id=10,
        task_id=10, account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="gtc",
        demand_unit="lots", demand_count=total, post_only=False, reduce_only=False)
    submit = OrderExecutionScheduledCommand(command=entry, event_id=201, source_id=201,
        source_sequence=0, economic_at=1, available_at=1, received_at=1)
    fill = FinancialOperation(21, 21, "spot_fill", (0, 1, 0, 1), 5, 5, price="100",
        fees=((0, 1, 700),), correlation_id=10, definition_revision=1)
    report = OrderExecutionRecordedReport(event_id=301, source_id=301, source_sequence=0,
        economic_at=5, available_at=5, received_at=11, order_id=10, report_id=100,
        order_revision_id=1, mode="incremental", quantity_lots=1, fill_id=100,
        price_ticks=100, operation=fill)
    fees = ((0, revised_fee, 700),) if revised_fee else ()
    revised = replace(fill, available_at=8, payload=(0, 1, 0, revised_lots), price="97",
        fees=fees, revision=1)
    change = FinancialOperation(22, 21, "correction", (21,), 5, 8, revision=1,
        definition_revision=1, replacement=revised)
    correction = replace(report, event_id=302, source_id=302, available_at=8, received_at=14,
        report_id=101, previous_report_id=100, report_revision=1, quantity_lots=revised_lots,
        price_ticks=97, operation=change)
    fee = OrderExecutionFee(currency=0, basis="native_per_lot", rate="1", minimum_count=0)
    binding = OrderExecutionInstrument(symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
        price_quantum="1", quantity_quantum="1", minimum_lots=1, maximum_lots=10,
        minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000,
        maker_fees=(fee,), taker_fees=(fee,))
    profile = OrderExecutionProfile(revision=1, maximum_orders=4, maximum_reports_per_order=8,
        maximum_commands_per_callback=1, submit_latency_ns=0, cancel_latency_ns=0,
        amend_latency_ns=0, feedback_latency_ns=6)
    financial = FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        operations=(), opening_balances=((0, 0, (initial_cash, 0, 0, 0, 0, 0, 0)),),
        as_of=15, reporting_currency=0,
        fx=(FinancialPrice(1., 0, 0, maximum_age_ns=100), FinancialPrice(100., 0, 0, maximum_age_ns=100)),
        order_bundle=OrderExecutionBundle(profile=profile, instruments=(binding,),
            scheduled_commands=(submit,), recorded_reports=(report, correction)),
        retention="audit", admission="model_proposal")
    return FinancialAuditedReplayRequestV2.from_financial(financial, audit_plan=FinancialAuditPlanV1(
        opening_at=0, maximum_operations=32, maximum_cash_postings=128,
        maximum_position_postings=32, maximum_state_cells=256, maximum_auxiliary_rows=512))


def simulate(request):
    endpoint = QuantBTEndpoint.event_driven(input_mode="orders", backend="rust", profile="audit",
        accounting_backend="native_currency_v1")
    return endpoint.simulate(financial_request=request)


def balances(native):
    rows = native.financial_audit_page_v1("account.terminal_balances", 0, 8, 32)["rows"]
    by_currency = {row["currency"]: row for row in rows}
    cash, base = by_currency[0], by_currency.get(1, {})
    return cash["available"], cash["reserved"], base.get("available", 0)


@pytest.mark.parametrize("total,lots,fee,expected", [(4, 2, 2, (602, 202, 2)), (3, 0, 0, (697, 303, 0))])
def test_spot_revision_resizes_only_the_current_hold(total, lots, fee, expected):
    native = simulate(make_request(1000, total, lots, fee)).native
    assert balances(native) == expected
    assert native.order_execution.original_fill_count == 1
    assert native.order_execution.correction_count == 1


def test_unfunded_bust_leaves_original_fill_and_reserve_intact():
    with pytest.raises(ValueError, match="InsufficientSpendable") as failed:
        simulate(make_request(303, 3, 0, 1))
    native = failed.value.quantbt_financial_partial
    assert balances(native) == (0, 202, 1)
    assert native.order_execution.original_fill_count == 1
    assert native.order_execution.correction_count == 0


LINEAR_CORRECTION = "order_recorded_working_linear_reduction_correction_v1"


def working_linear_request(lots, fee, *, horizon):
    template = make_request(100, 3, lots, fee)
    bundle = template.order_bundle
    scheduled, = bundle.scheduled_commands
    entry = replace(scheduled, command=replace(scheduled.command, side=-1,
        price_ticks=90, reduce_only=True))
    original, correction = bundle.recorded_reports
    fill = replace(original.operation, kind="position_fill", payload=(0, 0, -1),
        price="95", fees=((1, 1, 700),))
    original = replace(original, operation=fill, price_ticks=95)
    replacement = replace(correction.operation.replacement, kind="position_fill",
        payload=(0, 0, -lots), price="96", fees=((1, fee, 700),) if fee else ())
    correction = replace(correction, price_ticks=96,
        operation=replace(correction.operation, replacement=replacement))
    instrument = replace(bundle.instruments[0], kind="position", base=None, quote=None,
        instrument=0, maker_fees=(replace(bundle.instruments[0].maker_fees[0], currency=1),),
        taker_fees=(replace(bundle.instruments[0].taker_fees[0], currency=1),))
    reports = [original]
    commands = [entry]
    if horizon >= 8:
        reports.append(correction)
    if horizon >= 12:
        leaves = 3 - lots
        remaining_fill = replace(fill, operation_id=23, source_event_id=23,
            economic_at=12, available_at=12, price="98", payload=(0, 0, -leaves))
        reports.append(replace(original, event_id=303, source_id=303, economic_at=12,
            available_at=12, received_at=18, report_id=102, fill_id=102,
            price_ticks=98, quantity_lots=leaves, operation=remaining_fill))
    if horizon >= 15:
        exit_command = replace(entry.command, command_id=20, order_id=20, task_id=20,
            price_ticks=105, demand_count=1)
        commands.append(replace(entry, command=exit_command, event_id=202, source_id=202,
            economic_at=15, available_at=15, received_at=15))
    if horizon >= 16:
        final_fill = replace(fill, operation_id=24, source_event_id=24,
            economic_at=16, available_at=16, price="105", correlation_id=20)
        reports.append(replace(original, event_id=304, source_id=304, economic_at=16,
            available_at=16, received_at=22, order_id=20, report_id=103, fill_id=103,
            price_ticks=105, operation=final_fill))
    request = replace(template, as_of=horizon, opening_balances=((0, 1, (100, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 4, 100., 0),), instruments=(FinancialInstrument(1, "1"),),
        marks=(template.fx[1],), carry_bundle=CarryBundle(()),
        order_bundle=replace(bundle, instruments=(instrument,), scheduled_commands=tuple(commands),
            recorded_reports=tuple(reports)))
    typed = FinancialExecutionRequestV1(financial=request)
    return replace(typed, handshake=replace(typed.handshake, required_capabilities=(
        *typed.handshake.required_capabilities, LINEAR_CORRECTION)))


def linear_account(native):
    positions = native.financial_audit_page_v1("account.terminal_positions", 0, 8, 32)["rows"]
    balances = native.financial_audit_page_v1("account.terminal_balances", 0, 8, 32)["rows"]
    holds = native.financial_audit_page_v1("account.terminal_reservation_resources", 0, 8, 32)["rows"]
    position, = positions
    cash, = (row for row in balances if row["currency"] == 1)
    assert [(row["currency"], row["count"]) for row in holds] == (
        [(1, cash["reserved"])] if cash["reserved"] else [])
    return position["lots"], position["realized_native_count"], cash["available"], cash["reserved"]


@pytest.mark.parametrize("lots,fee,expected", [
    (2, 1, (2, -8, 80, 11)),
    (0, 0, (4, 0, 67, 33)),
    (1, 2, (3, -4, 72, 22)),
])
def test_linear_revision_reserves_the_corrected_reducible_remainder(lots, fee, expected):
    native = simulate(working_linear_request(lots, fee, horizon=11)).native
    assert linear_account(native) == expected
    assert native.order_execution.original_fill_count == 1
    assert native.order_execution.correction_count == 1
    ops = native.financial_audit_page_v1("account.operations", 0, 16, 4096)["rows"]
    original, = (row for row in ops if row["operation_id"] == 21 and row["parent_row"] is None)
    revised, = (row for row in ops if row["operation_id"] == 21 and row["parent_row"] is not None)
    assert (original["lots"], float(original["price"])) == (-1, 95)
    assert (revised["lots"], float(revised["price"])) == (-lots, 96)


def test_linear_revision_insufficient_cash_leaves_original_fill_and_hold():
    with pytest.raises(ValueError, match="InsufficientSpendable") as error:
        simulate(working_linear_request(2, 82, horizon=11))
    native = error.value.quantbt_financial_partial
    assert linear_account(native) == (3, -5, 72, 22)
    assert native.order_execution.original_fill_count == 1
    assert native.order_execution.correction_count == 0


@pytest.mark.parametrize("lots,fee,terminal", [(2, 1, (0, -5, 92, 0)), (0, 0, (0, -1, 97, 0))])
def test_linear_revision_restores_before_and_after_commit(lots, fee, terminal):
    root = working_linear_request(lots, fee, horizon=5)
    caller = b"linear-correction"
    schema = "q121.test.working-linear.v1"
    checkpoint = None
    receipts = []
    for generation, (end, physical_fills) in enumerate(((5, 1), (8, 0), (24, 2))):
        if checkpoint is None:
            session = NativeFinancialStreamSessionV2(root, execution_source="recorded_reports")
        else:
            session, restored = NativeFinancialStreamSessionV2.restore(root, checkpoint,
                expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=schema,
                execution_source="recorded_reports")
        with session:
            if generation:
                assert restored == caller
                assert session.continuation_work()["inherited_nonzero_fills"] == 1
                session.append(working_linear_request(lots, fee, horizon=end),
                    expected_generation=generation - 1)
            for _ in range(12):
                feedback = session.advance_orders()
                if feedback is None:
                    break
                receipts.append(feedback.received_at)
                session.submit_orders(())
            else:
                pytest.fail("recorded order feedback queue did not drain")
            native = session.result(finalize=(end == 24)).native
            assert session.continuation_work()["physical_suffix"].original_nonzero_fills == physical_fills
            if end < 24:
                checkpoint = session.checkpoint(caller_schema=schema, caller_state=caller)
            else:
                assert linear_account(native) == terminal
                assert native.order_execution.original_fill_count == 3
                assert native.order_execution.correction_count == 1
    assert {11, 14, 18, 22}.issubset(receipts)
