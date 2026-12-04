"""Actual IOC/FOK fills stay inside the native arrival matching attempt."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee, OrderExecutionInstrument,
    OrderExecutionOpportunity, OrderExecutionProfile, OrderExecutionScheduledCommand,
)
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.order_risk_observations import OrderRiskObservationPlanV2
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, CrossMarginRiskProfileV1, MarginParameters,
    RiskFrame, RiskProfile, RiskRequest,
)

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_partial_cancel import _order_state


def _command(identity, at, account, side, lots, limit, *, tif='gtc', reduce_only=False):
    command = OrderExecutionCommand(command_id=identity, order_id=identity, task_id=identity,
        revision_id=1, action='place', account=account, symbol=0, side=side, style='limit',
        price_ticks=limit, tif=tif, demand_unit='lots', demand_count=lots, reduce_only=reduce_only, post_only=False)
    return OrderExecutionScheduledCommand(command=command, event_id=10_000+identity, source_id=20_000+identity,
        source_sequence=0, economic_at=at, available_at=at, received_at=at)


def _quote(identity, at, side, lots, price, *, microstep=0):
    return OrderExecutionOpportunity(event_id=30_000+identity, source_id=40_000+identity, source_sequence=0,
        economic_at=at, available_at=at, received_at=at, liquidity_id=identity, symbol=0,
        side=side, price_ticks=price, lots=lots, role='taker', maximum_age_ns=0, microstep=microstep)


def _event(identity, at, kind, payload, *, reference='0', rate='0', received=None, causes=()):
    return CarryEvent(identity, kind, payload, at, at, identity+1_000_000, 0,
        reference=reference, rate=rate, received_at=at if received is None else received, causes=causes)


def _request(cross, replacement_price, *, horizon=18, tif=None, replacement_lots=1):
    fx = tuple(FinancialPrice(value, 0, 0, revision=1, maximum_age_ns=1000) for value in (1., 2.))
    marks = (FinancialPrice(100., 0, 0, revision=1, maximum_age_ns=1000),)
    collateral = tuple(CollateralSchedule(i, (CollateralTier(None, 1.),)) for i in (0, 1))
    profiles = []
    for account in (0, 1):
        data = dict(account=account, profile_id=1, revision=1, effective_at=0, available_at=0,
                    maximum_age_ns=1000, collateral=collateral, margin=MarginParameters(.5, .5))
        profiles.append(CrossMarginRiskProfileV1(pool_id=77, **data) if cross else RiskProfile(method='gross', **data))
    risk = RiskRequest(RiskFrame(0, 0, fx, marks), tuple(profiles))
    report_risk = replace(risk, frame=replace(risk.frame, as_of=horizon,
        marks=(replace(marks[0], value=60., economic_at=8, available_at=8),)))
    commands = (_command(101, 2, 0, 1, 4, 100), _command(102, 4, 1, -1, 1, 100))
    events = (
        _event(500, 8, 'mark', (0, 1000), reference='60'),
        _event(1701, 8, 'funding_entitlement', (0, 0, 4), reference='100'),
        _event(1702, 8, 'funding_entitlement', (1, 0, -1), reference='100'),
        _event(1703, 10, 'funding_payment', (1701,), rate='0.10', received=14, causes=(1701,)),
        _event(1704, 10, 'funding_payment', (1702,), rate='0.10', received=14, causes=(1702,)),
        _event(1705, 10, 'fx', (1, 1000), reference='3', received=13),
    )
    if tif is None:
        for identity, at, account, order, lots, limit in ((703, 9, 0, 103, 2, 48), (711, 12, 1, 104, 1, 60)):
            events += (maintenance_check(event_id=identity, source_id=identity+1_000_000, source_sequence=0,
                at=at, account=account, symbol=0, order_id=order, task_id=order, command_id=order,
                maximum_lots=lots, limit_ticks=limit, causes=(500,)),)
    else:
        commands += (_command(103, 9, 0, -1, 2, 48, tif=tif, reduce_only=True),)
    market = (_quote(1, 5, 1, 4, 100), _quote(2, 7, -1, 1, 100),
              _quote(4, 11, -1, 1, 50), _quote(5, 14, 1, 1, 60))
    if replacement_price is not None:
        market += (_quote(91, 11, -1, replacement_lots, replacement_price, microstep=1),
                   _quote(92, 13, -1, 2, 51))
    fee = OrderExecutionFee(currency=1, basis='quote_notional', rate='0', minimum_count=1)
    binding = OrderExecutionInstrument(symbol=0, definition_revision=1, kind='position', instrument=0,
        price_quantum='1', quantity_quantum='1', minimum_lots=1, maximum_lots=100,
        minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000,
        maker_fees=(fee,), taker_fees=(fee,))
    profile = OrderExecutionProfile(revision=1, maximum_orders=32, maximum_reports_per_order=64,
        maximum_commands_per_callback=8, submit_latency_ns=2, cancel_latency_ns=2, amend_latency_ns=0, feedback_latency_ns=3)
    orders = OrderExecutionBundle(profile=profile, instruments=(binding,), scheduled_commands=commands,
        opportunities=tuple(row for row in market if row.available_at <= horizon),
        initial_risk=risk, risk_observation_plan=OrderRiskObservationPlanV2())
    raw = FinancialReplayRequest(accounts=(0, 1), currencies=(FinancialCurrency('1'), FinancialCurrency('1')),
        instruments=(FinancialInstrument(1, '1'),), operations=(), as_of=horizon, reporting_currency=0,
        fx=fx, marks=marks, risk_request=report_risk, order_bundle=orders, retention='audit', admission='model_proposal',
        maximum_operations=1024, opening_balances=((0, 1, (218, 0, 0, 0, 0, 0, 0)),
            (1, 0, (10, 0, 0, 0, 0, 0, 0)), (1, 1, (47, 0, 0, 0, 0, 0, 0))),
        carry_bundle=CarryBundle(tuple(row for row in events if row.available_at <= horizon), maximum_events=1024))
    audit = FinancialAuditPlanV1(opening_at=0, maximum_operations=1024, maximum_cash_postings=4096,
        maximum_position_postings=4096, maximum_state_cells=4096, maximum_auxiliary_rows=16384)
    return FinancialExecutionRequestV1(financial=FinancialAuditedReplayRequestV2.from_financial(raw, audit_plan=audit))


def _fills(result):
    rows = result.financial_audit_page('account.operations', 0)['rows']
    return [(row['correlation_id'], row['account'], row['economic_at'], row['lots'], row['price'])
            for row in rows if row['kind']=='PositionFill' and row['parent_row'] is None]


def _assert_maintenance_book(result, cross, replacement_price):
    expected = [(101, 0, 5, 4, '100'), (102, 1, 7, -1, '100')]
    close_price = 50 if replacement_price is None else replacement_price
    if close_price >= 48:
        expected.append((103, 0, 11, -1, str(close_price)))
    if cross:
        expected.append((104, 1, 14, 1, '60'))
    assert _fills(result) == expected
    assert _order_state(result, 103) == (int(close_price >= 48), 0, 'Terminal', 'None')
    balances = result.financial_audit_page('account.terminal_balances', 0)['rows']
    cash = {(row['account'], row['currency']): (row['available'], row['reserved']) for row in balances}
    assert cash[0, 1] == (177 if close_price < 48 else 76+close_price, 0)
    assert cash[1, 0] == (10, 0)
    assert cash[1, 1] == ((95 if cross else 56), 0)
    positions = result.financial_audit_page('account.terminal_positions', 0)['rows']
    assert [(row['lots'], row['realized_native_count']) for row in positions] == [
        (4, 0) if close_price < 48 else (3, close_price-100), (0, 40) if cross else (-1, 0)]
    fees = result.financial_audit_page('account.fees', 0)['rows']
    assert [(row['currency'], row['count']) for row in fees] == [(1, 1)] * len(expected)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('replacement_price', (None, 45, 49), ids=('original', 'withdrawal', 'eligible-replacement'))
def test_maintenance_ioc_finishes_at_arrival_and_releases_its_pool(cross, replacement_price):
    with NativeFinancialStreamSessionV2(_request(cross, replacement_price)) as owner:
        _advance(owner)
        result = owner.result(finalize=True)
        _assert_maintenance_book(result, cross, replacement_price)
        if replacement_price == 45:
            assert 'NO_ELIGIBLE_IMMEDIATE_LIQUIDITY' in result.native.order_execution.report_reasons


@pytest.mark.parametrize('tif,price,lots,expected', (
    ('ioc', 45, 1, []), ('ioc', 49, 1, [(103, 0, 11, -1, '49')]),
    ('fok', 45, 1, []), ('fok', 49, 1, []), ('fok', 49, 2, [(103, 0, 11, -2, '49')]),
    ('gtc', 45, 1, [(103, 0, 13, -2, '51')]),
))
def test_public_static_tif_uses_only_its_eligible_shared_capacity(tif, price, lots, expected):
    endpoint = QuantBTEndpoint.event_driven(input_mode='orders', backend='rust', profile='audit',
                                          accounting_backend='native_currency_v1')
    result = endpoint.simulate(financial_request=_request(False, price, tif=tif, replacement_lots=lots))
    assert [row for row in _fills(result) if row[0]==103] == expected
    assert _order_state(result, 103)[1:3] == (0, 'Terminal')


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_pending_ioc_restores_without_a_late_fill(cross):
    request = _request(cross, 45, horizon=9)
    with NativeFinancialStreamSessionV2(request) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, caller = NativeFinancialStreamSessionV2.restore(request, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA)
    with owner:
        assert caller == CALLER_BYTES
        assert owner.continuation_work()['inherited_nonzero_fills'] == 2
        owner.append(_request(cross, 45), expected_generation=0)
        _advance(owner)
        _assert_maintenance_book(owner.result(finalize=True), cross, 45)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == int(cross)
