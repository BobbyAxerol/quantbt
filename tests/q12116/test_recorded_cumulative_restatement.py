"""Reconcile an older actual fill against later retained cumulative reports."""

from dataclasses import fields, replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation, RECORDED_CUMULATIVE_RESTATEMENT_CAPABILITY
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_recorded import OrderExecutionRecordedRestatementV2
from tests.orders_q12108.test_public_recorded_reports import endpoint, fact, report

from .test_physical_action_corrected_receipts import _corrected_request
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_receipts import _run
from .test_recorded_cumulative_confirmation import audited, reconciliation
from .test_recorded_cumulative_working_correction import assert_physical, cumulative, older_revision
from .test_recorded_working_quantity_native import balances


def restatement(row, *, through, total):
    return OrderExecutionRecordedRestatementV2(
        **{field.name: getattr(row, field.name) for field in fields(row) if field.init},
        through_report_id=through, through_quantity_lots=total,
    )


def spot(*, original_lots=3, revised_lots=2, through=101, total=None, horizon=40, follow=False):
    old = older_revision(revised_lots, revised_lots).financial.order_bundle
    first, second, correction = old.recorded_reports
    if revised_lots == 0:
        operation = correction.operation
        correction = replace(correction, operation=replace(operation, replacement=replace(operation.replacement, fees=())))
    revised_total = revised_lots + 1
    change = restatement(correction, through=through, total=revised_total if total is None else total)
    rows = [first, second]
    notice = replace(report(105, 11, 2), available_at=13, received_at=24)
    if not follow:
        rows.append(notice)
    retry = replace(change, event_id=33, source_id=233)
    rows.extend((change, retry))
    if follow:
        third = report(106, 25, 4, operation=fact(1006, 25, ticks=980, fees=((0, 3, 777),)))
        operation = correction.operation
        updated = replace(operation.replacement, payload=(0, 1, 0, 100), available_at=30,
                          price="9.5", fees=((0, 7, 777),), revision=2)
        later_operation = replace(operation, operation_id=1202, available_at=30, revision=2, replacement=updated)
        update = replace(correction, event_id=34, source_id=234, available_at=30, received_at=32,
                         previous_report_id=110, report_id=113, report_revision=2, quantity_lots=1,
                         operation=later_operation)
        rows.extend((third, restatement(update, through=106, total=3)))
    execution = audited(tuple(rows), horizon=horizon)
    bundle = execution.financial.order_bundle
    submit, = bundle.scheduled_commands
    schedule = replace(submit, command=replace(submit.command, demand_count=original_lots))
    return FinancialExecutionRequestV1(financial=replace(execution.financial, order_bundle=replace(
        bundle, scheduled_commands=(schedule,))))


@pytest.mark.parametrize(("accepted", "actual", "expected", "delta"), [
    (4, 2, (96185, 1000, 300), 1),
    (3, 2, (97185, 0, 300), 1),
    (3, 0, (96990, 2000, 100), -1),
    (2, 0, (98990, 0, 100), -1),
], ids=["working-increase", "close-working", "working-bust", "terminal-bust"])
def test_restate_an_older_spot_fill_with_exact_downstream_authority(accepted, actual, expected, delta):
    request = spot(original_lots=accepted, revised_lots=actual)
    assert RECORDED_CUMULATIVE_RESTATEMENT_CAPABILITY in request.handshake.required_capabilities
    result = endpoint().simulate(financial_request=request)
    orders = result.native.order_execution
    assert balances(result.native) == expected
    assert (orders.original_fill_count, orders.correction_count) == (2, 1)
    assert orders.report_fill_delta_lots[-1] == delta
    assert reconciliation(orders) == [((11, 13, 24), 0)]
    assert orders.report_fee_counts.tolist() == [10, 10, -5 if actual else -10]
    links = result.financial_audit_page("carry.execution_links", 0)["rows"]
    assert {(row["operation_id"], row["source_id"]) for row in links if row["operation_id"] is not None} == {
        (1000, 1000), (1001, 1001), (1200, 1000),
    }


@pytest.mark.parametrize("case", ["stale", "confirmation", "inconsistent", "overfill", "wrong-actual"])
def test_invalid_restatement_preserves_the_original_execution_and_account(case):
    request = spot(through={"stale": 490, "confirmation": 105}.get(case, 101),
                   total=2 if case == "inconsistent" else None,
                   original_lots=2 if case == "overfill" else 3)
    if case == "wrong-actual":
        orders = request.financial.order_bundle
        first, second, notice, change, _ = orders.recorded_reports
        operation = change.operation
        replacement = replace(operation.replacement, payload=(0, 1, 0, 100))
        revised = replace(change, operation=replace(operation, replacement=replacement))
        request = FinancialExecutionRequestV1(financial=replace(request.financial,
            order_bundle=replace(orders, recorded_reports=(first, second, notice, revised))))
    with pytest.raises(ValueError, match="invalid order lifecycle transition|actual financial lots differ") as failure:
        endpoint().simulate(financial_request=request)
    native = failure.value.quantbt_financial_partial
    assert (native.order_execution.original_fill_count, native.order_execution.correction_count) == (2, 0)
    # Both actual fills charged 10 counts against a zero-fee order reserve.
    assert balances(native) == ((97980, 0, 200) if case == "overfill" else (97000, 980, 200))


