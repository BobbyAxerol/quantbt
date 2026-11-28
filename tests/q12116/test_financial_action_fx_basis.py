"""Literal fixing, current native money and imported lifetime controls."""
from copy import deepcopy
from dataclasses import replace
import pickle
from types import MappingProxyType
import pytest

from quantbt.core.financial_fx_source import capture_action_fx_source
from quantbt.core.financial_fx_knowledge import FinancialFxKnowledgeV1
from quantbt.core.financial_actual_clock import METADATA_KEY
from quantbt.core.outcome_source import OutcomeInvalid,OutcomeUnavailable
from .financial_funded_report_fixture import no_financial_runtime
from .financial_foreign_authority_fixture import NAMES,literal_result
from .financial_action_fx_fixture import original_request,dynamic,corrected_fee_zero
from .test_financial_partitioned_actions import metric_values

@pytest.mark.parametrize('name',NAMES)
def test_explicit_bound_constant_fx_proves_zero_without_widening_default(name):
    original=literal_result(name);before=original.closed_outcomes()['closed_action']
    view=original.with_action_fx_basis(original_request(name))
    group=view.closed_outcomes()['closed_action'];assert group['status']=='available',group
    values=metric_values(group)
    assert values['closed_count']==1 and values['net_pnl']==values['allocated_fee']==0.
    assert group['source']['schema']=='quantbt.financial-action-source.v3'
    assert group['source']['actions'][0]['native_net_counts']=={0:0,1:0}
    assert group['source']['fx_execution_sources'][0]['fixing_authority']=='STATIC_NATIVE_JOURNAL_WITH_BOUND_CONSTANT_FX_INPUT'
    assert original.closed_outcomes()['closed_action']==before

def test_actual_changing_capital_fixings_produce_lifetime_action_gain_once():
    original,r=dynamic(NAMES[0]);view=original.with_action_fx_basis(r)
    group=view.closed_outcomes()['closed_action'];assert group['status']=='available',group
    values=metric_values(group)
    # Native cash ends unchanged; EUR100 entered at2 and left at3, hence
    # external reporting-currency capital is200-300=-100.
    assert values['closed_count']==1 and values['net_pnl']==100. and values['win_rate']==1.
    action=group['source']['actions'][0]
    assert action['native_net_counts']=={0:0,1:0} and action['reporting_net_count']==10000
    assert action['fx_basis_counts']['foreign_capital_count']==-10000
    assert group['source']['fx_basis']['native_cash_or_matching_changed'] is False

@pytest.mark.parametrize('first,cost',[(True,0.),(False,-2.)])
def test_same_availability_quote_and_fee_use_actual_opposite_dispatch_orders(first,cost):
    original,r=dynamic(NAMES[1],quote_first=first)
    source=capture_action_fx_source(original,r);knowledge=FinancialFxKnowledgeV1(source)
    assert knowledge.quote_at_root(1004,1)[0]==(3. if first else 2.)
    assert knowledge.quote_at_root(1005,1)[0]==3.
    group=original.with_action_fx_basis(r).closed_outcomes()['closed_action']
    assert group['status']=='available',group
    values=metric_values(group)
    assert values['closed_count']==1 and values['net_pnl']==0. and values['allocated_fee']==cost
    assert group['source']['actions'][0]['native_fee_counts']=={0:0,1:0}

def test_future_quote_changes_cannot_affect_an_earlier_monetary_fixing():
    for value in ('3','999'):
        result,r=dynamic(NAMES[1],quote_at=100,quote_value=value)
        k=FinancialFxKnowledgeV1(capture_action_fx_source(result,r))
        assert k.quote_at_root(1004,1)[0]==k.quote_at_root(1005,1)[0]==2.

