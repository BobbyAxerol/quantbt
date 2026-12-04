"""Shared-dispatch/cache source proofs with doubles, not native WFO proof."""
from copy import deepcopy
from dataclasses import replace
import importlib.util
import os
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest

from .test_reactive_native_work import cold, work
from .test_reactive_wfo_capture_wiring import ROOT, REVISION, wiring, runtime_fixture


@pytest.fixture
def batch(wiring, monkeypatch):
    package = wiring.cold.package
    strategy = ModuleType(package + ".strategies.reactive_wfo")
    strategy.PreparedReactiveWfoStrategyAdapterV1 = object
    monkeypatch.setitem(sys.modules, strategy.__name__, strategy)
    def load(suffix, path):
        spec=importlib.util.spec_from_file_location(package+suffix, ROOT/path)
        module=importlib.util.module_from_spec(spec);monkeypatch.setitem(sys.modules,spec.name,module)
        spec.loader.exec_module(module);return module
    scheduler=load('.backends.reactive_wfo_batch','src/quantbt/backends/reactive_wfo_batch.py')
    helper=load('.backends.reactive_wfo_batch_work','src/quantbt/backends/reactive_wfo_batch_work.py')
    captures=[]
    class Capture:
        def __init__(self,binding):
            self.binding=binding;self.outcome='NOT_DISPATCHED';self.error=None;self.native=None;captures.append(self)
        def dispatched(self,*,failure=None,local=False):
            b=self.binding;status='FAILED' if failure else 'COMPLETE'
            self.outcome='FAILED' if failure else 'COMPLETE'
            self.error=None if failure is None else type(failure).__module__+'.'+type(failure).__qualname__
            value=work(b.batch_fingerprint,role='SHARED_BATCH_CALLBACK_OWNER',status=status)
            value['candidate_work']=[work(f,role='BATCH_PARTICIPANT',index=i,batch=b.batch_fingerprint,
                status='FAILED' if failure or local and i==1 else 'COMPLETE') for i,f in enumerate(b.request_fingerprints)]
            if local:
                child=value['candidate_work'][1]
                child['physical'].update(committed_steps=1,successful_attempts=1,execution_attempts=1,last_committed_bar=0)
                child.update(metric_observations_entered=1,metric_observations_completed=1,last_metric_entered_bar=0,last_metric_completed_bar=0)
            self.native=value
        def metadata(self):
            return dict(schema='quantbt.reactive.python_work_capture.v1',binding=self.binding.to_payload(),
                producer_pid=os.getpid(),execution_crossings=int(self.native is not None),execution_outcome=self.outcome,
                execution_exception_type=self.error,capture_error_type=None,post_execution_exception_type=None,
                native_work=deepcopy(self.native),caller_lineage_qualified=False,six_counter_complete=False)
    monkeypatch.setattr(wiring.cold.bridge,'ReactiveWorkCaptureV1',Capture)
    return NS(wiring=wiring,scheduler=scheduler,helper=helper,captures=captures)


def fixture(batch,*,native_failure=None,prepare_failure=None,local=False,bad_payload=False):
    runtime,first,_,_=runtime_fixture(batch.wiring)
    second=NS(task=replace(first.task,candidate_id='second'),params={'p':3})
    markers=[first,second];calls=[]
    def build(**kwargs):
        calls.append(('prepare',kwargs))
        if prepare_failure:raise prepare_failure
        return NS(quantbt_requirements='numeric')
    class Runner:
        def run_window(self,strategy,**kwargs):
            calls.append(('native',kwargs))
            if kwargs.get('work_capture') is not None:kwargs['work_capture'].dispatched(failure=native_failure,local=local)
            if native_failure:raise native_failure
            output=dict(score_metrics_present=not bad_payload,score_sharpe=1.5,total_turnover=200.,
                score_num_trades=2,score_total_return_pct=1.,score_max_drawdown_pct=2.,score_profit_factor=3.)
            return dict(candidate_error_codes=batch.wiring.cold.np.array([0,int(local)]),
                candidate_outputs=[dict(output),dict(output)],batch_callback_candidate_count=[2]*6,batch_callback_count=6)
        def reset(self):calls.append(('reset',None))
    runner=Runner()
    runtime._adapter.build_candidate_batch=build
    prepared=runtime._prepared_runner;prepared.endpoint=runtime.endpoint;prepared.symbols=runtime.symbols
    prepared.prepare_reactive_candidate_batch_score=lambda *a,**kw:(runner,None)
    scheduler=batch.scheduler.ReactiveWfoCandidateBatchSchedulerV1(adapter=runtime._adapter,
        prepared_runner=prepared,trading_days=365,batch_size=2)
    return runtime,scheduler,markers,calls


