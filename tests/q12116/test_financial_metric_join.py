"""Typed financial/metric source joins; no native account execution."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import pickle

import pytest

from quantbt.metrics.work_capture import MetricWorkRecordV1, MetricWorkSnapshotV1
from quantbt.optimization.financial_metric_work import FinancialMetricWorkLedgerV2
from quantbt.optimization.financial_work_ledger import build_financial_work_ledger
from quantbt.optimization.work_capture import capture_actual_work, work_span
from quantbt.optimization.work_lineage import task_scope
from .test_financial_work_ledger import snapshots, bridge, physical, REVISION, REQUEST


def metric(*,records=None,closed=True,error=None):
    if records is None:
        records=(MetricWorkRecordV1(1,None,'FinancialWfo.original_daily_nav_measurement','observation',REQUEST,
            (('source_span_id',2),('task_ids',(1,))),outcome='COMPLETE'),
            MetricWorkRecordV1(2,1,'FinancialWfo.daily_nav_return_sample','return_sample_support',REQUEST,
            (('source_span_id',2),('task_ids',(1,))),outcome='COMPLETE',sample_count=3,sample_unit='canonical_returns_v1'))
    return MetricWorkSnapshotV1('cold',REVISION,None,731,100,records,closed,capture_error_type=error)


def view(snapshot=None,*,lineage=None,financial=None):
    left,right=snapshots()
    return build_financial_work_ledger(left if lineage is None else lineage,
        right if financial is None else financial,metric=metric() if snapshot is None else snapshot)


def test_opt_in_view_composes_v1_without_changing_counters_or_layout():
    left,right=snapshots();old=build_financial_work_ledger(left,right)
    result=build_financial_work_ledger(left,right,metric=metric())
    assert type(result) is FinancialMetricWorkLedgerV2
    expected=old.metadata();actual=result.metadata()
    assert {key:actual[key] for key in expected if key!='schema'}=={key:v for key,v in expected.items() if key!='schema'}
    assert actual['schema'].endswith('.v2') and expected['schema'].endswith('.v1')
    assert actual['external_metric_attribution_complete']
    assert actual['external_metric_return_sample_support']['value']==3
    assert actual['counters']['scored_bars']['status']=='NOT_APPLICABLE'
    assert actual['counters']['scored_bars']['value'] is None
    assert not actual['external_metric_required_population_qualified']
    assert result.units==old.units and result.lineage is left and result.financial is right


def test_detached_copy_pickle_and_default_v1_compatibility():
    result=view();saved=result.metadata();value=result.metadata()
    value['external_metric_capture']['records'].clear()
    assert result.metadata()==saved
    assert deepcopy(result).metadata()==pickle.loads(pickle.dumps(result)).metadata()==saved
    with pytest.raises(FrozenInstanceError):result.metric=None
    assert not hasattr(result.base,'metric')


@pytest.mark.parametrize('field',['run_id','producer_revision','binding'])
def test_foreign_metric_owner_identity_rejected(field):
    value=metric();bad='foreign' if field=='run_id' else 'c'*64
    with pytest.raises(ValueError):view(replace(value,**{field:bad}))


@pytest.mark.parametrize('context',[
    (), (('source_span_id',2),), (('task_ids',(1,)),),
    (('source_span_id',99),('task_ids',(1,))),
    (('source_span_id',2),('task_ids',(99,))),
    (('source_span_id',1),('task_ids',(1,))),
    (('source_span_id',True),('task_ids',(1,))),
])
def test_missing_or_foreign_context_rejected(context):
    row=replace(metric().records[0],context=context)
    with pytest.raises(ValueError):view(metric(records=(row,)))


def test_request_and_native_bridge_must_match_not_just_snapshot_labels():
    left,right=snapshots()
    wrong=replace(right.records[0],request_contract='c'*64)
    with pytest.raises(ValueError):view(financial=replace(right,records=(wrong,)))


def test_unattributed_outer_report_is_retained_not_invented():
    row=MetricWorkRecordV1(1,None,'FinancialWfoResultV1.full_report','report_read',None,
        (('source_span_id',None),('task_ids',())),outcome='COMPLETE')
    actual=view(metric(records=(row,))).metadata()
    assert actual['external_metric_instrumented_capture_complete']
    assert not actual['external_metric_attribution_complete']
    assert actual['report_dispatches_without_financial_task']==[1]
    assert actual['external_metric_source_join'][0]['financial_bridge_invocations']==[]
    assert actual['external_metric_return_sample_support']['value'] is None


@pytest.mark.parametrize('closed,error',[(False,None),(True,'builtins.ValueError')])
def test_open_or_instrumentation_error_keeps_known_prefix_without_total(closed,error):
    actual=view(metric(closed=closed,error=error)).metadata()
    support=actual['external_metric_return_sample_support']
    assert support['value'] is None and support['observed_counts']==[3]
    assert not actual['external_metric_instrumented_capture_complete']
    assert actual['external_metric_capture']['records'][1]['sample_count']==3


@pytest.mark.parametrize('outcome',['FAILED','CANCELLED'])
def test_original_failed_reduction_retains_observed_input_not_completed_math(outcome):
    rows=metric().records
    changed=replace(rows[1],outcome=outcome,exception_type='builtins.ValueError')
    actual=view(metric(records=(rows[0],changed))).metadata()
    assert actual['external_metric_return_sample_support']['value']==3
    assert actual['external_metric_source_join'][1]['outcome']==outcome
    assert not actual['metric_whole_study_qualified']


def test_sample_overflow_keeps_each_observation_without_wrapped_total():
    a=replace(metric().records[1],id=1,parent_id=None,sample_count=(1<<64)-1)
    b=replace(a,id=2,sample_count=1)
    actual=view(metric(records=(a,b))).metadata()['external_metric_return_sample_support']
    assert actual['value'] is None and actual['observed_counts']==[(1<<64)-1,1]


def test_empty_closed_scope_observes_no_dispatch_but_not_zero_reducer_support():
    actual=view(metric(records=())).metadata()
    assert actual['external_metric_operation_counts']=={}
    assert actual['external_metric_return_sample_support']['value'] is None
    assert not actual['external_metric_required_population_qualified']


def test_capture_reader_is_lazy_and_opt_in_without_new_account():
    with capture_actual_work(run_id='empty',producer_revision=REVISION,lineage=True) as capture:pass
    assert type(capture.financial_work_ledger_snapshot()).__name__=='FinancialWorkLedgerV1'
    with capture_actual_work(run_id='empty-metric',producer_revision=REVISION,lineage=True,metrics=True) as observed:pass
    value=observed.financial_work_ledger_snapshot()
    assert type(value) is FinancialMetricWorkLedgerV2 and value.metadata()['native_invocations']==0


@pytest.mark.parametrize('field',['source_span_id','request_contract'])
def test_actual_bridge_relation_cannot_be_borrowed_from_another_task(field):
    left,right=snapshots()
    bad=3 if field=='source_span_id' else 'c'*64
    row=replace(right.records[0],**{field:bad})
    with pytest.raises(ValueError):view(financial=replace(right,records=(row,)))


@pytest.mark.parametrize('disposition',['ALIAS','CACHE_HIT'])
def test_explicit_reused_task_report_does_not_add_account_work(disposition):
    left,right=snapshots();origin=replace(left.logical_tasks[0],execution_key='same',execution_attempt_id='original')
    alias=replace(origin,id=2,disposition=disposition,outcome='REUSED',source_task_id=1,
        financial_span_id=None,window_outcome=None,bridge_invocations=(),account_entered=False,account_outcome=None,
        execution_attempt_id='reader',reused_from_execution_attempt_id='original')
    left=replace(left,logical_tasks=(origin,alias))
    row=replace(metric().records[0],context=(('source_span_id',None),('task_ids',(2,))))
    actual=view(metric(records=(row,)),lineage=left).metadata()
    assert actual['external_metric_source_join'][0]['attribution']=='BOUND_REUSED_TASK_READ'
    assert actual['external_metric_source_join'][0]['financial_bridge_invocations']==[1]
    assert actual['native_invocations']==actual['generation_dispatches']==1


@pytest.mark.parametrize('field',['generations_bound','source_task_id','execution_key'])
def test_unresolved_alias_does_not_inherit_metric_ownership(field):
    left,right=snapshots();origin=replace(left.logical_tasks[0],execution_key='same',execution_attempt_id='original')
    alias=replace(origin,id=2,disposition='ALIAS',outcome='REUSED',source_task_id=1,
        financial_span_id=None,window_outcome=None,bridge_invocations=(),account_entered=False,account_outcome=None)
    alias=replace(alias,**{field:False if field=='generations_bound' else 99 if field=='source_task_id' else 'foreign'})
    left=replace(left,logical_tasks=(origin,alias))
    row=replace(metric().records[0],context=(('source_span_id',None),('task_ids',(2,))))
    with pytest.raises(ValueError):view(metric(records=(row,)),lineage=left)


@pytest.mark.parametrize('missing',['all','rows'])
def test_missing_native_custody_retains_known_source_and_metric_inputs(missing):
    left,right=snapshots()
    right=None if missing=='all' else replace(right,records=())
    actual=build_financial_work_ledger(left,right,metric=metric()).metadata()
    assert not actual['coverage_complete'] and not actual['external_metric_attribution_complete']
    assert actual['external_metric_return_sample_support']['value']==3
    assert actual['report_dispatches_without_financial_task']==[1,2]
    assert all(row['attribution']=='BOUND_TASK_NO_NATIVE_CUSTODY' for row in actual['external_metric_source_join'])
    assert actual['counters']['fills']['value'] is None


@pytest.mark.parametrize("missing", ["unreceived", "identity", "account"])
def test_metric_join_preserves_dispatch_but_cannot_certify_incomplete_native_custody(missing):
    lineage, financial = snapshots()
    row, = financial.records
    if missing == "unreceived":
        row = replace(row, native_work=None, capture_error_type="builtins.LookupError")
        financial = replace(financial, records=(row,))
        lineage = replace(lineage, physical_accounts=(physical(row),))
    elif missing == "identity":
        financial = replace(financial, identity_status="INVALID", identity_error_type="builtins.OSError")
    else:
        lineage = replace(lineage, physical_accounts=())

    actual = view(lineage=lineage, financial=financial).metadata()
    assert actual["external_metric_instrumented_capture_complete"]
    assert not actual["external_metric_attribution_complete"]
    assert actual["external_metric_return_sample_support"]["value"] == 3
    assert actual["counters"]["fills"]["value"] is None
    assert actual["report_dispatches_without_financial_task"] == [1, 2]
    for joined in actual["external_metric_source_join"]:
        assert joined["attribution"] == "UNRESOLVED_NATIVE_CUSTODY"
        assert joined["financial_bridge_invocations"] == [row.invocation]


def test_conflicting_financial_source_request_does_not_get_bound_attribution():
    left,right=snapshots();source=replace(left.source_spans[1],request_contract='c'*64)
    left=replace(left,source_spans=(left.source_spans[0],source))
    with pytest.raises(ValueError,match='source window/task request differs'):
        build_financial_work_ledger(left,right,metric=metric())


def siblings():
    left,right=snapshots();second=bridge(2,3)
    task=replace(left.logical_tasks[0],id=2,financial_span_id=3,bridge_invocations=(2,))
    left=replace(left,logical_tasks=(*left.logical_tasks,task),
        source_spans=(*left.source_spans,replace(left.source_spans[1],id=3)),
        physical_accounts=(*left.physical_accounts,physical(second,2)))
    return left,replace(right,records=(*right.records,second))


@pytest.mark.parametrize('source',['sibling','same_request_other_task'])
def test_metric_reparenting_cannot_borrow_a_sibling_owner(source):
    left,right=siblings();a,b=metric().records
    b=replace(b,context=(('source_span_id',3 if source=='sibling' else None),('task_ids',(2,))))
    with pytest.raises(ValueError,match='metric parent belongs'):
        build_financial_work_ledger(left,right,metric=metric(records=(a,b)))


def test_child_cannot_change_request_below_attributed_parent():
    left,right=snapshots();a,b=metric().records
    # A separate task/source makes C a known request, but this child is explicitly
    # unattributed rather than allowed to inherit the existing A parent binding.
    other=replace(left.source_spans[1],id=3,request_contract='c'*64)
    left=replace(left,source_spans=(*left.source_spans,other))
    b=replace(b,binding='c'*64,context=(('source_span_id',None),('task_ids',())))
    with pytest.raises(ValueError,match='child/parent request binding differs'):
        build_financial_work_ledger(left,right,metric=metric(records=(a,b)))
