"""Audit terminal cumulative confirmations and later actual corrections."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.orders_q12108.test_public_recorded_reports import endpoint, fact, report, request

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance


def original_reports():
    return tuple(report(100 + i, 10 + i, i + 1,
                        operation=fact(1000 + i, 10 + i, fees=((0, 10, 777),)))
                 for i in range(3))


def confirmation(*, economic=12, available=13, received=15, **kwargs):
    return replace(report(103, economic, 3), available_at=available, received_at=received, **kwargs)


def bust():
    terminal = original_reports()[-1]
    source = terminal.operation
    replacement = replace(source, payload=(0, 1, 0, 0), fees=(), available_at=20, revision=1)
    operation = FinancialOperation(operation_id=1200, source_event_id=source.source_event_id,
        kind="correction", payload=(source.operation_id,), economic_at=12, available_at=20,
        correlation_id=10, definition_revision=1, revision=1, replacement=replacement)
    return replace(terminal, event_id=30, source_id=230, report_id=110, quantity_lots=2,
        report_revision=1, previous_report_id=102, available_at=20, received_at=22, operation=operation)


def audited(reports, *, horizon=50):
    source = request(reports=tuple(r for r in reports if r.available_at <= horizon))
    source = replace(source, as_of=horizon, observation_plan=None,
                     carry_bundle=CarryBundle((), maximum_events=128))
    limits = FinancialAuditPlanV1(opening_at=0, maximum_operations=96, maximum_cash_postings=256,
        maximum_position_postings=64, maximum_state_cells=128, maximum_auxiliary_rows=4096)
    return FinancialExecutionRequestV1(financial=FinancialAuditedReplayRequestV2.from_financial(
        source, audit_plan=limits))


def assert_book(result, *, corrected=False):
    cash = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert [(row["currency"], row["available"], row["reserved"]) for row in cash] == [
        (0, 97980 if corrected else 96970, 0), (1, 200 if corrected else 300, 0)]
    orders = result.native.order_execution
    assert orders.original_fill_count == 3
    assert orders.correction_count == int(corrected)
    fees = result.financial_audit_page("account.fees", 0)["rows"]
    assert sum(row["count"] for row in fees if row["currency"] == 0) == 30
    expected_fees = [10, 10, 10, -10] if corrected else [10, 10, 10]
    assert orders.report_fee_counts.tolist() == expected_fees
    return orders


def reconciliation(orders):
    return [(tuple(times), int(delta)) for code, times, delta in zip(
        orders.report_codes.reshape(-1, 2), orders.report_times.reshape(-1, 3),
        orders.report_fill_delta_lots, strict=True) if int(code[0]) == 5]


@pytest.mark.parametrize("notice", [
    confirmation(),
    confirmation(available=12, received=15, microstep=1),
    confirmation(economic=14, available=14, received=16),
], ids=["delayed-timestamp-tie", "native-ordered-timestamp-tie", "later-snapshot"])
def test_terminal_cumulative_confirmation_is_one_nonfinancial_receipt(notice):
    retry = replace(notice, event_id=31, source_id=231)
    orders = assert_book(endpoint().simulate(financial_request=audited((*original_reports(), notice, retry))))
    assert reconciliation(orders) == [((notice.economic_at, notice.available_at, notice.received_at), 0)]


def test_confirmation_does_not_prevent_correction_of_actual_fill():
    notice = confirmation()
    execution = audited((*original_reports(), notice, bust()))
    assert "order_recorded_cumulative_confirmation_v1" in execution.handshake.required_capabilities
    orders = assert_book(endpoint().simulate(financial_request=execution), corrected=True)
    assert reconciliation(orders) == [((12, 13, 15), 0)]


def test_confirmation_cannot_become_the_target_of_a_financial_correction():
    notice = confirmation()
    unsupported = replace(bust(), previous_report_id=notice.report_id,
                          cumulative_sequence=notice.cumulative_sequence)
    with pytest.raises(ValueError, match="invalid order lifecycle transition") as failure:
        endpoint().simulate(financial_request=audited((*original_reports(), notice, unsupported)))
    partial = failure.value.quantbt_financial_partial
    assert partial.order_execution.original_fill_count == 3
    assert partial.order_execution.correction_count == 0
    assert reconciliation(partial.order_execution) == [((12, 13, 15), 0)]


@pytest.mark.parametrize("notice", [
    confirmation(quantity_lots=2),
    confirmation(quantity_lots=4),
    confirmation(operation=replace(fact(1201, 12), available_at=13)),
], ids=["reduced-total", "higher-total", "attached-financial-fact"])
def test_ambiguous_filled_timestamp_keeps_original_money(notice):
    with pytest.raises(ValueError, match="lacks order within the filled terminal timestamp") as failure:
        endpoint().simulate(financial_request=audited((*original_reports(), notice)))
    partial = failure.value.quantbt_financial_partial
    assert partial.order_execution.original_fill_count == 3
    assert partial.order_execution.correction_count == 0
    cash = partial.financial_audit_page_v1("account.terminal_balances", 0, 16, 512)["rows"]
    assert [(row["available"], row["reserved"]) for row in cash] == [(96970, 0), (300, 0)]


def test_restored_confirmation_keeps_pending_receipt_and_original_correction_authority():
    events = (*original_reports(), confirmation(), bust())
    root = audited(events, horizon=13)
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports") as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, caller = NativeFinancialStreamSessionV2.restore(root, packet, execution_source="recorded_reports",
        caller_schema=CALLER_SCHEMA, expected_sha256=sha256(packet).hexdigest())
    with owner:
        assert caller == CALLER_BYTES
        assert owner.continuation_work()["inherited_nonzero_fills"] == 3
        owner.append(audited(events), expected_generation=0)
        _advance(owner)
        assert reconciliation(assert_book(owner.result(finalize=True), corrected=True)) == [((12, 13, 15), 0)]
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 0
