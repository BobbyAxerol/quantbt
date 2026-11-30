"""Verify one recorded receipt for several actual fill corrections."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation, RECORDED_CORRECTION_GROUP_CAPABILITY
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_recorded import (
    OrderExecutionRecordedCorrectionGroupV1, OrderExecutionRecordedCorrectionMemberV1,
)
from tests.orders_q12108.test_public_recorded_reports import endpoint

from .test_physical_action_corrected_receipts import _corrected_request
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_receipts import _actions, _metrics, _run
from .test_recorded_cumulative_confirmation import audited
from .test_recorded_cumulative_working_correction import cumulative, older_revision
from .test_recorded_working_quantity_native import balances


def member(prior, report_id, total, operation):
    return OrderExecutionRecordedCorrectionMemberV1(
        order_id=prior.order_id, report_id=report_id, order_revision_id=prior.order_revision_id,
        report_revision=1, previous_report_id=prior.report_id, economic_at=prior.economic_at,
        cumulative_sequence=prior.cumulative_sequence, quantity_lots=total, operation=operation,
    )


def spot(horizon=39, *, through=101):
    first, second, correction = older_revision(2, 2).financial.order_bundle.recorded_reports
    original = second.operation
    void = replace(original, payload=(0, 1, 0, 0), fees=((0, 2, 777),), revision=1, available_at=20)
    operation = FinancialOperation(1201, original.source_event_id, "correction", (original.operation_id,),
        11, 20, correlation_id=10, definition_revision=1, revision=1, replacement=void)
    group = OrderExecutionRecordedCorrectionGroupV1(event_id=30, source_id=230, source_sequence=0,
        economic_at=11, available_at=20, received_at=29, through_report_id=through, through_quantity_lots=2,
        members=(member(first, 110, 2, correction.operation), member(second, 111, 2, operation)))
    return audited((first, second, group, replace(group, event_id=31, source_id=231)), horizon=horizon)


def assert_spot(result):
    orders = result.native.order_execution
    assert balances(result.native) == (97193, 1000, 200)
    assert (orders.original_fill_count, orders.correction_count) == (2, 1)
    assert orders.report_fill_delta_lots[-1] == 0
    assert orders.report_fee_counts.tolist() == [10, 10, -13]
    assert orders.report_times.reshape(-1, 3)[-1].tolist() == [11, 20, 29]
    links = result.financial_audit_page("carry.execution_links", 0)["rows"]
    assert {(row["operation_id"], row["source_id"]) for row in links if row["operation_id"] is not None} == {
        (1000, 1000), (1001, 1001), (1200, 1000), (1201, 1001),
    }


def test_public_spot_group_is_one_receipt_with_both_monetary_roots():
    request = spot()
    assert RECORDED_CORRECTION_GROUP_CAPABILITY in request.handshake.required_capabilities
    assert_spot(endpoint().simulate(financial_request=request))


def test_public_spot_group_refuses_a_stale_downstream_witness():
    with pytest.raises(ValueError, match="invalid order lifecycle transition") as failure:
        endpoint().simulate(financial_request=spot(through=490))
    native = failure.value.quantbt_financial_partial
    available, reserved, inventory = balances(native)
    assert (available + reserved, inventory) == (97980, 200)
    assert (native.order_execution.original_fill_count, native.order_execution.correction_count) == (2, 0)


def physical(horizon, *, cross):
    request, plan = _corrected_request(horizon, cross=cross, correction_receipt=32)
    financial = request.financial
    bundle = financial.order_bundle
    first, corrected, second, exit_alpha, beta = bundle.recorded_reports
    first, second = cumulative(first, 10, 1), cumulative(second, 30, 2)
    replacement = replace(corrected.operation.replacement, payload=(0, 0, -3), available_at=14)
    first_op = replace(corrected.operation, available_at=14, replacement=replacement)
    original = second.operation
    void = replace(original, payload=(0, 0, 0), revision=1, available_at=14)
    second_op = FinancialOperation(25, original.source_event_id, "correction", (original.operation_id,),
        12, 14, correlation_id=10, definition_revision=1, revision=1, replacement=void)
    group = OrderExecutionRecordedCorrectionGroupV1(event_id=350, source_id=350, source_sequence=0,
        economic_at=12, available_at=14, received_at=32, through_report_id=second.report_id,
        through_quantity_lots=3, members=(member(first, 110, 3, first_op), member(second, 111, 3, second_op)))
    notice = replace(cumulative(second, 31, 2), report_id=180, event_id=351, source_id=351,
                     available_at=13, received_at=38, operation=None)
    rows = (first, second, notice, group, cumulative(exit_alpha, 10, 1), cumulative(beta, 10, 1))
    orders = replace(bundle, profile=replace(bundle.profile, report_mode="cumulative"),
                     scheduled_commands=tuple(row for row in bundle.scheduled_commands if row.available_at <= horizon),
                     recorded_reports=tuple(row for row in rows if row.available_at <= horizon))
    typed = FinancialExecutionRequestV1(financial=replace(financial, order_bundle=orders))
    capabilities = tuple(sorted(set(typed.handshake.required_capabilities) | set(request.handshake.required_capabilities)))
    return replace(typed, handshake=replace(typed.handshake, required_capabilities=capabilities)), plan


def assert_linear(result, *, closed=True):
    actions = tuple(_actions(result).values())
    assert [row["native_net_counts"] for row in actions] == [{0: -10}, {0: 5}]
    assert [row["native_fee_counts"] for row in actions] == [{0: 3}, {0: 3}]
    assert [row["completion"]["terminal_at_ns"] for row in actions] == ([38, 31] if closed else [None, 31])
    metrics = _metrics(result)
    keys = ("closed_count", "net_pnl", "allocated_fee", "win_rate")
    assert tuple(metrics[key] for key in keys) == ((2, -5, 6, .5) if closed else (1, 5, 3, 1.))


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("horizon", [35, 40])
def test_recorded_linear_group_binds_both_roots_to_one_receipt(cross, horizon):
    result = _run(*physical(horizon, cross=cross))
    assert (result.native.order_execution.original_fill_count, result.native.order_execution.correction_count) == (4, 1)
    assert_linear(result, closed=horizon == 40)


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_recorded_linear_group_restores_pending_receipt_and_no_prefix_fills(cross):
    request, plan = physical(14, cross=cross)
    with NativeFinancialStreamSessionV2(request, execution_source="recorded_reports", outcome_plan=plan) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(request, plan, packet) as owner:
        assert owner.continuation_work()["inherited_nonzero_fills"] == 5
        final, _ = physical(40, cross=cross)
        owner.append(final, expected_generation=0)
        assert 32 in _advance(owner)
        assert_linear(owner.result(finalize=True))
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 1
