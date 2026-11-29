"""Exercise V6 with original product exits and no submitted orders."""
from dataclasses import replace

import pytest

from .test_physical_action_expiry_receipts import _expiry_only_request
from .test_physical_action_receipts import _actions, _metrics, _run


def _all_expiry_request(horizon, *, cross):
    request, plan = _expiry_only_request(horizon, cross=cross)
    financial = request.financial
    bundle = replace(financial.order_bundle, scheduled_commands=(), recorded_reports=())
    products = financial.product_bundle
    expiry = next(row for row in products.events if row.event_id == 2003)
    payment = next(row for row in products.events if row.event_id == 2004)
    beta = (replace(expiry, event_id=2005, source_id=2005, payload=(1, 0, 2002, 1), received_at=33),
            replace(payment, event_id=2006, source_id=2006, payload=(2005, 5), received_at=23))
    products = replace(products, events=tuple(sorted((*products.events, *beta), key=lambda row: row.available_at)))
    return replace(request, financial=replace(financial, product_bundle=products, order_bundle=bundle)), plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('horizon', (29, 35))
def test_expiry_only_static_request_needs_no_artificial_order(cross, horizon):
    request, plan = _all_expiry_request(horizon, cross=cross)
    result = _run(request, plan).with_action_fx_basis(request)
    assert result.native.order_execution.order_count == result.native.order_execution.original_fill_count == 0
    claims = result.financial_audit_page('carry.products.claims', 0)['rows']
    assert [(r['account'], r['amount'], r['remaining']) for r in claims] == [(0, 20, 0), (1, 5, 0)]
    cash = result.financial_audit_page('account.terminal_balances', 0)['rows']
    assert [row['available'] for row in cash] == [1335, 0, 1104, 0]
    actions = tuple(_actions(result).values())
    assert [row['completion']['terminal_at_ns'] for row in actions] == [29, 33 if horizon == 35 else None]
    assert [row['reporting_net_count'] for row in actions] == [135, -96 if horizon == 35 else None]
    metrics = _metrics(result)
    assert [metrics[k] for k in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost', 'win_rate')] == (
        [1, 135, 1, 18, 1.] if horizon == 29 else [2, 39, 2, 18, .5])


@pytest.mark.parametrize('with_command', (False, True))
def test_static_v6_requires_actual_exit_ingress(with_command):
    request, plan = _all_expiry_request(35, cross=False)
    financial = request.financial
    if with_command:
        seed, _ = _expiry_only_request(35, cross=False)
        bundle = replace(financial.order_bundle, scheduled_commands=seed.financial.order_bundle.scheduled_commands)
        financial = replace(financial, order_bundle=bundle)
    else:
        products = financial.product_bundle
        financial = replace(financial, product_bundle=replace(products,
            events=tuple(row for row in products.events if row.kind not in ('expiry', 'payment'))))
    with pytest.raises(ValueError, match='recorded order exits or a dedicated linear expiry'):
        _run(replace(request, financial=financial), plan)
