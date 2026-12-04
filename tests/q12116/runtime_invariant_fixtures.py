"""Public tiny synthetic invariants, not a strategy-performance study."""
from dataclasses import replace

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
    OrderExecutionOpportunity, OrderExecutionProfile,
)

SCENARIOS=(101,202)
MASTER_SEED=731


def scenario_stream(scenario):
    import numpy as np
    if scenario not in SCENARIOS:raise ValueError('registered scenario ID required')
    sequence=np.random.SeedSequence(MASTER_SEED,spawn_key=(scenario,))
    values=np.random.Generator(np.random.PCG64(sequence)).integers(2,10,size=3)
    return dict(scenario=scenario,master_seed=MASTER_SEED,spawn_key=[scenario],
        algorithm='numpy.PCG64',draws=list(map(int,values)))


def scenario_request(scenario):
    stream=scenario_stream(scenario);interest,income,base=stream['draws']
    request=FinancialReplayRequest(accounts=(0,),currencies=(FinancialCurrency('1'),FinancialCurrency('1')),
        opening_balances=((0,0,(1000+scenario,0,0,0,0,0,0)),(0,1,(base,0,0,0,0,0,0))),
        operations=(FinancialOperation(1,101,'accrue_interest',(0,0,interest),10,10),
            FinancialOperation(2,102,'accrue_receivable',(0,0,income),20,20)),
        as_of=50,reporting_currency=0,retention='audit',maximum_operations=8,
        fx=(FinancialPrice(1.,0,0,maximum_age_ns=100),FinancialPrice(10.,0,0,maximum_age_ns=100)),
        observation_plan=FinancialObservationPlan(opening_at=0,grid_times=(10,20,30,50),
            capture_events=True,maximum_snapshots=32))
    expected=1000+scenario+10*base-interest+income
    return request,dict(stream=stream,expected_nav=expected,interest=interest,receivable=income,
        expected_available=1000+scenario,expected_base=base)


def calendars(*,future_multiplier=1):
    if future_multiplier not in (1,2):raise ValueError('only registered future mutation')
    return {'A':({'close_at':10,'available_at':11,'price':11},
                  {'close_at':30,'available_at':31,'price':12*future_multiplier}),
            'B':({'close_at':20,'available_at':21,'price':21},
                  {'close_at':40,'available_at':41,'price':22*future_multiplier})}


def union_request(*,future_multiplier=1):
    market=calendars(future_multiplier=future_multiplier)
    events=[]
    for symbol,currency in (('A',1),('B',2)):
        for sequence,row in enumerate(market[symbol],1):
            events.append(CarryEvent(currency*100+sequence,'fx',(currency,100),
                row['close_at'],row['available_at'],100+currency,sequence,
                reference=str(row['price']),received_at=row['available_at']))
    events=tuple(sorted(events,key=lambda event:(event.available_at,event.event_id)))
    profile=OrderExecutionProfile(revision=1,maximum_orders=4,maximum_reports_per_order=8,
        maximum_commands_per_callback=2,submit_latency_ns=0,cancel_latency_ns=0,
        amend_latency_ns=0,feedback_latency_ns=0)
    instruments=tuple(OrderExecutionInstrument(symbol=currency-1,definition_revision=1,kind='spot',
        base=currency,quote=0,price_quantum='1',quantity_quantum='1',minimum_lots=1,
        maximum_lots=10,minimum_quote_notional_count=0) for currency in (1,2))
    bundle=OrderExecutionBundle(profile=profile,instruments=instruments,started_at=0,
        decision_times=(22,28),opportunities=(OrderExecutionOpportunity(event_id=701,
            source_id=701,source_sequence=1,economic_at=35,available_at=35,received_at=35,
            liquidity_id=701,symbol=0,side=1,price_ticks=12*future_multiplier,lots=1,
            role='taker',maximum_age_ns=0),),maximum_events=128)
    request=FinancialReplayRequest(accounts=(0,),currencies=tuple(FinancialCurrency('1') for _ in range(3)),
        opening_balances=((0,0,(1000,0,0,0,0,0,0)),(0,1,(2,0,0,0,0,0,0)),(0,2,(3,0,0,0,0,0,0))),
        operations=(FinancialOperation(50,500,'accrue_interest',(0,0,5),25,25),),as_of=50,
        reporting_currency=0,retention='audit',maximum_operations=16,
        fx=(FinancialPrice(1.,0,0,maximum_age_ns=100),FinancialPrice(10.,0,0,maximum_age_ns=100),
            FinancialPrice(20.,0,0,maximum_age_ns=100)),carry_bundle=CarryBundle(events,maximum_events=16),
        order_bundle=bundle,observation_plan=FinancialObservationPlan(opening_at=0,
            grid_times=(11,21,22,25,28,31,35,41,50),capture_events=True,maximum_snapshots=64))
    expected=1085 if future_multiplier==1 else 1175
    return request,dict(calendars=market,off_bar_interest_at=25,prefix_cutoff=28,
        expected_nav=expected,expected_fills=1 if future_multiplier==1 else 0,
        expected_interest=5,source_profile='SYNTHETIC_CLOSED_BAR_FX_AND_ONE_MODELED_FILL_OPPORTUNITY')


class UnionPolicy:
    def __init__(self):self.decisions=[];self.sent=False

    def on_order_event(self,context):
        observations=context.observations
        balances=tuple(tuple(context.known_balance_count(0,currency,bucket) for bucket in range(7))
            for currency in range(3))
        commands=()
        if context.received_at>=22 and not self.sent:
            self.sent=True
            commands=(OrderExecutionCommand(command_id=1001,action='place',order_id=1001,
                task_id=1001,revision_id=1,account=0,symbol=0,side=1,style='limit',price_ticks=20,
                tif='gtc',demand_unit='lots',demand_count=1,reduce_only=False,post_only=False),)
        self.decisions.append(dict(received_at=context.received_at,decision_id=context.decision_id,
            balances=balances,commands=commands))
        return commands
