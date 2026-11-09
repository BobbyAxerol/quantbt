"""Literal loan arithmetic, without native execution or stored result reuse."""
from fractions import Fraction
from types import SimpleNamespace
import pytest

from tools.q121_runtime.pilot164_financing import expected,Q
from tools.q121_runtime.pilot164_policy import START,ENTRY,EXIT,DAY


def request():
    terms=SimpleNamespace(kind="borrow_terms",law="nominal_apr",rate="0.05",payload=(0,0,365*DAY,0,5000*Q,0,3650*DAY))
    events=[terms]+[SimpleNamespace(kind="accrue",payload=(0,0,0),event_id=i,economic_at=t)
        for i,t in enumerate(range(START+DAY,EXIT,DAY),1)]
    nodes=(SimpleNamespace(event=SimpleNamespace(kind="borrow",payload=(0,0,1000*Q))),
        SimpleNamespace(event=SimpleNamespace(kind="repay",payload=(0,0,2000*Q,1,1)),not_before=EXIT+1))
    return SimpleNamespace(order_bundle=SimpleNamespace(package_bundle=SimpleNamespace(plans=[SimpleNamespace(nodes=nodes,starts_at=ENTRY)])),
        carry_bundle=SimpleNamespace(events=events),observation_plan=SimpleNamespace(opening_at=START))


def test_seven_day_daily_event_rounding_is_not_one_terminal_rounding():
    states,intervals,total=expected(request())
    assert total==95_890_410 and states[-1][1]==(1_999_904_109_590,0,0,0,0,0,0)
    assert intervals[0][1]==13_127_854
    assert len(intervals)==7 and intervals[-1][1]==13_698_630
    assert round(Fraction(1000*Q,20)*Fraction(7,365))==95_890_411


def test_insufficient_declared_capacity_is_not_a_loan_or_income():
    r=request();r.carry_bundle.events[0].payload=(0,0,365*DAY,0,500*Q,0,3650*DAY)
    states,intervals,total=expected(r,rejected=True)
    assert len(states)==1 and not intervals and total==0


def test_changed_rate_law_requires_a_different_oracle():
    r=request();r.carry_bundle.events[0].law="effective_apy"
    with pytest.raises(ValueError,match="Actual/365"):expected(r)
