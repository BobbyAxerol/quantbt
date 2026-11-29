"""Check terminal fill restatement against the revised owned inventory."""
from dataclasses import replace

import pytest

from quantbt import FinancialActionPlanV2
from quantbt.core.financial_replay import FinancialOperation

from .test_physical_action_partial_cancel import _partial_cancel
from .test_physical_action_receipts import _actions, _metrics, _run


def _request(cross, *, short, later_exit):
    original, plan = _partial_cancel(35, cross=cross)
    financial = original.financial
    bundle = financial.order_bundle
    alpha, beta, cancel, replacement = bundle.scheduled_commands
    first, other, final = bundle.recorded_reports
    entry, other_entry = financial.operations
    side = 1 if short else -1
    corrected_price = 94 if short else 106
    if short:
        alpha = replace(alpha, command=replace(alpha.command, side=1, price_ticks=100))
        replacement = replace(replacement, command=replace(replacement.command, side=1, price_ticks=100))
        entry = replace(entry, payload=(0, 0, -2))
        first = replace(first, price_ticks=90, operation=replace(first.operation, payload=(0, 0, 1), price='90'))
        final = replace(final, price_ticks=93, operation=replace(final.operation, payload=(0, 0, 1), price='93'))
    original_fill = first.operation
    corrected_fill = replace(original_fill, revision=1, available_at=15, payload=(0, 0, side*2),
                             price=str(corrected_price), fees=((0, 3, 760),))
    revision = FinancialOperation(270, original_fill.source_event_id, 'correction', (original_fill.operation_id,),
                                  original_fill.economic_at, 15, revision=1, definition_revision=1,
                                  replacement=corrected_fill)
    report = replace(first, event_id=370, source_id=370, available_at=15, received_at=34,
                     report_id=470, previous_report_id=first.report_id, report_revision=1, quantity_lots=2,
                     price_ticks=corrected_price, operation=revision)
    orders = replace(bundle, scheduled_commands=(alpha, beta, cancel, replacement) if later_exit else (alpha, beta, cancel),
                     recorded_reports=(first, other, final, report) if later_exit else (first, other, report))
    envelope = replace(original, financial=replace(financial, order_bundle=orders, operations=(entry, other_entry)))
    capabilities = tuple(sorted({*envelope.handshake.required_capabilities,
                                 'order_recorded_working_linear_reduction_correction_v1'}))
    return replace(envelope, handshake=replace(original.handshake, required_capabilities=capabilities)), plan


def _assert_stopped(error):
    native = error.value.quantbt_financial_partial
    assert native.order_execution.correction_count == 0
    operations = native.financial_audit_page_v1('account.operations', 0, 32, 4096)['rows']
    assert {210, 255}.issubset(r['operation_id'] for r in operations)
    assert all(r['operation_id'] != 270 for r in operations)
    positions = native.financial_audit_page_v1('account.terminal_positions', 0, 32, 4096)['rows']
    assert [r['lots'] for r in positions] == [0, 0]
    balances = native.financial_audit_page_v1('account.terminal_balances', 0, 32, 4096)['rows']
    assert [(r['available'], r['reserved']) for r in balances] == [(114, 0), (92, 0)]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('short', (False, True), ids=('long', 'short'))
def test_terminal_correction_preserves_every_owned_reduction(cross, short):
    result = _run(*_request(cross, short=short, later_exit=False))
    assert result.native.order_execution.correction_count == 1
    assert [r['completion']['terminal_at_ns'] for r in _actions(result).values()] == [34, 31]
    metrics = _metrics(result)
    assert [metrics[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')] == [2, 1, 6, .5]
    with pytest.raises(ValueError, match='fill correction would invalidate an owned reduce-only execution') as error:
        _run(*_request(cross, short=short, later_exit=True))
    _assert_stopped(error)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_direct_opening_quantity_restatement_cannot_invalidate_a_later_reduce_only_fill(cross):
    request, v6 = _request(cross, short=False, later_exit=True)
    plan = FinancialActionPlanV2(actions=v6.actions, reporting_currency=v6.reporting_currency)
    financial = request.financial
    orders = replace(financial.order_bundle, recorded_reports=financial.order_bundle.recorded_reports[:-1])
    opening, _ = financial.operations
    replacement = replace(opening, payload=(0, 0, 1), available_at=15, revision=1)
    correction = FinancialOperation(270, opening.source_event_id, 'correction', (opening.operation_id,),
                                    15, 15, revision=1, definition_revision=1,
                                    replacement=replacement)
    capabilities = (*request.handshake.required_capabilities, 'order_raw_correction_authority_v1')
    request = replace(request, handshake=replace(request.handshake, required_capabilities=capabilities),
                      financial=replace(financial, order_bundle=orders, operations=(*financial.operations, correction)))
    with pytest.raises(ValueError, match='fill correction would invalidate an owned reduce-only execution') as error:
        _run(request, plan)
    _assert_stopped(error)
