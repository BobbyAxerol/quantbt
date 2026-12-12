"""Actual-fill protection on the existing Python V4 account, with no cash ledger."""
from ..core.price_offset import offset_price
from dataclasses import dataclass

from ..core.orders import OrderAction
from ..core.schema import OrderType

REJECT_ADAPTIVE_GROUP_CONFLICT = 10


@dataclass
class _ExclusiveGroup:
    group_id: str
    policy: object
    sign: int
    quantity: float = 0.0
    basis: float = 0.0


def _release_inactive(owner):
    for symbol,lease in tuple(owner.actual_fill_groups.items()):
        if lease.quantity==0 and not any(owner._is_pending(s) and s.command.symbol==symbol
                and s.command.group_id==lease.group_id for s in owner.pending):
            del owner.actual_fill_groups[symbol]


def admits_place(owner,command,*,commit=False,retiring=None):
    """Read/validate before mutation; commit a lease only after parent admission."""
    if retiring is None:
        _release_inactive(owner)
    if command.oco_group_id and any(s is not retiring and owner._is_pending(s) and
            s.command.oco_group_id==command.oco_group_id and
            (s.command.symbol,s.command.group_id)!=(command.symbol,command.group_id) and
            (s.command.actual_fill_group is not None or command.actual_fill_group is not None)
            for s in owner.pending):
        return False
    lease=owner.actual_fill_groups.get(command.symbol)
    if retiring is not None and lease is not None and lease.quantity == 0 and not any(
        s is not retiring and owner._is_pending(s) and s.command.symbol == command.symbol
        and s.command.group_id == lease.group_id for s in owner.pending
    ):
        lease = None
    policy=command.actual_fill_group
    if lease is not None:
        return (command.group_id==lease.group_id and policy==lease.policy
                and command.side.sign==(-lease.sign if command.reduce_only else lease.sign))
    if policy is None:
        return True
    column=owner.symbol_to_col[command.symbol]
    if (command.reduce_only or owner.current_pos[column]!=0 or any(s is not retiring and owner._is_pending(s)
            and s.command.symbol==command.symbol for s in owner.pending)):
        return False
    if commit:
        owner.actual_fill_groups[command.symbol]=_ExclusiveGroup(command.group_id,policy,command.side.sign)
    return True


def blocks_mutation(owner,command):
    """External lifecycle edits cannot remove or desynchronise adaptive protection."""
    if not getattr(owner,'actual_fill_groups',None) or command.action is OrderAction.PLACE:
        return False
    _release_inactive(owner)
    if command.action is OrderAction.CANCEL_ALL:
        # Exact cancel selectors are deliberately not reinterpreted here.
        return bool(owner.actual_fill_groups)
    if command.action is OrderAction.REPLACE and command.symbol in owner.symbol_to_col and not admits_place(owner,command):
        return True
    target=owner._lookup_pending(command.target_order_id)
    if target is not None and target.command.symbol in owner.actual_fill_groups:
        return True
    return command.symbol in owner.actual_fill_groups


def after_fill(owner,bar,state):
    command=state.command
    if command.actual_fill_group is None:
        return
    lease=owner.actual_fill_groups[command.symbol]
    quantity=state.executed_qty
    if command.reduce_only:
        lease.quantity-=quantity
        if owner.current_pos[state.symbol_col]==0:
            lease.quantity=0.0
            lease.basis=0.0
        return
    lease.basis=(lease.basis*lease.quantity+state.executed_price*quantity)/(lease.quantity+quantity)
    lease.quantity+=quantity
    for sibling in tuple(owner.pending):
        exit_command=sibling.command
        if (not owner._is_pending(sibling) or exit_command.symbol!=command.symbol
                or exit_command.group_id!=lease.group_id or not exit_command.reduce_only):
            continue
        sibling.working_qty=lease.quantity
        if exit_command.order_type is OrderType.LIMIT:
            sibling.working_price=offset_price(lease.basis, lease.sign * lease.policy.take_profit_pct, True)
        else:
            sibling.working_trigger=offset_price(lease.basis, -lease.sign * lease.policy.stop_loss_pct, True)
        owner._active_snapshot_dirty=True
        owner._event(bar,exit_command,'actual_fill_reprice',sibling.status)
