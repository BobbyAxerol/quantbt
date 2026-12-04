"""Hand-encoded trading and debt, without a native run or requested-fill proxy."""
from copy import deepcopy
import importlib.util
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime.campaign164_combined_oracle import audit
from tools.q121_runtime.campaign164_loan import Q,DAY_NS as D,YEAR_NS
from tools.q121_runtime.family164_oracle import UnsupportedFinancingError

spec=importlib.util.spec_from_file_location("literal_linear_witness",Path(__file__).with_name("test_family164_oracle.py"))
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
DRAW,ACCRUE,REPAY=D//2,7*D//2,17*D//2
BORROW_ID,REPAY_ID=(1<<57)+100,(1<<57)+101
INTERMEDIATE_I,TOTAL_I=41_095_890,109_589_041


@pytest.fixture
def witness():
    events=(h._event(1,"fx",(1,100*D),D,reference="100"),
        h._event(2,"funding_entitlement",(0,0,999999),4*D,reference="100"),
        h._event(3,"funding_payment",(2,),4*D,rate=".01"),
        h._event(4,"mark",(0,100*D),5*D,reference="130"),
        h._event(5,"fx",(1,100*D),5*D,reference="140"),
        h._event(50,"borrow_terms",(0,0,YEAR_NS,0,5000*Q,0,100*D),0,rate="0.05"),
        h._event(51,"accrue",(0,0,0),ACCRUE))
    events[-2].law="nominal_apr"
    request=h._request(events,grids=(8*D,),horizon=9*D)
    for price in (*request.fx,*request.marks):price.maximum_age_ns=100*D
    request.currencies=(NS(quantum="1e-8",rounding="half_even",principal_limit=5000*Q),)*2
    nodes=(h.PackageFinancial(node_id=1,event=h._event(9001,"borrow",(0,0,1000*Q),0),after=(),not_before=0,
            resource=None,reference_node=None,recovery=False),
        h.PackageFinancial(node_id=2,event=h._event(9002,"repay",(0,0,2000*Q,1,1),0),after=(1,),not_before=REPAY,
            resource=None,reference_node=None,recovery=False))
    request.order_bundle.package_bundle=NS(plans=(NS(package_id=1,account=0,policy="sequential",maximum_attempts=1,
        starts_at=DRAW,deadline_at=9*D,nodes=nodes),))
    fills=[(2*D,0,10000,10000,4_000_000),(3*D,1,10000,11000,4_400_000),
        (4*D,1,-5000,12000,2_400_000),(6*D,1,-10000,14000,5_600_000),
        (7*D,1,5000,13000,2_600_000),(8*D,0,-4000,15000,2_400_000)]
    rows=[h._row(0,0,2_000_000_000_000,0,"20000",kind=0),
        h._row(0,50,2_000_000_000_000,0,"20000"),
        h._row(DRAW,BORROW_ID,2_000_000_000_000,0,"20000"),
        h._row(D,1,2_000_000_000_000,0,"20000"),
        h._row(2*D,100,2_000_000_000_000,0,"20000",reserved=10_004_000_000),
        h._row(2*D,101,1_989_996_000_000,100_000_000,"19999.96"),
        h._row(3*D,102,1_989_991_600_000,100_000_000,"19989.916",(10000,110),-10),
        h._row(ACCRUE,51,1_989_991_600_000,100_000_000,"19989.916",(10000,110),-10),
        h._row(4*D,2,1_989_991_600_000,100_000_000,"19989.916",(10000,110),-10),
        h._row(4*D,3,1_989_891_600_000,100_000_000,"19988.916",(10000,110),-10),
        h._row(4*D,103,1_990_389_200_000,100_000_000,"19998.892",(5000,110),-5),
        h._row(5*D,4,1_990_389_200_000,100_000_000,"20013.892",(5000,110),10),
        h._row(5*D,5,1_990_389_200_000,100_000_000,"20053.892",(5000,110),10),
        h._row(6*D,104,1_991_883_600_000,100_000_000,"20063.836",(-5000,140),5),
        h._row(7*D,105,1_992_381_000_000,100_000_000,"20063.81",(0,0)),
        h._row(8*D,106,1_998_378_600_000,60_000_000,"20067.786",(0,0)),
        h._row(8*D,0,1_998_378_600_000,60_000_000,"20067.786",(0,0),kind=4),
        h._row(REPAY,REPAY_ID,1_998_378_600_000,60_000_000,"20067.786",(0,0)),
        h._row(9*D,0,1_998_378_600_000,60_000_000,"20067.786",(0,0),kind=5)]
    traces=[(1,D,D,-1,1,0,0,0,1),(2,4*D,4*D,0,0,10000,0,999999,0),
        (3,4*D,4*D,0,0,10000,-100_000_000,999999,0),
        (4,5*D,5*D,-1,-1,0,0,0,1),(5,5*D,5*D,-1,1,0,0,0,1),
        (50,0,0,0,0,0,0,0,1),(51,ACCRUE,ACCRUE,0,0,1000*Q,INTERMEDIATE_I,0,0),
        (BORROW_ID,DRAW,DRAW,0,0,0,1000*Q,1000*Q,0),
        (REPAY_ID,REPAY,REPAY,0,0,0,1000*Q+TOTAL_I,1000*Q+TOTAL_I,0)]
    result=h._assemble(request,fills,rows,traces,realized=2_500_000_000)
    b=result.observation_history.buffers;b["identities"]=b["identities"].astype(np.uint64)
    for i,(clock,identity) in enumerate(zip(b["clocks"],b["identities"])):
        at=int(clock[0]);identifier=int(identity[0]);low=int(b["wallet_offsets"][i]);wallet=b["wallet_counts"][low]
        if DRAW<=at<REPAY:
            wallet[0]+=1000*Q;wallet[3]=1000*Q
            if at>=ACCRUE:wallet[4]=INTERMEDIATE_I
            b["nav"][i]-=wallet[4]/Q;b["account_nav"][i]-=wallet[4]/Q
        elif at>=REPAY:
            wallet[0]-=TOTAL_I;b["nav"][i]-=TOTAL_I/Q;b["account_nav"][i]-=TOTAL_I/Q
        if identifier in (BORROW_ID,REPAY_ID):b["identities"][i]=(identifier,(1<<63)|identifier,0)
    # Encode these hand-supplied states structurally; no native posting or loan
    # reference function supplies any expected financial amount in this fixture.
    posts=[];counts=[];previous={(0,0):[2_000_000_000_000,0,0,0,0,0,0],(0,1):[0]*7}
    for i,clock in enumerate(b["clocks"]):
        low,high=map(int,b["wallet_offsets"][i:i+2])
        for key,value in zip(b["wallet_keys"][low:high],b["wallet_counts"][low:high]):
            key=tuple(map(int,key))
            for bucket,(before,after) in enumerate(zip(previous[key],value)):
                if before!=after:posts.append((1000+i,int(b["identities"][i,0]),int(clock[0]),int(clock[0]),*key,bucket));counts.append((before,after))
            previous[key]=list(value)
    result.native.posting_metadata=np.array(posts,dtype=np.int64).reshape(-1,7)
    result.native.posting_counts=np.array(counts,dtype=np.int64).reshape(-1,2)
    result.native.balance_counts=np.array(list(previous.values()),dtype=np.int64)
    result.native.nav=float(b["nav"][-1])
    result.native.order_execution.packages=NS(leg_dispositions=["APPLIED","APPLIED"],
        leg_ids=np.array([[1,1],[1,2]],dtype=np.uint64),trace_ids=np.array([[1,1,0],[1,2,0]],dtype=np.uint64),
        trace_values=np.array([[DRAW,1000*Q],[REPAY,2000*Q]],dtype=np.int64),
        trace_kinds=["FINANCIAL_EFFECTIVE","FINANCIAL_EFFECTIVE"])
    return result,request


