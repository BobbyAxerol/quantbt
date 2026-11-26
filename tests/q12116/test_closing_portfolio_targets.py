"""Closing-policy decisions use actual inventory; these do not run accounts."""
from dataclasses import replace
from types import SimpleNamespace as NS
import numpy as np
import pytest
from quantbt.backends.portfolio_target import reduces_inventory,resolve
from quantbt.backends.owned_protection import admits
from quantbt.backends.native_event import _ReactiveOrderState
from quantbt.core.orders import OrderCommand
from quantbt.core.schema import OrderType,OrderSide
from quantbt.core.owned_protection import OwnedProtectionV2
from quantbt.core.portfolio_conditional import PortfolioTargetV1

@pytest.mark.parametrize('current,desired,accepted',[
    (1.,0.,True),(1.,.5,True),(1.,1.,True),(1.,1.5,False),(1.,-1.,False),
    (-1.,0.,True),(-1.,-.5,True),(-1.,-1.,True),(-1.,-1.5,False),(-1.,1.,False),
    (0.,0.,True),(0.,1.,False),(1e-200,5e-201,True)])
def test_closing_target_only_decreases_actual_same_sign_inventory(current,desired,accepted):
    assert reduces_inventory(desired,current) is accepted

@pytest.mark.parametrize('basis,value',[('units',.5),('notional',50.),('weight',.05)])
def test_closing_target_admission_and_pending_capacity_cannot_reincrease(basis,value):
    policy=OwnedProtectionV2(.03,.05,True,True)
    c=OrderCommand(timestamp=0,symbol='A',side=OrderSide.BUY,order_type=OrderType.LIMIT,
        qty=1.,price=1.,order_id='target',strategy_id='a',group_id='new',owned_protection=policy,
        portfolio_target=PortfolioTargetV1(value,basis,.05))
    quantity=[1.];events=[]
    owner=NS(symbol_to_col={'A':0},strategy_inventory=NS(quantity=lambda *_:quantity[0]),
        _chronology_prices=np.array([100.]),contract_sizes=np.ones(1),equity=1000.,
        constraints=NS(qty_step=np.zeros(1)),_chronology_source_commands=[],_active_snapshot_dirty=False,
        _event=lambda *a:None,owned_protection_groups={('A','a'):NS(policy=policy,closing=True)},
        _cancel_state=lambda *a:events.append(a))
    assert admits(owner,c)
    assert not admits(owner,replace(c,portfolio_target=PortfolioTargetV1(-value,basis,.05)))
    state=_ReactiveOrderState(c,0,0,active=True,working_qty=1.)
    assert resolve(owner,0,state) and state.target_reducing and state.working_qty==.5
    quantity[0]=.25
    assert not resolve(owner,0,state) and events[-1][2]=='closing_target_increase'
