"""One-pass preparation for static native-event lifecycle command tapes."""

from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import json
from typing import Mapping, Sequence

import numpy as np
import pandas as pd

from ..core.event_contracts import reject_retired_event_contract
from ..core.funding_clock import FundingEventRates, funding_index, funding_mask
from ..core.constraints import quantize_signed_quantity
from ..core.quantity_request import quantize_requested_quantity_v2,REQUESTED_QUANTITY_RULE_V2,deferred_target_quantity
from ..core.event_chronology_contract import (
    ChronologicalOHLCV1,
    CHRONOLOGICAL_CONTRACT_IDS,
)
from ..core.instrument_contracts import compile_instrument_table
from ..core.instrument_registry_v2 import InstrumentRegistryV2
from ..core.market_calendar_v2 import PreparedMarketHandleV2, frame_funding_arrays
from ..core.order_compiler import (
    CompiledOrderCommandArrays, compile_order_commands, validate_v4_effective_labels,
)
from ..core.orders import OrderAction, OrderCommand
from ..core.preprocessor import (
    PreparedMarketArrays,
    align_series,
    build_event_market_arrays,
    market_data_signature,
    prepare_funding,
    validate_datetime,
)
from ..core.schema import AccountConfig, ExecutionConfig, InstrumentSpec
from ..planning import ExecutionPlan
from .models import (
    PreparationDiagnostics,
    PreparationKeys,
    PreparedAccount,
    PreparedCommandTape,
    PreparedInstruments,
    PreparedMarket,
    PreparedRun,
)