def owner(batch,**kwargs):
    return batch.wiring.capture.capture_actual_work(run_id='source-batch',producer_revision=REVISION,
        lineage=True,reactive=True,**kwargs)


def test_disabled_does_not_bind_or_probe(batch,monkeypatch):
    runtime,scheduler,markers,calls=fixture(batch)
    monkeypatch.setattr(batch.helper,'request_binding',lambda *a,**k:pytest.fail('disabled identity'))
    rows=scheduler.score_markers(markers)
    assert len(rows)==2 and len([c for c in calls if c[0]=='native'])==1
    assert 'work_capture' not in calls[-1][1] and batch.captures==[]


def test_shared_dispatch_and_reuse_have_disjoint_work(batch):
    runtime,scheduler,markers,calls=fixture(batch)
    engine=NS(_reactive_runtime=runtime,_precomputed_work_capture=None)
    with owner(batch) as capture:
        rows=scheduler.score_markers(markers)
        batch.helper.remember_origins(engine,scheduler)
        batch.helper.reuse_origins(engine,markers)
        batch.helper.reuse_origins(engine,markers)
    assert len(rows)==2 and len([c for c in calls if c[0]=='native'])==1
    records=capture.reactive_snapshot().records;assert len(records)==1
    assert records[0].task_ids==(1,2) and records[0].route=='batch'
    native=records[0].native_work.as_dict()
    assert native['python_callback_dispatches']==6 and native['physical'] is None
    assert [r['python_callback_dispatches'] for r in native['candidate_work']]==[None,None]
    tasks=capture.source_plan_snapshot().logical_tasks
    assert [r.disposition for r in tasks]==['PHYSICAL','PHYSICAL']+['CACHE_HIT']*4
    assert [r.source_task_id for r in tasks[2:]]==[1,2,1,2]
    assert all(r.generation_ids==(1,) for r in tasks)
    assert len(capture.snapshot().records)==1 and all(r.role=='candidate_is' for r in tasks)
    before=capture.reactive_snapshot().metadata();batch.captures[0].native.clear()
    assert capture.reactive_snapshot().metadata()==before


@pytest.mark.parametrize('phase',['prepare','native','adapter'])
def test_original_failure_prefix_no_retry(batch,phase):
    error=LookupError('original')
    runtime,scheduler,markers,calls=fixture(batch,prepare_failure=error if phase=='prepare' else None,
        native_failure=error if phase=='native' else None,bad_payload=phase=='adapter')
    with owner(batch) as capture:
        with pytest.raises(Exception) as caught:scheduler.score_markers(markers)
    if phase!='adapter':assert caught.value is error
    assert len([c for c in calls if c[0]=='native'])==int(phase!='prepare')
    record=capture.reactive_snapshot().records[0]
    assert record.outcome=='FAILED' and record.capture_status=='CAPTURED'
    assert record.execution_crossings==int(phase!='prepare')
    assert (record.native_work is None)==(phase=='prepare')
    assert all(t.outcome=='FAILED' for t in capture.source_plan_snapshot().logical_tasks)


