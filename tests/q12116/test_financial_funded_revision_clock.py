"""Native fact projection and literal actual-order membership controls."""
from copy import deepcopy
from dataclasses import replace
import pickle
from types import MappingProxyType, SimpleNamespace
import pytest

from quantbt.core.financial_actual_clock import METADATA_KEY
from quantbt.core.financial_funded_revision_clock import (
    FinancialFundedRevisionSourceV2, FinancialFundingAttributionV2,
    _actual_owner_selector, validate_funded_revision_v2,
)
from quantbt.core.financial_funding_attribution import FinancialFundingAttributionV1
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.outcome_source import OutcomeInvalid,OutcomeUnavailable
from .test_financial_actual_clock import with_clock
from .test_financial_funded_revision import operations


def test_corrected_funding_uses_native_gross_fees_and_actual_observed_rights():
    result,_=with_clock();source=build_financial_outcome_source(result)
    assert type(source) is FinancialFundedRevisionSourceV2
    recorded,audit=validate_funded_revision_v2(result,source)
    assert recorded.projection.gross_count==1600
    assert recorded.projection.fee_count==12 and recorded.funding.funding_count==-17
    assert recorded.funding.unallocated_count==0 and recorded.projection.net_count==1588
    assert recorded.terminal_available_count-recorded.opening_available_count==1571
    assert audit['funding_membership']=='ACTUAL_DISPATCH_OBSERVED_OPENING_OPERATION_RIGHTS'
    assert produce_financial_outcomes(result,source).ledger.records[0].net_pnl==pytest.approx(15.71)
    assert result.closed_outcomes()['status']=='available'
    assert result.closed_outcomes(start_ns=11,end_ns=100)['status']=='available'


def test_source_transport_revalidates_all_three_authorities():
    result,_=with_clock();source=build_financial_outcome_source(result)
    for other in (deepcopy(source),pickle.loads(pickle.dumps(source))):
        assert other==source
        validate_funded_revision_v2(result,other)
    assert source.to_metadata()['report_time_financial_executions']==0


def test_foreign_captured_clock_and_malformed_original_capture_refuse():
    result,_=with_clock();other,_=with_clock()
    bad=replace(result,metadata=MappingProxyType({**result.metadata,METADATA_KEY:object()}))
    with pytest.raises(OutcomeInvalid,match='typed'):build_financial_outcome_source(bad)
    # The originally captured clock must still match the current retained pages.
    other.native.clock_events[0]['source_id']=999
    with pytest.raises(OutcomeInvalid):build_financial_outcome_source(other)
    missing=replace(result,metadata=MappingProxyType({k:v for k,v in result.metadata.items() if k!=METADATA_KEY}|
        {'financial_actual_clock_status_v2':{'status':'INVALID','reason':'wrong owner'}}))
    with pytest.raises(OutcomeInvalid,match='wrong owner'):build_financial_outcome_source(missing)


@pytest.mark.parametrize('fill_first,expected',[(True,2),(False,0)])
def test_equal_availability_uses_actual_ordinal_instead_of_timestamp_or_phase_guess(fill_first,expected):
    rows=list(operations()); rows[0]={**rows[0],'available_at':15,'economic_at':5}
    clock=SimpleNamespace(events=lambda:(dict(event_id=77,role='funding_entitlement',actor='Exchange',
        phase='FundingBoundary',economic_at=8,available_at=15,dispatch_ordinal=2 if fill_first else 1),),
        roots=lambda:(dict(operation_id=1,dispatch_ordinal=1 if fill_first else 2),dict(operation_id=3,dispatch_ordinal=3)))
    assert _actual_owner_selector(clock)(rows,dict(event_id=77,economic_at=8,available_at=15),7,0)==(
        expected,'financial:7:0:1' if expected else None)


@pytest.mark.parametrize('correction_first,expected',[(True,1),(False,2)])
def test_correction_membership_is_observed_at_actual_entitlement(correction_first,expected):
    clock=SimpleNamespace(events=lambda:(dict(event_id=77,role='funding_entitlement',actor='Exchange',
        phase='FundingBoundary',economic_at=15,available_at=30,dispatch_ordinal=3 if correction_first else 2),),
        roots=lambda:(dict(operation_id=1,dispatch_ordinal=1),dict(operation_id=3,dispatch_ordinal=2 if correction_first else 3)))
    assert _actual_owner_selector(clock)(operations(),dict(event_id=77,economic_at=15,available_at=30),7,0)==(expected,'financial:7:0:1')


def test_non_episode_costs_do_not_create_a_trade_or_drop_a_native_payment():
    assigned=FinancialFundingAttributionV1(pages_identity='a'*64,projection_identity='b'*64,
        chronology_identity='c'*64,account=0,currency=0,episode_amounts=(),payments=())
    value=FinancialFundingAttributionV2(assigned=assigned,actual_clock_identity='d'*64,
        unallocated_payments=((5,4,'financial:0:0:1',-5,0),))
    assert value.episode_amounts==() and value.funding_count==-5 and value.unallocated_count==-5
    assert value.to_metadata()['payments']==((5,4,'financial:0:0:1',-5,0),)
    assert deepcopy(value)==value and pickle.loads(pickle.dumps(value))==value
    with pytest.raises(OutcomeInvalid):FinancialFundingAttributionV2(assigned=assigned,
        actual_clock_identity='d'*64,unallocated_payments=value.unallocated_payments*2)


@pytest.mark.parametrize('limit',[
    {'maximum_rows':1},{'maximum_bytes':1},{'maximum_pages':2},
])
def test_composed_population_budget_cannot_be_bypassed_by_actual_clock(limit):
    result,_=with_clock()
    with pytest.raises(OutcomeUnavailable):build_financial_outcome_source(result,**limit)
