"""Exact WFO planner/scorer bodies with cold ordered-account stand-ins."""
import ast
from copy import deepcopy
import hashlib
from pathlib import Path
from types import MethodType, SimpleNamespace as NS
import time

import pandas as pd
import pytest

from quantbt.optimization.work_capture import capture_actual_work, work_span
from quantbt.optimization.work_lineage import account_scope, physical_task
from quantbt.optimization.wfo_work_lineage import logical_batch

ROOT=Path(__file__).resolve().parents[2]
SHA="a"*64


def methods(path, cls_name, names, namespace):
    tree=ast.parse((ROOT/path).read_bytes())
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==cls_name)
    nodes=[n for n in cls.body if getattr(n,"name",None) in names]
    assert {n.name for n in nodes}==set(names)
    namespace.update(__name__="_wfo_lineage_exact_cold",__package__="quantbt.backends")
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(ROOT/path),"exec",
        flags=__import__("__future__").annotations.compiler_flag),namespace)
    return namespace


def engine(*, fails=None, metric_fails=None, batch=True, reuse=None):
    seen=[]
    class Scorer:
        score_config=NS(report_level="score")
        def __call__(self,**task):
            number=task["params"]["ordinal"]
            seen.append(number)
            with work_span("financial_window","cold_exact_scorer") as source, \
                    account_scope(None if source is None else source.id) as account:
                if source is not None:
                    source.bind_request("b"*64)
                    account.bind_request("b"*64)
                    source.set_phase("execution")
                if number==fails:raise LookupError("registered second element failure")
                if source is not None:source.set_phase("measurement")
            if number==metric_fails:raise ArithmeticError("registered undefined measurement after account")
            return dict(sharpe=float(number),trade_count=1.,turnover=0.)
    namespace=methods("src/quantbt/backends/financial_wfo_scorer.py",
        "FinancialWfoEndpointScorerV1",{"score_batch"},{})
    scorer=Scorer()
    if batch:scorer.score_batch=MethodType(namespace["score_batch"],scorer)
    names={"_score_strategy_outputs_with_scope","_score_strategy_outputs_batch",
        "_prepare_score_payloads","_dispatch_score_payloads"}
    namespace=methods("src/quantbt/walkforward.py","WalkForwardEngine",names,
        dict(time=time,deepcopy=deepcopy,logical_batch=logical_batch,
            _strategy_candidate_id=lambda params:hashlib.sha256(repr(params).encode()).hexdigest()))
    namespace["__package__"]="quantbt"
    instance=NS(config=NS(optimization_schedule="global",scoring_backend="endpoint",
        scoring_trading_days=365,random_seed=731),scorer=scorer,
        _prepared_window_for=lambda index:None,_wfo_execution_runtime=reuse)
    for name in names:setattr(instance,name,MethodType(namespace[name],instance))
    return instance,seen


def tasks(count):
    index=pd.date_range("2022-01-01",periods=3,tz="UTC")
    fold=NS(fold_id=7)
    return [(object(),index,fold,{"ordinal":i},"literal IS") for i in range(count)]


@pytest.mark.parametrize("batch",[False,True])
def test_exact_shard_alias_one_account_one_generation_no_payload_kwarg_change(batch):
    owner,seen=engine(batch=batch)
    entries=tasks(2)
    entries[1]=(*entries[1][:3],entries[0][3],entries[1][4])
    with capture_actual_work(run_id="alias",producer_revision=SHA,lineage=True) as capture:
        with work_span("strategy_evaluation","literal_shared_generation") as generation:
            generated=generation.id
        result=owner._score_strategy_outputs_with_scope(None,entries,trial_id=3,params={"x":1},
            stage="is_search",adaptive_optimizer=True,study_id=4,
            exact_is_shard_aliases={1:0},work_roles=("candidate_is",)*2,
            work_generations=((generated,),(generated,)))
    data=capture.lineage_snapshot().metadata()
    assert seen==[0] and result[0]==result[1]
    rows=data["logical_tasks"]
    assert len(rows)==2 and rows[0]["financial_span_id"] is not None
    assert rows[1]["disposition"]=="ALIAS" and rows[1]["source_task_id"]==rows[0]["id"]
    assert rows[1]["financial_span_id"] is None
    assert rows[0]["generation_ids"]==rows[1]["generation_ids"]==[generated]
    assert data["generation_ids"]==[generated]
    assert owner._wfo_execution_scope is None


