"""Spot restatement preserves the funded authority of previously booked reductions."""
from dataclasses import replace

import pytest

from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1

from .test_recorded_spot_reduce_integrity import _inputs, _native_rows
from .test_recorded_working_quantity_native import balances, simulate


def _correction_request(conflict):
    original = _inputs(second_reservation=conflict)
    owner = original.order_bundle
    first, delayed = owner.recorded_reports
    op = first.operation
    corrected_fill = replace(op, payload=(0, 1, 0, -2), price='106', fees=((0, 3, 705),),
                             available_at=15, revision=1)
    correction = FinancialOperation(270, op.source_event_id, 'correction', (op.operation_id,),
                                    op.economic_at, 15, revision=1, definition_revision=1,
                                    replacement=corrected_fill)
    update = replace(first, event_id=370, source_id=370, available_at=15, received_at=34,
                     report_id=470, previous_report_id=first.report_id, report_revision=1,
                     quantity_lots=2, price_ticks=106, operation=correction)
    reports = (first, update)
    if conflict:
        placement = replace(owner.scheduled_commands[-1], economic_at=12, available_at=12, received_at=12)
        close = replace(delayed.operation, operation_id=55, source_event_id=55, correlation_id=55,
                        economic_at=13, available_at=13, price='107')
        later = replace(delayed, order_id=55, economic_at=13, available_at=13, price_ticks=107, operation=close)
        reports = (first, later, update)
        owner = replace(owner, scheduled_commands=(*owner.scheduled_commands[:-1], placement))
    return replace(original, order_bundle=replace(owner, recorded_reports=reports))


def _assert_preserved(error, expected, fill_ids):
    native = error.value.quantbt_financial_partial
    assert balances(native) == expected and native.order_execution.correction_count == 0
    rows = _native_rows(native, 'account.operations')
    assert [r['operation_id'] for r in rows if r['kind'] == 'SpotFill'] == fill_ids
    assert all(r['operation_id'] != 270 for r in rows)


def test_terminal_spot_correction_keeps_later_reduce_only_fills_funded():
    clean = simulate(_correction_request(False))
    assert balances(clean.native) == (309, 0, 0)
    assert clean.native.order_execution.correction_count == 1
    with pytest.raises(ValueError, match='fill correction would invalidate an owned spot reduce-only execution') as error:
        simulate(_correction_request(True))
    _assert_preserved(error, (310, 0, 0), [21, 55])


def test_direct_base_fee_correction_cannot_restate_owned_sales_with_negative_base():
    financial = _inputs(opening_base=3)
    fee = FinancialOperation(65, 65, 'fee', (0,), 3, 3, fees=((1, 1, 900),), definition_revision=1)
    original = replace(financial, operations=(fee,))
    assert balances(simulate(original).native) == (309, 0, 0)
    revised = replace(fee, available_at=16, fees=((1, 2, 900),), revision=1)
    correction = FinancialOperation(270, 65, 'correction', (65,), 16, 16, revision=1,
                                    definition_revision=1, replacement=revised)
    request = FinancialExecutionRequestV1(financial=replace(original, operations=(fee, correction)))
    with pytest.raises(ValueError, match='fill correction would invalidate an owned spot reduce-only execution') as error:
        simulate(request)
    _assert_preserved(error, (309, 0, 0), [21, 22])
