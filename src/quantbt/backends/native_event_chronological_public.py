"""Public preparation/result glue around the one chronological account owner."""
from __future__ import annotations

from dataclasses import replace
from collections import defaultdict, deque
from pathlib import Path
import importlib.util

import numpy as np
import pandas as pd

from .native_event_chronological_tape import bind_commands, validate_native_scopes


def validate_sink(level, sink, path):
    if level != "audit" or sink in {"none", "memory"}:
        return
    if not path:
        raise ValueError("chronological audit export requires audit_sink_path before execution")
    if sink == "parquet" and not any(importlib.util.find_spec(name) for name in ("pyarrow", "fastparquet")):
        raise ImportError("chronological parquet export requires a pandas parquet engine")
    suffix = "jsonl" if sink == "jsonl" else "parquet"
    if any((Path(path) / (name + "." + suffix)).exists() for name in ("command_report", "order_events", "fill_ledger")):
        raise FileExistsError("chronological audit exports cannot overwrite existing evidence")

def advance_static(backend, *, owner, selection, compiled, ordered, idx):
    """One shared driver; output retention never changes financial processing."""
    for row, command in enumerate(ordered):
        owner.schedule(int(compiled.command_bar[row]), (command,))
    if selection.resolved == "rust":
        first = 0
        while first < len(idx):
            backend._runtime_safe_point()
            if not owner._batch_chronology_capable or len(owner.scheduled.get(first, ())) > 4096:
                owner.process_bar(first)
                owner.release_bar_payload(first)
                owner.execution_counters["static_native_step_compat_bars"] = (
                    owner.execution_counters.get("static_native_step_compat_bars", 0) + 1)
                first += 1
            else:
                end, rows = first, 0
                while end < len(idx) and end - first < 16:
                    count = len(owner.scheduled.get(end, ()))
                    if rows + count > 4096:
                        break
                    rows += count
                    end += 1
                owner.process_static_batch(first, end)
                first = end
            backend._runtime_safe_point()
    else:
        for bar in range(len(idx)):
            backend._runtime_safe_point()
            owner.process_bar(bar)
            owner.release_bar_payload(bar)


def static_metadata(selection, owner):
    metadata = dict(state_owner=selection.resolved, authoritative_mutable_state_count=1,
        primary_engine_runs=1, oracle_engine_runs=0, static_python_strategy_callbacks=0,
        compiled_preparation_reused=True,
        compiled_tape_binding_validation="one_source_primitive_recompilation_no_execution")
    if selection.resolved == "rust":
        metadata.update(static_execution_transport="bounded_native_chronology_batch_v1",
            static_python_financial_steps=0, native_batch_max_bars=16)
        if owner.execution_counters.get("static_native_step_compat_bars", 0):
            metadata["static_execution_transport"] = "bounded_batch_with_declared_native_step_compat"
        if not owner._batch_chronology_capable:
            metadata.update(static_execution_transport='native_chronology_typed_steps_owned_v1',native_batch_max_bars=0)
    return metadata


