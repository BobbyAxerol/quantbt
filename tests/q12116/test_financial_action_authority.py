"""Literal cash and obligation authority, no account or matcher execution."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS
import pytest

from quantbt import FinancialActionPlanV1,QuantBTEndpoint
from quantbt.core.financial_action import (prepare_financial_action,bind_financial_action,
    financial_action_metrics,_pending,_cash)
from quantbt.core.outcome_source import OutcomeInvalid,OutcomeUnavailable
from .financial_outcome_report_fixture import make_case,synthetic_rows


def values(group): return {row['metric_id'].split('.')[-1]:row['value'] for row in group['metrics']}


def view(rows):
    return NS(rows=lambda key:tuple(deepcopy(rows.get(key,()))),
              metadata=lambda:dict(sections={key:len(value) for key,value in rows.items()}))


def action(case):
    return bind_financial_action(case.result,prepare_financial_action(FinancialActionPlanV1(action_id='campaign'),case.request))


def test_public_endpoint_plan_binds_before_original_delegate(monkeypatch):
    case=make_case()
    import quantbt.backends.financial_replay_adapter as adapter
    calls=[]
    def original(request):
        assert request is case.request
        calls.append('original delegate double, zero financial accounts')
        return case.native
    monkeypatch.setattr(adapter,'run_financial_replay',original)
    endpoint=QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1',report_level='audit')
    result=endpoint.backtest(financial_request=case.request,outcome_plan=FinancialActionPlanV1(action_id='campaign'))
    group=result.summary()['closed_outcomes_v1']['closed_action']
    assert group['status']=='available',group
    assert values(group)['net_pnl']==pytest.approx(19.92)
    assert values(group)['closed_count']==1
    assert values(group)['win_rate']==1
    assert len(calls)==1


def test_action_costs_are_cash_once_and_source_is_distinct_from_episode():
    result=action(make_case())
    group=financial_action_metrics(result)
    assert group['source']['net_native_count']==1992
    assert group['source']['fee_native_count']==8
    assert group['source']['completion']['status']=='closed'
    assert group['contract']['unit']=='closed_action'
    assert result.summary()['closed_outcomes_v1']['status']=='available'


def test_missing_plan_foreign_result_and_unknown_plan_refused():
    a,b=make_case(),make_case(account=8)
    with pytest.raises(OutcomeUnavailable): financial_action_metrics(a.result)
    with pytest.raises(OutcomeInvalid): prepare_financial_action({},a.request)
    with pytest.raises(OutcomeInvalid): bind_financial_action(b.result,prepare_financial_action(FinancialActionPlanV1(action_id='x'),a.request))


@pytest.mark.parametrize('bucket',['reserved','locked','principal','interest','receivable','payable'])
def test_flat_position_is_open_when_any_financial_obligation_remains(bucket):
    case=make_case()
    case.native.rows['account.terminal_balances'][0][bucket]=7
    case.native.rows['account.cash_postings'].append(dict(row=2,operation_id=102,source_event_id=902,
        economic_at=20,available_at=20,definition_revision=7,account=7,currency=0,bucket=bucket.title(),
        before_count=0,after_count=7))
    case.native.header['sections']['account.cash_postings']=3
    # This isolated authority guard uses literal pages because a real immutable
    # execution binding correctly rejects mutation after its original return.
    pending=_pending(view(case.native.rows))
    assert any(name.endswith(':'+bucket) for name in pending)


@pytest.mark.parametrize('name,row,expected',[
    ('carry.frontier',dict(pending_events=1),'carry:pending-events'),
    ('carry.entitlements',dict(entitlement_id=12,paid=False),'funding:12'),
    ('carry.claims',dict(claim_id=4,remaining=2),'carry.claims:4'),
    ('carry.products.claims',dict(claim_id=5,remaining=1),'carry.products.claims:5'),
    ('carry.redemptions',dict(request_id=6,pending=1,locked=0),'redemption:6'),
    ('account.terminal_transfer_claims',dict(claim_id=7,count=1),'transfer:7'),
    ('account.terminal_reservations',dict(reservation_id=8,remaining_count=1),'reservation:8'),
])
def test_noninventory_pending_authority(name,row,expected):
    rows=synthetic_rows()
    rows[name]=[row]
    assert expected in _pending(view(rows))


def test_borrow_principal_and_interest_are_not_double_counted():
    rows=synthetic_rows('NO_TRADES')
    rows['account.operations']=[dict(operation_id=1,parent_row=None,row=0,kind='Borrow',source_event_id=11,
        economic_at=1,available_at=1,definition_revision=0)]
    rows['account.terminal_balances'][0].update(available=100100,principal=100,interest=3)
    rows['account.cash_postings']=[dict(row=i,operation_id=1,source_event_id=11,economic_at=1,
        available_at=1,definition_revision=0,account=7,currency=0,bucket=bucket,before_count=before,after_count=after)
        for i,(bucket,before,after) in enumerate([('Available',100000,100100),('Principal',0,100),('Interest',0,3)])]
    assert _cash(view(rows))[4]==-3


def test_external_capital_is_excluded_from_action_profit():
    rows=synthetic_rows('NO_TRADES')
    rows['account.operations']=[dict(operation_id=1,parent_row=None,row=0,kind='Capital',source_event_id=11,
        economic_at=1,available_at=1,definition_revision=0)]
    rows['account.terminal_balances'][0]['available']=101000
    rows['account.cash_postings']=[dict(row=0,operation_id=1,source_event_id=11,economic_at=1,
        available_at=1,definition_revision=0,account=7,currency=0,bucket='Available',before_count=100000,after_count=101000)]
    rows['account.capital_flows']=[dict(row=0,operation_id=1,economic_at=1,**{'from':None,'to':7},currency=0,count=1000)]
    assert _cash(view(rows))[4]==0


def test_actual_mutation_after_execution_is_invalid_not_zero_wins():
    result=action(make_case())
    result.native.rows['account.terminal_balances'][0]['available']+=1
    group=result.summary()['closed_outcomes_v1']['closed_action']
    assert group['status']=='invalid'
    assert group['metrics']==[]
