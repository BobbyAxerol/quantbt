"""An actual linear expiry can close an action without a separate exit order."""
from dataclasses import replace

import pytest

from .test_physical_action_product_funding import _funded_request
from .test_physical_action_receipts import _actions, _metrics, _run


def _expiry_only_request(horizon, *, cross, expiry_receipt=18, has_position=True):
    request, plan = _funded_request(horizon, cross=cross)
    financial = request.financial
    orders = financial.order_bundle
    orders = replace(orders,
        scheduled_commands=tuple(row for row in orders.scheduled_commands if row.command.account == 1),
        recorded_reports=tuple(row for row in orders.recorded_reports if row.order_id == 40))
    carry = financial.carry_bundle
    funding_ids = (1001, 1002, 1005)
    carry = replace(carry, events=tuple(replace(row, payload=(0, 0, 4)) if row.event_id == 1001 else row
        for row in carry.events if has_position or row.event_id not in funding_ids))
    products = financial.product_bundle
    products = replace(products, events=tuple(
        replace(row, received_at=expiry_receipt) if row.event_id == 2003 else
        replace(row, payload=(2003, 20)) if row.event_id == 2004 else row
        for row in products.events if has_position or row.event_id != 2004))
    operations = tuple(replace(row, payload=(0, 1, 0, -112 if has_position else -100))
        if row.operation_id == 50 else row
        for row in financial.operations if has_position or row.operation_id != 40)
    return replace(request, financial=replace(financial, order_bundle=orders, carry_bundle=carry,
                                              product_bundle=products, operations=operations)), plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('horizon', (29, 35))
def test_full_expiry_closes_its_actual_action_without_an_exit_order(cross, horizon):
    request, plan = _expiry_only_request(horizon, cross=cross)
    result = _run(request, plan).with_action_fx_basis(request)
    alpha, beta = _actions(result).values()
    assert result.native.order_execution.original_fill_count == 1
    assert alpha['completion']['terminal_at_ns'] == 29
    assert (alpha['reporting_net_count'], alpha['fx_basis_counts']['funding_count']) == (135, -18)
    assert beta['completion']['terminal_at_ns'] == (33 if horizon == 35 else None)
    balances = result.financial_audit_page('account.terminal_balances', 0)['rows']
    assert [row['available'] for row in balances] == [1335, 0, 1104, 0]
    metrics = _metrics(result)
    assert [metrics[k] for k in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost', 'win_rate')] == (
        [1, 135, 1, 18, 1.] if horizon == 29 else [2, 39, 8, 18, .5])


@pytest.mark.parametrize('horizon', (29, 35))
def test_unreceived_full_expiry_keeps_action_open_after_fx_has_arrived(horizon):
    request, plan = _expiry_only_request(horizon, cross=True, expiry_receipt=34)
    result = _run(request, plan).with_action_fx_basis(request)
    alpha = _actions(result)['alpha']
    assert alpha['completion']['terminal_at_ns'] == (34 if horizon == 35 else None)
    assert alpha['reporting_net_count'] == (135 if horizon == 35 else None)
    pending = alpha['completion']['pending_obligation_ids']
    if horizon == 29:
        assert pending[0].startswith('client-receipt:')
        assert pending[1] == 'orders:no-received-monetary-exit'
    else:
        assert not pending


def test_expiry_report_without_an_actual_position_is_not_a_closed_outcome():
    request, plan = _expiry_only_request(35, cross=False, has_position=False)
    result = _run(request, plan).with_action_fx_basis(request)
    alpha = _actions(result)['alpha']
    assert alpha['completion']['pending_obligation_ids'] == ['orders:no-received-monetary-exit']
    assert _metrics(result)['closed_count'] == 1
