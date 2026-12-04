"""V6 closure follows the actual receipt of an owned lot amendment."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.core.outcome_source import OutcomeInvalid

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_partial_cancel import _metrics, _order_state, _partial_cancel
from .test_physical_action_receipts import _actions, _run


def _amended(horizon, *, cross, order_id=10, command_at=9, price_ticks=106, fill_revision=2):
    request, plan = _partial_cancel(35, cross=cross)
    financial = request.financial
    bundle = financial.order_bundle
    alpha, beta, _, _ = bundle.scheduled_commands
    first, other, final = bundle.recorded_reports
    edit = OrderExecutionCommand(
        command_id=60, action='amend', order_id=order_id, revision_id=2,
        demand_unit='lots', demand_count=2, price_ticks=price_ticks,
    )
    amend = replace(alpha, command=edit, event_id=160, source_id=160, economic_at=command_at,
                    available_at=command_at, received_at=command_at)
    operation = replace(final.operation, correlation_id=10, economic_at=12, available_at=12)
    final = replace(final, order_id=10, order_revision_id=fill_revision, economic_at=12,
                    available_at=12, received_at=15, operation=operation)
    bundle = replace(bundle, profile=replace(bundle.profile, amend_latency_ns=2),
                     scheduled_commands=tuple(row for row in (alpha, beta, amend) if row.available_at <= horizon),
                     recorded_reports=tuple(row for row in (first, other, final) if row.available_at <= horizon))
    return replace(request, financial=replace(financial, as_of=horizon, order_bundle=bundle)), plan


def _assert_account(result, *, received):
    assert result.native.order_execution.original_fill_count == 3
    assert _order_state(result, 10) == (2, 0, 'Terminal', 'None')
    positions = result.financial_audit_page('account.terminal_positions', 0)['rows']
    assert [row['lots'] for row in positions] == [0, 0]
    balances = result.financial_audit_page('account.terminal_balances', 0)['rows']
    assert [(row['available'], row['reserved']) for row in balances] == [(114, 0), (92, 0)]
    rows = result.native.financial_action_receipt_frontier_v1()['rows']
    amend, = (row for row in rows if row[3:6] == (10, 0, 17))
    assert (amend[-1] is not None) == received
    fills = result.financial_audit_page('account.operations', 0)['rows']
    final, = (row for row in fills if row['operation_id'] == 255)
    assert (final['lots'], final['price'], final['economic_at']) == (-1, '107', 12)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('horizon', (16, 17, 35))
def test_flat_action_waits_for_the_owned_amendment_receipt(cross, horizon):
    result = _run(*_amended(horizon, cross=cross))
    _assert_account(result, received=horizon >= 17)
    action = _actions(result)['alpha']['completion']
    assert action['terminal_at_ns'] == (17 if horizon >= 17 else None)
    if horizon == 16:
        pending, = action['pending_obligation_ids']
        assert pending.startswith('client-receipt:')
    expected = {16: [0, 0, 0, None], 17: [1, 14, 3, 1.0], 35: [2, 6, 6, 0.5]}
    assert _metrics(result.closed_outcomes()['closed_action']) == expected[horizon]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_rejected_amendment_keeps_original_terms_and_its_client_receipt(cross):
    result = _run(*_amended(35, cross=cross, price_ticks=1001, fill_revision=1))
    _assert_account(result, received=True)
    assert any(result.native.order_execution.report_reasons)
    assert _actions(result)['alpha']['completion']['terminal_at_ns'] == 17
    assert _metrics(result.closed_outcomes()['closed_action']) == [2, 6, 6, 0.5]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_pending_amendment_and_its_receipt_restore_separately(cross):
    root, plan = _amended(9, cross=cross)
    with NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan) as owner:
        _advance(owner)
        assert _order_state(owner.result(), 10) == (1, 1, 'PartiallyFilled', 'Amend')
        pending = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, pending) as owner:
        request, _ = _amended(16, cross=cross)
        owner.append(request, expected_generation=0)
        _advance(owner)
        _assert_account(owner.result(), received=False)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        awaiting_receipt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, awaiting_receipt) as owner:
        request, _ = _amended(35, cross=cross)
        owner.append(request, expected_generation=1)
        assert _advance(owner) == [17, 31]
        result = owner.result(finalize=True)
        _assert_account(result, received=True)
        assert _actions(result)['alpha']['completion']['terminal_at_ns'] == 17
        assert _metrics(result.closed_outcomes()['closed_action']) == [2, 6, 6, 0.5]
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0


@pytest.mark.parametrize('changes', ({'order_id': 999}, {'command_at': 3}))
def test_amendment_requires_an_earlier_owned_placement(changes):
    with pytest.raises(OutcomeInvalid, match='amendment requires the earlier declared reduce-only placement'):
        _run(*_amended(35, cross=False, **changes))