def test_candidate_error_keeps_short_native_prefix(batch):
    runtime,scheduler,markers,calls=fixture(batch,local=True)
    with owner(batch) as capture:rows=scheduler.score_markers(markers)
    assert len(rows)==2 and len(scheduler.failures)==1
    native=capture.reactive_snapshot().records[0].native_work.as_dict()
    assert [r['status'] for r in native['candidate_work']]==['COMPLETE','FAILED']
    assert [r['physical']['committed_steps'] for r in native['candidate_work']]==[6,1]
    assert native['python_callback_dispatches']==6
    assert all(t.outcome=='COMPLETE' for t in capture.source_plan_snapshot().logical_tasks)


@pytest.mark.parametrize('changed',['params','fee','retention','missing','source'])
def test_reuse_rejects_changed_binding_without_new_execution(batch,changed):
    runtime,scheduler,markers,calls=fixture(batch);engine=NS(_reactive_runtime=runtime)
    with owner(batch) as capture:
        scheduler.score_markers(markers);batch.helper.remember_origins(engine,scheduler)
        key=batch.scheduler.reactive_wfo_marker_key(markers[0])
        if changed=='params':markers[0].params['p']=99
        elif changed=='fee':runtime.endpoint.config.fee=.1
        elif changed=='missing':engine._precomputed_work_origins.pop(key)
        elif changed=='source':engine._precomputed_work_origins[key]=(999,*engine._precomputed_work_origins[key][1:])
        else:
            row=engine._precomputed_work_origins[key];engine._precomputed_work_origins[key]=(*row[:2],'audit')
        with pytest.raises(ValueError):batch.helper.reuse_origins(engine,markers)
    assert len([c for c in calls if c[0]=='native'])==1
    assert len(capture.source_plan_snapshot().logical_tasks)==2


def test_foreign_capture_origins_are_not_inferred(batch):
    runtime,scheduler,markers,calls=fixture(batch);engine=NS(_reactive_runtime=runtime)
    with owner(batch):scheduler.score_markers(markers);batch.helper.remember_origins(engine,scheduler)
    with owner(batch) as second:
        with pytest.raises(ValueError,match='capture-local'):batch.helper.reuse_origins(engine,markers)
    assert second.reactive_snapshot().records==() and len([c for c in calls if c[0]=='native'])==1


def test_participant_capacity_stops_before_original_prepare(batch):
    runtime,scheduler,markers,calls=fixture(batch)
    with owner(batch,maximum_records=1) as capture:
        with pytest.raises(batch.wiring.capture.CaptureCapacityError):scheduler.score_markers(markers)
    assert calls==[] and capture.reactive_snapshot().records==()


def test_reuse_capacity_reserves_all_before_mutation(batch):
    runtime,scheduler,markers,calls=fixture(batch);engine=NS(_reactive_runtime=runtime)
    with owner(batch,maximum_records=3) as capture:
        scheduler.score_markers(markers);batch.helper.remember_origins(engine,scheduler)
        with pytest.raises(batch.wiring.capture.CaptureCapacityError):batch.helper.reuse_origins(engine,markers)
    assert len(capture.source_plan_snapshot().logical_tasks)==2


def test_closed_alias_never_becomes_an_original(batch):
    runtime,scheduler,markers,calls=fixture(batch);engine=NS(_reactive_runtime=runtime)
    with owner(batch) as capture:
        scheduler.score_markers(markers);batch.helper.remember_origins(engine,scheduler);batch.helper.reuse_origins(engine,markers)
        key=batch.scheduler.reactive_wfo_marker_key(markers[0]);row=engine._precomputed_work_origins[key]
        engine._precomputed_work_origins[key]=(3,*row[1:])
        with pytest.raises(ValueError,match='completed original'):batch.helper.reuse_origins(engine,markers)
    assert len(capture.source_plan_snapshot().logical_tasks)==4
