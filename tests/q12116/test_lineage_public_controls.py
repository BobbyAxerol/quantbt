"""Input/oracle/custody qualification only; no native owner or endpoint call."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
import hashlib
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime.lineage167_public_capture import retain_invocations
from tools.q121_runtime.lineage167_public_inputs import (alias_configuration,definitions,expected_counts,
    market,admitted_request,admitted_windows,JAN,FEB,MAR,APR,DAY,HOUR)
from tools.q121_runtime.lineage167_public_oracle import account,score,check_request,lineage


def request():
    from quantbt.core.financial_wfo import FinancialWfoBuildRequestV1,FinancialWfoPeriodV1,FinancialWfoPolicyV1
    ns=definitions();provider=ns["provider"]()
    period=FinancialWfoPeriodV1(opening_at_ns=31*DAY,closing_at_ns=36*DAY,
        first_action_at_ns=31*DAY+HOUR,interval_ns=HOUR)
    return provider.prepare(FinancialWfoBuildRequestV1(period=period,
        policies=(FinancialWfoPolicyV1(period=period,params={"scale":1}),),
        account_role="independent_diagnostic",source_signature="a"*64,
        economics_id=provider.economics_id,retention="score")).request


def test_authenticated_fixture_builds_only_typed_inputs_and_exact_calendar():
    frame=market();value=request()
    assert len(frame)==90*24 and str(frame.index.tz)=="UTC"
    assert frame.index[0].isoformat()=="2021-01-01T01:00:00+00:00"
    assert frame.index[-1].isoformat()=="2021-04-01T00:00:00+00:00"
    assert value.order_bundle.opportunities==() and value.order_bundle.scheduled_commands==()
    assert value.retention=="score" and len(value.operations)==5
    expected=expected_counts(value)
    assert expected["claims"]==9 and expected["interest"]==3 and expected["nav"]==20006


def native(value):
    wanted=expected_counts(value)
    return NS(balance_keys=np.array([0,0],dtype=np.uint32),
        balance_counts=np.array([20000,0,0,0,wanted["interest"],wanted["claims"],0],dtype=np.int64),
        position_lots=np.empty(0,dtype=np.int64),status="COMPLETE",nav=float(wanted["nav"]),
        actual_work=NS(capture_complete=True,original_nonzero_fills=0,command_status="MEASURED",
            submitted_commands=0,scored_bars=None,scored_bars_status="NOT_APPLICABLE"))


@pytest.mark.parametrize("change",[None,"cash","interest","claims","nav","status","fills","commands","bars"])
def test_independent_money_and_work_negative_controls(change):
    value=request();out=native(value)
    if change in ("cash","interest","claims"):
        out.balance_counts[{"cash":0,"interest":4,"claims":5}[change]]+=1
    elif change=="nav":out.nav+=1
    elif change=="status":out.status="INCOMPLETE"
    elif change=="fills":out.actual_work.original_nonzero_fills=1
    elif change=="commands":out.actual_work.submitted_commands=1
    elif change=="bars":out.actual_work.scored_bars=5
    if change:
        with pytest.raises(ValueError):account(out,value)
    else:assert account(out,value)["nav"]==20006


def test_daily_score_oracle_uses_opening_and_keeps_flat_days():
    value=request();wanted=expected_counts(value)
    nav=20000+np.cumsum(wanted["increments"],dtype=np.int64)
    returns=nav/np.r_[20000,nav[:-1]]-1.
    out=NS(end_times_ns=np.array(wanted["grid_times"]),nav=nav.astype(float),returns=returns,
        opening_nav=20000,sample_count=5,valid=np.ones(5,dtype=bool),
        raw_sharpe=np.sqrt(365)*returns.mean()/returns.std(ddof=1))
    assert score(out,value)["sample_count"]==5
    out.returns=returns+0.0001
    with pytest.raises(AssertionError):score(out,value)


@pytest.mark.parametrize("observation_error,publish_error",[(False,False),(True,False),(True,True)])
def test_harness_keeps_original_observation_error_and_restores_hooks(monkeypatch,tmp_path,
        observation_error,publish_error):
    from quantbt.optimization import financial_work_capture as module
    original=ValueError("registered observation failure")
    result_value=object();events=[]
    class Fake:
        invocation=1;parent=4;route="static";request="a"*64
        def call(self,name,delegate,*args):events.append("call");return delegate(*args)
        def result(self,value):
            events.append("observe")
            if observation_error:raise original
            return result_value
    monkeypatch.setattr(module,"_FinancialInvocation",Fake)
    original_call,original_result=Fake.call,Fake.result
    def publish(path,value):
        events.append("publish")
        assert value.native=="literal native double"
        if publish_error:raise RuntimeError("registered publisher failure")
        return dict(saved=True)
    with retain_invocations(tmp_path/"case",maximum=1,request_by_span={},publish=publish) as custody:
        actor=Fake()
        if observation_error:
            with pytest.raises(ValueError) as error:actor.result("literal native double")
            assert error.value is original
        else:assert actor.result("literal native double") is result_value
    assert events==["observe","publish"]
    assert Fake.call is original_call and Fake.result is original_result


def test_invocation_budget_is_durable_and_stops_before_second_delegate(monkeypatch,tmp_path):
    from quantbt.optimization import financial_work_capture as module
    calls=[]
    class Fake:
        invocation=1;parent=4;route="static";request="a"*64
        def call(self,name,delegate,*args):return delegate(*args)
        def result(self,value):return None
    monkeypatch.setattr(module,"_FinancialInvocation",Fake)
    requests={}
    with retain_invocations(tmp_path/"case",maximum=1,request_by_span=requests,publish=lambda *a:None) as custody:
        actor=Fake()
        actor.call("batch",lambda request:calls.append(request),"literal request")
        with pytest.raises(RuntimeError,match="budget exhausted"):
            actor.call("batch",lambda request:calls.append(request),"must not run")
        assert len(custody.attempted)==1 and (tmp_path/"case/attempts/001.json").is_file()
    assert calls==["literal request"] and requests=={4:"literal request"}


@pytest.mark.parametrize("original_error",[False,True])
def test_snapshot_custody_keeps_successful_prefix_and_does_not_mask_original(tmp_path,original_error):
    from tools.q121_runtime.lineage167_public_worker import persist_capture
    class Snapshot:
        def metadata(self):return dict(status="literal immutable snapshot")
    class Capture:
        def snapshot(self):return Snapshot()
        def financial_snapshot(self):raise TypeError("registered snapshot capture failure")
        def lineage_snapshot(self):return Snapshot()
    original=ValueError("registered financial failure") if original_error else None
    if original_error:persist_capture(Capture(),tmp_path,original)
    else:
        with pytest.raises(ValueError,match="incomplete public lineage"):
            persist_capture(Capture(),tmp_path,original)
    assert (tmp_path/"source.json").is_file() and (tmp_path/"lineage.json").is_file()
    assert not (tmp_path/"work.json").exists()


def test_alias_config_projection_has_valid_declared_budget_without_mutating_caller():
    from dataclasses import dataclass,field
    @dataclass(frozen=True)
    class Config:
        optimization_mode:str="none"
        optuna_trials:int=0
        optimization_schedule:str="global"
        candidate_selection_metric:str="robust_decay"
        metadata:dict=field(default_factory=lambda:dict(marker="unchanged"))
    original=Config();projected=alias_configuration(original)
    assert projected.optuna_trials==1 and projected.optimization_schedule=="per_fold_causal"
    assert projected.optimization_mode=="mode_4_is_only_robust"
    assert projected.metadata==dict(marker="unchanged",deterministic_is_shard_reuse="no_rng_v1",wfo_execution_reuse="off")
    assert original.optuna_trials==0 and original.metadata==dict(marker="unchanged")


@pytest.mark.parametrize("kind,windows",[
    ("public-fixed",((JAN,FEB,"score"),(FEB,MAR,"score"),(JAN,MAR,"score"),
        (MAR,APR,"score"),(FEB,APR,"score"),(FEB,APR,"score"),(FEB,APR,"audit"))),
    ("exact-alias",((JAN,FEB,"score"),(JAN,MAR,"score")))])
def test_exact_admitted_request_calendar_is_independent_of_output(kind,windows):
    from quantbt.core.financial_wfo import FinancialWfoBuildRequestV1,FinancialWfoPeriodV1,FinancialWfoPolicyV1
    provider=definitions()["provider"]()
    assert admitted_windows(kind)==windows
    for ordinal,(opening,closing,retention) in enumerate(windows,1):
        period=FinancialWfoPeriodV1(opening_at_ns=opening,closing_at_ns=closing,
            first_action_at_ns=opening+HOUR,interval_ns=HOUR)
        built=provider.prepare(FinancialWfoBuildRequestV1(period=period,
            policies=(FinancialWfoPolicyV1(period=period,params={"scale":1}),),
            account_role="independent_diagnostic",source_signature="a"*64,
            economics_id=provider.economics_id,retention=retention)).request
        assert check_request(built,kind=kind,ordinal=ordinal)["grid_times"]==tuple(range(opening+DAY,closing+1,DAY))


@pytest.mark.parametrize("change",["window","gap","reverse","duplicate","tail","retention","scale","operation_clock","opening"])
def test_request_guard_rejects_unauthorized_inputs_before_execution(change):
    value=admitted_request("public-fixed",1)
    plan=value.observation_plan
    if change=="window":value=admitted_request("public-fixed",2)
    elif change in {"gap","reverse","duplicate","tail"}:
        grid=plan.grid_times
        grid={"gap":grid[:4]+grid[5:],"reverse":grid[::-1],
            "duplicate":grid[:4]+(grid[3],)+grid[4:],"tail":grid[:-1]}[change]
        changed_plan=(NS(opening_at=plan.opening_at,grid_times=grid) if change in {"reverse","duplicate"}
            else replace(plan,grid_times=grid))
        value=replace(value,observation_plan=changed_plan)
    elif change=="retention":value=replace(value,retention="audit")
    elif change=="opening":value=replace(value,opening_balances=((0,0,(20001,0,0,0,0,0,0)),))
    else:
        first=value.operations[0]
        first=replace(first,**({"payload":(0,0,2*first.payload[2])} if change=="scale"
            else {"economic_at":first.economic_at+1}))
        value=replace(value,operations=(first,)+value.operations[1:])
    with pytest.raises(ValueError):check_request(value,kind="public-fixed",ordinal=1)


@pytest.mark.parametrize("ordinal",[0,-1,8,True])
def test_request_guard_rejects_outside_roster_ordinals(ordinal):
    with pytest.raises(ValueError):check_request(admitted_request("public-fixed",1),kind="public-fixed",ordinal=ordinal)


@pytest.mark.parametrize("grid",[(32*DAY,34*DAY,36*DAY),(33*DAY,34*DAY,35*DAY,36*DAY)])
def test_amount_oracle_does_not_accept_arbitrary_post_opening_midnights(grid):
    value=request()
    value=replace(value,observation_plan=replace(value.observation_plan,grid_times=grid))
    with pytest.raises(ValueError):expected_counts(value)


def literal_lineage(kind):
    from quantbt.metrics._financial_wfo_identity import request_identity
    public=kind=="public-fixed"
    candidate=hashlib.sha256(b'{"scale":1}').hexdigest()[:24]
    schedule="global" if public else "per_fold_causal"
    descriptors=[("candidate_is",0,JAN,FEB,"in-sample scoring",None),
        ("counterfactual_forward",0,FEB,MAR,"out-of-sample scoring",None),
        ("candidate_is",1,JAN,MAR,"in-sample scoring",None),
        ("counterfactual_forward",1,MAR,APR,"out-of-sample scoring",None),
        ("deployment",None,FEB,APR,None,None),
        ("selected_replay",None,FEB,APR,"score",None),
        ("selected_replay",None,FEB,APR,"audit",None)] if public else [
        ("candidate_is",0,JAN,FEB,"anti-leakage in-sample search",None),
        ("candidate_is",0,JAN,FEB,"is-only robustness subperiod 0",1),
        ("candidate_is",1,JAN,MAR,"anti-leakage in-sample search",None),
        ("candidate_is",1,JAN,MAR,"is-only robustness subperiod 0",3)]
    sources=[];tasks=[];bridges=[];physical=[];packets=[];requests={}
    generation_specs=[(f,c,ctx) for _,f,_,c,ctx,a in descriptors if f is not None and a is None]
    if public:generation_specs.extend([(0,MAR,"out-of-sample generation"),(1,APR,"out-of-sample generation")])
    generations={}
    for number,(fold,closing,context) in enumerate(generation_specs,1):
        generations[(fold,closing,context)]=number
        sources.append(dict(id=number,kind="strategy_evaluation",source="WalkForwardEngine.strategy.build_signal",
            outcome="COMPLETE",labels=list(dict(
            fold_id=fold,cutoff_ns=closing,context=context,schedule=schedule,candidate_id=candidate).items())))
    for number,(role,fold,opening,closing,context,alias) in enumerate(descriptors,1):
        labels=dict(fold_id=fold,first_sample_ns=opening+HOUR,cutoff_ns=closing,
            requested_samples=(closing-opening)//HOUR,context=context,schedule=schedule,
            requested_retention="score",stage="fixed_or_post_selection_evaluation" if public else "is_search",
            trial_id=0,study_id=0,candidate_id=candidate)
        if fold is not None:
            ids=[generations[(fold,closing,context if public else "anti-leakage in-sample search")]]
        elif role=="deployment":
            ids=[generations[(0,MAR,"out-of-sample generation")],generations[(1,APR,"out-of-sample generation")]]
            labels=dict(schedule="global",retention="score")
        else:
            ids=[];labels=dict(generation_contract="prebuilt_financial_window_no_strategy_dispatch_v1",
                policy="same_sealed_deployment",retention=context)
        task=dict(id=number,role=role,labels=list(labels.items()),generation_ids=ids,
            disposition="ALIAS" if alias else "PHYSICAL",outcome="REUSED" if alias else "COMPLETE",
            source_task_id=alias,financial_span_id=None,request_contract=None,bridge_invocations=[],account_entered=False)
        if not alias:
            invocation=len(bridges)+1;span=100+invocation
            value=admitted_request(kind,invocation);contract=request_identity(value);requests[span]=value
            task.update(financial_span_id=span,request_contract=contract,bridge_invocations=[invocation],
                account_entered=True,account_outcome="COMPLETE",window_outcome="COMPLETE")
            sources.append(dict(id=span,kind="financial_window",source="execute_financial_window",
                outcome="COMPLETE",request_contract=contract,
                labels=list(dict(opening_at_ns=opening,closing_at_ns=closing,first_action_at_ns=opening+HOUR,
                    retention=value.retention,route="event_driven",continuous_deployment=public and invocation>=5).items())))
            triple=dict(invocation=invocation,source_span_id=span,request_contract=contract)
            bridges.append(NS(**triple,capture_complete=True,outcome="COMPLETE",user_callbacks=0,
                execution_crossings=1,calls=(("batch",1),),route="static"))
            physical.append(dict(**triple,task_id=number,capture_complete=True,outcome="COMPLETE"))
            packets.append(dict(**triple,path=f"accounts/{invocation}",native=native(value),
                manifest=dict(binding=dict(**triple,kind=kind),complete_output=True)))
        tasks.append(task)
    data=dict(run_id="literal",producer_revision="a"*64,capture_closed=True,coverage_complete=True,reasons=[],
        physical_account_count=len(bridges),logical_task_count=len(tasks),strategy_evaluations=len(generation_specs),
        logical_tasks=tasks,source_spans=sources,physical_accounts=physical,orphan_generation_ids=[],full_study_qualified=False)
    return data,NS(records=bridges,identity_status="VERIFIED_CLOSED",run_id="literal",producer_revision="a"*64),packets,requests


@pytest.mark.parametrize("kind",["public-fixed","exact-alias"])
@pytest.mark.parametrize("change",[None,"fold","cutoff","samples","generation","generation_fold","window",
    "alias","packet_invocation","packet_span","packet_request","manifest_invocation","manifest_span",
    "manifest_request","bridge_span","duplicate_path","missing_packet","wrong_request","roster"])
def test_exact_roster_and_packet_joins_reject_forged_complete_summary(kind,change):
    data,financial,packets,requests=literal_lineage(kind)
    tasks=data["logical_tasks"]
    if change in {"fold","cutoff","samples"}:
        labels=dict(tasks[0]["labels"])
        key={"fold":"fold_id","cutoff":"cutoff_ns","samples":"requested_samples"}[change]
        labels[key]+=1;tasks[0]["labels"]=list(labels.items())
    elif change=="generation":tasks[0]["generation_ids"]=tasks[2]["generation_ids"]
    elif change=="generation_fold":
        source=next(s for s in data["source_spans"] if s["kind"]=="strategy_evaluation")
        labels=dict(source["labels"]);labels["fold_id"]=9;source["labels"]=list(labels.items())
    elif change=="window":
        source=next(s for s in data["source_spans"] if s["kind"]=="financial_window")
        labels=dict(source["labels"]);labels["opening_at_ns"]+=DAY;source["labels"]=list(labels.items())
    elif change=="alias":tasks[1 if kind=="exact-alias" else 0]["source_task_id"]=3
    elif change and change.startswith(("packet_","manifest_")):
        target=packets[0] if change.startswith("packet_") else packets[0]["manifest"]["binding"]
        key=change.split("_",1)[1]
        key={"span":"source_span_id","request":"request_contract"}.get(key,key)
        target[key]="b"*64 if key=="request_contract" else 999
    elif change=="bridge_span":financial.records[0].source_span_id=999
    elif change=="duplicate_path":packets[1]["path"]=packets[0]["path"]
    elif change=="missing_packet":packets.pop()
    elif change=="wrong_request":requests[next(iter(requests))]=admitted_request(kind,2)
    elif change=="roster":tasks[0],tasks[2]=tasks[2],tasks[0]
    snapshot=NS(metadata=lambda:deepcopy(data))
    if change:
        with pytest.raises(ValueError):lineage(snapshot,financial,kind=kind,packets=packets,requests=requests)
    else:assert lineage(snapshot,financial,kind=kind,packets=packets,requests=requests)["physical_accounts"]==len(packets)


@pytest.mark.parametrize("failure",[None,"request","validation"])
def test_capture_retains_request_before_dispatch_and_packet_before_fail_stop(monkeypatch,tmp_path,failure):
    from quantbt.optimization import financial_work_capture as module
    from tools.q121_runtime import qualify as q
    events=[];requests={};original=ValueError("registered cold gate")
    class Fake:
        invocation=1;parent=4;route="static";request="a"*64
        def call(self,name,delegate,*args):return delegate(*args)
        def result(self,value):events.append("observe");return "adapted"
    monkeypatch.setattr(module,"_FinancialInvocation",Fake)
    def retain_request(row,value):
        assert (tmp_path/"case/attempts/001.json").is_file()
        assert requests=={4:"original request"}
        q.save(tmp_path/"retained-request.json",dict(request=value,invocation=row["invocation"]))
        events.append("request_saved")
        if failure=="request":raise original
    def publish(path,value):events.append("packet_saved");return dict(native=value.native)
    def validate(saved,value,row):
        assert saved["native"]=="original native" and value=="original request" and row["invocation"]==1
        events.append("validate")
        if failure=="validation":raise original
    with retain_invocations(tmp_path/"case",maximum=3,request_by_span=requests,publish=publish,
            retain_request=retain_request,validate=validate) as custody:
        actor=Fake()
        def execute(value):events.append("delegate");return "original native"
        if failure=="request":
            with pytest.raises(ValueError) as error:actor.call("batch",execute,"original request")
        else:
            result=actor.call("batch",execute,"original request")
            if failure=="validation":
                with pytest.raises(ValueError) as error:actor.result(result)
                assert len(custody.saved)==1
            else:assert actor.result(result)=="adapted"
        if failure:
            assert error.value is original
            actor.invocation=2;actor.parent=5
            with pytest.raises(RuntimeError,match="further dispatch forbidden"):
                actor.call("batch",lambda value:pytest.fail("future delegate ran"),"future request")
            assert len(custody.attempted)==1 and requests=={4:"original request"}
            assert '"original request"' in (tmp_path/"retained-request.json").read_text()
    assert events==(["request_saved"] if failure=="request" else
        ["request_saved","delegate","observe","packet_saved","validate"])
