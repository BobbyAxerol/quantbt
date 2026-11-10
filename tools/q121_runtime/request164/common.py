"""Existing typed constructors for tiny modeled requests, not a financial loop."""
from dataclasses import replace

from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee, OrderExecutionInstrument,
    OrderExecutionOpportunity, OrderExecutionProfile, OrderExecutionScheduledCommand,
)
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest,
)


def price(value, at=0, *, age=100):
    return FinancialPrice(float(value), at, at, maximum_age_ns=age)


def risk(mark, *, im=.1, mm=.05, at=0, revision=1, method="gross", age=100):
    return RiskRequest(
        RiskFrame(at, 0, (price(1),), (price(mark),)),
        (RiskProfile(0, 1, revision, at, at, age, method,
                     (CollateralSchedule(0, (CollateralTier(None, 1.),)),), MarginParameters(im, mm)),))


def frontier(r, at):
    return replace(r, frame=replace(r.frame, as_of=at),
                   scenarios=tuple(replace(s, frame=replace(s.frame, as_of=at)) for s in r.scenarios))


def command(identifier, lots, *, side=1, price_ticks=100, reduce_only=False):
    return OrderExecutionCommand(command_id=identifier, order_id=identifier, task_id=identifier,
        revision_id=1, action="place", account=0, symbol=0, side=side, style="limit",
        price_ticks=price_ticks, tif="gtc", demand_unit="lots", demand_count=lots,
        reduce_only=reduce_only, post_only=False)


def scheduled(cmd, at, identifier):
    return OrderExecutionScheduledCommand(command=cmd, event_id=identifier, source_id=identifier,
        source_sequence=0, economic_at=at, available_at=at, received_at=at)


def opportunity(at, identifier, *, side=1, price_ticks=100, lots=1):
    return OrderExecutionOpportunity(event_id=identifier, source_id=identifier, source_sequence=0,
        economic_at=at, available_at=at, received_at=at, liquidity_id=identifier,
        symbol=0, side=side, price_ticks=price_ticks, lots=lots, role="taker", maximum_age_ns=0)


def orders(initial, *, fee="0", commands=(), opportunities=(), package=None, fee_profiles=()):
    fees = () if fee == "0" else (OrderExecutionFee(currency=0, basis="native_per_lot", rate=fee, minimum_count=0),)
    instrument = OrderExecutionInstrument(symbol=0, definition_revision=1, kind="position", instrument=0,
        quantity_quantum="1", price_quantum="1", minimum_lots=1, maximum_lots=10,
        minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000,
        maker_fees=fees, taker_fees=fees)
    return OrderExecutionBundle(
        profile=OrderExecutionProfile(revision=1, maximum_orders=32, maximum_reports_per_order=64,
            maximum_commands_per_callback=32, submit_latency_ns=0, cancel_latency_ns=0,
            amend_latency_ns=0, feedback_latency_ns=0), instruments=(instrument,), initial_risk=initial,
        scheduled_commands=tuple(commands), opportunities=tuple(opportunities), package_bundle=package,
        fee_profiles=tuple(fee_profiles), started_at=0)


def request(bundle, *, cash, mark, at, principal=0, opening_lots=0, product=None, carry=None, final_risk=None):
    grids = tuple(t for t in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 20) if t < at)
    return FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency("0.01", principal_limit=100000),), operations=(),
        as_of=at, reporting_currency=0, fx=(price(1),), instruments=(FinancialInstrument(
            0, "1", product="premium" if product else "linear",
            price_domain="nonnegative" if product else "positive"),),
        opening_balances=((0, 0, (cash, 0, 0, principal, 0, 0, 0)),),
        opening_positions=() if not opening_lots else ((0, 0, opening_lots, float(mark), 0),),
        marks=(price(mark),), admission="model_proposal", retention="audit", order_bundle=bundle,
        product_bundle=product, carry_bundle=carry, risk_request=final_risk,
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=grids, capture_events=True,
                                                maximum_snapshots=4096))
