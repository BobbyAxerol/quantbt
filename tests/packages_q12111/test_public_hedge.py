"""Actual partial/cancel residual integral, not a projected-zero shortcut."""
from dataclasses import replace

import pytest

from test_public_packages import (balances, command, instrument, opportunity, request,
                                 rows, run)
from quantbt.core.financial_replay import FinancialInstrument, FinancialPrice
from quantbt.core.order_execution import (OrderExecutionScheduledCommand,
    OrderExecutionCommand, OrderExecutionInstrument)
from quantbt.core.package_execution import PackagePlan, PackageTrade, PackageHedge, PackageExecutionBundle
from quantbt.core.product_lifecycle import ProductFactor
from quantbt.core.risk import (RiskRequest,RiskFrame,RiskProfile,CollateralSchedule,
    CollateralTier,MarginParameters)


def hedge_request(*,locus="client"):
    price=lambda v:FinancialPrice(v,0,0,maximum_age_ns=1000)
    fx=(price(1),price(10),price(1))
    risk=RiskRequest(frame=RiskFrame(0,0,fx,(price(10),)),profiles=(RiskProfile(
        account=0,profile_id=1,revision=1,effective_at=0,available_at=0,
        maximum_age_ns=1000,method="gross",collateral=tuple(CollateralSchedule(
            i,(CollateralTier(None,1),)) for i in range(3)),margin=MarginParameters(.1,.05)),))
    factor=ProductFactor(factor_id=1,unit="price",economic_at=0,available_at=0,
        maximum_age_ns=1000,fx_d1=(0,1,0),fx_d2=(0,0,0),mark_d1=(1,),mark_d2=(0,))
    primary=PackageTrade(node_id=1,command=command(0,0,1,100_000,price=10))
    hedge=PackageTrade(node_id=2,command=command(1,1,-1,100_000,price=10))
    plan=PackagePlan(package_id=1,profile_revision=1,account=0,starts_at=2,deadline_at=90,
        policy="hedge_after_primary",locus=locus,nodes=(primary,hedge),maximum_attempts=8,
        hedge=PackageHedge(node_id=2,factor=factor,risk_currency=0,target=0,
            tolerance=.00001,exposure_per_lot=.0001,maximum_lots=100_000))
    position=OrderExecutionInstrument(symbol=1,definition_revision=1,kind="position",
        instrument=0,price_quantum="1",quantity_quantum="0.0001",minimum_lots=1,
        maximum_lots=1_000_000,minimum_quote_notional_count=0,lower_price_ticks=1,
        upper_price_ticks=1000)
    value=request((plan,),(instrument(0,1,0),position),(
        opportunity(0,0,1,10,10,30_000),opportunity(1,1,-1,16,10,20_000),
        opportunity(2,1,-1,22,10,5_000),opportunity(3,1,-1,28,10,5_000)),
        feedback=2,fx=fx,instruments=(FinancialInstrument(0,"0.0001"),),marks=(price(10),))
    cancel=OrderExecutionScheduledCommand(command=OrderExecutionCommand(command_id=900_000,
        action="cancel",order_id=200_000),event_id=900,source_id=900,source_sequence=0,
        economic_at=20,available_at=20,received_at=20)
    # The tiny clock uses nanoseconds, so the 27 BASE*time oracle is 27e-9
    # BASE*seconds. No sleep or missing market path is substituted.
    return replace(value,order_bundle=replace(value.order_bundle,
        profile=replace(value.order_bundle.profile,cancel_latency_ns=4),
        initial_risk=risk,scheduled_commands=(cancel,)))


def test_partial_fill_cancel_pending_and_replacement_never_overhedge():
    result=run(hedge_request())
    packages=result.native.order_execution.packages
    legs=rows(packages,"leg_values")
    assert legs[0]["actual_fill_lots"]==30_000
    assert legs[1]["actual_fill_lots"]==30_000
    assert legs[1]["attempts"]==2
    risk=rows(packages,"package_risk")[0]
    assert risk["actual_residual"]==pytest.approx(0,abs=1e-12)
    assert risk["absolute_residual_seconds"]==pytest.approx(27e-9,abs=1e-15)
    assert not rows(packages,"package_flags")[0]["quantity_complete"]  # Original primary remains 30%.
    summary=result.summary()["packages"]
    assert summary["legs"][0]["requested_count"]==100_000