def test_combined_actual_fill_funding_and_loan_path_has_hand_terminal_values(witness):
    result,request=witness;original=deepcopy(result);receipt=audit(result,request)
    assert receipt["status"]=="RECONCILED_BOUNDED_TRADING_AND_QUOTE_LOAN"
    assert receipt["original_fills"]==6 and receipt["observations_checked"]==19
    assert receipt["interest_quote_count"]==TOTAL_I
    assert receipt["fees_quote_count"]==21_400_000
    assert receipt["funding_quote_count"]==-100_000_000
    assert receipt["realized_perp_quote_count"]==2_500_000_000
    assert receipt["terminal_quote_count"]==1_998_269_010_959
    assert receipt["terminal_spot_count"]==60_000_000 and receipt["terminal_perp_lots"]==0
    assert receipt["terminal_nav"]==pytest.approx(20066.69010959,abs=1e-10)
    assert receipt["terminal_principal_count"]==receipt["terminal_interest_count"]==0
    for name,value in result.observation_history.buffers.items():
        np.testing.assert_array_equal(value,original.observation_history.buffers[name])


def test_principal_is_not_income_at_draw(witness):
    result,request=witness;result.observation_history.buffers["nav"][2]+=1000
    with pytest.raises(AssertionError,match="NAV"):audit(result,request)


