"""Atomic group retirement on the existing Python owner's actual fills."""
from ..core.event import ORDER_STATUS_CANCELED

REJECT_CLOSED_ORDER_GROUP = 9


def group_is_closed(owner, command):
    return (command.symbol,command.group_id) in owner.closed_order_groups


def close_group_after_fill(owner, bar, state):
    command=state.command
    if not command.close_group_on_flat_fill or owner.current_pos[state.symbol_col]!=0.0:
        return
    # Per account and independent of retention/OCO. Later placements in this
    # completed cycle refuse, including commands not submitted at exit time.
    key=(command.symbol,command.group_id)
    owner.closed_order_groups.add(key)
    for sibling in tuple(owner.pending):
        if ((sibling.command.symbol,sibling.command.group_id)==key
                and owner._is_pending(sibling)):
            owner._cancel_state(bar,sibling,'cancel',ORDER_STATUS_CANCELED,command)
    lease=getattr(owner,'actual_fill_groups',{}).get(command.symbol)
    if lease is not None and lease.group_id==command.group_id:
        del owner.actual_fill_groups[command.symbol]
