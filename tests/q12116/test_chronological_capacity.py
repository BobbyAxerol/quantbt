"""Quantity-state and trigger witnesses without account execution."""
from types import SimpleNamespace as NS
from dataclasses import replace
import numpy as np
import pytest
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.orders import OrderCommand
from quantbt.core.schema import OrderSide,OrderType
from quantbt.backends.native_event import _ReactiveOrderState
from quantbt.backends.chronological_capacity import begin,available,quantity,commit,update_state,can_cross


def owner(capacity=((0.,),(1.,),(2.,)),step=0.):
    return NS(chronology=ChronologicalOHLCV1((0,1,2),'OHLC',fill_capacity=CandleFillCapacityV1(capacity)),
        _capacity_bar=-1,_capacity_used=np.zeros(1),_capacity_total=np.zeros(1),
        constraints=NS(qty_step=np.array([step])),current_pos=np.array([0.]))


def state(kind=OrderType.MARKET,**kwargs):
    c=OrderCommand(timestamp=0,symbol='A',side=OrderSide.BUY,order_type=kind,qty=2.,
        price=100. if kind in (OrderType.LIMIT,OrderType.STOP_LIMIT) else None,
        trigger_price=101. if kind in (OrderType.STOP_MARKET,OrderType.STOP_LIMIT) else None,**kwargs)
    return _ReactiveOrderState(c,0,0,active=True,working_qty=2.)


def test_shared_capacity_resets_per_bar_and_commits_only_actual_quantity():
    o=owner();s=state();begin(o,1)
    assert quantity(o,s,2.)==1. and available(o,0)==1.
    assert quantity(o,s,2.)==1.
    commit(o,s,.5);assert available(o,0)==.5
    commit(o,s,.5);assert available(o,0)==0.
    begin(o,1);assert available(o,0)==0.
    begin(o,2);assert available(o,0)==2. and o._capacity_total[0]==1.


@pytest.mark.parametrize('kind',[OrderType.STOP_MARKET,OrderType.STOP_LIMIT])
def test_zero_capacity_still_visits_an_unarmed_stop_trigger(kind):
    o=owner();begin(o,0);s=state(kind)
    assert can_cross(o,s)
    s.trigger_armed=True
    assert not can_cross(o,s)
    assert not can_cross(o,state(OrderType.LIMIT))


def test_lot_steps_do_not_round_capacity_up_or_create_a_zero_progress_match():
    o=owner(((0.,),(.75,),(1.,)),step=.5);begin(o,1);s=state()
    assert available(o,0)==.5
    commit(o,s,.5);assert available(o,0)==0. and not can_cross(o,s)


def test_partial_leaves_and_cumulative_actual_price_and_fee():
    o=owner();begin(o,1);s=state();o.current_pos[0]=1.
    update_state(o,s,1.,100.,.1)
    assert s.status==0 and s.working_qty==1. and s.executed_qty==1.
    begin(o,2);o.current_pos[0]=2.
    update_state(o,s,1.,98.,.098)
    assert s.status==1 and s.working_qty==0. and s.executed_qty==2.
    assert s.executed_price==99. and s.executed_fee==pytest.approx(.198)


def test_reduce_to_flat_records_cancelled_excess_without_inventing_fills():
    o=owner();begin(o,1);s=state(reduce_only=True);o.current_pos[0]=0.
    update_state(o,s,1.,103.,0.)
    assert s.executed_qty==1. and s.cancelled_qty==1. and s.status==1 and s.working_qty==0.


def test_full_quantity_default_keeps_legacy_terminal_projection():
    o=owner();o.chronology=replace(o.chronology,fill_capacity=None);s=state()
    update_state(o,s,1.,103.,.1)
    assert s.executed_qty==1. and s.working_qty==2. and s.status==1
def test_cancelled_partial_leaves_are_recorded_once_and_not_left_active():
    from types import SimpleNamespace as NS
    from quantbt.backends.native_event import _NativeEventReactiveSession,_ReactiveOrderState
    from quantbt.core.orders import OrderCommand
    from quantbt.core.schema import OrderSide,OrderType
    c=OrderCommand(timestamp='2026-01-01T00:00:00Z',symbol='A',side=OrderSide.BUY,
        order_type=OrderType.MARKET,qty=2.,order_id='partial')
    state=_ReactiveOrderState(c,0,0,active=True,working_qty=1.,executed_qty=1.)
    owner=NS(chronology=NS(fill_capacity=object()),canceled_count=0,canceled_bar=None,
        _event=lambda *a,**k:None,_terminalize_state=lambda s:None)
    _NativeEventReactiveSession._cancel_state(owner,1,state,'cancel',2,c)
    assert state.cancelled_qty==1. and state.working_qty==0. and state.executed_qty==1.
    assert not state.active and state.status==2 and owner.canceled_count==1
