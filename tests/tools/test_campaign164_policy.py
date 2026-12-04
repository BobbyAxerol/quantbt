"""Pure prefix/resource intent witnesses; never a native financial execution."""
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime.campaign164_calendar import DAY, WEEK, OFFSET, SourceIndex, calendar
from tools.q121_runtime.campaign164_facts import START, STOP, HOUR
from tools.q121_runtime.campaign164_policy import LongWeeklyPolicy, received
from tools.q121_runtime.campaign164_request import make_long_request


@pytest.fixture(scope="module")
def facts():
    times = range(START-HOUR, STOP+HOUR, HOUR)
    return NS(spot=tuple((t, "100", "100") for t in times),
        perpetual=tuple((t, "101", "101") for t in times),
        funding=tuple((t, "0.0001") for t in range(START-24*HOUR, STOP+HOUR, 8*HOUR)),
        source_identity="pure-fixture-not-market-evidence")


def context(at, *, base=0, base_reserved=0, quote_reserved=0, position=0, principal=0):
    commands=[]
    buckets={(1,0):base,(1,1):base_reserved,(0,1):quote_reserved,(0,3):principal}
    obs=NS(known_balance_keys=np.array([[0,0],[0,1]]),known_position_keys=np.array([[0,0]]))
    return NS(received_at=at,decision_id=1,observations=obs,commands=commands,submit=commands.append,
        known_balance_count=lambda _a,c,b=0:buckets.get((c,b),0),known_position_count=lambda _a,_i:position)


def start(policy, slot, **state):
    policy.on_order_event(context(slot.decision, **state))
    ctx=context(slot.entry, **state)
    policy.on_order_event(ctx)
    return ctx


def test_exact_registered_103_slot_calendar_and_no_terminal_action():
    slots=calendar()
    assert len(slots)==103
    assert slots[0].decision==1641168000001000000
    assert slots[0].entry==1641171600000000000
    assert slots[-1].entry==1702861200000000000
    assert slots[-1].exit==1703466000000000000 < STOP
    assert all(s.entry==s.decision-OFFSET+HOUR and s.exit-s.entry==WEEK for s in slots)
    assert 2+4*(len(slots)-1)+2==412 <512


def test_new_clock_exact_boundary_and_future_suffix_are_causal(facts):
    slot=calendar()[0];at=slot.decision
    rates=tuple((t,r) for t,r in facts.funding if t<at)+((at,"0.0002"),(at+1,"999"),(at+9_000_000,"999"))
    original=NS(**(vars(facts)|dict(funding=rates)))
    changed=NS(**(vars(original)|dict(
        spot=tuple((t,"777","777") if t>=slot.entry else (t,o,c) for t,o,c in facts.spot),
        funding=tuple((t,"-777") if t>at else (t,r) for t,r in rates))))
    a,b=SourceIndex(original).view(at),SourceIndex(changed).view(at)
    assert a==b and a[0]["rates"][-1]==(at,"0.0002")
    assert a[0]["close_signal_available_at"]==at
    with pytest.raises(ValueError,match="one ms"):
        SourceIndex(facts).view(at-OFFSET+1)


def test_basis_entry_hedges_received_not_requested_or_reserved_cash(facts):
    policy=LongWeeklyPolicy(SourceIndex(facts),"basis");slot=calendar()[0]
    ctx=start(policy,slot)
    assert [(c.symbol,c.demand_unit) for c in ctx.commands]==[(0,"quote_notional")]
    ctx=context(slot.entry,quote_reserved=200_000_000_000)
    policy.on_order_event(ctx);assert not ctx.commands
    ctx=context(slot.entry,base=123*10_000)
    policy.on_order_event(ctx)
    assert [(c.symbol,c.side,c.demand_count) for c in ctx.commands]==[(1,-1,123)]


