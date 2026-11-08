"""Two sealed policies share actual pending orders, reserves and debt."""
from dataclasses import replace
from types import SimpleNamespace

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle,CarryEvent
from quantbt.core.financial_replay import FinancialCurrency,FinancialInstrument,FinancialPrice
from quantbt.core.financial_wfo import FinancialWfoExecutionV1,FinancialWfoProviderV1,FinancialWfoPeriodV1,FinancialWfoPolicyV1
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.order_execution import OrderExecutionCommand,OrderExecutionInstrument,OrderExecutionOpportunity
from quantbt.financial_wfo import FinancialWfoWindowV1,stitch_financial_windows
from quantbt.wfo_execution import execute_window

from .test_public_runtime import DAY,HOUR,build


def test_policy_switch_carries_pending_partial_fills_reservation_loan_and_funding_before_fill():
    seen = []
    class Policy:
        def __init__(self): self.entered = False
        def on_order_event(self,context):
            seen.append((context.received_at,context.known_balance_count(0,1),
                context.known_balance_count(0,0,1),context.known_balance_count(0,0,3),
                context.known_position_count(0,0)))
            if self.entered: return ()
            self.entered = True
            def place(identifier,symbol,lots,reduce):
                return OrderExecutionCommand(command_id=identifier,action="place",order_id=identifier,
                    task_id=identifier,revision_id=1,account=0,symbol=symbol,side=1,style="limit",
                    price_ticks=100,tif="gtc",demand_unit="lots",demand_count=lots,
                    reduce_only=reduce,post_only=False)
            return (place(1,0,2,False),place(2,1,3,True))
    def prepare(value):
        request = replace(build(value).request,operations=(),currencies=(FinancialCurrency(".01"),)*2,
            instruments=(FinancialInstrument(0,"1"),),opening_positions=((0,0,-3,100.,0),),
            opening_balances=((0,0,(2_000_000,0,0,10_000,0,0,0)),),
            fx=(FinancialPrice(1.,0,0,maximum_age_ns=10*DAY),FinancialPrice(100.,0,0,maximum_age_ns=10*DAY)),
            marks=(FinancialPrice(100.,0,0,maximum_age_ns=10*DAY),))
        bundle = request.order_bundle
        instruments = tuple(replace(item,price_quantum="1",quantity_quantum="1",maximum_lots=100,
            minimum_lots=1) for item in bundle.instruments)+(OrderExecutionInstrument(symbol=1,
                definition_revision=1,kind="position",instrument=0,price_quantum="1",quantity_quantum="1",
                minimum_lots=1,maximum_lots=100,minimum_quote_notional_count=0),)
        opportunities = tuple(OrderExecutionOpportunity(event_id=i,source_id=2,source_sequence=i,
            economic_at=at,available_at=at,received_at=at,liquidity_id=i,symbol=symbol,side=1,
            price_ticks=100,lots=lots,role="taker",maximum_age_ns=0)
            for i,at,symbol,lots in ((100,2*DAY,0,1),(101,2*DAY,1,2),
                (102,2*DAY+2*HOUR,0,1),(103,2*DAY+2*HOUR,1,1)))
        events = (CarryEvent(1,"funding_entitlement",(0,0,999),2*DAY,2*DAY,1,1,reference="100"),
            CarryEvent(2,"funding_payment",(1,),2*DAY,2*DAY,1,2,rate=".001"))
        bundle = replace(bundle,instruments=instruments,opportunities=opportunities,
            decision_times=(HOUR,2*DAY+HOUR))
        return FinancialWfoExecutionV1(request=replace(request,order_bundle=bundle,
            carry_bundle=CarryBundle(events)),strategy_factory=Policy)
    overall = FinancialWfoPeriodV1(opening_at_ns=0,closing_at_ns=4*DAY,interval_ns=HOUR,first_action_at_ns=HOUR)
    reference = prepare(SimpleNamespace(period=overall,policies=(FinancialWfoPolicyV1(period=overall,
        params={}),),retention="audit")).request
    owner = FinancialWfoProviderV1(provider_id="continuous-debt-v1",
        economics_id=financial_wfo_economics_identity(reference),build=prepare)
    children = tuple(FinancialWfoWindowV1(route="event_driven",index=pd.date_range(
        pd.Timestamp(start+HOUR,tz="UTC"),pd.Timestamp(start+2*DAY,tz="UTC"),freq="h"),
        provider=owner,params={"policy":i},source_signature=str(i+1)*64,interval_ns=HOUR)
        for i,start in enumerate((0,2*DAY)))
    window = stitch_financial_windows(children,children[0].index.append(children[1].index))
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy",profile="audit",backend="rust",
        accounting_backend="native_currency_v1")
    result = execute_window(endpoint.config,None,window)
    assert (2*DAY+HOUR,100,10_000,10_000,-1) in seen
    assert not any(at == 2*DAY for at,*_state in seen)
    assert result.native.order_execution.original_fill_count == 4
    assert result.native.position_lots.tolist() == [0]
    balances = dict(zip(map(tuple,result.native.balance_keys.reshape(-1,2)),
        result.native.balance_counts.reshape(-1,7),strict=True))
    assert balances[(0,0)].tolist() == [1_980_030,0,0,10_000,0,0,0]
    assert balances[(0,1)].tolist() == [200,0,0,0,0,0,0]
    assert result.nav == pytest.approx(19900.3,abs=1e-8)
    assert result.score.opening_nav == 19900.
    # Requested entitlement999 never replaces actual pre-fill short3.
    payment = next(row for row in result.native.carry_trace.reshape(-1,9) if row[0] == 2)
    assert payment[5:8].tolist() == [-3,30,999]
