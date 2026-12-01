"""Native funding counts are descriptive costs, never another charge to net."""
from copy import deepcopy
from dataclasses import replace
import pickle
from types import SimpleNamespace
import pytest

from quantbt.core.financial_action import FinancialActionPlanV1,bind_financial_action,prepare_financial_action
from quantbt.core.financial_action_plan import FinancialActionPlanV2,FinancialActionScopeV1
from quantbt.core.financial_action_funding import NativeActionFundingV2,native_action_funding,_funding_postings
from quantbt.core.financial_action_cash import _effective_operations
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.outcome_source import OutcomeInvalid
from .financial_funded_report_fixture import make_funded_case
from .test_financial_partitioned_actions import metric_values
from .test_financial_action_history import result as history_result


def action(name,version):
    case=make_funded_case(name)
    accounts=tuple(r['account'] for r in case.native.rows['account.plan_accounts'])
    plan=(FinancialActionPlanV1(action_id='funding') if version==1 else FinancialActionPlanV2(
        actions=(FinancialActionScopeV1(action_id='funding',accounts=accounts),),reporting_currency=0))
    return bind_financial_action(case.result,prepare_financial_action(plan,case.request))


@pytest.mark.parametrize('version',[1,2])
@pytest.mark.parametrize('case,funding',[
    ('LONG_DEBIT',-17),('SHORT_CREDIT',17),('PAID_ZERO',0),('FLAT_ZERO',0),
    ('WIN_TO_LOSS',-2100),('LOSS_TO_WIN',2100),('REVISED_DEBIT',-5),
    ('REVISED_CREDIT',21),('REVISED_ZERO',0),('REVERSAL',8),
])
def test_actual_paid_adjusted_signed_funding_is_allocated_once_without_changing_net(version,case,funding):
    result=action(case,version)
    group=result.closed_outcomes()['closed_action'];assert group['status']=='available',group
    values=metric_values(group)
    assert values['allocated_funding_cost']==pytest.approx(-funding/100)
    source=group['source']
    if version==1:
        assert source['funding_native_count']==funding
        net=source['net_native_count']
    else:
        assert source['actions'][0]['native_funding_counts']=={0:funding}
        net=source['actions'][0]['native_net_counts'][0]
    cash=result.native.rows
    native_net=cash['account.terminal_balances'][0]['available']-cash['account.opening_balances'][0]['available']
    assert net==native_net and values['net_pnl']==pytest.approx(native_net/100)
    assert values['win_rate']==float(net>0) if net else values['win_rate']==0
    assert source['funding_attribution']['authoritative_net_changed'] is False


def vector():
    return NativeActionFundingV2(source_identities=('a'*64,),accounts=(7,8),currencies=(0,1),
        operations=(('a'*64,1,0,0,7,0,-5),('a'*64,2,1,1,8,1,3)),
        counts=((7,0,-5),(7,1,0),(8,0,0),(8,1,3)),activity=((7,0),(8,1)))


def test_native_currency_vectors_partition_owners_without_assumed_fx():
    value=vector()
    assert value.for_accounts((7,))=={0:-5,1:0}
    assert value.for_accounts((8,))=={0:0,1:3}
    assert value.for_accounts((7,8))=={0:-5,1:3}
    assert value.to_metadata()['foreign_conversion_inferred'] is False
    assert value.reporting_cost_count((7,),0)==5
    assert value.reporting_cost_count((8,),0) is None
    assert value.reporting_cost_count((7,8),0) is None
    assert pickle.loads(pickle.dumps(value))==deepcopy(value)==value


@pytest.mark.parametrize('change',[
    {'counts':((7,0,-6),(7,1,0),(8,0,0),(8,1,3))},
    {'counts':((7,False,-5),(7,1,0),(8,0,0),(8,1,3))},
    {'counts':((7,0,True),(7,1,0),(8,0,0),(8,1,3))},
    {'accounts':(7,7)},{'accounts':(True,8)},{'currencies':(0,0)},
    {'source_identities':('a'*64,'a'*64)},{'source_identities':('invalid',)},
    {'operations':(('a'*64,1,0,0,7,0,-5),)*2},
    {'operations':(('b'*64,1,0,0,7,0,-5),)},
    {'operations':(('a'*64,1,0,0,9,0,-5),)},
    {'operations':(('a'*64,1,0,0,7,2,-5),)},
    {'operations':(('a'*64,1,0,0,7,0,True),)},
])
def test_mutable_duplicate_foreign_or_wrong_funding_counts_refuse(change):
    with pytest.raises(OutcomeInvalid):replace(vector(),**change)


def test_identity_and_scope_cannot_be_repaired_or_silently_expanded():
    value=vector();object.__setattr__(value,'identity','0'*64)
    with pytest.raises(OutcomeInvalid):value.validate()
    for owners in ((9,),(7,7),[7],(True,)):
        with pytest.raises(OutcomeInvalid):vector().for_accounts(owners)


def test_complete_imported_action_history_proves_zero_funding_without_dropping_entry_fee():
    previous,current=history_result(0),history_result(1)
    group=current.with_action_history(previous).closed_outcomes()['closed_action']
    assert group['status']=='available';values=metric_values(group)
    assert values['allocated_funding_cost']==0 and values['allocated_fee']==pytest.approx(.08)
    assert values['net_pnl']==pytest.approx(19.92)
    assert len(group['source']['funding_attribution']['source_identities'])==2


def test_funding_vector_requires_the_original_typed_native_pages():
    result=action('REVISED_DEBIT',2)
    source=build_financial_outcome_source(result)
    value=native_action_funding((source.pages,),accounts=(0,),currencies=(0,))
    assert value.for_accounts((0,))=={0:-5}
    with pytest.raises(OutcomeInvalid):native_action_funding([source.pages],accounts=(0,),currencies=(0,))
    with pytest.raises(OutcomeInvalid):native_action_funding((source.pages,source.pages),accounts=(0,),currencies=(0,))


