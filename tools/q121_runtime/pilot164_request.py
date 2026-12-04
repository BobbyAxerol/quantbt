"""Typed native requests for the finite weekly pilot, not an account engine."""
from dataclasses import replace
from decimal import Decimal

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionFee, OrderExecutionInstrument, OrderExecutionOpportunity, OrderExecutionProfile
from quantbt.core.order_risk_observations import OrderRiskObservationPlan
from quantbt.core.package_events import PackageRiskUpdate
from quantbt.core.package_execution import PackageExecutionBundle, PackageFinancial, PackagePlan
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest
from quantbt.contracts.identity import AssetIdentityV1, AccountIdentityV1, InstrumentIdentityV1
from quantbt.core.financial_family import FamilyAssetBinding, FamilyAccountBinding, FamilyInstrumentBinding, FamilyExecutionSpec

from .pilot164_policy import START, DECISION, ENTRY, EXIT, END, HOUR, DAY, LOT

AGE, RULE_AGE = 2*HOUR, 3650*DAY


def family_spec(request, family):
    venue, entity = "binance-price-modeled-execution", "research-model"
    return FamilyExecutionSpec(family=family,
        assets=tuple(FamilyAssetBinding(currency=i,identity=AssetIdentityV1("tether" if i==0 else "ethereum","asset-identity",name))
            for i,name in enumerate(("USDT","ETH"))),
        accounts=(FamilyAccountBinding(account=0,identity=AccountIdentityV1(venue,entity,"pilot","shared")),),
        instruments=tuple(FamilyInstrumentBinding(definition=d,accounts=(0,),alias=alias,
            identity=InstrumentIdentityV1(venue,entity,alias)) for d,alias in zip(request.order_bundle.instruments,
                ("ETHUSDT-spot","ETHUSDT-perpetual"),strict=True)),
        domain_requirements=("orders","carry")+(("packages",) if request.order_bundle.package_bundle else ()),
        profile_scope="generic_modeled")


def price(text, at, *, age=AGE):
    return FinancialPrice(float(text),at,at,maximum_age_ns=age)


def ticks(text):
    value = Decimal(text)*100
    if value != value.to_integral_value() or value <= 0:
        raise ValueError("source price is off declared tick grid")
    return int(value)


