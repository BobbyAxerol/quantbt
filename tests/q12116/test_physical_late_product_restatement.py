"""A late recorded fill revises only the outstanding linear-expiry claim."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_risk_observations import RECORDED_LINEAR_PRODUCT_RESTATEMENT_CAPABILITY
from quantbt.core.product_lifecycle import ProductEvent

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_product_funding import _funded_request
from .test_physical_action_receipts import _actions, _metrics, _run


def request_at(horizon, *, cross, overpaid, authorized=True, include_correction=True):
    template, plan = _funded_request(35, cross=cross)
    financial = template.financial
    bundle = financial.order_bundle
    fill, revision, partial, beta = bundle.recorded_reports
    old_position_owners = financial.operations[:2]
    alpha_conversion, beta_conversion = financial.operations[2:]
    alpha_conversion = replace(alpha_conversion, economic_at=26, available_at=26,
                                payload=(0, 1, 0, -(87 if overpaid else 90)))
    original = revision.operation
    revised = replace(original, available_at=22, causation_id=2050 if authorized else None,
                      replacement=replace(original.replacement, available_at=22))
    revision = replace(revision, available_at=22, received_at=24, operation=revised)
    definition, fixing, expiry, first = financial.product_bundle.events
    fixing = replace(fixing, value='105' if overpaid else '108')
    first = replace(first, payload=(2003, 8 if overpaid else 5))
    auth = ProductEvent(2050, 'authorize_fill_restatement_v3', (revised.operation_id,), 22, 22, 2050, 0)
    final = ProductEvent(2051, 'payment', (2003, 3), 25, 25, 2051, 0, received_at=28)
    products = [definition, fixing, expiry, first]
    reports = [fill, partial, beta]
    if include_correction:
        reports.append(revision)
        if authorized:
            products += [auth, final]
    carry = tuple(replace(event, economic_at=27, available_at=27) if event.event_id == 1006 else event
                  for event in financial.carry_bundle.events)
    financial = replace(financial, as_of=horizon,
        operations=tuple(op for op in (*old_position_owners, alpha_conversion, beta_conversion)
                         if op.available_at <= horizon),
        order_bundle=replace(bundle, recorded_reports=tuple(row for row in reports if row.available_at <= horizon)),
        carry_bundle=replace(financial.carry_bundle, events=tuple(row for row in carry if row.available_at <= horizon)),
        product_bundle=replace(financial.product_bundle, events=tuple(row for row in products if row.available_at <= horizon)))
    request = FinancialExecutionRequestV1(financial=financial)
    return replace(request, handshake=replace(request.handshake, required_capabilities=tuple(sorted({
        *request.handshake.required_capabilities, *template.handshake.required_capabilities,
    })))), plan


def _rows(result, table):
    return result.financial_audit_page(table, 0)['rows']


def _balances(result):
    return {(row['account'], row['currency']): tuple(row[key] for key in ('available','reserved','receivable','payable'))
            for row in _rows(result, 'account.terminal_balances')}


def _claim(result):
    row, = _rows(result, 'carry.products.claims')
    return row['amount'], row['remaining'], row['revision']


def _assert_terminal(result, *, overpaid, cross):
    operations = [r for r in _rows(result, 'account.operations') if r['parent_row'] is None]
    model, = [r for r in operations if r['kind'] == 'ModeledSettlementRevisionV3']
    expiry, = [r for r in operations if r['kind'] == 'PositionSettlement']
    payments = [r for r in operations if r['kind'] in ('SettleReceivable','SettlePayable')]
    before, total, first = (10, 5, 8) if overpaid else (16, 8, 5)
    assert (expiry['payout_count'], expiry['economic_at']) == (before, 16)
    assert (model['settlement_operation_id'], model['settlement_id'], model['available_at']) == (expiry['operation_id'], 2003, 22)
    assert (model['previous_total'], model['revised_total'], model['previous_remaining'], model['revised_remaining']) == (
        before, total, before-first, total-first)
    assert [(p['kind'],p['count'],p['economic_at']) for p in payments] == [
        ('SettleReceivable',first,19), ('SettlePayable' if overpaid else 'SettleReceivable',3,25)]
    assert _claim(result) == (total, 0, 1)
    assert [(row['entitlement_id'],row['lots']) for row in _rows(result, 'carry.entitlements')] == [(1001, 3)]
    assert [(row['amount'],row['revision']) for row in _rows(result,'carry.funding_payments')] == [(-6, 1)]
    assert _balances(result) == {(0,0):(1260 if overpaid else 1269,0,0,0),(0,1):(0,0,0,0),
                                 (1,0):(1104,0,0,0),(1,1):(0,0,0,0)}
    actual = result.native.risk_summary()['actual']
    assert not actual['flags']['unavailable']
    assert [row['eligible_collateral'] for row in actual['units']] == [1260 if overpaid else 1269, 1104]
    if cross:
        assert actual['margin_pools'][0]['eligible_collateral'] == (2364 if overpaid else 2373)
    actions = _actions(result)
    assert [actions[key]['completion']['terminal_at_ns'] for key in ('alpha','beta')] == [32,33]
    assert [actions[key]['reporting_net_count'] for key in ('alpha','beta')] == [60 if overpaid else 69,-96]
    metrics = _metrics(result)
    assert [metrics[key] for key in ('closed_count','net_pnl','allocated_fee','allocated_funding_cost','win_rate')] == [
        2, -36 if overpaid else -27, 12, 14, .5]
    interval = result.closed_outcomes(start_ns=33,end_ns=35)['closed_action']
    scoped = {row['metric_id'].rsplit('.',1)[-1]: row['value'] for row in interval['metrics']}
    assert interval['status'] == 'available'
    assert interval['contract']['baseline_equity'] == (2364 if overpaid else 2373)
    assert [scoped[key] for key in ('closed_count','net_pnl','allocated_fee','allocated_funding_cost','win_rate')] == [
        1, -96, 7, 0, 0.]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated','cross'))
@pytest.mark.parametrize('overpaid', (False, True), ids=('receivable','payable'))
def test_late_futures_correction_preserves_original_funding_and_payments(cross, overpaid):
    request, plan = request_at(35,cross=cross,overpaid=overpaid)
    assert RECORDED_LINEAR_PRODUCT_RESTATEMENT_CAPABILITY in request.handshake.required_capabilities
    result = _run(request,plan).with_action_fx_basis(request)
    _assert_terminal(result,overpaid=overpaid,cross=cross)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated','cross'))
def test_late_correction_without_authority_keeps_the_original_native_book(cross):
    request, plan = request_at(22,cross=cross,overpaid=False,include_correction=False)
    original = _run(request,plan)
    assert _claim(original) == (16,11,0)
    candidate, plan = request_at(22,cross=cross,overpaid=False,authorized=False)
    with pytest.raises(ValueError,match='UnsupportedCorrection') as caught:
        _run(candidate,plan)
    failure = caught.value.quantbt_financial_partial
    assert failure.financial_audit_page_v1('account.terminal_balances',0,8,256)['rows'] == _rows(original,'account.terminal_balances')
    assert failure.financial_audit_page_v1('account.terminal_positions',0,8,256)['rows'] == _rows(original,'account.terminal_positions')
    assert failure.order_execution.correction_count == 0


@pytest.mark.parametrize('cross', (False, True), ids=('isolated','cross'))
@pytest.mark.parametrize('horizon', (31,32))
def test_settled_late_claim_requires_actual_account_receipt_to_close(cross, horizon):
    request, plan = request_at(horizon,cross=cross,overpaid=True)
    result = _run(request,plan).with_action_fx_basis(request)
    assert _claim(result) == (5,0,1)
    assert [_balances(result)[account,0][0] for account in (0,1)] == [1260,1104]
    actions = _actions(result)
    assert [actions[key]['completion']['terminal_at_ns'] for key in ('alpha','beta')] == [
        32 if horizon == 32 else None, None]
    for action in actions.values():
        if action['completion']['terminal_at_ns'] is None:
            pending = action['completion']['pending_obligation_ids']
            assert len(pending) == 1 and pending[0].startswith('client-receipt:')
    metrics = _metrics(result)
    assert [metrics[key] for key in ('closed_count','net_pnl','allocated_fee','win_rate')] == (
        [1,60,5,1.] if horizon == 32 else [0,0,0,None])


@pytest.mark.parametrize('cross', (False, True), ids=('isolated','cross'))
def test_partial_payment_claim_restore_keeps_receipts_and_no_financial_replay(cross):
    requests, plans = zip(*(request_at(h,cross=cross,overpaid=True) for h in (19,23,31,35)), strict=True)
    root = requests[0]
    plan = plans[0]
    owner = NativeFinancialStreamSessionV2(root,execution_source='recorded_reports',outcome_plan=plan)
    for i, request in enumerate(requests):
        with owner:
            if i:
                assert owner.continuation_work()['inherited_nonzero_fills'] == (5,5,7)[i-1]
                clocks = tuple(FinancialInputClockV2(operation_id=k,source_id=k,source_sequence=0)
                               for k in (50,51)) if i == 2 else ()
                owner.append(request,financial_clocks=clocks,expected_generation=i-1)
            _advance(owner)
            assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == (5,0,2,0)[i]
            result = owner.result(finalize=i == 3)
            assert _claim(result) == ((10,2,0),(5,-3,1),(5,0,1),(5,0,1))[i]
            if i < 3:
                checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA,caller_state=CALLER_BYTES)
            else:
                result = result.with_action_fx_basis(requests)
                _assert_terminal(result,overpaid=True,cross=cross)
        if i < 3:
            owner, caller = NativeFinancialStreamSessionV2.restore(root,checkpoint,expected_sha256=sha256(checkpoint).hexdigest(),
                caller_schema=CALLER_SCHEMA,execution_source='recorded_reports',outcome_plan=plan)
            assert caller == CALLER_BYTES