def test_foreign_opening_capital_is_valued_without_bypassing_other_lifetime_guards():
    result=literal_result(NAMES[0],segment='suffix');r=original_request(NAMES[0],'suffix')
    assert result.closed_outcomes()['closed_action']['status']=='unavailable'
    group=result.with_action_fx_basis(r).closed_outcomes()['closed_action']
    assert group['status']=='available',group
    assert metric_values(group)['net_pnl']==0. and group['contract']['baseline_equity']==1200.
    assert group['source']['actions'][0]['fx_basis_counts']['opening_foreign_count']==20000

def test_open_foreign_assets_do_not_publish_a_synthetic_reporting_loss():
    result=literal_result(NAMES[0],segment='prefix');r=original_request(NAMES[0],'prefix')
    group=result.with_action_fx_basis(r).closed_outcomes()['closed_action']
    assert group['status']=='available',group
    assert metric_values(group)['closed_count']==0
    assert group['source']['actions'][0]['reporting_net_count'] is None

def test_complete_imported_fx_history_uses_every_original_request_and_cost_once():
    a,b=(literal_result(NAMES[0],segment=s) for s in ('prefix','suffix'))
    a=a.with_action_fx_basis(original_request(NAMES[0],'prefix'))
    b=b.with_action_fx_basis(original_request(NAMES[0],'suffix'))
    group=b.with_action_history(a).closed_outcomes()['closed_action']
    assert group['status']=='available',group
    assert metric_values(group)['closed_count']==1 and metric_values(group)['net_pnl']==0.
    assert len(group['source']['fx_execution_sources'])==2
    assert group['source']['actions'][0]['fx_basis_counts']['opening_foreign_count']==0
    with pytest.raises(OutcomeUnavailable,match='prior FX|imported action FX'):
        b.with_action_history(literal_result(NAMES[0],segment='prefix'))

def test_exact_original_before_execution_request_cannot_be_replaced_by_a_free_pair():
    result=literal_result(NAMES[0]);r=original_request(NAMES[0])
    with pytest.raises(OutcomeInvalid,match='changed across original execution'):
        result.with_action_fx_basis(replace(r,fx=(r.fx[0],replace(r.fx[1],value=3.))))

def test_dynamic_owner_cannot_use_the_static_journal_exception():
    result,r=dynamic(NAMES[0]);bad=replace(result,metadata=MappingProxyType({k:v for k,v in result.metadata.items() if k!=METADATA_KEY}))
    with pytest.raises(OutcomeUnavailable,match='actual native clock'):
        bad.with_action_fx_basis(r)

def test_transport_validates_original_request_native_clock_and_policy():
    result,r=dynamic(NAMES[0]);source=capture_action_fx_source(result,r)
    for copy in (deepcopy(source),pickle.loads(pickle.dumps(source))):
        assert copy==source
        assert FinancialFxKnowledgeV1(copy).quote_at_root(1002,1)[0]==3.
    object.__setattr__(source,'identity','0'*64)
    with pytest.raises(OutcomeInvalid,match='identity'):source.validate()

def test_current_native_sidecar_mutation_invalidates_the_attached_fx_view():
    result,r=dynamic(NAMES[0]);view=result.with_action_fx_basis(r)
    result.native.clock_events[0]['source_sequence']+=1
    group=view.closed_outcomes()['closed_action']
    assert group['status']=='invalid' and 'clock' in group['reason']

def test_current_zero_revisions_keep_original_fixing_proof_without_double_costs():
    result,r,revised=corrected_fee_zero()
    group=result.with_action_fx_basis(r).closed_outcomes()['closed_action']
    assert group['status']=='available',group
    values=metric_values(group)
    assert values['closed_count']==1 and values['net_pnl']==values['allocated_fee']==0.
    fx=group['source']['fx_basis']
    original=[row for row in fx['fixings'] if row['kind']=='ORIGINAL_FEE_AUTHORITY_ONLY']
    assert [(row['operation_id'],row['value_hex']) for row in original]==[(1004,2.0.hex()),(1005,3.0.hex())]
    assert not any(row['kind']=='CURRENT_FEE' for row in fx['fixings'])