def _hash_parts(*parts) -> str:
    digest = hashlib.sha256()
    for part in parts:
        if isinstance(part, np.ndarray):
            array = np.ascontiguousarray(part)
            digest.update(str(array.dtype).encode("ascii"))
            digest.update(str(array.shape).encode("ascii"))
            digest.update(array.tobytes())
        else:
            digest.update(
                json.dumps(part, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
            )
    return digest.hexdigest()


def _per_symbol(value, symbols: tuple[str, ...], default: float) -> np.ndarray:
    if isinstance(value, Mapping):
        return np.asarray([float(value.get(symbol, default)) for symbol in symbols], dtype=np.float64)
    return np.full(len(symbols), float(value), dtype=np.float64)


def _instrument_map(instruments) -> dict[str, InstrumentSpec]:
    if instruments is None:
        return {}
    if isinstance(instruments, Mapping):
        return {str(symbol): spec for symbol, spec in instruments.items() if spec is not None}
    return {spec.symbol: spec for spec in instruments}


def _optional_value(value, symbol: str, fallback: float) -> float:
    if value is None:
        return float(fallback)
    if isinstance(value, Mapping):
        return float(value.get(symbol, fallback))
    return float(value)


def _resolved_instruments(
    symbols: tuple[str, ...],
    *,
    instruments,
    contract_size,
    qty_step=None,
    lot_size=None,
    slot_size=None,
    min_qty=None,
    min_notional=None,
) -> tuple[InstrumentSpec, ...]:
    source = _instrument_map(instruments)
    explicit_step = qty_step if qty_step is not None else (lot_size if lot_size is not None else slot_size)
    resolved = []
    for symbol in symbols:
        base = source.get(symbol) or InstrumentSpec(symbol=symbol)
        resolved.append(
            replace(
                base,
                contract_size=_optional_value(contract_size, symbol, base.contract_size),
                lot_size=_optional_value(explicit_step, symbol, base.lot_size),
                min_qty=_optional_value(min_qty, symbol, base.min_qty),
                min_notional=_optional_value(min_notional, symbol, base.min_notional),
            )
        )
    return tuple(resolved)


def _apply_quantity_preflight(
    *,
    index: pd.DatetimeIndex,
    commands: Sequence[OrderCommand],
    closes: np.ndarray,
    symbols: tuple[str, ...],
    table,
    defer_notional: bool = False,
) -> tuple[tuple[OrderCommand, ...], dict[str, object]]:
    notional_metadata = {"notional_deferred": True,"requested_quantity_rule":REQUESTED_QUANTITY_RULE_V2} if defer_notional else {}
    quantize=quantize_requested_quantity_v2 if defer_notional else quantize_signed_quantity
    constraints_enabled = bool(
        np.any(table.qty_step > 0.0)
        or np.any(table.min_qty > 0.0)
        or (not defer_notional and np.any(table.min_notional > 0.0))
    )
    if not constraints_enabled:
        return tuple(commands), {
            "changed_count": 0,
            "dropped_count": 0,
            "dropped_orders": [],
            **notional_metadata,
        }
    symbol_to_col = {symbol: col for col, symbol in enumerate(symbols)}
    index_ns = index.view("int64")
    changed = 0
    dropped: list[dict[str, object]] = []
    output: list[OrderCommand] = []
    for command_index, command in enumerate(commands):
        if defer_notional and deferred_target_quantity(command):
            output.append(command)
            continue
        if command.action not in {OrderAction.PLACE, OrderAction.REPLACE} or command.symbol is None:
            output.append(command)
            continue
        if command.symbol not in symbol_to_col:
            raise ValueError(f"command symbol {command.symbol!r} is not in symbols")
        col = symbol_to_col[command.symbol]
        if defer_notional:
            # Quantity-only preflight must not observe a future close.
            price = 1.0
        else:
            timestamp = pd.Timestamp(command.timestamp)
            timestamp = timestamp.tz_localize("UTC") if timestamp.tz is None else timestamp.tz_convert("UTC")
            bar = min(int(np.searchsorted(index_ns, timestamp.value, side="left")), len(index) - 1)
            price = float(command.price) if command.price is not None else float(closes[bar, col])
        quantity = abs(
            quantize(
                command.signed_qty,
                price,
                float(table.contract_size[col]),
                float(table.qty_step[col]),
                0.0 if defer_notional and command.reduce_only else float(table.min_qty[col]),
                0.0 if defer_notional else float(table.min_notional[col]),
            )
        )
        if quantity <= 0.0:
            dropped.append(
                {
                    "original_index": command_index,
                    "symbol": command.symbol,
                    "requested_qty": None if command.qty is None else float(command.qty),
                }
            )
            continue
        if command.qty is not None and (quantity!=float(command.qty) if defer_notional else abs(quantity-float(command.qty))>1e-12):
            changed += 1
            command = replace(
                command,
                qty=quantity,
                metadata={
                    **command.metadata,
                    "requested_qty": float(command.qty),
                    "quantity_quantized": True,
                },
            )
        output.append(command)
    return tuple(output), {
        "changed_count": changed,
        "dropped_count": len(dropped),
        "dropped_orders": dropped,
        **notional_metadata,
    }


def _primitive_command_tape(compiled: CompiledOrderCommandArrays) -> PreparedCommandTape:
    return PreparedCommandTape(
        symbols=tuple(compiled.symbols),
        id_values=tuple(compiled.id_values),
        command_ptr=compiled.command_ptr,
        command_bar=compiled.command_bar,
        command_action=compiled.command_action,
        command_symbol=compiled.command_symbol,
        command_side=compiled.command_side,
        command_type=compiled.command_type,
        command_qty=compiled.command_qty,
        command_price=compiled.command_price,
        command_trigger_price=compiled.command_trigger_price,
        command_tif=compiled.command_tif,
        command_reduce_only=compiled.command_reduce_only,
        command_order_id=compiled.command_order_id,
        command_target_order_id=compiled.command_target_order_id,
        command_parent_order_id=compiled.command_parent_order_id,
        command_group_id=compiled.command_group_id,
        command_oco_group_id=compiled.command_oco_group_id,
        command_activation=compiled.command_activation,
        command_expires_bar=compiled.command_expires_bar,
        original_index=compiled.original_index,
        fingerprint=compiled.tape_fingerprint,
    )


@dataclass(frozen=True, slots=True)
class NativeEventPreparation:
    prepared: PreparedRun
    effective_commands: tuple[OrderCommand, ...]
    quantity_preflight: Mapping[str, object]
    datetime_index: pd.DatetimeIndex
    compiled_commands: CompiledOrderCommandArrays
    legacy_market_arrays: object


def _requested_funding_mask(funding_rate, symbols, index):
    scheduled = funding_mask(index)
    masks = []
    explicit = False
    for symbol in symbols:
        value = funding_rate[symbol] if isinstance(funding_rate, dict) else funding_rate
        if isinstance(value, FundingEventRates):
            # prepare_funding has validated the exact timestamps and the schedule.
            timestamps = pd.DatetimeIndex(value.rates.index).sort_values()
            masks.append(index.isin(funding_index(timestamps, name="funding rate timestamps")))
            explicit = True
        else:
            masks.append(scheduled)
    if explicit and any(not np.array_equal(masks[0], mask) for mask in masks[1:]):
        raise NotImplementedError("current native execution lowering requires one shared funding event clock")
    return masks[0], explicit


def _bind_market_funding(rates, events, symbols, index, funding_rate, *, source, declared=False):
    if len(events) and events[0]:
        raise ValueError("funding event on first bar has no representable carried entitlement")
    has_events = bool(events.any())
    if not has_events and np.any(rates != 0.0):
        raise ValueError(f"{source} funding rates require an explicit event mask")
    if funding_rate is None:
        return rates, events

    requested = prepare_funding(funding_rate, list(symbols), index)
    aligned = np.ascontiguousarray(np.column_stack([requested[s] for s in symbols]), dtype=np.float64)
    scheduled, explicit = _requested_funding_mask(funding_rate, symbols, index)
    if has_events or declared:
        retained = np.where(events[:, None], rates, 0.0)
        proposed = np.where(scheduled[:, None], aligned, 0.0)
        if (explicit and not np.array_equal(events, scheduled)) or not np.array_equal(retained, proposed):
            raise ValueError(f"funding_rate conflicts with {source} funding rates or event times")
        return rates, events
    aligned.flags.writeable = False
    scheduled.flags.writeable = False
    return aligned, scheduled


def lower_event_market_view(view, index, *, chronology, funding_rate, use_funding):
    funding, events = view.funding_rates, view.funding_event_mask
    if chronology is not None and use_funding:
        funding, events = _bind_market_funding(
            funding, events, view.symbols, index, funding_rate,
            source="prepared", declared=view.funding_schedule_declared,
        )
    return PreparedMarketArrays(
        idx=index, symbols=view.symbols, closes=view.closes, highs=view.highs, lows=view.lows,
        funding=funding, is_funding_bar=events, signature=market_data_signature(index, list(view.symbols)),
        observed_close=view.observed, observed_hlc=view.observed,
    )


def build_event_market_with_funding(
    symbols, index, closes, highs, lows, *, funding_rate, use_funding, funding_frames=None,
):
    embedded = use_funding and funding_frames is not None and any(
        {"funding_rate", "funding", "funding_event_mask", "funding_event"}.intersection(frame.columns)
        for frame in funding_frames.values()
    )
    if not embedded:
        funding = prepare_funding(0.0 if not use_funding or funding_rate is None else funding_rate, list(symbols), index)
        market = build_event_market_arrays(list(symbols), index, closes, highs, lows, funding)
        if use_funding and funding_rate is not None:
            events, explicit = _requested_funding_mask(funding_rate, symbols, index)
            if explicit:
                events.flags.writeable = False
                market = replace(market, is_funding_bar=events)
        return market
    if any(not funding_frames[symbol].index.equals(index) for symbol in symbols):
        raise ValueError("chronological funding must use the exact market calendar")
    columns = [
        frame_funding_arrays(funding_frames[symbol], symbol, {name: name for name in funding_frames[symbol].columns})
        for symbol in symbols
    ]
    rates = np.column_stack([pair[0] for pair in columns])
    if not np.isfinite(rates).all():
        raise ValueError("frame funding rates must be finite")
    events = np.array(columns[0][1], dtype=np.bool_, copy=True)
    if any(not np.array_equal(events, mask) for _, mask in columns[1:]):
        raise NotImplementedError("current native execution lowering requires one shared funding event clock")
    declared = any(
        {"funding_event_mask", "funding_event"}.intersection(frame.columns) for frame in funding_frames.values()
    )
    rates, events = _bind_market_funding(
        rates, events, symbols, index, funding_rate, source="frame", declared=declared,
    )
    funding = {symbol: pd.Series(rates[:, col], index=index) for col, symbol in enumerate(symbols)}
    market = build_event_market_arrays(list(symbols), index, closes, highs, lows, funding)
    events.flags.writeable = False
    return replace(market, is_funding_bar=events)


def prepare_native_event_lifecycle(
    *,
    plan: ExecutionPlan,
    datetime_index,
    commands: Sequence[OrderCommand],
    closes,
    highs=None,
    lows=None,
    opens=None,
    volumes=None,
    funding_rate=None,
    funding_frames=None,
    symbols: Sequence[str] | None = None,
    instruments=None,
    contract_size=1.0,
    leverage=1.0,
    fee_rate=0.0,
    qty_step=None,
    lot_size=None,
    slot_size=None,
    min_qty=None,
    min_notional=None,
    account: AccountConfig,
    execution: ExecutionConfig,
    use_funding: bool = True,
    market_handle: PreparedMarketHandleV2 | None = None,
    instrument_registry: InstrumentRegistryV2 | None = None,
    calendar_contract: str = "legacy_v1",
    chronology: ChronologicalOHLCV1 | None = None,
) -> NativeEventPreparation:
    """Normalize and compile a static lifecycle request exactly once.

    Passing a V2 ``market_handle`` and ``instrument_registry`` selects the
    certified no-relabel/no-fill preparation path.  The default remains the
    historical compatibility contract for existing callers; using
    ``calendar_contract='exact_v2'`` without a handle is intentionally
    rejected so a source frame cannot be reconstructed from already-aligned
    legacy series by accident.

    The chronological V4 contract additionally requires its explicit profile
    and exact OHLC inputs; only minimum-notional checks are deferred to fills.
    """

    reject_retired_event_contract(plan.contract_id)
    if chronology is not None and not isinstance(chronology, ChronologicalOHLCV1):
        raise TypeError("chronology must be a ChronologicalOHLCV1 profile")
    if (plan.contract_id in CHRONOLOGICAL_CONTRACT_IDS) != (chronology is not None):
        raise ValueError(
            "a chronological clock and its explicit chronology profile must be supplied together"
        )
    contract_mode = str(calendar_contract).lower().strip()
    if contract_mode not in {"legacy_v1", "exact_v2"}:
        raise ValueError("calendar_contract must be legacy_v1 or exact_v2")
    if contract_mode == "exact_v2" and market_handle is None:
        raise ValueError(
            "calendar_contract='exact_v2' requires a PreparedMarketHandleV2; "
            "call QuantBTEndpoint.prepare_market(...) before lifecycle preparation"
        )
    if (market_handle is None) != (instrument_registry is None):
        raise ValueError("V2 native-event preparation requires market_handle and instrument_registry together")

    if market_handle is not None:
        instrument_registry.validate_execution(market_handle, use_funding=use_funding)
        if instrument_registry.canonical_binding is not None:
            from ..contracts._shared import ContractError

            settlement = instrument_registry.canonical_binding.definitions[0].units.settlement_asset
            if account.base_currency != settlement:
                raise ContractError("ACCOUNT_NUMERAIRE_MISMATCH", "account.base_currency", "canonical linear account must use the declared settlement asset; FX is not implicit")
            if execution.allow_partial_fill:
                raise ContractError("VOLUME_UNIT_CONVERSION_REQUIRED", "execution.allow_partial_fill", "canonical legacy lowering has no certified base-volume to contract-capacity conversion")
        view = market_handle.execution_view()
        symbol_values = tuple(symbols or view.symbols)
        if symbol_values != view.symbols or symbol_values != instrument_registry.symbols:
            raise ValueError(
                "V2 native-event symbols must match the normalized prepared market/registry order"
            )
        index = pd.to_datetime(view.timestamps_ns, utc=True)
        # The V2 path passes the handle-owned arrays directly into the native
        # lifecycle runner.  Do not construct compatibility pandas Series that
        # would never be consumed by this preparation or execution route.
        market_arrays = lower_event_market_view(
            view, index, chronology=chronology, funding_rate=funding_rate, use_funding=use_funding,
        )
        opens_array = view.opens
        volumes_array = view.volumes
    else:
        index = (
            pd.DatetimeIndex(pd.to_datetime(datetime_index, utc=True)).as_unit("ns")
            if chronology is not None
            else validate_datetime(datetime_index)
        )
        if len(index) == 0:
            raise ValueError("native-event preparation requires at least one market bar")
        symbol_values = tuple(symbols or closes.keys())
        if not symbol_values:
            raise ValueError("native-event preparation requires symbols")
        if chronology is not None:
            if opens is None:
                raise ValueError("event_lifecycle_v4_chronological requires explicit open prices")
            chronology.validate_source(index, symbol_values, closes, highs, lows, opens)
        market_arrays = build_event_market_with_funding(
            symbol_values, index, closes, highs, lows, funding_rate=funding_rate, use_funding=use_funding,
            funding_frames=funding_frames if chronology is not None else None,
        )
        if opens is None:
            opens_array = np.ascontiguousarray(market_arrays.closes, dtype=np.float64)
        else:
            open_map = align_series(opens, list(symbol_values), index)
            opens_array = np.ascontiguousarray(
                np.column_stack([open_map[symbol].to_numpy(dtype=np.float64) for symbol in symbol_values])
            )
        if volumes is None:
            volumes_array = np.zeros_like(market_arrays.closes)
        else:
            volume_map = align_series(volumes, list(symbol_values), index, fill_val=0.0)
            volumes_array = np.ascontiguousarray(
                np.column_stack([volume_map[symbol].fillna(0.0).to_numpy(dtype=np.float64) for symbol in symbol_values])
            )
    if chronology is not None:
        if opens_array is None:
            raise ValueError("event_lifecycle_v4_chronological requires explicit open prices")
        if np.asarray(chronology.opening_ns).shape != (len(index),):
            raise ValueError("chronology opening_ns must match the market calendar shape")
        chronology.validate_market(index, market_arrays, opens_array)
        validate_v4_effective_labels(chronology, index, commands)
        for command in commands:
            chronology.validate_expiry(index, command)
    timestamps_ns = np.ascontiguousarray(index.view("int64"), dtype=np.int64)
    market_fingerprint = _hash_parts(
        plan.market_layout.value,
        symbol_values,
        timestamps_ns,
        opens_array,
        market_arrays.highs,
        market_arrays.lows,
        market_arrays.closes,
        volumes_array,
        market_arrays.funding,
        market_arrays.is_funding_bar,
        *((market_arrays.observed_close,) if market_arrays.observed_close is not None else ()),
    )
    market = PreparedMarket(
        timestamps_ns=timestamps_ns,
        symbols=symbol_values,
        opens=opens_array,
        highs=market_arrays.highs,
        lows=market_arrays.lows,
        closes=market_arrays.closes,
        volumes=volumes_array,
        funding_rates=market_arrays.funding,
        funding_event_mask=market_arrays.is_funding_bar,
        fingerprint=market_fingerprint,
        observed_close=market_arrays.observed_close,
    )

    if instrument_registry is not None:
        table = instrument_registry.prepared_table()
        registry_arrays = instrument_registry.arrays()
        leverages = registry_arrays["leverage"]
        fee_rates = registry_arrays["fee_rate"]
    else:
        specs = _resolved_instruments(
            symbol_values,
            instruments=instruments,
            contract_size=contract_size,
            qty_step=qty_step,
            lot_size=lot_size,
            slot_size=slot_size,
            min_qty=min_qty,
            min_notional=min_notional,
        )
        table = compile_instrument_table(symbol_values, specs)
        leverages = _per_symbol(leverage, symbol_values, account.leverage)
        fee_rates = _per_symbol(fee_rate, symbol_values, 0.0)
    instrument_fingerprint = _hash_parts(table.fingerprint, leverages, fee_rates)
    prepared_instruments = PreparedInstruments(
        table=table,
        leverages=leverages,
        fee_rates=fee_rates,
        fingerprint=instrument_fingerprint,
    )

    if instrument_registry is not None and instrument_registry.canonical_binding is not None:
        from ..contracts.legacy_validation import validate_canonical_commands

        commands = validate_canonical_commands(commands, instrument_registry)
    from ..core.venue_command import VenueExecutionCheck
    VenueExecutionCheck(index, chronology, account, execution, symbol_values,
                        table.contract_size, table, ticks=table.tick_size).validate(commands)
    effective_commands, preflight = _apply_quantity_preflight(
        index=index,
        commands=commands,
        closes=market.closes,
        symbols=symbol_values,
        table=table,
        defer_notional=chronology is not None,
    )
    compiled = compile_order_commands(
        idx=index,
        commands=effective_commands,
        symbol_to_col={symbol: col for col, symbol in enumerate(symbol_values)},
    )
    command_tape = _primitive_command_tape(compiled)
    account_fingerprint = _hash_parts(
        account.initial_capital,
        account.maintenance_ratio,
        execution.slippage_rate,
        bool(use_funding),
        leverages,
        fee_rates,
    )
    if chronology is not None:
        from ..contracts.requested_quantity import QUANTITY_AMENDMENT_RULE_V1
        account_fingerprint = _hash_parts(account_fingerprint, chronology.fingerprint,REQUESTED_QUANTITY_RULE_V2,QUANTITY_AMENDMENT_RULE_V1)
    prepared_account = PreparedAccount(
        initial_capital=float(account.initial_capital),
        maintenance_ratio=float(account.maintenance_ratio),
        slippage_rate=float(execution.slippage_rate),
        use_funding=bool(use_funding),
        fingerprint=account_fingerprint,
    )
    combined = _hash_parts(
        plan.plan_fingerprint,
        market_fingerprint,
        instrument_fingerprint,
        command_tape.fingerprint,
        account_fingerprint,
    )
    keys = PreparationKeys(
        plan=plan.plan_fingerprint,
        market=market_fingerprint,
        instruments=instrument_fingerprint,
        commands=command_tape.fingerprint,
        account=account_fingerprint,
        combined=combined,
    )
    diagnostics = PreparationDiagnostics(
        market_bytes=sum(
            array.nbytes
            for array in (
                market.timestamps_ns,
                market.opens,
                market.highs,
                market.lows,
                market.closes,
                market.volumes,
                market.funding_rates,
                market.funding_event_mask,
            )
        ),
        instrument_bytes=sum(
            getattr(table, name).nbytes
            for name in (
                "symbol_code", "venue_code", "contract_type", "tick_size", "qty_step",
                "min_qty", "max_qty", "min_notional", "contract_size", "price_scale",
                "qty_scale", "settlement_code", "fee_model_id", "margin_model_id",
            )
        ) + leverages.nbytes + fee_rates.nbytes,
        command_bytes=sum(array.nbytes for array in command_tape.arrays()),
    )
    prepared = PreparedRun(
        plan=plan,
        market=market,
        instruments=prepared_instruments,
        account=prepared_account,
        command_tape=command_tape,
        keys=keys,
        diagnostics=diagnostics,
    )
    return NativeEventPreparation(
        prepared=prepared,
        effective_commands=effective_commands,
        quantity_preflight=preflight,
        datetime_index=index,
        compiled_commands=compiled,
        legacy_market_arrays=market_arrays,
    )


__all__ = ["NativeEventPreparation", "prepare_native_event_lifecycle"]
