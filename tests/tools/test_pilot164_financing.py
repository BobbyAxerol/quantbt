"""Literal loan arithmetic, without native execution or stored result reuse."""
from fractions import Fraction
from types import SimpleNamespace
import numpy as np
import pytest

from tools.q121_runtime.pilot164_financing import audit,expected,Q
from tools.q121_runtime.pilot164_policy import START,ENTRY,EXIT,END,DAY


def request():
    terms=SimpleNamespace(kind="borrow_terms",law="nominal_apr",rate="0.05",payload=(0,0,365*DAY,0,5000*Q,0,3650*DAY))
    events=[terms]+[SimpleNamespace(kind="accrue",payload=(0,0,0),event_id=i,economic_at=t)
        for i,t in enumerate(range(START+DAY,EXIT,DAY),1)]
    nodes=(SimpleNamespace(event=SimpleNamespace(kind="borrow",payload=(0,0,1000*Q))),
        SimpleNamespace(event=SimpleNamespace(kind="repay",payload=(0,0,2000*Q,1,1)),not_before=EXIT+1))
    return SimpleNamespace(order_bundle=SimpleNamespace(package_bundle=SimpleNamespace(plans=[SimpleNamespace(nodes=nodes,starts_at=ENTRY)])),
        carry_bundle=SimpleNamespace(events=events),as_of=END,
        observation_plan=SimpleNamespace(opening_at=START,grid_times=tuple(range(START+DAY,EXIT,DAY))+(END,)))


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


def fabricated_history(r, *, rejected=False):
    states,_,_=expected(r,rejected=rejected)
    if rejected:
        states += [(at,states[0][1]) for at in r.observation_plan.grid_times]
    else:
        states.append((END,states[-1][1]))
    states.append((END,states[-1][1]))
    wallets=[list(wallet) for _,wallet in states]
    nav=[float(Fraction(w[0]-w[3]-w[4],Q)) for w in wallets]
    count=len(states)
    buffers=dict(valid=[True]*count,clocks=[(at,) for at,_ in states],
        wallet_offsets=list(range(count+1)),wallet_keys=[(0,0)]*count,
        wallet_counts=wallets,position_offsets=[0]*(count+1),position_lots=[],
        kinds=[0]+[4 if at in r.observation_plan.grid_times else 1 for at,_ in states[1:-1]]+[5],
        nav=nav,account_offsets=list(range(count+1)),
        account_ids=[0]*count,account_valid=[True]*count,account_nav=list(nav))
    # These postings are literal fixtures, not calculated by expected().
    traces=[]
    if not rejected:
        traces=[(-1,ENTRY,0,0,0,0,1000*Q,1000*Q,0)]
        deltas=(13_127_854,13_698_630,13_698_630,13_698_630,
            13_698_630,13_698_630,13_698_630)
        traces.extend((i,at,0,0,0,1000*Q,delta,0,0)
            for i,(at,delta) in enumerate(zip(range(START+DAY,EXIT,DAY),deltas,strict=True),1))
        traces.append((-2,EXIT+1,0,0,0,0,100_095_890_410,100_095_890_410,0))
    native=SimpleNamespace(order_execution=SimpleNamespace(original_fill_count=0,
        command_count=0,packages=SimpleNamespace(
            leg_dispositions=["REJECTED","REJECTED"] if rejected else ["APPLIED","APPLIED"])),
        carry_trace=np.array(traces,dtype=np.int64).reshape(-1,9),
        balance_keys=np.array([(0,0)],dtype=np.int64),
        balance_counts=np.array([wallets[-1]],dtype=np.int64),nav=nav[-1])
    return SimpleNamespace(native=native,
        observation_history=SimpleNamespace(complete=True,buffers=buffers))


def test_audit_accepts_complete_literal_flat_loan_history():
    r=request()
    result=fabricated_history(r)
    receipt=audit(result,r)
    assert receipt["status"]=="RECONCILED_LITERAL_FLAT_LOAN"
    assert receipt["observations_checked"]==12
    assert receipt["interest_quote_count"]==95_890_410
    assert receipt["peak_principal_count"]==1000*Q
    assert receipt["terminal_quote_count"]==1_999_904_109_590
    assert receipt["maximum_nav_abs_error"]==0
    assert receipt["capacity_rejected"] is False


def test_audit_accepts_capacity_rejected_flat_control():
    r=request()
    r.carry_bundle.events[0].payload=(0,0,365*DAY,0,500*Q,0,3650*DAY)
    result=fabricated_history(r,rejected=True)
    receipt=audit(result,r,rejected=True)
    assert receipt["status"]=="RECONCILED_LITERAL_FLAT_LOAN"
    assert receipt["observations_checked"]==10
    assert receipt["interest_quote_count"]==0
    assert receipt["peak_principal_count"]==0
    assert receipt["terminal_quote_count"]==20_000*Q
    assert receipt["capacity_rejected"] is True


@pytest.mark.parametrize("field,message",[
    ("nav","loan NAV books proceeds as income"),
    ("account_nav","loan account NAV differs"),
])
def test_audit_rejects_principal_as_income_nav(field,message):
    r=request()
    result=fabricated_history(r)
    result.observation_history.buffers[field][1]=21_000.
    with pytest.raises(AssertionError,match=message):audit(result,r)


def test_audit_rejects_missing_daily_accrual_at_grid():
    r=request()
    result=fabricated_history(r)
    buffers=result.observation_history.buffers
    buffers["wallet_counts"][2]=list(buffers["wallet_counts"][1])
    buffers["nav"][2]=buffers["account_nav"][2]=20_000.
    with pytest.raises(AssertionError,match="omits due financial events"):audit(result,r)


@pytest.mark.parametrize("component",[0,3,4])
def test_audit_rejects_incorrect_daily_wallet(component):
    r=request()
    result=fabricated_history(r)
    result.observation_history.buffers["wallet_counts"][2][component]+=1
    with pytest.raises(AssertionError,match="wallet differs from literal"):audit(result,r)


@pytest.mark.parametrize("component",[3,4])
@pytest.mark.parametrize("location",["history","terminal"])
def test_audit_rejects_wrong_final_debt(location,component):
    r=request()
    result=fabricated_history(r)
    if location=="history":
        result.observation_history.buffers["wallet_counts"][-1][component]=Q
        message="wallet differs from literal"
    else:
        result.native.balance_counts[0,component]=Q
        message="terminal financing state does not reconcile"
    with pytest.raises(AssertionError,match=message):audit(result,r)


def test_audit_rejects_incorrect_literal_daily_carry_trace():
    r=request()
    result=fabricated_history(r)
    result.native.carry_trace[1,6]+=1
    with pytest.raises(AssertionError,match="per-event Actual/365 rounded accrual differs"):
        audit(result,r)


def test_audit_requires_applied_borrow_and_repayment():
    r=request()
    result=fabricated_history(r)
    result.native.order_execution.packages.leg_dispositions[1]="REJECTED"
    with pytest.raises(AssertionError,match="lifecycle is incomplete"):audit(result,r)


def test_audit_rejects_claimed_complete_history_without_requested_grid():
    r=request();result=fabricated_history(r)
    result.observation_history.buffers["kinds"][2]=1
    with pytest.raises(AssertionError,match="coverage differs"):audit(result,r)


def test_audit_rejects_omitted_borrow_state_even_when_grid_remains():
    r=request();result=fabricated_history(r)
    b=result.observation_history.buffers
    b["wallet_counts"][1]=list(b["wallet_counts"][0])
    b["nav"][1]=b["account_nav"][1]=20_000.
    with pytest.raises(AssertionError,match="omits intermediate"):audit(result,r)
