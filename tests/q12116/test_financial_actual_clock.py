"""Authored clock facts and strict reader controls; no financial execution."""
from copy import deepcopy
from dataclasses import replace
import pickle
from types import SimpleNamespace, MappingProxyType
import pytest

from quantbt.core.financial_actual_clock import (
    FinancialActualClockV2, FinancialClockBindingV2, METADATA_KEY, SCHEMA,
    collect_actual_clock, expected_descriptor, validate_native_descriptor,
)
from quantbt.core.financial_outcome_pages import _encode
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from .test_financial_funded_revision import fixture


def with_clock():
    result,revised=fixture()
    header=result.native.header
    roots=[op for op in result.native.rows['account.operations']
        if op['parent_row'] is None and op['kind'] in ('PositionFill','Correction')]
    events=[dict(event_id=op['operation_id'],economic_at=op['economic_at'],available_at=op['available_at'],
        received_at=op['available_at'],actor='Exchange',phase='Execution',source_id=1,
        source_sequence=index,role='raw_financial',at_ns=op['available_at'],microstep=0)
        for index,op in enumerate(roots)]
    # Explicit authored schedule: funding t15 is between original fills t10/t20.
    events.insert(1,dict(event_id=101,economic_at=15,available_at=15,received_at=15,
        actor='Exchange',phase='FundingBoundary',source_id=2,source_sequence=1,
        role='funding_entitlement',at_ns=15,microstep=0))
    for index,row in enumerate(events):row.update(row=index,dispatch_ordinal=index+1)
    lookup={row['event_id']:row for row in events}
    root_rows=[dict(operation_id=op['operation_id'],kind=op['kind'],event_id=op['operation_id'],
        dispatch_ordinal=lookup[op['operation_id']]['dispatch_ordinal'],binding='RAW_INPUT') for op in roots]
    h=dict(schema=SCHEMA,schema_version=2,financial_status='COMPLETE',capture_status='COMPLETE',reason=None,
        account_owner=header['account_owner'],account_generation=header['account_generation'],
        last_committed_operation=header['last_committed_operation'],last_available_at=header['last_available_at'],
        observed_at=header['requested_as_of'],registered_events=len(events),pending_events=0,
        dispatched_events=len(events),financial_roots=len(root_rows),root_mapping_complete=True,
        maximum_auxiliary_rows=1000,charged_clock_rows=len(events)+len(root_rows),
        scope='ACTUAL_EXECUTED_PREFIX_NOT_DECISION_REPLAY',phase_policy='BoundaryFirstV1')
    clock=FinancialActualClockV2(header_json=_encode(h),event_rows=tuple(map(_encode,events)),root_rows=tuple(map(_encode,root_rows)))
    native=result.native
    native.clock_header=h; native.clock_events=events; native.clock_roots=root_rows
    native.financial_actual_clock_metadata_v2=lambda:deepcopy(native.clock_header)
    def page(section,start,limit,cells):
        data=native.clock_events if section=='events' else native.clock_roots
        end=min(start+limit,len(data))
        return dict(schema=SCHEMA,account_owner=h['account_owner'],account_generation=h['account_generation'],
            observed_at=h['observed_at'],section=section,start=start,total_rows=len(data),
            next_start=end if end<len(data) else None,section_complete=end==len(data),rows=deepcopy(data[start:end]))
    native.financial_actual_clock_page_v2=page
    binding=result.metadata['financial_execution_binding_v1']
    bound=FinancialClockBindingV2(executed=binding,clock=clock)
    return replace(result,metadata=MappingProxyType({**result.metadata,METADATA_KEY:bound})),revised


def mutate(clock,*,header=None,event=None,root=None):
    h=clock.metadata();events=list(clock.events());roots=list(clock.roots())
    if header:h.update(header)
    if event:events[0].update(event)
    if root:roots[0].update(root)
    return FinancialActualClockV2(header_json=_encode(h),event_rows=tuple(map(_encode,events)),root_rows=tuple(map(_encode,roots)))


def test_complete_snapshot_binds_original_roots_and_roundtrips_without_execution():
    result,_=with_clock();bound=result.metadata[METADATA_KEY]
    assert collect_actual_clock(result.native,bound.executed)==bound.clock
    bound.validate_native(result.native)
    for copy in (deepcopy(bound),pickle.loads(pickle.dumps(bound))):
        assert copy==bound
        copy.validate_native(result.native)