def test_restatement_retry_with_changed_authority_is_a_conflict():
    request = spot(original_lots=4)
    bundle = request.financial.order_bundle
    before = bundle.recorded_reports[:-1]
    conflicting = replace(bundle.recorded_reports[-1], through_quantity_lots=4)
    typed = FinancialExecutionRequestV1(financial=replace(request.financial,
        order_bundle=replace(bundle, recorded_reports=(*before, conflicting))))
    with pytest.raises(ValueError, match="invalid order lifecycle transition") as failure:
        endpoint().simulate(financial_request=typed)
    native = failure.value.quantbt_financial_partial
    assert (native.order_execution.original_fill_count, native.order_execution.correction_count) == (2, 1)
    assert balances(native) == (96185, 1000, 300)


def assert_spot_suffix(result):
    orders = result.native.order_execution
    assert balances(result.native) == (95050, 2000, 300)
    assert (orders.original_fill_count, orders.correction_count) == (3, 2)
    assert orders.report_fill_delta_lots[orders.report_fill_delta_lots != 0].tolist() == [1, 1, 1, 1, -1]
    assert orders.report_fee_counts.tolist() == [10, 10, -5, 3, 2]


def test_later_original_and_second_restatement_use_effective_full_totals():
    assert_spot_suffix(endpoint().simulate(financial_request=spot(original_lots=5, follow=True)))


def test_later_fee_revision_of_a_shifted_snapshot_reads_its_effective_quantity():
    request = spot(original_lots=5, follow=True, horizon=28)
    bundle = request.financial.order_bundle
    second = bundle.recorded_reports[1]
    original = second.operation
    updated = replace(original, available_at=28, price="9", fees=((0, 4, 777),), revision=1)
    operation = FinancialOperation(1204, original.source_event_id, "correction", (original.operation_id,),
        11, 28, correlation_id=10, definition_revision=1, revision=1, replacement=updated)
    revision = replace(second, event_id=37, source_id=237, report_id=117, quantity_lots=3,
                       available_at=28, received_at=31, previous_report_id=101, report_revision=1,
                       operation=operation)
    typed = FinancialExecutionRequestV1(financial=replace(request.financial,
        order_bundle=replace(bundle, recorded_reports=(*bundle.recorded_reports, revision))))
    result = endpoint().simulate(financial_request=typed)
    assert balances(result.native) == (95308, 1000, 400)
    assert result.native.order_execution.report_fee_counts.tolist() == [10, 10, -5, 3, -6]


@pytest.mark.parametrize("horizon", [13, 20, 25])
def test_restatement_restores_the_original_sources_and_only_executes_suffix_fills(horizon):
    request = spot(original_lots=5, follow=True, horizon=horizon)
    with NativeFinancialStreamSessionV2(request, execution_source="recorded_reports") as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(request, None, packet) as owner:
        inherited = 3 if horizon == 25 else 2
        assert owner.continuation_work()["inherited_nonzero_fills"] == inherited
        owner.append(spot(original_lots=5, follow=True), expected_generation=0)
        _advance(owner)
        assert_spot_suffix(owner.result(finalize=True))
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 3 - inherited


def physical(horizon, *, cross):
    request, plan = _corrected_request(horizon, cross=cross, correction_receipt=32)
    financial = request.financial
    bundle = financial.order_bundle
    first, correction, second, exit_alpha, beta = bundle.recorded_reports
    operation = correction.operation
    replacement = replace(operation.replacement, available_at=14)
    correction = replace(cumulative(correction, 10, 2), available_at=14,
                         operation=replace(operation, available_at=14, replacement=replacement))
    notice = replace(cumulative(second, 31, 2), report_id=180, event_id=350, source_id=350,
                     available_at=13, received_at=38, operation=None)
    rows = (cumulative(first, 10, 1), cumulative(second, 30, 2), notice,
            restatement(correction, through=second.report_id, total=3),
            cumulative(exit_alpha, 10, 1), cumulative(beta, 10, 1))
    orders = replace(bundle, profile=replace(bundle.profile, report_mode="cumulative"),
                     scheduled_commands=tuple(row for row in bundle.scheduled_commands if row.available_at <= horizon),
                     recorded_reports=tuple(row for row in rows if row.available_at <= horizon))
    typed = FinancialExecutionRequestV1(financial=replace(financial, order_bundle=orders))
    capabilities = tuple(sorted(set(typed.handshake.required_capabilities) | set(request.handshake.required_capabilities)))
    return replace(typed, handshake=replace(typed.handshake, required_capabilities=capabilities)), plan


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("horizon", [35, 40])
def test_historical_linear_restatement_uses_the_actual_receipt_and_money(cross, horizon):
    result = _run(*physical(horizon, cross=cross))
    assert (result.native.order_execution.original_fill_count, result.native.order_execution.correction_count) == (4, 1)
    if horizon == 35:
        assert_physical(result, terminal=[None, 31], metrics=(1, 5, 3, 1.))
    else:
        assert_physical(result, terminal=[38, 31], metrics=(2, -3, 6, .5))


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_linear_restatement_checkpoint_preserves_both_margin_owners(cross):
    request, plan = physical(14, cross=cross)
    with NativeFinancialStreamSessionV2(request, execution_source="recorded_reports", outcome_plan=plan) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(request, plan, packet) as owner:
        assert owner.continuation_work()["inherited_nonzero_fills"] == 5
        successor, _ = physical(40, cross=cross)
        owner.append(successor, expected_generation=0)
        _advance(owner)
        assert_physical(owner.result(finalize=True), terminal=[38, 31], metrics=(2, -3, 6, .5))
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 1
