"""Literal public-clause requests; constructing them executes no account."""
from dataclasses import replace
from decimal import Decimal

from quantbt.contracts.numeric import DecimalQuantumV1, RoundingMode, common_lot_step
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import (OrderExecutionBundle, OrderExecutionCommand,
    OrderExecutionFee, OrderExecutionInstrument, OrderExecutionOpportunity, OrderExecutionProfile)
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from quantbt.core.risk import (CollateralSchedule, CollateralTier, MarginParameters,
    RiskFrame, RiskProfile, RiskRequest)

from tests.algorithms_q12110 import test_q12110_public as algorithms

CASES = ('C01Q', 'C01E', 'C02', 'C03', 'C04')


def lot_counts(amount, ratios=('1', '1')):
    return tuple(DecimalQuantumV1(step).count(Decimal(amount) * Decimal(ratio))
        for step, ratio in zip(('0.06', '0.10'), ratios, strict=True))


def grid_facts():
    common = common_lot_step(('0.06', '0.10'))
    feasible = DecimalQuantumV1(common).quantize('0.50', RoundingMode.FLOOR)
    sequential = DecimalQuantumV1('0.10').quantize(
        DecimalQuantumV1('0.06').quantize('0.50', RoundingMode.FLOOR), RoundingMode.FLOOR)
    neutral = common_lot_step(('0.06', '0.10'), ('1', '0.5'))
    return dict(common=common, feasible=feasible, residual=Decimal('0.50') - feasible,
        sequential=sequential, lots=lot_counts(feasible), neutral_step=neutral,
        neutral_at_cap=DecimalQuantumV1(neutral).quantize('0.50', RoundingMode.FLOOR),
        neutral_lots=lot_counts(neutral, ('1', '0.5')))


def position_package(case):
    lots = {'C01Q': (5, 3), 'C01E': (10, 3)}[case]
    prices = tuple(FinancialPrice(100., 0, 0, maximum_age_ns=1000) for _ in range(2))
    fx = (FinancialPrice(1., 0, 0, maximum_age_ns=1000),)
    risk_profile = RiskProfile(account=0, profile_id=1, revision=1, effective_at=0,
        available_at=0, maximum_age_ns=1000, method='gross',
        collateral=(CollateralSchedule(0, (CollateralTier(None, 1.),)),),
        margin=MarginParameters(.2, .1))
    initial = RiskRequest(frame=RiskFrame(0, 0, fx, prices), profiles=(risk_profile,))
    final = replace(initial, frame=RiskFrame(100, 0, fx, prices))
    fee = (OrderExecutionFee(currency=0, rate='0.01', basis='quote_notional', minimum_count=0),)
    instruments = tuple(OrderExecutionInstrument(symbol=i, definition_revision=1,
        kind='position', instrument=i, price_quantum='1', quantity_quantum=step,
        minimum_lots=1, maximum_lots=100, minimum_quote_notional_count=0,
        lower_price_ticks=50, upper_price_ticks=150, maker_fees=fee, taker_fees=fee)
        for i, step in enumerate(('0.06', '0.10')))
    specs = ((0, 1, lots[0], 100, 5), (1, -1, lots[1], 100, 6),
             (0, -1, lots[0], 120, 20), (1, 1, lots[1], 120, 21))
    nodes, opportunities = [], []
    for i, (symbol, side, count, price, at) in enumerate(specs):
        command = OrderExecutionCommand(command_id=100000 * (i + 1), order_id=100000 * (i + 1),
            task_id=i + 1, revision_id=1, action='place', account=0, symbol=symbol,
            side=side, style='limit', price_ticks=price, tif='gtc', demand_unit='lots',
            demand_count=count, reduce_only=i >= 2, post_only=False)
        nodes.append(PackageTrade(node_id=i + 1, command=command,
            after=() if i == 0 else (i,), not_before=0 if i < 2 else at))
        opportunities.append(OrderExecutionOpportunity(event_id=10000 + i, source_id=100 + i,
            source_sequence=0, economic_at=at, available_at=at, received_at=at,
            liquidity_id=i + 1, symbol=symbol, side=side, price_ticks=price, lots=count,
            role='taker', maximum_age_ns=0))
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2,
        deadline_at=90, policy='sequential', nodes=tuple(nodes))
    orders = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=32,
        maximum_reports_per_order=64, maximum_commands_per_callback=8,
        submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0),
        instruments=instruments, opportunities=tuple(opportunities), initial_risk=initial,
        package_bundle=PackageExecutionBundle(plans=(plan,)))
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency('0.01'),),
        instruments=(FinancialInstrument(0, '0.06', '1'), FinancialInstrument(0, '0.10', '2')),
        operations=(), as_of=100, reporting_currency=0, fx=fx, marks=prices,
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)),),
        retention='audit', admission='model_proposal', risk_request=final, order_bundle=orders)


def request(case):
    if case in ('C01Q', 'C01E'):
        return position_package(case)
    if case == 'C02':
        spec = algorithms.task(algorithms.market_slicing(twap=True), deadline_at=17)
        return algorithms.request(spec, opportunities=(algorithms.opportunity(1, 3, 1),
            algorithms.opportunity(2, 30, 5)))
    if case in ('C03', 'C04'):
        value = algorithms.delayed_fill_request()
        if case == 'C04':
            value = replace(value, order_bundle=replace(value.order_bundle,
                opportunities=(replace(value.order_bundle.opportunities[0], price_ticks=101),)))
        return value
    raise ValueError('unknown fixed public-clause case')


def strategy(case):
    return algorithms.ReceivedBalances() if case in ('C03', 'C04') else None


def execute(case):
    value, observer = request(case), strategy(case)
    result = algorithms.run(value, observer)
    return result, [] if observer is None else observer.rows
