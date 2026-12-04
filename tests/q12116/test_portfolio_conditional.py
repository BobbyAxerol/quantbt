"""Nonfinancial target-frontier and causal lowering controls."""
from dataclasses import replace
from types import SimpleNamespace as NS
import numpy as np
import pandas as pd
import pytest
from quantbt.core.portfolio_conditional import PortfolioTargetV1,PortfolioConditionalV1
from quantbt.core.owned_protection import OwnedProtectionV2,expand_owned_brackets
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.api.portfolio_conditional import lower_targets
from quantbt.backends.portfolio_target import resolve
from quantbt.backends.native_event import _ReactiveOrderState

def setup(basis='units',offset=None):
    idx=pd.date_range('2026-01-01',periods=4,freq='1h',tz='UTC').as_unit('ns')
    clock=ChronologicalOHLCV1(tuple(int(v)-3600_000_000_000 for v in idx.asi8),'OHLC')
    spec=PortfolioConditionalV1(clock,OwnedProtectionV2(.03,.05,True,True),basis=basis,limit_offset_pct=offset)
    return idx,spec

@pytest.mark.parametrize('basis,value,qty',[('units',2.,2.),('notional',200.,2.),('weight',.2,2.)])
def test_target_sizing_uses_actual_frontier_equity_and_price(basis,value,qty):
    idx,spec=setup(basis);commands=lower_targets(spec,pd.DataFrame({'A':[value]*4},index=idx),idx,['A'])
    assert len(commands)==1 and commands[0].timestamp==idx[1]
    state=_ReactiveOrderState(commands[0],0,0,active=True,working_qty=1.)
    owner=NS(_chronology_prices=np.array([100.]),contract_sizes=np.ones(1),equity=1000.,
        strategy_inventory=NS(quantity=lambda *_:0.),constraints=NS(qty_step=np.zeros(1)),
        _chronology_source_commands=[],_event=lambda *a:None,_active_snapshot_dirty=False)
    assert resolve(owner,1,state) and state.working_qty==qty
    owner.equity=2000.;owner._chronology_prices[0]=200.
    owner.strategy_inventory.quantity=lambda *_:1.
    assert resolve(owner,2,state) and state.working_qty==qty-1.,'residual frozen in units after actual admission'

def test_limit_reference_is_fixed_at_first_eligible_point():
    idx,spec=setup(offset=.01);c=lower_targets(spec,pd.DataFrame({'A':[2.]*4},index=idx),idx,['A'])[0]
    state=_ReactiveOrderState(c,0,0,active=True,working_qty=1.)
    owner=NS(_chronology_prices=np.array([100.]),contract_sizes=np.ones(1),equity=1000.,
        strategy_inventory=NS(quantity=lambda *_:0.),constraints=NS(qty_step=np.zeros(1)),
        _chronology_source_commands=[],_event=lambda *a:None,_active_snapshot_dirty=False)
    resolve(owner,1,state);assert state.working_price==99.
    owner._chronology_prices[0]=98.;resolve(owner,1,state);assert state.working_price==99.
    assert all(x.metadata['portfolio_target_derived_placeholder'] for x in expand_owned_brackets((c,))[1:])

def test_future_targets_and_last_observation_do_not_retime_previous_orders():
    idx,spec=setup();base=pd.DataFrame({'A':[1.,1.,1.,1.]},index=idx)
    mutated=base.copy();mutated.iloc[-1]=999.
    assert lower_targets(spec,base,idx,['A'])==lower_targets(spec,mutated,idx,['A'])
    every=replace(spec,reentry='every_bar');assert len(lower_targets(every,base,idx,['A']))==3

@pytest.mark.parametrize('value',[True,float('inf'),float('nan')])
def test_nonphysical_target_is_rejected(value):
    with pytest.raises(ValueError):PortfolioTargetV1(value)

def test_typed_target_changes_tape_identity_and_cannot_be_erased():
    from quantbt.core.order_compiler import compile_order_commands
    idx,spec=setup();c=lower_targets(spec,pd.DataFrame({'A':[1.]*4},index=idx),idx,['A'])[0]
    other=replace(c,portfolio_target=PortfolioTargetV1(2.))
    assert compile_order_commands(idx,[c],{'A':0}).tape_fingerprint!=compile_order_commands(idx,[other],{'A':0}).tape_fingerprint
    with pytest.raises(ValueError):c.to_intent()

def test_shared_capability_surface_distinguishes_explicit_conditional_contract():
    from quantbt.core.portfolio import portfolio_capability_matrix
    matrix=portfolio_capability_matrix()
    assert not matrix['conditional_order_matcher'].any(),'existing close-target rows retain their contract'
    capability=matrix.attrs['conditional_execution_v1']
    assert capability['basis']==('units','notional','weight') and capability['native_backend']=='python'
    assert not capability['default_enabled'] and capability['native_transport']
    assert capability['native_backends']==('python','rust')
    assert capability['profiles']=={'ChronologicalOHLCV1':'next_open','CloseIngressOHLCV1':'next_close_after_funding'}
    assert capability['native_requirements']['rust']==('native_event_owned_execution_v1','exact_owned_and_clock_descriptors')
