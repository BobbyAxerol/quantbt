"""Two exogenous policies in one account; no standalone-account tape reuse."""
from dataclasses import replace
from fractions import Fraction

from quantbt.core.carry import CarryBundle,CarryEvent
from quantbt.core.financial_replay import FinancialCurrency,FinancialReplayRequest
from quantbt.core.order_execution import OrderExecutionBundle
from quantbt.core.order_risk_observations import OrderRiskObservationPlan

from .spot164_facts import START,ENTRY,EXIT,HOUR,DAY,MS
from .spot164_math import Currency
from .stage2164_pair import DEFINITIONS,NAMES
from .stage3164_policies import SharedSetup
from .stage3164_request import (Q,AGE,RULE_AGE,PreparedPilot,ceil,financial_price,risk,
    order_profile,observation_plan,opportunity,family_spec)


def make_shared(market,scenario='base'):
    if scenario not in ('base','adverse'):raise ValueError('registered shared scenario required')
    opening=START+MS;entry=ENTRY+MS;cancel=EXIT+MS;exit_at=cancel+4*MS;end=exit_at+8*MS
    view,identity=market.view(opening,tuple(d.name for d in DEFINITIONS))
    prefix=[market.bar(d.name,START-HOUR) for d in DEFINITIONS]
    bindings=tuple(replace(d.binding(),upper_price_ticks=ceil(Fraction(b.closing)*5/(4*Fraction(d.tick))))
        for d,b in zip(DEFINITIONS,prefix,strict=True))
    fx=(financial_price('1',opening,opening,RULE_AGE),)+tuple(
        financial_price(b.closing,START,opening) for b in prefix)
    initial=risk(opening,fx,())
    usd=Currency('USDT','0.00000001')
    principal=500*Q;initial_eth=Q//2
    gross_cash=20_000*Q+principal-usd.count(Fraction(1,2)*Fraction(prefix[0].closing),exact=True)
    locked=0 if scenario=='base' else 15_000*Q
    if gross_cash<=locked:raise ValueError('declared opening inventory/debt leaves no spendable cash')
    opening_balances=((0,0,(gross_cash-locked,0,locked,principal,0,0,0)),
                      (0,1,(initial_eth,0,0,0,0,0,0)))
    setup=SharedSetup(entry,cancel,exit_at,tuple(b.upper_price_ticks for b in bindings),(initial_eth,0))
    events=[]
    for at in range(ENTRY,EXIT+HOUR,HOUR):
        for currency,d in enumerate(DEFINITIONS,1):
            value=market.bar(d.name,at-HOUR).closing
            ident=len(events)+1
            events.append(CarryEvent(ident,'fx',(currency,AGE),at,at+MS,1,ident,
                reference=value,received_at=at+MS))
    events.append(CarryEvent(10_001,'borrow_terms',(0,0,365*DAY,0,principal,0,RULE_AGE),
        opening,opening,3,1,rate='0.05',law='nominal_apr',received_at=opening))
    accruals=tuple(range(opening+DAY,end,DAY))+(end,)
    for i,at in enumerate(accruals,2):
        events.append(CarryEvent(10_000+i,'accrue',(0,0,0),at,at,3,i,received_at=at))
    quotes=[]
    for i,d in enumerate(DEFINITIONS):
        entry_bar=market.bar(d.name,ENTRY-HOUR)
        exit_bar=market.bar(d.name,EXIT-HOUR)
        fraction=Fraction(1) if scenario=='base' else Fraction(1,4)
        entry_lots=int(Fraction(2000)*fraction/(Fraction(entry_bar.closing)*Fraction(d.quantity)))
        exit_lots=int(Fraction(2000)*fraction/(Fraction(exit_bar.closing)*Fraction(d.quantity)))
        quotes.append(opportunity(20_001+i,i,1,entry_bar.closing,d.tick,max(1,entry_lots),ENTRY,entry))
        if not(scenario=='adverse' and i==1):
            quotes.append(opportunity(30_001+i,i,-1,exit_bar.closing,d.tick,max(1,exit_lots),EXIT,cancel+3*MS))
    if scenario=='adverse':
        value=market.bar(DEFINITIONS[0].name,EXIT-HOUR).closing
        quotes.append(opportunity(40_001,0,1,value,DEFINITIONS[0].tick,1,EXIT,cancel+MS//2))
    for quote in quotes:
        if not bindings[quote.symbol].lower_price_ticks<=quote.price_ticks<=bindings[quote.symbol].upper_price_ticks:
            raise ValueError('shared source outside frozen prefix band; no widening')
    bundle=OrderExecutionBundle(profile=order_profile(),instruments=bindings,opportunities=tuple(quotes),
        initial_risk=initial,risk_observation_plan=OrderRiskObservationPlan(),
        decision_times=(opening,entry,cancel,exit_at,end),started_at=opening,maximum_events=10_000)
    request=FinancialReplayRequest(accounts=(0,),currencies=tuple(FinancialCurrency('0.00000001',
        principal_limit=principal if i==0 else 0) for i in range(3)),operations=(),as_of=end,
        reporting_currency=0,fx=fx,opening_balances=opening_balances,admission='model_proposal',retention='audit',
        maximum_operations=10_000,order_bundle=bundle,
        carry_bundle=CarryBundle(tuple(sorted(events,key=lambda e:(e.available_at,e.event_id))),maximum_events=10_000),
        observation_plan=observation_plan(opening,entry,exit_at,end))
    return PreparedPilot('portfolio',scenario,request,family_spec('portfolio',NAMES,
        tuple(d.name for d in DEFINITIONS),bindings),setup,((view,identity),),(
        'ONE_PHYSICAL_ACCOUNT_SHARED_CASH_RESERVATIONS_LIQUIDITY_AND_NET_INVENTORY',
        'TWO_NEW_EXOGENOUS_POLICIES_FIXED_ETH_THEN_BTC_PRIORITY_NOT_SUMMED_STANDALONE_CURVES',
        'OPENING_0_5_ETH_AND_500_USDT_DEBT_NET_NAV_20000_NO_NEW_BORROW',
        'SIMPLE_5_PERCENT_ACTUAL365_INTEREST_REMAINS_PAYABLE_NO_FORCED_REPAYMENT',
        'ADVERSE_LOCKED_15000_USDT_PARTIAL_DEPTH_CANCEL_PENDING_LATE_FILL_MISSING_BTC_EXIT',
        'NO_STRATEGY_LEVEL_HEDGE_INVENTORY_OR_UNJUSTIFIED_SLEEVE_PNL_ATTRIBUTION'))
