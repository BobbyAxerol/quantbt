"""A joint-only scenario offset must use real fills and final native risk."""
from dataclasses import replace

import pytest

from test_public_packages import command, opportunity, request, rows, run, balances
from quantbt.core.financial_replay import FinancialInstrument,FinancialPrice
from quantbt.core.order_execution import OrderExecutionInstrument
from quantbt.core.package_execution import PackagePlan,PackageTrade
from quantbt.core.risk import (RiskFrame,RiskRequest,RiskProfile,RiskScenario,
    CollateralSchedule,CollateralTier,MarginParameters)


def joint_request(*,asymmetric=False,policy="sim_account_atomic"):
    price=lambda p:FinancialPrice(p,0,0,maximum_age_ns=1000)
    frame=RiskFrame(0,0,(price(1),price(1),price(1)),(price(100),price(100)))
    scenarios=[RiskScenario(1,replace(frame,marks=(price(90),price(90))),(1.,1.,1.)),
               RiskScenario(2,replace(frame,marks=(price(110),price(110))),(1.,1.,1.))]
    if asymmetric:
        scenarios.append(RiskScenario(3,replace(frame,marks=(price(90),price(110))),(1.,1.,1.)))
    risk=RiskRequest(frame=frame,profiles=(RiskProfile(0,1,1,0,0,1000,"scenario",
        tuple(CollateralSchedule(c,(CollateralTier(None,1.),)) for c in range(3)),
        MarginParameters(1.,1.)),),scenarios=tuple(scenarios))
    nodes=(PackageTrade(node_id=1,command=command(0,0,1,1,price=100)),
           PackageTrade(node_id=2,command=command(1,1,-1,1,price=100)))
    plan=PackagePlan(package_id=1,profile_revision=1,account=0,starts_at=10,
        deadline_at=90,policy=policy,nodes=nodes)
    instruments=tuple(OrderExecutionInstrument(symbol=i,definition_revision=1,
        kind="position",instrument=i,price_quantum="1",quantity_quantum="1",
        minimum_lots=1,maximum_lots=100,minimum_quote_notional_count=0,
        lower_price_ticks=1,upper_price_ticks=1000) for i in range(2))
    value=request((plan,),instruments,(opportunity(0,0,1,5,100,1),
        opportunity(1,1,-1,5,100,1)),balances=((0,0,(50_000,0,0,0,0,0,0)),),
        instruments=(FinancialInstrument(0,"1"),FinancialInstrument(0,"1")),
        marks=frame.marks,fx=frame.fx,
        risk_request=replace(risk,frame=replace(frame,as_of=100),
            scenarios=tuple(replace(s,frame=replace(s.frame,as_of=100)) for s in scenarios)))
    return replace(value,order_bundle=replace(value.order_bundle,initial_risk=risk))


def test_joint_atomic_offset_passes_while_independent_openings_fail():
    result=run(joint_request())
    assert result.native.position_lots.tolist()==[1,-1]
    assert result.native.order_execution.original_fill_count==2
    assert balances(result)[(0,0)]==(50_000,0,0,0,0,0,0)
    assert rows(result.native.order_execution.packages,"package_values")[0]["actual_matched_units"]==1
    risk=result.summary()["risk"]["actual"]["units"][0]
    assert risk["initial_shortfall"]==0
    assert risk["maintenance_shortfall"]==0
    independent=run(joint_request(policy="concurrent"))
    assert independent.native.order_execution.original_fill_count==0
    assert balances(independent)[(0,0)]==(50_000,0,0,0,0,0,0)


def test_joint_final_adverse_scenario_rejects_without_phantom_positions():
    result=run(joint_request(asymmetric=True))
    assert result.native.order_execution.original_fill_count==0
    assert result.native.order_execution.order_count==0
    assert balances(result)[(0,0)]==(50_000,0,0,0,0,0,0)
    assert sum(abs(int(v)) for v in result.native.position_lots)==0
    assert rows(result.native.order_execution.packages,"package_values")[0]["actual_matched_units"]==0
    assert "ATOMIC_FINAL_RISK_SHORTFALL_WORSENED" in result.native.order_execution.packages.trace_reasons