def make_request(facts, recipe, *, fee="0.0004", retention="audit", capacity_fraction=Decimal(1)):
    if recipe not in ("funding","basis","financed_carry") or fee not in ("0.0004","0.0008"):
        raise ValueError("unregistered recipe/fee")
    rows = ({t:(o,c) for t,o,c in facts.spot},{t:(o,c) for t,o,c in facts.perpetual})
    fx = (price("1",START,age=RULE_AGE),price(rows[0][START][0],START))
    marks = (price(rows[1][START][0],START),)
    risk = RiskRequest(RiskFrame(START,0,fx,marks),(RiskProfile(0,121164,1,START,START,RULE_AGE,
        "gross",tuple(CollateralSchedule(c,(CollateralTier(None,1.),)) for c in (0,1)),MarginParameters(1.,.05)),))
    fees = (OrderExecutionFee(currency=0,basis="quote_notional",rate=fee,minimum_count=0),)
    common = dict(definition_revision=1,price_quantum="0.01",quantity_quantum=str(LOT),minimum_lots=1,
        maximum_lots=10_000_000,minimum_quote_notional_count=0,lower_price_ticks=1,upper_price_ticks=100_000_000,
        maker_fees=fees,taker_fees=fees)
    bindings = (OrderExecutionInstrument(symbol=0,kind="spot",base=1,quote=0,**common),
        OrderExecutionInstrument(symbol=1,kind="position",instrument=0,**common))
    events, opportunities = [], []
    def event(kind,payload,at,**kwargs):
        identifier = len(events)+1
        events.append(CarryEvent(identifier,kind,tuple(payload),at,at,1,identifier,received_at=at,**kwargs))
        return identifier
    for symbol,source in enumerate(rows):
        for opening,(_o,closing) in source.items():
            at = opening+HOUR
            if START < at <= END:
                event("fx" if symbol == 0 else "mark",(1 if symbol == 0 else 0,AGE),at,reference=closing)
    for at,rate in facts.funding:
        if START < at <= END:
            source_at = at//HOUR*HOUR-HOUR
            reference = rows[1].get(source_at)
            if reference is None:
                raise ValueError("funding reference lacks the exact prior completed candle")
            identifier = event("funding_entitlement",(0,0,0),at,reference=reference[1])
            event("funding_payment",(identifier,),at,rate=rate)
    for at in (ENTRY,EXIT):
        for symbol,source in enumerate(rows):
            if at not in source:
                continue
            opening = source[at][0]
            event("fx" if symbol == 0 else "mark",(1 if symbol == 0 else 0,AGE),at,reference=opening)
            lots = int((Decimal(2000)*capacity_fraction/(Decimal(opening)*LOT)).to_integral_value(rounding="ROUND_FLOOR"))
            for side in (1,-1):
                identifier = 100_000+len(opportunities)
                opportunities.append(OrderExecutionOpportunity(event_id=identifier,source_id=2,
                    source_sequence=len(opportunities),economic_at=at,available_at=at,received_at=at,
                    liquidity_id=identifier,symbol=symbol,side=side,price_ticks=ticks(opening),lots=lots,
                    role="taker",maximum_age_ns=0))
    package = None
    if recipe == "financed_carry":
        event("borrow_terms",(0,0,365*DAY,0,5000*100_000_000,0,RULE_AGE),START,rate="0.05",law="nominal_apr")
        for at in range(START+DAY,EXIT,DAY):
            event("accrue",(0,0,0),at)
        def financial(identifier,kind,payload):
            return CarryEvent(identifier,kind,payload,0,0,3,identifier,received_at=0)
        nodes = (PackageFinancial(node_id=1,event=financial(900_001,"borrow",(0,0,1000*100_000_000))),
            PackageFinancial(node_id=2,event=financial(900_002,"repay",(0,0,2000*100_000_000,1,1)),after=(1,),not_before=EXIT+1))
        plan = PackagePlan(package_id=1,profile_revision=1,account=0,starts_at=ENTRY,deadline_at=END,
            policy="sequential",nodes=nodes,maximum_steps=32,maximum_attempts=1)
        observations = []
        for i,at in enumerate((ENTRY,EXIT)):
            current = replace(risk,frame=RiskFrame(at,0,
                (fx[0],price(rows[0][at][0],at)),(price(rows[1][at][0],at),)))
            observations.append(PackageRiskUpdate(event_id=800_001+i,source_id=4,source_sequence=i,
                economic_at=at,available_at=at,received_at=at,request=current))
        package = PackageExecutionBundle(plans=(plan,),risk_updates=tuple(observations))
    events = tuple(replace(e,source_sequence=i+1) for i,e in enumerate(sorted(events,key=lambda e:(e.available_at,e.event_id))))
    profile = OrderExecutionProfile(revision=121164,maximum_orders=32,maximum_reports_per_order=32,
        maximum_commands_per_callback=4,submit_latency_ns=0,cancel_latency_ns=0,amend_latency_ns=0,feedback_latency_ns=0)
    bundle = OrderExecutionBundle(profile=profile,instruments=bindings,opportunities=tuple(opportunities),
        decision_times=(DECISION,ENTRY,EXIT),initial_risk=risk,
        risk_observation_plan=None if package is not None else OrderRiskObservationPlan(),
        package_bundle=package,started_at=START,maximum_events=10_000)
    return FinancialReplayRequest(accounts=(0,),currencies=(FinancialCurrency("0.00000001",principal_limit=5000*100_000_000),FinancialCurrency("0.00000001")),
        instruments=(FinancialInstrument(0,str(LOT)),),operations=(),as_of=END,reporting_currency=0,fx=fx,marks=marks,
        opening_balances=((0,0,(20_000*100_000_000,0,0,0,0,0,0)),),admission="model_proposal",retention=retention,
        order_bundle=bundle,carry_bundle=CarryBundle(events=events,maximum_events=10_000),
        observation_plan=FinancialObservationPlan(opening_at=START,grid_times=tuple(range(START+DAY,EXIT,DAY))+(END,),capture_events=True,maximum_snapshots=5000))
