"""Actual native public routes; candidate absence is a failure, never a skip."""
from dataclasses import replace
from fractions import Fraction

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
    OrderExecutionOpportunity, OrderExecutionProfile, OrderExecutionScheduledCommand,
)
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest

S = 1_000_000_000


def command(cid, oid, *, action="place", symbol=0, side=1, lots=1000, task=None):
    if action == "cancel":
        return OrderExecutionCommand(command_id=cid, order_id=oid, action=action)
    return OrderExecutionCommand(command_id=cid, action=action, order_id=oid,
        task_id=oid if task is None else task, revision_id=1, account=0, symbol=symbol,
        side=side, style="limit", price_ticks=10000, tif="gtc", demand_unit="lots",
        demand_count=lots, reduce_only=False, post_only=False)


def fixture_request(*, retention="audit", static=False):
    price = lambda value: FinancialPrice(value, 0, 0, maximum_age_ns=100*S)
    fx, marks = (price(1.0), price(100.0)), (price(100.0),)
    risk = RiskRequest(frame=RiskFrame(0, 0, fx, marks), profiles=(RiskProfile(
        account=0, profile_id=1, revision=1, effective_at=0, available_at=0,
        maximum_age_ns=100*S, method="gross",
        collateral=tuple(CollateralSchedule(c, (CollateralTier(None, 1.0),)) for c in (0, 1)),
        margin=MarginParameters(0.1, 0.005)),))
    instruments = (
        OrderExecutionInstrument(symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
            price_quantum="0.01", quantity_quantum="0.01", minimum_lots=1, maximum_lots=100000,
            minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=10000),
        OrderExecutionInstrument(symbol=1, definition_revision=1, kind="position", instrument=0,
            price_quantum="0.01", quantity_quantum="0.01", minimum_lots=1, maximum_lots=100000,
            minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=10000),
    )
    opportunities = tuple(OrderExecutionOpportunity(event_id=i, source_id=100+i, source_sequence=0,
        economic_at=t*S, available_at=t*S, received_at=t*S, liquidity_id=i, symbol=symbol,
        side=side, price_ticks=10000, lots=lots, role="taker", maximum_age_ns=0)
        for i, t, symbol, side, lots in ((1,10,0,1,300),(2,16,1,-1,200),(3,22,1,-1,50),(4,28,1,-1,50)))
    scheduled = () if not static else (OrderExecutionScheduledCommand(command=command(10,10),
        event_id=10, source_id=110, source_sequence=0, economic_at=0, available_at=0, received_at=0),)
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=32,
        maximum_reports_per_order=64, maximum_commands_per_callback=8, submit_latency_ns=0,
        cancel_latency_ns=4*S, amend_latency_ns=0, feedback_latency_ns=2*S), instruments=instruments,
        opportunities=opportunities, scheduled_commands=scheduled,
        decision_times=() if static else (0,11*S,20*S), initial_risk=risk)
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("0.01"),FinancialCurrency("0.01")),
        operations=(), as_of=32*S, reporting_currency=0, fx=fx, marks=marks,
        instruments=(FinancialInstrument(0,"0.01"),),
        opening_balances=((0,0,(2_000_000,0,0,0,0,0,0)),), retention=retention,
        admission="model_proposal", order_bundle=bundle)


class ActualFeedbackHedge:
    def __init__(self):
        self.entered = self.hedged = self.cancelled = self.replaced = False
        self.decisions, self.actions = [], []

    def on_order_event(self, context):
        known_base = context.known_balance_count(0,1)
        known_hedge = context.known_position_count(0,0)
        self.decisions.append((context.received_at,known_base,known_hedge))
        def send(value):
            context.submit(value)
            self.actions.append((context.received_at,value))
        if not self.entered:
            send(command(10,10))
            self.entered = True
        if not self.hedged and known_base > 0:
            send(command(20,20,symbol=1,side=-1,lots=known_base))
            self.hedged = True
        if self.hedged and not self.cancelled and context.received_at >= 20*S:
            send(command(21,20,action="cancel"))
            self.cancelled = True
        rows = context.observations.received_report_ids.reshape(-1,6)
        codes = context.observations.received_report_codes.reshape(-1,2)
        cancel_seen = any(int(ids[1]) == 20 and int(code[0]) == 7 for ids,code in zip(rows,codes,strict=True))
        if cancel_seen and not self.replaced:
            remaining = known_base + known_hedge  # Both declared .01 BASE/lot.
            if remaining > 0:
                send(command(30,30,symbol=1,side=-1,lots=remaining))
            self.replaced = True


def endpoint(mode="strategy", retention="audit"):
    profile = {"audit":"audit", "compact":"research", "score":"optimize"}[retention]
    return QuantBTEndpoint.event_driven(input_mode=mode, profile=profile, backend="rust", accounting_backend="native_currency_v1")


