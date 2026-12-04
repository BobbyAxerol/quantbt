"""Pure chain/adapter guards. Synthetic headers are not financial evidence."""
from copy import deepcopy
from dataclasses import replace
import hashlib,pickle
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from .test_financial_execution_binding import audited,fake_header,FakeNative
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_action import FinancialActionBindingV1, bind_stream_action
from quantbt.core.financial_action_plan import FinancialActionPlanV2, FinancialActionScopeV1
from quantbt.core.financial_stream_before import FinancialInputClockV2,FinancialStreamBeforeV2,prepare_financial_stream_before
from quantbt.core.financial_stream_action import ACTION_PLAN_CONTEXT
from quantbt.core.financial_stream_binding import FinancialExecutedBindingV2,FinancialStreamRequestBindingV2,complete_financial_stream_binding,_native_before_data
from quantbt.core.financial_execution_binding import executed_financial_binding,is_executed_financial_binding
from quantbt.core.financial_outcome_pages import _encode,_decode
from quantbt.core.outcome_source import OutcomeInvalid,OutcomeUnavailable
from quantbt.backends import financial_stream_adapter as stream
from quantbt.backends.financial_replay_adapter import _adapt_native_financial_context

def request(**changes):return audited(carry_bundle=CarryBundle(()),**changes)
def node(before,*,input_identity,generation,horizon):
    return dict(before_json=before.wire_json.decode("ascii"),before_sha256=before.identity,
        input_identity=input_identity,generation=generation,horizon=horizon,sealed_through=None,
        financial_events=None if generation==0 else 0,carry_events=None if generation==0 else 0,
        duplicate_inputs=None if generation==0 else 0)
def output(outcome_plan=None):
    root=request();first=prepare_financial_stream_before(root,outcome_plan=outcome_plan)
    a=node(first,input_identity="1"*64,generation=0,horizon=20)
    latest=replace(root,as_of=50)
    second=prepare_financial_stream_before(latest,expected_generation=0,previous=a)
    b=node(second,input_identity="2"*64,generation=1,horizon=50)
    header=fake_header(requested_as_of=50)
    data=dict(schema="quantbt.financial_input_stream.v2",root_identity="3"*64,execution_source="native",finalized=False,
        admissions=[a,b],account_owner=header["account_owner"],account_generation=header["account_generation"],frontier=50,chunk_complete=True)
    native=FakeNative(header)
    native.financial_stream_metadata_v2=lambda:deepcopy(data)
    return native,data,root,latest,first,second


def action_plan(account=0):
    return FinancialActionPlanV2(actions=(FinancialActionScopeV1(action_id='lifetime', accounts=(account,)),),
                                 reporting_currency=0)


def test_action_plan_is_bound_only_to_the_actual_original_admission():
    plan = action_plan()
    native, _, root, latest, first, second = output(outcome_plan=plan)
    root_text, _, _ = _native_before_data(first, root, (), None, None, None, None)
    assert root_text == first.wire_json.decode('ascii')
    assert first.outcome_plan() == plan and ACTION_PLAN_CONTEXT not in second.context()[0]
    bound = complete_financial_stream_binding(native)
    assert bound.request.outcome_plan() == plan and bound.request.closing_ns == latest.as_of
    assert pickle.loads(pickle.dumps(bound)).request.outcome_plan() == plan
    context, observations = second.context()
    result = _adapt_native_financial_context(native, context, bound=bound, observation_requested=observations)
    view = bind_stream_action(result, bound, plan)
    assert view.closed_outcomes()['closed_action']['reason'] == (
        'closed actions require explicit finalization of the admitted financial stream'
    )
    with pytest.raises(OutcomeInvalid, match='original before-execution'):
        FinancialActionBindingV1(plan=action_plan(1), executed=bound).validate()


