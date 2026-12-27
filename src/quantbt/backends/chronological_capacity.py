"""One predeclared per-bar capacity ledger, independent of output retention."""
import math
from ..core.capacity_quantity import capacity_quantity_floor, capacity_tolerance
from ..core.schema import OrderType
from ..core.quantity_lattice import normalize_lot_quantity
from ..core.entry_basis import updated_entry_basis


def configured(owner):
    return owner.chronology is not None and owner.chronology.fill_capacity is not None


def begin(owner,bar):
    if configured(owner) and owner._capacity_bar!=bar:
        owner._capacity_bar=bar;owner._capacity_used.fill(0.)


def available(owner,symbol):
    if not configured(owner):return math.inf
    cap=owner.chronology.fill_capacity.quantities[owner._capacity_bar][symbol]
    used = float(owner._capacity_used[symbol])
    step = float(owner.constraints.qty_step[symbol])
    if step == 0.:
        return max(0., cap - used)
    # Subtract whole lots, not a cancellation-prone difference of quantities.
    budget = capacity_quantity_floor(cap, step)
    return max(0, round(budget / step) - round(used / step)) * step


def can_cross(owner,state):
    # Stop arming remains causal even while executable capacity is zero.
    if state.command.order_type in (OrderType.STOP_MARKET,OrderType.STOP_LIMIT) and not state.trigger_armed:return True
    return available(owner,state.symbol_col)>0.


def quantity(owner,state,requested):
    if not configured(owner):return requested
    return min(requested,available(owner,state.symbol_col))


def _prospective_consumption(owner,state,quantity):
    if not math.isfinite(quantity) or quantity <= 0.:
        raise ValueError('actual finite positive capacity consumption required')
    symbol=state.symbol_col
    step=float(owner.constraints.qty_step[symbol])
    used=float(owner._capacity_used[symbol])+quantity
    total=float(owner._capacity_total[symbol])+quantity
    if step>0.:
        used=normalize_lot_quantity(used,step)
        total=normalize_lot_quantity(total,step)
    cap=owner.chronology.fill_capacity.quantities[owner._capacity_bar][symbol]
    if not math.isfinite(used) or not math.isfinite(total) or used>cap+capacity_tolerance(max(used,cap),step):
        raise ValueError('committed quantity exceeded declared capacity')
    return used,total


def validate_commit(owner,state,quantity):
    if configured(owner):_prospective_consumption(owner,state,quantity)


def commit(owner,state,quantity):
    if configured(owner):
        used,total=_prospective_consumption(owner,state,quantity)
        owner._capacity_used[state.symbol_col]=used
        owner._capacity_total[state.symbol_col]=total


def update_state(owner,state,quantity,price,fee):
    if not configured(owner):
        state.status=1;state.executed_qty=quantity;state.executed_price=price;state.executed_fee=fee
        return
    old=state.executed_qty;total=old+quantity
    step=float(owner.constraints.qty_step[state.symbol_col])
    if step>0.:total=normalize_lot_quantity(total,step)
    state.executed_price=updated_entry_basis(old,state.executed_price,quantity,price,total)
    state.executed_qty=total;state.executed_fee+=fee
    state.working_qty=max(0.,state.working_qty-quantity)
    if step>0.:state.working_qty=normalize_lot_quantity(state.working_qty,step)
    remaining=(owner.current_pos[state.symbol_col] if state.command.strategy_id is None else
               owner.strategy_inventory.quantity(state.command.strategy_id,state.symbol_col))
    if (state.command.reduce_only or getattr(state,'target_reducing',False)) and remaining==0.:
        state.cancelled_qty+=state.working_qty;state.working_qty=0.
    state.status=0 if state.working_qty>0. else 1
