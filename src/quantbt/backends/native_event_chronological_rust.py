"""Public projection over the one Rust chronological account authority."""
from __future__ import annotations

from ..core.event_contracts import REJECT_EXPIRED_REPLACEMENT, REJECT_FOK_INSUFFICIENT_QUANTITY
from ..core.event_chronology_contract import expiry_ns
from ..core.orders import OrderAction
from ..core.venue_command import snapshot_metadata
from ..core.reactive import NativeFillEvent, NativeOrderEvent
from ..core.schema import OrderSide
from .native_event_chronology_wire import decode_chronological_step_v1
from .native_event_chronology_orders import decode_chronological_order_views_v1, validate_native_scopes
from .native_event_chronology_journal import decode_chronological_order_journal_v1

NAMES = {0: "place", 1: "cancel", 2: "replace", 3: "amend", 4: "fill",
         5: "expire", 6: "activate", 7: "reject"}


def _need(value, reason):
    if not value:
        raise ValueError("chronological Rust projection: " + reason)


def _trace(owner, bar, point):
    profile = owner.chronology
    from ..core.event_contracts import get_event_clock_contract
    from ..core.close_ingress import CloseIngressOHLCV1
    return dict(chronology_profile=('chronological-close-ingress-profile-v1' if isinstance(profile,CloseIngressOHLCV1)
                                    else 'chronological-ohlc-profile-v1'),
        execution_contract_id=get_event_clock_contract(profile).contract_id,
        execution_policy_fingerprint=owner._chronology_execution_fingerprint,
        timestamp_semantics="bar_close_label_with_modeled_phase", path=profile.path,
        opening_timestamp_ns=int(profile.opening_ns[bar]),
        close_timestamp_ns=int(owner.idx[bar].as_unit("ns").value),
        phase=("OPEN", "PATH", "CLOSE")[point[0]], segment=point[1], segment_fraction=point[2])


