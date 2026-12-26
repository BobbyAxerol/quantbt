"""
quantbt.backends.native_event
-----------------------------
Native event-driven backend using a Numba matching kernel.
"""

from __future__ import annotations

from dataclasses import InitVar, asdict, dataclass, field, replace
import hashlib
import math
import os
from pathlib import Path
from time import perf_counter_ns
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

import numpy as np
import pandas as pd

from ..core.quantity_lattice import below_grid_minimum, signed_grid_value
from ..core.event import (
    FILL_REASON_LIMIT_OPEN_IMPROVEMENT,
    FILL_REASON_LIMIT_TRIGGER,
    FILL_REASON_NEXT_BAR_CLOSE,
    FILL_REASON_NEXT_OPEN,
    FILL_REASON_NONE,
    FILL_REASON_STOP_LIMIT_AFTER_OPEN_TRIGGER,
    FILL_REASON_STOP_LIMIT_LEGACY,
    FILL_REASON_STOP_LIMIT_OPEN_IMPROVEMENT,
    FILL_REASON_STOP_OPEN_WORSE,
    FILL_REASON_STOP_TRIGGER,
    FILL_REASON_STOP_TRIGGER_LEGACY,
    FILL_REASON_TRIGGERED_AWAIT_NEXT_BAR,
    FILL_REASON_TRIGGERED_LIMIT_NOT_TOUCHED,
    LIQ_AFTER_FUNDING,
    LIQ_AFTER_ORDER,
    LIQ_INTRABAR,
    LIQ_NONE,
    ORDER_EVENT_ACTIVATE,
    ORDER_EVENT_AMEND,
    ORDER_EVENT_CANCEL,
    ORDER_EVENT_EXPIRE,
    ORDER_EVENT_FILL,
    ORDER_EVENT_PLACE,
    ORDER_EVENT_REJECT,
    ORDER_EVENT_REPLACE,
    ORDER_STATUS_CANCELED,
    ORDER_STATUS_FILLED,
    ORDER_STATUS_PENDING,
    ORDER_STATUS_REJECTED,
    ORDER_TYPE_LIMIT,
    ORDER_TYPE_MARKET,
    ORDER_TYPE_STOP_LIMIT,
    ORDER_TYPE_STOP_MARKET,
    REJECT_EXPIRED_REPLACEMENT,
    REJECT_FOK_INSUFFICIENT_QUANTITY,
    REJECT_INSUFFICIENT_MARGIN,
    REJECT_INVALID_AMEND,
    REJECT_NONE,
    REJECT_PARENT_OUTCOME_NOT_ELIGIBLE,
    REJECT_MIN_NOTIONAL_AT_FILL,
    REJECT_REDUCE_ONLY_NO_POSITION,
    REJECT_UNKNOWN_ORDER,
    REJECT_UNSUPPORTED_ACTION,
    TIF_FOK,
    TIF_GTC,
    TIF_GTD,
    TIF_IOC,
    _engine_event_v1,
    _engine_event_v2,
    _event_margin_allows_fill,
)
from ..core.event_contracts import (
    BarView,
    CommandOutcome,
    EngineDiagnosticsV1,
    EventClockContract,
    LifecycleEventKind,
    LifecycleOrderStatus,
    WorkingOrderView,
    EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE,
    require_active_event_clock_contract,
    decide_bar_fill,
)
from ..core.constraints import QuantityConstraints, build_quantity_constraints, quantize_signed_quantity
from .linear_package_preflight import _ATOMIC_ADMISSION, apply_package_margin_policy
from ..core.quantity_request import quantize_requested_quantity_v2,REQUESTED_QUANTITY_RULE_V2,deferred_target_quantity
from .native_event_parent_outcomes import ParentOutcomeFacts, ParentOutcomeStore
from .native_event_chronological import (
    ChronologicalOHLCV1, apply_ingress_command, check_risk, chronological_margins, margin_allows_fill, point_fill,
    process_bar as process_chronological_bar, replacement_expired_at_ingress,
    replacement_is_due, replacement_reject_reason,
)
from ..core.event_chronology_contract import (
    CHRONOLOGICAL_CONTRACT_IDS,
    EVENT_LIFECYCLE_V4_CHRONOLOGICAL,
    FOK_REPLACE_CAPABILITY,
    requires_fok_replace_capability,
)
from ..core.close_ingress import CloseIngressOHLCV1
from .native_reactive_window import ReactiveWindowV1, retain_partial_owner
from ..core.native_event_promotion import NativeBackendPolicy
from ..core.arbitrage import (
    ArbitrageSpec,
    ArbitragePlan,
    BasisArbitrageSpec,
    CalendarSpreadSpec,
    CrossExchangeArbSpec,
    FundingArbitrageSpec,
    IndexBasketArbSpec,
    LinearPackageArbSpec,
    OptionsVolArbSpec,
    SizingPolicyKind,
    SpotPerpCashCarrySpec,
    StatArbPairSpec,
    TriangularArbSpec,
    build_arbitrage_order_plan,
)
from ..core.basket import build_frozen_basket_orders, require_best_effort_basket_execution
from ..core.order_compiler import (
    CompiledOrderArrays,
    CompiledOrderCommandArrays,
    bind_compiled_command_tape,
    compile_order_commands,
    require_compiled_tape_source,
    compile_order_intents,
)
from ..core.orders import Fill, OrderAction, OrderActivationPolicy, OrderCommand, OrderIntent
from ..core.bankruptcy import disclose_funding_floor
from ..core.capital_returns import retain_capital_prefix_on_deficit
from ..core.preprocessor import (
    PreparedMarketArrays,
    align_portfolio_prices,
    align_series,
    build_tradable_matrix,
    native_market_core_key,
    prepare_funding,
    require_matching_prepared_market,
    require_matching_prepared_overlay,
    validate_datetime,
)
from ..core.portfolio_validation import validate_gross_cross_account
from ..core.account_metadata import capacity_metadata
from ..core.results import (
    BacktestResultV2,
    NativeAccountingArrays,
    NativeEventScalarScoreResult,
    NativeEventScoreResult,
)
from ..core.native_result_v2 import NativeResultV2Adapter
from ..core.runtime_governance import (
    RuntimeBudgetError,
    RuntimeBudgetV1,
    RuntimeCanceledError,
    RuntimeCancellationV1,
    RuntimeTelemetryV1,
)
from ..core.reactive import (
    NativeActiveOrderSnapshot,
    NativeEventStrategyError,
    NativeFillEvent,
    NativeOrderEvent,
    NativeStrategyContext,
)
from ..core.schema import (
    AccountConfig,
    BasketLegSpec,
    BasketSpec,
    ExecutionConfig,
    LiquiditySide,
    OrderSide,
    OrderType,
    TimeInForce,
    InstrumentSpec,
)
from ..errors import AuditMismatchError, EngineErrorContext, ExecutionInvariantError
from ..strategies import CommandBatchView, PreparedStrategyAdapter, resolve_strategy_requirements
from ..preparation.cache import CachePolicy, PreparedObjectCache
from ..planning import (
    BacktestRequest,
    RunProfile,
    StrategyMode,
    WorkloadClass,
    resolve_execution_plan,
)
from ._native_event_rust import (
    NativeEventBackendSelection,
    NativeEventRustBackendError,
    RustFullAuditResult,
    RustReactiveCandidateBatchCoRuntime,
    RustFullRunner,
    RustReactiveNumericCoRuntime,
    RustReactiveSessionAdapter,
    _build_rust_command_intent_report,
    resolve_native_event_backend,
)
from .native_event_fill_order import fill_order_from_events


def _event_type_name(event_type: int) -> str:
    return {
        0: "place",
        1: "cancel",
        2: "replace",
        3: "amend",
        4: "fill",
        5: "expire",
        6: "activate",
        7: "reject",
    }.get(int(event_type), "unknown")


_LEGACY_EVENT_TO_LIFECYCLE_KIND = {
    ORDER_EVENT_PLACE: LifecycleEventKind.PLACE,
    ORDER_EVENT_ACTIVATE: LifecycleEventKind.ACTIVATE,
    ORDER_EVENT_AMEND: LifecycleEventKind.AMEND,
    ORDER_EVENT_REPLACE: LifecycleEventKind.REPLACE,
    ORDER_EVENT_CANCEL: LifecycleEventKind.CANCEL,
    ORDER_EVENT_EXPIRE: LifecycleEventKind.EXPIRE,
    ORDER_EVENT_FILL: LifecycleEventKind.FILL,
    ORDER_EVENT_REJECT: LifecycleEventKind.REJECT,
}

_CHRONOLOGY_RUST_CAPABILITIES = (
    "native_event_chronological_step_v1",
    "native_event_chronological_order_views_v1",
    "native_event_chronological_order_journal_v1",
)


def _event_engine_name(clock: EventClockContract, suffix: str) -> str:
    version = f"v{clock.contract_version}"
    return f"event_{version}_{suffix}"


@dataclass(frozen=True)
class NativeEventConfig:
    account: AccountConfig
    execution: ExecutionConfig = field(default_factory=ExecutionConfig)
    fee_rate: Union[float, Dict[str, float]] = 0.0
    use_funding: bool = True
    report_level: str = "audit"
    audit_sink: str = "memory"
    audit_sink_path: Optional[str] = None
    reactive_kernel_mode: str = "replay_certified"
    reactive_runtime: str = "legacy_python_loop"
    reactive_gil_policy: str = "held_for_session"
    native_backend: Optional[str] = None
    backend_policy: Optional[str] = None
    audit_mode: Optional[str] = None
    oracle_sample_rate: float = 0.0
    oracle_sample_seed: int = 0
    execution_contract: Union[str, EventClockContract, ChronologicalOHLCV1] = EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE
    native_static_abi: str = "0.5"
    native_order_ambiguity_capture_limit: int | None = None
    diagnostics: bool = False
    prepared_cache_max_bytes: int = 256 * 1024 * 1024
    prepared_cache_max_entries: int = 8
    runtime_budget: RuntimeBudgetV1 = field(default_factory=RuntimeBudgetV1)
    shadow_evidence_dir: Optional[str] = None
    _require_explicit_linked_oco: bool = field(default=False, repr=False)

    # Package targets use observed closes, never the unordered wick matcher.
    # Constructor-only context must not enter serialized config or cache keys.
    _close_package: InitVar[Optional[LinearPackageArbSpec]] = None

    def __post_init__(self, _close_package=None) -> None:
        clock = require_active_event_clock_contract(self.execution_contract)
        from ..core.order_ambiguity import validate_native_order_ambiguity_limit
        validate_native_order_ambiguity_limit(self.native_order_ambiguity_capture_limit)
        from ..core.liquidation_closeout import require_closeout_support
        require_closeout_support(self.account.liquidation_execution,
            chronology=self.execution_contract, native_backend=self.native_backend)
        validate_gross_cross_account(self.account, allow_liquidation_execution=True)
        defaults = ExecutionConfig()
        for name in ("fill_price_policy", "same_bar_policy", "allow_partial_fill", "reject_on_insufficient_margin"):
            if getattr(self.execution, name) != getattr(defaults, name):
                raise NotImplementedError(f"event generic execution.{name} is unsupported; use the named event execution contract")
        if self.execution.slippage_rate >= 1.0:
            raise ValueError("event slippage must produce positive execution prices")
        if not isinstance(self.runtime_budget, RuntimeBudgetV1):
            raise TypeError("runtime_budget must be RuntimeBudgetV1")
        if isinstance(self.fee_rate, dict):
            if any(not np.isfinite(float(rate)) or float(rate) < 0.0 for rate in self.fee_rate.values()):
                raise ValueError("fee_rate must be >= 0")
        elif not np.isfinite(float(self.fee_rate)) or float(self.fee_rate) < 0.0:
            raise ValueError("fee_rate must be >= 0")
        object.__setattr__(self, "report_level", _normalize_native_event_report_level(self.report_level))
        object.__setattr__(self, "audit_sink", _normalize_native_event_audit_sink(self.audit_sink))
        object.__setattr__(self, "reactive_kernel_mode", _normalize_reactive_kernel_mode(self.reactive_kernel_mode))
        object.__setattr__(self, "reactive_runtime", _normalize_reactive_runtime(self.reactive_runtime))
        object.__setattr__(self, "reactive_gil_policy", _normalize_reactive_gil_policy(self.reactive_gil_policy))
        object.__setattr__(self, "audit_mode", _normalize_reactive_audit_mode(self.audit_mode))
        if not 0.0 <= float(self.oracle_sample_rate) <= 1.0:
            raise ValueError("oracle_sample_rate must be between 0 and 1")
        object.__setattr__(self, "oracle_sample_rate", float(self.oracle_sample_rate))
        object.__setattr__(self, "oracle_sample_seed", int(self.oracle_sample_seed))
        if isinstance(self.execution_contract,CloseIngressOHLCV1):
            requested=str(self.native_backend or os.environ.get('QUANTBT_NATIVE_BACKEND','auto')).lower().strip()
            if requested=='rust':
                from ..core.order_group_policy import require_chronological_owner
                require_chronological_owner(self.execution_contract,requested,self.reactive_runtime)
            elif requested!='python':
                raise NotImplementedError('close-ingress native transport is not yet qualified; explicit Python is required')
        if clock.contract_id in CHRONOLOGICAL_CONTRACT_IDS:
            if not isinstance(self.execution_contract, ChronologicalOHLCV1):
                raise ValueError("V4 requires a ChronologicalOHLCV1 request with explicit path and opening clocks")
            requested = str(self.native_backend or os.environ.get("QUANTBT_NATIVE_BACKEND", "auto")).lower().strip()
            if self.execution_contract.fill_capacity is not None and requested=='rust':
                from ..core.order_group_policy import require_chronological_owner
                require_chronological_owner(self.execution_contract,requested,self.reactive_runtime)
            elif self.execution_contract.fill_capacity is not None and requested!='python':
                raise NotImplementedError('predeclared candle capacity currently requires explicit Python V4; native transport is not qualified')
            if requested == "replay_certified" or self.reactive_runtime != "legacy_python_loop":
                raise NotImplementedError("chronological V4 does not support replay or numeric co-runtime execution")
        else:
            object.__setattr__(self, "execution_contract", clock)
        object.__setattr__(self, "native_static_abi", _normalize_native_static_abi(self.native_static_abi))
        if self.native_backend is not None:
            selected = str(self.native_backend).lower().strip()
            if selected not in {"python", "rust", "auto", "replay_certified"}:
                raise ValueError(
                    "native_backend must be one of: auto, python, replay_certified, rust"
                )
            object.__setattr__(self, "native_backend", selected)
        if self.backend_policy is not None:
            try:
                selected_policy = NativeBackendPolicy(str(self.backend_policy).lower().strip()).value
            except ValueError as exc:
                valid = ", ".join(item.value for item in NativeBackendPolicy)
                raise ValueError(f"backend_policy must be one of: {valid}") from exc
            object.__setattr__(self, "backend_policy", selected_policy)
        if self.prepared_cache_max_bytes < 0 or self.prepared_cache_max_entries < 0:
            raise ValueError("prepared cache budgets must be >= 0")
        from ..core.ohlcv_sequence_notice import warn_legacy_sequence
        if not isinstance(_close_package, LinearPackageArbSpec):
            warn_legacy_sequence(clock.contract_id)

    @property
    def chronology(self) -> Optional[ChronologicalOHLCV1]:
        return self.execution_contract if isinstance(self.execution_contract, ChronologicalOHLCV1) else None


@dataclass(frozen=True, slots=True)
class _PreparedReactiveMarketBindingV1:
    """Opaque owner proof for one immutable prepared reactive market tape."""

    owner_token: object
    idx: pd.DatetimeIndex
    symbols: tuple[str, ...]
    market_arrays: PreparedMarketArrays
    opens_arr: np.ndarray
    volumes_arr: np.ndarray
    cache_key: tuple[str, ...]


@dataclass(frozen=True)
class NativeEventArtifactPlan:
    keep_equity_path: bool
    keep_position_path: bool
    keep_fee_path: bool
    keep_funding_path: bool
    keep_margin_path: bool
    keep_fill_ledger: bool
    keep_command_terminal_state: bool
    keep_event_ledger: bool
    keep_command_tape: bool
    materialize_pandas: bool
    materialize_python_objects: bool
    materialize_active_orders: bool


@dataclass(frozen=True, slots=True)
class NativeEventScoreRequirements:
    """Internal retention contract for direct prepared-score execution.

    The public ``PreparedNativeEventStrategyRunner.score`` compatibility
    contract exposes accounting arrays.  Prepared optimization uses
    ``scalar_score_contract()`` instead, which relies on online metrics and
    keeps only live reactive state. Context flags are separate from ledger
    retention: a strategy may consume current-bar fills without retaining the
    complete fill history.
    """

    need_equity_path: bool = False
    need_position_path: bool = False
    need_fee_path: bool = False
    need_funding_path: bool = False
    need_margin_path: bool = False
    need_turnover_path: bool = False
    need_rejection_path: bool = False
    need_cancellation_path: bool = False
    need_trade_stats: bool = True
    need_fill_ledger: bool = False
    need_event_ledger: bool = False
    need_terminal_orders: bool = False
    need_context_fills: bool = True
    need_context_events: bool = True
    need_context_active_orders: bool = True
    need_context_positions: bool = True
    need_context_margin: bool = True
    need_command_tape: bool = False

    @classmethod
    def public_score_contract(cls) -> "NativeEventScoreRequirements":
        """Return the compatible array set required by ``NativeEventScoreResult``."""
        return cls(
            need_equity_path=True,
            need_position_path=True,
            need_fee_path=True,
            need_funding_path=True,
            need_margin_path=True,
            need_trade_stats=False,
        )

    @classmethod
    def public_reactive_contract(
        cls,
        plan: "NativeEventArtifactPlan",
    ) -> "NativeEventScoreRequirements":
        """Return public reactive retention without forcing callback projections.

        Public ``run_strategy`` results always expose the accounting arrays and
        diagnostics promised by their report level.  Callback projections are
        deliberately left to :meth:`from_strategy`: a numeric strategy which
        declares ``active_orders='none'`` must not pay to materialize an
        active-order snapshot on every bar merely because its final result is
        public.
        """
        return cls(
            need_equity_path=bool(plan.keep_equity_path),
            need_position_path=bool(plan.keep_position_path),
            need_fee_path=bool(plan.keep_fee_path),
            need_funding_path=bool(plan.keep_funding_path),
            need_margin_path=bool(plan.keep_margin_path),
            need_turnover_path=True,
            need_rejection_path=True,
            need_cancellation_path=True,
            need_trade_stats=False,
            need_fill_ledger=bool(plan.keep_fill_ledger),
            need_event_ledger=bool(plan.keep_event_ledger),
            need_terminal_orders=bool(plan.keep_command_terminal_state),
            need_command_tape=bool(plan.keep_command_tape),
        )

    @classmethod
    def scalar_score_contract(cls) -> "NativeEventScoreRequirements":
        """Return the low-retention contract used by prepared optimization."""
        return cls(
            need_equity_path=False,
            need_position_path=False,
            need_fee_path=False,
            need_funding_path=False,
            need_margin_path=False,
            need_turnover_path=False,
            need_rejection_path=False,
            need_cancellation_path=False,
            need_trade_stats=True,
            need_fill_ledger=False,
            need_event_ledger=False,
            need_terminal_orders=False,
            need_context_fills=True,
            need_context_events=True,
            need_context_active_orders=True,
            need_context_positions=True,
            need_context_margin=True,
            need_command_tape=False,
        )

    @classmethod
    def from_strategy(
        cls,
        strategy,
        *,
        base: Optional["NativeEventScoreRequirements"] = None,
    ) -> "NativeEventScoreRequirements":
        """Apply an optional strategy context declaration to a base contract."""
        requirements = base or cls.scalar_score_contract()
        declaration = resolve_strategy_requirements(strategy)
        return replace(
            requirements,
            need_context_fills=declaration.fills != "none",
            need_context_events=declaration.events != "none",
            need_context_active_orders=declaration.active_orders != "none",
            need_context_positions=bool(declaration.positions),
            need_context_margin=bool(
                {"initial_margin", "maintenance_margin", "available_equity"}
                & set(declaration.account)
            ),
        )


@dataclass(frozen=True)
class CompactFillLedger:
    bar: np.ndarray
    command_index: np.ndarray
    original_index: np.ndarray
    order_id_code: np.ndarray
    symbol_code: np.ndarray
    side: np.ndarray
    qty: np.ndarray
    price: np.ndarray
    fee: np.ndarray
    id_values: tuple[str, ...]
    symbols: tuple[str, ...]

    @property
    def fill_count(self) -> int:
        return int(len(self.bar))


@dataclass(frozen=True)
class CompactCommandLedger:
    original_index: np.ndarray
    command_bar: np.ndarray
    action: np.ndarray
    symbol_code: np.ndarray
    side: np.ndarray
    order_type: np.ndarray
    order_id_code: np.ndarray
    target_order_id_code: np.ndarray
    parent_order_id_code: np.ndarray
    group_id_code: np.ndarray
    oco_group_id_code: np.ndarray
    status: np.ndarray
    reject_code: np.ndarray
    fill_bar: np.ndarray
    fill_qty: np.ndarray
    fill_price: np.ndarray
    fill_fee: np.ndarray
    active: np.ndarray
    waiting_parent: np.ndarray
    working_qty: np.ndarray
    working_price: np.ndarray
    working_trigger: np.ndarray
    id_values: tuple[str, ...]
    symbols: tuple[str, ...]


@dataclass(frozen=True)
class CompactOrderEventLedger:
    bar: np.ndarray
    command_index: np.ndarray
    event_type: np.ndarray
    status: np.ndarray
    related_command_index: np.ndarray

    @property
    def event_count(self) -> int:
        return int(len(self.bar))


def _normalize_native_event_report_level(report_level: str) -> str:
    level = str(report_level or "audit").lower().strip()
    aliases = {"full": "audit", "debug": "audit", "research": "standard", "optimizer": "score", "scoring": "score"}
    level = aliases.get(level, level)
    if level not in {"score", "minimal", "standard", "audit"}:
        raise ValueError("native_event report_level must be score, minimal, standard, audit, or full")
    return level


def _normalize_native_event_audit_sink(audit_sink: str) -> str:
    sink = str(audit_sink or "memory").lower().strip()
    if sink not in {"none", "memory", "jsonl", "parquet"}:
        raise ValueError("native_event audit_sink must be none, memory, jsonl, or parquet")
    return sink


def _normalize_native_static_abi(value: str) -> str:
    """Resolve the static Rust boundary without silently selecting legacy ABI."""

    raw = str(value or "0.5").lower().strip()
    aliases = {
        "0.5": "0.5",
        "typed": "0.5",
        "typed_v2": "0.5",
        "0.4": "0.4_compat",
        "0.4_compat": "0.4_compat",
        "legacy": "0.4_compat",
        "legacy_compat": "0.4_compat",
    }
    try:
        return aliases[raw]
    except KeyError as exc:
        raise ValueError("native_static_abi must be '0.5' or '0.4_compat'") from exc


def _normalize_reactive_kernel_mode(reactive_kernel_mode: str) -> str:
    mode = str(reactive_kernel_mode or "replay_certified").lower().strip()
    aliases = {"replay": "replay_certified", "certified": "replay_certified", "stateful": "single_pass"}
    mode = aliases.get(mode, mode)
    if mode not in {"replay_certified", "single_pass"}:
        raise ValueError("reactive_kernel_mode must be replay_certified or single_pass")
    return mode


def _normalize_reactive_runtime(value: Optional[str]) -> str:
    """Resolve control-flow ownership without changing existing defaults."""

    raw = str(value or "legacy_python_loop").lower().strip()
    normalized = {
        "legacy": "legacy_python_loop",
        "python": "legacy_python_loop",
        "compatibility": "legacy_python_loop",
        "numeric": "numeric_every_bar_v1",
        "numeric_r1": "numeric_every_bar_v1",
        "r1": "numeric_every_bar_v1",
        "sparse": "numeric_sparse_wake_v1",
        "sparse_wake": "numeric_sparse_wake_v1",
        "numeric_r2": "numeric_sparse_wake_v1",
        "r2": "numeric_sparse_wake_v1",
        "block": "numeric_block_intent_v1",
        "block_intent": "numeric_block_intent_v1",
        "numeric_r3": "numeric_block_intent_v1",
        "r3": "numeric_block_intent_v1",
    }.get(raw, raw)
    if normalized not in {
        "legacy_python_loop",
        "numeric_every_bar_v1",
        "numeric_sparse_wake_v1",
        "numeric_block_intent_v1",
    }:
        raise ValueError(
            "reactive_runtime must be legacy_python_loop, numeric_every_bar_v1, "
            "numeric_sparse_wake_v1, or numeric_block_intent_v1"
        )
    return normalized


def _normalize_reactive_gil_policy(value: Optional[str]) -> str:
    """Validate the explicit GIL policy used by the R1 co-runtime."""

    raw = str(value or "held_for_session").lower().strip()
    normalized = {"held": "held_for_session", "release": "release_between_callbacks"}.get(raw, raw)
    if normalized not in {"held_for_session", "release_between_callbacks"}:
        raise ValueError(
            "reactive_gil_policy must be held_for_session or release_between_callbacks"
        )
    return normalized


def _normalize_reactive_audit_mode(audit_mode: Optional[str]) -> Optional[str]:
    if audit_mode is None:
        return None
    mode = str(audit_mode).lower().strip()
    mode = {"trace": "native_trace", "verify": "verify_against_oracle", "sampled": "dual_run_sampled"}.get(
        mode, mode
    )
    if mode not in {"native_trace", "verify_against_oracle", "dual_run_sampled"}:
        raise ValueError(
            "audit_mode must be native_trace, verify_against_oracle, or dual_run_sampled"
        )
    return mode


def _native_event_artifact_plan(report_level: str) -> NativeEventArtifactPlan:
    level = _normalize_native_event_report_level(report_level)
    if level == "score":
        return NativeEventArtifactPlan(
            keep_equity_path=True,
            keep_position_path=True,
            keep_fee_path=True,
            keep_funding_path=True,
            keep_margin_path=True,
            keep_fill_ledger=False,
            keep_command_terminal_state=False,
            keep_event_ledger=False,
            keep_command_tape=False,
            materialize_pandas=False,
            materialize_python_objects=False,
            materialize_active_orders=False,
        )
    if level == "minimal":
        return NativeEventArtifactPlan(
            keep_equity_path=True,
            keep_position_path=True,
            keep_fee_path=True,
            keep_funding_path=True,
            keep_margin_path=True,
            keep_fill_ledger=True,
            keep_command_terminal_state=True,
            keep_event_ledger=False,
            keep_command_tape=False,
            materialize_pandas=True,
            materialize_python_objects=False,
            materialize_active_orders=False,
        )
    if level == "standard":
        return NativeEventArtifactPlan(
            keep_equity_path=True,
            keep_position_path=True,
            keep_fee_path=True,
            keep_funding_path=True,
            keep_margin_path=True,
            keep_fill_ledger=True,
            keep_command_terminal_state=True,
            keep_event_ledger=False,
            keep_command_tape=False,
            materialize_pandas=True,
            materialize_python_objects=True,
            materialize_active_orders=False,
        )
    return NativeEventArtifactPlan(
        keep_equity_path=True,
        keep_position_path=True,
        keep_fee_path=True,
        keep_funding_path=True,
        keep_margin_path=True,
        keep_fill_ledger=True,
        keep_command_terminal_state=True,
        keep_event_ledger=True,
        keep_command_tape=True,
        materialize_pandas=True,
        materialize_python_objects=True,
        materialize_active_orders=True,
    )


@dataclass(slots=True)
class _ReactiveOrderState:
    command: OrderCommand
    command_index: int
    symbol_col: int
    status: int = ORDER_STATUS_PENDING
    active: bool = False
    waiting_parent: bool = False
    working_qty: float = 0.0
    working_price: float = 0.0
    working_trigger: float = 0.0
    reject_code: int = 0
    trigger_armed: bool = False
    aliases: tuple[str, ...] = ()
    parent_facts: Optional[ParentOutcomeFacts] = None
    terminal_event: str = ""
    executed_qty: float = 0.0
    executed_price: float = 0.0
    executed_fee: float = 0.0
    ambiguity_history: Optional[tuple[int, int]] = None
    policy_disabled: bool = False
    cancelled_qty: float = 0.0
    target_units: Optional[float] = None
    target_reducing: bool = False


def _compact_score_command(command: OrderCommand) -> OrderCommand:
    """Drop non-execution metadata from a score-only pending order.

    Static score runs do not expose fills, events, active-order snapshots, or
    terminal order objects.  Parent/OCO/group/tag fields remain because they
    affect lifecycle matching; strategy metadata is deliberately not retained
    on the hot state.  Public command objects and audit runs are untouched.
    """

    if not command.metadata:
        return command
    return replace(command, metadata={})


class _OnlineScoreState:
    """Streaming equivalent of the array-first performance metric helpers."""

    __slots__ = (
        "initial_capital", "n_symbols", "trading_days", "prev_equity", "first_equity",
        "last_equity", "peak", "max_drawdown", "drawdown_sum", "drawdown_count",
        "bar_count", "bar_mean", "bar_m2", "bar_downside_sq", "bar_downside_count", "bar_gain", "bar_loss",
        "bar_win_sum", "bar_win_count", "bar_loss_sum", "bar_loss_count", "daily_day",
        "daily_close", "last_daily_close", "daily_points", "daily_mean", "daily_m2",
        "daily_downside_sq", "daily_downside_count", "daily_gain", "daily_loss", "daily_win_sum", "daily_win_count",
        "daily_loss_sum", "daily_loss_count", "daily_peak", "daily_dd_run", "daily_dd_runs",
        "prev_positions", "trade_count", "long_total", "short_total", "long_wins",
        "short_wins", "last_timestamp_ns", "last_observed_bar", "max_initial_margin", "max_maintenance_margin",
    )

    def __init__(self, initial_capital: float, n_symbols: int, trading_days: int = 365) -> None:
        self.initial_capital = float(initial_capital)
        self.n_symbols = int(n_symbols)
        self.trading_days = int(trading_days)
        self.prev_equity = None
        self.first_equity = None
        self.last_equity = float(initial_capital)
        self.peak = -np.inf
        self.max_drawdown = 0.0
        self.drawdown_sum = 0.0
        self.drawdown_count = 0
        self.bar_count = 0
        self.bar_mean = 0.0
        self.bar_m2 = 0.0
        self.bar_downside_sq = 0.0
        self.bar_downside_count = 0
        self.bar_gain = 0.0
        self.bar_loss = 0.0
        self.bar_win_sum = 0.0
        self.bar_win_count = 0
        self.bar_loss_sum = 0.0
        self.bar_loss_count = 0
        self.daily_day = None
        self.daily_close = None
        self.last_daily_close = None
        self.daily_points = 0
        self.daily_mean = 0.0
        self.daily_m2 = 0.0
        self.daily_downside_sq = 0.0
        self.daily_downside_count = 0
        self.daily_gain = 0.0
        self.daily_loss = 0.0
        self.daily_win_sum = 0.0
        self.daily_win_count = 0
        self.daily_loss_sum = 0.0
        self.daily_loss_count = 0
        self.daily_peak = -np.inf
        self.daily_dd_run = 0
        self.daily_dd_runs: List[int] = []
        self.prev_positions = np.zeros(self.n_symbols, dtype=np.float64)
        self.trade_count = self.n_symbols
        self.long_total = np.zeros(self.n_symbols, dtype=np.int64)
        self.short_total = np.zeros(self.n_symbols, dtype=np.int64)
        self.long_wins = np.zeros(self.n_symbols, dtype=np.int64)
        self.short_wins = np.zeros(self.n_symbols, dtype=np.int64)
        self.last_timestamp_ns = None
        self.last_observed_bar = -1
        self.max_initial_margin = 0.0
        self.max_maintenance_margin = 0.0

    @staticmethod
    def _update_moments(value: float, count: int, mean: float, m2: float) -> tuple[int, float, float]:
        count += 1
        delta = value - mean
        mean += delta / count
        m2 += delta * (value - mean)
        return count, mean, m2

    def _observe_return(self, value: float, *, daily: bool) -> None:
        if not np.isfinite(value):
            return
        if daily:
            if value > 0.0:
                self.daily_gain += float(value)
                self.daily_win_sum += float(value)
                self.daily_win_count += 1
            elif value < 0.0:
                self.daily_loss += float(-value)
                self.daily_loss_sum += float(value)
                self.daily_loss_count += 1
            if value < 0.0:
                self.daily_downside_sq += float(value * value)
                self.daily_downside_count += 1
            self.daily_points, self.daily_mean, self.daily_m2 = self._update_moments(
                float(value), self.daily_points - 1, self.daily_mean, self.daily_m2
            )
        else:
            if value > 0.0:
                self.bar_gain += float(value)
                self.bar_win_sum += float(value)
                self.bar_win_count += 1
            elif value < 0.0:
                self.bar_loss += float(-value)
                self.bar_loss_sum += float(value)
                self.bar_loss_count += 1
            if value < 0.0:
                self.bar_downside_sq += float(value * value)
                self.bar_downside_count += 1
            self.bar_count, self.bar_mean, self.bar_m2 = self._update_moments(
                float(value), self.bar_count, self.bar_mean, self.bar_m2
            )

    def _close_day(self) -> None:
        if self.daily_close is None:
            return
        close = float(self.daily_close)
        if self.last_daily_close is not None:
            base = float(self.last_daily_close)
            daily_return = (close - base) / base if base != 0.0 else 0.0
            self._observe_return(float(daily_return), daily=True)
        self.last_daily_close = close
        self.daily_points += 1
        self.daily_peak = max(self.daily_peak, close)
        in_drawdown = self.daily_peak != close
        if in_drawdown:
            self.daily_dd_run += 1
        elif self.daily_dd_run > 0:
            self.daily_dd_runs.append(self.daily_dd_run)
            self.daily_dd_run = 0

    def observe(
        self,
        timestamp,
        equity: float,
        positions: np.ndarray,
        initial_margin: float,
        maintenance_margin: float,
    ) -> None:
        """Consume one canonical post-bar accounting observation."""
        value = float(equity)
        if self.first_equity is None:
            self.first_equity = value
        if self.prev_equity is None or self.prev_equity == 0.0:
            bar_return = 0.0
        else:
            bar_return = value / float(self.prev_equity) - 1.0
        if math.isfinite(float(bar_return)):
            bar_return = float(bar_return)
            self.bar_count += 1
            delta = bar_return - self.bar_mean
            self.bar_mean += delta / self.bar_count
            self.bar_m2 += delta * (bar_return - self.bar_mean)
            if bar_return > 0.0:
                self.bar_gain += bar_return
                self.bar_win_sum += bar_return
                self.bar_win_count += 1
            elif bar_return < 0.0:
                self.bar_loss += -bar_return
                self.bar_loss_sum += bar_return
                self.bar_loss_count += 1
                self.bar_downside_sq += bar_return * bar_return
                self.bar_downside_count += 1

        self.peak = max(self.peak, value)
        drawdown = (self.peak - value) / self.peak if self.peak != 0.0 else 0.0
        self.max_drawdown = max(self.max_drawdown, float(drawdown))
        if drawdown > 0.0:
            self.drawdown_sum += float(drawdown)
            self.drawdown_count += 1

        current = positions
        for j in range(self.n_symbols):
            position = float(current[j])
            if self.bar_count > 1 and position != self.prev_positions[j]:
                self.trade_count += 1
            if position > 0.0:
                self.long_total[j] += 1
                if bar_return > 0.0:
                    self.long_wins[j] += 1
            elif position < 0.0:
                self.short_total[j] += 1
                if bar_return > 0.0:
                    self.short_wins[j] += 1
            self.prev_positions[j] = position
        self.prev_equity = value
        self.last_equity = value
        self.last_timestamp_ns = int(timestamp) if isinstance(timestamp, (int, np.integer)) else int(pd.Timestamp(timestamp).value)
        self.max_initial_margin = max(self.max_initial_margin, float(initial_margin))
        self.max_maintenance_margin = max(self.max_maintenance_margin, float(maintenance_margin))

        day = self.last_timestamp_ns // 86_400_000_000_000
        if self.daily_day is not None and day != self.daily_day:
            self._close_day()
        self.daily_day = day
        self.daily_close = value

    def finish(self, timestamps: pd.DatetimeIndex) -> Dict[str, float]:
        self._close_day()
        if self.daily_dd_run > 0:
            self.daily_dd_runs.append(self.daily_dd_run)
            self.daily_dd_run = 0

        use_daily = self.daily_points >= 2
        count = self.daily_points - 1 if use_daily else self.bar_count
        mean = self.daily_mean if use_daily else self.bar_mean
        m2 = self.daily_m2 if use_daily else self.bar_m2
        downside_sq = self.daily_downside_sq if use_daily else self.bar_downside_sq
        downside_count = self.daily_downside_count if use_daily else self.bar_downside_count
        gain = self.daily_gain if use_daily else self.bar_gain
        loss = self.daily_loss if use_daily else self.bar_loss
        win_sum = self.daily_win_sum if use_daily else self.bar_win_sum
        win_count = self.daily_win_count if use_daily else self.bar_win_count
        loss_sum = self.daily_loss_sum if use_daily else self.bar_loss_sum
        loss_count = self.daily_loss_count if use_daily else self.bar_loss_count

        if use_daily:
            periods = float(self.trading_days)
        else:
            ns = np.asarray(timestamps.view("int64"), dtype=np.int64)
            deltas = np.diff(ns).astype(np.float64) / 1_000_000_000.0
            deltas = deltas[deltas > 0.0]
            median_seconds = float(np.median(deltas)) if len(deltas) else 0.0
            periods = 365.25 * 24.0 * 60.0 * 60.0 / median_seconds if median_seconds > 0.0 else float(self.trading_days)

        std = float(np.sqrt(m2 / (count - 1))) if count >= 2 and m2 > 0.0 else 0.0
        sharpe_value = float(mean / std * np.sqrt(periods)) if std > 0.0 else 0.0
        downside = float(np.sqrt(downside_sq / downside_count)) if downside_count > 0 else 0.0
        sortino_value = float(mean / downside * np.sqrt(periods)) if downside > 0.0 else (np.inf if mean > 0.0 else 0.0)
        omega_value = float(gain / loss) if loss > 0.0 else np.inf
        pf_value = omega_value
        elapsed_days = 0.0
        if len(timestamps) >= 2:
            elapsed_days = (timestamps[-1] - timestamps[0]).total_seconds() / 86_400.0
        years = elapsed_days / 365.25 if elapsed_days > 0.0 else 0.0
        total_ret = (self.last_equity - self.initial_capital) / self.initial_capital
        if 0.0 < elapsed_days < 1.0:
            cagr_value = total_ret
        elif years <= 0.0:
            cagr_value = 0.0
        elif self.first_equity is None or self.last_equity / self.first_equity <= 0.0:
            cagr_value = -1.0
        else:
            annual_log = np.log(self.last_equity / self.first_equity) / years
            cagr_value = float(np.expm1(np.clip(annual_log, -50.0, 50.0)))
        long_hr = np.divide(self.long_wins, self.long_total, out=np.zeros_like(self.long_wins, dtype=np.float64), where=self.long_total != 0) * 100.0
        short_hr = np.divide(self.short_wins, self.short_total, out=np.zeros_like(self.short_wins, dtype=np.float64), where=self.short_total != 0) * 100.0
        avg_win = win_sum / win_count * 100.0 if win_count else 0.0
        avg_loss = loss_sum / loss_count * 100.0 if loss_count else 0.0
        hit_rate = (float(np.mean(long_hr)) + float(np.mean(short_hr))) / 200.0
        avg_dd = self.drawdown_sum / self.drawdown_count if self.drawdown_count else 0.0
        max_duration = max(self.daily_dd_runs) if self.daily_dd_runs else 0
        avg_duration = float(np.mean(self.daily_dd_runs)) if self.daily_dd_runs else 0.0
        return {
            "initial_capital": float(self.initial_capital),
            "final_equity": float(self.last_equity),
            "total_return_pct": float(total_ret * 100.0),
            "cagr_pct": float(cagr_value * 100.0),
            "sharpe": sharpe_value,
            "sortino": sortino_value,
            "calmar": float(cagr_value / self.max_drawdown) if self.max_drawdown > 0.0 else 0.0,
            "omega": omega_value,
            "max_drawdown_pct": float(self.max_drawdown * 100.0),
            "avg_drawdown_pct": float(avg_dd * 100.0),
            "max_dd_duration_days": int(max_duration),
            "avg_dd_duration_days": int(avg_duration),
            "profit_factor": pf_value,
            "long_hitrate_pct": float(np.mean(long_hr)),
            "short_hitrate_pct": float(np.mean(short_hr)),
            "avg_win_pct": float(avg_win),
            "avg_loss_pct": float(avg_loss),
            "expectancy_pct": float(hit_rate * avg_win + (1.0 - hit_rate) * avg_loss),
            "num_trades": int(self.trade_count),
        }


class _NativeEventReactiveSession:
    """
    Per-bar Python account owner for callbacks and chronological command tapes.

    Single-pass results read this authority. An explicitly requested legacy
    replay certification is a separate comparison, never implied by this class.
    """

    def __init__(
        self,
        *,
        idx: pd.DatetimeIndex,
        symbols: List[str],
        market_arrays: PreparedMarketArrays,
        opens_arr: np.ndarray,
        volumes_arr: np.ndarray,
        constraints,
        contract_sizes: np.ndarray,
        leverages: np.ndarray,
        fee_rates: np.ndarray,
        initial_capital: float,
        maintenance_ratio: float,
        slippage: float,
        use_funding: bool,
        event_contract: Union[str, EventClockContract] = EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE,
        retain_terminal_orders: bool = True,
        score_requirements: Optional[NativeEventScoreRequirements] = None,
        chronology: Optional[ChronologicalOHLCV1] = None,
        start_bar: int = 0,
        end_bar: Optional[int] = None,
        liquidation_execution=None,
    ) -> None:
        from ..core.liquidation_closeout import require_closeout_support
        require_closeout_support(liquidation_execution, chronology=chronology, native_backend='python')
        self.liquidation_execution = liquidation_execution
        self.window = ReactiveWindowV1.resolve(len(idx), start_bar, end_bar)
        self.result_idx = self.window.result_index(idx)
        if chronology is not None:
            if not isinstance(chronology, ChronologicalOHLCV1):
                raise TypeError("chronology requires ChronologicalOHLCV1")
            if tuple(symbols) != tuple(market_arrays.symbols):
                raise ValueError("chronology symbols must match prepared market columns")
            if not np.isfinite(slippage) or not 0.0 <= slippage < 1.0:
                raise ValueError("chronology slippage must be finite and in [0, 1)")
            chronology.validate_market(idx, market_arrays, opens_arr)
            if chronology.fill_capacity is not None:
                chronology.fill_capacity.validate_quantity_steps(tuple(map(float,constraints.qty_step)))
        self.chronology = chronology
        self._chronology_policy_fingerprint = None if chronology is None else chronology.fingerprint
        self._chronology_prices = (
            None if chronology is None else market_arrays.closes[self.window.start].copy()
        )
        self._chronology_trace = {}
        self._chronology_current_command = None
        self._chronology_current_outcome = None
        self._chronology_command_outcomes = []
        self._chronology_source_commands = []
        self._chronology_dropped_commands = []
        self._chronology_liquidation = None
        self._capacity_closeout = None
        self.idx = idx
        # ``DatetimeIndex.asi8`` is immutable for this validated market clock.
        # Keep one direct view for hot contexts instead of resolving the Pandas
        # property once per callback.
        self.timestamp_ns = idx.asi8
        self.symbols = symbols
        self.symbols_tuple = tuple(symbols)
        self.n_symbols = len(symbols)
        self.symbol_to_col = {symbol: j for j, symbol in enumerate(symbols)}
        self.market_arrays = market_arrays
        self.opens_arr = opens_arr
        self.volumes_arr = volumes_arr
        self.constraints = constraints
        # Quantity policy is immutable for a session.  Cache the decision once
        # so score/research loops do not scan every constraint array per bar.
        self.constraints_enabled = bool(constraints.enabled)
        self.contract_sizes = contract_sizes
        self.leverages = leverages
        self.fee_rates = fee_rates
        self.initial_capital = float(initial_capital)
        self.maintenance_ratio = float(maintenance_ratio)
        self.slippage = float(slippage)
        self.use_funding = bool(use_funding)
        self.event_contract = require_active_event_clock_contract(event_contract)
        self.retain_terminal_orders = bool(retain_terminal_orders)
        self.score_requirements = score_requirements
        self.retain_fill_ledger = bool(
            score_requirements is None or score_requirements.need_fill_ledger
        )
        self.retain_event_ledger = bool(
            score_requirements is None or score_requirements.need_event_ledger
        )
        self.emit_context_fills = bool(
            score_requirements is None or score_requirements.need_context_fills
        )
        self.emit_context_events = bool(
            score_requirements is None or score_requirements.need_context_events
        )
        self.emit_context_active_orders = bool(
            score_requirements is None or score_requirements.need_context_active_orders
        )
        self.emit_context_positions = bool(
            score_requirements is None or score_requirements.need_context_positions
        )
        self.emit_context_margin = bool(
            score_requirements is None or score_requirements.need_context_margin
        )
        self.compact_score_state = bool(
            score_requirements is not None
            and not score_requirements.need_context_fills
            and not score_requirements.need_context_events
            and not score_requirements.need_context_active_orders
            and not score_requirements.need_context_positions
            and not score_requirements.need_context_margin
            and not score_requirements.need_fill_ledger
            and not score_requirements.need_event_ledger
            and not score_requirements.need_terminal_orders
        )

        self.current_pos = np.zeros(len(symbols), dtype=np.float64)
        self.equity = float(initial_capital)
        self._equity_residual = 0.0
        self.liquidated = False
        self.liquidation_bar = -1
        self.liquidation_reason = LIQ_NONE
        self.command_seq = 0
        self.orders: List[_ReactiveOrderState] = []
        self.pending: List[_ReactiveOrderState] = []
        self.id_to_order: Dict[str, _ReactiveOrderState] = {}
        self.parent_outcomes = ParentOutcomeStore()
        self.scheduled: Dict[int, List[OrderCommand]] = {}
        self.fills_by_bar: Dict[int, List[NativeFillEvent]] = {}
        self.events_by_bar: Dict[int, List[NativeOrderEvent]] = {}
        self.fills: List[NativeFillEvent] = []
        self.events: List[NativeOrderEvent] = []
        self.fill_count = 0
        self.event_count = 0
        self.rejected_count = 0
        self.canceled_count = 0
        self.expired_count = 0
        self.total_fee = 0.0
        self.total_funding = 0.0
        self.total_turnover = 0.0
        self._bar_outcome_journal = None
        self.children_by_parent_id: Dict[str, List[_ReactiveOrderState]] = {}
        self.members_by_oco_group: Dict[tuple[Optional[str], str], List[_ReactiveOrderState]] = {}
        self.closed_order_groups: set[tuple[str,str]] = set()
        self.actual_fill_groups = {}
        from ..core.strategy_inventory import StrategyInventoryBook
        self.strategy_inventory = (None if chronology is None else StrategyInventoryBook(
            symbols,contract_sizes,retain_details=self.retain_fill_ledger,quantity_steps=constraints.qty_step,carry_cost=True))
        self.inventory_order_owners = {}
        self.owned_protection_groups = {}
        self._capacity_bar=-1
        self._capacity_used=np.zeros(len(symbols),dtype=float)
        self._capacity_total=np.zeros(len(symbols),dtype=float)
        self.expiry_by_bar: Dict[int, List[_ReactiveOrderState]] = {}
        self.processed_bar = self.window.start - 1
        self.poisoned = False
        self.generation = 0
        self.last_initial_margin = 0.0
        self.last_maintenance_margin = 0.0
        self.margin_bar = -1
        self.margin_dirty = True
        self.size_helper = NativeEventBackend._reactive_size_helper(
            symbols=self.symbols,
            constraints=self.constraints,
            contract_sizes=self.contract_sizes,
            chronology=self.chronology,
        )
        self.empty_fills: tuple[NativeFillEvent, ...] = ()
        self.empty_events: tuple[NativeOrderEvent, ...] = ()
        self.empty_active_orders: tuple[NativeActiveOrderSnapshot, ...] = ()
        self._active_snapshot_cache: tuple[NativeActiveOrderSnapshot, ...] = self.empty_active_orders
        self._active_snapshot_dirty = True
        # Retained user contexts share only this tiny counter, never a bound
        # reference to the complete mutable session.
        self._timestamp_materialization_counter = [0]
        self.execution_counters = {
            "bars_processed": 0,
            "bars_with_commands": 0,
            "contexts_materialized": 0,
            "timestamp_contexts_deferred": 0,
            # Legacy key retained for metadata consumers. It is finalized to
            # the actual materialization count below rather than removed.
            "timestamp_objects_materialized": 0,
            "timestamp_objects_materialized_during_run": 0,
            "active_snapshot_materializations": 0,
            "empty_command_batches_skipped": 0,
            "constraint_preflight_calls": 0,
            "constraint_preflight_skipped": 0,
            "commands_retimed": 0,
            "commands_quantized": 0,
        }
        n_bars = self.window.size
        n_syms = len(symbols)
        requirements = score_requirements
        self.equity_path = np.zeros(n_bars, dtype=np.float64) if requirements is None or requirements.need_equity_path else None
        self.pos_path = np.zeros((n_bars, n_syms), dtype=np.float64) if requirements is None or requirements.need_position_path else None
        self.fee_path = np.zeros(n_bars, dtype=np.float64) if requirements is None or requirements.need_fee_path else None
        self.turnover_path = np.zeros(n_bars, dtype=np.float64) if requirements is None or requirements.need_turnover_path else None
        self.funding_path = np.zeros(n_bars, dtype=np.float64) if requirements is None or requirements.need_funding_path else None
        self.initial_margin_path = np.zeros(n_bars, dtype=np.float64) if requirements is None or requirements.need_margin_path else None
        self.maintenance_margin_path = np.zeros(n_bars, dtype=np.float64) if requirements is None or requirements.need_margin_path else None
        self.rejected_bar = np.zeros(n_bars, dtype=np.int64) if requirements is None or requirements.need_rejection_path else None
        self.canceled_bar = np.zeros(n_bars, dtype=np.int64) if requirements is None or requirements.need_cancellation_path else None
        self.online_score = (
            _OnlineScoreState(self.initial_capital, n_syms)
            if requirements is not None and requirements.need_trade_stats
            else None
        )
        self._record_bar(self.window.start)

    def schedule(self, bar: int, commands: Sequence[OrderCommand]) -> None:
        if self.poisoned:
            raise ExecutionInvariantError("Python event session is poisoned after a failed bar")
        if not commands or bar < self.window.start or bar >= self.window.end:
            return
        self.window.local(bar)
        from ..core.order_group_policy import validate_fill_group_commands
        validate_fill_group_commands(commands,self.chronology,'python',complete_batch=False)
        if self.chronology is not None:
            if bar <= self.window.start or bar <= self.processed_bar:
                raise ValueError("chronology commands require an unprocessed bar after opening observation")
            for command in commands:
                self.chronology.validate_expiry(self.idx, command)
        self.scheduled.setdefault(int(bar), []).extend(commands)

    def release_bar_payload(self, bar: int) -> None:
        # The overwhelmingly common every-bar path has no event payload.  Do
        # not pay two dictionary deletion lookups in that case; a retained
        # callback still sees the exact same tuples before this release point.
        if self.fills_by_bar:
            self.fills_by_bar.pop(int(bar), None)
        if self.events_by_bar:
            self.events_by_bar.pop(int(bar), None)

    def process_bar(self, bar: int) -> None:
        if self.poisoned:
            raise ExecutionInvariantError("Python event session is poisoned after a failed bar")
        self.window.local(bar)
        bar = int(bar)
        if bar <= self.processed_bar:
            return
        started_ns = perf_counter_ns()
        for i in range(self.processed_bar + 1, int(bar) + 1):
            try:
                self._process_single_bar(i)
            except BaseException as error:
                # Keep the stopped owner for diagnostics. A failed bar may
                # already contain staged changes and cannot be retried.
                self.poisoned = True
                error.quantbt_partial_owner = self
                raise
            self.processed_bar = i
            self.execution_counters["bars_processed"] += 1
        self.execution_counters["native_step_ns"] = self.execution_counters.get("native_step_ns", 0) + (
            perf_counter_ns() - started_ns
        )

    def context(self, bar: int) -> NativeStrategyContext:
        self.process_bar(bar)
        self.execution_counters["contexts_materialized"] += 1
        self.execution_counters["timestamp_contexts_deferred"] += 1
        # Compatibility callbacks can read every account scalar on this object.
        init_margin, maint_margin = self._refresh_close_margin(bar)
        if self.emit_context_positions and self.n_symbols == 1:
            positions = {self.symbols[0]: float(self.current_pos[0])}
        elif self.emit_context_positions:
            positions = {symbol: float(self.current_pos[j]) for j, symbol in enumerate(self.symbols)}
        else:
            positions = {}
        if self.emit_context_fills:
            fills_this_bar = tuple(self.fills_by_bar.get(int(bar), self.empty_fills))
        else:
            fills_this_bar = self.empty_fills
        if self.emit_context_events:
            events_this_bar = tuple(self.events_by_bar.get(int(bar), self.empty_events))
        else:
            events_this_bar = self.empty_events
        # Construct the public dataclass directly. The timestamp descriptor
        # defers Pandas boxing, so an extra ``**kwargs`` factory layer would be
        # pure hot-path allocation with no compatibility benefit.
        return NativeStrategyContext(
            bar_index=int(bar),
            timestamp=int(self.timestamp_ns[int(bar)]),
            _timestamp_materialization_counter=self._timestamp_materialization_counter,
            open=self.opens_arr[int(bar)],
            high=self.market_arrays.highs[int(bar)],
            low=self.market_arrays.lows[int(bar)],
            close=self.market_arrays.closes[int(bar)],
            volume=self.volumes_arr[int(bar)],
            equity=float(self.equity),
            available_equity=float(self.equity - init_margin),
            initial_margin=float(init_margin),
            maintenance_margin=float(maint_margin),
            positions=positions,
            fills_this_bar=fills_this_bar,
            order_events_this_bar=events_this_bar,
            active_orders=self._active_snapshots() if self.emit_context_active_orders else self.empty_active_orders,
            liquidated=bool(self.liquidated),
            symbols=self.symbols_tuple,
            size_order=self.size_helper,
            strategy_positions=(self.strategy_inventory.positions() if self.strategy_inventory is not None
                                and self.strategy_inventory.enabled else {}),
            strategy_inventory=(self.strategy_inventory.context_view(prices=self._chronology_prices,
                account_positions=self.current_pos,account_pnl=(self.equity-self.initial_capital)+self._equity_residual)
                if self.strategy_inventory is not None and self.strategy_inventory.enabled else {}),
            _timestamp_is_ns=True,
        )

    def finalize_context_observability(self) -> None:
        """Freeze lazy Timestamp work performed during this engine run."""

        materialized = int(self._timestamp_materialization_counter[0])
        self.execution_counters['parent_outcome_record_count'] = self.parent_outcomes.record_count
        self.execution_counters['parent_outcome_alias_count'] = self.parent_outcomes.alias_count
        self.execution_counters["timestamp_objects_materialized"] = materialized
        self.execution_counters["timestamp_objects_materialized_during_run"] = materialized
        self.execution_counters["context_market_snapshot_copy_bytes"] = (
            int(self.execution_counters["contexts_materialized"]) * len(self.symbols) * 5 * 8
        )

    def _process_single_bar(self, bar: int) -> None:
        local_bar = self.window.local(bar)
        if self.chronology is not None:
            if bar == self.window.start:
                self._record_bar(bar)
                return
            process_chronological_bar(self, bar)
            return
        if self.liquidated:
            self._record_bar(bar)
            return
        if bar > self.window.start:
            for s in range(len(self.symbols)):
                p = self.current_pos[s]
                if p != 0.0:
                    self.equity += (
                        p
                        * (self.market_arrays.closes[bar, s] - self.market_arrays.closes[bar - 1, s])
                        * self.contract_sizes[s]
                    )
        if bar > self.window.start and self._liquidated_intrabar(bar):
            self._liquidate(bar, LIQ_INTRABAR)
            self._record_bar(bar)
            return
        if bar > self.window.start and self.use_funding and self.market_arrays.is_funding_bar[bar]:
            funding_cost = 0.0
            for s in range(len(self.symbols)):
                p = self.current_pos[s]
                if p != 0.0:
                    funding_cost += (
                        p
                        * self.market_arrays.closes[bar, s]
                        * self.contract_sizes[s]
                        * self.market_arrays.funding[bar, s]
                    )
            self.equity -= funding_cost
            self.total_funding += float(funding_cost)
            if self.funding_path is not None:
                self.funding_path[local_bar] += funding_cost
        if bar > self.window.start:
            _, close_mm = self._refresh_close_margin(bar)
            if close_mm > 0.0 and self.equity <= close_mm:
                self._liquidate(bar, LIQ_AFTER_FUNDING)
                self._record_bar(bar)
                return

        self._expire_orders(bar)
        for command in self.scheduled.pop(bar, ()):
            self._apply_command(bar, command)
        self._match_orders(bar)
        self._compact_pending()
        _, close_mm = self._refresh_close_margin(bar)
        if close_mm > 0.0 and self.equity <= close_mm:
            self._liquidate(bar, LIQ_AFTER_ORDER)
        self._record_bar(bar)

    def _record_bar(self, bar: int) -> None:
        if self.strategy_inventory is not None and self.strategy_inventory.enabled:
            self.strategy_inventory.record(bar=bar,prices=self._chronology_prices,
                account_positions=self.current_pos,account_pnl=(self.equity-self.initial_capital)+self._equity_residual)
        local_bar = self.window.local(bar)
        init_margin, maint_margin = self._refresh_close_margin(bar)
        if self.equity_path is not None:
            self.equity_path[local_bar] = float(self.equity)
        if self.pos_path is not None:
            self.pos_path[local_bar, :] = self.current_pos
        if self.initial_margin_path is not None:
            self.initial_margin_path[local_bar] = float(init_margin)
        if self.maintenance_margin_path is not None:
            self.maintenance_margin_path[local_bar] = float(maint_margin)
        if self.online_score is not None and self.online_score.last_observed_bar != int(bar):
            self.online_score.observe(
                self.idx.asi8[bar],
                self.equity,
                self.current_pos,
                init_margin,
                maint_margin,
            )
            self.online_score.last_observed_bar = int(bar)

    def _apply_command(self, bar: int, command: OrderCommand, *, replacements=None, expected_target=None):
        if getattr(self, '_capacity_closeout', None) is not None:
            from ..core.capacity_closeout import REJECT_LATCHED_LIQUIDATION_V2
            self._event(bar, command, 'reject', ORDER_STATUS_REJECTED,
                        reject_code=REJECT_LATCHED_LIQUIDATION_V2)
            return
        inventory=getattr(self,'strategy_inventory',None)
        if command.strategy_id is not None:
            if inventory is None:
                raise ValueError('strategy_id requires chronological strategy inventory support')
            inventory.enable()
        if inventory is not None and inventory.enabled:
            target=self._lookup_pending(command.target_order_id)
            if target is not None and target.command.strategy_id!=command.strategy_id:
                self._event(bar,command,'reject',ORDER_STATUS_REJECTED,reject_code=11)
                return
        from .owned_protection import amend_policy,blocks_mutation as blocks_owned_mutation
        if amend_policy(self,bar,command):return
        if blocks_owned_mutation(self,command):
            self._event(bar,command,'reject',ORDER_STATUS_REJECTED,reject_code=12)
            return
        from .actual_fill_group import blocks_mutation,REJECT_ADAPTIVE_GROUP_CONFLICT
        if blocks_mutation(self,command):
            self._event(bar,command,'reject',ORDER_STATUS_REJECTED,reject_code=REJECT_ADAPTIVE_GROUP_CONFLICT)
            return
        action = command.action
        if action is OrderAction.PLACE:
            from .portfolio_target import supersede
            supersede(self,bar,command)
            self._place_order(bar, command, "place")
        elif action is OrderAction.REPLACE:
            from .fill_group_lifecycle import group_is_closed,REJECT_CLOSED_ORDER_GROUP
            if group_is_closed(self,command):
                self._event(bar,command,'reject',ORDER_STATUS_REJECTED,reject_code=REJECT_CLOSED_ORDER_GROUP)
                return
            target = self._lookup_pending(command.target_order_id)
            successor = self._lookup_pending(command.order_id) if expected_target is not None else None
            if target is None or (expected_target is not None and (
                target is not expected_target or self.liquidated or (successor is not None and successor is not target)
            )):
                self._event(
                    bar,
                    command,
                    "reject",
                    ORDER_STATUS_REJECTED,
                    target_order_id=command.target_order_id,
                    reject_code=REJECT_UNKNOWN_ORDER,
                )
            else:
                aliases = tuple(alias for alias in dict.fromkeys((*target.aliases, command.order_id)) if alias)
                if self.chronology is not None:
                    return self._place_order(
                        bar, command, "replace", aliases=aliases, replacing=target, replacements=replacements,
                    )
                if self._parent_attachment_rejected(command, aliases):
                    self._event(bar, command, 'reject', ORDER_STATUS_REJECTED,
                                reject_code=REJECT_PARENT_OUTCOME_NOT_ELIGIBLE)
                    return
                self._cancel_state(bar, target, "replace", ORDER_STATUS_CANCELED, command)
                self._place_order(bar, command, "replace", aliases=aliases)
        elif action is OrderAction.CANCEL:
            target = self._lookup_pending(command.target_order_id)
            if target is None:
                self._event(
                    bar,
                    command,
                    "reject",
                    ORDER_STATUS_REJECTED,
                    target_order_id=command.target_order_id,
                    reject_code=REJECT_UNKNOWN_ORDER,
                )
            else:
                self._cancel_state(bar, target, "cancel", ORDER_STATUS_FILLED, command)
        elif action is OrderAction.AMEND:
            target = self._lookup_pending(command.target_order_id)
            if target is None:
                self._event(
                    bar,
                    command,
                    "reject",
                    ORDER_STATUS_REJECTED,
                    target_order_id=command.target_order_id,
                    reject_code=REJECT_UNKNOWN_ORDER,
                )
            else:
                quantity = command.qty
                if quantity is not None and self.chronology is not None:
                    from .native_event_quantity_amend import requested_amendment_quantity
                    try:
                        quantity = requested_amendment_quantity(self, target, quantity)
                    except ValueError:
                        quantity = 0.
                    if quantity <= 0.:
                        self._event(bar, command, "reject", ORDER_STATUS_REJECTED,
                                    target_order_id=command.target_order_id, reject_code=REJECT_INVALID_AMEND)
                        return
                if quantity is not None and quantity > 0.0:
                    target.working_qty = float(quantity)
                if command.price is not None and command.price > 0.0:
                    target.working_price = float(command.price)
                if command.trigger_price is not None and command.trigger_price > 0.0:
                    target.working_trigger = float(command.trigger_price)
                self._event(bar, command, "amend", ORDER_STATUS_FILLED, target_order_id=command.target_order_id)
        elif action is OrderAction.CANCEL_ALL:
            targets = self.pending if self._cancel_all_unfiltered(command) else tuple(self.pending)
            for target in targets:
                if (self._is_pending(target) and self._cancel_all_matches(command, target.command)
                        and (inventory is None or not inventory.enabled
                             or target.command.strategy_id==command.strategy_id)):
                    from .owned_protection import preserve_on_cancel_all
                    if preserve_on_cancel_all(self,target):continue
                    self._cancel_state(bar, target, "cancel", ORDER_STATUS_CANCELED, command)
            self._event(bar, command, "cancel", ORDER_STATUS_FILLED)
        else:
            self._event(
                bar,
                command,
                "reject",
                ORDER_STATUS_REJECTED,
                reject_code=REJECT_UNSUPPORTED_ACTION,
            )

    def _parent_attachment_rejected(self, command: OrderCommand, aliases: tuple[str, ...]) -> bool:
        if command.activation_policy is OrderActivationPolicy.IMMEDIATE:
            return False
        if (self.strategy_inventory is not None and self.strategy_inventory.enabled
                and self.inventory_order_owners.get(command.parent_order_id)!=command.strategy_id):
            return True
        parent_id = command.parent_order_id
        visited = set()
        while parent_id:
            if parent_id in aliases or parent_id in visited:
                return True
            visited.add(parent_id)
            state = self._lookup_pending(parent_id)
            if state is None or not state.waiting_parent:
                break
            parent_id = state.command.parent_order_id
        facts = self.parent_outcomes.lookup(command.parent_order_id)
        return bool(facts is not None and facts.terminal and not self._parent_eligible(command, facts))

    @staticmethod
    def _parent_eligible(command: OrderCommand, facts: ParentOutcomeFacts) -> bool:
        return (facts.ever_filled if command.activation_policy is OrderActivationPolicy.ON_PARENT_FIRST_FILL
                else facts.full_fill_reached)

    def _place_order(
        self, bar: int, command: OrderCommand, event_name: str, *, aliases: tuple[str, ...] = (),
        replacing: Optional[_ReactiveOrderState] = None,
        replacements=None,
    ) -> Optional[_ReactiveOrderState]:
        if command.symbol is None or command.symbol not in self.symbol_to_col:
            self._event(bar, command, "reject", ORDER_STATUS_REJECTED)
            return None
        from .fill_group_lifecycle import group_is_closed,REJECT_CLOSED_ORDER_GROUP
        if group_is_closed(self,command):
            self._event(bar,command,'reject',ORDER_STATUS_REJECTED,reject_code=REJECT_CLOSED_ORDER_GROUP)
            return None
        from .actual_fill_group import admits_place,REJECT_ADAPTIVE_GROUP_CONFLICT
        if not admits_place(self,command,retiring=replacing):
            self._event(bar,command,'reject',ORDER_STATUS_REJECTED,reject_code=REJECT_ADAPTIVE_GROUP_CONFLICT)
            return None
        from .owned_protection import admits as admits_owned
        if not admits_owned(self,command):
            self._event(bar,command,'reject',ORDER_STATUS_REJECTED,reject_code=12)
            return None
        aliases = tuple(alias for alias in dict.fromkeys((*aliases, command.order_id)) if alias)
        if self.strategy_inventory is not None and self.strategy_inventory.enabled:
            if len(self.inventory_order_owners)+len(aliases)>self.strategy_inventory.limit:
                raise ValueError('strategy inventory order owner capacity exceeded before placement')
        if replacing is not None and replacement_expired_at_ingress(self, bar, command):
            self._event(bar, command, "reject", ORDER_STATUS_REJECTED,
                        target_order_id=command.target_order_id, reject_code=REJECT_EXPIRED_REPLACEMENT)
            return None
        if self._parent_attachment_rejected(command, aliases):
            self._event(bar, command, 'reject', ORDER_STATUS_REJECTED,
                        reject_code=REJECT_PARENT_OUTCOME_NOT_ELIGIBLE)
            return None
        parent = self.parent_outcomes.lookup(command.parent_order_id)
        late_activation = (command.activation_policy is not OrderActivationPolicy.IMMEDIATE
                           and parent is not None and self._parent_eligible(command, parent))
        if replacing is not None:
            active_at_submission = command.activation_policy is OrderActivationPolicy.IMMEDIATE or late_activation
            symbol = self.symbol_to_col[command.symbol]
            if active_at_submission and replacement_is_due(self, command, symbol):
                if replacements is not None:
                    replacements.append((self.command_seq, command, replacing))
                    return None
                reason = replacement_reject_reason(self, bar, command, symbol)
                if reason != REJECT_NONE:
                    self._event(bar, command, "reject", ORDER_STATUS_REJECTED,
                                target_order_id=command.target_order_id, reject_code=reason)
                    return None
            self._cancel_state(bar, replacing, "replace", ORDER_STATUS_CANCELED, command)
        admits_place(self,command,commit=True)
        admits_owned(self,command,commit=True)
        if self.strategy_inventory is not None and self.strategy_inventory.enabled:
            for alias in aliases:
                self.inventory_order_owners[alias]=command.strategy_id
        # V4 cancel scopes can match campaign/cycle/level metadata. Retention
        # must not strip facts that participate in financial order selection.
        stored_command = (_compact_score_command(command)
            if self.compact_score_state and self.chronology is None else command)
        state = _ReactiveOrderState(
            command=stored_command,
            command_index=self.command_seq,
            symbol_col=self.symbol_to_col[command.symbol],
            active=command.activation_policy is OrderActivationPolicy.IMMEDIATE or late_activation,
            waiting_parent=command.activation_policy is not OrderActivationPolicy.IMMEDIATE and not late_activation,
            working_qty=0.0 if command.qty is None else float(command.qty),
            working_price=0.0 if command.price is None else float(command.price),
            working_trigger=0.0 if command.trigger_price is None else float(command.trigger_price),
            aliases=aliases,
            parent_facts=self.parent_outcomes.register(command.order_id, aliases),
        )
        self.command_seq += 1
        self.pending.append(state)
        if self.retain_terminal_orders:
            self.orders.append(state)
        for alias in aliases:
            self.id_to_order[alias] = state
        if command.parent_order_id and state.waiting_parent:
            self.children_by_parent_id.setdefault(command.parent_order_id, []).append(state)
        group = self._oco_key(command)
        if group is not None:
            self.members_by_oco_group.setdefault(group, []).append(state)
        if command.expires_at is not None and self.chronology is None:
            expiry_bar = max(self._expiry_bar(command.expires_at), int(bar) + 1)
            if self.window.start <= expiry_bar < self.window.end:
                self.expiry_by_bar.setdefault(expiry_bar, []).append(state)
        self._active_snapshot_dirty = True
        self._event(bar, command, event_name, ORDER_STATUS_PENDING)
        if late_activation:
            self._event(bar, command, 'activate', ORDER_STATUS_PENDING,
                        related_order_id=parent.primary_id)
        if command.owned_protection is not None:
            from .owned_protection import synchronize
            synchronize(self,bar)
        return state

    def _match_orders(self, bar: int, *, replacements=()) -> None:
        matching_queue = [state for state in self.pending if state.active and state.status == ORDER_STATUS_PENDING]
        observed = self.market_arrays.observed_close
        submitted_count = len(matching_queue)
        staged = iter(replacements)
        replacement = next(staged, None)
        cursor = 0
        while cursor < len(matching_queue) or replacement is not None:
            if replacement is not None and (cursor >= submitted_count or replacement[0] <= matching_queue[cursor].command_index):
                _, command, target = replacement
                replacement = next(staged, None)
                state = apply_ingress_command(self, bar, command, expected_target=target)
                if state is None:
                    continue
            else:
                state = matching_queue[cursor]
                cursor += 1
            if not state.active or state.status != ORDER_STATUS_PENDING:
                continue
            if observed is not None and not observed[bar, state.symbol_col]:
                if state.command.tif not in (TimeInForce.GTC, TimeInForce.GTD):
                    self._cancel_state(bar, state, "cancel", ORDER_STATUS_CANCELED, state.command)
                continue
            if state.command.portfolio_target is not None:
                from .portfolio_target import resolve
                if not resolve(self,bar,state):continue
            command = state.command
            reducing = command.reduce_only or getattr(state,'target_reducing',False)
            if command.side is None or command.order_type is None:
                continue
            from .owned_protection import ready_to_fill
            if not ready_to_fill(self,state):
                state.status=ORDER_STATUS_REJECTED;state.reject_code=12
                self._event(bar,command,'reject',state.status,reject_code=12);self._terminalize_state(state)
                continue
            point = None if self._chronology_prices is None else float(self._chronology_prices[state.symbol_col])
            was_armed = state.trigger_armed
            touched, exec_price, trigger_armed, _, ambiguity = self._touched_price(
                command.order_type,
                command.side,
                state.working_price,
                state.working_trigger,
                state.trigger_armed,
                self.opens_arr[bar, state.symbol_col] if point is None else point,
                self.market_arrays.highs[bar, state.symbol_col] if point is None else point,
                self.market_arrays.lows[bar, state.symbol_col] if point is None else point,
                self.market_arrays.closes[bar, state.symbol_col] if point is None else point,
            )
            state.trigger_armed = trigger_armed
            if self.retain_terminal_orders:
                previous = state.ambiguity_history
                if previous is None or previous[1] == 0:
                    state.ambiguity_history = (int(bar), int(ambiguity)) if ambiguity else (-1, 0)
            if self.chronology is not None and trigger_armed and not was_armed:
                self._event(bar, command, "trigger", ORDER_STATUS_PENDING)
                if command.owned_protection is not None and command.reduce_only:
                    from .owned_protection import entries_stop
                    entries_stop(self,bar,state)
            if not touched:
                if (self.chronology is not None and not trigger_armed
                    and command.order_type in (OrderType.STOP_MARKET, OrderType.STOP_LIMIT)):
                    continue
                if command.tif in (TimeInForce.GTC, TimeInForce.GTD):
                    continue
                self._cancel_state(bar, state, "cancel", ORDER_STATUS_CANCELED, command)
                continue

            original_working_qty = float(state.working_qty)
            qty = original_working_qty
            side_sign = command.side.sign
            if reducing:
                current = self.current_pos[state.symbol_col]
                if self.strategy_inventory is not None and self.strategy_inventory.enabled:
                    current=self.strategy_inventory.quantity(command.strategy_id,state.symbol_col)
                if current == 0.0 or (current > 0.0 and side_sign > 0) or (current < 0.0 and side_sign < 0):
                    state.reject_code = REJECT_REDUCE_ONLY_NO_POSITION
                    self._cancel_state(bar, state, "cancel", ORDER_STATUS_CANCELED, command)
                    continue
                qty = min(qty, abs(current))

            from .chronological_capacity import quantity as capacity_quantity,configured as capacity_configured
            qty=capacity_quantity(self,state,qty)
            step=float(self.constraints.qty_step[state.symbol_col])
            if self.chronology is not None and step>0.:
                from ..core.quantity_lattice import normalize_lot_quantity
                qty=normalize_lot_quantity(float(qty),step)
            if qty<=0.:
                if command.tif not in (TimeInForce.GTC,TimeInForce.GTD):
                    self._cancel_state(bar,state,'cancel',ORDER_STATUS_CANCELED,command)
                continue
            if self.chronology is not None:
                requested_leaves=(normalize_lot_quantity(original_working_qty,step) if step>0. else original_working_qty)
                parent_fully_filled=qty>=requested_leaves
            else:
                parent_fully_filled = qty + 1e-12 >= original_working_qty
            if command.tif is TimeInForce.FOK and not parent_fully_filled:
                self._cancel_state(bar, state, "cancel", ORDER_STATUS_CANCELED, command)
                continue
            if (capacity_configured(self) and not reducing
                    and below_grid_minimum(qty, step, 1., 1., self.constraints.min_qty[state.symbol_col])):
                state.status=ORDER_STATUS_REJECTED;state.reject_code=13
                self._event(bar,command,'reject',state.status,reject_code=13);self._terminalize_state(state)
                continue

            delta = qty * side_sign
            if self.strategy_inventory is not None:
                self.strategy_inventory.check_capacity(command.strategy_id,state.symbol_col)
            cs = float(self.contract_sizes[state.symbol_col])
            close = float(self.market_arrays.closes[bar, state.symbol_col] if self._chronology_prices is None
                          else self._chronology_prices[state.symbol_col])
            trade_notional = signed_grid_value(abs(delta), float(exec_price), cs, step if self.chronology is not None else 0.)
            if (self.chronology is not None and not reducing
                and below_grid_minimum(qty, step, float(exec_price), cs,
                                           self.constraints.min_notional[state.symbol_col])):
                state.status = ORDER_STATUS_REJECTED
                state.reject_code = REJECT_MIN_NOTIONAL_AT_FILL
                self._event(bar, command, "reject", state.status, reject_code=state.reject_code)
                self._terminalize_state(state)
                continue
            fee_cost = trade_notional * float(self.fee_rates[state.symbol_col])
            if self.chronology is not None:
                allows_fill = margin_allows_fill(self, bar, state.symbol_col, delta, float(exec_price),
                                                  fee_cost, reducing)
            else:
                required, cur_im, cur_mm = self._margin_required(bar, state.symbol_col, delta, float(exec_price), fee_cost)
                allows_fill = _event_margin_allows_fill(
                    command.reduce_only, self.current_pos[state.symbol_col], delta,
                    self.equity, cur_im, required, close, float(exec_price), cs, fee_cost,
                    cur_mm, self.maintenance_ratio,
                )
            if not allows_fill:
                state.status = ORDER_STATUS_REJECTED
                state.reject_code = REJECT_INSUFFICIENT_MARGIN
                self._event(
                    bar,
                    command,
                    "reject",
                    ORDER_STATUS_REJECTED,
                    reject_code=state.reject_code,
                )
                self._terminalize_state(state)
                continue

            from .native_event_commit import commit_execution
            commit_execution(self,bar,state,qty=qty,exec_price=exec_price,fee_cost=fee_cost,
                close=close,trade_notional=trade_notional,parent_fully_filled=parent_fully_filled)
            self._activate_children(bar, state, parent_fully_filled, matching_queue)
            self._cancel_oco_siblings(bar, state)
            if command.actual_fill_group is not None:
                from .actual_fill_group import after_fill
                after_fill(self,bar,state)
            if command.close_group_on_flat_fill:
                from .fill_group_lifecycle import close_group_after_fill
                close_group_after_fill(self,bar,state)
            from .owned_protection import after_fill as after_owned_fill
            after_owned_fill(self,bar,state)
            if (capacity_configured(self) and state.status==ORDER_STATUS_PENDING
                    and command.tif is TimeInForce.IOC):
                self._cancel_state(bar,state,'cancel',ORDER_STATUS_CANCELED,command)
            if self.chronology is not None and check_risk(self, bar, LIQ_AFTER_ORDER):
                break
        while replacement is not None:
            _, command, target = replacement
            apply_ingress_command(self, bar, command, expected_target=target)
            replacement = next(staged, None)
        from .owned_protection import synchronize
        synchronize(self,bar)

    def _activate_children(
        self, bar: int, parent: _ReactiveOrderState, parent_fully_filled: bool,
        matching_queue: List[_ReactiveOrderState],
    ) -> None:
        if not parent.aliases:
            return
        children = [child for alias in parent.aliases for child in self.children_by_parent_id.get(alias, ())]
        children.sort(key=lambda child: child.command_index)
        for child in children:
            if child.waiting_parent and child.status == ORDER_STATUS_PENDING:
                if (
                    child.command.activation_policy is OrderActivationPolicy.ON_PARENT_FIRST_FILL
                    or (
                        child.command.activation_policy is OrderActivationPolicy.ON_PARENT_FULL_FILL
                        and parent_fully_filled
                    )
                ):
                    # The parent's first execution may only offset other owners.
                    # A managed exit needs actual inventory for this owner.
                    if (child.command.owned_protection is not None and child.command.reduce_only
                            and self.strategy_inventory.quantity(child.command.strategy_id, child.symbol_col) == 0):
                        continue
                    child.waiting_parent = False
                    child.active = True
                    matching_queue.append(child)
                    self._active_snapshot_dirty = True
                    self._event(bar, child.command, "activate", ORDER_STATUS_PENDING,
                                related_order_id=parent.command.order_id)
        for alias in parent.aliases:
            remaining = [child for child in self.children_by_parent_id.get(alias, ()) if self._is_pending(child)]
            if remaining:
                self.children_by_parent_id[alias] = remaining
            else:
                self.children_by_parent_id.pop(alias, None)

    def _cancel_oco_siblings(self, bar: int, filled: _ReactiveOrderState) -> None:
        if (filled.command.owned_protection is not None and filled.command.reduce_only
                and self.strategy_inventory.quantity(filled.command.strategy_id,filled.symbol_col)!=0):
            return
        group = self._oco_key(filled.command)
        if group is None:
            return
        siblings = self.members_by_oco_group.get(group, ())
        for sibling in tuple(siblings):
            if sibling is filled:
                continue
            if self._is_pending(sibling):
                self._cancel_state(bar, sibling, "cancel", ORDER_STATUS_CANCELED, filled.command)
        self.members_by_oco_group[group] = [sibling for sibling in siblings if self._is_pending(sibling)]
        if not self.members_by_oco_group[group]:
            self.members_by_oco_group.pop(group, None)

    def _oco_key(self, command: OrderCommand) -> Optional[tuple[Optional[str], str]]:
        if not command.oco_group_id:
            return None
        owner = command.strategy_id if self.strategy_inventory is not None and self.strategy_inventory.enabled else None
        return owner, command.oco_group_id

    def _expire_orders(self, bar: int) -> None:
        for state in tuple(self.expiry_by_bar.pop(int(bar), ())):
            if not self._is_pending(state) or state.command.expires_at is None:
                continue
            self._cancel_state(bar, state, "expire", ORDER_STATUS_CANCELED, state.command)

    def _cancel_state(
        self,
        bar: int,
        state: _ReactiveOrderState,
        event_name: str,
        event_status: int,
        command: OrderCommand,
    ) -> None:
        from .chronological_capacity import configured as capacity_configured
        if capacity_configured(self):
            state.cancelled_qty+=state.working_qty
            state.working_qty=0.
        state.active = False
        state.waiting_parent = False
        state.status = ORDER_STATUS_CANCELED
        state.terminal_event = event_name
        self.canceled_count += 1
        if self.canceled_bar is not None:
            self.canceled_bar[self.window.local(bar)] += 1
        self._event(
            bar,
            command,
            event_name,
            event_status,
            target_order_id=state.command.order_id,
            related_order_id=state.command.order_id,
            reject_code=state.reject_code,
        )
        self._terminalize_state(state)

    def _event(
        self,
        bar: int,
        command: OrderCommand,
        event_name: str,
        status: int,
        *,
        target_order_id: Optional[str] = None,
        related_order_id: Optional[str] = None,
        reject_code: int = REJECT_NONE,
    ) -> None:
        if self.chronology is not None and self._chronology_current_command is command:
            self._chronology_current_outcome = (event_name != "reject", int(reject_code))
        if event_name == "reject":
            self.rejected_count += 1
            if self.rejected_bar is not None:
                self.rejected_bar[self.window.local(bar)] += 1
        if event_name == "expire":
            self.expired_count += 1
        chronology_detail = {}
        if self.chronology is not None:
            subject = command.order_id if event_name == "activate" else target_order_id or related_order_id or command.order_id
            target = self.id_to_order.get(subject)
            if event_name == "reject":
                if command.action in {OrderAction.PLACE, OrderAction.REPLACE}:
                    subject, lifecycle_status = command.order_id, "REJECTED"
                else:
                    subject, lifecycle_status = None, "COMMAND_REJECTED"
            elif event_name in {"expire", "liquidate"}:
                lifecycle_status = "EXPIRED" if event_name == "expire" else "LIQUIDATED"
            elif target is not None:
                lifecycle_status = {0: "WAITING_PARENT" if target.waiting_parent else
                                    "POLICY_DISABLED" if getattr(target,'policy_disabled',False) else "ACTIVE",
                                    1: "FILLED", 2: "CANCELED", 3: "REJECTED"}[target.status]
            else:
                lifecycle_status = "REJECTED" if event_name == "reject" else "COMMAND_ACCEPTED"
                if command.action is OrderAction.CANCEL_ALL:
                    subject = None
            chronology_detail = dict(subject_order_id=subject, lifecycle_order_status=lifecycle_status,
                                     chronological_event_sequence=self.event_count)
            if reject_code == REJECT_MIN_NOTIONAL_AT_FILL:
                chronology_detail["reject_reason"] = "MIN_NOTIONAL_AT_ELIGIBLE_FILL_PRICE"
            from .fill_group_lifecycle import REJECT_CLOSED_ORDER_GROUP
            if reject_code == REJECT_CLOSED_ORDER_GROUP:
                chronology_detail['reject_reason']='ORDER_GROUP_CLOSED_AFTER_FLAT_EXIT'
            if reject_code == 10:
                chronology_detail['reject_reason']='ADAPTIVE_GROUP_EXCLUSIVE_SYMBOL_CONFLICT'
            if reject_code == 11:
                chronology_detail['reject_reason']='STRATEGY_INVENTORY_LIFECYCLE_OWNER_CONFLICT'
            if reject_code == 12:
                chronology_detail['reject_reason']='OWNED_PROTECTION_POLICY_OR_LIFECYCLE_CONFLICT'
            if reject_code == 13:
                chronology_detail['reject_reason']='CAPACITY_FILL_BELOW_MINIMUM_QUANTITY'
            if reject_code == 14:
                chronology_detail['reject_reason']='LIQUIDATION_LATCHED_ORDINARY_EXECUTION_DISABLED'
            if reject_code == REJECT_EXPIRED_REPLACEMENT:
                chronology_detail["reject_reason"] = "REPLACEMENT_EXPIRED_AT_INGRESS"
            if reject_code == REJECT_FOK_INSUFFICIENT_QUANTITY:
                chronology_detail["reject_reason"] = "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
            if reject_code == REJECT_INVALID_AMEND:
                chronology_detail['reject_reason']='INVALID_REQUESTED_QUANTITY_AMENDMENT'
            if event_name == 'amend' and target is not None:
                from ..contracts.requested_quantity import QUANTITY_AMENDMENT_RULE_V1
                chronology_detail.update(requested_qty=command.qty, effective_remaining_qty=target.working_qty,
                    resolved_target_symbol=target.command.symbol, quantity_amendment_rule=QUANTITY_AMENDMENT_RULE_V1)
            if event_name=='portfolio_target_resolved':
                chronology_detail['portfolio_target_resolution']=command.metadata['portfolio_target_resolution']
            if event_name in ('actual_fill_reprice','owned_protection_reprice') and target is not None:
                chronology_detail.update(working_qty=target.working_qty,
                    working_price=target.working_price,working_trigger=target.working_trigger,
                    policy_disabled=getattr(target,'policy_disabled',False))
        event = None
        if self.emit_context_events or self.retain_event_ledger:
            event = NativeOrderEvent(
                timestamp=self.idx[bar],
                bar=int(bar),
                event_name=event_name,
                status=int(status),
                order_id=command.order_id,
                target_order_id=(related_order_id if event_name == 'activate'
                                 else target_order_id or command.target_order_id or related_order_id),
                parent_order_id=command.parent_order_id,
                oco_group_id=command.oco_group_id,
                tag=command.tag,
                campaign_id=command.metadata.get("campaign_id"),
                cycle_id=command.metadata.get("cycle_id"),
                level_id=command.metadata.get("level_id"),
                original_index=-1,
                related_original_index=-1,
                metadata={"reject_code": int(reject_code), **self._chronology_trace, **chronology_detail,
                          **({'strategy_id':command.strategy_id} if command.strategy_id is not None else {})},
            )
        if self.emit_context_events and event is not None:
            self.events_by_bar.setdefault(bar, []).append(event)
        self.event_count += 1
        if self.retain_event_ledger and event is not None:
            self.events.append(event)

    def _lookup_pending(self, order_id: Optional[str]) -> Optional[_ReactiveOrderState]:
        if not order_id:
            return None
        state = self.id_to_order.get(order_id)
        if state is None or not self._is_pending(state):
            return None
        return state

    @staticmethod
    def _is_pending(state: _ReactiveOrderState) -> bool:
        return state.status == ORDER_STATUS_PENDING and (state.active or state.waiting_parent
                                                         or getattr(state,'policy_disabled',False))

    def _terminalize_state(self, state: _ReactiveOrderState) -> None:
        if (state.status == ORDER_STATUS_REJECTED and self.chronology is not None
                and self.chronology.fill_capacity is not None):
            # A match-time rejection retires the leaves without a cancel.
            # Preserve the original command and any earlier partial fills.
            state.working_qty = 0.0
        state.active = False
        state.waiting_parent = False
        state.policy_disabled = False
        if state.parent_facts is not None:
            state.parent_facts.terminal = True
        for alias in state.aliases:
            if self.id_to_order.get(alias) is state:
                self.id_to_order.pop(alias, None)
        parent_id = state.command.parent_order_id
        if parent_id and parent_id in self.children_by_parent_id:
            children = [child for child in self.children_by_parent_id[parent_id] if child is not state and self._is_pending(child)]
            if children:
                self.children_by_parent_id[parent_id] = children
            else:
                self.children_by_parent_id.pop(parent_id, None)
        group = self._oco_key(state.command)
        if group is not None and group in self.members_by_oco_group:
            members = [member for member in self.members_by_oco_group[group] if member is not state and self._is_pending(member)]
            if members:
                self.members_by_oco_group[group] = members
            else:
                self.members_by_oco_group.pop(group, None)
        self._active_snapshot_dirty = True

    def _expiry_bar(self, expires_at) -> int:
        exp = pd.Timestamp(expires_at)
        if exp.tz is None:
            exp = exp.tz_localize("UTC")
        else:
            exp = exp.tz_convert("UTC")
        return int(self.idx.searchsorted(exp, side="left"))

    def _active_snapshots(self) -> tuple[NativeActiveOrderSnapshot, ...]:
        if not self.pending:
            self._active_snapshot_cache = self.empty_active_orders
            self._active_snapshot_dirty = False
            return self.empty_active_orders
        if not self._active_snapshot_dirty:
            return self._active_snapshot_cache
        self.execution_counters["active_snapshot_materializations"] += 1
        out: List[NativeActiveOrderSnapshot] = []
        for state in self.pending:
            if not self._is_pending(state):
                continue
            command = state.command
            out.append(
                NativeActiveOrderSnapshot(
                    order_id=command.order_id,
                    symbol=command.symbol,
                    side=None if command.side is None else command.side.value,
                    order_type=None if command.order_type is None else command.order_type.value,
                    status=int(state.status),
                    remaining_qty=float(state.working_qty),
                    price=float(state.working_price),
                    trigger_price=float(state.working_trigger),
                    reduce_only=bool(command.reduce_only),
                    parent_order_id=command.parent_order_id,
                    group_id=command.group_id,
                    oco_group_id=command.oco_group_id,
                    tag=command.tag,
                    campaign_id=command.metadata.get("campaign_id"),
                    cycle_id=command.metadata.get("cycle_id"),
                    level_id=command.metadata.get("level_id"),
                    policy_disabled=getattr(state,'policy_disabled',False),
                )
            )
        self._active_snapshot_cache = tuple(out) if out else self.empty_active_orders
        self._active_snapshot_dirty = False
        return self._active_snapshot_cache

    def materialize_terminal_active_orders(self) -> tuple[NativeActiveOrderSnapshot, ...]:
        """Build the public terminal active-order artifact once after a run."""

        return self._active_snapshots()

    def _refresh_close_margin(self, bar: int) -> tuple[float, float]:
        bar = int(bar)
        if not self.margin_dirty and self.margin_bar == bar:
            return self.last_initial_margin, self.last_maintenance_margin
        if self.chronology is not None and self._chronology_prices is not None:
            init_margin, maint_margin = chronological_margins(self)
        else:
            init_margin = maint_margin = 0.0
            for s, p in enumerate(self.current_pos):
                if p != 0.0:
                    notional = abs(p) * self.market_arrays.closes[bar, s] * self.contract_sizes[s]
                    init_margin += notional / self.leverages[s]
                    maint_margin += notional * self.maintenance_ratio
        self.last_initial_margin = float(init_margin)
        self.last_maintenance_margin = float(maint_margin)
        self.margin_bar = bar
        self.margin_dirty = False
        return self.last_initial_margin, self.last_maintenance_margin

    def _close_margin(self, bar: int) -> tuple[float, float]:
        return self._refresh_close_margin(bar)

    def _margin_required(
        self, bar: int, sym: int, delta: float, exec_price: float, fee_cost: float,
    ) -> tuple[float, float, float]:
        cur_im, cur_mm = self._refresh_close_margin(bar)
        close = float(self.market_arrays.closes[bar, sym] if self._chronology_prices is None else self._chronology_prices[sym])
        old_im = abs(self.current_pos[sym]) * close * self.contract_sizes[sym] / self.leverages[sym]
        new_im = abs(self.current_pos[sym] + delta) * exec_price * self.contract_sizes[sym] / self.leverages[sym]
        required = float(fee_cost)
        margin_delta = new_im - old_im
        if margin_delta > 0.0:
            required += margin_delta
        return float(required), float(cur_im), float(cur_mm)

    def _liquidated_intrabar(self, bar: int) -> bool:
        worst_equity = self.equity
        worst_mm = 0.0
        for s in range(len(self.symbols)):
            p = self.current_pos[s]
            if p == 0.0:
                continue
            worst_price = self.market_arrays.lows[bar, s] if p > 0.0 else self.market_arrays.highs[bar, s]
            worst_equity += p * (worst_price - self.market_arrays.closes[bar, s]) * self.contract_sizes[s]
            worst_mm += abs(p) * worst_price * self.contract_sizes[s] * self.maintenance_ratio
        return worst_mm > 0.0 and worst_equity <= worst_mm

    def _liquidate(self, bar: int, reason: int) -> None:
        if self.liquidation_execution is not None:
            from ..core.capacity_closeout import is_capacity_closeout
            if is_capacity_closeout(self.liquidation_execution):
                from .native_capacity_closeout import advance
                advance(self, bar, reason)
                return
            from .native_liquidation_closeout import execute_closeout
            execute_closeout(self,bar,reason)
            return
        if self.strategy_inventory is not None:
            self.strategy_inventory.terminate(self._chronology_prices,self.equity)
        if self._bar_outcome_journal is not None:
            self._bar_outcome_journal.terminate(bar=bar, positions=self.current_pos,
                prices=self._chronology_prices, pre_equity=self.equity)
        if self.chronology is not None:
            self._chronology_liquidation = dict(pre_liquidation_equity=float(self.equity),
                maintenance_margin=float(self._refresh_close_margin(bar)[1]),
                positions=tuple(map(float, self.current_pos)), prices=tuple(map(float, self._chronology_prices)),
                reason=int(reason), **self._chronology_trace)
            self._chronology_account_event(bar, "account_liquidate", self._chronology_liquidation)
        self.liquidated = True
        self.liquidation_bar = int(bar)
        self.liquidation_reason = int(reason)
        self.equity = 0.0
        self._equity_residual = 0.0
        self.current_pos[:] = 0.0
        self.actual_fill_groups.clear()
        self.owned_protection_groups.clear()
        self.margin_dirty = True
        self._active_snapshot_dirty = True

    def _chronology_account_event(self, bar, name, details):
        event = None
        if self.emit_context_events or self.retain_event_ledger:
            event = NativeOrderEvent(timestamp=self.idx[bar], bar=bar, event_name=name,
                status=ORDER_STATUS_PENDING, metadata={**self._chronology_trace, **details,
                    "lifecycle_order_status": "ACCOUNT_EVENT", "subject_order_id": None,
                    "chronological_event_sequence": self.event_count})
        self.event_count += 1
        if self.emit_context_events and event is not None:
            self.events_by_bar.setdefault(bar, []).append(event)
        if self.retain_event_ledger and event is not None:
            self.events.append(event)

    def _touched_price(
        self,
        order_type: OrderType,
        side: OrderSide,
        price: float,
        trigger_price: float,
        trigger_armed: bool,
        open_price: float,
        high: float,
        low: float,
        close: float,
    ) -> tuple[bool, float, bool, int, int]:
        if self.chronology is not None:
            # The walker passes the same point to all price roles. Never use
            # high/low/close here: those may still be future path observations.
            return point_fill(order_type, side.sign, price, trigger_price, trigger_armed, float(open_price), self.slippage)
        order_code = {
            OrderType.MARKET: ORDER_TYPE_MARKET,
            OrderType.LIMIT: ORDER_TYPE_LIMIT,
            OrderType.STOP_MARKET: ORDER_TYPE_STOP_MARKET,
            OrderType.STOP_LIMIT: ORDER_TYPE_STOP_LIMIT,
        }[order_type]
        decision = decide_bar_fill(
            WorkingOrderView(
                order_type=order_code,
                side=side.sign,
                price=float(price),
                trigger_price=float(trigger_price),
                trigger_armed=bool(trigger_armed),
            ),
            BarView(
                open=(
                    float(close)
                    if self.event_contract.contract_id == EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE
                    else float(open_price)
                ),
                high=float(high),
                low=float(low),
                close=float(close),
            ),
            self.event_contract,
            slippage=self.slippage,
        )
        ambiguity_codes = {
            "NONE": 0,
            "UNORDERED_OHLC_RANGE": 1,
            "STOP_LIMIT_INTRABAR_PATH_UNKNOWN": 2,
        }
        reason_codes = {
            "NOT_TOUCHED": FILL_REASON_NONE,
            "NEXT_BAR_CLOSE": FILL_REASON_NEXT_BAR_CLOSE,
            "NEXT_OPEN": FILL_REASON_NEXT_OPEN,
            "LIMIT_TRIGGER": FILL_REASON_LIMIT_TRIGGER,
            "LIMIT_OPEN_IMPROVEMENT": FILL_REASON_LIMIT_OPEN_IMPROVEMENT,
            "STOP_TRIGGER_LEGACY": FILL_REASON_STOP_TRIGGER_LEGACY,
            "STOP_TRIGGER": FILL_REASON_STOP_TRIGGER,
            "STOP_OPEN_WORSE": FILL_REASON_STOP_OPEN_WORSE,
            "STOP_LIMIT_LEGACY": FILL_REASON_STOP_LIMIT_LEGACY,
            "STOP_LIMIT_OPEN_IMPROVEMENT": FILL_REASON_STOP_LIMIT_OPEN_IMPROVEMENT,
            "STOP_LIMIT_AFTER_OPEN_TRIGGER": FILL_REASON_STOP_LIMIT_AFTER_OPEN_TRIGGER,
            "TRIGGERED_LIMIT_NOT_TOUCHED": FILL_REASON_TRIGGERED_LIMIT_NOT_TOUCHED,
            "TRIGGERED_AWAIT_NEXT_BAR": FILL_REASON_TRIGGERED_AWAIT_NEXT_BAR,
            "ARMED_STOP_LIMIT_LIMIT_OPEN_IMPROVEMENT": FILL_REASON_STOP_LIMIT_OPEN_IMPROVEMENT,
            "ARMED_STOP_LIMIT_LIMIT_TRIGGER": FILL_REASON_LIMIT_TRIGGER,
        }
        return (
            decision.matched,
            decision.fill_price,
            decision.triggered,
            reason_codes.get(decision.price_reason, FILL_REASON_NONE),
            ambiguity_codes.get(decision.ambiguity_code, 0),
        )

    @staticmethod
    def _cancel_all_unfiltered(command: OrderCommand) -> bool:
        return (
            command.symbol is None
            and command.side is None
            and command.order_type is None
            and command.parent_order_id is None
            and command.group_id is None
            and command.oco_group_id is None
            and command.tag is None
            and command.tag_prefix is None
            and not command.metadata
        )

    @staticmethod
    def _cancel_all_matches(cancel_command: OrderCommand, target: OrderCommand) -> bool:
        if cancel_command.symbol is not None and cancel_command.symbol != target.symbol:
            return False
        if cancel_command.side is not None and cancel_command.side is not target.side:
            return False
        if cancel_command.order_type is not None and cancel_command.order_type is not target.order_type:
            return False
        if cancel_command.parent_order_id is not None and cancel_command.parent_order_id != target.parent_order_id:
            return False
        if cancel_command.group_id is not None and cancel_command.group_id != target.group_id:
            return False
        if cancel_command.oco_group_id is not None and cancel_command.oco_group_id != target.oco_group_id:
            return False
        if cancel_command.tag is not None and cancel_command.tag != target.tag:
            return False
        if cancel_command.tag_prefix is not None and not (target.tag or "").startswith(cancel_command.tag_prefix):
            return False
        for key in ("campaign_id", "cycle_id", "level_id"):
            if key in cancel_command.metadata and cancel_command.metadata.get(key) != target.metadata.get(key):
                return False
        return True

    def _compact_pending(self) -> None:
        if not self.pending:
            return
        self.pending = [state for state in self.pending if self._is_pending(state)]
        self._active_snapshot_dirty = True


class NativeEventBackend:
    """
    Event-driven backend for explicit OrderIntent sequences.

    Phase 3 supports market and limit orders on OHLC bars. Limit orders fill at
    the order price when high/low touches the level. Market orders fill at the
    current close with configured slippage.
    """

    def __init__(self, config: NativeEventConfig):
        self.config = config
        # A backend instance may serve several workload classes.  Defer an
        # explicit-Rust failure until the public route knows its tape shape,
        # contract, and required capabilities; static and Native-IR routes can
        # then make their own certified decision instead of being misclassified
        # as the legacy Python-callback workload at construction time.
        self._backend_selection = resolve_native_event_backend(
            requested=config.native_backend,
            backend_policy=config.backend_policy,
            workload_id=('event_chronological_close_v5' if isinstance(config.chronology,CloseIngressOHLCV1)
                else "event_chronological_v4" if config.chronology is not None else "event_python_callback_v2_v3"),
            execution_contract_id=require_active_event_clock_contract(config.execution_contract).contract_id,
            required_capabilities=(() if config.chronology is None else _CHRONOLOGY_RUST_CAPABILITIES),
            defer_explicit_error=True,
        )
        # Keys use object identity in addition to the immutable market
        # signature: open/volume are callback-visible and are not part of the
        # OHLC/funding signature. Reuse is therefore safe only for the exact
        # prepared arrays owned by one prepared runner.
        self._rust_prepared_market_cores = PreparedObjectCache(
            CachePolicy(
                max_bytes=int(config.prepared_cache_max_bytes),
                max_entries=int(config.prepared_cache_max_entries),
            )
        )
        self._prepared_reactive_market_owner = object()
        self._runtime_cancellation = RuntimeCancellationV1()
        self._runtime_telemetry = RuntimeTelemetryV1()

    def cancel(self, reason: str = "operator") -> None:
        """Request cancellation at the next certified execution safe point."""

        self._runtime_cancellation.cancel(reason)

    def clear_cancellation(self) -> None:
        self._runtime_cancellation.clear()

    @property
    def runtime_diagnostics(self) -> Mapping[str, Any]:
        return {
            "runtime_budget": asdict(self.config.runtime_budget),
            "canceled": self._runtime_cancellation.canceled,
            "cancel_reason": self._runtime_cancellation.reason,
            "telemetry": self._runtime_telemetry.snapshot(),
        }

    def _runtime_route_selection(
        self,
        selection: NativeEventBackendSelection,
    ) -> NativeEventBackendSelection:
        """Apply a process-local shadow mismatch kill switch to one run.

        Explicit Rust requests fail closed so an operator cannot mistake a
        fallback for native execution. Auto requests retain the public request
        provenance while resolving the run through the Python oracle.
        """

        if not self._runtime_telemetry.native_kill_switch or selection.resolved != "rust":
            return selection
        if selection.requested == "rust":
            raise NativeEventRustBackendError(
                "native-event Rust execution is disabled for this backend instance after a "
                "shadow-oracle mismatch; inspect runtime_diagnostics and clear the incident "
                "by constructing a new backend after remediation"
            )
        fallback = resolve_native_event_backend(
            requested="python",
            backend_policy=self.config.backend_policy,
            environment={},
        )
        self._runtime_telemetry.increment("fallback_runs")
        return replace(fallback, requested=selection.requested)

    def _record_runtime_route(self, selection: NativeEventBackendSelection) -> None:
        self._runtime_telemetry.increment(
            "native_runs" if selection.resolved == "rust" else "python_runs"
        )

    def _require_ambiguity_route(self, selection, *, runtime=None, kernel_mode=None, force_python=False):
        if self.config.native_order_ambiguity_capture_limit is None:
            return
        if (selection.resolved != "rust" or force_python
                or runtime not in (None, "legacy_python_loop")
                or kernel_mode not in (None, "single_pass")
                or self.config.audit_mode not in (None, "native_trace")):
            raise NotImplementedError("native ambiguity capture requires primary full-contract Rust execution without replay or numeric co-runtime")
        if selection.extension.capabilities.get("native_event_order_ambiguity_history_v1") is not True:
            raise NativeEventRustBackendError("requested native ambiguity capture requires native_event_order_ambiguity_history_v1")

    def _reject_ambiguity_route(self, route):
        if self.config.native_order_ambiguity_capture_limit is not None:
            raise NotImplementedError(f"native ambiguity capture is unsupported for {route}")

    def _shadow_evidence_dir(self) -> Path:
        if self.config.shadow_evidence_dir:
            return Path(self.config.shadow_evidence_dir)
        if self.config.audit_sink_path:
            return Path(self.config.audit_sink_path).expanduser().resolve().parent / "shadow-mismatches"
        return Path.cwd() / ".quantbt" / "shadow-mismatches"

    @staticmethod
    def _reactive_financial_fingerprint(source, *, replay: bool) -> str:
        digest = hashlib.sha256()
        if replay:
            arrays = (
                source.equity.to_numpy(dtype=np.float64),
                source.fees.to_numpy(dtype=np.float64),
                source.funding.to_numpy(dtype=np.float64),
                source.positions.to_numpy(dtype=np.float64),
                source.margin[["initial_margin", "maintenance_margin"]].to_numpy(dtype=np.float64),
            )
            terminal = (bool(source.liquidated), int(source.liquidation_bar))
        else:
            arrays = (
                source.equity_path,
                source.fee_path,
                source.funding_path,
                source.pos_path,
                np.column_stack((source.initial_margin_path, source.maintenance_margin_path)),
            )
            terminal = (bool(source.liquidated), int(source.liquidation_bar))
        for value in arrays:
            array = np.ascontiguousarray(value, dtype=np.float64)
            digest.update(str(array.shape).encode("ascii"))
            digest.update(array.tobytes())
        digest.update(repr(terminal).encode("ascii"))
        return digest.hexdigest()

    def _runtime_safe_point(self, *, started_ns: int | None = None) -> None:
        if self._runtime_cancellation.canceled:
            self._runtime_telemetry.increment("canceled_runs")
            raise RuntimeCanceledError(
                f"native-event runtime canceled: {self._runtime_cancellation.reason or 'requested'}"
            )
        limit = self.config.runtime_budget.max_wall_time_ms
        if limit is not None and started_ns is not None:
            elapsed_ms = (perf_counter_ns() - int(started_ns)) / 1_000_000.0
            if elapsed_ms >= int(limit):
                self._runtime_telemetry.increment("budget_rejections")
                raise RuntimeBudgetError(
                    "MAX_WALL_TIME",
                    f"native-event wall-time budget exceeded at safe point: {elapsed_ms:.3f}ms >= {limit}ms",
                )

    def _runtime_limit(self, field: str, actual: int, code: str) -> None:
        limit = getattr(self.config.runtime_budget, field)
        if limit is not None and int(actual) > int(limit):
            self._runtime_telemetry.increment("budget_rejections")
            raise RuntimeBudgetError(
                code,
                f"native-event {field} budget exceeded: actual={actual}, limit={limit}",
            )

    @staticmethod
    def _reactive_market_cache_key(kwargs) -> tuple[str, ...]:
        """Content key for immutable market ownership; never object identity."""

        return native_market_core_key(kwargs["market_arrays"], kwargs["opens_arr"], kwargs["volumes_arr"])

    @staticmethod
    def _reactive_market_bytes(kwargs) -> int:
        market_arrays = kwargs["market_arrays"]
        arrays = (
            kwargs["opens_arr"], kwargs["volumes_arr"], market_arrays.highs,
            market_arrays.lows, market_arrays.closes, market_arrays.funding,
            market_arrays.is_funding_bar,
        )
        return int(sum(np.asarray(array).nbytes for array in arrays))

    def prepare_reactive_market_binding(
        self,
        *,
        idx: pd.DatetimeIndex,
        symbols: Sequence[str],
        market_arrays: PreparedMarketArrays,
        opens_arr: np.ndarray,
        volumes_arr: np.ndarray,
    ) -> _PreparedReactiveMarketBindingV1:
        """Freeze a content-key once for an immutable prepared-runner tape.

        The binding is private to this backend instance.  It contains no
        mutable account/strategy state and cannot certify a merely
        value-equivalent tape from another run.
        """

        if not isinstance(idx, pd.DatetimeIndex) or market_arrays.idx is not idx:
            raise ValueError("prepared reactive binding requires the exact market DatetimeIndex")
        symbol_tuple = tuple(str(symbol) for symbol in symbols)
        if tuple(market_arrays.symbols) != symbol_tuple:
            raise ValueError("prepared reactive binding symbols do not match market arrays")
        if not (
            np.asarray(opens_arr).flags.c_contiguous
            and np.asarray(volumes_arr).flags.c_contiguous
            and not np.asarray(opens_arr).flags.writeable
            and not np.asarray(volumes_arr).flags.writeable
        ):
            raise ValueError("prepared reactive binding requires read-only contiguous open/volume arrays")
        cache_key = self._reactive_market_cache_key(
            {
                "market_arrays": market_arrays,
                "opens_arr": opens_arr,
                "volumes_arr": volumes_arr,
            }
        )
        return _PreparedReactiveMarketBindingV1(
            owner_token=self._prepared_reactive_market_owner,
            idx=idx,
            symbols=symbol_tuple,
            market_arrays=market_arrays,
            opens_arr=opens_arr,
            volumes_arr=volumes_arr,
            cache_key=cache_key,
        )

    def _trusted_reactive_market_cache_key(
        self,
        binding: object | None,
        *,
        idx: pd.DatetimeIndex,
        symbol_list: Sequence[str],
        market_arrays: PreparedMarketArrays,
        opens_arr: np.ndarray,
        volumes_arr: np.ndarray,
    ) -> tuple[str, ...] | None:
        """Fail closed unless every prepared object is owned by this backend."""

        if not isinstance(binding, _PreparedReactiveMarketBindingV1):
            return None
        if binding.owner_token is not self._prepared_reactive_market_owner:
            return None
        if (
            binding.idx is not idx
            or binding.market_arrays is not market_arrays
            or binding.opens_arr is not opens_arr
            or binding.volumes_arr is not volumes_arr
            or binding.symbols != tuple(str(symbol) for symbol in symbol_list)
        ):
            return None
        return binding.cache_key

    def _prepare_reactive_numeric_coruntime(
        self,
        *,
        idx: pd.DatetimeIndex,
        symbol_list: List[str],
        market_arrays: PreparedMarketArrays,
        opens_arr: np.ndarray,
        volumes_arr: np.ndarray,
        constraints,
        contract_sizes: np.ndarray,
        leverages: np.ndarray,
        fee_rates: np.ndarray,
        clock: EventClockContract,
        requirements,
        retain_fills: bool,
        retain_events: bool,
        runtime: str,
        scalar_score: bool = False,
        score_trading_days: int = 365,
        retain_score_metrics: bool = False,
        _prepared_market_cache_key: tuple[str, ...] | None = None,
    ) -> tuple[RustReactiveNumericCoRuntime, int]:
        """Prepare one Rust-owned reactive session with explicit retention.

        The immutable market core is cached by content.  The full public and
        scalar optimization routes share this construction path so neither
        accidentally repacks the market or evolves a different account setup.
        """

        self._reject_ambiguity_route("numeric reactive co-runtime")
        if clock.contract_id in CHRONOLOGICAL_CONTRACT_IDS:
            raise NotImplementedError("numeric Rust co-runtime does not yet implement chronological V4")
        cache_kwargs = {
            "market_arrays": market_arrays,
            "opens_arr": opens_arr,
            "volumes_arr": volumes_arr,
        }
        cache_key = _prepared_market_cache_key or self._reactive_market_cache_key(cache_kwargs)
        prepared_market_core = self._rust_prepared_market_cores.get(cache_key)
        started_ns = perf_counter_ns()
        runner = RustReactiveNumericCoRuntime(
            idx=idx,
            symbols=symbol_list,
            market_arrays=market_arrays,
            opens_arr=opens_arr,
            volumes_arr=volumes_arr,
            constraints=constraints,
            contract_sizes=contract_sizes,
            leverages=leverages,
            fee_rates=fee_rates,
            initial_capital=self.config.account.initial_capital,
            maintenance_ratio=self.config.account.maintenance_ratio,
            slippage=self.config.execution.slippage_rate,
            use_funding=bool(self.config.use_funding),
            event_contract=clock,
            requirements=requirements,
            retain_fills=bool(retain_fills),
            retain_events=bool(retain_events),
            prepared_market_core=prepared_market_core,
            runtime=runtime,
            scalar_score=bool(scalar_score),
            score_trading_days=int(score_trading_days),
            retain_score_metrics=bool(retain_score_metrics),
        )
        if prepared_market_core is None:
            self._rust_prepared_market_cores.put(
                cache_key,
                runner.prepared_market_core,
                size_bytes=self._reactive_market_bytes(cache_kwargs),
            )
        return runner, int(perf_counter_ns() - started_ns)

    def prepare_reactive_candidate_batch_coruntime(
        self,
        *,
        candidate_count: int,
        idx: pd.DatetimeIndex,
        symbol_list: List[str],
        market_arrays: PreparedMarketArrays,
        opens_arr: np.ndarray,
        volumes_arr: np.ndarray,
        constraints,
        contract_sizes: np.ndarray,
        leverages: np.ndarray,
        fee_rates: np.ndarray,
        clock: EventClockContract,
        requirements,
        score_trading_days: int,
        retain_metric_paths: bool = False,
        _prepared_reactive_market_binding: object | None = None,
    ) -> RustReactiveCandidateBatchCoRuntime:
        """Build an R3B candidate batch over an already-prepared market core.

        The small temporary R1/R2/R3 wrapper below is used only to obtain the
        content-keyed immutable ``FullPreparedMarketCore`` already governed by
        this backend.  Candidate accounts themselves are owned exclusively by
        ``ReactiveCandidateBatchRunnerCore``; no Python loop or market repack is
        introduced per candidate.
        """

        base_runner, _ = self._prepare_reactive_numeric_coruntime(
            idx=idx,
            symbol_list=symbol_list,
            market_arrays=market_arrays,
            opens_arr=opens_arr,
            volumes_arr=volumes_arr,
            constraints=constraints,
            contract_sizes=contract_sizes,
            leverages=leverages,
            fee_rates=fee_rates,
            clock=clock,
            requirements=requirements,
            retain_fills=False,
            retain_events=False,
            runtime="numeric_sparse_wake_v1",
            scalar_score=True,
            score_trading_days=int(score_trading_days),
            _prepared_market_cache_key=self._trusted_reactive_market_cache_key(
                _prepared_reactive_market_binding,
                idx=idx,
                symbol_list=symbol_list,
                market_arrays=market_arrays,
                opens_arr=opens_arr,
                volumes_arr=volumes_arr,
            ),
        )
        return RustReactiveCandidateBatchCoRuntime(
            candidate_count=int(candidate_count),
            idx=idx,
            symbols=symbol_list,
            market_arrays=market_arrays,
            opens_arr=opens_arr,
            volumes_arr=volumes_arr,
            constraints=constraints,
            contract_sizes=contract_sizes,
            leverages=leverages,
            fee_rates=fee_rates,
            initial_capital=self.config.account.initial_capital,
            maintenance_ratio=self.config.account.maintenance_ratio,
            slippage=self.config.execution.slippage_rate,
            use_funding=bool(self.config.use_funding),
            event_contract=clock,
            requirements=requirements,
            retain_fills=False,
            retain_events=False,
            prepared_market_core=base_runner.prepared_market_core,
            scalar_score=True,
            retain_metric_paths=bool(retain_metric_paths),
            score_trading_days=int(score_trading_days),
        )

    def _run_reactive_numeric_coruntime(
        self,
        *,
        idx: pd.DatetimeIndex,
        strategy,
        strategy_adapter: PreparedStrategyAdapter,
        symbol_list: List[str],
        market_arrays: PreparedMarketArrays,
        opens_arr: np.ndarray,
        volumes_arr: np.ndarray,
        constraints,
        contract_sizes: np.ndarray,
        leverages: np.ndarray,
        fee_rates: np.ndarray,
        clock: EventClockContract,
        plan: NativeEventArtifactPlan,
        report_level: str,
        audit_sink: Optional[str],
        audit_sink_path: Optional[str],
        execution_mode: str,
        runtime: str,
        gil_policy: str,
        execution_plan,
        strategy_prepare_ns: int,
        planning_ns: int,
        market_prepare_ns: int,
        run_started_ns: int,
        start_bar: int = 0,
        end_bar: Optional[int] = None,
        prepared_market_cache_key: tuple[str, ...] | None = None,
        metric_witness_trading_days: int | None = None,
        metric_witness_control=None,
    ) -> BacktestResultV2:
        """Run one explicit R1/R2/R3 numeric co-runtime once.

        The compatibility bridge owns neither this result nor a shadow account:
        a fresh Rust ``FullSession`` consumes callback command rows directly.
        Python object materialization happens only after Rust has completed.
        """

        sink = _normalize_native_event_audit_sink(
            self.config.audit_sink if audit_sink is None else audit_sink
        )
        if sink not in {"memory", "none"}:
            raise NotImplementedError(
                "numeric reactive runtimes currently support audit_sink='memory' or 'none'; "
                "sidecar serialization remains on the legacy reactive route"
            )
        runner, engine_prepare_ns = self._prepare_reactive_numeric_coruntime(
            idx=idx,
            symbol_list=symbol_list,
            market_arrays=market_arrays,
            opens_arr=opens_arr,
            volumes_arr=volumes_arr,
            constraints=constraints,
            contract_sizes=contract_sizes,
            leverages=leverages,
            fee_rates=fee_rates,
            clock=clock,
            requirements=strategy_adapter.requirements,
            retain_fills=bool(plan.keep_fill_ledger),
            retain_events=bool(plan.keep_event_ledger),
            runtime=runtime,
            _prepared_market_cache_key=prepared_market_cache_key,
            retain_score_metrics=metric_witness_trading_days is not None,
            score_trading_days=metric_witness_trading_days or 365,
        )
        result_adapt_started_ns = perf_counter_ns()
        try:
            work_options = {}
            if metric_witness_control is not None:
                work_capture = metric_witness_control.attach(runner)
                if work_capture is not None:
                    work_options["work_capture"] = work_capture
            window_start = int(start_bar)
            window_end = len(idx) if end_bar is None else int(end_bar)
            if window_start == 0 and window_end == len(idx):
                audit, payload = runner.run(
                    strategy,
                    gil_policy=gil_policy,
                    runtime=runtime,
                    include_detail_reports=bool(plan.materialize_python_objects),
                    **work_options,
                )
            else:
                audit, payload = runner.run_window(
                    strategy,
                    start_bar=window_start,
                    end_bar=window_end,
                    gil_policy=gil_policy,
                    runtime=runtime,
                    include_detail_reports=bool(plan.materialize_python_objects),
                    **work_options,
                )
        except Exception as exc:
            callback = runner.last_callback_name or "reactive_numeric"
            bar = runner.last_callback_bar
            if callback != "reactive_numeric" and 0 <= bar < len(idx):
                raise NativeEventStrategyError(
                    callback,
                    bar,
                    idx[bar],
                    exc,
                    strategy_id=strategy_adapter.strategy_id,
                ) from exc
            raise

        finally:
            if metric_witness_control is not None:
                metric_witness_control.detach()

        runtime_metadata = dict(payload["metadata"])
        if metric_witness_trading_days is not None:
            runtime_metadata["same_pass_score"] = {
                key: value for key, value in payload.items()
                if key.startswith("score_") or key == "total_turnover"
            }
        strategy_boundary = {
            **strategy_adapter.diagnostics,
            "python_callbacks": int(runtime_metadata["python_callback_calls"]),
            "callback_projection_bytes": int(runtime_metadata["context_projection_copy_bytes"]),
            "callback_ns": int(runtime_metadata["callback_ns"]),
            "command_writer_python_objects": int(runtime_metadata["command_writer_python_objects"]),
            "runtime": runtime,
        }
        if plan.materialize_python_objects:
            terminal_active = runner.terminal_active_orders(payload)
            order_events = runner.order_events(payload, idx=idx)
        else:
            terminal_active = pd.DataFrame()
            order_events = pd.DataFrame()
        emitted_tape = runner.emitted_commands(payload) if plan.keep_command_tape else ()
        window_start = int(start_bar)
        window_end = len(idx) if end_bar is None else int(end_bar)
        result_idx = idx[window_start:window_end]
        result = audit.to_backtest_result(
            datetime_index=result_idx,
            closes=market_arrays.closes[window_start:window_end],
            symbols=symbol_list,
            initial_capital=self.config.account.initial_capital,
            leverage=float(np.mean(leverages)),
            include_audit_reports=bool(plan.materialize_python_objects),
            bar_offset=window_start,
            metadata={
                "engine": _event_engine_name(
                    clock,
                    {
                        "numeric_every_bar_v1": "reactive_numeric_coruntime_r1",
                        "numeric_sparse_wake_v1": "reactive_sparse_wake_coruntime_r2",
                        "numeric_block_intent_v1": "reactive_block_intent_coruntime_r3",
                    }[runtime],
                ),
                "report_level": report_level,
                "artifact_plan": asdict(plan),
                "audit_sink": sink,
                "audit_sink_path": self.config.audit_sink_path if audit_sink_path is None else audit_sink_path,
                "reactive_execution_mode": execution_mode,
                "reactive_kernel_mode": "single_pass",
                "reactive_runtime": runtime,
                "reactive_gil_policy": gil_policy,
                "command_effective_phase": "next_bar",
                "event_clock_contract": clock.to_metadata(),
                "execution_contract_id": clock.contract_id,
                "prepared_market_window": {
                    "start_bar": window_start,
                    "end_bar": window_end,
                    "bar_coordinate": "absolute_prepared_market",
                },
                "strategy_boundary": strategy_boundary,
                "strategy_context_requirements": asdict(strategy_adapter.requirements),
                "execution_plan_fingerprint": execution_plan.plan_fingerprint,
                "strategy_projection_fingerprint": execution_plan.projection_fingerprint,
                "state_owner": "rust",
                "authoritative_mutable_state_count": 1,
                "python_shadow_accounting": False,
                "single_pass_accounting_source": "rust_full_session",
                "single_pass_replay_certified": False,
                "static_replay_available": bool(plan.keep_command_tape),
                "emitted_command_tape": emitted_tape,
                "emitted_command_tape_retained": bool(plan.keep_command_tape),
                "emitted_command_count": int(runtime_metadata["command_rows"]),
                "emitted_executable_command_count": int(
                    runtime_metadata["command_rows"]
                    - np.count_nonzero(payload["command_outside_tape"])
                    - np.count_nonzero(payload.get("command_invalidated", ()))
                ),
                "ignored_commands_after_end": int(np.count_nonzero(payload["command_outside_tape"])),
                "invalidated_command_count": int(
                    np.count_nonzero(payload.get("command_invalidated", ()))
                ),
                "quantity_constraints": constraints.as_dict(),
                "quantity_preflight": {
                    "changed_count": int(runtime_metadata["command_rows_quantized"]),
                    "dropped_count": int(runtime_metadata["command_rows_dropped"]),
                    "dropped_orders": (),
                },
                "active_orders": terminal_active,
                "order_events": order_events,
                "event_ledger": {
                    "bar": audit.event_bar,
                    "kind": audit.event_kind,
                    "status": audit.event_status,
                    "order_id": audit.event_order_id,
                    "target_id": audit.event_target_id,
                },
                "reactive_numeric_observability": runtime_metadata,
                "observability": {
                    "schema_version": "phase63-reactive-coruntime-v1",
                    "market_prepare_ns": int(market_prepare_ns),
                    "strategy_prepare_ns": int(strategy_prepare_ns),
                    "planning_ns": int(planning_ns),
                    "engine_prepare_ns": int(engine_prepare_ns),
                    "command_compile_ns": int(runtime_metadata["command_ingest_ns"]),
                    "engine_run_ns": int(runtime_metadata["engine_ns"]),
                    "result_adapt_ns": 0,
                    "report_build_ns": 0,
                    "oracle_verify_ns": 0,
                    "total_ns": 0,
                },
                **self._backend_selection_metadata(),
            },
        )
        result.metadata["observability"]["result_adapt_ns"] = int(
            perf_counter_ns() - result_adapt_started_ns
        )
        result.metadata["observability"]["total_ns"] = int(perf_counter_ns() - run_started_ns)
        if report_level == "audit" and sink == "memory":
            self._attach_reactive_accounting_trace(
                result,
                contract_sizes=contract_sizes,
            )
        return result

    def _run_reactive_numeric_coruntime_score(
        self,
        *,
        idx: pd.DatetimeIndex,
        strategy,
        strategy_adapter: PreparedStrategyAdapter,
        symbol_list: List[str],
        market_arrays: PreparedMarketArrays,
        opens_arr: np.ndarray,
        volumes_arr: np.ndarray,
        constraints,
        contract_sizes: np.ndarray,
        leverages: np.ndarray,
        fee_rates: np.ndarray,
        clock: EventClockContract,
        score_requirements: NativeEventScoreRequirements,
        runtime: str,
        gil_policy: str,
        execution_plan,
        trading_days: int,
        strategy_prepare_ns: int,
        planning_ns: int,
        market_prepare_ns: int,
        run_started_ns: int,
        start_bar: int,
        end_bar: int,
        prepared_market_cache_key: tuple[str, ...] | None = None,
    ) -> NativeEventScalarScoreResult:
        """Run R1/R2/R3 with O(symbols) scalar retention only.

        This is the prepared optimization boundary.  It deliberately cannot
        produce a public report result: any caller needing an equity path,
        order ledger, or callback trace must use ``run_strategy`` and the
        existing cold-path adapter.
        """

        runner, engine_prepare_ns = self._prepare_reactive_numeric_coruntime(
            idx=idx,
            symbol_list=symbol_list,
            market_arrays=market_arrays,
            opens_arr=opens_arr,
            volumes_arr=volumes_arr,
            constraints=constraints,
            contract_sizes=contract_sizes,
            leverages=leverages,
            fee_rates=fee_rates,
            clock=clock,
            requirements=strategy_adapter.requirements,
            retain_fills=False,
            retain_events=False,
            runtime=runtime,
            scalar_score=True,
            score_trading_days=int(trading_days),
            _prepared_market_cache_key=prepared_market_cache_key,
        )
        try:
            payload = runner.run_scalar_window(
                strategy,
                start_bar=int(start_bar),
                end_bar=int(end_bar),
                gil_policy=gil_policy,
                runtime=runtime,
            )
        except Exception as exc:
            callback = runner.last_callback_name or "reactive_numeric"
            bar = runner.last_callback_bar
            if callback != "reactive_numeric" and 0 <= bar < len(idx):
                raise NativeEventStrategyError(
                    callback,
                    bar,
                    idx[bar],
                    exc,
                    strategy_id=strategy_adapter.strategy_id,
                ) from exc
            raise

        metric_fields = {
            "initial_capital": "score_initial_capital",
            "final_equity": "score_final_equity",
            "total_return_pct": "score_total_return_pct",
            "cagr_pct": "score_cagr_pct",
            "sharpe": "score_sharpe",
            "sortino": "score_sortino",
            "calmar": "score_calmar",
            "omega": "score_omega",
            "max_drawdown_pct": "score_max_drawdown_pct",
            "avg_drawdown_pct": "score_avg_drawdown_pct",
            "max_dd_duration_days": "score_max_dd_duration_days",
            "avg_dd_duration_days": "score_avg_dd_duration_days",
            "profit_factor": "score_profit_factor",
            "long_hitrate_pct": "score_long_hitrate_pct",
            "short_hitrate_pct": "score_short_hitrate_pct",
            "avg_win_pct": "score_avg_win_pct",
            "avg_loss_pct": "score_avg_loss_pct",
            "expectancy_pct": "score_expectancy_pct",
            "num_trades": "score_num_trades",
            "max_initial_margin": "score_max_initial_margin",
            "max_maintenance_margin": "score_max_maintenance_margin",
        }
        metrics = {
            name: int(payload[source]) if name.endswith("_days") or name == "num_trades" else float(payload[source])
            for name, source in metric_fields.items()
        }
        metrics.update(
            {
                "liquidated": bool(payload["liquidated"]),
                "total_fee": float(payload["total_fee"]),
                "total_funding": float(payload["total_funding"]),
                "total_turnover": float(payload["total_turnover"]),
            }
        )
        lifecycle_counters = {
            "fill_count": int(payload["fill_count"]),
            "event_count": int(payload["event_count"]),
            "rejected_count": int(payload["rejected_count"]),
            "canceled_count": int(payload["canceled_count"]),
        }
        observability = {
            "schema_version": "phase75-reactive-scalar-v1",
            "runtime_class": str(payload["runtime_class"]),
            "native_entry_calls": int(payload["native_entry_calls"]),
            "bars_processed": int(payload["bars_processed"]),
            "python_callback_calls": int(payload["python_callback_calls"]),
            "callback_binding_mode": str(
                payload.get("callback_binding_mode", "dynamic_compatibility_v1")
            ),
            "callback_plan_compile_ns": int(payload.get("callback_plan_compile_ns", 0)),
            "callback_lookup_ns": int(payload.get("callback_lookup_ns", 0)),
            "callback_dynamic_lookup_count": int(payload.get("callback_dynamic_lookup_count", 0)),
            "callback_plan_compile_lookup_count": int(
                payload.get("callback_plan_compile_lookup_count", 0)
            ),
            "gil_acquisitions": int(payload["gil_acquisitions"]),
            "gil_policy": str(payload["gil_policy"]),
            "context_projection_copy_bytes": int(payload["context_copy_bytes"]),
            "context_projection_count": int(payload.get("context_projection_count", 0)),
            "context_getter_calls": int(payload.get("context_getter_calls", 0)),
            "wake_observation_refreshes": int(payload.get("wake_observation_refreshes", 0)),
            "wake_observation_buffer_allocations": int(
                payload.get("wake_observation_buffer_allocations", 0)
            ),
            "native_gap_runs": int(payload.get("native_gap_runs", 0)),
            "native_gap_bars": int(payload.get("native_gap_bars", 0)),
            "native_cancellation_checks": int(payload.get("native_cancellation_checks", 0)),
            "native_deadline_checks": int(payload.get("native_deadline_checks", 0)),
            "command_ingest_copy_bytes": int(payload["command_ingest_bytes"]),
            "command_rows": int(payload["command_rows"]),
            "command_rows_dropped": int(payload["command_rows_dropped"]),
            "command_rows_quantized": int(payload["command_rows_quantized"]),
            "command_writer_calls": int(payload.get("command_writer_calls", 0)),
            "command_callbacks_completed": int(payload.get("command_callbacks_completed", 0)),
            "command_staged_rows_discarded": int(
                payload.get("command_staged_rows_discarded", 0)
            ),
            "callback_state_dirty": bool(payload.get("callback_state_dirty", False)),
            "callback_ns": int(payload["python_callback_ns"]),
            "context_projection_ns": int(payload["context_projection_ns"]),
            "command_ingest_ns": int(payload["command_ingest_ns"]),
            "engine_ns": int(payload["engine_ns"]),
            "result_materialization_ns": int(payload["result_materialization_ns"]),
            "retention": {
                "account_paths": bool(payload["retention_account_paths"]),
                "command_rows": bool(payload["retention_command_rows"]),
                "callback_trace": bool(payload["retention_callback_trace"]),
                "terminal_active_orders": bool(payload["retention_terminal_active_orders"]),
            },
        }
        metadata = {
            "backend": "native_event",
            "engine": _event_engine_name(
                clock,
                {
                    "numeric_every_bar_v1": "reactive_numeric_scalar_r1",
                    "numeric_sparse_wake_v1": "reactive_sparse_scalar_r2",
                    "numeric_block_intent_v1": "reactive_block_scalar_r3",
                }[runtime],
            ),
            "report_level": "score",
            "score_scalar": True,
            "score_direct_arrays": False,
            "score_pandas_materialized": False,
            "score_full_ledgers_materialized": False,
            "score_primitive_order_state": True,
            "score_retained_paths": {
                "equity_path": False,
                "pos_path": False,
                "fee_path": False,
                "funding_path": False,
                "initial_margin_path": False,
                "maintenance_margin_path": False,
            },
            "score_requirements": asdict(score_requirements),
            "trading_days": int(trading_days),
            "lifecycle_counters": lifecycle_counters,
            "total_fee": float(payload["total_fee"]),
            "total_funding": float(payload["total_funding"]),
            "total_turnover": float(payload["total_turnover"]),
            "reactive_runtime": runtime,
            "reactive_gil_policy": gil_policy,
            "reactive_kernel_mode": "single_pass",
            "command_effective_phase": "next_bar",
            "event_clock_contract": clock.to_metadata(),
            "execution_contract_id": clock.contract_id,
            "window_start_bar": int(start_bar),
            "window_end_bar": int(end_bar),
            "strategy_context_requirements": asdict(strategy_adapter.requirements),
            "execution_plan_fingerprint": execution_plan.plan_fingerprint,
            "strategy_projection_fingerprint": execution_plan.projection_fingerprint,
            "state_owner": "rust",
            "authoritative_mutable_state_count": 1,
            "python_shadow_accounting": False,
            "single_pass_accounting_source": "rust_full_session",
            "reactive_numeric_observability": observability,
            "observability": {
                "schema_version": "phase75-reactive-scalar-v1",
                "market_prepare_ns": int(market_prepare_ns),
                "strategy_prepare_ns": int(strategy_prepare_ns),
                "planning_ns": int(planning_ns),
                "engine_prepare_ns": int(engine_prepare_ns),
                "command_compile_ns": int(payload["command_ingest_ns"]),
                "engine_run_ns": int(payload["engine_ns"]),
                "result_adapt_ns": int(payload["result_materialization_ns"]),
                "report_build_ns": 0,
                "oracle_verify_ns": 0,
                "total_ns": int(perf_counter_ns() - run_started_ns),
            },
            **self._backend_selection_metadata(),
        }
        return NativeEventScalarScoreResult(
            final_equity=float(payload["final_equity"]),
            final_positions=np.ascontiguousarray(payload["final_positions"], dtype=np.float64).copy(),
            fill_count=int(payload["fill_count"]),
            rejection_count=int(payload["rejected_count"]),
            cancellation_count=int(payload["canceled_count"]),
            liquidated=bool(payload["liquidated"]),
            liquidation_bar=int(payload["liquidation_bar"]),
            metrics=metrics,
            metadata=metadata,
        )

    def _create_reactive_session(
        self,
        *,
        backend_selection: NativeEventBackendSelection,
        **kwargs,
    ) -> _NativeEventReactiveSession | RustReactiveSessionAdapter:
        """Create the selected reactive session without changing endpoint APIs.

        Rust's per-bar adapter remains a correctness/debug path. Unsupported
        execution semantics fail explicitly under backend='rust' rather than
        silently switching domain behavior.
        """
        if self.config.chronology is not None:
            kwargs.setdefault("chronology", self.config.chronology)
        if self.config.account.liquidation_execution is not None:
            kwargs['liquidation_execution'] = self.config.account.liquidation_execution
        capture_outcomes = kwargs.pop("capture_executed_outcomes", False)
        self._require_ambiguity_route(backend_selection)
        if backend_selection.resolved == "rust":
            kwargs["capture_executed_outcomes"] = capture_outcomes
            kwargs["executed_outcome_currency"] = self.config.account.base_currency
            kwargs["native_order_ambiguity_capture_limit"] = self.config.native_order_ambiguity_capture_limit
            key = self._reactive_market_cache_key(kwargs)
            cached_core = self._rust_prepared_market_cores.get(key)
            kwargs["prepared_market_core"] = cached_core
            session = RustReactiveSessionAdapter(**kwargs)
            prepared_core = getattr(session, "prepared_market_core", None)
            if cached_core is None and prepared_core is not None:
                self._rust_prepared_market_cores.put(
                    key,
                    prepared_core,
                    size_bytes=self._reactive_market_bytes(kwargs),
                )
            return session
        session = _NativeEventReactiveSession(**kwargs)
        from .bar_outcome_binding import initialize_python_capture
        initialize_python_capture(session, requested=capture_outcomes, currency=self.config.account.base_currency)
        return session

    def _backend_selection_metadata(
        self,
        selection: Optional[NativeEventBackendSelection] = None,
    ) -> dict:
        """Return one immutable routing decision as result provenance.

        Callback execution keeps the backend-wide compatibility selection. A
        static tape can resolve more precisely after its clock, bar count,
        symbol count, and output profile are known, so callers may supply that
        per-run selection instead.
        """

        selection = self._backend_selection if selection is None else selection
        from ..core.order_ambiguity import native_order_ambiguity_request_metadata
        from ..core.ohlcv_sequence_notice import sequence_assumptions
        return {
            "ohlcv_execution_assumptions_v1": sequence_assumptions(selection.promotion.execution_contract_id,
                path=None if self.config.chronology is None else self.config.chronology.path),
            "native_event_backend_requested": selection.requested,
            "native_event_backend_resolved": selection.resolved,
            "native_event_rust_available": bool(selection.extension.available),
            "native_event_rust_compatible": bool(selection.extension.compatible),
            "native_event_rust_capabilities": dict(selection.extension.capabilities),
            "native_event_rust_canonical_capabilities": dict(selection.extension.canonical_capabilities),
            "native_event_rust_semantic_descriptor": dict(selection.extension.semantic_descriptor),
            "native_event_rust_fallback_reason": selection.extension.reason,
            "native_event_promotion_v1": selection.promotion.to_dict(),
            "prepared_market_cache": self._rust_prepared_market_cores.diagnostics,
            "runtime_governance_v1": self.runtime_diagnostics,
            **native_order_ambiguity_request_metadata(self.config.native_order_ambiguity_capture_limit),
        }

    def clear_prepared_caches(self) -> None:
        """Release backend-owned prepared objects without mutating results."""

        self._rust_prepared_market_cores.clear()

    def prepare_market_arrays(
        self,
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        closes: Dict[str, pd.Series],
        highs: Optional[Dict[str, pd.Series]] = None,
        lows: Optional[Dict[str, pd.Series]] = None,
        funding_rate: Optional[Union[float, pd.Series, Dict]] = None,
        symbols: Optional[Sequence[str]] = None,
        *,
        _funding_frames=None,
    ) -> PreparedMarketArrays:
        """
        Normalize OHLC/funding inputs into immutable ndarray-backed market arrays.

        This helper is intended for higher-level optimizers and WFO loops that
        replay many order packages over the same market tape. The returned
        object carries a datetime/symbol signature and `run_orders` rejects it
        if reused against a different index or symbol layout.
        """
        idx = validate_datetime(datetime_index)
        symbol_list = list(symbols) if symbols is not None else list(closes.keys())
        from ..preparation.native_event import build_event_market_with_funding

        prepared = build_event_market_with_funding(
            symbol_list, idx, closes, highs, lows, funding_rate=funding_rate,
            use_funding=self.config.use_funding, funding_frames=_funding_frames,
        )
        native_bytes = sum(
            int(value.nbytes)
            for value in (
                prepared.highs,
                prepared.lows,
                prepared.closes,
                prepared.funding,
                prepared.is_funding_bar,
                prepared.observed_close,
                prepared.observed_hlc,
            )
            if value is not None
        )
        self.config.runtime_budget.require_preflight(
            bars=len(idx),
            workers=1,
            native_memory_bytes=native_bytes,
        )
        return prepared

    def _bind_raw_prepared_market(self, market, idx, symbols, closes, highs, lows, funding_rate):
        from ..preparation.native_event import _requested_funding_mask, build_event_market_with_funding

        if not closes:
            funding, events = None, None
            if funding_rate is not None:
                effective = funding_rate if self.config.use_funding else 0.0
                funding = prepare_funding(effective, symbols, idx)
                events, _ = _requested_funding_mask(effective, symbols, idx)
            require_matching_prepared_overlay(
                market, highs=highs, lows=lows, funding=funding, funding_event_mask=events,
            )
            return
        observed = build_event_market_with_funding(
            symbols, idx, closes, highs, lows, funding_rate=funding_rate, use_funding=self.config.use_funding,
        )
        require_matching_prepared_market(
            market, observed, highs=highs is not None, lows=lows is not None, funding=funding_rate is not None,
        )

    def prepare_rust_batched_runner(
        self,
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        closes: Dict[str, pd.Series],
        highs: Optional[Dict[str, pd.Series]] = None,
        lows: Optional[Dict[str, pd.Series]] = None,
        opens: Optional[Dict[str, pd.Series]] = None,
        funding_rate: Union[float, pd.Series, Dict] = 0.0,
        *,
        symbols: Optional[Sequence[str]] = None,
        contract_size: float = 1.0,
        leverage: Optional[float] = None,
        fee_rate: Optional[float] = None,
        initial_capital: Optional[float] = None,
        maintenance_ratio: Optional[float] = None,
        slippage: Optional[float] = None,
        execution_contract: Optional[Union[str, EventClockContract]] = None,
        prepared_market_core=None,
    ) -> RustFullRunner:
        """Prepare the explicit experimental Rust full-tape runner.

        This helper does not change endpoint defaults and never accepts a
        Python strategy callback. Callers compile a static ``OrderCommand``
        tape once and pass it to the typed score/compact/audit runner. ABI 0.5
        is the default; ``native_static_abi='0.4_compat'`` remains an explicit
        rollback setting inherited from this backend configuration.
        Explicit market-core reuse requires a core from this backend's
        cache with the same observed market and symbol order.
        """
        if self.config.execution.min_order_notional > 0.0:
            raise NotImplementedError("prepared batched runner cannot enforce min_order_notional; use run_order_commands with constraints")
        idx = validate_datetime(datetime_index)
        clock = require_active_event_clock_contract(execution_contract or self.config.execution_contract)
        if clock.contract_id in CHRONOLOGICAL_CONTRACT_IDS:
            raise NotImplementedError("Rust batched execution does not yet implement chronological V4")
        symbol_list = list(symbols) if symbols is not None else list(closes.keys())
        market_arrays = self.prepare_market_arrays(
            datetime_index=idx,
            closes=closes,
            highs=highs,
            lows=lows,
            funding_rate=funding_rate if self.config.use_funding else 0.0,
            symbols=symbol_list,
        )
        if opens is None:
            opens_arr = np.ascontiguousarray(market_arrays.closes, dtype=np.float64)
        else:
            open_map = align_series(opens, symbol_list, idx)
            opens_arr = np.ascontiguousarray(
                np.column_stack([open_map[symbol].to_numpy(dtype=np.float64) for symbol in symbol_list])
            )
        configured_fee = self.config.fee_rate
        return RustFullRunner(
            idx=idx,
            symbols=symbol_list,
            market_arrays=market_arrays,
            contract_sizes=self._per_symbol_array(contract_size, symbol_list, default=1.0, positive=True),
            leverages=self._per_symbol_array(
                self.config.account.leverage if leverage is None else leverage,
                symbol_list,
                default=self.config.account.leverage,
                positive=True,
            ),
            fee_rates=self._per_symbol_array(configured_fee if fee_rate is None else fee_rate, symbol_list, default=0.0),
            initial_capital=float(
                self.config.account.initial_capital if initial_capital is None else initial_capital
            ),
            maintenance_ratio=float(
                self.config.account.maintenance_ratio if maintenance_ratio is None else maintenance_ratio
            ),
            slippage=float(self.config.execution.slippage_rate if slippage is None else slippage),
            use_funding=bool(self.config.use_funding),
            opens_arr=opens_arr,
            event_contract=clock,
            prepared_market_core=prepared_market_core,
            _prepared_market_cache=self._rust_prepared_market_cores,
            native_static_abi=self.config.native_static_abi,
            native_order_ambiguity_capture_limit=self.config.native_order_ambiguity_capture_limit,
        )

    def prepare_native_strategy_ir(
        self,
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        closes: Dict[str, pd.Series],
        program,
        highs: Optional[Dict[str, pd.Series]] = None,
        lows: Optional[Dict[str, pd.Series]] = None,
        opens: Optional[Dict[str, pd.Series]] = None,
        funding_rate: Union[float, pd.Series, Dict] = 0.0,
        *,
        symbols: Optional[Sequence[str]] = None,
        contract_size: Union[float, Dict[str, float]] = 1.0,
        leverage: Optional[Union[float, Dict[str, float]]] = None,
        fee_rate: Optional[Union[float, Dict[str, float]]] = None,
        execution_contract: Optional[Union[str, EventClockContract]] = None,
        market_arrays: Optional[PreparedMarketArrays] = None,
        prepared_opens_arr: Optional[np.ndarray] = None,
    ):
        """Prepare the stable bounded Native-IR facade over one market tape.

        The strategy program is declarative, not a Python callback.  The
        returned runner resolves ``auto`` through the Stage-B product policy on
        every output profile: certified medium/large IR work uses one Rust run
        or batch boundary; unsupported/small/native-unavailable work remains
        on the canonical Python command-tape route with explicit provenance.

        ``market_arrays`` and ``prepared_opens_arr`` let WFO/service code reuse
        immutable normalized data. They are validated against the same index
        and symbol layout and are never copied per scenario.
        """

        self._reject_ambiguity_route("Native-IR")
        if require_active_event_clock_contract(execution_contract or self.config.execution_contract).contract_id in CHRONOLOGICAL_CONTRACT_IDS:
            raise NotImplementedError("Native-IR execution does not yet implement chronological V4")
        from .native_strategy_ir import NativeIRExecutionRunner
        from ..strategies.native_ir import NativeStrategyIR

        if not isinstance(program, NativeStrategyIR):
            raise TypeError("program must be a NativeStrategyIR")
        if self.config.execution.min_order_notional > 0.0:
            raise NotImplementedError("native IR runner cannot enforce min_order_notional; use run_order_commands with constraints")
        idx = validate_datetime(datetime_index)
        symbol_list = list(symbols) if symbols is not None else list(closes.keys())
        if not symbol_list:
            raise ValueError("native IR preparation requires at least one symbol")
        if int(program.symbol_id) >= len(symbol_list) or symbol_list[int(program.symbol_id)] != program.symbol:
            raise ValueError("NativeStrategyIR symbol/symbol_id must match the prepared symbol order")
        clock = require_active_event_clock_contract(execution_contract or self.config.execution_contract)
        if market_arrays is None:
            market_arrays = self.prepare_market_arrays(
                datetime_index=idx,
                closes=closes,
                highs=highs,
                lows=lows,
                funding_rate=funding_rate if self.config.use_funding else 0.0,
                symbols=symbol_list,
            )
        elif market_arrays.signature != self._market_signature(idx, symbol_list):
            raise ValueError("prepared market arrays do not match native IR datetime_index/symbols")
        if prepared_opens_arr is not None:
            opens_arr = np.ascontiguousarray(np.asarray(prepared_opens_arr, dtype=np.float64))
            if opens_arr.shape != market_arrays.closes.shape:
                raise ValueError("prepared native IR open prices do not match the market shape")
        elif opens is None:
            opens_arr = np.ascontiguousarray(market_arrays.closes, dtype=np.float64)
        else:
            open_map = align_series(opens, symbol_list, idx)
            opens_arr = np.ascontiguousarray(
                np.column_stack([open_map[symbol].to_numpy(dtype=np.float64) for symbol in symbol_list])
            )
        configured_fee = self.config.fee_rate if fee_rate is None else fee_rate
        return NativeIRExecutionRunner(
            backend=self,
            program=program,
            datetime_index=idx,
            symbols=symbol_list,
            market_arrays=market_arrays,
            opens_arr=opens_arr,
            contract_sizes=self._per_symbol_array(contract_size, symbol_list, default=1.0, positive=True),
            leverages=self._per_symbol_array(
                self.config.account.leverage if leverage is None else leverage,
                symbol_list,
                default=self.config.account.leverage,
                positive=True,
            ),
            fee_rates=self._per_symbol_array(configured_fee, symbol_list, default=0.0),
            execution_contract=clock,
        )

    @staticmethod
    def compile_orders(
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        orders: Sequence[OrderIntent],
        symbols: Optional[Sequence[str]] = None,
    ) -> CompiledOrderArrays:
        """
        Compile explicit `OrderIntent` objects into contiguous kernel arrays.

        Use this when the same order package is replayed against the same
        market tape. If `symbols` is omitted it is inferred from first
        occurrence in the order sequence, which is convenient for standalone
        simulations; passing the exact market symbol order is safer for
        multi-symbol portfolio and arbitrage packages.
        """
        idx = validate_datetime(datetime_index)
        symbol_list = list(symbols) if symbols is not None else list(dict.fromkeys(order.symbol for order in orders))
        return compile_order_intents(idx=idx, orders=orders, symbol_to_col={s: j for j, s in enumerate(symbol_list)})

    @staticmethod
    def compile_order_commands(
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        commands: Sequence[OrderCommand],
        symbols: Optional[Sequence[str]] = None,
    ) -> CompiledOrderCommandArrays:
        """
        Compile lifecycle commands for the native-event v2 contract.

        Phase 30A exposes this helper for adapters and strategy services. It
        does not route commands into the v1 matching kernel; the v2 lifecycle
        kernel is a later phase.
        """
        idx = validate_datetime(datetime_index)
        if symbols is None:
            symbol_list = list(dict.fromkeys(command.symbol for command in commands if command.symbol is not None))
        else:
            symbol_list = list(symbols)
        return compile_order_commands(
            idx=idx,
            commands=commands,
            symbol_to_col={s: j for j, s in enumerate(symbol_list)},
        )

    def run_order_commands(
        self,
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        commands: Sequence[OrderCommand],
        closes: Dict[str, pd.Series],
        highs: Optional[Dict[str, pd.Series]] = None,
        lows: Optional[Dict[str, pd.Series]] = None,
        funding_rate: Optional[Union[float, pd.Series, Dict]] = None,
        contract_size: Union[float, Dict[str, float]] = 1.0,
        leverage: Optional[Union[float, Dict[str, float]]] = None,
        fee_rate: Optional[Union[float, Dict[str, float]]] = None,
        symbols: Optional[List[str]] = None,
        market_arrays: Optional[PreparedMarketArrays] = None,
        compiled_commands: Optional[CompiledOrderCommandArrays] = None,
        instruments: Optional[Union[Dict[str, InstrumentSpec], List[InstrumentSpec]]] = None,
        qty_step: Optional[Union[float, Dict[str, float]]] = None,
        lot_size: Optional[Union[float, Dict[str, float]]] = None,
        slot_size: Optional[Union[float, Dict[str, float]]] = None,
        min_qty: Optional[Union[float, Dict[str, float]]] = None,
        min_notional: Optional[Union[float, Dict[str, float]]] = None,
        report_level: Optional[str] = None,
        audit_sink: Optional[str] = None,
        audit_sink_path: Optional[str] = None,
        opens: Optional[Dict[str, pd.Series]] = None,
        _prepared_opens_arr: Optional[np.ndarray] = None,
        _prepared_contract_sizes: Optional[np.ndarray] = None,
        _prepared_tick_sizes: Optional[np.ndarray] = None,
        _prepared_leverages: Optional[np.ndarray] = None,
        _prepared_fee_rates: Optional[np.ndarray] = None,
        _prepared_quantity_constraints=None,
        execution_contract: Optional[Union[str, EventClockContract, ChronologicalOHLCV1]] = None,
        diagnostics_enabled: Optional[bool] = None,
        _force_python_backend: bool = False,
    ) -> BacktestResultV2:
        """
        Execute `OrderCommand` tapes under their explicit lifecycle contract.

        This is intentionally opt-in. Existing `run_orders(OrderIntent...)`
        remains routed to event v1 until endpoint parity is promoted in a later
        phase.
        """
        diagnostics_requested = self.config.diagnostics if diagnostics_enabled is None else bool(diagnostics_enabled)
        total_started_ns = perf_counter_ns() if diagnostics_requested else 0
        self._runtime_safe_point()
        from ..core.owned_protection import expand_owned_brackets
        commands=expand_owned_brackets(commands)
        command_rows = tuple(commands)
        self._runtime_limit("max_commands", len(command_rows), "MAX_COMMANDS")
        order_rows = sum(
            command.action in (OrderAction.PLACE, OrderAction.REPLACE)
            for command in command_rows
        )
        self._runtime_limit("max_orders", order_rows, "MAX_ORDERS")
        # A static order can fill at most once in the currently certified
        # no-partial-fill contract, so this is an exact admission upper bound.
        chronology=execution_contract or self.config.chronology
        fill_bound=(order_rows*max(0,len(datetime_index)-1) if isinstance(chronology,ChronologicalOHLCV1)
                    and chronology.fill_capacity is not None else order_rows)
        self._runtime_limit("max_fills", fill_bound, "MAX_FILLS")
        idx = validate_datetime(datetime_index)
        if len(idx) == 0:
            raise ValueError("native-event command execution requires at least one market bar")
        prepared_bytes = 0
        if market_arrays is not None:
            prepared_bytes = int(
                sum(
                    int(getattr(value, "nbytes", 0))
                    for value in (
                        market_arrays.idx.asi8,
                        market_arrays.highs,
                        market_arrays.lows,
                        market_arrays.closes,
                        market_arrays.funding,
                        market_arrays.is_funding_bar,
                        market_arrays.observed_close,
                        market_arrays.observed_hlc,
                    )
                )
            )
        try:
            self.config.runtime_budget.require_preflight(
                bars=len(idx),
                workers=1,
                native_memory_bytes=prepared_bytes,
            )
        except RuntimeBudgetError:
            self._runtime_telemetry.increment("budget_rejections")
            raise
        clock = require_active_event_clock_contract(execution_contract or self.config.execution_contract)
        chronology = execution_contract if isinstance(execution_contract, ChronologicalOHLCV1) else self.config.chronology
        from ..core.order_group_policy import validate_fill_group_commands
        validate_fill_group_commands(command_rows,chronology,self.config.native_backend,self.config.reactive_runtime)
        if clock.contract_id in CHRONOLOGICAL_CONTRACT_IDS:
            if chronology is None:
                raise ValueError("V4 requires a ChronologicalOHLCV1 request")
            requested = str(self.config.native_backend or os.environ.get("QUANTBT_NATIVE_BACKEND", "auto")).lower().strip()
            if requested == "replay_certified":
                raise NotImplementedError("chronological V4 does not support replay-certified execution")
        elif chronology is not None:
            raise ValueError("chronological profile cannot execute with a legacy clock override")
        if _prepared_quantity_constraints is not None:
            if chronology is None or not isinstance(_prepared_quantity_constraints, QuantityConstraints):
                raise ValueError("prepared chronology constraints require V4 and QuantityConstraints")
        requested_report_level = self.config.report_level if report_level is None else report_level
        level = _normalize_native_event_report_level(requested_report_level)
        plan = _native_event_artifact_plan(level)
        sink = self.config.audit_sink if audit_sink is None else _normalize_native_event_audit_sink(audit_sink)
        sink_path = self.config.audit_sink_path if audit_sink_path is None else audit_sink_path
        if symbols is None:
            symbol_list = list(market_arrays.symbols if market_arrays is not None and not closes else closes)
        else:
            symbol_list = list(symbols)

        prepared_instrument_arrays = (
            _prepared_contract_sizes,
            _prepared_leverages,
            _prepared_fee_rates,
        )
        if any(value is not None for value in prepared_instrument_arrays) and not all(
            value is not None for value in prepared_instrument_arrays
        ):
            raise ValueError(
                "prepared contract_sizes, leverages, and fee_rates must be supplied together"
            )
        if _prepared_contract_sizes is not None:
            def _prepared_per_symbol(values: np.ndarray, label: str) -> np.ndarray:
                array = np.asarray(values, dtype=np.float64)
                if array.shape != (len(symbol_list),) or not array.flags.c_contiguous:
                    raise ValueError(
                        f"prepared {label} must be a contiguous array with one value per symbol"
                    )
                if not bool(np.isfinite(array).all()) or bool((array < 0.0).any()):
                    raise ValueError(f"prepared {label} must be finite and non-negative")
                return array

            contract_sizes = _prepared_per_symbol(_prepared_contract_sizes, "contract_sizes")
            leverages = _prepared_per_symbol(_prepared_leverages, "leverages")
            fee_rates = _prepared_per_symbol(_prepared_fee_rates, "fee_rates")
            if bool((contract_sizes <= 0.0).any()) or bool((leverages <= 0.0).any()):
                raise ValueError("prepared contract_sizes and leverages must be > 0")
        else:
            contract_sizes = self._per_symbol_array(contract_size, symbol_list, default=1.0, positive=True)
            leverages = self._per_symbol_array(
                self.config.account.leverage if leverage is None else leverage,
                symbol_list,
                default=self.config.account.leverage,
                positive=True,
            )
            configured_fee = self.config.fee_rate if fee_rate is None else fee_rate
            fee_rates = self._per_symbol_array(configured_fee, symbol_list, default=0.0)

        if chronology is not None and (market_arrays is None
                                      or (_prepared_opens_arr is None and closes and highs and lows)):
            chronology.validate_source(idx, symbol_list, closes, highs, lows, opens)
        bind_raw_market = market_arrays is not None and _prepared_opens_arr is None
        if market_arrays is None:
            market_arrays = self.prepare_market_arrays(
                datetime_index=idx,
                closes=closes,
                highs=highs,
                lows=lows,
                funding_rate=0.0 if funding_rate is None else funding_rate,
                symbols=symbol_list,
            )
        elif market_arrays.signature != self._market_signature(idx, symbol_list):
            raise ValueError("prepared market arrays do not match datetime_index/symbols")
        if chronology is not None and market_arrays is not None and _prepared_opens_arr is None:
            chronology.validate_open_source(idx, symbol_list, opens)
        if _prepared_opens_arr is not None:
            opens_arr = np.asarray(_prepared_opens_arr, dtype=np.float64)
            if opens_arr.shape != market_arrays.closes.shape or not opens_arr.flags.c_contiguous:
                raise ValueError("prepared open prices must be contiguous and match prepared market shape")
        elif opens is None:
            if clock.contract_id in CHRONOLOGICAL_CONTRACT_IDS:
                raise ValueError(
                    f"{clock.contract_id} requires explicit open prices; "
                    "pass opens={symbol: series} or use an endpoint DataFrame with an open column"
                )
            opens_arr = np.ascontiguousarray(market_arrays.closes, dtype=np.float64)
        else:
            open_map = align_series(opens, symbol_list, idx)
            opens_arr = np.ascontiguousarray(
                np.column_stack([open_map[symbol].to_numpy(dtype=np.float64) for symbol in symbol_list])
            )
        prepare_finished_ns = perf_counter_ns() if diagnostics_requested else 0

        constraints = _prepared_quantity_constraints or self._quantity_constraints(
            symbol_list,
            instruments=instruments,
            qty_step=qty_step,
            lot_size=lot_size,
            slot_size=slot_size,
            min_qty=min_qty,
            min_notional=min_notional,
        )
        if _prepared_quantity_constraints is not None:
            constraints = replace(constraints, min_notional=np.maximum(
                constraints.min_notional, self.config.execution.min_order_notional))
        if chronology is not None:
            chronology.validate_market(idx, market_arrays, opens_arr)
            if tuple(constraints.symbols) != tuple(symbol_list):
                raise ValueError("prepared quantity constraints do not match chronological symbols")
            for values in (constraints.qty_step, constraints.min_qty, constraints.min_notional):
                if np.shape(values) != (len(symbol_list),) or not np.isfinite(values).all() or np.any(values < 0):
                    raise ValueError("chronological quantity constraints require aligned finite nonnegative values")
        from ..core.venue_command import VenueExecutionCheck
        VenueExecutionCheck(idx, chronology, self.config.account, self.config.execution,
                            symbol_list, contract_sizes, constraints, ticks=_prepared_tick_sizes,
                            instruments=instruments).validate(command_rows)
        if bind_raw_market:
            self._bind_raw_prepared_market(market_arrays, idx, symbol_list, closes, highs, lows, funding_rate)

        required = {
            "native_event_v2_full_contract",
            "native_event_v2_multisymbol",
            "native_event_v2_funding",
            "native_event_v2_liquidation",
            "native_event_v2_cancel_all_oco",
            "native_event_v2_tif_expiry",
            "native_event_v2_relationships",
            "native_event_v2_quantity_preflight",
        }
        if any(command.activation_policy is not OrderActivationPolicy.IMMEDIATE for command in command_rows):
            required.add('native_event_parent_outcomes_v1')
        if chronology is not None:
            required.update(_CHRONOLOGY_RUST_CAPABILITIES)
            required.add("native_event_chronological_batch_v1")
            if requires_fok_replace_capability(command_rows):
                required.add(FOK_REPLACE_CAPABILITY)
        static_selection = resolve_native_event_backend(
            requested=self.config.native_backend,
            backend_policy=self.config.backend_policy,
            workload_id=('event_chronological_close_v5' if isinstance(chronology,CloseIngressOHLCV1)
                else "event_chronological_v4" if chronology is not None else "event_static_tape_v2_v3"),
            execution_contract_id=clock.contract_id,
            strategy_mode="static_commands",
            profile=level,
            bars=len(idx),
            symbol_count=len(symbol_list),
            required_capabilities=tuple(sorted(required)),
        )
        if not _force_python_backend:
            static_selection = self._runtime_route_selection(static_selection)
        self._require_ambiguity_route(static_selection, force_python=_force_python_backend)
        self._record_runtime_route(
            static_selection if not _force_python_backend else replace(static_selection, resolved="python")
        )
        if static_selection.resolved == "rust" and not _force_python_backend:
            status = static_selection.extension
            missing = sorted(name for name in required if not status.capabilities.get(name, False))
            if missing:
                raise NativeEventRustBackendError(
                    "native_backend='rust' requires full-contract capabilities: " + ", ".join(missing)
                )
        if compiled_commands is not None and chronology is None:
            if not isinstance(compiled_commands, CompiledOrderCommandArrays):
                raise TypeError("compiled commands require CompiledOrderCommandArrays")
            compiled_commands = require_compiled_tape_source(compiled_commands, command_rows, idx, symbol_list)

        effective_commands, quantity_preflight = self._apply_command_quantity_constraints(
            idx=idx,
            commands=command_rows,
            closes=market_arrays.closes,
            symbol_list=symbol_list,
            contract_sizes=contract_sizes,
            constraints=constraints,
            defer_notional=chronology is not None,
        )
        if quantity_preflight["changed_count"] or quantity_preflight["dropped_count"]:
            if chronology is not None:
                from ..core.order_compiler import validate_v4_effective_labels
                validate_v4_effective_labels(chronology, idx, command_rows)
            compiled_commands = None
            commands = tuple(effective_commands)
        else:
            effective_commands = tuple(commands)

        if compiled_commands is None:
            compiled_commands = self.compile_order_commands(
                datetime_index=idx,
                commands=effective_commands,
                symbols=symbol_list,
            )
        elif (
            compiled_commands.index_signature != market_arrays.signature
            or compiled_commands.symbols != tuple(symbol_list)
        ):
            raise ValueError("compiled commands do not match prepared market arrays")

        if chronology is not None:
            from .native_event_chronological_public import run_static
            return run_static(self, chronology=chronology, compiled=compiled_commands, commands=effective_commands,
                level=level, plan=plan, selection=static_selection, quantity_preflight=quantity_preflight,
                audit_sink=sink, audit_sink_path=sink_path, idx=idx, symbols=symbol_list,
                market_arrays=market_arrays, opens_arr=opens_arr, constraints=constraints,
                contract_sizes=contract_sizes, leverages=leverages, fee_rates=fee_rates)

        if static_selection.resolved == "rust" and not _force_python_backend:
            runner = RustFullRunner(
                idx=idx,
                symbols=symbol_list,
                market_arrays=market_arrays,
                contract_sizes=contract_sizes,
                leverages=leverages,
                fee_rates=fee_rates,
                initial_capital=float(self.config.account.initial_capital),
                maintenance_ratio=float(self.config.account.maintenance_ratio),
                slippage=float(self.config.execution.slippage_rate),
                use_funding=bool(self.config.use_funding),
                opens_arr=opens_arr,
                event_contract=clock,
                native_static_abi=self.config.native_static_abi,
                native_order_ambiguity_capture_limit=self.config.native_order_ambiguity_capture_limit,
            )
            engine_started_ns = perf_counter_ns() if diagnostics_requested else 0
            # A public ``score`` request still needs dense account paths for a
            # BacktestResultV2, but it must not materialize audit ledgers or
            # replay the tape. Compact is the single Rust execution pass for
            # that retention profile; standard/audit retain typed ledgers.
            rust_output_profile = "compact" if level == "score" else "audit"
            typed_native_output = None
            if runner.native_static_abi == "0.5":
                typed_native_output = runner.run_tape_typed(
                    compiled_commands,
                    profile=rust_output_profile,
                )
                if rust_output_profile == "compact":
                    audit = RustFullAuditResult.from_compact_payload(
                        typed_native_output,
                        n_bars=len(idx),
                        n_symbols=len(symbol_list),
                        id_values=tuple(compiled_commands.id_values),
                    )
                else:
                    audit = RustFullAuditResult.from_audit_payload(
                        typed_native_output,
                        n_bars=len(idx),
                        n_symbols=len(symbol_list),
                        id_values=tuple(compiled_commands.id_values),
                        command_report=_build_rust_command_intent_report(compiled_commands),
                        command_metadata={
                            command.order_id: dict(command.metadata)
                            for _, command in compiled_commands.sorted_commands
                            if command.order_id
                        },
                    )
                native_result_adapter = NativeResultV2Adapter(typed_native_output)
            elif rust_output_profile == "compact":
                compact_payload = runner.run_tape_compact(compiled_commands)
                audit = RustFullAuditResult.from_compact_payload(
                    compact_payload,
                    n_bars=len(idx),
                    n_symbols=len(symbol_list),
                    id_values=tuple(compiled_commands.id_values),
                )
            else:
                audit = runner.run_tape_audit(compiled_commands)
                native_result_adapter = None
            engine_finished_ns = perf_counter_ns() if diagnostics_requested else 0
            native_result_metadata = {}
            if typed_native_output is not None:
                header = native_result_adapter.header
                native_result_metadata = {
                    "native_result_v2": {
                        "result_version": header.result_version,
                        "run_id": header.run_id,
                        "request_fingerprint": header.request_fingerprint,
                        "template_fingerprint": header.template_fingerprint,
                        "contract_bundle_hash": header.contract_bundle_hash,
                        "terminal_fingerprint": header.terminal_fingerprint,
                        "workload_kind": header.workload_kind,
                        "runtime_class": header.runtime_class,
                        "account_authority": header.account_authority,
                        "execution_model_id": header.execution_model_id,
                        "metric_contract_version": header.metric_contract_version,
                        "output_profile": header.output_profile,
                        "detail_truncated": header.detail_truncated,
                        "retained_rows": header.retained_rows,
                        "dropped_rows": header.dropped_rows,
                    },
                    "native_metric_v2": dict(native_result_adapter.metrics),
                }
            result = audit.to_backtest_result(
                datetime_index=idx,
                closes=market_arrays.closes,
                symbols=symbol_list,
                initial_capital=float(self.config.account.initial_capital),
                leverage=float(np.mean(leverages)),
                include_audit_reports=rust_output_profile == "audit",
                order_ambiguity=runner.order_ambiguity,
                metadata={
                    **self._backend_selection_metadata(static_selection),
                    "quantity_preflight": quantity_preflight,
                    "fee_rate_oneway": self._fee_rate_metadata(fee_rates, symbol_list),
                    "slippage_bps": self.config.execution.slippage_bps,
                    "rust_contract": (
                        "native_event_v2_full_contract"
                        if clock.contract_id == EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE
                        else "native_event_v3_full_contract"
                    ),
                    "use_funding": bool(self.config.use_funding),
                    "rust_output_profile": rust_output_profile,
                    "rust_audit_replay": False,
                    "native_static_abi_requested": self.config.native_static_abi,
                    "native_static_abi_resolved": runner.native_static_abi,
                    "native_static_compatibility": runner.native_static_abi == "0.4_compat",
                    "native_static_execution_boundary_calls": 1,
                    "event_clock_contract": clock.to_metadata(),
                    "execution_contract_id": clock.contract_id,
                    **native_result_metadata,
                },
            )
            if rust_output_profile == "audit":
                self._project_rust_lifecycle_audit(
                    result=result,
                    compiled_commands=compiled_commands,
                    n_bars=len(idx),
                )
            else:
                result.metadata["command_outcome_report_v1"] = pd.DataFrame()
                result.metadata["lifecycle_event_report_v1"] = pd.DataFrame()
            result.metadata["event_phase_trace_v1"] = (
                self._build_event_phase_trace(idx, clock, int(audit.liquidation_bar), int(audit.liquidation_reason))
                if level == "audit" and sink == "memory"
                else pd.DataFrame()
            )
            if diagnostics_requested:
                report_finished_ns = perf_counter_ns()
                rust_counters = runner.cache_info()
                rust_output_bytes = sum(
                    array.nbytes
                    for array in (
                        audit.equity,
                        audit.positions,
                        audit.fees,
                        audit.turnover,
                        audit.funding,
                        audit.initial_margin,
                        audit.maintenance_margin,
                        audit.fill_bar,
                        audit.fill_price,
                        audit.event_bar,
                        audit.event_kind,
                    )
                )
                result.metadata["engine_diagnostics_v1"] = EngineDiagnosticsV1(
                    bars_processed=len(idx),
                    symbols_processed=len(symbol_list),
                    commands_processed=compiled_commands.n_commands,
                    expiry_scan_count=int(rust_counters.get("expiry_scan_count", 0)),
                    matching_scan_count=int(rust_counters.get("matching_scan_count", 0)),
                    relationship_scan_count=int(rust_counters.get("relationship_scan_count", 0)),
                    fills_emitted=int(audit.fill_count),
                    events_emitted=int(audit.event_count),
                    output_bytes=int(rust_output_bytes),
                    prepare_ns=prepare_finished_ns - total_started_ns,
                    engine_ns=engine_finished_ns - engine_started_ns,
                    report_ns=report_finished_ns - engine_finished_ns,
                ).to_metadata()
            if level == "audit" and sink == "memory":
                from ..core.accounting_contracts import attach_native_accounting_audit
                from ..core.execution_trace import attach_canonical_execution_trace

                attach_native_accounting_audit(result, contract_sizes=contract_sizes)
                attach_canonical_execution_trace(result)
            disclose_funding_floor(result, contract_sizes)
            return retain_capital_prefix_on_deficit(result, self.config.account.maintenance_ratio)

        ambiguity_evaluated = np.zeros(compiled_commands.n_commands, dtype=bool) if plan.keep_command_terminal_state else None
        ambiguity_first_bar = np.full(compiled_commands.n_commands, -1, dtype=np.int64) if plan.keep_command_terminal_state else None
        ambiguity_first_code = np.zeros(compiled_commands.n_commands, dtype=np.int64) if plan.keep_command_terminal_state else None
        (
            equity_arr,
            pos_arr,
            fee_arr,
            turnover_arr,
            funding_arr,
            init_margin_arr,
            maint_margin_arr,
            rejected_bar,
            canceled_bar,
            command_status,
            reject_code,
            fill_bar,
            fill_qty,
            fill_price,
            fill_fee,
            active,
            waiting_parent,
            working_qty,
            working_price,
            working_trigger,
            trigger_armed,
            fill_reason,
            fill_ambiguity,
            event_count,
            event_bar,
            event_command,
            event_type,
            event_status,
            event_related_command,
            liq_flag,
            liq_idx,
            liq_reason,
            expiry_scan_count,
            matching_scan_count,
            relationship_scan_count,
        ) = _engine_event_v2(
            n_bars=len(idx),
            n_syms=len(symbol_list),
            n_commands=compiled_commands.n_commands,
            n_ids=len(compiled_commands.id_values),
            command_ptr=compiled_commands.command_ptr,
            command_action=compiled_commands.command_action,
            command_symbol=compiled_commands.command_symbol,
            command_side=compiled_commands.command_side,
            command_type=compiled_commands.command_type,
            command_qty=compiled_commands.command_qty,
            command_price=compiled_commands.command_price,
            command_trigger_price=compiled_commands.command_trigger_price,
            command_tif=compiled_commands.command_tif,
            command_reduce_only=compiled_commands.command_reduce_only,
            command_order_id=compiled_commands.command_order_id,
            command_target_order_id=compiled_commands.command_target_order_id,
            command_parent_order_id=compiled_commands.command_parent_order_id,
            command_group_id=compiled_commands.command_group_id,
            command_oco_group_id=compiled_commands.command_oco_group_id,
            command_activation=compiled_commands.command_activation,
            command_expires_bar=compiled_commands.command_expires_bar,
            opens=opens_arr,
            highs=market_arrays.highs,
            lows=market_arrays.lows,
            closes=market_arrays.closes,
            funding_rates=market_arrays.funding,
            is_funding_bar=market_arrays.is_funding_bar,
            init_capital=self.config.account.initial_capital,
            leverages=leverages,
            maint_ratio=self.config.account.maintenance_ratio,
            fee_rates=fee_rates,
            contract_sizes=contract_sizes,
            slippage=self.config.execution.slippage_rate,
            use_funding=bool(self.config.use_funding),
            event_contract_code=clock.contract_code,
            ambiguity_evaluated=ambiguity_evaluated,
            ambiguity_first_bar=ambiguity_first_bar,
            ambiguity_first_code=ambiguity_first_code,
            tradable=market_arrays.observed_close,
        )
        engine_finished_ns = perf_counter_ns() if diagnostics_requested else 0

        fill_order = fill_order_from_events(
            fill_bar=fill_bar, fill_qty=fill_qty, event_count=int(event_count),
            event_bar=event_bar, event_command=event_command, event_type=event_type,
            fill_event_code=ORDER_EVENT_FILL,
        )
        fill_ledger = self._build_compact_fill_ledger(
            compiled_commands=compiled_commands,
            fill_bar=fill_bar,
            fill_qty=fill_qty,
            fill_price=fill_price,
            fill_fee=fill_fee,
            fill_order=fill_order,
        )
        command_ledger = self._build_compact_command_ledger(
            compiled_commands=compiled_commands,
            command_status=command_status,
            reject_code=reject_code,
            fill_bar=fill_bar,
            fill_qty=fill_qty,
            fill_price=fill_price,
            fill_fee=fill_fee,
            active=active,
            waiting_parent=waiting_parent,
            working_qty=working_qty,
            working_price=working_price,
            working_trigger=working_trigger,
        )
        event_ledger = self._build_compact_order_event_ledger(
            event_count=int(event_count),
            event_bar=event_bar,
            event_command=event_command,
            event_type=event_type,
            event_status=event_status,
            event_related_command=event_related_command,
        )
        fills = (
            self._build_fills(compiled_commands.sorted_commands, idx, fill_bar, fill_qty, fill_price, fill_fee, fill_order=fill_order)
            if plan.materialize_python_objects
            else ()
        )
        equity = pd.Series(equity_arr, index=idx, name="equity")
        positions = pd.DataFrame(
            {f"Position_{s}": pos_arr[:, j] for j, s in enumerate(symbol_list)},
            index=idx,
        )
        close_df = pd.DataFrame(
            {f"Close_{s}": market_arrays.closes[:, j] for j, s in enumerate(symbol_list)},
            index=idx,
        )
        diagnostics = pd.DataFrame(
            {
                "turnover": turnover_arr,
                "rejected_orders": rejected_bar,
                "canceled_orders": canceled_bar,
            },
            index=idx,
        )
        if level in {"standard", "audit"}:
            command_report = self._build_command_report(
                compiled_commands,
                command_status,
                reject_code,
                fill_bar,
                fill_qty,
                fill_price,
                fill_fee,
                active,
                waiting_parent,
                working_qty,
                working_price,
                working_trigger,
            )
        else:
            command_report = pd.DataFrame()
        if level == "audit" and sink != "none":
            order_events = self._build_order_events(
                idx=idx,
                compiled_commands=compiled_commands,
                event_count=int(event_count),
                event_bar=event_bar,
                event_command=event_command,
                event_type=event_type,
                event_status=event_status,
                event_related_command=event_related_command,
                reject_code=reject_code,
            )
        else:
            order_events = pd.DataFrame()
        command_outcomes = self._build_command_outcome_report(
            command_report=command_report,
            compiled_commands=compiled_commands,
            n_bars=len(idx),
            event_ledger=event_ledger,
        )
        lifecycle_events = self._build_lifecycle_event_report(order_events)
        phase_trace = (
            self._build_event_phase_trace(idx, clock, int(liq_idx), int(liq_reason))
            if level == "audit" and sink == "memory"
            else pd.DataFrame()
        )
        if command_report.empty or not plan.materialize_active_orders:
            active_orders = pd.DataFrame()
        else:
            active_orders = command_report[
                (command_report["active"] == True) | (command_report["waiting_parent"] == True)  # noqa: E712
            ].copy()
        audit_artifacts = self._write_native_event_audit_sink(
            sink=sink,
            sink_path=sink_path,
            command_report=command_report,
            order_events=order_events,
            fill_ledger=fill_ledger,
            command_ledger=command_ledger,
            event_ledger=event_ledger,
            report_level=level,
        )
        lifecycle_counters = {
            "fill_count": int(fill_ledger.fill_count),
            "event_count": int(event_count),
            "rejected_count": int(np.sum(command_status == ORDER_STATUS_REJECTED)),
            "canceled_count": int(np.sum(command_status == ORDER_STATUS_CANCELED)),
            "filled_command_count": int(np.sum(command_status == ORDER_STATUS_FILLED)),
            "pending_command_count": int(np.sum(command_status == ORDER_STATUS_PENDING)),
            "expired_event_count": int(np.sum(event_ledger.event_type == ORDER_EVENT_EXPIRE)),
        }
        fill_policy_diagnostics = pd.DataFrame(
            {
                "command_index": np.arange(compiled_commands.n_commands, dtype=np.int64),
                "trigger_armed": trigger_armed.astype(bool),
                "fill_reason_code": fill_reason,
                "fill_ambiguity_code": fill_ambiguity,
            }
        )
        from ..core.order_ambiguity import history_from_buffers
        from .order_ambiguity_projection import unavailable_history
        history_end = int(liq_idx) + 1 if liq_flag else len(idx)
        ambiguity_history = (history_from_buffers(
            order_ids=tuple(None if int(code)<0 else compiled_commands.id_values[int(code)]
                for code in compiled_commands.command_order_id),
            actions=tuple(map(int,compiled_commands.command_action)),evaluated=ambiguity_evaluated,
            first_bar=ambiguity_first_bar,first_code=ambiguity_first_code,start_bar=0,end_bar=history_end)
            if ambiguity_evaluated is not None else unavailable_history(0,history_end,omitted=True))
        report_finished_ns = perf_counter_ns() if diagnostics_requested else 0
        metadata = {
            "backend": "native_event",
            "engine": _event_engine_name(clock, "lifecycle"),
            **self._backend_selection_metadata(static_selection),
            "report_level": level,
            "report_level_requested": str(requested_report_level),
            "artifact_plan": asdict(plan),
            "audit_sink": sink,
            "audit_sink_path": sink_path,
            "audit_artifacts": audit_artifacts,
            "fee_rate_oneway": self._fee_rate_metadata(fee_rates, symbol_list),
            "slippage_bps": self.config.execution.slippage_bps,
            "order_report": command_report,
            "command_report": command_report,
            "command_outcome_report_v1": command_outcomes,
            "order_events": order_events,
            "lifecycle_event_report_v1": lifecycle_events,
            "event_phase_trace_v1": phase_trace,
            "active_orders": active_orders,
            "compact_fill_ledger": fill_ledger if plan.keep_fill_ledger else None,
            "compact_command_ledger": command_ledger if plan.keep_command_terminal_state else None,
            "compact_order_event_ledger": event_ledger if plan.keep_event_ledger and sink == "memory" else None,
            "id_values": compiled_commands.id_values,
            "quantity_constraints": constraints.as_dict(),
            "quantity_preflight": quantity_preflight,
            **capacity_metadata(self.config.account.initial_capital, leverages, symbol_list),
            "liquidation_reason": int(liq_reason),
            "lifecycle_counters": lifecycle_counters,
            "event_clock_contract": clock.to_metadata(),
            "execution_contract_id": clock.contract_id,
            "fill_policy_diagnostics": fill_policy_diagnostics,
            "order_ambiguity_history_v1": ambiguity_history.metadata(),
        }
        if diagnostics_requested:
            metadata["engine_diagnostics_v1"] = EngineDiagnosticsV1(
                bars_processed=len(idx),
                symbols_processed=len(symbol_list),
                commands_processed=compiled_commands.n_commands,
                expiry_scan_count=int(expiry_scan_count),
                matching_scan_count=int(matching_scan_count),
                relationship_scan_count=int(relationship_scan_count),
                fills_emitted=int(fill_ledger.fill_count),
                events_emitted=int(event_count),
                output_bytes=int(
                    equity_arr.nbytes
                    + pos_arr.nbytes
                    + fee_arr.nbytes
                    + turnover_arr.nbytes
                    + funding_arr.nbytes
                    + init_margin_arr.nbytes
                    + maint_margin_arr.nbytes
                ),
                prepare_ns=prepare_finished_ns - total_started_ns,
                engine_ns=engine_finished_ns - prepare_finished_ns,
                report_ns=report_finished_ns - engine_finished_ns,
            ).to_metadata()

        result = BacktestResultV2(
            equity=equity,
            returns=equity.pct_change().fillna(0.0),
            positions=positions,
            closes=close_df,
            symbols=symbol_list,
            initial_capital=self.config.account.initial_capital,
            leverage=float(np.mean(leverages)),
            liquidated=bool(liq_flag),
            liquidation_bar=int(liq_idx),
            orders=self._commands_to_order_intents(compiled_commands.sorted_commands) if plan.materialize_python_objects else (),
            fills=tuple(fills),
            fees=pd.Series(fee_arr, index=idx, name="fees"),
            funding=pd.Series(funding_arr, index=idx, name="funding"),
            margin=pd.DataFrame(
                {
                    "initial_margin": init_margin_arr,
                    "maintenance_margin": maint_margin_arr,
                },
                index=idx,
            ),
            diagnostics=diagnostics,
            metadata=metadata,
        )
        if level == "audit" and sink == "memory":
            from ..core.accounting_contracts import attach_native_accounting_audit
            from ..core.execution_trace import attach_canonical_execution_trace

            attach_native_accounting_audit(result, contract_sizes=contract_sizes)
            attach_canonical_execution_trace(result)
        disclose_funding_floor(result, contract_sizes)
        return retain_capital_prefix_on_deficit(result, self.config.account.maintenance_ratio)

    def run_strategy(
        self,
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        strategy,
        closes: Optional[Dict[str, pd.Series]],
        highs: Optional[Dict[str, pd.Series]] = None,
        lows: Optional[Dict[str, pd.Series]] = None,
        opens: Optional[Dict[str, pd.Series]] = None,
        volumes: Optional[Dict[str, pd.Series]] = None,
        funding_rate: Optional[Union[float, pd.Series, Dict]] = None,
        contract_size: Union[float, Dict[str, float]] = 1.0,
        leverage: Optional[Union[float, Dict[str, float]]] = None,
        fee_rate: Optional[Union[float, Dict[str, float]]] = None,
        symbols: Optional[List[str]] = None,
        instruments: Optional[Union[Dict[str, InstrumentSpec], List[InstrumentSpec]]] = None,
        qty_step: Optional[Union[float, Dict[str, float]]] = None,
        lot_size: Optional[Union[float, Dict[str, float]]] = None,
        slot_size: Optional[Union[float, Dict[str, float]]] = None,
        min_qty: Optional[Union[float, Dict[str, float]]] = None,
        min_notional: Optional[Union[float, Dict[str, float]]] = None,
        execution_mode: str = "fast",
        command_effective_phase: str = "next_bar",
        reactive_kernel_mode: Optional[str] = None,
        reactive_runtime: Optional[str] = None,
        reactive_gil_policy: Optional[str] = None,
        report_level: Optional[str] = None,
        audit_sink: Optional[str] = None,
        audit_sink_path: Optional[str] = None,
        market_arrays: Optional[PreparedMarketArrays] = None,
        opens_arr: Optional[np.ndarray] = None,
        volumes_arr: Optional[np.ndarray] = None,
        _score_requirements: Optional[NativeEventScoreRequirements] = None,
        _return_score: bool = False,
        _trading_days: int = 365,
        _start_bar: int = 0,
        _end_bar: Optional[int] = None,
        _allow_prepared_window: bool = False,
        _prepared_reactive_market_binding: object | None = None,
        _metric_witness_trading_days: int | None = None,
        _metric_witness_control=None,
        _funding_frames=None,
    ) -> Union[BacktestResultV2, NativeEventScoreResult]:
        """
        Run a reactive strategy against its declared lifecycle semantics.

        Strategy callbacks observe post-bar engine state and may emit commands
        for the next bar. ``replay_certified`` remains the explicit oracle
        mode; ordinary single-pass runs report from their primary engine.
        Raw observations supplied alongside a prepared snapshot must agree
        with it. Omitted observations use the prepared snapshot.
        """
        run_started_ns = perf_counter_ns()
        self._runtime_safe_point(started_ns=run_started_ns)
        if strategy is None:
            raise ValueError("run_strategy requires a strategy object")
        if str(command_effective_phase).lower().strip() != "next_bar":
            raise NotImplementedError("reactive native-event MVP supports command_effective_phase='next_bar' only")
        execution_mode = str(execution_mode).lower().strip()
        if execution_mode not in {"fast", "audit"}:
            raise ValueError("execution_mode must be 'fast' or 'audit'")
        if self.config.runtime_budget.max_active_orders is not None:
            raise NotImplementedError(
                "reactive max_active_orders budget requires a native active-order counter; "
                "omit it or use a static/prepared route until that counter is certified"
            )
        backend_selection = self._runtime_route_selection(self._backend_selection)
        kernel_mode = _normalize_reactive_kernel_mode(
            self.config.reactive_kernel_mode if reactive_kernel_mode is None else reactive_kernel_mode
        )
        runtime = _normalize_reactive_runtime(
            self.config.reactive_runtime if reactive_runtime is None else reactive_runtime
        )
        gil_policy = _normalize_reactive_gil_policy(
            self.config.reactive_gil_policy if reactive_gil_policy is None else reactive_gil_policy
        )
        if self.config.chronology is not None:
            if kernel_mode != "single_pass" or runtime != "legacy_python_loop" or self.config.audit_mode not in {None, "native_trace"}:
                raise NotImplementedError("chronological callbacks require single_pass, legacy_python_loop and native_trace audit, without hidden replay")
        if backend_selection.resolved == "replay_certified":
            kernel_mode = "replay_certified"
        self._require_ambiguity_route(backend_selection, runtime=runtime, kernel_mode=kernel_mode)
        self._record_runtime_route(backend_selection)
        requested_report_level = self.config.report_level if report_level is None else report_level
        level = _normalize_native_event_report_level(requested_report_level)
        plan = _native_event_artifact_plan(level)
        if _return_score:
            if level != "score":
                raise ValueError("internal direct score execution requires report_level='score'")
            if kernel_mode != "single_pass" or execution_mode != "fast":
                raise ValueError("internal direct score execution requires fast single_pass mode")
            score_requirements = _score_requirements or NativeEventScoreRequirements.public_score_contract()
        else:
            score_requirements = None
        if self.config.chronology is not None:
            from .native_event_chronological_public import validate_sink
            validate_sink(level, self.config.audit_sink if audit_sink is None else _normalize_native_event_audit_sink(audit_sink),
                self.config.audit_sink_path if audit_sink_path is None else audit_sink_path)

        market_prepare_started_ns = perf_counter_ns()
        # A prepared runner may prove that this exact immutable market clock
        # was validated once already.  It is a private, owner-token-bound fast
        # path; every other call continues through public normalization.
        if (
            isinstance(_prepared_reactive_market_binding, _PreparedReactiveMarketBindingV1)
            and _prepared_reactive_market_binding.owner_token is self._prepared_reactive_market_owner
            and datetime_index is _prepared_reactive_market_binding.idx
        ):
            idx = _prepared_reactive_market_binding.idx
        else:
            idx = validate_datetime(datetime_index)
        if len(idx) == 0:
            raise ValueError("native-event strategy execution requires at least one market bar")
        callback_window = ReactiveWindowV1.resolve(len(idx), _start_bar, _end_bar)
        score_start_bar, score_end_bar = callback_window.start, callback_window.end
        self._runtime_limit("max_bars", callback_window.size, "MAX_BARS")
        if runtime == "legacy_python_loop" and not callback_window.is_full:
            if kernel_mode != "single_pass" or self.config.audit_mode not in {None, "native_trace"}:
                raise NotImplementedError(
                    "prepared callback windows require single_pass and native_trace without hidden replay"
                )
        if (
            not _return_score
            and (score_start_bar != 0 or score_end_bar != len(idx))
            and not bool(_allow_prepared_window)
        ):
            raise NotImplementedError(
                "windowed reactive execution is reserved for the prepared scalar WFO route; "
                "public result runs must use one explicit cold segment"
            )
        clock = require_active_event_clock_contract(self.config.execution_contract)
        if symbols is not None:
            symbol_list = list(symbols)
        elif closes:
            symbol_list = list(closes)
        elif market_arrays is not None:
            symbol_list = list(market_arrays.symbols)
        else:
            raise ValueError("native-event strategy requires closes or prepared market arrays")
        chronology = self.config.chronology
        if market_arrays is None:
            if chronology is not None:
                chronology.validate_source(idx, symbol_list, closes, highs, lows, opens)
            market_arrays = self.prepare_market_arrays(
                datetime_index=idx,
                closes=closes,
                highs=highs,
                lows=lows,
                funding_rate=funding_rate,
                symbols=symbol_list,
                _funding_frames=_funding_frames,
            )
        else:
            if market_arrays.signature != self._market_signature(idx, symbol_list):
                raise ValueError("prepared market arrays do not match datetime_index/symbols")
            if chronology is not None and closes and highs and lows and opens is not None:
                chronology.validate_source(idx, symbol_list, closes, highs, lows, opens)
            if closes or highs is not None or lows is not None or funding_rate is not None:
                self._bind_raw_prepared_market(market_arrays, idx, symbol_list, closes, highs, lows, funding_rate)

        if opens is None:
            if opens_arr is None:
                if clock.contract_id in CHRONOLOGICAL_CONTRACT_IDS:
                    raise ValueError(
                        f"{clock.contract_id} requires explicit open prices; "
                        "pass opens={symbol: series} or prepared opens_arr"
                    )
                opens_arr = market_arrays.closes
        else:
            if chronology is not None:
                chronology.validate_open_source(idx, symbol_list, opens)
            fallback = (
                align_series(closes, symbol_list, idx) if closes else
                {symbol: pd.Series(market_arrays.closes[:, col], index=idx) for col, symbol in enumerate(symbol_list)}
            )
            open_map = align_series(opens, symbol_list, idx, fallback=fallback)
            raw_opens = np.column_stack([open_map[s].to_numpy(dtype=np.float64) for s in symbol_list])
            if opens_arr is not None and not np.array_equal(opens_arr, raw_opens, equal_nan=True):
                raise ValueError("prepared opens array contradicts raw market data (opens)")
            opens_arr = raw_opens

        if volumes is None:
            if volumes_arr is None:
                volumes_arr = np.zeros_like(market_arrays.closes)
        else:
            volume_map = align_series(
                volumes, symbol_list, idx,
                fallback={symbol: pd.Series(0.0, index=idx) for symbol in symbol_list},
            )
            raw_volumes = np.column_stack([volume_map[s].to_numpy(dtype=np.float64) for s in symbol_list])
            if volumes_arr is not None and not np.array_equal(volumes_arr, raw_volumes, equal_nan=True):
                raise ValueError("prepared volumes array contradicts raw market data (volumes)")
            volumes_arr = raw_volumes
        opens_arr = np.ascontiguousarray(opens_arr, dtype=np.float64)
        volumes_arr = np.ascontiguousarray(volumes_arr, dtype=np.float64)
        if opens_arr.shape != market_arrays.closes.shape or volumes_arr.shape != market_arrays.closes.shape:
            raise ValueError("prepared opens/volumes arrays must match market array shape")
        if self.config.chronology is not None:
            self.config.chronology.validate_market(idx, market_arrays, opens_arr)
        opens_arr.setflags(write=False)
        volumes_arr.setflags(write=False)
        prepared_market_cache_key = self._trusted_reactive_market_cache_key(
            _prepared_reactive_market_binding,
            idx=idx,
            symbol_list=symbol_list,
            market_arrays=market_arrays,
            opens_arr=opens_arr,
            volumes_arr=volumes_arr,
        )
        market_prepare_ns = perf_counter_ns() - market_prepare_started_ns

        strategy_prepare_started_ns = perf_counter_ns()
        strategy_adapter = PreparedStrategyAdapter.prepare(strategy)
        strategy_prepare_ns = perf_counter_ns() - strategy_prepare_started_ns
        if not _return_score:
            # Keep public accounting/report retention stable while deriving
            # ephemeral callback payloads exclusively from the declared
            # strategy contract.  This avoids retaining active-order snapshots
            # for numeric strategies that never inspect them. Audit is the
            # deliberate exception: it requests a full active-order artifact,
            # so its terminal report remains complete.
            score_requirements = NativeEventScoreRequirements.from_strategy(
                strategy,
                base=NativeEventScoreRequirements.public_reactive_contract(plan),
            )
            score_requirements = replace(
                score_requirements,
                need_context_active_orders=bool(strategy_adapter.requirements.active_orders != "none"),
            )
        planning_started_ns = perf_counter_ns()
        execution_plan = resolve_execution_plan(
            BacktestRequest(
                endpoint_mode="native_event_strategy",
                input_mode="strategy",
                requested_backend=backend_selection.requested,
                backend_policy=self.config.backend_policy or "certified_only",
                execution_contract_id=require_active_event_clock_contract(self.config.execution_contract).contract_id,
                strategy_mode=StrategyMode.PYTHON_CALLBACK_COMPAT,
                workload=WorkloadClass.PYTHON_CALLBACK,
                profile=RunProfile(level),
                report_level=level,
                audit_sink=self.config.audit_sink if audit_sink is None else str(audit_sink),
                symbols=tuple(symbol_list),
                trace_requested=level == "audit",
                public_result=not _return_score,
                declared_strategy_requirements=bool(
                    hasattr(strategy, "quantbt_requirements")
                    or hasattr(strategy, "native_context_requirements")
                ),
                required_capabilities=(
                    _CHRONOLOGY_RUST_CAPABILITIES
                    if self.config.chronology is not None
                    else (
                        ("native_event_v2_full_contract",)
                        if backend_selection.extension.capabilities.get("native_event_v2_full_contract", False)
                        else ()
                    )
                ),
                metadata=(
                    ("context_mode", strategy_adapter.requirements.context_mode),
                    ("strategy_id", strategy_adapter.strategy_id),
                ) + (() if self.config.native_order_ambiguity_capture_limit is None else
                    (("native_order_ambiguity_capture_v1", {"limit": self.config.native_order_ambiguity_capture_limit}),)),
            )
        )
        planning_ns = perf_counter_ns() - planning_started_ns

        contract_sizes = self._per_symbol_array(contract_size, symbol_list, default=1.0, positive=True)
        constraints = self._quantity_constraints(
            symbol_list,
            instruments=instruments,
            qty_step=qty_step,
            lot_size=lot_size,
            slot_size=slot_size,
            min_qty=min_qty,
            min_notional=min_notional,
        )
        leverages = self._per_symbol_array(
            self.config.account.leverage if leverage is None else leverage,
            symbol_list,
            default=self.config.account.leverage,
            positive=True,
        )
        fee_rates = self._per_symbol_array(
            self.config.fee_rate if fee_rate is None else fee_rate,
            symbol_list,
            default=0.0,
        )
        if runtime in {
            "numeric_every_bar_v1",
            "numeric_sparse_wake_v1",
            "numeric_block_intent_v1",
        }:
            if _return_score:
                if any(
                    (
                        score_requirements.need_equity_path,
                        score_requirements.need_position_path,
                        score_requirements.need_fee_path,
                        score_requirements.need_funding_path,
                        score_requirements.need_margin_path,
                        score_requirements.need_turnover_path,
                        score_requirements.need_rejection_path,
                        score_requirements.need_cancellation_path,
                        score_requirements.need_fill_ledger,
                        score_requirements.need_event_ledger,
                        score_requirements.need_terminal_orders,
                        score_requirements.need_command_tape,
                    )
                ):
                    raise NotImplementedError(
                        f"reactive_runtime={runtime!r} direct scoring supports "
                        "NativeEventScoreRequirements.scalar_score_contract() only; "
                        "path or ledger retention belongs to the public result route"
                    )
            if self.config.audit_mode not in {None, "native_trace"}:
                raise NotImplementedError(
                    f"reactive_runtime={runtime!r} executes exactly one Rust-owned session; "
                    "audit_mode='verify_against_oracle' and 'dual_run_sampled' are not supported by the R1 route. "
                    "Use audit_mode='native_trace' and run the explicit A/B/C/D certification harness when an oracle "
                    "comparison is required."
                )
            if backend_selection.resolved != "rust":
                raise NativeEventRustBackendError(
                    f"reactive_runtime={runtime!r} requires native_backend='rust' and a compatible native wheel"
                )
            if runtime != "numeric_every_bar_v1" and backend_selection.requested != "rust":
                raise NativeEventRustBackendError(
                    f"reactive_runtime={runtime!r} is A3 explicit-only; set native_backend='rust' explicitly "
                    "after passing its every-bar shadow certification"
                )
            if kernel_mode != "single_pass":
                raise ValueError(
                    f"reactive_runtime={runtime!r} requires reactive_kernel_mode='single_pass'; "
                    "A/B/C/D replay certification is an external audit, not a hidden second run"
                )
            if strategy_adapter.requirements.context_mode != "numeric":
                raise TypeError(
                    f"reactive_runtime={runtime!r} requires StrategyContextRequirements(context_mode='numeric')"
                )
            if not strategy_adapter.requirements.callback.is_every_bar:
                raise NotImplementedError(
                    f"reactive_runtime={runtime!r} requires CallbackSchedule(every_n_bars=1); "
                    "R2/R3 own scheduling through WakePlanV1/BlockPlanV1 rather than legacy callback intervals"
                )
            marker = {
                "numeric_every_bar_v1": "quantbt_reactive_numeric_v1",
                "numeric_sparse_wake_v1": "quantbt_reactive_sparse_v1",
                "numeric_block_intent_v1": "quantbt_reactive_block_intent_v1",
            }[runtime]
            if not bool(getattr(strategy, marker, False)):
                raise TypeError(
                    f"{runtime} strategies must explicitly set {marker} = True"
                )
            certification_marker = {
                "numeric_sparse_wake_v1": "quantbt_sparse_shadow_certified_v1",
                "numeric_block_intent_v1": "quantbt_block_shadow_certified_v1",
            }.get(runtime)
            if certification_marker is not None and not bool(getattr(strategy, certification_marker, False)):
                raise TypeError(
                    f"{runtime} is explicit-only and requires {certification_marker} = True after "
                    "an every-bar shadow parity run"
                )
            if _return_score:
                return self._run_reactive_numeric_coruntime_score(
                    idx=idx,
                    strategy=strategy,
                    strategy_adapter=strategy_adapter,
                    symbol_list=symbol_list,
                    market_arrays=market_arrays,
                    opens_arr=opens_arr,
                    volumes_arr=volumes_arr,
                    constraints=constraints,
                    contract_sizes=contract_sizes,
                    leverages=leverages,
                    fee_rates=fee_rates,
                    clock=clock,
                    score_requirements=score_requirements,
                    runtime=runtime,
                    gil_policy=gil_policy,
                    execution_plan=execution_plan,
                    trading_days=int(_trading_days),
                    strategy_prepare_ns=strategy_prepare_ns,
                    planning_ns=planning_ns,
                    market_prepare_ns=market_prepare_ns,
                    run_started_ns=run_started_ns,
                    start_bar=score_start_bar,
                    end_bar=score_end_bar,
                    prepared_market_cache_key=prepared_market_cache_key,
                )
            return self._run_reactive_numeric_coruntime(
                idx=idx,
                metric_witness_trading_days=_metric_witness_trading_days,
                metric_witness_control=_metric_witness_control,
                strategy=strategy,
                strategy_adapter=strategy_adapter,
                symbol_list=symbol_list,
                market_arrays=market_arrays,
                opens_arr=opens_arr,
                volumes_arr=volumes_arr,
                constraints=constraints,
                contract_sizes=contract_sizes,
                leverages=leverages,
                fee_rates=fee_rates,
                clock=clock,
                plan=plan,
                report_level=level,
                audit_sink=audit_sink,
                audit_sink_path=audit_sink_path,
                execution_mode=execution_mode,
                runtime=runtime,
                gil_policy=gil_policy,
                execution_plan=execution_plan,
                strategy_prepare_ns=strategy_prepare_ns,
                planning_ns=planning_ns,
                market_prepare_ns=market_prepare_ns,
                run_started_ns=run_started_ns,
                start_bar=score_start_bar,
                end_bar=score_end_bar,
                prepared_market_cache_key=prepared_market_cache_key,
            )
        engine_prepare_started_ns = perf_counter_ns()
        session = self._create_reactive_session(
            backend_selection=backend_selection,
            idx=idx,
            symbols=symbol_list,
            market_arrays=market_arrays,
            opens_arr=opens_arr,
            volumes_arr=volumes_arr,
            constraints=constraints,
            contract_sizes=contract_sizes,
            leverages=leverages,
            fee_rates=fee_rates,
            initial_capital=self.config.account.initial_capital,
            maintenance_ratio=self.config.account.maintenance_ratio,
            slippage=self.config.execution.slippage_rate,
            use_funding=bool(self.config.use_funding),
            event_contract=clock,
            retain_terminal_orders=level != "score",
            score_requirements=score_requirements,
            capture_executed_outcomes=(level == "audit" and
                (self.config.audit_sink if audit_sink is None else _normalize_native_event_audit_sink(audit_sink)) == "memory"),
            **({"start_bar": score_start_bar, "end_bar": score_end_bar} if not callback_window.is_full else {}),
        )
        execution_counters = getattr(session, "execution_counters", None)
        if execution_counters is None:
            execution_counters = {}
        constraints_enabled = bool(getattr(session, "constraints_enabled", constraints.enabled))
        if getattr(session, "online_score", None) is not None:
            session.online_score.trading_days = int(_trading_days)
        engine_prepare_ns = perf_counter_ns() - engine_prepare_started_ns
        engine_run_started_ns = perf_counter_ns()

        # Keep execution and audit tape distinct: next-bar semantics prohibit
        # executing a final-close command, while audit still needs to preserve
        # that strategy intent for replayability and review.
        emitted: list[OrderCommand] = []
        emitted_audit_tape: list[OrderCommand] = []
        emitted_order_ids: set[str] = set()
        emitted_command_count = 0
        emitted_executable_command_count = 0
        emitted_order_count = 0
        callback_count = 0
        command_compile_ns = 0
        ignored_commands_after_end = 0
        quantity_preflight_summary = {"changed_count": 0, "dropped_count": 0, "dropped_orders": []}
        provenance_batches = [] if (
            self.config.chronology is not None and plan.keep_command_tape and not _return_score
            and strategy_adapter.requirements.context_mode == "compatibility"
        ) else None

        def record_scheduled(
            commands: Sequence[OrderCommand] = (),
            *,
            callback: str,
            effective_bar: int,
            count: Optional[int] = None,
            order_count: Optional[int] = None,
        ) -> None:
            nonlocal emitted_command_count, emitted_executable_command_count, emitted_order_count
            command_count = len(commands) if count is None else int(count)
            new_order_count = (
                sum(command.action in (OrderAction.PLACE, OrderAction.REPLACE) for command in commands)
                if order_count is None
                else int(order_count)
            )
            self._runtime_limit(
                "max_commands", emitted_command_count + command_count, "MAX_COMMANDS"
            )
            self._runtime_limit("max_orders", emitted_order_count + new_order_count, "MAX_ORDERS")
            emitted_command_count += command_count
            emitted_executable_command_count += command_count
            emitted_order_count += new_order_count
            if not _return_score:
                if provenance_batches is not None and commands:
                    start = len(emitted)
                    provenance_batches.append((
                        callback, int(idx[effective_bar - 1].value), int(idx[effective_bar].value),
                        start, start + len(commands),
                    ))
                emitted.extend(commands)
                emitted_audit_tape.extend(commands)

        def record_outside_tape(commands: Sequence[OrderCommand], *, count: Optional[int] = None) -> None:
            nonlocal emitted_command_count
            command_count = len(commands) if count is None else int(count)
            self._runtime_limit(
                "max_commands", emitted_command_count + command_count, "MAX_COMMANDS"
            )
            emitted_command_count += command_count
            if not _return_score:
                emitted_audit_tape.extend(commands)

        with retain_partial_owner(session):
            session.process_bar(score_start_bar)

        def expand_scoped(commands, bar: int, *, context=None):
            if isinstance(commands, CommandBatchView):
                return commands
            if commands is None:
                return ()
            rows = commands if isinstance(commands, tuple) else tuple(commands)
            if not rows:
                return ()
            if self.config.chronology is not None:
                return rows
            if not any(
                command.action is OrderAction.CANCEL_ALL and self._has_string_cancel_scope(command)
                for command in rows
            ):
                return rows
            scope_context = context if context is not None else session.context(int(bar))
            return self._expand_scoped_cancel_all_commands(rows, scope_context)

        from ..core.venue_command import VenueExecutionCheck
        venue_check = VenueExecutionCheck(idx, self.config.chronology, self.config.account,
                                         self.config.execution, symbol_list, contract_sizes,
                                         constraints, instruments=instruments)

        def quantize_reactive_schedule(commands: Sequence[OrderCommand]) -> tuple[OrderCommand, ...]:
            if not commands:
                if execution_counters:
                    execution_counters["empty_command_batches_skipped"] += 1
                return ()
            if not constraints_enabled:
                if execution_counters:
                    execution_counters["constraint_preflight_skipped"] += 1
                return tuple(commands)
            if execution_counters:
                execution_counters["constraint_preflight_calls"] += 1
            effective, preflight = self._apply_command_quantity_constraints(
                idx=idx,
                commands=commands,
                closes=market_arrays.closes,
                symbol_list=symbol_list,
                contract_sizes=contract_sizes,
                constraints=constraints,
                defer_notional=self.config.chronology is not None,
            )
            if execution_counters:
                execution_counters["commands_quantized"] += len(commands)
            quantity_preflight_summary["changed_count"] += int(preflight["changed_count"])
            quantity_preflight_summary["dropped_count"] += int(preflight["dropped_count"])
            quantity_preflight_summary["dropped_orders"].extend(preflight["dropped_orders"])
            if self.config.chronology is not None and session.retain_terminal_orders:
                dropped = {row["original_index"] for row in preflight["dropped_orders"]}
                accepted = [command for index, command in enumerate(commands) if index not in dropped]
                session._chronology_source_commands.extend(zip(effective, accepted))
                session._chronology_dropped_commands.extend(command for index, command in enumerate(commands) if index in dropped)
            return effective

        def schedule_reactive_batch(
            commands,
            effective_bar: int,
            *,
            callback: str = "on_bar_close",
        ) -> tuple[tuple[OrderCommand, ...], int]:
            nonlocal command_compile_ns
            compile_started_ns = perf_counter_ns()
            if not commands:
                if execution_counters:
                    execution_counters["empty_command_batches_skipped"] += 1
                command_compile_ns += perf_counter_ns() - compile_started_ns
                return (), 0
            if execution_counters:
                execution_counters["bars_with_commands"] += 1
                execution_counters["commands_retimed"] += 1
            if isinstance(commands, CommandBatchView) and hasattr(session, "schedule_command_batch"):
                if effective_bar >= score_end_bar:
                    command_compile_ns += perf_counter_ns() - compile_started_ns
                    return (), len(commands)
                materialized = ()
                needs_public_commands = bool(
                    level in {"standard", "audit"}
                    or kernel_mode == "replay_certified"
                    or plan.keep_command_tape
                )
                if needs_public_commands:
                    materialized = strategy_adapter.materialize_batch(
                        commands,
                        session=session,
                        bar=max(0, effective_bar - 1),
                    )
                    materialized, ignored = self._retime_reactive_commands(
                        commands=materialized,
                        effective_bar=effective_bar,
                        idx=idx,
                        emitted_order_ids=emitted_order_ids,
                    )
                    if ignored:
                        command_compile_ns += perf_counter_ns() - compile_started_ns
                        return (), ignored
                preflight = session.schedule_command_batch(effective_bar, commands)
                quantity_preflight_summary["changed_count"] += int(preflight["changed_count"])
                quantity_preflight_summary["dropped_count"] += int(preflight["dropped_count"])
                # Numeric batches keep their data primitive through Rust, but
                # the public audit still needs the same dropped-order evidence
                # as the compatibility ``OrderCommand`` path.
                for source_row in preflight.get("dropped_rows", ()):
                    row = int(source_row)
                    symbol_id = int(commands.writer.symbol_id[row])
                    quantity_preflight_summary["dropped_orders"].append(
                        {
                            "original_index": row,
                            "symbol": symbol_list[symbol_id] if 0 <= symbol_id < len(symbol_list) else None,
                            "requested_qty": float(commands.writer.qty[row]),
                        }
                    )
                # Match the compatibility path: counts describe emitted
                # commands before venue constraints potentially drop a row.
                numeric_order_count = int(
                    np.count_nonzero(np.isin(commands.writer.action[: len(commands)], (0, 2)))
                )
                record_scheduled(
                    materialized,
                    callback=callback,
                    effective_bar=effective_bar,
                    count=len(commands),
                    order_count=numeric_order_count,
                )
                command_compile_ns += perf_counter_ns() - compile_started_ns
                return tuple(materialized), 0
            if isinstance(commands, CommandBatchView):
                commands = strategy_adapter.materialize_batch(
                    commands,
                    session=session,
                    bar=max(0, effective_bar - 1),
                )
            if effective_bar >= score_end_bar:
                command_compile_ns += perf_counter_ns() - compile_started_ns
                return (), len(commands)
            venue_check.validate(commands, effective_bar=effective_bar)
            scheduled, ignored = self._retime_reactive_commands(
                commands=commands,
                effective_bar=effective_bar,
                idx=idx,
                emitted_order_ids=emitted_order_ids,
            )
            if scheduled:
                # Generated IDs are only known after retiming the validated commands.
                venue_check.validate_revisions(scheduled)
                from ..core.order_group_policy import require_explicit_linked_oco_model, validate_fill_group_commands
                if self.config._require_explicit_linked_oco:
                    require_explicit_linked_oco_model(scheduled)
                validate_fill_group_commands(scheduled,self.config.chronology,
                    self.config.native_backend,self.config.reactive_runtime)
                record_scheduled(scheduled, callback=callback, effective_bar=effective_bar)
                session.schedule(effective_bar, quantize_reactive_schedule(scheduled))
            command_compile_ns += perf_counter_ns() - compile_started_ns
            return scheduled, ignored

        def materialize_outside_tape(commands, callback_bar: int) -> tuple[OrderCommand, ...]:
            if isinstance(commands, CommandBatchView):
                if not plan.keep_command_tape:
                    return ()
                return strategy_adapter.materialize_batch(
                    commands,
                    session=session,
                    bar=int(callback_bar),
                )
            return tuple(commands or ())

        # Compatibility callbacks retain the public lifecycle behavior: one
        # initial context, one context per processed bar, then ``finalize``
        # receives the already-projected final bar. Numeric callbacks use
        # guarded views and do not need a Python context object here.
        compatibility_context = strategy_adapter.requirements.context_mode == "compatibility"
        with retain_partial_owner(session):
            initial_context = session.context(score_start_bar) if compatibility_context else None
            last_context = initial_context
            initial_commands = expand_scoped(
                strategy_adapter.call(session, "initialize", score_start_bar, context=initial_context),
                score_start_bar,
                context=initial_context,
            )
            scheduled, ignored = schedule_reactive_batch(initial_commands, score_start_bar + 1, callback="initialize")
            ignored_commands_after_end += ignored
            if ignored:
                record_outside_tape(
                    self._record_reactive_commands_outside_tape(
                        commands=materialize_outside_tape(initial_commands, score_start_bar),
                        effective_bar=score_start_bar + 1,
                        emitted_order_ids=emitted_order_ids,
                    ),
                    count=ignored,
                )

        with retain_partial_owner(session):
            for bar in range(score_start_bar, score_end_bar):
                self._runtime_safe_point(started_ns=run_started_ns)
                session.process_bar(bar)
                self._runtime_limit("max_fills", int(session.fill_count), "MAX_FILLS")
                if session.liquidated:
                    session.release_bar_payload(bar)
                    continue
                callback_allowed = strategy_adapter.should_callback(session, bar)
                # Keep a terminal snapshot even when a sparse callback is suppressed.
                needs_context = compatibility_context and (callback_allowed or bar == score_end_bar - 1)
                bar_context = session.context(bar) if needs_context else None
                if bar_context is not None:
                    last_context = bar_context
                before_callbacks = strategy_adapter.callback_count
                commands = expand_scoped(
                    strategy_adapter.call(
                        session,
                        "on_bar_close",
                        bar,
                        context=bar_context,
                        callback_allowed=callback_allowed,
                    ),
                    bar,
                    context=bar_context,
                )
                callback_count += strategy_adapter.callback_count - before_callbacks
                session.release_bar_payload(bar)
                scheduled, ignored = schedule_reactive_batch(commands, bar + 1)
                ignored_commands_after_end += ignored
                if ignored:
                    record_outside_tape(
                        self._record_reactive_commands_outside_tape(
                            commands=materialize_outside_tape(commands, bar),
                            effective_bar=bar + 1,
                            emitted_order_ids=emitted_order_ids,
                        ),
                        count=ignored,
                    )

        last_bar = max(score_start_bar, min(score_end_bar - 1, int(session.processed_bar)))
        with retain_partial_owner(session):
            if not session.liquidated:
                final_commands = expand_scoped(
                    strategy_adapter.call(session, "finalize", last_bar, context=last_context),
                    last_bar,
                    context=last_context,
                )
                scheduled, ignored = schedule_reactive_batch(final_commands, score_end_bar)
                ignored_commands_after_end += ignored
                if ignored:
                    record_outside_tape(
                        self._record_reactive_commands_outside_tape(
                            commands=materialize_outside_tape(final_commands, last_bar),
                            effective_bar=score_end_bar,
                            emitted_order_ids=emitted_order_ids,
                        ),
                        count=ignored,
                    )

        finalize_context_observability = getattr(session, "finalize_context_observability", None)
        if callable(finalize_context_observability):
            finalize_context_observability()

        # Standard/audit reports retain a terminal active-order artifact even
        # when the strategy does not consume active-order projections. Build it
        # once after execution rather than on every hot-path bar.
        if plan.materialize_python_objects:
            materialize_terminal_active_orders = getattr(session, "materialize_terminal_active_orders", None)
            if callable(materialize_terminal_active_orders):
                materialize_terminal_active_orders()

        requested_audit_mode = self.config.audit_mode
        if requested_audit_mode is None:
            replay_required = kernel_mode == "replay_certified"
            effective_audit_mode = "verify_against_oracle" if replay_required else "native_trace"
        elif requested_audit_mode == "verify_against_oracle":
            replay_required = True
            effective_audit_mode = requested_audit_mode
        elif requested_audit_mode == "native_trace":
            replay_required = False
            effective_audit_mode = requested_audit_mode
        else:
            sample_material = (
                f"{execution_plan.plan_fingerprint}:{self.config.oracle_sample_seed}".encode("ascii")
            )
            sample_value = int.from_bytes(hashlib.sha256(sample_material).digest()[:8], "big") / float(2**64)
            replay_required = sample_value < self.config.oracle_sample_rate
            effective_audit_mode = "verify_against_oracle" if replay_required else "native_trace"
        engine_run_ns = perf_counter_ns() - engine_run_started_ns
        observability = {
            "schema_version": "p1-boundary-diagnostics-v1",
            "market_prepare_ns": int(market_prepare_ns),
            "instrument_prepare_ns": 0,
            "strategy_prepare_ns": int(strategy_prepare_ns),
            "command_compile_ns": int(command_compile_ns),
            "engine_prepare_ns": int(engine_prepare_ns),
            "engine_run_ns": int(engine_run_ns),
            "result_adapt_ns": 0,
            "report_build_ns": 0,
            "oracle_verify_ns": 0,
            "planning_ns": int(planning_ns),
            "total_ns": int(perf_counter_ns() - run_started_ns),
        }
        if _return_score:
            return self._reactive_session_score_result(
                session=session,
                symbol_list=symbol_list,
                leverages=leverages,
                requirements=score_requirements,
                trading_days=_trading_days,
                metadata={
                    "backend": "native_event",
                    "engine": _event_engine_name(clock, "reactive_score"),
                    "report_level": "score",
                    "artifact_plan": asdict(plan),
                    "score_requirements": asdict(score_requirements),
                    "reactive_execution_mode": execution_mode,
                    "reactive_kernel_mode": kernel_mode,
                    "command_effective_phase": "next_bar",
                    "event_clock_contract": clock.to_metadata(),
                    "execution_contract_id": clock.contract_id,
                    "emitted_command_count": int(emitted_command_count),
                    "emitted_executable_command_count": int(emitted_executable_command_count),
                    "ignored_commands_after_end": int(ignored_commands_after_end),
                    "strategy_callback_count": int(callback_count),
                    "static_replay_available": False,
                    "reactive_static_replay_count": 0,
                    "reactive_session_liquidated": bool(session.liquidated),
                    "reactive_session_liquidation_bar": int(session.liquidation_bar),
                    "execution_counters": dict(getattr(session, "execution_counters", {})),
                    "strategy_boundary": strategy_adapter.diagnostics,
                    "strategy_context_requirements": asdict(strategy_adapter.requirements),
                    "observability": observability,
                    "execution_plan_fingerprint": execution_plan.plan_fingerprint,
                    "strategy_projection_fingerprint": execution_plan.projection_fingerprint,
                    **self._backend_selection_metadata(backend_selection),
                },
            )
        result_adapt_started_ns = perf_counter_ns()
        replay_result = None
        if replay_required:
            replay_result = self.run_order_commands(
                datetime_index=idx,
                commands=tuple(emitted),
                closes={},
                contract_size=contract_size,
                leverage=leverage,
                fee_rate=fee_rate,
                symbols=symbol_list,
                market_arrays=market_arrays,
                instruments=instruments,
                qty_step=qty_step,
                lot_size=lot_size,
                slot_size=slot_size,
                min_qty=min_qty,
                min_notional=min_notional,
                report_level=level,
                audit_sink=audit_sink,
                audit_sink_path=audit_sink_path,
                _prepared_opens_arr=opens_arr,
                execution_contract=clock,
                _force_python_backend=True,
            )
        oracle_verify_started_ns = perf_counter_ns()
        if replay_result is not None:
            primary_fingerprint = self._reactive_financial_fingerprint(session, replay=False)
            oracle_fingerprint = self._reactive_financial_fingerprint(replay_result, replay=True)
            try:
                self._assert_reactive_session_replay_parity(session, replay_result)
            except AuditMismatchError as exc:
                self._runtime_telemetry.record_shadow(
                    route_id="reactive_python_callback_v2_v3",
                    primary_fingerprint=primary_fingerprint,
                    oracle_fingerprint=oracle_fingerprint,
                    evidence_dir=self._shadow_evidence_dir(),
                    details={
                        "error": str(exc),
                        "execution_contract_id": clock.contract_id,
                        "backend_requested": backend_selection.requested,
                        "backend_resolved": backend_selection.resolved,
                    },
                )
                raise
            else:
                # The parity oracle is tolerance-based. Record the primary
                # digest for both sides after that certified comparison rather
                # than turning harmless sub-tolerance noise into an incident.
                self._runtime_telemetry.record_shadow(
                    route_id="reactive_python_callback_v2_v3",
                    primary_fingerprint=primary_fingerprint,
                    oracle_fingerprint=primary_fingerprint,
                    details={"oracle_raw_fingerprint": oracle_fingerprint},
                )
        oracle_verify_ns = perf_counter_ns() - oracle_verify_started_ns if replay_result is not None else 0
        report_build_started_ns = perf_counter_ns()
        final_result = self._reactive_session_result(
            session=session,
            symbol_list=symbol_list,
            market_arrays=market_arrays,
            leverages=leverages,
            report_level=level,
            plan=plan,
            replay_result=None,
            primary_commands=tuple(emitted_audit_tape),
            quantity_preflight=quantity_preflight_summary,
            audit_sink=audit_sink,
            audit_sink_path=audit_sink_path,
        )
        observability["report_build_ns"] = int(perf_counter_ns() - report_build_started_ns)
        engine_name = _event_engine_name(clock, "reactive_single_pass")
        final_result.metadata.update(
            {
                "engine": engine_name,
                **self._backend_selection_metadata(backend_selection),
                "reactive_execution_mode": execution_mode,
                "reactive_kernel_mode": kernel_mode,
                "command_effective_phase": "next_bar",
                "event_clock_contract": clock.to_metadata(),
                "execution_contract_id": clock.contract_id,
                "emitted_command_tape": tuple(emitted_audit_tape) if plan.keep_command_tape else (),
                "emitted_command_tape_retained": bool(plan.keep_command_tape),
                "emitted_command_count": int(emitted_command_count),
                "emitted_executable_command_count": int(emitted_executable_command_count),
                "ignored_commands_after_end": int(ignored_commands_after_end),
                "strategy_callback_count": int(callback_count),
                "static_replay_available": bool(replay_result is not None),
                "reactive_static_replay_count": int(replay_result is not None),
                "reactive_context_builder": "incremental_session_v1",
                "reactive_incremental_compile_replays": 0,
                "reactive_session_liquidated": bool(session.liquidated),
                "reactive_session_liquidation_bar": int(session.liquidation_bar),
                "strategy_boundary": strategy_adapter.diagnostics,
                "strategy_context_requirements": asdict(strategy_adapter.requirements),
                "reactive_retention_requirements": asdict(score_requirements),
                "audit_mode": effective_audit_mode,
                "audit_mode_requested": requested_audit_mode or (
                    "verify_against_oracle" if kernel_mode == "replay_certified" else "native_trace"
                ),
                "oracle_sample_rate": float(self.config.oracle_sample_rate),
                "oracle_sampled": bool(
                    requested_audit_mode == "dual_run_sampled" and replay_required
                ),
                "primary_engine_runs": 1,
                "oracle_engine_runs": int(replay_required),
                "oracle_verified": bool(replay_result is not None),
                "oracle_backend": "python_static_lifecycle" if replay_result is not None else None,
                "state_owner": "rust" if backend_selection.resolved == "rust" else "python",
                "authoritative_mutable_state_count": 1,
                "python_shadow_accounting": False,
                "observability": observability,
                "execution_plan_fingerprint": execution_plan.plan_fingerprint,
                "strategy_projection_fingerprint": execution_plan.projection_fingerprint,
            }
        )
        if provenance_batches is not None:
            from .native_event_chronological_tape import callback_tape_provenance
            from ..core.wfo_contracts import strategy_fingerprint

            final_result.metadata["chronological_command_provenance_v1"] = callback_tape_provenance(
                chronology=self.config.chronology, idx=idx, symbols=symbol_list,
                commands=emitted, batches=provenance_batches,
                producer={"strategy_id": strategy_adapter.strategy_id,
                          "strategy_fingerprint": strategy_fingerprint(type(strategy))},
            )
        observability["oracle_verify_ns"] = int(oracle_verify_ns)
        if replay_result is not None:
            final_result.metadata["single_pass_replay_certified"] = True
        observability["result_adapt_ns"] = int(perf_counter_ns() - result_adapt_started_ns)
        observability["total_ns"] = int(perf_counter_ns() - run_started_ns)
        if backend_selection.resolved == "rust":
            final_result.metadata["rust_r1_session_fills"] = tuple(session.fills) if plan.materialize_python_objects else ()
            final_result.metadata["rust_r1_session_events"] = tuple(session.events) if plan.keep_event_ledger else ()
        if execution_mode == "audit" and replay_result is not None:
            replay_last_pos = {
                symbol: float(replay_result.positions[f"Position_{symbol}"].iloc[-1])
                for symbol in symbol_list
            }
            session_last_pos = {symbol: float(session.current_pos[col]) for col, symbol in enumerate(symbol_list)}
            final_result.metadata["reactive_audit"] = {
                "final_equity_diff": float(abs(float(replay_result.equity.iloc[-1]) - float(session.equity))),
                "final_position_diff": {
                    symbol: float(abs(replay_last_pos.get(symbol, 0.0) - session_last_pos.get(symbol, 0.0)))
                    for symbol in symbol_list
                },
            }
        if level == "audit" and _normalize_native_event_audit_sink(
            self.config.audit_sink if audit_sink is None else audit_sink
        ) == "memory":
            self._attach_reactive_accounting_trace(
                final_result,
                contract_sizes=contract_sizes,
            )
        return final_result

    def run_strategy_score(
        self,
        *args,
        trading_days: int = 365,
        score_requirements: Optional[NativeEventScoreRequirements] = None,
        **kwargs,
    ) -> Union[NativeEventScoreResult, NativeEventScalarScoreResult]:
        """Execute a prepared reactive score without pandas/result materialization.

        This is an internal prepared-runner path. Public ``run_strategy`` keeps
        returning ``BacktestResultV2`` for every report level, including
        ``score``; callers that need an audit trace must use that public path.
        """
        kwargs.update(
            {
                "reactive_kernel_mode": "single_pass",
                "report_level": "score",
                "audit_sink": "none",
                "_score_requirements": score_requirements,
                "_return_score": True,
                "_trading_days": int(trading_days),
            }
        )
        result = self.run_strategy(*args, **kwargs)
        if not isinstance(result, (NativeEventScoreResult, NativeEventScalarScoreResult)):  # pragma: no cover
            raise TypeError("native-event direct score did not return a native-event score result")
        return result

    def run_compiled_tape_score(
        self,
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        compiled_commands: CompiledOrderCommandArrays,
        *,
        market_arrays: PreparedMarketArrays,
        opens: Optional[Dict[str, pd.Series] | np.ndarray] = None,
        contract_size: Union[float, Dict[str, float]] = 1.0,
        leverage: Optional[Union[float, Dict[str, float]]] = None,
        fee_rate: Optional[Union[float, Dict[str, float]]] = None,
        initial_capital: Optional[float] = None,
        maintenance_ratio: Optional[float] = None,
        slippage: Optional[float] = None,
        use_funding: Optional[bool] = None,
        trading_days: int = 365,
        instruments=None,
        qty_step=None,
        lot_size=None,
        slot_size=None,
        min_qty=None,
        min_notional=None,
    ) -> NativeEventScalarScoreResult:
        """Run a prepared static command tape and retain scalar state only.

        This is the Python-side apples-to-apples score contract for the Rust
        batched runner. It accepts already prepared market arrays and compiled
        commands, and executes the declared lifecycle clock without pandas
        reports or full ledgers. V3 next-open scoring requires explicit open
        prices: silently substituting close prices would change fill timing.
        The returned scalar contract remains compatible with
        :class:`RustBatchedScoreResult`.

        The method is intentionally internal-facing: quantity preflight and
        capability validation must happen before compiling the tape. It does
        not change the public endpoint default or the audit ``run_orders``
        contract. Chronological callers must pass the same instrument/quantity
        rules as audit; compiling commands alone does not preserve a lot lattice.
        """
        self._require_ambiguity_route(self._backend_selection)
        if market_arrays is None:
            raise ValueError("run_compiled_tape_score requires prepared market_arrays")
        if self.config.chronology is not None and not isinstance(compiled_commands, CompiledOrderCommandArrays):
            raise TypeError("chronological score requires CompiledOrderCommandArrays")
        idx = validate_datetime(datetime_index)
        symbol_list = list(compiled_commands.symbols)
        if not symbol_list:
            raise ValueError("compiled command tape must contain at least one symbol")
        if market_arrays.signature != self._market_signature(idx, symbol_list):
            raise ValueError("prepared market arrays do not match datetime_index/symbols")
        if compiled_commands.index_signature != market_arrays.signature:
            raise ValueError("compiled commands do not match prepared market arrays")

        clock = require_active_event_clock_contract(self.config.execution_contract)
        if opens is None:
            if clock.contract_id in CHRONOLOGICAL_CONTRACT_IDS:
                raise ValueError(
                    "run_compiled_tape_score with " + clock.contract_id + " requires explicit opens"
                )
            opens_arr = np.ascontiguousarray(market_arrays.closes, dtype=np.float64)
        elif isinstance(opens, np.ndarray):
            opens_arr = np.ascontiguousarray(np.asarray(opens, dtype=np.float64))
            if opens_arr.shape != market_arrays.closes.shape:
                raise ValueError("prepared score opens must match prepared market (bars, symbols) shape")
        else:
            open_map = align_series(opens, symbol_list, idx)
            opens_arr = np.ascontiguousarray(
                np.column_stack([open_map[symbol].to_numpy(dtype=np.float64) for symbol in symbol_list])
            )

        contract_sizes = self._per_symbol_array(contract_size, symbol_list, default=1.0, positive=True)
        leverages = self._per_symbol_array(
            self.config.account.leverage if leverage is None else leverage,
            symbol_list,
            default=self.config.account.leverage,
            positive=True,
        )
        configured_fee = self.config.fee_rate if fee_rate is None else fee_rate
        fee_rates = self._per_symbol_array(configured_fee, symbol_list, default=0.0)
        initial = float(self.config.account.initial_capital if initial_capital is None else initial_capital)
        maint = float(
            self.config.account.maintenance_ratio if maintenance_ratio is None else maintenance_ratio
        )
        slip = float(self.config.execution.slippage_rate if slippage is None else slippage)
        funding_enabled = bool(self.config.use_funding if use_funding is None else use_funding)
        if initial <= 0.0 or maint < 0.0 or slip < 0.0 or np.any(contract_sizes <= 0.0) or np.any(leverages <= 0.0):
            raise ValueError("invalid scalar score account or execution configuration")

        if self.config.chronology is not None:
            from .native_event_chronological_score import run_score
            constraints=self._quantity_constraints(symbol_list,instruments=instruments,
                qty_step=qty_step,lot_size=lot_size,slot_size=slot_size,min_qty=min_qty,min_notional=min_notional)
            from ..core.venue_command import VenueExecutionCheck
            VenueExecutionCheck(idx, self.config.chronology, self.config.account, self.config.execution,
                                symbol_list, contract_sizes, constraints, instruments=instruments).validate(
                command for _, command in compiled_commands.sorted_commands)
            return run_score(self, idx=idx, symbols=symbol_list, compiled=compiled_commands,
                market_arrays=market_arrays, opens_arr=opens_arr, contract_sizes=contract_sizes,
                leverages=leverages, fee_rates=fee_rates, initial=initial, maint=maint, slip=slip,
                funding_enabled=funding_enabled, trading_days=trading_days,constraints=constraints)

        from ..core.venue_command import bound
        if any(bound(command) for _, command in compiled_commands.sorted_commands):
            raise ValueError("venue execution requires the original V4 clock")
        if instruments is not None or any(v is not None for v in (qty_step,lot_size,slot_size,min_qty,min_notional)):
            raise NotImplementedError('compiled legacy score does not transport quantity constraints; use an explicit chronological profile')

        if self._backend_selection.resolved == "rust":
            runner = RustFullRunner(
                idx=idx,
                symbols=symbol_list,
                market_arrays=market_arrays,
                contract_sizes=contract_sizes,
                leverages=leverages,
                fee_rates=fee_rates,
                initial_capital=initial,
                maintenance_ratio=maint,
                slippage=slip,
                use_funding=funding_enabled,
                opens_arr=opens_arr,
                event_contract=clock,
                native_static_abi=self.config.native_static_abi,
                native_order_ambiguity_capture_limit=self.config.native_order_ambiguity_capture_limit,
            )
            # Metrics still need dense equity/position paths, but never an
            # audit ledger. ABI 0.5 compact is therefore the narrowest exact
            # public score input; API 0.4 remains only explicit rollback.
            if runner.native_static_abi == "0.5":
                compact_output = runner.run_tape_typed(compiled_commands, profile="compact")
                audit = RustFullAuditResult.from_compact_payload(
                    compact_output,
                    n_bars=len(idx),
                    n_symbols=len(symbol_list),
                    id_values=tuple(compiled_commands.id_values),
                )
                native_result_adapter = NativeResultV2Adapter(compact_output)
                native_metric_v2 = dict(native_result_adapter.metrics)
                native_result_v2 = {
                    "result_version": native_result_adapter.header.result_version,
                    "request_fingerprint": native_result_adapter.header.request_fingerprint,
                    "template_fingerprint": native_result_adapter.header.template_fingerprint,
                    "workload_kind": native_result_adapter.header.workload_kind,
                    "runtime_class": native_result_adapter.header.runtime_class,
                    "output_profile": native_result_adapter.header.output_profile,
                }
            else:
                compact_payload = runner.run_tape_compact(compiled_commands)
                audit = RustFullAuditResult.from_compact_payload(
                    compact_payload,
                    n_bars=len(idx),
                    n_symbols=len(symbol_list),
                    id_values=tuple(compiled_commands.id_values),
                )
                native_metric_v2 = {}
                native_result_v2 = {}
            equity = np.ascontiguousarray(np.asarray(audit.equity, dtype=np.float64))
            positions = np.ascontiguousarray(np.asarray(audit.positions, dtype=np.float64))
            returns = np.zeros_like(equity)
            if len(equity) > 1:
                with np.errstate(divide="ignore", invalid="ignore"):
                    returns[1:] = equity[1:] / equity[:-1] - 1.0
                returns[~np.isfinite(returns)] = 0.0
            from ..metrics.performance import compute_performance_metrics

            metrics = compute_performance_metrics(
                timestamps=idx,
                equity=equity,
                returns=returns,
                positions=positions,
                symbols=tuple(symbol_list),
                initial_capital=initial,
                liquidated=bool(audit.liquidated),
                trading_days=int(trading_days),
            )
            metadata = {
                "backend": "native_event",
                "engine": "event_v2_compiled_tape_score_facade_rust_full",
                "report_level": "score",
                "score_pandas_materialized": False,
                "score_full_ledgers_materialized": False,
                "compiled_tape_commands": int(compiled_commands.n_commands),
                "compiled_tape_symbols": tuple(symbol_list),
                "use_funding": funding_enabled,
                "total_fee": float(audit.total_fee),
                "total_funding": float(audit.total_funding),
                "total_turnover": float(audit.total_turnover),
                "lifecycle_counters": {
                    "fill_count": int(audit.fill_count),
                    "event_count": int(audit.event_count),
                    "rejected_count": int(audit.rejected_count),
                    "canceled_count": int(audit.canceled_count),
                },
                "trading_days": int(trading_days),
                "rust_contract": "native_event_v2_full_contract",
                "native_static_abi": runner.native_static_abi,
                "native_static_execution_boundary_calls": 1,
                "rust_audit_replay": False,
                "native_metric_v2": native_metric_v2,
                "native_result_v2": native_result_v2,
            }
            if self.config.native_order_ambiguity_capture_limit is not None:
                from ..core.order_ambiguity import native_order_ambiguity_request_metadata
                metadata.update(native_order_ambiguity_request_metadata(self.config.native_order_ambiguity_capture_limit))
                metadata["order_ambiguity_history_v1"] = runner.order_ambiguity.metadata()
            metrics.update({
                "total_fee": float(audit.total_fee),
                "total_funding": float(audit.total_funding),
                "total_turnover": float(audit.total_turnover),
                "max_initial_margin": float(audit.max_initial_margin),
                "max_maintenance_margin": float(audit.max_maintenance_margin),
            })
            return NativeEventScalarScoreResult(
                final_equity=float(audit.equity[-1]),
                final_positions=np.asarray(audit.positions[-1], dtype=np.float64),
                fill_count=int(audit.fill_count),
                rejection_count=int(audit.rejected_count),
                cancellation_count=int(audit.canceled_count),
                liquidated=bool(audit.liquidated),
                liquidation_bar=int(audit.liquidation_bar),
                metrics=metrics,
                metadata=metadata,
            )

        compiled_commands = bind_compiled_command_tape(
            compiled_commands, idx, market_arrays.signature, symbol_list,
        )
        requirements = NativeEventScoreRequirements(
            need_trade_stats=True,
            need_context_fills=False,
            need_context_events=False,
            need_context_active_orders=False,
            need_context_positions=False,
            need_context_margin=False,
        )
        volumes_arr = np.zeros_like(opens_arr, dtype=np.float64)
        session = _NativeEventReactiveSession(
            idx=idx,
            symbols=symbol_list,
            market_arrays=market_arrays,
            opens_arr=opens_arr,
            volumes_arr=volumes_arr,
            constraints=self._quantity_constraints(symbol_list),
            contract_sizes=contract_sizes,
            leverages=leverages,
            fee_rates=fee_rates,
            initial_capital=initial,
            maintenance_ratio=maint,
            slippage=slip,
            use_funding=funding_enabled,
            event_contract=self.config.execution_contract,
            retain_terminal_orders=False,
            score_requirements=requirements,
        )
        session.online_score.trading_days = int(trading_days)

        for bar in range(len(idx)):
            start = int(compiled_commands.command_ptr[bar])
            stop = int(compiled_commands.command_ptr[bar + 1])
            if stop > start:
                session.schedule(
                    bar,
                    tuple(compiled_commands.sorted_commands[row][1] for row in range(start, stop)),
                )
        session.process_bar(len(idx) - 1)
        result = self._reactive_session_score_result(
            session=session,
            symbol_list=symbol_list,
            leverages=leverages,
            requirements=requirements,
            trading_days=int(trading_days),
            metadata={
                "backend": "native_event",
                "engine": "event_v2_compiled_tape_scalar_python",
                "report_level": "score",
                "score_pandas_materialized": False,
                "score_full_ledgers_materialized": False,
                "compiled_tape_commands": int(compiled_commands.n_commands),
                "compiled_tape_symbols": tuple(symbol_list),
                "use_funding": funding_enabled,
                "total_fee": float(session.total_fee),
                "total_funding": float(session.total_funding),
                "total_turnover": float(session.total_turnover),
            },
        )
        if not isinstance(result, NativeEventScalarScoreResult):  # pragma: no cover
            raise TypeError("compiled tape scalar path unexpectedly retained dense accounting")
        return result

    def run_orders(
        self,
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        orders: Sequence[OrderIntent],
        closes: Dict[str, pd.Series],
        highs: Optional[Dict[str, pd.Series]] = None,
        lows: Optional[Dict[str, pd.Series]] = None,
        funding_rate: Optional[Union[float, pd.Series, Dict]] = None,
        contract_size: Union[float, Dict[str, float]] = 1.0,
        leverage: Optional[Union[float, Dict[str, float]]] = None,
        fee_rate: Optional[Union[float, Dict[str, float]]] = None,
        symbols: Optional[List[str]] = None,
        market_arrays: Optional[PreparedMarketArrays] = None,
        compiled_orders: Optional[CompiledOrderArrays] = None,
        instruments: Optional[Union[Dict[str, InstrumentSpec], List[InstrumentSpec]]] = None,
        qty_step: Optional[Union[float, Dict[str, float]]] = None,
        lot_size: Optional[Union[float, Dict[str, float]]] = None,
        slot_size: Optional[Union[float, Dict[str, float]]] = None,
        min_qty: Optional[Union[float, Dict[str, float]]] = None,
        min_notional: Optional[Union[float, Dict[str, float]]] = None,
        _retain_account_attribution: bool = False,
        _market_target_units: Optional[Sequence[float]] = None,
        _package_prechecked: object = None,
    ) -> BacktestResultV2:
        self._reject_ambiguity_route("legacy OrderIntent execution")
        if require_active_event_clock_contract(self.config.execution_contract).contract_id != EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE:
            raise NotImplementedError("legacy OrderIntent execution does not implement the selected clock; "
                "use the event_driven lifecycle facade with OrderCommand inputs for V3/V4")
        idx = validate_datetime(datetime_index)
        symbol_list = symbols or list(market_arrays.symbols if market_arrays is not None and not closes else closes)
        if any(order.tif is TimeInForce.GTD for order in orders):
            raise NotImplementedError("GTD requires an OrderCommand with an explicit expiry clock")

        if market_arrays is None:
            market_arrays = self.prepare_market_arrays(
                datetime_index=idx,
                closes=closes,
                highs=highs,
                lows=lows,
                funding_rate=0.0 if funding_rate is None else funding_rate,
                symbols=symbol_list,
            )
        elif market_arrays.signature != self._market_signature(idx, symbol_list) or not market_arrays.idx.equals(idx):
            raise ValueError("prepared market arrays do not match datetime_index/symbols")
        else:
            self._bind_raw_prepared_market(market_arrays, idx, symbol_list, closes, highs, lows, funding_rate)
        tradable = build_tradable_matrix(None, idx, symbol_list, market_arrays.closes)
        if market_arrays.observed_close is not None:
            tradable &= market_arrays.observed_close
        if tradable.all():
            tradable = None
            high_values, low_values = market_arrays.highs, market_arrays.lows
        else:
            high_values = np.where(tradable, market_arrays.highs, market_arrays.closes)
            low_values = np.where(tradable, market_arrays.lows, market_arrays.closes)

        contract_sizes = self._per_symbol_array(contract_size, symbol_list, default=1.0, positive=True)
        constraints = self._quantity_constraints(
            symbol_list,
            instruments=instruments,
            qty_step=qty_step,
            lot_size=lot_size,
            slot_size=slot_size,
            min_qty=min_qty,
            min_notional=min_notional,
        )
        if compiled_orders is not None:
            if not isinstance(compiled_orders, CompiledOrderArrays):
                raise TypeError("compiled orders require CompiledOrderArrays")
            compiled_orders = require_compiled_tape_source(compiled_orders, orders, idx, symbol_list)
        if _market_target_units is None:
            effective_orders, quantity_preflight = self._apply_order_quantity_constraints(
                idx=idx,
                orders=orders,
                closes=market_arrays.closes,
                symbol_list=symbol_list,
                contract_sizes=contract_sizes,
                constraints=constraints,
            )
            if quantity_preflight["changed_count"] or quantity_preflight["dropped_count"]:
                compiled_orders = None
                orders = tuple(effective_orders)
        else:
            effective_orders = tuple(orders)
            if compiled_orders is not None or len(_market_target_units) != len(orders) or any(
                order.order_type is not OrderType.MARKET for order in orders
            ):
                raise ValueError("market targets require one target per uncompiled market intent")
            quantity_preflight = {"authority": "actual_market_delta", "changed_count": 0,
                                  "dropped_count": 0, "dropped_orders": []}

        if compiled_orders is None:
            compiled_orders = self.compile_orders(datetime_index=idx, orders=effective_orders, symbols=symbol_list)
        elif (
            compiled_orders.index_signature != market_arrays.signature
            or compiled_orders.symbols != tuple(symbol_list)
        ):
            raise ValueError("compiled orders do not match prepared market arrays")
        n_orders = compiled_orders.n_orders
        resolved_delta = None
        market_targets = None
        if _market_target_units is not None:
            requested = np.asarray(_market_target_units, dtype=np.float64)[compiled_orders.original_index]
            if not np.isfinite(requested).all():
                raise ValueError("market target units must be finite")
            market_targets = np.asarray([
                quantize_signed_quantity(target, 1.0, qty_step=constraints.qty_step[col])
                for target, col in zip(requested, compiled_orders.order_symbol)
            ], dtype=np.float64)
            resolved_delta = np.zeros(n_orders, dtype=np.float64)
        attribution = (np.zeros((len(idx), len(symbol_list), 4), dtype=np.float64)
                       if _retain_account_attribution else None)
        leverages = self._per_symbol_array(
            self.config.account.leverage if leverage is None else leverage,
            symbol_list,
            default=self.config.account.leverage,
            positive=True,
        )
        fee_rates = self._per_symbol_array(
            self.config.fee_rate if fee_rate is None else fee_rate,
            symbol_list,
            default=0.0,
        )

        (
            equity_arr,
            pos_arr,
            fee_arr,
            turnover_arr,
            funding_arr,
            init_margin_arr,
            maint_margin_arr,
            rejected_bar,
            canceled_bar,
            order_status,
            reject_code,
            fill_bar,
            fill_qty,
            fill_price,
            fill_fee,
            liq_flag,
            liq_idx,
            liq_reason,
        ) = _engine_event_v1(
            n_bars=len(idx),
            n_syms=len(symbol_list),
            n_orders=n_orders,
            order_ptr=compiled_orders.order_ptr,
            order_symbol=compiled_orders.order_symbol,
            order_side=compiled_orders.order_side,
            order_type=compiled_orders.order_type,
            order_qty=compiled_orders.order_qty,
            order_price=compiled_orders.order_price,
            order_tif=compiled_orders.order_tif,
            highs=high_values,
            lows=low_values,
            closes=market_arrays.closes,
            funding_rates=market_arrays.funding,
            is_funding_bar=market_arrays.is_funding_bar,
            init_capital=self.config.account.initial_capital,
            leverages=leverages,
            maint_ratio=self.config.account.maintenance_ratio,
            fee_rates=fee_rates,
            contract_sizes=contract_sizes,
            slippage=self.config.execution.slippage_rate,
            use_funding=bool(self.config.use_funding),
            attribution=attribution,
            order_reduce_only=np.asarray([item[1].reduce_only for item in compiled_orders.sorted_orders], dtype=np.bool_),
            market_target_units=market_targets,
            package_prechecked=_package_prechecked is _ATOMIC_ADMISSION,
            resolved_order_delta=resolved_delta,
            target_min_qty=constraints.min_qty,
            target_min_notional=constraints.min_notional,
            tradable=tradable,
        )

        fills = self._build_fills(compiled_orders.sorted_orders, idx, fill_bar, fill_qty, fill_price, fill_fee,
                                  resolved_delta=resolved_delta)
        equity = pd.Series(equity_arr, index=idx, name="equity")
        positions = pd.DataFrame(
            {f"Position_{s}": pos_arr[:, j] for j, s in enumerate(symbol_list)},
            index=idx,
        )
        close_df = pd.DataFrame(
            {f"Close_{s}": market_arrays.closes[:, j] for j, s in enumerate(symbol_list)},
            index=idx,
        )

        diagnostics = pd.DataFrame(
            {
                "turnover": turnover_arr,
                "rejected_orders": rejected_bar,
                "canceled_orders": canceled_bar,
            },
            index=idx,
        )
        order_report = pd.DataFrame(
            {
                "original_index": compiled_orders.original_index,
                "status": order_status,
                "reject_code": reject_code,
                "fill_bar": fill_bar,
                "fill_qty": fill_qty,
                "fill_price": fill_price,
                "fill_fee": fill_fee,
            }
        )
        if resolved_delta is not None:
            order_report["resolved_signed_qty"] = resolved_delta
        order_report = order_report.sort_values("original_index", kind="stable")

        result = BacktestResultV2(
            equity=equity,
            returns=equity.pct_change().fillna(0.0),
            positions=positions,
            closes=close_df,
            symbols=symbol_list,
            initial_capital=self.config.account.initial_capital,
            leverage=float(np.mean(leverages)),
            liquidated=bool(liq_flag),
            liquidation_bar=int(liq_idx),
            orders=tuple(orders),
            fills=tuple(fills),
            fees=pd.Series(fee_arr, index=idx, name="fees"),
            funding=pd.Series(funding_arr, index=idx, name="funding"),
            margin=pd.DataFrame(
                {
                    "initial_margin": init_margin_arr,
                    "maintenance_margin": maint_margin_arr,
                },
                index=idx,
            ),
            diagnostics=diagnostics,
            metadata={
                "backend": "native_event",
                "engine": "event_v1",
                "fee_rate_oneway": self._fee_rate_metadata(fee_rates, symbol_list),
                "slippage_bps": self.config.execution.slippage_bps,
                "order_report": order_report,
                "quantity_constraints": constraints.as_dict(),
                "quantity_preflight": quantity_preflight,
                **({"_executed_account_attribution": attribution,
                    "leg_pnl_authority": "executed_account_buffers_v1"} if attribution is not None else {}),
                **capacity_metadata(self.config.account.initial_capital, leverages, symbol_list),
                "liquidation_reason": int(liq_reason),
            },
        )
        disclose_funding_floor(result, contract_sizes)
        return retain_capital_prefix_on_deficit(result, self.config.account.maintenance_ratio)

    @staticmethod
    def _apply_order_quantity_constraints(
        *,
        idx: pd.DatetimeIndex,
        orders: Sequence[OrderIntent],
        closes: np.ndarray,
        symbol_list: List[str],
        contract_sizes: np.ndarray,
        constraints,
    ) -> tuple[tuple[OrderIntent, ...], Dict]:
        if not constraints.enabled:
            return tuple(orders), {"changed_count": 0, "dropped_count": 0, "dropped_orders": []}
        sym_to_col = {symbol: j for j, symbol in enumerate(symbol_list)}
        changed = 0
        dropped = []
        out: list[OrderIntent] = []
        idx_ns = idx.view("int64")
        for order_idx, order in enumerate(orders):
            col = sym_to_col[order.symbol]
            ts = pd.Timestamp(order.timestamp)
            if ts.tz is None:
                ts = ts.tz_localize("UTC")
            else:
                ts = ts.tz_convert("UTC")
            bar = int(np.searchsorted(idx_ns, ts.value, side="left"))
            if bar >= len(idx):
                bar = len(idx) - 1
            price = float(order.price) if order.price is not None else float(closes[bar, col])
            signed = order.signed_qty
            q = abs(
                quantize_signed_quantity(
                    signed,
                    price,
                    float(contract_sizes[col]),
                    float(constraints.qty_step[col]),
                    0.0 if order.reduce_only else float(constraints.min_qty[col]),
                    0.0 if order.reduce_only else float(constraints.min_notional[col]),
                )
            )
            if q <= 0.0:
                dropped.append({"original_index": order_idx, "symbol": order.symbol, "requested_qty": float(order.qty)})
                continue
            if abs(q - float(order.qty)) > 1e-12:
                changed += 1
                out.append(
                    OrderIntent(
                        timestamp=order.timestamp,
                        symbol=order.symbol,
                        side=order.side,
                        order_type=order.order_type,
                        qty=q,
                        price=order.price,
                        trigger_price=order.trigger_price,
                        tif=order.tif,
                        reduce_only=order.reduce_only,
                        order_id=order.order_id,
                        tag=order.tag,
                        metadata={**order.metadata, "requested_qty": float(order.qty), "quantity_quantized": True},
                    )
                )
            else:
                out.append(order)
        return tuple(out), {"changed_count": changed, "dropped_count": len(dropped), "dropped_orders": dropped}

    @staticmethod
    def _apply_command_quantity_constraints(
        *,
        idx: pd.DatetimeIndex,
        commands: Sequence[OrderCommand],
        closes: np.ndarray,
        symbol_list: List[str],
        contract_sizes: np.ndarray,
        constraints,
        defer_notional: bool = False,
    ) -> tuple[tuple[OrderCommand, ...], Dict]:
        rule={"requested_quantity_rule":REQUESTED_QUANTITY_RULE_V2} if defer_notional else {}
        quantize=quantize_requested_quantity_v2 if defer_notional else quantize_signed_quantity
        if not constraints.enabled:
            return tuple(commands), {"changed_count": 0, "dropped_count": 0, "dropped_orders": [],**rule}
        sym_to_col = {symbol: j for j, symbol in enumerate(symbol_list)}
        changed = 0
        dropped = []
        out: list[OrderCommand] = []
        idx_ns = idx.view("int64")
        for command_idx, command in enumerate(commands):
            if (deferred_target_quantity(command) if defer_notional else
                    command.portfolio_target is not None or command.metadata.get('portfolio_target_derived_placeholder')):
                out.append(command)
                continue
            if command.action not in (OrderAction.PLACE, OrderAction.REPLACE) or command.symbol is None:
                out.append(command)
                continue
            if command.symbol not in sym_to_col:
                raise ValueError(f"command symbol {command.symbol!r} is not in symbols")
            col = sym_to_col[command.symbol]
            if defer_notional:
                price = 1.0
            else:
                ts = pd.Timestamp(command.timestamp)
                if ts.tz is None:
                    ts = ts.tz_localize("UTC")
                else:
                    ts = ts.tz_convert("UTC")
                bar = int(np.searchsorted(idx_ns, ts.value, side="left"))
                if bar >= len(idx):
                    bar = len(idx) - 1
                price = float(command.price) if command.price is not None else float(closes[bar, col])
            signed = command.signed_qty
            q = abs(
                quantize(
                    signed,
                    price,
                    float(contract_sizes[col]),
                    float(constraints.qty_step[col]),
                    0.0 if command.reduce_only else float(constraints.min_qty[col]),
                    0.0 if command.reduce_only or defer_notional else float(constraints.min_notional[col]),
                )
            )
            if q <= 0.0:
                dropped.append(
                    {
                        "original_index": command_idx,
                        "symbol": command.symbol,
                        "requested_qty": None if command.qty is None else float(command.qty),
                    }
                )
                continue
            if command.qty is not None and (q!=float(command.qty) if defer_notional else abs(q-float(command.qty))>1e-12):
                changed += 1
                out.append(
                    replace(
                        command,
                        qty=q,
                        metadata={
                            **command.metadata,
                            "requested_qty": float(command.qty),
                            "quantity_quantized": True,
                        },
                    )
                )
            else:
                out.append(command)
        return tuple(out), {"changed_count": changed, "dropped_count": len(dropped), "dropped_orders": dropped,**rule}

    @staticmethod
    def _reactive_session_score_result(
        *,
        session,
        symbol_list: List[str],
        leverages: np.ndarray,
        requirements: NativeEventScoreRequirements,
        trading_days: int,
        metadata: Dict[str, object],
    ) -> NativeEventScoreResult:
        """Build direct score arrays from session state without pandas objects."""
        if (getattr(session, "chronology", None) is not None
            and require_active_event_clock_contract(session.event_contract).contract_id not in CHRONOLOGICAL_CONTRACT_IDS):
            raise NotImplementedError("internal chronology is not a public V2/V3 score contract")
        idx = getattr(session, "result_idx", session.idx)
        window = getattr(session, "window", None)
        start = 0 if window is None else int(window.start)
        end = len(session.idx) if window is None else int(window.end)
        absolute_liquidation_bar = int(session.liquidation_bar)
        liquidation_bar = (
            absolute_liquidation_bar - start if absolute_liquidation_bar >= start else -1
        )
        required = {
            "equity_path": session.equity_path,
            "pos_path": session.pos_path,
            "fee_path": session.fee_path,
            "funding_path": session.funding_path,
            "initial_margin_path": session.initial_margin_path,
            "maintenance_margin_path": session.maintenance_margin_path,
        }
        counters = {
            "fill_count": int(session.fill_count),
            "event_count": int(session.event_count),
            "rejected_count": int(session.rejected_count),
            "canceled_count": int(session.canceled_count),
            "filled_command_count": int(session.fill_count),
            "pending_command_count": int(len(getattr(session, "_active_snapshot_cache", ())),),
            "expired_event_count": int(getattr(session, "expired_count", 0)),
        }
        score_metadata = {
            **metadata,
            **(window.metadata() if window is not None else {}),
            "lifecycle_counters": counters,
            "execution_counters": dict(getattr(session, "execution_counters", {})),
            "score_direct_arrays": True,
            "score_pandas_materialized": False,
            "score_full_ledgers_materialized": False,
            "score_requirements": asdict(requirements),
            "score_primitive_order_state": bool(getattr(session, "compact_score_state", False)),
            "trading_days": int(trading_days),
            "prepared_market_window": {
                "start_bar": start,
                "end_bar": end,
                "bar_coordinate": "absolute_prepared_market",
            },
            "bar_coordinate": "absolute_prepared_market" if start else "local_market",
            "prepared_market_bar_offset": start,
            "result_bar_coordinate": "window_local",
            "ledger_bar_coordinate": "absolute_prepared_market",
            "liquidation_bar_coordinate": "window_local",
            "absolute_liquidation_bar": absolute_liquidation_bar,
        }
        capture_limit = getattr(session, "native_order_ambiguity_capture_limit", None)
        if capture_limit is not None:
            from ..core.order_ambiguity import native_order_ambiguity_request_metadata
            score_metadata.update(native_order_ambiguity_request_metadata(capture_limit))
            score_metadata["order_ambiguity_history_v1"] = session.order_ambiguity_history().metadata()
        if getattr(session, "chronology", None) is not None:
            score_metadata.update(chronological_profile_v1=session.chronology.to_metadata(),
                execution_policy_fingerprint=session.chronology.fingerprint,
                chronology_journal_retained=False)
        if getattr(session,'liquidation_execution',None) is not None:
            score_metadata['liquidation_execution_v1']=session.liquidation_execution.to_metadata()
        all_paths = all(value is not None for value in required.values())
        if all_paths:
            equity = required["equity_path"]
            returns = np.zeros_like(equity)
            if len(equity) > 1:
                with np.errstate(divide="ignore", invalid="ignore"):
                    returns[1:] = equity[1:] / equity[:-1] - 1.0
                returns[~np.isfinite(returns)] = 0.0
            accounting = NativeAccountingArrays(
                timestamps=np.ascontiguousarray(idx.asi8, dtype=np.int64),
                equity=equity,
                returns=returns,
                positions=required["pos_path"],
                fees=required["fee_path"],
                funding=required["funding_path"],
                initial_margin=required["initial_margin_path"],
                maintenance_margin=required["maintenance_margin_path"],
                symbols=tuple(symbol_list),
                initial_capital=float(session.initial_capital),
                leverage=float(np.mean(leverages)),
                liquidated=bool(session.liquidated),
                liquidation_bar=liquidation_bar,
            )
            from ..metrics.performance import compute_performance_metrics

            metrics = compute_performance_metrics(
                timestamps=idx,
                equity=accounting.equity,
                returns=accounting.returns,
                positions=accounting.positions,
                symbols=accounting.symbols,
                initial_capital=accounting.initial_capital,
                liquidated=bool(session.liquidated),
                trading_days=int(trading_days),
            )
            return NativeEventScoreResult(
                accounting=accounting,
                final_positions=accounting.positions[-1].copy(),
                fill_count=counters["fill_count"],
                rejection_count=counters["rejected_count"],
                cancellation_count=counters["canceled_count"],
                liquidated=bool(session.liquidated),
                liquidation_bar=liquidation_bar,
                metrics=metrics,
                metadata=score_metadata,
            )

        online = getattr(session, "online_score", None)
        if online is None:
            raise RuntimeError("scalar native-event score requires online metric state")
        metrics = online.finish(idx)
        metrics["liquidated"] = bool(session.liquidated)
        metrics["total_fee"] = float(getattr(session, "total_fee", 0.0))
        metrics["total_funding"] = float(getattr(session, "total_funding", 0.0))
        metrics["total_turnover"] = float(getattr(session, "total_turnover", 0.0))
        metrics["max_initial_margin"] = float(online.max_initial_margin)
        metrics["max_maintenance_margin"] = float(online.max_maintenance_margin)
        score_metadata["score_scalar"] = True
        score_metadata["score_retained_paths"] = {
            name: bool(value is not None) for name, value in required.items()
        }
        score_metadata["total_fee"] = float(getattr(session, "total_fee", 0.0))
        score_metadata["total_funding"] = float(getattr(session, "total_funding", 0.0))
        score_metadata["total_turnover"] = float(getattr(session, "total_turnover", 0.0))
        return NativeEventScalarScoreResult(
            final_equity=float(online.last_equity),
            final_positions=np.asarray(session.current_pos, dtype=np.float64).copy(),
            fill_count=counters["fill_count"],
            rejection_count=counters["rejected_count"],
            cancellation_count=counters["canceled_count"],
            liquidated=bool(session.liquidated),
            liquidation_bar=liquidation_bar,
            metrics=metrics,
            metadata=score_metadata,
        )

    def _reactive_session_result(
        self,
        *,
        session: _NativeEventReactiveSession,
        symbol_list: List[str],
        market_arrays: PreparedMarketArrays,
        leverages: np.ndarray,
        report_level: str,
        plan: NativeEventArtifactPlan,
        replay_result: Optional[BacktestResultV2],
        primary_commands: Sequence[OrderCommand],
        quantity_preflight: Optional[Mapping[str, object]],
        audit_sink: Optional[str],
        audit_sink_path: Optional[str],
    ) -> BacktestResultV2:
        if getattr(session, "poisoned", False):
            raise ExecutionInvariantError("event result requires an unpoisoned session")
        if getattr(session, "_bar_input_controller", None) is not None:
            from .native_bar_controller import prepare_result
            prepare_result(session)
            market_arrays = session.market_arrays
            leverages = session.leverages
        if (getattr(session, "chronology", None) is not None
            and require_active_event_clock_contract(session.event_contract).contract_id not in CHRONOLOGICAL_CONTRACT_IDS):
            raise NotImplementedError("internal chronology is not a public V2/V3 result contract")
        idx = getattr(session, "result_idx", session.idx)
        window = getattr(session, "window", None)
        start = 0 if window is None else int(window.start)
        end = len(session.idx) if window is None else int(window.end)
        market_slice = slice(None) if window is None else window.slice
        absolute_liquidation_bar = int(session.liquidation_bar)
        liquidation_bar = (
            absolute_liquidation_bar - start if absolute_liquidation_bar >= start else -1
        )
        clock = require_active_event_clock_contract(session.event_contract)
        equity = pd.Series(session.equity_path.copy(), index=idx, name="equity")
        returns = equity.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0)
        positions = pd.DataFrame(
            {f"Position_{symbol}": session.pos_path[:, j].copy() for j, symbol in enumerate(symbol_list)},
            index=idx,
        )
        closes = pd.DataFrame(
            {f"Close_{symbol}": market_arrays.closes[market_slice, j].copy() for j, symbol in enumerate(symbol_list)},
            index=idx,
        )
        margin = pd.DataFrame(
            {
                "initial_margin": session.initial_margin_path.copy(),
                "maintenance_margin": session.maintenance_margin_path.copy(),
            },
            index=idx,
        )
        diagnostics = pd.DataFrame(
            {
                "turnover": session.turnover_path.copy(),
                "rejected_orders": session.rejected_bar.copy(),
                "canceled_orders": session.canceled_bar.copy(),
            },
            index=idx,
        )
        session_fills = self._fills_from_reactive_session(session)
        fill_ledger = self._compact_fill_ledger_from_session(session, symbol_list)
        lifecycle_counters = {
            "fill_count": int(len(session_fills)),
            "event_count": int(len(session.events)),
            "rejected_count": int(np.sum(session.rejected_bar)),
            "canceled_count": int(np.sum(session.canceled_bar)),
            "filled_command_count": int(len(session_fills)),
            "pending_command_count": int(len(getattr(session, "_active_snapshot_cache", ())),),
            "expired_event_count": int(sum(1 for event in session.events if event.event_name == "expire")),
        }
        command_report = pd.DataFrame()
        order_events = pd.DataFrame()
        active_orders = pd.DataFrame()
        orders = ()
        fills = tuple(session_fills) if plan.materialize_python_objects else ()
        compact_command_ledger = None
        compact_order_event_ledger = None
        audit_artifacts = {}
        quantity_preflight = dict(
            quantity_preflight
            or {"changed_count": 0, "dropped_count": 0, "dropped_orders": []}
        )
        if replay_result is not None:
            command_report = replay_result.metadata.get("command_report", pd.DataFrame())
            order_events = replay_result.metadata.get("order_events", pd.DataFrame())
            active_orders = replay_result.metadata.get("active_orders", pd.DataFrame())
            orders = replay_result.orders if plan.materialize_python_objects else ()
            fills = replay_result.fills if plan.materialize_python_objects else ()
            compact_command_ledger = replay_result.metadata.get("compact_command_ledger")
            compact_order_event_ledger = replay_result.metadata.get("compact_order_event_ledger")
            audit_artifacts = replay_result.metadata.get("audit_artifacts", {})
            quantity_preflight = replay_result.metadata.get("quantity_preflight", quantity_preflight)
        elif report_level in {"standard", "audit"}:
            command_report, order_events, active_orders = self._native_reactive_reports(
                session=session,
                commands=primary_commands,
                include_events=report_level == "audit",
            )

        metadata = {
            **(window.metadata() if window is not None else {}),
            "backend": "native_event",
            "engine": _event_engine_name(clock, "reactive_single_pass"),
            "report_level": report_level,
            "artifact_plan": asdict(plan),
            "audit_sink": self.config.audit_sink if audit_sink is None else _normalize_native_event_audit_sink(audit_sink),
            "audit_sink_path": self.config.audit_sink_path if audit_sink_path is None else audit_sink_path,
            "audit_artifacts": audit_artifacts,
            "fee_rate_oneway": self._fee_rate_metadata(session.fee_rates, symbol_list),
            "slippage_bps": self.config.execution.slippage_bps,
            "order_report": command_report,
            "command_report": command_report,
            "order_events": order_events,
            "active_orders": active_orders,
            "compact_fill_ledger": fill_ledger if plan.keep_fill_ledger else None,
            "compact_command_ledger": compact_command_ledger if plan.keep_command_terminal_state else None,
            "compact_order_event_ledger": compact_order_event_ledger if plan.keep_event_ledger else None,
            "quantity_constraints": session.constraints.as_dict(),
            "quantity_preflight": quantity_preflight,
            **capacity_metadata(self.config.account.initial_capital, leverages, symbol_list),
            "liquidation_reason": int(session.liquidation_reason),
            "lifecycle_counters": lifecycle_counters,
            "execution_counters": dict(getattr(session, "execution_counters", {})),
            "observed_total_fill_count": int(session.fill_count),
            "single_pass_accounting_source": "reactive_session_state",
            "single_pass_replay_certified": bool(replay_result is not None),
            "event_clock_contract": clock.to_metadata(),
            "execution_contract_id": clock.contract_id,
            "prepared_market_window": {
                "start_bar": start,
                "end_bar": end,
                "bar_coordinate": "absolute_prepared_market",
            },
            "bar_coordinate": "absolute_prepared_market" if start else "local_market",
            "prepared_market_bar_offset": start,
            "result_bar_coordinate": "window_local",
            "ledger_bar_coordinate": "absolute_prepared_market",
            "liquidation_bar_coordinate": "window_local",
            "absolute_liquidation_bar": absolute_liquidation_bar,
        }
        from .order_ambiguity_projection import reactive_history, unavailable_history
        if getattr(session, "native_order_ambiguity_capture_limit", None) is not None:
            ambiguity_history = session.order_ambiguity_history().metadata()
        elif replay_result is not None:
            ambiguity_history = replay_result.metadata.get("order_ambiguity_history_v1")
        elif isinstance(session,_NativeEventReactiveSession):
            ambiguity_history = reactive_history(session).metadata()
        else:
            ambiguity_history = unavailable_history(start,min(end,int(session.processed_bar)+1),
                omitted=not plan.keep_command_terminal_state).metadata()
        metadata["order_ambiguity_history_v1"] = (ambiguity_history if ambiguity_history is not None else
            unavailable_history(start,end).metadata())
        result = BacktestResultV2(
            equity=equity,
            returns=returns,
            positions=positions,
            closes=closes,
            symbols=symbol_list,
            initial_capital=self.config.account.initial_capital,
            leverage=float(np.mean(leverages)),
            liquidated=bool(session.liquidated),
            liquidation_bar=liquidation_bar,
            orders=orders,
            fills=fills,
            fees=pd.Series(session.fee_path.copy(), index=idx, name="fees"),
            funding=pd.Series(session.funding_path.copy(), index=idx, name="funding"),
            margin=margin,
            diagnostics=diagnostics,
            metadata=metadata,
        )
        if getattr(session, "chronology", None) is not None:
            from .native_event_chronological_public import project_result
            try:
                project_result(result, session=session, commands=primary_commands, report_level=report_level)
                if report_level == "audit" and metadata["audit_sink"] == "memory":
                    from .native_event_outcomes import attach_outcome_source
                    attach_outcome_source(result, session=session)
            except BaseException as error:
                error.quantbt_partial_owner = session
                raise
        disclose_funding_floor(result, session.contract_sizes)
        if getattr(session, 'chronology', None) is not None:
            return result
        return retain_capital_prefix_on_deficit(result, session.maintenance_ratio)

    @staticmethod
    def _attach_reactive_accounting_trace(
        result: BacktestResultV2,
        *,
        contract_sizes: np.ndarray,
    ) -> BacktestResultV2:
        """Attach the same independent audit projection to each reactive route.

        The legacy Python loop, the per-bar Rust bridge, and the R1 co-runtime
        all expose one ``BacktestResultV2``.  Building the ledger from that
        result keeps their audit comparison backend-neutral and deliberately
        avoids replaying execution in Python.
        """

        from ..core.accounting_contracts import attach_native_accounting_audit
        from ..core.execution_trace import attach_canonical_execution_trace

        if result.metadata.get("execution_contract_id") in CHRONOLOGICAL_CONTRACT_IDS:
            from ..core.accounting_contracts import NativeAccountingPolicyV1
            capacity_closeout = (result.metadata.get('liquidation_execution_v1') or {}).get('schema') == 'quantbt.liquidation-closeout.v2'
            attach_native_accounting_audit(result, contract_sizes=contract_sizes, policy=NativeAccountingPolicyV1(
                liquidation_model=('continuing_capacity_closeout_with_flat_only_insolvency_v2' if capacity_closeout else
                    'actual_fill_closeout_with_separate_insolvency_v1'
                    if result.metadata.get('liquidation_execution_v1') is not None else 'zero_equity_legacy'),
                multisymbol_intrabar_policy="declared_joint_linear_ohlc_or_olhc",
                funding_model="actual_position_before_close_fills_modeled_settlement"))
        else:
            attach_native_accounting_audit(result, contract_sizes=contract_sizes)
        attach_canonical_execution_trace(result)
        if result.metadata.get("execution_contract_id") in CHRONOLOGICAL_CONTRACT_IDS:
            result.metadata["canonical_trace_execution_order_authority"] = "chronology_lifecycle_v1_not_grouped_v1_projection"
        return result

    @staticmethod
    def _native_reactive_reports(
        *,
        session,
        commands: Sequence[OrderCommand],
        include_events: bool,
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Build public tables from the primary reactive lifecycle trace."""

        fills_by_id = {fill.order_id: fill for fill in session.fills if fill.order_id is not None}
        latest_event = {}
        target_events = {}
        canceled_ids = set()
        rejected_ids = set()
        for event in session.events:
            if event.order_id is not None:
                latest_event[event.order_id] = event
            if event.target_order_id is not None:
                target_events.setdefault(event.target_order_id, []).append(event)
                if event.event_name in {"cancel", "replace"}:
                    canceled_ids.add(event.target_order_id)
            if event.event_name in {"cancel", "expire"} and event.status == ORDER_STATUS_CANCELED:
                # Native autonomous cancellation names the order, not a target.
                canceled_id = event.target_order_id if event.target_order_id is not None else event.order_id
                if canceled_id is not None:
                    canceled_ids.add(canceled_id)
            if event.event_name == "reject":
                rejected_ids.add(event.order_id or event.target_order_id)
        active = {snapshot.order_id: snapshot for snapshot in getattr(session, "_active_snapshot_cache", ())}
        rows = []
        for original_index, command in enumerate(commands):
            fill = fills_by_id.get(command.order_id)
            event = latest_event.get(command.order_id)
            snapshot = active.get(command.order_id)
            target_matches = target_events.get(command.target_order_id, ())
            action_succeeded = any(match.event_name == command.action.value for match in target_matches)
            if command.action in {OrderAction.CANCEL, OrderAction.AMEND}:
                status = ORDER_STATUS_FILLED if action_succeeded else ORDER_STATUS_REJECTED
            elif command.order_id in rejected_ids:
                status = ORDER_STATUS_REJECTED
            elif fill is not None:
                status = ORDER_STATUS_FILLED
            elif command.order_id in canceled_ids:
                status = ORDER_STATUS_CANCELED
            elif snapshot is not None or command.action in {OrderAction.PLACE, OrderAction.REPLACE}:
                status = ORDER_STATUS_PENDING
            else:
                status = int(event.status) if event is not None else ORDER_STATUS_PENDING
            rows.append(
                {
                    "original_index": int(original_index),
                    "sorted_index": int(original_index),
                    "timestamp": command.timestamp,
                    "action": command.action.value,
                    "symbol": command.symbol,
                    "side": None if command.side is None else command.side.value,
                    "order_type": None if command.order_type is None else command.order_type.value,
                    "order_id": command.order_id,
                    "target_order_id": command.target_order_id,
                    "parent_order_id": command.parent_order_id,
                    "group_id": command.group_id,
                    "oco_group_id": command.oco_group_id,
                    "status": int(status),
                    "reject_code": (
                        int((event.metadata or {}).get("reject_code", 0))
                        if event is not None and event.event_name == "reject" and int(status) == ORDER_STATUS_REJECTED
                        else 0
                    ),
                    "fill_bar": -1 if fill is None else int(session.idx.searchsorted(fill.timestamp)),
                    "fill_qty": 0.0 if fill is None else float(fill.qty),
                    "fill_price": 0.0 if fill is None else float(fill.price),
                    "fill_fee": 0.0 if fill is None else float(fill.fee),
                    "active": snapshot is not None,
                    "reduce_only": bool(command.reduce_only),
                    "tag": command.tag,
                }
            )
        command_report = pd.DataFrame(rows)
        if include_events:
            event_rows = [
                {
                    "timestamp": event.timestamp,
                    "bar": int(event.bar),
                    "event_name": event.event_name,
                    "status": int(event.status),
                    "order_id": event.order_id,
                    "target_order_id": event.target_order_id,
                    "reject_code": (
                        int((event.metadata or {}).get("reject_code", 0))
                        if event.event_name == "reject"
                        else 0
                    ),
                }
                for event in session.events
            ]
            order_events = pd.DataFrame(event_rows)
        else:
            order_events = pd.DataFrame()
        active_rows = [
            {
                "order_id": snapshot.order_id,
                "symbol": snapshot.symbol,
                "side": snapshot.side,
                "order_type": snapshot.order_type,
                "status": int(snapshot.status),
                "remaining_qty": float(snapshot.remaining_qty),
                "price": float(snapshot.price),
                "trigger_price": float(snapshot.trigger_price),
                "reduce_only": bool(snapshot.reduce_only),
            }
            for snapshot in getattr(session, "_active_snapshot_cache", ())
        ]
        return command_report, order_events, pd.DataFrame(active_rows)

    @staticmethod
    def _fills_from_reactive_session(session: _NativeEventReactiveSession) -> tuple[Fill, ...]:
        fills: list[Fill] = []
        for fill in session.fills:
            fills.append(
                Fill(
                    timestamp=fill.timestamp,
                    symbol=fill.symbol,
                    side=fill.side,
                    qty=float(fill.qty),
                    price=float(fill.price),
                    fee=float(fill.fee),
                    order_id=fill.order_id,
                    metadata={
                        **dict(fill.metadata),
                        "tag": fill.tag,
                        "campaign_id": fill.campaign_id,
                        "cycle_id": fill.cycle_id,
                        "level_id": fill.level_id,
                        "parent_order_id": fill.parent_order_id,
                        "oco_group_id": fill.oco_group_id,
                    },
                )
            )
        return tuple(fills)

    @staticmethod
    def _compact_fill_ledger_from_session(
        session: _NativeEventReactiveSession,
        symbol_list: List[str],
    ) -> CompactFillLedger:
        id_map: Dict[str, int] = {}
        symbol_to_col = {symbol: j for j, symbol in enumerate(symbol_list)}
        bars = []
        command_index = []
        original_index = []
        order_id_code = []
        symbol_code = []
        side = []
        qty = []
        price = []
        fee = []
        for fill_index, fill in enumerate(session.fills):
            code = -1
            if fill.order_id:
                if fill.order_id not in id_map:
                    id_map[fill.order_id] = len(id_map)
                code = id_map[fill.order_id]
            bars.append(int(session.idx.searchsorted(pd.Timestamp(fill.timestamp), side="left")))
            command_index.append(fill_index)
            original_index.append(-1)
            order_id_code.append(code)
            symbol_code.append(symbol_to_col.get(fill.symbol, -1))
            side.append(fill.side.sign)
            qty.append(float(fill.qty))
            price.append(float(fill.price))
            fee.append(float(fill.fee))
        return CompactFillLedger(
            bar=np.asarray(bars, dtype=np.int64),
            command_index=np.asarray(command_index, dtype=np.int64),
            original_index=np.asarray(original_index, dtype=np.int64),
            order_id_code=np.asarray(order_id_code, dtype=np.int64),
            symbol_code=np.asarray(symbol_code, dtype=np.int64),
            side=np.asarray(side, dtype=np.int64),
            qty=np.asarray(qty, dtype=np.float64),
            price=np.asarray(price, dtype=np.float64),
            fee=np.asarray(fee, dtype=np.float64),
            id_values=tuple(sorted(id_map, key=id_map.get)),
            symbols=tuple(symbol_list),
        )

    @staticmethod
    def _compact_fill_ledger_from_fills(fills: Sequence[Fill], symbol_list: List[str]) -> CompactFillLedger:
        id_map: Dict[str, int] = {}
        symbol_to_col = {symbol: j for j, symbol in enumerate(symbol_list)}
        bars = []
        command_index = []
        original_index = []
        order_id_code = []
        symbol_code = []
        side = []
        qty = []
        price = []
        fee = []
        for n, fill in enumerate(fills):
            code = -1
            if fill.order_id:
                if fill.order_id not in id_map:
                    id_map[fill.order_id] = len(id_map)
                code = id_map[fill.order_id]
            bars.append(n)
            command_index.append(n)
            original_index.append(-1)
            order_id_code.append(code)
            symbol_code.append(symbol_to_col.get(fill.symbol, -1))
            side.append(fill.side.sign)
            qty.append(float(fill.qty))
            price.append(float(fill.price))
            fee.append(float(fill.fee))
        return CompactFillLedger(
            bar=np.asarray(bars, dtype=np.int64),
            command_index=np.asarray(command_index, dtype=np.int64),
            original_index=np.asarray(original_index, dtype=np.int64),
            order_id_code=np.asarray(order_id_code, dtype=np.int64),
            symbol_code=np.asarray(symbol_code, dtype=np.int64),
            side=np.asarray(side, dtype=np.int64),
            qty=np.asarray(qty, dtype=np.float64),
            price=np.asarray(price, dtype=np.float64),
            fee=np.asarray(fee, dtype=np.float64),
            id_values=tuple(sorted(id_map, key=id_map.get)),
            symbols=tuple(symbol_list),
        )

    @staticmethod
    def _assert_reactive_session_replay_parity(
        session: _NativeEventReactiveSession,
        replay_result: BacktestResultV2,
        *,
        atol: float = 1e-9,
    ) -> None:
        checks = {
            "equity": (session.equity_path, replay_result.equity.to_numpy(dtype=np.float64)),
            "fees": (session.fee_path, replay_result.fees.to_numpy(dtype=np.float64)),
            "funding": (session.funding_path, replay_result.funding.to_numpy(dtype=np.float64)),
            "positions": (
                session.pos_path,
                replay_result.positions[[f"Position_{symbol}" for symbol in replay_result.symbols]].to_numpy(dtype=np.float64),
            ),
            "initial_margin": (session.initial_margin_path, replay_result.margin["initial_margin"].to_numpy(dtype=np.float64)),
            "maintenance_margin": (
                session.maintenance_margin_path,
                replay_result.margin["maintenance_margin"].to_numpy(dtype=np.float64),
            ),
        }
        for name, (left, right) in checks.items():
            if not np.allclose(left, right, rtol=0.0, atol=atol, equal_nan=True):
                diff = float(np.nanmax(np.abs(left - right)))
                raise AuditMismatchError(
                    f"reactive single-pass replay parity failed for {name}: max_diff={diff}",
                    context=EngineErrorContext(AuditMismatchError.error_code, "oracle_diff"),
                )
        if bool(session.liquidated) != bool(replay_result.liquidated):
            raise AuditMismatchError(
                "reactive single-pass replay parity failed for liquidated flag",
                context=EngineErrorContext(AuditMismatchError.error_code, "oracle_diff"),
            )
        if int(session.liquidation_bar) != int(replay_result.liquidation_bar):
            raise AuditMismatchError(
                "reactive single-pass replay parity failed for liquidation_bar",
                context=EngineErrorContext(AuditMismatchError.error_code, "oracle_diff"),
            )

    def _reactive_replay(
        self,
        *,
        idx: pd.DatetimeIndex,
        commands: Sequence[OrderCommand],
        closes: Dict[str, pd.Series],
        highs: Optional[Dict[str, pd.Series]],
        lows: Optional[Dict[str, pd.Series]],
        funding_rate,
        contract_size,
        leverage,
        fee_rate,
        symbols: List[str],
        market_arrays: Optional[PreparedMarketArrays],
        instruments,
        qty_step,
        lot_size,
        slot_size,
        min_qty,
        min_notional,
    ) -> BacktestResultV2:
        return self.run_order_commands(
            datetime_index=idx,
            commands=tuple(commands),
            closes={symbol: closes[symbol].reindex(idx).ffill().bfill() for symbol in symbols},
            highs=None if highs is None else {symbol: highs[symbol].reindex(idx).ffill().bfill() for symbol in symbols},
            lows=None if lows is None else {symbol: lows[symbol].reindex(idx).ffill().bfill() for symbol in symbols},
            funding_rate=funding_rate,
            contract_size=contract_size,
            leverage=leverage,
            fee_rate=fee_rate,
            symbols=symbols,
            market_arrays=market_arrays,
            instruments=instruments,
            qty_step=qty_step,
            lot_size=lot_size,
            slot_size=slot_size,
            min_qty=min_qty,
            min_notional=min_notional,
        )

    def _reactive_context_from_result(
        self,
        *,
        bar_index: int,
        idx: pd.DatetimeIndex,
        symbols: List[str],
        result: BacktestResultV2,
        opens_arr: np.ndarray,
        highs_arr: np.ndarray,
        lows_arr: np.ndarray,
        closes_arr: np.ndarray,
        volumes_arr: np.ndarray,
        constraints,
        contract_sizes: np.ndarray,
    ) -> NativeStrategyContext:
        local_bar = min(int(bar_index), len(result.equity) - 1)
        ts = idx[int(bar_index)]
        margin_row = result.margin.iloc[local_bar] if not result.margin.empty else None
        init_margin = 0.0 if margin_row is None else float(margin_row.get("initial_margin", 0.0))
        maint_margin = 0.0 if margin_row is None else float(margin_row.get("maintenance_margin", 0.0))
        equity = float(result.equity.iloc[local_bar])
        position_row = result.positions.iloc[local_bar]
        positions = {
            symbol: float(position_row.get(f"Position_{symbol}", 0.0))
            for symbol in symbols
        }
        fills_this_bar = tuple(
            self._fill_to_native_event(fill)
            for fill in result.fills
            if pd.Timestamp(fill.timestamp).value == ts.value
        )
        events_this_bar = self._native_order_events_for_bar(result.metadata.get("order_events"), int(bar_index))
        active_orders = self._native_active_snapshots(result.metadata.get("active_orders"))
        size_helper = self._reactive_size_helper(
            symbols=symbols,
            constraints=constraints,
            contract_sizes=contract_sizes,
            chronology=getattr(self.config,'chronology',None),
        )
        return NativeStrategyContext(
            bar_index=int(bar_index),
            timestamp=ts,
            open=np.ascontiguousarray(opens_arr[int(bar_index)].copy()),
            high=np.ascontiguousarray(highs_arr[int(bar_index)].copy()),
            low=np.ascontiguousarray(lows_arr[int(bar_index)].copy()),
            close=np.ascontiguousarray(closes_arr[int(bar_index)].copy()),
            volume=np.ascontiguousarray(volumes_arr[int(bar_index)].copy()),
            equity=equity,
            available_equity=equity - init_margin,
            initial_margin=init_margin,
            maintenance_margin=maint_margin,
            positions=positions,
            fills_this_bar=fills_this_bar,
            order_events_this_bar=events_this_bar,
            active_orders=active_orders,
            liquidated=bool(result.liquidated),
            symbols=tuple(symbols),
            size_order=size_helper,
        )

    @staticmethod
    def _expand_scoped_cancel_all_commands(
        commands: Sequence[OrderCommand],
        context: NativeStrategyContext,
    ) -> tuple[OrderCommand, ...]:
        """
        Make string-scoped cancel-all replayable by the Numba command kernel.

        Kernel v2 can scope CANCEL_ALL by numeric fields such as symbol, side,
        order type, parent id, group id, and OCO id. Tag/prefix/campaign scopes
        are expanded here into explicit target CANCEL commands using the active
        snapshot visible to the strategy at the close of the current bar.
        """
        if commands is None:
            return ()
        out: list[OrderCommand] = []
        for command in tuple(commands):
            if not isinstance(command, OrderCommand):
                raise TypeError("reactive strategy callbacks must return OrderCommand objects")
            if command.action is not OrderAction.CANCEL_ALL or not NativeEventBackend._has_string_cancel_scope(command):
                out.append(command)
                continue
            for snapshot in context.active_orders:
                if snapshot.order_id is None:
                    continue
                if not NativeEventBackend._cancel_all_snapshot_matches(command, snapshot):
                    continue
                out.append(
                    OrderCommand(
                        timestamp=command.timestamp,
                        action=OrderAction.CANCEL,
                        target_order_id=snapshot.order_id,
                        tag=command.tag,
                        metadata={
                            **dict(command.metadata),
                            "expanded_from_cancel_all": True,
                            "cancel_scope_tag_prefix": command.tag_prefix,
                            "cancel_scope_tag": command.tag,
                        },
                    )
                )
        return tuple(out)

    @staticmethod
    def _has_string_cancel_scope(command: OrderCommand) -> bool:
        if command.tag is not None or command.tag_prefix is not None:
            return True
        return any(key in command.metadata for key in ("campaign_id", "cycle_id", "level_id"))

    @staticmethod
    def _cancel_all_snapshot_matches(command: OrderCommand, snapshot: NativeActiveOrderSnapshot) -> bool:
        if command.symbol is not None and command.symbol != snapshot.symbol:
            return False
        if command.side is not None and command.side.value != snapshot.side:
            return False
        if command.order_type is not None and command.order_type.value != snapshot.order_type:
            return False
        if command.parent_order_id is not None and command.parent_order_id != snapshot.parent_order_id:
            return False
        if command.group_id is not None and command.group_id != snapshot.group_id:
            return False
        if command.oco_group_id is not None and command.oco_group_id != snapshot.oco_group_id:
            return False
        if command.tag is not None and command.tag != snapshot.tag:
            return False
        if command.tag_prefix is not None and not (snapshot.tag or "").startswith(command.tag_prefix):
            return False
        for key, attr in (("campaign_id", "campaign_id"), ("cycle_id", "cycle_id"), ("level_id", "level_id")):
            if key in command.metadata and command.metadata.get(key) != getattr(snapshot, attr):
                return False
        return True

    @staticmethod
    def _retime_reactive_commands(
        *,
        commands: Sequence[OrderCommand],
        effective_bar: int,
        idx: pd.DatetimeIndex,
        emitted_order_ids: set[str],
    ) -> tuple[tuple[OrderCommand, ...], int]:
        if commands is None:
            return (), 0
        if effective_bar >= len(idx):
            return (), len(tuple(commands))
        out: list[OrderCommand] = []
        ignored = 0
        effective_ts = idx[int(effective_bar)]
        for seq, command in enumerate(tuple(commands)):
            if not isinstance(command, OrderCommand):
                raise TypeError("reactive strategy callbacks must return OrderCommand objects")
            order_id = command.order_id
            if command.action in (OrderAction.PLACE, OrderAction.REPLACE):
                if order_id is None:
                    order_id = command.tag or f"reactive-{effective_bar}-{seq}"
                if order_id in emitted_order_ids:
                    raise ValueError(f"duplicate reactive order_id={order_id!r}")
                emitted_order_ids.add(order_id)
            scheduled = replace(command, timestamp=effective_ts, order_id=order_id)
            if command.venue_digest is not None and command.order_id is None and order_id is not None:
                # Only the generated local ID may change after venue preflight.
                from ..core.venue_command import check_identity, venue_digest
                check_identity(replace(scheduled, order_id=None))
                scheduled = replace(scheduled, venue_digest=venue_digest(scheduled))
            if command.venue_digest is not None:
                from ..core.venue_command import snapshot_metadata
                scheduled = replace(scheduled, metadata=snapshot_metadata(scheduled))
            out.append(scheduled)
        return tuple(out), ignored

    @staticmethod
    def _record_reactive_commands_outside_tape(
        *,
        commands: Sequence[OrderCommand],
        effective_bar: int,
        emitted_order_ids: set[str],
    ) -> tuple[OrderCommand, ...]:
        """Retain non-executable callback output without replaying a fake fill.

        A final-close command has valid strategy intent but no next market bar.
        It belongs in the audit tape, marked as outside executable data, while
        the static replay consumes only the executable tape.
        """
        out: list[OrderCommand] = []
        for seq, command in enumerate(tuple(commands)):
            if not isinstance(command, OrderCommand):
                raise TypeError("reactive strategy callbacks must return OrderCommand objects")
            order_id = command.order_id
            if command.action in (OrderAction.PLACE, OrderAction.REPLACE):
                if order_id is None:
                    order_id = command.tag or f"reactive-{effective_bar}-{seq}"
                if order_id in emitted_order_ids:
                    raise ValueError(f"duplicate reactive order_id={order_id!r}")
                emitted_order_ids.add(order_id)
            out.append(
                replace(
                    command,
                    order_id=order_id,
                    metadata={
                        **dict(command.metadata),
                        "reactive_effective_bar": int(effective_bar),
                        "outside_executable_tape": True,
                    },
                )
            )
        return tuple(out)

    @staticmethod
    def _call_strategy_callback(strategy, callback: str, context: NativeStrategyContext) -> tuple[OrderCommand, ...]:
        fn = getattr(strategy, callback, None)
        if fn is None:
            return ()
        from ..optimization.work_capture import current_capture, work_span

        try:
            if current_capture() is None:
                commands = fn(context)
            else:
                with work_span("user_callback", "NativeEventBackend._call_strategy_callback",
                               labels=(("callback", callback),)):
                    commands = fn(context)
        except Exception as exc:
            raise NativeEventStrategyError(callback, context.bar_index, context.timestamp, exc) from exc
        if commands is None:
            return ()
        from ..core.owned_protection import expand_owned_brackets
        return expand_owned_brackets(tuple(commands))

    @staticmethod
    def _fill_to_native_event(fill: Fill) -> NativeFillEvent:
        metadata = dict(fill.metadata or {})
        return NativeFillEvent(
            timestamp=pd.Timestamp(fill.timestamp),
            symbol=fill.symbol,
            side=fill.side,
            qty=float(fill.qty),
            price=float(fill.price),
            fee=float(fill.fee),
            order_id=fill.order_id,
            tag=metadata.get("tag"),
            campaign_id=metadata.get("campaign_id"),
            cycle_id=metadata.get("cycle_id"),
            level_id=metadata.get("level_id"),
            parent_order_id=metadata.get("parent_order_id"),
            oco_group_id=metadata.get("oco_group_id"),
            metadata=metadata,
        )

    @staticmethod
    def _native_order_events_for_bar(events, bar: int) -> tuple[NativeOrderEvent, ...]:
        if events is None or len(events) == 0:
            return ()
        frame = events[events["bar"] == int(bar)]
        out = []
        for row in frame.to_dict("records"):
            out.append(
                NativeOrderEvent(
                    timestamp=pd.Timestamp(row["timestamp"]),
                    bar=int(row["bar"]),
                    event_name=str(row["event_name"]),
                    status=int(row["status"]),
                    order_id=row.get("order_id"),
                    target_order_id=row.get("target_order_id"),
                    parent_order_id=row.get("parent_order_id"),
                    oco_group_id=row.get("oco_group_id"),
                    tag=row.get("tag"),
                    campaign_id=row.get("campaign_id"),
                    cycle_id=row.get("cycle_id"),
                    level_id=row.get("level_id"),
                    original_index=int(row.get("original_index", -1)),
                    related_original_index=int(row.get("related_original_index", -1)),
                )
            )
        return tuple(out)

    @staticmethod
    def _native_active_snapshots(active_orders) -> tuple[NativeActiveOrderSnapshot, ...]:
        if active_orders is None or len(active_orders) == 0:
            return ()
        out = []
        for row in active_orders.to_dict("records"):
            out.append(
                NativeActiveOrderSnapshot(
                    order_id=row.get("order_id"),
                    symbol=row.get("symbol"),
                    side=row.get("side"),
                    order_type=row.get("order_type"),
                    status=int(row.get("status", 0)),
                    remaining_qty=float(row.get("working_qty", 0.0)),
                    price=float(row.get("working_price", 0.0)),
                    trigger_price=float(row.get("working_trigger_price", 0.0)),
                    reduce_only=bool(row.get("reduce_only", False)),
                    parent_order_id=row.get("parent_order_id"),
                    group_id=row.get("group_id"),
                    oco_group_id=row.get("oco_group_id"),
                    tag=row.get("tag"),
                    campaign_id=row.get("campaign_id"),
                    cycle_id=row.get("cycle_id"),
                    level_id=row.get("level_id"),
                )
            )
        return tuple(out)

    @staticmethod
    def _reactive_size_helper(symbols: List[str], constraints, contract_sizes: np.ndarray,*,chronology=None):
        symbol_to_col = {symbol: j for j, symbol in enumerate(symbols)}
        quantize=quantize_requested_quantity_v2 if chronology is not None else quantize_signed_quantity

        def size_order(symbol: str, notional: float, price: float, side: OrderSide = OrderSide.BUY) -> float:
            if symbol not in symbol_to_col:
                raise ValueError(f"unknown symbol={symbol!r}")
            if price <= 0.0:
                raise ValueError("price must be > 0")
            col = symbol_to_col[symbol]
            signed_qty = (float(notional) / (float(price) * float(contract_sizes[col]))) * side.sign
            return abs(
                quantize(
                    signed_qty,
                    float(price),
                    float(contract_sizes[col]),
                    float(constraints.qty_step[col]),
                    float(constraints.min_qty[col]),
                    float(constraints.min_notional[col]),
                )
            )

        return size_order

    @staticmethod
    def _build_compact_fill_ledger(
        *,
        compiled_commands: CompiledOrderCommandArrays,
        fill_bar: np.ndarray,
        fill_qty: np.ndarray,
        fill_price: np.ndarray,
        fill_fee: np.ndarray,
        fill_order: Optional[np.ndarray] = None,
    ) -> CompactFillLedger:
        mask = (fill_bar >= 0) & (fill_qty != 0.0)
        command_index = np.nonzero(mask)[0].astype(np.int64) if fill_order is None else fill_order
        return CompactFillLedger(
            bar=np.ascontiguousarray(fill_bar[command_index], dtype=np.int64),
            command_index=np.ascontiguousarray(command_index, dtype=np.int64),
            original_index=np.ascontiguousarray(compiled_commands.original_index[command_index], dtype=np.int64),
            order_id_code=np.ascontiguousarray(compiled_commands.command_order_id[command_index], dtype=np.int64),
            symbol_code=np.ascontiguousarray(compiled_commands.command_symbol[command_index], dtype=np.int64),
            side=np.ascontiguousarray(compiled_commands.command_side[command_index], dtype=np.int64),
            qty=np.ascontiguousarray(fill_qty[command_index], dtype=np.float64),
            price=np.ascontiguousarray(fill_price[command_index], dtype=np.float64),
            fee=np.ascontiguousarray(fill_fee[command_index], dtype=np.float64),
            id_values=tuple(compiled_commands.id_values),
            symbols=tuple(compiled_commands.symbols),
        )

    @staticmethod
    def _build_compact_command_ledger(
        *,
        compiled_commands: CompiledOrderCommandArrays,
        command_status: np.ndarray,
        reject_code: np.ndarray,
        fill_bar: np.ndarray,
        fill_qty: np.ndarray,
        fill_price: np.ndarray,
        fill_fee: np.ndarray,
        active: np.ndarray,
        waiting_parent: np.ndarray,
        working_qty: np.ndarray,
        working_price: np.ndarray,
        working_trigger: np.ndarray,
    ) -> CompactCommandLedger:
        return CompactCommandLedger(
            original_index=np.ascontiguousarray(compiled_commands.original_index, dtype=np.int64),
            command_bar=np.ascontiguousarray(compiled_commands.command_bar, dtype=np.int64),
            action=np.ascontiguousarray(compiled_commands.command_action, dtype=np.int64),
            symbol_code=np.ascontiguousarray(compiled_commands.command_symbol, dtype=np.int64),
            side=np.ascontiguousarray(compiled_commands.command_side, dtype=np.int64),
            order_type=np.ascontiguousarray(compiled_commands.command_type, dtype=np.int64),
            order_id_code=np.ascontiguousarray(compiled_commands.command_order_id, dtype=np.int64),
            target_order_id_code=np.ascontiguousarray(compiled_commands.command_target_order_id, dtype=np.int64),
            parent_order_id_code=np.ascontiguousarray(compiled_commands.command_parent_order_id, dtype=np.int64),
            group_id_code=np.ascontiguousarray(compiled_commands.command_group_id, dtype=np.int64),
            oco_group_id_code=np.ascontiguousarray(compiled_commands.command_oco_group_id, dtype=np.int64),
            status=np.ascontiguousarray(command_status, dtype=np.int64),
            reject_code=np.ascontiguousarray(reject_code, dtype=np.int64),
            fill_bar=np.ascontiguousarray(fill_bar, dtype=np.int64),
            fill_qty=np.ascontiguousarray(fill_qty, dtype=np.float64),
            fill_price=np.ascontiguousarray(fill_price, dtype=np.float64),
            fill_fee=np.ascontiguousarray(fill_fee, dtype=np.float64),
            active=np.ascontiguousarray(active, dtype=np.int64),
            waiting_parent=np.ascontiguousarray(waiting_parent, dtype=np.int64),
            working_qty=np.ascontiguousarray(working_qty, dtype=np.float64),
            working_price=np.ascontiguousarray(working_price, dtype=np.float64),
            working_trigger=np.ascontiguousarray(working_trigger, dtype=np.float64),
            id_values=tuple(compiled_commands.id_values),
            symbols=tuple(compiled_commands.symbols),
        )

    @staticmethod
    def _build_compact_order_event_ledger(
        *,
        event_count: int,
        event_bar: np.ndarray,
        event_command: np.ndarray,
        event_type: np.ndarray,
        event_status: np.ndarray,
        event_related_command: np.ndarray,
    ) -> CompactOrderEventLedger:
        n = max(int(event_count), 0)
        return CompactOrderEventLedger(
            bar=np.ascontiguousarray(event_bar[:n], dtype=np.int64),
            command_index=np.ascontiguousarray(event_command[:n], dtype=np.int64),
            event_type=np.ascontiguousarray(event_type[:n], dtype=np.int64),
            status=np.ascontiguousarray(event_status[:n], dtype=np.int64),
            related_command_index=np.ascontiguousarray(event_related_command[:n], dtype=np.int64),
        )

    @staticmethod
    def _write_native_event_audit_sink(
        *,
        sink: str,
        sink_path: Optional[str],
        command_report: pd.DataFrame,
        order_events: pd.DataFrame,
        fill_ledger: CompactFillLedger,
        command_ledger: CompactCommandLedger,
        event_ledger: CompactOrderEventLedger,
        report_level: str,
    ) -> Dict:
        if sink in {"none", "memory"} or report_level != "audit":
            return {}
        if not sink_path:
            raise ValueError("native_event audit_sink='jsonl' or 'parquet' requires audit_sink_path")
        root = Path(sink_path)
        root.mkdir(parents=True, exist_ok=True)
        if sink == "jsonl":
            command_path = root / "command_report.jsonl"
            event_path = root / "order_events.jsonl"
            fill_path = root / "fill_ledger.jsonl"
            command_report.to_json(command_path, orient="records", lines=True, date_format="iso")
            order_events.to_json(event_path, orient="records", lines=True, date_format="iso")
            pd.DataFrame(
                {
                    "bar": fill_ledger.bar,
                    "command_index": fill_ledger.command_index,
                    "original_index": fill_ledger.original_index,
                    "order_id_code": fill_ledger.order_id_code,
                    "symbol_code": fill_ledger.symbol_code,
                    "side": fill_ledger.side,
                    "qty": fill_ledger.qty,
                    "price": fill_ledger.price,
                    "fee": fill_ledger.fee,
                }
            ).to_json(fill_path, orient="records", lines=True, date_format="iso")
            return {
                "format": "jsonl",
                "command_report": str(command_path),
                "order_events": str(event_path),
                "fill_ledger": str(fill_path),
                "event_count": int(event_ledger.event_count),
                "fill_count": int(fill_ledger.fill_count),
            }
        command_path = root / "command_report.parquet"
        event_path = root / "order_events.parquet"
        fill_path = root / "fill_ledger.parquet"
        command_report.to_parquet(command_path, index=False)
        order_events.to_parquet(event_path, index=False)
        pd.DataFrame(
            {
                "bar": fill_ledger.bar,
                "command_index": fill_ledger.command_index,
                "original_index": fill_ledger.original_index,
                "order_id_code": fill_ledger.order_id_code,
                "symbol_code": fill_ledger.symbol_code,
                "side": fill_ledger.side,
                "qty": fill_ledger.qty,
                "price": fill_ledger.price,
                "fee": fill_ledger.fee,
            }
        ).to_parquet(fill_path, index=False)
        return {
            "format": "parquet",
            "command_report": str(command_path),
            "order_events": str(event_path),
            "fill_ledger": str(fill_path),
            "event_count": int(event_ledger.event_count),
            "fill_count": int(fill_ledger.fill_count),
        }

    @staticmethod
    def _build_command_report(
        compiled_commands: CompiledOrderCommandArrays,
        command_status: np.ndarray,
        reject_code: np.ndarray,
        fill_bar: np.ndarray,
        fill_qty: np.ndarray,
        fill_price: np.ndarray,
        fill_fee: np.ndarray,
        active: np.ndarray,
        waiting_parent: np.ndarray,
        working_qty: np.ndarray,
        working_price: np.ndarray,
        working_trigger: np.ndarray,
    ) -> pd.DataFrame:
        rows = []
        for sorted_idx, (original_idx, command) in enumerate(compiled_commands.sorted_commands):
            rows.append(
                {
                    "original_index": int(original_idx),
                    "sorted_index": int(sorted_idx),
                    "timestamp": command.timestamp,
                    "action": command.action.value,
                    "symbol": command.symbol,
                    "side": None if command.side is None else command.side.value,
                    "order_type": None if command.order_type is None else command.order_type.value,
                    "order_id": command.order_id,
                    "target_order_id": command.target_order_id,
                    "parent_order_id": command.parent_order_id,
                    "group_id": command.group_id,
                    "oco_group_id": command.oco_group_id,
                    "campaign_id": command.metadata.get("campaign_id"),
                    "cycle_id": command.metadata.get("cycle_id"),
                    "level_id": command.metadata.get("level_id"),
                    "activation_policy": command.activation_policy.value,
                    "status": int(command_status[sorted_idx]),
                    "reject_code": int(reject_code[sorted_idx]),
                    "fill_bar": int(fill_bar[sorted_idx]),
                    "fill_qty": float(fill_qty[sorted_idx]),
                    "fill_price": float(fill_price[sorted_idx]),
                    "fill_fee": float(fill_fee[sorted_idx]),
                    "active": bool(active[sorted_idx]),
                    "waiting_parent": bool(waiting_parent[sorted_idx]),
                    "working_qty": float(working_qty[sorted_idx]),
                    "working_price": float(working_price[sorted_idx]),
                    "working_trigger_price": float(working_trigger[sorted_idx]),
                    "reduce_only": bool(command.reduce_only),
                    "tag": command.tag,
                    "tag_prefix": command.tag_prefix,
                }
            )
        if not rows:
            return pd.DataFrame()
        return pd.DataFrame(rows).sort_values("original_index", kind="stable").reset_index(drop=True)

    @staticmethod
    def _build_command_outcome_report(
        *,
        command_report: pd.DataFrame,
        compiled_commands: CompiledOrderCommandArrays,
        n_bars: int,
        event_ledger: CompactOrderEventLedger,
    ) -> pd.DataFrame:
        """Project legacy command slots into explicit command/order concepts."""

        if command_report.empty:
            return pd.DataFrame()
        expired_commands = set(
            int(value)
            for value in event_ledger.command_index[event_ledger.event_type == ORDER_EVENT_EXPIRE]
        )
        by_sorted = command_report.set_index("sorted_index", drop=False)
        rows = []
        for sorted_idx, (_, command) in enumerate(compiled_commands.sorted_commands):
            row = by_sorted.loc[sorted_idx]
            command_bar = int(compiled_commands.command_bar[sorted_idx])
            status = int(row["status"])
            active = bool(row["active"])
            waiting = bool(row["waiting_parent"])
            fill_bar = int(row["fill_bar"])

            if command_bar <= 0 or command_bar >= n_bars:
                outcome = CommandOutcome.OUTSIDE_TAPE
            elif status == ORDER_STATUS_REJECTED:
                outcome = CommandOutcome.REJECTED
            elif command.action in {OrderAction.PLACE, OrderAction.REPLACE} or status == ORDER_STATUS_FILLED:
                outcome = CommandOutcome.ACCEPTED
            else:
                outcome = CommandOutcome.NOOP

            order_status = None
            if command.action in {OrderAction.PLACE, OrderAction.REPLACE} and outcome is not CommandOutcome.OUTSIDE_TAPE:
                if status == ORDER_STATUS_REJECTED:
                    order_status = LifecycleOrderStatus.REJECTED
                elif fill_bar >= 0:
                    order_status = LifecycleOrderStatus.FILLED
                elif active:
                    order_status = LifecycleOrderStatus.ACTIVE
                elif waiting:
                    order_status = LifecycleOrderStatus.WAITING_PARENT
                elif status == ORDER_STATUS_CANCELED:
                    order_status = (
                        LifecycleOrderStatus.EXPIRED
                        if sorted_idx in expired_commands
                        else LifecycleOrderStatus.CANCELED
                    )
                else:
                    order_status = LifecycleOrderStatus.CREATED

            rows.append(
                {
                    "original_index": int(compiled_commands.original_index[sorted_idx]),
                    "sorted_index": sorted_idx,
                    "timestamp": command.timestamp,
                    "action": command.action.value,
                    "order_id": command.order_id,
                    "target_order_id": command.target_order_id,
                    "command_outcome_code": int(outcome),
                    "command_outcome": outcome.name,
                    "order_status_code": None if order_status is None else int(order_status),
                    "order_status": None if order_status is None else order_status.name,
                    "legacy_status_code": status,
                }
            )
        return pd.DataFrame(rows).sort_values("original_index", kind="stable").reset_index(drop=True)

    @staticmethod
    def _build_rust_command_outcome_report(
        *,
        command_report: pd.DataFrame,
        compiled_commands: CompiledOrderCommandArrays,
        n_bars: int,
        order_events: pd.DataFrame,
    ) -> pd.DataFrame:
        """Project Rust lifecycle events onto the canonical command surface.

        Rust deliberately returns lifecycle events instead of Python command
        objects. The immutable compiler tape supplies command identity while
        stable Rust event order supplies acceptance and terminal order state.
        This report construction stays outside the execution hot path.
        """

        if command_report.empty:
            return pd.DataFrame()

        events = order_events.reset_index(drop=True)
        used = np.zeros(len(events), dtype=bool)
        event_bars = events["bar"].to_numpy(dtype=np.int64, copy=False)
        event_kinds = events["event_kind"].to_numpy(dtype=np.int64, copy=False)
        event_statuses = events["event_status"].to_numpy(dtype=np.int64, copy=False)
        event_order_ids = events["order_id"].tolist()
        event_target_ids = events["target_order_id"].tolist()
        events_by_bar: Dict[int, List[int]] = {}
        events_by_order_id: Dict[str, List[int]] = {}
        for event_idx in range(len(events)):
            events_by_bar.setdefault(int(event_bars[event_idx]), []).append(event_idx)
            order_id = event_order_ids[event_idx]
            target_id = event_target_ids[event_idx]
            if order_id is not None and not pd.isna(order_id):
                events_by_order_id.setdefault(str(order_id), []).append(event_idx)
            if target_id is not None and not pd.isna(target_id) and target_id != order_id:
                events_by_order_id.setdefault(str(target_id), []).append(event_idx)

        def same_id(value, expected) -> bool:
            if expected is None:
                return value is None or pd.isna(value)
            if value is None or pd.isna(value):
                return False
            return value == expected

        def event_matches(event_idx: int, command: OrderCommand, expected_kind: int) -> bool:
            kind = int(event_kinds[event_idx])
            if kind not in {expected_kind, ORDER_EVENT_REJECT}:
                return False
            if command.action is OrderAction.PLACE:
                return same_id(event_order_ids[event_idx], command.order_id)
            if command.action is OrderAction.REPLACE:
                return same_id(event_order_ids[event_idx], command.order_id) and same_id(
                    event_target_ids[event_idx], command.target_order_id
                )
            if command.action in {OrderAction.CANCEL, OrderAction.AMEND}:
                return same_id(event_target_ids[event_idx], command.target_order_id)
            if command.action is OrderAction.CANCEL_ALL:
                return (
                    kind == ORDER_EVENT_CANCEL
                    and int(event_statuses[event_idx]) == ORDER_STATUS_FILLED
                    and (
                        command.order_id is None
                        or same_id(event_order_ids[event_idx], command.order_id)
                    )
                )
            return False

        expected_kinds = {
            OrderAction.PLACE: ORDER_EVENT_PLACE,
            OrderAction.CANCEL: ORDER_EVENT_CANCEL,
            OrderAction.REPLACE: ORDER_EVENT_REPLACE,
            OrderAction.AMEND: ORDER_EVENT_AMEND,
            OrderAction.CANCEL_ALL: ORDER_EVENT_CANCEL,
        }
        cancel_all_commands = [
            (int(compiled_commands.command_bar[other_idx]), other_idx, other_command)
            for other_idx, (_, other_command) in enumerate(compiled_commands.sorted_commands)
            if other_command.action is OrderAction.CANCEL_ALL
            and 0 < int(compiled_commands.command_bar[other_idx]) < n_bars
        ]
        rows = []
        for sorted_idx, (_, command) in enumerate(compiled_commands.sorted_commands):
            command_bar = int(compiled_commands.command_bar[sorted_idx])
            matched_event = None
            if 0 < command_bar < n_bars:
                expected_kind = expected_kinds[command.action]
                for event_idx in events_by_bar.get(command_bar, ()):
                    if used[event_idx]:
                        continue
                    if event_matches(event_idx, command, expected_kind):
                        used[event_idx] = True
                        matched_event = event_idx
                        break

            if command_bar <= 0 or command_bar >= n_bars:
                outcome = CommandOutcome.OUTSIDE_TAPE
            elif matched_event is not None and int(event_kinds[matched_event]) == ORDER_EVENT_REJECT:
                outcome = CommandOutcome.REJECTED
            elif matched_event is not None:
                outcome = CommandOutcome.ACCEPTED
            else:
                outcome = CommandOutcome.NOOP

            order_status = None
            if command.action in {OrderAction.PLACE, OrderAction.REPLACE} and outcome is not CommandOutcome.OUTSIDE_TAPE:
                if outcome is CommandOutcome.REJECTED:
                    order_status = LifecycleOrderStatus.REJECTED
                else:
                    order_status = (
                        LifecycleOrderStatus.ACTIVE
                        if command.activation_policy is OrderActivationPolicy.IMMEDIATE
                        else LifecycleOrderStatus.WAITING_PARENT
                    )
                    terminal_bar = -1
                    for event_idx in events_by_order_id.get(command.order_id or "", ()):
                        if int(event_bars[event_idx]) < command_bar:
                            continue
                        kind = int(event_kinds[event_idx])
                        event_order_id = event_order_ids[event_idx]
                        event_target_id = event_target_ids[event_idx]
                        owns_order = same_id(event_order_id, command.order_id)
                        targets_order = same_id(event_target_id, command.order_id)
                        if kind == ORDER_EVENT_FILL and owns_order:
                            order_status = LifecycleOrderStatus.FILLED
                            terminal_bar = int(event_bars[event_idx])
                        elif kind == ORDER_EVENT_EXPIRE and owns_order:
                            order_status = LifecycleOrderStatus.EXPIRED
                            terminal_bar = int(event_bars[event_idx])
                        elif kind == ORDER_EVENT_REJECT and owns_order:
                            order_status = LifecycleOrderStatus.REJECTED
                            terminal_bar = int(event_bars[event_idx])
                        elif kind == ORDER_EVENT_CANCEL and (
                            (targets_order and int(event_statuses[event_idx]) == ORDER_STATUS_FILLED)
                            or (owns_order and int(event_statuses[event_idx]) == ORDER_STATUS_CANCELED)
                        ):
                            order_status = LifecycleOrderStatus.CANCELED
                            terminal_bar = int(event_bars[event_idx])
                        elif kind == ORDER_EVENT_REPLACE and targets_order:
                            order_status = LifecycleOrderStatus.CANCELED
                            terminal_bar = int(event_bars[event_idx])
                        elif kind in {ORDER_EVENT_ACTIVATE, ORDER_EVENT_AMEND} and owns_order:
                            order_status = LifecycleOrderStatus.ACTIVE
                    for cancel_bar, cancel_idx, cancel_command in cancel_all_commands:
                        occurs_after_creation = cancel_bar > command_bar or (
                            cancel_bar == command_bar and cancel_idx > sorted_idx
                        )
                        # An OCO cause ID names the filled winner, not a canceled
                        # target. Likewise cancel-all cannot undo an actual fill.
                        precedes_terminal = order_status is not LifecycleOrderStatus.FILLED and (
                            terminal_bar < 0 or cancel_bar <= terminal_bar
                        )
                        if (
                            occurs_after_creation
                            and precedes_terminal
                            and _NativeEventReactiveSession._cancel_all_matches(cancel_command, command)
                        ):
                            order_status = LifecycleOrderStatus.CANCELED
                            terminal_bar = cancel_bar

            if outcome is CommandOutcome.REJECTED:
                legacy_status = ORDER_STATUS_REJECTED
            elif command.action not in {OrderAction.PLACE, OrderAction.REPLACE}:
                legacy_status = (
                    ORDER_STATUS_FILLED
                    if outcome is CommandOutcome.ACCEPTED
                    else ORDER_STATUS_PENDING
                )
            elif order_status is LifecycleOrderStatus.FILLED:
                legacy_status = ORDER_STATUS_FILLED
            elif order_status in {LifecycleOrderStatus.CANCELED, LifecycleOrderStatus.EXPIRED}:
                legacy_status = ORDER_STATUS_CANCELED
            elif order_status is LifecycleOrderStatus.REJECTED:
                legacy_status = ORDER_STATUS_REJECTED
            else:
                legacy_status = ORDER_STATUS_PENDING

            rows.append(
                {
                    "original_index": int(compiled_commands.original_index[sorted_idx]),
                    "sorted_index": sorted_idx,
                    "timestamp": command.timestamp,
                    "action": command.action.value,
                    "order_id": command.order_id,
                    "target_order_id": command.target_order_id,
                    "command_outcome_code": int(outcome),
                    "command_outcome": outcome.name,
                    "order_status_code": None if order_status is None else int(order_status),
                    "order_status": None if order_status is None else order_status.name,
                    "legacy_status_code": legacy_status,
                }
            )
        return pd.DataFrame(rows).sort_values("original_index", kind="stable").reset_index(drop=True)

    @classmethod
    def _project_rust_lifecycle_audit(
        cls,
        *,
        result: BacktestResultV2,
        compiled_commands: CompiledOrderCommandArrays,
        n_bars: int,
    ) -> None:
        """Complete Rust audit provenance without replaying execution.

        The Rust core owns matching, accounting, and its typed fill/event
        ledgers.  Python only joins those immutable ledgers to the canonical
        compiled command identity table so the public audit surface exposes
        the same terminal command counters as the Python oracle.  This is a
        cold-path projection, never a second market pass.
        """

        order_events = result.metadata.get("order_report", pd.DataFrame())
        command_report = result.metadata.get("command_report", pd.DataFrame())
        if not isinstance(order_events, pd.DataFrame):
            raise TypeError("Rust audit order_report must be a DataFrame")
        if not isinstance(command_report, pd.DataFrame):
            raise TypeError("Rust audit command_report must be a DataFrame")

        if result.metadata.get("native_terminal_state_v1", {}).get("available", False):
            from .native_audit_projection import terminal_outcomes

            command_outcomes = terminal_outcomes(command_report, n_bars=n_bars)
        else:
            command_outcomes = cls._build_rust_command_outcome_report(
                command_report=command_report,
                compiled_commands=compiled_commands,
                n_bars=n_bars,
                order_events=order_events,
            )
        lifecycle_events = cls._build_lifecycle_event_report(order_events)
        result.metadata["command_outcome_report_v1"] = command_outcomes
        result.metadata["lifecycle_event_report_v1"] = lifecycle_events

        counters = dict(result.metadata.get("lifecycle_counters", {}))
        status = (
            command_outcomes["legacy_status_code"].to_numpy(dtype=np.int64, copy=False)
            if not command_outcomes.empty
            else np.empty(0, dtype=np.int64)
        )
        event_kinds = (
            order_events["event_kind"].to_numpy(dtype=np.int64, copy=False)
            if not order_events.empty
            else np.empty(0, dtype=np.int64)
        )
        counters.update(
            {
                "filled_command_count": int(np.sum(status == ORDER_STATUS_FILLED)),
                "pending_command_count": int(np.sum(status == ORDER_STATUS_PENDING)),
                "expired_event_count": int(np.sum(event_kinds == ORDER_EVENT_EXPIRE)),
            }
        )
        result.metadata["lifecycle_counters"] = counters

    @staticmethod
    def _build_lifecycle_event_report(order_events: pd.DataFrame) -> pd.DataFrame:
        if order_events.empty:
            return pd.DataFrame()
        report = order_events.copy()
        event_column = "event_type" if "event_type" in report.columns else "event_kind"
        kinds = [
            _LEGACY_EVENT_TO_LIFECYCLE_KIND.get(int(value))
            for value in report[event_column].to_numpy()
        ]
        statuses = []
        for kind in kinds:
            if kind is LifecycleEventKind.FILL:
                statuses.append(LifecycleOrderStatus.FILLED)
            elif kind is LifecycleEventKind.CANCEL or kind is LifecycleEventKind.REPLACE:
                statuses.append(LifecycleOrderStatus.CANCELED)
            elif kind is LifecycleEventKind.EXPIRE:
                statuses.append(LifecycleOrderStatus.EXPIRED)
            elif kind is LifecycleEventKind.REJECT:
                statuses.append(LifecycleOrderStatus.REJECTED)
            elif kind is LifecycleEventKind.ACTIVATE or kind is LifecycleEventKind.AMEND:
                statuses.append(LifecycleOrderStatus.ACTIVE)
            elif kind is LifecycleEventKind.PLACE:
                statuses.append(LifecycleOrderStatus.CREATED)
            else:
                statuses.append(None)
        report["lifecycle_event_kind_code"] = [None if value is None else int(value) for value in kinds]
        report["lifecycle_event_kind"] = [None if value is None else value.name for value in kinds]
        report["lifecycle_order_status_code"] = [None if value is None else int(value) for value in statuses]
        report["lifecycle_order_status"] = [None if value is None else value.name for value in statuses]
        return report

    @staticmethod
    def _build_event_phase_trace(
        idx: pd.DatetimeIndex,
        clock: EventClockContract,
        liquidation_bar: int,
        liquidation_reason: int,
    ) -> pd.DataFrame:
        rows = []
        sequence = 0
        if len(idx):
            rows.append(
                {
                    "bar": 0,
                    "timestamp_ns": int(idx[0].value),
                    "phase": "BAR_ZERO_INITIAL_STATE",
                    "sequence": sequence,
                }
            )
            sequence += 1
        terminal = False
        phase_stop = {
            LIQ_INTRABAR: 2,
            LIQ_AFTER_FUNDING: 4,
            LIQ_AFTER_ORDER: 9,
        }
        for bar in range(1, len(idx)):
            if terminal:
                rows.append(
                    {
                        "bar": bar,
                        "timestamp_ns": int(idx[bar].value),
                        "phase": "TERMINAL_CARRY_FORWARD",
                        "sequence": sequence,
                    }
                )
                sequence += 1
                continue
            phases = clock.phase_sequence
            if bar == liquidation_bar:
                phases = phases[: phase_stop.get(liquidation_reason, len(phases))]
            for phase in phases:
                rows.append(
                    {
                        "bar": bar,
                        "timestamp_ns": int(idx[bar].value),
                        "phase": phase,
                        "sequence": sequence,
                    }
                )
                sequence += 1
            if bar == liquidation_bar:
                rows.append(
                    {
                        "bar": bar,
                        "timestamp_ns": int(idx[bar].value),
                        "phase": "TERMINAL_SNAPSHOT",
                        "sequence": sequence,
                    }
                )
                sequence += 1
                terminal = True
        return pd.DataFrame(rows, columns=["bar", "timestamp_ns", "phase", "sequence"])

    @staticmethod
    def _build_order_events(
        *,
        idx: pd.DatetimeIndex,
        compiled_commands: CompiledOrderCommandArrays,
        event_count: int,
        event_bar: np.ndarray,
        event_command: np.ndarray,
        event_type: np.ndarray,
        event_status: np.ndarray,
        event_related_command: np.ndarray,
        reject_code: np.ndarray,
    ) -> pd.DataFrame:
        rows = []
        for n in range(event_count):
            command_idx = int(event_command[n])
            related_idx = int(event_related_command[n])
            original_idx = -1
            related_original_idx = -1
            command = None
            if 0 <= command_idx < len(compiled_commands.sorted_commands):
                original_idx = int(compiled_commands.sorted_commands[command_idx][0])
                command = compiled_commands.sorted_commands[command_idx][1]
            if 0 <= related_idx < len(compiled_commands.sorted_commands):
                related_original_idx = int(compiled_commands.sorted_commands[related_idx][0])
            bar = int(event_bar[n])
            event_code = int(event_type[n])
            command_reject_code = (
                int(reject_code[command_idx])
                if 0 <= command_idx < len(reject_code)
                else 0
            )
            # A command-level rejection reason belongs to the terminal event,
            # not its earlier PLACE/ACTIVATE lifecycle rows. This matches the
            # Rust SoA ledger and keeps canonical traces event-specific.
            event_reject_code = (
                command_reject_code
                if event_code == ORDER_EVENT_REJECT
                or (event_code == ORDER_EVENT_CANCEL and command_reject_code != 0)
                else 0
            )
            rows.append(
                {
                    "timestamp": idx[bar] if 0 <= bar < len(idx) else pd.NaT,
                    "bar": bar,
                    "sorted_index": command_idx,
                    "original_index": original_idx,
                    "event_type": event_code,
                    "event_name": _event_type_name(event_code),
                    "status": int(event_status[n]),
                    "related_sorted_index": related_idx,
                    "related_original_index": related_original_idx,
                    "order_id": None if command is None else command.order_id,
                    "target_order_id": (
                        compiled_commands.sorted_commands[related_idx][1].order_id
                        if event_code == ORDER_EVENT_ACTIVATE and 0 <= related_idx < len(compiled_commands.sorted_commands)
                        else None if command is None else command.target_order_id
                    ),
                    "parent_order_id": None if command is None else command.parent_order_id,
                    "oco_group_id": None if command is None else command.oco_group_id,
                    "tag": None if command is None else command.tag,
                    "campaign_id": None if command is None else command.metadata.get("campaign_id"),
                    "cycle_id": None if command is None else command.metadata.get("cycle_id"),
                    "level_id": None if command is None else command.metadata.get("level_id"),
                    "reject_code": event_reject_code,
                }
            )
        return pd.DataFrame(rows)

    @staticmethod
    def _commands_to_order_intents(sorted_commands) -> tuple[OrderIntent, ...]:
        orders: list[OrderIntent] = []
        for _, command in sorted_commands:
            if command.action in (OrderAction.PLACE, OrderAction.REPLACE):
                if command.symbol is None or command.side is None or command.order_type is None or command.qty is None:
                    continue
                orders.append(
                    OrderIntent(
                        timestamp=command.timestamp,
                        symbol=command.symbol,
                        side=command.side,
                        order_type=command.order_type,
                        qty=float(command.qty),
                        price=command.price,
                        trigger_price=command.trigger_price,
                        tif=command.tif,
                        reduce_only=command.reduce_only,
                        order_id=command.order_id,
                        tag=command.tag,
                        metadata=dict(command.metadata),
                    )
                )
        return tuple(orders)

    def run_basket(
        self,
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        basket: BasketSpec,
        signal: pd.Series,
        closes: Dict[str, pd.Series],
        highs: Optional[Dict[str, pd.Series]] = None,
        lows: Optional[Dict[str, pd.Series]] = None,
        hedge_ratios: Optional[Dict[str, pd.Series]] = None,
        funding_rate: Union[float, pd.Series, Dict] = 0.0,
        contract_size: Union[float, Dict[str, float]] = 1.0,
        leverage: Optional[Union[float, Dict[str, float]]] = None,
        fee_rate: Optional[Union[float, Dict[str, float]]] = None,
        rebalance_threshold: Optional[float] = None,
        symbols: Optional[List[str]] = None,
        instruments: Optional[Union[Dict[str, InstrumentSpec], List[InstrumentSpec]]] = None,
        qty_step: Optional[Union[float, Dict[str, float]]] = None,
        lot_size: Optional[Union[float, Dict[str, float]]] = None,
        slot_size: Optional[Union[float, Dict[str, float]]] = None,
        min_qty: Optional[Union[float, Dict[str, float]]] = None,
        min_notional: Optional[Union[float, Dict[str, float]]] = None,
        market_arrays: Optional[PreparedMarketArrays] = None,
    ) -> BacktestResultV2:
        """
        Build frozen basket orders from a scalar signal and execute them.

        Sizing uses each leg's observed close. The event-v1 owner resolves
        the requested market targets from its actual positions.
        """
        require_best_effort_basket_execution(basket)
        idx = validate_datetime(datetime_index)
        symbol_list = list(symbols or closes)
        observed = align_series(closes, symbol_list, idx, forward_fill=False)
        plan = build_frozen_basket_orders(
            datetime_index=idx,
            basket=basket,
            signal=signal,
            closes=observed,
            hedge_ratios=hedge_ratios,
            order_type=OrderType.MARKET,
            tif=TimeInForce.IOC,
            rebalance_threshold=rebalance_threshold,
            contract_size=contract_size,
            first_executable_bar=1,
        )
        market = self.prepare_market_arrays(idx, closes, highs, lows, funding_rate, symbol_list)
        if market_arrays is not None:
            if market_arrays.symbols != market.symbols or not market_arrays.idx.equals(idx):
                raise ValueError("prepared basket market does not match observed symbols or calendar")
            require_matching_prepared_market(market_arrays, market, highs=True, lows=True, funding=True)
            market = market_arrays
        result = self.run_orders(
            datetime_index=idx,
            orders=plan.orders,
            closes={},
            contract_size=plan.metadata["contract_sizes"],
            leverage=leverage,
            fee_rate=fee_rate,
            symbols=symbol_list,
            market_arrays=market,
            instruments=instruments,
            qty_step=qty_step,
            lot_size=lot_size,
            slot_size=slot_size,
            min_qty=min_qty,
            min_notional=min_notional,
            _market_target_units=tuple(order.metadata["target_units"] for order in plan.orders),
        )
        result.metadata.update(
            basket_plan=plan,
            basket_target_units=plan.target_units,
            basket_execution_policy=basket.execution_policy.value,
            basket_execution_authority="numba_event_v1",
            native_event_backend_requested=self._backend_selection.requested,
            native_event_backend_resolved="numba",
        )
        return result

    def run_stat_arb_pair_arbitrage(
        self,
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        spec: StatArbPairSpec,
        signal: pd.Series,
        closes: Dict[str, pd.Series],
        highs: Optional[Dict[str, pd.Series]] = None,
        lows: Optional[Dict[str, pd.Series]] = None,
        hedge_ratios: Optional[Dict[str, pd.Series]] = None,
        funding_rate: Union[float, pd.Series, Dict] = 0.0,
        contract_size: Optional[Union[float, Dict[str, float]]] = None,
        leverage: Optional[Union[float, Dict[str, float]]] = None,
        market_arrays: Optional[PreparedMarketArrays] = None,
    ) -> BacktestResultV2:
        """
        Execute a Phase D stat-arb pair through the frozen basket planner.

        Dynamic hedge-ratio series are sampled at entry and held frozen until
        exit. If `spec.hedge_policy.rebalance_threshold` is set, only hedge
        ratio drift beyond that threshold can trigger a package rebalance; price
        movement alone does not create micro-rebalancing orders.
        """
        if not isinstance(spec, StatArbPairSpec):
            raise TypeError("run_stat_arb_pair_arbitrage requires a StatArbPairSpec")
        basket = self._stat_arb_basket_from_spec(spec)
        idx = validate_datetime(datetime_index)
        symbols = [leg.symbol for leg in spec.legs]
        close_dict, _, _, observed = align_portfolio_prices(closes, highs, lows, symbols, idx)
        contract_sizes = self._contract_size_for_spec(spec, contract_size)
        fee_rates = self._fee_rate_for_spec(spec)
        stat_funding = self._funding_for_spec(spec, funding_rate if self.config.use_funding else 0.0)
        funding_dict = prepare_funding(stat_funding, symbols, idx)
        rebalance_threshold = spec.hedge_policy.rebalance_threshold
        if not spec.hedge_policy.freeze_on_entry and rebalance_threshold is None:
            rebalance_threshold = 0.0

        plan = build_frozen_basket_orders(
            datetime_index=idx,
            basket=basket,
            signal=signal,
            closes=observed,
            hedge_ratios=hedge_ratios,
            order_type=OrderType.MARKET,
            tif=TimeInForce.IOC,
            rebalance_threshold=rebalance_threshold,
            contract_size=contract_sizes,
            first_executable_bar=1,
        )
        arb_plan = self._apply_atomic_package_margin_policy(
            idx=idx,
            plan=ArbitragePlan(
                spec=spec,
                orders=plan.orders,
                target_units=plan.target_units,
                signals=plan.signals,
                entry_ratios=plan.entry_ratios,
                rejections=(),
                metadata=plan.metadata,
            ),
            closes=close_dict,
            contract_sizes=contract_sizes,
            fee_rates=fee_rates,
            leverage=leverage,
            funding_rates=funding_dict,
            observed_closes=observed,
        )

        result = self._run_linear_package_plan(
            idx, arb_plan, closes=closes, highs=highs, lows=lows, funding_rate=stat_funding,
            contract_sizes=contract_sizes, fee_rates=fee_rates, leverage=leverage, market_arrays=market_arrays,
        )
        roles = self._stat_arb_roles(spec)
        leg_pnl_report = self._leg_pnl_report(
            idx=idx,
            symbols=symbols,
            roles=roles,
            result=result,
            closes=close_dict,
            funding=funding_dict,
            contract_sizes=contract_sizes,
        )
        package_report = self._package_pnl_report(idx, result, leg_pnl_report)
        beta_drift_report = self._stat_arb_beta_drift_report(
            idx=idx,
            spec=spec,
            plan=arb_plan,
            rebalance_threshold=rebalance_threshold,
        )
        diagnostics = result.diagnostics.copy()
        diagnostics["package_pnl"] = package_report["package_pnl"]
        diagnostics["package_pnl_residual"] = package_report["pnl_residual"]
        result.diagnostics = diagnostics
        result.metadata.update(
            {
                "backend": "native_event",
                "engine": "event_v1_stat_arb_pair",
                "arb_id": spec.arb_id,
                "arb_type": spec.arb_type.value,
                "arbitrage_plan": arb_plan,
                "package_target_units": arb_plan.target_units,
                "package_rejection_report": arb_plan.rejection_report,
                "basket_plan": plan,
                "basket_target_units": arb_plan.target_units,
                "beta_drift_report": beta_drift_report,
                "spread_report": self._stat_arb_spread_report(idx, spec, close_dict, arb_plan),
                "leg_pnl_report": leg_pnl_report,
                "package_pnl_report": package_report,
                "rebalance_threshold": rebalance_threshold,
                "fee_rate_oneway": fee_rates,
                "contract_size": contract_sizes,
            }
        )
        return result

    def run_basis_arbitrage(
        self,
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        spec: BasisArbitrageSpec,
        signal: pd.Series,
        closes: Dict[str, pd.Series],
        highs: Optional[Dict[str, pd.Series]] = None,
        lows: Optional[Dict[str, pd.Series]] = None,
        funding_rate: Union[float, pd.Series, Dict] = 0.0,
        contract_size: Optional[Union[float, Dict[str, float]]] = None,
        leverage: Optional[Union[float, Dict[str, float]]] = None,
        hedge_ratios: Optional[Dict[str, pd.Series]] = None,
        market_arrays: Optional[PreparedMarketArrays] = None,
    ) -> BacktestResultV2:
        """
        Execute a minimal native-event USDM linear basis arbitrage backtest.

        Phase C models a package trade: signal transitions generate all leg
        orders at the same timestamp, units are frozen until the next signal
        transition, and reports decompose package PnL into leg-level mark,
        fill, fee, and funding components.
        """
        if not isinstance(spec, BasisArbitrageSpec):
            raise TypeError("run_basis_arbitrage requires a BasisArbitrageSpec")

        idx = validate_datetime(datetime_index)
        symbols = [leg.symbol for leg in spec.legs]
        close_dict, _, _, observed = align_portfolio_prices(closes, highs, lows, symbols, idx)
        contract_sizes = self._contract_size_for_spec(spec, contract_size)
        fee_rates = self._fee_rate_for_spec(spec)
        basis_funding = self._funding_for_spec(spec, funding_rate if self.config.use_funding else 0.0)
        funding_dict = prepare_funding(basis_funding, symbols, idx)

        plan = build_arbitrage_order_plan(
            datetime_index=idx,
            spec=spec,
            signal=signal,
            closes=observed,
            hedge_ratios=hedge_ratios,
            defer_missing_closes=True,
            first_executable_bar=1,
            contract_sizes=contract_sizes,
        )
        plan = self._apply_atomic_package_margin_policy(
            idx, plan, close_dict, contract_sizes, fee_rates, leverage,
            funding_rates=funding_dict, observed_closes=observed,
        )
        result = self._run_linear_package_plan(
            idx, plan, closes=closes, highs=highs, lows=lows, funding_rate=basis_funding,
            contract_sizes=contract_sizes, fee_rates=fee_rates, leverage=leverage, market_arrays=market_arrays,
        )
        leg_pnl_report = self._basis_leg_pnl_report(
            idx=idx,
            spec=spec,
            result=result,
            closes=close_dict,
            funding=funding_dict,
            contract_sizes=contract_sizes,
        )
        package_pnl = leg_pnl_report.groupby("timestamp", sort=False)["total_pnl"].sum().reindex(idx, fill_value=0.0)
        package_report = pd.DataFrame(
            {
                "package_pnl": package_pnl,
                "equity_delta": result.equity.diff().fillna(0.0),
            },
            index=idx,
        )
        package_report["pnl_residual"] = package_report["equity_delta"] - package_report["package_pnl"]
        spread_report = self._basis_spread_report(idx, spec, close_dict, plan.target_units)

        diagnostics = result.diagnostics.copy()
        diagnostics["package_pnl"] = package_report["package_pnl"]
        diagnostics["package_pnl_residual"] = package_report["pnl_residual"]
        result.diagnostics = diagnostics
        result.metadata.update(
            {
                "backend": "native_event",
                "engine": "event_v1_basis_arbitrage",
                "arb_id": spec.arb_id,
                "arb_type": spec.arb_type.value,
                "arbitrage_plan": plan,
                "package_target_units": plan.target_units,
                "package_rejection_report": plan.rejection_report,
                "spread_report": spread_report,
                "leg_pnl_report": leg_pnl_report,
                "package_pnl_report": package_report,
                "fee_rate_oneway": fee_rates,
                "contract_size": contract_sizes,
            }
        )
        return result

    def run_package_arbitrage(
        self,
        datetime_index: Union[pd.DatetimeIndex, pd.Series],
        spec: ArbitrageSpec,
        signal: pd.Series,
        closes: Dict[str, pd.Series],
        highs: Optional[Dict[str, pd.Series]] = None,
        lows: Optional[Dict[str, pd.Series]] = None,
        funding_rate: Union[float, pd.Series, Dict] = 0.0,
        contract_size: Optional[Union[float, Dict[str, float]]] = None,
        leverage: Optional[Union[float, Dict[str, float]]] = None,
        hedge_ratios: Optional[Dict[str, pd.Series]] = None,
        market_arrays: Optional[PreparedMarketArrays] = None,
    ) -> BacktestResultV2:
        """
        Execute Phase G package-style advanced arbitrage specs.

        This route is intentionally limited to advanced arbitrage types whose
        execution can be represented as frozen package target units. Types that
        require sequencing, cross-venue account state, or options Greeks remain
        explicit NotImplemented paths.
        """
        unsupported = (CrossExchangeArbSpec, TriangularArbSpec, OptionsVolArbSpec)
        if isinstance(spec, unsupported):
            raise NotImplementedError(
                f"{type(spec).__name__} is schema-validated but requires a specialized arbitrage engine; "
                "do not route it through generic package execution. "
                "Use QuantBTEndpoint.arbitrage_support_matrix() to inspect supported routes."
            )
        supported = (CalendarSpreadSpec, FundingArbitrageSpec, SpotPerpCashCarrySpec, IndexBasketArbSpec, LinearPackageArbSpec)
        if not isinstance(spec, supported):
            raise TypeError("run_package_arbitrage requires a Phase G package-style arbitrage spec")

        idx = validate_datetime(datetime_index)
        symbols = [leg.symbol for leg in spec.legs]
        if isinstance(spec, LinearPackageArbSpec):
            from .linear_arbitrage_validation import validate_direct_package

            spec = validate_direct_package(spec, self.config, closes, contract_size, leverage, funding_rate)
        close_dict, _, _, observed = align_portfolio_prices(closes, highs, lows, symbols, idx)
        contract_sizes = self._contract_size_for_spec(spec, contract_size)
        fee_rates = self._fee_rate_for_spec(spec)
        package_funding = self._funding_for_spec(spec, funding_rate if self.config.use_funding else 0.0)
        funding_dict = prepare_funding(package_funding, symbols, idx)
        plan = build_arbitrage_order_plan(
            datetime_index=idx,
            spec=spec,
            signal=signal,
            closes=observed,
            hedge_ratios=hedge_ratios,
            _defer_account_delta=isinstance(spec, LinearPackageArbSpec),
            defer_missing_closes=True,
            first_executable_bar=1,
            contract_sizes=contract_sizes,
        )
        plan = self._apply_atomic_package_margin_policy(
            idx, plan, close_dict, contract_sizes, fee_rates, leverage,
            funding_rates=funding_dict, observed_closes=observed,
        )
        result = self._run_linear_package_plan(
            idx, plan, closes=closes, highs=highs, lows=lows, funding_rate=package_funding,
            contract_sizes=contract_sizes, fee_rates=fee_rates, leverage=leverage, market_arrays=market_arrays,
        )
        leg_pnl_report = self._basis_leg_pnl_report(
            idx=idx,
            spec=spec,
            result=result,
            closes=close_dict,
            funding=funding_dict,
            contract_sizes=contract_sizes,
        )
        package_pnl = leg_pnl_report.groupby("timestamp", sort=False)["total_pnl"].sum().reindex(idx, fill_value=0.0)
        package_report = pd.DataFrame(
            {
                "package_pnl": package_pnl,
                "equity_delta": result.equity.diff().fillna(0.0),
            },
            index=idx,
        )
        package_report["pnl_residual"] = package_report["equity_delta"] - package_report["package_pnl"]
        diagnostics = result.diagnostics.copy()
        diagnostics["package_pnl"] = package_report["package_pnl"]
        diagnostics["package_pnl_residual"] = package_report["pnl_residual"]
        result.diagnostics = diagnostics
        result.metadata.update(
            {
                "backend": "native_event",
                "engine": f"event_v1_{spec.arb_type.value}",
                "arb_id": spec.arb_id,
                "arb_type": spec.arb_type.value,
                "arbitrage_plan": plan,
                "package_target_units": plan.target_units,
                "package_rejection_report": plan.rejection_report,
                "spread_report": self._basis_spread_report(idx, spec, close_dict, plan.target_units),
                "leg_pnl_report": leg_pnl_report,
                "package_pnl_report": package_report,
                "carry_report": self._carry_report(idx, spec, result, close_dict, funding_dict, contract_sizes, leg_pnl_report),
                "fee_rate_oneway": fee_rates,
                "contract_size": contract_sizes,
            }
        )
        if isinstance(spec, LinearPackageArbSpec):
            from .linear_arbitrage_validation import reconcile_linear_package
            reconcile_linear_package(result, plan, close_dict, contract_sizes)
        return result

    @staticmethod
    def _bar_index(idx: pd.DatetimeIndex, timestamp) -> int:
        ts = pd.Timestamp(timestamp)
        if ts.tz is None:
            ts = ts.tz_localize("UTC")
        else:
            ts = ts.tz_convert("UTC")
        pos = idx.searchsorted(ts, side="left")
        if pos >= len(idx):
            raise ValueError("order timestamp is after the available data")
        return int(pos)

    def _run_linear_package_plan(
        self, idx, plan, *, closes, highs, lows, funding_rate, contract_sizes, fee_rates, leverage, market_arrays,
    ) -> BacktestResultV2:
        # A market IOC target is resolved against the inventory the matcher
        # actually owns. The preflight may have projected a fill that failed.
        targets = None
        if all(order.order_type is OrderType.MARKET and order.tif is TimeInForce.IOC for order in plan.orders):
            targets = tuple(order.metadata["target_units"] for order in plan.orders)
        return self.run_orders(
            datetime_index=idx,
            orders=plan.orders,
            closes=closes,
            highs=highs,
            lows=lows,
            funding_rate=funding_rate,
            contract_size=contract_sizes,
            leverage=leverage,
            fee_rate=fee_rates,
            symbols=[leg.symbol for leg in plan.spec.legs],
            market_arrays=market_arrays,
            _retain_account_attribution=True,
            _market_target_units=targets,
            _package_prechecked=_ATOMIC_ADMISSION if isinstance(plan.spec, LinearPackageArbSpec) else None,
        )

    def _apply_atomic_package_margin_policy(
        self, idx, plan, closes, contract_sizes, fee_rates, leverage,
        *, funding_rates=None, observed_closes=None,
    ) -> ArbitragePlan:
        return apply_package_margin_policy(
            idx, plan, closes, contract_sizes, fee_rates,
            self._leverage_mapping(leverage, [leg.symbol for leg in plan.spec.legs]),
            float(self.config.account.initial_capital), self.config.execution.slippage_rate,
            funding_rates=funding_rates, observed_closes=observed_closes,
            maintenance_ratio=self.config.account.maintenance_ratio,
        )

    def _leverage_mapping(self, leverage, symbols: List[str]) -> Dict[str, float]:
        default = float(self.config.account.leverage)
        if isinstance(leverage, dict):
            return {symbol: float(leverage.get(symbol, default)) for symbol in symbols}
        if leverage is None:
            return {symbol: default for symbol in symbols}
        return {symbol: float(leverage) for symbol in symbols}

    @staticmethod
    def _side_code(side: OrderSide) -> int:
        return 1 if side is OrderSide.BUY else -1

    @staticmethod
    def _order_type_code(order_type: OrderType) -> int:
        if order_type is OrderType.MARKET:
            return ORDER_TYPE_MARKET
        if order_type is OrderType.LIMIT:
            return ORDER_TYPE_LIMIT
        raise NotImplementedError(f"unsupported order_type={order_type!r}")

    @staticmethod
    def _tif_code(tif: TimeInForce) -> int:
        if tif is TimeInForce.GTC:
            return TIF_GTC
        if tif is TimeInForce.IOC:
            return TIF_IOC
        if tif is TimeInForce.FOK:
            return TIF_FOK
        if tif is TimeInForce.GTD:
            return TIF_GTD
        raise NotImplementedError(f"unsupported tif={tif!r}")

    @staticmethod
    def _per_symbol_array(value, symbols: List[str], default: float, *, positive=False) -> np.ndarray:
        if isinstance(value, dict):
            out = np.array([float(value.get(s, default)) for s in symbols], dtype=np.float64)
        else:
            out = np.full(len(symbols), float(value), dtype=np.float64)
        if not np.isfinite(out).all():
            raise ValueError("per-symbol financial configuration must be finite")
        invalid = np.any(out <= 0.0) if positive else np.any(out < 0.0)
        if invalid:
            raise ValueError("per-symbol financial configuration must be positive" if positive
                             else "per-symbol financial configuration must be nonnegative")
        return out

    def _quantity_constraints(self, symbols, *, instruments=None, **options):
        constraints = build_quantity_constraints(symbols, instruments=instruments, **options)
        instrument_minimum = build_quantity_constraints(symbols, instruments=instruments).min_notional
        minimum = np.maximum(constraints.min_notional, instrument_minimum)
        minimum = np.maximum(minimum, self.config.execution.min_order_notional)
        return replace(constraints, min_notional=minimum)

    @staticmethod
    def _market_signature(idx: pd.DatetimeIndex, symbols: List[str]):
        from ..core.preprocessor import market_data_signature

        return market_data_signature(idx, symbols)

    @staticmethod
    def _fee_rate_metadata(fee_rates: np.ndarray, symbols: List[str]):
        if len(fee_rates) == 0:
            return 0.0
        if np.allclose(fee_rates, fee_rates[0]):
            return float(fee_rates[0])
        return {symbol: float(fee_rates[i]) for i, symbol in enumerate(symbols)}

    def _fee_rate_for_spec(self, spec: ArbitrageSpec) -> Dict[str, float]:
        default_rates = self.config.fee_rate
        out: Dict[str, float] = {}
        for leg in spec.legs:
            if leg.fee_rate is not None:
                out[leg.symbol] = float(leg.fee_rate)
            elif isinstance(default_rates, dict):
                out[leg.symbol] = float(default_rates.get(leg.symbol, 0.0))
            else:
                out[leg.symbol] = float(default_rates)
        return out

    @staticmethod
    def _contract_size_for_spec(
        spec: ArbitrageSpec,
        contract_size: Optional[Union[float, Dict[str, float]]],
    ) -> Dict[str, float]:
        out = {leg.symbol: float(leg.contract_size) for leg in spec.legs}
        if contract_size is None:
            return out
        if isinstance(contract_size, dict):
            out.update({symbol: float(value) for symbol, value in contract_size.items()})
            return out
        return {leg.symbol: float(contract_size) for leg in spec.legs}

    @staticmethod
    def _funding_for_spec(spec: ArbitrageSpec, funding_rate: Union[float, pd.Series, Dict]):
        from .linear_arbitrage_validation import linear_arbitrage_funding
        return linear_arbitrage_funding(spec, funding_rate)

    @staticmethod
    def _stat_arb_basket_from_spec(spec: StatArbPairSpec) -> BasketSpec:
        if spec.sizing_policy.kind is not SizingPolicyKind.TARGET_GROSS_NOTIONAL:
            raise NotImplementedError("Phase D StatArbPairSpec requires target_gross_notional sizing")
        return BasketSpec(
            basket_id=spec.arb_id,
            legs=tuple(BasketLegSpec(symbol=leg.symbol, ratio=float(leg.ratio)) for leg in spec.legs),
            gross_notional=float(spec.sizing_policy.notional),
            freeze_hedge=bool(spec.hedge_policy.freeze_on_entry),
            hedged_margin_offset=float(spec.margin_model.hedged_margin_offset),
            metadata={
                "arb_type": spec.arb_type.value,
                "hedge_policy": spec.hedge_policy.kind.value,
                "sizing_policy": spec.sizing_policy.kind.value,
            },
        )

    @staticmethod
    def _stat_arb_roles(spec: StatArbPairSpec) -> Dict[str, str]:
        symbols = [leg.symbol for leg in spec.legs]
        roles = {leg.symbol: str(leg.role or "leg") for leg in spec.legs}
        if len(symbols) >= 2 and len(set(roles.values())) == 1:
            roles[symbols[0]] = "leg"
            roles[symbols[1]] = "hedge"
        return roles

    @staticmethod
    def _stat_arb_beta_drift_report(
        idx: pd.DatetimeIndex,
        spec: StatArbPairSpec,
        plan,
        rebalance_threshold: Optional[float],
    ) -> pd.DataFrame:
        symbols = [leg.symbol for leg in spec.legs]
        reference_symbol = symbols[0]
        rows = []
        for ts in idx:
            ref_units = float(plan.target_units.loc[ts, reference_symbol])
            ref_ratio = float(plan.entry_ratios.loc[ts, reference_symbol])
            active = abs(ref_units) > 1e-12 and abs(ref_ratio) > 1e-12
            for symbol in symbols:
                units = float(plan.target_units.loc[ts, symbol])
                current_ratio = float(plan.entry_ratios.loc[ts, symbol])
                if active:
                    frozen_ratio_to_ref = units / ref_units
                    current_ratio_to_ref = current_ratio / ref_ratio
                    abs_drift = abs(current_ratio_to_ref - frozen_ratio_to_ref)
                    rel_drift = abs_drift / max(abs(frozen_ratio_to_ref), 1e-12)
                else:
                    frozen_ratio_to_ref = 0.0
                    current_ratio_to_ref = 0.0
                    abs_drift = 0.0
                    rel_drift = 0.0
                rows.append(
                    {
                        "timestamp": ts,
                        "symbol": symbol,
                        "reference_symbol": reference_symbol,
                        "target_units": units,
                        "frozen_ratio_to_ref": frozen_ratio_to_ref,
                        "current_ratio_to_ref": current_ratio_to_ref,
                        "abs_beta_drift": abs_drift,
                        "rel_beta_drift": rel_drift,
                        "rebalance_threshold": rebalance_threshold,
                        "breached": (
                            rebalance_threshold is not None
                            and rel_drift > rebalance_threshold
                            and symbol != reference_symbol
                        ),
                    }
                )
        return pd.DataFrame(rows)

    @staticmethod
    def _stat_arb_spread_report(
        idx: pd.DatetimeIndex,
        spec: StatArbPairSpec,
        closes: Dict[str, pd.Series],
        plan,
    ) -> pd.DataFrame:
        symbols = [leg.symbol for leg in spec.legs]
        leg_symbol = symbols[0]
        hedge_symbol = symbols[1] if len(symbols) > 1 else symbols[0]
        leg_close = closes[leg_symbol].astype(float)
        hedge_close = closes[hedge_symbol].astype(float)
        ref_ratio = plan.entry_ratios[leg_symbol].replace(0.0, np.nan).astype(float)
        hedge_ratio = (plan.entry_ratios[hedge_symbol].astype(float) / ref_ratio).fillna(0.0)
        spread = leg_close + hedge_ratio * hedge_close
        return pd.DataFrame(
            {
                "leg_symbol": leg_symbol,
                "hedge_symbol": hedge_symbol,
                "leg_close": leg_close,
                "hedge_close": hedge_close,
                "hedge_ratio_to_leg": hedge_ratio,
                "spread": spread,
                "abs_spread": spread.abs(),
            },
            index=idx,
        )

    def _leg_pnl_report(
        self,
        idx: pd.DatetimeIndex,
        symbols: List[str],
        roles: Dict[str, str],
        result: BacktestResultV2,
        closes: Dict[str, pd.Series],
        funding: Dict[str, pd.Series],
        contract_sizes: Dict[str, float],
    ) -> pd.DataFrame:
        from ..reporting.executed_attribution import executed_leg_pnl_report

        return executed_leg_pnl_report(idx, symbols, roles, result, closes, contract_sizes)

    @staticmethod
    def _package_pnl_report(idx: pd.DatetimeIndex, result: BacktestResultV2, leg_pnl_report: pd.DataFrame) -> pd.DataFrame:
        grouped = leg_pnl_report.groupby("timestamp", sort=False)
        package_pnl = grouped["total_pnl"].sum().reindex(idx, fill_value=0.0)
        price_pnl = grouped["price_pnl"].sum().reindex(idx, fill_value=0.0)
        fill_pnl = grouped["fill_pnl"].sum().reindex(idx, fill_value=0.0)
        fees = grouped["fee"].sum().reindex(idx, fill_value=0.0)
        funding_pnl = grouped["funding_pnl"].sum().reindex(idx, fill_value=0.0)
        role_pnl = leg_pnl_report.pivot_table(
            index="timestamp",
            columns="role",
            values="total_pnl",
            aggfunc="sum",
            fill_value=0.0,
        ).reindex(idx, fill_value=0.0)
        leg_pnl = role_pnl["leg"] if "leg" in role_pnl else pd.Series(0.0, index=idx)
        hedge_pnl = role_pnl["hedge"] if "hedge" in role_pnl else pd.Series(0.0, index=idx)
        report = pd.DataFrame(
            {
                "price_pnl": price_pnl,
                "fill_pnl": fill_pnl,
                "fees": fees,
                "funding_pnl": funding_pnl,
                "leg_pnl": leg_pnl,
                "hedge_pnl": hedge_pnl,
                "spread_pnl": leg_pnl + hedge_pnl,
                "package_pnl": package_pnl,
                "equity_delta": result.equity.diff().fillna(0.0),
            },
            index=idx,
        )
        report["pnl_residual"] = report["equity_delta"] - report["package_pnl"]
        return report

    def _basis_leg_pnl_report(
        self,
        idx: pd.DatetimeIndex,
        spec: BasisArbitrageSpec,
        result: BacktestResultV2,
        closes: Dict[str, pd.Series],
        funding: Dict[str, pd.Series],
        contract_sizes: Dict[str, float],
    ) -> pd.DataFrame:
        from ..reporting.executed_attribution import executed_leg_pnl_report

        return executed_leg_pnl_report(idx, [leg.symbol for leg in spec.legs],
            {leg.symbol: leg.role for leg in spec.legs}, result, closes, contract_sizes)

    @staticmethod
    def _basis_spread_report(
        idx: pd.DatetimeIndex,
        spec: ArbitrageSpec,
        closes: Dict[str, pd.Series],
        target_units: pd.DataFrame,
    ) -> pd.DataFrame:
        symbols = [leg.symbol for leg in spec.legs]
        base_symbol = spec.spread_formula.base_symbol
        quote_symbol = spec.spread_formula.quote_symbol
        if base_symbol is None:
            base_symbol = next((leg.symbol for leg in spec.legs if leg.ratio < 0.0), symbols[0])
        if quote_symbol is None:
            quote_symbol = next((leg.symbol for leg in spec.legs if leg.ratio > 0.0), symbols[-1])

        base_close = closes[base_symbol].astype(float)
        quote_close = closes[quote_symbol].astype(float)
        spread = quote_close - base_close
        ratio_spread = quote_close / base_close.replace(0.0, np.nan) - 1.0
        expiry = next((leg.expiry for leg in spec.legs if leg.symbol == quote_symbol and leg.expiry is not None), None)
        if expiry is None:
            expiry = next((leg.expiry for leg in spec.legs if leg.expiry is not None), None)
        if expiry is None:
            annualized = pd.Series(np.nan, index=idx, dtype=float)
        else:
            days_to_expiry = pd.Series(
                [(expiry - ts).total_seconds() / 86_400.0 for ts in idx],
                index=idx,
                dtype=float,
            )
            annualized = ratio_spread * (365.0 / days_to_expiry.where(days_to_expiry > 0.0))

        report = pd.DataFrame(
            {
                "base_symbol": base_symbol,
                "quote_symbol": quote_symbol,
                "base_close": base_close,
                "quote_close": quote_close,
                "spread": spread,
                "ratio_spread": ratio_spread,
                "annualized_basis": annualized,
            },
            index=idx,
        )
        for symbol in symbols:
            report[f"target_units_{symbol}"] = target_units[symbol]
        return report

    @staticmethod
    def _carry_report(
        idx: pd.DatetimeIndex,
        spec: ArbitrageSpec,
        result: BacktestResultV2,
        closes: Dict[str, pd.Series],
        funding: Dict[str, pd.Series],
        contract_sizes: Dict[str, float],
        leg_pnl_report: pd.DataFrame,
    ) -> pd.DataFrame:
        rows = []
        actual_funding = leg_pnl_report.set_index(["timestamp", "symbol"])["funding_pnl"]
        for i, ts in enumerate(idx):
            for leg in spec.legs:
                symbol = leg.symbol
                prev_units = 0.0 if i == 0 else float(result.positions[f"Position_{symbol}"].iloc[i - 1])
                close_price = float(closes[symbol].iloc[i])
                notional = abs(prev_units) * close_price * float(contract_sizes[symbol])
                funding_cost = -float(actual_funding.loc[(ts, symbol)])
                rows.append(
                    {
                        "timestamp": ts,
                        "symbol": symbol,
                        "role": leg.role,
                        "funding_enabled": bool(leg.funding_enabled),
                        "borrow_rate": float(spec.carry_model.borrow_rate),
                        "cash_yield": float(spec.carry_model.cash_yield),
                        "notional": notional,
                        "funding_cost": funding_cost,
                    }
                )
        return pd.DataFrame(rows)

    @staticmethod
    def _build_fills(
        sorted_orders, idx, fill_bar, fill_qty, fill_price, fill_fee, *, fill_order=None, resolved_delta=None,
    ) -> List[Fill]:
        fills: List[Fill] = []
        filled_indices = np.flatnonzero(fill_bar >= 0)
        if fill_order is None:
            filled_indices = filled_indices[np.argsort(fill_bar[filled_indices], kind="stable")]
        else:
            filled_indices = fill_order
        for sorted_idx in filled_indices:
            order = sorted_orders[int(sorted_idx)][1]
            bar = int(fill_bar[sorted_idx])
            metadata = dict(getattr(order, "metadata", {}) or {})
            if getattr(order, "tag", None) is not None:
                metadata.setdefault("tag", order.tag)
            if getattr(order, "parent_order_id", None) is not None:
                metadata.setdefault("parent_order_id", order.parent_order_id)
            if getattr(order, "oco_group_id", None) is not None:
                metadata.setdefault("oco_group_id", order.oco_group_id)
            side = order.side
            if resolved_delta is not None:
                side = OrderSide.BUY if resolved_delta[sorted_idx] > 0.0 else OrderSide.SELL
            fills.append(
                Fill(
                    timestamp=idx[bar],
                    symbol=order.symbol,
                    side=side,
                    qty=float(fill_qty[sorted_idx]),
                    price=float(fill_price[sorted_idx]),
                    fee=float(fill_fee[sorted_idx]),
                    liquidity=(
                        LiquiditySide.TAKER
                        if order.order_type is OrderType.MARKET
                        else LiquiditySide.MAKER
                    ),
                    order_id=order.order_id,
                    metadata={**metadata, "source": "native_event"},
                )
            )
        return fills
