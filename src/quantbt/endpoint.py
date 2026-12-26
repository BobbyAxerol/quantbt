"""
Unified public endpoint for notebooks and services.

`QuantBTEndpoint` is the stable integration surface above legacy and V2
backtest engines. It stores *how* to run a backtest at construction time, while
`backtest()` / `simulate()` receive the actual data, signals, orders, or basket
objects.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass, replace
from enum import Enum
import hashlib
import json
from math import isclose, isfinite
from pathlib import Path
from time import perf_counter
from typing import TYPE_CHECKING, Dict, Mapping, Optional, Sequence, Union
import sys
import warnings

import numpy as np
import pandas as pd

from .backtester import BacktestEngine
from .backends import (
    NativeEventBackend,
    NativeEventConfig,
    NativeEventScoreRequirements,
    NativeOptionConfig,
    NativePortfolioBackend,
    NativePortfolioConfig,
    NativeVectorizedBackend,
    NativeVectorizedConfig,
)
from .core.arbitrage import (
    BasisArbitrageSpec,
    CalendarSpreadSpec,
    CrossExchangeArbSpec,
    FundingArbitrageSpec,
    IndexBasketArbSpec,
    LinearPackageArbSpec,
    OptionsVolArbSpec,
    SpotPerpCashCarrySpec,
    StatArbPairSpec,
    TriangularArbSpec,
    build_arbitrage_order_plan,
)
from .core.basket import build_frozen_basket_orders, require_best_effort_basket_execution
from .core.execution_depth import (
    NautilusExecutionDepthConfig,
    simulate_nautilus_order_package_depth,
)
from .core.event_contracts import EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE, reject_retired_event_contract
from .core.execution_contract import ExecutionContract
from .core.event_contracts import get_event_clock_contract
from .core.constraints import build_quantity_constraints
from .core.intrabar_reference import (
    IntrabarIntentTape,
    IntrabarLevelMode,
    IntrabarSizingMode,
    run_intrabar_reference,
)
from .core.intrabar_session import IntrabarSessionTape, SessionExecutionPolicy
from .core.intrabar_kernel import FillReplayTape, run_fill_replay_kernel, run_intrabar_kernel, run_intrabar_session_kernel
from .backends.native_intrabar_rust import prepare_rust_intrabar_market, run_rust_intrabar_kernel
from .backends.native_reactive_window import ReactiveWindowV1
from .core.fill_replay_v2 import (
    FillReplayTapeV2,
    FundingReplayTapeV2,
    run_fill_replay_v2_native,
)
from .core.market_tape import PreparedMarketTape, market_utc_index, prepare_market_tape
from .core.market_tape import standardize_compatibility_frame as _standardize_frame
from .core.ohlcv_observations import require_executable_candles
from .core.capital_returns import POSITIVE_CAPITAL_PREFIX, capital_prefix_returns
from .core.preprocessor import (PreparedMarketArrays, align_portfolio_prices, normalize_series_clock, reindex_series_asof,
                                slice_prepared_market_arrays, validate_datetime)
from .core.market_calendar_v2 import (
    CalendarPolicyV2,
    MissingObservationPolicyV1,
    PreparedMarketCacheV2,
    PreparedMarketHandleV2,
    prepare_market_handle_v2,
)
from .core.instrument_registry_v2 import InstrumentRegistryV2, prepare_instrument_registry_v2
from .core.prepared_execution_v2 import PreparedExecutionPlanV2, prepare_execution_plan_v2
from .core.orders import OrderCommand, OrderIntent, order_intents_to_lifecycle_commands
from .core.results import (
    BacktestResultV2,
    NativeEventScalarScoreResult,
    NativeEventScoreResult,
)
from .core.runtime_governance import RuntimeBudgetV1
from .core.research_audit import ResearchRetentionPlanV1
from .core.portfolio_validation import validate_gross_cross_account
from .core.schema import AccountConfig, BasketLegSpec, BasketSpec, ExecutionConfig, InstrumentSpec, OrderSide, OrderType, TimeInForce
from .core.structured_orders import (
    BracketOrderSpec,
    DcaGridSpec,
    build_bracket_order_plan,
    build_dca_grid_order_plan,
)
from .core.types import BacktestResult
from .engines import BacktestEngineV2, OptionBacktestEngine, PortfolioBacktestEngine
from .sizing.modes import compute_target_units
from .options.execution import OptionExecutionConfig
from .options.capabilities import OptionSettlementPolicy, option_capability_registry_v1
from .options.fees import OptionFeeSchedule
from .options.hedging import OptionHedgeConfig
from .options.margin import ExternalOptionMarginValidator, OptionMarginConfig
from .options.cache import OptionPreparedRunCache
from .options.packages import OptionPackageIntent
from .options.schema import OptionInstrumentRegistry, OptionInstrumentSpec
from .options.strategy import OptionStrategyRun
from .strategies import PreparedStrategyAdapter

if TYPE_CHECKING:
    from .walkforward import WalkForwardConfig


SeriesMap = Dict[str, pd.Series]
FrameMap = Dict[str, pd.DataFrame]


class NativeEventProfile(str, Enum):
    """Stable high-level retention/execution profile for event-driven runs."""

    RESEARCH = "research"
    OPTIMIZE = "optimize"
    AUDIT = "audit"


_NATIVE_EVENT_PROFILE_OPTIONS = {
    NativeEventProfile.RESEARCH: {
        "reactive_execution_mode": "fast",
        "reactive_kernel_mode": "single_pass",
        "report_level": "minimal",
        "audit_sink": "none",
    },
    NativeEventProfile.OPTIMIZE: {
        "reactive_execution_mode": "fast",
        "reactive_kernel_mode": "single_pass",
        "report_level": "score",
        "audit_sink": "none",
    },
    NativeEventProfile.AUDIT: {
        "reactive_execution_mode": "audit",
        "reactive_kernel_mode": "replay_certified",
        "report_level": "audit",
        "audit_sink": "memory",
    },
}
_NATIVE_EVENT_PUBLIC_BACKENDS = frozenset({"auto", "python", "rust"})


def _normalize_native_event_profile(profile: Union[str, NativeEventProfile]) -> NativeEventProfile:
    value = profile.value if isinstance(profile, NativeEventProfile) else str(profile).lower().strip()
    try:
        return NativeEventProfile(value)
    except ValueError as exc:
        valid = ", ".join(item.value for item in NativeEventProfile)
        raise ValueError(f"profile must be one of: {valid}; received {profile!r}") from exc


def _resolve_event_driven_kwargs(
    *,
    input_mode: str,
    profile: Union[str, NativeEventProfile],
    backend: str,
    kwargs: Dict,
) -> Dict:
    """Resolve the small public facade into one legacy endpoint config.

    This function only resolves configuration. Matching, accounting, and
    result construction remain owned by the existing endpoint constructors.
    """

    mode = str(input_mode).lower().strip()
    if mode not in {"strategy", "orders"}:
        raise ValueError("input_mode must be 'strategy' or 'orders'")

    profile_value = _normalize_native_event_profile(profile)
    public_backend = str(backend).lower().strip()
    if public_backend not in _NATIVE_EVENT_PUBLIC_BACKENDS:
        raise ValueError("backend must be one of: auto, python, rust")

    resolved = dict(kwargs)
    profile_options = dict(_NATIVE_EVENT_PROFILE_OPTIONS[profile_value])
    from .core.event_chronology_contract import ChronologicalOHLCV1
    chronology = isinstance(resolved.get("execution_contract"), ChronologicalOHLCV1)
    if chronology:
        profile_options.update(reactive_kernel_mode="single_pass", audit_mode="native_trace")
    for key, value in profile_options.items():
        if key in resolved:
            raise ValueError(
                f"profile='{profile_value.value}' controls {key}; "
                f"use the advanced native_event_{'strategy' if mode == 'strategy' else 'lifecycle'} "
                "constructor for custom low-level combinations"
            )
        resolved[key] = value

    advanced_backend = resolved.get("native_backend")
    if advanced_backend is not None and public_backend != "auto":
        raise ValueError("pass either backend=... or advanced native_backend=..., not both")
    if advanced_backend is None:
        resolved["native_backend"] = public_backend

    metadata = dict(resolved.pop("metadata", {}) or {})
    metadata.setdefault(
        "event_driven_facade",
        {
            "input_mode": mode,
            "profile": profile_value.value,
            "backend": public_backend,
        },
    )
    if chronology:
        metadata["event_driven_facade"] = dict(input_mode=mode, profile=profile_value.value,
            backend=public_backend, verification="chronological_single_pass_independent_audit",
            replay_certified=False)
    resolved["metadata"] = metadata
    return resolved


@dataclass(frozen=True)
class EndpointConfig:
    """
    Configuration for `QuantBTEndpoint`.

    Parameters
    ----------
    mode:
        Strategy integration mode. Supported values are `single_signal`,
        `pct_equity`, `signal_notional`, `dca_ladder`, `orders`, `basket`,
        `portfolio`, `arbitrage`, `options`, `walk_forward`, and
        `nautilus_validation`.
    backend:
        Engine selector. Use `auto` for domain-safe defaults, or explicitly set
        `legacy`, `native_vectorized`, `native_event`, or `nautilus`.
    native_backend:
        Native-event implementation selector: `python`, `rust`, `auto`, or
        `replay_certified`. It is only consulted by native-event backends;
        omitted means preserve the environment/default selection policy.
    backend_policy:
        Native-event auto-routing policy: `certified_only` (default),
        `prefer_native`, or `prefer_compatibility`. It cannot bypass product
        certification, extension compatibility, or emergency rollback gates.
    sizing:
        Position sizing contract for signal modes. Examples: `%_equity`,
        `signal_notional`, `notional`, `unit`, `dca_ladder`.
    account:
        Account/margin config used by V2 engines. Legacy runs also read
        `initial_capital`, `leverage`, and `maintenance_ratio` from this object.
    execution:
        Execution/slippage config used by V2 engines. Legacy runs use the
        endpoint `slippage` fraction.
    fee:
        Legacy compatibility round-trip fee. It is converted to canonical
        one-way `fee_rate` at the endpoint boundary when explicit `fee_rate`
        is omitted.
    fee_rate:
        Canonical one-way fee. If supplied, it has priority over `fee`.
    alloc_per_trade:
        Notional allocation for notional sizing modes, or equity fraction for
        `%_equity`.
    use_pyramiding:
        If false, raw signals are snapped to {-1, 0, 1}.
    use_funding:
        Whether funding should be applied where the selected engine supports it.
    funding_rate:
        Scalar, series, or per-symbol mapping of funding rates. For chronological
        prepared orders, an omitted rate lets the prepared market supply funding.
    contract_size:
        Contract multiplier, scalar or per-symbol mapping.
    slippage:
        Legacy execution slippage fraction. Example: `0.0001` is 1 bp.
    portfolio_mode:
        Multi-symbol allocation mode for portfolio endpoint.
    asset_type:
        Asset type used by portfolio endpoint defaults.
    basket:
        Optional basket spec stored at construction time for basket simulations.
    arbitrage_spec:
        Optional arbitrage spec stored at construction time for the future
        ArbitrageBacktestEngine.
    structured_order_spec:
        Optional DCA/grid or bracket/OCO package spec compiled into explicit
        orders for Nautilus structured-order validation.
    symbols:
        Optional symbol list. Single-symbol endpoints use the first symbol.
    dca_kwargs:
        Extra DCA ladder parameters forwarded to legacy `BacktestEngine`.
    nautilus_config:
        Optional `NautilusBackendConfig` instance for Nautilus validation runs.
    nautilus_depth_config:
        Optional `NautilusExecutionDepthConfig` for package-order preflight.
        Existing endpoints are unchanged when this is omitted.
    report_level:
        Native portfolio artifact policy. `full` preserves all audit reports;
        `standard` keeps core audit tables; `minimal` keeps accounting outputs
        for optimizer/service loops. Existing calls default to `full`.
    runtime_budget:
        Optional `RuntimeBudgetV1` admission and safe-point limits for native
        event and prepared runtime workloads. Omitted limits preserve existing
        behavior.
    shadow_evidence_dir:
        Optional directory for sampled Rust/Python mismatch bundles. A
        mismatch activates the backend-instance native kill switch.
    option_config:
        Optional `NativeOptionConfig` for native option simulations.
    strategy_class:
        Optional strategy callable/class for `walk_forward` mode. The strategy
        must return a Series, DataFrame, or `{symbol: Series}` OOS output.
    walkforward_config:
        Optional `WalkForwardConfig` for split/stitch behavior.
    metadata:
        Free-form service metadata carried by the endpoint.
    """

    mode: str = "single_signal"
    backend: str = "auto"
    native_backend: Optional[str] = None
    backend_policy: Optional[str] = None
    native_static_abi: str = "0.5"
    native_order_ambiguity_capture_limit: Optional[int] = None
    target_runtime: str = "numba"
    sizing: str = "signal_notional"
    account: AccountConfig = field(default_factory=lambda: AccountConfig(initial_capital=100_000.0))
    execution: ExecutionConfig = field(default_factory=ExecutionConfig)
    fee: float = 0.0004
    fee_rate: Optional[float] = None
    alloc_per_trade: Union[float, Dict[str, float]] = 100_000.0
    use_pyramiding: bool = True
    use_funding: bool = True
    funding_rate: Optional[Union[float, pd.Series, Dict]] = None
    contract_size: Union[float, Dict[str, float]] = 1.0
    instruments: Optional[Union[Dict[str, InstrumentSpec], Sequence[InstrumentSpec]]] = None
    qty_step: Optional[Union[float, Dict[str, float]]] = None
    lot_size: Optional[Union[float, Dict[str, float]]] = None
    slot_size: Optional[Union[float, Dict[str, float]]] = None
    min_qty: Optional[Union[float, Dict[str, float]]] = None
    min_notional: Optional[Union[float, Dict[str, float]]] = None
    slippage: float = 0.0001
    portfolio_mode: str = "longshort"
    portfolio_execution: object = None
    betas: Union[float, Dict[str, float], None] = None
    risk_lookback: int = 60
    asset_type: str = "crypto"
    basket: Optional[BasketSpec] = None
    arbitrage_spec: object = None
    structured_order_spec: object = None
    event_engine_version: str = "v1"
    execution_contract: object = None
    reactive_execution_mode: str = "fast"
    reactive_kernel_mode: str = "replay_certified"
    reactive_runtime: str = "legacy_python_loop"
    reactive_gil_policy: str = "held_for_session"
    audit_mode: Optional[str] = None
    oracle_sample_rate: float = 0.0
    oracle_sample_seed: int = 0
    symbols: Optional[Sequence[str]] = None
    dca_kwargs: Dict = field(default_factory=dict)
    nautilus_config: object = None
    nautilus_depth_config: Optional[NautilusExecutionDepthConfig] = None
    option_config: object = None
    report_level: str = "full"
    audit_sink: str = "memory"
    audit_sink_path: Optional[str] = None
    runtime_budget: RuntimeBudgetV1 = field(default_factory=RuntimeBudgetV1)
    shadow_evidence_dir: Optional[str] = None
    strategy_class: object = None
    walkforward_config: Optional[WalkForwardConfig] = None
    wfo_execution_config: Optional["EndpointConfig"] = None
    wfo_financial_provider: object = None
    walkforward_target_mode: str = "signal_notional"
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        from .core.event_chronology_contract import ChronologicalOHLCV1
        from .core.order_ambiguity import validate_native_order_ambiguity_limit
        from .core.ohlcv_input_contract import validate_bar_execution_configuration

        reject_retired_event_contract(self.execution_contract)
        reject_retired_event_contract(self.event_engine_version)
        if self.funding_rate is None and not isinstance(self.execution_contract, ChronologicalOHLCV1):
            object.__setattr__(self, "funding_rate", 0.0)
        validate_native_order_ambiguity_limit(self.native_order_ambiguity_capture_limit)
        validate_bar_execution_configuration(self.mode,self.execution_contract,backend=self.backend,portfolio_mode=self.portfolio_mode)
        if self.account.liquidation_execution is not None:
            from .core.liquidation_closeout import require_endpoint_closeout_support
            require_endpoint_closeout_support(self.account.liquidation_execution,mode=self.mode,
                backend=self.backend,chronology=self.execution_contract,native_backend=self.native_backend,
                portfolio_execution=self.portfolio_execution,
                report_level=self.report_level,audit_sink=self.audit_sink)
        from .core.nautilus_liquidity import is_native_candle_profile
        native_candle=is_native_candle_profile(self.execution_contract)
        if self.backend=='nautilus' and self.execution_contract is not None and not native_candle:
            raise TypeError('Nautilus execution_contract requires an explicit supported candle profile')
        if native_candle and (self.backend!='nautilus' or self.mode not in ('orders','nautilus_dca_grid','nautilus_bracket_orders')):
            raise ValueError('Nautilus candle V1/V2 requires explicit Nautilus orders/structured facade')
        if self.portfolio_execution is not None:
            from .core.portfolio_conditional import PortfolioConditionalV1
            if (type(self.portfolio_execution) is not PortfolioConditionalV1 or self.mode!='portfolio'
                    or self.backend!='native_event' or self.native_backend not in ('python','rust') or self.portfolio_mode!='longshort'):
                raise ValueError('PortfolioConditionalV1 requires portfolio longshort/backend=native_event and explicit Python/Rust')
            from .core.order_group_policy import require_chronological_owner
            require_chronological_owner(self.portfolio_execution.chronology,self.native_backend,self.reactive_runtime)
        if self.mode.lower().strip() == "dca_ladder" or str(self.sizing).lower().strip() in {"dca_ladder","dca"}:
            from .core.ohlcv_sequence_notice import DCA_CLOSE_INGRESS, warn_legacy_sequence
            warn_legacy_sequence(DCA_CLOSE_INGRESS)
        if self.mode.lower().strip() in {"native_event_dca_grid","nautilus_dca_grid"}:
            if getattr(self.structured_order_spec,'cycle_policy','static_legacy')!='static_legacy':
                if native_candle:
                    if self.structured_order_spec.cycle_policy!='owned_actual_fill_v2':
                        raise NotImplementedError('native owned candle DCA requires owned_actual_fill_v2')
                else:
                    from .core.order_group_policy import require_chronological_owner
                    require_chronological_owner(self.execution_contract,self.native_backend,self.reactive_runtime)
                    if self.mode.lower().strip()!='native_event_dca_grid':
                        raise ValueError('DCA cycle requires native_event_dca_grid with explicit Python V4')
            from .core.ohlcv_sequence_notice import RetiredDcaWarning,structured_dca_protection_assumptions
            assumptions=structured_dca_protection_assumptions(self.structured_order_spec)
            if assumptions is not None and assumptions['can_reopen_after_exit']:
                warnings.warn(assumptions['summary'],RetiredDcaWarning,stacklevel=3)
            elif getattr(self.structured_order_spec, 'cycle_policy', None) == 'static_legacy':
                warnings.warn("RETIRED static_legacy DCA. Use owned_actual_fill_v2 with V4 for new cycles.",
                              RetiredDcaWarning, stacklevel=3)

    @property
    def v2_fee_rate(self) -> float:
        return self.fee / 2.0 if self.fee_rate is None else float(self.fee_rate)

    @property
    def canonical_one_way_fee_rate(self) -> float:
        return self.v2_fee_rate


_LEGACY_SINGLE_MODES = frozenset({
    "single_signal",
    "pct_equity",
    "%_equity",
    "signal_notional",
    "dca_ladder",
})
_LEGACY_AUTO_MODES = frozenset({"pct_equity", "%_equity", "dca_ladder"})
_LEGACY_AUTO_SIZINGS = frozenset({"pct_equity", "%_equity", "dca_ladder", "dca"})
_WF_SCALAR_TARGETS = frozenset({
    "",
    "single_signal",
    "pct_equity",
    "%_equity",
    "signal_notional",
    "dca_ladder",
    "dca",
    "notional",
    "unit",
})


def _uses_legacy_backtest_costs(
    mode: str, sizing: str, backend: str, walkforward_target_mode: str = ""
) -> bool:
    backend_norm = str(backend).lower().strip()
    if backend_norm not in {"auto", "legacy"}:
        return False
    mode_norm = str(mode).lower().strip()
    sizing_norm = str(sizing).lower().strip()
    if mode_norm in _LEGACY_SINGLE_MODES:
        if backend_norm == "legacy":
            return True
        return mode_norm in _LEGACY_AUTO_MODES or sizing_norm in _LEGACY_AUTO_SIZINGS
    if mode_norm == "walk_forward":
        wf_target = str(walkforward_target_mode or "").lower().strip()
        if wf_target in _WF_SCALAR_TARGETS:
            if backend_norm == "legacy":
                return True
            return wf_target in _LEGACY_AUTO_SIZINGS or sizing_norm in _LEGACY_AUTO_SIZINGS
    return False


def _uses_pct_equity_costs(mode: str, sizing: str, backend: str) -> bool:
    return _uses_legacy_backtest_costs(mode, sizing, backend)


def _require_legacy_fee_agreement(round_trip_fee: float, one_way_fee: float) -> None:
    if not isclose(float(round_trip_fee) / 2.0, float(one_way_fee), rel_tol=0.0, abs_tol=1e-15):
        raise ValueError("legacy BacktestEngine routes require fee_rate to equal legacy fee / 2 when both are supplied")


def _require_pct_equity_fee_agreement(round_trip_fee: float, one_way_fee: float) -> None:
    _require_legacy_fee_agreement(round_trip_fee, one_way_fee)


def _resolve_legacy_backtest_execution(config: EndpointConfig) -> ExecutionConfig:
    fee_rate = float(config.v2_fee_rate)
    if not isfinite(fee_rate) or fee_rate < 0.0:
        raise ValueError("legacy BacktestEngine fee must be finite and >= 0")
    _require_legacy_fee_agreement(config.fee, fee_rate)
    slippage = float(config.slippage)
    if not isfinite(slippage) or not 0.0 <= slippage < 1.0:
        raise ValueError("legacy BacktestEngine slippage must be finite and in [0, 1)")
    execution = config.execution
    if execution.slippage_bps == 0.0:
        return replace(execution, slippage_bps=slippage * 10_000.0) if slippage else execution
    if not isclose(execution.slippage_rate, slippage, rel_tol=0.0, abs_tol=1e-15):
        raise ValueError(
            "legacy BacktestEngine routes require ExecutionConfig.slippage_bps to equal legacy slippage when both are supplied"
        )
    return execution


def _resolve_pct_equity_execution(config: EndpointConfig) -> ExecutionConfig:
    return _resolve_legacy_backtest_execution(config)


@dataclass(frozen=True)
class PreparedIntrabarRunner:
    """Prepared single-symbol intrabar runner for repeated WFO/Optuna runs."""

    endpoint: "QuantBTEndpoint"
    tape: PreparedMarketTape
    symbol: str
    contract: ExecutionContract
    profile_metadata: Dict
    session_policy: Optional[SessionExecutionPolicy] = None
    session_tape: Optional[IntrabarSessionTape] = None
    rust_prepared_market: object = None
    _bound_profile: object = field(default=None, repr=False)

    @property
    def market(self) -> PreparedMarketTape:
        return self.tape

    def run(self, intent: IntrabarIntentTape, *, report_level: Optional[str] = None) -> BacktestResultV2:
        config = self.endpoint.config
        from .preparation.intrabar_profile import IntrabarPreparedProfileV2, bind_intrabar_profile_v2
        bound = getattr(self, "_bound_profile", None)
        if type(bound) is not IntrabarPreparedProfileV2:
            raise ValueError("prepared intrabar runner requires fresh V2 financial preparation")
        actual = bind_intrabar_profile_v2(config=config, market_signature=self.tape.signature,
            bar_timestamp_semantics=self.tape.bar_timestamp_semantics, symbol=self.symbol,
            contract=_execution_contract_from_config(config), execution_kwargs=self.endpoint._intrabar_execution_kwargs(self.symbol),
            contract_size=_scalar_for_symbol(config.contract_size, self.symbol),
            session_policy=_session_policy_from_config(config), session_tape=self.session_tape)
        runner_policy = None if self.session_policy is None else self.session_policy.to_metadata()
        if (actual.encoded != bound.encoded
                or self.contract.to_metadata() != actual.to_metadata()["execution_contract"]
                or runner_policy != actual.to_metadata()["session_policy"]):
            raise ValueError("prepared intrabar financial configuration changed; prepare a fresh runner")
        level = report_level or config.report_level
        kwargs = {
            "tape": self.tape,
            "intent": intent,
            "account": config.account,
            "contract": self.contract,
            "fee_rate": config.v2_fee_rate,
            "slippage_rate": float(config.execution.slippage_rate),
            "contract_size": _scalar_for_symbol(config.contract_size, self.symbol),
            **self.endpoint._intrabar_execution_kwargs(self.symbol),
            "report_level": level,
        }
        if str(config.mode).lower().strip() == "intrabar_bracket_rust":
            cache = getattr(self.endpoint, "_rust_intrabar_preparation", None)
            if cache is None:
                from .preparation.native_execution import NativeExecutionPreparationCache

                cache = NativeExecutionPreparationCache()
                self.endpoint._rust_intrabar_preparation = cache
            kernel = run_rust_intrabar_kernel(
                **kwargs,
                session_policy=self.session_policy,
                session_tape=self.session_tape,
                native_preparation_cache=cache,
                audit_detail_limit=config.metadata.get("intrabar_audit_detail_limit"),
                prepared_market=self.rust_prepared_market,
                # A prepared runner has already bound the immutable market. A
                # candidate intent is mutable and one-shot, so retain all
                # validation but do not hash/cache it a second time.
                reuse_request=False,
            )
        elif self.session_policy is not None:
            kernel = run_intrabar_session_kernel(
                **kwargs,
                session_policy=self.session_policy,
                session_tape=self.session_tape,
            )
        else:
            kernel = run_intrabar_kernel(**kwargs)
        idx = kernel.equity.index
        returns = kernel.equity.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0)
        diagnostics = pd.DataFrame(
            {
                "average_entry": kernel.average_entry,
                "active_stop": kernel.active_stop,
                "active_take_profit": kernel.active_take_profit,
                "event_flags": kernel.event_flags,
                "initial_margin": kernel.initial_margin,
                "maintenance_margin": kernel.maintenance_margin,
                "fees": kernel.fees,
                "funding": kernel.funding,
            },
            index=idx,
        )
        metadata = {
            **kernel.metadata,
            "input_mode": "intrabar_intent",
            "symbol": self.symbol,
            "phase": "31F_prepared_intrabar_runner",
            "prepared_runner": True,
            "profile_metadata": bound.to_metadata(),
            "fills_report": kernel.fills_report,
            "positions_report": pd.DataFrame({f"Position_{self.symbol}": kernel.position}, index=idx),
        }
        result = BacktestResultV2(
            equity=kernel.equity,
            returns=returns,
            positions=pd.DataFrame({f"Position_{self.symbol}": kernel.position.to_numpy(dtype=float)}, index=idx),
            closes=pd.DataFrame({f"Close_{self.symbol}": self.tape.closes[:, 0]}, index=idx),
            symbols=[self.symbol],
            initial_capital=float(config.account.initial_capital),
            leverage=float(config.account.leverage),
            liquidated=bool(kernel.liquidated),
            liquidation_bar=int(kernel.liquidation_bar),
            fills=kernel.fills,
            fees=kernel.fees,
            funding=kernel.funding,
            margin=diagnostics[["initial_margin", "maintenance_margin"]],
            diagnostics=diagnostics,
            metadata=metadata,
        )
        self.endpoint.engine = kernel
        self.endpoint._store_result(result)
        return self.endpoint.result


@dataclass(frozen=True)
class PreparedNativeEventStrategyRunner:
    """Prepared native-event reactive runner for repeated strategy scoring."""

    endpoint: "QuantBTEndpoint"
    idx: pd.DatetimeIndex
    symbols: list
    close_map: SeriesMap
    high_map: SeriesMap
    low_map: SeriesMap
    opens_arr: np.ndarray
    volumes_arr: np.ndarray
    market_arrays: object
    backend: NativeEventBackend
    reactive_market_binding: object | None
    profile_metadata: Dict
    runs: int = 0
    scores: int = 0

    def _execution_config(self) -> EndpointConfig:
        config = self.endpoint.config
        prepared_limit = self.profile_metadata.get("native_order_ambiguity_capture_limit")
        if config.native_order_ambiguity_capture_limit != prepared_limit:
            raise ValueError("prepared native-event ambiguity capture limit changed; prepare a new runner")
        _validate_native_order_ambiguity_config(config)
        return config

    def run(self, strategy, *, report_level: Optional[str] = None) -> BacktestResultV2:
        """Run the prepared strategy and return the public BacktestResultV2."""
        if strategy is None:
            raise ValueError("prepared native-event runner requires strategy=...")
        config = self._execution_config()
        level = report_level or config.report_level
        result = self.backend.run_strategy(
            datetime_index=self.idx,
            strategy=strategy,
            closes=None,
            contract_size=config.contract_size,
            leverage=config.account.leverage,
            fee_rate=config.v2_fee_rate,
            symbols=self.symbols,
            instruments=config.instruments,
            qty_step=config.qty_step,
            lot_size=config.lot_size,
            slot_size=config.slot_size,
            min_qty=config.min_qty,
            min_notional=config.min_notional,
            execution_mode=config.reactive_execution_mode,
            reactive_kernel_mode=config.reactive_kernel_mode,
            reactive_runtime=config.reactive_runtime,
            reactive_gil_policy=config.reactive_gil_policy,
            report_level=level,
            audit_sink=config.audit_sink,
            audit_sink_path=config.audit_sink_path,
            market_arrays=self.market_arrays,
            opens_arr=self.opens_arr,
            volumes_arr=self.volumes_arr,
            _prepared_reactive_market_binding=self.reactive_market_binding,
        )
        result.metadata.setdefault("prepared_native_event_strategy", self.metadata)
        object.__setattr__(self, "runs", self.runs + 1)
        self.endpoint._store_result(result)
        return self.endpoint.result

    simulate = run

    def run_window(
        self,
        strategy,
        *,
        start_bar: int,
        end_bar: int,
        report_level: Optional[str] = None,
        _metric_witness_trading_days: int | None = None,
        _metric_witness_control=None,
    ) -> BacktestResultV2:
        """Run one fresh account on an absolute prepared-market window.

        This is the cold audit companion to :meth:`score` for reactive WFO.
        It preserves absolute callback/event-bar coordinates and the shared
        Rust market tape; it intentionally does not overwrite the endpoint's
        last public result because a segmented WFO owns several fold results.
        """

        if strategy is None:
            raise ValueError("prepared native-event window runner requires strategy=...")
        config = self._execution_config()
        window = ReactiveWindowV1.resolve(len(self.idx), start_bar, end_bar)
        start, end = window.start, window.end
        level = report_level or config.report_level
        result = self.backend.run_strategy(
            datetime_index=self.idx,
            strategy=strategy,
            closes=None,
            contract_size=config.contract_size,
            leverage=config.account.leverage,
            fee_rate=config.v2_fee_rate,
            symbols=self.symbols,
            instruments=config.instruments,
            qty_step=config.qty_step,
            lot_size=config.lot_size,
            slot_size=config.slot_size,
            min_qty=config.min_qty,
            min_notional=config.min_notional,
            execution_mode=config.reactive_execution_mode,
            reactive_kernel_mode=config.reactive_kernel_mode,
            reactive_runtime=config.reactive_runtime,
            reactive_gil_policy=config.reactive_gil_policy,
            report_level=level,
            audit_sink=config.audit_sink,
            audit_sink_path=config.audit_sink_path,
            market_arrays=self.market_arrays,
            opens_arr=self.opens_arr,
            volumes_arr=self.volumes_arr,
            _prepared_reactive_market_binding=self.reactive_market_binding,
            _start_bar=start,
            _end_bar=end,
            _allow_prepared_window=True,
            _metric_witness_trading_days=_metric_witness_trading_days,
            _metric_witness_control=_metric_witness_control,
        )
        result.metadata.setdefault("prepared_native_event_strategy", self.metadata)
        result.metadata["prepared_native_event_window"] = {
            "start_bar": start,
            "end_bar": end,
            "bar_coordinate": "absolute_prepared_market",
        }
        object.__setattr__(self, "runs", self.runs + 1)
        return result

    def score(
        self,
        strategy,
        *,
        trading_days: int = 365,
        score_requirements: Optional[NativeEventScoreRequirements] = None,
        start_bar: int = 0,
        end_bar: Optional[int] = None,
    ) -> Union[NativeEventScoreResult, NativeEventScalarScoreResult]:
        """
        Run the prepared strategy through the direct score path.

        The default compatibility contract stores ndarray accounting arrays and
        scalar metrics. Passing ``NativeEventScoreRequirements.scalar_score_contract()``
        returns the low-retention scalar result instead. Neither form updates
        ``endpoint.result``.
        """
        if strategy is None:
            raise ValueError("prepared native-event score requires strategy=...")
        config = self._execution_config()
        window = ReactiveWindowV1.resolve(len(self.idx), start_bar, end_bar)
        score = self.backend.run_strategy_score(
            datetime_index=self.idx,
            strategy=strategy,
            closes=None,
            contract_size=config.contract_size,
            leverage=config.account.leverage,
            fee_rate=config.v2_fee_rate,
            symbols=self.symbols,
            instruments=config.instruments,
            qty_step=config.qty_step,
            lot_size=config.lot_size,
            slot_size=config.slot_size,
            min_qty=config.min_qty,
            min_notional=config.min_notional,
            execution_mode=config.reactive_execution_mode,
            reactive_runtime=config.reactive_runtime,
            reactive_gil_policy=config.reactive_gil_policy,
            market_arrays=self.market_arrays,
            opens_arr=self.opens_arr,
            volumes_arr=self.volumes_arr,
            _prepared_reactive_market_binding=self.reactive_market_binding,
            trading_days=trading_days,
            score_requirements=score_requirements,
            _start_bar=window.start,
            _end_bar=window.end,
        )
        object.__setattr__(self, "scores", self.scores + 1)
        return replace(
            score,
            metadata={
                **dict(score.metadata),
                "prepared_native_event_strategy": self.metadata,
            },
        )

    def prepare_reactive_candidate_batch_score(
        self,
        strategy,
        *,
        candidate_count: int,
        trading_days: int = 365,
        _retain_metric_paths: bool = False,
    ):
        """Return the R3B scalar runner over this immutable prepared market.

        This is intentionally a low-level prepared surface.  The public WFO
        adapter supplies same-window candidate bindings and owns selection;
        this method only verifies one numeric batch callback contract and
        constructs the shared Rust account batch with no market re-packing.
        """

        if strategy is None:
            raise ValueError("prepared reactive candidate batch requires strategy=...")
        config = self._execution_config()
        if config.native_order_ambiguity_capture_limit is not None:
            raise NotImplementedError("native order ambiguity capture does not support numeric candidate batches")
        if int(candidate_count) <= 0:
            raise ValueError("prepared reactive candidate batch requires candidate_count > 0")
        adapter = PreparedStrategyAdapter.prepare(strategy)
        if adapter.requirements.context_mode != "numeric":
            raise NotImplementedError("reactive candidate batches require numeric StrategyContextRequirements")
        symbols = list(self.symbols)
        constraints = build_quantity_constraints(
            symbols,
            instruments=config.instruments,
            qty_step=config.qty_step,
            lot_size=config.lot_size,
            slot_size=config.slot_size,
            min_qty=config.min_qty,
            min_notional=config.min_notional,
        )
        contract_sizes = self.backend._per_symbol_array(config.contract_size, symbols, default=1.0)
        leverages = self.backend._per_symbol_array(
            config.account.leverage,
            symbols,
            default=config.account.leverage,
        )
        fee_rates = self.backend._per_symbol_array(config.v2_fee_rate, symbols, default=0.0)
        runner = self.backend.prepare_reactive_candidate_batch_coruntime(
            candidate_count=int(candidate_count),
            idx=self.idx,
            symbol_list=symbols,
            market_arrays=self.market_arrays,
            opens_arr=self.opens_arr,
            volumes_arr=self.volumes_arr,
            constraints=constraints,
            contract_sizes=contract_sizes,
            leverages=leverages,
            fee_rates=fee_rates,
            clock=get_event_clock_contract(config.execution_contract),
            requirements=adapter.requirements,
            score_trading_days=int(trading_days),
            retain_metric_paths=bool(_retain_metric_paths),
            _prepared_reactive_market_binding=self.reactive_market_binding,
        )
        return runner, adapter.requirements

    def prepare_reactive_scalar_score(
        self,
        strategy,
        *,
        trading_days: int = 365,
    ):
        """Build one reusable scalar R1/R2/R3 session for a prepared tape.

        This is a narrow prepared-runtime primitive for reactive WFO workers.
        It owns no Python result or audit ledger: callers reset the returned
        Rust session before each fresh absolute window and consume only its
        scalar payload.  The ordinary :meth:`score` method remains the stable
        compatibility surface and deliberately retains its existing behavior.
        """

        if strategy is None:
            raise ValueError("prepared reactive scalar score requires strategy=...")
        config = self._execution_config()
        if config.native_order_ambiguity_capture_limit is not None:
            raise NotImplementedError("native order ambiguity capture does not support numeric scalar sessions")
        adapter = PreparedStrategyAdapter.prepare(strategy)
        if adapter.requirements.context_mode != "numeric":
            raise NotImplementedError("prepared reactive scalar sessions require numeric StrategyContextRequirements")
        symbols = list(self.symbols)
        constraints = build_quantity_constraints(
            symbols,
            instruments=config.instruments,
            qty_step=config.qty_step,
            lot_size=config.lot_size,
            slot_size=config.slot_size,
            min_qty=config.min_qty,
            min_notional=config.min_notional,
        )
        contract_sizes = self.backend._per_symbol_array(config.contract_size, symbols, default=1.0)
        leverages = self.backend._per_symbol_array(
            config.account.leverage,
            symbols,
            default=config.account.leverage,
        )
        fee_rates = self.backend._per_symbol_array(config.v2_fee_rate, symbols, default=0.0)
        runner, _ = self.backend._prepare_reactive_numeric_coruntime(
            idx=self.idx,
            symbol_list=symbols,
            market_arrays=self.market_arrays,
            opens_arr=self.opens_arr,
            volumes_arr=self.volumes_arr,
            constraints=constraints,
            contract_sizes=contract_sizes,
            leverages=leverages,
            fee_rates=fee_rates,
            clock=get_event_clock_contract(config.execution_contract),
            requirements=adapter.requirements,
            retain_fills=False,
            retain_events=False,
            runtime=config.reactive_runtime,
            scalar_score=True,
            score_trading_days=int(trading_days),
            _prepared_market_cache_key=self.backend._trusted_reactive_market_cache_key(
                self.reactive_market_binding,
                idx=self.idx,
                symbol_list=symbols,
                market_arrays=self.market_arrays,
                opens_arr=self.opens_arr,
                volumes_arr=self.volumes_arr,
            ),
        )
        return runner, adapter.requirements

    @property
    def metadata(self) -> Dict[str, object]:
        return {
            **self.profile_metadata,
            "runs": int(self.runs),
            "scores": int(self.scores),
            "market_signature": self.market_arrays.signature,
        }


class QuantBTEndpoint:
    """
    Stable notebook/service facade for all QuantBT backtest modes.

    Create the endpoint with a factory constructor such as
    `QuantBTEndpoint.pct_equity(...)`, then pass market data and signals to
    `backtest()`. The instance stores the latest `result` and exposes report and
    visualization helpers.
    """

    def __init__(self, config: Optional[EndpointConfig] = None, **kwargs):
        """
        Build an endpoint from an `EndpointConfig` or keyword arguments.

        Examples
        --------
        >>> endpoint = QuantBTEndpoint(mode="single_signal", sizing="signal_notional")
        >>> result = endpoint.backtest(data=df, signal_col="position")
        """
        self.config = config or _config_from_kwargs(**kwargs)
        if _uses_legacy_backtest_costs(
            self.config.mode,
            self.config.sizing,
            self.config.backend,
            self.config.walkforward_target_mode,
        ):
            execution = _resolve_legacy_backtest_execution(self.config)
            if execution is not self.config.execution:
                self.config = replace(self.config, execution=execution)
        reject_retired_event_contract(self.config.execution_contract)
        reject_retired_event_contract(self.config.event_engine_version)
        _validate_native_order_ambiguity_config(self.config)
        self.result: Optional[Union[BacktestResult, BacktestResultV2]] = None
        self.engine = None

    @classmethod
    def prepare_market(
        cls,
        data,
        *,
        symbols: Optional[Sequence[str]] = None,
        calendar_policy: CalendarPolicyV2 | str = "exact",
        missing_policy: MissingObservationPolicyV1 | str = "no_observation",
        primary_symbol: Optional[str] = None,
        cutoff_timestamp=None,
        cache: Optional[PreparedMarketCacheV2] = None,
    ) -> PreparedMarketHandleV2:
        """Prepare an immutable V2 canonical market clock.

        This opt-in certified surface never aligns equal-length source frames
        by row count.  ``exact`` is the default; ``intersection``, ``union``
        and ``primary_clock`` preserve explicit per-symbol observation maps.
        Existing endpoint methods retain their compatibility paths until they
        are explicitly passed a prepared V2 handle.
        """
        return prepare_market_handle_v2(
            data,
            symbols=symbols,
            calendar_policy=calendar_policy,
            missing_policy=missing_policy,
            primary_symbol=primary_symbol,
            cutoff_timestamp=cutoff_timestamp,
            cache=cache,
        )

    @classmethod
    def prepare_instruments(
        cls,
        *,
        specs: Optional[Union[Dict[str, InstrumentSpec], Sequence[InstrumentSpec]]] = None,
        symbols: Optional[Sequence[str]] = None,
        contract_size: Optional[Union[float, Dict[str, float]]] = None,
        leverage: Union[float, Dict[str, float]] = 1.0,
        fee_rate: Union[float, Dict[str, float]] = 0.0,
        qty_step: Optional[Union[float, Dict[str, float]]] = None,
        min_qty: Optional[Union[float, Dict[str, float]]] = None,
        min_notional: Optional[Union[float, Dict[str, float]]] = None,
        catalog=None,
        effective_at=None,
        known_at=None,
        allow_counterfactual: bool = False,
    ) -> InstrumentRegistryV2:
        """Prepare one canonical V2 venue-rule registry for normalized symbols."""
        return prepare_instrument_registry_v2(
            specs=specs,
            symbols=symbols,
            contract_size=contract_size,
            leverage=leverage,
            fee_rate=fee_rate,
            qty_step=qty_step,
            min_qty=min_qty,
            min_notional=min_notional,
            catalog=catalog,
            effective_at=effective_at,
            known_at=known_at,
            allow_counterfactual=allow_counterfactual,
        )

    @classmethod
    def prepare_execution_plan(
        cls,
        *,
        market: PreparedMarketHandleV2,
        instruments: InstrumentRegistryV2,
        account_contract: str = "linear_gross_cross_v1",
        timing_contract: str = EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE,
        execution_model: Optional[Dict[str, object]] = None,
        metric_contract: str = "standard_daily_v2",
        catalog=None,
        boundary_handshake=None,
        native_module=None,
    ) -> PreparedExecutionPlanV2:
        """Bind matching V2 market/instrument handles before execution."""
        return prepare_execution_plan_v2(
            market=market,
            instruments=instruments,
            account_contract=account_contract,
            timing_contract=timing_contract,
            execution_model=execution_model,
            metric_contract=metric_contract,
            catalog=catalog,
            boundary_handshake=boundary_handshake,
            native_module=native_module,
        )

    def prepare_service_context(
        self,
        *,
        data=None,
        closes=None,
        highs=None,
        lows=None,
        datetime_index=None,
        symbols=None,
    ) -> "QuantBTPreparedContext":
        """
        Normalize market data once for repeated service/WFO-style replays.

        This is an opt-in performance helper. It does not change normal
        `backtest(...)` behavior and only supports routes whose prepared-array
        parity is locked by tests: single-symbol `signal_notional` with
        `native_vectorized`, and `portfolio` with `native_portfolio`.
        """
        return QuantBTPreparedContext.from_endpoint(
            self,
            data=data,
            closes=closes,
            highs=highs,
            lows=lows,
            datetime_index=datetime_index,
            symbols=symbols,
        )

    def prepare_intrabar(
        self,
        *,
        data,
        datetime_index=None,
        symbols: Optional[Sequence[str]] = None,
        session_tape: Optional[IntrabarSessionTape] = None,
        funding_event_timestamps=None,
        funding_event_rates=None,
    ) -> PreparedIntrabarRunner:
        """
        Prepare strict intrabar market tape once and reuse it for many intents.

        This is an opt-in service/WFO helper. Normal `.backtest(...)` remains
        backward-compatible, while optimizer loops can avoid rebuilding OHLCV,
        funding, validation certificate, data signature, and quantity profiles
        on every trial.
        """
        symbol_list = list(symbols or self.config.symbols or ["DEFAULT"])
        if len(symbol_list) != 1:
            raise ValueError("prepare_intrabar currently supports exactly one symbol")
        tape = prepare_market_tape(
            data=data,
            datetime_index=datetime_index,
            symbols=symbol_list,
            funding_rate=self.config.funding_rate,
            funding_event_timestamps=funding_event_timestamps,
            funding_event_rates=funding_event_rates,
            use_funding=self.config.use_funding,
            validation_mode="strict",
            missing_funding_policy=str(self.config.metadata.get("missing_funding_policy", "raise")),
            source_timezone=self.config.metadata.get("source_timezone"),
            bar_timestamp_semantics=str(self.config.metadata.get("bar_timestamp_semantics", "close")),
        )
        contract = _execution_contract_from_config(self.config)
        session_policy = _session_policy_from_config(self.config)
        if session_policy is not None and session_tape is None:
            raise ValueError("session_tape is required when session_policy is configured")
        if session_tape is not None and len(session_tape.session_id) != tape.n_bars:
            raise ValueError("session_tape length must match prepared market tape length")
        symbol = symbol_list[0]
        from .preparation.intrabar_profile import bind_intrabar_profile_v2
        bound = bind_intrabar_profile_v2(config=self.config, market_signature=tape.signature,
            bar_timestamp_semantics=tape.bar_timestamp_semantics, symbol=symbol, contract=contract,
            execution_kwargs=self._intrabar_execution_kwargs(symbol),
            contract_size=_scalar_for_symbol(self.config.contract_size, symbol),
            session_policy=session_policy, session_tape=session_tape)
        profile = bound.to_metadata()
        rust_prepared_market = None
        if str(self.config.mode).lower().strip() == "intrabar_bracket_rust":
            from .preparation.native_execution import NativeExecutionPreparationCache

            cache = getattr(self, "_rust_intrabar_preparation", None)
            if cache is None:
                cache = NativeExecutionPreparationCache()
                self._rust_intrabar_preparation = cache
            rust_prepared_market = prepare_rust_intrabar_market(
                tape=tape,
                native_preparation_cache=cache,
            )
        return PreparedIntrabarRunner(
            endpoint=self,
            tape=tape,
            symbol=symbol,
            contract=contract,
            profile_metadata=profile,
            session_policy=session_policy,
            session_tape=session_tape,
            rust_prepared_market=rust_prepared_market,
            _bound_profile=bound,
        )

    def prepare_native_event_strategy(
        self,
        *,
        data=None,
        closes=None,
        highs=None,
        lows=None,
        datetime_index=None,
        symbols: Optional[Sequence[str]] = None,
        _validated_canonical_frame: bool = False,
    ) -> PreparedNativeEventStrategyRunner:
        """
        Prepare native-event reactive market state once for repeated scoring.

        Normal `native_event_strategy(...).simulate(...)` remains unchanged.
        This helper is for WFO/Optuna/service loops where the same market tape
        is replayed many times with different strategy parameters.
        """
        config = self.config
        _validate_native_order_ambiguity_config(config)
        if str(config.backend).lower().strip() not in {"native_event", "auto"}:
            raise ValueError("prepare_native_event_strategy requires backend='native_event' or auto")
        from .core.event_chronology_contract import ChronologicalOHLCV1, chronological_market_frames

        symbol_list = list(symbols or config.symbols or (closes.keys() if closes is not None else []))
        if not symbol_list and data is not None and not isinstance(data, dict):
            symbol_list = ["asset"]
        funding_frames = None
        if isinstance(config.execution_contract, ChronologicalOHLCV1):
            if any(value is not None for value in (closes, highs, lows)):
                raise ValueError("chronology requires one observed OHLC source in data")
            market_frames = chronological_market_frames(data, symbols=symbol_list or None, datetime_index=datetime_index)
            funding_frames = market_frames
            symbol_list = list(market_frames)
            idx = market_frames[symbol_list[0]].index
            close_map = {symbol: frame["close"] for symbol, frame in market_frames.items()}
            high_map = {symbol: frame["high"] for symbol, frame in market_frames.items()}
            low_map = {symbol: frame["low"] for symbol, frame in market_frames.items()}
            opens_arr, volumes_arr = _prepared_native_event_open_volume_arrays(market_frames, idx, symbol_list, close_map)
        elif not symbol_list:
            raise ValueError("prepare_native_event_strategy requires symbols")
        elif data is not None and not isinstance(data, dict):
            if len(symbol_list) != 1:
                raise ValueError("single DataFrame native-event preparation requires exactly one symbol")
            if _validated_canonical_frame:
                if datetime_index is not None or not _is_native_event_canonical_frame(data):
                    raise ValueError(
                        "internal canonical native-event preparation requires one UTC, unique, sorted OHLCV DataFrame"
                    )
                # The caller owns an isolated frame and has already proven the
                # no-reindex/no-rename contract.  Avoid a second pandas deep
                # copy before immediately packing immutable native arrays.
                require_executable_candles(data, source="canonical native-event market")
                frame = data
            else:
                frame = _standardize_frame(data, datetime_index=datetime_index)
            symbol = symbol_list[0]
            idx = frame.index
            close_map = {symbol: frame["close"]}
            high_map = {symbol: frame.get("high", frame["close"])}
            low_map = {symbol: frame.get("low", frame["close"])}
            opens_arr = np.ascontiguousarray(frame[["open"]].to_numpy(dtype=np.float64))
            volumes_arr = np.ascontiguousarray(frame[["volume"]].to_numpy(dtype=np.float64))
        else:
            close_map, high_map, low_map, idx, symbol_list = _normalize_symbol_data(
                data=data,
                closes=closes,
                highs=highs,
                lows=lows,
                datetime_index=datetime_index,
                symbols=symbol_list,
            )
            opens_arr, volumes_arr = _prepared_native_event_open_volume_arrays(data, idx, symbol_list, close_map)
        backend = NativeEventBackend(
            NativeEventConfig(
                account=config.account,
                execution=config.execution,
                fee_rate=config.v2_fee_rate,
                use_funding=bool(config.use_funding),
                report_level=config.report_level,
                audit_sink=config.audit_sink,
                audit_sink_path=config.audit_sink_path,
                reactive_kernel_mode=config.reactive_kernel_mode,
                reactive_runtime=config.reactive_runtime,
                reactive_gil_policy=config.reactive_gil_policy,
                audit_mode=config.audit_mode,
                oracle_sample_rate=config.oracle_sample_rate,
                oracle_sample_seed=config.oracle_sample_seed,
                runtime_budget=config.runtime_budget,
                shadow_evidence_dir=config.shadow_evidence_dir,
                native_backend=config.native_backend,
                backend_policy=config.backend_policy,
                native_static_abi=config.native_static_abi,
                native_order_ambiguity_capture_limit=config.native_order_ambiguity_capture_limit,
                execution_contract=(
                    config.execution_contract
                    if config.execution_contract is not None
                    else "event_lifecycle_v2_next_bar_close"
                ),
            )
        )
        market = backend.prepare_market_arrays(
            datetime_index=idx,
            closes=close_map,
            highs=high_map,
            lows=low_map,
            funding_rate=config.funding_rate,
            symbols=symbol_list,
            _funding_frames=funding_frames,
        )
        # Keep the immutable prepared market as the single source of truth for
        # repeated reactive WFO runs.  The private binding below is accepted
        # only by this exact backend/tape identity; ordinary endpoints retain
        # their historical content-validation path.
        idx = market.idx
        opens_arr = np.ascontiguousarray(opens_arr, dtype=np.float64)
        volumes_arr = np.ascontiguousarray(volumes_arr, dtype=np.float64)
        opens_arr.setflags(write=False)
        volumes_arr.setflags(write=False)
        reactive_market_binding = backend.prepare_reactive_market_binding(
            idx=idx,
            symbols=symbol_list,
            market_arrays=market,
            opens_arr=opens_arr,
            volumes_arr=volumes_arr,
        )
        profile = {
            "mode": config.mode,
            "backend": "native_event",
            "event_engine_version": "v2",
            "reactive_execution_mode": config.reactive_execution_mode,
            "reactive_kernel_mode": config.reactive_kernel_mode,
            "reactive_runtime": config.reactive_runtime,
            "reactive_gil_policy": config.reactive_gil_policy,
            "account": asdict(config.account),
            "execution": asdict(config.execution),
            "fee_rate": config.v2_fee_rate,
            "report_level": config.report_level,
            "symbols": tuple(symbol_list),
            "bars": int(len(idx)),
            "data_signature": market.signature,
        }
        if config.native_order_ambiguity_capture_limit is not None:
            profile["native_order_ambiguity_capture_limit"] = config.native_order_ambiguity_capture_limit
        return PreparedNativeEventStrategyRunner(
            endpoint=self,
            idx=idx,
            symbols=list(symbol_list),
            close_map=close_map,
            high_map=high_map,
            low_map=low_map,
            opens_arr=opens_arr,
            volumes_arr=volumes_arr,
            market_arrays=market,
            backend=backend,
            reactive_market_binding=reactive_market_binding,
            profile_metadata=profile,
        )

    def prepare_reactive_walk_forward(
        self,
        *,
        data: pd.DataFrame,
        strategy_factory: object,
        walkforward_config: WalkForwardConfig,
        runtime_config=None,
        symbols: Optional[Sequence[str]] = None,
    ):
        """Prepare the explicit W3 reactive walk-forward route.

        Unlike :meth:`walk_forward`, this route scores native command/account
        lifecycles rather than converting a dynamic strategy into a signal
        series.  It is currently certified for a reset-flat account per fold;
        the returned result intentionally exposes segmented OOS accounts and
        never fabricates one compounded carry-equity curve.
        """

        from .backends.reactive_wfo import ReactivePreparedWfoRuntimeV1

        return ReactivePreparedWfoRuntimeV1(
            endpoint=self,
            data=data,
            strategy_factory=strategy_factory,
            walkforward_config=walkforward_config,
            runtime_config=runtime_config,
            symbols=symbols,
        )

    @classmethod
    def pct_equity(cls, **kwargs) -> "QuantBTEndpoint":
        """
        Create a legacy `%_equity` endpoint.

        Use this for strategies whose signal is a direction/weight and whose
        order notional should be recomputed from live equity on signal changes.
        `alloc_per_trade` is interpreted as an equity fraction when <= 1.0
        (`0.5` means 50% of current equity), or as a percent when > 1.0.
        Costs accept round-trip ``fee`` or one-way ``fee_rate``, and legacy
        fractional ``slippage`` or ``slippage_bps``. Legacy defaults apply
        when costs are omitted.

        Data requirement for `backtest()`:
        a single OHLCV DataFrame with a DatetimeIndex and `close`; `high` and
        `low` are strongly recommended for liquidation checks.
        """
        return cls(_config_from_kwargs(mode="pct_equity", sizing="%_equity", backend="legacy", **kwargs))

    @classmethod
    def signal_notional(cls, backend: str = "native_vectorized", **kwargs) -> "QuantBTEndpoint":
        """
        Create a signal-notional endpoint.

        Signal changes anchor target units at the current price. Between signal
        changes, units are frozen, avoiding price-drift micro-rebalancing. This
        is the recommended default for systematic single-symbol alpha research.

        `backend` can be `native_vectorized` for speed or `native_event` when
        you want generated market rebalance orders and fill records.
        """
        return cls(_config_from_kwargs(mode="signal_notional", sizing="signal_notional", backend=backend, **kwargs))

    @classmethod
    def intrabar_bracket_reference(
        cls,
        *,
        level_mode: Union[str, IntrabarLevelMode] = IntrabarLevelMode.PERCENT_DISTANCE,
        intrabar_sizing_mode: Union[str, IntrabarSizingMode] = IntrabarSizingMode.UNITS,
        close_on_last_bar: bool = True,
        execution_contract: Optional[ExecutionContract] = None,
        session_policy: Optional[SessionExecutionPolicy] = None,
        **kwargs,
    ) -> "QuantBTEndpoint":
        """
        Create the Phase 31B readable intrabar reference endpoint.

        This endpoint is the causal Python oracle for `intrabar_bracket_v1`.
        Strategy output can stay compact: pass a signed `signal`/`signal_col`
        where positive means long entry size, negative means short entry size,
        and zero means no new entry. Optional stop, take-profit, trailing, and
        technical-exit arrays are supplied through `intent_cols` at run time.

        It is intentionally not the future Numba production kernel. Use it to
        verify SL/TP/trailing/reversal semantics and audit fill timing before
        promoting an alpha to the fast intrabar backend.
        """
        metadata = dict(kwargs.pop("metadata", {}))
        mode_value = level_mode.value if hasattr(level_mode, "value") else str(level_mode)
        metadata.setdefault("intrabar_level_mode", mode_value)
        metadata.setdefault("intrabar_sizing_mode", IntrabarSizingMode(intrabar_sizing_mode).value)
        contract = execution_contract or ExecutionContract.intrabar_bracket(close_on_last_bar=close_on_last_bar)
        _require_matching_metadata(metadata, "execution_contract_id", contract.engine_id)
        _require_matching_metadata(metadata, "execution_contract", contract.to_metadata())
        if session_policy is not None:
            metadata["session_policy"] = session_policy.to_metadata()
        return cls(
            _config_from_kwargs(
                mode="intrabar_bracket_reference",
                backend="intrabar_reference",
                sizing="intrabar_intent",
                metadata=metadata,
                **kwargs,
            )
        )

    @classmethod
    def intrabar_bracket(
        cls,
        *,
        level_mode: Union[str, IntrabarLevelMode] = IntrabarLevelMode.PERCENT_DISTANCE,
        intrabar_sizing_mode: Union[str, IntrabarSizingMode] = IntrabarSizingMode.UNITS,
        close_on_last_bar: bool = True,
        execution_contract: Optional[ExecutionContract] = None,
        session_policy: Optional[SessionExecutionPolicy] = None,
        report_level: str = "standard",
        **kwargs,
    ) -> "QuantBTEndpoint":
        """
        Create the Phase 31C fast Numba intrabar bracket endpoint.

        Use the same compact input contract as
        `intrabar_bracket_reference(...)`. `report_level="minimal"` is meant
        for optimizers, `standard` returns diagnostics, and `audit` runs a
        deterministic second pass to materialize exact sparse fills.
        """
        metadata = dict(kwargs.pop("metadata", {}))
        mode_value = level_mode.value if hasattr(level_mode, "value") else str(level_mode)
        metadata.setdefault("intrabar_level_mode", mode_value)
        metadata.setdefault("intrabar_sizing_mode", IntrabarSizingMode(intrabar_sizing_mode).value)
        contract = execution_contract or ExecutionContract.intrabar_bracket(close_on_last_bar=close_on_last_bar)
        _require_matching_metadata(metadata, "execution_contract_id", contract.engine_id)
        _require_matching_metadata(metadata, "execution_contract", contract.to_metadata())
        if session_policy is not None:
            metadata["session_policy"] = session_policy.to_metadata()
        return cls(
            _config_from_kwargs(
                mode="intrabar_bracket",
                backend="native_intrabar",
                sizing="intrabar_intent",
                report_level=report_level,
                metadata=metadata,
                **kwargs,
            )
        )

    @classmethod
    def intrabar_bracket_rust(
        cls,
        *,
        level_mode: Union[str, IntrabarLevelMode] = IntrabarLevelMode.PERCENT_DISTANCE,
        intrabar_sizing_mode: Union[str, IntrabarSizingMode] = IntrabarSizingMode.UNITS,
        close_on_last_bar: bool = True,
        execution_contract: Optional[ExecutionContract] = None,
        session_policy: Optional[SessionExecutionPolicy] = None,
        report_level: str = "standard",
        audit_detail_limit: Optional[int] = None,
        **kwargs,
    ) -> "QuantBTEndpoint":
        """Create the explicit Rust route for bounded intrabar brackets.

        This is a one-full-tape Rust execution route for the frozen
        ``intrabar_bracket_v1`` contract. It supports one strict OHLC symbol,
        bracket/trailing/session behavior, fees, funding, margin, liquidation,
        and bounded audit SoA. It does not silently replace
        :meth:`intrabar_bracket`, whose Numba path remains the version-pinned
        reproducibility comparator and rollback route.
        """
        normalized_report_level = str(report_level).lower().strip()
        if normalized_report_level in {"score", "optimizer", "scoring"}:
            raise ValueError(
                "intrabar_bracket_rust() returns BacktestResultV2 and supports report_level "
                "minimal, standard, or audit; score is reserved for NativeIntrabarRequestCore"
            )
        metadata = dict(kwargs.pop("metadata", {}))
        mode_value = level_mode.value if hasattr(level_mode, "value") else str(level_mode)
        metadata.setdefault("intrabar_level_mode", mode_value)
        metadata.setdefault("intrabar_sizing_mode", IntrabarSizingMode(intrabar_sizing_mode).value)
        metadata.setdefault("rust_intrabar_explicit", True)
        if audit_detail_limit is not None:
            if int(audit_detail_limit) <= 0:
                raise ValueError("audit_detail_limit must be > 0 when supplied")
            metadata["intrabar_audit_detail_limit"] = int(audit_detail_limit)
        contract = execution_contract or ExecutionContract.intrabar_bracket(close_on_last_bar=close_on_last_bar)
        _require_matching_metadata(metadata, "execution_contract_id", contract.engine_id)
        _require_matching_metadata(metadata, "execution_contract", contract.to_metadata())
        if session_policy is not None:
            metadata["session_policy"] = session_policy.to_metadata()
        return cls(
            _config_from_kwargs(
                mode="intrabar_bracket_rust",
                backend="rust_intrabar",
                sizing="intrabar_intent",
                report_level=normalized_report_level,
                metadata=metadata,
                **kwargs,
            )
        )

    @classmethod
    def intrabar_bracket_chronological(
        cls, *, path: str, backend: str = "rust", close_on_last_bar: bool = False,
        report_level: str = "audit", **kwargs,
    ) -> "QuantBTEndpoint":
        """Use the corrected declared-path bracket on an existing owner.

        ``path`` must be OHLC or OLHC: this is a modeled path, not observed
        tick order. The contract includes post-entry-fee admission and ordered
        maintenance/protection. No terminal flatten occurs unless requested.
        ``backend`` selects rust, numba or reference explicitly. Multi-TP and
        automatic net-outcome reporting retain each owner's capability limits.
        """
        from .planning.ohlcv_entrypoints import bracket_options

        factories = {"rust": cls.intrabar_bracket_rust, "numba": cls.intrabar_bracket,
                     "reference": cls.intrabar_bracket_reference}
        if backend not in factories:
            raise ValueError("chronological bracket backend must be rust, numba or reference")
        return factories[backend](report_level=report_level,
            **bracket_options(path, close_on_last_bar, kwargs))

    @classmethod
    def fill_replay(
        cls,
        *,
        report_level: str = "audit",
        accounting_backend: str = "numba_v1",
        funding_phase: str = "after_fills_at_close",
        liquidation_fee_rate: float = 0.0,
        invariant_checks: Optional[bool] = None,
        **kwargs,
    ) -> "QuantBTEndpoint":
        """
        Create a fast accounting replay endpoint for explicit fills.

        Use `backtest(data=df, fill_replay=FillReplayTape_or_DataFrame)`. This
        certifies accounting from supplied fills but does not certify how those
        fills were generated. `accounting_backend="numba_v1"` preserves the
        historical single-symbol comparator. `"rust_v2"` selects the typed
        linear gross-cross authority with explicit funding replay support.
        For ``bar_timestamp_semantics="open"``, pass the explicit close clock
        in ``backtest(datetime_index=...)``. Row order and the declared
        ``funding_phase`` are preserved at the explicit close boundaries.
        ``"native_currency_v1"`` accepts only ``financial_request=`` with the
        typed native-currency/carry contract, not a candle replay or matcher.
        """
        backend = str(accounting_backend).lower().strip()
        if backend == "native_currency_v1":
            if kwargs or funding_phase != "after_fills_at_close" or liquidation_fee_rate != 0.0 or invariant_checks is not None:
                raise ValueError("native_currency_v1 account/fees/clocks belong to financial_request; bar/account factory overrides are unsupported")
            if report_level not in {"score", "compact", "audit"}:
                raise ValueError("native_currency_v1 supports score, compact or audit")
            return cls(_config_from_kwargs(mode="fill_replay", backend="native_event", sizing="explicit_fills",
                report_level=report_level, metadata={"fill_replay_accounting_backend":backend,"financial_contract":"native_currency_v1"}))
        if backend not in {"numba_v1", "rust_v2"}:
            raise ValueError("accounting_backend must be numba_v1, rust_v2 or native_currency_v1")
        phase = str(funding_phase).lower().strip()
        if phase not in {"before_fills_at_close", "after_fills_at_close"}:
            raise ValueError("funding_phase must be before_fills_at_close or after_fills_at_close")
        if float(liquidation_fee_rate) < 0.0:
            raise ValueError("liquidation_fee_rate must be >= 0")
        metadata = dict(kwargs.pop("metadata", {}))
        contract = ExecutionContract.fill_replay_v2() if backend == "rust_v2" else ExecutionContract.fill_replay()
        _require_matching_metadata(metadata, "execution_contract_id", contract.engine_id)
        if "execution_contract" in metadata:
            try:
                supplied_contract = ExecutionContract.from_metadata(metadata["execution_contract"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("metadata.execution_contract is not a valid ExecutionContract record") from exc
            if supplied_contract != contract:
                raise ValueError(
                    f"metadata.execution_contract conflicts with fill replay {backend!r}; "
                    f"expected {contract.engine_id!r}"
                )
        metadata["execution_contract"] = contract.to_metadata()
        _require_matching_metadata(metadata, "fill_replay_accounting_backend", backend)
        _require_matching_metadata(metadata, "fill_replay_funding_phase", phase)
        _require_matching_metadata(metadata, "fill_replay_liquidation_fee_rate", float(liquidation_fee_rate))
        if invariant_checks is not None:
            _require_matching_metadata(metadata, "fill_replay_invariant_checks", bool(invariant_checks))
        return cls(
            _config_from_kwargs(
                mode="fill_replay",
                backend="native_intrabar",
                sizing="explicit_fills",
                report_level=report_level,
                metadata=metadata,
                **kwargs,
            )
        )

    @classmethod
    def dca_ladder(cls, **kwargs) -> "QuantBTEndpoint":
        """
        Create a structural DCA/grid ladder endpoint.

        `signal` is a structural level series, not a target weight:
        0 is flat, +1 is base long, +2 allows the first safety order, and so on.
        Negative levels model short ladders. `high` and `low` are required
        because safety orders are simulated as limit fills at grid trigger
        prices.
        """
        return cls(_config_from_kwargs(mode="dca_ladder", sizing="dca_ladder", backend="legacy", **kwargs))

    @classmethod
    def orders(cls, backend: str = "native_event", **kwargs) -> "QuantBTEndpoint":
        """
        Create an explicit order simulation endpoint.

        Use `simulate(data=df, orders=[OrderIntent(...), ...])`. Orders are run
        through the selected event backend with market/limit fill lifecycle, TIF
        handling, fees, margin checks, and fills in `result.fills`.
        """
        return cls(_config_from_kwargs(mode="orders", backend=backend, **kwargs))

    @classmethod
    def event_driven(
        cls,
        *,
        input_mode: str = "strategy",
        profile: Union[str, NativeEventProfile] = NativeEventProfile.RESEARCH,
        backend: str = "auto",
        accounting_backend: Optional[str] = None,
        **kwargs,
    ) -> "QuantBTEndpoint":
        """Create the stable public native-event facade.

        Parameters
        ----------
        input_mode:
            ``"strategy"`` for a stateful strategy implementing the reactive
            callback protocol, or ``"orders"`` for an explicit
            ``OrderCommand``/``OrderIntent`` tape.
        profile:
            ``"research"`` keeps a compact public result, ``"optimize"``
            selects the scalar score retention contract, and ``"audit"``
            retains replay-certified accounting and event artifacts.
        backend:
            ``"auto"`` follows the release policy (currently Python),
            ``"python"`` selects the canonical backend, or ``"rust"``
            explicitly requests the capability-gated native wheel.

        The facade resolves profiles and delegates to
        :meth:`native_event_strategy` or :meth:`native_event_lifecycle`.
        It does not implement a second matcher or accounting engine. Advanced
        callers may continue using those constructors directly when they need
        custom ``reactive_execution_mode``, ``reactive_kernel_mode``,
        ``report_level``, or ``audit_sink`` combinations.

        Examples
        --------
        >>> endpoint = QuantBTEndpoint.event_driven(
        ...     profile="research", backend="auto", initial_capital=20_000,
        ... )
        >>> result = endpoint.simulate(data=data, strategy=strategy)

        >>> endpoint = QuantBTEndpoint.event_driven(
        ...     input_mode="orders", profile="audit", backend="python",
        ...     initial_capital=20_000,
        ... )
        >>> result = endpoint.simulate(data=data, order_commands=commands)
        """

        if accounting_backend is not None:
            if accounting_backend != "native_currency_v1" or str(backend).lower().strip() != "rust":
                raise ValueError("native-currency order opt-in requires accounting_backend='native_currency_v1' and backend='rust'")
            if kwargs:
                raise ValueError("native-currency order economics/clocks belong to financial_request; factory account/bar overrides are unsupported")
            selected_mode = str(input_mode).lower().strip()
            if selected_mode not in {"strategy", "orders"}:
                raise ValueError("input_mode must be 'strategy' or 'orders'")
            selected_profile = _normalize_native_event_profile(profile)
            level = {NativeEventProfile.RESEARCH: "compact", NativeEventProfile.OPTIMIZE: "score", NativeEventProfile.AUDIT: "audit"}[selected_profile]
            return cls(_config_from_kwargs(mode="orders" if selected_mode == "orders" else "native_event_strategy",
                backend="native_event", native_backend="rust", report_level=level,
                metadata={"financial_contract": "native_currency_v1", "event_accounting_backend": "native_currency_v1",
                    "financial_order_input_mode": selected_mode,
                    "event_driven_facade": {"input_mode": selected_mode, "profile": selected_profile.value, "backend": "rust"}}))

        resolved = _resolve_event_driven_kwargs(
            input_mode=input_mode,
            profile=profile,
            backend=backend,
            kwargs=kwargs,
        )
        if str(input_mode).lower().strip() == "strategy":
            return cls.native_event_strategy(**resolved)
        return cls.native_event_lifecycle(**resolved)

    @classmethod
    def event_driven_chronological(
        cls, *, chronology, input_mode: str = "strategy", profile="audit",
        backend: str = "python", **kwargs,
    ) -> "QuantBTEndpoint":
        """Select chronological open or close ingress on the existing facade.

        Supply ``ChronologicalOHLCV1(opening_ns=..., path="OHLC"|"OLHC")``;
        data timestamps name closes. This uses the existing static/callback
        account owner, with declared modeled quantity and last-price risk.
        ``CloseIngressOHLCV1`` selects V5 close ingress after funding/standing
        orders; new commands cannot consume earlier candle extrema. It currently
        uses explicit Python or descriptor-qualified Rust on the same owner.
        Python is the default; Rust is explicit and capability checked. No
        observed book liquidity or exchange-native execution is inferred.
        """
        from .planning.ohlcv_entrypoints import event_options

        return cls.event_driven(input_mode=input_mode, profile=profile, backend=backend,
                                **event_options(chronology, kwargs))

    @classmethod
    def native_event_lifecycle(cls, **kwargs) -> "QuantBTEndpoint":
        """
        Create an explicit native-event v2 lifecycle endpoint.

        Use `simulate(..., order_commands=[OrderCommand(...), ...])` for
        cancel/replace/amend/OCO/parent/stop/GTD lifecycle simulations. Passing
        legacy `orders=[OrderIntent(...)]` is also accepted and converted to
        immediate PLACE commands.
        """
        reject_retired_event_contract(kwargs.get("event_engine_version"))
        return cls(
            _config_from_kwargs(
                mode="orders",
                backend="native_event",
                event_engine_version="v2",
                **kwargs,
            )
        )

    @classmethod
    def native_event_strategy(cls, **kwargs) -> "QuantBTEndpoint":
        """
        Create a reactive native-event v2 strategy endpoint.

        Use `simulate(data=df, strategy=obj)` where `obj` optionally implements
        `initialize(context)`, `on_bar_close(context)`, and `finalize(context)`.
        Commands emitted by callbacks become effective from the next bar.
        """
        reject_retired_event_contract(kwargs.get("event_engine_version"))
        return cls(
            _config_from_kwargs(
                mode="native_event_strategy",
                backend="native_event",
                event_engine_version="v2",
                **kwargs,
            )
        )

    @classmethod
    def options(
        cls,
        backend: str = "native_option",
        *,
        option_config: Optional[NativeOptionConfig] = None,
        option_execution: Optional[OptionExecutionConfig] = None,
        option_margin: Optional[OptionMarginConfig] = None,
        fee_schedule: Optional[OptionFeeSchedule] = None,
        reporting_currency: str = "USD",
        initial_balances: Optional[Dict[str, float]] = None,
        conversion_rates: Optional[Dict[str, float]] = None,
        settle_expired: bool = False,
        settlement_policy: Optional[OptionSettlementPolicy | str] = None,
        allow_future_then_cash_research: bool = False,
        require_venue_exact_margin: bool = False,
        external_margin_validator: Optional[ExternalOptionMarginValidator] = None,
        liquidate_on_maintenance_breach: bool = True,
        max_spread_bps: Optional[float] = None,
        max_source_latency_ns: Optional[int] = None,
        **kwargs,
    ) -> "QuantBTEndpoint":
        """
        Create a native option simulation endpoint.

        Strategy/template code supplies canonical option-chain rows,
        `OptionInstrumentSpec` definitions, and `OptionPackageIntent` packages
        to `backtest(...)` or `simulate(...)`. The endpoint routes packages
        through snapshot-level option execution, applies fills to the
        multi-currency option ledger, calculates margin, and returns an
        `OptionBacktestResult` with fills/packages/cash/marks/Greeks/settlement
        artifacts.

        Required `backtest()` inputs:
        `chain`, `instruments`, and optional `packages`.
        """
        if "accounting_backend" in kwargs or "financial_family" in kwargs:
            from .backends.financial_family_factory import family_config_values
            overrides = {name: value for name, value in {
                "option_config": option_config, "option_execution": option_execution,
                "option_margin": option_margin, "fee_schedule": fee_schedule,
                "initial_balances": initial_balances, "conversion_rates": conversion_rates,
                "settlement_policy": settlement_policy, "external_margin_validator": external_margin_validator,
                "max_spread_bps": max_spread_bps, "max_source_latency_ns": max_source_latency_ns,
            }.items() if value is not None}
            overrides.update({name: value for name, value, default in (
                ("reporting_currency", reporting_currency, "USD"), ("settle_expired", settle_expired, False),
                ("allow_future_then_cash_research", allow_future_then_cash_research, False),
                ("require_venue_exact_margin", require_venue_exact_margin, False),
                ("liquidate_on_maintenance_breach", liquidate_on_maintenance_breach, True),
            ) if value != default})
            return cls(_config_from_kwargs(**family_config_values(kwargs.get("financial_family"),
                facade="options", backend=backend, default_backend="native_option", kwargs=kwargs,
                legacy_overrides=overrides)))
        if backend.lower().strip() != "native_option":
            raise ValueError("options endpoint currently supports backend='native_option' only")
        metadata = dict(kwargs.pop("metadata", {}))
        metadata.setdefault("mode_family", "options")
        from .options.endpoint_validation import validate_option_endpoint, validate_option_config_overrides
        if option_config is not None:
            validate_option_config_overrides(kwargs)
        endpoint_config = _config_from_kwargs(mode="options", backend=backend, metadata=metadata, **kwargs)
        validate_option_endpoint(endpoint_config)
        if option_config is None:
            option_config = NativeOptionConfig(
                account=endpoint_config.account,
                execution=endpoint_config.execution,
                option_execution=option_execution
                or OptionExecutionConfig(fee_rate=endpoint_config.v2_fee_rate, metadata={"source": "QuantBTEndpoint.options"}),
                margin=option_margin or OptionMarginConfig(),
                fee_schedule=fee_schedule,
                reporting_currency=reporting_currency,
                initial_balances=initial_balances,
                conversion_rates=dict(conversion_rates or {}),
                settle_expired=settle_expired,
                settlement_policy=settlement_policy,
                allow_future_then_cash_research=allow_future_then_cash_research,
                require_venue_exact_margin=require_venue_exact_margin,
                external_margin_validator=external_margin_validator,
                liquidate_on_maintenance_breach=liquidate_on_maintenance_breach,
                max_spread_bps=max_spread_bps,
                max_source_latency_ns=max_source_latency_ns,
                metadata=metadata,
            )
        endpoint_config = replace(endpoint_config, option_config=option_config)
        return cls(endpoint_config)

    @classmethod
    def nautilus_dca_grid(cls, spec: Optional[DcaGridSpec] = None, **kwargs) -> "QuantBTEndpoint":
        """
        Create a Nautilus DCA/grid structured-order validation endpoint.

        The endpoint compiles a `DcaGridSpec` into explicit orders:
        base market entry, safety limit orders, and optional reduce-only
        TP/SL exits. The resulting orders are replayed by Nautilus through the
        same package-order adapter as `orders(backend="nautilus")`.
        """
        if spec is None:
            spec = DcaGridSpec(**_pop_dataclass_kwargs(kwargs, DcaGridSpec))
        return cls(
            _config_from_kwargs(
                mode="nautilus_dca_grid",
                backend="nautilus",
                structured_order_spec=spec,
                symbols=[spec.symbol],
                **kwargs,
            )
        )

    @classmethod
    def nautilus_bracket_orders(cls, spec: Optional[BracketOrderSpec] = None, **kwargs) -> "QuantBTEndpoint":
        """
        Create a Nautilus bracket/OCO structured-order validation endpoint.

        The endpoint compiles a `BracketOrderSpec` into entry plus linked
        reduce-only take-profit and/or stop-loss exits. OCO group metadata is
        preserved and Nautilus cancels sibling exit orders on first exit fill.
        """
        if spec is None:
            spec = BracketOrderSpec(**_pop_dataclass_kwargs(kwargs, BracketOrderSpec))
        return cls(
            _config_from_kwargs(
                mode="nautilus_bracket_orders",
                backend="nautilus",
                structured_order_spec=spec,
                symbols=[spec.symbol],
                **kwargs,
            )
        )

    @classmethod
    def native_event_dca_grid(cls, spec: Optional[DcaGridSpec] = None, **kwargs) -> "QuantBTEndpoint":
        """
        Create a native-event v2 DCA/grid lifecycle endpoint.

        The structured package is compiled into `OrderCommand` records so base,
        safety orders, reduce-only exits, and OCO metadata are audited in
        `command_report` and `order_events`.
        """
        if spec is None:
            spec = DcaGridSpec(**_pop_dataclass_kwargs(kwargs, DcaGridSpec))
        return cls(
            _config_from_kwargs(
                mode="native_event_dca_grid",
                backend="native_event",
                event_engine_version="v2",
                structured_order_spec=spec,
                symbols=[spec.symbol],
                **kwargs,
            )
        )

    @classmethod
    def native_event_bracket_orders(cls, spec: Optional[BracketOrderSpec] = None, **kwargs) -> "QuantBTEndpoint":
        """
        Create a native-event bracket/OCO lifecycle endpoint.

        Select ChronologicalOHLCV1 or CloseIngressOHLCV1 for linked price
        protection using the declared candle path. Explicit V2 is available
        for historical unordered-bar reproduction.
        """
        if spec is None:
            spec = BracketOrderSpec(**_pop_dataclass_kwargs(kwargs, BracketOrderSpec))
        return cls(
            _config_from_kwargs(
                mode="native_event_bracket_orders",
                backend="native_event",
                event_engine_version="v2",
                structured_order_spec=spec,
                symbols=[spec.symbol],
                **kwargs,
            )
        )

    @classmethod
    def basket(cls, basket: Optional[BasketSpec] = None, backend: str = "native_event", **kwargs) -> "QuantBTEndpoint":
        """
        Create a basket/pair endpoint.

        Use for pair trades and frozen hedge-ratio baskets. Provide a
        `BasketSpec` either here or to `simulate(..., basket=...)`, then pass a
        scalar entry/exit signal and per-symbol price data.
        """
        return cls(_config_from_kwargs(mode="basket", backend=backend, basket=basket, **kwargs))

    @classmethod
    def arbitrage(cls, arb_type: str, spec, backend: str = "native_event", **kwargs) -> "QuantBTEndpoint":
        """
        Create an arbitrage endpoint.

        Supported today:

        - `LinearPackageArbSpec`: custom signed legs on one linear account,
          atomic market IOC simulation at observed closes.
        - `BasisArbitrageSpec` and `StatArbPairSpec`: native event, native
          vectorized, and Nautilus best-effort leg validation.
        - `CalendarSpreadSpec`, `FundingArbitrageSpec`, and
          `IndexBasketArbSpec`: native event and native vectorized linear
          package-style execution, with zero borrow/yield.

        Legacy package execution accepts linear legs only. A valid
        `SpotPerpCashCarrySpec` requires spot and is schema-only on that path:
        it raises `ARBITRAGE_NATIVE_CURRENCY_REQUIRED`. Native-currency spot
        execution requires a separate explicit `FamilyExecutionSpec` and
        `accounting_backend="native_currency_v1"`; legacy specs are not
        translated and never fall back to a linear spot proxy.

        `CrossExchangeArbSpec`, `TriangularArbSpec`, and `OptionsVolArbSpec`
        are schema-validated but intentionally not executable through the
        generic package route because they require specialized account,
        sequence, latency, or Greek-aware engines.
        """
        if "accounting_backend" in kwargs or "financial_family" in kwargs:
            from .backends.financial_family_factory import family_config_values
            if "financial_family" in kwargs:
                raise ValueError("arbitrage native-currency intent uses spec=FamilyExecutionSpec, not a second financial_family")
            return cls(_config_from_kwargs(**family_config_values(spec, facade="arbitrage",
                arb_type=arb_type, backend=backend, default_backend="native_event", kwargs=kwargs)))
        metadata = dict(kwargs.pop("metadata", {}))
        if isinstance(spec, LinearPackageArbSpec) and arb_type != spec.arb_type.value:
            raise ValueError("LinearPackageArbSpec requires arb_type='linear_package_v1'")
        metadata["arb_type"] = arb_type
        kwargs.setdefault("contract_size", None)
        return cls(
            _config_from_kwargs(
                mode="arbitrage",
                backend=backend,
                arbitrage_spec=spec,
                metadata=metadata,
                **kwargs,
            )
        )

    @staticmethod
    def arbitrage_support_matrix() -> Dict[str, Dict[str, str]]:
        """
        Return the public arbitrage endpoint support matrix.

        Services can call this helper to decide which spec/backend pair is safe
        before constructing a run. A status of `supported` means the endpoint
        can execute the spec within its declared account profile and limits.
        A status of `schema_only` means the legacy dataclass is not executable
        through generic packages; `requires` may name a different explicit
        contract. Specialized and opt-in source-candidate rows do not imply
        generic execution, installed qualification or venue calibration.
        """
        return {
            "BasisArbitrageSpec": {
                "status": "supported",
                "backends": "native_event,native_vectorized,nautilus",
                "route": "run_basis_arbitrage",
                "sizing": "target_notional_to_base_qty or target_base_qty; linear contracts only",
                "account_profile": "legacy_linear_gross_cross",
                "limits": "linear legs; zero borrow/yield; Nautilus close-bar requires best_effort and unit multipliers",
            },
            "FamilyExecutionSpec": {
                "status": "opt_in_local_source_candidate",
                "backends": "rust; accounting_backend=native_currency_v1",
                "route": "existing_native_financial_orders",
                "sizing": "explicit native lots/currency counts; no legacy spec translation",
                "limits": (
                    "exact native capability per modeled profile; financed sequential spot pair and triangle "
                    "require explicit borrow/repay; fixed-lot atomic triangle requires prefunding; "
                    "late funding requires historical entitlement v1"
                ),
            },
            "StatArbPairSpec": {
                "status": "supported",
                "backends": "native_event,native_vectorized,nautilus",
                "route": "run_stat_arb_pair_arbitrage",
                "sizing": "target_gross_notional; optional dynamic hedge_ratios",
                "account_profile": "legacy_linear_gross_cross",
                "limits": "linear legs; zero borrow/yield; Nautilus close-bar requires best_effort and unit multipliers",
            },
            "CalendarSpreadSpec": {
                "status": "supported",
                "backends": "native_event,native_vectorized",
                "route": "run_package_arbitrage",
                "sizing": "target_notional_to_base_qty or target_base_qty",
                "account_profile": "legacy_linear_gross_cross",
                "limits": "linear legs; zero borrow/yield; expiry metadata is not native settlement",
            },
            "FundingArbitrageSpec": {
                "status": "supported",
                "backends": "native_event,native_vectorized",
                "route": "run_package_arbitrage",
                "sizing": "target_notional_to_base_qty or target_base_qty",
                "account_profile": "legacy_linear_gross_cross",
                "limits": "linear legs; zero borrow/yield; explicit funding inputs required",
            },
            "SpotPerpCashCarrySpec": {
                "status": "schema_only",
                "backends": "none",
                "route": "schema_only",
                "sizing": "native lots/currency counts require a separate family request",
                "requires": "FamilyExecutionSpec with accounting_backend='native_currency_v1'",
                "limits": "ARBITRAGE_NATIVE_CURRENCY_REQUIRED for legacy spot/debt/yield; no implicit legacy-spec translation",
            },
            "LinearPackageArbSpec": {
                "status": "supported",
                "backends": "native_event,native_vectorized",
                "route": "run_package_arbitrage",
                "account_profile": "linear_package_v1",
                "admission_limits": "min_free_equity,max_gross_notional",
                "rebalance": "signal change by default, also ratio change if freeze_on_entry=False",
                "sizing": "target_base_qty,target_gross_notional,target_notional_to_base_qty",
                "limits": "one venue and quote, signed linear legs, close MARKET IOC atomic simulation only; vectorized uses Numba units, no direct Rust target ABI",
            },
            "IndexBasketArbSpec": {
                "status": "supported",
                "backends": "native_event,native_vectorized",
                "route": "run_package_arbitrage",
                "sizing": "target_gross_notional",
                "account_profile": "legacy_linear_gross_cross",
                "limits": "linear legs; zero borrow/yield; no spot inventory or receipt accounting",
            },
            "CrossExchangeArbSpec": {
                "status": "schema_only",
                "backends": "none",
                "route": "needs venue/account split engine",
                "sizing": "not executable yet",
            },
            "TriangularArbSpec": {
                "status": "schema_only",
                "backends": "none",
                "route": "needs sequenced path execution engine",
                "sizing": "not executable yet",
            },
            "OptionsVolArbSpec": {
                "status": "specialized_route",
                "backends": "native_option",
                "route": "QuantBTEndpoint.options(...) with OptionPackageIntent and Greeks reports",
                "sizing": "option package quantities; Greeks-aware risk belongs to option route",
            },
        }

    @staticmethod
    def options_support_matrix() -> Dict[str, Dict[str, str]]:
        """
        Return the native option endpoint support matrix.

        `supported` means the Phase 7 endpoint can execute the workflow through
        current native option components. `future` means the public schema is
        intentionally reserved but should wait for later phases.
        """
        matrix = {
            "canonical_chain_tape": {
                "status": "supported",
                "backend": "native_option",
                "route": "prepare_option_tape",
                "notes": "long-form option chain with bid/ask/mark/IV/Greeks columns",
            },
            "option_packages": {
                "status": "supported",
                "backend": "native_option",
                "route": "execute_option_package -> OptionLedger",
                "notes": "atomic_all_or_none, best_effort, sequential, hedge_after_primary, rebalance_only",
            },
            "multi_currency_ledger": {
                "status": "supported",
                "backend": "native_option",
                "route": "OptionLedger",
                "notes": "premium cash, fees, realized PnL, settlement cashflow and marked equity",
            },
            "margin": {
                "status": "supported_approx",
                "backend": "native_option",
                "route": "calculate_option_margin",
                "notes": "venue-exact margin requires external validator or later Nautilus/venue adapter",
            },
            "OptionsVolArbSpec": {
                "status": "specialized_route",
                "backend": "native_option",
                "route": "strategy/template emits option packages; endpoint returns Greeks and attribution reports",
                "notes": "not executable through generic arbitrage package route",
            },
            "nautilus_options": {
                "status": "experimental",
                "backend": "nautilus",
                "route": "quantbt.adapters.nautilus.options.validate_option_packages_with_nautilus",
                "notes": "Phase 9 pins Nautilus option constructors and BBO quote semantics; full Nautilus option engine replay remains future",
            },
        }
        matrix.update(option_capability_registry_v1())
        return matrix

    @staticmethod
    def nautilus_support_matrix() -> Dict[str, Dict[str, str]]:
        """
        Return the public Nautilus adapter support matrix.

        `supported` means the route is executable through current QuantBT
        endpoints. `planned` means the endpoint contract is reserved in the
        roadmap but runtime execution should not be used yet. `experimental`
        means the route exists for controlled validation, usually with a
        narrower instrument/order scope than native engines.
        """
        return {
            "owned_candle_vertices_v1": {
                "status": "experimental_source_verified_artifacts_pending",
                "endpoint": "QuantBTEndpoint.orders(backend='nautilus', execution_contract=NautilusCandleExecutionV1(...))",
                "scope": "synchronous strategy-owned NETTING cycles on predeclared fully financed OHLC/OLHC quote vertices",
                "order_types": "market, limit, stop_market, stop_limit; actual-fill TP/SL, cancel/replace/amend/cancel_all",
                "notes": "native1.230.0 source controls; bounded settlement pulses, native fees/currency/lot lattice; no observed-tick, partial-capacity, async, general-margin or installed certificate",
            },
            "signal_series": {
                "status": "supported",
                "endpoint": "QuantBTEndpoint.nautilus_validation(...)",
                "scope": "single-symbol target signal replay",
                "order_types": "market delta orders generated by adapter",
                "notes": "supports signal_notional, notional, unit, and %_equity sizing; initial margin and liquidation are reported, not enforced",
            },
            "explicit_orders": {
                "status": "supported",
                "endpoint": "QuantBTEndpoint.orders(backend='nautilus', ...)",
                "scope": "single-symbol OrderIntent replay",
                "order_types": "market, limit, stop_market, stop_limit",
                "notes": "preserves TIF, reduce_only, tags, price and trigger_price where Nautilus supports them; initial margin and liquidation are reported, not enforced",
            },
            "lifecycle_commands": {
                "status": "supported_native_event_adapter_aligned",
                "endpoint": "QuantBTEndpoint.native_event_lifecycle(...) or QuantBTEndpoint.orders(event_engine_version='v2', ...)",
                "scope": "native-event v2 command lifecycle; Nautilus package adapter accepts executable PLACE/REPLACE payloads",
                "order_types": "market, limit, stop_market, stop_limit plus cancel/replace/amend/cancel_all in native-event v2",
                "notes": "Nautilus command path is payload-aligned, not exchange-native cancel/amend parity yet",
            },
            "reactive_strategy": {
                "status": "supported_native_event_mvp",
                "endpoint": "QuantBTEndpoint.native_event_strategy(...)",
                "scope": "on_bar_close strategy callbacks emitting next-bar OrderCommand objects",
                "order_types": "native-event v2 lifecycle commands",
                "notes": "Phase 30D replay-backed MVP with captured command tape and static replay parity; incremental session is Phase 30E",
            },
            "dca_grid": {
                "status": "experimental",
                "endpoint": "QuantBTEndpoint.nautilus_dca_grid(...)",
                "scope": "base order, safety limit orders, TP/SL package",
                "order_types": "market, limit, bracket/OCO exits",
                "notes": "Phase 5.2C; compiles to explicit OrderIntent packages for Nautilus validation; initial margin and liquidation are reported, not enforced",
            },
            "bracket_oco": {
                "status": "experimental",
                "endpoint": "QuantBTEndpoint.nautilus_bracket_orders(...)",
                "scope": "entry plus linked stop-loss/take-profit exits",
                "order_types": "bracket/OCO package",
                "notes": "Phase 5.2C; sibling cancellation is handled by the Nautilus package strategy; initial margin and liquidation are reported, not enforced",
            },
            "basket_pair": {
                "status": "experimental",
                "endpoint": "QuantBTEndpoint.basket(backend='nautilus', ...)",
                "scope": "multi-leg frozen hedge-ratio packages",
                "order_types": "per-leg explicit market/limit orders",
                "notes": "Phase 5.2D; compiles BasketSpec signals into Nautilus package orders; uses portfolio_close_admission for initial margin at observed closes, maintenance liquidation is not enforced",
            },
            "multi_symbol_portfolio": {
                "status": "experimental",
                "endpoint": "QuantBTEndpoint.portfolio(backend='nautilus', ...)",
                "scope": "position-matrix transitions across one Nautilus venue/account",
                "order_types": "per-symbol target delta orders",
                "notes": "Phase 5.2D; supports pre-scalable signal_notional/notional/unit modes; uses portfolio_close_admission for initial margin at observed closes, maintenance liquidation is not enforced",
            },
            "arbitrage_package_orders": {
                "status": "experimental",
                "endpoint": "QuantBTEndpoint.arbitrage(..., backend='nautilus')",
                "scope": "basis/stat-arb package validation",
                "order_types": "package market orders",
                "notes": "supported for selected arbitrage specs; market IOC targets use portfolio_close_admission for initial margin at observed closes, maintenance liquidation is not enforced",
            },
            "parity_audit": {
                "status": "supported",
                "endpoint": "build_native_nautilus_parity_report(native, nautilus)",
                "scope": "native-vs-Nautilus order/fill/equity comparison",
                "order_types": "reporting helper",
                "notes": "row-level audit exists; summary artifacts live in report bundle and tests",
            },
        }

    @classmethod
    def portfolio(cls, portfolio_mode: str = "longshort", backend: str = "native_portfolio", **kwargs) -> "QuantBTEndpoint":
        """
        Create a multi-symbol portfolio endpoint.

        Use `backtest(positions=positions_df, data=data_dict)` where
        `positions_df.columns` are symbols and `data_dict[symbol]` is an OHLCV
        DataFrame. The endpoint wraps `PortfolioBacktestEngine`.
        """
        if "accounting_backend" in kwargs or "financial_family" in kwargs:
            from .backends.financial_family_factory import family_config_values
            overrides = {} if portfolio_mode == "longshort" else {"portfolio_mode": portfolio_mode}
            return cls(_config_from_kwargs(**family_config_values(kwargs.get("financial_family"),
                facade="portfolio", backend=backend, default_backend="native_portfolio", kwargs=kwargs,
                legacy_overrides=overrides)))
        if (backend.lower().strip() in {"auto", "native_portfolio", "legacy_portfolio"}
                and kwargs.get("instruments") is not None and kwargs.get("portfolio_execution") is None):
            kwargs.setdefault("contract_size", {})
        return cls(_config_from_kwargs(mode="portfolio", backend=backend, portfolio_mode=portfolio_mode, **kwargs))

    @classmethod
    def alpha_portfolio(cls, *, registry, market, seed: int = 0, **configuration):
        """Bind order-driven alphas to one explicit shared native account."""
        from .alpha_portfolio._runner import AlphaPortfolioEndpoint
        from .alpha_portfolio.spec import normalize_alpha_portfolio

        return AlphaPortfolioEndpoint(normalize_alpha_portfolio(**configuration), registry, market, seed)

    @classmethod
    def nautilus_validation(cls, **kwargs) -> "QuantBTEndpoint":
        """
        Create a Nautilus validation endpoint.

        This is for smaller high-fidelity validation runs. It currently supports
        single-symbol signal series using the optional NautilusTrader adapter.
        Nautilus must be installed in the active environment.

        `use_pyramiding` is forwarded to the Nautilus strategy adapter. When it
        is false, fractional signals such as `1.4` are snapped to `1.0`; when it
        is true, the raw signal scale is preserved.
        """
        sizing = kwargs.pop("sizing", kwargs.pop("hedge_type", "signal_notional"))
        return cls(_config_from_kwargs(mode="nautilus_validation", backend="nautilus", sizing=sizing, **kwargs))

    @classmethod
    def walk_forward(
        cls,
        strategy_class,
        split_mode: Union[str, int, pd.Timestamp] = "walk_forward_2022",
        split_frequency: str = "quarterly",
        target_mode: str = "signal_notional",
        window_mode: str = "expanding",
        train_window: Optional[str] = None,
        optimization_mode: str = "none",
        optimization_schedule: str = "global",
        fold_boundary_position_policy: str = "carry",
        calendar_contract: str = "exact_v2",
        optimization_config: Optional[Dict] = None,
        optuna_trials: int = 0,
        optuna_early_stopping: Optional[int] = None,
        random_seed: int = 42,
        execution_endpoint: Optional["QuantBTEndpoint"] = None,
        financial_wfo_provider=None,
        **kwargs,
    ) -> "QuantBTEndpoint":
        """
        Create a walk-forward endpoint.

        The strategy callable/class is invoked once per fold and must return OOS
        signal/position output indexed by timestamp. The stitched OOS output is
        then routed into an existing QuantBT backtest path, so boundary trades
        are charged by the normal engine instead of averaging fold equities.
        Supported optimization modes are `mode_1_decay`, `mode_2_sbb`,
        `mode_3_flat_minima`, `mode_4_is_only_robust`, and
        `mode_5_full_robust`.
        `optimization_schedule="global"` preserves the existing one-study
        behavior. `per_fold_decay` runs Mode 1 as one independent two-stage
        study per fold and uses that fold's OOS metrics for decay candidate
        selection. `per_fold_causal` runs Mode 4 as strict fold-local IS-only
        selection, or Mode 1 with explicit nested inner validation entirely
        inside each outer IS window. The default final account policy is
        `carry_position`. `close_at_boundary` is supported only when an
        embargo provides an auditable flatten gap; `reset_flat` and
        `replay_prior_state` fail closed on this stitched-target endpoint
        until a segmented-account or order/fill-replay adapter is selected.
        `optimization_config` can also declare the calendar, temporal guards,
        intent timing, lifecycle isolation, and proxy/native rank audit.
        Fixed-parameter runs can leave
        `optimization_mode="none"` and pass `params=...` to `backtest()`.
        """
        optimization_config = dict(optimization_config or {})
        from .wfo_execution import EXECUTION_ROUTES
        execution_route = target_mode in EXECUTION_ROUTES
        if execution_route:
            if not isinstance(execution_endpoint, cls):
                raise TypeError("execution WFO requires execution_endpoint=QuantBTEndpoint(...)")
            if kwargs:
                raise ValueError("put financial settings on execution_endpoint, not duplicate WFO kwargs")
            if optimization_config.get("scoring_backend", "endpoint") != "endpoint":
                raise NotImplementedError("execution WFO cannot use position/proxy scoring")
            optimization_config.setdefault("scoring_backend", "endpoint")
            optimization_config.setdefault("use_scalar_trial_scoring", False)
            optimization_config.setdefault("intent_contract", dict(kind="desired_order",
                observation_phase="bar_close", effective_phase="downstream_execution",
                route_id="wfo-execution-window-v1", certified=True))
        elif execution_endpoint is not None:
            raise ValueError("execution_endpoint requires an explicit execution WFO target_mode")
        if financial_wfo_provider is not None and (not execution_route or
                execution_endpoint.config.metadata.get("financial_contract") != "native_currency_v1"):
            raise ValueError("financial_wfo_provider requires an explicit native-currency execution endpoint")
        wf_config = kwargs.pop("walkforward_config", None)
        scoring_backend = str(
            optimization_config.get(
                "scoring_backend",
                _default_walkforward_scoring_backend(target_mode=target_mode, optimization_mode=optimization_mode),
            )
        ).lower().strip()
        wf_metadata = dict(optimization_config.get("metadata", {}) or {})
        if "invalid_execution_intent_policy" in optimization_config:
            policy = optimization_config["invalid_execution_intent_policy"]
            if "invalid_execution_intent_policy" in wf_metadata and wf_metadata["invalid_execution_intent_policy"] != policy:
                raise ValueError("conflicting invalid_execution_intent_policy")
            wf_metadata["invalid_execution_intent_policy"] = policy
        wf_metadata.setdefault("use_prepared_scoring_cache", bool(optimization_config.get("use_prepared_scoring_cache", True)))
        wf_metadata.setdefault("use_prepared_wfo_context", bool(optimization_config.get("use_prepared_wfo_context", True)))
        wf_metadata.setdefault("use_scalar_trial_scoring", bool(optimization_config.get("use_scalar_trial_scoring", True)))
        wf_metadata.setdefault("compact_trial_ledger", bool(optimization_config.get("compact_trial_ledger", True)))
        wf_metadata.setdefault("profile_walkforward", bool(optimization_config.get("profile_walkforward", False)))
        wf_metadata.setdefault("perf_01_profile", bool(optimization_config.get("perf_01_profile", False)))
        retention_plan = ResearchRetentionPlanV1(
            financial_retention=optimization_config.get(
                "financial_retention",
                wf_metadata.get("financial_retention", "score"),
            ),
            research_retention=optimization_config.get(
                "research_retention",
                wf_metadata.get("research_retention", "none"),
            ),
            financial_scope=optimization_config.get(
                "financial_retention_scope",
                wf_metadata.get("financial_retention_scope", "selected_final_execution"),
            ),
            chunk_rows=optimization_config.get(
                "research_audit_chunk_rows",
                wf_metadata.get("research_audit_chunk_rows", 256),
            ),
            max_retained_chunks=optimization_config.get(
                "research_audit_max_chunks",
                wf_metadata.get("research_audit_max_chunks", 4_096),
            ),
            max_materialized_frames=optimization_config.get(
                "research_audit_max_materialized_frames",
                wf_metadata.get("research_audit_max_materialized_frames", 3),
            ),
        )
        wf_metadata.setdefault("financial_retention", retention_plan.financial_retention)
        wf_metadata.setdefault("research_retention", retention_plan.research_retention)
        wf_metadata.setdefault("financial_retention_scope", retention_plan.financial_scope)
        wf_metadata.setdefault("research_audit_chunk_rows", retention_plan.chunk_rows)
        wf_metadata.setdefault("research_audit_max_chunks", retention_plan.max_retained_chunks)
        wf_metadata.setdefault("research_audit_max_materialized_frames", retention_plan.max_materialized_frames)
        wfo_execution_reuse = str(optimization_config.get("wfo_execution_reuse", "auto")).lower().strip()
        if wfo_execution_reuse not in {"off", "auto", "require"}:
            raise ValueError("wfo_execution_reuse must be 'off', 'auto', or 'require'")
        wfo_execution_reuse_max_entries = int(optimization_config.get("wfo_execution_reuse_max_entries", 4096))
        wfo_execution_reuse_trace_limit = int(optimization_config.get("wfo_execution_reuse_trace_limit", 2048))
        if wfo_execution_reuse_max_entries < 0 or wfo_execution_reuse_trace_limit < 0:
            raise ValueError("WFO execution reuse capacities must be >= 0")
        wf_metadata.setdefault("wfo_execution_reuse", wfo_execution_reuse)
        wf_metadata.setdefault("wfo_execution_reuse_max_entries", wfo_execution_reuse_max_entries)
        wf_metadata.setdefault("wfo_execution_reuse_trace_limit", wfo_execution_reuse_trace_limit)
        native_prepared_wfo = str(optimization_config.get("native_prepared_wfo", "off")).lower().strip()
        if native_prepared_wfo not in {"off", "auto", "require"}:
            raise ValueError("native_prepared_wfo must be 'off', 'auto', or 'require'")
        wf_metadata.setdefault("native_prepared_wfo", native_prepared_wfo)
        wf_metadata.setdefault(
            "native_prepared_wfo_workers",
            int(optimization_config.get("native_prepared_wfo_workers", 1)),
        )
        prepared_wfo_strategy = str(
            optimization_config.get("prepared_wfo_strategy", "off")
        ).lower().strip()
        if prepared_wfo_strategy not in {"off", "auto", "require"}:
            raise ValueError("prepared_wfo_strategy must be 'off', 'auto', or 'require'")
        prepared_wfo_strategy_adapter = str(
            optimization_config.get("prepared_wfo_strategy_adapter", "auto")
        ).lower().strip()
        if prepared_wfo_strategy_adapter not in {"auto", "w1", "w2"}:
            raise ValueError("prepared_wfo_strategy_adapter must be 'auto', 'w1', or 'w2'")
        wf_metadata.setdefault("prepared_wfo_strategy", prepared_wfo_strategy)
        wf_metadata.setdefault("prepared_wfo_strategy_adapter", prepared_wfo_strategy_adapter)
        if "prepared_wfo_strategy_static_config" in optimization_config:
            static_config = optimization_config["prepared_wfo_strategy_static_config"]
            if not isinstance(static_config, Mapping):
                raise TypeError("prepared_wfo_strategy_static_config must be a mapping")
            wf_metadata.setdefault("prepared_wfo_strategy_static_config", dict(static_config))
        if scoring_backend != "endpoint":
            if native_prepared_wfo == "require":
                raise NotImplementedError(
                    "native_prepared_wfo='require' is not available with "
                    f"scoring_backend={scoring_backend!r}; mode_2_sbb deliberately "
                    "retains its bounded train-path proxy scorer"
                )
            wf_metadata.setdefault(
                "native_prepared_wfo_resolution",
                {
                    "requested_policy": native_prepared_wfo,
                    "resolved_policy": "proxy_preserved"
                    if scoring_backend == "proxy"
                    else "off",
                    "reason": (
                        "mode_2_sbb retains the certified proxy path-resampling scorer"
                        if scoring_backend == "proxy"
                        else "endpoint scorer was not selected"
                    ),
                    "native_batches": 0,
                    "native_rows": 0,
                },
            )
        if wf_config is not None and "meta_selection" in optimization_config:
            from .optimization.meta_selection.config import normalize_meta_config
            normalized_meta = normalize_meta_config(optimization_config["meta_selection"])
            if wf_config.meta_selection is not None and wf_config.meta_selection != normalized_meta:
                raise ValueError("META_CONFIG_INVALID: conflicting walkforward_config/meta_selection policies")
            wf_config = replace(wf_config, meta_selection=normalized_meta)
        if wf_config is not None and "mode5_calibration" in optimization_config:
            supplied = optimization_config["mode5_calibration"]
            if wf_config.mode5_calibration is not None and wf_config.mode5_calibration != supplied:
                raise ValueError("conflicting walkforward_config/mode5_calibration")
            wf_config = replace(wf_config, mode5_calibration=supplied)
        if wf_config is None:
            from .walkforward import WalkForwardConfig

            wf_config = WalkForwardConfig(
                split_mode=split_mode,
                split_frequency=split_frequency,
                window_mode=window_mode,
                train_window=train_window,
                target_mode=target_mode,
                optimization_mode=optimization_mode,
                optimization_schedule=optimization_schedule,
                fold_boundary_position_policy=fold_boundary_position_policy,
                sampler_config=optimization_config.get("sampler_config"),
                sampler_warm_start=tuple(optimization_config.get("sampler_warm_start", ())),
                parameter_constraints=optimization_config.get("parameter_constraints"),
                result_constraints=optimization_config.get("result_constraints"),
                meta_selection=optimization_config.get("meta_selection"),
                mode5_calibration=optimization_config.get("mode5_calibration"),
                inner_split_frequency=optimization_config.get("inner_split_frequency"),
                inner_window_mode=optimization_config.get("inner_window_mode"),
                inner_train_window=optimization_config.get("inner_train_window"),
                inner_min_folds=int(optimization_config.get("inner_min_folds", 2)),
                calendar_contract=str(optimization_config.get("calendar_contract", calendar_contract)),
                calendar_primary_symbol=optimization_config.get("calendar_primary_symbol"),
                calendar_missing_policy=str(optimization_config.get("calendar_missing_policy", "no_observation")),
                label_horizon_bars=int(optimization_config.get("label_horizon_bars", 0)),
                purge_bars=int(optimization_config.get("purge_bars", 0)),
                embargo_bars=int(optimization_config.get("embargo_bars", 0)),
                warmup_policy=str(optimization_config.get("warmup_policy", "none")),
                warmup_bars=optimization_config.get("warmup_bars"),
                fold_account_policy=str(
                    optimization_config.get("fold_account_policy", fold_boundary_position_policy)
                ),
                intent_contract=optimization_config.get("intent_contract"),
                strategy_lifecycle_policy=str(optimization_config.get("strategy_lifecycle_policy", "isolated_v1")),
                trusted_strategy_global=bool(optimization_config.get("trusted_strategy_global", False)),
                proxy_validation_mode=str(optimization_config.get("proxy_validation_mode", "off")),
                proxy_validation_top_fraction=float(optimization_config.get("proxy_validation_top_fraction", 0.10)),
                proxy_min_spearman=float(optimization_config.get("proxy_min_spearman", 0.70)),
                proxy_min_top_k_overlap=float(optimization_config.get("proxy_min_top_k_overlap", 0.50)),
                proxy_max_winner_regret=float(optimization_config.get("proxy_max_winner_regret", 0.25)),
                proxy_max_false_positive_rate=float(optimization_config.get("proxy_max_false_positive_rate", 0.25)),
                optuna_trials=optuna_trials,
                optuna_early_stopping=optuna_early_stopping,
                random_seed=random_seed,
                decay_lambda=float(optimization_config.get("decay_lambda", 0.5)),
                decay_gamma=float(optimization_config.get("decay_gamma", 0.5)),
                top_is_fraction=float(optimization_config.get("top_is_fraction", 0.10)),
                top_is_k=optimization_config.get("top_is_k"),
                candidate_selection_metric=str(
                    optimization_config.get(
                        "candidate_selection_metric",
                        (
                            "is_only_robust"
                            if str(optimization_mode).lower().strip() == "mode_4_is_only_robust"
                            else (
                                "full_robust"
                                if str(optimization_mode).lower().strip() == "mode_5_full_robust"
                                else "robust_decay"
                            )
                        ),
                    )
                ),
                candidate_decay_lambda=optimization_config.get("candidate_decay_lambda"),
                candidate_decay_gamma=optimization_config.get("candidate_decay_gamma"),
                sbb_samples=int(optimization_config.get("sbb_samples", 256)),
                sbb_block_length=int(optimization_config.get("sbb_block_length", 20)),
                sbb_decay_lambda=float(optimization_config.get("sbb_decay_lambda", 0.5)),
                sbb_std_penalty=float(optimization_config.get("sbb_std_penalty", 0.1)),
                sbb_simulation=str(optimization_config.get("sbb_simulation", "stationary")),
                regime_count=int(optimization_config.get("regime_count", 3)),
                regime_lookback=int(optimization_config.get("regime_lookback", 20)),
                regime_weights=optimization_config.get("regime_weights"),
                stress_vol_multiplier=float(optimization_config.get("stress_vol_multiplier", 1.0)),
                garch_p=int(optimization_config.get("garch_p", 1)),
                garch_q=int(optimization_config.get("garch_q", 1)),
                garch_dist=str(optimization_config.get("garch_dist", "t")),
                garch_vol_multiplier=float(optimization_config.get("garch_vol_multiplier", 1.0)),
                flat_top_fraction=float(optimization_config.get("flat_top_fraction", 0.1)),
                flat_eps=float(optimization_config.get("flat_eps", 0.15)),
                flat_min_samples=int(optimization_config.get("flat_min_samples", 3)),
                flat_selector=str(optimization_config.get("flat_selector", "medoid")),
                plateau_quantile=float(optimization_config.get("plateau_quantile", 0.25)),
                plateau_median_weight=float(optimization_config.get("plateau_median_weight", 0.25)),
                plateau_std_penalty=float(optimization_config.get("plateau_std_penalty", 0.50)),
                plateau_size_bonus=float(optimization_config.get("plateau_size_bonus", 0.01)),
                is_subperiods=int(optimization_config.get("is_subperiods", 6)),
                q25_weight=float(optimization_config.get("q25_weight", 0.30)),
                dispersion_penalty=float(optimization_config.get("dispersion_penalty", 0.50)),
                temporal_weight=float(optimization_config.get("temporal_weight", 0.65)),
                plateau_weight=float(optimization_config.get("plateau_weight", 0.35)),
                use_bootstrap_penalty=bool(optimization_config.get("use_bootstrap_penalty", False)),
                use_complexity_penalty=bool(optimization_config.get("use_complexity_penalty", False)),
                scoring_backend=scoring_backend,
                scoring_trading_days=int(optimization_config.get("scoring_trading_days", 365)),
                min_trades_per_year=optimization_config.get("min_trades_per_year"),
                trade_penalty_factor=optimization_config.get("trade_penalty_factor"),
                use_numba=bool(optimization_config.get("use_numba", True)),
                metadata=wf_metadata,
            )
        default_sizing = "signal_notional" if target_mode in {"portfolio", "basket", "arbitrage"} else target_mode
        if wf_config.meta_selection is not None:
            from .optimization.meta_selection.config import validate_meta_route
            validate_meta_route(wf_config)
        sizing = kwargs.pop("sizing", kwargs.pop("hedge_type", default_sizing))
        backend = kwargs.pop("backend", "auto")
        if target_mode == "arbitrage":
            kwargs.setdefault("contract_size", None)
        if wf_config.meta_selection is not None and target_mode == "single_signal" and sizing == "single_signal":
            sizing = "signal_notional"
        endpoint = cls(
            _config_from_kwargs(
                mode="walk_forward",
                backend=backend,
                sizing=sizing,
                strategy_class=strategy_class,
                walkforward_config=wf_config,
                walkforward_target_mode=target_mode,
                **kwargs,
            )
        )
        if execution_route:
            endpoint.config = replace(execution_endpoint.config, mode="walk_forward",
                strategy_class=strategy_class, walkforward_config=wf_config,
                walkforward_target_mode=target_mode, wfo_execution_config=execution_endpoint.config,
                wfo_financial_provider=financial_wfo_provider)
            from .wfo_execution import validate_execution_route
            validate_execution_route(endpoint.config, wf_config)
        if wf_config.meta_selection is not None:
            if execution_route:
                pass  # The typed financial route was validated above.
            elif wf_config.target_mode == "portfolio":
                from .optimization.meta_selection.domains.portfolio_contract import portfolio_execution_contract
                portfolio_execution_contract(endpoint.config, wf_config)
            else:
                from .optimization.meta_selection.domains.scalar_contract import scalar_execution_contract
                scalar_execution_contract(endpoint.config, wf_config)
        return endpoint

    @classmethod
    def train_test_split(
        cls,
        strategy_class,
        test_start: Union[str, int, pd.Timestamp],
        target_mode: str = "signal_notional",
        window_mode: str = "expanding",
        train_window: Optional[str] = None,
        optimization_mode: str = "none",
        optimization_schedule: str = "global",
        fold_boundary_position_policy: str = "carry",
        calendar_contract: str = "exact_v2",
        optimization_config: Optional[Dict] = None,
        optuna_trials: int = 0,
        optuna_early_stopping: Optional[int] = None,
        random_seed: int = 42,
        **kwargs,
    ) -> "QuantBTEndpoint":
        """
        Create a single holdout train/test endpoint.

        This is a convenience wrapper around `walk_forward(...)` with
        `split_frequency="single"`. The strategy is optimized on the train
        segment before `test_start`, emits OOS output on the holdout segment,
        then the stitched holdout signal is routed into the selected QuantBT
        target mode. `optimization_mode` accepts the same values as
        walk-forward: `none`, `mode_1_decay`, `mode_2_sbb`,
        `mode_3_flat_minima`, `mode_4_is_only_robust`, and
        `mode_5_full_robust`.
        The optional optimization schedule has the same contract as
        `walk_forward(...)`; the per-fold schedules create one study for this
        single declared train/test pair.
        """
        return cls.walk_forward(
            strategy_class=strategy_class,
            split_mode=test_start,
            split_frequency="single",
            target_mode=target_mode,
            window_mode=window_mode,
            train_window=train_window,
            optimization_mode=optimization_mode,
            optimization_schedule=optimization_schedule,
            fold_boundary_position_policy=fold_boundary_position_policy,
            calendar_contract=calendar_contract,
            optimization_config=optimization_config,
            optuna_trials=optuna_trials,
            optuna_early_stopping=optuna_early_stopping,
            random_seed=random_seed,
            **kwargs,
        )

    def backtest(
        self,
        data=None,
        signal: Optional[pd.Series] = None,
        signal_col: Optional[str] = None,
        positions: Optional[Union[pd.DataFrame, SeriesMap]] = None,
        orders: Optional[Sequence[OrderIntent]] = None,
        order_commands: Optional[Sequence[OrderCommand]] = None,
        strategy=None,
        basket: Optional[BasketSpec] = None,
        closes: Optional[SeriesMap] = None,
        highs: Optional[SeriesMap] = None,
        lows: Optional[SeriesMap] = None,
        hedge_ratios: Optional[SeriesMap] = None,
        datetime_index: Optional[Union[pd.DatetimeIndex, pd.Series]] = None,
        symbols: Optional[Sequence[str]] = None,
        params: Optional[Dict] = None,
        param_ranges: Optional[Dict] = None,
        chain: Optional[pd.DataFrame] = None,
        instruments: Optional[Union[OptionInstrumentRegistry, Sequence[OptionInstrumentSpec], Dict[str, OptionInstrumentSpec]]] = None,
        packages: Optional[Sequence[OptionPackageIntent]] = None,
        strategy_run: Optional[OptionStrategyRun] = None,
        intent: Optional[IntrabarIntentTape] = None,
        intent_cols: Optional[Dict[str, str]] = None,
        session_tape: Optional[IntrabarSessionTape] = None,
        funding_event_timestamps=None,
        funding_event_rates=None,
        fill_replay: Optional[Union[FillReplayTape, FillReplayTapeV2, pd.DataFrame]] = None,
        funding_replay: Optional[Union[FundingReplayTapeV2, pd.DataFrame]] = None,
        underlying: Optional[Union[pd.DataFrame, pd.Series]] = None,
        hedge_policy: Optional[OptionHedgeConfig] = None,
        net_option_delta: Optional[pd.Series] = None,
        settlement_events: Optional[Sequence] = None,
        conversion_rates: Optional[Dict[str, float]] = None,
        prepared_cache: Optional[OptionPreparedRunCache] = None,
        prepared_market: Optional[PreparedMarketHandleV2] = None,
        prepared_instruments: Optional[InstrumentRegistryV2] = None,
        calendar_contract: str = "legacy_v1",
        *,
        meta_history=None,
        financial_request=None,
        outcome_plan=None,
        venue_binding=None,
        information_view=None,
        strategy_margin_plan=None,
        feedback_policy=None,
        market_inputs=None,
    ):
        """
        Run the configured backtest and store the result.

        Parameters
        ----------
        data:
            For single-symbol modes, an OHLCV DataFrame. For portfolio/basket
            modes, either a `{symbol: DataFrame}` mapping or omitted when
            `closes/highs/lows` are supplied explicitly.
        signal:
            Single-symbol signal series, or basket entry/exit signal.
        signal_col:
            Column name to read from `data` when `signal` is omitted.
        positions:
            Portfolio positions as DataFrame or `{symbol: Series}` mapping.
        orders:
            Explicit `OrderIntent` sequence for order simulations.
        basket:
            Optional `BasketSpec` overriding the config basket for this run.
        closes/highs/lows:
            Explicit per-symbol price series maps.
        datetime_index:
            Optional common datetime index. Defaults to data/signal index.
        fill_replay/funding_replay:
            Explicit accounting tape inputs for ``fill_replay``. The
            compatibility V1 backend accepts only a single-symbol fill tape;
            explicit ``accounting_backend="rust_v2"`` also accepts
            multi-symbol signed fills and scheduled funding rows.
        symbols:
            Optional symbol override for this run.
        venue_binding:
            Optional exact ``VenueAttachedBindingV1``, ``CashSpotVenueBindingV1``,
            or ``ConditionalTriggerBindingV1`` for static native-currency orders.
            The binding records the declared scope and source policy identity.
        information_view:
            Optional exact ``InformationViewV1`` on native-currency strategy
            callbacks only. Each query is bound to received time; supplying a
            view does not schedule a new observation or authenticate its source.
        feedback_policy:
            Optional ``SEQUENTIAL_FEEDBACK`` or ``SEALED_BATCH_FEEDBACK`` on
            isolated native-currency strategy callbacks. Sequential delivers
            each eligible order or account report. Sealed delivery publishes
            the eligible same-clock view before consuming the next timestamp.
        market_inputs:
            Optional ``Bar1MCloseInputsV1`` on the native-currency strategy
            audit route for the synthetic cash-spot close model. On the
            native-currency static orders audit route, ``PointRiskMarketInputsV1``
            supplies qualified synthetic mark and FX points for isolated linear risk.
        """
        mode = self.config.mode.lower().strip()
        reject_retired_event_contract(self.config.execution_contract)
        reject_retired_event_contract(self.config.event_engine_version)
        _validate_native_order_ambiguity_config(self.config)
        if strategy_margin_plan is not None:
            if any(value is not None for value in (signal, signal_col, positions, orders, strategy,
                    basket, closes, highs, lows, hedge_ratios, datetime_index, params, param_ranges, chain,
                    instruments, packages, strategy_run, intent, intent_cols, session_tape,
                    funding_event_timestamps, funding_event_rates, fill_replay, funding_replay,
                    underlying, hedge_policy, net_option_delta, settlement_events, conversion_rates,
                    prepared_cache, prepared_market, prepared_instruments, meta_history, financial_request,
                    outcome_plan, venue_binding, information_view, feedback_policy, market_inputs)) or calendar_contract != 'legacy_v1':
                raise ValueError('strategy margin accepts only data, symbols, explicit order_commands and its typed plan')
            if any(self.config.metadata.get(key) is not None for key in
                   ('financial_contract', 'event_accounting_backend', 'fill_replay_accounting_backend')):
                raise ValueError('strategy margin requires the linear bar account contract')
            from .api.strategy_margin import run_comparison
            self.result = None
            self.engine = None
            self.result = run_comparison(self, plan=strategy_margin_plan, data=data,
                commands=order_commands, symbols=symbols)
            return self.result
        if self.config.native_order_ambiguity_capture_limit is not None:
            if orders is not None and len(orders):
                raise NotImplementedError("native order ambiguity capture requires OrderCommand inputs, not OrderIntent")
            if any(value is not None for value in (signal, signal_col, positions, basket)):
                raise NotImplementedError("native order ambiguity capture does not support signal or basket inputs")
        financial_backend = self.config.metadata.get("fill_replay_accounting_backend") == "native_currency_v1"
        financial_orders = (mode != "walk_forward" and
            self.config.metadata.get("event_accounting_backend") == "native_currency_v1")
        if venue_binding is not None and (not financial_orders
                or self.config.metadata.get("financial_family_spec") is not None):
            raise ValueError("venue_binding requires the static native-currency order route, not family/WFO/bar execution")
        if information_view is not None and (not financial_orders
                or self.config.metadata.get("financial_family_spec") is not None
                or self.config.metadata.get("financial_order_input_mode") != "strategy"):
            raise ValueError("information_view requires isolated native-currency strategy callbacks, not static/family/WFO/bar execution")
        if feedback_policy is not None and (not financial_orders
                or self.config.metadata.get("financial_family_spec") is not None
                or self.config.metadata.get("financial_order_input_mode") != "strategy"):
            raise ValueError("feedback_policy requires isolated native-currency strategy callbacks")
        point_risk_inputs = False
        if market_inputs is not None:
            from .contracts.point_risk import PointRiskMarketInputsV1

            point_risk_inputs = type(market_inputs) is PointRiskMarketInputsV1
            required_input_mode = "orders" if point_risk_inputs else "strategy"
            if (not financial_orders or self.config.metadata.get("financial_family_spec") is not None
                    or self.config.metadata.get("financial_order_input_mode") != required_input_mode
                    or self.config.report_level != "audit"):
                raise ValueError(f"market_inputs requires isolated native-currency {required_input_mode} audit execution")
        if financial_orders:
            if outcome_plan is not None and self.config.metadata.get("financial_family_spec") is not None:
                raise ValueError("outcome_plan requires a single explicit native request")
            from .core.financial_action import prepare_financial_action, bind_financial_action
            if any(value is not None for value in (data, signal, signal_col, positions, orders, order_commands,
                    basket, closes, highs, lows, hedge_ratios, datetime_index, symbols, params, param_ranges, chain,
                    instruments, packages, strategy_run, intent, intent_cols, session_tape, funding_event_timestamps,
                    funding_event_rates, fill_replay, funding_replay, underlying, hedge_policy, net_option_delta,
                    settlement_events, conversion_rates, prepared_cache, prepared_market, prepared_instruments, meta_history)) or calendar_contract != "legacy_v1":
                raise ValueError("native-currency orders accept only financial_request and the selected strategy; mixed bar/tape inputs are unsupported")
            resolution = None
            command_validator = None
            if point_risk_inputs:
                if venue_binding is not None:
                    raise ValueError("point risk market_inputs supports a synthetic scope without venue_binding")
                from .planning.point_risk import prepare_point_risk

                resolution = prepare_point_risk(financial_request, market_inputs)
                financial_request = resolution.request
            elif market_inputs is not None:
                if information_view is not None or venue_binding is not None:
                    raise ValueError("market_inputs owns the parent information and execution data for the modeled route")
                from .planning.bar1m import prepare_bar1m_close
                resolution = prepare_bar1m_close(financial_request, market_inputs, feedback_policy=feedback_policy)
                financial_request, information_view = resolution.request, resolution.information
                command_validator = resolution.maintenance_command_validator()
            action_before = prepare_financial_action(outcome_plan, financial_request)
            from .backends.financial_order_adapter import run_native_financial_orders
            self.result = None
            family_spec = self.config.metadata.get("financial_family_spec")
            if family_spec is not None:
                from .backends.financial_family_runtime import run_native_family
                self.result = run_native_family(family_spec, financial_request, strategy=strategy,
                    facade=mode, input_mode=self.config.metadata["financial_order_input_mode"],
                    report_level=self.config.report_level)
            else:
                self.result = run_native_financial_orders(financial_request, strategy=strategy,
                    input_mode=self.config.metadata["financial_order_input_mode"], report_level=self.config.report_level,
                    venue_binding=venue_binding,
                    **({"command_validator": command_validator} if command_validator is not None else {}),
                    **({"information_view": information_view} if information_view is not None else {}),
                    **({"feedback_policy": feedback_policy} if feedback_policy is not None else {}))
            self.result = bind_financial_action(self.result, action_before)
            if resolution is not None:
                from types import MappingProxyType
                metadata = resolution.metadata() if point_risk_inputs else resolution.metadata(native=self.result.native)
                self.result = replace(self.result, metadata=MappingProxyType({**self.result.metadata, **metadata}))
            return self.result
        if financial_request is not None or financial_backend:
            if mode != "fill_replay" or not financial_backend:
                raise ValueError("financial_request requires fill_replay(accounting_backend='native_currency_v1')")
            if any(value is not None for value in (data, signal, signal_col, positions, orders, order_commands, strategy,
                    basket, closes, highs, lows, hedge_ratios, datetime_index, symbols, params, param_ranges, chain,
                    instruments, packages, strategy_run, intent, intent_cols, session_tape, funding_event_timestamps,
                    funding_event_rates, fill_replay, funding_replay, underlying, hedge_policy, net_option_delta,
                    settlement_events, conversion_rates, prepared_cache, prepared_market, prepared_instruments, meta_history)) or calendar_contract != "legacy_v1":
                raise ValueError("financial_request is the sole native-currency execution input; mixed bar/strategy inputs are unsupported")
            from .backends.financial_replay_adapter import run_native_financial_replay
            from .core.financial_action import prepare_financial_action, bind_financial_action
            action_before = prepare_financial_action(outcome_plan, financial_request)
            self.result = None
            self.result = run_native_financial_replay(financial_request, report_level=self.config.report_level)
            self.result = bind_financial_action(self.result, action_before)
            return self.result
        if outcome_plan is not None:
            raise ValueError("outcome_plan requires explicit native-currency financial execution")
        from .core.ohlcv_input_contract import validate_bar_execution_inputs
        validate_bar_execution_inputs(mode,dict(signal=signal,signal_col=signal_col,positions=positions,
            orders=orders,order_commands=order_commands,strategy=strategy,intent=intent,
            intent_cols=intent_cols,session_tape=session_tape,fill_replay=fill_replay,funding_replay=funding_replay,
            funding_event_timestamps=funding_event_timestamps,funding_event_rates=funding_event_rates,
            basket=basket, hedge_ratios=hedge_ratios, chain=chain, instruments=instruments, packages=packages,
            strategy_run=strategy_run, underlying=underlying, hedge_policy=hedge_policy, net_option_delta=net_option_delta,
            settlement_events=settlement_events, conversion_rates=conversion_rates, prepared_cache=prepared_cache,
            prepared_market=prepared_market, prepared_instruments=prepared_instruments, params=params,
            param_ranges=param_ranges, datetime_index=datetime_index, symbols=symbols, closes=closes, highs=highs, lows=lows))
        if mode != "orders" and calendar_contract != "legacy_v1":
            raise ValueError(f"{mode} does not consume calendar_contract")
        if meta_history is not None and mode != "walk_forward":
            raise ValueError("META_ROUTE_UNSUPPORTED: meta_history is a walk_forward runtime handle")
        if mode == "options":
            if chain is not None and data is not None:
                raise ValueError("options requires one quote chain; supply chain or data")
            return self._run_options(
                chain=chain if chain is not None else data,
                instruments=instruments,
                packages=packages,
                strategy_run=strategy_run,
                underlying=underlying,
                hedge_policy=hedge_policy,
                net_option_delta=net_option_delta,
                settlement_events=settlement_events,
                conversion_rates=conversion_rates,
                prepared_cache=prepared_cache,
            )
        if mode == "walk_forward":
            return self._run_walk_forward(
                data=data,
                signal=signal,
                signal_col=signal_col,
                positions=positions,
                closes=closes,
                highs=highs,
                lows=lows,
                hedge_ratios=hedge_ratios,
                datetime_index=datetime_index,
                symbols=symbols,
                params=params,
                param_ranges=param_ranges,
                meta_history=meta_history,
            )
        if mode == "arbitrage":
            return self._run_arbitrage(
                data=data,
                signal=signal,
                signal_col=signal_col,
                closes=closes,
                highs=highs,
                lows=lows,
                hedge_ratios=hedge_ratios,
                datetime_index=datetime_index,
                symbols=symbols,
            )
        if mode == "intrabar_bracket_reference":
            return self._run_intrabar_bracket_reference(
                data=data,
                signal=signal,
                signal_col=signal_col,
                datetime_index=datetime_index,
                symbols=symbols,
                intent=intent,
                intent_cols=intent_cols,
                session_tape=session_tape,
                funding_event_timestamps=funding_event_timestamps,
                funding_event_rates=funding_event_rates,
            )
        if mode == "intrabar_bracket":
            return self._run_intrabar_bracket_fast(
                data=data,
                signal=signal,
                signal_col=signal_col,
                datetime_index=datetime_index,
                symbols=symbols,
                intent=intent,
                intent_cols=intent_cols,
                session_tape=session_tape,
                funding_event_timestamps=funding_event_timestamps,
                funding_event_rates=funding_event_rates,
            )
        if mode == "intrabar_bracket_rust":
            return self._run_intrabar_bracket_rust(
                data=data,
                signal=signal,
                signal_col=signal_col,
                datetime_index=datetime_index,
                symbols=symbols,
                intent=intent,
                intent_cols=intent_cols,
                session_tape=session_tape,
                funding_event_timestamps=funding_event_timestamps,
                funding_event_rates=funding_event_rates,
            )
        if mode == "fill_replay":
            return self._run_fill_replay(
                data=data,
                datetime_index=datetime_index,
                symbols=symbols,
                fill_replay=fill_replay,
                funding_replay=funding_replay,
            )
        if mode in ("single_signal", "pct_equity", "signal_notional", "dca_ladder", "nautilus_validation"):
            return self._run_single(data=data, signal=signal, signal_col=signal_col, datetime_index=datetime_index, symbols=symbols)
        if mode == "orders":
            return self._run_orders(
                data=data,
                orders=orders,
                order_commands=order_commands,
                datetime_index=datetime_index,
                symbols=symbols,
                prepared_market=prepared_market,
                prepared_instruments=prepared_instruments,
                calendar_contract=calendar_contract,
            )
        if mode == "native_event_strategy":
            return self._run_native_event_strategy(
                data=data,
                strategy=strategy,
                datetime_index=datetime_index,
                symbols=symbols,
            )
        if mode in ("nautilus_dca_grid", "nautilus_bracket_orders", "native_event_dca_grid", "native_event_bracket_orders"):
            return self._run_structured_orders(data=data, datetime_index=datetime_index, symbols=symbols)
        if mode == "basket":
            return self._run_basket(
                data=data,
                signal=signal,
                signal_col=signal_col,
                basket=basket,
                closes=closes,
                highs=highs,
                lows=lows,
                datetime_index=datetime_index,
                symbols=symbols,
            )
        if mode == "portfolio":
            return self._run_portfolio(
                data=data,
                positions=positions,
                closes=closes,
                highs=highs,
                lows=lows,
                datetime_index=datetime_index,
                symbols=symbols,
            )
        raise ValueError(f"unsupported endpoint mode={self.config.mode!r}")

    def simulate(
        self,
        *args,
        show_order_logs: bool = False,
        order_log_mode: str = "fills_only",
        order_log_limit: int = 500,
        **kwargs,
    ):
        """
        Alias for `backtest()` used by order, basket, and Nautilus workflows.

        Services can call `simulate()` when the input is closer to an execution
        simulation than a pure signal backtest. The routing and return contract
        are identical to `backtest()`.
        """
        result = self.backtest(*args, **kwargs)
        if show_order_logs:
            from .core.strategy_margin_result import StrategyMarginResultV1
            if isinstance(result, StrategyMarginResultV1):
                for account in result.accounts:
                    print(account.account_id)
                    _print_order_logs(account.result, mode=order_log_mode, limit=order_log_limit)
            else:
                _print_order_logs(result, mode=order_log_mode, limit=order_log_limit)
        return result

    def full_report(self, trading_days: int = 365, scope: str = "auto", *, reporting=None) -> Dict:
        """
        Return the full QuantBT metrics dictionary for the latest result.

        Parameters
        ----------
        trading_days:
            Annualization calendar. Use 365 for crypto and 252 for equities.
        scope:
            `auto` uses the natural reporting scope for the endpoint. For
            walk-forward and train/test split runs this means OOS/test bars
            only; other endpoints use the full result. Pass `full` to audit the
            complete stitched timeline, or `test`/`oos` to force OOS reporting.

        Raises
        ------
        RuntimeError
            If no backtest has been run yet.
        """
        from .core.strategy_margin_result import StrategyMarginResultV1
        if isinstance(self.result, StrategyMarginResultV1):
            if reporting is not None or scope != 'auto':
                raise ValueError('select an actual margin account for scoped/custom reporting')
            return self.result.summary()
        if self.config.metadata.get("financial_contract") == "native_currency_v1":
            if self.config.mode == "walk_forward":
                return self._require_result().full_report(trading_days=trading_days, scope=scope, reporting=reporting)
            if reporting is not None or scope != "auto":
                raise ValueError("native-currency financial replay has no qualified performance-return panel")
            return self._require_result().summary()
        if reporting is not None:
            from .metrics.reporting.public import reporting_metadata
            return reporting_metadata(self._require_result(), reporting, scope=scope)
        from .metrics import full_report as _full_report

        return _full_report(self._result_for_report_scope(scope), trading_days=trading_days)

    def show_metrics(self, trading_days: int = 365, scope: str = "auto", *, reporting=None) -> Dict:
        """
        Print key metrics and return the full metrics dictionary.

        This intentionally mirrors the convenience style of legacy
        `BacktestEngine.analyze()` without forcing a plot.
        """
        from .core.strategy_margin_result import StrategyMarginResultV1
        if isinstance(self.result, StrategyMarginResultV1):
            import json
            report = self.full_report(scope=scope, reporting=reporting)
            print(json.dumps(report, indent=2, default=str, allow_nan=False))
            return report
        if self.config.metadata.get("financial_contract") == "native_currency_v1":
            import json
            rpt = self.full_report(trading_days=trading_days, scope=scope, reporting=reporting)
            print(json.dumps(rpt, indent=2, allow_nan=False))
            return rpt
        if reporting is not None:
            from .metrics.reporting.public import format_reporting_report
            rpt = self.full_report(scope=scope, reporting=reporting)
            print(format_reporting_report(rpt))
            return rpt
        rpt = self.full_report(trading_days=trading_days, scope=scope)
        print(format_metrics_report(rpt))
        return rpt

    def quick_plot(self, theme: str = "dark", figsize: tuple = (14, 6), scope: str = "auto", *, reporting=None,
                   view=None, preset=None, export=None):
        """
        Plot the completed result; explicit view='canonical' returns a domain
        Figure with optional preset/export, without re-running execution.
        """
        if view is not None or preset is not None or export is not None:
            from .viz.domain_api import plot_domain_result
            return plot_domain_result(self._require_result(),view=view,preset=preset,export=export,
                reporting=reporting,scope=scope,theme=theme,figsize=figsize)
        if self.config.metadata.get("financial_contract") == "native_currency_v1":
            raise ValueError("native-currency replay has no qualified performance-return plot; use full_report() and native financial tables")
        if reporting is not None:
            from .metrics.reporting.public import plot_completed_report
            return plot_completed_report(self._require_result(), reporting, scope=scope, theme=theme, figsize=figsize)
        from .viz import quick_plot as _quick_plot

        return _quick_plot(self._require_result(), theme=theme, figsize=figsize, scope=scope)

    def tearsheet(self, theme: str = "dark", benchmark=None, scope: str = "auto", *,
                  view=None, preset=None, export=None, figsize=None):
        """
        Render the full QuantBT tearsheet for the latest result.
        """
        if view is not None or preset is not None or export is not None:
            if benchmark is not None:
                raise ValueError("domain comparisons require canonical baseline data, not an unqualified benchmark Series")
            from .viz.domain_api import plot_domain_result
            return plot_domain_result(self._require_result(),view=view,preset=preset,export=export,
                scope=scope,theme=theme,figsize=figsize or (14,9))
        if self.config.metadata.get("financial_contract") == "native_currency_v1":
            raise ValueError("native-currency replay has no qualified performance-return tearsheet")
        from .viz import tearsheet as _tearsheet

        options = {} if figsize is None else {"figsize":figsize}
        return _tearsheet(self._require_result(), theme=theme, benchmark=benchmark, scope=scope,**options)

    def export_orders(self, path: Union[str, Path]) -> None:
        """
        Export latest event/Nautilus order report to CSV.

        Native event runs store order diagnostics in
        `result.metadata["order_report"]`; Nautilus runs store raw
        `orders_report`.
        """
        result = self._require_result()
        report = result.metadata.get("order_report")
        if report is None:
            report = result.metadata.get("orders_report")
        if report is None:
            raise RuntimeError("latest result does not contain an order report")
        report.to_csv(path)

    def export_fills(self, path: Union[str, Path]) -> None:
        """
        Export latest fills to CSV.

        Native event fills are converted from `result.fills`; Nautilus fills use
        the raw `fills_report` when available.
        """
        result = self._require_result()
        report = result.metadata.get("fills_report")
        if report is None:
            rows = [getattr(fill, "__dict__", dict(fill=fill)) for fill in getattr(result, "fills", ())]
            report = pd.DataFrame(rows)
        if report.empty:
            raise RuntimeError("latest result does not contain fills")
        report.to_csv(path, index=False)

    @property
    def metrics(self) -> Dict:
        """Return `full_report()` for the latest result."""
        return self.full_report()

    @property
    def latest_orders(self):
        """Return latest explicit/generated orders, or an empty tuple."""
        return getattr(self._require_result(), "orders", ())

    @property
    def fills(self):
        """Return latest fills, or an empty tuple for non-event results."""
        return getattr(self._require_result(), "fills", ())

    @property
    def order_report(self) -> pd.DataFrame:
        """Return latest order report, or an empty DataFrame."""
        return self._require_result().metadata.get("order_report", pd.DataFrame())

    @property
    def fills_report(self) -> pd.DataFrame:
        """Return latest fills report, or an empty DataFrame."""
        return self._require_result().metadata.get("fills_report", pd.DataFrame())

    @property
    def research_audit(self):
        """Return the optional immutable WFO research-audit artifact.

        The artifact exists only when ``research_retention`` or non-score
        ``financial_retention`` requested it.  Its DataFrame exports are cold
        path operations via ``artifact.legacy_exports()`` / ``to_pandas()``.
        """

        walk_forward = self._require_result().metadata.get("walk_forward", {})
        return walk_forward.get("research_audit") if isinstance(walk_forward, Mapping) else None

    def research_report(self, *, access, source_ref, **options):
        """Read witnessed WFO decisions on the cold path; defaults stay unchanged."""
        from .diagnostics import ResearchDecisionReport

        return ResearchDecisionReport.from_result(
            self._require_result(), access=access, source_ref=source_ref, **options
        )

    def nautilus_pct_equity_diagnostic(
        self,
        *,
        data,
        signal=None,
        signal_col: Optional[str] = None,
        native_fee_round_trip: Optional[float] = None,
        native_fee_one_way: Optional[float] = None,
        native_use_funding: Optional[bool] = None,
        native_slippage: Optional[float] = None,
    ) -> Dict:
        """
        Diagnose why a Nautilus `%_equity` validation run differs from native.

        This helper reports signal transition count, Nautilus order/fill count,
        fee/slippage/funding semantic differences, and exchange lot-size
        constraints. It is diagnostic-only and does not mutate the result.
        """
        from .reporting import build_nautilus_pct_equity_diagnostic

        frame, _, sig = _normalize_single_data(
            data=data,
            signal=signal,
            signal_col=signal_col,
            datetime_index=None,
        )
        return build_nautilus_pct_equity_diagnostic(
            self._require_result(),
            data=frame,
            signal=sig,
            native_fee_round_trip=native_fee_round_trip,
            native_fee_one_way=native_fee_one_way,
            native_use_funding=native_use_funding,
            native_slippage=native_slippage,
        )

    def _run_options(
        self,
        chain,
        instruments,
        packages,
        strategy_run,
        underlying,
        hedge_policy,
        net_option_delta,
        settlement_events,
        conversion_rates,
        prepared_cache,
    ):
        if chain is None:
            raise ValueError("options endpoint requires chain=option_chain_dataframe or data=option_chain_dataframe")
        if instruments is None:
            instruments = self.config.instruments
        if instruments is None:
            raise ValueError("options endpoint requires instruments=OptionInstrumentRegistry/list/mapping")
        config = self.config.option_config
        from .options.endpoint_validation import validate_option_endpoint
        validate_option_endpoint(self.config)
        if config is None:
            config = NativeOptionConfig(
                account=self.config.account,
                execution=self.config.execution,
                option_execution=OptionExecutionConfig(fee_rate=self.config.v2_fee_rate),
                margin=OptionMarginConfig(),
                metadata=dict(self.config.metadata),
            )
        self.engine = OptionBacktestEngine(
            chain=chain,
            instruments=instruments,
            packages=packages or (),
            strategy_run=strategy_run,
            underlying=underlying,
            hedge_policy=hedge_policy,
            net_option_delta=net_option_delta,
            config=config,
            settlement_events=settlement_events or (),
            conversion_rates=conversion_rates,
            prepared_cache=prepared_cache,
        )
        self._store_result(self.engine.result)
        return self.result

    def _run_intrabar_bracket_reference(self, data, signal, signal_col, datetime_index, symbols, intent, intent_cols, session_tape=None, funding_event_timestamps=None, funding_event_rates=None):
        tape, intent, symbol = self._prepare_intrabar_run(data, signal, signal_col, datetime_index, symbols, intent, intent_cols, funding_event_timestamps, funding_event_rates)
        contract = _execution_contract_from_config(self.config)
        session_policy = _session_policy_from_config(self.config)
        if session_policy is not None and session_tape is None:
            raise ValueError("session_tape is required when session_policy is configured")
        oracle = run_intrabar_reference(
            tape=tape,
            intent=intent,
            account=self.config.account,
            contract=contract,
            fee_rate=self.config.v2_fee_rate,
            slippage_rate=float(self.config.execution.slippage_rate),
            contract_size=_scalar_for_symbol(self.config.contract_size, symbol),
            session_policy=session_policy,
            session_tape=session_tape,
            **self._intrabar_execution_kwargs(symbol),
        )
        idx = oracle.equity.index
        returns = oracle.equity.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0)
        diagnostics = pd.DataFrame(
            {
                "average_entry": oracle.average_entry,
                "active_stop": oracle.active_stop,
                "active_take_profit": oracle.active_take_profit,
                "event_flags": oracle.event_flags,
                "fees": oracle.fees,
                "funding": oracle.funding,
            },
            index=idx,
        )
        metadata = {
            **oracle.metadata,
            "backend": "intrabar_reference",
            "backend_alias": "intrabar_bracket_reference",
            "engine_id": "intrabar_reference_v1",
            "input_mode": "intrabar_intent",
            "symbol": symbol,
            "validation_certificate": asdict(tape.validation_certificate),
            "strict_market_tape": True,
            "phase": "31B_python_reference_oracle",
            "fills_report": _intrabar_fills_to_frame(oracle.fills),
            "positions_report": pd.DataFrame({f"Position_{symbol}": oracle.position}, index=idx),
        }
        result = BacktestResultV2(
            equity=oracle.equity,
            returns=returns,
            positions=pd.DataFrame({f"Position_{symbol}": oracle.position.to_numpy(dtype=float)}, index=idx),
            closes=pd.DataFrame({f"Close_{symbol}": tape.closes[:, 0]}, index=idx),
            symbols=[symbol],
            initial_capital=float(self.config.account.initial_capital),
            leverage=float(self.config.account.leverage),
            liquidated=bool(oracle.liquidated),
            liquidation_bar=int(oracle.liquidation_bar),
            fills=oracle.fills,
            fees=oracle.fees,
            funding=oracle.funding,
            diagnostics=diagnostics,
            metadata=metadata,
        )
        self.engine = oracle
        if self.config.report_level == "audit":
            from .backends.bar_outcome_binding import attach_intrabar_result
            attach_intrabar_result(result, engine=oracle, tape=tape, account=self.config.account,
                backend="reference", multiplier=_scalar_for_symbol(self.config.contract_size, symbol))
        self._store_result(result)
        return self.result

    def _run_intrabar_bracket_fast(self, data, signal, signal_col, datetime_index, symbols, intent, intent_cols, session_tape=None, funding_event_timestamps=None, funding_event_rates=None):
        tape, intent, symbol = self._prepare_intrabar_run(data, signal, signal_col, datetime_index, symbols, intent, intent_cols, funding_event_timestamps, funding_event_rates)
        contract = _execution_contract_from_config(self.config)
        session_policy = _session_policy_from_config(self.config)
        if session_policy is not None and session_tape is None:
            raise ValueError("session_tape is required when session_policy is configured")
        if session_policy is None and session_tape is not None:
            raise ValueError("session_policy is required when session_tape is supplied")
        kwargs = {
            "tape": tape,
            "intent": intent,
            "account": self.config.account,
            "contract": contract,
            "fee_rate": self.config.v2_fee_rate,
            "slippage_rate": float(self.config.execution.slippage_rate),
            "contract_size": _scalar_for_symbol(self.config.contract_size, symbol),
            **self._intrabar_execution_kwargs(symbol),
            "report_level": self.config.report_level,
        }
        if session_policy is not None:
            kernel = run_intrabar_session_kernel(
                **kwargs,
                session_policy=session_policy,
                session_tape=session_tape,
            )
        else:
            kernel = run_intrabar_kernel(**kwargs)
        idx = kernel.equity.index
        returns = kernel.equity.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0)
        diagnostics = pd.DataFrame(
            {
                "average_entry": kernel.average_entry,
                "active_stop": kernel.active_stop,
                "active_take_profit": kernel.active_take_profit,
                "event_flags": kernel.event_flags,
                "initial_margin": kernel.initial_margin,
                "maintenance_margin": kernel.maintenance_margin,
                "fees": kernel.fees,
                "funding": kernel.funding,
            },
            index=idx,
        )
        metadata = {
            **kernel.metadata,
            "input_mode": "intrabar_intent",
            "symbol": symbol,
            "phase": "31C_numba_intrabar_kernel",
            "fills_report": kernel.fills_report,
            "positions_report": pd.DataFrame({f"Position_{symbol}": kernel.position}, index=idx),
        }
        result = BacktestResultV2(
            equity=kernel.equity,
            returns=returns,
            positions=pd.DataFrame({f"Position_{symbol}": kernel.position.to_numpy(dtype=float)}, index=idx),
            closes=pd.DataFrame({f"Close_{symbol}": tape.closes[:, 0]}, index=idx),
            symbols=[symbol],
            initial_capital=float(self.config.account.initial_capital),
            leverage=float(self.config.account.leverage),
            liquidated=bool(kernel.liquidated),
            liquidation_bar=int(kernel.liquidation_bar),
            fills=kernel.fills,
            fees=kernel.fees,
            funding=kernel.funding,
            margin=diagnostics[["initial_margin", "maintenance_margin"]],
            diagnostics=diagnostics,
            metadata=metadata,
        )
        self.engine = kernel
        if self.config.report_level == "audit":
            from .backends.bar_outcome_binding import attach_intrabar_result
            attach_intrabar_result(result, engine=kernel, tape=tape, account=self.config.account,
                backend="numba", multiplier=_scalar_for_symbol(self.config.contract_size, symbol))
        self._store_result(result)
        return self.result

    def _run_intrabar_bracket_rust(self, data, signal, signal_col, datetime_index, symbols, intent, intent_cols, session_tape=None, funding_event_timestamps=None, funding_event_rates=None):
        tape, intent, symbol = self._prepare_intrabar_run(
            data,
            signal,
            signal_col,
            datetime_index,
            symbols,
            intent,
            intent_cols,
            funding_event_timestamps,
            funding_event_rates,
        )
        contract = _execution_contract_from_config(self.config)
        session_policy = _session_policy_from_config(self.config)
        if session_policy is not None and session_tape is None:
            raise ValueError("session_tape is required when session_policy is configured")
        if session_policy is None and session_tape is not None:
            raise ValueError("session_policy is required when session_tape is supplied")
        cache = getattr(self, "_rust_intrabar_preparation", None)
        if cache is None:
            from .preparation.native_execution import NativeExecutionPreparationCache

            cache = NativeExecutionPreparationCache()
            self._rust_intrabar_preparation = cache
        kernel = run_rust_intrabar_kernel(
            tape=tape,
            intent=intent,
            account=self.config.account,
            contract=contract,
            fee_rate=self.config.v2_fee_rate,
            slippage_rate=float(self.config.execution.slippage_rate),
            contract_size=_scalar_for_symbol(self.config.contract_size, symbol),
            session_policy=session_policy,
            session_tape=session_tape,
            report_level=self.config.report_level,
            native_preparation_cache=cache,
            audit_detail_limit=self.config.metadata.get("intrabar_audit_detail_limit"),
            **self._intrabar_execution_kwargs(symbol),
        )
        idx = kernel.equity.index
        returns = kernel.equity.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0)
        diagnostics = pd.DataFrame(
            {
                "average_entry": kernel.average_entry,
                "active_stop": kernel.active_stop,
                "active_take_profit": kernel.active_take_profit,
                "event_flags": kernel.event_flags,
                "initial_margin": kernel.initial_margin,
                "maintenance_margin": kernel.maintenance_margin,
                "fees": kernel.fees,
                "funding": kernel.funding,
            },
            index=idx,
        )
        metadata = {
            **kernel.metadata,
            "input_mode": "intrabar_intent",
            "symbol": symbol,
            "phase": "69_rust_intrabar_authority",
            "fills_report": kernel.fills_report,
            "positions_report": pd.DataFrame({f"Position_{symbol}": kernel.position}, index=idx),
        }
        result = BacktestResultV2(
            equity=kernel.equity,
            returns=returns,
            positions=pd.DataFrame({f"Position_{symbol}": kernel.position.to_numpy(dtype=float)}, index=idx),
            closes=pd.DataFrame({f"Close_{symbol}": tape.closes[:, 0]}, index=idx),
            symbols=[symbol],
            initial_capital=float(self.config.account.initial_capital),
            leverage=float(self.config.account.leverage),
            liquidated=bool(kernel.liquidated),
            liquidation_bar=int(kernel.liquidation_bar),
            fills=kernel.fills,
            fees=kernel.fees,
            funding=kernel.funding,
            margin=diagnostics[["initial_margin", "maintenance_margin"]],
            diagnostics=diagnostics,
            metadata=metadata,
        )
        self.engine = kernel
        self._store_result(result)
        return self.result

    def _run_fill_replay(self, data, datetime_index, symbols, fill_replay, funding_replay=None):
        if fill_replay is None:
            raise ValueError("fill_replay endpoint requires fill_replay=FillReplayTape or DataFrame")
        symbol_list = list(symbols or self.config.symbols or ["DEFAULT"])
        backend = str(self.config.metadata.get("fill_replay_accounting_backend", "numba_v1")).lower().strip()
        if backend == "rust_v2":
            return self._run_fill_replay_v2(
                data=data,
                datetime_index=datetime_index,
                symbols=symbol_list,
                fill_replay=fill_replay,
                funding_replay=funding_replay,
            )
        if backend != "numba_v1":
            raise ValueError(f"unsupported fill replay accounting backend {backend!r}")
        if funding_replay is not None:
            raise ValueError("funding_replay requires accounting_backend='rust_v2'")
        if len(symbol_list) != 1:
            raise ValueError("fill_replay numba_v1 currently supports exactly one symbol")
        symbol = symbol_list[0]
        tape = prepare_market_tape(
            data=data,
            datetime_index=datetime_index,
            symbols=symbol_list,
            funding_rate=self.config.funding_rate,
            use_funding=False,
            validation_mode="strict",
            source_timezone=self.config.metadata.get("source_timezone"),
            bar_timestamp_semantics=str(self.config.metadata.get("bar_timestamp_semantics", "close")),
        )
        if isinstance(fill_replay, FillReplayTape):
            fill_tape = fill_replay
        elif isinstance(fill_replay, pd.DataFrame):
            fill_tape = FillReplayTape.from_frame(
                fill_replay,
                fee_rate=self.config.v2_fee_rate,
                contract_size=_scalar_for_symbol(self.config.contract_size, symbol),
            )
        else:
            raise TypeError("fill_replay must be a FillReplayTape or pandas DataFrame")
        replay = run_fill_replay_kernel(
            tape=tape,
            fill_tape=fill_tape,
            account=self.config.account,
            contract_size=_scalar_for_symbol(self.config.contract_size, symbol),
        )
        idx = replay.equity.index
        returns = replay.equity.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0)
        metadata = {
            **replay.metadata,
            "symbol": symbol,
            "phase": "31C_fill_replay_kernel",
            "fills_report": fill_replay.copy() if isinstance(fill_replay, pd.DataFrame) else pd.DataFrame(),
        }
        result = BacktestResultV2(
            equity=replay.equity,
            returns=returns,
            positions=pd.DataFrame({f"Position_{symbol}": replay.position.to_numpy(dtype=float)}, index=idx),
            closes=pd.DataFrame({f"Close_{symbol}": tape.closes[:, 0]}, index=idx),
            symbols=[symbol],
            initial_capital=float(self.config.account.initial_capital),
            leverage=float(self.config.account.leverage),
            fees=replay.fees,
            diagnostics=pd.DataFrame({"event_flags": replay.event_flags, "fees": replay.fees}, index=idx),
            metadata=metadata,
        )
        self.engine = replay
        self._store_result(result)
        return self.result

    def _run_fill_replay_v2(self, data, datetime_index, symbols, fill_replay, funding_replay):
        semantics = str(self.config.metadata.get("bar_timestamp_semantics", "close")).lower().strip()
        open_labeled = semantics == "open"
        if open_labeled and datetime_index is None:
            raise NotImplementedError(
                "fill_replay rust_v2 requires close-timestamp bars or an explicit close datetime_index"
            )
        if open_labeled and isinstance(data, PreparedMarketTape) and np.any(data.funding_event_mask):
            raise ValueError("open-labeled replay requires funding_replay at the declared close boundaries")
        source_timezone = self.config.metadata.get("source_timezone")
        tape = prepare_market_tape(
            data=data,
            datetime_index=None if open_labeled else datetime_index,
            symbols=symbols,
            funding_rate=0.0,
            use_funding=False,
            validation_mode="strict",
            source_timezone=source_timezone,
            bar_timestamp_semantics=semantics,
        )
        clock_metadata = {}
        if open_labeled:
            from .core.market_tape import bind_replay_close_axis

            source_signature = tape.signature
            tape = bind_replay_close_axis(tape, datetime_index, source_timezone=source_timezone)
            clock_metadata = {
                "bar_timestamp_semantics": "close",
                "fill_replay_clock_normalization_v1": {
                    "source_bar_timestamp_semantics": "open",
                    "source_signature": source_signature,
                    "canonical_close_signature": tape.signature,
                    "row_order": "unchanged",
                },
            }
        contract_sizes = [_scalar_for_symbol(self.config.contract_size, symbol) for symbol in tape.symbols]
        if isinstance(fill_replay, FillReplayTapeV2):
            fill_tape = fill_replay
        elif isinstance(fill_replay, FillReplayTape):
            fill_tape = FillReplayTapeV2.from_legacy(fill_replay, symbols=tape.symbols)
        elif isinstance(fill_replay, pd.DataFrame):
            fill_tape = FillReplayTapeV2.from_frame(
                fill_replay,
                symbols=tape.symbols,
                contract_sizes=contract_sizes,
                fee_rate=self.config.v2_fee_rate,
            )
        else:
            raise TypeError("fill_replay must be a FillReplayTapeV2, FillReplayTape, or pandas DataFrame")
        if funding_replay is None:
            funding_tape = FundingReplayTapeV2.empty()
        elif isinstance(funding_replay, FundingReplayTapeV2):
            funding_tape = funding_replay
        elif isinstance(funding_replay, pd.DataFrame):
            funding_tape = FundingReplayTapeV2.from_frame(funding_replay, symbols=tape.symbols)
        else:
            raise TypeError("funding_replay must be a FundingReplayTapeV2 or pandas DataFrame")
        report_level = str(self.config.report_level).lower().strip()
        profile_map = {
            "minimal": "compact",
            "standard": "compact",
            "full": "audit",
            "audit": "audit",
        }
        if report_level not in profile_map:
            raise ValueError("FillReplay rust_v2 report_level must be minimal, standard, full, or audit")
        replay = run_fill_replay_v2_native(
            tape=tape,
            fills=fill_tape,
            funding=funding_tape,
            account=self.config.account,
            contract_sizes=contract_sizes,
            leverages=[float(self.config.account.leverage)] * tape.n_symbols,
            funding_phase=str(self.config.metadata.get("fill_replay_funding_phase", "after_fills_at_close")),
            liquidation_fee_rate=float(self.config.metadata.get("fill_replay_liquidation_fee_rate", 0.0)),
            output_profile=profile_map[report_level],
            invariant_checks=bool(
                self.config.metadata.get("fill_replay_invariant_checks", profile_map[report_level] == "audit")
            ),
        )
        if replay.equity is None or replay.positions is None or replay.fees is None or replay.funding is None:
            raise RuntimeError("FillReplay rust_v2 endpoint requires a compact or audit result path")
        closes = pd.DataFrame(
            {f"Close_{symbol}": tape.closes[:, column] for column, symbol in enumerate(tape.symbols)},
            index=replay.equity.index,
        )
        metadata = {
            **dict(self.config.metadata),
            **dict(replay.metadata),
            **clock_metadata,
            "symbol": tape.symbols[0] if len(tape.symbols) == 1 else None,
            "symbols": list(tape.symbols),
            "phase": "59_linear_accounting_fill_replay_v2",
            "fill_replay_profile": replay.profile,
            "fills_report": fill_tape.to_frame(tape.symbols),
            "funding_report": funding_tape.to_frame(tape.symbols),
            "canonical_trace_v2": replay.canonical_trace,
        }
        result = BacktestResultV2(
            equity=replay.equity,
            returns=replay.equity.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0),
            positions=replay.positions,
            closes=closes,
            symbols=list(tape.symbols),
            initial_capital=float(self.config.account.initial_capital),
            leverage=float(self.config.account.leverage),
            liquidated=bool(replay.score["liquidated"]),
            liquidation_bar=replay.metadata["liquidation_bar"],
            fees=replay.fees,
            funding=replay.funding,
            margin=replay.margin if replay.margin is not None else pd.DataFrame(index=replay.equity.index),
            diagnostics=replay.diagnostics if replay.diagnostics is not None else pd.DataFrame(index=replay.equity.index),
            metadata=metadata,
        )
        self.engine = replay
        self._store_result(result)
        return self.result

    def _prepare_intrabar_run(self, data, signal, signal_col, datetime_index, symbols, intent, intent_cols, funding_event_timestamps=None, funding_event_rates=None):
        symbol_list = list(symbols or self.config.symbols or ["DEFAULT"])
        if len(symbol_list) != 1:
            raise ValueError(f"{self.config.mode} currently supports exactly one symbol")
        symbol = symbol_list[0]
        tape = prepare_market_tape(
            data=data,
            datetime_index=datetime_index,
            symbols=symbol_list,
            funding_rate=self.config.funding_rate,
            funding_event_timestamps=funding_event_timestamps,
            funding_event_rates=funding_event_rates,
            use_funding=self.config.use_funding,
            validation_mode="strict",
            missing_funding_policy=str(self.config.metadata.get("missing_funding_policy", "raise")),
            source_timezone=self.config.metadata.get("source_timezone"),
            bar_timestamp_semantics=str(self.config.metadata.get("bar_timestamp_semantics", "close")),
        )
        lookup_frame = None if isinstance(data, PreparedMarketTape) else _strict_lookup_frame(data, datetime_index, source_timezone=self.config.metadata.get("source_timezone"))
        if intent is None:
            level_mode = IntrabarLevelMode(str(self.config.metadata.get("intrabar_level_mode", IntrabarLevelMode.PERCENT_DISTANCE.value)))
            intent = _intrabar_intent_from_endpoint_input(
                frame=lookup_frame,
                index=pd.DatetimeIndex(pd.to_datetime(tape.timestamps_ns, utc=True)),
                signal=signal,
                signal_col=signal_col,
                intent_cols=intent_cols or {},
                level_mode=level_mode,
            )
        return tape, intent, symbol

    def _intrabar_execution_kwargs(self, symbol: str) -> Dict:
        constraints = build_quantity_constraints(
            [symbol],
            instruments=self.config.instruments,
            qty_step=self.config.qty_step,
            lot_size=self.config.lot_size,
            slot_size=self.config.slot_size,
            min_qty=self.config.min_qty,
            min_notional=self.config.min_notional,
        )
        sizing_mode = IntrabarSizingMode(str(self.config.metadata.get("intrabar_sizing_mode", IntrabarSizingMode.UNITS.value)))
        fixed_notional = float(self.config.metadata.get("fixed_notional", self.config.alloc_per_trade if not isinstance(self.config.alloc_per_trade, dict) else self.config.alloc_per_trade.get(symbol, 0.0)))
        equity_fraction = float(self.config.metadata.get("equity_fraction", self.config.alloc_per_trade if not isinstance(self.config.alloc_per_trade, dict) else self.config.alloc_per_trade.get(symbol, 0.0)))
        risk_fraction = float(self.config.metadata.get("risk_fraction", 0.0))
        return {
            "sizing_mode": sizing_mode,
            "fixed_notional": fixed_notional,
            "equity_fraction": equity_fraction,
            "risk_fraction": risk_fraction,
            "qty_step": float(constraints.qty_step[0]),
            "min_qty": float(constraints.min_qty[0]),
            "min_notional": float(constraints.min_notional[0]),
            "tick_size": _tick_size_for_symbol(self.config.instruments, symbol, self.config.metadata.get("tick_size", 0.0)),
        }

    def _run_single(self, data, signal, signal_col, datetime_index, symbols):
        frame, idx, sig = _normalize_single_data(data=data, signal=signal, signal_col=signal_col, datetime_index=datetime_index)
        backend = _resolve_backend(self.config)
        markers = _warn_target_intrabar_columns(frame) if backend == "native_vectorized" else []
        symbol_list = list(symbols or self.config.symbols or ["DEFAULT"])
        if len(symbol_list) != 1:
            raise ValueError(f"{self.config.mode} requires exactly one symbol")
        if (
            self.config.mode.lower().strip() == "pct_equity"
            and str(self.config.target_runtime).lower().strip() == "rust"
        ):
            result = self._run_pct_equity_transition_native(
                frame=frame,
                idx=idx,
                signal=sig,
                symbols=symbol_list,
            )
            self._store_result(result)
            return self.result
        if backend in {"native_vectorized", "legacy"}:
            _validate_single_target_signal(sig.to_numpy(dtype=np.float64))
        if backend == "legacy":
            validate_gross_cross_account(self.config.account)
            config = _bind_legacy_single_inputs(self.config, str(symbol_list[0]))
            self.engine = BacktestEngine(
                Datetime=idx,
                Position=sig,
                Close=frame["close"],
                High=frame.get("high"),
                Low=frame.get("low"),
                fee=config.fee,
                use_pyramiding=config.use_pyramiding,
                initial_capital=config.account.initial_capital,
                leverage=config.account.leverage,
                maintenance_ratio=config.account.maintenance_ratio,
                contract_size=config.contract_size,
                use_funding_rate=config.use_funding,
                funding_rate=config.funding_rate,
                alloc_per_trade=config.alloc_per_trade,
                hedge_type=config.sizing,
                slippage=config.slippage,
                symbols=None,
                instruments=config.instruments,
                qty_step=config.qty_step,
                lot_size=config.lot_size,
                slot_size=config.slot_size,
                min_qty=config.min_qty,
                min_notional=config.min_notional,
                **config.dca_kwargs,
            )
            self._store_result(self.engine.result)
            return self.result

        self.engine = BacktestEngineV2(
            data=frame,
            signals=sig,
            symbols=symbol_list,
            backend=backend,
            native_backend=self.config.native_backend,
            backend_policy=self.config.backend_policy,
            native_static_abi=self.config.native_static_abi,
            native_order_ambiguity_capture_limit=self.config.native_order_ambiguity_capture_limit,
            target_runtime=self.config.target_runtime,
            account=self.config.account,
            execution=self.config.execution,
            fee_rate=self.config.v2_fee_rate,
            use_funding=self.config.use_funding,
            funding_rate=self.config.funding_rate,
            alloc_per_trade=self.config.alloc_per_trade,
            hedge_type=self.config.sizing,
            use_pyramiding=self.config.use_pyramiding,
            contract_size=self.config.contract_size,
            nautilus_config=self.config.nautilus_config,
            instruments=self.config.instruments,
            qty_step=self.config.qty_step,
            lot_size=self.config.lot_size,
            slot_size=self.config.slot_size,
            min_qty=self.config.min_qty,
            min_notional=self.config.min_notional,
            report_level=self.config.report_level,
            audit_sink=self.config.audit_sink,
            audit_sink_path=self.config.audit_sink_path,
            reactive_kernel_mode=self.config.reactive_kernel_mode,
            audit_mode=self.config.audit_mode,
            oracle_sample_rate=self.config.oracle_sample_rate,
            oracle_sample_seed=self.config.oracle_sample_seed,
            runtime_budget=self.config.runtime_budget,
            shadow_evidence_dir=self.config.shadow_evidence_dir,
        )
        if backend == "native_vectorized" and markers:
            self.engine.result.metadata["intrabar_misuse_markers"] = markers
            self.engine.result.metadata["certification_status"] = "uncertified_intrabar_columns_on_close_target"
        self._store_result(self.engine.result)
        return self.result

    def _run_pct_equity_transition_native(
        self,
        *,
        frame: pd.DataFrame,
        idx: pd.DatetimeIndex,
        signal: pd.Series,
        symbols: Sequence[str],
    ) -> BacktestResultV2:
        """Execute the frozen legacy `%_equity` transition contract in Rust.

        This is deliberately narrow and explicit.  The historical endpoint
        still defaults to the Numba/legacy implementation; callers request
        this route with ``target_runtime='rust'``.  Rust owns the accepted
        unit/account trace. Public positions expose accepted contract units;
        processed requested weights remain explicit compatibility metadata.
        """

        symbol_list = list(symbols)
        if len(symbol_list) != 1:
            raise NotImplementedError(
                "rust pct_equity_transition currently certifies one canonical symbol; "
                "use the legacy pct_equity endpoint for multi-symbol compatibility"
            )
        requested_symbol = str(symbol_list[0])
        # Retain the historical result column while using the declared
        # instrument to bind symbol-keyed inputs.
        symbol = "DEFAULT"
        config = _bind_legacy_single_inputs(self.config, requested_symbol)
        raw_signal = pd.to_numeric(signal, errors="raise").astype(float)
        _validate_single_target_signal(raw_signal.to_numpy(dtype=np.float64))
        if not bool(config.use_pyramiding):
            raw_signal = pd.Series(np.sign(raw_signal.to_numpy(dtype=np.float64)), index=idx, dtype=float)

        execution = _resolve_pct_equity_execution(config)

        self.engine = NativeVectorizedBackend(
            NativeVectorizedConfig(
                account=config.account,
                execution=execution,
                fee_rate=config.v2_fee_rate,
                use_funding=bool(config.use_funding),
                target_runtime="rust",
            )
        )
        result = self.engine.run_pct_equity_transition_targets(
            datetime_index=idx,
            target_weights={symbol: raw_signal},
            closes={symbol: frame["close"]},
            highs={symbol: frame.get("high", frame["close"])},
            lows={symbol: frame.get("low", frame["close"])},
            funding_rate=config.funding_rate,
            contract_size=config.contract_size,
            leverage=config.account.leverage,
            fee_rate=config.v2_fee_rate,
            symbols=[symbol],
            instruments=config.instruments,
            qty_step=config.qty_step,
            lot_size=config.lot_size,
            slot_size=config.slot_size,
            min_qty=config.min_qty,
            min_notional=config.min_notional,
            equity_fraction=_pct_equity_fractions(config.alloc_per_trade),
        )
        accepted_positions = result.positions.copy(deep=True)
        requested_positions = pd.DataFrame(
            {f"Position_{symbol}": raw_signal.to_numpy(dtype=np.float64)}, index=idx
        )
        result.metadata.update(
            {
                "target_runtime": "rust_pct_equity_transition_v1",
                "positions_semantics": "accepted_contract_units",
                "legacy_requested_positions_report": requested_positions,
                "canonical_one_way_fee_rate": float(self.config.v2_fee_rate),
                "legacy_slippage_rate": float(self.config.slippage),
                "canonical_slippage_rate": float(execution.slippage_rate),
                "pct_equity_transition": {
                    "contract": "pct_equity_transition_v1",
                    "requested_authority": "rust",
                    "resolved_authority": "rust",
                    "first_bar_policy": "processed_signal[0]_not_executed",
                    "sizing_policy": "live_equity_on_processed_signal_transition_only",
                    "drift_rebalance": False,
                    "rejection_retry_policy": "no_retry_until_processed_signal_changes",
                    "public_position_surface": "accepted_contract_units",
                    "requested_position_surface": "metadata.legacy_requested_positions_report",
                    "accepted_position_surface": "metadata.pct_equity_transition.accepted_positions",
                    "legacy_symbol_surface": symbol,
                    "resolved_input_symbol": symbol if config is self.config else requested_symbol,
                    "requested_symbol_ignored_for_legacy_compatibility": (
                        requested_symbol if config is self.config else None
                    ),
                    "accepted_positions": accepted_positions,
                },
            }
        )
        return result

    def _run_orders(
        self,
        data,
        orders,
        order_commands,
        datetime_index,
        symbols,
        prepared_market: Optional[PreparedMarketHandleV2] = None,
        prepared_instruments: Optional[InstrumentRegistryV2] = None,
        calendar_contract: str = "legacy_v1",
    ):
        if orders is None and order_commands is None:
            raise ValueError("orders endpoint requires orders=[OrderIntent(...)] or order_commands=[OrderCommand(...)]")
        from .core.causal_order_tape import CausalOrderTapeV1
        from .core.event_chronology_contract import ChronologicalOHLCV1

        chronology = self.config.execution_contract
        provenance = None
        if type(order_commands) is CausalOrderTapeV1:
            if orders is not None or datetime_index is not None or prepared_market is not None:
                raise ValueError("causal producer tape owns its explicit V4 market and command inputs")
            symbols = tuple(symbols or self.config.symbols or (tuple(data) if isinstance(data, dict) else ("asset",)))
            data, order_commands, provenance = order_commands.bind(data, chronology, symbols)
        elif type(chronology) is ChronologicalOHLCV1 and order_commands is not None:
            provenance = dict(schema="quantbt.v4-static-producer-tape.v1", source="caller_supplied")
        for rows in (orders, order_commands):
            if rows is not None:
                for row in rows:
                    row._validate_numeric_fields()
        if prepared_market is not None:
            prepared_market.require_open()
            symbols = list(symbols or self.config.symbols or prepared_market.symbols)
            idx = prepared_market.datetime_index
            if datetime_index is not None and not _ensure_utc_index(datetime_index).as_unit("ns").equals(idx):
                raise ValueError("datetime_index must match the prepared market calendar")
            frame = data
        elif isinstance(chronology, ChronologicalOHLCV1):
            frame, idx = data, datetime_index
            symbols = list(symbols or self.config.symbols or (tuple(data) if isinstance(data, dict) else ("asset",)))
        elif isinstance(data, dict):
            # Preserve each instrument's actual OHLCV; do not duplicate one
            # DataFrame across delivery/perpetual legs.
            symbols = list(symbols or self.config.symbols or data)
            idx = _ensure_utc_index(datetime_index if datetime_index is not None else data[symbols[0]].index)
            if set(data) != set(symbols) or any(
                not isinstance(data[s], pd.DataFrame) or not data[s].index.equals(idx)
                or not {"open", "high", "low", "close"}.issubset(data[s]) for s in symbols
            ):
                raise ValueError("orders require one exact OHLCV calendar and fixed instrument universe")
            frame = data
        else:
            frame, idx, _ = _normalize_single_data(
                data=data,
                signal=pd.Series(0.0, index=_infer_index(data, datetime_index)),
                signal_col=None,
                datetime_index=datetime_index,
            )
        backend = _resolve_backend(self.config)
        event_version = str(self.config.event_engine_version).lower().strip()
        from .core.nautilus_liquidity import is_native_candle_profile
        if backend == "nautilus":
            _require_no_nautilus_close_funding(self.config, data, "orders")
        if backend=='nautilus' and is_native_candle_profile(self.config.execution_contract):
            from .adapters.nautilus.package_admission import require_native_quantity_rules_for_explicit_orders

            values=list(symbols or self.config.symbols or ['asset'])
            require_native_quantity_rules_for_explicit_orders(self._nautilus_package_quantity_rules(values) is not None)
            result=self._run_nautilus_package_orders(data=frame if isinstance(frame,dict) else {values[0]:frame},
                orders=order_commands if order_commands is not None else orders,symbols=values,
                params={"nautilus_funding_policy": "no_funding_postings"})
            self._store_result(result)
            return self.result
        if order_commands is not None:
            event_version = "v2"
        self.engine = BacktestEngineV2(
            data=frame,
            datetime_index=idx if isinstance(chronology, ChronologicalOHLCV1) and prepared_market is None else None,
            symbols=list(symbols or self.config.symbols or ["asset"]),
            backend=backend,
            native_backend=self.config.native_backend,
            backend_policy=self.config.backend_policy,
            native_static_abi=self.config.native_static_abi,
            native_order_ambiguity_capture_limit=self.config.native_order_ambiguity_capture_limit,
            orders=orders,
            order_commands=order_commands,
            event_engine_version=event_version,
            execution_contract=self.config.execution_contract,
            account=self.config.account,
            execution=self.config.execution,
            fee_rate=self.config.v2_fee_rate,
            use_funding=self.config.use_funding,
            funding_rate=self.config.funding_rate,
            contract_size=self.config.contract_size,
            instruments=self.config.instruments,
            qty_step=self.config.qty_step,
            lot_size=self.config.lot_size,
            slot_size=self.config.slot_size,
            min_qty=self.config.min_qty,
            min_notional=self.config.min_notional,
            report_level=self.config.report_level,
            audit_sink=self.config.audit_sink,
            audit_sink_path=self.config.audit_sink_path,
            reactive_kernel_mode=self.config.reactive_kernel_mode,
            audit_mode=self.config.audit_mode,
            oracle_sample_rate=self.config.oracle_sample_rate,
            oracle_sample_seed=self.config.oracle_sample_seed,
            runtime_budget=self.config.runtime_budget,
            shadow_evidence_dir=self.config.shadow_evidence_dir,
            prepared_market=prepared_market,
            prepared_instruments=prepared_instruments,
            calendar_contract=calendar_contract,
        )
        self._store_result(self.engine.result)
        if provenance is not None:
            self.result.metadata["chronological_static_tape_provenance_v1"] = provenance
        return self.result

    def _run_native_event_strategy(self, data, strategy, datetime_index, symbols):
        if strategy is None:
            raise ValueError("native_event_strategy endpoint requires strategy=...")
        from .core.event_chronology_contract import ChronologicalOHLCV1

        chronology = isinstance(self.config.execution_contract, ChronologicalOHLCV1)
        if chronology:
            frame = data
        else:
            frame, _, _ = _normalize_single_data(
                data=data,
                signal=pd.Series(0.0, index=_infer_index(data, datetime_index)),
                signal_col=None,
                datetime_index=datetime_index,
            )
        symbol_list = list(symbols or self.config.symbols or (tuple(data) if chronology and isinstance(data, dict) else ("asset",)))
        self.engine = BacktestEngineV2(
            data=frame,
            datetime_index=datetime_index if chronology else None,
            symbols=symbol_list,
            backend="native_event",
            native_backend=self.config.native_backend,
            backend_policy=self.config.backend_policy,
            native_static_abi=self.config.native_static_abi,
            native_order_ambiguity_capture_limit=self.config.native_order_ambiguity_capture_limit,
            strategy=strategy,
            event_engine_version="v2",
            execution_contract=self.config.execution_contract,
            reactive_execution_mode=self.config.reactive_execution_mode,
            reactive_runtime=self.config.reactive_runtime,
            reactive_gil_policy=self.config.reactive_gil_policy,
            account=self.config.account,
            execution=self.config.execution,
            fee_rate=self.config.v2_fee_rate,
            use_funding=self.config.use_funding,
            funding_rate=self.config.funding_rate,
            contract_size=self.config.contract_size,
            instruments=self.config.instruments,
            qty_step=self.config.qty_step,
            lot_size=self.config.lot_size,
            slot_size=self.config.slot_size,
            min_qty=self.config.min_qty,
            min_notional=self.config.min_notional,
            report_level=self.config.report_level,
            audit_sink=self.config.audit_sink,
            audit_sink_path=self.config.audit_sink_path,
            reactive_kernel_mode=self.config.reactive_kernel_mode,
            audit_mode=self.config.audit_mode,
            oracle_sample_rate=self.config.oracle_sample_rate,
            oracle_sample_seed=self.config.oracle_sample_seed,
            runtime_budget=self.config.runtime_budget,
            shadow_evidence_dir=self.config.shadow_evidence_dir,
        )
        self._store_result(self.engine.result)
        return self.result

    def _run_structured_orders(self, data, datetime_index, symbols):
        spec = self.config.structured_order_spec
        if spec is None:
            raise ValueError(f"{self.config.mode} endpoint requires a structured order spec")
        from .core.event_chronology_contract import ChronologicalOHLCV1, chronological_market_frames
        from .core.nautilus_liquidity import is_native_candle_profile

        contract = self.config.execution_contract
        candle_profile = is_native_candle_profile(contract) or is_native_candle_profile(
            getattr(self.config.nautilus_config, "execution_profile", None)
        )
        if isinstance(contract, ChronologicalOHLCV1) or candle_profile:
            frame = chronological_market_frames(data, symbols=[spec.symbol], datetime_index=datetime_index)[spec.symbol]
        else:
            frame = _standardize_frame(data, datetime_index=datetime_index)
        symbol_list = list(symbols or self.config.symbols or [spec.symbol])
        if spec.symbol not in symbol_list:
            symbol_list = [spec.symbol]
        if isinstance(spec, DcaGridSpec):
            entry_open = frame["open"] if type(contract) is ChronologicalOHLCV1 or candle_profile else None
            plan = build_dca_grid_order_plan(spec, close=frame["close"], entry_open=entry_open)
        elif isinstance(spec, BracketOrderSpec):
            plan = build_bracket_order_plan(spec)
        else:
            raise TypeError(f"unsupported structured_order_spec={type(spec).__name__}")

        params = {
            "input_mode": plan.package_type,
            "structured_order_plan": plan,
            "structured_order_table": plan.order_table,
            "package_id": plan.package_id,
            "package_type": plan.package_type,
            "package_metadata": plan.metadata,
            "order_count_input": len(plan.orders),
        }
        if isinstance(spec, DcaGridSpec) and spec.cycle_policy == "static_legacy":
            params["retired_execution_model"] = "static_legacy"
        backend = _resolve_backend(self.config)
        if backend == "native_event":
            from .core.ohlcv_sequence_notice import structured_dca_protection_assumptions
            assumptions=structured_dca_protection_assumptions(spec)
            if assumptions is not None:
                assumptions["reference_price_source"] = plan.metadata["reference_price_source"]
                params['conditional_protection_assumptions_v1']=assumptions
            commands = order_intents_to_lifecycle_commands(plan.orders)
            self.engine = BacktestEngineV2(
                data=frame,
                symbols=[spec.symbol],
                backend="native_event",
                native_backend=self.config.native_backend,
                backend_policy=self.config.backend_policy,
                native_static_abi=self.config.native_static_abi,
                native_order_ambiguity_capture_limit=self.config.native_order_ambiguity_capture_limit,
                order_commands=commands,
                event_engine_version="v2",
                execution_contract=self.config.execution_contract,
                account=self.config.account,
                execution=self.config.execution,
                fee_rate=self.config.v2_fee_rate,
                use_funding=self.config.use_funding,
                funding_rate=self.config.funding_rate,
                contract_size=self.config.contract_size,
                instruments=self.config.instruments,
                qty_step=self.config.qty_step,
                lot_size=self.config.lot_size,
                slot_size=self.config.slot_size,
                min_qty=self.config.min_qty,
                min_notional=self.config.min_notional,
                report_level=self.config.report_level,
                audit_sink=self.config.audit_sink,
                audit_sink_path=self.config.audit_sink_path,
            )
            result = self.engine.result
            result.metadata.update(
                {
                    **params,
                    "engine": f"event_v2_{plan.package_type}",
                    "lifecycle_command_count": len(commands),
                    "lifecycle_commands": commands,
                }
            )
        elif backend == "nautilus":
            from .adapters.nautilus.package_admission import require_native_quantity_rules_for_explicit_orders

            _require_no_nautilus_close_funding(self.config, data, "orders")
            require_native_quantity_rules_for_explicit_orders(
                self._nautilus_package_quantity_rules([spec.symbol]) is not None
            )
            result = self._run_nautilus_package_orders(
                data={spec.symbol: frame},
                orders=plan.orders,
                symbols=[spec.symbol],
                params={**params, "nautilus_funding_policy": "no_funding_postings"},
            )
            result.metadata["engine"] = f"nautilus_{plan.package_type}"
        else:
            raise ValueError(f"structured order endpoints require backend='native_event' or 'nautilus', got {backend!r}")
        self._store_result(result)
        return self.result

    def _run_basket(self, data, signal, signal_col, basket, closes, highs, lows, datetime_index, symbols):
        spec = basket or self.config.basket
        if spec is None:
            raise ValueError("basket endpoint requires a BasketSpec")
        require_best_effort_basket_execution(spec)
        sig = signal if signal is not None else _signal_from_data(data, signal_col)
        if sig is None:
            raise ValueError("basket endpoint requires signal or signal_col")
        close_map, high_map, low_map, idx, symbol_list = _normalize_symbol_data(
            data=data,
            closes=closes,
            highs=highs,
            lows=lows,
            datetime_index=datetime_index,
            symbols=symbols,
            preserve_observations=True,
        )
        idx = validate_datetime(idx)
        backend = _resolve_backend(self.config)
        if backend == "nautilus":
            _require_no_nautilus_close_funding(self.config, data, "basket")
            frames, marks, volume_sources = _prepare_nautilus_close_bars(
                data if closes is None else None, close_map, high_map, low_map, symbol_list, idx,
            )
            plan = build_frozen_basket_orders(
                datetime_index=idx,
                basket=spec,
                signal=sig,
                closes={symbol: frame["close"] for symbol, frame in frames.items()},
                order_type=OrderType.MARKET,
                tif=TimeInForce.IOC,
                contract_size=self.config.contract_size,
            )
            if any(value != 1.0 for value in plan.metadata["contract_sizes"].values()):
                raise ValueError("Nautilus basket requires the native instruments' unit contract multipliers")
            result = self._run_nautilus_package_orders(
                data=frames,
                orders=plan.orders,
                symbols=symbol_list,
                params={
                    "input_mode": "basket_package",
                    "basket_id": spec.basket_id,
                    "basket_plan": plan,
                    "basket_target_units": plan.target_units,
                    "basket_execution_policy": spec.execution_policy.value,
                    "package_target_units": plan.target_units,
                    "order_count_input": len(plan.orders),
                    "nautilus_bar_volume_source": volume_sources,
                    "nautilus_funding_policy": "no_funding_postings",
                },
                valuation_closes=marks,
                resolve_market_targets=True,
                target_constraints=self._nautilus_package_quantity_rules(symbol_list),
            )
            result.metadata["engine"] = "nautilus_basket_package"
            self._store_result(result)
            return self.result

        self.engine = BacktestEngineV2(
            backend="native_event",
            native_backend=self.config.native_backend,
            backend_policy=self.config.backend_policy,
            native_static_abi=self.config.native_static_abi,
            native_order_ambiguity_capture_limit=self.config.native_order_ambiguity_capture_limit,
            basket=spec,
            signal=sig,
            closes=close_map,
            highs=high_map,
            lows=low_map,
            datetime_index=idx,
            symbols=symbol_list,
            account=self.config.account,
            execution=self.config.execution,
            fee_rate=self.config.v2_fee_rate,
            use_funding=self.config.use_funding,
            funding_rate=self.config.funding_rate,
            contract_size=self.config.contract_size,
            instruments=self.config.instruments,
            qty_step=self.config.qty_step,
            lot_size=self.config.lot_size,
            slot_size=self.config.slot_size,
            min_qty=self.config.min_qty,
            min_notional=self.config.min_notional,
        )
        self._store_result(self.engine.result)
        return self.result

    def _run_arbitrage(self, data, signal, signal_col, closes, highs, lows, hedge_ratios, datetime_index, symbols):
        spec = self.config.arbitrage_spec
        if spec is None:
            raise ValueError("arbitrage endpoint requires an arbitrage spec")
        phase_g_package_specs = (CalendarSpreadSpec, FundingArbitrageSpec, SpotPerpCashCarrySpec, IndexBasketArbSpec, LinearPackageArbSpec)
        schema_only_specs = (CrossExchangeArbSpec, TriangularArbSpec, OptionsVolArbSpec)
        if isinstance(spec, schema_only_specs):
            if isinstance(spec, OptionsVolArbSpec):
                raise NotImplementedError(
                    "OptionsVolArbSpec must route through QuantBTEndpoint.options(...), not generic arbitrage execution. "
                    "The option route preserves package fills, multi-currency ledger, Greeks, settlement, and margin reports."
                )
            raise NotImplementedError(
                f"{type(spec).__name__} is schema-validated but requires a specialized arbitrage engine; "
                "do not route it through generic package execution"
            )
        if not isinstance(spec, (BasisArbitrageSpec, StatArbPairSpec, *phase_g_package_specs)):
            raise NotImplementedError(
                "Arbitrage endpoint supports BasisArbitrageSpec, StatArbPairSpec, and package-style Phase G specs; "
                f"got {type(spec).__name__}"
            )
        from .backends.linear_arbitrage_validation import validate_linear_arbitrage_spec
        if isinstance(spec, LinearPackageArbSpec):
            from .backends.linear_arbitrage_validation import validate_package_controls
            # Previously serialized specs may bypass dataclass construction.
            spec = replace(spec)
            validate_package_controls(vars(self.config))
        validate_linear_arbitrage_spec(spec)
        backend = _resolve_backend(self.config)
        if backend not in ("native_event", "native_vectorized", "nautilus"):
            raise NotImplementedError("Phase F arbitrage endpoint supports backend='native_event', 'native_vectorized', or 'nautilus'")
        sig = signal if signal is not None else _signal_from_data(data, signal_col)
        if sig is None:
            raise ValueError("arbitrage endpoint requires signal or signal_col")
        spec_symbols = [leg.symbol for leg in spec.legs]
        close_map, high_map, low_map, idx, _ = _normalize_symbol_data(
            data=data,
            closes=closes,
            highs=highs,
            lows=lows,
            datetime_index=datetime_index,
            symbols=symbols or spec_symbols,
            preserve_observations=True,
            require_unique_clock=isinstance(spec, LinearPackageArbSpec),
        )
        if backend == "nautilus":
            if not isinstance(spec, (BasisArbitrageSpec, StatArbPairSpec)):
                raise NotImplementedError("Phase F Nautilus arbitrage supports BasisArbitrageSpec and StatArbPairSpec only")
            _require_no_nautilus_close_funding(self.config, data, "arbitrage")
            result = self._run_nautilus_arbitrage(
                spec=spec,
                signal=sig,
                data=data if closes is None else None,
                close_map=close_map,
                high_map=high_map,
                low_map=low_map,
                idx=idx,
                hedge_ratios=hedge_ratios,
            )
            self._store_result(result)
            return self.result

        if backend == "native_event":
            self.engine = NativeEventBackend(
                NativeEventConfig(
                    _close_package=spec if isinstance(spec, LinearPackageArbSpec) else None,
                    account=self.config.account,
                    execution=self.config.execution,
                    fee_rate=self.config.v2_fee_rate,
                    use_funding=self.config.use_funding,
                    report_level=self.config.report_level,
                    audit_sink=self.config.audit_sink,
                    audit_sink_path=self.config.audit_sink_path,
                    native_backend=self.config.native_backend,
                    backend_policy=self.config.backend_policy,
                    native_static_abi=self.config.native_static_abi,
                    native_order_ambiguity_capture_limit=self.config.native_order_ambiguity_capture_limit,
                    runtime_budget=self.config.runtime_budget,
                    shadow_evidence_dir=self.config.shadow_evidence_dir,
                )
            )
        else:
            self.engine = NativeVectorizedBackend(
                NativeVectorizedConfig(
                    account=self.config.account,
                    execution=self.config.execution,
                    fee_rate=self.config.v2_fee_rate,
                    use_funding=self.config.use_funding,
                )
            )
        if isinstance(spec, BasisArbitrageSpec):
            result = self.engine.run_basis_arbitrage(
                datetime_index=idx,
                spec=spec,
                signal=sig,
                closes=close_map,
                highs=high_map,
                lows=low_map,
                funding_rate=self.config.funding_rate,
                contract_size=self.config.contract_size,
                leverage=self.config.account.leverage,
                hedge_ratios=hedge_ratios,
            )
        elif isinstance(spec, StatArbPairSpec):
            result = self.engine.run_stat_arb_pair_arbitrage(
                datetime_index=idx,
                spec=spec,
                signal=sig,
                closes=close_map,
                highs=high_map,
                lows=low_map,
                funding_rate=self.config.funding_rate,
                contract_size=self.config.contract_size,
                leverage=self.config.account.leverage,
                hedge_ratios=hedge_ratios,
            )
        else:
            result = self.engine.run_package_arbitrage(
                datetime_index=idx,
                spec=spec,
                signal=sig,
                closes=close_map,
                highs=high_map,
                lows=low_map,
                funding_rate=self.config.funding_rate,
                contract_size=self.config.contract_size,
                leverage=self.config.account.leverage,
                hedge_ratios=hedge_ratios,
            )
        self._store_result(result)
        return self.result

    def _run_walk_forward(
        self,
        data,
        signal,
        signal_col,
        positions,
        closes,
        highs,
        lows,
        hedge_ratios,
        datetime_index,
        symbols,
        params,
        param_ranges,
        meta_history=None,
    ):
        if self.config.strategy_class is None:
            raise ValueError("walk_forward endpoint requires strategy_class")
        from .walkforward import WalkForwardConfig

        wf_config = self.config.walkforward_config or WalkForwardConfig(target_mode=self.config.walkforward_target_mode)
        if wf_config.calendar_contract != "legacy_v1":
            closes, highs, lows = (_walkforward_price_series(prices) for prices in (closes, highs, lows))
        target_mode = self.config.walkforward_target_mode.lower().strip()
        if target_mode in {"pct_equity", "%_equity", "dca_ladder", "signal_notional", "single_signal", "unit", "notional"}:
            scalar_config = _walkforward_scoring_config(self.config, target_mode)
            if _resolve_backend(scalar_config) in {"legacy", "native_vectorized"}:
                validate_gross_cross_account(scalar_config.account)
        meta_enabled = wf_config.meta_selection is not None
        if meta_enabled:
            from .optimization.meta_selection.config import MetaHistoryContext, validate_meta_route
            validate_meta_route(wf_config)
            if target_mode != wf_config.target_mode:
                raise ValueError("META_ROUTE_UNSUPPORTED: endpoint and walkforward_config target_mode differ")
            if not isinstance(meta_history, MetaHistoryContext):
                raise ValueError("META_HISTORY_INCOMPATIBLE: backtest(meta_history=MetaHistoryContext(...)) required")
            if params is not None or not param_ranges:
                raise ValueError("META_METHODOLOGY_UNSUPPORTED: optimizing param_ranges required")
            if target_mode in {"basket", "arbitrage"} and hedge_ratios is not None:
                raise ValueError("META_ROUTE_UNSUPPORTED: external dynamic hedge ratios are not bound to IS/observer package scoring")
        if hedge_ratios is not None and target_mode != "arbitrage":
            raise ValueError("walk-forward hedge_ratios require target_mode='arbitrage'")
        if not (symbols or self.config.symbols):
            package_spec = {"arbitrage": self.config.arbitrage_spec, "basket": self.config.basket}.get(target_mode)
            if package_spec is not None:
                symbols = tuple(leg.symbol for leg in package_spec.legs)
        native_proxy_scorer_required = (
            wf_config.scoring_backend == "proxy"
            and str(wf_config.proxy_validation_mode).lower().strip() != "off"
        )
        scorer = (
            _make_walkforward_endpoint_scorer(
                self.config,
                target_mode=target_mode,
                symbols=symbols,
                wf_config=wf_config,
                market_data=data,
                market_closes=closes,
                market_highs=highs,
                market_lows=lows,
                market_datetime_index=datetime_index,
                market_hedge_ratios=hedge_ratios,
                meta_metric_support=meta_enabled or wf_config.flat_selector == "feasible_support_projection_v1",
            )
            if wf_config.scoring_backend == "endpoint" or native_proxy_scorer_required
            else None
        )
        try:
            return self._run_walk_forward_with_scorer(
                data, closes, highs, lows, hedge_ratios, datetime_index, symbols, params, param_ranges,
                wf_config=wf_config, target_mode=target_mode, scorer=scorer,
                native_proxy_scorer_required=native_proxy_scorer_required,
                meta_history=meta_history if meta_enabled else None,
            )
        except BaseException as error:
            if hasattr(scorer, "release_prepared_state"):
                try:
                    scorer.release_prepared_state()
                except BaseException as cleanup_error:
                    from .optimization.work_capture import _safe_note

                    _safe_note(error, f"WFO prepared state cleanup failed: {type(cleanup_error).__name__}")
            raise

    def _run_walk_forward_with_scorer(
        self, data, closes, highs, lows, hedge_ratios, datetime_index, symbols, params, param_ranges,
        *, wf_config, target_mode, scorer, native_proxy_scorer_required, meta_history,
    ):
        from .walkforward import WalkForwardEngine, _align_data_to_datetime_index

        engine = WalkForwardEngine(
            strategy=self.config.strategy_class,
            config=wf_config,
            scorer=scorer if wf_config.scoring_backend == "endpoint" else None,
            native_scorer=scorer if native_proxy_scorer_required else None,
        )
        wf_run_kwargs = {"meta_history": meta_history} if meta_history is not None else {}
        wf_result = engine.run(
            data=data if data is not None else closes,
            params=params,
            param_ranges=param_ranges,
            datetime_index=datetime_index,
            **wf_run_kwargs,
        )
        stitched = wf_result.oos_output
        if stitched is None:
            raise ValueError("walk-forward strategy produced no OOS output")
        if wf_config.mode5_calibration is not None:
            from .mode5.continuous_binding import ContinuousMode5Calibration
            from .mode5.continuous_scope import ContinuousAccountScope
            if isinstance(wf_config.mode5_calibration, ContinuousMode5Calibration):
                scope = ContinuousAccountScope.from_contract(
                    wf_config.mode5_calibration.continuous_contract, data.index)
                scope.require_scored_index(stitched.index)
                data = _slice_wf_data_to_index(data, scope.scored_index)
                datetime_index = scope.scored_index
        if wf_config.calendar_contract != "legacy_v1":
            indexed = next(iter(stitched.values())) if isinstance(stitched, dict) else stitched
            positional_clock = indexed.index if datetime_index is not None else None
            original_index = datetime_index if datetime_index is not None else (
                data.index if isinstance(data, (pd.DataFrame, pd.Series)) else None
            )
            datetime_index = indexed.index
            if (
                isinstance(original_index, pd.DatetimeIndex)
                and original_index.freq is not None
                and isinstance(datetime_index, pd.DatetimeIndex)
                and datetime_index.freq is None
                and original_index.tz == datetime_index.tz
                and original_index.equals(datetime_index)
            ):
                datetime_index = original_index
            data = _align_data_to_datetime_index(
                data, datetime_index, calendar_contract=wf_config.calendar_contract,
                positional_clock=positional_clock,
            )
            if wf_config.calendar_contract == "intersection_v2":
                closes, highs, lows = (
                    _walkforward_price_series(prices, datetime_index) for prices in (closes, highs, lows)
                )
        account_policy = str(wf_result.metadata.get("fold_account_policy", "carry_position"))
        account_plan = dict(wf_result.metadata.get("account_execution_plan", {}) or {})
        if account_policy == "reset_flat":
            raise NotImplementedError(
                "fold_account_policy='reset_flat' produces independent fold accounts and cannot be "
                "represented by this endpoint's single continuous BacktestResult. Use the WFO fold "
                "artifact for segmented diagnostics or select carry_position."
            )
        if account_policy == "replay_prior_state":
            raise NotImplementedError(
                "fold_account_policy='replay_prior_state' requires an explicit order/fill replay adapter; "
                "this stitched target route does not silently treat it as carry_position."
            )
        if account_policy == "close_at_boundary" and not bool(account_plan.get("all_boundaries_have_gap", True)):
            raise NotImplementedError(
                "fold_account_policy='close_at_boundary' requires embargo/gap bars between adjacent folds "
                "for the declared target route; a contiguous target tape cannot encode both close and next "
                "fold target at one timestamp without an explicit order-tape adapter."
            )

        from .wfo_execution import EXECUTION_ROUTES, execute_window
        if target_mode in EXECUTION_ROUTES:
            from .optimization.work_lineage import owner, task_scope
            labels = ()
            if owner() is not None:
                labels = tuple(sorted(dict(schedule=wf_config.optimization_schedule,
                    retention=self.config.wfo_execution_config.report_level,
                    fold_account_policy=account_policy, target_mode=target_mode).items()))
            with task_scope("deployment", labels=labels,
                    generation_ids=getattr(engine, "_work_deployment_generation_ids", ())):
                result = execute_window(self.config.wfo_execution_config, data, stitched, symbols=symbols)
            if self.config.wfo_financial_provider is not None:
                from .backends.financial_wfo_runtime import attach_financial_wfo_result
                result = attach_financial_wfo_result(result, wf_result, scorer)
                self.engine, self.result = engine, result
                return result
        elif target_mode == "portfolio":
            if isinstance(stitched, pd.Series):
                raise TypeError("portfolio walk_forward target_mode requires DataFrame or {symbol: Series} output")
            result = self._run_portfolio(
                data=data,
                positions=stitched,
                closes=closes,
                highs=highs,
                lows=lows,
                datetime_index=datetime_index,
                symbols=symbols,
            )
        elif target_mode == "arbitrage":
            if not isinstance(stitched, pd.Series):
                raise TypeError("arbitrage walk_forward target_mode requires a scalar signal Series output")
            result = self._run_arbitrage(
                data=data,
                signal=stitched,
                signal_col=None,
                closes=closes,
                highs=highs,
                lows=lows,
                hedge_ratios=hedge_ratios,
                datetime_index=datetime_index,
                symbols=symbols,
            )
        elif target_mode == "basket":
            if not isinstance(stitched, pd.Series):
                raise TypeError("basket walk_forward target_mode requires a scalar signal Series output")
            result = self._run_basket(
                data=data,
                signal=stitched,
                signal_col=None,
                basket=self.config.basket,
                closes=closes,
                highs=highs,
                lows=lows,
                datetime_index=datetime_index,
                symbols=symbols,
            )
        else:
            if not isinstance(stitched, pd.Series):
                raise TypeError(f"{target_mode} walk_forward target_mode requires a scalar signal Series output")
            native_pct_equity_final = (
                target_mode in {"pct_equity", "%_equity"}
                and str(self.config.target_runtime).lower().strip() == "rust"
                and str(wf_config.metadata.get("native_prepared_wfo", "off")).lower().strip() == "require"
            )
            from .optimization.wfo_work_lineage import scalar_deployment_scope
            if native_pct_equity_final:
                frame, idx, normalized_signal = _normalize_single_data(
                    data=data,
                    signal=stitched,
                    signal_col=None,
                    datetime_index=datetime_index,
                )
                with scalar_deployment_scope(engine, schedule=wf_config.optimization_schedule,
                        target_mode=target_mode, account_policy=account_policy):
                    result = self._run_pct_equity_transition_native(
                        frame=frame,
                        idx=idx,
                        signal=normalized_signal,
                        symbols=list(symbols or self.config.symbols or ["DEFAULT"]),
                    )
                    result.metadata["walk_forward_native_final_execution"] = {
                        "requested": "rust_pct_equity_transition_v1",
                        "resolved": "rust_pct_equity_transition_v1",
                        "reason": "target_runtime='rust' and native_prepared_wfo='require'",
                    }
            else:
                with scalar_deployment_scope(engine, schedule=wf_config.optimization_schedule,
                        target_mode=target_mode, account_policy=account_policy):
                    result = self._run_single(
                        data=data,
                        signal=stitched,
                        signal_col=None,
                        datetime_index=datetime_index,
                        symbols=symbols,
                    )

        wf_result.backtest_result = result
        research_audit = wf_result.metadata.get("research_audit")
        if research_audit is not None:
            # This attaches the original selected-final account only. It never
            # replays a candidate or fabricates a full fill audit from a score.
            research_audit.finalize_financial(result)
            wf_result.metadata["research_audit_summary"] = research_audit.metadata()
        result.metadata["walk_forward"] = {
            "engine": wf_result.metadata["engine"],
            "target_mode": target_mode,
            "n_folds": wf_result.metadata["n_folds"],
            "report_scope": "test" if wf_result.metadata.get("split_frequency") == "single" else "oos",
            "split_frequency": wf_result.metadata.get("split_frequency"),
            "window_mode": wf_result.metadata.get("window_mode"),
            "params": wf_result.params,
            "fold_table": wf_result.fold_table,
            "trial_table": wf_result.trial_table,
            "candidate_table": wf_result.candidate_table,
            "best_trial": wf_result.best_trial,
            "optimization_mode": wf_result.metadata.get("optimization_mode"),
            "optimization_schedule": wf_result.metadata.get("optimization_schedule"),
            "fold_boundary_position_policy": wf_result.metadata.get("fold_boundary_position_policy"),
            "fold_account_policy": wf_result.metadata.get("fold_account_policy"),
            "account_execution_plan": wf_result.metadata.get("account_execution_plan"),
            "intent_contract": wf_result.metadata.get("intent_contract"),
            "causality_schedule_v2": wf_result.metadata.get("causality_schedule_v2"),
            "wfo_contract_schema": wf_result.metadata.get("wfo_contract_schema"),
            "signal_causality_scope": wf_result.metadata.get("signal_causality_scope"),
            "strategy_lifecycle_policy": wf_result.metadata.get("strategy_lifecycle_policy"),
            "strategy_fingerprint": wf_result.metadata.get("strategy_fingerprint"),
            "strategy_lifecycle_table": wf_result.metadata.get("strategy_lifecycle_table"),
            "strategy_lifecycle_records_dropped": wf_result.metadata.get("strategy_lifecycle_records_dropped"),
            "calendar_plan": wf_result.metadata.get("calendar_plan"),
            "calendar_contract": wf_result.metadata.get("calendar_contract"),
            "label_horizon_bars": wf_result.metadata.get("label_horizon_bars"),
            "purge_bars": wf_result.metadata.get("purge_bars"),
            "embargo_bars": wf_result.metadata.get("embargo_bars"),
            "warmup_policy": wf_result.metadata.get("warmup_policy"),
            "warmup_bars": wf_result.metadata.get("warmup_bars"),
            "proxy_validation": wf_result.metadata.get("proxy_validation"),
            "validation_claim": wf_result.metadata.get("validation_claim"),
            "causality_claim": wf_result.metadata.get("causality_claim"),
            "chronological_validation_claim": wf_result.metadata.get("chronological_validation_claim"),
            "full_sample_used_for_selection": wf_result.metadata.get("full_sample_used_for_selection"),
            "oos_used_for_selection": wf_result.metadata.get("oos_used_for_selection"),
            "params_semantics": wf_result.metadata.get("params_semantics"),
            "params_by_fold": wf_result.metadata.get("params_by_fold"),
            "fold_selection_table": wf_result.metadata.get("fold_selection_table"),
            "inner_fold_table": wf_result.metadata.get("inner_fold_table"),
            "inner_validation": wf_result.metadata.get("inner_validation"),
            "fold_boundary_table": wf_result.metadata.get("fold_boundary_table"),
            "account_execution": wf_result.metadata.get("account_execution"),
            "n_studies": wf_result.metadata.get("n_studies"),
            "optuna_trials_scope": wf_result.metadata.get("optuna_trials_scope"),
            "optuna_trials_configured_per_study": wf_result.metadata.get("optuna_trials_configured_per_study"),
            "n_optuna_trial_rows": wf_result.metadata.get("n_optuna_trial_rows"),
            "trial_ledger_mode": wf_result.metadata.get("trial_ledger_mode"),
            "full_trial_metrics_retained": wf_result.metadata.get("full_trial_metrics_retained"),
            "research_audit": research_audit,
            "research_audit_summary": wf_result.metadata.get("research_audit_summary"),
            "financial_retention": wf_result.metadata.get("financial_retention"),
            "research_retention": wf_result.metadata.get("research_retention"),
            "prepared_wfo_context": wf_result.metadata.get("prepared_wfo_context"),
            "prepared_wfo_strategy": wf_result.metadata.get("prepared_wfo_strategy"),
            "wfo_evaluation_runtime": wf_result.metadata.get("wfo_evaluation_runtime"),
            "required_computation_plan": wf_result.metadata.get("required_computation_plan"),
            "perf_01_profile": wf_result.metadata.get("perf_01_profile"),
            "performance_profile": wf_result.metadata.get("performance_profile"),
            "data_hash": wf_result.metadata.get("data_hash"),
            "config_hash": wf_result.metadata.get("config_hash"),
            "random_seed": wf_result.metadata.get("random_seed"),
            "top_is_fraction": wf_result.metadata.get("top_is_fraction"),
            "top_is_k": wf_result.metadata.get("top_is_k"),
            "candidate_selection_metric": wf_result.metadata.get("candidate_selection_metric"),
            "scoring_trading_days": wf_result.metadata.get("scoring_trading_days"),
            "min_trades_per_year": wf_result.metadata.get("min_trades_per_year"),
            "trade_penalty_factor": wf_result.metadata.get("trade_penalty_factor"),
            "sbb_simulation": wf_result.metadata.get("sbb_simulation"),
            "sbb_samples": wf_result.metadata.get("sbb_samples"),
            "sbb_block_length": wf_result.metadata.get("sbb_block_length"),
            "regime_count": wf_result.metadata.get("regime_count"),
            "regime_lookback": wf_result.metadata.get("regime_lookback"),
            "regime_weights": wf_result.metadata.get("regime_weights"),
            "stress_vol_multiplier": wf_result.metadata.get("stress_vol_multiplier"),
            "garch_p": wf_result.metadata.get("garch_p"),
            "garch_q": wf_result.metadata.get("garch_q"),
            "garch_dist": wf_result.metadata.get("garch_dist"),
            "garch_vol_multiplier": wf_result.metadata.get("garch_vol_multiplier"),
            "plateau_quantile": wf_result.metadata.get("plateau_quantile"),
            "plateau_median_weight": wf_result.metadata.get("plateau_median_weight"),
            "plateau_std_penalty": wf_result.metadata.get("plateau_std_penalty"),
            "plateau_size_bonus": wf_result.metadata.get("plateau_size_bonus"),
            "is_subperiods": wf_result.metadata.get("is_subperiods"),
            "q25_weight": wf_result.metadata.get("q25_weight"),
            "dispersion_penalty": wf_result.metadata.get("dispersion_penalty"),
            "temporal_weight": wf_result.metadata.get("temporal_weight"),
            "plateau_weight": wf_result.metadata.get("plateau_weight"),
            "use_bootstrap_penalty": wf_result.metadata.get("use_bootstrap_penalty"),
            "use_complexity_penalty": wf_result.metadata.get("use_complexity_penalty"),
            "scoring_backend": wf_result.metadata.get("scoring_backend"),
            "numba_enabled": wf_result.metadata.get("numba_enabled"),
            "native_prepared_wfo": wf_result.metadata.get("native_prepared_wfo_resolution"),
        }
        if scorer is not None and hasattr(scorer, "prepared_cache_metadata"):
            cache_metadata = scorer.prepared_cache_metadata()
            if hasattr(scorer, "release_prepared_state"):
                scorer.release_prepared_state()
                cache_metadata["released_after_run"] = True
            result.metadata["walk_forward"]["prepared_scoring_cache"] = cache_metadata
            result.metadata["walk_forward"]["native_prepared_wfo"] = cache_metadata.get(
                "native_prepared_wfo",
                result.metadata["walk_forward"].get("native_prepared_wfo"),
            )
        result.metadata["walk_forward_result"] = wf_result
        if "invalid_execution_intent_policy" in wf_result.metadata:
            result.metadata["walk_forward"]["invalid_execution_intent_policy"] = wf_result.metadata["invalid_execution_intent_policy"]
        if "sampler_studies" in wf_result.metadata:
            result.metadata["walk_forward"]["sampler_studies"] = wf_result.metadata["sampler_studies"]
        if "mode5_diagnostics_first" in wf_result.metadata:
            result.metadata["walk_forward"]["mode5_diagnostics_first"] = wf_result.metadata["mode5_diagnostics_first"]
        if "meta_selection" in wf_result.metadata:
            result.metadata["walk_forward"]["meta_selection"] = wf_result.metadata["meta_selection"]
            for key in ("validation_claim", "chronological_validation_claim", "causality_claim"):
                result.metadata["walk_forward"][key] = wf_result.metadata[key]
        self.engine = engine
        self.result = result
        return result

    def _run_nautilus_arbitrage(self, spec, signal, data, close_map, high_map, low_map, idx, hedge_ratios):
        from .adapters.nautilus.package_admission import require_best_effort_arbitrage_policy

        require_best_effort_arbitrage_policy(spec.execution_policy.kind)
        symbols = [leg.symbol for leg in spec.legs]
        contract_sizes = self.config.contract_size
        if isinstance(contract_sizes, dict):
            configured_sizes = (contract_sizes.get(symbol, 1.0) for symbol in symbols)
        else:
            configured_sizes = () if contract_sizes is None else (contract_sizes,)
        if any(float(leg.contract_size) != 1.0 for leg in spec.legs) or any(
            float(size) != 1.0 for size in configured_sizes
        ):
            raise NotImplementedError("Nautilus close-bar arbitrage requires unit contract multipliers")
        bars, marks, volume_sources = _prepare_nautilus_close_bars(
            data, close_map, high_map, low_map, symbols, idx,
        )
        observed = {symbol: bars[symbol]["close"] for symbol in symbols}
        if isinstance(spec, BasisArbitrageSpec):
            plan = build_arbitrage_order_plan(
                datetime_index=idx,
                spec=spec,
                signal=signal,
                closes=observed,
                hedge_ratios=hedge_ratios,
                defer_missing_closes=True,
            )
            extra_metadata = {
                "spread_report": NativeVectorizedBackend(
                    NativeVectorizedConfig(account=self.config.account, execution=self.config.execution)
                )._basis_spread_report(idx, spec, marks, plan.target_units),
                "package_rejection_report": plan.rejection_report,
            }
        elif isinstance(spec, StatArbPairSpec):
            basket = BasketSpec(
                basket_id=spec.arb_id,
                legs=tuple(BasketLegSpec(symbol=leg.symbol, ratio=float(leg.ratio)) for leg in spec.legs),
                gross_notional=float(spec.sizing_policy.notional),
                freeze_hedge=bool(spec.hedge_policy.freeze_on_entry),
                hedged_margin_offset=float(spec.margin_model.hedged_margin_offset),
            )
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
            )
            extra_metadata = {
                "beta_drift_report": NativeVectorizedBackend(
                    NativeVectorizedConfig(account=self.config.account, execution=self.config.execution)
                )._stat_arb_beta_drift_report(idx, spec, plan, rebalance_threshold),
                "rebalance_threshold": rebalance_threshold,
            }
        else:
            raise NotImplementedError(f"Nautilus arbitrage does not support {type(spec).__name__}")

        resolve_targets = all(
            order.order_type is OrderType.MARKET and order.tif is TimeInForce.IOC for order in plan.orders
        )
        constraints = self._nautilus_package_quantity_rules(symbols)
        if constraints and not resolve_targets:
            raise NotImplementedError("Nautilus arbitrage quantity constraints require market IOC targets")
        result = self._run_nautilus_package_orders(
            data=bars,
            orders=plan.orders,
            symbols=symbols,
            valuation_closes=marks,
            resolve_market_targets=resolve_targets,
            target_constraints=constraints,
            params={
                "arb_id": spec.arb_id,
                "arb_type": spec.arb_type.value,
                "package_type": "arbitrage_package",
                "package_execution_policy": spec.execution_policy.kind.value,
                "arbitrage_plan": plan,
                "package_target_units": plan.target_units,
                "nautilus_bar_volume_source": volume_sources,
                "nautilus_funding_policy": "no_funding_postings",
                **extra_metadata,
            },
        )
        result.metadata["engine"] = "nautilus_arbitrage_package"
        return result

    def _run_portfolio(self, data, positions, closes, highs, lows, datetime_index, symbols):
        declared_symbols = symbols or self.config.symbols
        if self.config.portfolio_execution is not None:
            if any(v is not None for v in (closes,highs,lows)):
                raise ValueError('conditional portfolio requires complete per-symbol OHLCV data')
            from .api.portfolio_conditional import run_conditional_portfolio
            symbol_list = _portfolio_target_symbols(positions, declared_symbols or data)
            return run_conditional_portfolio(self, data, positions, datetime_index, symbol_list)
        symbol_list = _portfolio_target_symbols(positions, declared_symbols)
        from .core.ohlcv_sequence_notice import UnorderedOHLCVWarning
        if isinstance(data,dict):
            markers={str(symbol):_intrabar_marker_columns(frame) for symbol,frame in data.items()
                     if isinstance(frame,pd.DataFrame) and _intrabar_marker_columns(frame)}
            if markers:
                warnings.warn("Portfolio targets execute at close and do not execute conditional columns "
                    f"{markers}; use explicit event orders or intrabar intents for TP/SL/limit behavior.",
                    UnorderedOHLCVWarning,stacklevel=3)
        if closes is not None:
            missing_ranges=highs is None or lows is None or any(
                symbol not in highs or symbol not in lows for symbol in symbol_list)
        elif isinstance(data,dict):
            missing_ranges=any(isinstance(frame,pd.DataFrame) and not {'high','low'}.issubset(
                {str(col).lower() for col in frame.columns}) for frame in data.values())
        else:
            missing_ranges=data is None
        if missing_ranges:
            warnings.warn("Portfolio intrabar risk needs explicit highs/lows; close fallback does not certify "
                "intrabar liquidation. Supply both ranges for every symbol.",UnorderedOHLCVWarning,stacklevel=3)
        if (self.config.mode == "walk_forward" and self.config.walkforward_config.meta_selection is not None
                and self.config.walkforward_target_mode == "portfolio"):
            from .optimization.meta_selection.domains.portfolio_contract import validate_portfolio_payload
            from .walkforward import _infer_datetime_index
            validate_portfolio_payload(positions, _infer_datetime_index(positions, None), declared_symbols or ())
        pos_map = _positions_to_map(positions)
        pos_map = {symbol: pos_map[symbol] for symbol in symbol_list}
        if (
            self.config.mode.lower().strip() == "walk_forward"
            and self.config.walkforward_target_mode.lower().strip() == "portfolio"
            and self.config.backend.lower().strip() not in {"legacy_portfolio", "nautilus"}
        ):
            backend = "native_portfolio"
        else:
            backend = _resolve_backend(self.config)
        close_map, high_map, low_map, idx, _ = _normalize_symbol_data(
            data=data,
            closes=closes,
            highs=highs,
            lows=lows,
            datetime_index=datetime_index,
            symbols=symbol_list,
            preserve_observations=True,
            portfolio_union=backend == "native_portfolio" and self.config.mode.lower().strip() == "portfolio",
        )
        if backend == "nautilus":
            from .core.nautilus_liquidity import is_native_candle_profile
            from .adapters.nautilus.instruments import require_distinct_binance_perpetuals

            require_distinct_binance_perpetuals(symbol_list)
            _require_no_nautilus_close_funding(self.config, data, "portfolio")
            idx = validate_datetime(idx)
            native_reference = PortfolioBacktestEngine(
                positions=pos_map,
                closes=close_map,
                highs=high_map,
                lows=low_map,
                datetime_index=idx,
                mode=self.config.portfolio_mode,
                backend="native_portfolio",
                account=self.config.account,
                execution=replace(self.config.execution, slippage_bps=0.0),
                fee_rate=0.0,
                alloc_per_trade=self.config.alloc_per_trade,
                contract_size=self.config.contract_size,
                hedge_type=self.config.sizing if self.config.sizing else "signal_notional",
                asset_type=self.config.asset_type,
                use_funding=False,
                funding_rate=0.0,
                leverage=self.config.account.leverage,
                maintenance_ratio=self.config.account.maintenance_ratio,
                use_pyramiding=self.config.use_pyramiding,
                betas=self.config.betas,
                risk_lookback=self.config.risk_lookback,
                instruments=self.config.instruments,
                qty_step=self.config.qty_step,
                lot_size=self.config.lot_size,
                slot_size=self.config.slot_size,
                min_qty=self.config.min_qty,
                min_notional=self.config.min_notional,
                report_level=self.config.report_level,
            ).result
            if any(value != 1.0 for value in native_reference.metadata["contract_size"].values()):
                raise ValueError("Nautilus portfolio requires the native instruments' unit contract multipliers")
            target_units = native_reference.metadata["target_units_report"].reindex(columns=symbol_list)
            frames, marks, volume_sources = _prepare_nautilus_close_bars(
                data if closes is None else None, close_map, high_map, low_map, symbol_list, idx,
            )
            resolve_targets = not is_native_candle_profile(self.config.execution_contract)
            maintain_targets = resolve_targets and self.config.nautilus_depth_config is None
            from .core.portfolio import normalize_portfolio_mode

            orders = _build_portfolio_orders_from_target_units_for_nautilus(
                maintain_targets=maintain_targets,
                target_units=target_units,
                market_frames=frames,
                symbols=symbol_list,
                tag=f"portfolio:{self.config.sizing if self.config.sizing else 'signal_notional'}",
            )
            result = self._run_nautilus_package_orders(
                data=frames,
                valuation_closes=marks,
                orders=orders,
                symbols=symbol_list,
                params={
                    "input_mode": "portfolio_matrix",
                    "portfolio_mode": normalize_portfolio_mode(self.config.portfolio_mode),
                    "portfolio_target_policy": "maintain_at_observed_close" if maintain_targets else "target_transitions",
                    "portfolio_target_units": target_units,
                    "portfolio_target_source": "native_close_targets_zero_cost_reference",
                    "package_target_units": target_units,
                    "order_count_input": len(orders),
                    "nautilus_bar_volume_source": volume_sources,
                    "nautilus_funding_policy": "no_funding_postings",
                },
                resolve_market_targets=resolve_targets,
                target_constraints=native_reference.metadata["quantity_constraints"],
            )
            result.returns = pd.Series(capital_prefix_returns(result.equity.to_numpy(dtype=np.float64)),
                                       index=result.equity.index, name=result.returns.name)
            result.metadata["return_contract"] = POSITIVE_CAPITAL_PREFIX
            if resolve_targets:
                quantities = result.positions.to_numpy(dtype=float)
                observed_marks = result.closes.to_numpy(dtype=float)
                result.metadata["portfolio_net_notional"] = pd.Series(
                    (quantities * observed_marks).sum(axis=1), index=result.equity.index,
                    name="net_notional",
                )
            result.metadata["engine"] = "nautilus_portfolio_matrix"
            result.metadata["native_portfolio_reference_final_equity"] = float(native_reference.equity.iloc[-1])
            from .reporting import build_portfolio_nautilus_validation_report

            result.metadata["portfolio_nautilus_validation_report"] = build_portfolio_nautilus_validation_report(
                native_reference,
                result,
                equity_tolerance=float(self.config.metadata.get("portfolio_nautilus_equity_tolerance", 1e-6)),
                position_tolerance=float(self.config.metadata.get("portfolio_nautilus_position_tolerance", 1e-6)),
            )
            self._store_result(result)
            return self.result

        self.engine = PortfolioBacktestEngine(
            positions=pos_map,
            closes=close_map,
            highs=high_map,
            lows=low_map,
            datetime_index=idx,
            mode=self.config.portfolio_mode,
            backend=backend,
            account=self.config.account,
            execution=self.config.execution,
            fee_rate=self.config.canonical_one_way_fee_rate,
            alloc_per_trade=self.config.alloc_per_trade,
            contract_size=self.config.contract_size,
            hedge_type=self.config.sizing if self.config.sizing else "notional",
            asset_type=self.config.asset_type,
            use_funding=self.config.use_funding,
            funding_rate=self.config.funding_rate,
            leverage=self.config.account.leverage,
            maintenance_ratio=self.config.account.maintenance_ratio,
            use_pyramiding=self.config.use_pyramiding,
            betas=self.config.betas,
            risk_lookback=self.config.risk_lookback,
            instruments=self.config.instruments,
            qty_step=self.config.qty_step,
            lot_size=self.config.lot_size,
            slot_size=self.config.slot_size,
            min_qty=self.config.min_qty,
            min_notional=self.config.min_notional,
            report_level=self.config.report_level,
        )
        self._store_result(self.engine.result)
        return self.result

    def _nautilus_package_quantity_rules(self, symbols):
        config = self.config
        constraints = build_quantity_constraints(
            symbols, instruments=config.instruments, qty_step=config.qty_step, lot_size=config.lot_size,
            slot_size=config.slot_size, min_qty=config.min_qty, min_notional=config.min_notional,
        )
        instrument_minimum = build_quantity_constraints(symbols, instruments=config.instruments).min_notional
        minimum = np.maximum(np.maximum(constraints.min_notional, instrument_minimum), config.execution.min_order_notional)
        constraints = replace(constraints, min_notional=minimum)
        return constraints.as_dict() if constraints.enabled else None

    def _run_nautilus_package_orders(
        self, data, orders, symbols, params, *, valuation_closes=None,
        resolve_market_targets=False, target_constraints=None,
    ):
        from .adapters.nautilus import NautilusBackendConfig, NautilusBacktestEngine
        from .adapters.nautilus.instruments import require_distinct_binance_perpetuals, require_unit_contracts
        from .adapters.nautilus.package_admission import require_legacy_bracket_clock
        from .core.nautilus_liquidity import is_native_candle_profile

        require_distinct_binance_perpetuals(symbols)
        require_unit_contracts(symbols, self.config.contract_size, self.config.instruments)
        if is_native_candle_profile(self.config.execution_contract):
            if resolve_market_targets:
                raise NotImplementedError("native candle packages require explicit order quantities")
            if valuation_closes is not None and any(
                not data[symbol].index.equals(valuation_closes[symbol].index) for symbol in symbols
            ):
                raise ValueError("native vertex portfolio requires an observed bar at every declared close")
            validate_gross_cross_account(self.config.account)
            if self.config.nautilus_depth_config is not None or self.config.use_funding:
                raise NotImplementedError('native vertex profile requires use_funding=False and no legacy depth preflight')
            if self.config.execution.slippage_rate!=0. or self.config.fee_rate is not None:
                raise ValueError('native vertex profile requires zero external slippage and owns native instrument fees')
            base=self.config.nautilus_config or NautilusBackendConfig()
            level=str(self.config.report_level).lower()
            level={'full':'audit','research':'standard','optimizer':'score','scoring':'score'}.get(level,level)
            if level not in ('audit','standard','score'):raise ValueError('native vertex retention profile unsupported')
            config=replace(base,execution_profile=self.config.execution_contract,
                starting_balance=self.config.account.initial_capital,leverage=self.config.account.leverage,
                trade_notional=0.,sizing_mode='notional',metadata={**base.metadata,'report_level':level})
            self.engine=NautilusBacktestEngine(config)
            return self.engine.run_order_packages(data=data,orders=orders,symbols=symbols,params=params)

        if not is_native_candle_profile(getattr(self.config.nautilus_config, "execution_profile", None)):
            require_legacy_bracket_clock(orders)
        run_params = dict(params or {})
        run_orders = _annotate_orders_for_depth(orders, run_params)
        depth_result = None
        if self.config.nautilus_depth_config is not None:
            depth_result = simulate_nautilus_order_package_depth(
                orders=run_orders,
                data=data,
                config=self.config.nautilus_depth_config,
                _native_lifecycle=True,
            )
            run_orders = depth_result.orders
            run_params.update(
                {
                    "nautilus_depth_enabled": True,
                    "nautilus_depth_order_report": depth_result.order_report,
                    "nautilus_depth_package_report": depth_result.package_report,
                    "nautilus_depth_metadata": depth_result.metadata,
                    "order_count_before_depth": len(orders),
                    "order_count_after_depth": len(run_orders),
                }
            )
        else:
            run_params.setdefault("nautilus_depth_enabled", False)

        config = self.config.nautilus_config
        if resolve_market_targets:
            config = replace(
                config or NautilusBackendConfig(timeframe=str(self.config.metadata.get("timeframe", "1h"))),
                leverage=self.config.account.leverage,
            )
            run_params["portfolio_close_admission"] = {
                "model": "gross_cross_at_observed_close",
                "leverage": config.leverage,
                "maintenance_ratio": self.config.account.maintenance_ratio,
                "matching": "native_ioc_best_effort",
            }
        if config is None:
            config = NautilusBackendConfig(
                instrument_id=symbols[0],
                timeframe=str(self.config.metadata.get("timeframe", "1h")),
                starting_balance=self.config.account.initial_capital,
                trade_notional=0.0,
                sizing_mode="notional",
            )
        else:
            config = replace(
                config,
                starting_balance=self.config.account.initial_capital,
                trade_notional=0.0,
                sizing_mode="notional",
            )
        self.engine = NautilusBacktestEngine(config)
        if not run_orders:
            return _empty_nautilus_preflight_result(
                data=data,
                symbols=symbols,
                account=self.config.account,
                valuation_closes=valuation_closes,
                metadata={
                    "backend": "nautilus",
                    "engine": "nautilus_package_orders_preflight_rejected",
                    "input_mode": run_params.get("input_mode", "order_packages"),
                    "orders_count": 0,
                    "fills_count": 0,
                    "positions_count": 0,
                    **run_params,
                    "nautilus_instrument_fees": {},
                },
            )
        bindings = {}
        if valuation_closes is not None:
            bindings["_valuation_closes"] = valuation_closes
        if resolve_market_targets:
            bindings["_resolve_market_targets"] = True
        if target_constraints and any(
            rules["qty_step"] or rules["min_qty"] or rules["min_notional"] for rules in target_constraints.values()
        ):
            bindings["_target_constraints"] = target_constraints
        return self.engine.run_order_packages(
            data=data,
            orders=run_orders,
            symbols=symbols,
            params=run_params,
            **bindings,
        )

    def _store_result(self, result):
        _normalize_result_contract(result)
        _attach_endpoint_run_config(result, self.config)
        self.result = result
        return result

    def _require_result(self):
        if self.result is None:
            raise RuntimeError("run backtest() or simulate() before requesting results")
        return self.result

    def _result_for_report_scope(self, scope: str):
        from .core.scopes import scoped_result

        return scoped_result(self._require_result(), scope=scope)


def _normalize_result_contract(result) -> None:
    """
    Make common result artifacts safe to access across all endpoint backends.

    Legacy and vectorized results do not naturally have fills/orders. Notebook
    integrations still benefit from stable empty artifacts instead of
    AttributeError/KeyError.
    """
    metadata = result.metadata
    if not hasattr(result, "orders"):
        setattr(result, "orders", ())
    if not hasattr(result, "fills"):
        setattr(result, "fills", ())

    order_report = metadata.get("order_report")
    if order_report is None:
        order_report = metadata.get("orders_report")
    if order_report is None:
        order_report = pd.DataFrame()
    metadata["order_report"] = order_report
    if metadata.get("orders_report") is None:
        metadata["orders_report"] = order_report

    if metadata.get("fills_report") is None:
        metadata["fills_report"] = _fills_to_frame(getattr(result, "fills", ()))
    if metadata.get("positions_report") is None:
        metadata["positions_report"] = pd.DataFrame()
    if "orders_count" not in metadata:
        metadata["orders_count"] = len(getattr(result, "orders", ()))
    if "fills_count" not in metadata:
        metadata["fills_count"] = len(getattr(result, "fills", ()))
    engine = str(metadata.get("engine", "unknown"))
    backend = str(metadata.get("backend", metadata.get("backend_alias", "unknown")))
    metadata.setdefault("backend_alias", backend)
    metadata.setdefault("engine_id", engine)
    metadata.setdefault("kernel_version", engine)
    metadata.setdefault(
        "execution_contract",
        {
            "engine_id": metadata["engine_id"],
            "signal_phase": metadata.get("signal_phase", "unspecified"),
            "fill_phase": metadata.get("fill_phase", "unspecified"),
            "intrabar_exit_model": metadata.get("intrabar_exit_model", "unspecified"),
        },
    )


def _attach_endpoint_run_config(result, config: EndpointConfig) -> None:
    metadata = result.metadata
    from .core.ohlcv_sequence_notice import assumptions_from_result
    assumptions=assumptions_from_result(result)
    if assumptions is not None:
        metadata["ohlcv_execution_assumptions_v1"]=assumptions
    if (metadata.get("execution_contract_id") in ("event_lifecycle_v4_chronological","event_lifecycle_v5_close_chronological")
        and "event_driven_facade" in config.metadata):
        metadata["event_driven_facade"] = dict(config.metadata["event_driven_facade"])
    payload = _endpoint_run_config_payload(config)
    _sync_applied_nautilus_config(payload, metadata)
    if config.mode == "fill_replay" and payload["execution"]["slippage_bps"]:
        # The supplied fills already carry their prices; report what was applied.
        payload["requested_execution"] = dict(payload["execution"])
        payload["execution"].update(slippage_bps=0.0, slippage_policy="supplied_fill_prices")
    if config.mode == "options":
        payload["requested_funding"] = payload["funding"]
        payload["funding"] = {"use_funding": False, "funding_rate": None, "policy": "option_settlement_events"}
    _observe_nautilus_margin(result, config, payload)
    metadata["run_config"] = payload
    metadata.setdefault("initial_capital", payload["account"]["initial_capital"])
    metadata.setdefault("leverage", payload["account"]["leverage"])
    metadata.setdefault("maintenance_ratio", payload["account"]["maintenance_ratio"])
    metadata.setdefault("fee_rate", payload["fees"]["one_way_fee_rate"])
    metadata.setdefault("canonical_one_way_fee_rate", payload["fees"]["canonical_one_way_fee_rate"])
    metadata.setdefault("fee_round_trip", payload["fees"]["round_trip_fee"])
    metadata.setdefault("alloc_per_trade", payload["sizing"]["alloc_per_trade"])
    metadata.setdefault("slippage", payload["execution"]["legacy_slippage_rate"])
    metadata.setdefault("slippage_bps", payload["execution"]["slippage_bps"])
    metadata.setdefault("use_funding", payload["funding"]["use_funding"])


def _ignored_nautilus_contract_size(symbols, contract_size):
    if contract_size is None:
        return None
    if isinstance(contract_size, dict):
        ignored = {s: float(v) for s, v in contract_size.items() if s in symbols and v is not None and float(v) != 1.0}
        return ignored or None
    val = float(contract_size)
    return val if val != 1.0 else None


def _observe_nautilus_margin(result, config: EndpointConfig, payload: Dict) -> None:
    """Say which margin rules a generic Nautilus run left unenforced, without changing it."""
    if payload.get("backend") != "nautilus" or "native_candle_execution" in payload or not len(result.equity):
        return
    # Update reject_on_insufficient_margin BEFORE try so an observer error cannot leave a false True.
    admission = "portfolio_close_admission" in result.metadata
    if not admission:
        payload["execution"]["reject_on_insufficient_margin"] = False
    try:
        from .adapters.nautilus.margin_observation import observe_margin, warn_unenforced

        raw_step = result.metadata.get("qty_step") or result.metadata.get("lot_size")
        # Generic Nautilus routes instantiate make_binance_perpetual (native multiplier 1.0)
        # and reject non-unit sizes on traded symbols before dispatch.
        observation = observe_margin(
            result,
            leverage=config.account.leverage,
            maintenance_ratio=config.account.maintenance_ratio,
            admission=admission,
            multiplier=1.0,
            size_increments=raw_step,
        )
        ignored_cs = _ignored_nautilus_contract_size(result.symbols, config.contract_size)
        if ignored_cs is not None:
            observation["ignored_contract_size"] = ignored_cs
        result.metadata["nautilus_margin_observation_v1"] = observation
    except Exception as exc:
        result.metadata["nautilus_margin_observation_v1"] = {
            "schema": "nautilus-margin-observation-v1",
            "status": "observation_error",
            "error": f"{type(exc).__name__}: {exc}",
        }
        warnings.warn(
            f"Nautilus margin observation failed ({type(exc).__name__}: {exc}); "
            "the completed backtest result was not modified.",
            UserWarning,
            stacklevel=_caller_stacklevel(),
        )
        return
    # Emit warning OUTSIDE try so callers using -W error receive the UserWarning cleanly
    # instead of having it swallowed and overwritten as observation_error.
    warn_unenforced(observation, stacklevel=_caller_stacklevel())


def _sync_applied_nautilus_config(payload: Dict, metadata: Dict) -> None:
    """Keep report run_config aligned with the adapter config that actually ran."""
    if payload.get("backend") != "nautilus":
        return
    execution = payload["execution"]
    payload["requested_execution"] = dict(execution)
    execution.update(slippage_bps=0.0, legacy_slippage_rate=0.0, slippage_policy="nautilus_matcher_prices")
    native = metadata.get("nautilus_candle_execution_v2") or metadata.get("nautilus_candle_execution_v1")
    native_fees = native["native_fees"] if native is not None else metadata.get("nautilus_instrument_fees")
    if native_fees is not None:
        payload['requested_generic_fees']=payload['fees']
        payload['fees']=dict(round_trip_fee=None,one_way_fee_rate=None,canonical_one_way_fee_rate=None,
            explicit_fee_rate=None,legacy_fee_converted=False,
            applied_fee_source="native_instrument_maker_taker" if native_fees else "no_executable_orders",
            native_instruments=native_fees)
    if native is not None:
        payload['requested_generic_account']=dict(payload['account'])
        payload['account'].update(maintenance_ratio=None,margin_model='native_instrument_margin')
        payload['native_candle_execution']=native['profile']
    if "nautilus_funding_policy" in metadata:
        payload["requested_funding"] = payload["funding"]
        payload["funding"] = {
            "use_funding": False, "funding_rate": None, "policy": metadata["nautilus_funding_policy"],
        }
    nautilus = dict(payload.get("nautilus") or {})
    if not nautilus:
        return

    for source_key, target_key in (
        ("instrument_id", "instrument_id"),
        ("sizing_mode", "sizing_mode"),
        ("trade_notional", "trade_notional"),
        ("use_pyramiding", "use_pyramiding"),
        ("close_positions_on_stop", "close_positions_on_stop"),
    ):
        if metadata.get(source_key) is not None:
            nautilus[target_key] = _jsonable(metadata[source_key])

    if metadata.get("timeframe") is not None:
        nautilus["timeframe"] = _jsonable(metadata["timeframe"])
    if metadata.get("initial_capital") is not None:
        nautilus["starting_balance"] = _jsonable(metadata["initial_capital"])

    payload["nautilus"] = nautilus


def _endpoint_run_config_payload(config: EndpointConfig) -> Dict:
    intrabar_mode = str(config.mode).lower().strip() in {
        "intrabar_bracket",
        "intrabar_bracket_reference",
        "intrabar_bracket_rust",
        "fill_replay",
    }
    payload = {
        "mode": config.mode,
        "backend": config.backend,
        "event_engine_version": config.event_engine_version,
        "execution_contract": _jsonable(config.execution_contract),
        "portfolio_mode": config.portfolio_mode,
        "asset_type": config.asset_type,
        "account": _jsonable(asdict(config.account)),
        "execution": {
            **_jsonable(asdict(config.execution)),
            "legacy_slippage_rate": None if intrabar_mode else float(config.slippage),
            "slippage_bps": float(config.execution.slippage_bps),
        },
        "fees": {
            "round_trip_fee": float(config.fee),
            "one_way_fee_rate": float(config.canonical_one_way_fee_rate),
            "canonical_one_way_fee_rate": float(config.canonical_one_way_fee_rate),
            "explicit_fee_rate": None if config.fee_rate is None else float(config.fee_rate),
            "legacy_fee_converted": config.fee_rate is None,
            "applied_fee_source": "fee_rate" if config.fee_rate is not None else "legacy_fee",
        },
        "sizing": {
            "hedge_type": config.sizing,
            "alloc_per_trade": _jsonable(config.alloc_per_trade),
            "use_pyramiding": bool(config.use_pyramiding),
            "contract_size": _jsonable(config.contract_size),
        },
        "funding": {
            "use_funding": bool(config.use_funding),
            "funding_rate": _jsonable(config.funding_rate),
        },
        "dca_kwargs": _jsonable(config.dca_kwargs),
        "structured_order_spec": _jsonable(config.structured_order_spec),
        "symbols": _jsonable(config.symbols),
        "metadata": _jsonable(config.metadata),
        "report_level": config.report_level,
        "audit_sink": config.audit_sink,
        "audit_sink_path": config.audit_sink_path,
    }
    if config.nautilus_config is not None:
        payload["nautilus"] = _jsonable(
            asdict(config.nautilus_config) if is_dataclass(config.nautilus_config) else vars(config.nautilus_config)
        )
    if config.native_order_ambiguity_capture_limit is not None:
        payload["native_order_ambiguity_capture_limit"] = config.native_order_ambiguity_capture_limit
    return payload


def _jsonable(value):
    if is_dataclass(value):
        return _jsonable(asdict(value))
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, pd.Series):
        return {
            "type": "Series",
            "name": value.name,
            "rows": int(len(value)),
            "start": str(value.index[0]) if len(value) else None,
            "end": str(value.index[-1]) if len(value) else None,
        }
    if isinstance(value, pd.DataFrame):
        return {
            "type": "DataFrame",
            "rows": int(len(value)),
            "columns": list(value.columns),
            "start": str(value.index[0]) if len(value) else None,
            "end": str(value.index[-1]) if len(value) else None,
        }
    if hasattr(value, "value"):
        return value.value
    return value


def _fills_to_frame(fills) -> pd.DataFrame:
    rows = []
    for fill in fills:
        row = getattr(fill, "__dict__", None)
        rows.append(dict(row) if row is not None else {"fill": fill})
    return pd.DataFrame(rows)


def format_metrics_report(report: Dict, *, display_version: str = "closed_outcomes_v1") -> str:
    """Render completed metrics with an explicit, versioned display policy."""
    if display_version == "legacy_v1":
        return _format_metrics_report_legacy_v1(report)
    if display_version != "closed_outcomes_v1":
        raise ValueError(f"unknown metrics display_version: {display_version!r}")
    from .metrics.reporting.closed_display import format_closed_outcomes_section, legacy_population_labels_for_display

    legacy = _format_metrics_report_legacy_v1(legacy_population_labels_for_display(report))
    section = format_closed_outcomes_section(report.get("closed_outcomes_v1"))
    assumptions = report.get("ohlcv_execution_assumptions_v1")
    notice = "" if not assumptions else "\nExecution model: " + assumptions["summary"] + "\n"
    protection=report.get('conditional_protection_assumptions_v1')
    if protection:
        notice += "\nConditional protection: " + protection['summary'] + "\n"
    return legacy + notice + "\n" + section + "\n"


def _format_metrics_report_legacy_v1(report: Dict) -> str:
    """
    Format a metrics dictionary as a legacy-style text report.

    The returned string is intentionally plain monospaced text so notebooks,
    terminals, logs, and services all render the same high-signal report.
    """
    populations = report.get("metric_population", {})

    def label(key, fallback):
        return populations.get(key, {}).get("label", fallback)

    lines = [
        ("Initial Capital", _fmt_money(report.get("initial_capital"), decimals=0)),
        ("Final Equity", _fmt_money(report.get("final_equity"), decimals=2)),
        ("Total Return", _fmt_pct(report.get("total_return_pct"), signed=True, decimals=2)),
        ("CAGR", _fmt_pct(report.get("cagr_pct"), signed=True, decimals=2)),
        ("Sharpe Ratio", _fmt_float(report.get("sharpe"), decimals=3)),
        ("Sortino Ratio", _fmt_float(report.get("sortino"), decimals=3)),
        ("Calmar Ratio", _fmt_float(report.get("calmar"), decimals=3)),
        ("Omega Ratio", _fmt_float(report.get("omega"), decimals=3)),
        ("Max Drawdown", _fmt_pct(report.get("max_drawdown_pct"), signed=False, decimals=2)),
        ("Avg Drawdown", _fmt_pct(report.get("avg_drawdown_pct"), signed=False, decimals=2)),
        (label("max_dd_duration_days", "Max DD Duration"),
         _fmt_int(report.get("max_dd_duration_days")) if populations else _fmt_days(report.get("max_dd_duration_days"))),
        (label("profit_factor", "Profit Factor"), _fmt_float(report.get("profit_factor"), decimals=3)),
        (label("long_hitrate_pct", "Long Hit Rate"), _fmt_pct(report.get("long_hitrate_pct"), signed=False, decimals=2)),
        (label("short_hitrate_pct", "Short Hit Rate"), _fmt_pct(report.get("short_hitrate_pct"), signed=False, decimals=2)),
        (label("avg_win_pct", "Avg Win"), _fmt_pct(report.get("avg_win_pct"), signed=True, decimals=3)),
        (label("avg_loss_pct", "Avg Loss"), _fmt_pct(report.get("avg_loss_pct"), signed=True, decimals=3)),
        ((label("period_expected_return_pct", "Mean Period Return"),
          _fmt_pct(report.get("period_expected_return_pct"), signed=True, decimals=3))
         if populations else ("Expectancy", _fmt_pct(report.get("expectancy_pct"), signed=True, decimals=3))),
        (label("num_trades", "Number of Trades"), _fmt_int(report.get("num_trades"))),
        ("Liquidated", f"{'Yes' if report.get('liquidated') else 'No':>14}"),
    ]
    col_width = max(len(key) for key, _ in lines)
    body = "\n".join(f"  {key:<{col_width}}  {value}" for key, value in lines)
    return f"\n{body}\n"


def _fmt_money(value, decimals: int) -> str:
    if value is None or pd.isna(value):
        return f"{'n/a':>15}"
    return f"$ {float(value):>13,.{decimals}f}"


def _fmt_pct(value, signed: bool, decimals: int) -> str:
    if value is None or pd.isna(value):
        return f"{'n/a':>15}"
    sign = "+" if signed else ""
    return f"{float(value):>{sign}13.{decimals}f}%"


def _fmt_float(value, decimals: int) -> str:
    if value is None or pd.isna(value):
        return f"{'n/a':>14}"
    return f"{float(value):>14.{decimals}f}"


def _fmt_days(value) -> str:
    if value is None or pd.isna(value):
        return f"{'n/a':>16}"
    return f"{int(value):>11d} days"


def _fmt_int(value) -> str:
    if value is None or pd.isna(value):
        return f"{'n/a':>14}"
    return f"{int(value):>14,d}"


def _require_matching_metadata(metadata: Dict, key: str, value: object) -> None:
    """Set authoritative endpoint provenance without silently rewriting input."""

    if key in metadata and metadata[key] != value:
        raise ValueError(
            f"metadata.{key}={metadata[key]!r} conflicts with the explicit endpoint value {value!r}"
        )
    metadata[key] = value


_ROUTES_WITHOUT_SLIPPAGE = {
    "options": "option chain and `option_execution`",
    "fill_replay": "supplied fills",
}


def _price_owner_without_slippage(mode: str, backend: object) -> Optional[str]:
    if str(backend).lower().strip() == "nautilus":
        return "Nautilus matcher"
    return _ROUTES_WITHOUT_SLIPPAGE.get(mode)


def _caller_stacklevel() -> int:
    """Stack level of the first frame outside this module, seen from its caller."""
    frame, level = sys._getframe(1), 1
    while frame.f_back is not None and frame.f_globals.get("__name__") == __name__:
        frame, level = frame.f_back, level + 1
    return level


def _config_from_kwargs(**kwargs) -> EndpointConfig:
    if isinstance(kwargs.get("arbitrage_spec"), LinearPackageArbSpec):
        from .backends.linear_arbitrage_validation import validate_package_controls
        validate_package_controls(kwargs)
    mode_name = str(kwargs.get("mode", "")).lower().strip()
    if mode_name == "portfolio" and "funding_rate" in kwargs and kwargs["funding_rate"] is None:
        # An explicit None requests the portfolio model's default rate.
        # The omitted endpoint setting retains its separate zero-rate default.
        from .core.funding_clock import LEGACY_PORTFOLIO_FUNDING_RATE

        kwargs["funding_rate"] = LEGACY_PORTFOLIO_FUNDING_RATE
    metadata = dict(kwargs.pop("metadata", {}) or {})
    if "tick_size" in kwargs:
        metadata.setdefault("tick_size", kwargs.pop("tick_size"))
    if "source_timezone" in kwargs:
        metadata.setdefault("source_timezone", kwargs.pop("source_timezone"))
    if "missing_funding_policy" in kwargs:
        metadata.setdefault("missing_funding_policy", kwargs.pop("missing_funding_policy"))
    if "bar_timestamp_semantics" in kwargs:
        metadata.setdefault("bar_timestamp_semantics", kwargs.pop("bar_timestamp_semantics"))
    hedge_type_alias = kwargs.pop("hedge_type", None)
    if hedge_type_alias is not None and "sizing" not in kwargs:
        kwargs["sizing"] = hedge_type_alias

    initial_capital = kwargs.pop("initial_capital", None)
    leverage = kwargs.pop("leverage", None)
    maintenance_ratio = kwargs.pop("maintenance_ratio", None)
    account = kwargs.pop("account", None)
    if account is None:
        account = AccountConfig(
            initial_capital=100_000.0 if initial_capital is None else float(initial_capital),
            leverage=1.0 if leverage is None else float(leverage),
            maintenance_ratio=0.005 if maintenance_ratio is None else float(maintenance_ratio),
        )

    legacy_slippage_supplied = "slippage" in kwargs
    legacy_slippage_value = kwargs.get("slippage")
    slippage_bps = kwargs.pop("slippage_bps", None)
    execution = kwargs.pop("execution", None)
    if slippage_bps is not None and execution is not None:
        raise ValueError("pass either execution=ExecutionConfig(...) or slippage_bps=..., not both")
    if slippage_bps is not None and legacy_slippage_supplied:
        raise ValueError("pass either slippage_bps or legacy slippage, not both")
    execution_supplied = execution is not None
    converted_legacy_slippage = False
    price_owner = _price_owner_without_slippage(mode_name, kwargs.get("backend", "auto"))
    if execution is None:
        if slippage_bps is not None:
            execution = ExecutionConfig(slippage_bps=float(slippage_bps))
        elif mode_name in {
            "intrabar_bracket",
            "intrabar_bracket_reference",
            "intrabar_bracket_rust",
            "portfolio",
        } and legacy_slippage_supplied:
            warnings.warn(
                "QuantBT native endpoints use slippage_bps as the source of truth; "
                "legacy slippage was converted to slippage_bps for compatibility.",
                DeprecationWarning,
                stacklevel=_caller_stacklevel(),
            )
            execution = ExecutionConfig(slippage_bps=float(legacy_slippage_value) * 10_000.0)
            converted_legacy_slippage = True
        else:
            execution = ExecutionConfig(slippage_bps=0.0)

    uses_legacy_costs = _uses_legacy_backtest_costs(
        mode_name or "single_signal",
        kwargs.get("sizing", "signal_notional"),
        kwargs.get("backend", "auto"),
        kwargs.get("walkforward_target_mode", ""),
    )
    if uses_legacy_costs:
        fee_rate = kwargs.get("fee_rate")
        if fee_rate is not None:
            if "fee" in kwargs:
                _require_legacy_fee_agreement(kwargs["fee"], fee_rate)
            kwargs["fee"] = float(fee_rate) * 2.0
        if not legacy_slippage_supplied and (slippage_bps is not None or execution_supplied):
            kwargs["slippage"] = execution.slippage_rate
    elif legacy_slippage_supplied and not converted_legacy_slippage and legacy_slippage_value is not None:
        try:
            _legacy_slip_nonzero = float(legacy_slippage_value) != 0.0
        except (TypeError, ValueError):
            _legacy_slip_nonzero = True
        if _legacy_slip_nonzero:
            advice = (
                f"This route has no `slippage_bps` either; its fill prices come from the {price_owner}."
                if price_owner is not None
                else "Pass `slippage_bps` (or `execution=ExecutionConfig(slippage_bps=...)`) instead."
            )
            warnings.warn(
                "QuantBT native endpoints ignore legacy `slippage`: the supplied value is "
                "not applied to execution. " + advice,
                UserWarning,
                stacklevel=_caller_stacklevel(),
            )
    if price_owner is not None and mode_name != "options" and execution.slippage_bps:
        # Options already refuse this setting by name.
        warnings.warn(
            f"`slippage_bps` is not applied on this route; its fill prices come from the {price_owner}.",
            UserWarning,
            stacklevel=_caller_stacklevel(),
        )

    dca_kwargs = kwargs.pop("dca_kwargs", {})
    for key in (
        "dca_base_notional",
        "dca_safety_notional",
        "dca_step_pct",
        "dca_step_scale",
        "dca_volume_scale",
        "dca_max_safety_orders",
        "dca_take_profit_pct",
        "dca_allow_same_bar_exit",
    ):
        if key in kwargs:
            dca_kwargs[key] = kwargs.pop(key)

    return EndpointConfig(account=account, execution=execution, dca_kwargs=dca_kwargs, metadata=metadata, **kwargs)


def _pop_dataclass_kwargs(kwargs: Dict, dataclass_type) -> Dict:
    fields = getattr(dataclass_type, "__dataclass_fields__", {})
    out = {}
    for key in list(fields):
        if key == "metadata":
            continue
        if key in kwargs:
            out[key] = kwargs.pop(key)
    return out


def _validate_native_order_ambiguity_config(config: EndpointConfig) -> None:
    limit = config.native_order_ambiguity_capture_limit
    if limit is None:
        return
    from .core.order_ambiguity import validate_native_order_ambiguity_limit

    validate_native_order_ambiguity_limit(limit)
    if (config.metadata.get("event_accounting_backend") == "native_currency_v1"
            or config.metadata.get("fill_replay_accounting_backend") == "native_currency_v1"
            or config.wfo_financial_provider is not None):
        raise NotImplementedError("native order ambiguity capture does not support native-currency accounting")
    mode = str(config.mode).lower().strip()
    if mode == "walk_forward":
        execution = config.wfo_execution_config
        if execution is None or execution.native_order_ambiguity_capture_limit != limit:
            raise NotImplementedError("native order ambiguity capture requires a matching event WFO execution config")
        _validate_native_order_ambiguity_config(execution)
        return
    if mode not in {"orders", "native_event_strategy"} or _resolve_backend(config) != "native_event":
        raise NotImplementedError("native order ambiguity capture requires a native-event command or callback route")
    if str(config.native_backend or "auto").lower().strip() not in {"auto", "rust"}:
        raise NotImplementedError("native order ambiguity capture requires the resolved Rust backend")
    if str(config.reactive_runtime).lower().strip() != "legacy_python_loop":
        raise NotImplementedError("native order ambiguity capture does not support numeric co-runtime or IR")


def _resolve_backend(config: EndpointConfig) -> str:
    backend = config.backend.lower().strip()
    if backend != "auto":
        if backend == "legacy_portfolio":
            return backend
        if backend not in {
            "legacy",
            "native_vectorized",
            "native_event",
            "native_portfolio",
            "native_option",
            "nautilus",
            "rust_intrabar",
        }:
            raise ValueError(f"unsupported backend={config.backend!r}")
        return backend
    mode = config.mode.lower().strip()
    sizing = config.sizing.lower().strip()
    if mode == "portfolio":
        return "native_portfolio"
    if mode == "options":
        return "native_option"
    if mode in ("pct_equity", "dca_ladder") or sizing in ("%_equity", "pct_equity", "dca_ladder", "dca"):
        return "legacy"
    if mode == "nautilus_validation":
        return "nautilus"
    if mode in ("orders", "basket", "arbitrage"):
        return "native_event"
    return "native_vectorized"


def _default_walkforward_scoring_backend(target_mode: str, optimization_mode: str) -> str:
    mode = str(target_mode).lower().strip()
    opt_mode = str(optimization_mode).lower().strip()
    if opt_mode == "mode_2_sbb":
        return "proxy"
    if mode in {"pct_equity", "%_equity", "signal_notional", "single_signal", "dca_ladder"}:
        return "endpoint"
    return "proxy"


def _make_walkforward_endpoint_scorer(
    config: EndpointConfig,
    target_mode: str,
    symbols=None,
    wf_config: Optional[WalkForwardConfig] = None,
    market_data=None,
    market_closes=None,
    market_highs=None,
    market_lows=None,
    market_datetime_index=None,
    meta_metric_support=False,
    market_hedge_ratios=None,
):
    if config.wfo_financial_provider is not None:
        from .backends.financial_wfo_scorer import FinancialWfoEndpointScorerV1
        return FinancialWfoEndpointScorerV1(config=config, wf_config=wf_config,
            symbols=symbols, meta_metric_support=meta_metric_support, market_data=market_data)
    return _WalkForwardEndpointScorer(
        config=config,
        target_mode=target_mode,
        symbols=symbols,
        wf_config=wf_config,
        market_data=market_data,
        market_closes=market_closes,
        market_highs=market_highs,
        market_lows=market_lows,
        market_datetime_index=market_datetime_index,
        market_hedge_ratios=market_hedge_ratios,
        **({"meta_metric_support": True} if meta_metric_support else {}),
    )


@dataclass
class QuantBTPreparedContext:
    """
    Run-local prepared market context for repeated endpoint replays.

    The context stores copied prepared market arrays and validates datetime /
    symbol signatures inside the backend on every replay. It is intentionally
    caller-owned and never a mutable global cache.
    """

    endpoint: QuantBTEndpoint
    mode: str
    idx: pd.DatetimeIndex
    symbols: list
    close_map: SeriesMap
    high_map: SeriesMap
    low_map: SeriesMap
    market_arrays: object
    backend: object
    frame: Optional[pd.DataFrame] = None
    runs: int = 0

    @classmethod
    def from_endpoint(
        cls,
        endpoint: QuantBTEndpoint,
        *,
        data=None,
        closes=None,
        highs=None,
        lows=None,
        datetime_index=None,
        symbols=None,
    ) -> "QuantBTPreparedContext":
        config = endpoint.config
        backend_name = _resolve_backend(config)
        mode = config.mode.lower().strip()
        sizing = config.sizing.lower().strip()

        if mode in {"single_signal", "signal_notional"} and backend_name == "native_vectorized" and sizing in {"signal_notional", "signal"}:
            frame = _standardize_frame(data, datetime_index=datetime_index)
            symbol_list = list(symbols or config.symbols or ["DEFAULT"])
            if len(symbol_list) != 1:
                raise ValueError("single-symbol prepared context requires exactly one symbol")
            symbol = symbol_list[0]
            close_map = {symbol: frame["close"]}
            high_map = {symbol: frame.get("high", frame["close"])}
            low_map = {symbol: frame.get("low", frame["close"])}
            backend = NativeVectorizedBackend(
                NativeVectorizedConfig(
                    account=config.account,
                    execution=config.execution,
                    fee_rate=config.v2_fee_rate,
                    use_funding=bool(config.use_funding),
                    target_runtime=config.target_runtime,
                )
            )
            market = backend.prepare_market_arrays(
                datetime_index=frame.index,
                closes=close_map,
                highs=high_map,
                lows=low_map,
                funding_rate=config.funding_rate,
                symbols=symbol_list,
            )
            return cls(
                endpoint=endpoint,
                mode="single_signal_notional",
                idx=frame.index,
                symbols=symbol_list,
                close_map=close_map,
                high_map=high_map,
                low_map=low_map,
                market_arrays=market,
                backend=backend,
                frame=frame,
            )

        if mode == "portfolio" and backend_name == "native_portfolio":
            market = closes if closes is not None else data
            symbol_list = symbols or config.symbols
            if not symbol_list:
                if not isinstance(market, Mapping) or not market:
                    raise ValueError("prepared portfolio context requires market data for at least one symbol")
                symbol_list = sorted(market, key=str)
            symbol_list = _unique_portfolio_symbols(symbol_list, "symbols")
            close_map, high_map, low_map, idx, symbol_list = _normalize_symbol_data(
                data=data,
                closes=closes,
                highs=highs,
                lows=lows,
                datetime_index=datetime_index,
                symbols=symbol_list,
                preserve_observations=True,
                portfolio_union=True,
            )
            fee_oneway = config.canonical_one_way_fee_rate
            backend = NativePortfolioBackend(
                NativePortfolioConfig(
                    account=config.account,
                    execution=config.execution,
                    fee_rate=fee_oneway,
                    use_funding=bool(config.use_funding),
                    report_level=config.report_level,
                )
            )
            market = backend.prepare_market_arrays(
                datetime_index=idx,
                closes=close_map,
                highs=high_map,
                lows=low_map,
                funding_rate=config.funding_rate,
                symbols=symbol_list,
            )
            return cls(
                endpoint=endpoint,
                mode="portfolio",
                idx=idx,
                symbols=list(symbol_list),
                close_map=close_map,
                high_map=high_map,
                low_map=low_map,
                market_arrays=market,
                backend=backend,
            )

        raise NotImplementedError(
            "prepared service context currently supports native_vectorized signal_notional "
            "and native_portfolio only; use normal backtest(...) for this endpoint"
        )

    @property
    def metadata(self) -> Dict[str, object]:
        return {
            "mode": self.mode,
            "symbols": tuple(self.symbols),
            "bars": int(len(self.idx)),
            "runs": int(self.runs),
            "market_signature": self.market_arrays.signature,
        }

    def backtest(self, *, signal=None, signal_col: Optional[str] = None, positions=None):
        """Replay a new signal or position matrix on the prepared market tape."""
        if self.mode == "single_signal_notional":
            result = self._run_single(signal=signal, signal_col=signal_col)
        elif self.mode == "portfolio":
            result = self._run_portfolio(positions=positions)
        else:  # pragma: no cover - guarded by constructor
            raise NotImplementedError(f"unsupported prepared context mode={self.mode!r}")
        self.runs += 1
        result.metadata.setdefault("prepared_service_context", self.metadata)
        self.endpoint._store_result(result)
        return result

    simulate = backtest

    def _run_single(self, *, signal=None, signal_col: Optional[str] = None):
        config = self.endpoint.config
        if signal is None:
            signal = _signal_from_data(self.frame, signal_col)
        if signal is None:
            raise ValueError("prepared single-symbol context requires signal or signal_col")
        markers = _warn_target_intrabar_columns(self.frame)
        raw = _series_to_raw_matrix(signal, self.idx)
        raw[np.isnan(raw)] = 0.0
        _validate_single_target_signal(raw)
        symbol = self.symbols[0]
        result = self.backend.run_signals(
            datetime_index=self.idx,
            positions={symbol: pd.Series(0.0, index=self.idx)},
            closes=self.close_map,
            highs=self.high_map,
            lows=self.low_map,
            funding_rate=config.funding_rate,
            contract_size=config.contract_size,
            leverage=config.account.leverage,
            alloc_per_trade=config.alloc_per_trade,
            hedge_type=config.sizing,
            use_pyramiding=config.use_pyramiding,
            symbols=self.symbols,
            market_arrays=self.market_arrays,
            raw_signal_matrix=raw,
            instruments=config.instruments,
            qty_step=config.qty_step,
            lot_size=config.lot_size,
            slot_size=config.slot_size,
            min_qty=config.min_qty,
            min_notional=config.min_notional,
        )
        if markers:
            result.metadata["intrabar_misuse_markers"] = markers
            result.metadata["certification_status"] = "uncertified_intrabar_columns_on_close_target"
        return result

    def _run_portfolio(self, *, positions=None):
        if positions is None:
            raise ValueError("prepared portfolio context requires positions")
        config = self.endpoint.config
        raw = _positions_to_raw_matrix(positions, self.idx, self.symbols)
        return self.backend.run_signals(
            positions=None,
            closes=None,
            datetime_index=self.idx,
            symbols=self.symbols,
            mode=config.portfolio_mode,
            alloc_per_trade=config.alloc_per_trade,
            contract_size=config.contract_size,
            hedge_type=config.sizing if config.sizing else "notional",
            leverage=config.account.leverage,
            maintenance_ratio=config.account.maintenance_ratio,
            asset_type=config.asset_type,
            use_pyramiding=config.use_pyramiding,
            betas=config.betas,
            risk_lookback=config.risk_lookback,
            market_arrays=self.market_arrays,
            raw_signal_matrix=raw,
            instruments=config.instruments,
            qty_step=config.qty_step,
            lot_size=config.lot_size,
            slot_size=config.slot_size,
            min_qty=config.min_qty,
            min_notional=config.min_notional,
            report_level=config.report_level,
        )


class _WalkForwardEndpointScorer:
    """
    Endpoint-backed WFO scorer with run-local prepared market array reuse.

    The cache is intentionally scoped to one scorer instance, which is created
    for one `QuantBTEndpoint.backtest(...)` call. It never caches by pandas
    object identity and every prepared reuse is validated by backend signatures.
    """

    def __init__(
        self,
        config: EndpointConfig,
        target_mode: str,
        symbols=None,
        wf_config: Optional[WalkForwardConfig] = None,
        market_data=None,
        market_closes=None,
        market_highs=None,
        market_lows=None,
        market_datetime_index=None,
        *,
        market_hedge_ratios=None,
        meta_metric_support=False,
    ):
        self.config = config
        self.target_mode = str(target_mode).lower().strip()
        self.score_config = _walkforward_scoring_config(config, self.target_mode)
        from .optimization.execution_trial_output import execution_trial_config
        self._execution_trial_config = execution_trial_config(self.score_config,
            route=self.target_mode, metadata={} if wf_config is None else wf_config.metadata)
        self.symbols = None if symbols is None and config.symbols is None else list(symbols or config.symbols or [])
        self.wf_config = wf_config
        self.market_data = market_data
        self.market_closes = market_closes
        self.market_highs = market_highs
        self.market_lows = market_lows
        self.market_datetime_index = market_datetime_index
        self.market_hedge_ratios = market_hedge_ratios
        self.meta_metric_support = bool(meta_metric_support)
        self.mode5_metric_policy = None
        if wf_config is not None and wf_config.mode5_calibration is not None:
            from .mode5.continuous_binding import ContinuousMode5Calibration
            from .mode5.continuous_runtime import ContinuousMode5MetricPolicy
            from .mode5.evaluation import Mode5MetricPolicy
            policy = (ContinuousMode5MetricPolicy
                if isinstance(wf_config.mode5_calibration, ContinuousMode5Calibration)
                else Mode5MetricPolicy)
            self.mode5_metric_policy = policy(wf_config.mode5_calibration)
        if config.wfo_execution_config is not None:
            self.meta_account_authority = "existing_execution_endpoint_continuous_account"
        self._meta_witness = None
        if self.meta_metric_support and self.target_mode in {"basket", "arbitrage"}:
            from .optimization.meta_selection.domains.package_contract import package_execution_contract, validate_package_market
            from .walkforward import _infer_datetime_index
            contract = package_execution_contract(config, wf_config, symbols=self.symbols)
            if any(value is not None for value in (market_closes, market_highs, market_lows)):
                raise ValueError("META_ROUTE_UNSUPPORTED: package meta requires one authoritative OHLC mapping")
            validate_package_market(market_data, _infer_datetime_index(market_data, market_datetime_index), contract.universe)
            self.score_config = replace(self.score_config, symbols=list(contract.universe))
        if self.meta_metric_support and self.target_mode == "portfolio":
            from .optimization.meta_selection.domains.portfolio_contract import portfolio_execution_contract, validate_portfolio_market
            from .walkforward import _infer_datetime_index
            contract = portfolio_execution_contract(config, wf_config, symbols=self.symbols, require_universe=True)
            if any(value is not None for value in (market_closes, market_highs, market_lows)):
                raise ValueError("META_ROUTE_UNSUPPORTED: portfolio meta requires one authoritative OHLC mapping")
            validate_portfolio_market(market_data, _infer_datetime_index(market_data, market_datetime_index), contract.universe)
            self.score_config = replace(self.score_config, symbols=list(contract.universe))
        if self.meta_metric_support:
            if wf_config is None:
                raise NotImplementedError("META_METRIC_SUPPORT_MISSING: WFO metric contract required")
            from .optimization.meta_selection.observer import ResultMetricAdapter, canonical_metric_contract, economics_identity
            self._meta_adapter = ResultMetricAdapter(canonical_metric_contract(
                trading_days=wf_config.scoring_trading_days,
                accepted_contract_units=(self.target_mode in {"pct_equity", "%_equity"}),
            ))
            self._meta_economics_id = economics_identity(self.score_config, symbols=self.symbols)
        self.use_prepared_cache = bool((wf_config.metadata if wf_config is not None else {}).get("use_prepared_scoring_cache", True))
        self.use_scalar_trial_scoring = bool(
            (wf_config.metadata if wf_config is not None else {}).get("use_scalar_trial_scoring", True)
            and not self.meta_metric_support
            and self.mode5_metric_policy is None
        )
        self.prepared_scoring_report_level = str(
            (wf_config.metadata if wf_config is not None else {}).get("prepared_scoring_report_level", "minimal")
        )
        self._single_backend = None
        self._single_market_maps = {}
        self._single_market_cache = {}
        self._single_full_market_cache: dict[tuple[str, ...], PreparedMarketArrays] = {}
        self._single_market_view_cache: dict[tuple[tuple[str, ...], int, int, int], PreparedMarketArrays] = {}
        self._portfolio_backend = None
        self._portfolio_market_maps = {}
        self._portfolio_market_cache = {}
        self._native_prepared_wfo = None
        if wf_config is not None:
            from .backends.native_wfo_public import NativePreparedPublicWfoScorerV1

            native_config = config
            if self.target_mode in {"pct_equity", "%_equity"} and self.symbols and len(self.symbols) == 1:
                native_config = _bind_legacy_single_inputs(config, str(self.symbols[0]))
                native_config = replace(native_config, symbols=["DEFAULT"])
            self._native_prepared_wfo = NativePreparedPublicWfoScorerV1(
                config=native_config,
                target_mode=self.target_mode,
                wf_config=wf_config,
                meta_metric_support=self.meta_metric_support,
            )
        self._stats = {
            "enabled": bool(self.use_prepared_cache),
            "target_mode": self.target_mode,
            "backend": self.score_config.backend,
            "market_cache_hits": 0,
            "market_cache_misses": 0,
            "market_cache_entries": 0,
            "prepared_runs": 0,
            "scalar_runs": 0,
            "fallback_runs": 0,
            "market_prepare_seconds": 0.0,
            "full_market_prepare_seconds": 0.0,
            "market_view_seconds": 0.0,
            "full_market_cache_hits": 0,
            "full_market_cache_misses": 0,
            "prepared_window_view_hits": 0,
            "prepared_window_view_misses": 0,
            "signal_pack_seconds": 0.0,
            "signal_no_copy_hits": 0,
            "kernel_score_seconds": 0.0,
            "metric_report_seconds": 0.0,
        }
        if self.meta_metric_support:
            self._stats["meta_metric_evidence"] = {
                "requested_scalar_trial_scoring": bool(wf_config.metadata.get("use_scalar_trial_scoring", True)),
                "reference_fallback": "original_result_required_not_scalar_placeholder",
                "prepared_witness": "qualified_same_pass_native_support_only",
            }

    def validate_walkforward_plan(self, index, folds) -> None:
        """Use the study's market calendar before any prepared or fallback score."""
        if self.wf_config is None or self.wf_config.calendar_contract == "legacy_v1":
            return
        from .walkforward import _align_data_to_datetime_index

        positional_clock = index if self.market_datetime_index is not None else None
        self.market_data = _align_data_to_datetime_index(
            self.market_data, index, calendar_contract=self.wf_config.calendar_contract,
            positional_clock=positional_clock,
        )
        self.market_datetime_index = index
        if self.wf_config.calendar_contract == "intersection_v2":
            self.market_closes, self.market_highs, self.market_lows = (
                _walkforward_price_series(prices, index)
                for prices in (self.market_closes, self.market_highs, self.market_lows)
            )

    def bind_walkforward_context(self, context) -> None:
        """Bind one run-local prepared WFO snapshot to this scorer instance."""
        self.market_data = context.data
        self.market_datetime_index = context.datetime_index
        self._portfolio_market_maps.clear()
        self._portfolio_market_cache.clear()
        self._stats["walkforward_context_signature"] = context.signature
        if self.meta_metric_support and self.wf_config.metadata.get("use_prepared_meta_witness", True):
            self._meta_witness = context.metric_witness(self.score_config)
        if self._native_prepared_wfo is not None:
            self._native_prepared_wfo.bind_walkforward_context(context)

    def wfo_execution_reuse_contract(self) -> Dict[str, object] | None:
        """Expose only the narrow pure-native score contract to WFO reuse.

        The ordinary prepared/vectorized scorer may construct Python reports or
        route through user-visible callbacks.  PERF-05 intentionally does not
        cache that broader surface.  It can reuse only the typed fresh-account
        terminal metrics provided by the prepared Rust scorer below it.
        """

        if self._native_prepared_wfo is None or self.mode5_metric_policy is not None:
            return None
        contract = self._native_prepared_wfo.wfo_execution_reuse_contract()
        return None if contract is None else dict(contract)

    def deterministic_is_shard_reuse_contract(self):
        """Opt-in purity declaration, never inferred from an opaque callback."""
        metadata = {} if self.wf_config is None else self.wf_config.metadata
        if metadata.get("deterministic_is_shard_reuse") != "no_rng_v1":
            return None
        return {"schema": "deterministic-is-shard-reuse-v1", "no_rng": True}

    def score_batch(self, tasks: Sequence[Dict[str, object]]) -> list[Dict[str, float]]:
        """Score one candidate's fold/shard batch without changing WFO selection.

        The native adapter can return a complete fresh-account scalar batch in
        one Rust boundary. Any unsupported ``auto`` route falls back to this
        class's historical one-task endpoint scorer in exactly task order.
        """

        entries = tuple(tasks)
        if not entries:
            return []
        if self._native_prepared_wfo is not None and self.mode5_metric_policy is None:
            from .optimization.work_lineage import observe_prepared_score_batch

            metrics = observe_prepared_score_batch(self._native_prepared_wfo.score_batch, entries)
            if metrics is not None:
                return metrics
        from .optimization.work_lineage import physical_task
        metrics = []
        for ordinal, task in enumerate(entries):
            with physical_task(ordinal, allow_unplanned=True):
                metrics.append(self(
                    data=task["data"],
                    output=task["output"],
                    index=task["index"],
                    fold=task["fold"],
                    params=task["params"],
                    context=str(task["context"]),
                    trading_days=int(task["trading_days"]),
                    _quantbt_prepared_window=task.get("_quantbt_prepared_window"),
                ))
        return metrics

    def __call__(
        self,
        data,
        output,
        index,
        fold,
        params,
        context: str,
        trading_days: int,
        _quantbt_prepared_window=None,
    ) -> Dict[str, float]:
        if self.meta_metric_support and self.target_mode in {"basket", "arbitrage"}:
            from .optimization.meta_selection.domains.package_contract import validate_package_payload
            validate_package_payload(output, index)
        if self.meta_metric_support and self.target_mode == "portfolio":
            from .optimization.meta_selection.domains.portfolio_contract import validate_portfolio_payload
            validate_portfolio_payload(output, index, self.symbols)
        if self.meta_metric_support and self.target_mode == "dca_ladder":
            from .optimization.meta_selection.domains.scalar_contract import validate_scalar_payload
            validate_scalar_payload(output, index, self.target_mode)
        try:
            if self.mode5_metric_policy is not None and context == "mode5.selected_audit":
                result = self._score_fallback(data=data, output=output, index=index, report_level="audit")
            elif self._can_score_single_vectorized_prepared(output):
                result = self._score_single_vectorized_prepared(
                    output=output,
                    index=index,
                    trading_days=trading_days,
                    prepared_window=_quantbt_prepared_window,
                )
            elif self._can_score_portfolio_prepared(output):
                result = self._score_portfolio_prepared(
                    output=output,
                    index=index,
                    trading_days=trading_days,
                )
            else:
                result = self._score_fallback(data=data, output=output, index=index)
            if self.mode5_metric_policy is not None:
                return self.mode5_metric_policy.score(result, index)
            report_started = perf_counter()
            report = result.full_report(trading_days=trading_days, scope="full")
            self._stats["metric_report_seconds"] += perf_counter() - report_started
        except Exception as exc:
            raise RuntimeError(
                "walk-forward endpoint scoring failed during "
                f"{context} for fold_id={fold.fold_id}; target_mode={self.target_mode!r}; params={params}"
            ) from exc
        metrics = {
            "sharpe": float(report.get("sharpe", 0.0)),
            "turnover": float(report.get("num_trades", 0.0)),
            "trade_count": float(report.get("num_trades", 0.0)),
            "mean_return": float(report.get("total_return_pct", 0.0)) / 100.0,
            "volatility": 0.0,
            "max_drawdown_pct": float(report.get("max_drawdown_pct", 0.0)),
            "profit_factor": float(report.get("profit_factor", 0.0)),
        }
        if self.meta_metric_support:
            from .optimization.meta_selection.common import wire
            from .optimization.meta_selection.observer import market_signature
            signature = (self._meta_witness.market_signature(data, index)
                         if self._meta_witness is not None
                         else market_signature(data, index, config=self.score_config))
            metrics["meta_observation"] = wire(self._meta_adapter.observe(result, expected_index=index,
                economics_id=self._meta_economics_id, input_signature=signature, report=report,
                execution_config=self.score_config, prepared_witness=self._meta_witness))
        return metrics

    def prepared_cache_metadata(self) -> Dict[str, object]:
        meta = dict(self._stats)
        if self._meta_witness is not None:
            meta["meta_witness"] = self._meta_witness.metadata
        meta["market_cache_entries"] = (
            len(self._portfolio_market_cache)
            + len(self._single_market_cache)
            + len(self._single_market_view_cache)
        )
        meta["prepared_full_market_entries"] = len(self._single_full_market_cache)
        meta["prepared_scoring_report_level"] = self.prepared_scoring_report_level
        meta["use_scalar_trial_scoring"] = self.use_scalar_trial_scoring
        meta["execution_trial_output"] = ({} if self.wf_config is None
            else self.wf_config.metadata).get("execution_trial_output", "endpoint")
        if self._native_prepared_wfo is not None:
            meta["native_prepared_wfo"] = self._native_prepared_wfo.metadata()
        meta["available"] = (
            self._prepared_single_available()
            or (self.target_mode == "portfolio" and self.score_config.backend == "native_portfolio")
        )
        return meta

    def release_prepared_state(self) -> None:
        """Release run-local market snapshots after WFO metadata is captured."""
        if self._native_prepared_wfo is not None:
            self._native_prepared_wfo.close()
        self._meta_witness = None
        self.market_data = None
        self.market_closes = None
        self.market_highs = None
        self.market_lows = None
        self.market_datetime_index = None
        self.market_hedge_ratios = None
        self._single_market_maps.clear()
        self._single_market_cache.clear()
        self._single_full_market_cache.clear()
        self._single_market_view_cache.clear()
        self._portfolio_market_maps.clear()
        self._portfolio_market_cache.clear()
        self._single_backend = None
        self._portfolio_backend = None

    def _prepared_single_available(self) -> bool:
        return (
            self.score_config.mode == "signal_notional"
            and _resolve_backend(self.score_config) == "native_vectorized"
        )

    def _can_score_single_vectorized_prepared(self, output) -> bool:
        return (
            self.use_prepared_cache
            and self._prepared_single_available()
            and isinstance(output, pd.Series)
        )

    def _can_score_portfolio_prepared(self, output) -> bool:
        return (
            self.use_prepared_cache
            and self.score_config.mode == "portfolio"
            and self.score_config.backend == "native_portfolio"
            and isinstance(output, (pd.DataFrame, dict))
        )

    def _score_fallback(self, data, output, index, report_level=None):
        self._stats["fallback_runs"] += 1
        score_config = (self._execution_trial_config if report_level is None
            else replace(self.score_config, report_level=report_level))
        temp = QuantBTEndpoint(score_config)
        symbol_list = self._symbol_list(output)
        if self.market_closes is not None and score_config.mode in {"portfolio", "arbitrage", "basket"}:
            inputs = dict(closes=self.market_closes, highs=self.market_highs, lows=self.market_lows,
                          datetime_index=index, symbols=symbol_list)
            if score_config.mode == "portfolio":
                return temp.backtest(positions=output, **inputs)
            return temp.backtest(signal=output, hedge_ratios=self.market_hedge_ratios, **inputs)
        sliced_data = _slice_wf_data_to_index(data, index)
        from .wfo_execution import EXECUTION_ROUTES, execute_window
        if self.target_mode in EXECUTION_ROUTES:
            return execute_window(score_config, sliced_data, output.slice(index), symbols=symbol_list)
        if self.score_config.mode == "portfolio":
            return temp.backtest(data=sliced_data, positions=output, symbols=symbol_list)
        return temp.backtest(
            data=sliced_data, signal=output, symbols=symbol_list, hedge_ratios=self.market_hedge_ratios,
        )

    def _score_single_vectorized_prepared(
        self,
        output: pd.Series,
        index,
        trading_days: int,
        prepared_window=None,
    ):
        # WFO owns UTC canonical indexes.  Preserve identity only when a
        # private positional certificate accompanies the exact object; every
        # ordinary caller retains the historic normalization path.
        idx = (
            index
            if isinstance(index, pd.DatetimeIndex)
            and str(index.tz) == "UTC"
            and prepared_window is not None
            else _ensure_utc_index(index)
        )
        symbol_list = self._symbol_list(output)
        close_map, high_map, low_map = self._single_maps(symbol_list)
        backend = self._single_backend_instance()
        market = self._prepared_single_market_view(
            backend=backend,
            index=index,
            normalized_index=idx,
            symbols=symbol_list,
            closes=close_map,
            highs=high_map,
            lows=low_map,
            prepared_window=prepared_window,
        )
        if market is None:
            cache_key = self._market_cache_key(idx, symbol_list)
            market = self._single_market_cache.get(cache_key)
            if market is None:
                prepare_started = perf_counter()
                market = backend.prepare_market_arrays(
                    datetime_index=idx,
                    closes=close_map,
                    highs=high_map,
                    lows=low_map,
                    funding_rate=self.score_config.funding_rate,
                    symbols=symbol_list,
                )
                self._single_market_cache[cache_key] = market
                self._stats["market_cache_misses"] += 1
                self._stats["market_prepare_seconds"] += perf_counter() - prepare_started
            else:
                self._stats["market_cache_hits"] += 1
        else:
            # A prepared tape view is an equivalent run-local market cache
            # hit/miss from the historic public metadata perspective.
            idx = market.idx

        signal_started = perf_counter()
        raw_signals, signal_no_copy = _series_to_raw_matrix_prepared(output, idx)
        self._stats["signal_pack_seconds"] += perf_counter() - signal_started
        self._stats["signal_no_copy_hits"] += int(signal_no_copy)
        self._stats["prepared_runs"] += 1
        run_started = perf_counter()
        runner = backend.score_signals if self.use_scalar_trial_scoring else backend.run_signals
        kwargs = dict(
            positions={symbol_list[0]: output},
            closes=close_map,
            highs=high_map,
            lows=low_map,
            datetime_index=idx,
            funding_rate=self.score_config.funding_rate,
            contract_size=self.score_config.contract_size,
            leverage=self.score_config.account.leverage,
            alloc_per_trade=self.score_config.alloc_per_trade,
            hedge_type=self.score_config.sizing,
            use_pyramiding=self.score_config.use_pyramiding,
            symbols=symbol_list,
            market_arrays=market,
            raw_signal_matrix=raw_signals,
            instruments=self.score_config.instruments,
            qty_step=self.score_config.qty_step,
            lot_size=self.score_config.lot_size,
            slot_size=self.score_config.slot_size,
            min_qty=self.score_config.min_qty,
            min_notional=self.score_config.min_notional,
            _validated_prepared_market=market.idx is idx,
        )
        if self.use_scalar_trial_scoring:
            result = runner(trading_days=int(trading_days), **kwargs)
            self._stats["scalar_runs"] += 1
        else:
            result = runner(**kwargs)
        self._stats["kernel_score_seconds"] += perf_counter() - run_started
        return result

    def _prepared_single_market_view(
        self,
        *,
        backend: NativeVectorizedBackend,
        index,
        normalized_index: pd.DatetimeIndex,
        symbols: Sequence[str],
        closes: Mapping[str, pd.Series],
        highs: Mapping[str, pd.Series],
        lows: Mapping[str, pd.Series],
        prepared_window,
    ) -> PreparedMarketArrays | None:
        """Return a no-copy market view for one certified WFO window.

        The descriptor is deliberately private and must originate from the
        active ``PreparedWalkForwardContext``.  Any missing, recreated, or
        inconsistent index falls back to the historical per-window packer.
        """

        if not isinstance(index, pd.DatetimeIndex) or prepared_window is None:
            return None
        window_index = getattr(prepared_window, "index", None)
        try:
            start = int(getattr(prepared_window, "start"))
            stop = int(getattr(prepared_window, "stop"))
        except (AttributeError, TypeError, ValueError):
            return None
        if (
            window_index is not index
            or normalized_index is not index
            or not 0 <= start < stop
            or stop - start != len(index)
        ):
            return None
        full_index = self.market_datetime_index
        if not isinstance(full_index, pd.DatetimeIndex):
            return None
        if (
            not 0 <= start < stop <= len(full_index)
            or full_index[start] != index[0]
            or full_index[stop - 1] != index[-1]
            or not full_index[start:stop].equals(index)
        ):
            return None

        symbol_key = tuple(str(symbol) for symbol in symbols)
        parent = self._single_full_market_cache.get(symbol_key)
        if parent is None:
            started = perf_counter()
            parent = backend.prepare_market_arrays(
                datetime_index=full_index,
                closes=dict(closes),
                highs=dict(highs),
                lows=dict(lows),
                funding_rate=self.score_config.funding_rate,
                symbols=list(symbols),
            )
            self._single_full_market_cache[symbol_key] = parent
            elapsed = perf_counter() - started
            self._stats["full_market_cache_misses"] += 1
            self._stats["full_market_prepare_seconds"] += elapsed
            self._stats["market_prepare_seconds"] += elapsed
        else:
            self._stats["full_market_cache_hits"] += 1

        view_key = (symbol_key, id(index), start, stop)
        cached = self._single_market_view_cache.get(view_key)
        if cached is not None and cached.idx is index:
            self._stats["prepared_window_view_hits"] += 1
            self._stats["market_cache_hits"] += 1
            return cached
        started = perf_counter()
        try:
            view = slice_prepared_market_arrays(parent, start=start, stop=stop, idx=index)
        except ValueError:
            return None
        self._single_market_view_cache[view_key] = view
        self._stats["prepared_window_view_misses"] += 1
        self._stats["market_cache_misses"] += 1
        self._stats["market_view_seconds"] += perf_counter() - started
        return view

    def _score_portfolio_prepared(self, output, index, trading_days: int):
        idx = _ensure_utc_index(index)
        symbol_list = self._symbol_list(output)
        signal_started = perf_counter()
        raw_signals = _positions_to_raw_matrix(output, idx, symbol_list)
        self._stats["signal_pack_seconds"] += perf_counter() - signal_started
        backend = self._portfolio_backend_instance()
        cache_key = (tuple(symbol_list), hashlib.sha256(idx.asi8.tobytes()).digest())
        market = self._portfolio_market_cache.get(cache_key)
        if market is None:
            prepare_started = perf_counter()
            close_map, high_map, low_map = self._portfolio_maps(symbol_list)
            market = backend.prepare_market_arrays(
                datetime_index=idx,
                closes=close_map,
                highs=high_map,
                lows=low_map,
                funding_rate=self.score_config.funding_rate,
                symbols=symbol_list,
            )
            self._portfolio_market_cache[cache_key] = market
            self._stats["market_cache_misses"] += 1
            self._stats["market_prepare_seconds"] += perf_counter() - prepare_started
        else:
            self._stats["market_cache_hits"] += 1

        self._stats["prepared_runs"] += 1
        run_started = perf_counter()
        runner = backend.score_signals if self.use_scalar_trial_scoring else backend.run_signals
        kwargs = dict(
            positions=None,
            closes=None,
            datetime_index=idx,
            symbols=symbol_list,
            mode=self.score_config.portfolio_mode,
            alloc_per_trade=self.score_config.alloc_per_trade,
            contract_size=self.score_config.contract_size,
            hedge_type=self.score_config.sizing if self.score_config.sizing else "notional",
            leverage=self.score_config.account.leverage,
            maintenance_ratio=self.score_config.account.maintenance_ratio,
            asset_type=self.score_config.asset_type,
            use_pyramiding=self.score_config.use_pyramiding,
            betas=self.score_config.betas,
            risk_lookback=self.score_config.risk_lookback,
            market_arrays=market,
            raw_signal_matrix=raw_signals,
            instruments=self.score_config.instruments,
            qty_step=self.score_config.qty_step,
            lot_size=self.score_config.lot_size,
            slot_size=self.score_config.slot_size,
            min_qty=self.score_config.min_qty,
            min_notional=self.score_config.min_notional,
            report_level=self.prepared_scoring_report_level,
        )
        if self.use_scalar_trial_scoring:
            result = runner(trading_days=int(trading_days), **kwargs)
            self._stats["scalar_runs"] += 1
        else:
            result = runner(**kwargs)
        self._stats["kernel_score_seconds"] += perf_counter() - run_started
        return result

    def _single_backend_instance(self) -> NativeVectorizedBackend:
        if self._single_backend is None:
            self._single_backend = NativeVectorizedBackend(
                NativeVectorizedConfig(
                    account=self.score_config.account,
                    execution=self.score_config.execution,
                    fee_rate=self.score_config.v2_fee_rate,
                    use_funding=bool(self.score_config.use_funding),
                    target_runtime=self.score_config.target_runtime,
                )
            )
        return self._single_backend

    def _portfolio_backend_instance(self) -> NativePortfolioBackend:
        if self._portfolio_backend is None:
            fee_oneway = self.score_config.canonical_one_way_fee_rate
            self._portfolio_backend = NativePortfolioBackend(
                NativePortfolioConfig(
                    account=self.score_config.account,
                    execution=self.score_config.execution,
                    fee_rate=fee_oneway,
                    use_funding=bool(self.score_config.use_funding),
                    report_level=self.prepared_scoring_report_level,
                )
            )
        return self._portfolio_backend

    def _single_maps(self, symbol_list):
        key = tuple(symbol_list)
        if key not in self._single_market_maps:
            if self.market_closes is not None or isinstance(self.market_data, dict):
                close_map, high_map, low_map, _idx, _symbols = _normalize_symbol_data(
                    data=self.market_data,
                    closes=self.market_closes,
                    highs=self.market_highs,
                    lows=self.market_lows,
                    datetime_index=self.market_datetime_index,
                    symbols=symbol_list,
                )
            else:
                frame = _standardize_frame(self.market_data, datetime_index=self.market_datetime_index)
                symbol = symbol_list[0]
                close_map = {symbol: frame["close"]}
                high_map = {symbol: frame.get("high", frame["close"])}
                low_map = {symbol: frame.get("low", frame["close"])}
            self._single_market_maps[key] = (close_map, high_map, low_map)
        return self._single_market_maps[key]

    def _portfolio_maps(self, symbol_list):
        key = tuple(symbol_list)
        if key not in self._portfolio_market_maps:
            close_map, high_map, low_map, _idx, _symbols = _normalize_symbol_data(
                data=self.market_data,
                closes=self.market_closes,
                highs=self.market_highs,
                lows=self.market_lows,
                datetime_index=self.market_datetime_index,
                symbols=symbol_list,
                preserve_observations=True,
            )
            self._portfolio_market_maps[key] = (close_map, high_map, low_map)
        return self._portfolio_market_maps[key]

    def _symbol_list(self, output) -> list:
        if self.symbols:
            return list(self.symbols)
        if self.score_config.mode == "portfolio":
            return _portfolio_target_symbols(output, None)
        if isinstance(output, pd.DataFrame):
            return list(output.columns)
        if isinstance(output, dict):
            return list(output.keys())
        return ["DEFAULT"]

    @staticmethod
    def _market_cache_key(index: pd.DatetimeIndex, symbols: Sequence[str]):
        idx = _ensure_utc_index(index)
        first = None if len(idx) == 0 else int(idx.asi8[0])
        last = None if len(idx) == 0 else int(idx.asi8[-1])
        return (tuple(symbols), int(len(idx)), first, last)


def _walkforward_scoring_config(config: EndpointConfig, target_mode: str) -> EndpointConfig:
    mode = str(target_mode).lower().strip()
    from .wfo_execution import EXECUTION_ROUTES
    if mode in EXECUTION_ROUTES:
        if config.wfo_execution_config is None:
            raise ValueError("execution WFO requires an explicit financial endpoint config")
        return config.wfo_execution_config
    if mode in {"pct_equity", "%_equity"}:
        return replace(config, mode="pct_equity", backend="legacy", sizing="%_equity")
    if mode == "dca_ladder":
        return replace(config, mode="dca_ladder", backend="legacy", sizing="dca_ladder")
    if mode in {"signal_notional", "single_signal"}:
        return replace(config, mode="signal_notional", backend=config.backend, sizing="signal_notional")
    if mode in {"notional", "unit"}:
        return replace(config, mode="single_signal", backend=config.backend, sizing=mode)
    if mode == "portfolio":
        return replace(config, mode="portfolio", backend="native_portfolio")
    if mode in {"basket", "arbitrage"}:
        return replace(config, mode=mode)
    raise NotImplementedError(f"endpoint scoring is not implemented for walk-forward target_mode={target_mode!r}")


def _strict_lookup_frame(data, datetime_index=None, *, source_timezone: Optional[str] = None) -> pd.DataFrame:
    if not isinstance(data, pd.DataFrame):
        raise ValueError("intrabar endpoint requires a DataFrame when intent is not supplied explicitly")
    frame = data.copy().rename(
        columns={
            "Datetime": "timestamp",
            "Date": "timestamp",
            "Timestamp": "timestamp",
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
    )
    if datetime_index is not None:
        frame.index = _endpoint_strict_index(datetime_index, source_timezone=source_timezone)
    elif "timestamp" in frame.columns:
        frame = frame.set_index(_endpoint_strict_index(frame["timestamp"], source_timezone=source_timezone))
    else:
        frame.index = _endpoint_strict_index(frame.index, source_timezone=source_timezone)
    return frame


def _endpoint_strict_index(value, *, source_timezone: Optional[str] = None) -> pd.DatetimeIndex:
    raw = pd.DatetimeIndex(pd.to_datetime(value, errors="raise"))
    if raw.tz is None:
        if source_timezone is None:
            raise ValueError("intrabar endpoint received timezone-naive data; pass metadata={'source_timezone': ...}")
        raw = raw.tz_localize(source_timezone)
    return raw.tz_convert("UTC")


def _execution_contract_from_config(config: EndpointConfig) -> ExecutionContract:
    meta = config.metadata.get("execution_contract")
    if meta:
        return ExecutionContract.from_metadata(meta)
    contract_id = str(config.metadata.get("execution_contract_id", "intrabar_bracket_v1"))
    if contract_id == "intrabar_bracket_v1":
        return ExecutionContract.intrabar_bracket()
    return ExecutionContract.from_metadata({"engine_id": contract_id})


def _session_policy_from_config(config: EndpointConfig) -> Optional[SessionExecutionPolicy]:
    return SessionExecutionPolicy.from_metadata(config.metadata.get("session_policy"))


def _tick_size_for_symbol(instruments, symbol: str, default: float = 0.0) -> float:
    if isinstance(default, dict):
        fallback = float(default.get(symbol, 0.0))
    else:
        fallback = float(default or 0.0)
    if instruments is None:
        return fallback
    if isinstance(instruments, dict):
        inst = instruments.get(symbol)
        return fallback if inst is None else float(getattr(inst, "tick_size", fallback))
    for inst in instruments:
        if getattr(inst, "symbol", None) == symbol:
            return float(getattr(inst, "tick_size", fallback))
    return fallback


def _prepared_profile_signature(data_signature: str, profile: Dict) -> str:
    payload = dict(profile)
    payload["data_signature"] = data_signature
    raw = json.dumps(_jsonable(payload), sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _intrabar_intent_from_endpoint_input(
    *,
    frame: Optional[pd.DataFrame],
    index: pd.DatetimeIndex,
    signal,
    signal_col: Optional[str],
    intent_cols: Dict[str, str],
    level_mode: IntrabarLevelMode,
    multi_tp=None,
) -> IntrabarIntentTape:
    from .core.ohlcv_input_contract import validate_intrabar_intent_columns
    validate_intrabar_intent_columns(intent_cols)
    signed_signal = None
    if signal is not None:
        signed_signal = _strict_series_values(signal, index, name="signal")
    elif signal_col is not None:
        signed_signal = _strict_frame_col_values(frame, index, signal_col, dtype=float)
    elif "entry_signal" in intent_cols:
        signed_signal = _strict_frame_col_values(frame, index, intent_cols["entry_signal"], dtype=float)
    elif "signal" in intent_cols:
        signed_signal = _strict_frame_col_values(frame, index, intent_cols["signal"], dtype=float)

    if "entry_side" in intent_cols:
        entry_side = np.sign(_strict_frame_col_values(frame, index, intent_cols["entry_side"], dtype=float)).astype(np.int8)
    elif signed_signal is not None:
        entry_side = np.sign(signed_signal).astype(np.int8)
    else:
        raise ValueError("intrabar endpoint requires signal/signal_col or intent_cols['entry_side']")

    if "entry_size" in intent_cols:
        entry_size = np.abs(_strict_frame_col_values(frame, index, intent_cols["entry_size"], dtype=float))
    elif signed_signal is not None:
        entry_size = np.abs(signed_signal)
    else:
        raise ValueError("intrabar endpoint requires intent_cols['entry_size'] when no signed signal is supplied")

    return IntrabarIntentTape.from_arrays(
        entry_side=entry_side,
        entry_size=entry_size,
        stop_value=_optional_intent_col(frame, index, intent_cols, "stop_value"),
        take_profit_value=_optional_intent_col(frame, index, intent_cols, "take_profit_value"),
        trailing_value=_optional_intent_col(frame, index, intent_cols, "trailing_value"),
        technical_exit=_optional_intent_col(frame, index, intent_cols, "technical_exit", dtype=bool),
        exit_long=_optional_intent_col(frame, index, intent_cols, "exit_long", dtype=bool),
        exit_short=_optional_intent_col(frame, index, intent_cols, "exit_short", dtype=bool),
        level_mode=level_mode,
        multi_tp=multi_tp,
    )


def _strict_series_values(series, index: pd.DatetimeIndex, *, name: str) -> np.ndarray:
    if not isinstance(series, pd.Series):
        series = pd.Series(series, index=index)
    s = series.copy()
    s.index = pd.DatetimeIndex(pd.to_datetime(s.index, errors="raise", utc=True))
    if not s.index.equals(index):
        raise ValueError(f"{name} index must exactly match the strict market tape index")
    return pd.to_numeric(s, errors="raise").to_numpy(dtype=np.float64)


def _strict_frame_col_values(frame: Optional[pd.DataFrame], index: pd.DatetimeIndex, col: str, *, dtype=float) -> np.ndarray:
    if frame is None:
        raise ValueError(f"intent column {col!r} requires DataFrame data")
    if col not in frame.columns:
        raise ValueError(f"intent column {col!r} not found in data")
    if not pd.DatetimeIndex(frame.index).equals(index):
        raise ValueError(f"intent column {col!r} index must exactly match the strict market tape index")
    if dtype is bool:
        return frame[col].fillna(False).astype(bool).to_numpy(dtype=np.bool_)
    return pd.to_numeric(frame[col], errors="raise").to_numpy(dtype=np.float64)


def _optional_intent_col(frame: Optional[pd.DataFrame], index: pd.DatetimeIndex, cols: Dict[str, str], key: str, *, dtype=float):
    col = cols.get(key)
    if col is None:
        return None
    return _strict_frame_col_values(frame, index, col, dtype=dtype)


def _scalar_for_symbol(value, symbol: str, default: float = 1.0) -> float:
    if isinstance(value, dict):
        return float(value.get(symbol, default))
    return float(default if value is None else value)


def _intrabar_fills_to_frame(fills) -> pd.DataFrame:
    rows = []
    for fill in fills:
        rows.append(
            {
                "bar_index": int(fill.bar_index),
                "sequence": int(fill.sequence),
                "timestamp": pd.Timestamp(fill.timestamp),
                "side": int(fill.side),
                "qty": float(fill.qty),
                "price": float(fill.price),
                "fee": float(fill.fee),
                "reason": fill.reason.value if hasattr(fill.reason, "value") else str(fill.reason),
            }
        )
    return pd.DataFrame(rows)


def _walkforward_price_series(prices, index: Optional[pd.DatetimeIndex] = None):
    """Normalize split price inputs and keep only eligible source observations."""
    if prices is None:
        return None
    normalized = {}
    for symbol, series in prices.items():
        if isinstance(series, pd.Series):
            clock = market_utc_index(series.index)
            if not clock.equals(series.index):
                series = series.set_axis(clock)
            if index is not None:
                series = series.loc[clock.isin(index)]
        normalized[symbol] = series
    return normalized


def _slice_wf_data_to_index(data, index: pd.DatetimeIndex):
    if isinstance(data, pd.DataFrame):
        return data.reindex(index).copy()
    if isinstance(data, pd.Series):
        return data.reindex(index).copy()
    if isinstance(data, dict):
        out = {}
        for key, value in data.items():
            if isinstance(value, (pd.DataFrame, pd.Series)):
                out[key] = value.reindex(index).copy()
            else:
                out[key] = value
        return out
    return data


def _normalize_single_data(data, signal, signal_col, datetime_index):
    if data is None:
        raise ValueError("single-symbol endpoint requires data DataFrame")
    frame = _standardize_frame(data, datetime_index)
    sig = signal if signal is not None else _signal_from_data(frame, signal_col)
    if sig is None:
        raise ValueError("single-symbol endpoint requires signal or signal_col")
    sig = _align_series(sig, frame.index).fillna(0.0)
    return frame, frame.index, sig


def _pct_equity_fractions(allocation):
    from .sizing.fractions import pct_equity_fraction

    if isinstance(allocation, dict):
        return {symbol: pct_equity_fraction(value) for symbol, value in allocation.items()}
    return pct_equity_fraction(allocation)


def _bind_legacy_single_inputs(config: EndpointConfig, instrument: str) -> EndpointConfig:
    """Resolve named scalar inputs for the historical DEFAULT result axis."""
    if instrument == "DEFAULT":
        return config
    overrides = {}
    for field in ("contract_size", "funding_rate", "alloc_per_trade", "qty_step",
                  "lot_size", "slot_size", "min_qty", "min_notional"):
        values = getattr(config, field)
        if isinstance(values, dict) and instrument in values:
            overrides[field] = {"DEFAULT": values[instrument]}
    specs = config.instruments
    if specs is not None:
        mapping = specs if isinstance(specs, dict) else {spec.symbol: spec for spec in specs}
        if instrument in mapping:
            overrides["instruments"] = {"DEFAULT": mapping[instrument]}
    return replace(config, **overrides) if overrides else config


def _validate_single_target_signal(values: np.ndarray) -> None:
    if np.isinf(values).any():
        raise ValueError("single-symbol target signal must not contain infinite values")


def _warn_target_intrabar_columns(frame: pd.DataFrame) -> list[str]:
    markers = _intrabar_marker_columns(frame)
    if markers:
        warnings.warn(
            "native_vectorized is close_target_v2 and does not certify intrabar SL/TP/trailing columns "
            f"{markers}; use an explicit intrabar/fill-replay/event contract for those semantics.",
            RuntimeWarning,
            stacklevel=3,
        )
    return markers


def _intrabar_marker_columns(frame: pd.DataFrame) -> list[str]:
    markers = {
        "limit", "limit_price", "trigger_price", "stop_value", "take_profit_value",
        "exit_price",
        "exit_type",
        "stop_loss",
        "stoploss",
        "sl",
        "take_profit",
        "takeprofit",
        "tp",
        "trailing",
        "trailing_stop",
        "use_sl",
        "use_tp",
        "slpercent",
        "tppercent",
    }
    found = []
    for col in frame.columns:
        key = str(col).lower()
        if key in markers or "trailing" in key or "stop_loss" in key or "take_profit" in key:
            found.append(str(col))
    return found


def _normalize_symbol_data(data, closes, highs, lows, datetime_index, symbols, *,
                           preserve_observations=False, portfolio_union=False, require_unique_clock=False):
    if closes is None:
        if not isinstance(data, dict):
            raise ValueError("multi-symbol endpoint requires data dict or explicit closes")
        frames = {
            s: _standardize_frame(data[s], datetime_index=None, require_unique_clock=require_unique_clock)
            for s in (symbols or data)
        }
        closes = {s: frame["close"] for s, frame in frames.items()}
        highs = {s: frame.get("high", frame["close"]) for s, frame in frames.items()}
        lows = {s: frame.get("low", frame["close"]) for s, frame in frames.items()}
    symbol_list = list(symbols or closes)
    idx = _ensure_utc_index(datetime_index if datetime_index is not None else closes[symbol_list[0]].index)
    if portfolio_union and datetime_index is None and len(symbol_list) > 1:
        # Valuation and tradability are aligned separately. A missing row
        # must not remove another market's execution opportunity.
        for symbol in symbol_list[1:]:
            if not isinstance(closes[symbol], pd.Series):
                continue
            clock = _ensure_utc_index(closes[symbol].index)
            if not idx.equals(clock):
                idx = idx.union(clock)
        idx = validate_datetime(idx)

    def market_map(source):
        if preserve_observations:
            return {s: source[s].copy() for s in symbol_list}
        return {s: _align_series(source[s], idx) for s in symbol_list}

    close_map = market_map(closes)
    high_map = market_map(highs or closes)
    low_map = market_map(lows or closes)
    return close_map, high_map, low_map, idx, symbol_list


def _frames_from_symbol_maps(close_map, high_map, low_map, symbols) -> FrameMap:
    frames = {}
    for symbol in symbols:
        close = close_map[symbol]
        frames[symbol] = pd.DataFrame(
            {
                "open": close,
                "high": high_map.get(symbol, close),
                "low": low_map.get(symbol, close),
                "close": close,
                "volume": 0.0,
            },
            index=close.index,
        )
    return frames


def _require_no_nautilus_close_funding(config, data, route):
    from .adapters.nautilus.package_admission import require_no_close_funding

    require_no_close_funding(data, use_funding=config.use_funding, rate=config.funding_rate, route=route)


def _prepare_nautilus_close_bars(data, closes, highs, lows, symbols, idx):
    """Bind executable bars to observations and keep carried marks for reports."""
    marks, highs, lows, observed = align_portfolio_prices(closes, highs, lows, symbols, idx)
    frames = _frames_from_symbol_maps(observed, highs, lows, symbols)
    volume_sources = {}
    for symbol, frame in frames.items():
        has_bar = np.isfinite(frame["close"]) & (frame["close"] > 0.0)
        bars = frame.loc[has_bar].copy()
        for column in ("high", "low"):
            bars[column] = bars[column].fillna(bars["close"])
        volume_sources[symbol] = "zero_fallback"
        if isinstance(data, dict) and symbol in data:
            source = _standardize_frame(data[symbol]).reindex(bars.index)
            bars["open"] = source["open"].fillna(bars["close"])
            bars["volume"] = source["volume"]
            if not np.isfinite(bars["volume"]).all() or (bars["volume"] < 0.0).any():
                raise ValueError(f"Nautilus bar volume must be finite and nonnegative for {symbol!r}")
            if {"volume", "Volume"}.intersection(data[symbol].columns):
                volume_sources[symbol] = "observed"
        frames[symbol] = bars
    return frames, marks, volume_sources


def _prepared_native_event_open_volume_arrays(data, idx: pd.DatetimeIndex, symbols, close_map) -> tuple[np.ndarray, np.ndarray]:
    open_cols = []
    volume_cols = []
    for symbol in symbols:
        close = close_map[symbol]
        if isinstance(data, dict) and symbol in data and isinstance(data[symbol], pd.DataFrame):
            frame = _standardize_frame(data[symbol], datetime_index=None)
            open_cols.append(_align_series(frame.get("open", frame["close"]), idx).to_numpy(dtype=np.float64))
            volume_cols.append(_align_series(frame.get("volume", pd.Series(0.0, index=frame.index)), idx).to_numpy(dtype=np.float64))
        else:
            open_cols.append(close.to_numpy(dtype=np.float64))
            volume_cols.append(np.zeros(len(idx), dtype=np.float64))
    return (
        np.ascontiguousarray(np.column_stack(open_cols), dtype=np.float64),
        np.ascontiguousarray(np.column_stack(volume_cols), dtype=np.float64),
    )


def _empty_nautilus_preflight_result(
    data, symbols, account: AccountConfig, metadata: Dict, *, valuation_closes=None,
) -> BacktestResultV2:
    symbol_list = list(symbols)
    if not symbol_list:
        raise ValueError("symbols are required for empty Nautilus preflight result")
    first = (valuation_closes if valuation_closes is not None else data)[symbol_list[0]]
    idx = _ensure_utc_index(first.index)
    equity = pd.Series(float(account.initial_capital), index=idx, name="equity")
    returns = pd.Series(0.0, index=idx, name="returns")
    positions = pd.DataFrame({f"Position_{symbol}": 0.0 for symbol in symbol_list}, index=idx)
    closes = {}
    for symbol in symbol_list:
        if valuation_closes is not None:
            closes[f"Close_{symbol}"] = valuation_closes[symbol]
            continue
        frame = data[symbol]
        close = frame["close"] if "close" in frame else frame["Close"]
        close = close.copy()
        close.index = _ensure_utc_index(close.index)
        closes[f"Close_{symbol}"] = close.reindex(idx).ffill().bfill().astype(float)
    return BacktestResultV2(
        equity=equity,
        returns=returns,
        positions=positions,
        closes=pd.DataFrame(closes, index=idx),
        fees=pd.Series(0.0, index=idx, name="fees"),
        funding=pd.Series(0.0, index=idx, name="funding"),
        symbols=symbol_list,
        initial_capital=float(account.initial_capital),
        leverage=float(account.leverage),
        metadata=dict(metadata),
    )


def _annotate_orders_for_depth(orders: Sequence[OrderIntent], params: Dict) -> tuple[OrderIntent, ...]:
    package_type = params.get("package_type") or params.get("input_mode")
    package_id = params.get("package_id") or params.get("basket_id") or params.get("arb_id")
    if package_type is None and package_id is None:
        return tuple(orders)
    out = []
    for order in orders:
        metadata = dict(order.metadata)
        if package_type is not None:
            metadata.setdefault("package_type", str(package_type))
        if package_id is not None:
            metadata.setdefault("package_id", str(package_id))
        out.append(replace(order, metadata=metadata))
    return tuple(out)


def _is_native_event_canonical_frame(data) -> bool:
    """Return whether private prepared input can bypass frame normalization.

    This is intentionally stricter than the public standardizer.  A false
    answer merely uses the historical copy/normalization path; it never turns
    an almost-compatible frame into a fast-path assumption.
    """

    if not isinstance(data, pd.DataFrame) or not isinstance(data.index, pd.DatetimeIndex):
        return False
    index = data.index
    if index.tz is None or not index.is_monotonic_increasing or index.has_duplicates:
        return False
    return all(column in data.columns for column in ("open", "high", "low", "close", "volume"))


def _signal_from_data(data, signal_col):
    if signal_col is None:
        return None
    if data is None or signal_col not in data:
        raise ValueError(f"signal_col={signal_col!r} not found in data")
    return data[signal_col]


def _positions_to_map(positions) -> Dict[str, pd.Series]:
    if positions is None:
        return {}
    if isinstance(positions, pd.DataFrame):
        return {str(col): positions[col] for col in positions.columns}
    return dict(positions)


def _unique_portfolio_symbols(symbols, label: str) -> list:
    result = list(symbols)
    if len({str(symbol) for symbol in result}) != len(result):
        raise ValueError(f"portfolio {label} must contain unique symbol IDs")
    return result


def _portfolio_target_symbols(positions, declared) -> list:
    if isinstance(positions, pd.DataFrame):
        symbols = _unique_portfolio_symbols(map(str, positions.columns), "positions")
    elif isinstance(positions, Mapping):
        symbols = _unique_portfolio_symbols(positions, "positions")
    else:
        symbols = []
    if not symbols:
        raise ValueError("portfolio endpoint requires positions DataFrame or mapping with at least one symbol")
    if not declared:
        return sorted(symbols, key=str)
    declared = _unique_portfolio_symbols(declared, "symbols")
    if set(symbols) != set(declared):
        raise ValueError("portfolio symbols and positions must contain the same keys")
    return declared


def _series_to_raw_matrix(signal, idx: pd.DatetimeIndex) -> np.ndarray:
    if isinstance(signal, pd.Series):
        ser = signal
    else:
        ser = pd.Series(signal, index=idx)
    if _series_index_matches(ser, idx):
        values = ser.to_numpy(dtype=np.float64, copy=True)
    else:
        values = _align_series(ser, idx).fillna(0.0).to_numpy(dtype=np.float64, copy=True)
    return np.ascontiguousarray(values.reshape(-1, 1), dtype=np.float64)


def _series_to_raw_matrix_prepared(signal, idx: pd.DatetimeIndex) -> tuple[np.ndarray, bool]:
    """Pack a scalar score signal, preserving a certified exact NumPy view.

    The regular helper intentionally copies user-facing input.  Prepared WFO
    scoring has a narrower contract: the strategy output and canonical score
    index are the exact objects created for the current task, while all native
    kernels consume signals read-only.  In that case a contiguous float64
    Series can cross the score boundary without another allocation.  Any
    mismatch retains the defensive historic packer.
    """

    if isinstance(signal, pd.Series) and signal.index is idx:
        values = signal.to_numpy(dtype=np.float64, copy=False)
        matrix = np.ascontiguousarray(values.reshape(-1, 1), dtype=np.float64)
        # ``ascontiguousarray`` may still allocate for an extension dtype or a
        # strided Series.  Report a no-copy hit only when the returned matrix
        # shares the original numeric storage.
        return matrix, bool(np.shares_memory(matrix, values))
    return _series_to_raw_matrix(signal, idx), False


def _positions_to_raw_matrix(positions, idx: pd.DatetimeIndex, symbols: Sequence[str]) -> np.ndarray:
    symbol_list = _portfolio_target_symbols(positions, symbols)
    if isinstance(positions, pd.DataFrame) and all(symbol in positions.columns for symbol in symbol_list):
        frame = positions.loc[:, symbol_list]
        if _frame_index_matches(frame, idx):
            return np.ascontiguousarray(frame.to_numpy(dtype=np.float64, copy=True), dtype=np.float64)
    elif isinstance(positions, dict):
        exact = True
        cols = []
        for symbol in symbol_list:
            series = positions.get(symbol)
            if not isinstance(series, pd.Series) or not _series_index_matches(series, idx):
                exact = False
                break
            cols.append(series.to_numpy(dtype=np.float64, copy=True))
        if exact:
            return np.ascontiguousarray(np.column_stack(cols), dtype=np.float64)

    pos_map = _positions_to_map(positions)
    return NativePortfolioBackend.prepare_signal_matrix(pos_map, idx, symbol_list)


def _series_index_matches(series: pd.Series, idx: pd.DatetimeIndex) -> bool:
    if not isinstance(series.index, pd.DatetimeIndex) or len(series.index) != len(idx):
        return False
    return bool(np.array_equal(_ensure_utc_index(series.index).as_unit("ns").asi8, idx.as_unit("ns").asi8))


def _frame_index_matches(frame: pd.DataFrame, idx: pd.DatetimeIndex) -> bool:
    if not isinstance(frame.index, pd.DatetimeIndex) or len(frame.index) != len(idx):
        return False
    return bool(np.array_equal(_ensure_utc_index(frame.index).as_unit("ns").asi8, idx.as_unit("ns").asi8))


def _build_portfolio_orders_for_nautilus(
    datetime_index,
    positions: Dict[str, pd.Series],
    closes: Dict[str, pd.Series],
    alloc_per_trade,
    hedge_type: str,
    use_pyramiding: bool,
    symbols,
    contract_size=1.0,
) -> tuple[tuple[OrderIntent, ...], pd.DataFrame]:
    ht = str(hedge_type).lower().strip()
    if ht in {"%_equity", "pct_equity", "dca_ladder", "dca"}:
        raise NotImplementedError(
            "Nautilus portfolio validation currently supports pre-scalable modes "
            "('signal_notional', 'notional', 'unit'). Use native portfolio for "
            f"hedge_type={hedge_type!r}."
        )
    idx = _ensure_utc_index(datetime_index)
    alloc = _alloc_map(alloc_per_trade, symbols)
    orders = []
    target_cols = {}
    for symbol in symbols:
        signal = _align_series(positions[symbol], idx)
        close = _align_series(closes[symbol], idx)
        target = compute_target_units(
            hedge_type=hedge_type,
            signal=signal,
            close=close,
            alloc=alloc[symbol],
            use_pyramiding=use_pyramiding,
            contract_size=(contract_size.get(symbol, 1.0) if isinstance(contract_size, dict) else contract_size),
        ).fillna(0.0)
        target_cols[symbol] = target
        prev = 0.0
        for ts, value in target.items():
            current = float(value)
            delta = current - prev
            if abs(delta) > 1e-12:
                orders.append(
                    OrderIntent(
                        timestamp=ts,
                        symbol=symbol,
                        side=OrderSide.BUY if delta > 0.0 else OrderSide.SELL,
                        order_type=OrderType.MARKET,
                        qty=abs(delta),
                        tif=TimeInForce.IOC,
                        tag=f"portfolio:{ht}",
                        metadata={
                            "portfolio_mode": "matrix",
                            "target_units": current,
                            "previous_units": prev,
                        },
                    )
                )
            prev = current
    out = pd.DataFrame({symbol: target_cols[symbol] for symbol in symbols}, index=idx)
    return tuple(sorted(orders, key=lambda order: pd.Timestamp(order.timestamp).value)), out


def _build_portfolio_orders_from_target_units_for_nautilus(
    target_units: pd.DataFrame,
    market_frames: FrameMap,
    symbols,
    tag: str,
    *,
    maintain_targets: bool = False,
) -> tuple[OrderIntent, ...]:
    idx = _ensure_utc_index(target_units.index)
    target = target_units.copy()
    target.index = idx
    orders = []
    for symbol in symbols:
        if symbol not in target:
            raise ValueError(f"target_units missing symbol {symbol!r}")
        prev = 0.0
        execution_index = market_frames[symbol].index.intersection(idx[1:])
        has_target = False
        for ts, value in target[symbol].reindex(execution_index).fillna(0.0).items():
            current = float(value)
            delta = current - prev
            has_target = has_target or abs(current) > 1e-12
            if abs(delta) > 1e-12 or (maintain_targets and has_target):
                orders.append(
                    OrderIntent(
                        timestamp=ts,
                        symbol=symbol,
                        side=OrderSide.BUY if delta > 0.0 else OrderSide.SELL,
                        order_type=OrderType.MARKET,
                        qty=abs(delta) or abs(current) or 1.,
                        tif=TimeInForce.IOC,
                        reduce_only=current == 0.0,
                        tag=tag,
                        metadata={
                            "portfolio_mode": "matrix",
                            "target_units": current,
                            "previous_units": prev,
                        },
                    )
                )
            prev = current
    return tuple(sorted(orders, key=lambda order: (pd.Timestamp(order.timestamp).value, str(order.symbol))))


def _alloc_map(value, symbols) -> Dict[str, float]:
    if isinstance(value, dict):
        return {symbol: float(value.get(symbol, 100_000.0)) for symbol in symbols}
    return {symbol: float(value) for symbol in symbols}


def _print_order_logs(result, mode: str = "fills_only", limit: int = 500) -> None:
    try:
        from .reporting.nautilus_bundle import format_nautilus_event_log

        orders_report = result.metadata.get("orders_report")
        if orders_report is None:
            orders_report = result.metadata.get("order_report")
        lines = format_nautilus_event_log(
            fills_report=result.metadata.get("fills_report"),
            orders_report=orders_report,
            positions=getattr(result, "positions", None),
            mode=mode,
            limit=int(limit),
        )
    except Exception as exc:
        print(f"Order log unavailable: {type(exc).__name__}: {exc}")
        return
    for line in lines:
        print(line)


def _infer_index(data, datetime_index):
    if datetime_index is not None:
        return _ensure_utc_index(datetime_index)
    if isinstance(data, pd.DataFrame):
        return _standardize_frame(data).index
    raise ValueError("could not infer datetime index")


def _ensure_utc_index(index) -> pd.DatetimeIndex:
    return market_utc_index(index)


def _align_series(series: pd.Series, idx: pd.DatetimeIndex) -> pd.Series:
    ser = normalize_series_clock(series)
    return reindex_series_asof(ser[~ser.index.duplicated(keep="first")], idx)
