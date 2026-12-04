"""A collateral-profile shock produces declared real reduction orders, not PnL."""
from dataclasses import replace

from test_public_packages import command, opportunity, request, rows, run
from test_public_hedge import hedge_request
from quantbt.core.financial_replay import FinancialInstrument, FinancialPrice
from quantbt.core.order_execution import OrderExecutionInstrument
from quantbt.core.package_events import PackageRiskUpdate
from quantbt.core.package_execution import PackagePlan,PackageTrade,PackageExecutionBundle
from quantbt.core.risk import MarginParameters
from quantbt.core.carry import CarryBundle,CarryEvent


def shock_request(as_of=100):
    original=hedge_request()
    initial=original.order_bundle.initial_risk
    changed=replace(initial,frame=replace(initial.frame,as_of=5),
        profiles=tuple(replace(p,revision=2,effective_at=5,available_at=5,
            margin=MarginParameters(.5,.4)) for p in initial.profiles))
    close=replace(command(0,0,1,2,price=10),reduce_only=True)
    plan=PackagePlan(package_id=1,profile_revision=1,account=0,starts_at=2,
        deadline_at=90,policy="concurrent",recovery_policy="unwind",risk_recovery=True,
        nodes=(PackageTrade(node_id=1,command=close,recovery=True),))
    instrument=OrderExecutionInstrument(symbol=0,definition_revision=1,kind="position",
        instrument=0,price_quantum="1",quantity_quantum="1",minimum_lots=1,
        maximum_lots=100,minimum_quote_notional_count=0,lower_price_ticks=1,upper_price_ticks=1000)
    # Initial gross exposure20, equity5: IM2/MM1. The shock makes IM10/MM8.
    value=request((plan,),(instrument,),(opportunity(0,0,1,10,10,2),),as_of=as_of,
        balances=((0,0,(50_000,0,0,0,0,0,0)),),
        instruments=(FinancialInstrument(0,"1"),),opening_positions=((0,0,-2,10.,0),),
        fx=initial.frame.fx,marks=initial.frame.marks,
        risk_request=replace(changed,frame=replace(changed.frame,as_of=as_of)))
    observation=PackageRiskUpdate(event_id=800,source_id=800,source_sequence=0,
        economic_at=5,available_at=5,received_at=8,request=changed)
    package=PackageExecutionBundle(plans=(plan,),risk_updates=(observation,))
    return replace(value,order_bundle=replace(value.order_bundle,
        initial_risk=initial,package_bundle=package))


def test_client_waits_for_shock_receipt_before_declared_liquidation():
    before=run(shock_request(7))
    assert before.native.position_lots.tolist()==[-2]
    assert before.native.order_execution.command_count==0
    assert not rows(before.native.order_execution.packages,"package_flags")[0]["lifecycle_complete"]
    after=run(shock_request())
    assert after.native.position_lots.tolist()==[0]
    assert after.native.order_execution.original_fill_count==1
    assert after.nav==5.0
    assert rows(after.native.order_execution.packages,"leg_values")[0]["actual_fill_lots"]==2
    assert rows(after.native.order_execution.packages,"package_flags")[0]["lifecycle_complete"]


def test_unrelated_carry_cannot_revert_an_explicit_risk_mark_snapshot():
    value=shock_request()
    package=value.order_bundle.package_bundle
    observed=package.risk_updates[0]
    mark=FinancialPrice(20.,5,5,maximum_age_ns=1000)
    changed=replace(observed.request,frame=replace(observed.request.frame,marks=(mark,)),
        profiles=tuple(replace(p,margin=MarginParameters(.1,.05)) for p in observed.request.profiles))
    observed=replace(observed,received_at=20,request=changed)
    plan=replace(package.plans[0],locus="native",starts_at=7)
    # Borrow terms change no market price. A physical mark20 packet must not be
    # replaced by the older report-display mark10 when this event is processed.
    terms=CarryEvent(event_id=801,source_id=801,source_sequence=0,kind="borrow_terms",
        payload=(0,0,10,0,0,0,1000),economic_at=6,available_at=6,received_at=6)
    bundle=replace(value.order_bundle,package_bundle=PackageExecutionBundle(
        plans=(plan,),risk_updates=(observed,)))
    value=replace(value,order_bundle=bundle,carry_bundle=CarryBundle(events=(terms,)),
        risk_request=replace(changed,frame=replace(changed.frame,as_of=100)))
    before=run(replace(value,as_of=9,risk_request=replace(changed,frame=replace(changed.frame,as_of=9))))
    assert before.native.order_execution.command_count==1
    after=run(value)
    assert after.native.position_lots.tolist()==[0]
    assert after.native.order_execution.original_fill_count==1