def run_static(backend, *, chronology, compiled, commands, level, plan, selection,
               quantity_preflight, audit_sink, audit_sink_path, idx, symbols,
               market_arrays, opens_arr, constraints, contract_sizes, leverages, fee_rates):
    from .native_event import NativeEventScoreRequirements

    validate_sink(level, audit_sink, audit_sink_path)
    ordered, timing_fingerprint = bind_commands(chronology=chronology, compiled=compiled,
        commands=commands, idx=idx)
    if selection.resolved == "rust":
        from ._native_event_rust import _require_r1_extension
        validate_native_scopes(ordered, native_loader=_require_r1_extension)
    requirements = replace(NativeEventScoreRequirements.public_reactive_contract(plan),
        need_terminal_orders=plan.keep_command_terminal_state,
        need_context_fills=False, need_context_events=False, need_context_active_orders=False,
        need_context_positions=False, need_context_margin=False)
    owner = backend._create_reactive_session(backend_selection=selection,
        idx=idx, symbols=symbols, market_arrays=market_arrays,
        opens_arr=opens_arr, volumes_arr=np.zeros_like(opens_arr), constraints=constraints,
        contract_sizes=contract_sizes, leverages=leverages, fee_rates=fee_rates,
        initial_capital=backend.config.account.initial_capital,
        maintenance_ratio=backend.config.account.maintenance_ratio,
        slippage=backend.config.execution.slippage_rate, use_funding=backend.config.use_funding,
        event_contract=backend.config.execution_contract if backend.config.chronology is not None else 4,
        chronology=chronology, retain_terminal_orders=plan.keep_command_terminal_state,
        capture_executed_outcomes=(level == "audit" and audit_sink == "memory"),
        score_requirements=requirements)
    try:
        advance_static(backend, owner=owner, selection=selection, compiled=compiled, ordered=ordered, idx=idx)
        if plan.materialize_active_orders:
            owner.materialize_terminal_active_orders()
        owner.finalize_context_observability()
        result = backend._reactive_session_result(session=owner, symbol_list=symbols,
            market_arrays=market_arrays, leverages=leverages, report_level=level, plan=plan,
            replay_result=None, primary_commands=ordered, quantity_preflight=quantity_preflight,
            audit_sink=audit_sink, audit_sink_path=audit_sink_path)
        result.metadata.update(backend._backend_selection_metadata(selection))
        from ..core.close_ingress import CloseIngressOHLCV1
        result.metadata.update(static_metadata(selection, owner), engine='event_v5_close_static_single_pass' if isinstance(chronology,CloseIngressOHLCV1) else "event_v4_static_single_pass",
            chronological_command_timing_fingerprint=timing_fingerprint)
        if level == "audit" and audit_sink == "memory":
            backend._attach_reactive_accounting_trace(result, contract_sizes=contract_sizes)
        return result
    except BaseException as error:
        # Retain the actual stopped authority for a cold failure consumer; do
        # not rerun the account merely because adaptation/export failed.
        error.quantbt_partial_owner = owner
        raise