def test_interest_cannot_disappear_between_accrual_and_repayment(witness):
    result,request=witness;b=result.observation_history.buffers
    b["wallet_counts"][int(b["wallet_offsets"][7]),4]=0
    with pytest.raises(AssertionError,match="principal/interest"):audit(result,request)


@pytest.mark.parametrize("field",["fee","funding","repay","position","spot","price","posting","terminal"])
def test_independent_components_cannot_be_replaced_by_equal_terminal_nav(witness,field):
    result,request=witness;n=result.native;b=result.observation_history.buffers
    if field=="fee":n.order_execution.report_fee_counts[0]+=1
    elif field=="funding":n.carry_trace[2,6]+=1
    elif field=="repay":n.carry_trace[-1,6]+=1
    elif field=="position":b["position_basis"][0]+=1
    elif field=="spot":b["wallet_counts"][11,0]+=1
    elif field=="price":b["price_values"][7]+=1
    elif field=="posting":n.posting_counts[0,0]+=1
    else:n.balance_counts[0,0]+=1
    with pytest.raises(AssertionError):audit(result,request)


@pytest.mark.parametrize("change",["law","capitalization","late_terms","correction","extra_action","node","source","clock"])
def test_unadmitted_or_unbound_financial_evidence_fails_closed(witness,change):
    result,request=witness
    term=next(e for e in request.carry_bundle.events if e.kind=="borrow_terms")
    if change=="law":term.law="effective_apy"
    elif change=="capitalization":term.payload=(0,0,YEAR_NS,1,5000*Q,0,100*D)
    elif change=="late_terms":term.economic_at=D
    elif change=="correction":term.revision=1
    elif change=="extra_action":result.native.carry_trace=np.vstack([result.native.carry_trace,result.native.carry_trace[-1]+(1,0,0,0,0,0,0,0,0)])
    elif change=="node":result.native.order_execution.packages.leg_ids[1,1]=9
    elif change=="source":result.observation_history.buffers["identities"][2,1]=20
    else:result.native.carry_trace[-1,1]+=1
    with pytest.raises((AssertionError,UnsupportedFinancingError)):audit(result,request)


def test_accepted_label_does_not_replace_committed_financial_identity(witness):
    result,request=witness;result.observation_history.buffers["identities"][2]=(123456,20,0)
    with pytest.raises(AssertionError):audit(result,request)


def test_partial_budget_keeps_principal_instead_of_forgiving_debt(witness):
    result,request=witness;b=result.observation_history.buffers
    node=request.order_bundle.package_bundle.plans[0].nodes[1]
    node.event.payload=(0,0,500*Q,1,1)
    result.native.carry_trace[-1,6:8]=500*Q
    result.native.order_execution.packages.trace_values[1,1]=500*Q
    for i,clock in enumerate(b["clocks"]):
        if clock[0]>=REPAY:
            wallet=b["wallet_counts"][int(b["wallet_offsets"][i])]
            wallet[0]+=500*Q+TOTAL_I;wallet[3]=500*Q+TOTAL_I
    # Preserve the literal after-values while rebuilding only structural chains.
    posts=[];counts=[];previous={(0,0):[2_000_000_000_000,0,0,0,0,0,0],(0,1):[0]*7}
    for i,clock in enumerate(b["clocks"]):
        low,high=map(int,b["wallet_offsets"][i:i+2])
        for key,value in zip(b["wallet_keys"][low:high],b["wallet_counts"][low:high]):
            key=tuple(map(int,key))
            for bucket,(before,after) in enumerate(zip(previous[key],value)):
                if before!=after:posts.append((1000+i,int(b["identities"][i,0]),int(clock[0]),int(clock[0]),*key,bucket));counts.append((before,after))
            previous[key]=list(value)
    result.native.posting_metadata=np.array(posts,dtype=np.int64).reshape(-1,7)
    result.native.posting_counts=np.array(counts,dtype=np.int64).reshape(-1,2)
    result.native.balance_counts=np.array(list(previous.values()),dtype=np.int64)
    receipt=audit(result,request)
    assert receipt["terminal_principal_count"]==50_109_589_041
    assert receipt["terminal_interest_count"]==0
    assert receipt["terminal_quote_count"]==2_048_378_600_000
    assert receipt["terminal_nav"]==pytest.approx(20066.69010959,abs=1e-10)