def test_display_currency_does_not_change_risk_mandate_or_orders():
    original=hedge_request()
    a=run(original)
    # Same native risk currency/frame. Only the final report display is rebased.
    other=replace(original,reporting_currency=2,fx=original.fx)
    b=run(other)
    assert balances(a)==balances(b)
    np=a.native.order_execution.packages
    nq=b.native.order_execution.packages
    assert rows(np,"leg_values")==rows(nq,"leg_values")
    assert rows(np,"package_risk")==rows(nq,"package_risk")


def scaled_request(scale):
    value=hedge_request();bundle=value.order_bundle
    price=lambda p:replace(p,economic_at=p.economic_at*scale,available_at=p.available_at*scale,
                           maximum_age_ns=p.maximum_age_ns*scale)
    initial=bundle.initial_risk
    initial=replace(initial,frame=replace(initial.frame,as_of=initial.frame.as_of*scale,
        fx=tuple(price(p) for p in initial.frame.fx),marks=tuple(price(p) for p in initial.frame.marks)),
        profiles=tuple(replace(p,effective_at=p.effective_at*scale,available_at=p.available_at*scale,
                               maximum_age_ns=p.maximum_age_ns*scale) for p in initial.profiles))
    p=bundle.package_bundle.plans[0];h=p.hedge
    h=replace(h,factor=replace(h.factor,economic_at=h.factor.economic_at*scale,
        available_at=h.factor.available_at*scale,maximum_age_ns=h.factor.maximum_age_ns*scale))
    p=replace(p,starts_at=p.starts_at*scale,deadline_at=p.deadline_at*scale,
        retry_delay_ns=p.retry_delay_ns*scale,hedge=h)
    bundle=replace(bundle,initial_risk=initial,profile=replace(bundle.profile,
        feedback_latency_ns=bundle.profile.feedback_latency_ns*scale,
        cancel_latency_ns=bundle.profile.cancel_latency_ns*scale),
        package_bundle=PackageExecutionBundle(plans=(p,)),
        scheduled_commands=tuple(replace(c,economic_at=c.economic_at*scale,
            available_at=c.available_at*scale,received_at=c.received_at*scale) for c in bundle.scheduled_commands),
        opportunities=tuple(replace(o,economic_at=o.economic_at*scale,available_at=o.available_at*scale,
            received_at=o.received_at*scale,maximum_age_ns=o.maximum_age_ns*scale) for o in bundle.opportunities))
    return replace(value,as_of=value.as_of*scale,order_bundle=bundle,
        fx=tuple(price(p) for p in value.fx),marks=tuple(price(p) for p in value.marks))


@pytest.mark.parametrize("scale",[1_000_000_000,86_400_000_000_000])
def test_sparse_residual_clock_scales_without_dense_replay(scale):
    result=run(scaled_request(scale))
    p=result.native.order_execution.packages
    assert rows(p,"package_risk")[0]["absolute_residual_seconds"]==pytest.approx(27*scale/1e9)
    assert rows(p,"leg_values")[1]["actual_fill_lots"]==30_000


def test_expired_factor_creates_unknown_interval_not_a_zero_risk_extension():
    value=hedge_request();plan=value.order_bundle.package_bundle.plans[0]
    plan=replace(plan,hedge=replace(plan.hedge,factor=replace(plan.hedge.factor,maximum_age_ns=50)))
    value=replace(value,order_bundle=replace(value.order_bundle,
        package_bundle=PackageExecutionBundle(plans=(plan,))))
    result=run(value);output=result.native.order_execution.packages
    risk=result.summary()["packages"]["packages"][0]["risk"]
    assert risk["actual_residual"] is None
    assert risk["unknown_seconds"]==pytest.approx(49e-9)
    assert risk["absolute_residual_seconds"]==pytest.approx(27e-9)
    mandate=result.summary()["packages"]["packages"][0]["hedge_mandate"]
    assert mandate["factor_id"]==1
    assert mandate["risk_currency"]==0
    assert mandate["tolerance"]==.00001


@pytest.mark.parametrize("at,lower,upper",[(23,0.,7.5),(25,.5,7.5)])
def test_adverse_completion_keeps_primary_and_cancel_pending_risk(at,lower,upper):
    result=run(replace(hedge_request(),as_of=at))
    package=result.summary()["packages"]["packages"][0]
    assert package["adverse_status"]=="AVAILABLE_FROZEN_PRICE_FULL_FILL_ENVELOPE"
    assert package["risk"]["adverse_residual_min"]==pytest.approx(lower)
    assert package["risk"]["adverse_residual_max"]==pytest.approx(upper)
    assert package["adverse_completion_paths"]==(4 if at==23 else 2)
