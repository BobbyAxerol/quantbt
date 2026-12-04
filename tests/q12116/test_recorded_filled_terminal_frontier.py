"""A quantity bust preserves the original Filled boundary of a recorded order."""
from dataclasses import replace

import pytest

from .test_physical_action_corrected_receipts import _corrected_request
from .test_physical_action_partial_cancel import _metrics
from .test_physical_action_receipts import _run


def _after_bust(cross, offset):
    request, plan = _corrected_request(35, cross=cross)
    financial = request.financial
    orders = financial.order_bundle
    alpha, _, beta = orders.scheduled_commands
    first, correction, _, _, beta_fill = orders.recorded_reports
    alpha = replace(alpha, command=replace(alpha.command, demand_count=1))
    replacement = replace(correction.operation.replacement, payload=(0, 0, 0), fees=())
    correction = replace(correction, quantity_lots=0,
                         operation=replace(correction.operation, replacement=replacement))
    economic = first.economic_at + offset
    operation = replace(first.operation, operation_id=260, source_event_id=260,
                        economic_at=economic, available_at=14, price='105', fees=((0, 1, 760),))
    delayed = replace(first, event_id=360, source_id=360, report_id=460, fill_id=460,
                      economic_at=economic, available_at=14, received_at=20, price_ticks=105, operation=operation)
    orders = replace(orders, scheduled_commands=(alpha, beta),
                     recorded_reports=(first, correction, beta_fill, delayed))
    entry, other = financial.operations
    entry = replace(entry, payload=(0, 0, 1))
    return replace(request, financial=replace(financial, order_bundle=orders, operations=(entry, other))), plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_late_fill_must_precede_the_original_filled_terminal_after_a_bust(cross):
    result = _run(*_after_bust(cross, -1))
    assert _metrics(result.closed_outcomes()['closed_action']) == [2, 9, 4, 1.0]
    assert result.native.order_execution.original_fill_count == 3
    assert result.native.order_execution.correction_count == 1
    rows = result.financial_audit_page('account.operations', 0)['rows']
    late, = (row for row in rows if row['operation_id'] == 260)
    assert (late['economic_at'], late['available_at'], late['price']) == (4, 14, '105')
    balances = result.financial_audit_page('account.terminal_balances', 0)['rows']
    assert [row['available'] for row in balances] == [104, 105]

    for offset, reason in ((0, 'recorded execution lacks order within the filled terminal timestamp'),
                           (1, 'invalid order lifecycle transition')):
        with pytest.raises(ValueError, match=reason) as failure:
            _run(*_after_bust(cross, offset))
        partial = failure.value.quantbt_financial_partial
        assert partial.order_execution.original_fill_count == 2
        assert partial.order_execution.correction_count == 1
        positions = partial.financial_audit_page_v1('account.terminal_positions', 0, 32, 4096)['rows']
        assert [(row['lots'], row['realized_native_count']) for row in positions] == [(1, 0), (0, 8)]
        cash = partial.financial_audit_page_v1('account.terminal_balances', 0, 32, 4096)['rows']
        assert [row['available'] for row in cash] == [100, 105]
        fees = partial.financial_audit_page_v1('account.fees', 0, 32, 4096)['rows']
        assert all(row['source_id'] != 760 for row in fees)
