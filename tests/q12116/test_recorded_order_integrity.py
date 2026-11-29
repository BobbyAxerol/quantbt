"""Verify native order limits and reduce-only inventory on recorded reports."""
from dataclasses import replace

import pytest

from quantbt import FinancialActionPlanV2
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionCommand

from .test_physical_action_corrected_receipts import _corrected_request
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_partial_cancel import _partial_cancel
from .test_physical_action_receipts import _actions, _inputs, _run


def _late_input(*, cross, short, conflict):
    request, plan = _partial_cancel(35, cross=cross)
    financial = request.financial
    orders = financial.order_bundle
    alpha, beta, cancel, replacement = orders.scheduled_commands
    first, other, last = orders.recorded_reports
    entry, other_entry = financial.operations
    late = replace(last.operation, operation_id=260, source_event_id=260, correlation_id=10,
                   economic_at=10, available_at=15, price='106', fees=((0, 1, 760),))
    delayed = replace(last, order_id=10, event_id=360, source_id=360, report_id=460, fill_id=460,
                      economic_at=10, available_at=15, received_at=34, price_ticks=106, operation=late)
    if short:
        entry = replace(entry, payload=(0, 0, -2))
        alpha = replace(alpha, command=replace(alpha.command, side=1, price_ticks=100))
        replacement = replace(replacement, command=replace(replacement.command, side=1, price_ticks=100))
        first = replace(first, price_ticks=90, operation=replace(first.operation, payload=(0, 0, 1), price='90'))
        last = replace(last, price_ticks=93, operation=replace(last.operation, payload=(0, 0, 1), price='93'))
        delayed = replace(delayed, price_ticks=94, operation=replace(late, payload=(0, 0, 1), price='94'))
    orders = replace(orders, scheduled_commands=(alpha, beta, cancel, replacement) if conflict else (alpha, beta, cancel),
                     recorded_reports=(first, other, last, delayed) if conflict else (first, other, delayed))
    return replace(request, financial=replace(financial, operations=(entry, other_entry), order_bundle=orders)), plan


def _price_input(*, cross, short, offset):
    request, plan = _inputs(35, cross=cross, with_fees=True)
    financial = request.financial
    orders = financial.order_bundle
    alpha, beta = orders.scheduled_commands
    entry, other_entry = financial.operations
    first, other = orders.recorded_reports
    limit = 95 if short else 105
    price = limit + (-offset if short else offset)
    if short:
        alpha = replace(alpha, command=replace(alpha.command, side=1, price_ticks=limit))
        entry = replace(entry, payload=(0, 0, -1))
    fill = replace(first.operation, price=str(price), payload=(0, 0, 1 if short else -1))
    first = replace(first, price_ticks=price, operation=fill)
    orders = replace(orders, scheduled_commands=(alpha, beta), recorded_reports=(first, other))
    return replace(request, financial=replace(financial, operations=(entry, other_entry), order_bundle=orders)), plan


def _stopped_rows(error, table):
    return error.value.quantbt_financial_partial.financial_audit_page_v1(table, 0, 32, 4096)['rows']


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('short', (False, True), ids=('long', 'short'))
def test_late_reduce_only_fill_preserves_price_and_cannot_reverse_flat_position(cross, short):
    result = _run(*_late_input(cross=cross, short=short, conflict=False))
    rows = result.financial_audit_page('account.operations', 0)['rows']
    late, = (row for row in rows if row['operation_id'] == 260)
    assert (late['price'], late['lots'], late['economic_at'], late['available_at']) == (
        '94' if short else '106', 1 if short else -1, 10, 15)
    assert [r['completion']['terminal_at_ns'] for r in _actions(result).values()] == [34, 31]

    with pytest.raises(ValueError, match='reduce-only execution exceeds the current owned position') as bad:
        _run(*_late_input(cross=cross, short=short, conflict=True))
    rows = _stopped_rows(bad, 'account.operations')
    assert 255 in {r['operation_id'] for r in rows} and 260 not in {r['operation_id'] for r in rows}
    assert all(r['lots'] == 0 for r in _stopped_rows(bad, 'account.terminal_positions'))
    assert [(r['available'], r['reserved']) for r in _stopped_rows(bad, 'account.terminal_balances')] == [(114, 0), (92, 0)]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('short', (False, True), ids=('long', 'short'))
