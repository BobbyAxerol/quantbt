"""
Readable Python oracle for the Phase 31 intrabar execution contract.

This is not a performance engine. It is the reference state machine used to
prove the later Numba kernel. Strategy output is intentionally compact:
entry side/size plus optional stop, take-profit, trailing distance, and
technical-exit arrays.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, IntFlag
from typing import Dict, Optional, Sequence

import numpy as np
import pandas as pd

from ..contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1
from .equity_accumulation import post_fill
from .execution_contract import (
    EntryMarginPolicy,
    ExecutionContract,
    IntrabarSameBarPolicy,
    TakeProfitGapPolicy,
)
from .constraints import quantize_signed_quantity
from .quantity_request import requested_quantity_metadata
from .quantity_lattice import grid_notional, signed_grid_value
from .price_offset import offset_price
from .intrabar_primitives import (
    _legacy_tp_price,
    _market_price, _optional_bool_array, _optional_float_array, _quantize_price, _snap_protective_touch,
)
from .intrabar_session import (
    EntryPositionPolicy,
    IntrabarSessionTape,
    ProtectiveExitReentryPolicy,
    SessionCounterBasis,
    SessionExecutionPolicy,
)
from .market_tape import PreparedMarketTape
from .schema import AccountConfig


class IntrabarLevelMode(str, Enum):
    ABSOLUTE_PRICE = "absolute_price"
    PRICE_DISTANCE = "price_distance"
    PERCENT_DISTANCE = "percent_distance"


class IntrabarSizingMode(str, Enum):
    UNITS = "units"
    FIXED_NOTIONAL = "fixed_notional"
    PCT_EQUITY = "pct_equity"
    RISK_PER_TRADE = "risk_per_trade"


class IntrabarFillReason(str, Enum):
    ENTRY = "entry"
    TECHNICAL_EXIT = "technical_exit"
    REVERSAL_EXIT = "reversal_exit"
    REVERSAL_ENTRY = "reversal_entry"
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"
    LIQUIDATION = "liquidation"
    FINAL_CLOSE = "final_close"
    SESSION_FORCED_EXIT = "session_forced_exit"


class IntrabarEventFlag(IntFlag):
    NONE = 0
    ENTRY_FILLED = 1 << 0
    EXIT_FILLED = 1 << 1
    STOP_FILLED = 1 << 2
    TP_FILLED = 1 << 3
    TECH_EXIT = 1 << 4
    REVERSAL = 1 << 5
    AMBIGUOUS = 1 << 6
    FUNDING = 1 << 7
    LIQUIDATION = 1 << 8
    REJECTED = 1 << 9
    ENTRY_SUPPRESSED = 1 << 10
    SESSION_RESET = 1 << 11
    SESSION_FORCED_EXIT = 1 << 12
    ENTRY_WINDOW_BLOCKED = 1 << 13
    ENTRY_QUOTA_BLOCKED = 1 << 14
    FLAT_ONLY_BLOCKED = 1 << 15
    STALE_SESSION_SIGNAL = 1 << 16
    PROTECTIVE_REENTRY_BLOCKED = 1 << 17


@dataclass(frozen=True)
class IntrabarIntentTape:
    entry_side: np.ndarray
    entry_size: np.ndarray
    stop_value: Optional[np.ndarray] = None
    take_profit_value: Optional[np.ndarray] = None
    trailing_value: Optional[np.ndarray] = None
    technical_exit: Optional[np.ndarray] = None
    exit_long: Optional[np.ndarray] = None
    exit_short: Optional[np.ndarray] = None
    level_mode: IntrabarLevelMode = IntrabarLevelMode.PERCENT_DISTANCE
    multi_tp: IntrabarMultiTpPlanV1 | None = None

    def __post_init__(self) -> None:
        n = len(self.entry_side)
        if len(self.entry_size) != n:
            raise ValueError("entry_size must have the same length as entry_side")
        for name in ("stop_value", "take_profit_value", "trailing_value", "technical_exit", "exit_long", "exit_short"):
            value = getattr(self, name)
            if value is not None and len(value) != n:
                raise ValueError(f"{name} must have the same length as entry_side")
        if self.multi_tp is not None:
            if type(self.multi_tp) is not IntrabarMultiTpPlanV1:
                raise TypeError("multi_tp must be an IntrabarMultiTpPlanV1 or None")
            if self.multi_tp.bars != n:
                raise ValueError("multi_tp bars must match the length of entry_side")
            if self.take_profit_value is not None and not np.all(np.isnan(self.take_profit_value)):
                raise ValueError("take_profit_value must be absent or all NaN when multi_tp is provided")

    @classmethod
    def from_arrays(
        cls,
        *,
        entry_side: Sequence,
        entry_size: Sequence,
        stop_value: Optional[Sequence] = None,
        take_profit_value: Optional[Sequence] = None,
        trailing_value: Optional[Sequence] = None,
        technical_exit: Optional[Sequence] = None,
        exit_long: Optional[Sequence] = None,
        exit_short: Optional[Sequence] = None,
        level_mode: IntrabarLevelMode = IntrabarLevelMode.PERCENT_DISTANCE,
        multi_tp: IntrabarMultiTpPlanV1 | None = None,
    ) -> "IntrabarIntentTape":
        legacy_exit = None if technical_exit is None else np.ascontiguousarray(technical_exit, dtype=np.bool_)
        return cls(
            entry_side=np.ascontiguousarray(entry_side, dtype=np.int8),
            entry_size=np.ascontiguousarray(entry_size, dtype=np.float64),
            stop_value=_optional_float_array(stop_value),
            take_profit_value=_optional_float_array(take_profit_value),
            trailing_value=_optional_float_array(trailing_value),
            technical_exit=legacy_exit,
            exit_long=legacy_exit if exit_long is None and legacy_exit is not None else _optional_bool_array(exit_long),
            exit_short=legacy_exit if exit_short is None and legacy_exit is not None else _optional_bool_array(exit_short),
            level_mode=level_mode,
            multi_tp=multi_tp,
        )

    @classmethod
    def from_frame(
        cls,
        frame: pd.DataFrame,
        *,
        entry_side_col: str = "entry_side",
        signal_col: Optional[str] = None,
        entry_size_col: str = "entry_size",
        stop_col: str = "stop_value",
        take_profit_col: str = "take_profit_value",
        trailing_col: str = "trailing_value",
        technical_exit_col: str = "technical_exit",
        exit_long_col: str = "exit_long",
        exit_short_col: str = "exit_short",
        level_mode: IntrabarLevelMode = IntrabarLevelMode.PERCENT_DISTANCE,
        multi_tp: IntrabarMultiTpPlanV1 | None = None,
    ) -> "IntrabarIntentTape":
        """Build intrabar intents from an alpha output frame.

        This is an adapter convenience only. Strategy code still owns signal
        causality; the intrabar kernel still owns fills, SL/TP/trailing, fee,
        funding, margin, and liquidation semantics. Multi-TP plans are passed
        explicitly, never inferred from frame attributes or aligned by index.
        """

        if not isinstance(frame, pd.DataFrame):
            raise TypeError("frame must be a pandas DataFrame")
        if entry_side_col in frame:
            side = np.sign(frame[entry_side_col].fillna(0.0).to_numpy(dtype=float)).astype(np.int8)
        else:
            raw_col = signal_col or ("signal" if "signal" in frame else "entry")
            if raw_col not in frame:
                raise ValueError(f"frame must contain {entry_side_col!r}, {raw_col!r}, or provide signal_col")
            raw = frame[raw_col].fillna(0.0).to_numpy(dtype=float)
            side = np.sign(raw).astype(np.int8)
        if entry_size_col in frame:
            size = np.abs(frame[entry_size_col].fillna(0.0).to_numpy(dtype=float))
        else:
            size = np.abs(side.astype(np.float64))

        def optional(name: str):
            return frame[name].to_numpy() if name in frame else None

        return cls.from_arrays(
            entry_side=side,
            entry_size=size,
            stop_value=optional(stop_col),
            take_profit_value=optional(take_profit_col),
            trailing_value=optional(trailing_col),
            technical_exit=optional(technical_exit_col),
            exit_long=optional(exit_long_col),
            exit_short=optional(exit_short_col),
            level_mode=level_mode,
            multi_tp=multi_tp,
        )


@dataclass(frozen=True)
class IntrabarFill:
    bar_index: int
    sequence: int
    timestamp: pd.Timestamp
    side: int
    qty: float
    price: float
    fee: float
    reason: IntrabarFillReason


@dataclass(frozen=True)
class IntrabarReferenceResult:
    equity: pd.Series
    position: pd.Series
    average_entry: pd.Series
    active_stop: pd.Series
    active_take_profit: pd.Series
    fees: pd.Series
    funding: pd.Series
    event_flags: pd.Series
    fills: tuple[IntrabarFill, ...]
    ambiguity_count: int
    rejected_count: int = 0
    liquidated: bool = False
    liquidation_bar: int = -1
    metadata: Dict = field(default_factory=dict)


def run_intrabar_reference(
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
    session_policy: Optional[SessionExecutionPolicy] = None,
    session_tape: Optional[IntrabarSessionTape] = None,
) -> IntrabarReferenceResult:
    """
    Execute a single-symbol intrabar bracket tape with causal next-open timing.

    Decision arrays at index `t-1` become executable at `open[t]`.
    """
    if intent.multi_tp is not None:
        raise NotImplementedError(
            "run_intrabar_reference multi_tp financial execution is not implemented for the Python reference"
        )
    from .portfolio_validation import validate_gross_cross_account
    validate_gross_cross_account(account, allow_margin_buffer=True)
    if tape.n_symbols != 1:
        raise NotImplementedError("Phase 31B intrabar oracle certifies single-symbol tapes only")
    if len(intent.entry_side) != tape.n_bars:
        raise ValueError("intent length must match market tape length")
    if account.initial_capital <= 0.0:
        raise ValueError("initial_capital must be > 0")
    if fee_rate < 0.0 or slippage_rate < 0.0:
        raise ValueError("fee_rate and slippage_rate must be >= 0")
    if (session_policy is None) != (session_tape is None):
        raise ValueError("session_policy and session_tape must be provided together")
    session_enabled = session_policy is not None
    if session_enabled and len(session_tape.session_id) != tape.n_bars:
        raise ValueError("session_tape length must match market tape length")
    contract = contract or ExecutionContract.intrabar_bracket()
    ordered_risk = contract.engine_id == "intrabar_bracket_chronological_v1"
    value_step = qty_step if ordered_risk else 0.0
    from .quantity_request import quantize_requested_quantity_v2
    request_quantize=quantize_requested_quantity_v2 if ordered_risk else quantize_signed_quantity
    if contract.engine_id not in {"intrabar_bracket_v1", "intrabar_bracket_chronological_v1"}:
        raise ValueError("run_intrabar_reference requires intrabar_bracket_v1 contract")
    _validate_intrabar_contract_supported(contract)
    entry_margin_post_fee = contract.entry_margin_policy is EntryMarginPolicy.POST_ENTRY_FEE_V1
    sizing_code = IntrabarSizingMode(sizing_mode)

    idx = pd.DatetimeIndex(pd.to_datetime(tape.timestamps_ns, utc=True))
    opens = tape.opens[:, 0]
    highs = tape.highs[:, 0]
    lows = tape.lows[:, 0]
    closes = tape.closes[:, 0]
    funding_rates = tape.funding_rates[:, 0]
    funding_mask = tape.funding_event_mask
    timestamp_semantics = str(getattr(tape, "bar_timestamp_semantics", "close")).lower().strip()
    if timestamp_semantics not in {"open", "close"}:
        raise ValueError("bar_timestamp_semantics must be 'open' or 'close'")
    funding_at_open = timestamp_semantics == "open"

    n = tape.n_bars
    equity_arr = np.zeros(n, dtype=np.float64)
    pos_arr = np.zeros(n, dtype=np.float64)
    avg_arr = np.zeros(n, dtype=np.float64)
    stop_arr = np.zeros(n, dtype=np.float64)
    tp_arr = np.zeros(n, dtype=np.float64)
    fee_arr = np.zeros(n, dtype=np.float64)
    funding_arr = np.zeros(n, dtype=np.float64)
    flags_arr = np.zeros(n, dtype=np.uint32)

    equity = float(account.initial_capital)
    residual = 0.0
    position = 0.0
    avg_entry = 0.0
    active_stop = np.nan
    active_tp = np.nan
    fills: list[IntrabarFill] = []
    ambiguity_count = 0
    rejected_count = 0
    liquidated = False
    liquidation_bar = -1
    current_session_id = int(session_tape.session_id[0]) if session_enabled and n else 0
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

    outcome_fills = []
    funding_cursor = np.full(n, -1, dtype=np.int64)
    account_adjustments = np.zeros(n)

    def captured_fill(bar, sequence, timestamp, side, qty, price, fee, reason):
        before = 0. if reason in (IntrabarFillReason.ENTRY, IntrabarFillReason.REVERSAL_ENTRY) else position
        outcome_fills.append((before, before+side*qty, before*(price-avg_entry)*contract_size))
        return _fill(bar, sequence, timestamp, side, qty, price, fee, reason)

    equity_arr[0] = equity
    for t in range(1, n):
        if liquidated:
            equity_arr[t] = 0.0
            pos_arr[t] = 0.0
            avg_arr[t] = 0.0
            stop_arr[t] = 0.0
            tp_arr[t] = 0.0
            continue

        seq = 0
        open_ref = float(opens[t])
        close_ref = float(closes[t])
        last_ref = open_ref
        if position != 0.0:
            equity, residual = post_fill(equity, residual, signed_grid_value(position, open_ref - float(closes[t - 1]), contract_size, value_step), 0.0, ordered_risk)

        reentry_block_from_previous_bar = False
        if session_enabled:
            bar_session_id = int(session_tape.session_id[t])
            if bar_session_id != current_session_id:
                current_session_id = bar_session_id
                long_entry_count = 0
                short_entry_count = 0
                protective_exit_on_previous_bar = False
                flags_arr[t] |= int(IntrabarEventFlag.SESSION_RESET)
                session_reset_count += 1
            reentry_block_from_previous_bar = bool(protective_exit_on_previous_bar)
            protective_exit_on_previous_bar = False

        if position != 0.0 and (
            _maintenance_breached(equity, position, open_ref, contract_size, account.maintenance_ratio,
                                  qty_step if ordered_risk else 0.)
            or (ordered_risk and equity <= 0.0)
        ):
            side = -1 if position > 0.0 else 1
            price = _market_price(open_ref, side, slippage_rate, tick_size=tick_size)
            fee = signed_grid_value(abs(position), price, contract_size, value_step) * fee_rate
            equity, residual = post_fill(equity, residual, signed_grid_value(position, price - open_ref, contract_size, value_step), fee, ordered_risk)
            fee_arr[t] += fee
            fills.append(captured_fill(t, seq, idx[t], side, abs(position), price, fee, IntrabarFillReason.LIQUIDATION))
            flags_arr[t] |= int(IntrabarEventFlag.EXIT_FILLED | IntrabarEventFlag.LIQUIDATION)
            liquidated = True
            liquidation_bar = t
            account_adjustments[t] = -equity
            equity = 0.0
            position = 0.0
            avg_entry = 0.0
            active_stop = np.nan
            active_tp = np.nan
            equity_arr[t] = 0.0
            pos_arr[t] = 0.0
            avg_arr[t] = 0.0
            stop_arr[t] = 0.0
            tp_arr[t] = 0.0
            continue

        if funding_at_open and position != 0.0 and funding_mask[t]:
            funding_cost = signed_grid_value(position, open_ref, contract_size, value_step) * funding_rates[t]
            equity, residual = post_fill(equity, residual, 0.0, funding_cost, ordered_risk)
            funding_arr[t] = funding_cost
            funding_cursor[t] = len(fills)
            flags_arr[t] |= int(IntrabarEventFlag.FUNDING)

        if ordered_risk and position != 0.0 and (
            equity <= _maintenance(position, open_ref, contract_size, account.maintenance_ratio, qty_step)
        ):
            side = -1 if position > 0 else 1
            price = _market_price(open_ref, side, slippage_rate, tick_size=tick_size)
            fee = signed_grid_value(abs(position), price, contract_size, value_step)*fee_rate
            fee_arr[t] += fee
            fills.append(captured_fill(t, seq, idx[t], side, abs(position), price, fee, IntrabarFillReason.LIQUIDATION))
            flags_arr[t] |= int(IntrabarEventFlag.EXIT_FILLED | IntrabarEventFlag.LIQUIDATION)
            liquidated, liquidation_bar = True, t
            account_adjustments[t] = -(equity + signed_grid_value(position, price-open_ref, contract_size, value_step)-fee)
            equity = position = avg_entry = 0.0
            active_stop = active_tp = np.nan
            equity_arr[t] = 0.0
            continue

        force_flat_bar = bool(session_enabled and session_tape.force_flat_at_open[t])
        if force_flat_bar and position != 0.0:
            side = -1 if position > 0.0 else 1
            price = _market_price(open_ref, side, slippage_rate, tick_size=tick_size)
            fee = signed_grid_value(abs(position), price, contract_size, value_step) * fee_rate
            equity, residual = post_fill(equity, residual, signed_grid_value(position, price - open_ref, contract_size, value_step), fee, ordered_risk)
            fee_arr[t] += fee
            fills.append(captured_fill(t, seq, idx[t], side, abs(position), price, fee, IntrabarFillReason.SESSION_FORCED_EXIT))
            seq += 1
            flags_arr[t] |= int(IntrabarEventFlag.EXIT_FILLED | IntrabarEventFlag.SESSION_FORCED_EXIT)
            session_forced_exit_count += 1
            position = 0.0
            avg_entry = 0.0
            active_stop = np.nan
            active_tp = np.nan

        pending_side = int(intent.entry_side[t - 1])
        pending_size = float(intent.entry_size[t - 1])
        pending_exit = _pending_exit(intent, t - 1, position)
        stale_session_signal = bool(
            session_enabled
            and session_policy.cancel_pending_on_session_change
            and pending_side != 0
            and int(session_tape.session_id[t - 1]) != int(session_tape.session_id[t])
        )
        if stale_session_signal:
            pending_side = 0
            pending_size = 0.0
            flags_arr[t] |= int(IntrabarEventFlag.STALE_SESSION_SIGNAL | IntrabarEventFlag.ENTRY_SUPPRESSED)
            stale_session_signal_count += 1
        if (
            session_enabled
            and pending_side != 0
            and position != 0.0
            and session_policy.entry_position_policy is EntryPositionPolicy.FLAT_ONLY
        ):
            pending_side = 0
            pending_size = 0.0
            flags_arr[t] |= int(IntrabarEventFlag.FLAT_ONLY_BLOCKED | IntrabarEventFlag.ENTRY_SUPPRESSED)
            flat_only_blocked_count += 1
        exit_same_side_conflict = bool(
            pending_exit and pending_side != 0 and position != 0.0 and np.sign(position) == pending_side
        )
        reversal_allowed = not (
            session_enabled and session_policy.entry_position_policy is EntryPositionPolicy.FLAT_ONLY
        )

        if position != 0.0 and (pending_exit or (reversal_allowed and pending_side != 0 and np.sign(position) != pending_side)):
            reason = IntrabarFillReason.REVERSAL_EXIT if pending_side != 0 and np.sign(position) != pending_side else IntrabarFillReason.TECHNICAL_EXIT
            side = -1 if position > 0.0 else 1
            price = _market_price(open_ref, side, slippage_rate, tick_size=tick_size)
            fee = signed_grid_value(abs(position), price, contract_size, value_step) * fee_rate
            equity, residual = post_fill(equity, residual, signed_grid_value(position, price - open_ref, contract_size, value_step), fee, ordered_risk)
            fee_arr[t] += fee
            fills.append(captured_fill(t, seq, idx[t], side, abs(position), price, fee, reason))
            seq += 1
            flags_arr[t] |= int(IntrabarEventFlag.EXIT_FILLED)
            if reason is IntrabarFillReason.TECHNICAL_EXIT:
                flags_arr[t] |= int(IntrabarEventFlag.TECH_EXIT)
            else:
                flags_arr[t] |= int(IntrabarEventFlag.REVERSAL)
            position = 0.0
            avg_entry = 0.0
            active_stop = np.nan
            active_tp = np.nan

        if pending_side != 0 and pending_size > 0.0 and position == 0.0:
            side = 1 if pending_side > 0 else -1
            price = _market_price(open_ref, side, slippage_rate, tick_size=tick_size)
            entry_blocked = False
            if session_enabled:
                if force_flat_bar and session_policy.suppress_entry_on_force_flat_bar:
                    entry_blocked = True
                    flags_arr[t] |= int(IntrabarEventFlag.SESSION_FORCED_EXIT | IntrabarEventFlag.ENTRY_SUPPRESSED)
                elif not bool(session_tape.entry_allowed_at_open[t]):
                    entry_blocked = True
                    entry_window_blocked_count += 1
                    flags_arr[t] |= int(IntrabarEventFlag.ENTRY_WINDOW_BLOCKED | IntrabarEventFlag.ENTRY_SUPPRESSED)
                elif (
                    session_policy.protective_exit_reentry_policy is ProtectiveExitReentryPolicy.SUPPRESS_SIGNAL_BAR
                    and reentry_block_from_previous_bar
                ):
                    entry_blocked = True
                    reentry_suppressed_count += 1
                    flags_arr[t] |= int(IntrabarEventFlag.PROTECTIVE_REENTRY_BLOCKED | IntrabarEventFlag.ENTRY_SUPPRESSED)
                elif side > 0 and session_policy.max_long_entries_per_session is not None and long_entry_count >= session_policy.max_long_entries_per_session:
                    entry_blocked = True
                    long_quota_blocked_count += 1
                    flags_arr[t] |= int(IntrabarEventFlag.ENTRY_QUOTA_BLOCKED | IntrabarEventFlag.ENTRY_SUPPRESSED)
                elif side < 0 and session_policy.max_short_entries_per_session is not None and short_entry_count >= session_policy.max_short_entries_per_session:
                    entry_blocked = True
                    short_quota_blocked_count += 1
                    flags_arr[t] |= int(IntrabarEventFlag.ENTRY_QUOTA_BLOCKED | IntrabarEventFlag.ENTRY_SUPPRESSED)
            if exit_same_side_conflict or entry_blocked:
                qty = 0.0
            else:
                qty = _compile_entry_quantity(
                    size_weight=float(pending_size),
                    fill_price=price,
                    equity=equity,
                    contract_size=contract_size,
                    sizing_mode=sizing_code,
                    fixed_notional=fixed_notional,
                    equity_fraction=equity_fraction,
                    risk_fraction=risk_fraction,
                    stop_value=None if intent.stop_value is None else float(intent.stop_value[t - 1]),
                    level_mode=intent.level_mode,
                    side=side,
                    tick_size=tick_size,
                )
                qty = abs(
                    request_quantize(
                        qty,
                        price,
                        contract_size=contract_size,
                        qty_step=qty_step,
                        min_qty=min_qty,
                        min_notional=min_notional,
                    )
                )
            if exit_same_side_conflict or entry_blocked:
                flags_arr[t] |= int(IntrabarEventFlag.ENTRY_SUPPRESSED)
                equity_arr[t] = equity
                pos_arr[t] = position
                avg_arr[t] = avg_entry
                stop_arr[t] = 0.0 if not np.isfinite(active_stop) else active_stop
                tp_arr[t] = 0.0 if not np.isfinite(active_tp) else active_tp
                continue
            if qty <= 0.0:
                flags_arr[t] |= int(IntrabarEventFlag.REJECTED)
                rejected_count += 1
                equity_arr[t] = equity
                pos_arr[t] = position
                avg_arr[t] = avg_entry
                stop_arr[t] = 0.0 if not np.isfinite(active_stop) else active_stop
                tp_arr[t] = 0.0 if not np.isfinite(active_tp) else active_tp
                continue
            fee = signed_grid_value(qty, price, contract_size, value_step) * fee_rate
            admission_equity, projected_residual = post_fill(
                equity, residual, 0.0, fee if entry_margin_post_fee else 0.0, ordered_risk)
            marked, _ = post_fill(admission_equity, projected_residual, signed_grid_value(side * qty, open_ref - price, contract_size, value_step), 0.0, ordered_risk)
            if (not _has_initial_margin(admission_equity, qty, price, contract_size, account.leverage,
                                        account.margin_buffer, qty_step if ordered_risk else 0.)
                    or (ordered_risk and marked <= _maintenance(qty, open_ref, contract_size,
                                                               account.maintenance_ratio, qty_step))):
                flags_arr[t] |= int(IntrabarEventFlag.REJECTED)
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
            active_stop, active_tp = _initial_bracket(intent, t - 1, side, price, tick_size=tick_size)
            reason = IntrabarFillReason.REVERSAL_ENTRY if flags_arr[t] & int(IntrabarEventFlag.REVERSAL) else IntrabarFillReason.ENTRY
            fills.append(captured_fill(t, seq, idx[t], side, qty, price, fee, reason))
            seq += 1
            flags_arr[t] |= int(IntrabarEventFlag.ENTRY_FILLED)
            if session_enabled and session_policy.counter_basis in {SessionCounterBasis.FILLED_ENTRY, SessionCounterBasis.ACCEPTED_ENTRY}:
                if side > 0:
                    long_entry_count += 1
                else:
                    short_entry_count += 1

        if ordered_risk and position != 0.0:
            from .intrabar_ordered_path import ordered_intrabar_boundary
            boundary = ordered_intrabar_boundary(equity=equity, position=position,
                last_reference=last_ref, open_price=open_ref, high=float(highs[t]), low=float(lows[t]),
                close=close_ref, stop=active_stop, target=active_tp, contract_size=contract_size,
                maintenance_ratio=account.maintenance_ratio,
                high_first=contract.same_bar_policy is IntrabarSameBarPolicy.OHLC_PATH,
                close_funding_rate=(float(funding_rates[t]) if not funding_at_open and funding_mask[t] else None),
                improve_tp_gap=contract.take_profit_gap_policy is TakeProfitGapPolicy.OPEN_PRICE_IMPROVEMENT,
                tick_size=tick_size, qty_step=qty_step, residual=residual)
            equity, last_ref, residual = boundary.equity, boundary.reference, boundary.residual
            if boundary.ambiguous:
                flags_arr[t] |= int(IntrabarEventFlag.AMBIGUOUS)
                ambiguity_count += 1
            funding_arr[t] += boundary.funding
            if boundary.funding_applied:
                funding_cursor[t] = len(fills)
                flags_arr[t] |= int(IntrabarEventFlag.FUNDING)
            if boundary.reason is not None:
                reason = IntrabarFillReason(boundary.reason)
                side, qty = (-1 if position > 0 else 1), abs(position)
                if boundary.limit_price is None:
                    price = _market_price(last_ref, side, slippage_rate, tick_size=tick_size)
                elif boundary.limit_price == active_tp:
                    price = active_tp
                else:
                    improved = _quantize_price(boundary.limit_price, side, tick_size)
                    price = max(active_tp, improved) if position > 0 else min(active_tp, improved)
                fee = signed_grid_value(qty, price, contract_size, value_step)*fee_rate
                equity, residual = post_fill(equity, residual, signed_grid_value(position, price-last_ref, contract_size, value_step), fee, ordered_risk)
                fee_arr[t] += fee
                fills.append(captured_fill(t, seq, idx[t], side, qty, price, fee, reason))
                seq += 1
                flags_arr[t] |= int(IntrabarEventFlag.EXIT_FILLED)
                if reason is IntrabarFillReason.LIQUIDATION:
                    flags_arr[t] |= int(IntrabarEventFlag.LIQUIDATION)
                    account_adjustments[t] = -equity
                    liquidated, liquidation_bar, equity = True, t, 0.0
                else:
                    flags_arr[t] |= int(IntrabarEventFlag.STOP_FILLED if reason is IntrabarFillReason.STOP_LOSS else IntrabarEventFlag.TP_FILLED)
                    if session_enabled:
                        protective_exit_on_previous_bar = True
                position = avg_entry = 0.0
                active_stop = active_tp = np.nan
            else:
                active_stop = _update_trailing(intent, t, position, close_ref, active_stop, tick_size=tick_size)

        if not ordered_risk and position != 0.0:
            exit_info = _resolve_intrabar_exit(
                side=1 if position > 0.0 else -1,
                open_price=open_ref,
                high=float(highs[t]),
                low=float(lows[t]),
                stop_price=active_stop,
                tp_price=active_tp,
                same_bar_policy=contract.same_bar_policy,
                take_profit_gap_policy=contract.take_profit_gap_policy,
                slippage_rate=slippage_rate,
                tick_size=tick_size,
            )
            if exit_info is not None:
                exit_side, exit_price, reason, ambiguous = exit_info
                if ambiguous:
                    flags_arr[t] |= int(IntrabarEventFlag.AMBIGUOUS)
                    ambiguity_count += 1
                qty = abs(position)
                fee = signed_grid_value(qty, exit_price, contract_size, value_step) * fee_rate
                equity, residual = post_fill(equity, residual, signed_grid_value(position, exit_price - last_ref, contract_size, value_step), fee, ordered_risk)
                fee_arr[t] += fee
                fills.append(captured_fill(t, seq, idx[t], exit_side, qty, exit_price, fee, reason))
                seq += 1
                flags_arr[t] |= int(IntrabarEventFlag.EXIT_FILLED)
                if reason is IntrabarFillReason.STOP_LOSS:
                    flags_arr[t] |= int(IntrabarEventFlag.STOP_FILLED)
                    if session_enabled:
                        protective_exit_on_previous_bar = True
                else:
                    flags_arr[t] |= int(IntrabarEventFlag.TP_FILLED)
                    if session_enabled:
                        protective_exit_on_previous_bar = True
                position = 0.0
                avg_entry = 0.0
                active_stop = np.nan
                active_tp = np.nan

        if not ordered_risk and position != 0.0:
            if _maintenance_breached_at_worst(
                equity,
                position,
                last_ref,
                high=float(highs[t]),
                low=float(lows[t]),
                contract_size=contract_size,
                maintenance_ratio=account.maintenance_ratio,
            ):
                side = -1 if position > 0.0 else 1
                worst = float(lows[t]) if position > 0.0 else float(highs[t])
                price = _market_price(worst, side, slippage_rate, tick_size=tick_size)
                fee = signed_grid_value(abs(position), price, contract_size, value_step) * fee_rate
                equity, residual = post_fill(equity, residual, signed_grid_value(position, price - last_ref, contract_size, value_step), fee, ordered_risk)
                fee_arr[t] += fee
                fills.append(captured_fill(t, seq, idx[t], side, abs(position), price, fee, IntrabarFillReason.LIQUIDATION))
                flags_arr[t] |= int(IntrabarEventFlag.EXIT_FILLED | IntrabarEventFlag.LIQUIDATION)
                liquidated = True
                liquidation_bar = t
                account_adjustments[t] = -equity
                equity = 0.0
                position = 0.0
                avg_entry = 0.0
                active_stop = np.nan
                active_tp = np.nan
            else:
                equity, residual = post_fill(equity, residual, signed_grid_value(position, close_ref - last_ref, contract_size, value_step), 0.0, ordered_risk)
                active_stop = _update_trailing(intent, t, position, close_ref, active_stop, tick_size=tick_size)

        if liquidated:
            equity_arr[t] = 0.0
            pos_arr[t] = 0.0
            avg_arr[t] = 0.0
            stop_arr[t] = 0.0
            tp_arr[t] = 0.0
            continue

        if not ordered_risk and not funding_at_open and position != 0.0 and funding_mask[t]:
            funding_cost = signed_grid_value(position, close_ref, contract_size, value_step) * funding_rates[t]
            equity, residual = post_fill(equity, residual, 0.0, funding_cost, ordered_risk)
            funding_arr[t] = funding_cost
            funding_cursor[t] = len(fills)
            flags_arr[t] |= int(IntrabarEventFlag.FUNDING)

        equity_arr[t] = equity
        pos_arr[t] = position
        avg_arr[t] = avg_entry
        stop_arr[t] = 0.0 if not np.isfinite(active_stop) else active_stop
        tp_arr[t] = 0.0 if not np.isfinite(active_tp) else active_tp

    if contract.close_on_last_bar and position != 0.0:
        t = n - 1
        side = -1 if position > 0.0 else 1
        price = _market_price(float(closes[t]), side, slippage_rate, tick_size=tick_size)
        fee = signed_grid_value(abs(position), price, contract_size, value_step) * fee_rate
        equity, residual = post_fill(equity, residual, signed_grid_value(position, price - float(closes[t]), contract_size, value_step), fee, ordered_risk)
        fee_arr[t] += fee
        fills.append(captured_fill(t, 99, idx[t], side, abs(position), price, fee, IntrabarFillReason.FINAL_CLOSE))
        position = 0.0
        equity_arr[t] = equity
        pos_arr[t] = 0.0
        avg_arr[t] = 0.0
        stop_arr[t] = 0.0
        tp_arr[t] = 0.0

    return IntrabarReferenceResult(
        equity=pd.Series(equity_arr, index=idx, name="equity"),
        position=pd.Series(pos_arr, index=idx, name=f"Position_{tape.symbols[0]}"),
        average_entry=pd.Series(avg_arr, index=idx, name="average_entry"),
        active_stop=pd.Series(stop_arr, index=idx, name="active_stop"),
        active_take_profit=pd.Series(tp_arr, index=idx, name="active_take_profit"),
        fees=pd.Series(fee_arr, index=idx, name="fees"),
        funding=pd.Series(funding_arr, index=idx, name="funding"),
        event_flags=pd.Series(flags_arr, index=idx, name="event_flags"),
        fills=tuple(fills),
        ambiguity_count=int(ambiguity_count),
        rejected_count=int(rejected_count),
        liquidated=bool(liquidated),
        liquidation_bar=int(liquidation_bar),
        metadata={
            **requested_quantity_metadata(contract),
            "committed_bar_facts_v1": dict(fills=tuple(outcome_fills),
                funding_before_fill_count=tuple(map(int, funding_cursor)),
                account_adjustments=tuple(map(float, account_adjustments))),
            "engine": "intrabar_reference_v1",
            "engine_id": "intrabar_reference_v1",
            "execution_contract": contract.to_metadata(),
            "data_signature": tape.signature,
            "fill_count": len(fills),
            "ambiguity_count": int(ambiguity_count),
            "rejected_count": int(rejected_count),
            "liquidated": bool(liquidated),
            "liquidation_bar": int(liquidation_bar),
            "oracle": True,
            "funding_timing_certified": True,
            "funding_event_alignment": "exact_bar_timestamp",
            "bar_timestamp_semantics": timestamp_semantics,
            "funding_event_price_reference": "open" if funding_at_open else "close",
            "sizing_mode": sizing_code.value,
            "quantity_constraints": {
                "qty_step": float(qty_step),
                "min_qty": float(min_qty),
                "min_notional": float(min_notional),
                "tick_size": float(tick_size),
            },
            **(
                {
                    "session_execution_enabled": True,
                    "session_policy": session_policy.to_metadata(),
                    "session_tape_signature": session_tape.signature,
                    "session_reset_count": int(session_reset_count),
                    "session_forced_exit_count": int(session_forced_exit_count),
                    "entry_window_blocked_count": int(entry_window_blocked_count),
                    "long_quota_blocked_count": int(long_quota_blocked_count),
                    "short_quota_blocked_count": int(short_quota_blocked_count),
                    "flat_only_blocked_count": int(flat_only_blocked_count),
                    "stale_session_signal_count": int(stale_session_signal_count),
                    "reentry_suppressed_count": int(reentry_suppressed_count),
                }
                if session_enabled
                else {"session_execution_enabled": False}
            ),
        },
    )


def _fill(bar, seq, ts, side, qty, price, fee, reason) -> IntrabarFill:
    return IntrabarFill(
        bar_index=int(bar),
        sequence=int(seq),
        timestamp=pd.Timestamp(ts),
        side=int(side),
        qty=float(qty),
        price=float(price),
        fee=float(fee),
        reason=reason,
    )


def _has_initial_margin(equity: float, qty: float, price: float, contract_size: float, leverage: float, margin_buffer: float,
                        step: float = 0.) -> bool:
    required = (grid_notional(abs(qty), step, price, contract_size) if step > 0.
                else abs(qty) * price * contract_size) / leverage
    return bool(equity >= required * (1.0 + margin_buffer))


def _maintenance(position, price, multiplier, rate, step):
    notional = (grid_notional(abs(position), step, price, multiplier) if step > 0.
                else abs(position) * price * multiplier)
    return notional * rate


def _maintenance_breached(equity, position, price, contract_size, maintenance_ratio, step=0.):
    maintenance = _maintenance(position, price, contract_size, maintenance_ratio, step)
    return bool(maintenance > 0.0 and equity <= maintenance)


def _maintenance_breached_at_worst(
    equity: float,
    position: float,
    reference_price: float,
    *,
    high: float,
    low: float,
    contract_size: float,
    maintenance_ratio: float,
) -> bool:
    worst = low if position > 0.0 else high
    worst_equity = equity + position * (worst - reference_price) * contract_size
    maintenance = abs(position) * worst * contract_size * maintenance_ratio
    return bool(maintenance > 0.0 and worst_equity <= maintenance)


def _initial_bracket(intent: IntrabarIntentTape, signal_bar: int, side: int, fill_price: float, *, tick_size: float = 0.0) -> tuple[float, float]:
    stop = np.nan
    tp = np.nan
    if intent.stop_value is not None and np.isfinite(intent.stop_value[signal_bar]) and intent.stop_value[signal_bar] > 0.0:
        stop = _level_price(fill_price, side, float(intent.stop_value[signal_bar]), intent.level_mode, is_stop=True, tick_size=tick_size)
    if (
        intent.take_profit_value is not None
        and np.isfinite(intent.take_profit_value[signal_bar])
        and intent.take_profit_value[signal_bar] > 0.0
    ):
        tp = _level_price(fill_price, side, float(intent.take_profit_value[signal_bar]), intent.level_mode, is_stop=False, tick_size=tick_size)
    if intent.trailing_value is not None and np.isfinite(intent.trailing_value[signal_bar]) and intent.trailing_value[signal_bar] > 0.0:
        trailing_stop = _level_price(fill_price, side, float(intent.trailing_value[signal_bar]), intent.level_mode, is_stop=True, tick_size=tick_size)
        stop = trailing_stop if not np.isfinite(stop) else (max(stop, trailing_stop) if side > 0 else min(stop, trailing_stop))
    return stop, tp


def _level_price(price: float, side: int, value: float, mode: IntrabarLevelMode, *, is_stop: bool, tick_size: float = 0.0) -> float:
    direction = -1.0 if (side > 0 and is_stop) or (side < 0 and not is_stop) else 1.0
    if mode is IntrabarLevelMode.ABSOLUTE_PRICE:
        return _quantize_price(float(value), -side, tick_size)
    if mode is IntrabarLevelMode.PRICE_DISTANCE:
        return _quantize_price(offset_price(price, direction * value, False), -side, tick_size)
    if mode is IntrabarLevelMode.PERCENT_DISTANCE:
        return _quantize_price(offset_price(price, direction * value, True), -side, tick_size)
    raise NotImplementedError(f"unsupported level mode={mode!r}")


def _resolve_intrabar_exit(
    *,
    side: int,
    open_price: float,
    high: float,
    low: float,
    stop_price: float,
    tp_price: float,
    same_bar_policy: IntrabarSameBarPolicy,
    take_profit_gap_policy: TakeProfitGapPolicy,
    slippage_rate: float,
    tick_size: float = 0.0,
):
    has_stop = np.isfinite(stop_price) and stop_price > 0.0
    has_tp = np.isfinite(tp_price) and tp_price > 0.0
    if side > 0:
        stop_hit = has_stop and _snap_protective_touch(low, stop_price, tick_size) <= stop_price
        tp_hit = has_tp and _snap_protective_touch(high, tp_price, tick_size) >= tp_price
        stop_gap = has_stop and _snap_protective_touch(open_price, stop_price, tick_size) <= stop_price
        tp_gap = has_tp and _snap_protective_touch(open_price, tp_price, tick_size) >= tp_price
        exit_side = -1
    else:
        stop_hit = has_stop and _snap_protective_touch(high, stop_price, tick_size) >= stop_price
        tp_hit = has_tp and _snap_protective_touch(low, tp_price, tick_size) <= tp_price
        stop_gap = has_stop and _snap_protective_touch(open_price, stop_price, tick_size) >= stop_price
        tp_gap = has_tp and _snap_protective_touch(open_price, tp_price, tick_size) <= tp_price
        exit_side = 1
    if not stop_hit and not tp_hit:
        return None
    ambiguous = bool(stop_hit and tp_hit)
    if ambiguous and same_bar_policy is IntrabarSameBarPolicy.REJECT_AMBIGUOUS:
        raise ValueError("same bar stop/take-profit ambiguity requires lower timeframe or explicit policy")
    stop_first = same_bar_policy in {
        IntrabarSameBarPolicy.CONSERVATIVE,
        IntrabarSameBarPolicy.STOP_FIRST,
        IntrabarSameBarPolicy.OLHC_PATH if side > 0 else IntrabarSameBarPolicy.OHLC_PATH,
    }
    # Named paths visit O before H/L; keep explicit loss/TP-first policies intact.
    if same_bar_policy in {IntrabarSameBarPolicy.OHLC_PATH, IntrabarSameBarPolicy.OLHC_PATH} and stop_gap != tp_gap:
        stop_first = stop_gap
    if stop_hit and (not tp_hit or stop_first):
        price = open_price if stop_gap else stop_price
        price = _market_price(float(price), exit_side, slippage_rate, tick_size=tick_size)
        return exit_side, price, IntrabarFillReason.STOP_LOSS, ambiguous
    if tp_hit:
        if tp_gap and take_profit_gap_policy is TakeProfitGapPolicy.OPEN_PRICE_IMPROVEMENT:
            price = open_price
        else:
            price = tp_price
        return exit_side, _legacy_tp_price(float(price), exit_side, tick_size), IntrabarFillReason.TAKE_PROFIT, ambiguous
    return None


def _update_trailing(intent: IntrabarIntentTape, signal_bar: int, position: float, close_price: float, current_stop: float, *, tick_size: float = 0.0) -> float:
    if intent.trailing_value is None:
        return current_stop
    value = float(intent.trailing_value[signal_bar])
    if not np.isfinite(value) or value <= 0.0:
        return current_stop
    side = 1 if position > 0.0 else -1
    candidate = _level_price(close_price, side, value, intent.level_mode, is_stop=True, tick_size=tick_size)
    if not np.isfinite(current_stop):
        return candidate
    return max(current_stop, candidate) if side > 0 else min(current_stop, candidate)


def _pending_exit(intent: IntrabarIntentTape, signal_bar: int, position: float) -> bool:
    if position > 0.0 and intent.exit_long is not None:
        return bool(intent.exit_long[signal_bar])
    if position < 0.0 and intent.exit_short is not None:
        return bool(intent.exit_short[signal_bar])
    if intent.technical_exit is not None:
        return bool(intent.technical_exit[signal_bar])
    return False


def _compile_entry_quantity(
    *,
    size_weight: float,
    fill_price: float,
    equity: float,
    contract_size: float,
    sizing_mode: IntrabarSizingMode,
    fixed_notional: float,
    equity_fraction: float,
    risk_fraction: float,
    stop_value: Optional[float],
    level_mode: IntrabarLevelMode,
    side: int,
    tick_size: float = 0.0,
) -> float:
    weight = abs(float(size_weight))
    if sizing_mode is IntrabarSizingMode.UNITS:
        return weight
    if sizing_mode is IntrabarSizingMode.FIXED_NOTIONAL:
        notional = float(fixed_notional) * weight
        return notional / (fill_price * contract_size) if fill_price > 0.0 and contract_size > 0.0 else 0.0
    if sizing_mode is IntrabarSizingMode.PCT_EQUITY:
        notional = float(equity) * float(equity_fraction) * weight
        return notional / (fill_price * contract_size) if fill_price > 0.0 and contract_size > 0.0 else 0.0
    if sizing_mode is IntrabarSizingMode.RISK_PER_TRADE:
        if stop_value is None or not np.isfinite(stop_value) or stop_value <= 0.0:
            return 0.0
        stop_price = _level_price(fill_price, side, float(stop_value), level_mode, is_stop=True, tick_size=tick_size)
        stop_distance = abs(fill_price - stop_price)
        risk_budget = float(equity) * float(risk_fraction) * weight
        return risk_budget / (stop_distance * contract_size) if stop_distance > 0.0 and contract_size > 0.0 else 0.0
    raise NotImplementedError(f"unsupported intrabar sizing_mode={sizing_mode!r}")


def _validate_intrabar_contract_supported(contract: ExecutionContract) -> None:
    from .execution_contract import (
        AmbiguityPolicy,
        FillPhase,
        FundingPhase,
        LiquidationPriority,
        MarketFillPolicy,
        SignalPhase,
        StopGapPolicy,
        TrailingUpdatePhase,
    )

    if contract.signal_phase is not SignalPhase.BAR_CLOSE:
        raise NotImplementedError("intrabar_bracket_v1 supports signal_phase=bar_close only")
    if contract.entry_fill_phase is not FillPhase.NEXT_OPEN:
        raise NotImplementedError("intrabar_bracket_v1 supports entry_fill_phase=next_open only")
    if contract.market_fill_policy is not MarketFillPolicy.NEXT_OPEN:
        raise NotImplementedError("intrabar_bracket_v1 supports market_fill_policy=next_open only")
    if contract.stop_gap_policy is not StopGapPolicy.OPEN_WORSE_THAN_TRIGGER:
        raise NotImplementedError("intrabar_bracket_v1 supports stop_gap_policy=open_worse_than_trigger only")
    if contract.trailing_update_phase is not TrailingUpdatePhase.NEXT_BAR:
        raise NotImplementedError("intrabar_bracket_v1 supports trailing_update_phase=next_bar only")
    if contract.funding_phase is not FundingPhase.POSITION_AT_EVENT:
        raise NotImplementedError("intrabar_bracket_v1 supports funding_phase=position_at_event only")
    if contract.liquidation_priority is not LiquidationPriority.LIQUIDATION_FIRST_AT_GAP:
        raise NotImplementedError("intrabar_bracket_v1 supports liquidation_priority=liquidation_first_at_gap only")
    if contract.ambiguity_policy not in {AmbiguityPolicy.FLAG_AND_CONSERVATIVE, AmbiguityPolicy.REJECT}:
        raise NotImplementedError("intrabar_bracket_v1 supports ambiguity_policy flag_and_conservative or reject only")
