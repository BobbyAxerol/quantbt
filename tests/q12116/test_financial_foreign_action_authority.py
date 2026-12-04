"""Native activity provenance is required even when foreign aggregates are zero."""
from copy import deepcopy
from dataclasses import replace
import pickle
import pytest

from quantbt.core.financial_action_foreign import NativeActionForeignActivityV1,native_action_foreign_activity
from quantbt.core.financial_action_history import capture_action_segment
from quantbt.core.outcome_source import OutcomeInvalid
from .financial_funded_report_fixture import no_financial_runtime
from .financial_foreign_authority_fixture import NAMES,literal_result
from .test_financial_partitioned_actions import metric_values

def test_external_foreign_capital_offset_cannot_certify_a_closed_zero_return():
    result=literal_result(NAMES[0]);group=result.closed_outcomes()['closed_action']
    assert group['status']=='available',group
    assert metric_values(group)['closed_count']==0 and metric_values(group)['win_rate'] is None
    action=group['source']['actions'][0]
    assert action['native_net_counts']==action['native_capital_counts']=={0:0,1:0}
    assert action['completion']['status']=='open'
    assert 'capital:foreign-flow-conversion-basis-unavailable' in action['completion']['pending_obligation_ids']
    assert group['source']['foreign_activity']['foreign_conversion_inferred'] is False

def test_internal_capital_is_not_external_and_fee_rebates_cannot_invent_an_fx_scalar():
    group=literal_result(NAMES[1]).closed_outcomes()['closed_action'];assert group['status']=='available',group
    values=metric_values(group)
    assert values['closed_count']==1 and values['net_pnl']==0.
    assert values['allocated_fee'] is None
    assert group['source']['actions'][0]['native_fee_counts']=={0:0,1:0}
    assert group['source']['actions'][0]['completion']['status']=='closed'
    assert len(group['source']['foreign_activity']['fees'])==2

def test_complete_imported_history_retains_offsetting_external_capital_activity():
    a,b=(literal_result(NAMES[0],segment=s) for s in ('prefix','suffix'))
    group=b.with_action_history(a).closed_outcomes()['closed_action'];assert group['status']=='available',group
    assert metric_values(group)['closed_count']==0
    assert len(group['source']['foreign_activity']['source_identities'])==2
    assert group['source']['actions'][0]['native_capital_counts']=={0:0,1:0}

def value():
    return NativeActionForeignActivityV1(source_identities=('a'*64,),accounts=(7,8),currencies=(0,1),
        capital=(('a'*64,0,1,None,7,1,100),('a'*64,1,2,7,None,1,100)),
        fees=(('a'*64,0,0,1,7,1,2),('a'*64,1,0,2,7,1,-2)))

def test_scope_and_transport_keep_original_signed_activity_without_valuation():
    v=value()
    for copy in (deepcopy(v),pickle.loads(pickle.dumps(v))):
        assert copy==v and copy.requires_capital_basis((7,),0) and copy.requires_fee_basis((7,),0)
        assert not copy.requires_capital_basis((8,),0) and not copy.requires_fee_basis((8,),0)
        assert not copy.requires_capital_basis((7,),1) and not copy.requires_fee_basis((7,),1)
        assert copy.to_metadata()['authoritative_net_changed'] is False

def test_internal_transfer_scope_is_compared_per_event_not_net_flow():
    v=replace(value(),capital=(('a'*64,0,1,7,8,1,100),('a'*64,1,2,8,7,1,100)))
    assert not v.requires_capital_basis((7,8),0)
    assert v.requires_capital_basis((7,),0) and v.requires_capital_basis((8,),0)
    v=replace(v,capital=(('a'*64,0,1,7,7,1,100),))
    assert not v.requires_capital_basis((7,),0)

@pytest.mark.parametrize('bad',[
    {'source_identities':([],)},{'source_identities':('bad',)},{'source_identities':('a'*64,)*2},
    {'accounts':(True,8)},{'accounts':(7,7)},{'currencies':(0,False)},
    {'capital':(('a'*64,0,1,None,None,1,100),)},
    {'capital':(('a'*64,0,1,None,9,1,100),)},
    {'capital':(('a'*64,0,1,None,7,1,0),)},
    {'capital':(('a'*64,0,1,None,7,2,100),)},
    {'fees':(('a'*64,0,0,1,7,1,True),)},
    {'fees':(('a'*64,0,0,1,9,1,2),)},
    {'fees':(('b'*64,0,0,1,7,1,2),)},
    {'fees':(('a'*64,0,0,1,7,1,2),)*2},
])
def test_forged_duplicate_or_mutable_activity_cannot_be_repaired(bad):
    with pytest.raises(OutcomeInvalid):replace(value(),**bad)

def test_corrupt_identity_and_scope_refuse_repeatedly():
    v=value();object.__setattr__(v,'identity','0'*64)
    for _ in range(2):
        with pytest.raises(OutcomeInvalid,match='identity'):v.validate()
    for scope in ([7],(7,7),(True,),(9,)):
        with pytest.raises(OutcomeInvalid):value().requires_capital_basis(scope,0)

def test_current_zero_foreign_fee_does_not_erase_superseded_nonzero_cost():
    s=capture_action_segment(literal_result(NAMES[1]))
    from .test_financial_action_history import rewritten_segment
    from quantbt.core.financial_action_cash import reconcile_action_cash
    def current_zero(header,rows):
        # Both original signed costs remain, with native correction cash deltas
        # and explicit current zero replacements. Whole native cash stays zero.
        for target,identity,at,before,after in ((3,2000,70,0,2),(4,2001,80,2,0)):
            index=len(rows['account.operations']);old=rows['account.operations'][target]
            correction=dict(old,row=index,root_row=index,operation_id=identity,source_event_id=identity,
                economic_at=at,available_at=at,kind='Correction',target=old['operation_id'],replacement_row=index+1,revision=1)
            correction.pop('account')
            rows['account.operations'].append(correction)
            rows['account.operations'].append(dict(old,row=index+1,root_row=index,parent_row=index,available_at=at,revision=1))
            rows['account.fees'].append(dict(operation_row=index+1,ordinal=0,currency=1,count=0,source_id=7))
            rows['account.cash_postings'].append(dict(row=len(rows['account.cash_postings']),
                **{k:correction[k] for k in ('operation_id','source_event_id','economic_at','available_at','definition_revision')},
                account=7,currency=1,bucket='Available',before_count=before,after_count=after))
        header.update(account_generation=8,last_committed_operation=2001,last_available_at=80)
    changed=rewritten_segment(s,mutation=current_zero)
    _,_,changes,_,fees,_=reconcile_action_cash(changed.pages,s.binding.plan)
    assert not any(changes.values()) and not any(fees.values())
    v=native_action_foreign_activity((changed.pages,),accounts=(7,8),currencies=(0,1))
    assert v.requires_fee_basis((7,),0)