@pytest.mark.parametrize('version',[1,2])
def test_funding_definition_mismatch_is_invalid_even_when_total_cash_chain_balances(version):
    def bad(header,rows,trace):
        op=next(r for r in rows['account.operations'] if r['kind']=='SettledCashflow' and r['channel']=='Funding')
        op['count']-=1  # The literal native posting still records exactly -17.
    case=make_funded_case(change_raw=bad)
    accounts=tuple(r['account'] for r in case.native.rows['account.plan_accounts'])
    plan=FinancialActionPlanV1(action_id='x') if version==1 else FinancialActionPlanV2(
        actions=(FinancialActionScopeV1(action_id='x',accounts=accounts),),reporting_currency=0)
    result=bind_financial_action(case.result,prepare_financial_action(plan,case.request))
    group=result.closed_outcomes()['closed_action']
    assert group['status']=='invalid' and 'signed root postings' in group['reason']


def corrected_funding_rows():
    original=dict(row=0,parent_row=None,operation_id=1,kind='SettledCashflow',channel='Funding',account=7,currency=0,count=-5)
    correction=dict(row=1,parent_row=None,operation_id=2,kind='Correction',target=1,replacement_row=2)
    replacement=dict(original,row=2,parent_row=1,count=-3)
    return {'account.operations':[original,correction,replacement],
        'account.cash_postings':[dict(operation_id=1,account=7,currency=0,bucket='Available',before_count=100,after_count=93),
            dict(operation_id=2,account=7,currency=0,bucket='Available',before_count=93,after_count=96)],
        'account.fees':[dict(operation_row=0,currency=0,count=2),dict(operation_row=2,currency=0,count=1)]}


def test_root_reconciliation_uses_the_current_funding_and_current_fee_vintage_once():
    rows=corrected_funding_rows();page=SimpleNamespace(rows=lambda n:tuple(rows[n]))
    _,effective=_effective_operations(page)
    assert effective[1]['count']==-3 and effective[1]['row']==2
    _funding_postings(page,effective,{})  # -5-2+3 == current -3-1, not -5-3-2-1.


@pytest.mark.parametrize('mutation',['posting','funding','fee','owner','currency'])
def test_mismatched_root_cost_posting_owner_or_units_are_invalid(mutation):
    rows=corrected_funding_rows()
    if mutation=='posting':rows['account.cash_postings'][1]['after_count']+=1
    elif mutation=='funding':rows['account.operations'][2]['count']-=1
    elif mutation=='fee':rows['account.fees'][1]['count']+=1
    elif mutation=='owner':rows['account.cash_postings'][1]['account']=8
    else:rows['account.cash_postings'][1]['currency']=1
    page=SimpleNamespace(rows=lambda n:tuple(rows[n]));_,effective=_effective_operations(page)
    with pytest.raises(OutcomeInvalid,match='signed root postings'):_funding_postings(page,effective,{})


def test_paid_funding_before_import_remains_a_lifetime_cost_after_owner_change():
    from quantbt.core.financial_action_history import capture_action_segment,FinancialActionHistoryV1
    from .test_financial_action_history import rewritten_segment
    from .test_financial_funding_attribution import _root,_cash
    first,last=capture_action_segment(history_result(0)),capture_action_segment(history_result(1))
    def add(header,rows):
        before=rows['account.terminal_balances'][0]['available']
        op=_root(rows,303,12,account=7,currency=0,channel='Funding',count=-17)
        _cash(rows,op,'Available',before,before-17)
        rows['account.cash_postings'][-1]['account']=7
        rows['account.terminal_balances'][0]['available']=before-17
        header.update(account_generation=header['account_generation']+1,last_committed_operation=op['operation_id'],last_available_at=12)
    def import_balance(header,rows):
        for side in ('opening','terminal'):rows['account.'+side+'_balances'][0]['available']-=17
        for row in rows['account.cash_postings']:
            if row['bucket']=='Available':row['before_count']-=17;row['after_count']-=17
    first=rewritten_segment(first,mutation=add);last=rewritten_segment(last,mutation=import_balance)
    history=FinancialActionHistoryV1(segments=(first,last))
    opening,terminal,changes,capital,fees,units=history.reconcile()
    funding=native_action_funding(tuple(s.pages for s in history.segments),accounts=(7,),currencies=(0,))
    assert terminal[7,0]['Available']-opening[7,0]['Available']==1975
    assert changes[7,0]-capital[7,0]==1975 and fees[7,0]==8
    assert funding.for_accounts((7,))=={0:-17} and funding.reporting_cost_count((7,),0)==17


def test_foreign_receipt_and_payment_netting_to_zero_does_not_prove_zero_report_currency_cost():
    value=NativeActionFundingV2(source_identities=('a'*64,),accounts=(7,),currencies=(0,1),
        operations=(('a'*64,1,0,0,7,1,5),('a'*64,2,1,0,7,1,-5)),
        counts=((7,0,0),(7,1,0)),activity=((7,1),))
    assert value.for_accounts((7,))=={0:0,1:0}
    assert value.reporting_cost_count((7,),0) is None
    assert value.reporting_cost_count((7,),1)==0


def test_superseded_foreign_funding_zero_vintage_keeps_fx_activity_unavailable():
    value=NativeActionFundingV2(source_identities=('a'*64,),accounts=(7,),currencies=(0,1),
        operations=(('a'*64,1,2,1,7,1,0),),counts=((7,0,0),(7,1,0)),activity=((7,1),))
    assert value.reporting_cost_count((7,),0) is None
    with pytest.raises(OutcomeInvalid):replace(vector(),activity=())