def test_public_actual_feedback_trace_39_2_has_27_base_seconds_and_thirty_percent_primary_completion():
    strategy = ActualFeedbackHedge()
    e = endpoint()
    result = e.simulate(financial_request=fixture_request(), strategy=strategy)
    output = result.native.order_execution
    ids, times = output.report_ids.reshape(-1,6), output.report_times.reshape(-1,3)
    codes, sides, lots = output.report_codes.reshape(-1,2), output.report_sides, output.report_fill_delta_lots
    fills = [(int(t[0]),int(i[1]),int(side)*int(q)) for i,t,code,side,q in zip(ids,times,codes,sides,lots,strict=True) if code[0] == 3]
    assert fills == [(10*S,10,300),(16*S,20,-200),(22*S,20,-50),(28*S,30,-50)]
    integral, residual, prior = 0,0,10*S
    for at,_order,delta in fills:
        integral += abs(residual)*(at-prior)
        residual += delta
        prior = at
    assert Fraction(integral,100*S) == 27
    assert residual == 0
    order_ids, quantities = output.order_ids.reshape(-1,6), output.order_quantities.reshape(-1,8)
    primary = quantities[np.flatnonzero(order_ids[:,0] == 10)[0]]
    assert tuple(primary[:5]) == (1000,1000,300,700,700)
    assert Fraction(int(primary[2]),int(primary[0])) == Fraction(3,10)
    assert (11*S,0,0) in strategy.decisions
    hedge = next((at,c) for at,c in strategy.actions if c.order_id == 20 and c.action == "place")
    assert hedge[0] == 12*S and hedge[1].demand_count == 300
    replacement = next((at,c) for at,c in strategy.actions if c.order_id == 30)
    assert replacement[0] == 26*S and replacement[1].demand_count == 50
    assert result.metadata["backend"] == "rust"
    assert result.metadata["callback_invocations"] == len(strategy.decisions)
    assert result.nav == pytest.approx(20000,abs=1e-8)
    assert e.full_report()["orders"]["original_fill_count"] == 4
    for name,dtype,width,_columns in output.array_schema:
        value = getattr(output,name)
        if value is not None:
            assert str(value.dtype) == dtype and len(value) % width == 0
            assert not value.flags.writeable


def test_future_opportunity_mutation_cannot_change_earlier_received_decisions_or_commands():
    original = fixture_request()
    changed = replace(original,order_bundle=replace(original.order_bundle,
        opportunities=original.order_bundle.opportunities[:-1] + (replace(original.order_bundle.opportunities[-1],price_ticks=9900),)))
    a,b = ActualFeedbackHedge(),ActualFeedbackHedge()
    baseline = endpoint().simulate(financial_request=original,strategy=a)
    mutation = endpoint().simulate(financial_request=changed,strategy=b)
    assert [row for row in a.decisions if row[0] <= 26*S] == [row for row in b.decisions if row[0] <= 26*S]
    assert [row for row in a.actions if row[0] <= 26*S] == [row for row in b.actions if row[0] <= 26*S]
    # A sell limit at100 cannot fill the mutated99 opportunity. The suffix
    # changes inventory/completion, not NAV at the unchanged100 mark.
    assert baseline.native.order_execution.original_fill_count == 4
    assert mutation.native.order_execution.original_fill_count == 3
    assert baseline.native.position_lots.tolist() == [-300]
    assert mutation.native.position_lots.tolist() == [-250]
    assert mutation.nav == baseline.nav


@pytest.mark.parametrize("retention",["score","compact","audit"])
def test_public_static_is_one_run_with_real_partial_fill_and_retention_not_zero_activity(retention):
    result = endpoint("orders",retention).simulate(financial_request=fixture_request(retention=retention,static=True))
    output = result.native.order_execution
    assert result.metadata["callback_invocations"] == 0
    assert output.original_fill_count == 1
    assert output.reports_available is (retention == "audit")
    assert (output.report_ids is None) is (retention != "audit")
    assert tuple(output.order_quantities.reshape(-1,8)[0][:5]) == (1000,1000,300,700,700)
    assert result.nav == pytest.approx(20000,abs=1e-8)


def test_callback_exception_discards_staged_commands_without_rewinding_committed_fill():
    class Broken(ActualFeedbackHedge):
        def on_order_event(self,context):
            if context.known_balance_count(0,1) > 0:
                context.submit(command(99,99,lots=1))
                raise RuntimeError("deliberate callback fault")
            super().on_order_event(context)
    with pytest.raises(RuntimeError,match="deliberate") as raised:
        endpoint().simulate(financial_request=fixture_request(),strategy=Broken())
    partial = raised.value.quantbt_financial_partial
    assert partial.status == "INCOMPLETE"
    assert partial.order_execution.original_fill_count == 1
    assert 99 not in partial.order_execution.command_ids
    balances = dict(zip(map(tuple,partial.balance_keys.reshape(-1,2)),partial.balance_counts.reshape(-1,7),strict=True))
    assert balances[(0,1)][0] == 300


def test_factory_does_not_silently_ignore_account_overrides_or_mix_bar_data_with_financial_request():
    with pytest.raises(ValueError,match="overrides"):
        QuantBTEndpoint.event_driven(backend="rust",accounting_backend="native_currency_v1",initial_capital=42)
    with pytest.raises(ValueError,match="mixed"):
        endpoint("orders").simulate(financial_request=fixture_request(static=True),data=[])
    with pytest.raises(ValueError,match="not matching"):
        QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1",report_level="audit").simulate(financial_request=fixture_request(static=True))
