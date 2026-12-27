"""Owned lifecycle commands around the actual synchronous Nautilus owner.

No price matching, cash, margin or equity ledger lives in this controller.
"""
from dataclasses import dataclass,field,replace
from decimal import Decimal
from fractions import Fraction
import math
from ...core.orders import OrderCommand,OrderAction,OrderActivationPolicy
from ...core.schema import OrderSide,OrderType,TimeInForce
from ...core.owned_protection import protection_ids
from ...core.parent_outcomes import ParentOutcomeStore
from .price_grid import native_grid_price

def number(value):return float(value.as_double() if hasattr(value,'as_double') else value)
def identity(c):return c.symbol,c.strategy_id

@dataclass
class _State:
    command: OrderCommand
    aliases: tuple
    facts: object
    role: str | None = None
    order: object = None
    native_id: str | None = None
    status: str = 'CREATED'
    stop_latched: bool = False
    stop_latch_acknowledged: bool = False
    stop_market_pending: bool = False
    market_child: object = None
    market_last_vertex: tuple | None = None
    market_children: list = field(default_factory=list)

@dataclass
class _Cycle:
    policy: object
    first: OrderCommand
    groups: set=field(default_factory=set)
    entered: bool=False
    closing: bool=False
    sign: int=0

class NautilusOwnedCycles:
    def __init__(self,strategy,nt,instruments,symbol_ids,inventory,*,limit=16384,stop_price_ceiling=None,
                 price_grid_policy="strict"):
        self.strategy=strategy;self.nt=nt;self.instruments=instruments;self.symbol_ids=symbol_ids
        self.columns={s:i for i,s in enumerate(instruments)};self.inventory=inventory;self.limit=limit
        self.parents=ParentOutcomeStore();self.aliases={};self.native_states={};self.states=[]
        self.cycles={};self.protection={};self.closed_groups=set();self.revisions={}
        self.events=[];self.cancel_requests={};self.cancel_acks=[];self.modify_acks=[]
        self.syncing=set();self.now_ns=0;self.bar=0
        self.fees_by_bar={}
        self.ending=False
        self.replacing=set()
        self.stop_price_ceiling=stop_price_ceiling
        self.price_grid_policy=price_grid_policy

    def event(self,c,kind,status,**detail):
        if len(self.events)>=self.limit:raise ValueError('native owned lifecycle event cap exceeded')
        self.events.append(dict(timestamp_ns=self.now_ns,bar=self.bar,order_id=c.order_id,
            strategy_id=c.strategy_id,symbol=c.symbol,group_id=c.group_id,kind=kind,status=status,**detail))

    @staticmethod
    def live(state):
        return (state.status=='WAITING_PARENT' or state.order is not None and not state.order.is_closed)

    def _reject(self, c, reason, **detail):
        self.event(c, 'command', 'REJECTED', reason=reason, **detail)

    def _bind_supplied_prices(self, command, symbol):
        changes, projections = {}, {}
        instrument = self.instruments[symbol]
        for name in ("price", "trigger_price"):
            value = getattr(command, name)
            if value is None:
                continue
            try:
                requested, native = native_grid_price(instrument, value)
            except (ArithmeticError, ValueError):
                self._reject(command, "ORDER_PRICE_INVALID_TICK", field=name, requested_price=str(value),
                             target_order_id=command.target_order_id)
                return None
            effective = native.as_decimal()
            if requested == effective:
                continue
            detail = {
                "requested_price": str(requested), "effective_price": str(effective),
                "tick_size": str(instrument.price_increment.as_decimal()),
            }
            if self.price_grid_policy == "strict":
                self._reject(command, "ORDER_PRICE_OFF_TICK", field=name, target_order_id=command.target_order_id,
                             **detail)
                return None
            changes[name] = float(effective)
            projections[name] = detail
        if changes:
            bound = replace(command, **changes)
            self.event(command, "price_projection", "MODELED", target_order_id=command.target_order_id,
                       prices=projections)
            return bound
        return command

    @staticmethod
    def _cancel_scope(c,s):
        return (s.strategy_id==c.strategy_id
            and not any(getattr(c,k) is not None and getattr(c,k)!=getattr(s,k)
                for k in ('symbol','side','order_type','parent_order_id','group_id','oco_group_id'))
            and (c.tag is None or c.tag==s.tag)
            and (c.tag_prefix is None or (s.tag or '').startswith(c.tag_prefix))
            and not any(k in c.metadata and c.metadata[k]!=s.metadata.get(k)
                for k in ('campaign_id','cycle_id','level_id')))

    def apply(self,c):
        key=identity(c);target=self.aliases.get(c.target_order_id)
        if target is not None and target.command.strategy_id!=c.strategy_id:
            self._reject(c,'FOREIGN_OWNER');return
        if c.action is OrderAction.PLACE:
            bound = self._bind_supplied_prices(c, c.symbol)
            if bound is not None:
                self._place(bound)
            return
        if c.action is OrderAction.CANCEL_ALL:
            if any(s.stop_market_pending and self._cancel_scope(c,s.command) for s in self.states):
                self._reject(c,'LATCHED_STOP_REQUIRES_OWNER_FLATTEN');return
            for state in tuple(self.states):
                s=state.command
                if not self.live(state) or not self._cancel_scope(c,s):continue
                if state.role and self.inventory.quantity(s.strategy_id,self.columns[s.symbol])!=0.:continue
                self.cancel(state,c)
            self.event(c,'command','ACCEPTED');return
        if target is None or not self.live(target):self._reject(c,'UNKNOWN_PENDING_ORDER');return
        if c.action is OrderAction.AMEND and c.owned_protection is not None:
            lease=self.cycles.get(key)
            if not target.role or lease is None or c.group_id not in lease.groups:
                self._reject(c,'OWNED_POLICY_TARGET');return
            stop=self.protection.get((key,'sl'))
            if stop is not None and getattr(stop,'stop_latched',False) and c.owned_protection.stop_loss_pct!=lease.policy.stop_loss_pct:
                self._reject(c,'TRIGGER_ALREADY_COMMITTED');return
            lease.policy=c.owned_protection;self.synchronize(key)
            self.event(c,'policy_amend','ACCEPTED');return
        if target.role:self._reject(c,'PROTECTION_MUTATION_REQUIRES_TYPED_POLICY');return
        if c.action is OrderAction.CANCEL:self.cancel(target,c);return
        if c.action is OrderAction.REPLACE:
            if target.native_id is not None and self.cancel_requests.get(target.native_id) == 'REQUESTED':
                self._reject(c, 'CANCEL_PENDING'); return
            bound = self._bind_supplied_prices(c, c.symbol)
            if bound is not None:
                aliases=tuple(dict.fromkeys((*target.aliases,bound.order_id)))
                self.replace_native(target,bound,aliases)
            return
        if c.action is OrderAction.AMEND:
            if target.native_id is not None and self.cancel_requests.get(target.native_id) == 'REQUESTED':
                self._reject(c, 'CANCEL_PENDING'); return
            if target.stop_latched and c.trigger_price is not None:
                self._reject(c,'TRIGGER_ALREADY_COMMITTED_USE_REPLACE_TO_REARM');return
            c = self._bind_supplied_prices(c, target.command.symbol)
            if c is None:
                return
            if target.order is None:
                changes={k:getattr(c,k) for k in ('qty','price','trigger_price') if getattr(c,k) is not None}
                target.command=replace(target.command,**changes);self.event(c,'amend_waiting','ACCEPTED');return
            instrument=self.instruments[target.command.symbol];kw={};leaves=number(target.order.leaves_qty)
            if c.qty is not None:
                leaves=c.qty
                if target.command.reduce_only:
                    owned=self.inventory.quantity(c.strategy_id,self.columns[target.command.symbol])
                    if target.command.tif is TimeInForce.FOK and leaves > max(0., -owned * target.command.side.sign):
                        self._reject(c, 'FOK_REQUIRES_FULL_REDUCE_ONLY_POSITION')
                        return
                    if owned*target.command.side.sign>=0.:
                        self.cancel(target,c);self._reject(c,'OWNER_HAS_NO_REDUCIBLE_INVENTORY');return
                    leaves=min(leaves,abs(owned))
                kw['quantity']=instrument.make_qty(Decimal(str(number(target.order.filled_qty)+leaves)))
            if c.price is not None:
                price=instrument.make_price(Decimal(str(c.price)))
                kw['price']=price
            if c.trigger_price is not None:kw['trigger_price']=instrument.make_price(Decimal(str(c.trigger_price)))
            reprice=any(number(value)!=number(getattr(target.order,name)) for name,value in kw.items() if name in ('price','trigger_price'))
            if reprice:
                changes={name:number(value) for name,value in kw.items() if name in ('price','trigger_price')}
                if target.command.order_type is OrderType.STOP_LIMIT and target.order.is_triggered:
                    if c.trigger_price is not None:
                        self._reject(c,'TRIGGER_ALREADY_COMMITTED_USE_REPLACE_TO_REARM');return
                    changes.update(order_type=OrderType.LIMIT,trigger_price=None,
                        metadata={**target.command.metadata,'native_preserved_trigger_order':target.native_id})
                updated=replace(target.command,qty=leaves,**changes)
                if self.replace_native(target, updated, target.aliases, adjust_for_cancel_fills=True):
                    self.event(c, 'reprice_cancel_replace', 'ACCEPTED')
                return
            self.strategy.modify_order(target.order,**kw);self.event(c,'modify_request','REQUESTED');return
        raise NotImplementedError('unsupported native lifecycle action')

    def replace_native(self, target, command, aliases, *, adjust_for_cancel_fills: bool = False):
        """Check the replacement's known constraints before canceling the target."""
        if target.native_id is not None and self.cancel_requests.get(target.native_id) == 'REQUESTED':
            self._reject(command, 'CANCEL_PENDING')
            return False
        parent, refusal = self._parent_link(command, aliases=aliases)
        if refusal is not None:
            self._reject(command, refusal)
            return False
        if self._gtd_expired(command):
            self._reject(command, 'GTD_EXPIRED_BEFORE_REPLACE')
            return False
        waiting = parent is not None and not self._eligible(command, parent)
        if waiting and self._waiting_parent_cycle(command, aliases):
            self._reject(command, 'PARENT_DEPENDENCY_CYCLE')
            return False
        if (not waiting and command.reduce_only and command.tif is TimeInForce.FOK
                and self._refuse_insufficient_fok(command, self._reducible_quantity(command))):
            return False
        key = identity(command)
        lease = self.cycles.get(key)
        quantity = 0.
        if not command.reduce_only and (lease is not None or command.owned_protection is not None):
            quantity = self.inventory.quantity(command.strategy_id, self.columns[command.symbol])
        if (lease is not None and not quantity and not lease.entered and target.order is not None
                and key == identity(target.command) and not target.command.reduce_only
                and not self._has_live_entry(key, excluding=target)):
            # The native cancel callback retires an unentered lease when its
            # last working entry goes away.
            lease = None
        refusal = self._cycle_refusal(command, quantity, lease)
        if refusal is not None:
            self._reject(command, refusal)
            return False
        self.replacing.update(target.aliases)
        filled_before = (
            Fraction(str(number(getattr(target.order, 'filled_qty', 0))))
            if adjust_for_cancel_fills and target.order is not None
            else None
        )
        release = False
        try:
            self.cancel(target,command)
            if filled_before is not None:
                # Both price-only and explicit-qty AMEND reprices specify remaining qty.
                # Subtract any fill that arrived between cancel request and ACK.
                filled_after = Fraction(str(number(getattr(target.order, 'filled_qty', 0))))
                remaining = Fraction(str(command.qty)) - (filled_after - filled_before)
                if command.reduce_only:
                    owned = self.inventory.quantity(command.strategy_id, self.columns[command.symbol])
                    if owned * command.side.sign >= 0.:
                        remaining = Fraction(0)
                    else:
                        remaining = min(remaining, Fraction(str(abs(owned))))
                if remaining <= 0:
                    self.event(command, 'reprice_cancel_replace', 'NO_REMAINING_QTY')
                    release = True
                    return False
                if remaining != Fraction(str(command.qty)):
                    command = replace(command, qty=float(remaining))
            placed = self._place(command, aliases=aliases)
            release = True
        finally:
            self.replacing.difference_update(target.aliases)
            if release:
                self.release_waiters()
        return bool(placed is not None and getattr(placed, 'status', None) not in ('REJECTED', 'EXPIRED_BEFORE_SUBMIT'))

    def _waiting_parent_cycle(self, command, aliases):
        # Replacement rebinds all of the target's aliases. Follow the pending
        # dependencies that would be waiting for that new revision.
        seen = set(aliases)
        reference = command.parent_order_id
        while reference is not None:
            if reference in seen:
                return True
            seen.add(reference)
            parent = self.aliases.get(reference)
            if parent is None or parent.status != 'WAITING_PARENT':
                break
            reference = parent.command.parent_order_id
        return False

    def _parent_link(self, command, *, aliases=(), adopted=False):
        ref = command.parent_order_id
        if ref is None:
            return None, None
        parent = self.aliases.get(ref)
        if (parent is None or ref == command.order_id or ref in aliases
                or identity(parent.command) != identity(command)):
            return None, 'PARENT_OWNER_OR_ID'
        facts = self.parents.lookup(ref)
        if facts is None or (facts.terminal and not self._eligible(command, facts) and not adopted):
            return None, 'PARENT_UNFILLED_TERMINAL'
        return facts, None

    def _has_live_entry(self, key, *, excluding=None):
        return any(
            state is not excluding and identity(state.command) == key
            and not state.command.reduce_only and self.live(state)
            for state in self.states
        )

    def _cycle_refusal(self, command, quantity, lease, *, role=None):
        if (*identity(command), command.group_id) in self.closed_groups:
            return 'CLOSED_CYCLE'
        if role is not None or command.reduce_only:
            return None
        if lease is not None and lease.closing:
            return 'CYCLE_CLOSING'
        policy = command.owned_protection
        if policy is None:
            return None
        if lease is not None and policy != lease.policy:
            return 'POLICY_CONFLICT'
        if lease is None and quantity and not policy.adopt_inventory:
            return 'ADOPTION_REQUIRED'
        if quantity * command.side.sign < 0. and not policy.allow_reversal:
            return 'REVERSAL_NOT_ALLOWED'
        return None

    def _place(self,c,*,aliases=(),role=None):
        key=identity(c);col=self.columns[c.symbol];quantity=self.inventory.quantity(c.strategy_id,col)
        lease=self.cycles.get(key);policy=c.owned_protection
        refusal = self._cycle_refusal(c, quantity, lease, role=role)
        if refusal is not None:
            self._reject(c, refusal)
            return
        new_lease=None
        if role is None and not c.reduce_only and policy is not None and lease is None:
            lease = _Cycle(policy, c, entered=bool(quantity), sign=1 if quantity > 0 else -1 if quantity < 0 else c.side.sign)
            new_lease = lease
        adopted=bool(role and lease is not None and lease.policy.adopt_inventory and quantity)
        parent, refusal = self._parent_link(c, aliases=aliases, adopted=adopted)
        if refusal is not None:
            self._reject(c, refusal)
            return
        if len(self.states)>=self.limit:raise ValueError('native owned order cap exceeded')
        if new_lease is not None:self.cycles[key]=new_lease
        if lease is not None:lease.groups.add(c.group_id)
        aliases=tuple(dict.fromkeys((*aliases,c.order_id)))
        state=_State(c,aliases,self.parents.register(c.order_id,aliases),role)
        self.states.append(state)
        for alias in aliases:self.aliases[alias]=state
        if parent is not None and not self._eligible(c,parent) and not adopted:
            state.status='WAITING_PARENT';self.event(c,'parent','WAITING_ACTUAL_FILL');return state
        self._submit(state)
        return state

    @staticmethod
    def _eligible(c,facts):
        return facts.ever_filled if c.activation_policy is OrderActivationPolicy.ON_PARENT_FIRST_FILL else facts.full_fill_reached

    def _reducible_quantity(self, command):
        current = self.inventory.quantity(command.strategy_id, self.columns[command.symbol])
        return max(0., -current * command.side.sign)

    def _refuse_insufficient_fok(self, command, eligible):
        if command.tif is not TimeInForce.FOK or command.qty <= eligible:
            return False
        self._reject(
            command, 'FOK_REQUIRES_FULL_REDUCE_ONLY_POSITION', requested_quantity=command.qty,
            eligible_quantity=eligible, authority='actual_strategy_position_before_submission',
        )
        return True

    def _gtd_expired(self, command):
        return (command.tif is TimeInForce.GTD
                and int(__import__('pandas').Timestamp(command.expires_at).value) <= self.now_ns)

    def _submit(self,state):
        c=state.command;instrument=self.instruments[c.symbol]
        qty=c.qty
        if self._gtd_expired(c):
            state.status='EXPIRED_BEFORE_SUBMIT';state.facts.terminal=True
            self.event(c,'gtd_deadline','EXPIRED_NO_NATIVE_SUBMIT');return
        if c.reduce_only:
            eligible = self._reducible_quantity(c)
            if self._refuse_insufficient_fok(c, eligible):
                state.status = 'REJECTED'
                state.facts.terminal = True
                return
            if eligible == 0.:
                state.status='REJECTED';state.facts.terminal=True;self._reject(c,'OWNER_HAS_NO_REDUCIBLE_INVENTORY');return
            qty = min(qty, eligible)
        quantity=instrument.make_qty(Decimal(str(qty)))
        if number(quantity)<=0.:
            state.status='REJECTED';state.facts.terminal=True;self._reject(c,'QUANTITY_ROUNDS_TO_ZERO');return
        revision=self.revisions.get(c.order_id,0);self.revisions[c.order_id]=revision+1
        native_id=c.order_id if state.role is None and revision==0 else f'{c.order_id}-r{revision}'
        if native_id in self.native_states:raise ValueError('native client order identity reuse')
        state.native_id=native_id;self.native_states[native_id]=state
        nt=self.nt;kw=dict(instrument_id=instrument.id,
            order_side=nt.OrderSide.BUY if c.side is OrderSide.BUY else nt.OrderSide.SELL,
            quantity=quantity,time_in_force=getattr(nt.TimeInForce,c.tif.value.upper()),
            reduce_only=c.reduce_only,client_order_id=nt.ClientOrderId(native_id),tags=[c.order_id])
        if c.tif is TimeInForce.GTD:
            import pandas as pd
            if c.order_type is OrderType.MARKET:raise NotImplementedError('native MARKET does not consume GTD expiry')
            expiry=pd.Timestamp(c.expires_at)
            if expiry.value%1000:raise NotImplementedError('native GTD expiry requires exact microsecond precision')
            kw['expire_time']=expiry.to_pydatetime()
        if c.order_type is OrderType.MARKET:order=self.strategy.order_factory.market(**kw)
        elif c.order_type is OrderType.LIMIT:order=self.strategy.order_factory.limit(price=instrument.make_price(Decimal(str(c.price))),**kw)
        elif c.order_type is OrderType.STOP_MARKET:order=self.strategy.order_factory.stop_market(trigger_price=instrument.make_price(Decimal(str(c.trigger_price))),trigger_type=nt.TriggerType.BID_ASK,**kw)
        elif c.order_type is OrderType.STOP_LIMIT:order=self.strategy.order_factory.stop_limit(price=instrument.make_price(Decimal(str(c.price))),trigger_price=instrument.make_price(Decimal(str(c.trigger_price))),trigger_type=nt.TriggerType.BID_ASK,**kw)
        else:raise NotImplementedError('unsupported native order type')
        state.order=order;state.status='SUBMIT_REQUESTED'
        pricing = c.metadata.get("generated_protection_price") if state.role else None
        if pricing is not None:
            self.event(c,'submit','REQUESTED',native_client_order_id=native_id,generated_protection_price=pricing)
        else:
            self.event(c,'submit','REQUESTED',native_client_order_id=native_id)
        self.strategy.submit_order(order)
        if c.tif is TimeInForce.GTD and not order.is_closed:
            expiry=int(__import__('pandas').Timestamp(c.expires_at).value)
            self.strategy.clock.set_time_alert_ns(name='gtd-'+native_id,alert_time_ns=expiry,
                callback=lambda event:self.strategy.gtd_deadline(native_id,event),allow_past=False)
        if identity(c) in self.cycles:self.synchronize(identity(c))

    def cancel(self,state,command=None):
        command=command or state.command
        if state.order is None:
            state.status='RETIRED_BEFORE_SUBMIT';state.facts.terminal=True
            self.event(command,'deferred_retirement','NO_NATIVE_ORDER_SUBMITTED');return
        if state.order.is_closed:return
        if self.cancel_requests.get(state.native_id) == 'REQUESTED':return
        self.cancel_requests[state.native_id]='REQUESTED'
        self.event(command,'cancel','REQUESTED',native_client_order_id=state.native_id)
        self.strategy.cancel_order(state.order)
        if state.order.is_closed and self.cancel_requests[state.native_id]=='REQUESTED':
            actual=state.order.last_event
            if type(actual) is self.nt.OrderCanceled and str(actual.client_order_id)==state.native_id:
                self.canceled(actual,authority='native_order_terminal_event')
        if not state.order.is_closed or self.cancel_requests[state.native_id]!='ACK_CANCELED':
            raise RuntimeError('synchronous native cancellation has no terminal acknowledgment')

    def accepted(self,event):
        state=self.native_states[str(event.client_order_id)];state.status='ACTIVE'
        self.event(state.command,'native_accept','ACK_ACCEPTED')

    def canceled(self,event,*,authority='native_callback'):
        state=self.native_states[str(event.client_order_id)]
        ts=int(event.ts_event)
        if self.cancel_requests.get(state.native_id)=='ACK_CANCELED':
            prior=next((row for row in self.cancel_acks if row['native_client_order_id']==state.native_id),None)
            if prior is not None and prior['timestamp_ns']!=ts:
                raise RuntimeError('conflicting duplicate native cancel acknowledgment timestamp')
            return
        state.status='CANCELED';state.facts.terminal=True
        self.cancel_requests[state.native_id]='ACK_CANCELED'
        row=dict(native_client_order_id=state.native_id,timestamp_ns=ts,status='ACK_CANCELED',authority=authority)
        self.cancel_acks.append(row);self.event(state.command,'native_cancel','ACK_CANCELED',**{'actual_timestamp_ns':ts})
        self.release_waiters();self.synchronize(identity(state.command))

    def rejected(self,event):
        state=self.native_states[str(event.client_order_id)];state.status='REJECTED';state.facts.terminal=True
        self.event(state.command,'native_reject','ACK_REJECTED',reason=str(event.reason))
        if state.role=='sl_market':
            raise RuntimeError('native mandatory stop market child rejected: '+str(event.reason))
        self.release_waiters();self.synchronize(identity(state.command))

    def updated(self,event):
        state=self.native_states[str(event.client_order_id)]
        self.modify_acks.append(dict(native_client_order_id=state.native_id,timestamp_ns=int(event.ts_event),status='ACK_UPDATED'))
        self.event(state.command,'native_modify','ACK_UPDATED')

    def expired(self,event):
        state=self.native_states[str(event.client_order_id)];state.status='EXPIRED';state.facts.terminal=True
        self.event(state.command,'native_expire','ACK_EXPIRED',actual_timestamp_ns=int(event.ts_event))
        self.release_waiters();self.synchronize(identity(state.command))

    def triggered(self,event):
        state=self.native_states[str(event.client_order_id)]
        self.event(state.command,'native_trigger','ACK_TRIGGERED')
        if state.role=='sl':self.stop_entries(identity(state.command))

    def filled(self,event):
        state=self.native_states[str(event.client_order_id)];c=state.command
        fact=self.strategy.execution_recorder.capture(event,source=dict(strategy_id=c.strategy_id,group_id=c.group_id,order_id=c.order_id),
            cash_change=self.strategy.observe_cash_change(event))
        col=self.columns[c.symbol]
        self.strategy.money_observer.fill(fact,symbol=col,bar=self.bar)
        if c.reduce_only:
            owned=self.inventory.quantity(c.strategy_id,col)
            if owned*fact.signed_quantity>=0 or abs(fact.signed_quantity)>abs(owned)+1e-12:
                raise RuntimeError('native reduce execution exceeded actual owner inventory')
        self.inventory.fill(strategy_id=c.strategy_id,symbol=col,delta=fact.signed_quantity,
            price=fact.price,fee=fact.commission,bar=self.bar,order_id=c.order_id)
        self.fees_by_bar[self.bar]=self.fees_by_bar.get(self.bar,0.)+fact.commission
        state.facts.ever_filled=True
        state.facts.full_fill_reached=number(state.order.leaves_qty)==0.
        state.facts.terminal=bool(state.order.is_closed)
        state.status='FILLED' if state.facts.full_fill_reached else 'PARTIALLY_FILLED'
        self.event(c,'native_fill',state.status,actual_timestamp_ns=fact.timestamp_ns,
            quantity=fact.signed_quantity,price=fact.price,fee=fact.commission)
        lease=self.cycles.get(identity(c))
        if state.role and lease is not None and (state.role=='sl' or not lease.policy.refill_after_partial_tp):
            self.stop_entries(identity(c))
        if c.oco_group_id and not state.role:
            for other in tuple(self.states):
                if other is not state and other.command.strategy_id==c.strategy_id and other.command.symbol==c.symbol and other.command.oco_group_id==c.oco_group_id:
                    self.cancel(other)
        self.release_waiters()
        self.synchronize_reductions()
        for key in tuple(self.cycles):self.synchronize(key)

    def synchronize_reductions(self):
        """Native blanket reduce resizing is disabled; preserve actual owners."""
        for state in tuple(self.states):
            c=state.command
            if state.role or not c.reduce_only or state.order is None or not self.live(state):continue
            # A fill while awaiting cancellation must not modify or cancel the same revision again.
            if self.cancel_requests.get(state.native_id) == "REQUESTED":continue
            owned=self.inventory.quantity(c.strategy_id,self.columns[c.symbol])
            if owned*c.side.sign>=0.:
                self.cancel(state);continue
            if number(state.order.leaves_qty)>abs(owned):
                if c.tif is TimeInForce.FOK:
                    self.cancel(state)
                    continue
                desired=number(state.order.filled_qty)+abs(owned)
                self.strategy.modify_order(state.order,quantity=self.instruments[c.symbol].make_qty(Decimal(str(desired))))

    def latch_stops(self,symbol,price):
        """Activation only; the native engine still owns every execution/cash fact."""
        if self.stop_price_ceiling is None:return
        if not math.isfinite(price) or price<=0. or price>self.stop_price_ceiling:
            raise RuntimeError('persistent native stop quote exceeds its declared price envelope')
        for state in tuple(self.states):
            c=state.command
            if (c.symbol!=symbol or c.order_type is not OrderType.STOP_MARKET
                    or state.order is None or not self.live(state) or state.stop_latched):continue
            # A command records submitted intent. Native accepted working state
            # owns activation, including any acknowledged trigger update.
            trigger=number(state.order.trigger_price)
            if not math.isfinite(trigger) or trigger<=0.:
                raise RuntimeError('persistent native working stop trigger is invalid')
            crossed=price>=trigger if c.side is OrderSide.BUY else price<=trigger
            if not crossed and not state.facts.ever_filled:continue
            if state.role!='sl' or identity(c) not in self.cycles:
                raise RuntimeError('persistent native stop requires an actual owned stop-loss lease')
            state.stop_latched=True;state.stop_market_pending=True
            self.event(c,'stop_activation','LATCHED',original_trigger=trigger,
                submitted_trigger=c.trigger_price,trigger_authority='native_working_order',
                observed_quote=price,native_client_order_id=state.native_id,
                continuation='native_cancel_ack_then_market_IOC')
            key=identity(c);already_syncing=key in self.syncing
            self.syncing.add(key)
            try:
                self.cancel(state)
                state.stop_latch_acknowledged=self.cancel_requests.get(state.native_id)=='ACK_CANCELED'
                if not state.stop_latch_acknowledged:
                    raise RuntimeError('persistent native stop has no original cancellation ACK')
                self.stop_entries(key)
                take_profit=self.protection.get((key,'tp'))
                if take_profit is not None and self.live(take_profit):self.cancel(take_profit)
            finally:
                if not already_syncing:self.syncing.remove(key)

    def continue_stops(self,symbol,vertex,liquidity):
        """Submit actual IOC children only against currently observed supply."""
        for state in tuple(self.states):
            if state.command.symbol!=symbol or not state.stop_market_pending:continue
            key=identity(state.command);q=self.inventory.quantity(key[1],self.columns[symbol])
            if q==0.:
                state.stop_market_pending=False;continue
            if not state.stop_latch_acknowledged:
                raise RuntimeError('market continuation lacks original native stop cancellation ACK')
            if state.market_child is not None and self.live(state.market_child):continue
            if state.market_last_vertex==vertex or liquidity.remaining(symbol,state.command.side.sign,self.now_ns)==0:continue
            if q*state.command.side.sign>=0.:
                raise RuntimeError('latched stop cannot reverse the original owned inventory')
            c=state.command
            child=replace(c,order_type=OrderType.MARKET,qty=abs(q),price=None,trigger_price=None,
                tif=TimeInForce.IOC,
                parent_order_id=None,order_id=c.order_id+'-market-'+str(len(self.states)),
                owned_protection=None,metadata={**c.metadata,'activated_stop_order_id':c.order_id,
                    'activation_authority':'irreversible_observed_stop_with_native_cancel_ACK'})
            state.market_last_vertex=vertex
            state.market_child=self._place(child,role='sl_market')
            if state.market_child is None or state.market_child.status=='REJECTED' or state.market_child.native_id is None:
                raise RuntimeError('mandatory stop market child was not admitted by its native owner')
            state.market_children.append((state.market_child.command.order_id,state.market_child.native_id))

    def assert_vertex_settled(self,symbol,price,liquidity=None):
        """Refuse an exhausted pulse budget, rather than return missed fills."""
        for key,lease in self.cycles.items():
            if key[0]!=symbol:continue
            quantity=self.inventory.quantity(key[1],self.columns[symbol])
            if not quantity:continue
            for role,pct in (('tp',lease.policy.take_profit_pct),('sl',lease.policy.stop_loss_pct)):
                if pct is None:continue
                stop=self.protection.get((key,'sl'))
                if role=='tp' and stop is not None and getattr(stop,'stop_latched',False):continue
                state=self.protection.get((key,role))
                if role=='sl' and state is not None and getattr(state,'stop_market_pending',False):
                    if not state.stop_latch_acknowledged:
                        raise RuntimeError('persistent stop intent has no native cancellation ACK')
                    if state.command.side.sign*quantity>=0.:
                        raise RuntimeError('persistent stop intent has the wrong actual owner side')
                    if (liquidity is not None and liquidity.remaining(symbol,state.command.side.sign,self.now_ns)>0
                            and (state.market_child is None or not self.live(state.market_child))):
                        raise RuntimeError('native settlement ended with executable pending market continuation')
                    continue
                if (state is None or not self.live(state) or state.order is None
                        or state.command.side.sign*quantity>=0
                        or abs(number(state.order.leaves_qty)-abs(quantity))>1e-12):
                    raise RuntimeError('native owned inventory has no settled full-quantity protection')
        for state in self.states:
            c=state.command
            if c.symbol!=symbol or state.order is None or not self.live(state):continue
            order=state.order
            if liquidity is not None and order.is_inflight:
                raise RuntimeError('native vertex settlement pulse budget exhausted with an in-flight message')
            if c.order_type is OrderType.LIMIT or c.order_type is OrderType.STOP_LIMIT and order.is_triggered:
                eligible=price<=number(order.price) if c.side is OrderSide.BUY else price>=number(order.price)
            elif c.order_type in (OrderType.STOP_MARKET,OrderType.STOP_LIMIT):
                eligible=price>=number(order.trigger_price) if c.side is OrderSide.BUY else price<=number(order.trigger_price)
            else:eligible=True
            if liquidity is not None and c.order_type is OrderType.STOP_MARKET and not getattr(state,'stop_latched',False):
                if not eligible and state.facts.ever_filled:
                    raise RuntimeError('native partial stop residual requires persistent trigger authority after price recovery')
                if eligible and not state.facts.ever_filled and liquidity.remaining(symbol,c.side.sign,self.now_ns)==0:
                    raise RuntimeError('native stop trigger without execution requires persistent trigger authority')
            if eligible:
                if liquidity is not None and liquidity.remaining(symbol,c.side.sign,self.now_ns)==0:continue
                raise RuntimeError('native vertex settlement pulse budget exhausted with an eligible order')

    def release_waiters(self):
        if self.ending:return
        for state in tuple(self.states):
            if state.status!='WAITING_PARENT':continue
            if state.command.parent_order_id in self.replacing:continue
            parent=self.parents.lookup(state.command.parent_order_id)
            if parent is not None and self._eligible(state.command,parent):self._submit(state)
            elif parent is not None and parent.terminal:
                state.status='RETIRED_PARENT_UNFILLED';state.facts.terminal=True
                self.event(state.command,'parent_retirement','NO_NATIVE_ORDER_SUBMITTED')

    def stop_entries(self,key):
        lease=self.cycles.get(key)
        if lease is None:return
        lease.closing=True
        for state in tuple(self.states):
            if identity(state.command)==key and not state.command.reduce_only and self.live(state):self.cancel(state)

    def synchronize(self,key):
        if self.ending:return
        if key in self.syncing:return
        self.syncing.add(key)
        try:
            for _ in range(64):
                lease=self.cycles.get(key)
                if lease is None:return
                symbol,owner=key;col=self.columns[symbol];q=self.inventory.quantity(owner,col)
                if q==0.:
                    if lease.entered:
                        for state in self.states:
                            if identity(state.command)==key and getattr(state,'stop_market_pending',False):state.stop_market_pending=False
                        self.closed_groups.update((symbol,owner,g) for g in lease.groups)
                        del self.cycles[key]
                        for state in tuple(self.states):
                            if identity(state.command)==key and self.live(state):
                                if state.command.group_id is not None:self.closed_groups.add((symbol,owner,state.command.group_id))
                                self.cancel(state)
                    elif not self._has_live_entry(key):
                        del self.cycles[key]
                    return
                lease.entered=True;sign=1 if q>0 else -1
                if lease.sign and lease.sign!=sign:
                    for state in tuple(self.states):
                        if identity(state.command)==key and not state.command.reduce_only and state.command.side.sign!=sign and self.live(state):self.cancel(state)
                lease.sign=sign;before=self.inventory.fill_count
                for role in ('tp','sl'):
                    if key not in self.cycles:return
                    q=self.inventory.quantity(owner,col)
                    if q==0.:break
                    lease=self.cycles[key];basis=self.inventory.lots[(owner,col)].basis
                    pct=lease.policy.take_profit_pct if role=='tp' else lease.policy.stop_loss_pct
                    state=self.protection.get((key,role))
                    stop=self.protection.get((key,'sl'))
                    if role=='tp' and stop is not None and getattr(stop,'stop_latched',False):
                        if state is not None and self.live(state):self.cancel(state)
                        continue
                    if pct is None:
                        if state is not None and self.live(state):self.cancel(state)
                        continue
                    sign=1 if q>0 else -1;raw=basis*(1+sign*pct if role=='tp' else 1-sign*pct)
                    instrument=self.instruments[symbol];price=instrument.make_price(Decimal(str(raw)))
                    if number(price)<=0.:raise ValueError('actual protection price rounds to zero')
                    side=OrderSide.SELL if q>0 else OrderSide.BUY
                    if role=='sl' and state is not None and getattr(state,'stop_market_pending',False):continue
                    market=self.strategy.current_quote(symbol)
                    resize=(state is not None and self.live(state) and abs(number(state.order.leaves_qty)-abs(q))>1e-12)
                    crossed_stop=(role=='sl' and resize and not getattr(state,'stop_latched',False)
                        and (market<=number(price) if side is OrderSide.SELL else market>=number(price)))
                    reprice=(state is not None and self.live(state) and not getattr(state,'stop_latched',False)
                        and number(price)!=number(state.order.price if role=='tp' else state.order.trigger_price))
                    if state is not None and self.live(state) and (crossed_stop or reprice):
                        # Resize/reprice may require replacement at a crossed
                        # stop. Preserve unchanged partially filled native
                        # stops: their live leaves retain the actual trigger.
                        self.cancel(state);state=None
                    if state is not None and self.live(state) and state.command.side is not side:
                        self.cancel(state);state=None
                    if state is not None and self.live(state):
                        desired=instrument.make_qty(Decimal(str(number(state.order.filled_qty)+abs(q))))
                        current=state.order.price if role=='tp' else state.order.trigger_price
                        changes={}
                        if number(desired)!=number(state.order.quantity):changes['quantity']=desired
                        if number(price)!=number(current) and not getattr(state,'stop_latched',False):changes['price' if role=='tp' else 'trigger_price']=price
                        if changes:self.strategy.modify_order(state.order,**changes)
                    else:
                        root=lease.first;tp,sl,oco=protection_ids(root)
                        c=OrderCommand(timestamp=root.timestamp,symbol=symbol,side=side,
                            order_type=OrderType.LIMIT if role=='tp' else OrderType.STOP_MARKET,
                            qty=abs(q),price=number(price) if role=='tp' else None,
                            trigger_price=number(price) if role=='sl' else None,reduce_only=True,
                            order_id=tp if role=='tp' else sl,parent_order_id=root.order_id,
                            group_id=root.group_id,oco_group_id=oco,
                            activation_policy=OrderActivationPolicy.ON_PARENT_FIRST_FILL,
                            strategy_id=owner,owned_protection=lease.policy,close_group_on_flat_fill=True,
                            metadata={'activation_authority':'actual_owned_native_fill_or_explicit_adoption',
                                      'generated_protection_price': {
                                          'requested_price': str(raw), 'effective_price': str(price.as_decimal()),
                                          'tick_size': str(instrument.price_increment.as_decimal()),
                                      }})
                        state=self._place(c,role=role);self.protection[(key,role)]=state
                if self.inventory.fill_count==before:return
            raise RuntimeError('native protection reentrant convergence cap exceeded')
        finally:self.syncing.remove(key)
