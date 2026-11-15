"""Independent count/NAV and physical-lineage checks for the fixed controls."""
from collections import Counter
import hashlib
import math

import numpy as np

from .lineage167_public_inputs import (expected_counts,admitted_request,admitted_tasks,
    admitted_windows,DAY,HOUR,JAN,FEB,MAR,APR)


def require(value,reason):
    if not value:raise ValueError("public lineage oracle: "+reason)


def check_request(request,*,kind,ordinal):
    """Pre-dispatch authorization; ordinal is one-based, not a request label."""
    from quantbt.metrics._financial_wfo_identity import request_identity
    expected=admitted_request(kind,ordinal)
    require(type(request) is type(expected) and request==expected
        and request_identity(request)==request_identity(expected),
        "exact admitted window/grid/retention/scale-1 request required")
    return expected_counts(expected)


def account(native,request):
    expected=expected_counts(request)
    keys=np.asarray(native.balance_keys).reshape(-1,2)
    counts=np.asarray(native.balance_counts).reshape(-1,7)
    rows={tuple(map(int,k)):tuple(map(int,v)) for k,v in zip(keys,counts,strict=True)}
    wanted=(20000,0,0,0,expected["interest"],expected["claims"],0)
    require((0,0) in rows and rows[(0,0)]==wanted,"cash/interest/claims in exact seven buckets")
    require(set(rows)<={(0,0),(0,1)} and all(not any(v) for k,v in rows.items() if k!=(0,0)),
        "no hidden currency balances")
    require(native.status=="COMPLETE" and native.nav==float(expected["nav"]),"independent terminal NAV")
    require(np.asarray(native.position_lots).size==0,"no derivative inventory")
    work=native.actual_work
    require(work.capture_complete and work.original_nonzero_fills==0,"nonzero-fill authority observed zero")
    require(work.command_status=="MEASURED" and work.submitted_commands==0,
        "configured order contract with zero actual submissions")
    require(work.scored_bars is None and work.scored_bars_status=="NOT_APPLICABLE",
        "event-only owner has no bar-scoring population")
    return dict(status="PASS_INDEPENDENT_NATIVE_AMOUNTS",nav=native.nav,
        balances={f"{a}:{c}":list(v) for (a,c),v in rows.items()},daily_observations=len(expected["grid_times"]))


def score(value,request):
    expected=expected_counts(request)
    nav=20000+np.cumsum(expected["increments"],dtype=np.int64)
    previous=np.r_[20000,nav[:-1]]
    returns=nav/previous-1.
    np.testing.assert_array_equal(value.end_times_ns,np.asarray(expected["grid_times"],dtype=np.int64))
    np.testing.assert_array_equal(value.nav,nav.astype(float))
    np.testing.assert_allclose(value.returns,returns,rtol=0,atol=1e-15)
    sharpe=math.sqrt(365)*float(np.mean(returns))/float(np.std(returns,ddof=1))
    require(value.opening_nav==20000 and value.sample_count==len(nav) and value.valid.all(),
        "daily opening/support masks")
    require(math.isclose(value.raw_sharpe,sharpe,rel_tol=0,abs_tol=1e-10),"independent daily Sharpe")
    return dict(status="PASS_INDEPENDENT_DAILY_PATH",sample_count=len(nav),raw_sharpe=value.raw_sharpe)