@pytest.mark.parametrize(
    "changed, value",
    [('role', 'raw_financial'), ('actor', 'Client'), ('phase', 'Feedback'),
     ('economic_at', 6), ('available_at', 6), ('owner', 8), ('order_id', 102)],
)
def test_generated_package_fx_requires_original_order_and_exchange_clock(changed, value):
    knowledge = FinancialFxKnowledgeV1.__new__(FinancialFxKnowledgeV1)
    knowledge.raw = {}
    knowledge.bound = {}
    knowledge.package_orders = frozenset({(7, 101)})
    knowledge.events = {55: dict(event_id=55, role='order', actor='Exchange',
                                 phase='Execution', economic_at=5, available_at=5)}
    knowledge.roots = {10: dict(operation_id=10, kind='SpotFill', revision=0, source_event_id=10,
                                account=7, correlation_id=101, causation_id=55,
                                economic_at=5, available_at=5)}
    assert knowledge.root_dispatch(10)['event_id'] == 55
    field = {'owner': 'account', 'order_id': 'correlation_id'}.get(changed)
    if field is None:
        knowledge.events[55][changed] = value
    else:
        knowledge.roots[10][field] = value
    with pytest.raises(OutcomeUnavailable, match='qualified original native dispatch authority'):
        knowledge.root_dispatch(10)


@pytest.mark.parametrize("is_recorded", [False, True])
def test_spot_fx_uses_exact_carry_order_report_link_and_committed_exchange_dispatch(is_recorded):
    from quantbt.core.financial_replay import FinancialOperation
    from quantbt.core.order_recorded import OrderExecutionRecordedReport

    knowledge = FinancialFxKnowledgeV1.__new__(FinancialFxKnowledgeV1)
    knowledge.raw = {}
    knowledge.bound = {}
    knowledge.package_orders = frozenset()
    knowledge.spot_links = {10: (101, 80)}
    knowledge.original_spot_fees = {4: [(1, 100, 7777)]}
    knowledge.roots = {10: dict(operation_id=10, row=4, kind='SpotFill', revision=0,
        source_event_id=10, account=7, base=2, quote=1, base_count=1, price='100',
        definition_revision=1, correlation_id=101, causation_id=55, economic_at=5, available_at=5)}
    clock = dict(event_id=55, actor='Exchange', phase='Execution', economic_at=5,
        available_at=5, received_at=8 if is_recorded else 5, source_id=32, source_sequence=1,
        dispatch_ordinal=8, role='recorded_report' if is_recorded else 'order')
    knowledge.events = {55: clock}
    knowledge.recorded_spot_reports = {}
    if is_recorded:
        fact = FinancialOperation(10, 10, 'spot_fill', (7, 2, 1, 1), 5, 5, price='100',
            fees=((1, 100, 7777),), definition_revision=1)
        report = OrderExecutionRecordedReport(event_id=55, source_id=32, source_sequence=1,
            economic_at=5, available_at=5, received_at=8, order_id=101, report_id=80,
            order_revision_id=1, mode='incremental', quantity_lots=1, fill_id=80, price_ticks=100,
            operation=fact)
        retry = replace(report, event_id=56, source_id=33)
        knowledge.events[56] = dict(clock, event_id=56, source_id=33, dispatch_ordinal=9)
        knowledge.recorded_spot_reports[(101, 80)] = [retry, report]
    actual = knowledge.root_dispatch(10)
    assert actual['event_id'] == 55 and actual['dispatch_ordinal'] == 8
    assert actual['binding'] == ('RECORDED_REPORT' if is_recorded else 'NATIVE_ORDER_SPOT_FILL_CAUSE')
    knowledge.spot_links[10] = (102, 80)
    with pytest.raises(OutcomeUnavailable, match='qualified original native dispatch authority'):
        knowledge.root_dispatch(10)