@pytest.mark.parametrize('change',[
    {'schema_version':True},{'dispatched_events':True},{'pending_events':1},{'charged_clock_rows':0},
    {'registered_events':0},{'maximum_auxiliary_rows':1},{'phase_policy':'timestamp_sort'},
    {'scope':'ALL_VENUE_EVENTS'},{'capture_status':'PARTIAL'},{'financial_status':'FAILED'},
    {'root_mapping_complete':False},{'observed_at':9},{'account_generation':-1},
])
def test_wrong_metadata_refuses_without_minting_complete_source(change):
    result,_=with_clock()
    with pytest.raises(OutcomeInvalid):mutate(result.metadata[METADATA_KEY].clock,header=change)


@pytest.mark.parametrize('change',[
    {'row':1},{'event_id':True},{'dispatch_ordinal':2},{'microstep':1<<32},
    {'actor':'VenueInferred'},{'phase':'TP_FIRST'},{'role':'inferred'},
    {'at_ns':-1},{'received_at':0},{'available_at':101},
])
def test_wrong_event_types_roles_order_or_knowledge_refuse(change):
    result,_=with_clock()
    with pytest.raises(OutcomeInvalid):mutate(result.metadata[METADATA_KEY].clock,event=change)


@pytest.mark.parametrize('change',[
    {'operation_id':True},{'kind':'SettledCashflow'},{'binding':'CORRELATION_INFERRED'},
    {'event_id':999999},{'event_id':101},{'dispatch_ordinal':2},
    {'binding':'UNMAPPED'},{'binding':'RECORDED_REPORT'},
])
def test_wrong_financial_root_identity_never_binds_an_unrelated_event(change):
    result,_=with_clock()
    with pytest.raises(OutcomeInvalid):mutate(result.metadata[METADATA_KEY].clock,root=change)


def test_complete_original_header_join_detects_foreign_owner_even_same_clock_rows():
    result,_=with_clock();bound=result.metadata[METADATA_KEY]
    foreign=mutate(bound.clock,header={'account_owner':99999})
    with pytest.raises(OutcomeInvalid,match='account_owner'):
        FinancialClockBindingV2(executed=bound.executed,clock=foreign)


def test_original_captured_binding_detects_native_sidecar_mutation():
    result,_=with_clock();bound=result.metadata[METADATA_KEY]
    result.native.clock_events[0]['source_sequence']+=1
    with pytest.raises(OutcomeInvalid,match='original result capture'):
        bound.validate_native(result.native)


@pytest.mark.parametrize('limit',[
    {'maximum_pages':1},{'maximum_rows':1},{'maximum_bytes':1},
])
def test_two_pass_capture_budget_is_enforced(limit):
    result,_=with_clock()
    with pytest.raises(OutcomeUnavailable):collect_actual_clock(result.native,result.metadata[METADATA_KEY].executed,**limit)


def test_missing_and_unavailable_optional_sidecars_are_explicit():
    result,_=with_clock();binding=result.metadata[METADATA_KEY].executed
    result.native.financial_actual_clock_metadata_v2=lambda:dict(schema=SCHEMA,schema_version=2,
        financial_status='COMPLETE',capture_status='UNAVAILABLE',reason='auxiliary budget')
    with pytest.raises(OutcomeUnavailable,match='budget'):collect_actual_clock(result.native,binding)
    result.native.financial_actual_clock_metadata_v2=None
    assert collect_actual_clock(result.native,binding) is None


def test_descriptor_requires_exact_types_and_does_not_claim_new_matching():
    value=expected_descriptor()
    validate_native_descriptor(SimpleNamespace(financial_actual_clock_descriptor_v2=lambda:value))
    for key,new in [('schema_version',True),('actual_dispatch_order',1),('matcher_rules_changed',True)]:
        bad={**value,key:new}
        with pytest.raises(RuntimeError):validate_native_descriptor(SimpleNamespace(financial_actual_clock_descriptor_v2=lambda:bad))


@pytest.mark.parametrize('method',['financial_actual_clock_metadata_v2','financial_actual_clock_page_v2'])
def test_native_reader_faults_remain_typed_optional_evidence_errors(method):
    result,_=with_clock();bound=result.metadata[METADATA_KEY]
    def bad(*args):raise ValueError('configured query budget cannot fit one clock row')
    setattr(result.native,method,bad)
    with pytest.raises(OutcomeInvalid,match='reader refused capture'):
        collect_actual_clock(result.native,bound.executed)