def lineage(snapshot,financial,*,kind,packets=None,requests=None,prefix=False,retained_presentation_clock=False):
    data=snapshot.metadata()
    roster=admitted_tasks(kind)
    physical,logical,generations=(7,7,6) if kind=="public-fixed" else (2,4,2)
    roles={"candidate_is":2,"counterfactual_forward":2,"deployment":1,"selected_replay":2} if kind=="public-fixed" else {"candidate_is":4}
    require(type(prefix) is bool and (not prefix or kind=="public-fixed"),"registered public prefix only")
    require(type(retained_presentation_clock) is bool and (not retained_presentation_clock or prefix),
        "known presentation-clock assessment only on the retained prefix")
    clock_issues=[]
    if prefix:
        roster=roster[:5];physical=logical=5
        roles={"candidate_is":2,"counterfactual_forward":2,"deployment":1}
    require(data["coverage_complete"] and not data["reasons"],"closed exact task/source/bridge coverage")
    require(data["physical_account_count"]==physical and len(financial.records)==physical,
        "actual bridge population is not a hash-deduplicated row count")
    require(data["logical_task_count"]==logical and data["strategy_evaluations"]==generations,
        "independent logical/generation roster")
    require(dict(Counter(t["role"] for t in data["logical_tasks"]))==roles,"explicit role roster")
    require(not data["orphan_generation_ids"] and not data["full_study_qualified"],
        "all generation links, no general study inference")
    require(packets is not None and requests is not None,"exact packet and original-request custody required")
    require(data["capture_closed"] and financial.identity_status=="VERIFIED_CLOSED"
        and (data["run_id"],data["producer_revision"])==(financial.run_id,financial.producer_revision),
        "closed matching source/financial capture identity")
    require(len(packets)==physical and len(requests)==physical,"exact packet/request populations")
    tasks=data["logical_tasks"]
    require(len(tasks)==len(roster) and [t["id"] for t in tasks]==list(range(1,logical+1)),
        "exact ordered logical task IDs")
    sources={s["id"]:s for s in data["source_spans"]}
    require(len(sources)==len(data["source_spans"]),"unique source span IDs")
    schedule="global" if kind=="public-fixed" else "per_fold_causal"
    candidate=hashlib.sha256(b'{"scale":1}').hexdigest()[:24]
    expected_generations=[]
    for role,fold,opening,closing,context,alias in roster:
        if fold is not None and alias is None:
            expected_generations.append((fold,closing,context))
    if kind=="public-fixed":
        expected_generations.extend(((0,MAR,"out-of-sample generation"),(1,APR,"out-of-sample generation")))
    actual_generations=[s for s in data["source_spans"] if s["kind"]=="strategy_evaluation"]
    require(len(actual_generations)==len(expected_generations),"exact generation source population")
    generation_map={}
    for source,wanted in zip(actual_generations,expected_generations,strict=True):
        labels=dict(source["labels"])
        require((labels.get("fold_id"),labels.get("cutoff_ns"),labels.get("context"))==wanted
            and labels.get("schedule")==schedule and source["outcome"]=="COMPLETE",
            "exact generation fold/cutoff/context/schedule")
        require(labels.get("candidate_id")==candidate,"generation belongs to literal scale-1 candidate")
        require(source["source"]=="WalkForwardEngine.strategy.build_signal",
            "generation belongs to the literal build_signal owner")
        generation_map[wanted]=source["id"]
    bridge_rows=list(financial.records)
    require([r.invocation for r in bridge_rows]==list(range(1,physical+1)),"ordered unique bridge invocations")
    physical_tasks=[]
    for task,wanted in zip(tasks,roster,strict=True):
        role,fold,opening,closing,context,alias=wanted
        labels=dict(task["labels"])
        require(task["role"]==role,"exact ordered task roles")
        if fold is not None:
            require(all(labels.get(k)==v for k,v in dict(fold_id=fold,first_sample_ns=opening+HOUR,
                cutoff_ns=closing,requested_samples=(closing-opening)//HOUR,context=context,
                schedule=schedule,requested_retention="score",
                stage="is_search" if kind=="exact-alias" else "fixed_or_post_selection_evaluation",
                trial_id=0,study_id=0,candidate_id=candidate).items()),"exact task fold/time/stage/schedule roster")
            generation_context="anti-leakage in-sample search" if kind=="exact-alias" else context
            wanted_ids=(generation_map[(fold,closing,generation_context)],)
        elif role=="deployment":
            require(labels.get("schedule")=="global" and labels.get("retention")=="score",
                "deployment schedule/retention")
            wanted_ids=tuple(generation_map[(f,c,"out-of-sample generation")] for f,c in ((0,MAR),(1,APR)))
        else:
            require(labels==dict(generation_contract="prebuilt_financial_window_no_strategy_dispatch_v1",
                policy="same_sealed_deployment",retention=context),"exact prebuilt replay contract")
            wanted_ids=()
        require(tuple(task["generation_ids"])==wanted_ids,"exact task generation source links")
        require(task["disposition"]==("ALIAS" if alias else "PHYSICAL")
            and task["outcome"]==("REUSED" if alias else "COMPLETE"),"exact task disposition/outcome")
        if alias:
            origin=tasks[alias-1]
            require(task["source_task_id"]==alias and origin["disposition"]=="PHYSICAL"
                and tuple(origin["generation_ids"])==wanted_ids and task["financial_span_id"] is None
                and task["request_contract"] is None and not task["bridge_invocations"]
                and not task["account_entered"],"exact same-fold full-IS alias source without account")
        else:
            require(task["source_task_id"] is None,"physical task cannot alias another source")
            physical_tasks.append(task)
    spans=[t["financial_span_id"] for t in physical_tasks]
    require(len(set(spans))==physical and set(requests)==set(spans),"exact unique financial span/request keys")
    require({s["id"] for s in sources.values() if s["kind"]=="financial_window"}==set(spans),
        "no extra or missing financial source windows")
    require(len(data["physical_accounts"])==physical,"exact physical account rows")
    paths=set()
    from quantbt.metrics._financial_wfo_identity import request_identity
    for ordinal,(task,row,saved,physical_row,window) in enumerate(zip(physical_tasks,bridge_rows,packets,
            data["physical_accounts"],admitted_windows(kind)[:physical],strict=True),1):
        span=task["financial_span_id"];contract=task["request_contract"]
        request=requests[span]
        check_request(request,kind=kind,ordinal=ordinal)
        require(request_identity(request)==contract,"original request fingerprint")
        source=sources[span];labels=dict(source["labels"])
        opening,closing,retention=window
        source_opening=opening
        if retained_presentation_clock and ordinal==5:
            require(task["role"]=="deployment" and opening==FEB and closing==APR,
                "only the registered saved deployment has a clock exception")
            source_opening=JAN
            clock_issues.append(dict(financial_span_id=span,status="UNQUALIFIED_RETAINED_PRODUCER_CLOCK",
                source_opening_at_ns=JAN,actual_request_opening_at_ns=FEB,
                source_first_action_at_ns=JAN+HOUR,actual_request_first_action_at_ns=FEB+HOUR))
        require(source["kind"]=="financial_window" and source["outcome"]=="COMPLETE"
            and source["request_contract"]==contract and all(labels.get(k)==v for k,v in
                dict(opening_at_ns=source_opening,closing_at_ns=closing,first_action_at_ns=source_opening+HOUR,
                    retention=retention,route="event_driven",continuous_deployment=ordinal>=5).items()),
            "exact source financial window/retention")
        require(source["source"]=="execute_financial_window",
            "financial source is the admitted execution owner")
        triple=(ordinal,span,contract)
        require((row.invocation,row.source_span_id,row.request_contract)==triple
            and tuple(task["bridge_invocations"])==(ordinal,) and task["account_entered"]
            and task["account_outcome"]=="COMPLETE" and task["window_outcome"]=="COMPLETE",
            "exact task/source/bridge invocation join")
        require((physical_row["invocation"],physical_row["source_span_id"],physical_row["request_contract"])==triple
            and physical_row["task_id"]==task["id"] and physical_row["capture_complete"]
            and physical_row["outcome"]=="COMPLETE","exact physical account task join")
        require(tuple(saved.get(k) for k in ("invocation","source_span_id","request_contract"))==triple,
            "exact saved packet invocation/span/request tuple")
        manifest=saved["manifest"];binding=manifest["binding"]
        require(tuple(binding.get(k) for k in ("invocation","source_span_id","request_contract"))==triple
            and binding.get("kind")==kind and manifest["complete_output"],"packet manifest binding join")
        require(isinstance(saved["path"],str) and bool(saved["path"]) and saved["path"] not in paths,
            "distinct physical packet custody paths")
        paths.add(saved["path"])
        account(saved["native"],request)
    for row in financial.records:
        require(row.capture_complete and row.outcome=="COMPLETE" and row.user_callbacks==0,
            "complete actual bridge/no user callbacks")
        require(row.route=="static" and row.execution_crossings==1 and dict(row.calls)["batch"]==1,
            "one native static batch per account")
    if kind=="public-fixed" and not prefix:
        main=next(t for t in data["logical_tasks"] if t["role"]=="deployment")
        replays=[t for t in data["logical_tasks"] if t["role"]=="selected_replay"]
        require(any(t["request_contract"]==main["request_contract"] and t["financial_span_id"]!=main["financial_span_id"]
            for t in replays),"equal request hash still has independent physical replay")
    elif kind=="exact-alias":
        aliases=[t for t in data["logical_tasks"] if t["disposition"]=="ALIAS"]
        require(len(aliases)==2 and all(t["financial_span_id"] is None for t in aliases),
            "exact full-IS/shard aliases never open another account")
    require(not retained_presentation_clock or len(clock_issues)==1,"exactly one retained bad source clock")
    return dict(status="FINANCIAL_AND_OTHER_JOINS_QUALIFIED_SOURCE_CLOCK_UNQUALIFIED" if clock_issues
        else "PASS_EXACT_FIXED_LINEAGE_ROSTER",physical_accounts=physical,
        logical_tasks=logical,strategy_evaluations=generations,roles=roles,
        source_clock_qualified=not clock_issues,clock_issues=clock_issues)


