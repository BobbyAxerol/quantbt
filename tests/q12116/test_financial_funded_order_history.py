"""Literal independent imported counts; no account, matcher or native execution."""
from copy import deepcopy
from dataclasses import replace
from types import MappingProxyType
import pickle
import pytest

from quantbt.backends.financial_replay_adapter import adapt_native_financial_result
from quantbt.core.financial_execution_binding import prepare_financial_binding
from quantbt.core.financial_history_segment import capture_segment,FinancialHistorySegmentV2
from quantbt.core.financial_outcome_history_v2 import FinancialOutcomeHistoryV2,project_history
from quantbt.core.outcome_source import OutcomeInvalid,OutcomeUnavailable
from .financial_funded_report_fixture import raw_funded_case,FundedNativeDouble,_carry_inputs,no_financial_runtime
from .financial_outcome_report_fixture import synthetic_request,SyntheticNativeDouble
from .test_financial_funding_attribution import _trace

def pair(*, funding_at=12):
    header,rows,_=raw_funded_case()
    # Authored entry2, gross2000 at close, fees3+5, paid funding17.
    # Split before the close; no simulated account supplies these oracles.
    prefix=deepcopy(rows);suffix=deepcopy(rows)
    prefix['account.operations']=[deepcopy(rows['account.operations'][i]) for i in (0,2)]
    prefix['account.operations'][1].update(row=1,root_row=1,economic_at=funding_at,available_at=funding_at)
    prefix['account.fees']=[deepcopy(rows['account.fees'][0])]
    prefix['account.position_postings']=[deepcopy(rows['account.position_postings'][0])]
    prefix['account.cash_postings']=[deepcopy(rows['account.cash_postings'][i]) for i in (0,3)]
    prefix['account.cash_postings'][1].update(row=1,economic_at=funding_at,available_at=funding_at,
        before_count=99997,after_count=99980)
    prefix['account.terminal_balances'][0]['available']=99980
    prefix['account.terminal_positions'][0].update(lots=2,average_entry=100.,realized_native_count=0)
    trace=(_trace(101,11,11,2),_trace(201,funding_at,funding_at,2,-17))
    for k in tuple(suffix):
        if not k.startswith('account.'):del suffix[k]
    for name in ('operations','fees','position_postings'):
        suffix['account.'+name]=[deepcopy(rows['account.'+name][1])]
        r=suffix['account.'+name][0]
        if name=='operations':r.update(row=0,root_row=0)
        elif name=='fees':r['operation_row']=0
        else:r['row']=0
    suffix['account.cash_postings']=[deepcopy(rows['account.cash_postings'][i]) for i in (1,2)]
    suffix['account.cash_postings'][0].update(row=0,before_count=99980,after_count=101980)
    suffix['account.cash_postings'][1].update(row=1,before_count=101980,after_count=101975)
    suffix['account.opening_balances'][0]['available']=99980
    suffix['account.terminal_balances'][0]['available']=101975
    suffix['account.opening_positions']=deepcopy(prefix['account.terminal_positions'])
    results=[]
    for index,r in enumerate((prefix,suffix)):
        opening,closing=(0,15) if index==0 else (15,100)
        rr=deepcopy(r);rr['account.operations']=[v for v in r['account.operations'] if v['kind']=='PositionFill']
        request=synthetic_request(rr)
        request=replace(request,as_of=closing,audit_plan=replace(request.audit_plan,opening_at=opening),
            opening_balances=((0,0,(r['account.opening_balances'][0]['available'],0,0,0,0,0,0)),),
            opening_positions=tuple((p['account'],p['instrument'],p['lots'],p['average_entry'],p['realized_native_count'])
                for p in r['account.opening_positions']),
            carry_bundle=_carry_inputs(r,trace) if not index else None)
        h=deepcopy(header);last=r['account.operations'][-1]
        h.update(declared_opening_at=opening,requested_as_of=closing,account_owner=100+index,
            account_generation=len(r['account.operations']),last_committed_operation=last['operation_id'],
            last_available_at=last['available_at'],original_nonzero_fill_count=1)
        if not index:
            h.update(carry_account_owner=100,carry_account_generation=2)
            r['carry.frontier'][0].update(account_owner=100,account_generation=2,observed_at=15,frontier=15,
                last_committed_operation=last['operation_id'],last_available_at=funding_at,
                clock_frontier_at=15,exchange_frontier_at=15,native_frontier_at=15,client_frontier_at=15)
        else:
            h['groups']['carry_package']=dict(status='NOT_APPLICABLE',reason=None)
            h.pop('carry_account_owner');h.pop('carry_account_generation')
        h['sections']={k:len(v) for k,v in r.items()}
        native=FundedNativeDouble(h,r,trace,[]) if not index else SyntheticNativeDouble(h,r,[])
        results.append(adapt_native_financial_result(request,native,execution_binding=prepare_financial_binding(request)))
    return tuple(results)

def metrics(group):return {r['metric_id'].split('.')[-1]:r['value'] for r in group['metrics']}

