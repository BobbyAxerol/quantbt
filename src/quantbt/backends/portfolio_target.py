"""Targets reuse the actual account, lot book, margin and fill ledger."""
from dataclasses import replace
import math
from ..core.schema import OrderSide,OrderType
from ..core.event import ORDER_STATUS_CANCELED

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
        desired=float(target.value)
        if target.basis=='weight':desired*=owner.equity
        if target.basis!='units':desired/=price*mult
        step=float(owner.constraints.qty_step[col])
        if step:desired=math.copysign(math.floor(abs(desired)/step+1e-12)*step,desired)
        if not math.isfinite(desired):raise ValueError('target sizing overflow')
        state.target_units=desired
    delta=desired-current
    if abs(delta)<=1e-12:
        owner._cancel_state(bar,state,'target_satisfied',ORDER_STATUS_CANCELED,c)
        return False
    side=OrderSide.BUY if delta>0 else OrderSide.SELL
    actual=replace(c,side=side,qty=abs(delta),metadata={**c.metadata,
        'portfolio_target_resolution':dict(desired_units=desired,actual_owner_units=current,
            valuation_price=price,account_equity=owner.equity,contract_size=mult)})
    sources={id(a):b for a,b in owner._chronology_source_commands};root=c
    while id(root) in sources:root=sources[id(root)]
    owner._chronology_source_commands.append((actual,root));state.command=actual;state.working_qty=abs(delta)
    if first and actual.order_type is OrderType.LIMIT:
        offset=float(target.limit_offset_pct)
        state.working_price=price*(1-offset if side.sign>0 else 1+offset)
    owner._active_snapshot_dirty=True
    owner._event(bar,actual,'portfolio_target_resolved',state.status)
    return True
