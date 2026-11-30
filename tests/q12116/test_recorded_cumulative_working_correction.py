"""Check cumulative recorded fill revisions against the actual native books."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.orders_q12108.test_public_recorded_reports import endpoint, fact, report

from .test_physical_action_corrected_receipts import _corrected_request
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_receipts import _actions, _metrics, _run
from .test_recorded_cumulative_confirmation import audited, reconciliation
from .test_recorded_working_quantity_native import balances, make_request, simulate


def cumulative(row, sequence, total):
    return replace(row, mode="cumulative", fill_id=None, price_ticks=None,
                   cumulative_sequence=sequence, quantity_lots=total)


def confirmation(row):
    return replace(cumulative(row, 20, 1), event_id=320, source_id=320,
                   report_id=180, available_at=7, received_at=20, operation=None)


def spot(initial, total, lots, fee, *, horizon=30, suffix=False):
    request = make_request(initial, total, lots, fee)
    orders = request.order_bundle
    base, revision = orders.recorded_reports
    original = cumulative(base, 10, 1)
    notice = confirmation(original)
    retry = replace(notice, event_id=321, source_id=321)
    rows = [original, notice, retry, cumulative(revision, 10, lots)]
    if suffix:
        operation = replace(original.operation, operation_id=23, source_event_id=23, economic_at=12,
                            available_at=12, payload=(0, 1, 0, total - lots), price="99",
                            fees=((0, total - lots, 700),))
        rows.append(replace(cumulative(original, 30, total), event_id=303, source_id=303,
                            report_id=102, economic_at=12, available_at=12, received_at=18,
                            operation=operation))
    bundle = replace(orders, profile=replace(orders.profile, report_mode="cumulative"),
                     recorded_reports=tuple(row for row in rows if row.available_at <= horizon))
    return replace(request, order_bundle=bundle, as_of=horizon, carry_bundle=CarryBundle(()))


@pytest.mark.parametrize(("total", "lots", "fee", "book"), [
    (4, 2, 2, (602, 202, 2)),
    (3, 0, 0, (697, 303, 0)),
    (2, 2, 2, (804, 0, 2)),
], ids=["increase", "bust", "complete"])
def test_working_cumulative_correction_changes_the_owned_hold(total, lots, fee, book):
    native = simulate(spot(1000, total, lots, fee)).native
    assert balances(native) == book
    orders = native.order_execution
    assert (orders.original_fill_count, orders.correction_count) == (1, 1)
    assert reconciliation(orders) == [((5, 7, 20), 0)]
    assert sum(orders.report_fee_counts) == fee


def test_unfunded_working_cumulative_revision_keeps_original_money():
    with pytest.raises(ValueError, match="InsufficientSpendable") as failure:
        simulate(spot(303, 3, 0, 1))
    native = failure.value.quantbt_financial_partial
    assert balances(native) == (0, 202, 1)
    assert native.order_execution.correction_count == 0
    assert reconciliation(native.order_execution) == [((5, 7, 20), 0)]


@pytest.mark.parametrize("horizon", [7, 10, 12], ids=["before-revision", "after-revision", "after-suffix"])
def test_cumulative_working_confirmation_restores_without_replaying_prefix(horizon):
    root = FinancialExecutionRequestV1(financial=spot(1000, 4, 2, 2, horizon=horizon, suffix=True))
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports") as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, caller = NativeFinancialStreamSessionV2.restore(root, packet, execution_source="recorded_reports",
        caller_schema=CALLER_SCHEMA, expected_sha256=sha256(packet).hexdigest())
    with owner:
        assert caller == CALLER_BYTES
        prefix = 2 if horizon == 12 else 1
        assert owner.continuation_work()["inherited_nonzero_fills"] == prefix
        final = FinancialExecutionRequestV1(financial=spot(1000, 4, 2, 2, suffix=True))
        owner.append(final, expected_generation=0)
        _advance(owner)
        result = owner.result(finalize=True)
        assert balances(result.native) == (604, 0, 4)
        orders = result.native.order_execution
        assert reconciliation(orders) == [((5, 7, 20), 0)]
        assert (orders.original_fill_count, orders.correction_count) == (2, 1)
        assert sum(orders.report_fee_counts) == 4
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 2 - prefix


def physical(horizon, *, cross, notice_received=20):
    request, plan = _corrected_request(horizon, cross=cross, correction_receipt=32)
    financial = request.financial
    bundle = financial.order_bundle
    alpha, corrected, suffix, exit_alpha, beta = bundle.recorded_reports
    notice = replace(confirmation(alpha), event_id=350, source_id=350, received_at=notice_received)
    rows = (cumulative(alpha, 10, 1), notice, cumulative(corrected, 10, 2),
            cumulative(suffix, 30, 3), cumulative(exit_alpha, 10, 1), cumulative(beta, 10, 1))
    orders = replace(bundle, profile=replace(bundle.profile, report_mode="cumulative"),
                     scheduled_commands=tuple(row for row in bundle.scheduled_commands if row.available_at <= horizon),
                     recorded_reports=tuple(row for row in rows if row.available_at <= horizon))
    typed = FinancialExecutionRequestV1(financial=replace(financial, order_bundle=orders))
    required = tuple(sorted(set(typed.handshake.required_capabilities) | set(request.handshake.required_capabilities)))
    return replace(typed, handshake=replace(typed.handshake, required_capabilities=required)), plan


def assert_physical(result, *, terminal, metrics):
    actions = tuple(_actions(result).values())
    assert [row["native_net_counts"] for row in actions] == [{0: -8}, {0: 5}]
    assert [row["native_fee_counts"] for row in actions] == [{0: 3}, {0: 3}]
    assert [row["completion"]["terminal_at_ns"] for row in actions] == terminal
    actual = _metrics(result)
    keys = ("closed_count", "net_pnl", "allocated_fee", "win_rate")
    assert tuple(actual[key] for key in keys) == metrics


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize(("horizon", "terminal", "metrics"), [
    (24, [None, None], (0, 0, 0, None)),
    (35, [32, 31], (2, -3, 6, .5)),
])
def test_cumulative_linear_revision_keeps_physical_pnl_and_async_receipts(cross, horizon, terminal, metrics):
    assert_physical(_run(*physical(horizon, cross=cross)), terminal=terminal, metrics=metrics)


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_cumulative_linear_restore_waits_for_pending_nonmonetary_receipt(cross):
    root, plan = physical(10, cross=cross, notice_received=38)
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, packet) as owner:
        assert owner.continuation_work()["inherited_nonzero_fills"] == 3
        request, _ = physical(35, cross=cross, notice_received=38)
        owner.append(request, expected_generation=0)
        assert 38 not in _advance(owner)
        assert_physical(owner.result(finalize=True), terminal=[None, 31], metrics=(1, 5, 3, 1.))
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 3
    assert_physical(_run(*physical(39, cross=cross, notice_received=38)),
                    terminal=[38, 31], metrics=(2, -3, 6, .5))


@pytest.mark.parametrize(("sequence", "economic"), [(15, 6), (30, 4)])
def test_late_original_fill_cannot_move_behind_the_confirmation(sequence, economic):
    request = spot(1000, 4, 2, 2, suffix=True)
    bundle = request.order_bundle
    original, notice, retry, _, suffix = bundle.recorded_reports
    notice = replace(notice, economic_at=6)
    retry = replace(retry, economic_at=6)
    fact = replace(suffix.operation, economic_at=economic, payload=(0, 1, 0, 1),
                   fees=((0, 1, 700),))
    late = replace(cumulative(suffix, sequence, 2), economic_at=economic, operation=fact)
    with pytest.raises(ValueError, match="recorded fill precedes|invalid order lifecycle transition") as failure:
        simulate(replace(request, order_bundle=replace(bundle, recorded_reports=(original, notice, retry, late))))
    native = failure.value.quantbt_financial_partial
    assert balances(native) == (596, 303, 1)
    assert native.order_execution.original_fill_count == 1
    assert reconciliation(native.order_execution) == [((6, 7, 20), 0)]


def older_revision(total, lots, *, terminal=False):
    originals = (report(100, 10, 1, operation=fact(1000, 10, fees=((0, 10, 777),))),
                 report(101, 11, 2, operation=fact(1001, 11, fees=((0, 10, 777),))))
    original = originals[0]
    source = original.operation
    revised = replace(source, payload=(0, 1, 0, 100 * lots), price="9",
                      fees=((0, 5, 777),), available_at=20, revision=1)
    operation = FinancialOperation(1200, source.source_event_id, "correction", (source.operation_id,),
        10, 20, correlation_id=10, definition_revision=1, revision=1, replacement=revised)
    correction = replace(original, event_id=30, source_id=230, report_id=110, quantity_lots=total,
                         previous_report_id=100, report_revision=1, available_at=20, received_at=22,
                         operation=operation)
    execution = audited((*originals, correction))
    if not terminal:
        return execution
    bundle = execution.financial.order_bundle
    submit, = bundle.scheduled_commands
    schedule = replace(submit, command=replace(submit.command, demand_count=2))
    orders = replace(bundle, scheduled_commands=(schedule,))
    return FinancialExecutionRequestV1(financial=replace(execution.financial, order_bundle=orders))


@pytest.mark.parametrize("terminal", [False, True], ids=["working", "terminal"])
def test_earlier_cumulative_price_and_fee_revision_keeps_the_later_quantity(terminal):
    result = endpoint().simulate(financial_request=older_revision(1, 1, terminal=terminal))
    orders = result.native.order_execution
    assert (orders.original_fill_count, orders.correction_count) == (2, 1)
    assert orders.report_fill_delta_lots[-1] == 0
    assert orders.report_fee_counts.tolist() == [10, 10, -5]
    assert balances(result.native) == ((98085, 0, 200) if terminal else (97085, 1000, 200))


@pytest.mark.parametrize(("total", "lots"), [(0, 1), (1, 0), (2, 2)])
def test_earlier_cumulative_quantity_change_requires_downstream_reconciliation(total, lots):
    with pytest.raises(ValueError, match="nonlatest cumulative correction requires") as failure:
        endpoint().simulate(financial_request=older_revision(total, lots))
    native = failure.value.quantbt_financial_partial
    assert native.order_execution.correction_count == 0
    available, held, base = balances(native)
    assert (available + held, base) == (97980, 200)
