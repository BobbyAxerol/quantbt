"""One bounded actual-dated pre-expiry control, not settlement certification."""
from fractions import Fraction

from quantbt.core.carry import CarryBundle,CarryEvent
from quantbt.core.financial_replay import FinancialCurrency,FinancialInstrument,FinancialReplayRequest
from quantbt.core.order_execution import OrderExecutionBundle,OrderExecutionFee,OrderExecutionInstrument
from quantbt.core.package_execution import PackageExecutionBundle,PackagePlan,PackageTrade
from quantbt.core.package_events import PackageRiskUpdate
from quantbt.core.product_lifecycle import ProductBundle,ProductEvent,ProductProfile

from .stage3164_facts import NAMES
from .stage3164_policies import CalendarSetup,place
from .stage3164_request import (Q,HOUR,MS,AGE,RULE_AGE,PreparedPilot,ceil,financial_price,
    risk,order_profile,observation_plan,opportunity,family_spec)


def make_calendar(market,scenario='base'):
    if scenario not in ('base','adverse'):raise ValueError('registered calendar scenario required')
    near,far=market.definitions
    common=sorted(set(market.rows[NAMES[0]])&set(market.rows[NAMES[1]]))
    if not common:raise ValueError('actual near/far source overlap required')
    # Source feasibility fixes this first prefix, not a PnL/search optimum.
    opening=common[0]+HOUR+MS
    entry=opening+MS
    exit_at=near.expires_at-HOUR+2*MS
    end=exit_at+8*MS
    if not opening<entry<exit_at<end<near.expires_at<far.expires_at:
        raise ValueError('bounded pre-expiry clock admission failed')
    initial,identity=market.view(opening)
    market.view(exit_at-MS)
    initial_bars=[market.bar(name,opening//HOUR*HOUR-HOUR) for name in NAMES]
    final_bars=[market.bar(name,(exit_at-MS)//HOUR*HOUR-HOUR) for name in NAMES]
    primary=int(Fraction(2000)/(Fraction(initial_bars[0].closing)*Fraction('0.001')))
    if primary<=0:raise ValueError('primary budget below minimum native lot')
    fee=(OrderExecutionFee(currency=0,basis='quote_notional',rate='0.0004',minimum_count=0),)
    bindings=tuple(OrderExecutionInstrument(symbol=i,definition_revision=1211643,kind='position',instrument=i,
        quantity_quantum='0.001',price_quantum='0.25',minimum_lots=1,maximum_lots=1_000_000,
        minimum_quote_notional_count=0,lower_price_ticks=1,
        upper_price_ticks=ceil(Fraction(b.closing)*5/(4*Fraction('0.25'))),maker_fees=fee,taker_fees=fee)
        for i,b in enumerate(initial_bars))
    initial_marks=tuple(financial_price(b.closing,opening-MS,opening) for b in initial_bars)
    fx=(financial_price('1',opening,opening,RULE_AGE),)
    initial_risk=risk(opening,fx,initial_marks)
    quotes=[]
    for i,b in enumerate(initial_bars):
        capacity=primary if scenario=='base' or i==0 else max(1,primary//4)
        quotes.append(opportunity(10_001+i,i,1 if i==0 else -1,b.closing,'0.25',capacity,opening-MS,opening))
    for i,b in enumerate(final_bars):
        if scenario=='adverse' and i==1:continue
        capacity=primary if scenario=='base' else max(1,primary//4)
        quotes.append(opportunity(20_001+i,i,-1 if i==0 else 1,b.closing,'0.25',capacity,exit_at-2*MS,exit_at-MS))
    for quote in quotes:
        if not bindings[quote.symbol].lower_price_ticks<=quote.price_ticks<=bindings[quote.symbol].upper_price_ticks:
            raise ValueError('source outside frozen prefix band; no widening')
    events=tuple(CarryEvent(i+1,'mark',(i,AGE),exit_at-2*MS,exit_at-MS,1,i+1,
        reference=b.closing,received_at=exit_at-MS) for i,b in enumerate(final_bars))
    # Actual expiry identities; other mandatory future schedule fields are
    # unexercised model metadata, not historical fixing/publication/payment facts.
    products=ProductBundle(tuple(ProductEvent(30_001+i,'definition',(),opening,opening,4,i+1,
        received_at=opening,profile=ProductProfile(i,'linear_future',0,0,
            definition.expires_at-1,definition.expires_at,definition.expires_at,
            definition.expires_at,definition.expires_at)) for i,definition in enumerate(market.definitions)))
    primary_plan=PackagePlan(package_id=1,profile_revision=1,account=0,starts_at=entry,
        deadline_at=end,policy='concurrent',locus='native',nodes=(PackageTrade(node_id=101,
            command=place(101,0,1,primary),not_before=entry),),maximum_steps=16,maximum_attempts=1)
    final_marks=tuple(financial_price(b.closing,exit_at-2*MS,exit_at-MS) for b in final_bars)
    updates=(PackageRiskUpdate(event_id=80_001,source_id=5,source_sequence=1,
        economic_at=exit_at-2*MS,available_at=exit_at-MS,received_at=exit_at-MS,
        request=risk(exit_at-MS,fx,final_marks)),)
    bundle=OrderExecutionBundle(profile=order_profile(),instruments=bindings,opportunities=tuple(quotes),
        initial_risk=initial_risk,package_bundle=PackageExecutionBundle(plans=(primary_plan,),risk_updates=updates),
        decision_times=(opening,entry,exit_at,end),started_at=opening,maximum_events=4096)
    request=FinancialReplayRequest(accounts=(0,),currencies=(FinancialCurrency('0.00000001'),),operations=(),
        as_of=end,reporting_currency=0,fx=fx,instruments=tuple(FinancialInstrument(0,'0.001','1') for _ in range(2)),
        opening_balances=((0,0,(20_000*Q,0,0,0,0,0,0)),),marks=initial_marks,
        admission='model_proposal',retention='audit',maximum_operations=4096,order_bundle=bundle,
        carry_bundle=CarryBundle(events,maximum_events=4096),product_bundle=products,
        observation_plan=observation_plan(opening,entry,exit_at,end))
    setup=CalendarSetup(entry,exit_at,primary)
    return PreparedPilot('calendar_spread',scenario,request,family_spec('calendar_spread',('USDC',),NAMES,bindings),
        setup,((initial,identity),),(
        'ACTUAL_DATED_PRE_EXPIRY_ONLY_NO_PRODUCT_PAYMENT_OR_OBSERVED_EXECUTION_CLAIM',
        'MODELED_QUOTES_AFTER_COMPLETED_POSITIVE_VOLUME_BAR_NOT_OBSERVED_BBO',
        'CURRENT_UNIT_RULES_COUNTERFACTUAL_NOT_HISTORICAL_RULE_VINTAGES',
        'EXPIRY_IDENTITY_ACTUAL_OTHER_UNEXERCISED_PRODUCT_SCHEDULE_FIELDS_MODELED_NOT_PAYMENT_EVIDENCE',
        'SPARSE_EVENT_NAV_NOT_CONTINUOUS_MARK_OR_MAINTENANCE_COVERAGE',
        'INTERMEDIATE_STALE_MARK_MASKS_AT_SEPARATE_FINAL_PRICE_REFRESH_MUST_REMAIN_EXPLICIT'))
