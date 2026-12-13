"""Protection lifecycle on the existing chronological owner and inventory book."""
from ..core.price_offset import offset_price
from dataclasses import dataclass,field,replace
import math
from ..core.orders import OrderAction
from ..core.schema import OrderSide,OrderType,TimeInForce
from ..core.event import ORDER_STATUS_CANCELED,ORDER_STATUS_FILLED

REJECT_OWNED_PROTECTION=12


@dataclass
class _OwnedCycle:
    policy: object
    sign: int
    groups: set=field(default_factory=set)
    entered: bool=False
    closing: bool=False


def key(command):return command.symbol,command.strategy_id


def _groups(owner):return getattr(owner,'owned_protection_groups',{})


def admits(owner,command,*,commit=False):
    policy=command.owned_protection
    if policy is None:return True
    groups=_groups(owner);lease=groups.get(key(command));col=owner.symbol_to_col[command.symbol]
    qty=owner.strategy_inventory.quantity(command.strategy_id,col)
    if lease is not None:
        if lease.policy!=policy:return False
        if lease.closing and not command.reduce_only:
            if command.portfolio_target is None:return False
            from .portfolio_target import desired_units,reduces_inventory
            if not reduces_inventory(desired_units(owner,command),qty):return False
        if command.reduce_only:
            facts=owner.parent_outcomes.lookup(command.parent_order_id)
            if facts is None or (facts.terminal and not facts.ever_filled):return False
        if not command.reduce_only and qty*command.side.sign<0 and not policy.allow_reversal:return False
    else:
        if command.reduce_only or (qty and not policy.adopt_inventory):return False
        if qty*command.side.sign<0 and not policy.allow_reversal:return False
        if commit:
            lease=_OwnedCycle(policy,1 if qty>0 else -1 if qty<0 else command.side.sign,entered=bool(qty))
            owner.owned_protection_groups[key(command)]=lease
    if commit and lease is not None:lease.groups.add(command.group_id)
    return True


def managed(state):
    return state.command.owned_protection is not None and state.command.reduce_only


def entries_stop(owner,bar,state):
    lease=_groups(owner).get(key(state.command))
    if lease is None:return
    lease.closing=True
    for other in tuple(owner.pending):
        if key(other.command)==key(state.command) and owner._is_pending(other) and not other.command.reduce_only:
            owner._cancel_state(bar,other,'cancel',ORDER_STATUS_CANCELED,state.command)


def after_fill(owner,bar,state):
    if managed(state):
        lease=_groups(owner).get(key(state.command))
        if lease is not None and (state.command.order_type is OrderType.STOP_MARKET
                                 or not lease.policy.refill_after_partial_tp):
            entries_stop(owner,bar,state)
    synchronize(owner,bar,filled=state)


def ready_to_fill(owner,state):
    return entry_can_fill(owner, state.command, target_reducing=getattr(state, 'target_reducing', False))


def entry_can_fill(owner, c, *, target_reducing=False):
    if c.owned_protection is None or c.reduce_only or target_reducing:return True
    kinds=set()
    for child in owner.pending:
        if not owner._is_pending(child) or not managed(child) or key(child.command)!=key(c):continue
        facts=owner.parent_outcomes.lookup(child.command.parent_order_id)
        if (child.command.parent_order_id==c.order_id or (facts is not None and facts.ever_filled)
                or c.owned_protection.adopt_inventory):kinds.add(child.command.order_type)
    return kinds=={OrderType.LIMIT,OrderType.STOP_MARKET}


def preserve_on_cancel_all(owner,state):
    return (managed(state) and key(state.command) in _groups(owner)
            and owner.strategy_inventory.quantity(state.command.strategy_id,state.symbol_col)!=0)


def blocks_mutation(owner,command):
    if not _groups(owner) or command.action in (OrderAction.PLACE,OrderAction.CANCEL_ALL):return False
    target=owner._lookup_pending(command.target_order_id)
    return target is not None and managed(target)


def _stop_armed(owner, identity):
    return any(
        order.trigger_armed and managed(order) and owner._is_pending(order)
        and key(order.command) == identity
        and order.command.order_type is OrderType.STOP_MARKET
        for order in owner.pending
    )


def amend_policy(owner,bar,command):
    if command.action is not OrderAction.AMEND or command.owned_protection is None:return False
    target=owner._lookup_pending(command.target_order_id);lease=_groups(owner).get(key(command))
    if (target is None or not managed(target) or lease is None
            or key(target.command)!=key(command) or command.group_id not in lease.groups):
        owner._event(bar,command,'reject',3,reject_code=REJECT_OWNED_PROTECTION)
        return True
    # A policy edit targets the entire book, even when it names the TP.
    # An armed stop already owns a market exit waiting for capacity.
    if command.owned_protection.stop_loss_pct is None and _stop_armed(owner, key(command)):
        owner._event(bar, command, "reject", 3, reject_code=REJECT_OWNED_PROTECTION)
        return True
    lease.policy=command.owned_protection
    synchronize(owner,bar)
    owner._event(bar,command,'owned_protection_policy_amend',ORDER_STATUS_FILLED,
                 target_order_id=command.target_order_id)
    return True


