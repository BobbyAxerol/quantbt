"""Atomic group retirement on the existing Python owner's actual fills."""
from ..core.event import ORDER_STATUS_CANCELED

REJECT_CLOSED_ORDER_GROUP = 9


def _group_key(command):
    return ((command.symbol,command.group_id) if command.strategy_id is None
            else (command.symbol,command.strategy_id,command.group_id))


def group_is_closed(owner, command):
    return _group_key(command) in owner.closed_order_groups


def close_group_after_fill(owner, bar, state):
    command=state.command
    quantity=(owner.current_pos[state.symbol_col] if command.strategy_id is None else
              owner.strategy_inventory.quantity(command.strategy_id,state.symbol_col))
    if not command.close_group_on_flat_fill or quantity!=0.0:
        return
    # Per account and independent of retention/OCO. Later placements in this
    # completed cycle refuse, including commands not submitted at exit time.
    key=_group_key(command)
    owner.closed_order_groups.add(key)
    for sibling in tuple(owner.pending):
        if (_group_key(sibling.command)==key
                and owner._is_pending(sibling)):
            owner._cancel_state(bar,sibling,'cancel',ORDER_STATUS_CANCELED,command)
    lease=getattr(owner,'actual_fill_groups',{}).get(command.symbol)
    if lease is not None and lease.group_id==command.group_id:
        del owner.actual_fill_groups[command.symbol]
