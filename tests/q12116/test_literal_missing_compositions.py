"""Tiny literal financial compositions; QuantBT remains the only account owner."""
from dataclasses import replace
from decimal import Decimal
import importlib
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageResource, PackageTrade


@pytest.fixture
def helpers(monkeypatch):
    root = Path(__file__).resolve().parents[2]
    for folder in ('liquidity_q12109', 'packages_q12111', 'orders_q12108'):
        monkeypatch.syspath_prepend(str(root / 'tests' / folder))
    return tuple(importlib.import_module(name) for name in
        ('test_public_depth', 'test_public_packages', 'test_public_hedge', 'test_public_recorded_reports'))


def market_request(helpers):
    depth, package, _, _ = helpers
    fee = OrderExecutionFee(currency=1, basis='base_quantity', rate='0.5', minimum_count=0)
    instruments = (package.instrument(0, 1, 0, fees=(fee,)), package.instrument(1, 1, 0))
    market = replace(package.command(0, 0, 1, 1_000_000, unit='quote_notional', price=11, tif='ioc'),
        style='market', price_ticks=None)
    nodes = (PackageTrade(node_id=1, command=market),
        PackageTrade(node_id=2, command=package.command(1, 1, -1, 100_000, price=10), after=(1,),
            resource=PackageResource(from_node=1, account=0, currency=1, maximum_count=100_000)))
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2, deadline_at=90,
        policy='sequential', locus='native', nodes=nodes)
    value = package.request((plan,), instruments, ())
    first = depth.book_event(1, 1, levels=((-1, 10, 10000), (-1, 11, 20000)))
    liquidity = replace(depth.request([first], []).order_bundle.liquidity_bundle,
        events=(first, replace(depth.book_event(2, 1, levels=((1, 10, 100000),)), symbol=1)))
    return replace(value, order_bundle=replace(value.order_bundle, liquidity_bundle=liquidity))


def principal_request():
    operations = tuple(FinancialOperation(i, i, kind, (0, 0, counts), i, i)
        for i, kind, counts in ((1, 'repay', 10000), (2, 'pay_interest', 500)))
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency('0.01', principal_limit=20000),),
        operations=operations, as_of=3, reporting_currency=0,
        fx=(FinancialPrice(1, 0, 0, maximum_age_ns=10),),
        opening_balances=((0, 0, (15000, 0, 0, 10000, 500, 0, 0)),), retention='audit',
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(1, 2)))


def late_request(helpers, retry):
    _, _, _, recorded = helpers
    fact = recorded.fact(1000, 10, 3, fees=((0, 10, 777),))
    first = recorded.report(100, 10, 3, mode='incremental', operation=fact, received=30)
    reports = (first, replace(first, event_id=12, source_id=212)) if retry else (first,)
    cancel = OrderExecutionCommand(command_id=20, action='cancel', order_id=10)
    return recorded.request(lots=10, reports=reports, mode='incremental', decisions=(27, 31, 36),
        commands=(recorded.scheduled(recorded.place(10)), recorded.scheduled(cancel, event=2, at=20)))


def ratio_request(helpers):
    _, _, hedge, _ = helpers
    value = hedge.hedge_request(locus='native'); bundle = value.order_bundle
    plan = bundle.package_bundle.plans[0]; mandate = plan.hedge
    factor = replace(mandate.factor, fx_d1=(0, 0.8, 0))
    plan = replace(plan, nodes=(replace(plan.nodes[0], command=replace(plan.nodes[0].command, demand_count=100)), plan.nodes[1]),
        hedge=replace(mandate, factor=factor, exposure_per_lot=1, maximum_lots=500))
    definitions = tuple(replace(item, quantity_quantum='1') for item in bundle.instruments)
    opportunities = tuple(replace(item, lots=lots) for item, lots in zip(bundle.opportunities[:2], (63, 1000), strict=True))
    return replace(value, instruments=(FinancialInstrument(0, '1'),),
        opening_balances=((0, 0, (200_000_000, 0, 0, 0, 0, 0, 0)),),
        order_bundle=replace(bundle, instruments=definitions, opportunities=opportunities, scheduled_commands=(),
            package_bundle=PackageExecutionBundle(plans=(plan,))))