def test_action_plan_cannot_be_added_on_an_already_running_stream():
    _, data, _, latest, first, second = output(outcome_plan=action_plan())
    with pytest.raises(OutcomeInvalid, match='before original execution'):
        prepare_financial_stream_before(latest, expected_generation=0, previous=data['admissions'][0],
                                        outcome_plan=action_plan())
    body = _decode(second.wire_json)
    body['context_json'] = _encode({**second.context()[0], ACTION_PLAN_CONTEXT: first.context()[0][ACTION_PLAN_CONTEXT]}).decode('ascii')
    with pytest.raises(OutcomeInvalid, match='before original execution'):
        FinancialStreamBeforeV2(wire_json=_encode(body))


def test_wrong_action_owner_is_rejected_before_any_native_owner(monkeypatch):
    native_lookup = Mock()
    monkeypatch.setattr(stream, 'native_financial_module', native_lookup)
    with pytest.raises(OutcomeInvalid, match='partition every requested physical account'):
        stream.NativeFinancialStreamSessionV2(request(), outcome_plan=action_plan(9))
    native_lookup.assert_not_called()


def test_root_and_suffix_keep_distinct_before_roles_and_native_predecessor():
    native,data,root,latest,first,second=output()
    assert _decode(first.wire_json)["role"]=="BEFORE_ORIGINAL_EXECUTION"
    assert _decode(second.wire_json)["role"]=="BEFORE_SUFFIX_ADMISSION"
    text,mode,clocks=_native_before_data(second,latest,(),0,first.identity,"1"*64,"native")
    assert text==second.wire_json.decode() and mode=="native" and clocks==()
    binding=complete_financial_stream_binding(native)
    assert type(binding) is FinancialExecutedBindingV2 and is_executed_financial_binding(binding)
    assert binding.request.to_metadata()["role"]=="NATIVE_ADMITTED_REQUEST_CHAIN"
    assert binding.to_metadata()["role"]=="AFTER_ADMITTED_STREAM_GENERATION"
    assert binding.request.closing_ns==50 and binding.request.opening_ns==-10

def test_action_fx_request_chain_requires_finalized_exact_root_and_suffix():
    native, data, root, latest, *_ = output()
    with pytest.raises(OutcomeUnavailable, match="finalized native stream"):
        complete_financial_stream_binding(native).request.validate_request_chain((root, latest))
    data["finalized"] = True
    actual = complete_financial_stream_binding(native).request
    actual.validate_request_chain((root, latest))
    for incomplete in (latest, (latest,), [root, latest], (root, latest, latest)):
        with pytest.raises(OutcomeInvalid, match="complete immutable original stream request chain"):
            actual.validate_request_chain(incomplete)
    for wrong in ((latest, root), (replace(root, profile_revision=9), latest),
                  (root, replace(latest, fx=(replace(latest.fx[0], value=3.),)))):
        with pytest.raises(OutcomeInvalid, match="changed across original execution"):
            actual.validate_request_chain(wrong)

@pytest.mark.parametrize("value",[True,-1,1.0,1<<64,"1"])
def test_input_clock_rejects_coercion_and_out_of_range(value):
    with pytest.raises(OutcomeInvalid):FinancialInputClockV2(operation_id=1,source_id=value,source_sequence=0).values()

@pytest.mark.parametrize("changes",[{"as_of":51},{"profile_revision":8},{"opening_balances":((0,0,(999,0,0,0,0,0,0)),)}])
def test_request_changes_reject_before_native_admission(changes):
    _,_,_,latest,first,second=output()
    with pytest.raises(OutcomeInvalid):_native_before_data(second,replace(latest,**changes),(),0,first.identity,"1"*64,"native")

@pytest.mark.parametrize("field,value",[("role","BEFORE_ORIGINAL_EXECUTION"),("previous_before_sha256",None),("generation",True),("context_json","{}")])
def test_later_witness_cannot_claim_original_execution_or_lose_scope(field,value):
    *_,second=output();data=_decode(second.wire_json);data[field]=value
    with pytest.raises((OutcomeInvalid,KeyError)):FinancialStreamBeforeV2(wire_json=_encode(data))

