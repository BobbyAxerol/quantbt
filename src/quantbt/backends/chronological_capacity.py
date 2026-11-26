"""One predeclared per-bar capacity ledger, independent of output retention."""
import math
from ..core.constraints import quantize_signed_quantity
from ..core.schema import OrderType


def configured(owner):
    return owner.chronology is not None and owner.chronology.fill_capacity is not None


def begin(owner,bar):
    if configured(owner) and owner._capacity_bar!=bar:
        owner._capacity_bar=bar;owner._capacity_used.fill(0.)


def available(owner,symbol):
    if not configured(owner):return math.inf
    cap=owner.chronology.fill_capacity.quantities[owner._capacity_bar][symbol]
    remaining=max(0.,cap-float(owner._capacity_used[symbol]))
    return abs(quantize_signed_quantity(remaining,1.,1.,float(owner.constraints.qty_step[symbol]),0.,0.))


def can_cross(owner,state):
    # Stop arming remains causal even while executable capacity is zero.
    if state.command.order_type in (OrderType.STOP_MARKET,OrderType.STOP_LIMIT) and not state.trigger_armed:return True
    return available(owner,state.symbol_col)>0.


def quantity(owner,state,requested):
    if not configured(owner):return requested
    return min(requested,available(owner,state.symbol_col))


def commit(owner,state,quantity):
    if configured(owner):
        owner._capacity_used[state.symbol_col]+=quantity
        owner._capacity_total[state.symbol_col]+=quantity
        cap=owner.chronology.fill_capacity.quantities[owner._capacity_bar][state.symbol_col]
        if owner._capacity_used[state.symbol_col]>cap+1e-12:raise ValueError('committed quantity exceeded declared capacity')


def update_state(owner,state,quantity,price,fee):
    if not configured(owner):
        state.status=1;state.executed_qty=quantity;state.executed_price=price;state.executed_fee=fee
        return
    old=state.executed_qty;total=old+quantity
    state.executed_price=(state.executed_price*old+price*quantity)/total
    state.executed_qty=total;state.executed_fee+=fee
    state.working_qty=max(0.,state.working_qty-quantity)
    remaining=(owner.current_pos[state.symbol_col] if state.command.strategy_id is None else
               owner.strategy_inventory.quantity(state.command.strategy_id,state.symbol_col))
    if state.command.reduce_only and remaining==0.:
        state.cancelled_qty+=state.working_qty;state.working_qty=0.
    state.status=0 if state.working_qty>1e-12 else 1