def test_recorded_limit_keeps_at_limit_and_improved_prices_and_rejects_worse(cross, short):
    for offset in (0, 1):
        result = _run(*_price_input(cross=cross, short=short, offset=offset))
        rows = result.financial_audit_page('account.operations', 0)['rows']
        assert next(r['price'] for r in rows if r['operation_id'] == 210) == str(95-offset if short else 105+offset)
    with pytest.raises(ValueError, match='execution price violates accepted order limit') as bad:
        _run(*_price_input(cross=cross, short=short, offset=-1))
    assert 210 not in {r['operation_id'] for r in _stopped_rows(bad, 'account.operations')}


@pytest.mark.parametrize('worse', (False, True))
def test_late_fill_uses_its_accepted_revision_limit_after_amendment(worse):
    request, v6 = _price_input(cross=True, short=False, offset=-1 if worse else 5)
    plan = FinancialActionPlanV2(actions=v6.actions, reporting_currency=v6.reporting_currency)
    financial = request.financial
    orders = financial.order_bundle
    alpha, beta = orders.scheduled_commands
    first, other = orders.recorded_reports
    amend = replace(alpha, command=OrderExecutionCommand(command_id=75, action='amend', order_id=10,
                    revision_id=2, demand_unit='lots', demand_count=1, price_ticks=100 if worse else 112),
                    event_id=175, source_id=175, economic_at=10, available_at=10, received_at=10)
    first = replace(first, available_at=11, operation=replace(first.operation, available_at=11))
    orders = replace(orders, scheduled_commands=(alpha, beta, amend), recorded_reports=(first, other))
    request = replace(request, financial=replace(financial, order_bundle=orders))
    if worse:
        with pytest.raises(ValueError, match='execution price violates accepted order limit') as bad:
            _run(request, plan)
        assert 210 not in {r['operation_id'] for r in _stopped_rows(bad, 'account.operations')}
    else:
        result = _run(request, plan)
        assert next(r['price'] for r in result.financial_audit_page('account.operations', 0)['rows'] if r['operation_id'] == 210) == '110'


def test_authorized_correction_keeps_original_fill_when_revised_price_violates_limit():
    request, plan = _corrected_request(35, cross=True)
    financial = request.financial
    orders = financial.order_bundle
    first, correction, *following = orders.recorded_reports
    changed = replace(correction.operation.replacement, price='89')
    correction = replace(correction, price_ticks=89, operation=replace(correction.operation, replacement=changed))
    request = replace(request, financial=replace(financial, order_bundle=replace(orders,
        recorded_reports=(first, correction, *following))))
    with pytest.raises(ValueError, match='execution price violates accepted order limit') as bad:
        _run(request, plan)
    rows = _stopped_rows(bad, 'account.operations')
    recorded, = (r for r in rows if r['operation_id'] == first.operation.operation_id)
    assert recorded['price'] == first.operation.price
    assert correction.operation.operation_id not in {r['operation_id'] for r in rows}


def test_restore_keeps_booked_fills_and_defers_an_uncommitted_report():
    request, plan = _late_input(cross=True, short=True, conflict=False)
    root = replace(request, financial=replace(request.financial, as_of=14, order_bundle=replace(
        request.financial.order_bundle, recorded_reports=request.financial.order_bundle.recorded_reports[:-1])))
    with NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan) as stream:
        _advance(stream)
        before = stream.result().financial_audit_page('account.position_postings', 0)['rows']
        checkpoint = stream.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, checkpoint) as restored:
        assert restored.result().financial_audit_page('account.position_postings', 0)['rows'] == before
        assert restored.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        restored.append(request, expected_generation=0)
        assert _advance(restored) == [17, 31, 34]
        result = restored.result(finalize=True)
        assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [34, 31]
        assert restored.continuation_work()['physical_suffix'].original_nonzero_fills == 1
