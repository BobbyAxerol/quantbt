"""Modeled settlement ingress; real native imports/financial execution forbidden."""
from dataclasses import asdict,replace
from types import SimpleNamespace
import sys
import pytest
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.contracts._shared import ContractError
from quantbt.core import financial_model_restatement as feature
from quantbt.core.financial_replay import FinancialReplayRequest,FinancialCurrency,FinancialPrice,native_financial_module,run_financial_replay
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.product_lifecycle import ProductBundle,ProductEvent

def request(kind='authorize_fill_restatement_v3'):
    return FinancialReplayRequest(accounts=(0,),currencies=(FinancialCurrency('1'),),operations=(),as_of=20,
        reporting_currency=0,fx=(FinancialPrice(1.,0,0,maximum_age_ns=1000),),
        product_bundle=ProductBundle((ProductEvent(11,kind,(10,),20,20,11,0),)))

def test_exact_descriptor_is_read_only():
    feature.validate_native_descriptor(SimpleNamespace(financial_product_model_restatement_descriptor_v3=feature.expected_descriptor))

@pytest.mark.parametrize('mutation',['missing','extra','schema','version-bool','version-old','true-int','false-int','unsafe','trace-bool','trace-wrong'])
def test_descriptor_cannot_relax_source_or_mutation_authority(mutation):
    value=feature.expected_descriptor()
    if mutation=='missing':value.pop('original_payments_immutable')
    elif mutation=='extra':value['unknown']=True
    elif mutation=='schema':value['schema']='other'
    elif mutation=='version-bool':value['schema_version']=True
    elif mutation=='version-old':value['schema_version']=1
    elif mutation=='true-int':value['original_payments_immutable']=1
    elif mutation=='false-int':value['available_cash_from_claim_revision']=0
    elif mutation=='trace-bool':value['product_trace_action_code']=True
    elif mutation=='trace-wrong':value['product_trace_action_code']=6
    else:value['atomic_claim_and_fill_commit']=False
    with pytest.raises(RuntimeError):feature.validate_native_descriptor(SimpleNamespace(financial_product_model_restatement_descriptor_v3=lambda:value))

def test_envelope_cannot_erase_required_claim_authority():
    typed=FinancialExecutionRequestV1(financial=request());assert feature.CAPABILITY in typed.handshake.required_capabilities
    handshake=replace(typed.handshake,required_capabilities=tuple(c for c in typed.handshake.required_capabilities if c!=feature.CAPABILITY))
    with pytest.raises(ContractError,match='MISSING_REQUIRED_CAPABILITY'):FinancialExecutionRequestV1(financial=typed.financial,handshake=handshake)

def test_missing_native_capability_refuses_before_delegate(monkeypatch):
    calls=[];fake=SimpleNamespace(q121_boundary_descriptor=lambda:asdict(BoundaryHandshakeV1()),
        run_financial_account_v1=lambda *a:calls.append(a),FINANCIAL_PRODUCT_SCHEMA_VERSION=1)
    monkeypatch.setitem(sys.modules,'_quantbt_native',fake)
    with pytest.raises(ContractError,match='MISSING_NATIVE_CAPABILITY'):run_financial_replay(request())
    assert calls==[]

def test_capability_needs_exact_descriptor_before_delegate(monkeypatch):
    calls=[];fake=SimpleNamespace(q121_boundary_descriptor=lambda:asdict(BoundaryHandshakeV1(required_capabilities=(feature.CAPABILITY,))),
        run_financial_account_v1=lambda *a:calls.append(a),FINANCIAL_PRODUCT_SCHEMA_VERSION=1)
    monkeypatch.setitem(sys.modules,'_quantbt_native',fake)
    with pytest.raises(RuntimeError,match='descriptor'):run_financial_replay(request())
    assert calls==[]

def test_valid_reader_admission_does_not_execute_finance(monkeypatch):
    calls=[];fake=SimpleNamespace(q121_boundary_descriptor=lambda:asdict(BoundaryHandshakeV1(required_capabilities=(feature.CAPABILITY,))),
        financial_product_model_restatement_descriptor_v3=feature.expected_descriptor,
        run_financial_account_v1=lambda *a:calls.append(a),FINANCIAL_PRODUCT_SCHEMA_VERSION=1)
    monkeypatch.setitem(sys.modules,'_quantbt_native',fake);assert native_financial_module(request()) is fake;assert calls==[]

@pytest.mark.parametrize('kind',['adjustment','payment','variation'])
def test_existing_product_requests_do_not_require_or_probe_new_profile(monkeypatch,kind):
    def forbidden():pytest.fail('unrequested profile query or financial execution')
    fake=SimpleNamespace(run_financial_account_v1=forbidden,financial_product_model_restatement_descriptor_v3=forbidden,FINANCIAL_PRODUCT_SCHEMA_VERSION=1)
    monkeypatch.setitem(sys.modules,'_quantbt_native',fake)
    assert feature.required_capabilities(request(kind))==()
    assert native_financial_module(request(kind)) is fake

def test_no_product_bundle_remains_unchanged():
    assert feature.required_capabilities(replace(request(),product_bundle=None))==()

def claim_row():
    return dict(row=0,root_row=0,parent_row=None,operation_id=7,source_event_id=7,causation_id=None,
        correlation_id=3,economic_at=20,available_at=20,definition_revision=0,revision=1,
        reservation_use_id=None,kind='ModeledSettlementRevisionV3',account=0,instrument=0,
        settlement_operation_id=3,settlement_id=2,currency=0,previous_total=20,revised_total=10,
        previous_remaining=5,revised_remaining=-5,retained_supplied_total=False)

def test_exact_claim_revision_audit_row_has_a_strict_reading_contract():
    from quantbt.core.financial_outcome_pages import _row
    _row(claim_row(),'account.operations',0)

@pytest.mark.parametrize('key,value',[
    ('settlement_operation_id',-1),('settlement_id',2**64),('currency',True),
    ('previous_total',20.),('revised_total',-(2**63)-1),('revised_remaining',2**63),
    ('previous_remaining',False),('kind','ModeledSettlementRevisionV4'),('retained_supplied_total',0)])
def test_claim_revision_audit_row_refuses_bad_identity_counts_and_versions(key,value):
    from quantbt.core.financial_outcome_pages import _row
    from quantbt.core.outcome_source import OutcomeInvalid
    row=claim_row();row[key]=value
    with pytest.raises(OutcomeInvalid):_row(row,'account.operations',0)

@pytest.mark.parametrize('mutation',['missing','extra'])
def test_claim_revision_audit_fields_cannot_be_silently_ignored(mutation):
    from quantbt.core.financial_outcome_pages import _row
    from quantbt.core.outcome_source import OutcomeInvalid
    row=claim_row()
    if mutation=='missing':row.pop('settlement_operation_id')
    else:row['cash_payment']=0
    with pytest.raises(OutcomeInvalid):_row(row,'account.operations',0)
