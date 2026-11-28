"""Exercise native spot reserve resize when an exchange corrects a working fill."""

from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice, FinancialReplayRequest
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
