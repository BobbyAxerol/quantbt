"""Authored count journals, not executed accounts or price-derived oracles."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import pickle
import pytest

from quantbt.core.financial_funded_revision import (
    FinancialFundedRevisionSourceV1, _entitled_owner, validate_funded_revision,
)
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from .financial_funded_report_fixture import (
    FundedNativeDouble, _carry_inputs, no_financial_runtime, raw_funded_case,
)
from .financial_outcome_report_fixture import SyntheticNativeDouble
from .test_financial_funding_attribution import _entitlement, _payment, _root, _cash, _trace
from .test_financial_revision_source import fixture as revised_fixture


def fixture():
    from quantbt.backends.financial_replay_adapter import adapt_native_financial_result
    from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
    from quantbt.core.financial_execution_binding import prepare_financial_binding
    from quantbt.core.financial_replay import FinancialReplayRequest, FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice
    original,revised=revised_fixture()
    header,rows=deepcopy(original.native.header),deepcopy(original.native.rows)
    other_header,other_rows=deepcopy(revised.header),deepcopy(revised.rows)
    carry_header,carry_rows,_=raw_funded_case()
    rows.update({n:deepcopy(v) for n,v in carry_rows.items() if not n.startswith('account.')})
    rows['carry.entitlements']=[];rows['carry.funding_payments']=[]
    _entitlement(rows,101,lots=2)
    _payment(rows,201,101,-17)
    for r in (rows,other_rows):
        cash=_root(r,201,40,account=0,currency=0,channel='Funding',count=-17)
        before=r['account.terminal_balances'][0]['available']
        _cash(r,cash,'Available',before,before-17)
        r['account.terminal_balances'][0]['available']=before-17
    identity=rows['account.operations'][-1]
    for key in ('operation_id','source_event_id'):
        other_rows['account.operations'][-1][key]=identity[key]
        other_rows['account.cash_postings'][-1][key]=identity[key]
    header['groups']['carry_package']=deepcopy(carry_header['groups']['carry_package'])
    header.update(account_generation=4,carry_account_owner=header['account_owner'],carry_account_generation=4)
    rows['carry.frontier'][0].update(account_owner=header['account_owner'],account_generation=4,
        last_committed_operation=rows['account.operations'][-1]['operation_id'],last_available_at=40)
    other_header.update(account_generation=3)
    for h,r in ((header,rows),(other_header,other_rows)):
        h.update(sections={n:len(v) for n,v in r.items()},original_nonzero_fill_count=2,
            last_committed_operation=r['account.operations'][-1]['operation_id'],last_available_at=40)
    trace=(_trace(101,15,15,2),_trace(201,40,40,2,-17))
    def operation(row):
        correction=row['kind']=='Correction'
        return FinancialOperation(row['operation_id'],row['source_event_id'],
            'correction' if correction else 'position_fill',
            (row['target'],) if correction else (row['account'],row['instrument'],row['lots']),
            row['economic_at'],row['available_at'],price='0' if correction else row['price'],
            revision=row['revision'],definition_revision=row['definition_revision'],
            fees=tuple((f['currency'],f['count'],f['source_id']) for f in rows['account.fees'] if f['operation_row']==row['row']),
            replacement=operation(rows['account.operations'][row['replacement_row']]) if correction else None)
    request=FinancialAuditedReplayRequestV2.from_financial(FinancialReplayRequest(
        accounts=(0,),currencies=(FinancialCurrency('0.01'),),instruments=(FinancialInstrument(0,'1'),),
        operations=tuple(operation(r) for r in rows['account.operations'] if r['parent_row'] is None and r['kind']!='SettledCashflow'),
        as_of=100,reporting_currency=0,fx=(FinancialPrice(1.,0,0),),
        opening_balances=((0,0,(100000,0,0,0,0,0,0)),),marks=(FinancialPrice(110.,100,100),),
        retention='audit',profile_revision=7,maximum_operations=32,carry_bundle=_carry_inputs(rows,trace)),
        audit_plan=FinancialAuditPlanV1(opening_at=0,maximum_operations=100,maximum_cash_postings=200,
            maximum_position_postings=100,maximum_state_cells=1000,maximum_auxiliary_rows=1000))
    before=prepare_financial_binding(request)
    native=FundedNativeDouble(header,rows,trace,[])
    revised=SyntheticNativeDouble(other_header,other_rows,[])
    native.financial_revised_audit_metadata_v1=revised.financial_audit_metadata_v1
    native.financial_revised_audit_page_v1=revised.financial_audit_page_v1
    return adapt_native_financial_result(request,native,execution_binding=before),revised


def test_current_revision_and_original_paid_funding_reconcile_every_count():
    result,_=fixture()
    source=build_financial_outcome_source(result)
    assert type(source) is FinancialFundedRevisionSourceV1
    recorded,audit=validate_funded_revision(result,source)
    assert recorded.projection.net_count==1588
    assert recorded.projection.fee_count==12
    assert recorded.funding.funding_count==-17
    assert recorded.terminal_available_count-recorded.opening_available_count==1571
    produced=produce_financial_outcomes(result,source)
    assert produced.ledger.records[0].gross_pnl==16
    assert produced.ledger.records[0].net_pnl==pytest.approx(15.71)
    assert produced.ledger.records[0].allocated_fee==pytest.approx(.12)
    assert produced.ledger.records[0].allocated_funding_cost==pytest.approx(.17)
    assert audit['report_time_financial_executions']==0
    group=result.closed_outcomes()
    assert group['status']=='available',group


def test_source_transport_keeps_original_revision_and_funding_identities():
    result,_=fixture();source=build_financial_outcome_source(result)
    for restored in (deepcopy(source),pickle.loads(pickle.dumps(source))):
        assert restored==source
        assert validate_funded_revision(result,restored)[0].funding.funding_count==-17


@pytest.mark.parametrize('section,key,value',[
    ('account.operations','price','103'),('account.operations','revision',2),
    ('account.fees','count',8),('account.terminal_balances','available',101572),
])
def test_revised_native_mutations_are_invalid(section,key,value):
    result,revised=fixture();source=build_financial_outcome_source(result)
    revised.rows[section][0][key]=value
    with pytest.raises(OutcomeInvalid):validate_funded_revision(result,source)


@pytest.mark.parametrize('section,key,value',[
    ('carry.entitlements','lots',3),('carry.funding_payments','amount',-18),
    ('carry.funding_payments','entitlement',999),('account.cash_postings','after_count',99996),
])
def test_original_payment_entitlement_cash_mutations_are_invalid(section,key,value):
    result,_=fixture();source=build_financial_outcome_source(result)
    result.native.rows[section][0][key]=value
    with pytest.raises(OutcomeInvalid):validate_funded_revision(result,source)


def test_scope_uses_current_revised_cash_vintage_and_keeps_costs_once():
    result,_=fixture()
    group=result.closed_outcomes(start_ns=11,end_ns=100)
    assert group['status']=='available',group
    values={r['metric_id'].split('.')[-1]:r['value'] for r in group['metrics']}
    assert values['closed_count']==1 and values['net_pnl']==pytest.approx(15.71)
    assert group['contract']['baseline_equity']==pytest.approx(999.93)


def operations():
    # Corrections alter native lot lineage only when known at the boundary.
    return (
        dict(row=0,parent_row=None,operation_id=1,kind='PositionFill',account=7,instrument=0,lots=2,economic_at=10,available_at=10),
        dict(row=1,parent_row=None,operation_id=3,kind='Correction',target=1,replacement_row=2,economic_at=30,available_at=30),
        dict(row=2,parent_row=1,operation_id=1,kind='PositionFill',account=7,instrument=0,lots=1,economic_at=10,available_at=30),
    )


@pytest.mark.parametrize('economic,available,lots,owner',[
    (10,10,0,None),(15,15,2,'financial:7:0:1'),
    (15,30,2,'financial:7:0:1'),(15,31,1,'financial:7:0:1'),(31,31,1,'financial:7:0:1'),
])
def test_entitlement_uses_its_own_known_revision_frontier(economic,available,lots,owner):
    assert _entitled_owner(operations(),dict(economic_at=economic,available_at=available),7,0)==(lots,owner)


def test_late_original_is_not_visible_at_an_earlier_entitlement():
    rows=list(operations());rows[0]={**rows[0],'available_at':20}
    assert _entitled_owner(rows,dict(economic_at=15,available_at=15),7,0)==(0,None)


def test_void_lots_cannot_create_a_profitable_revised_episode():
    rows=list(operations());rows[-1]={**rows[-1],'lots':0}
    assert _entitled_owner(rows,dict(economic_at=31,available_at=31),7,0)==(0,None)


def test_missing_known_original_and_lot_overflow_are_invalid():
    rows=list(operations());rows[0]={**rows[0],'available_at':40}
    with pytest.raises(OutcomeInvalid,match='known original'):
        _entitled_owner(rows,dict(economic_at=31,available_at=31),7,0)
    first={**operations()[0],'lots':(1<<63)-1}
    second={**first,'operation_id':2,'row':1,'lots':1,'economic_at':11,'available_at':11}
    with pytest.raises(OutcomeInvalid,match='overflow'):
        _entitled_owner((first,second),dict(economic_at=15,available_at=15),7,0)


def test_combined_page_row_and_byte_budgets_include_revision_and_chronology():
    result,_=fixture();source=build_financial_outcome_source(result)
    for name,value in (('maximum_pages',2),('maximum_rows',1),('maximum_bytes',1)):
        with pytest.raises(OutcomeUnavailable):build_financial_outcome_source(result,**{name:value})


def test_committed_revised_reader_is_required_for_funded_correction():
    result,_=fixture();result.native.financial_revised_audit_metadata_v1=None
    with pytest.raises(OutcomeUnavailable,match='committed revised'):
        build_financial_outcome_source(result)