def test_reserved_spot_is_not_released_inventory_and_no_same_clock_retry(facts):
    policy=LongWeeklyPolicy(SourceIndex(facts),"basis");s0,s1=calendar()[:2]
    start(policy,s0);policy.on_order_event(context(s0.entry,base=123*10_000))
    policy.on_order_event(context(s1.decision,base=123*10_000,position=-123))
    ctx=context(s1.entry,base_reserved=123*10_000,position=-123)
    policy.on_order_event(ctx);assert not ctx.commands
    ctx=context(s1.entry,base=123*10_000,position=-123)
    policy.on_order_event(ctx)
    assert [(c.symbol,c.side) for c in ctx.commands]==[(0,-1)]
    again=context(s1.entry,base=123*10_000,position=-123)
    policy.on_order_event(again);assert not again.commands
    released=context(s1.entry,position=-123)
    policy.on_order_event(released)
    assert [(c.symbol,c.side,c.demand_count,c.reduce_only) for c in released.commands]==[(1,1,123,True)]
    flat=context(s1.entry)
    policy.on_order_event(flat)
    assert [(c.symbol,c.side) for c in flat.commands]==[(0,1)]


def test_residual_only_retries_at_later_registered_frontier(facts):
    policy=LongWeeklyPolicy(SourceIndex(facts),"basis");a,b,c=calendar()[:3]
    start(policy,a);policy.on_order_event(context(a.entry,base=100*10_000))
    policy.on_order_event(context(b.decision))
    ctx=context(b.entry,base=100*10_000,position=-100);policy.on_order_event(ctx)
    assert len(ctx.commands)==1
    policy.on_order_event(context(c.decision))
    later=context(c.entry,base=100*10_000,position=-100);policy.on_order_event(later)
    assert [(x.symbol,x.side) for x in later.commands]==[(0,-1)]
    assert policy.active==a.identifier


def test_funding_closes_before_new_entry_and_reserves_block_reopening(facts):
    policy=LongWeeklyPolicy(SourceIndex(facts),"funding");a,b=calendar()[:2]
    start(policy,a);policy.on_order_event(context(b.decision))
    closing=context(b.entry,position=-100);policy.on_order_event(closing)
    assert [(c.side,c.reduce_only) for c in closing.commands]==[(1,True)]
    reserved=context(b.entry,quote_reserved=10);policy.on_order_event(reserved)
    assert not reserved.commands
    ready=context(b.entry);policy.on_order_event(ready)
    assert [(c.side,c.reduce_only) for c in ready.commands]==[(-1,False)]


def test_financed_entry_waits_for_received_loan_and_final_exit_has_no_new_entry(facts):
    policy=LongWeeklyPolicy(SourceIndex(facts),"financed_carry");first=calendar()[0]
    ctx=start(policy,first);assert not ctx.commands
    ctx=context(first.entry,principal=1000*100_000_000);policy.on_order_event(ctx)
    assert len(ctx.commands)==1 and ctx.commands[0].symbol==0
    ctx=context(calendar()[-1].exit,base=10_000,position=-1);policy.on_order_event(ctx)
    assert all(c.side==-1 and c.symbol==0 for c in ctx.commands)


@pytest.mark.parametrize("field",["base","position","principal"])
def test_invalid_known_quantities_fail_closed(field):
    with pytest.raises(ValueError,match="unrepresentable"):
        received(context(0,**{field:None}))


@pytest.mark.parametrize("recipe",["funding","basis","financed_carry"])
def test_long_request_reuses_bindings_but_freezes_full_envelope(facts,recipe):
    request=make_long_request(facts,recipe)
    assert request.as_of==STOP and request.observation_plan.opening_at==START
    assert request.order_bundle.started_at==START
    assert request.order_bundle.maximum_events==request.carry_bundle.maximum_events==180_000
    assert request.order_bundle.profile.maximum_orders==512
    assert len(request.observation_plan.grid_times)==730
    assert not request.operations
    assert request.observation_plan.maximum_snapshots==200_000 and request.observation_plan.maximum_cells==2_000_000
    assert len(request.order_bundle.opportunities)==104*4
    assert len({o.liquidity_id for o in request.order_bundle.opportunities})==104*4
    assert all(o.available_at<STOP and o.maximum_age_ns==0 for o in request.order_bundle.opportunities)
    assert request.order_bundle.initial_risk.profiles[0].effective_at==START
    if recipe=="financed_carry":
        plan=request.order_bundle.package_bundle.plans[0]
        assert len(plan.nodes)==2 and plan.nodes[0].event.payload[-1]==1000*100_000_000
        assert plan.nodes[1].not_before==calendar()[-1].exit+1
        assert all(plan.starts_at<e.economic_at<plan.nodes[1].not_before for e in request.carry_bundle.events if e.kind=="accrue")
    else:
        assert request.order_bundle.package_bundle is None and request.order_bundle.risk_observation_plan is not None
