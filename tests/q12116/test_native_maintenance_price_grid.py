"""Admit maintenance reductions on the tradable grid and reconcile their fills."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_execution_rules import OrderExecutionDefinition
from quantbt.core.order_maintenance import maintenance_check

from .test_modeled_immediate_match_frontier import _command, _event, _fills, _quote, _request
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_partial_cancel import _order_state


def _grid_request(cross, upper, *, horizon=19, committed_risk=False):
    original = _request(cross, None, horizon=horizon)
    data = original.financial
    orders = data.order_bundle
    fee = OrderExecutionFee(currency=1, basis='quote_notional', rate='0.5', minimum_count=0)
    binding = replace(orders.instruments[0], maker_fees=(fee,), taker_fees=(fee,))
    definition = OrderExecutionDefinition(event_id=709, source_id=1000709, source_sequence=0,
        economic_at=6, available_at=6, received_at=12, display_alias='linear', price_tick_multiple=5,
        binding=replace(binding, definition_revision=2, lower_price_ticks=5, upper_price_ticks=upper))
    events = [_event(500, 8, 'mark', (0, 1000), reference='90'),
              _event(1705, 10, 'fx', (1, 1000), reference='3', received=13)]
    for event_id, at, order_id, size in ((703, 9, 103, 2), (711, 13, 104, 1)):
        events.append(maintenance_check(event_id=event_id, source_id=event_id + 1_000_000, source_sequence=0,
            at=at, account=0, symbol=0, order_id=order_id, task_id=order_id, command_id=order_id,
            maximum_lots=size, limit_ticks=100, causes=(500,)))
    market = (_quote(4, 11, -1, 1, 100), _quote(5, 15, -1, 1, 100))
    risk = replace(data.risk_request, frame=replace(data.risk_request.frame, marks=(
        replace(data.risk_request.frame.marks[0], value=90.),)))
    request = FinancialExecutionRequestV1(financial=replace(data, risk_request=risk,
        order_bundle=replace(orders, instruments=(binding,), scheduled_commands=(), definition_events=(definition,),
                            opportunities=tuple(row for row in market if row.available_at <= horizon)),
        opening_balances=((0, 1, (100, 0, 0, 0, 0, 0, 0)), (1, 1, (35, 0, 0, 0, 0, 0, 0))),
        opening_positions=((0, 0, 2, 100., 0), (1, 0, -1, 100., 0)),
        carry_bundle=replace(data.carry_bundle, events=tuple(row for row in events if row.available_at <= horizon))))
    if committed_risk:
        handshake = replace(request.handshake, required_capabilities=(
            *request.handshake.required_capabilities, 'financial_stream_committed_risk_report_v1'))
        request = replace(request, handshake=handshake)
    return request


def _working_grid_request(cross):
    request = _grid_request(cross, 103, horizon=9)
    data = request.financial
    orders = data.order_bundle
    working = _command(105, 7, 0, -1, 1, 100, reduce_only=True)
    return FinancialExecutionRequestV1(financial=replace(data,
        order_bundle=replace(orders, scheduled_commands=(working,)),
        carry_bundle=replace(data.carry_bundle, events=tuple(row for row in data.carry_bundle.events
                                                          if row.event_id == 500))))


def _market_grid_request(cross, empty):
    request = _grid_request(cross, 103)
    data = request.financial
    orders = data.order_bundle
    definition, = orders.definition_events
    if empty:
        definition = replace(definition, binding=replace(definition.binding, lower_price_ticks=101))
    row = _command(106, 9, 0, 1, 1, 100, tif='ioc')
    market = replace(row, command=replace(row.command, style='market', price_ticks=None))
    return FinancialExecutionRequestV1(financial=replace(data, risk_request=None,
        order_bundle=replace(orders, scheduled_commands=(market,), definition_events=(definition,),
                            opportunities=() if empty else (_quote(4, 11, 1, 1, 100),)),
        opening_balances=((0, 1, (100, 0, 0, 0, 0, 0, 0)), (1, 1, (50, 0, 0, 0, 0, 0, 0))),
        opening_positions=((1, 0, -1, 100., 0),), carry_bundle=replace(data.carry_bundle, events=())))


def _simulate(request):
    endpoint = QuantBTEndpoint.event_driven(input_mode='orders', backend='rust', profile='audit',
                                          accounting_backend='native_currency_v1')
    return endpoint.simulate(financial_request=request)


def _assert_grid_book(result, cross, *, committed_risk=False):
    assert _fills(result) == [(103, 0, 11, -1, '100'), (104, 0, 15, -1, '100')]
    assert _order_state(result, 103) == (1, 0, 'Terminal', 'None')
    assert 'IMMEDIATE_REMAINDER_CANCELED' in result.native.order_execution.report_reasons
    assert [(row['account'], row['available'], row['reserved'])
            for row in result.financial_audit_page('account.terminal_balances', 0)['rows']] == [(0, 0, 0), (1, 35, 0)]
    assert [(row['account'], row['lots'], row['realized_native_count'])
            for row in result.financial_audit_page('account.terminal_positions', 0)['rows']] == [(0, 0, 0), (1, -1, 0)]
    assert [(row['currency'], row['count'])
            for row in result.financial_audit_page('account.fees', 0)['rows']] == [(1, 50), (1, 50)]
    report = result.native.risk_summary()
    assert (report.get('actual_price_basis') == 'committed_carry_prices_v2') is committed_risk
    risk = report['actual']
    remaining_requirement = 45 * (3 if committed_risk else 2)
    assert [row['maintenance_margin'] for row in risk['units']] == [0, remaining_requirement]
    assert [row['eligible_collateral'] for row in risk['units']] == [0, remaining_requirement]
    if cross:
        pool, = risk['margin_pools']
        assert (pool['maintenance_margin'], pool['eligible_collateral'], pool['maintenance_shortfall']) == (
            remaining_requirement, remaining_requirement, 0)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('upper', (100, 103), ids=('aligned', 'unaligned-band'))
def test_maintenance_partial_fills_use_only_admissible_prices_for_fees(cross, upper):
    _assert_grid_book(_simulate(_grid_request(cross, upper)), cross)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('empty', (False, True), ids=('tradable-band', 'empty-grid'))
def test_market_admission_uses_an_executable_upper_bound(cross, empty):
    result = _simulate(_market_grid_request(cross, empty))
    assert _fills(result) == ([] if empty else [(106, 0, 11, 1, '100')])
    assert [row['count'] for row in result.financial_audit_page('account.fees', 0)['rows']] == ([] if empty else [50])
    assert [row['available'] for row in result.financial_audit_page('account.terminal_balances', 0)['rows']] == (
        [100, 50] if empty else [50, 50])
    if empty:
        assert 'NO_TRADABLE_PRICE_IN_BAND' in result.native.order_execution.report_reasons


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_maintenance_partial_and_the_unaligned_band_survive_restore(cross):
    root = _grid_request(cross, 103, horizon=12, committed_risk=True)
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        raw = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, caller = NativeFinancialStreamSessionV2.restore(root, raw,
        expected_sha256=sha256(raw).hexdigest(), caller_schema=CALLER_SCHEMA)
    with owner:
        assert caller == CALLER_BYTES
        assert owner.continuation_work()['inherited_nonzero_fills'] == 1
        owner.append(_grid_request(cross, 103, committed_risk=True), expected_generation=0)
        _advance(owner)
        _assert_grid_book(owner.result(finalize=True), cross, committed_risk=True)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 1