def _continuing_reversal(owner, identity, lease, filled):
    """Only the fill that closed this book can carry its own new group."""
    if filled is None or not lease.policy.allow_reversal or lease.closing:
        return None
    c = filled.command
    if (key(c) != identity or c.owned_protection is None or c.reduce_only
            or c.tif not in (TimeInForce.GTC, TimeInForce.GTD)
            or not owner._is_pending(filled) or filled.working_qty <= 0
            or c.side.sign == lease.sign or len(lease.groups) < 2):
        return None
    children = [s.command for s in owner.pending if owner._is_pending(s)
                and managed(s) and key(s.command) == identity and s.command.group_id == c.group_id]
    if len(children) != 2 or any(child.parent_order_id != c.order_id for child in children):
        return None
    return c


def synchronize(owner,bar,*,filled=None):
    """Actual inventory is the only quantity/basis authority, never a ladder."""
    groups=_groups(owner)
    if not groups:return
    # A rejected/cancelled unfilled parent cannot leave a dormant child that
    # later appears to be a new entry. Propagate actual terminal facts.
    changed=True
    while changed:
        changed=False
        for state in tuple(owner.pending):
            if not owner._is_pending(state) or state.command.owned_protection is None or not state.waiting_parent:continue
            facts=owner.parent_outcomes.lookup(state.command.parent_order_id)
            if facts is not None and facts.terminal and not facts.ever_filled:
                owner._cancel_state(bar,state,'cancel',ORDER_STATUS_CANCELED,state.command);changed=True
    for identity,lease in tuple(groups.items()):
        symbol,strategy=identity;column=owner.symbol_to_col[symbol]
        quantity=owner.strategy_inventory.quantity(strategy,column)
        if quantity==0:
            if lease.entered:
                new = _continuing_reversal(owner, identity, lease, filled)
                for state in tuple(owner.pending):
                    c = state.command
                    if key(c) != identity or not owner._is_pending(state):
                        continue
                    if new is not None:
                        if state is filled:
                            continue
                        if managed(state) and c.parent_order_id == new.order_id:
                            # No inventory to protect until the next execution.
                            state.active = False
                            state.policy_disabled = True
                            owner._active_snapshot_dirty = True
                            continue
                    if c.group_id is not None:
                        lease.groups.add(c.group_id)
                    owner._cancel_state(bar,state,'cancel',ORDER_STATUS_CANCELED,c)
                if new is not None:
                    lease.groups.discard(new.group_id)
                owner.closed_order_groups.update((symbol,strategy,group) for group in lease.groups)
                if new is None:
                    del groups[identity]
                else:
                    lease.groups = {new.group_id}
                    lease.entered = False
                    lease.sign = new.side.sign
            else:
                for state in tuple(owner.pending):
                    if (key(state.command) == identity and managed(state)
                            and (state.policy_disabled or state.waiting_parent)
                            and owner._is_pending(state) and owner._lookup_pending(state.command.parent_order_id) is None):
                        owner._cancel_state(bar,state,'cancel',ORDER_STATUS_CANCELED,state.command)
                if not any(key(s.command)==identity and owner._is_pending(s) and not s.command.reduce_only for s in owner.pending):
                    del groups[identity]
            continue
        sign=1 if quantity>0 else -1;lease.entered=True
        if sign!=lease.sign:
            for state in tuple(owner.pending):
                c=state.command
                if (key(c)==identity and owner._is_pending(state) and c.owned_protection is not None
                        and not c.reduce_only and c.side.sign!=sign):
                    owner._cancel_state(bar,state,'cancel',ORDER_STATUS_CANCELED,c)
        lease.sign=sign
        lot=owner.strategy_inventory.lots[(strategy,column)];basis=lot.basis
        # Keep the TP addressable for policy edits, but the market stop
        # already owns the remainder even if no lot has executed yet.
        stop_armed = _stop_armed(owner, identity)
        for state in tuple(owner.pending):
            c=state.command
            if not owner._is_pending(state) or key(c)!=identity or not managed(state):continue
            facts=owner.parent_outcomes.lookup(c.parent_order_id)
            eligible=bool((facts is not None and facts.ever_filled) or lease.policy.adopt_inventory)
            if c.order_type is OrderType.LIMIT:
                pct = None if stop_armed else lease.policy.take_profit_pct
            else:
                pct = lease.policy.stop_loss_pct
            old=(state.working_qty,state.working_price,state.working_trigger,state.active,state.waiting_parent,state.policy_disabled,c.side)
            state.working_qty=abs(quantity)
            state.waiting_parent=not eligible
            state.policy_disabled=eligible and pct is None
            state.active=eligible and pct is not None
            if pct is not None:
                price = offset_price(basis, sign * pct if c.order_type is OrderType.LIMIT else -sign * pct, True)
                if not math.isfinite(price) or price<=0:raise ValueError('owned protection price arithmetic overflow')
                if c.order_type is OrderType.LIMIT:state.working_price=price
                else:state.working_trigger=price
            exit_side=OrderSide.SELL if sign>0 else OrderSide.BUY
            if c.side is not exit_side:
                actual=replace(c,side=exit_side);state.command=actual
                sources={id(a):b for a,b in owner._chronology_source_commands};root=c
                while id(root) in sources:root=sources[id(root)]
                owner._chronology_source_commands.append((actual,root))
            now=(state.working_qty,state.working_price,state.working_trigger,state.active,state.waiting_parent,state.policy_disabled,state.command.side)
            if old!=now:
                owner._active_snapshot_dirty=True
                owner._event(bar,state.command,'owned_protection_reprice',state.status)