class RustChronologyProjection:
    """Retained lifecycle facts only; scalar account values stay native-owned."""

    def __init__(self, owner):
        self.owner = owner
        self.reset()

    def reset(self):
        owner = self.owner
        from ..core.capacity_closeout import is_capacity_closeout
        self.capacity_policy=is_capacity_closeout(getattr(owner,'liquidation_execution',None))
        calendar = owner.result_idx if getattr(owner, "_bar_input_uses_native_window", False) else owner.idx
        self.calendar_ns=tuple(map(int,calendar.as_unit('ns').asi8)) if self.capacity_policy else None
        owner._capacity_closeout=None
        owner._chronology_execution_fingerprint=owner.chronology.fingerprint
        self.native_cursor = self.public_cursor = 0
        self.sources = {}
        self.system_ids = {}
        self.creators = {}
        self.states = {}
        self.anonymous = set()
        self.sequence = 0
        self.commands = ()
        self.cancel_scope = None
        self.raw_active = ()
        self.defer_compaction = False
        owner.orders = []
        owner._chronology_source_commands = []
        owner._chronology_dropped_commands = []
        owner._chronology_command_outcomes = []
        owner._chronology_liquidation = None
        owner._chronology_last_batch = None
        owner._chronology_last_batch_input = None
        owner.expired_count = 0

    def public_id(self, code):
        if code in self.system_ids:return self.system_ids[code]
        if code < 0 or code in self.anonymous:
            return None
        _need(code < len(self.owner._id_values), "native ID is outside the intern table")
        return self.owner._id_values[code]

    def _native_bar(self, absolute_bar):
        owner = self.owner
        if getattr(owner, "_bar_input_uses_native_window", False):
            return owner.window.local(absolute_bar)
        return absolute_bar

    def step_native(self, core, bar, codes, values, expiry):
        options = {}
        if self.cancel_scope is not None:
            from .native_chronological_cancel_scope import scope_kwargs
            options = scope_kwargs(self.cancel_scope, self.owner._module)
        payload = core.step_chronological_v1(self._native_bar(bar), codes, values, expiry,
            **options)
        self.owner._chronology_last_payload = (payload, None, None)
        views = core.chronological_order_views_v1(True)
        self.owner._chronology_last_payload = (payload, views, None)
        journal = core.chronological_order_journal_v1()
        self.owner._chronology_last_payload = (payload, views, journal)
        return payload, views, journal

    def prepare(self, commands, codes, values, expiry):
        owner = self.owner
        try:
            scoped = validate_native_scopes(commands, native=getattr(owner, "_module", None), owner_started=True)
            scope = None
            if scoped:
                from ..core.chronological_cancel_scope import compile_cancel_creator_scopes
                indexed = tuple((self.sequence + row, command) for row, command in enumerate(commands))
                creators = {source: command for source, command in self.sources.items()
                    if command.action in {OrderAction.PLACE, OrderAction.REPLACE}}
                creators.update((source, command) for source, command in indexed
                    if command.action in {OrderAction.PLACE, OrderAction.REPLACE})
                scope = compile_cancel_creator_scopes(indexed, creators)
        except BaseException as error:
            error.quantbt_partial_owner = owner
            error.quantbt_unsubmitted_commands = tuple(commands)
            raise
        self.commands = tuple(commands)
        self.cancel_scope = scope
        for row, command in enumerate(commands):
            source = self.sequence
            self.sequence += 1
            codes[row, 12] = source
            self.sources[source] = command
            if command.action in {OrderAction.PLACE, OrderAction.REPLACE}:
                if command.order_id is None:
                    code = len(owner._id_values)
                    owner._id_values.append(None)
                    self.anonymous.add(code)
                    codes[row, 6] = code
                self.creators[int(codes[row, 6])] = command
                if command.order_id is not None:
                    owner._commands_by_id[command.order_id] = command
            if command.expires_at is not None:
                expiry[row] = expiry_ns(command.expires_at)
        owner._chronology_last_cancel_scope = self.cancel_scope
        if getattr(owner,'_owned_projection',None) is not None:
            owner._owned_projection.register(commands,codes[:,12])

    def _state(self, fact):
        from .native_event import _ReactiveOrderState
        code = fact[7]
        state = self.states.get(code)
        if (state is not None and state.command_index != fact[21]
                and fact[5] in {0, 2} and fact[6] == 0):
            _need(state.status != 0, "native accepted a reused identity while its prior order remained pending")
            state = None
        if state is None:
            command = self.sources.get(fact[21]) or self.creators.get(code)
            _need(command is not None and command.action in {OrderAction.PLACE, OrderAction.REPLACE},
                  "native order fact has no originating command")
            state = _ReactiveOrderState(command=command, command_index=fact[21], symbol_col=fact[8])
            self.states[code] = state
            if self.owner.retain_terminal_orders:
                self.owner.orders.append(state)
        state.status = fact[6]
        state.target_reducing=state.command.portfolio_target is not None and bool(fact[15]&1)
        from ..core.schema import OrderSide
        actual_side=OrderSide.BUY if fact[9]>0 else OrderSide.SELL
        if state.command.side is not actual_side:
            from dataclasses import replace
            original=state.command;state.command=replace(original,side=actual_side)
            self.owner._chronology_source_commands.append((state.command,original))
        state.waiting_parent = bool(fact[20])
        state.active = fact[6] == 0 and not state.waiting_parent
        state.working_qty, state.working_price, state.working_trigger = fact[11:14]
        if fact[6] == 2 and self.owner.chronology.fill_capacity is not None:
            # A native retirement row carries the accepted quantity just
            # before removal and any fill consumed in that same transition.
            leaves = max(0.0, state.working_qty - fact[22])
            step = float(self.owner.constraints.qty_step[state.symbol_col])
            if step > 0.0:
                from ..core.quantity_lattice import normalize_lot_quantity
                leaves = normalize_lot_quantity(leaves, step)
            state.cancelled_qty += leaves
            state.working_qty = 0.0
        elif fact[6] in (1, 3) and self.owner.chronology.fill_capacity is not None:
            # A terminal fill or reject retains the last native quantity. Its
            # working remainder is zero once native retires the order.
            state.working_qty = 0.0
        state.reject_code = fact[23]
        if fact[6] != 0:
            state.terminal_event = NAMES[fact[5]]
        return state

    def _event(self, bar, name, status, point, *, command=None, subject=None,
               target=None, lifecycle=None, reason=0, detail=None):
        owner = self.owner
        metadata = dict(reject_code=reason, **_trace(owner, bar, point),
            subject_order_id=subject, lifecycle_order_status=lifecycle,
            chronological_event_sequence=self.public_cursor)
        if reason == 8:
            metadata["reject_reason"] = "MIN_NOTIONAL_AT_ELIGIBLE_FILL_PRICE"
        if reason == 14:
            metadata['reject_reason']='LIQUIDATION_LATCHED_ORDINARY_EXECUTION_DISABLED'
        if reason == REJECT_EXPIRED_REPLACEMENT:
            metadata["reject_reason"] = "REPLACEMENT_EXPIRED_AT_INGRESS"
        if reason == REJECT_FOK_INSUFFICIENT_QUANTITY:
            metadata["reject_reason"] = "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
        metadata.update(detail or {})
        event = NativeOrderEvent(timestamp=owner.idx[bar], bar=bar, event_name=name, status=status,
            order_id=None if command is None else command.order_id, target_order_id=target,
            parent_order_id=None if command is None else command.parent_order_id,
            oco_group_id=None if command is None else command.oco_group_id,
            tag=None if command is None else command.tag,
            campaign_id=None if command is None else command.metadata.get("campaign_id"),
            cycle_id=None if command is None else command.metadata.get("cycle_id"),
            level_id=None if command is None else command.metadata.get("level_id"), metadata=metadata)
        self.public_cursor += 1
        return event

    def consume(self, bar, payload, views_payload, journal_payload):
        owner = self.owner
        native_bar = self._native_bar(bar)
        opening_calendar = owner.chronology.opening_ns[owner.window.slice] if (
            self.capacity_policy and getattr(owner, '_bar_input_uses_native_window', False)) else None
        step = decode_chronological_step_v1(payload, bar_index=native_bar, path=owner.chronology.path,
            opening_ns=int(owner.chronology.opening_ns[bar]), closing_ns=int(owner.idx.asi8[bar]),
            n_symbols=len(owner.symbols), semantic_event_begin=self.native_cursor, require_details=True,
            profile=owner.chronology,owned_policy=getattr(owner,'_owned_projection',None) is not None,
            liquidation_policy=getattr(owner,'liquidation_execution',None),multipliers=owner.contract_sizes,
            calendar_ns=self.calendar_ns, capacity_opening_ns=opening_calendar)
        base = step.base_values()
        if step.closeout is not None:
            if self.capacity_policy:
                from .native_capacity_closeout_rust import register_system_orders
            else:
                from .native_forced_closeout import register_system_orders
            register_system_orders(self,step)
        unprocessed = base["liquidated"] and (base["liquidation_bar"] < native_bar
            or any(row[0] == 3 and row[1] == 0 for row in step.records))
        ingress=None
        if getattr(owner,'_command_ingress_capable',False):
            from .native_event_chronology_orders import decode_command_ingress_v1
            raw_ingress=owner._core.command_ingress_witness_v1()
            owner._chronology_last_ingress_witness=raw_ingress
            owner.execution_counters['pyo3_calls']+=1
            ingress=decode_command_ingress_v1(raw_ingress,step=step,profile=owner.chronology,command_count=len(self.commands))
            unprocessed=not ingress
        views = decode_chronological_order_views_v1(views_payload, bar_index=native_bar,
            n_symbols=len(owner.symbols), legacy_event_count=base["event_count"],
            command_count=len(self.commands), unprocessed_due_liquidation=unprocessed,profile=owner.chronology,
            owned_policy=getattr(owner,'_owned_projection',None) is not None,ingress_completed=ingress,
            capacity_policy=self.capacity_policy)
        journal = decode_chronological_order_journal_v1(journal_payload, step=step, n_symbols=len(owner.symbols),
            profile=owner.chronology,owned_policy=getattr(owner,'_owned_projection',None) is not None,
            capacity_policy=self.capacity_policy)
        return self._consume_decoded(bar, step, views, journal)

    def _consume_decoded(self, bar, step, views, journal):
        owner = self.owner
        _need(step.bar_index == views.bar_index == journal.bar_index == self._native_bar(bar),
              "decoded step/order frontiers disagree")
        base = step.base_values()
        for disposition in views.command_dispositions:
            facts = [fact for fact in journal.records if disposition[8] <= fact[0] < disposition[9]]
            if disposition[2] in {1, 4}:
                retired = [fact for fact in facts if fact[5:7] == (1, 2)]
                _need(len(retired) == disposition[7], "complete actual command retirements")
            if disposition[5] and disposition[2] == 2:
                replaced = [fact for fact in facts if fact[5] == 2]
                _need(len(replaced) == 2 and replaced[0][6] == 2 and replaced[1][6] == 0
                      and replaced[0][21] != replaced[1][21] and replaced[1][7] == disposition[3]
                      and replaced[1][21] == disposition[1],
                      "replacement requires old retirement and new acceptance")
        self.native_cursor = step.semantic_event_end
        if owner.retain_terminal_orders:
            for row in views.command_dispositions:
                _need(row[0] < len(self.commands), "native command row is outside the input batch")
                command = self.commands[row[0]]
                _need(self.sources.get(row[1]) is command, "native source-command identity drift")
                owner._chronology_command_outcomes.append((command, bar, row[5], row[6]))
        # Existing adapter owns scalar/path reduction, not another account.
        scalar = {**base, "fills": (), "events": (), "active_orders": ()}
        if getattr(owner, "_bar_input_uses_native_window", False) and scalar["liquidation_bar"] >= 0:
            scalar["liquidation_bar"] += owner.window.start
        owner._consume_legacy_step(bar, scalar)
        if getattr(owner,'_owned_projection',None) is not None:owner._owned_projection.prefetch()
        events, fills = self._project_events(bar, step, views, journal)
        if owner.retain_fill_ledger:
            owner.fills.extend(fills)
        if fills:
            owner.fills_by_bar[bar] = fills
        if owner.retain_event_ledger:
            owner.events.extend(events)
        if events:
            owner.events_by_bar[bar] = events
        self.raw_active = views.active_orders
        for row in self.raw_active:
            _need(row[0] in self.states, "working order is missing an authoritative transition")
            state = self.states[row[0]]
            _need((state.working_qty, state.working_price, state.working_trigger) == row[4:7],
                  "working state disagrees with native order view")
            state.waiting_parent = bool(row[13]); state.active = not state.waiting_parent
        owner._active_snapshot_cache = (self.materialize_active() if owner.emit_context_active_orders and getattr(owner,'_owned_projection',None) is None
                                        else owner.empty_active_orders)
        owner._projection.event_count = self.public_cursor
        owner._projection.event_cursor = (self.public_cursor - len(events), self.public_cursor)
        counters = owner.execution_counters
        counters["native_legacy_event_count"] = base["event_end"]
        counters["native_semantic_event_count"] = self.native_cursor
        counters["public_chronological_event_count"] = self.public_cursor
        counters["native_order_journal_rows"] = counters.get("native_order_journal_rows", 0) + len(journal.records)
        if not self.defer_compaction:
            self._compact()
        return step

    def _compact(self):
        if not self.owner.retain_terminal_orders:
            self.states = {code: state for code, state in self.states.items() if state.status == 0}
            live_sources = {state.command_index for state in self.states.values()}
            self.sources = {source: command for source, command in self.sources.items() if source in live_sources}
            self.creators = {code: command for code, command in self.creators.items() if code in self.states}

    def materialize_active(self):
        owner = self.owner
        snapshots = owner._decode_active_order_rows(self.raw_active)
        owner.execution_counters["active_snapshot_materializations"] += 1
        return snapshots

    def _project_events(self, bar, step, views, journal):
        owner = self.owner
        raw_points = {}
        items = {}
        for row in step.records:
            point = tuple(row[1:4])
            if row[0] == 0:
                for index in range(row[6], row[7]): raw_points[index] = point
            else:
                items.setdefault((point, row[6]), [[], [], None])[0].append(row)
        for row in journal.records:
            items.setdefault((tuple(row[2:5]), row[0]), [[], [], None])[1].append(row)
        for index, row in enumerate(step.events):
            _need(index in raw_points, "native event has no phase")
            items.setdefault((raw_points[index], index), [[], [], None])[2] = row
        commands = {}
        for row in views.command_dispositions:
            for index in range(row[8], row[9]): commands[index] = self.commands[row[0]]
        events, fills = [], []
        liquidating = False
        for (point, offset), (extras, facts, raw) in sorted(items.items()):
            for extra in extras:
                if extra[0] == 1:
                    code = extra[8]; state = self.states.get(code)
                    _need(state is not None, "trigger has no native working order")
                    state.trigger_armed = True
                    events.append(self._event(bar, "trigger", 0, point, command=state.command,
                        subject=self.public_id(code), lifecycle="ACTIVE", detail={"trigger_armed": True}))
                elif extra[0] == 2:
                    events.append(self._event(bar, "funding_settlement", 0, point, lifecycle="ACCOUNT_EVENT",
                        detail=dict(amount=extra[8], entitlement_positions=extra[9], valuation_prices=extra[10])))
                else:
                    liquidating = True
                    witness = dict(pre_liquidation_equity=extra[8], maintenance_margin=extra[9],
                        reason=extra[10], positions=extra[11], prices=extra[12], **_trace(owner, bar, point))
                    if step.closeout is not None and self.capacity_policy:
                        from .native_capacity_closeout import snapshot
                        witness=snapshot(owner)
                    elif step.closeout is not None:
                        w=step.closeout
                        witness.update(execution_policy=owner.liquidation_execution.to_metadata(),
                            actual_closeout_fills=len(w['orders']),equity_after_fills=w['equity_after_fills'],
                            insolvency_writeoff=w['insolvency_writeoff'],residual_equity=w['residual_equity'],
                            after_liquidation='halt_account')
                    owner._chronology_liquidation = witness
                    events.append(self._event(bar, "account_liquidate", 0, point, lifecycle="ACCOUNT_EVENT", detail=witness))
            consumed = False
            source = commands.get(offset)
            for fact in facts:
                state = self._state(fact)
                kind, status, code = fact[5], fact[6], fact[7]
                name = "liquidate" if liquidating and kind == 1 else NAMES[kind]
                if name == "expire":
                    owner.expired_count += 1
                if name == "liquidate": state.terminal_event = name
                initiating = source or state.command
                if kind == 1 and source is None and raw is not None and raw[3] >= 0:
                    other = self.states.get(raw[3])
                    _need(other is not None, "OCO cancellation has no native initiating order")
                    initiating = other.command
                subject = self.public_id(code)
                target = None
                legacy_status = status
                if kind in {1, 2, 3}:
                    target = subject
                if kind == 3 or (kind == 1 and source is not None and source.action is OrderAction.CANCEL):
                    legacy_status = 1
                if kind == 2 and status == 0:
                    target = None if source is None else source.target_order_id
                lifecycle = {0: "WAITING_PARENT" if state.waiting_parent else "ACTIVE",
                             1: "FILLED", 2: "CANCELED", 3: "REJECTED"}[status]
                if name in {"expire", "liquidate"}: lifecycle = "EXPIRED" if name == "expire" else "LIQUIDATED"
                if kind == 6: target = state.command.parent_order_id
                sequence = self.public_cursor
                events.append(self._event(bar, name, legacy_status, point, command=initiating,
                    subject=subject, target=target, lifecycle=lifecycle, reason=fact[23],
                    detail={"native_subject_order_id": subject}))
                if kind == 4:
                    _need(fact[1] < len(step.fills), "fill fact has no native fill")
                    fill = step.fills[fact[1]]
                    _need((fill[0], fill[1], fill[3]) == (code, fact[8], fact[22]), "native fill/fact identity")
                    command = state.command
                    resolution=(owner._owned_projection.resolution(fact[21])
                        if getattr(owner,'_owned_projection',None) is not None else None)
                    event = NativeFillEvent(timestamp=owner.idx[bar], symbol=owner.symbols[fill[1]],
                        side=OrderSide.BUY if fill[2] == 1 else OrderSide.SELL,
                        qty=fill[3], price=fill[4], fee=fill[5], order_id=command.order_id, tag=command.tag,
                        campaign_id=command.metadata.get("campaign_id"), cycle_id=command.metadata.get("cycle_id"),
                        level_id=command.metadata.get("level_id"), parent_order_id=command.parent_order_id,
                        oco_group_id=command.oco_group_id, metadata={**snapshot_metadata(command), **_trace(owner, bar, point),
                            **({'portfolio_target_resolution':resolution} if resolution is not None else {}),
                            'native_source_command_index':fact[21],
                            **({'strategy_id':command.strategy_id} if command.strategy_id is not None else {}),
                            "chronological_event_sequence": sequence, "fill_reason_code": fill[6],
                            "fill_ambiguity_code": fill[7], "native_order_type_code": fill[8]})
                    total = state.executed_qty + event.qty
                    from ..core.entry_basis import updated_entry_basis
                    state.executed_price = updated_entry_basis(state.executed_qty,state.executed_price,event.qty,event.price,total)
                    state.executed_qty = total; state.executed_fee += event.fee
                    fills.append(event)
                if raw is not None and kind == raw[0]:
                    match = (raw[2] == code or (kind in {1, 3} and raw[3] == code))
                    if source is not None and source.action is OrderAction.CANCEL_ALL: match = False
                    if kind == 2 and status == 2: match = False
                    consumed |= match
            if raw is not None and not consumed:
                _need(raw[0] in {1, 7}, "native lifecycle transition was not captured")
                if raw[0] == 7:
                    command = source
                    _need(command is not None, "native command rejection has no disposition")
                    order_request = command.action in {OrderAction.PLACE, OrderAction.REPLACE}
                    subject = command.order_id if order_request else None
                    events.append(self._event(bar, "reject", 3, point, command=command,
                        subject=subject, target=command.target_order_id,
                        lifecycle="REJECTED" if order_request else "COMMAND_REJECTED", reason=raw[5]))
                else:
                    _need(source is not None and source.action is OrderAction.CANCEL_ALL, "uncaptured native cancellation")
                    events.append(self._event(bar, "cancel", raw[1], point, command=source,
                        lifecycle="COMMAND_ACCEPTED"))
        _need(len(fills) == step.base_values()["fill_count"], "all actual fills must appear once")
        return events, fills