@pytest.mark.parametrize("batch",[False,True])
def test_failed_second_element_keeps_first_account_and_unstarted_third(batch):
    owner,seen=engine(fails=1,batch=batch)
    with capture_actual_work(run_id="failure",producer_revision=SHA,lineage=True) as capture:
        with pytest.raises(LookupError,match="registered second"):
            owner._score_strategy_outputs_with_scope(None,tasks(3),trial_id=1,params={},
                stage="is_search",adaptive_optimizer=True,work_roles=("candidate_is",)*3)
    rows=capture.lineage_snapshot().metadata()["logical_tasks"]
    assert seen==[0,1]
    assert rows[0]["outcome"]=="COMPLETE" and rows[1]["outcome"]=="FAILED"
    assert rows[0]["financial_span_id"] is not None and rows[1]["financial_span_id"] is not None
    assert rows[2]["outcome"]=="NOT_STARTED" and rows[2]["financial_span_id"] is None


def test_disabled_planner_preserves_order_metrics_and_does_not_prepare_for_identity():
    owner,seen=engine()
    rows=owner._score_strategy_outputs_with_scope(None,tasks(3),trial_id=1,params={},
        stage="literal",adaptive_optimizer=False)
    assert seen==[0,1,2] and [r["sharpe"] for r in rows]==[0.,1.,2.]


def test_measurement_failure_does_not_relabel_completed_financial_window():
    instance,seen=engine(metric_fails=0)
    with capture_actual_work(run_id="metric",producer_revision=SHA,lineage=True) as capture:
        with pytest.raises(ArithmeticError,match="undefined measurement"):
            instance._score_strategy_outputs_with_scope(None,tasks(1),trial_id=1,params={},
                stage="is_search",adaptive_optimizer=True,work_roles=("candidate_is",))
    row=capture.lineage_snapshot().metadata()["logical_tasks"][0]
    assert seen==[0] and row["outcome"]=="FAILED" and row["window_outcome"]=="COMPLETE"
    assert capture.snapshot().records[0].outcome=="COMPLETE"


def test_payload_failure_is_planned_but_does_not_change_old_cache_failure_semantics():
    class Reuse:
        enabled=True
        failures=0
        def lookup(self,entries,scope):
            return NS(miss_positions=tuple(range(len(entries))),keys=(None,)*len(entries),
                attempt_rows=tuple(dict(execution_attempt_id=f"attempt-{i}",
                    reused_from_execution_attempt_id=None) for i in range(len(entries))))
        def mark_batch_failure(self,lookup):self.failures+=1
    reuse=Reuse()
    instance,seen=engine(reuse=reuse)
    def unavailable(index):raise ValueError("registered payload preparation failure")
    instance._prepared_window_for=unavailable
    with capture_actual_work(run_id="payload",producer_revision=SHA,lineage=True) as capture:
        with pytest.raises(ValueError,match="payload preparation"):
            instance._score_strategy_outputs_with_scope(None,tasks(3),trial_id=1,params={},
                stage="is_search",adaptive_optimizer=True,work_roles=("candidate_is",)*3)
    rows=capture.lineage_snapshot().metadata()["logical_tasks"]
    assert seen==[] and reuse.failures==0 and len(rows)==3
    assert all(row["outcome"]=="NOT_STARTED" and row["financial_span_id"] is None for row in rows)