def test_paid_prefix_funding_and_entry_fee_follow_imported_episode_once():
    prefix,suffix=pair()
    assert suffix.closed_outcomes()['status']=='unavailable',suffix.closed_outcomes()
    result=suffix.with_outcome_history(prefix)
    group=result.closed_outcomes()
    assert group['status']=='available',group
    assert metrics(group)['net_pnl']==pytest.approx(19.75)
    assert metrics(group)['closed_count']==1 and metrics(group)['win_rate']==1.
    recon=group['provenance']['executed_account_reconciliation']
    assert recon['history_net_count']=='1975' and recon['funding_attribution']['funding_count']==-17
    assert recon['funding_attribution']['episode_amounts']=={'financial:0:0:1':-17}
    scoped=result.closed_outcomes(start_ns=16,end_ns=100)
    assert scoped['status']=='available' and metrics(scoped)['net_pnl']==pytest.approx(19.75)
    assert scoped['contract']['baseline_equity']==999.8


@pytest.mark.parametrize("start,baseline", [(None, 999.97), (15, 999.97), (16, 999.80)])
def test_prefix_funding_at_import_is_excluded_from_inclusive_baseline(start, baseline):
    prefix, suffix = pair(funding_at=15)
    result = suffix.with_outcome_history(prefix)
    report = result.closed_outcomes() if start is None else result.closed_outcomes(start_ns=start, end_ns=100)
    assert report['status'] == 'available', report['reason']
    assert report['contract']['baseline_equity'] == baseline
    assert metrics(report)['net_pnl'] == 19.75

def test_complete_immutable_history_transport_and_identity():
    a,b=pair();history=FinancialOutcomeHistoryV2(segments=(capture_segment(a),capture_segment(b)))
    for restored in (deepcopy(history),pickle.loads(pickle.dumps(history))):
        assert restored==history
        assert project_history(restored)[3]['funding_count']==-17
    object.__setattr__(history,'result_identity','0'*64)
    with pytest.raises(OutcomeInvalid,match='identity'):history.validate()

def test_atomic_native_batch_generation_is_not_the_operation_count():
    a,b=pair()
    a.native.header.update(account_generation=1,carry_account_generation=1)
    a.native.rows['carry.frontier'][0]['account_generation']=1
    # Rebind the supplied completed getter, without any financial execution.
    request=a.metadata['financial_execution_binding_v1'].request
    # prepare/complete binding of the original authored request is retained by
    # the fixture constructor; recapture only the changed literal header.
    from quantbt.core.financial_execution_binding import FinancialExecutedBindingV1
    from quantbt.core.financial_outcome_pages import _encode
    binding=FinancialExecutedBindingV1(request=request,audit_header_json=_encode(a.native.header))
    a=replace(a,metadata=MappingProxyType({**a.metadata,'financial_execution_binding_v1':binding}))
    group=b.with_outcome_history(a).closed_outcomes()
    assert group['status']=='available' and metrics(group)['net_pnl']==pytest.approx(19.75),group

@pytest.mark.parametrize('section,key,value',[
    ('account.opening_balances','available',99979),('account.opening_positions','lots',1),
    ('account.opening_positions','average_entry',101.),('account.opening_positions','realized_native_count',1),
    ('account.plan_instruments','quantity_quantum','2'),('account.operations','economic_at',14),
    ('account.operations','operation_id',1),('account.operations','source_event_id',1),
    ('account.cash_postings','after_count',101974),('account.position_postings','after_realized_native_count',1999),
])
def test_imported_count_clock_basis_and_identity_corruption_refused(section,key,value):
    a,b=pair();b.native.rows[section][0][key]=value
    with pytest.raises((OutcomeInvalid,OutcomeUnavailable)):b.with_outcome_history(a)

@pytest.mark.parametrize('section,key,value',[
    ('carry.frontier','pending_events',1),('carry.entitlements','paid',False),
    ('carry.entitlements','lots',1),('carry.funding_payments','amount',-18),
])
def test_prior_owner_cannot_drop_pending_or_misattribute_observed_funding(section,key,value):
    a,b=pair();a.native.rows[section][0][key]=value
    with pytest.raises((OutcomeInvalid,OutcomeUnavailable)):b.with_outcome_history(a)

def test_duplicate_reverse_missing_prefix_and_conflicting_versions_refused():
    a,b=pair();segment=capture_segment(a)
    with pytest.raises(OutcomeInvalid,match='duplicate'):FinancialOutcomeHistoryV2(segments=(segment,segment))
    with pytest.raises((OutcomeInvalid,OutcomeUnavailable)):a.with_outcome_history(b)
    h=FinancialOutcomeHistoryV2(segments=(segment,))
    view=replace(b,metadata=MappingProxyType({**b.metadata,'financial_outcome_history_v2':h,'financial_outcome_history_v1':'forged'}))
    assert view.closed_outcomes()['status']=='invalid'

def test_static_boundary_cannot_forge_terminal_order_authority():
    a,_=pair();segment=capture_segment(a)
    with pytest.raises(OutcomeInvalid,match='static'):
        FinancialHistorySegmentV2(source=segment.source,order_identity='0'*64)

def test_known_original_dispatch_required_for_equal_availability_funding():
    from quantbt.core.financial_history_funding import _owner_selector
    a,b=pair();segment=capture_segment(a)
    with pytest.raises(OutcomeUnavailable,match='same-availability'):
        _owner_selector((segment,capture_segment(b)),0)((),dict(event_id=101,economic_at=11,available_at=10),0,0)
