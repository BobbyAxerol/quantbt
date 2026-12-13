"""Targets reuse the actual account, lot book, margin and fill ledger."""
from ..core.price_offset import offset_price
from ..core.capacity_quantity import MAX_QUANTIZED_CAPACITY_COUNT
from dataclasses import replace
import math
from ..core.schema import OrderSide,OrderType
from ..core.event import ORDER_STATUS_CANCELED
from ..core.quantity_request import quantize_requested_quantity_v2

def desired_units(owner,command,column=None):
    """Size once at the actual eligible point, shared with admission policy."""
    col=owner.symbol_to_col[command.symbol] if column is None else column
    price=float(owner._chronology_prices[col]);mult=float(owner.contract_sizes[col])
    desired=float(command.portfolio_target.value)
    if command.portfolio_target.basis=='weight':desired*=owner.equity
    if command.portfolio_target.basis!='units':desired/=price*mult
    step=float(owner.constraints.qty_step[col])
    if not math.isfinite(desired):raise ValueError('target sizing overflow')
    return quantize_requested_quantity_v2(desired,price,mult,step)


def reduces_inventory(desired,current):
    return desired==0. or (current!=0. and (desired>0.)==(current>0.) and abs(desired)<=abs(current))


def supersede(owner,bar,command):
    if command.portfolio_target is None:return
    for state in tuple(owner.pending):
        c=state.command
        if (owner._is_pending(state) and not c.reduce_only and c.symbol==command.symbol
                and c.strategy_id==command.strategy_id):
            owner._cancel_state(bar,state,'cancel',ORDER_STATUS_CANCELED,command)

def resolve(owner,bar,state):
    c=state.command;target=c.portfolio_target
    if target is None:return True
    col=state.symbol_col;price=float(owner._chronology_prices[col]);mult=float(owner.contract_sizes[col])
    current=owner.strategy_inventory.quantity(c.strategy_id,col)
    desired=getattr(state,'target_units',None)
    first=desired is None
    if desired is None:
        desired=desired_units(owner,c,col)
        state.target_units=desired
    lease=getattr(owner,'owned_protection_groups',{}).get((c.symbol,c.strategy_id))
    if lease is not None and lease.closing:
        if not reduces_inventory(desired,current):
            owner._cancel_state(bar,state,'closing_target_increase',ORDER_STATUS_CANCELED,c)
            return False
        state.target_reducing=True
    # A signed owner target must clear opposing lots on the NET book
    # before acquiring its own. Flat and same-side targets stay owner-local.
    physical = float(owner.current_pos[col]) if hasattr(owner, "current_pos") else current
    origin = physical if physical < 0 < desired or desired < 0 < physical else current
    # Both amounts have already been quantized by the target and inventory
    # owners. Subtract lot counts, without rounding arbitrary order requests.
    step = float(owner.constraints.qty_step[col])
    if step > 0.:
        lots = round(desired / step) - round(origin / step)
        if abs(lots) > MAX_QUANTIZED_CAPACITY_COUNT:
            raise ValueError("target delta exceeds exact lot count")
        delta = lots * step
    else:
        delta = desired - origin
    if not math.isfinite(delta):
        raise ValueError("target delta overflow")
    if delta==0.:
        owner._cancel_state(bar,state,'target_satisfied',ORDER_STATUS_CANCELED,c)
        return False
    side=OrderSide.BUY if delta>0 else OrderSide.SELL
    # Account arithmetic can produce NumPy scalars. The public fill
    # identity accepts built-in binary64 values, just like the native route.
    actual=replace(c,side=side,qty=abs(delta),metadata={**c.metadata,
        'portfolio_target_resolution':dict(desired_units=desired,actual_owner_units=float(current),
            valuation_price=price,account_equity=float(owner.equity),contract_size=mult)})
    sources={id(a):b for a,b in owner._chronology_source_commands};root=c
    while id(root) in sources:root=sources[id(root)]
    owner._chronology_source_commands.append((actual,root));state.command=actual;state.working_qty=abs(delta)
    if first and actual.order_type is OrderType.LIMIT:
        offset=float(target.limit_offset_pct)
        state.working_price=offset_price(price, -side.sign * offset, True)
        if not math.isfinite(state.working_price) or state.working_price<=0.:
            raise ValueError('target limit price arithmetic overflow or underflow')
    owner._active_snapshot_dirty=True
    owner._event(bar,actual,'portfolio_target_resolved',state.status)
    return True
