"""Recorded spot reductions use their own funded base inventory."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_recorded_working_quantity_native import balances, make_request, simulate


def _inputs(*, intervening=False, opening_base=2, late_fee_currency=0, second_reservation=False):
    template = make_request(100, 2, 0, 0)
    bundle = template.order_bundle
    entry, = bundle.scheduled_commands
    entry = replace(entry, command=replace(entry.command, side=-1, reduce_only=True))
    cancel = replace(entry, command=OrderExecutionCommand(action='cancel', command_id=60, order_id=10),
                     event_id=260, source_id=260, economic_at=9, available_at=9, received_at=9)
    initial = bundle.recorded_reports[0]
    sale = replace(initial.operation, payload=(0, 1, 0, -1), economic_at=8, available_at=8,
                   price='105', fees=((0, 1, 700),))
    first = replace(initial, economic_at=8, available_at=8, received_at=14, price_ticks=105, operation=sale)
    delayed = replace(sale, operation_id=22, source_event_id=22, economic_at=10, available_at=15,
                      price='106', fees=((late_fee_currency, 1, 701),))
    past = replace(first, event_id=302, source_id=302, report_id=102, fill_id=102, economic_at=10,
                   available_at=15, received_at=30, price_ticks=106, operation=delayed)
    independent = FinancialOperation(40, 40, 'spot_fill', (0, 1, 0, -1), 13, 13, price='107',
                                     fees=((0, 1, 702),), definition_revision=1)
    profile = replace(bundle.profile, cancel_latency_ns=2)
    commands = (entry, cancel)
    if second_reservation:
        place = replace(entry.command, command_id=55, order_id=55, task_id=55, demand_count=1)
        commands += (replace(entry, command=place, event_id=255, source_id=255,
                             economic_at=13, available_at=13, received_at=13),)
    orders = replace(bundle, profile=profile, scheduled_commands=commands, recorded_reports=(first, past))
    cash = (*template.opening_balances, (0, 1, (opening_base, 0, 0, 0, 0, 0, 0)))
    return replace(template, as_of=35, order_bundle=orders, carry_bundle=CarryBundle(()), opening_balances=cash,
                   operations=(independent,) if intervening else ())


def _native_rows(native, table):
    return native.financial_audit_page_v1(table, 0, 32, 4096)['rows']


def test_late_spot_reduce_only_fill_cannot_sell_base_already_spent():
    clean = simulate(_inputs())
    assert balances(clean.native) == (309, 0, 0)
    rows = _native_rows(clean.native, 'account.operations')
    backed, = (row for row in rows if row['operation_id'] == 22)
    assert (backed['economic_at'], backed['available_at'], backed['base_count'], backed['price']) == (10, 15, -1, '106')

    with pytest.raises(ValueError, match='recorded spot reduce-only execution exceeds owned base') as failure:
        simulate(_inputs(intervening=True))
    stopped = failure.value.quantbt_financial_partial
    assert balances(stopped) == (310, 0, 0)
    fills = [r['operation_id'] for r in _native_rows(stopped, 'account.operations') if r['kind'] == 'SpotFill']
    assert fills == [21, 40]
    assert all(r['operation_id'] != 22 for r in _native_rows(stopped, 'account.cash_postings'))


def test_spot_reduce_only_accounts_for_the_base_fee_in_the_debit():
    clean = simulate(_inputs(opening_base=3, late_fee_currency=1))
    assert balances(clean.native) == (310, 0, 0)
    with pytest.raises(ValueError, match='recorded spot reduce-only execution exceeds owned base') as failure:
        simulate(_inputs(late_fee_currency=1))
    assert balances(failure.value.quantbt_financial_partial) == (204, 0, 1)


def test_late_spot_reduce_only_fill_cannot_spend_another_orders_reservation():
    with pytest.raises(ValueError, match='recorded spot reduce-only execution exceeds owned base') as failure:
        simulate(_inputs(second_reservation=True))
    stopped = failure.value.quantbt_financial_partial
    holdings = [(r['available'], r['reserved']) for r in _native_rows(stopped, 'account.terminal_balances')
                if r['currency'] == 1]
    assert holdings == [(0, 1)]


@pytest.mark.parametrize('intervening', (False, True), ids=('backed', 'base_already_spent'))
def test_spot_reduce_only_uses_actual_base_after_restore(intervening):
    full = _inputs(intervening=intervening)
    prefix_orders = replace(full.order_bundle, recorded_reports=full.order_bundle.recorded_reports[:1])
    root = FinancialExecutionRequestV1(financial=replace(full, as_of=14, order_bundle=prefix_orders))
    config = dict(execution_source='recorded_reports')
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, saved = NativeFinancialStreamSessionV2.restore(root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(),
                                                          caller_schema=CALLER_SCHEMA, **config)
    with owner:
        assert saved == CALLER_BYTES
        owner.append(FinancialExecutionRequestV1(financial=full), expected_generation=0)
        if intervening:
            with pytest.raises(ValueError, match='recorded spot reduce-only execution exceeds owned base'):
                _advance(owner)
            assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        else:
            assert _advance(owner) == [17, 30]
            result = owner.result(finalize=True)
            assert balances(result.native) == (309, 0, 0)
            assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 1
