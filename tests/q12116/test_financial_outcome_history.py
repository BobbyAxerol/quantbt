"""Complete carry history from literal native journals; zero account execution."""
from copy import deepcopy
from dataclasses import fields, replace

import pytest

from quantbt.backends.financial_replay_adapter import adapt_native_financial_result
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2
from quantbt.core.financial_execution_binding import prepare_financial_binding
from quantbt.core.financial_outcome_history import FinancialOutcomeHistoryV1, _projection
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_replay import FinancialReplayRequest
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from .financial_outcome_report_fixture import make_case, synthetic_rows, synthetic_request, SyntheticNativeDouble


def segment(which,quantum='0.01',rounding='half_even', *, event=None):
    rows = synthetic_rows('A02',quantum=quantum)
    rows['account.plan_currencies'][0]['rounding']='HalfEven' if rounding=='half_even' else 'Floor'
    i = which
    for section in ('operations', 'fees', 'cash_postings', 'position_postings'):
        rows['account.' + section] = [deepcopy(rows['account.' + section][i])]
        row = rows['account.' + section][0]
        if event is not None and 'source_event_id' in row:
            row['source_event_id'] = event
        if section == 'operations':
            row.update(row=0, root_row=0)
        elif section == 'fees':
            row['operation_row'] = 0
        else:
            row['row'] = 0
    if which == 0:
        rows['account.terminal_balances'][0]['available'] = 99995
        rows['account.terminal_positions'][0].update(lots=5, average_entry=100., realized_native_count=0)
        opening, closing = 0, 15
    else:
        rows['account.opening_balances'][0]['available'] = 99995
        rows['account.opening_positions'][0].update(lots=5, average_entry=100., realized_native_count=0)
        opening, closing = 15, 100
    request = synthetic_request(rows,quantum=quantum)
    from quantbt.core.financial_replay import FinancialCurrency
    financial = FinancialReplayRequest(**{f.name:getattr(request,f.name) for f in fields(FinancialReplayRequest)
        if f.init and f.name not in ('currencies','as_of','opening_balances','opening_positions')}, as_of=closing,
        currencies=(FinancialCurrency(quantum,rounding),),
        opening_balances=((7, 0, tuple(rows['account.opening_balances'][0][k] for k in
            ('available','reserved','locked','principal','interest','receivable','payable'))),),
        opening_positions=tuple((7, p['instrument'],p['lots'],p['average_entry'],p['realized_native_count'])
                                for p in rows['account.opening_positions']))
    request = FinancialAuditedReplayRequestV2.from_financial(financial,
        audit_plan=replace(request.audit_plan, opening_at=opening))
    template = make_case()
    header = deepcopy(template.native.header)
    header.update(declared_opening_at=opening, requested_as_of=closing,
        sections={key:len(values) for key,values in rows.items()}, account_generation=1,
        last_committed_operation=rows['account.operations'][-1]['operation_id'],
        last_available_at=rows['account.operations'][-1]['available_at'], original_nonzero_fill_count=1,
        account_owner=100+which)
    native = SyntheticNativeDouble(header,rows,[])
    return adapt_native_financial_result(request,native,execution_binding=prepare_financial_binding(request))


def values(group):
    return {r['metric_id'].split('.')[-1]:r['value'] for r in group['metrics']}


def test_complete_native_history_attributes_entry_fee_before_scope_once():
    previous, current = segment(0), segment(1)
    assert current.summary()['closed_outcomes_v1']['status'] == 'unavailable'
    joined = current.with_outcome_history(previous)
    group = joined.summary()['closed_outcomes_v1']
    assert group['status'] == 'available', group
    rows = values(group)
    assert rows['closed_count'] == 1
    assert rows['net_pnl'] == pytest.approx(19.92)
    assert rows['win_rate'] == 1
    assert current.summary()['closed_outcomes_v1']['status'] == 'unavailable'


@pytest.mark.parametrize('section,key,value',[
    ('account.opening_balances','available',99994),
    ('account.opening_positions','lots',4),
    ('account.opening_positions','average_entry',101.),
    ('account.opening_positions','realized_native_count',1),
    ('account.plan_instruments','quantity_quantum','2'),
])
def test_cash_basis_inventory_and_units_cannot_be_guessed(section,key,value):
    previous,current = segment(0),segment(1)
    current.native.rows[section][0][key] = value
    with pytest.raises(OutcomeInvalid):
        current.with_outcome_history(previous)


def test_duplicate_missing_or_reversed_history_refused():
    a,b=segment(0),segment(1)
    source=build_financial_outcome_source(a)
    with pytest.raises(OutcomeInvalid,match='duplicate'):
        FinancialOutcomeHistoryV1(segments=(source,source))
    with pytest.raises((OutcomeInvalid,OutcomeUnavailable)):
        a.with_outcome_history(b)
    with pytest.raises(ValueError):
        b.with_outcome_history()


def test_explicit_scope_keeps_native_entry_cost_before_scope():
    result=make_case().result
    group=result.closed_outcomes(start_ns=15,end_ns=100)
    assert group['status']=='available',group
    assert values(group)['closed_count']==1
    assert values(group)['net_pnl']==pytest.approx(19.92)
    assert values(result.closed_outcomes(start_ns=0,end_ns=15))['closed_count']==0
    assert result.closed_outcomes(start_ns=-1,end_ns=100)['status']=='unavailable'
    assert result.closed_outcomes(start_ns=100,end_ns=0)['status']=='invalid'


def test_funded_and_corrected_lifetime_sources_can_report_carry_in():
    from .financial_funded_report_fixture import make_funded_case
    from .test_financial_revision_source import fixture
    for result in (make_funded_case().result,fixture()[0]):
        group=result.closed_outcomes(start_ns=15,end_ns=100)
        assert group['status']=='available',group
        assert values(group)['closed_count']==1


@pytest.mark.parametrize('quantum,rounding',[('0.1','half_even'),('0.01','floor')])
def test_carry_native_currency_units_and_rounding_cannot_change_silently(quantum,rounding):
    previous=segment(0)
    current=segment(1,quantum=quantum,rounding=rounding)
    with pytest.raises(OutcomeInvalid,match='currency'):
        current.with_outcome_history(previous)


def test_source_event_reuse_with_new_operation_cannot_publish_a_win():
    entry = segment(0)
    with pytest.raises(OutcomeInvalid, match="source event"):
        segment(1, event=901).with_outcome_history(entry)
    clean = segment(1, event=903).with_outcome_history(entry)
    assert values(clean.summary()["closed_outcomes_v1"])["net_pnl"] == pytest.approx(19.92)
