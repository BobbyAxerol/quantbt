"""Immutable package intents with actual-output dependencies, not fill simulation."""
from dataclasses import dataclass

from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionOpportunity
from quantbt.core.package_events import PackageRiskUpdate
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageResource, PackageTrade

from .spot164_facts import START, ENTRY, EXIT, END, DAY, MS
from .spot164_request import Q, definitions, family_spec, request, risk_at


@dataclass(frozen=True, slots=True)
class Pilot:
    family: str
    scenario: str
    request: object
    spec: object
    decisions: tuple


def command(identifier, definition, side, demand, *, unit="lots"):
    return OrderExecutionCommand(command_id=identifier*256,order_id=identifier*256,task_id=identifier,
        revision_id=1,action="place",account=0,symbol=definition.symbol,side=side,style="market",tif="ioc",
        demand_unit=unit,demand_count=demand,reduce_only=False,post_only=False)


def opportunity(identifier, definition, side, at, received, market, currencies, *, fraction="1"):
    value = market.bar(definition.name,at).opening
    quote_price = "1" if definition.quote == 0 else market.bar(currencies[definition.quote]+"USDT",at).opening
    return OrderExecutionOpportunity(event_id=identifier,source_id=2,source_sequence=identifier,
        economic_at=at,available_at=at,received_at=received,liquidity_id=identifier,symbol=definition.symbol,
        side=side,price_ticks=definition.ticks(value),lots=definition.capacity(value,quote_price,fraction=fraction),
        role="taker",maximum_age_ns=2*MS)


def update(identifier, market, currencies, at, source_at):
    return PackageRiskUpdate(event_id=identifier,source_id=3,source_sequence=identifier,
        economic_at=at,available_at=at,received_at=at,request=risk_at(market,currencies,at,price_at=source_at))


def make_basket(market, *, scenario="base"):
    if scenario not in ("base","adverse"):
        raise ValueError("fixed base/adverse basket cases only")
    currencies, specs = definitions("index_basket")
    view, fingerprint = market.view(START+MS,tuple(s.name for s in specs))
    nodes, opportunities = [], []
    for i,(spec,budget) in enumerate(zip(specs,(800,600,600),strict=True),1):
        buy = command(i,spec,1,budget*Q,unit="quote_notional")
        sell = command(i+3,spec,-1,1_000_000_000)
        nodes.append(PackageTrade(node_id=i,command=buy,not_before=ENTRY))
        nodes.append(PackageTrade(node_id=i+3,command=sell,after=(i,),not_before=EXIT,
            resource=PackageResource(from_node=i,account=0,currency=spec.base,maximum_count=1_000_000*Q)))
        # A missing third entry quote and quarter-capacity exits are registered
        # conformance faults, never outcome-selected source substitutions.
        if scenario=="base" or i!=3:
            opportunities.append(opportunity(10000+i,spec,1,ENTRY,ENTRY,market,currencies))
        opportunities.append(opportunity(20000+i,spec,-1,EXIT,EXIT,market,currencies,
            fraction="0.25" if scenario=="adverse" else "1"))
    # Concurrent native processing preserves the declared ETH/BTC/SOL node
    # order while each exit is dependent on its own actual net entry output.
    nodes=tuple(sorted(nodes,key=lambda n:n.node_id))
    plan=PackagePlan(package_id=1,profile_revision=1,account=0,starts_at=ENTRY,deadline_at=END,
        policy="concurrent",nodes=nodes,maximum_steps=32,maximum_attempts=1)
    packages=PackageExecutionBundle(plans=(plan,),risk_updates=tuple(update(80000+i,market,currencies,at,at)
        for i,at in enumerate((ENTRY,EXIT))))
    value=request(market,"index_basket",opportunities,packages,decisions=(START+MS,ENTRY,EXIT))
    return Pilot("index_basket",scenario,value,family_spec(value,"index_basket"),((view,fingerprint),))


def make_triangle(market, *, scenario="base"):
    if scenario not in ("base","adverse"):
        raise ValueError("fixed base/adverse triangle cases only")
    currencies,specs=definitions("triangular")
    plans,opportunities,updates,decisions=[],[],[],[]
    for day in range(7):
        at=ENTRY+day*DAY
        view,fingerprint=market.view(START+day*DAY+MS,tuple(s.name for s in specs))
        decisions.append((view,fingerprint))
        commands=(command(day*10+1,specs[0],1,200*Q,unit="quote_fee_inclusive"),
            command(day*10+2,specs[1],1,2000*Q,unit="quote_fee_inclusive"),
            command(day*10+3,specs[2],-1,1_000_000_000))
        nodes=tuple(PackageTrade(node_id=i+1,command=c,after=() if i==0 else (i,),not_before=at+i*MS,
            resource=None if i==0 else PackageResource(from_node=i,account=0,currency=i,maximum_count=2000*Q))
            for i,c in enumerate(commands))
        plans.append(PackagePlan(package_id=day+1,profile_revision=1,account=0,starts_at=at,
            deadline_at=at+3*MS,policy="sequential",nodes=nodes,maximum_steps=16,maximum_attempts=1))
        for i,spec in enumerate(specs):
            if not(scenario=="adverse" and i==2):
                opportunities.append(opportunity(10000+day*10+i,spec,1 if i<2 else -1,at,at+i*MS,
                    market,currencies,fraction="0.05" if scenario=="adverse" and i==0 else "1"))
            updates.append(update(80000+day*10+i,market,currencies,at+i*MS,at))
    packages=PackageExecutionBundle(plans=tuple(plans),risk_updates=tuple(updates))
    value=request(market,"triangular",opportunities,packages,
        decisions=tuple(START+i*DAY+MS for i in range(7)))
    return Pilot("triangular",scenario,value,family_spec(value,"triangular"),tuple(decisions))


def make_pilot(market,family,*,scenario="base"):
    if family=="index_basket":return make_basket(market,scenario=scenario)
    if family=="triangular":return make_triangle(market,scenario=scenario)
    raise ValueError("Stage1 basket/triangle only")
