"""Commit-captured revised getter doubles; independent literal native counts."""
from copy import deepcopy
import pickle
import pytest

from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_revision_source import FinancialRevisionSourceV1,project_revision
from quantbt.core.outcome_source import OutcomeInvalid,OutcomeUnavailable
from .financial_outcome_report_fixture import SyntheticNativeDouble
from .test_financial_correction_reporting import _case


def fixture():
    result=_case()
    original=deepcopy(result.native.rows)
    rows=deepcopy(original)
    rows['account.operations']=rows['account.operations'][:2]
    rows['account.operations'][0].update(price='102',revision=1)
    rows['account.fees']=[dict(operation_row=0,ordinal=0,currency=0,count=7,source_id=903),
        dict(operation_row=1,ordinal=0,currency=0,count=5,source_id=901)]
    # Preserve the exact original closing fee source, not a guessed source ID.
    rows['account.fees'][1]=deepcopy(next(r for r in original['account.fees'] if r['operation_row']==1))
    rows['account.cash_postings']=rows['account.cash_postings'][:2]
    rows['account.cash_postings'][0].update(after_count=99993)
    rows['account.cash_postings'][1].update(before_count=99993,after_count=101588)
    rows['account.position_postings']=rows['account.position_postings'][:2]
    rows['account.position_postings'][0].update(after_average_entry=102.)
    rows['account.position_postings'][1].update(before_average_entry=102.,after_realized_native_count=1600)
    header=deepcopy(result.native.header)
    header.update(sections={k:len(v) for k,v in rows.items()},account_owner=12345,account_generation=2,
        last_committed_operation=rows['account.operations'][-1]['operation_id'],
        last_available_at=rows['account.operations'][-1]['available_at'])
    revised=SyntheticNativeDouble(header,rows,[])
    result.native.financial_revised_audit_metadata_v1=revised.financial_audit_metadata_v1
    result.native.financial_revised_audit_page_v1=revised.financial_audit_page_v1
    return result,revised


def test_original_and_revised_lenses_join_exactly_without_account_replay():
    result,native=fixture()
    source=build_financial_outcome_source(result)
    assert type(source) is FinancialRevisionSourceV1
    projected,audit=project_revision(source)
    assert projected.projection.net_count==1588
    assert projected.projection.fee_count==12
    assert audit['report_time_financial_executions']==0
    assert pickle.loads(pickle.dumps(source))==source
    group=result.summary()['closed_outcomes_v1']
    assert group['status']=='available',group
    values={row['metric_id'].split('.')[-1]:row['value'] for row in group['metrics']}
    assert values['net_pnl']==pytest.approx(15.88)
    assert values['closed_count']==1


@pytest.mark.parametrize('section,index,key,value',[
    ('account.operations',0,'price','103'),('account.operations',0,'revision',2),
    ('account.fees',0,'count',8),('account.position_postings',1,'after_realized_native_count',1601),
    ('account.cash_postings',1,'after_count',101589),('account.terminal_balances',0,'available',101589),
])
def test_wrong_revision_quantity_cost_or_cash_is_rejected(section,index,key,value):
    result,native=fixture()
    native.rows[section][index][key]=value
    source=build_financial_outcome_source(result)
    with pytest.raises(OutcomeInvalid): project_revision(source)


def test_combined_original_revised_page_budget_includes_both_validation_passes():
    result,_=fixture()
    with pytest.raises(OutcomeUnavailable,match='page budget'):
        build_financial_outcome_source(result,maximum_pages=79)
    assert type(build_financial_outcome_source(result,maximum_pages=80)) is FinancialRevisionSourceV1


def test_optional_partial_revision_never_becomes_complete_empty_episode_population():
    result,revised=fixture()
    revised.header.update(capture_status='PARTIAL',sections={},groups=dict(
        account=dict(status='FAILED',reason='revised-only capacity'),
        carry_package=dict(status='NOT_APPLICABLE',reason=None)))
    group=result.summary()['closed_outcomes_v1']
    assert result.native.header['capture_status']=='COMPLETE'
    assert group['status']=='unavailable' and group['metrics']==[]
    assert 'incomplete' in group['reason']
    assert group['closed_action']['status']=='unavailable'
    assert revised.page_calls==[]
