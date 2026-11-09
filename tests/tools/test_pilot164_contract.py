"""Cold intent/request tests; never opens a native financial session."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from examples._q121_carry_inputs import CarryFacts
from tools.q121_runtime.pilot164_policy import WeeklyPolicy, decision_view, START, DECISION, ENTRY, EXIT, HOUR
from tools.q121_runtime.pilot164_request import make_request, family_spec


def facts():
    prices = tuple((t,"100.00","100.00") for t in (START-HOUR,START,ENTRY,EXIT))
    rates = tuple((START-i*HOUR,"0.001") for i in (24,16,8))+((START+10_000_000,"0.9"),)
    return CarryFacts(prices,prices,rates,"a"*64)


class Context:
    def __init__(self,at,base=0,position=0):
        self.received_at,self.base,self.position=at,base,position
        self.sent=[]
        self.observations=SimpleNamespace(known_balance_keys=np.array([0,1]),known_position_keys=np.array([0,0]))
    def known_balance_count(self,*args):return self.base
    def known_position_count(self,*args):return self.position
    def submit(self,value):self.sent.append(value)


def test_actual_clock_rights_do_not_include_just_later_funding():
    v=decision_view(facts())
    assert v["cutoff"]==DECISION and len(v["rates"])==3
    assert all(t<START for t,_ in v["rates"])


def test_future_price_and_rate_mutation_changes_suffix_but_not_decision_view():
    f=facts();changed=replace(f,spot=f.spot[:-1]+((EXIT,"900.00","950.00"),),
        funding=f.funding[:-1]+((START+10_000_000,"-0.9"),),source_identity="b"*64)
    assert changed.spot!=f.spot and changed.funding!=f.funding
    assert decision_view(changed)==decision_view(f)


def test_no_command_before_first_permitted_action():
    p=WeeklyPolicy(facts(),"funding");c=Context(DECISION);p.on_order_event(c)
    assert not c.sent
    c=Context(ENTRY);p.on_order_event(c)
    assert len(c.sent)==1 and c.sent[0].side==-1 and c.sent[0].demand_unit=="quote_notional"


def test_funding_exit_uses_received_filled_lots_and_no_duplicate():
    p=WeeklyPolicy(facts(),"funding");c=Context(EXIT,position=-7)
    p.on_order_event(c);p.on_order_event(c)
    assert len(c.sent)==1 and c.sent[0].demand_count==7 and c.sent[0].reduce_only


@pytest.mark.parametrize("recipe",["basis","financed_carry"])
def test_nonpositive_basis_stays_inactive(recipe):
    p=WeeklyPolicy(facts(),recipe);c=Context(ENTRY);p.on_order_event(c)
    assert not c.sent


def test_hedge_follows_actual_received_spot_and_exit_release_not_request():
    f=facts();f=replace(f,perpetual=tuple((t,o,"101.00" if t==START-HOUR else c) for t,o,c in f.perpetual))
    p=WeeklyPolicy(f,"basis");empty=Context(ENTRY);p.on_order_event(empty)
    assert len(empty.sent)==1 and empty.sent[0].symbol==0
    partial=Context(ENTRY,base=30_000);p.on_order_event(partial)
    assert len(partial.sent)==1 and partial.sent[0].demand_count==3 and partial.sent[0].symbol==1
    before=Context(EXIT,base=30_000,position=-3);p.on_order_event(before)
    assert len(before.sent)==1 and before.sent[0].symbol==0
    after=Context(EXIT,base=10_000,position=-3);p.on_order_event(after)
    assert len(after.sent)==1 and after.sent[0].symbol==1 and after.sent[0].demand_count==2


@pytest.mark.parametrize("recipe",["funding","basis","financed_carry"])
def test_typed_request_keeps_units_risk_ownership_and_exact_source_clocks(recipe):
    r=make_request(facts(),recipe)
    family={"funding":"funding","basis":"basis","financed_carry":"spot_perp_cash_carry"}[recipe]
    from quantbt.backends.financial_family_adapter import validate_family_request
    metadata=validate_family_request(family_spec(r,family),r,facade="arbitrage",arb_type=family,input_mode="strategy")
    assert metadata["family_profile_scope"]=="generic_modeled"
    assert r.operations==() and r.admission=="model_proposal"
    assert r.instruments[0].quantity_quantum=="0.0001"
    assert r.order_bundle.initial_risk.profiles[0].margin.initial_rate==1.
    assert r.order_bundle.initial_risk.profiles[0].margin.maintenance_rate==.05
    assert any(e.economic_at==START+10_000_000 and e.kind=="funding_entitlement" for e in r.carry_bundle.events)
    if recipe=="financed_carry":
        assert r.order_bundle.risk_observation_plan is None
        assert len(r.order_bundle.package_bundle.risk_updates)==2
        terms=next(e for e in r.carry_bundle.events if e.kind=="borrow_terms")
        assert terms.law=="nominal_apr" and terms.rate=="0.05"
        assert terms.payload[2]==365*86_400_000_000_000
    else:
        assert r.order_bundle.package_bundle is None
        r.order_bundle.risk_observation_plan.validate_bundle(r.order_bundle)


def test_off_grid_price_rejects_without_clipping_or_native_call():
    f=facts();f=replace(f,perpetual=tuple((t,"100.001" if t==ENTRY else o,c) for t,o,c in f.perpetual))
    with pytest.raises(ValueError,match="tick grid"):make_request(f,"funding")
