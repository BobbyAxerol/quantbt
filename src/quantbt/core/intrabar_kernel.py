"""
Fast Numba kernels for Phase 31 intrabar execution contracts.

The public Python reference oracle remains the readability source of truth.
This module mirrors that state machine with primitive arrays only: no Python
objects are created inside hot loops, and sparse fills are generated only by an
optional deterministic second pass.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Sequence

import numpy as np
import pandas as pd
from numba import njit
from numba.extending import register_jitable

from .equity_accumulation import post_fill
from .execution_contract import (
    EntryMarginPolicy,
    ExecutionContract,
    IntrabarSameBarPolicy,
    TakeProfitGapPolicy,
)
from .intrabar_reference import IntrabarFill, IntrabarFillReason, IntrabarIntentTape, IntrabarLevelMode, IntrabarSizingMode, _validate_intrabar_contract_supported
from .intrabar_session import EntryPositionPolicy, IntrabarSessionTape, ProtectiveExitReentryPolicy, SessionCounterBasis, SessionExecutionPolicy
from .market_tape import PreparedMarketTape
from .schema import AccountConfig
from .quantity_lattice import below_grid_minimum, grid_notional
from .price_offset import offset_price
from .intrabar_primitives import _tick_value
from .intrabar_ordered_numba import _signed_grid_value, _notional, _snap_protective_touch_numba, _ordered_boundary_impl
from .quantity_request import requested_quantity_metadata


LEVEL_ABSOLUTE_PRICE = 1
LEVEL_PRICE_DISTANCE = 2
LEVEL_PERCENT_DISTANCE = 3

SAME_BAR_CONSERVATIVE = 1
SAME_BAR_STOP_FIRST = 2
SAME_BAR_TP_FIRST = 3
SAME_BAR_OHLC_PATH = 4
SAME_BAR_OLHC_PATH = 5
SAME_BAR_REJECT_AMBIGUOUS = 6

TP_LIMIT_CONSERVATIVE = 1
TP_OPEN_PRICE_IMPROVEMENT = 2

FILL_ENTRY = 1
FILL_TECHNICAL_EXIT = 2
FILL_REVERSAL_EXIT = 3
FILL_REVERSAL_ENTRY = 4
FILL_STOP_LOSS = 5
FILL_TAKE_PROFIT = 6
FILL_LIQUIDATION = 7
FILL_FINAL_CLOSE = 8
FILL_SESSION_FORCED_EXIT = 9

FLAG_ENTRY_FILLED = 1 << 0
FLAG_EXIT_FILLED = 1 << 1
FLAG_STOP_FILLED = 1 << 2
FLAG_TP_FILLED = 1 << 3
FLAG_TECH_EXIT = 1 << 4
FLAG_REVERSAL = 1 << 5
FLAG_AMBIGUOUS = 1 << 6
FLAG_FUNDING = 1 << 7
FLAG_LIQUIDATION = 1 << 8
FLAG_REJECTED = 1 << 9
FLAG_ENTRY_SUPPRESSED = 1 << 10
FLAG_SESSION_RESET = 1 << 11
FLAG_SESSION_FORCED_EXIT = 1 << 12
FLAG_ENTRY_WINDOW_BLOCKED = 1 << 13
FLAG_ENTRY_QUOTA_BLOCKED = 1 << 14
FLAG_FLAT_ONLY_BLOCKED = 1 << 15
FLAG_STALE_SESSION_SIGNAL = 1 << 16
FLAG_PROTECTIVE_REENTRY_BLOCKED = 1 << 17

SIZING_UNITS = 1
SIZING_FIXED_NOTIONAL = 2
SIZING_PCT_EQUITY = 3
SIZING_RISK_PER_TRADE = 4

BAR_TS_CLOSE = 1
BAR_TS_OPEN = 2

SESSION_ENTRY_CURRENT = 1
SESSION_ENTRY_FLAT_ONLY = 2
SESSION_ENTRY_REVERSE = 3

SESSION_COUNTER_FILLED = 1
SESSION_COUNTER_ACCEPTED = 2

SESSION_REENTRY_ALLOW = 1
SESSION_REENTRY_SUPPRESS_SIGNAL_BAR = 2


@dataclass(frozen=True)
class NativeIntrabarKernelResult:
    equity: pd.Series
    position: pd.Series
    average_entry: pd.Series
    active_stop: pd.Series
    active_take_profit: pd.Series
    fees: pd.Series
    funding: pd.Series
    event_flags: pd.Series
    initial_margin: pd.Series
    maintenance_margin: pd.Series
    fills: tuple[IntrabarFill, ...] = ()
    fills_report: pd.DataFrame = field(default_factory=pd.DataFrame)
    ambiguity_count: int = 0
    rejected_count: int = 0
    fill_count: int = 0
    liquidated: bool = False
    liquidation_bar: int = -1
    report_level: str = "standard"
    metadata: Dict = field(default_factory=dict)


@dataclass(frozen=True)
class FillReplayTape:
    bar_index: np.ndarray
    sequence: np.ndarray
    side: np.ndarray
    qty: np.ndarray
    price: np.ndarray
    fee: np.ndarray
    reason: np.ndarray

    @classmethod
    def from_frame(cls, frame: pd.DataFrame, *, fee_rate: float = 0.0, contract_size: float = 1.0) -> "FillReplayTape":
        required = {"bar_index", "side", "qty", "price"}
        missing = sorted(required - set(frame.columns))
        if missing:
            raise ValueError(f"fill replay frame is missing columns {missing}")
        sequence = frame["sequence"] if "sequence" in frame else pd.Series(np.arange(len(frame)), index=frame.index)
        price = pd.to_numeric(frame["price"], errors="raise").to_numpy(dtype=np.float64)
        qty = pd.to_numeric(frame["qty"], errors="raise").to_numpy(dtype=np.float64)
        if "fee" in frame:
            fee = pd.to_numeric(frame["fee"], errors="raise").to_numpy(dtype=np.float64)
        else:
            fee = np.abs(qty) * price * float(contract_size) * float(fee_rate)
        reason = _reason_series_to_codes(frame["reason"]) if "reason" in frame else np.zeros(len(frame), dtype=np.int16)
        return cls(
            bar_index=np.ascontiguousarray(pd.to_numeric(frame["bar_index"], errors="raise").to_numpy(dtype=np.int64)),
            sequence=np.ascontiguousarray(pd.to_numeric(sequence, errors="raise").to_numpy(dtype=np.int64)),
            side=np.ascontiguousarray(np.sign(pd.to_numeric(frame["side"], errors="raise").to_numpy(dtype=np.float64)).astype(np.int8)),
            qty=np.ascontiguousarray(qty, dtype=np.float64),
            price=np.ascontiguousarray(price, dtype=np.float64),
            fee=np.ascontiguousarray(fee, dtype=np.float64),
            reason=np.ascontiguousarray(reason, dtype=np.int16),
        )


@dataclass(frozen=True)
class NativeFillReplayResult:
    equity: pd.Series
    position: pd.Series
    fees: pd.Series
    event_flags: pd.Series
    fill_count: int
    metadata: Dict = field(default_factory=dict)


def run_intrabar_kernel(
    *,
    tape: PreparedMarketTape,
    intent: IntrabarIntentTape,
    account: AccountConfig,
    contract: Optional[ExecutionContract] = None,
    fee_rate: float = 0.0,
    slippage_rate: float = 0.0,
    contract_size: float = 1.0,
    sizing_mode: IntrabarSizingMode | str = IntrabarSizingMode.UNITS,
    fixed_notional: float = 0.0,
    equity_fraction: float = 0.0,
    risk_fraction: float = 0.0,
    qty_step: float = 0.0,
    min_qty: float = 0.0,
    min_notional: float = 0.0,
    tick_size: float = 0.0,
    report_level: str = "standard",
) -> NativeIntrabarKernelResult:
    """
    Run the fast single-symbol `intrabar_bracket_v1` Numba kernel.

    `report_level="audit"` triggers the second pass and materializes sparse
    fills. `minimal` and `standard` keep fill accounting as counters/flags only.
    """
    if intent.multi_tp is not None:
        raise NotImplementedError(
            "run_intrabar_kernel multi_tp financial execution is not implemented for Numba"
        )
    from .portfolio_validation import validate_gross_cross_account
    validate_gross_cross_account(account, allow_margin_buffer=True)
    if tape.n_symbols != 1:
        raise NotImplementedError("intrabar fast kernel v1 supports exactly one symbol")
    if len(intent.entry_side) != tape.n_bars:
        raise ValueError("intent length must match market tape length")
    if fee_rate < 0.0 or slippage_rate < 0.0:
        raise ValueError("fee_rate and slippage_rate must be >= 0")
    level = _normalize_report_level(report_level)
    contract = contract or ExecutionContract.intrabar_bracket()
    if contract.engine_id not in {"intrabar_bracket_v1", "intrabar_bracket_chronological_v1"}:
        raise ValueError("run_intrabar_kernel requires intrabar_bracket_v1 contract")
    _validate_intrabar_contract_supported(contract)
    if contract.same_bar_policy is IntrabarSameBarPolicy.REJECT_AMBIGUOUS:
        raise NotImplementedError("fast intrabar kernel v1 does not support REJECT_AMBIGUOUS; use the reference oracle for debug rejection")
    sizing_mode_value = IntrabarSizingMode(sizing_mode)

    arrays = _run_intrabar_pass(
        record_fills=False,
        fill_capacity=1,
        tape=tape,
        intent=intent,
        account=account,
        contract=contract,
        fee_rate=fee_rate,
        slippage_rate=slippage_rate,
        contract_size=contract_size,
        sizing_mode=sizing_mode_value,
        fixed_notional=fixed_notional,
        equity_fraction=equity_fraction,
        risk_fraction=risk_fraction,
        qty_step=qty_step,
        min_qty=min_qty,
        min_notional=min_notional,
        tick_size=tick_size,
    )
    (
        equity,
        position,
        avg_entry,
        active_stop,
        active_tp,
        fees,
        funding,
        flags,
        initial_margin,
        maintenance_margin,
        fill_count,
        ambiguity_count,
        rejected_count,
        liquidated,
        liquidation_bar,
        _fill_bar,
        _fill_seq,
        _fill_side,
        _fill_qty,
        _fill_price,
        _fill_fee,
        _fill_reason,
        _outcome_fill_facts,
        _outcome_event_facts,
    ) = arrays

    fills: tuple[IntrabarFill, ...] = ()
    fills_report = pd.DataFrame()
    if level == "audit":
        audit = _run_intrabar_pass(
            record_fills=True,
            fill_capacity=int(fill_count),
            tape=tape,
            intent=intent,
            account=account,
            contract=contract,
            fee_rate=fee_rate,
            slippage_rate=slippage_rate,
            contract_size=contract_size,
            sizing_mode=sizing_mode_value,
            fixed_notional=fixed_notional,
            equity_fraction=equity_fraction,
            risk_fraction=risk_fraction,
            qty_step=qty_step,
            min_qty=min_qty,
            min_notional=min_notional,
            tick_size=tick_size,
        )
        _assert_intrabar_audit_parity(arrays, audit)
        fills = _materialize_intrabar_fills(
            timestamps_ns=tape.timestamps_ns,
            fill_bar=audit[15],
            fill_seq=audit[16],
            fill_side=audit[17],
            fill_qty=audit[18],
            fill_price=audit[19],
            fill_fee=audit[20],
            fill_reason=audit[21],
            fill_count=int(fill_count),
        )
        fills_report = _fills_to_report(fills)

    idx = pd.DatetimeIndex(pd.to_datetime(tape.timestamps_ns, utc=True))
    symbol = tape.symbols[0]
    metadata = {
        "engine": "intrabar_bracket_v1",
        **requested_quantity_metadata(contract),
        "engine_id": contract.engine_id,
        "backend": "native_intrabar",
        "backend_alias": "native_intrabar",
        "kernel_version": "intrabar_numba_v1",
        "execution_contract": contract.to_metadata(),
        "data_signature": tape.signature,
        "validation_certificate": tape.validation_certificate.__dict__.copy(),
        "report_level": level,
        "two_pass_audit": level == "audit",
        "fill_count": int(fill_count),
        "ambiguity_count": int(ambiguity_count),
        "rejected_count": int(rejected_count),
        "liquidated": bool(liquidated),
        "liquidation_bar": int(liquidation_bar),
        "funding_timing_certified": True,
        "funding_event_alignment": "exact_bar_timestamp",
        "bar_timestamp_semantics": tape.bar_timestamp_semantics,
        "funding_event_price_reference": "open" if tape.bar_timestamp_semantics == "open" else "close",
        "sizing_mode": sizing_mode_value.value,
        "sizing": {
            "fixed_notional": float(fixed_notional),
            "equity_fraction": float(equity_fraction),
            "risk_fraction": float(risk_fraction),
        },
        "quantity_constraints": {
            "qty_step": float(qty_step),
            "min_qty": float(min_qty),
            "min_notional": float(min_notional),
            "tick_size": float(tick_size),
        },
    }
    if level == "audit":
        metadata["committed_bar_facts_v1"] = dict(
            fills=tuple(tuple(map(float, row)) for row in audit[-2][:int(fill_count)]),
            funding_before_fill_count=tuple(map(int, audit[-1][:, 0])),
            account_adjustments=tuple(map(float, audit[-1][:, 1])))
    if contract.engine_id == "intrabar_bracket_chronological_v1":
        metadata["risk_order_policy"] = "chronological_path_v1"
    return NativeIntrabarKernelResult(
        equity=pd.Series(equity, index=idx, name="equity"),
        position=pd.Series(position, index=idx, name=f"Position_{symbol}"),
        average_entry=pd.Series(avg_entry, index=idx, name="average_entry"),
        active_stop=pd.Series(active_stop, index=idx, name="active_stop"),
        active_take_profit=pd.Series(active_tp, index=idx, name="active_take_profit"),
        fees=pd.Series(fees, index=idx, name="fees"),
        funding=pd.Series(funding, index=idx, name="funding"),
        event_flags=pd.Series(flags, index=idx, name="event_flags"),
        initial_margin=pd.Series(initial_margin, index=idx, name="initial_margin"),
        maintenance_margin=pd.Series(maintenance_margin, index=idx, name="maintenance_margin"),
        fills=fills,
        fills_report=fills_report,
        ambiguity_count=int(ambiguity_count),
        rejected_count=int(rejected_count),
        fill_count=int(fill_count),
        liquidated=bool(liquidated),
        liquidation_bar=int(liquidation_bar),
        report_level=level,
        metadata=metadata,
    )


def run_intrabar_session_kernel(
    *,
    tape: PreparedMarketTape,
    intent: IntrabarIntentTape,
    account: AccountConfig,
    session_policy: SessionExecutionPolicy,
    session_tape: IntrabarSessionTape,
    contract: Optional[ExecutionContract] = None,
    fee_rate: float = 0.0,
    slippage_rate: float = 0.0,
    contract_size: float = 1.0,
    sizing_mode: IntrabarSizingMode | str = IntrabarSizingMode.UNITS,
    fixed_notional: float = 0.0,
    equity_fraction: float = 0.0,
    risk_fraction: float = 0.0,
    qty_step: float = 0.0,
    min_qty: float = 0.0,
    min_notional: float = 0.0,
    tick_size: float = 0.0,
    report_level: str = "standard",
) -> NativeIntrabarKernelResult:
    """Run the fast session-aware single-symbol intrabar kernel."""
    if intent.multi_tp is not None:
        raise NotImplementedError(
            "run_intrabar_session_kernel multi_tp financial execution is not implemented for Numba"
        )
    from .portfolio_validation import validate_gross_cross_account
    validate_gross_cross_account(account, allow_margin_buffer=True)
    if tape.n_symbols != 1:
        raise NotImplementedError("session intrabar fast kernel v1 supports exactly one symbol")
    if len(intent.entry_side) != tape.n_bars:
        raise ValueError("intent length must match market tape length")
    if len(session_tape.session_id) != tape.n_bars:
        raise ValueError("session_tape length must match market tape length")
    if fee_rate < 0.0 or slippage_rate < 0.0:
        raise ValueError("fee_rate and slippage_rate must be >= 0")
    level = _normalize_report_level(report_level)
    contract = contract or ExecutionContract.intrabar_bracket()
    if contract.engine_id not in {"intrabar_bracket_v1", "intrabar_bracket_chronological_v1"}:
        raise ValueError("run_intrabar_session_kernel requires intrabar_bracket_v1 contract")
    _validate_intrabar_contract_supported(contract)
    if contract.same_bar_policy is IntrabarSameBarPolicy.REJECT_AMBIGUOUS:
        raise NotImplementedError("fast session intrabar kernel v1 does not support REJECT_AMBIGUOUS")
    sizing_mode_value = IntrabarSizingMode(sizing_mode)
    policy = SessionExecutionPolicy.from_metadata(session_policy.to_metadata())

    arrays = _run_intrabar_session_pass(
        record_fills=False,
        fill_capacity=1,
        tape=tape,
        intent=intent,
        account=account,
        contract=contract,
        fee_rate=fee_rate,
        slippage_rate=slippage_rate,
        contract_size=contract_size,
        sizing_mode=sizing_mode_value,
        fixed_notional=fixed_notional,
        equity_fraction=equity_fraction,
        risk_fraction=risk_fraction,
        qty_step=qty_step,
        min_qty=min_qty,
        min_notional=min_notional,
        tick_size=tick_size,
        session_policy=policy,
        session_tape=session_tape,
    )
    (
        equity,
        position,
        avg_entry,
        active_stop,
        active_tp,
        fees,
        funding,
        flags,
        initial_margin,
        maintenance_margin,
        fill_count,
        ambiguity_count,
        rejected_count,
        liquidated,
        liquidation_bar,
        _fill_bar,
        _fill_seq,
        _fill_side,
        _fill_qty,
        _fill_price,
        _fill_fee,
        _fill_reason,
        session_reset_count,
        session_forced_exit_count,
        entry_window_blocked_count,
        long_quota_blocked_count,
        short_quota_blocked_count,
        flat_only_blocked_count,
        stale_session_signal_count,
        reentry_suppressed_count,
        _outcome_fill_facts,
        _outcome_event_facts,
    ) = arrays

    fills: tuple[IntrabarFill, ...] = ()
    fills_report = pd.DataFrame()
    if level == "audit":
        audit = _run_intrabar_session_pass(
            record_fills=True,
            fill_capacity=int(fill_count),
            tape=tape,
            intent=intent,
            account=account,
            contract=contract,
            fee_rate=fee_rate,
            slippage_rate=slippage_rate,
            contract_size=contract_size,
            sizing_mode=sizing_mode_value,
            fixed_notional=fixed_notional,
            equity_fraction=equity_fraction,
            risk_fraction=risk_fraction,
            qty_step=qty_step,
            min_qty=min_qty,
            min_notional=min_notional,
            tick_size=tick_size,
            session_policy=policy,
            session_tape=session_tape,
        )
        _assert_intrabar_session_audit_parity(arrays, audit)
        fills = _materialize_intrabar_fills(
            timestamps_ns=tape.timestamps_ns,
            fill_bar=audit[15],
            fill_seq=audit[16],
            fill_side=audit[17],
            fill_qty=audit[18],
            fill_price=audit[19],
            fill_fee=audit[20],
            fill_reason=audit[21],
            fill_count=int(fill_count),
        )
        fills_report = _fills_to_report(fills)

    idx = pd.DatetimeIndex(pd.to_datetime(tape.timestamps_ns, utc=True))
    symbol = tape.symbols[0]
    metadata = {
        "engine": "intrabar_session_bracket_v1",
        **requested_quantity_metadata(contract),
        "engine_id": (contract.engine_id if contract.engine_id == "intrabar_bracket_chronological_v1"
            else "intrabar_session_bracket_v1"),
        "backend": "native_intrabar",
        "backend_alias": "native_intrabar_session",
        "kernel_version": "intrabar_session_numba_v1",
        "execution_contract": contract.to_metadata(),
        "data_signature": tape.signature,
        "session_execution_enabled": True,
        "session_policy": policy.to_metadata(),
        "session_tape_signature": session_tape.signature,
        "validation_certificate": tape.validation_certificate.__dict__.copy(),
        "report_level": level,
        "two_pass_audit": level == "audit",
        "fill_count": int(fill_count),
        "ambiguity_count": int(ambiguity_count),
        "rejected_count": int(rejected_count),
        "liquidated": bool(liquidated),
        "liquidation_bar": int(liquidation_bar),
        "session_reset_count": int(session_reset_count),
        "session_forced_exit_count": int(session_forced_exit_count),
        "entry_window_blocked_count": int(entry_window_blocked_count),
        "long_quota_blocked_count": int(long_quota_blocked_count),
        "short_quota_blocked_count": int(short_quota_blocked_count),
        "flat_only_blocked_count": int(flat_only_blocked_count),
        "stale_session_signal_count": int(stale_session_signal_count),
        "reentry_suppressed_count": int(reentry_suppressed_count),
        "funding_timing_certified": True,
        "funding_event_alignment": "exact_bar_timestamp",
        "bar_timestamp_semantics": tape.bar_timestamp_semantics,
        "funding_event_price_reference": "open" if tape.bar_timestamp_semantics == "open" else "close",
        "sizing_mode": sizing_mode_value.value,
        "sizing": {
            "fixed_notional": float(fixed_notional),
            "equity_fraction": float(equity_fraction),
            "risk_fraction": float(risk_fraction),
        },
        "quantity_constraints": {
            "qty_step": float(qty_step),
            "min_qty": float(min_qty),
            "min_notional": float(min_notional),
            "tick_size": float(tick_size),
        },
    }
    if level == "audit":
        metadata["committed_bar_facts_v1"] = dict(
            fills=tuple(tuple(map(float, row)) for row in audit[-2][:int(fill_count)]),
            funding_before_fill_count=tuple(map(int, audit[-1][:, 0])),
            account_adjustments=tuple(map(float, audit[-1][:, 1])))
    if contract.engine_id == "intrabar_bracket_chronological_v1":
        metadata["risk_order_policy"] = "chronological_path_v1"
    return NativeIntrabarKernelResult(
        equity=pd.Series(equity, index=idx, name="equity"),
        position=pd.Series(position, index=idx, name=f"Position_{symbol}"),
        average_entry=pd.Series(avg_entry, index=idx, name="average_entry"),
        active_stop=pd.Series(active_stop, index=idx, name="active_stop"),
        active_take_profit=pd.Series(active_tp, index=idx, name="active_take_profit"),
        fees=pd.Series(fees, index=idx, name="fees"),
        funding=pd.Series(funding, index=idx, name="funding"),
        event_flags=pd.Series(flags, index=idx, name="event_flags"),
        initial_margin=pd.Series(initial_margin, index=idx, name="initial_margin"),
        maintenance_margin=pd.Series(maintenance_margin, index=idx, name="maintenance_margin"),
        fills=fills,
        fills_report=fills_report,
        ambiguity_count=int(ambiguity_count),
        rejected_count=int(rejected_count),
        fill_count=int(fill_count),
        liquidated=bool(liquidated),
        liquidation_bar=int(liquidation_bar),
        report_level=level,
        metadata=metadata,
    )


def run_fill_replay_kernel(
    *,
    tape: PreparedMarketTape,
    fill_tape: FillReplayTape,
    account: AccountConfig,
    contract_size: float = 1.0,
) -> NativeFillReplayResult:
    """Replay explicit fills through fast accounting without certifying signal generation."""
    if tape.n_symbols != 1:
        raise NotImplementedError("fill replay v1 supports exactly one symbol")
    _validate_fill_replay_tape(fill_tape, tape.n_bars)
    equity, position, fees, flags = _engine_fill_replay_v1(
        tape.opens[:, 0],
        tape.closes[:, 0],
        fill_tape.bar_index,
        fill_tape.sequence,
        fill_tape.side,
        fill_tape.qty,
        fill_tape.price,
        fill_tape.fee,
        account.initial_capital,
        float(contract_size),
    )
    idx = pd.DatetimeIndex(pd.to_datetime(tape.timestamps_ns, utc=True))
    metadata = {
        "engine": "fill_replay_v1",
        "engine_id": "fill_replay_v1",
        "backend": "native_intrabar",
        "accounting_certified": True,
        "price_accounting_certified": True,
        "fee_accounting_certified": True,
        "funding_certified": False,
        "margin_certified": False,
        "liquidation_certified": False,
        "execution_generation_certified": False,
        "causality_certified": False,
        "data_signature": tape.signature,
        "fill_count": int(len(fill_tape.bar_index)),
    }
    return NativeFillReplayResult(
        equity=pd.Series(equity, index=idx, name="equity"),
        position=pd.Series(position, index=idx, name=f"Position_{tape.symbols[0]}"),
        fees=pd.Series(fees, index=idx, name="fees"),
        event_flags=pd.Series(flags, index=idx, name="event_flags"),
        fill_count=int(len(fill_tape.bar_index)),
        metadata=metadata,
    )


def _run_intrabar_pass(
    *,
    record_fills: bool,
    fill_capacity: int,
    tape,
    intent,
    account,
    contract,
    fee_rate,
    slippage_rate,
    contract_size,
    sizing_mode,
    fixed_notional,
    equity_fraction,
    risk_fraction,
    qty_step,
    min_qty,
    min_notional,
    tick_size,
):
    stop_value = _optional_float_array(intent.stop_value, tape.n_bars)
    tp_value = _optional_float_array(intent.take_profit_value, tape.n_bars)
    trailing_value = _optional_float_array(intent.trailing_value, tape.n_bars)
    exit_long = _optional_bool_array(intent.exit_long if intent.exit_long is not None else intent.technical_exit, tape.n_bars)
    exit_short = _optional_bool_array(intent.exit_short if intent.exit_short is not None else intent.technical_exit, tape.n_bars)
    fill_bar = np.zeros(max(1, int(fill_capacity)), dtype=np.int64)
    fill_seq = np.zeros(max(1, int(fill_capacity)), dtype=np.int16)
    fill_side = np.zeros(max(1, int(fill_capacity)), dtype=np.int8)
    fill_qty = np.zeros(max(1, int(fill_capacity)), dtype=np.float64)
    fill_price = np.zeros(max(1, int(fill_capacity)), dtype=np.float64)
    fill_fee = np.zeros(max(1, int(fill_capacity)), dtype=np.float64)
    fill_reason = np.zeros(max(1, int(fill_capacity)), dtype=np.int16)
    outcome_fills = np.zeros((max(1, int(fill_capacity)), 3), dtype=np.float64)
    outcome_events = np.zeros((tape.n_bars if record_fills else 1, 2), dtype=np.float64)
    outcome_events[:, 0] = -1
    raw = _engine_intrabar_bracket_v1(
        tape.opens[:, 0],
        tape.highs[:, 0],
        tape.lows[:, 0],
        tape.closes[:, 0],
        np.ascontiguousarray(intent.entry_side, dtype=np.int8),
        np.ascontiguousarray(intent.entry_size, dtype=np.float64),
        stop_value,
        tp_value,
        trailing_value,
        exit_long,
        exit_short,
        tape.funding_rates[:, 0],
        tape.funding_event_mask,
        _bar_timestamp_semantics_code(tape.bar_timestamp_semantics),
        float(account.initial_capital),
        float(account.leverage),
        float(account.maintenance_ratio),
        float(account.margin_buffer),
        float(contract_size),
        float(fee_rate),
        float(slippage_rate),
        _sizing_mode_code(sizing_mode),
        float(fixed_notional),
        float(equity_fraction),
        float(risk_fraction),
        float(qty_step),
        float(min_qty),
        float(min_notional),
        float(tick_size),
        _level_mode_code(intent.level_mode),
        _same_bar_policy_code(contract.same_bar_policy),
        _tp_policy_code(contract.take_profit_gap_policy),
        bool(contract.entry_margin_policy is EntryMarginPolicy.POST_ENTRY_FEE_V1),
        bool(contract.engine_id == "intrabar_bracket_chronological_v1"),
        bool(contract.close_on_last_bar),
        bool(record_fills),
        fill_bar,
        fill_seq,
        fill_side,
        fill_qty,
        fill_price,
        fill_fee,
        fill_reason,
        outcome_fills,
        outcome_events,
    )

    return raw + (outcome_fills, outcome_events)

def _run_intrabar_session_pass(
    *,
    record_fills: bool,
    fill_capacity: int,
    tape,
    intent,
    account,
    contract,
    fee_rate,
    slippage_rate,
    contract_size,
    sizing_mode,
    fixed_notional,
    equity_fraction,
    risk_fraction,
    qty_step,
    min_qty,
    min_notional,
    tick_size,
    session_policy,
    session_tape,
):
    stop_value = _optional_float_array(intent.stop_value, tape.n_bars)
    tp_value = _optional_float_array(intent.take_profit_value, tape.n_bars)
    trailing_value = _optional_float_array(intent.trailing_value, tape.n_bars)
    exit_long = _optional_bool_array(intent.exit_long if intent.exit_long is not None else intent.technical_exit, tape.n_bars)
    exit_short = _optional_bool_array(intent.exit_short if intent.exit_short is not None else intent.technical_exit, tape.n_bars)
    fill_bar = np.zeros(max(1, int(fill_capacity)), dtype=np.int64)
    fill_seq = np.zeros(max(1, int(fill_capacity)), dtype=np.int16)
    fill_side = np.zeros(max(1, int(fill_capacity)), dtype=np.int8)
    fill_qty = np.zeros(max(1, int(fill_capacity)), dtype=np.float64)
    fill_price = np.zeros(max(1, int(fill_capacity)), dtype=np.float64)
    fill_fee = np.zeros(max(1, int(fill_capacity)), dtype=np.float64)
    fill_reason = np.zeros(max(1, int(fill_capacity)), dtype=np.int16)
    outcome_fills = np.zeros((max(1, int(fill_capacity)), 3), dtype=np.float64)
    outcome_events = np.zeros((tape.n_bars if record_fills else 1, 2), dtype=np.float64)
    outcome_events[:, 0] = -1
    raw = _engine_intrabar_session_bracket_v1(
        tape.opens[:, 0],
        tape.highs[:, 0],
        tape.lows[:, 0],
        tape.closes[:, 0],
        np.ascontiguousarray(intent.entry_side, dtype=np.int8),
        np.ascontiguousarray(intent.entry_size, dtype=np.float64),
        stop_value,
        tp_value,
        trailing_value,
        exit_long,
        exit_short,
        tape.funding_rates[:, 0],
        tape.funding_event_mask,
        _bar_timestamp_semantics_code(tape.bar_timestamp_semantics),
        np.ascontiguousarray(session_tape.session_id, dtype=np.int64),
        np.ascontiguousarray(session_tape.entry_allowed_at_open, dtype=np.bool_),
        np.ascontiguousarray(session_tape.force_flat_at_open, dtype=np.bool_),
        _session_entry_policy_code(session_policy.entry_position_policy),
        _session_counter_basis_code(session_policy.counter_basis),
        _session_reentry_policy_code(session_policy.protective_exit_reentry_policy),
        -1 if session_policy.max_long_entries_per_session is None else int(session_policy.max_long_entries_per_session),
        -1 if session_policy.max_short_entries_per_session is None else int(session_policy.max_short_entries_per_session),
        bool(session_policy.cancel_pending_on_session_change),
        bool(session_policy.suppress_entry_on_force_flat_bar),
        float(account.initial_capital),
        float(account.leverage),
        float(account.maintenance_ratio),
        float(account.margin_buffer),
        float(contract_size),
        float(fee_rate),
        float(slippage_rate),
        _sizing_mode_code(sizing_mode),
        float(fixed_notional),
        float(equity_fraction),
        float(risk_fraction),
        float(qty_step),
        float(min_qty),
        float(min_notional),
        float(tick_size),
        _level_mode_code(intent.level_mode),
        _same_bar_policy_code(contract.same_bar_policy),
        _tp_policy_code(contract.take_profit_gap_policy),
        bool(contract.entry_margin_policy is EntryMarginPolicy.POST_ENTRY_FEE_V1),
        bool(contract.engine_id == "intrabar_bracket_chronological_v1"),
        bool(contract.close_on_last_bar),
        bool(record_fills),
        fill_bar,
        fill_seq,
        fill_side,
        fill_qty,
        fill_price,
        fill_fee,
        fill_reason,
        outcome_fills,
        outcome_events,
    )

    return raw + (outcome_fills, outcome_events)

@njit(cache=True, nogil=True)
def _engine_intrabar_bracket_v1(
    opens,
    highs,
    lows,
    closes,
    entry_side,
    entry_size,
    stop_value,
    tp_value,
    trailing_value,
    exit_long,
    exit_short,
    funding_rates,
    funding_mask,
    bar_timestamp_semantics,
    initial_capital,
    leverage,
    maintenance_ratio,
    margin_buffer,
    contract_size,
    fee_rate,
    slippage_rate,
    sizing_mode,
    fixed_notional,
    equity_fraction,
    risk_fraction,
    qty_step,
    min_qty,
    min_notional,
    tick_size,
    level_mode,
    same_bar_policy,
    tp_gap_policy,
    entry_margin_post_fee,
    ordered_risk,
    close_on_last_bar,
    record_fills,
    fill_bar,
    fill_seq,
    fill_side,
    fill_qty,
    fill_price,
    fill_fee,
    fill_reason,
    outcome_fills,
    outcome_events,
):
    n = closes.shape[0]
    value_step = qty_step if ordered_risk else 0.0
    equity_arr = np.zeros(n, dtype=np.float64)
    pos_arr = np.zeros(n, dtype=np.float64)
    avg_arr = np.zeros(n, dtype=np.float64)
    stop_arr = np.zeros(n, dtype=np.float64)
    tp_arr = np.zeros(n, dtype=np.float64)
    fee_arr = np.zeros(n, dtype=np.float64)
    funding_arr = np.zeros(n, dtype=np.float64)
    flags_arr = np.zeros(n, dtype=np.uint16)
    init_margin = np.zeros(n, dtype=np.float64)
    maint_margin = np.zeros(n, dtype=np.float64)

    equity = initial_capital
    residual = 0.0
    position = 0.0
    avg_entry = 0.0
    active_stop = np.nan
    active_tp = np.nan
    fill_count = 0
    ambiguity_count = 0
    rejected_count = 0
    liquidated = False
    liquidation_bar = -1

    equity_arr[0] = equity
    for t in range(1, n):
        if liquidated:
            equity_arr[t] = 0.0
            continue

        seq = 0
        open_ref = opens[t]
        close_ref = closes[t]
        last_ref = open_ref

        if position != 0.0:
            equity, residual = post_fill(equity, residual, _signed_grid_value(position, open_ref - closes[t - 1], contract_size, value_step), 0.0, ordered_risk)

        if position != 0.0 and (
            _maintenance_breached_numba(equity, position, open_ref, contract_size, maintenance_ratio, qty_step if ordered_risk else 0.)
            or (ordered_risk and equity <= 0.0)
        ):
            side = -1 if position > 0.0 else 1
            price = _market_price_numba(open_ref, side, slippage_rate, tick_size)
            qty = abs(position)
            fee = _signed_grid_value(qty, price, contract_size, value_step) * fee_rate
            equity, residual = post_fill(equity, residual, _signed_grid_value(position, price - open_ref, contract_size, value_step), fee, ordered_risk)
            fee_arr[t] += fee
            fill_count = _record_fill_numba(record_fills, fill_count, t, seq, side, qty, price, fee, FILL_LIQUIDATION, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
            flags_arr[t] |= FLAG_EXIT_FILLED | FLAG_LIQUIDATION
            liquidated = True
            liquidation_bar = t
            if record_fills:
                outcome_events[t, 1] = -equity
            equity = 0.0
            equity_arr[t] = 0.0
            continue

        if bar_timestamp_semantics == BAR_TS_OPEN and position != 0.0 and funding_mask[t]:
            funding_cost = _signed_grid_value(position, open_ref, contract_size, value_step) * funding_rates[t]
            equity, residual = post_fill(equity, residual, 0.0, funding_cost, ordered_risk)
            funding_arr[t] = funding_cost
            if record_fills:
                outcome_events[t, 0] = fill_count
            flags_arr[t] |= FLAG_FUNDING

        if ordered_risk and position != 0.0 and equity <= _notional(abs(position), open_ref, contract_size, qty_step)*maintenance_ratio:
            side = -1 if position > 0.0 else 1
            price = _market_price_numba(open_ref, side, slippage_rate, tick_size)
            qty = abs(position)
            fee = _signed_grid_value(qty, price, contract_size, value_step)*fee_rate
            fee_arr[t] += fee
            fill_count = _record_fill_numba(record_fills, fill_count, t, seq, side, qty, price, fee, FILL_LIQUIDATION, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
            flags_arr[t] |= FLAG_EXIT_FILLED | FLAG_LIQUIDATION
            liquidated = True
            liquidation_bar = t
            if record_fills:
                outcome_events[t, 1] = -(equity + _signed_grid_value(position, price-open_ref, contract_size, value_step)-fee)
            equity = position = avg_entry = 0.0
            active_stop = active_tp = np.nan
            equity_arr[t] = 0.0
            continue

        pending_side = entry_side[t - 1]
        pending_size = entry_size[t - 1]
        pending_exit = (position > 0.0 and exit_long[t - 1]) or (position < 0.0 and exit_short[t - 1])
        exit_same_side_conflict = pending_exit and pending_side != 0 and position != 0.0 and _sign_numba(position) == pending_side

        if position != 0.0 and (pending_exit or (pending_side != 0 and _sign_numba(position) != pending_side)):
            reason = FILL_REVERSAL_EXIT if pending_side != 0 and _sign_numba(position) != pending_side else FILL_TECHNICAL_EXIT
            side = -1 if position > 0.0 else 1
            price = _market_price_numba(open_ref, side, slippage_rate, tick_size)
            qty = abs(position)
            fee = _signed_grid_value(qty, price, contract_size, value_step) * fee_rate
            equity, residual = post_fill(equity, residual, _signed_grid_value(position, price - open_ref, contract_size, value_step), fee, ordered_risk)
            fee_arr[t] += fee
            fill_count = _record_fill_numba(record_fills, fill_count, t, seq, side, qty, price, fee, reason, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
            seq += 1
            flags_arr[t] |= FLAG_EXIT_FILLED
            if reason == FILL_TECHNICAL_EXIT:
                flags_arr[t] |= FLAG_TECH_EXIT
            else:
                flags_arr[t] |= FLAG_REVERSAL
            position = 0.0
            avg_entry = 0.0
            active_stop = np.nan
            active_tp = np.nan

        if pending_side != 0 and pending_size > 0.0 and position == 0.0:
            side = 1 if pending_side > 0 else -1
            price = _market_price_numba(open_ref, side, slippage_rate, tick_size)
            if exit_same_side_conflict:
                qty = 0.0
            else:
                qty = _compile_entry_quantity_numba(
                    pending_size,
                    price,
                    equity,
                    contract_size,
                    sizing_mode,
                    fixed_notional,
                    equity_fraction,
                    risk_fraction,
                    stop_value[t - 1],
                    level_mode,
                    side,
                    tick_size,
                )
                qty = abs(_quantize_requested_quantity_numba(qty, price, contract_size, qty_step, min_qty, min_notional)
                    if ordered_risk else _quantize_signed_quantity_numba(qty, price, contract_size, qty_step, min_qty, min_notional))
            if exit_same_side_conflict:
                flags_arr[t] |= FLAG_ENTRY_SUPPRESSED
                equity_arr[t] = equity
                pos_arr[t] = position
                avg_arr[t] = avg_entry
                stop_arr[t] = 0.0 if not np.isfinite(active_stop) else active_stop
                tp_arr[t] = 0.0 if not np.isfinite(active_tp) else active_tp
                continue
            if qty <= 0.0:
                flags_arr[t] |= FLAG_REJECTED
                rejected_count += 1
                equity_arr[t] = equity
                pos_arr[t] = position
                avg_arr[t] = avg_entry
                stop_arr[t] = 0.0 if not np.isfinite(active_stop) else active_stop
                tp_arr[t] = 0.0 if not np.isfinite(active_tp) else active_tp
                continue
            fee = _signed_grid_value(qty, price, contract_size, value_step) * fee_rate
            admission_equity, projected_residual = post_fill(
                equity, residual, 0.0, fee if entry_margin_post_fee else 0.0, ordered_risk)
            marked, _ = post_fill(admission_equity, projected_residual, _signed_grid_value(side * qty, open_ref - price, contract_size, value_step), 0.0, ordered_risk)
            if (not _has_initial_margin_numba(admission_equity, qty, price, contract_size, leverage,
                                              margin_buffer, qty_step if ordered_risk else 0.)
                    or (ordered_risk and marked <= _notional(qty, open_ref, contract_size, qty_step) * maintenance_ratio)):
                flags_arr[t] |= FLAG_REJECTED
                rejected_count += 1
                equity_arr[t] = equity
                pos_arr[t] = position
                avg_arr[t] = avg_entry
                stop_arr[t] = 0.0 if not np.isfinite(active_stop) else active_stop
                tp_arr[t] = 0.0 if not np.isfinite(active_tp) else active_tp
                continue
            equity, residual = post_fill(equity, residual, 0.0, fee, ordered_risk)
            fee_arr[t] += fee
            position = qty * side
            avg_entry = price
            last_ref = price
            active_stop, active_tp = _initial_bracket_numba(stop_value[t - 1], tp_value[t - 1], trailing_value[t - 1], side, price, level_mode, tick_size)
            reason = FILL_REVERSAL_ENTRY if (flags_arr[t] & FLAG_REVERSAL) != 0 else FILL_ENTRY
            fill_count = _record_fill_numba(record_fills, fill_count, t, seq, side, qty, price, fee, reason, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
            seq += 1
            flags_arr[t] |= FLAG_ENTRY_FILLED

        if position != 0.0:
            if ordered_risk:
                equity, last_ref, exit_reason, limit, cost, ambiguous, funded, residual = _ordered_boundary_impl(
                    equity, position, last_ref, open_ref, highs[t], lows[t], close_ref, active_stop,
                    active_tp, contract_size, maintenance_ratio, same_bar_policy == SAME_BAR_OHLC_PATH,
                    bar_timestamp_semantics == BAR_TS_CLOSE and funding_mask[t], funding_rates[t],
                    tp_gap_policy == TP_OPEN_PRICE_IMPROVEMENT, tick_size, qty_step, residual)
                funding_arr[t] += cost
                if funded:
                    if record_fills:
                        outcome_events[t, 0] = fill_count
                    flags_arr[t] |= FLAG_FUNDING
                if ambiguous:
                    flags_arr[t] |= FLAG_AMBIGUOUS
                    ambiguity_count += 1
                exit_side = -1 if position > 0.0 else 1
                exit_price = _chronological_exit_price_numba(last_ref, limit, active_tp, exit_side, slippage_rate, tick_size)
            else:
                exit_side, exit_price, exit_reason, ambiguous = _resolve_intrabar_exit_numba(
                    1 if position > 0.0 else -1, open_ref, highs[t], lows[t], active_stop,
                    active_tp, same_bar_policy, tp_gap_policy, slippage_rate, tick_size)
            if exit_reason != 0:
                if ambiguous and not ordered_risk:
                    flags_arr[t] |= FLAG_AMBIGUOUS
                    ambiguity_count += 1
                qty = abs(position)
                fee = _signed_grid_value(qty, exit_price, contract_size, value_step) * fee_rate
                equity, residual = post_fill(equity, residual, _signed_grid_value(position, exit_price - last_ref, contract_size, value_step), fee, ordered_risk)
                fee_arr[t] += fee
                fill_count = _record_fill_numba(record_fills, fill_count, t, seq, exit_side, qty, exit_price, fee, exit_reason, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
                seq += 1
                flags_arr[t] |= FLAG_EXIT_FILLED
                if exit_reason == FILL_LIQUIDATION:
                    flags_arr[t] |= FLAG_LIQUIDATION
                    liquidated = True
                    liquidation_bar = t
                    if record_fills:
                        outcome_events[t, 1] = -equity
                    equity = 0.0
                elif exit_reason == FILL_STOP_LOSS:
                    flags_arr[t] |= FLAG_STOP_FILLED
                else:
                    flags_arr[t] |= FLAG_TP_FILLED
                position = 0.0
                avg_entry = 0.0
                active_stop = np.nan
                active_tp = np.nan

        if position != 0.0:
            if ordered_risk:
                active_stop = _update_trailing_numba(trailing_value[t], position, close_ref, active_stop, level_mode, tick_size)
            elif _maintenance_breached_worst_numba(equity, position, last_ref, highs[t], lows[t], contract_size, maintenance_ratio):
                side = -1 if position > 0.0 else 1
                worst = lows[t] if position > 0.0 else highs[t]
                price = _market_price_numba(worst, side, slippage_rate, tick_size)
                qty = abs(position)
                fee = _signed_grid_value(qty, price, contract_size, value_step) * fee_rate
                equity, residual = post_fill(equity, residual, _signed_grid_value(position, price - last_ref, contract_size, value_step), fee, ordered_risk)
                fee_arr[t] += fee
                fill_count = _record_fill_numba(record_fills, fill_count, t, seq, side, qty, price, fee, FILL_LIQUIDATION, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
                flags_arr[t] |= FLAG_EXIT_FILLED | FLAG_LIQUIDATION
                liquidated = True
                liquidation_bar = t
                if record_fills:
                    outcome_events[t, 1] = -equity
                equity = 0.0
                position = 0.0
                avg_entry = 0.0
                active_stop = np.nan
                active_tp = np.nan
            else:
                equity, residual = post_fill(equity, residual, _signed_grid_value(position, close_ref - last_ref, contract_size, value_step), 0.0, ordered_risk)
                active_stop = _update_trailing_numba(trailing_value[t], position, close_ref, active_stop, level_mode, tick_size)

        if liquidated:
            equity_arr[t] = 0.0
            pos_arr[t] = 0.0
            avg_arr[t] = 0.0
            stop_arr[t] = 0.0
            tp_arr[t] = 0.0
            continue

        if not ordered_risk and bar_timestamp_semantics == BAR_TS_CLOSE and position != 0.0 and funding_mask[t]:
            funding_cost = _signed_grid_value(position, close_ref, contract_size, value_step) * funding_rates[t]
            equity, residual = post_fill(equity, residual, 0.0, funding_cost, ordered_risk)
            funding_arr[t] = funding_cost
            if record_fills:
                outcome_events[t, 0] = fill_count
            flags_arr[t] |= FLAG_FUNDING

        equity_arr[t] = equity
        pos_arr[t] = position
        avg_arr[t] = avg_entry
        stop_arr[t] = 0.0 if not np.isfinite(active_stop) else active_stop
        tp_arr[t] = 0.0 if not np.isfinite(active_tp) else active_tp
        init_margin[t] = _notional(abs(position), close_ref, contract_size, qty_step if ordered_risk else 0.) / leverage
        maint_margin[t] = _notional(abs(position), close_ref, contract_size, qty_step if ordered_risk else 0.) * maintenance_ratio

    if close_on_last_bar and position != 0.0 and not liquidated:
        t = n - 1
        side = -1 if position > 0.0 else 1
        price = _market_price_numba(closes[t], side, slippage_rate, tick_size)
        qty = abs(position)
        fee = _signed_grid_value(qty, price, contract_size, value_step) * fee_rate
        equity, residual = post_fill(equity, residual, _signed_grid_value(position, price - closes[t], contract_size, value_step), fee, ordered_risk)
        fee_arr[t] += fee
        fill_count = _record_fill_numba(record_fills, fill_count, t, 99, side, qty, price, fee, FILL_FINAL_CLOSE, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
        position = 0.0
        equity_arr[t] = equity
        pos_arr[t] = 0.0
        avg_arr[t] = 0.0
        stop_arr[t] = 0.0
        tp_arr[t] = 0.0
        init_margin[t] = 0.0
        maint_margin[t] = 0.0

    return (
        equity_arr,
        pos_arr,
        avg_arr,
        stop_arr,
        tp_arr,
        fee_arr,
        funding_arr,
        flags_arr,
        init_margin,
        maint_margin,
        fill_count,
        ambiguity_count,
        rejected_count,
        liquidated,
        liquidation_bar,
        fill_bar,
        fill_seq,
        fill_side,
        fill_qty,
        fill_price,
        fill_fee,
        fill_reason,
    )


@njit(cache=True, nogil=True)
def _engine_intrabar_session_bracket_v1(
    opens,
    highs,
    lows,
    closes,
    entry_side,
    entry_size,
    stop_value,
    tp_value,
    trailing_value,
    exit_long,
    exit_short,
    funding_rates,
    funding_mask,
    bar_timestamp_semantics,
    session_id,
    entry_allowed_at_open,
    force_flat_at_open,
    entry_position_policy,
    counter_basis,
    protective_reentry_policy,
    max_long_entries_per_session,
    max_short_entries_per_session,
    cancel_pending_on_session_change,
    suppress_entry_on_force_flat_bar,
    initial_capital,
    leverage,
    maintenance_ratio,
    margin_buffer,
    contract_size,
    fee_rate,
    slippage_rate,
    sizing_mode,
    fixed_notional,
    equity_fraction,
    risk_fraction,
    qty_step,
    min_qty,
    min_notional,
    tick_size,
    level_mode,
    same_bar_policy,
    tp_gap_policy,
    entry_margin_post_fee,
    ordered_risk,
    close_on_last_bar,
    record_fills,
    fill_bar,
    fill_seq,
    fill_side,
    fill_qty,
    fill_price,
    fill_fee,
    fill_reason,
    outcome_fills,
    outcome_events,
):
    n = closes.shape[0]
    value_step = qty_step if ordered_risk else 0.0
    equity_arr = np.zeros(n, dtype=np.float64)
    pos_arr = np.zeros(n, dtype=np.float64)
    avg_arr = np.zeros(n, dtype=np.float64)
    stop_arr = np.zeros(n, dtype=np.float64)
    tp_arr = np.zeros(n, dtype=np.float64)
    fee_arr = np.zeros(n, dtype=np.float64)
    funding_arr = np.zeros(n, dtype=np.float64)
    flags_arr = np.zeros(n, dtype=np.uint32)
    init_margin = np.zeros(n, dtype=np.float64)
    maint_margin = np.zeros(n, dtype=np.float64)

    equity = initial_capital
    residual = 0.0
    position = 0.0
    avg_entry = 0.0
    active_stop = np.nan
    active_tp = np.nan
    fill_count = 0
    ambiguity_count = 0
    rejected_count = 0
    liquidated = False
    liquidation_bar = -1

    current_session_id = session_id[0] if n > 0 else 0
    long_entry_count = 0
    short_entry_count = 0
    protective_exit_on_previous_bar = False
    session_reset_count = 0
    session_forced_exit_count = 0
    entry_window_blocked_count = 0
    long_quota_blocked_count = 0
    short_quota_blocked_count = 0
    flat_only_blocked_count = 0
    stale_session_signal_count = 0
    reentry_suppressed_count = 0

    equity_arr[0] = equity
    for t in range(1, n):
        if liquidated:
            equity_arr[t] = 0.0
            continue

        seq = 0
        open_ref = opens[t]
        close_ref = closes[t]
        last_ref = open_ref

        if position != 0.0:
            equity, residual = post_fill(equity, residual, _signed_grid_value(position, open_ref - closes[t - 1], contract_size, value_step), 0.0, ordered_risk)

        reentry_block_from_previous_bar = False
        if session_id[t] != current_session_id:
            current_session_id = session_id[t]
            long_entry_count = 0
            short_entry_count = 0
            protective_exit_on_previous_bar = False
            flags_arr[t] |= FLAG_SESSION_RESET
            session_reset_count += 1
        reentry_block_from_previous_bar = protective_exit_on_previous_bar
        protective_exit_on_previous_bar = False

        if position != 0.0 and (
            _maintenance_breached_numba(equity, position, open_ref, contract_size, maintenance_ratio, qty_step if ordered_risk else 0.)
            or (ordered_risk and equity <= 0.0)
        ):
            side = -1 if position > 0.0 else 1
            price = _market_price_numba(open_ref, side, slippage_rate, tick_size)
            qty = abs(position)
            fee = _signed_grid_value(qty, price, contract_size, value_step) * fee_rate
            equity, residual = post_fill(equity, residual, _signed_grid_value(position, price - open_ref, contract_size, value_step), fee, ordered_risk)
            fee_arr[t] += fee
            fill_count = _record_fill_numba(record_fills, fill_count, t, seq, side, qty, price, fee, FILL_LIQUIDATION, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
            flags_arr[t] |= FLAG_EXIT_FILLED | FLAG_LIQUIDATION
            liquidated = True
            liquidation_bar = t
            if record_fills:
                outcome_events[t, 1] = -equity
            equity = 0.0
            equity_arr[t] = 0.0
            continue

        if bar_timestamp_semantics == BAR_TS_OPEN and position != 0.0 and funding_mask[t]:
            funding_cost = _signed_grid_value(position, open_ref, contract_size, value_step) * funding_rates[t]
            equity, residual = post_fill(equity, residual, 0.0, funding_cost, ordered_risk)
            funding_arr[t] = funding_cost
            if record_fills:
                outcome_events[t, 0] = fill_count
            flags_arr[t] |= FLAG_FUNDING

        if ordered_risk and position != 0.0 and equity <= _notional(abs(position), open_ref, contract_size, qty_step)*maintenance_ratio:
            side = -1 if position > 0.0 else 1
            price = _market_price_numba(open_ref, side, slippage_rate, tick_size)
            qty = abs(position)
            fee = _signed_grid_value(qty, price, contract_size, value_step)*fee_rate
            fee_arr[t] += fee
            fill_count = _record_fill_numba(record_fills, fill_count, t, seq, side, qty, price, fee, FILL_LIQUIDATION, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
            flags_arr[t] |= FLAG_EXIT_FILLED | FLAG_LIQUIDATION
            liquidated = True
            liquidation_bar = t
            if record_fills:
                outcome_events[t, 1] = -(equity + _signed_grid_value(position, price-open_ref, contract_size, value_step)-fee)
            equity = position = avg_entry = 0.0
            active_stop = active_tp = np.nan
            equity_arr[t] = 0.0
            continue

        force_flat_bar = force_flat_at_open[t]
        if force_flat_bar and position != 0.0:
            side = -1 if position > 0.0 else 1
            price = _market_price_numba(open_ref, side, slippage_rate, tick_size)
            qty = abs(position)
            fee = _signed_grid_value(qty, price, contract_size, value_step) * fee_rate
            equity, residual = post_fill(equity, residual, _signed_grid_value(position, price - open_ref, contract_size, value_step), fee, ordered_risk)
            fee_arr[t] += fee
            fill_count = _record_fill_numba(record_fills, fill_count, t, seq, side, qty, price, fee, FILL_SESSION_FORCED_EXIT, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
            seq += 1
            flags_arr[t] |= FLAG_EXIT_FILLED | FLAG_SESSION_FORCED_EXIT
            session_forced_exit_count += 1
            position = 0.0
            avg_entry = 0.0
            active_stop = np.nan
            active_tp = np.nan

        pending_side = entry_side[t - 1]
        pending_size = entry_size[t - 1]
        pending_exit = (position > 0.0 and exit_long[t - 1]) or (position < 0.0 and exit_short[t - 1])

        if cancel_pending_on_session_change and pending_side != 0 and session_id[t - 1] != session_id[t]:
            pending_side = 0
            pending_size = 0.0
            flags_arr[t] |= FLAG_STALE_SESSION_SIGNAL | FLAG_ENTRY_SUPPRESSED
            stale_session_signal_count += 1

        if pending_side != 0 and position != 0.0 and entry_position_policy == SESSION_ENTRY_FLAT_ONLY:
            pending_side = 0
            pending_size = 0.0
            flags_arr[t] |= FLAG_FLAT_ONLY_BLOCKED | FLAG_ENTRY_SUPPRESSED
            flat_only_blocked_count += 1

        exit_same_side_conflict = pending_exit and pending_side != 0 and position != 0.0 and _sign_numba(position) == pending_side
        reversal_allowed = entry_position_policy != SESSION_ENTRY_FLAT_ONLY

        if position != 0.0 and (pending_exit or (reversal_allowed and pending_side != 0 and _sign_numba(position) != pending_side)):
            reason = FILL_REVERSAL_EXIT if pending_side != 0 and _sign_numba(position) != pending_side else FILL_TECHNICAL_EXIT
            side = -1 if position > 0.0 else 1
            price = _market_price_numba(open_ref, side, slippage_rate, tick_size)
            qty = abs(position)
            fee = _signed_grid_value(qty, price, contract_size, value_step) * fee_rate
            equity, residual = post_fill(equity, residual, _signed_grid_value(position, price - open_ref, contract_size, value_step), fee, ordered_risk)
            fee_arr[t] += fee
            fill_count = _record_fill_numba(record_fills, fill_count, t, seq, side, qty, price, fee, reason, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
            seq += 1
            flags_arr[t] |= FLAG_EXIT_FILLED
            if reason == FILL_TECHNICAL_EXIT:
                flags_arr[t] |= FLAG_TECH_EXIT
            else:
                flags_arr[t] |= FLAG_REVERSAL
            position = 0.0
            avg_entry = 0.0
            active_stop = np.nan
            active_tp = np.nan

        if pending_side != 0 and pending_size > 0.0 and position == 0.0:
            side = 1 if pending_side > 0 else -1
            price = _market_price_numba(open_ref, side, slippage_rate, tick_size)
            entry_blocked = False
            if force_flat_bar and suppress_entry_on_force_flat_bar:
                entry_blocked = True
                flags_arr[t] |= FLAG_SESSION_FORCED_EXIT | FLAG_ENTRY_SUPPRESSED
            elif not entry_allowed_at_open[t]:
                entry_blocked = True
                entry_window_blocked_count += 1
                flags_arr[t] |= FLAG_ENTRY_WINDOW_BLOCKED | FLAG_ENTRY_SUPPRESSED
            elif protective_reentry_policy == SESSION_REENTRY_SUPPRESS_SIGNAL_BAR and reentry_block_from_previous_bar:
                entry_blocked = True
                reentry_suppressed_count += 1
                flags_arr[t] |= FLAG_PROTECTIVE_REENTRY_BLOCKED | FLAG_ENTRY_SUPPRESSED
            elif side > 0 and max_long_entries_per_session >= 0 and long_entry_count >= max_long_entries_per_session:
                entry_blocked = True
                long_quota_blocked_count += 1
                flags_arr[t] |= FLAG_ENTRY_QUOTA_BLOCKED | FLAG_ENTRY_SUPPRESSED
            elif side < 0 and max_short_entries_per_session >= 0 and short_entry_count >= max_short_entries_per_session:
                entry_blocked = True
                short_quota_blocked_count += 1
                flags_arr[t] |= FLAG_ENTRY_QUOTA_BLOCKED | FLAG_ENTRY_SUPPRESSED

            if exit_same_side_conflict or entry_blocked:
                flags_arr[t] |= FLAG_ENTRY_SUPPRESSED
                equity_arr[t] = equity
                pos_arr[t] = position
                avg_arr[t] = avg_entry
                stop_arr[t] = 0.0 if not np.isfinite(active_stop) else active_stop
                tp_arr[t] = 0.0 if not np.isfinite(active_tp) else active_tp
                init_margin[t] = _notional(abs(position), close_ref, contract_size, qty_step if ordered_risk else 0.) / leverage
                maint_margin[t] = _notional(abs(position), close_ref, contract_size, qty_step if ordered_risk else 0.) * maintenance_ratio
                continue

            qty = _compile_entry_quantity_numba(
                pending_size,
                price,
                equity,
                contract_size,
                sizing_mode,
                fixed_notional,
                equity_fraction,
                risk_fraction,
                stop_value[t - 1],
                level_mode,
                side,
                tick_size,
            )
            qty = abs(_quantize_requested_quantity_numba(qty, price, contract_size, qty_step, min_qty, min_notional)
                if ordered_risk else _quantize_signed_quantity_numba(qty, price, contract_size, qty_step, min_qty, min_notional))
            if qty <= 0.0:
                flags_arr[t] |= FLAG_REJECTED
                rejected_count += 1
                equity_arr[t] = equity
                pos_arr[t] = position
                avg_arr[t] = avg_entry
                stop_arr[t] = 0.0 if not np.isfinite(active_stop) else active_stop
                tp_arr[t] = 0.0 if not np.isfinite(active_tp) else active_tp
                continue
            fee = _signed_grid_value(qty, price, contract_size, value_step) * fee_rate
            admission_equity, projected_residual = post_fill(
                equity, residual, 0.0, fee if entry_margin_post_fee else 0.0, ordered_risk)
            marked, _ = post_fill(admission_equity, projected_residual, _signed_grid_value(side * qty, open_ref - price, contract_size, value_step), 0.0, ordered_risk)
            if (not _has_initial_margin_numba(admission_equity, qty, price, contract_size, leverage,
                                              margin_buffer, qty_step if ordered_risk else 0.)
                    or (ordered_risk and marked <= _notional(qty, open_ref, contract_size, qty_step) * maintenance_ratio)):
                flags_arr[t] |= FLAG_REJECTED
                rejected_count += 1
                equity_arr[t] = equity
                pos_arr[t] = position
                avg_arr[t] = avg_entry
                stop_arr[t] = 0.0 if not np.isfinite(active_stop) else active_stop
                tp_arr[t] = 0.0 if not np.isfinite(active_tp) else active_tp
                continue
            equity, residual = post_fill(equity, residual, 0.0, fee, ordered_risk)
            fee_arr[t] += fee
            position = qty * side
            avg_entry = price
            last_ref = price
            active_stop, active_tp = _initial_bracket_numba(stop_value[t - 1], tp_value[t - 1], trailing_value[t - 1], side, price, level_mode, tick_size)
            reason = FILL_REVERSAL_ENTRY if (flags_arr[t] & FLAG_REVERSAL) != 0 else FILL_ENTRY
            fill_count = _record_fill_numba(record_fills, fill_count, t, seq, side, qty, price, fee, reason, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
            seq += 1
            flags_arr[t] |= FLAG_ENTRY_FILLED
            if side > 0:
                long_entry_count += 1
            else:
                short_entry_count += 1

        if position != 0.0:
            if ordered_risk:
                equity, last_ref, exit_reason, limit, cost, ambiguous, funded, residual = _ordered_boundary_impl(
                    equity, position, last_ref, open_ref, highs[t], lows[t], close_ref, active_stop,
                    active_tp, contract_size, maintenance_ratio, same_bar_policy == SAME_BAR_OHLC_PATH,
                    bar_timestamp_semantics == BAR_TS_CLOSE and funding_mask[t], funding_rates[t],
                    tp_gap_policy == TP_OPEN_PRICE_IMPROVEMENT, tick_size, qty_step, residual)
                funding_arr[t] += cost
                if funded:
                    if record_fills:
                        outcome_events[t, 0] = fill_count
                    flags_arr[t] |= FLAG_FUNDING
                if ambiguous:
                    flags_arr[t] |= FLAG_AMBIGUOUS
                    ambiguity_count += 1
                exit_side = -1 if position > 0.0 else 1
                exit_price = _chronological_exit_price_numba(last_ref, limit, active_tp, exit_side, slippage_rate, tick_size)
            else:
                exit_side, exit_price, exit_reason, ambiguous = _resolve_intrabar_exit_numba(
                    1 if position > 0.0 else -1, open_ref, highs[t], lows[t], active_stop,
                    active_tp, same_bar_policy, tp_gap_policy, slippage_rate, tick_size)
            if exit_reason != 0:
                if ambiguous and not ordered_risk:
                    flags_arr[t] |= FLAG_AMBIGUOUS
                    ambiguity_count += 1
                qty = abs(position)
                fee = _signed_grid_value(qty, exit_price, contract_size, value_step) * fee_rate
                equity, residual = post_fill(equity, residual, _signed_grid_value(position, exit_price - last_ref, contract_size, value_step), fee, ordered_risk)
                fee_arr[t] += fee
                fill_count = _record_fill_numba(record_fills, fill_count, t, seq, exit_side, qty, exit_price, fee, exit_reason, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
                seq += 1
                flags_arr[t] |= FLAG_EXIT_FILLED
                if exit_reason == FILL_LIQUIDATION:
                    flags_arr[t] |= FLAG_LIQUIDATION
                    liquidated = True
                    liquidation_bar = t
                    if record_fills:
                        outcome_events[t, 1] = -equity
                    equity = 0.0
                elif exit_reason == FILL_STOP_LOSS:
                    flags_arr[t] |= FLAG_STOP_FILLED
                    protective_exit_on_previous_bar = True
                else:
                    flags_arr[t] |= FLAG_TP_FILLED
                    protective_exit_on_previous_bar = True
                position = 0.0
                avg_entry = 0.0
                active_stop = np.nan
                active_tp = np.nan

        if position != 0.0:
            if ordered_risk:
                active_stop = _update_trailing_numba(trailing_value[t], position, close_ref, active_stop, level_mode, tick_size)
            elif _maintenance_breached_worst_numba(equity, position, last_ref, highs[t], lows[t], contract_size, maintenance_ratio):
                side = -1 if position > 0.0 else 1
                worst = lows[t] if position > 0.0 else highs[t]
                price = _market_price_numba(worst, side, slippage_rate, tick_size)
                qty = abs(position)
                fee = _signed_grid_value(qty, price, contract_size, value_step) * fee_rate
                equity, residual = post_fill(equity, residual, _signed_grid_value(position, price - last_ref, contract_size, value_step), fee, ordered_risk)
                fee_arr[t] += fee
                fill_count = _record_fill_numba(record_fills, fill_count, t, seq, side, qty, price, fee, FILL_LIQUIDATION, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
                flags_arr[t] |= FLAG_EXIT_FILLED | FLAG_LIQUIDATION
                liquidated = True
                liquidation_bar = t
                if record_fills:
                    outcome_events[t, 1] = -equity
                equity = 0.0
                position = 0.0
                avg_entry = 0.0
                active_stop = np.nan
                active_tp = np.nan
            else:
                equity, residual = post_fill(equity, residual, _signed_grid_value(position, close_ref - last_ref, contract_size, value_step), 0.0, ordered_risk)
                active_stop = _update_trailing_numba(trailing_value[t], position, close_ref, active_stop, level_mode, tick_size)

        if liquidated:
            equity_arr[t] = 0.0
            pos_arr[t] = 0.0
            avg_arr[t] = 0.0
            stop_arr[t] = 0.0
            tp_arr[t] = 0.0
            continue

        if not ordered_risk and bar_timestamp_semantics == BAR_TS_CLOSE and position != 0.0 and funding_mask[t]:
            funding_cost = _signed_grid_value(position, close_ref, contract_size, value_step) * funding_rates[t]
            equity, residual = post_fill(equity, residual, 0.0, funding_cost, ordered_risk)
            funding_arr[t] = funding_cost
            if record_fills:
                outcome_events[t, 0] = fill_count
            flags_arr[t] |= FLAG_FUNDING

        equity_arr[t] = equity
        pos_arr[t] = position
        avg_arr[t] = avg_entry
        stop_arr[t] = 0.0 if not np.isfinite(active_stop) else active_stop
        tp_arr[t] = 0.0 if not np.isfinite(active_tp) else active_tp
        init_margin[t] = _notional(abs(position), close_ref, contract_size, qty_step if ordered_risk else 0.) / leverage
        maint_margin[t] = _notional(abs(position), close_ref, contract_size, qty_step if ordered_risk else 0.) * maintenance_ratio

    if close_on_last_bar and position != 0.0 and not liquidated:
        t = n - 1
        side = -1 if position > 0.0 else 1
        price = _market_price_numba(closes[t], side, slippage_rate, tick_size)
        qty = abs(position)
        fee = _signed_grid_value(qty, price, contract_size, value_step) * fee_rate
        equity, residual = post_fill(equity, residual, _signed_grid_value(position, price - closes[t], contract_size, value_step), fee, ordered_risk)
        fee_arr[t] += fee
        fill_count = _record_fill_numba(record_fills, fill_count, t, 99, side, qty, price, fee, FILL_FINAL_CLOSE, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, avg_entry, contract_size)
        position = 0.0
        equity_arr[t] = equity
        pos_arr[t] = 0.0
        avg_arr[t] = 0.0
        stop_arr[t] = 0.0
        tp_arr[t] = 0.0
        init_margin[t] = 0.0
        maint_margin[t] = 0.0

    return (
        equity_arr,
        pos_arr,
        avg_arr,
        stop_arr,
        tp_arr,
        fee_arr,
        funding_arr,
        flags_arr,
        init_margin,
        maint_margin,
        fill_count,
        ambiguity_count,
        rejected_count,
        liquidated,
        liquidation_bar,
        fill_bar,
        fill_seq,
        fill_side,
        fill_qty,
        fill_price,
        fill_fee,
        fill_reason,
        session_reset_count,
        session_forced_exit_count,
        entry_window_blocked_count,
        long_quota_blocked_count,
        short_quota_blocked_count,
        flat_only_blocked_count,
        stale_session_signal_count,
        reentry_suppressed_count,
    )


@njit(cache=True, nogil=True)
def _engine_fill_replay_v1(opens, closes, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, initial_capital, contract_size):
    n = closes.shape[0]
    equity_arr = np.zeros(n, dtype=np.float64)
    pos_arr = np.zeros(n, dtype=np.float64)
    fee_arr = np.zeros(n, dtype=np.float64)
    flags_arr = np.zeros(n, dtype=np.uint16)
    equity = initial_capital
    position = 0.0
    ptr = 0
    n_fills = fill_bar.shape[0]
    prev_close = opens[0]
    for t in range(n):
        current_ref = opens[t]
        if t > 0 and position != 0.0:
            equity += position * (opens[t] - prev_close) * contract_size
        while ptr < n_fills and fill_bar[ptr] == t:
            price = fill_price[ptr]
            side = fill_side[ptr]
            qty = fill_qty[ptr]
            fee = fill_fee[ptr]
            if position != 0.0:
                equity += position * (price - current_ref) * contract_size
            equity -= fee
            fee_arr[t] += fee
            position += side * qty
            current_ref = price
            flags_arr[t] |= FLAG_ENTRY_FILLED if side > 0 else FLAG_EXIT_FILLED
            ptr += 1
        if position != 0.0:
            equity += position * (closes[t] - current_ref) * contract_size
        equity_arr[t] = equity
        pos_arr[t] = position
        prev_close = closes[t]
    return equity_arr, pos_arr, fee_arr, flags_arr


@njit(cache=True, nogil=True)
def _market_price_numba(price, side, slippage_rate, tick_size):
    raw = price * (1.0 + slippage_rate if side > 0 else 1.0 - slippage_rate)
    return _quantize_price_numba(raw, side, tick_size)


@njit(cache=True, nogil=True)
def _chronological_exit_price_numba(reference, limit, target, exit_side, slippage_rate, tick_size):
    if not np.isfinite(limit):
        return _market_price_numba(reference, exit_side, slippage_rate, tick_size)
    # The active target is already on-grid; rounding it twice can lose a tick.
    if limit == target:
        return target
    improved = _quantize_price_numba(limit, exit_side, tick_size)
    return max(target, improved) if exit_side < 0 else min(target, improved)


@njit(cache=True, nogil=True)
def _sign_numba(value):
    if value > 0.0:
        return 1
    if value < 0.0:
        return -1
    return 0


_grid_notional_numba = register_jitable(grid_notional)


@njit(cache=True, nogil=True)
def _has_initial_margin_numba(equity, qty, price, contract_size, leverage, margin_buffer, step=0.):
    required = (_grid_notional_numba(abs(qty), step, price, contract_size) if step > 0.
                else abs(qty) * price * contract_size) / leverage
    return equity >= required * (1.0 + margin_buffer)


@njit(cache=True, nogil=True)
def _maintenance_breached_numba(equity, position, price, contract_size, maintenance_ratio, step=0.):
    maintenance = _notional(abs(position), price, contract_size, step) * maintenance_ratio
    return maintenance > 0.0 and equity <= maintenance


@njit(cache=True, nogil=True)
def _maintenance_breached_worst_numba(equity, position, reference_price, high, low, contract_size, maintenance_ratio):
    worst = low if position > 0.0 else high
    worst_equity = equity + position * (worst - reference_price) * contract_size
    maintenance = abs(position) * worst * contract_size * maintenance_ratio
    return maintenance > 0.0 and worst_equity <= maintenance


@njit(cache=True, nogil=True)
def _initial_bracket_numba(stop_value, tp_value, trailing_value, side, fill_price, level_mode, tick_size):
    stop = np.nan
    tp = np.nan
    if np.isfinite(stop_value) and stop_value > 0.0:
        stop = _level_price_numba(fill_price, side, stop_value, level_mode, True, tick_size)
    if np.isfinite(tp_value) and tp_value > 0.0:
        tp = _level_price_numba(fill_price, side, tp_value, level_mode, False, tick_size)
    if np.isfinite(trailing_value) and trailing_value > 0.0:
        trailing_stop = _level_price_numba(fill_price, side, trailing_value, level_mode, True, tick_size)
        if not np.isfinite(stop):
            stop = trailing_stop
        elif side > 0:
            stop = max(stop, trailing_stop)
        else:
            stop = min(stop, trailing_stop)
    return stop, tp


_tick_value_numba = njit(cache=True, nogil=True)(_tick_value)
_offset_price_numba = njit(cache=True, nogil=True)(offset_price)


@njit(cache=True, nogil=True)
def _level_price_numba(price, side, value, level_mode, is_stop, tick_size):
    direction = -1.0 if (side > 0 and is_stop) or (side < 0 and not is_stop) else 1.0
    if level_mode == LEVEL_ABSOLUTE_PRICE:
        return _quantize_price_numba(value, -side, tick_size)
    if level_mode == LEVEL_PRICE_DISTANCE:
        return _quantize_price_numba(_offset_price_numba(price, direction * value, False), -side, tick_size)
    return _quantize_price_numba(_offset_price_numba(price, direction * value, True), -side, tick_size)


@njit(cache=True, nogil=True)
def _resolve_intrabar_exit_numba(side, open_price, high, low, stop_price, tp_price, same_bar_policy, tp_gap_policy, slippage_rate, tick_size):
    has_stop = np.isfinite(stop_price) and stop_price > 0.0
    has_tp = np.isfinite(tp_price) and tp_price > 0.0
    if side > 0:
        stop_hit = has_stop and _snap_protective_touch_numba(low, stop_price, tick_size) <= stop_price
        tp_hit = has_tp and _snap_protective_touch_numba(high, tp_price, tick_size) >= tp_price
        stop_gap = has_stop and _snap_protective_touch_numba(open_price, stop_price, tick_size) <= stop_price
        tp_gap = has_tp and _snap_protective_touch_numba(open_price, tp_price, tick_size) >= tp_price
        exit_side = -1
    else:
        stop_hit = has_stop and _snap_protective_touch_numba(high, stop_price, tick_size) >= stop_price
        tp_hit = has_tp and _snap_protective_touch_numba(low, tp_price, tick_size) <= tp_price
        stop_gap = has_stop and _snap_protective_touch_numba(open_price, stop_price, tick_size) >= stop_price
        tp_gap = has_tp and _snap_protective_touch_numba(open_price, tp_price, tick_size) <= tp_price
        exit_side = 1
    if not stop_hit and not tp_hit:
        return 0, 0.0, 0, False
    ambiguous = stop_hit and tp_hit
    if ambiguous and same_bar_policy == SAME_BAR_REJECT_AMBIGUOUS:
        return 0, 0.0, -1, True
    stop_first = (
        same_bar_policy == SAME_BAR_CONSERVATIVE
        or same_bar_policy == SAME_BAR_STOP_FIRST
        or (side > 0 and same_bar_policy == SAME_BAR_OLHC_PATH)
        or (side < 0 and same_bar_policy == SAME_BAR_OHLC_PATH)
    )
    if (same_bar_policy == SAME_BAR_OHLC_PATH or same_bar_policy == SAME_BAR_OLHC_PATH) and stop_gap != tp_gap:
        stop_first = stop_gap
    if stop_hit and ((not tp_hit) or stop_first):
        price = open_price if stop_gap else stop_price
        return exit_side, _market_price_numba(price, exit_side, slippage_rate, tick_size), FILL_STOP_LOSS, ambiguous
    if tp_hit:
        price = open_price if tp_gap and tp_gap_policy == TP_OPEN_PRICE_IMPROVEMENT else tp_price
        return exit_side, _legacy_tp_price_numba(price, exit_side, tick_size), FILL_TAKE_PROFIT, ambiguous
    return 0, 0.0, 0, False


@njit(cache=True, nogil=True)
def _update_trailing_numba(trailing_value, position, close_price, current_stop, level_mode, tick_size):
    if not np.isfinite(trailing_value) or trailing_value <= 0.0:
        return current_stop
    side = 1 if position > 0.0 else -1
    candidate = _level_price_numba(close_price, side, trailing_value, level_mode, True, tick_size)
    if not np.isfinite(current_stop):
        return candidate
    return max(current_stop, candidate) if side > 0 else min(current_stop, candidate)


@njit(cache=True, nogil=True)
def _quantize_price_numba(price, side, tick_size):
    if tick_size <= 0.0 or not np.isfinite(price):
        return price
    units = price / tick_size
    nearest = _tick_value_numba(round(units, 0), tick_size)
    if _snap_protective_touch_numba(price, nearest, tick_size) == nearest:
        return nearest
    ticks = np.ceil(units) if side > 0 else np.floor(units)
    return _tick_value_numba(ticks, tick_size)


@njit(cache=True, nogil=True)
def _legacy_tp_price_numba(price, side, tick_size):
    if tick_size <= 0.0 or not np.isfinite(price):
        return price
    if side > 0:
        return np.ceil((price / tick_size) - 1e-12) * tick_size
    return np.floor((price / tick_size) + 1e-12) * tick_size


@njit(cache=True, nogil=True)
def _compile_entry_quantity_numba(size_weight, fill_price, equity, contract_size, sizing_mode, fixed_notional, equity_fraction, risk_fraction, stop_value, level_mode, side, tick_size):
    weight = abs(size_weight)
    if sizing_mode == SIZING_UNITS:
        return weight
    if fill_price <= 0.0 or contract_size <= 0.0:
        return 0.0
    if sizing_mode == SIZING_FIXED_NOTIONAL:
        return fixed_notional * weight / (fill_price * contract_size)
    if sizing_mode == SIZING_PCT_EQUITY:
        return equity * equity_fraction * weight / (fill_price * contract_size)
    if sizing_mode == SIZING_RISK_PER_TRADE:
        if not np.isfinite(stop_value) or stop_value <= 0.0:
            return 0.0
        stop_price = _level_price_numba(fill_price, side, stop_value, level_mode, True, tick_size)
        stop_distance = abs(fill_price - stop_price)
        if stop_distance <= 0.0:
            return 0.0
        return equity * risk_fraction * weight / (stop_distance * contract_size)
    return 0.0


@njit(cache=True, nogil=True)
def _quantize_signed_quantity_numba(qty, price, contract_size, qty_step, min_qty, min_notional):
    if qty == 0.0:
        return 0.0
    sign = 1.0 if qty > 0.0 else -1.0
    abs_q = abs(qty)
    if qty_step > 0.0:
        abs_q = np.floor((abs_q / qty_step) + 1e-12) * qty_step
    if abs_q <= 0.0:
        return 0.0
    if min_qty > 0.0 and abs_q + 1e-12 < min_qty:
        return 0.0
    if min_notional > 0.0 and abs_q * price * contract_size + 1e-12 < min_notional:
        return 0.0
    return sign * abs_q


_below_grid_minimum_numba = njit(cache=True, nogil=True)(below_grid_minimum)
from .capacity_quantity import capacity_quantity_floor_scalar_v2
_requested_lot_floor_numba=njit(cache=True,nogil=True)(capacity_quantity_floor_scalar_v2)


@njit(cache=True,nogil=True)
def _quantize_requested_quantity_numba(qty,price,contract_size,qty_step,min_qty,min_notional):
    if (not np.isfinite(qty) or not np.isfinite(price) or not np.isfinite(contract_size)
        or not np.isfinite(qty_step) or not np.isfinite(min_qty) or not np.isfinite(min_notional)
        or price<=0. or contract_size<=0. or qty_step<0. or min_qty<0. or min_notional<0.):
        raise ValueError('finite requested quantity, positive price/multiplier and nonnegative lot/minima required')
    amount=_requested_lot_floor_numba(abs(qty),qty_step)
    if amount==0. or _below_grid_minimum_numba(amount, qty_step, 1., 1., min_qty):return 0.
    if min_notional>0.:
        notional=amount*price*contract_size
        if not np.isfinite(notional):raise ValueError('requested notional arithmetic overflow')
        if _below_grid_minimum_numba(amount, qty_step, price, contract_size, min_notional):return 0.
    return amount if qty>=0. else -amount


@njit(cache=True, nogil=True)
def _record_fill_numba(record, count, bar, seq, side, qty, price, fee, reason, fill_bar, fill_seq, fill_side, fill_qty, fill_price, fill_fee, fill_reason, outcome_fills, position, average_entry, contract_size):
    if record and count < fill_bar.shape[0]:
        fill_bar[count] = bar
        fill_seq[count] = seq
        fill_side[count] = side
        fill_qty[count] = qty
        fill_price[count] = price
        fill_fee[count] = fee
        fill_reason[count] = reason
        before = 0.0 if reason == FILL_ENTRY or reason == FILL_REVERSAL_ENTRY else position
        outcome_fills[count, 0] = before
        outcome_fills[count, 1] = before + side*qty
        outcome_fills[count, 2] = before*(price-average_entry)*contract_size
    return count + 1


def _optional_float_array(value, n: int) -> np.ndarray:
    if value is None:
        return np.full(n, np.nan, dtype=np.float64)
    return np.ascontiguousarray(value, dtype=np.float64)


def _optional_bool_array(value, n: int) -> np.ndarray:
    if value is None:
        return np.zeros(n, dtype=np.bool_)
    return np.ascontiguousarray(value, dtype=np.bool_)


def _level_mode_code(mode) -> int:
    value = mode.value if hasattr(mode, "value") else str(mode)
    if value == IntrabarLevelMode.ABSOLUTE_PRICE.value:
        return LEVEL_ABSOLUTE_PRICE
    if value == IntrabarLevelMode.PRICE_DISTANCE.value:
        return LEVEL_PRICE_DISTANCE
    if value == IntrabarLevelMode.PERCENT_DISTANCE.value:
        return LEVEL_PERCENT_DISTANCE
    raise NotImplementedError(f"unsupported intrabar level mode={mode!r}")


def _sizing_mode_code(mode) -> int:
    value = mode.value if hasattr(mode, "value") else str(mode)
    mapping = {
        IntrabarSizingMode.UNITS.value: SIZING_UNITS,
        IntrabarSizingMode.FIXED_NOTIONAL.value: SIZING_FIXED_NOTIONAL,
        IntrabarSizingMode.PCT_EQUITY.value: SIZING_PCT_EQUITY,
        IntrabarSizingMode.RISK_PER_TRADE.value: SIZING_RISK_PER_TRADE,
    }
    if value not in mapping:
        raise NotImplementedError(f"unsupported intrabar sizing_mode={mode!r}")
    return mapping[value]


def _bar_timestamp_semantics_code(value: str) -> int:
    semantics = str(value or "close").lower().strip()
    if semantics == "close":
        return BAR_TS_CLOSE
    if semantics == "open":
        return BAR_TS_OPEN
    raise ValueError("bar_timestamp_semantics must be 'open' or 'close'")


def _session_entry_policy_code(policy) -> int:
    value = policy.value if hasattr(policy, "value") else str(policy)
    if value == EntryPositionPolicy.CURRENT_BEHAVIOR.value:
        return SESSION_ENTRY_CURRENT
    if value == EntryPositionPolicy.FLAT_ONLY.value:
        return SESSION_ENTRY_FLAT_ONLY
    if value == EntryPositionPolicy.REVERSE.value:
        return SESSION_ENTRY_REVERSE
    raise NotImplementedError(f"unsupported session entry_position_policy={policy!r}")


def _session_counter_basis_code(policy) -> int:
    value = policy.value if hasattr(policy, "value") else str(policy)
    if value == SessionCounterBasis.FILLED_ENTRY.value:
        return SESSION_COUNTER_FILLED
    if value == SessionCounterBasis.ACCEPTED_ENTRY.value:
        return SESSION_COUNTER_ACCEPTED
    raise NotImplementedError(f"unsupported session counter_basis={policy!r}")


def _session_reentry_policy_code(policy) -> int:
    value = policy.value if hasattr(policy, "value") else str(policy)
    if value == ProtectiveExitReentryPolicy.ALLOW.value:
        return SESSION_REENTRY_ALLOW
    if value == ProtectiveExitReentryPolicy.SUPPRESS_SIGNAL_BAR.value:
        return SESSION_REENTRY_SUPPRESS_SIGNAL_BAR
    raise NotImplementedError(f"unsupported protective_exit_reentry_policy={policy!r}")


def _same_bar_policy_code(policy) -> int:
    value = policy.value if hasattr(policy, "value") else str(policy)
    mapping = {
        IntrabarSameBarPolicy.CONSERVATIVE.value: SAME_BAR_CONSERVATIVE,
        IntrabarSameBarPolicy.STOP_FIRST.value: SAME_BAR_STOP_FIRST,
        IntrabarSameBarPolicy.TP_FIRST.value: SAME_BAR_TP_FIRST,
        IntrabarSameBarPolicy.OHLC_PATH.value: SAME_BAR_OHLC_PATH,
        IntrabarSameBarPolicy.OLHC_PATH.value: SAME_BAR_OLHC_PATH,
        IntrabarSameBarPolicy.REJECT_AMBIGUOUS.value: SAME_BAR_REJECT_AMBIGUOUS,
    }
    if value not in mapping:
        raise NotImplementedError(f"unsupported same-bar policy={policy!r}")
    return mapping[value]


def _tp_policy_code(policy) -> int:
    value = policy.value if hasattr(policy, "value") else str(policy)
    if value == TakeProfitGapPolicy.LIMIT_PRICE_CONSERVATIVE.value:
        return TP_LIMIT_CONSERVATIVE
    if value == TakeProfitGapPolicy.OPEN_PRICE_IMPROVEMENT.value:
        return TP_OPEN_PRICE_IMPROVEMENT
    raise NotImplementedError(f"unsupported take-profit gap policy={policy!r}")


def _normalize_report_level(report_level: str) -> str:
    level = str(report_level or "standard").lower().strip()
    aliases = {"full": "audit", "debug": "audit", "optimizer": "minimal", "scoring": "minimal"}
    level = aliases.get(level, level)
    if level not in {"minimal", "standard", "audit"}:
        raise ValueError("report_level must be minimal, standard, or audit")
    return level


def _assert_intrabar_audit_parity(first, second, atol: float = 1e-9) -> None:
    for i, name in enumerate(("equity", "position", "average_entry", "active_stop", "active_take_profit", "fees", "funding", "flags")):
        if not np.allclose(first[i], second[i], atol=atol, rtol=0.0):
            raise AssertionError(f"intrabar audit replay drifted from pass 1 for {name}")
    for i, name in ((10, "fill_count"), (11, "ambiguity_count"), (12, "rejected_count"), (13, "liquidated"), (14, "liquidation_bar")):
        if first[i] != second[i]:
            raise AssertionError(f"intrabar audit replay drifted from pass 1 for {name}")


def _assert_intrabar_session_audit_parity(first, second, atol: float = 1e-9) -> None:
    _assert_intrabar_audit_parity(first, second, atol=atol)
    for i, name in (
        (22, "session_reset_count"),
        (23, "session_forced_exit_count"),
        (24, "entry_window_blocked_count"),
        (25, "long_quota_blocked_count"),
        (26, "short_quota_blocked_count"),
        (27, "flat_only_blocked_count"),
        (28, "stale_session_signal_count"),
        (29, "reentry_suppressed_count"),
    ):
        if first[i] != second[i]:
            raise AssertionError(f"intrabar session audit replay drifted from pass 1 for {name}")


def _materialize_intrabar_fills(
    *,
    timestamps_ns: np.ndarray,
    fill_bar: np.ndarray,
    fill_seq: np.ndarray,
    fill_side: np.ndarray,
    fill_qty: np.ndarray,
    fill_price: np.ndarray,
    fill_fee: np.ndarray,
    fill_reason: np.ndarray,
    fill_count: int,
) -> tuple[IntrabarFill, ...]:
    idx = pd.DatetimeIndex(pd.to_datetime(timestamps_ns, utc=True))
    out = []
    for i in range(fill_count):
        bar = int(fill_bar[i])
        out.append(
            IntrabarFill(
                bar_index=bar,
                sequence=int(fill_seq[i]),
                timestamp=pd.Timestamp(idx[bar]),
                side=int(fill_side[i]),
                qty=float(fill_qty[i]),
                price=float(fill_price[i]),
                fee=float(fill_fee[i]),
                reason=_reason_code_to_enum(int(fill_reason[i])),
            )
        )
    return tuple(out)


def _fills_to_report(fills: Sequence[IntrabarFill]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "bar_index": fill.bar_index,
                "sequence": fill.sequence,
                "timestamp": fill.timestamp,
                "side": fill.side,
                "qty": fill.qty,
                "price": fill.price,
                "fee": fill.fee,
                "reason": fill.reason.value,
            }
            for fill in fills
        ]
    )


def _reason_code_to_enum(code: int) -> IntrabarFillReason:
    mapping = {
        FILL_ENTRY: IntrabarFillReason.ENTRY,
        FILL_TECHNICAL_EXIT: IntrabarFillReason.TECHNICAL_EXIT,
        FILL_REVERSAL_EXIT: IntrabarFillReason.REVERSAL_EXIT,
        FILL_REVERSAL_ENTRY: IntrabarFillReason.REVERSAL_ENTRY,
        FILL_STOP_LOSS: IntrabarFillReason.STOP_LOSS,
        FILL_TAKE_PROFIT: IntrabarFillReason.TAKE_PROFIT,
        FILL_LIQUIDATION: IntrabarFillReason.LIQUIDATION,
        FILL_FINAL_CLOSE: IntrabarFillReason.FINAL_CLOSE,
        FILL_SESSION_FORCED_EXIT: IntrabarFillReason.SESSION_FORCED_EXIT,
    }
    return mapping.get(code, IntrabarFillReason.ENTRY)


def _reason_series_to_codes(series: pd.Series) -> np.ndarray:
    out = np.zeros(len(series), dtype=np.int16)
    mapping = {reason.value: code for code, reason in (
        (FILL_ENTRY, IntrabarFillReason.ENTRY),
        (FILL_TECHNICAL_EXIT, IntrabarFillReason.TECHNICAL_EXIT),
        (FILL_REVERSAL_EXIT, IntrabarFillReason.REVERSAL_EXIT),
        (FILL_REVERSAL_ENTRY, IntrabarFillReason.REVERSAL_ENTRY),
        (FILL_STOP_LOSS, IntrabarFillReason.STOP_LOSS),
        (FILL_TAKE_PROFIT, IntrabarFillReason.TAKE_PROFIT),
        (FILL_LIQUIDATION, IntrabarFillReason.LIQUIDATION),
        (FILL_FINAL_CLOSE, IntrabarFillReason.FINAL_CLOSE),
        (FILL_SESSION_FORCED_EXIT, IntrabarFillReason.SESSION_FORCED_EXIT),
    )}
    for i, value in enumerate(series.astype(str)):
        out[i] = mapping.get(value, 0)
    return out


def _validate_fill_replay_tape(fill_tape: FillReplayTape, n_bars: int) -> None:
    if not (len(fill_tape.bar_index) == len(fill_tape.sequence) == len(fill_tape.side) == len(fill_tape.qty) == len(fill_tape.price) == len(fill_tape.fee)):
        raise ValueError("fill replay arrays must have matching lengths")
    if len(fill_tape.bar_index) == 0:
        return
    if np.any(fill_tape.bar_index < 0) or np.any(fill_tape.bar_index >= n_bars):
        raise ValueError("fill replay bar_index is out of market tape range")
    if not np.isfinite(fill_tape.qty).all() or not np.isfinite(fill_tape.price).all() or not np.isfinite(fill_tape.fee).all():
        raise ValueError("fill replay qty/price/fee must be finite")
    if np.any(fill_tape.qty <= 0.0) or np.any(fill_tape.price <= 0.0) or np.any(fill_tape.fee < 0.0):
        raise ValueError("fill replay qty/price must be positive and fee non-negative")
    prev_bar = int(fill_tape.bar_index[0])
    prev_seq = int(fill_tape.sequence[0])
    for bar, seq in zip(fill_tape.bar_index[1:], fill_tape.sequence[1:]):
        bar_i = int(bar)
        seq_i = int(seq)
        if bar_i < prev_bar or (bar_i == prev_bar and seq_i < prev_seq):
            raise ValueError("fill replay tape must be sorted by bar_index then sequence")
        prev_bar = bar_i
        prev_seq = seq_i