class ReceivedObserver:
    def __init__(self):
        self.views = []

    def on_order_event(self, context):
        self.views.append((context.received_at, context.known_balance_count(0, 1),
            tuple(context.observations.received_report_ids.tolist())))


def endpoint(mode='orders'):
    return QuantBTEndpoint.event_driven(input_mode=mode, profile='audit', backend='rust', accounting_backend='native_currency_v1')


def test_market_quote_base_fee_funds_next_leg_only_with_net_actual(helpers):
    value = market_request(helpers)
    result = endpoint().simulate(financial_request=value)
    output = result.native.order_execution
    mask = output.report_codes.reshape(-1, 2)[:, 0] == 3
    assert output.report_fill_delta_lots[mask].tolist() == [10000, 20000, 15000]
    assert output.report_fee_counts.tolist() == [5000, 10000]
    balances = helpers[1].balances(result)
    assert balances[(0, 0)][0] == 830000 and balances[(0, 1)][0] == 0
    assert result.nav == 83
    assert value.order_bundle.package_bundle.plans[0].nodes[0].command.style == 'market'


def test_explicit_principal_then_interest_keeps_each_payment_NAV():
    value = principal_request()
    result = QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1', report_level='audit').simulate(financial_request=value)
    assert result.nav == 45
    assert result.native.balance_counts.tolist() == [4500, 0, 0, 0, 0, 0, 0]
    meta = result.native.posting_metadata.reshape(-1, 7)
    counts = result.native.posting_counts.reshape(-1, 2)
    assert [(int(row[0]), int(row[-1]), int(before), int(after)) for row, (before, after) in zip(meta, counts, strict=True)] == [
        (1, 0, 15000, 5000), (1, 3, 10000, 0), (2, 0, 5000, 4500), (2, 4, 500, 0)]
    cash, principal, interest = Decimal('150'), Decimal('100'), Decimal('5')
    assert cash - principal - interest == 45
    assert (cash - principal) - interest == 45


@pytest.mark.parametrize('retry', [False, True])
def test_fill_before_cancel_received_after_ack_is_real_and_retry_idempotent(helpers, retry):
    value = late_request(helpers, retry); policy = ReceivedObserver()
    result = endpoint('strategy').simulate(financial_request=value, strategy=policy)
    output = result.native.order_execution
    assert output.original_fill_count == 1 and output.correction_count == 0
    assert output.report_fee_counts.tolist() == [10]
    assert result.nav == pytest.approx(999.9, abs=1e-8, rel=0)
    balances = helpers[3].balances(result.native)
    assert balances[(0, 0)] == (96990, 0, 0, 0, 0, 0, 0)
    assert balances[(0, 1)] == (300, 0, 0, 0, 0, 0, 0)
    codes, times = output.report_codes.reshape(-1, 2), output.report_times.reshape(-1, 3)
    assert [(int(t[0]), int(t[2])) for code, t in zip(codes, times, strict=True) if code[0] == 7] == [(24, 26)]
    assert [(int(t[0]), int(t[2])) for code, t in zip(codes, times, strict=True) if code[0] == 3] == [(10, 30)]
    assert next(row[1] for row in policy.views if row[0] == 27) == 0
    assert next(row[1] for row in policy.views if row[0] == 31) == 300


def test_partial_primary_sixty_three_ratio_point_eight_is_floored_not_requested(helpers):
    value = ratio_request(helpers)
    result = endpoint().simulate(financial_request=value)
    output = result.native.order_execution.packages
    legs = helpers[1].rows(output, 'leg_values')
    assert legs[0]['requested_count'] == 100 and legs[0]['actual_fill_lots'] == 63
    assert legs[1]['actual_fill_lots'] == 50 and legs[1]['attempts'] == 1
    assert result.native.position_lots.tolist() == [-50]
    assert helpers[1].rows(output, 'package_risk')[0]['actual_residual'] == pytest.approx(0.4, abs=1e-12, rel=0)
    assert not helpers[1].rows(output, 'package_flags')[0]['quantity_complete']
    assert result.nav == 20000
    assert Decimal(63) * Decimal('0.8') == Decimal('50.4')
    assert value.order_bundle.package_bundle.plans[0].hedge.maximum_lots > 80
    assert value.order_bundle.opportunities[1].lots > 80
