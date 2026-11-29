"""Exercise recorded partial reduction, owned cancellation and client completion."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.core.outcome_source import OutcomeInvalid

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_receipts import _actions, _inputs, _run


def _partial_cancel(horizon, *, cross, late_fill=False, account_exit=False):
    request, plan = _inputs(horizon, cross=cross, with_fees=True)
    financial = request.financial
    orders = financial.order_bundle
    alpha, beta = orders.scheduled_commands
    first, second = orders.recorded_reports
    alpha = replace(alpha, command=replace(alpha.command, demand_count=2))
    cancel = replace(alpha, command=OrderExecutionCommand(command_id=60, action='cancel', order_id=10),
                     event_id=160, source_id=160, economic_at=9, available_at=9, received_at=9)
    replacement = replace(alpha, command=replace(alpha.command, command_id=55, order_id=55, task_id=55, demand_count=1),
                          event_id=155, source_id=155, economic_at=12, available_at=12, received_at=12)
    exit_order_id = 10 if late_fill else 55
    operation = replace(first.operation, operation_id=255, source_event_id=255, correlation_id=exit_order_id,
                        economic_at=13, available_at=13, price='107', fees=((0, 1, 755),))
    final = replace(first, order_id=exit_order_id, event_id=355, source_id=355, report_id=455, fill_id=455, price_ticks=107,
                    economic_at=13, available_at=13, received_at=34, operation=operation)
    scheduled = (alpha, beta, cancel) if account_exit else (alpha, beta, cancel, replacement)
    reports = (first, second) if account_exit else (first, second, final)
    bundle = replace(orders, profile=replace(orders.profile, cancel_latency_ns=2),
                     scheduled_commands=tuple(row for row in scheduled if row.available_at <= horizon),
                     recorded_reports=tuple(row for row in reports if row.available_at <= horizon))
    entry, other = financial.operations
    operations = (replace(entry, payload=(0, 0, 2)), other)
    if account_exit:
        operations += (replace(operation, operation_id=51, source_event_id=51, correlation_id=0,
                               economic_at=10, available_at=10),)
    return replace(request, financial=replace(financial, order_bundle=bundle, operations=operations)), plan


def _order_state(result, order_id):
    order = result.native.order_execution
    schema = {name: (width, columns) for name, _, width, columns in order.array_schema}
    def records(name):
        width, columns = schema[name]
        return [dict(zip(columns, row, strict=True)) for row in getattr(order, name).reshape(-1, width).tolist()]
    enums = {name: dict(values) for name, values in order.enum_schema}
    for ids, qty, codes in zip(records('order_ids'), records('order_quantities'), records('order_codes'), strict=True):
        if ids['order_id'] == order_id:
            return qty['filled'], qty['working'], enums['lifecycle'][codes['lifecycle']], enums['pending_action'][codes['pending_action']]
    raise AssertionError(f'order {order_id} absent')


def _metrics(report):
    assert report['status'] == 'available', report
    names = {r['metric_id'].rsplit('.', 1)[-1]: r['value'] for r in report['metrics']}
    return [names[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('horizon', (10, 11, 31, 35))
def test_partial_cancel_keeps_original_fills_and_each_client_clock(cross, horizon):
    result = _run(*_partial_cancel(horizon, cross=cross))
    assert _order_state(result, 10) == ((1, 1, 'PartiallyFilled', 'Cancel') if horizon == 10 else (1, 0, 'Terminal', 'None'))
    front = result.native.financial_action_receipt_frontier_v1()
    cancellation = [r for r in front['rows'] if r[3:6] == (10, 0, 17)]
    assert len(cancellation) == (horizon >= 11)
    if cancellation:
        assert (cancellation[0][-1] is not None) == (horizon >= 17)
    actions = tuple(_actions(result).values())
    assert [r['completion']['terminal_at_ns'] for r in actions] == [34 if horizon == 35 else None, 31 if horizon >= 31 else None]
    assert result.native.order_execution.original_fill_count == (1 if horizon <= 11 else 3)
    expected = [0, 0, 0, None] if horizon <= 11 else [1, -8, 3, 0.] if horizon == 31 else [2, 6, 6, .5]
    assert _metrics(result.closed_outcomes()['closed_action']) == expected
    if horizon >= 31:
        balances = result.financial_audit_page('account.terminal_balances', 0)['rows']
        assert [(r['available'], r['reserved']) for r in balances] == [(114, 0), (92, 0)]
    if horizon == 35:
        scoped = result.closed_outcomes(start_ns=34, end_ns=35)['closed_action']
        assert _metrics(scoped) == [1, 14, 3, 1.]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_cancel_feedback_can_be_the_last_obligation_after_inventory_is_flat(cross):
    for horizon in (16, 17):
        result = _run(*_partial_cancel(horizon, cross=cross, account_exit=True))
        alpha = _actions(result)['alpha']['completion']
        positions = result.financial_audit_page('account.terminal_positions', 0)['rows']
        assert positions[0]['lots'] == 0
        assert _order_state(result, 10) == (1, 0, 'Terminal', 'None')
        assert alpha['terminal_at_ns'] == (17 if horizon == 17 else None)
        assert _metrics(result.closed_outcomes()['closed_action']) == ([1, 14, 3, 1.] if horizon == 17 else [0, 0, 0, None])
        if horizon == 16:
            only, = alpha['pending_obligation_ids']
            assert only.startswith('client-receipt:')


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_durable_cancel_releases_working_leaves_and_reports_once(cross):
    root, plan = _partial_cancel(10, cross=cross)
    owner = NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan)
    for generation, horizon in enumerate((10, 11, 31, 35)):
        with owner:
            if generation:
                assert owner.continuation_work()['inherited_nonzero_fills'] == (3, 3, 5)[generation - 1]
                request, _ = _partial_cancel(horizon, cross=cross)
                owner.append(request, expected_generation=generation - 1)
            callbacks = _advance(owner)
            assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == (3, 0, 2, 0)[generation]
            result = owner.result(finalize=horizon == 35)
            if horizon < 35:
                assert result.closed_outcomes()['closed_action']['status'] == 'unavailable'
                checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            else:
                assert callbacks == [34]
                assert [r['completion']['terminal_at_ns'] for r in _actions(result).values()] == [34, 31]
                assert _metrics(result.closed_outcomes()['closed_action']) == [2, 6, 6, .5]
        if horizon < 35:
            owner = _restore(root, plan, checkpoint)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_late_fill_against_canceled_order_is_refused_without_a_posting(cross):
    with pytest.raises(ValueError, match='invalid order lifecycle transition') as bad:
        _run(*_partial_cancel(35, cross=cross, late_fill=True))
    stopped = bad.value.quantbt_financial_partial
    assert stopped.order_execution.original_fill_count == 2
    page = stopped.financial_audit_page_v1('account.operations', 0, 32, 4096)
    assert 255 not in {r['operation_id'] for r in page['rows']}


@pytest.mark.parametrize('unknown', (False, True))
def test_cancel_needs_a_prior_owned_placement(unknown):
    request, plan = _partial_cancel(31, cross=False)
    fin = request.financial
    bundle = fin.order_bundle
    alpha, beta, cancel, replacement = bundle.scheduled_commands
    if unknown:
        cancel = replace(cancel, command=replace(cancel.command, order_id=999))
    else:
        cancel = replace(cancel, economic_at=4, available_at=4, received_at=4)
    modified = replace(request, financial=replace(fin, order_bundle=replace(bundle,
        scheduled_commands=(alpha, beta, cancel, replacement))))
    with pytest.raises(OutcomeInvalid, match='earlier declared reduce-only placement') as bad:
        _run(modified, plan)
    assert not hasattr(bad.value, 'quantbt_financial_partial')
