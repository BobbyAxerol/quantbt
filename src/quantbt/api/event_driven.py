"""Plan, prepare, execute, and adapt native-event lifecycle requests once."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import os
from typing import Sequence

from ..backends.native_event import NativeEventBackend, NativeEventConfig, _CHRONOLOGY_RUST_CAPABILITIES
from ..core.event_contracts import require_active_event_clock_contract
from ..core.event_chronology_contract import ChronologicalOHLCV1, CHRONOLOGICAL_CONTRACT_IDS
from ..core.constraints import QuantityConstraints
from ..core.instrument_registry_v2 import InstrumentRegistryV2
from ..core.market_calendar_v2 import PreparedMarketHandleV2
from ..core.orders import OrderCommand
from ..core.schema import AccountConfig, ExecutionConfig
from ..core.runtime_governance import RuntimeBudgetV1
from ..planning import (
    BacktestRequest,
    RunProfile,
    StrategyMode,
    WorkloadClass,
    resolve_execution_plan,
)
from ..preparation import NativeEventPreparation, prepare_native_event_lifecycle


@dataclass(frozen=True, slots=True)
class NativeEventLifecycleOutcome:
    result: object
    engine: NativeEventBackend
    preparation: NativeEventPreparation


def _profile(report_level: str) -> RunProfile:
    value = str(report_level or "audit").lower().strip()
    aliases = {
        "full": "audit",
        "debug": "audit",
        "research": "standard",
        "optimizer": "score",
        "scoring": "score",
    }
    return RunProfile(aliases.get(value, value))


def execute_native_event_lifecycle(
    *,
    datetime_index,
    commands: Sequence[OrderCommand],
    closes,
    highs,
    lows,
    opens,
    volumes,
    symbols,
    account: AccountConfig,
    execution: ExecutionConfig,
    native_backend: str | None,
    backend_policy: str | None,
    execution_contract,
    report_level: str,
    audit_sink: str,
    audit_sink_path: str | None,
    funding_rate,
    use_funding: bool,
    contract_size,
    leverage,
    fee_rate,
    instruments,
    qty_step,
    lot_size,
    slot_size,
    min_qty,
    min_notional,
    native_static_abi: str = "0.5",
    diagnostics: bool = False,
    market_handle: PreparedMarketHandleV2 | None = None,
    instrument_registry: InstrumentRegistryV2 | None = None,
    calendar_contract: str = "legacy_v1",
    runtime_budget: RuntimeBudgetV1 | None = None,
    shadow_evidence_dir: str | None = None,
    native_order_ambiguity_capture_limit: int | None = None,
    funding_frames=None,
) -> NativeEventLifecycleOutcome:
    """Execute the P1 static-command compatibility route.

    Planning and all pandas normalization happen before backend construction.
    The current public-result adapter remains the P0 implementation so report,
    trace, and metadata behavior stay exact while P1 ownership migrates.
    """

    from ..core.order_ambiguity import (
        native_order_ambiguity_request_metadata,
        validate_native_order_ambiguity_limit,
    )

    validate_native_order_ambiguity_limit(native_order_ambiguity_capture_limit)
    from ..core.liquidation_closeout import require_closeout_support
    require_closeout_support(account.liquidation_execution,
        chronology=execution_contract,native_backend=native_backend)
    from ..core.owned_protection import expand_owned_brackets
    commands=expand_owned_brackets(commands)
    if (native_order_ambiguity_capture_limit is not None
            and str(native_backend or os.environ.get("QUANTBT_NATIVE_BACKEND", "auto")).lower().strip()
            not in {"auto", "rust"}):
        raise NotImplementedError("native order ambiguity capture requires the resolved Rust backend")
    requested_calendar_contract = str(calendar_contract).lower().strip()
    if requested_calendar_contract not in {"legacy_v1", "exact_v2"}:
        raise ValueError("calendar_contract must be legacy_v1 or exact_v2")
    # A V2 prepared market can only be consumed through its exact clock. This
    # keeps direct callers consistent with the endpoint adapter and avoids a
    # misleading legacy label on a no-relabel execution.
    resolved_calendar_contract = "exact_v2" if market_handle is not None else requested_calendar_contract
    symbol_values = tuple(symbols)
    clock = require_active_event_clock_contract(execution_contract or "event_lifecycle_v2_next_bar_close")
    chronology = execution_contract if isinstance(execution_contract, ChronologicalOHLCV1) else None
    if clock.contract_id in CHRONOLOGICAL_CONTRACT_IDS:
        if chronology is None:
            raise ValueError("V4 requires a ChronologicalOHLCV1 request")
        if str(native_backend or os.environ.get("QUANTBT_NATIVE_BACKEND", "auto")).lower().strip() == "replay_certified":
            raise NotImplementedError("chronological V4 does not support replay-certified execution")
    requested_backend = str(native_backend or "auto").lower().strip()
    # Declare the complete static-command capability shape for every backend
    # request. Stage-B ``auto`` must validate the same contract as an
    # explicit Rust request before it can promote a route.
    required = (
        "native_event_v2_full_contract",
        "native_event_v2_multisymbol",
        "native_event_v2_funding",
        "native_event_v2_liquidation",
        "native_event_v2_cancel_all_oco",
        "native_event_v2_tif_expiry",
        "native_event_v2_relationships",
        "native_event_v2_quantity_preflight",
    )
    if chronology is not None:
        required += _CHRONOLOGY_RUST_CAPABILITIES + ("native_event_chronological_batch_v1",)
        from ..core.event_chronology_contract import FOK_REPLACE_CAPABILITY, requires_fok_replace_capability
        if requires_fok_replace_capability(commands):
            required += (FOK_REPLACE_CAPABILITY,)
    profile = _profile(report_level)
    request = BacktestRequest(
        endpoint_mode="orders",
        input_mode="orders",
        requested_backend=requested_backend,
        backend_policy=backend_policy or "certified_only",
        execution_contract_id=clock.contract_id,
        strategy_mode=StrategyMode.STATIC_COMMANDS,
        workload=WorkloadClass.STATIC_COMMAND_TAPE,
        profile=profile,
        report_level=profile.value,
        audit_sink=str(audit_sink),
        symbols=symbol_values,
        command_count=len(commands),
        bars=len(datetime_index),
        trace_requested=profile is RunProfile.AUDIT,
        # The stable facade always returns BacktestResultV2. Internal score
        # sessions set this false and retain scalar counters only.
        public_result=True,
        required_capabilities=required,
        metadata=(
            (() if chronology is None else (("chronology_profile_fingerprint", chronology.fingerprint),))
            + (() if account.liquidation_execution is None else
               (("liquidation_execution_fingerprint",account.liquidation_execution.identity),))
            + tuple(native_order_ambiguity_request_metadata(native_order_ambiguity_capture_limit).items())
        ),
    )
    plan = resolve_execution_plan(request)
    if native_order_ambiguity_capture_limit is not None and plan.backend.value != "rust":
        raise NotImplementedError("native order ambiguity capture requires the resolved Rust backend")
    preparation = prepare_native_event_lifecycle(
        plan=plan,
        datetime_index=datetime_index,
        commands=commands,
        closes=closes,
        highs=highs,
        lows=lows,
        opens=opens,
        volumes=volumes,
        funding_rate=funding_rate,
        funding_frames=funding_frames,
        symbols=symbol_values,
        instruments=instruments,
        contract_size=contract_size,
        leverage=account.leverage if leverage is None else leverage,
        fee_rate=fee_rate,
        qty_step=qty_step,
        lot_size=lot_size,
        slot_size=slot_size,
        min_qty=min_qty,
        min_notional=min_notional,
        account=account,
        execution=execution,
        use_funding=use_funding,
        market_handle=market_handle,
        instrument_registry=instrument_registry,
        calendar_contract=resolved_calendar_contract,
        chronology=chronology,
    )
    engine = NativeEventBackend(
        NativeEventConfig(
            account=account,
            execution=execution,
            fee_rate=fee_rate,
            use_funding=use_funding,
            report_level=profile.value,
            audit_sink=audit_sink,
            audit_sink_path=audit_sink_path,
            native_backend=plan.backend.value,
            backend_policy=plan.backend_policy,
            execution_contract=chronology or clock,
            native_static_abi=native_static_abi,
            native_order_ambiguity_capture_limit=native_order_ambiguity_capture_limit,
            diagnostics=diagnostics,
            runtime_budget=runtime_budget or RuntimeBudgetV1(),
            shadow_evidence_dir=shadow_evidence_dir,
        )
    )
    result = engine.run_order_commands(
        datetime_index=preparation.datetime_index,
        commands=preparation.effective_commands,
        closes=closes,
        highs=highs,
        lows=lows,
        opens=opens,
        _prepared_opens_arr=preparation.prepared.market.opens,
        _prepared_contract_sizes=preparation.prepared.instruments.table.contract_size,
        _prepared_tick_sizes=preparation.prepared.instruments.table.tick_size,
        _prepared_leverages=preparation.prepared.instruments.leverages,
        _prepared_fee_rates=preparation.prepared.instruments.fee_rates,
        _prepared_quantity_constraints=(None if chronology is None else QuantityConstraints(
            symbols=symbol_values, qty_step=preparation.prepared.instruments.table.qty_step,
            min_qty=preparation.prepared.instruments.table.min_qty,
            min_notional=preparation.prepared.instruments.table.min_notional)),
        funding_rate=funding_rate,
        contract_size=contract_size,
        leverage=leverage,
        fee_rate=fee_rate,
        symbols=list(symbol_values),
        market_arrays=preparation.legacy_market_arrays,
        compiled_commands=preparation.compiled_commands,
        # Quantity constraints were already applied once by preparation.
        instruments=None,
        qty_step=None,
        lot_size=None,
        slot_size=None,
        min_qty=None,
        min_notional=None,
        report_level=profile.value,
        audit_sink=audit_sink,
        audit_sink_path=audit_sink_path,
        execution_contract=chronology or clock,
        diagnostics_enabled=diagnostics,
    )
    result.metadata.update(
        {
            "execution_plan_v1": plan.to_dict(),
            "execution_plan_fingerprint": plan.plan_fingerprint,
            "output_projection_fingerprint": plan.projection_fingerprint,
            "prepared_run_keys_v1": asdict(preparation.prepared.keys),
            "preparation_diagnostics_v1": asdict(preparation.prepared.diagnostics),
            "calendar_contract": resolved_calendar_contract,
            "calendar_contract_requested": requested_calendar_contract,
            "calendar_contract_resolved": resolved_calendar_contract,
            "prepared_market_v2": None if market_handle is None else market_handle.metadata(),
            "instrument_registry_v2": None if instrument_registry is None else instrument_registry.metadata(),
            "instrument_constraints_requested": {
                "contract_size": contract_size,
                "leverage": leverage,
                "fee_rate": fee_rate,
                "qty_step": qty_step,
                "lot_size": lot_size,
                "slot_size": slot_size,
                "min_qty": min_qty,
                "min_notional": min_notional,
            },
            "instrument_constraints_resolved": {
                symbol: {
                    "contract_size": float(preparation.prepared.instruments.table.contract_size[col]),
                    "leverage": float(preparation.prepared.instruments.leverages[col]),
                    "fee_rate": float(preparation.prepared.instruments.fee_rates[col]),
                    "qty_step": float(preparation.prepared.instruments.table.qty_step[col]),
                    "min_qty": float(preparation.prepared.instruments.table.min_qty[col]),
                    "min_notional": float(preparation.prepared.instruments.table.min_notional[col]),
                }
                for col, symbol in enumerate(symbol_values)
            },
            "quantity_constraints": {
                symbol: {
                    "qty_step": float(preparation.prepared.instruments.table.qty_step[col]),
                    "lot_size": float(preparation.prepared.instruments.table.qty_step[col]),
                    "min_qty": float(preparation.prepared.instruments.table.min_qty[col]),
                    "min_notional": float(preparation.prepared.instruments.table.min_notional[col]),
                }
                for col, symbol in enumerate(symbol_values)
            },
            "quantity_preflight": dict(preparation.quantity_preflight),
            "p1_execution_route": "plan_prepare_legacy_public_adapter_v1",
            "native_event_backend_requested": requested_backend,
            "native_event_backend_resolved": plan.backend.value,
            "native_event_promotion_v1": {
                "backend_policy": plan.backend_policy,
                "reason": plan.promotion_reason,
                "table_version": plan.promotion_table_version,
                "rule_id": plan.promotion_rule_id,
                "minimum_bars": plan.promotion_minimum_bars,
                "fingerprint": plan.promotion_fingerprint,
            },
        }
    )
    return NativeEventLifecycleOutcome(result=result, engine=engine, preparation=preparation)


__all__ = ["NativeEventLifecycleOutcome", "execute_native_event_lifecycle"]
