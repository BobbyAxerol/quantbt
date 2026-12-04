"""Independent conversion/time boundary oracles; no account or native execution."""
from dataclasses import replace
from copy import deepcopy
import pickle
import pytest

from quantbt.core.financial_fx_fixing import FinancialActionFxPolicyV1,FinancialFxQuoteV1,convert_fx_count
from quantbt.core.outcome_source import OutcomeInvalid,OutcomeUnavailable
from .financial_funded_report_fixture import no_financial_runtime

@pytest.mark.parametrize('count,mode,want',[
    (1,'HalfEven',2),(3,'HalfEven',8),(-1,'HalfEven',-2),(-3,'HalfEven',-8),
    (1,'Floor',2),(-1,'Floor',-3),(1,'Ceiling',3),(-1,'Ceiling',-2),
    (1,'TowardZero',2),(-1,'TowardZero',-2),
])
def test_signed_half_and_directional_rounding_follow_native_boundary(count,mode,want):
    assert convert_fx_count(count,'1',2.5,'1',mode)==want

def test_amount_is_decimal_before_binary_and_fx_is_rounded_per_root():
    assert convert_fx_count(1,'0.25',2.,'0.1','Exact')==5
    # IEEE multiplication rounds5*0.1 to0.5, then ties-even produces0. Treating
    # the f64 quote as an exact rational through multiplication would produce1.
    assert convert_fx_count(5,'1',.1,'1','HalfEven')==0
    assert convert_fx_count(1,'1',1.005,'0.01','HalfEven')==100
    assert convert_fx_count(3,'0.1',1.,'0.1','HalfEven')==3

def test_native_binary_pricing_precision_and_exact_grid_are_observable_limits():
    bound=9_007_199_254_740_991
    assert convert_fx_count(bound,'1',1.,'1','Exact')==bound
    for count,quote in ((bound+1,1.),(2,1e308)):
        with pytest.raises(OutcomeUnavailable,match='precision|range'):
            convert_fx_count(count,'1',quote,'1','HalfEven')
    with pytest.raises(OutcomeUnavailable,match='off-grid'):
        convert_fx_count(1,'1',2.5,'1','Exact')

@pytest.mark.parametrize('args',[
    (True,'1',1.,'1','HalfEven'),(1,1.,1.,'1','HalfEven'),(1,'1',1,'1','HalfEven'),
    (1,'0',1.,'1','HalfEven'),(1,'1',0.,'1','HalfEven'),(1,'1',float('nan'),'1','HalfEven'),
    (1,'1',1.,'0','HalfEven'),(1,'1',1.,'1','unknown'),
])
def test_unknown_types_units_quotes_and_rounding_are_invalid(args):
    with pytest.raises(OutcomeInvalid):convert_fx_count(*args)

def quote():
    return FinancialFxQuoteV1(currency=1,value_hex=2.0.hex(),economic_at=10,available_at=12,
        revision=1,maximum_age_ns=20,event_id=77,dispatch_ordinal=3)

def test_quote_eligibility_uses_known_actual_time_without_future_or_stale_fallback():
    q=quote();assert q.at(12)==q.at(30)==2.
    for at in (9,11,31):
        with pytest.raises(OutcomeUnavailable):q.at(at)
    with pytest.raises(OutcomeUnavailable,match='invalidated'):
        replace(q,value_hex=None).at(20)
    for copy in (deepcopy(q),pickle.loads(pickle.dumps(q))):assert copy==q and copy.at(12)==2.

@pytest.mark.parametrize('change',[
    {'currency':True},{'value_hex':'2.0'},{'value_hex':float('inf').hex()},
    {'economic_at':13},{'revision':True},{'maximum_age_ns':-1},{'event_id':None},
    {'dispatch_ordinal':0},
])
def test_quote_provenance_and_precision_cannot_be_invented(change):
    with pytest.raises(OutcomeInvalid):replace(quote(),**change)

def test_policy_names_the_native_boundary_and_never_claims_spendable_authority():
    p=FinancialActionFxPolicyV1();assert p.to_metadata()['spendable_cash_or_risk_authority'] is False
    with pytest.raises(OutcomeInvalid):replace(p,conversion='terminal_fx')
