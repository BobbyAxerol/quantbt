"""Pure roster/causality arithmetic before any native-account admission."""
from dataclasses import replace
import importlib.util
from pathlib import Path

import pytest

P=Path(__file__).with_name('runtime_invariant_fixtures.py')
SPEC=importlib.util.spec_from_file_location('_runtime_invariant_fixtures',P)
f=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(f)


@pytest.mark.parametrize('scenario',f.SCENARIOS)
def test_registered_stream_repeats_without_global_rng(scenario):
    import numpy as np
    before=np.random.get_state()
    left,oracle=f.scenario_request(scenario);right,again=f.scenario_request(scenario)
    assert left==right and oracle==again
    after=np.random.get_state()
    assert before[0]==after[0] and (before[1]==after[1]).all() and before[2:]==after[2:]
    draws=oracle['stream']['draws']
    assert oracle['expected_nav']==1000+scenario+10*draws[2]-draws[0]+draws[1]


def test_scenarios_do_not_alias_opening_or_stream_state():
    left,a=f.scenario_request(101);right,b=f.scenario_request(202)
    assert left.opening_balances!=right.opening_balances and a['stream']!=b['stream']


@pytest.mark.parametrize('scenario',[0,731,True,None])
def test_unregistered_stream_is_not_invented(scenario):
    with pytest.raises(ValueError,match='registered scenario'):f.scenario_request(scenario)


def test_union_clock_has_no_bar_at_obligation_and_preserves_source_identity():
    request,oracle=f.union_request()
    assert {r['close_at'] for r in oracle['calendars']['A']}=={10,30}
    assert {r['close_at'] for r in oracle['calendars']['B']}=={20,40}
    assert all(r['close_at']!=25 for rows in oracle['calendars'].values() for r in rows)
    assert [e.event_id for e in request.carry_bundle.events]==[101,201,102,202]
    assert request.operations[0].economic_at==request.operations[0].available_at==25
    assert request.order_bundle.decision_times==(22,28)
    assert all(e.available_at==e.economic_at+1 for e in request.carry_bundle.events)


def test_future_mutation_preserves_exact_prefix_and_changes_forward_prices():
    base,a=f.union_request();future,b=f.union_request(future_multiplier=2)
    prefix=lambda r:tuple(e for e in r.carry_bundle.events if e.available_at<=28)
    assert prefix(base)==prefix(future) and base.operations==future.operations
    assert base.order_bundle.decision_times==future.order_bundle.decision_times
    assert base.carry_bundle.events!=future.carry_bundle.events
    assert a['expected_nav']==1085 and b['expected_nav']==1175


@pytest.mark.parametrize('value',[0,3,None])
def test_future_mutation_requires_prospective_roster(value):
    with pytest.raises(ValueError,match='registered future'):f.union_request(future_multiplier=value)
