"""Corrected linear expiry, funding and cash receipts on their physical owners."""
from dataclasses import replace

import pytest

from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_risk_observations import RECORDED_LINEAR_PRODUCT_RISK_CAPABILITY
from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile

from .test_physical_action_fx_receipts import _fx_inputs
from .test_physical_action_receipts import _actions, _metrics, _run


def _funded_request(horizon, *, cross, settle=True):
    source, plan = _fx_inputs(horizon, cross=cross)
    original = source.financial

    def observation(event, kind, payload, at, *, received=None, **fields):
        return CarryEvent(event, kind, payload, at, at, event, 0, received_at=received, **fields)

    def product(event, kind, payload, at, *, received=None, **fields):
        return ProductEvent(event, kind, payload, at, at, event, 0, received_at=received, **fields)

    carry = (
        observation(1001, 'funding_entitlement', (0, 0, 3), 6, reference='100'),
        observation(1002, 'funding_payment', (1001,), 7, received=13, rate='0.01', causes=(1001,)),
        observation(1003, 'fx', (1, 100), 9, received=11, reference='2.5', revision=2),
        observation(1005, 'funding_correction', (1002,), 10, received=15, rate='0.02', revision=1),
        observation(1004, 'fx', (1, 100), 22, received=24, reference='3', revision=3),
        observation(1006, 'fx', (1, 100), 26, reference='1', revision=4),
    )
    products = (product(2001, 'definition', (), 0, profile=ProductProfile(0, 'linear_future', 1, 1, 15, 16, 16, 16, 16)),
                product(2002, 'fixing', (0, 16, 16, 1), 16, value='105'))
    if settle:
        products += (product(2003, 'expiry', (0, 0, 2002, 1), 16, received=18),
                     product(2004, 'payment', (2003, 5), 19, received=21))
    conversions = (FinancialOperation(50, 50, 'spot_fill', (0, 1, 0, -87), 23, 23, price='3',
                    fees=((0, 1, 702),), definition_revision=1),
                   FinancialOperation(51, 51, 'spot_fill', (1, 1, 0, -105), 27, 27, price='1',
                    fees=((0, 1, 901),), definition_revision=1))
    alpha, beta = [replace(op, operation_id=op.operation_id + 10, source_event_id=op.source_event_id + 10)
                   for op in original.operations if op.kind == 'position_fill']
    setup = original.order_bundle
    entry, _, second = setup.scheduled_commands
    second = replace(second, economic_at=4, available_at=4, received_at=4)
    fill, revision, partial, _, beta_exit = setup.recorded_reports
    fill = replace(fill, operation=replace(fill.operation, fees=((1, 1, 700),)))
    revision = replace(revision, received_at=14)
    beta_exit = replace(beta_exit, economic_at=8, available_at=8,
                        operation=replace(beta_exit.operation, economic_at=8, available_at=8))
    cash = tuple((owner, currency, (count, 0, 0, 0, 0, 0, 0)) for owner in (0, 1)
                 for currency, count in ((0, 1000), (1, 100)))
    financial = replace(original, opening_balances=cash,
        operations=(alpha, beta, *(row for row in conversions if settle and row.available_at <= horizon)),
        order_bundle=replace(setup, scheduled_commands=(entry, second), recorded_reports=(fill, revision, partial, beta_exit)),
        carry_bundle=replace(original.carry_bundle, events=tuple(row for row in carry if row.available_at <= horizon)),
        product_bundle=ProductBundle(tuple(row for row in products if row.available_at <= horizon)))
    request = FinancialExecutionRequestV1(financial=financial)
    return replace(request, handshake=replace(request.handshake, required_capabilities=tuple(sorted({
        *request.handshake.required_capabilities, *source.handshake.required_capabilities,
    })))), plan


@pytest.mark.parametrize('horizon', (29, 35))
@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_expiry_funding_and_foreign_conversion_keep_actual_action_receipts(horizon, cross):
    request, plan = _funded_request(horizon, cross=cross)
    assert RECORDED_LINEAR_PRODUCT_RISK_CAPABILITY in request.handshake.required_capabilities
    result = _run(request, plan).with_action_fx_basis(request)
    actions = tuple(_actions(result).values())
    assert [row['completion']['terminal_at_ns'] for row in actions] == [29, 33 if horizon == 35 else None]
    assert [row['reporting_net_count'] for row in actions] == [60, -96 if horizon == 35 else None]
    assert [row['fx_basis_counts']['funding_count'] for row in actions] == [-14, 0]
    m = _metrics(result)
    assert (m['net_pnl'], m['allocated_fee'], m['allocated_funding_cost'], m['win_rate']) == (
        (60, 5, 14, 1.) if horizon == 29 else (-36, 12, 14, .5))
    terminal = result.financial_audit_page('account.terminal_balances', 0)['rows']
    assert [(r['account'], r['currency'], r['available']) for r in terminal] == [
        (0, 0, 1260), (0, 1, 0), (1, 0, 1104), (1, 1, 0)]
    actual = result.native.risk_summary()['actual']
    assert not actual['flags']['unavailable']
    assert [r['eligible_collateral'] for r in actual['units']] == [1260, 1104]
    if cross:
        assert actual['margin_pools'][0]['eligible_collateral'] == 2364


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_expired_open_position_cannot_use_the_old_trading_mark(cross):
    request, plan = _funded_request(17, cross=cross, settle=False)
    result = _run(request, plan)
    actual = result.native.risk_summary()['actual']
    assert actual['flags']['unavailable']
    assert actual['units'][0]['position_lots'] == [[0, 1]]
    assert actual['units'][0]['eligible_collateral'] is None
    assert actual['units'][1]['eligible_collateral'] is not None
    if cross:
        assert actual['margin_pools'][0]['eligible_collateral'] is None


def test_recorded_margin_refuses_unqualified_managed_product_before_execution():
    request, _ = _funded_request(35, cross=False)
    products = request.financial.product_bundle
    definition = products.events[0]
    component = replace(request.financial, product_bundle=replace(products,
        events=(replace(definition, profile=replace(definition.profile, kind='inverse_future')), *products.events[1:])))
    with pytest.raises(ValueError, match='ordinary linear futures expiry and payment'):
        FinancialExecutionRequestV1(financial=component)
