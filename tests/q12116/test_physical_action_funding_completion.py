"""Check funding settlement clocks in recorded V6 closed action outcomes."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_receipts import _actions, _inputs, _metrics, _run


def _funding_request(horizon, *, cross, rate, revised_rate=None):
    request, plan = _inputs(horizon, cross=cross, with_fees=True)
    entitlement = CarryEvent(1001, 'funding_entitlement', (0, 0, 1), 3, 3, 1001, 0,
                             reference='100')
    payment = CarryEvent(1002, 'funding_payment', (1001,), 24, 24, 1002, 0,
                         received_at=30, rate=rate, causes=(1001,))
    events = (entitlement, payment)
    if revised_rate is not None:
        events += (CarryEvent(1003, 'funding_correction', (1002,), 26, 26, 1003, 0,
                              received_at=33, rate=revised_rate, causes=(1002,), revision=1),)
    events = tuple(event for event in events if event.available_at <= horizon)
    financial = request.financial
    return replace(request, financial=replace(financial,
        carry_bundle=replace(financial.carry_bundle, events=events))), plan


def _scoped(result, start, end):
    group = result.closed_outcomes(start_ns=start, end_ns=end)['closed_action']
    assert group['status'] == 'available', group
    values = {row['metric_id'].rsplit('.', 1)[-1]: row['value'] for row in group['metrics']}
    return tuple(values[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate'))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('rate,amount', (('0.004', 0), ('0.01', -1)), ids=('rounded-zero', 'paid'))
def test_funding_discharge_cannot_backdate_action_completion(cross, rate, amount):
    before = _run(*_funding_request(23, cross=cross, rate=rate))
    assert _actions(before)['alpha']['completion']['pending_obligation_ids'] == ['carry.entitlements:0:1001']
    assert _metrics(before)['win_rate'] is None

    at_payment = _run(*_funding_request(24, cross=cross, rate=rate))
    rows = at_payment.financial_audit_page('carry.funding_payments', 0)['rows']
    assert rows == [{'payment_id': 1002, 'entitlement': 1001, 'amount': amount, 'revision': 0}]
    operations = at_payment.financial_audit_page('account.operations', 0)['rows']
    assert [row['count'] for row in operations if row['kind'] == 'SettledCashflow'
            and row['channel'] == 'Funding'] == ([amount] if amount else [])
    native = at_payment.native.financial_action_receipt_frontier_v1()
    assert [(row[5], row[6]) for row in native['rows'] if row[1] == 1002] == ([(30, None)] if amount else [])
    assert _actions(at_payment)['alpha']['completion']['terminal_at_ns'] == (None if amount else 24)

    final = _run(*_funding_request(35, cross=cross, rate=rate))
    metrics = _metrics(final)
    assert (metrics['closed_count'], metrics['net_pnl'], metrics['allocated_fee'], metrics['win_rate']) == (2, amount, 5, .5)
    assert _actions(final)['alpha']['completion']['terminal_at_ns'] == (30 if amount else 24)
    assert _scoped(final, 24, 35) == (2, amount, 5, .5)
    assert _scoped(at_payment, 20, 24) == ((0, 0, 0, None) if amount else (1, 8, 2, 1.))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('revised_rate,amount,completion', (('0.003', 0, 24), ('0.01', -1, 33)),
                         ids=('zero-delta', 'monetary-delta'))
def test_funding_revision_preserves_the_original_zero_payment_clock(cross, revised_rate, amount, completion):
    result = _run(*_funding_request(35, cross=cross, rate='0.004', revised_rate=revised_rate))
    payment, = result.financial_audit_page('carry.funding_payments', 0)['rows']
    assert (payment['amount'], payment['revision']) == (amount, 1)
    native = result.native.financial_action_receipt_frontier_v1()
    assert [(row[1], row[5]) for row in native['rows'] if row[1] in (1002, 1003)] == (
        [(1003, 33)] if amount else [])
    assert _actions(result)['alpha']['completion']['terminal_at_ns'] == completion
    assert _scoped(result, 24, 35) == (2, amount, 5, .5)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('checkpoint_at', (23, 24), ids=('before-payment', 'after-payment'))
def test_rounded_zero_funding_discharges_after_restore_without_new_fills(cross, checkpoint_at):
    root, plan = _funding_request(checkpoint_at, cross=cross, rate='0.004')
    with NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, packet) as owner:
        suffix, _ = _funding_request(35, cross=cross, rate='0.004')
        owner.append(suffix, expected_generation=0)
        assert _advance(owner) == [31]
        final = owner.result(finalize=True)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        assert [row['completion']['terminal_at_ns'] for row in _actions(final).values()] == [24, 31]
        assert _scoped(final, 24, 35) == (2, 0, 5, .5)
