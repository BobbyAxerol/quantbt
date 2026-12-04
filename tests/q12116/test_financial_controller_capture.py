"""Cold opt-in collector contracts with explicit doubles, never native code."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, fields, replace
import builtins
import json
import pickle
import sys
from threading import Thread
from types import SimpleNamespace as NS

import pytest

from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.optimization.financial_controller_capture import (
    CAPABILITY, FinancialControllerCaptureV1, FinancialControllerObservationV1,
)
from quantbt.optimization.financial_controller_work import NativeControllerWorkSnapshotV1
from quantbt.optimization.financial_work_capture import financial_execution_work
from quantbt.optimization.work_capture import capture_actual_work
from tests.q12116.test_financial_controller_work import values, zero
from tests.q12116.test_financial_work_capture import setup


@pytest.fixture
def control(setup):
    reads=[]
    class Raw:
        def __init__(self, **changes):
            self.payload=values(account_owner=1, **changes)
            self.reads=[]
        def __getattr__(self,name):
            self.reads.append(name)
            try: return self.payload[name]
            except KeyError: raise AttributeError(name) from None
    def getter(owner):
        reads.append(owner)
        value=owner._raw
        if isinstance(value,BaseException): raise value
        return value
    setup.Snapshot.bar_controller_work=property(getter)
    setup.module.FinancialBarControllerWorkCoreV1=Raw
    setup.module.FINANCIAL_BAR_CONTROLLER_WORK_SCHEMA_VERSION=1
    setup.module.q121_boundary_descriptor=lambda:vars(BoundaryHandshakeV1(
        required_capabilities=('financial_actual_work_v1',CAPABILITY)))
    def snapshot(raw=None,**changes):
        current=dict(bar_controller_contract=True,scored_bars_status='UNAVAILABLE',
            scored_bars_reason='BAR_CONTROLLER_SCORING_CALENDAR_NOT_QUALIFIED',capture_complete=False)
        current.update(changes)
        result=setup.Snapshot(**current)
        result._raw=Raw() if raw is None else raw
        return result
    return NS(setup=setup,Raw=Raw,snapshot=snapshot,reads=reads,
        capture=lambda **kw:setup.capture(lineage=True,financial_controller=True,**kw))


def observe(control,capture,snapshot,route='static'):
    with financial_execution_work(control.setup.request,control.setup.module,route) as work:
        work.call('batch' if route=='static' else 'construct',lambda:None)
        work.result(NS(actual_work=snapshot))


@pytest.mark.parametrize('bad',[None,0,1,'true',object()])
def test_flag_requires_exact_boolean_before_any_native_binding_access(control,bad):
    with pytest.raises(TypeError,match='financial_controller'):
        with control.setup.capture(lineage=True,financial_controller=bad): pass
    assert control.reads==[]


@pytest.mark.parametrize('missing',['binding','lineage'])
def test_flag_requires_native_binding_and_lineage_before_capture(control,missing):
    kwargs=dict(run_id='cold',producer_revision='a'*64,native_work_binding=control.setup.binding,
        lineage=True,financial_controller=True)
    kwargs['native_work_binding' if missing=='binding' else 'lineage']=None if missing=='binding' else False
    with pytest.raises(TypeError,match='financial_controller'):
        with capture_actual_work(**kwargs): pass


def test_default_does_not_read_sidecar_and_preserves_v1_shape(control):
    snapshot=control.setup.Snapshot()
    snapshot._raw=AssertionError('disabled getter must stay untouched')
    with control.setup.capture(lineage=True) as capture:
        observe(control,capture,snapshot)
    assert capture.financial_controller_snapshot() is None
    assert control.reads==[]
    old=capture.financial_snapshot()
    assert old.schema=='quantbt.actual_work.financial_bridge.v1'
    assert 'native_controller_work' not in old.metadata()
    assert [field.name for field in fields(old.records[0])]==[
        'invocation','source_span_id','request_contract','route','calls','user_callbacks',
        'native_work','outcome','exception_type','capture_error_type','cleanup_error_type']


def test_default_capture_does_not_even_import_new_collectors(control,monkeypatch):
    original=builtins.__import__
    attempted=[]
    def guarded(name,*args,**kwargs):
        if name.endswith(('financial_controller_capture','financial_controller_ledger')):
            attempted.append(name)
            raise AssertionError('default cannot import controller helpers')
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guarded)
    snapshot=control.setup.Snapshot();snapshot._raw=AssertionError('no default getter')
    with control.setup.capture(lineage=True) as capture:observe(control,capture,snapshot)
    assert capture.financial_controller_snapshot() is None
    assert attempted==[] and control.reads==[]


@pytest.mark.parametrize('route',['static','feedback'])
def test_enabled_capture_reads_original_sidecar_and_each_raw_scalar_once(control,route):
    raw=control.Raw()
    with control.capture() as capture:
        observe(control,capture,control.snapshot(raw),route)
        prefix=capture.financial_controller_snapshot()
        assert not prefix.capture_closed
    frozen=capture.financial_controller_snapshot()
    assert frozen.capture_closed and not prefix.capture_closed
    row,=frozen.records
    assert row.getter_observed and row.capture_error_type is None
    assert row.native_work==NativeControllerWorkSnapshotV1(**raw.payload)
    assert raw.reads==[field.name for field in fields(NativeControllerWorkSnapshotV1)]
    assert len(control.reads)==1
    assert dict(capture.financial_snapshot().records[0].calls)['getter']==1
    assert not capture.financial_snapshot().records[0].capture_complete
    raw.payload['completed_range_phases']=999
    assert row.native_work.completed_range_phases==1


def test_event_only_none_is_observed_absence_not_a_zero_controller(control):
    snapshot=control.setup.Snapshot();snapshot._raw=None
    with control.capture() as capture: observe(control,capture,snapshot)
    row,=capture.financial_controller_snapshot().records
    assert row.getter_observed and row.native_work is None and row.capture_error_type is None


def test_actual_known_zero_is_distinct_from_unobserved(control):
    raw=control.Raw();raw.payload=zero(account_owner=1)
    with control.capture() as capture:
        with financial_execution_work(control.setup.request,control.setup.module,'static') as work:
            before=capture.financial_controller_snapshot().records[0]
            assert not before.getter_observed and before.native_work is None
            work.result(NS(actual_work=control.snapshot(raw)))
    row,=capture.financial_controller_snapshot().records
    assert row.native_work.completed_range_phases==0


@pytest.mark.parametrize('change',['owner','generation','foreign_class','missing','raising','bad_scalar'])
def test_bad_sidecar_preserves_legacy_prefix_and_explicit_error_without_zero(control,change):
    raw=control.Raw()
    if change=='owner':raw.payload['account_owner']=2
    elif change=='generation':raw.payload['account_generation']=1
    elif change=='foreign_class':raw=NS(**raw.payload)
    elif change=='missing':raw=None
    elif change=='raising':raw=ValueError('private original detail')
    else:raw.payload['completed_range_phases']=True
    snapshot=control.snapshot();snapshot._raw=raw
    with control.capture() as capture:
        with pytest.raises((ValueError,TypeError)):
            observe(control,capture,snapshot)
    row,=capture.financial_controller_snapshot().records
    assert row.native_work is None and row.capture_error_type is not None
    assert row.getter_observed is (change!='raising')
    assert capture.financial_snapshot().records[0].native_work.original_nonzero_fills==3
    assert 'private original detail' not in json.dumps(capture.financial_controller_snapshot().metadata())


def test_changed_terminal_observation_preserves_first_and_marks_capture_error(control):
    raw=control.Raw();first=control.snapshot(raw)
    with control.capture() as capture:
        with pytest.raises(ValueError,match='observation changed'):
            with financial_execution_work(control.setup.request,control.setup.module,'static') as work:
                work.result(NS(actual_work=first))
                raw.payload['completed_range_phases']=2
                work.result(NS(actual_work=first))
    row,=capture.financial_controller_snapshot().records
    assert row.native_work.completed_range_phases==1
    assert row.capture_error_type=='builtins.ValueError' and len(control.reads)==2


def test_failed_callback_recovery_keeps_original_error_and_native_failed_prefix(control):
    raw=control.Raw(failed_event=0)
    original=KeyboardInterrupt('private callback')
    with control.capture() as capture:
        with pytest.raises(KeyboardInterrupt) as raised:
            with financial_execution_work(control.setup.request,control.setup.module,'feedback') as work:
                work.recover(NS(financial_actual_work_snapshot=lambda:control.snapshot(raw)),original)
                raise original
    assert raised.value is original
    row,=capture.financial_controller_snapshot().records
    assert row.native_work.failed_event==0 and row.native_work.completed_range_phases==1
    assert row.capture_error_type is None
    assert capture.financial_snapshot().records[0].outcome=='CANCELLED'


@pytest.mark.parametrize('change',['class','schema','capability'])
def test_missing_new_contract_rejects_before_bridge_allocation(control,change):
    if change=='class':del control.setup.module.FinancialBarControllerWorkCoreV1
    elif change=='schema':control.setup.module.FINANCIAL_BAR_CONTROLLER_WORK_SCHEMA_VERSION=True
    else:control.setup.module.q121_boundary_descriptor=lambda:vars(BoundaryHandshakeV1(
        required_capabilities=('financial_actual_work_v1',)))
    with control.capture() as capture:
        with pytest.raises(ValueError):observe(control,capture,control.snapshot())
    assert capture.financial_snapshot().records==capture.financial_controller_snapshot().records==()
    assert control.reads==[]


def test_class_substitution_between_invocations_is_not_hidden_by_cached_identity(control):
    with control.capture() as capture:
        observe(control,capture,control.snapshot())
        control.setup.module.FinancialBarControllerWorkCoreV1=type('Other',(),{})
        with pytest.raises(ValueError):observe(control,capture,control.snapshot())
    assert len(capture.financial_controller_snapshot().records)==1


def test_snapshots_are_frozen_detached_and_pickle_and_deepcopy_safe(control):
    with control.capture() as capture:observe(control,capture,control.snapshot())
    saved=capture.financial_controller_snapshot()
    assert deepcopy(saved)==pickle.loads(pickle.dumps(saved))==saved
    with pytest.raises(FrozenInstanceError):saved.capture_closed=False
    with pytest.raises(FrozenInstanceError):saved.records[0].getter_observed=False
    metadata=saved.metadata();metadata['records'][0]['native_work']['completed_range_phases']=999
    assert saved.records[0].native_work.completed_range_phases==1


def test_snapshot_remains_owner_thread_bound_without_another_getter(control):
    errors=[]
    with control.capture() as capture:
        observe(control,capture,control.snapshot())
        def foreign():
            try:capture.financial_controller_snapshot()
            except RuntimeError as error:errors.append(type(error).__name__)
        thread=Thread(target=foreign);thread.start();thread.join()
    assert errors==['RuntimeError'] and len(control.reads)==1


@pytest.mark.parametrize('patch',[{'schema':'other'},{'schema':True},{'capture_closed':1},
    {'binding':object()},{'records':[]},{'run_id':''},{'producer_revision':'x'}])
def test_capture_constructor_preserves_exact_closed_immutable_contract(control,patch):
    with control.capture() as capture:observe(control,capture,control.snapshot())
    saved=capture.financial_controller_snapshot()
    with pytest.raises((ValueError,TypeError)):replace(saved,**patch)


@pytest.mark.parametrize('patch',[{'invocation':True},{'source_span_id':0},{'getter_observed':1},
    {'route':'other'},{'capture_error_type':'private message'},{'getter_observed':False}])
def test_observation_constructor_cannot_bypass_typed_contract(control,patch):
    with control.capture() as capture:observe(control,capture,control.snapshot())
    row=capture.financial_controller_snapshot().records[0]
    with pytest.raises((ValueError,TypeError)):replace(row,**patch)


def test_public_capture_accessor_composes_source_and_raw_prefix_without_extra_getters(control):
    from quantbt.optimization.work_capture import work_span
    from quantbt.optimization.work_lineage import account_scope,task_scope
    from quantbt.optimization.financial_controller_ledger import FinancialControllerWorkLedgerV3
    request='b'*64
    with control.capture() as capture:
        with work_span('strategy_evaluation','cold.controller.generate') as generation:
            generation_id=generation.id
        with task_scope('selected_replay',generation_ids=(generation_id,)):
            with work_span('financial_window','cold.controller.window') as window:
                with account_scope(window.id) as account:
                    window.bind_request(request);account.bind_request(request)
                    window.set_phase('execution')
                    observe(control,capture,control.snapshot())
    result=capture.financial_work_ledger_snapshot()
    assert type(result) is FinancialControllerWorkLedgerV3
    metadata=result.metadata()
    view=metadata['native_controller_work']
    assert view['source_binding_complete'],(view['source_binding_reasons'],view['base_reasons'],
        view['records'][0]['source_binding_reasons'])
    assert metadata['native_controller_work']['records'][0]['support']['value']==1
    assert metadata['counters']['scored_bars']['status']=='UNAVAILABLE'
    assert metadata['counters']['scored_bars']['value'] is None
    assert len(control.reads)==1
    assert result.controller==capture.financial_controller_snapshot()
