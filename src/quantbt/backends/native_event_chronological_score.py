"""Scalar retention around the existing chronological financial owner."""
from __future__ import annotations

import numpy as np

from ..core.event_contracts import get_event_clock_contract
from ..core.orders import OrderAction, OrderActivationPolicy
from ._native_event_rust import resolve_native_event_backend
from .native_event_chronological_public import advance_static, static_metadata
from .native_event_chronological_tape import bind_commands, validate_native_scopes


def run_score(backend, *, idx, symbols, compiled, market_arrays, opens_arr,
              contract_sizes, leverages, fee_rates, initial, maint, slip,
              funding_enabled, trading_days, constraints):
    from .native_event import NativeEventScoreRequirements, _CHRONOLOGY_RUST_CAPABILITIES

    profile = backend.config.chronology
    contract_id=get_event_clock_contract(profile).contract_id
    profile.validate_market(idx, market_arrays, opens_arr)
    ordered, timing = bind_commands(chronology=profile, compiled=compiled, idx=idx)
    from ..core.order_group_policy import validate_fill_group_commands
    validate_fill_group_commands(ordered,profile,backend.config.native_backend,backend.config.reactive_runtime)
    numeric = [initial, maint, slip, *contract_sizes, *leverages, *fee_rates]
    if not np.isfinite(numeric).all() or np.any(fee_rates < 0):
        raise ValueError("chronological scalar account/execution inputs must be finite and valid")
    if isinstance(trading_days, bool) or int(trading_days) != trading_days or trading_days <= 0:
        raise ValueError("chronological scalar trading_days must be a positive integer")
    backend._runtime_safe_point()
    backend._runtime_limit("max_commands", len(ordered), "MAX_COMMANDS")
    backend._runtime_limit("max_orders", sum(command.action in (OrderAction.PLACE, OrderAction.REPLACE)
        for command in ordered), "MAX_ORDERS")
    required = {*_CHRONOLOGY_RUST_CAPABILITIES, "native_event_chronological_batch_v1",
        "native_event_v2_full_contract", "native_event_v2_multisymbol", "native_event_v2_funding",
        "native_event_v2_liquidation", "native_event_v2_cancel_all_oco", "native_event_v2_tif_expiry",
        "native_event_v2_relationships", "native_event_v2_quantity_preflight"}
    from ..core.event_chronology_contract import FOK_REPLACE_CAPABILITY, requires_fok_replace_capability
    if requires_fok_replace_capability(ordered):
        required.add(FOK_REPLACE_CAPABILITY)
    if any(command.activation_policy is not OrderActivationPolicy.IMMEDIATE for command in ordered):
        required.add("native_event_parent_outcomes_v1")
    selection = backend._runtime_route_selection(resolve_native_event_backend(
        requested=backend.config.native_backend, backend_policy=backend.config.backend_policy,
        workload_id='event_chronological_close_v5' if contract_id.endswith('v5_close_chronological') else "event_chronological_v4", execution_contract_id=contract_id,
        strategy_mode="static_commands", profile="score", bars=len(idx), symbol_count=len(symbols),
        required_capabilities=tuple(sorted(required))))
    if selection.resolved == "rust":
        from ._native_event_rust import _require_r1_extension
        validate_native_scopes(ordered, native_loader=_require_r1_extension)
    backend._record_runtime_route(selection)
    requirements = NativeEventScoreRequirements(need_trade_stats=True,
        need_context_fills=False, need_context_events=False, need_context_active_orders=False,
        need_context_positions=False, need_context_margin=False)
    owner = backend._create_reactive_session(backend_selection=selection,
        idx=idx, symbols=symbols, market_arrays=market_arrays, opens_arr=opens_arr,
        volumes_arr=np.zeros_like(opens_arr), constraints=constraints,
        contract_sizes=contract_sizes, leverages=leverages, fee_rates=fee_rates,
        initial_capital=initial, maintenance_ratio=maint, slippage=slip, use_funding=funding_enabled,
        event_contract=backend.config.execution_contract, chronology=profile,
        retain_terminal_orders=False, score_requirements=requirements)
    try:
        owner.online_score.trading_days = int(trading_days)
        advance_static(backend, owner=owner, selection=selection, compiled=compiled, ordered=ordered, idx=idx)
        owner.finalize_context_observability()
        result = backend._reactive_session_score_result(session=owner, symbol_list=symbols,
            leverages=leverages, requirements=requirements, trading_days=int(trading_days),
            metadata={**backend._backend_selection_metadata(selection), **static_metadata(selection, owner),
                "backend": "native_event", "engine": "event_v5_close_compiled_tape_scalar" if contract_id.endswith('v5_close_chronological') else "event_v4_compiled_tape_scalar",
                "execution_contract_id": contract_id,
                "report_level": "score", "compiled_tape_commands": len(ordered),
                "quantity_constraints":constraints.as_dict(),
                "compiled_tape_symbols": tuple(symbols), "compiled_tape_fingerprint": compiled.tape_fingerprint,
                "chronological_command_timing_fingerprint": timing, "use_funding": funding_enabled})
        return result
    except BaseException as error:
        error.quantbt_partial_owner = owner
        raise