def selected_replays(snapshot,financial,packets,requests,parent):
    data=snapshot.metadata()
    require(parent["status"] in {"PASS_RETAINED_FIVE_ACCOUNT_PREFIX",
        "FINANCIAL_PARENT_QUALIFIED_SOURCE_CLOCK_UNQUALIFIED"},"qualified saved financial deployment parent")
    require(data["coverage_complete"] and data["capture_closed"] and not data["reasons"]
        and data["logical_task_count"]==data["physical_account_count"]==2
        and data["strategy_evaluations"]==0 and not data["full_study_qualified"],
        "two physical prebuilt replays, no new strategy generation")
    require(len(financial.records)==len(packets)==len(requests)==2
        and financial.identity_status=="VERIFIED_CLOSED"
        and (data["run_id"],data["producer_revision"])==(financial.run_id,financial.producer_revision),
        "closed exact replay bridge population")
    sources={s["id"]:s for s in data["source_spans"]}
    spans={task["financial_span_id"] for task in data["logical_tasks"]}
    require(len(data["physical_accounts"])==2 and len(spans)==2 and set(requests)==spans
        and len(sources)==len(data["source_spans"])
        and {s["id"] for s in sources.values() if s["kind"]=="financial_window"}==spans
        and not any(s["kind"]=="strategy_evaluation" for s in sources.values())
        and len({p["path"] for p in packets})==2,"exact replay sources, requests and distinct packets")
    for ordinal,(task,bridge,packet,physical,retention) in enumerate(zip(data["logical_tasks"],
            financial.records,packets,data["physical_accounts"],("score","audit"),strict=True),1):
        labels=dict(task["labels"]);span=task["financial_span_id"]
        request=requests[span];check_request(request,kind="public-fixed",ordinal=ordinal+5)
        from quantbt.metrics._financial_wfo_identity import request_identity
        contract=request_identity(request);triple=(ordinal,span,contract)
        require(task["id"]==ordinal and task["role"]=="selected_replay"
            and task["disposition"]=="PHYSICAL" and task["outcome"]=="COMPLETE"
            and not task["generation_ids"] and task["source_task_id"] is None
            and task["request_contract"]==contract and tuple(task["bridge_invocations"])==(ordinal,),
            "exact prebuilt replay task/source")
        expected_labels=dict(generation_contract="prebuilt_financial_window_no_strategy_dispatch_v1",
            policy="same_sealed_deployment",retention=retention,parent_run_id=parent["run_id"],
            parent_financial_span=parent["deployment_span"],parent_request=parent["deployment_request"])
        if "source_clock_qualified" in parent:
            require(parent["source_clock_qualified"] is False and parent["original_source_bytes_rewritten"] is False,
                "old source clock remains unqualified and unmodified")
            expected_labels["parent_source_clock_qualified"]=False
        require(labels==expected_labels,
            "explicit cross-run saved deployment provenance")
        source=sources[span]
        require(source["kind"]=="financial_window" and source["request_contract"]==contract
            and source["outcome"]=="COMPLETE" and all(dict(source["labels"]).get(k)==v for k,v in
                dict(retention=retention,opening_at_ns=FEB,closing_at_ns=APR,
                    first_action_at_ns=FEB+HOUR,route="event_driven",continuous_deployment=True).items()),
            "replay original financial window")
        require((bridge.invocation,bridge.source_span_id,bridge.request_contract)==triple
            and bridge.capture_complete and bridge.outcome=="COMPLETE" and bridge.route=="static"
            and bridge.user_callbacks==0 and bridge.execution_crossings==1 and dict(bridge.calls)["batch"]==1,
            "actual replay bridge and native work")
        require(tuple(packet[k] for k in ("invocation","source_span_id","request_contract"))==triple
            and tuple(packet["manifest"]["binding"][k] for k in ("invocation","source_span_id","request_contract"))==triple
            and packet["manifest"]["binding"]["kind"]=="selected-only" and packet["manifest"]["complete_output"]
            and (physical["invocation"],physical["source_span_id"],physical["request_contract"])==triple
            and physical["task_id"]==ordinal and physical["capture_complete"] and physical["outcome"]=="COMPLETE",
            "exact replay packet/physical provenance")
        account(packet["native"],request)
        if ordinal==1:require(contract==parent["deployment_request"],"score replay equals retained deployment request")
    return dict(status="PASS_TWO_CROSS_RUN_SELECTED_REPLAYS",physical_accounts=2,logical_tasks=2,
        strategy_evaluations=0,parent_run_id=parent["run_id"],source_clock_qualified=True,
        parent_source_clock_qualified=parent.get("source_clock_qualified",True))