@pytest.mark.parametrize("change",["parent","generation","input","frontier","owner","scope","source","counts"])
def test_native_chain_or_header_mismatch_is_not_certified(change):
    native,data,*_=output()
    if change=="parent":data["admissions"][1]["before_sha256"]="4"*64
    if change=="generation":data["admissions"][1]["generation"]=2
    if change=="input":data["admissions"][0]["input_identity"]="4"*64
    if change=="frontier":data["frontier"]=49
    if change=="owner":data["account_owner"]-=1
    if change=="scope":native.header["requested_as_of"]=49
    if change=="source":data["execution_source"]="recorded_reports"
    if change=="counts":data["admissions"][1]["financial_events"]=False
    with pytest.raises(OutcomeInvalid):complete_financial_stream_binding(native)

def test_pending_chunk_is_unavailable_and_retains_original_native_output():
    native,data,*_=output();data["chunk_complete"]=False
    with pytest.raises(OutcomeUnavailable) as failure:complete_financial_stream_binding(native)
    assert failure.value.quantbt_financial_partial is native

def test_pickle_and_detached_snapshots_keep_integrity_without_live_owner():
    native,data,*_=output();bound=complete_financial_stream_binding(native)
    restored=pickle.loads(pickle.dumps(bound));assert restored==bound
    data["finalized"]=True
    assert bound.request.to_metadata()["finalized"] is False
    with pytest.raises(OutcomeInvalid):bound.validate_native(native)

def test_shared_adapter_uses_retained_context_and_versioned_binding_key():
    native,*_=output();bound=complete_financial_stream_binding(native);context,obs=bound.request.latest().context()
    result=_adapt_native_financial_context(native,context,bound=bound,observation_requested=obs)
    assert "financial_execution_binding_v1" not in result.metadata
    assert executed_financial_binding(result.metadata)==bound
    assert result.metadata["valuation_asof_ns"]==50
    assert type(result.metadata["currency_units"]) is tuple
    assert type(result.metadata["instrument_units"]) is tuple
    context["valuation_asof_ns"]=51
    with pytest.raises(ValueError,match="context"):_adapt_native_financial_context(native,context,bound=bound)

def test_conflicting_bindings_are_invalid_instead_of_picked_by_key_order():
    native,*_=output();bound=complete_financial_stream_binding(native)
    with pytest.raises(OutcomeInvalid):executed_financial_binding({"financial_execution_binding_v1":object(),"financial_execution_binding_v2":bound})

def test_old_native_descriptor_is_refused_before_factory(monkeypatch):
    factory=Mock();module=SimpleNamespace(NativeFeedbackSessionCore=SimpleNamespace(from_financial_stream_v2=factory))
    monkeypatch.setattr(stream,"native_financial_module",lambda request:module)
    with pytest.raises(RuntimeError,match="owner not started"):stream.NativeFinancialStreamSessionV2(request())
    factory.assert_not_called()

def test_descriptor_does_not_coerce_false_to_zero():
    descriptor=dict(stream.DESCRIPTOR,default_promotion=0)
    module=SimpleNamespace(financial_input_stream_descriptor_v2=lambda:descriptor)
    with pytest.raises(RuntimeError):stream.require_stream_support(module)

def test_invalid_packet_sha_is_refused_before_any_owner(monkeypatch):
    factory=Mock();monkeypatch.setattr(stream,"native_financial_module",factory)
    with pytest.raises(ValueError,match="owner not started"):
        stream.NativeFinancialStreamSessionV2.restore(request(),b"bad",expected_sha256="0"*64,caller_schema="test.v2")
    factory.assert_not_called()

def test_source_clock_membership_and_predecessor_are_exact():
    root=request();first=prepare_financial_stream_before(root);previous=node(first,input_identity="1"*64,generation=0,horizon=20)
    with pytest.raises(OutcomeInvalid):prepare_financial_stream_before(root,financial_clocks=(FinancialInputClockV2(operation_id=99,source_id=2,source_sequence=0),),expected_generation=0,previous=previous)
    with pytest.raises(OutcomeInvalid):prepare_financial_stream_before(root,expected_generation=0,previous={**previous,"generation":False})
    with pytest.raises(OutcomeInvalid):prepare_financial_stream_before(root,financial_clocks=(FinancialInputClockV2(operation_id=1,source_id=2,source_sequence=0),))