def project_result(result, *, session, commands, report_level):
    metadata = result.metadata
    if getattr(session, "_bar_input_controller", None) is not None:
        from .native_bar_controller import prepare_result
        metadata["native_bar_input_stream_v1"] = prepare_result(session)
    from ..core.quantity_request import REQUESTED_QUANTITY_RULE_V2
    metadata['requested_quantity_rule_v2']=REQUESTED_QUANTITY_RULE_V2
    from ..contracts.requested_quantity import QUANTITY_AMENDMENT_RULE_V1
    metadata['quantity_amendment_rule_v1']=QUANTITY_AMENDMENT_RULE_V1
    if getattr(session,'liquidation_execution',None) is not None:
        metadata['liquidation_quantity_steps_v1'] = tuple(map(float, session.constraints.qty_step))
        metadata['liquidation_execution_v1']=session.liquidation_execution.to_metadata()
        from ..core.capacity_closeout import is_capacity_closeout
        if is_capacity_closeout(session.liquidation_execution):
            from .native_capacity_closeout import snapshot
            metadata['capacity_liquidation_v2']=snapshot(session)
    execution_backend = 'rust' if getattr(session, '_owned_projection', None) is not None else 'python'
    if getattr(session,'_owned_projection',None) is not None:session._owned_projection.refresh_reporting()
    profile = session.chronology
    metadata["chronological_profile_v1"] = profile.to_metadata()
    metadata["execution_policy_fingerprint"] = profile.fingerprint
    metadata["chronology_journal_retained"] = bool(session.retain_event_ledger)
    metadata["chronology_timestamp_semantics"] = "bar_close_label_with_modeled_phase_not_observed_ticks"
    metadata["chronological_liquidation_v1"] = session._chronology_liquidation
    inventory=getattr(session,'strategy_inventory',None)
    if inventory is not None and inventory.enabled:
        if execution_backend == 'rust':
            # The native inventory already reconciles against the unrounded account.
            metadata['strategy_inventory_v1'] = inventory.snapshot()
        else:
            metadata['strategy_inventory_v1'] = inventory.snapshot(
                prices=session._chronology_prices, account_positions=session.current_pos,
                account_pnl=(session.equity - session.initial_capital) + session._equity_residual,
            )
    if any(command.owned_protection is not None for command in commands):
        metadata['owned_protection_v2']=dict(schema='owned-protection-result-v2',
            inventory='strategy_symbol_netted',basis='actual_owner_entry_vwap',
            active=[dict(symbol=symbol,strategy_id=strategy,policy=lease.policy.to_metadata(),
                         groups=sorted(lease.groups))
                    for (symbol,strategy),lease in session.owned_protection_groups.items()],
            generated_protection_orders=sum('derived_from_order_id' in c.metadata for c in commands))
    if profile.fill_capacity is not None:
        capacity = profile.fill_capacity.to_metadata()
        if getattr(session, '_bar_input_uses_native_window', False):
            capacity['quantities'] = capacity['quantities'][session.window.slice]
        metadata['candle_fill_capacity_v1']=dict(profile=capacity,
            consumed_total_per_symbol=tuple(map(float,session._capacity_total)))
    if any(command.actual_fill_group is not None for command in commands):
        metadata['actual_fill_groups_v1']=dict(schema='actual-fill-groups-result-v1',
            inventory='exclusive_symbol',basis='actual_entry_fill_vwap',backend=execution_backend,
            simultaneous_strategy_inventory=False,partial_liquidity=False,
            active={symbol:dict(group_id=lease.group_id,quantity=lease.quantity,basis=lease.basis)
                    for symbol,lease in session.actual_fill_groups.items()})
    if any(command.close_group_on_flat_fill for command in commands):
        metadata['fill_group_lifecycle_v1']=dict(
            policy='close_group_on_flat_fill',scope=('strategy_symbol_group' if inventory is not None and inventory.enabled else 'symbol_and_group'),
            closed_groups=sorted(session.closed_order_groups),
            future_placements='reject',partial_reduction='keep_group_open',
            backend=execution_backend,campaign_inventory_segregation=bool(inventory is not None and inventory.enabled))
    metadata["lifecycle_counters"].update(fill_count=int(session.fill_count),
        event_count=int(session.event_count), rejected_count=int(session.rejected_count),
        canceled_count=int(session.canceled_count))
    journal = []
    for event in session.events:
        detail = dict(event.metadata)
        status = detail.pop("lifecycle_order_status", {0: "ACTIVE", 1: "FILLED", 2: "CANCELED", 3: "REJECTED"}[event.status])
        if event.event_name == "expire":
            status = "EXPIRED"
        elif event.event_name == "liquidate":
            status = "LIQUIDATED"
        journal.append(dict(timestamp=event.timestamp, bar=event.bar, command_id=event.order_id,
            event_name=event.event_name, order_id=detail.pop("subject_order_id", event.order_id), target_order_id=event.target_order_id,
            parent_order_id=event.parent_order_id, oco_group_id=event.oco_group_id,
            legacy_status_code=event.status, lifecycle_order_status=status, **detail))
    columns = ["timestamp", "bar", "event_name", "order_id", "command_id", "target_order_id", "parent_order_id",
        "oco_group_id", "legacy_status_code", "lifecycle_order_status", "reject_code", "phase",
        "segment", "segment_fraction", "chronological_event_sequence"]
    frame = pd.DataFrame(journal) if journal else pd.DataFrame(columns=columns)
    metadata["chronology_lifecycle_v1"] = frame
    metadata["lifecycle_event_report_v1"] = frame
    metadata["order_events"] = frame
    if session.retain_terminal_orders:
        from ..core.event import REJECT_EXPIRED_REPLACEMENT, REJECT_FOK_INSUFFICIENT_QUANTITY

        source_ids = {id(actual): id(original) for actual, original in session._chronology_source_commands}
        dispositions, states = defaultdict(deque), defaultdict(deque)
        for command, bar, accepted, reason in session._chronology_command_outcomes:
            dispositions[source_ids.get(id(command), id(command))].append((bar, accepted, reason))
        for state in session.orders:
            states[source_ids.get(id(state.command), id(state.command))].append(state)
        dropped_ids = {id(command) for command in session._chronology_dropped_commands}
        rows = []
        for original, command in enumerate(commands):
            disposition = dispositions[id(command)].popleft() if dispositions[id(command)] else None
            state = states[id(command)].popleft() if states[id(command)] else None
            executed = disposition is not None
            if state is not None:
                status = {0: "WAITING_PARENT" if state.waiting_parent else
                           "POLICY_DISABLED" if getattr(state,'policy_disabled',False) else "ACTIVE",
                          1: "FILLED", 2: "CANCELED", 3: "REJECTED"}[state.status]
                if state.terminal_event == "liquidate":
                    status = "LIQUIDATED"
                elif state.terminal_event == "expire":
                    status = "EXPIRED"
            elif executed:
                status = "ACCEPTED" if disposition[1] else "REJECTED"
            elif id(command) in dropped_ids:
                status = "DROPPED_QUANTITY_PREFLIGHT"
            elif session.liquidated and command.timestamp <= getattr(session, "result_idx", session.idx)[-1]:
                status = "NOT_PROCESSED_ACCOUNT_LIQUIDATED"
            else:
                status = "OUTSIDE_TAPE"
            rows.append(dict(original_index=original, timestamp=command.timestamp,
                action=command.action.value, symbol=command.symbol, order_id=command.order_id,
                target_order_id=command.target_order_id, parent_order_id=command.parent_order_id,
                side=None if command.side is None else command.side.value,
                order_type=None if command.order_type is None else command.order_type.value,
                requested_qty=command.qty if command.portfolio_target is None else None, reduce_only=command.reduce_only,
                portfolio_target=None if command.portfolio_target is None else command.portfolio_target.to_metadata(),
                resolved_target_units=None if state is None else getattr(state,'target_units',None),
                resolved_side=None if state is None else state.command.side.value,
                group_id=command.group_id,close_group_on_flat_fill=command.close_group_on_flat_fill,
                strategy_id=command.strategy_id,
                owned_protection=None if command.owned_protection is None else command.owned_protection.to_metadata(),
                actual_fill_group=None if command.actual_fill_group is None else command.actual_fill_group.to_metadata(),
                working_qty=None if state is None else state.working_qty,
                fill_qty=0.0 if state is None else state.executed_qty,
                fill_price=0.0 if state is None else state.executed_price,
                fill_fee=0.0 if state is None else state.executed_fee,
                cancelled_qty=0.0 if state is None else getattr(state,'cancelled_qty',0.),
                command_outcome=("ACCEPTED" if disposition[1] else "REJECTED") if executed else status,
                lifecycle_order_status=status, status=state.status if state is not None else None,
                reject_code=state.reject_code if state is not None else disposition[2] if executed else 0))
            if rows[-1]["reject_code"] == 8:
                rows[-1]["reject_reason"] = "MIN_NOTIONAL_AT_ELIGIBLE_FILL_PRICE"
            if rows[-1]['reject_code']==9:
                rows[-1]['reject_reason']='ORDER_GROUP_CLOSED_AFTER_FLAT_EXIT'
            if rows[-1]['reject_code']==10:
                rows[-1]['reject_reason']='ADAPTIVE_GROUP_EXCLUSIVE_SYMBOL_CONFLICT'
            for code,reason in [(11,'STRATEGY_INVENTORY_LIFECYCLE_OWNER_CONFLICT'),
                (12,'OWNED_PROTECTION_POLICY_OR_LIFECYCLE_CONFLICT'),(13,'CAPACITY_FILL_BELOW_MINIMUM_QUANTITY')]:
                if rows[-1]['reject_code']==code:rows[-1]['reject_reason']=reason
            if rows[-1]["reject_code"] == REJECT_EXPIRED_REPLACEMENT:
                rows[-1]["reject_reason"] = "REPLACEMENT_EXPIRED_AT_INGRESS"
            if rows[-1]["reject_code"] == REJECT_FOK_INSUFFICIENT_QUANTITY:
                rows[-1]["reject_reason"] = "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
        metadata["chronological_command_outcomes_v1"] = pd.DataFrame(rows)
        if report_level in {"standard", "audit"}:
            metadata["command_report"] = pd.DataFrame(rows)
            metadata["order_report"] = metadata["command_report"]
    if report_level == "audit" and metadata["audit_sink"] not in {"none", "memory"}:
        _write_audit_tables(result)


def _write_audit_tables(result):
    """Render the same canonical fills returned to the caller, without replay."""
    metadata = result.metadata
    root = Path(metadata["audit_sink_path"])
    root.mkdir(parents=True, exist_ok=True)
    tables = dict(command_report=metadata["command_report"], order_events=metadata["chronology_lifecycle_v1"],
        fill_ledger=pd.DataFrame([dict(timestamp=fill.timestamp, symbol=fill.symbol,
            side=fill.side.value, qty=fill.qty, price=fill.price, fee=fill.fee,
            order_id=fill.order_id, metadata=dict(fill.metadata)) for fill in result.fills]))
    artifacts = {}
    for name, table in tables.items():
        suffix = "jsonl" if metadata["audit_sink"] == "jsonl" else "parquet"
        target = root / (name + "." + suffix)
        if suffix == "jsonl":
            with target.open("x") as stream:
                table.to_json(stream, orient="records", lines=True, date_format="iso")
        else:
            with target.open("xb") as stream:
                table.to_parquet(stream, index=False)
        artifacts[name] = str(target)
    metadata["audit_artifacts"] = dict(format=metadata["audit_sink"], **artifacts)
