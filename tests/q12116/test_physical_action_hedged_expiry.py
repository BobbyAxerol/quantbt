"""Reconcile opposite physical positions, payable settlement and fresh restore."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_expiry_admission import _all_expiry_request
from .test_physical_action_receipts import _actions, _metrics, _run


def _prefix(horizon, *, cross):
    request, plan = _all_expiry_request(35, cross=cross)
    data = request.financial
    operations = tuple(replace(row, payload=(1, 0, -1)) if row.operation_id == 41 else
                       replace(row, payload=(1, 1, 0, -95)) if row.operation_id == 51 else row
                       for row in data.operations if row.available_at <= horizon)
    carry = replace(data.carry_bundle, events=tuple(row for row in data.carry_bundle.events if row.available_at <= horizon))
    products = replace(data.product_bundle, events=tuple(row for row in data.product_bundle.events if row.available_at <= horizon))
    return replace(request, financial=replace(data, as_of=horizon, operations=operations,
                                              carry_bundle=carry, product_bundle=products)), plan


def _risk(result, cross):
    actual = result.native.risk_summary()['actual']
    assert [row['position_lots'] for row in actual['units']] == [[[0, 4]], [[0, -1]]]
    assert [row['gross_exposure'] for row in actual['units']] == [800, 200]
    if cross:
        pool, = actual['margin_pools']
        assert [pool[k] for k in ('gross_exposure', 'initial_margin', 'maintenance_margin')] == [1000, 100, 50]
    else:
        assert actual.get('margin_pools', []) == []


def _claims(result, horizon):
    claims = result.financial_audit_page('carry.products.claims', 0)['rows']
    assert [(r['account'], r['amount'], r['remaining']) for r in claims] == (
        [(0, 20, 20), (1, -5, -5)] if horizon == 16 else [(0, 20, 0), (1, -5, 0)])
    assert all(row['lots'] == 0 for row in result.financial_audit_page('account.terminal_positions', 0)['rows'])


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('final_at', (29, 35))
def test_opposite_physical_expiry_restores_payable_and_actual_fx(cross, final_at):
    horizons = (5, 10, 16, 19, 29, 35)
    prefixes = tuple(_prefix(horizon, cross=cross) for horizon in horizons if horizon <= final_at)
    root, plan = prefixes[0]
    requests = tuple(request for request, _ in prefixes)
    owner = NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan)
    for index, request in enumerate(requests):
        horizon = horizons[index]
        with owner:
            if index:
                assert owner.continuation_work()['inherited_nonzero_fills'] == (2, 2, 2, 2, 4)[index - 1]
                clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0)
                               for i in (50, 51)) if horizon == 29 else ()
                owner.append(request, financial_clocks=clocks, expected_generation=index - 1)
            callbacks = _advance(owner)
            assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == (2, 0, 0, 0, 2, 0)[index]
            result = owner.result(finalize=horizon == final_at)
            assert result.native.order_execution.original_fill_count == 0
            if horizon == 5:
                _risk(result, cross)
            if horizon in (16, 19):
                _claims(result, horizon)
            if horizon < final_at:
                assert result.closed_outcomes()['closed_action']['status'] == 'unavailable'
                checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            else:
                direct = _run(request, plan).with_action_fx_basis(request)
                result = result.with_action_fx_basis(requests)
                for name in ('account.operations', 'account.cash_postings', 'account.position_postings',
                             'account.terminal_positions', 'account.terminal_balances', 'carry.products.claims'):
                    assert result.financial_audit_page(name, 0)['rows'] == direct.financial_audit_page(name, 0)['rows']
                actions = tuple(_actions(result).values())
                assert [r['completion']['terminal_at_ns'] for r in actions] == [29, 33 if horizon == 35 else None]
                assert [r['reporting_net_count'] for r in actions] == [135, -106 if horizon == 35 else None]
                metrics = _metrics(result)
                assert [metrics[k] for k in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost', 'win_rate')] == (
                    [1, 135, 1, 18, 1.] if horizon == 29 else [2, 29, 2, 18, .5])
                if horizon == 35:
                    assert callbacks and set(callbacks) == {33}
        if horizon < final_at:
            owner, caller = NativeFinancialStreamSessionV2.restore(root, checkpoint,
                expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=CALLER_SCHEMA,
                execution_source='recorded_reports', outcome_plan=plan)
            assert caller == CALLER_BYTES
