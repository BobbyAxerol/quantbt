"""
quantbt.walkforward
-------------------
WalkForwardEngine foundation.

This module intentionally stays orchestration-focused. It builds time-safe
folds, calls a strategy adapter, stitches OOS signals/positions, and leaves the
final market simulation to existing QuantBT endpoints.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import hashlib
import json
import time
import warnings
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd

from .core.market_tape import labeled_market_index, market_clock_column, market_utc_index, require_same_market_clock
from .core.preprocessor import validate_datetime
from .core.performance_contracts import (
    ExclusiveWorkProfilerV1,
    RequiredComputationPlanV1,
    compile_walkforward_computation_plan,
)
from .core.wfo_evaluation import WfoExecutionReuseRuntimeV1
from .core.wfo_failures import nonpositive_price_cause
from .core.wfo_preparation import (
    PreparedWfoWindowRegistryV1,
    PreparedWfoWindowV1,
    split_datetime_index_into_subperiods_v1,
)
from .core.research_audit import ResearchRetentionPlanV1, build_walkforward_research_audit
from .core.market_calendar_v2 import (
    CalendarPlanV2,
    CalendarPolicyV2,
    MissingObservationPolicyV1,
    prepare_calendar_plan_v2,
)
from .core.wfo_contracts import (
    FoldAccountPolicyV1,
    FoldWarmupPolicyV1,
    WfoCausalityScheduleV2,
    WfoIntentContractV1,
    WfoIntentKindV1,
    derive_strategy_seed,
    isolated_strategy_instance,
    resolve_causality_schedule_v2,
    strategy_fingerprint,
)
from .strategies.wfo_prepared import (
    PreparedWfoStrategyAdapterV1,
    prepare_public_wfo_strategy,
)
from .optimization.callbacks import SingleObjectiveEarlyStopping as _OptimizationEarlyStopping
from .optimization.space import stable_params_key, suggest_params as _optimization_suggest_params
from .optimization.config import SamplerConfig
from .optimization.exact_is_reuse import qualifies_exact_is_shard_reuse
from .optimization.samplers import build_sampler
from .optimization.work_capture import current_capture, work_span
from .optimization.wfo_work_lineage import (
    deployment_generation, finish_generation, generation_cursor, generation_ids,
    logical_batch, reset_deployment,
)

try:  # optional acceleration; Python/NumPy baseline remains available
    from numba import njit
except Exception:  # pragma: no cover - optional dependency guard
    njit = None

_NUMBA_AVAILABLE = njit is not None

StrategyOutput = Union[pd.Series, pd.DataFrame, Dict[str, pd.Series]]


@dataclass(frozen=True)
class WalkForwardCompatibilityEntry:
    """One public walk-forward endpoint compatibility row."""

    target_mode: str
    expected_output: str
    final_engine: str
    status: str
    notes: str = ""


@dataclass(frozen=True)
class WalkForwardBenchmarkSnapshot:
    """Small deterministic kernel benchmark snapshot for audit/CI smoke tests."""

    n_obs: int
    n_samples: int
    seed: int
    numba_available: bool
    numba_requested: bool
    python_score_seconds: float
    accelerated_score_seconds: float
    python_bootstrap_seconds: float
    accelerated_bootstrap_seconds: float
    max_score_abs_diff: float
    max_bootstrap_abs_diff: float

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable snapshot."""
        return {
            "n_obs": self.n_obs,
            "n_samples": self.n_samples,
            "seed": self.seed,
            "numba_available": self.numba_available,
            "numba_requested": self.numba_requested,
            "python_score_seconds": self.python_score_seconds,
            "accelerated_score_seconds": self.accelerated_score_seconds,
            "python_bootstrap_seconds": self.python_bootstrap_seconds,
            "accelerated_bootstrap_seconds": self.accelerated_bootstrap_seconds,
            "max_score_abs_diff": self.max_score_abs_diff,
            "max_bootstrap_abs_diff": self.max_bootstrap_abs_diff,
        }


@dataclass(frozen=True)
class WalkForwardFold:
    """One canonical-clock train/OOS fold with causal provenance."""

    fold_id: int
    train_start: pd.Timestamp
    train_end: pd.Timestamp
    test_start: pd.Timestamp
    test_end: pd.Timestamp
    train_index: pd.DatetimeIndex
    test_index: pd.DatetimeIndex
    validation_index: Optional[pd.DatetimeIndex] = None
    warmup_index: pd.DatetimeIndex = field(default_factory=lambda: pd.DatetimeIndex([], tz="UTC"))
    label_horizon_index: pd.DatetimeIndex = field(default_factory=lambda: pd.DatetimeIndex([], tz="UTC"))
    purge_index: pd.DatetimeIndex = field(default_factory=lambda: pd.DatetimeIndex([], tz="UTC"))
    embargo_index: pd.DatetimeIndex = field(default_factory=lambda: pd.DatetimeIndex([], tz="UTC"))
    cutoff_timestamp: Optional[pd.Timestamp] = None
    account_policy: str = FoldAccountPolicyV1.CARRY_POSITION.value

    def __post_init__(self) -> None:
        if len(self.train_index) == 0 or len(self.test_index) == 0:
            raise ValueError("walk-forward fold train_index and test_index must be non-empty")
        cutoff = self.test_end if self.cutoff_timestamp is None else pd.Timestamp(self.cutoff_timestamp)
        cutoff = cutoff.tz_localize("UTC") if cutoff.tzinfo is None else cutoff.tz_convert("UTC")
        if cutoff != self.test_end:
            raise ValueError("walk-forward fold cutoff_timestamp must equal the declared test end")
        if self.train_end >= self.test_start and not self.train_index.equals(self.test_index):
            raise ValueError("walk-forward fold train data must end before test data begins")
        if len(self.label_horizon_index) and self.label_horizon_index[-1] >= self.test_start:
            raise ValueError("walk-forward fold label_horizon_index must end before the test range")
        if len(self.purge_index) and self.purge_index[-1] >= self.test_start:
            raise ValueError("walk-forward fold purge_index must end before the test range")
        try:
            account = FoldAccountPolicyV1(str(self.account_policy).lower().strip())
        except ValueError as exc:
            allowed = ", ".join(item.value for item in FoldAccountPolicyV1)
            raise ValueError(f"walk-forward fold account_policy must be one of: {allowed}") from exc
        object.__setattr__(self, "cutoff_timestamp", cutoff)
        object.__setattr__(self, "account_policy", account.value)


@dataclass(frozen=True)
class PreparedWalkForwardContext:
    """Run-local, immutable WFO market/fold preparation contract.

    The context owns the one canonical timezone-aligned market snapshot used by
    a WFO run. Integer slicing replaces repeated boolean masks while strategy
    calls still receive isolated copies, so arbitrary user code cannot mutate
    another trial's market view. No context is shared across runs.
    """

    data: Any
    datetime_index: pd.DatetimeIndex
    folds: Tuple[WalkForwardFold, ...]
    data_signature: str
    config_signature: str
    signature: str
    cutoff_stops: Mapping[int, int]
    window_registry: PreparedWfoWindowRegistryV1 = field(repr=False, compare=False)
    inner_folds_by_outer: Mapping[int, Tuple[WalkForwardFold, ...]] = field(
        default_factory=dict,
        repr=False,
        compare=False,
    )
    calendar_plan: Optional[CalendarPlanV2] = None
    _witness_owners: list = field(default_factory=list, repr=False, compare=False)
    _stats: Dict[str, int] = field(
        default_factory=lambda: {
            "strategy_slice_requests": 0,
            "scoring_slice_requests": 0,
            "integer_slice_hits": 0,
        },
        repr=False,
        compare=False,
    )

    @classmethod
    def prepare(
        cls,
        *,
        data,
        datetime_index: pd.DatetimeIndex,
        folds: Sequence[WalkForwardFold],
        config: "WalkForwardConfig",
        calendar_plan: Optional[CalendarPlanV2] = None,
    ) -> "PreparedWalkForwardContext":
        idx = validate_datetime(datetime_index)
        fold_tuple = tuple(folds)
        window_registry = PreparedWfoWindowRegistryV1(idx)
        inner_folds_by_outer: Dict[int, Tuple[WalkForwardFold, ...]] = {}
        cutoffs = {
            int(timestamp.value)
            for fold in fold_tuple
            for timestamp in (fold.train_end, fold.test_end)
        }
        for fold in fold_tuple:
            window_registry.register(fold.train_index)
            window_registry.register(fold.test_index)
        if config.optimization_mode in {"mode_4_is_only_robust", "mode_5_full_robust"}:
            for fold in fold_tuple:
                for shard in window_registry.register_shards(
                    fold.train_index,
                    int(config.is_subperiods),
                ):
                    if len(shard):
                        cutoffs.add(int(shard[-1].value))
        if (
            config.optimization_mode == "mode_1_decay"
            and config.optimization_schedule == "per_fold_causal"
        ):
            for outer_fold in fold_tuple:
                inner_folds = tuple(_build_inner_folds(outer_fold, config))
                inner_folds_by_outer[id(outer_fold)] = inner_folds
                for inner_fold in inner_folds:
                    window_registry.register(inner_fold.train_index)
                    window_registry.register(inner_fold.test_index)
                    for timestamp in (
                        inner_fold.train_end,
                        inner_fold.test_end,
                    ):
                        cutoffs.add(int(timestamp.value))
        cutoff_stops = {
            value: int(idx.searchsorted(pd.Timestamp(value, tz="UTC"), side="right"))
            for value in sorted(cutoffs)
        }
        data_signature = _complete_data_hash(data)
        config_signature = _config_hash(config)
        fold_payload = [
            {
                "fold_id": int(fold.fold_id),
                "train": (int(fold.train_start.value), int(fold.train_end.value)),
                "test": (int(fold.test_start.value), int(fold.test_end.value)),
                "warmup": _index_bounds_payload(fold.warmup_index),
                "label_horizon": _index_bounds_payload(fold.label_horizon_index),
                "purge": _index_bounds_payload(fold.purge_index),
                "embargo": _index_bounds_payload(fold.embargo_index),
                "account_policy": fold.account_policy,
            }
            for fold in fold_tuple
        ]
        signature_payload = json.dumps(
            {
                "data": data_signature,
                "config": config_signature,
                "folds": fold_payload,
                "calendar": None if calendar_plan is None else calendar_plan.fingerprint,
            },
            sort_keys=True,
        ).encode("utf-8")
        return cls(
            data=data,
            datetime_index=idx,
            folds=fold_tuple,
            data_signature=data_signature,
            config_signature=config_signature,
            signature=hashlib.sha256(signature_payload).hexdigest(),
            cutoff_stops=cutoff_stops,
            window_registry=window_registry,
            inner_folds_by_outer=inner_folds_by_outer,
            calendar_plan=calendar_plan,
        )

    def data_through(self, end: pd.Timestamp, *, strategy_copy: bool):
        """Return an integer-sliced causal view through ``end``."""
        key = int(pd.Timestamp(end).value)
        stop = self.cutoff_stops.get(key)
        if stop is None:
            stop = int(self.datetime_index.searchsorted(pd.Timestamp(end), side="right"))
        self._stats["integer_slice_hits"] += 1
        counter = "strategy_slice_requests" if strategy_copy else "scoring_slice_requests"
        self._stats[counter] += 1
        return _slice_strategy_data_by_stop(
            self.data,
            stop=stop,
            end=pd.Timestamp(end),
            strategy_copy=strategy_copy,
        )

    def validate_source(self, data) -> None:
        """Reject attempted reuse after any result-affecting source mutation."""
        if _complete_data_hash(data) != self.data_signature:
            raise ValueError("prepared walk-forward context source data signature changed")

    def metric_witness(self, config):
        from .optimization.meta_selection.witness import PreparedMetricWitness

        if config.mode in {"portfolio", "basket", "arbitrage"} or isinstance(self.data, dict):
            from .optimization.meta_selection.domains.portfolio_witness import PortfolioMetricWitness
            owner = PortfolioMetricWitness(self.data, config=config)
        else:
            owner = PreparedMetricWitness(self.data, config=config)
        self._witness_owners.append(owner)
        return owner

    def close_witnesses(self):
        try:
            for owner in self._witness_owners:
                owner.validate_source()
        finally:
            for owner in self._witness_owners:
                owner.close()

    def window_for(self, index: pd.DatetimeIndex) -> PreparedWfoWindowV1 | None:
        """Return a parameter-independent positional score view when exact."""

        return self.window_registry.window_for(index)

    def subperiods_for(
        self,
        index: pd.DatetimeIndex,
        n_parts: int,
    ) -> Tuple[pd.DatetimeIndex, ...] | None:
        """Return precomputed temporal shards only for this run's exact view."""

        return self.window_registry.shards_for(index, int(n_parts))

    def inner_folds_for(self, outer_fold: WalkForwardFold) -> Tuple[WalkForwardFold, ...] | None:
        """Return one prevalidated nested Mode 1 plan without rebuilding it."""

        return self.inner_folds_by_outer.get(id(outer_fold))

    def required_trades_for(
        self,
        index: pd.DatetimeIndex,
        min_trades_per_year: Optional[float],
    ) -> float | None:
        """Reuse an exact run-local trade-frequency calendar calculation."""

        return self.window_registry.required_trades_for(index, min_trades_per_year)

    @property
    def metadata(self) -> Dict[str, Any]:
        return {
            "enabled": True,
            "run_local": True,
            "signature": self.signature,
            "data_signature": self.data_signature,
            "config_signature": self.config_signature,
            "bars": int(len(self.datetime_index)),
            "folds": int(len(self.folds)),
            "prepared_cutoffs": int(len(self.cutoff_stops)),
            "prepared_inner_fold_groups": int(len(self.inner_folds_by_outer)),
            "window_preparation": dict(self.window_registry.metadata()),
            "calendar_plan": None if self.calendar_plan is None else self.calendar_plan.metadata(),
            **dict(self._stats),
        }


@dataclass(frozen=True)
class WalkForwardConfig:
    """
    Configuration for Phase 1 walk-forward splitting and stitching.

    Parameters
    ----------
    split_mode:
        String such as `walk_forward_2022`, an integer year, or a timestamp-like
        value marking the first OOS period.
    split_frequency:
        `single`, `yearly`, `semi_yearly`, `quarterly`, `monthly`, or
        `weekly`. `single` creates one train/test holdout fold.
    window_mode:
        `expanding` keeps the first train timestamp fixed. `rolling` uses
        `train_window` as the train lookback.
    train_window:
        Optional pandas offset string such as `365D` or `730D`, required for
        rolling mode.
    min_train_bars:
        Folds with fewer train bars are skipped.
    min_test_bars:
        Folds with fewer OOS bars are skipped.
    target_mode:
        Existing QuantBT route used for the final stitched backtest:
        `signal_notional`, `pct_equity`, `dca_ladder`, `portfolio`, `basket`,
        or `arbitrage`.
    fill_value:
        Value used outside OOS windows when constructing the stitched output.
    optimization_schedule:
        `global` preserves the existing one-study lifecycle. `per_fold_decay`
        runs the existing Mode 1 two-stage decay selector independently inside
        every outer fold. `per_fold_causal` performs strict IS-only Mode 4
        selection independently inside every outer fold.
    fold_boundary_position_policy:
        Position treatment when adjacent fold outputs are stitched. Phase 49A
        supports `carry` only: the final account engine receives one continuous
        target tape and trades only the actual target delta.
    inner_split_frequency, inner_window_mode, inner_train_window:
        Required only for `mode_1_decay + per_fold_causal`. They define nested
        inner folds inside each outer IS window, so Mode 1 decay selection never
        observes that outer fold's OOS segment.
    inner_min_folds:
        Minimum valid nested inner folds required for each outer fold. The run
        raises if early history cannot satisfy this requirement.
    calendar_contract:
        ``"exact_v2"`` is the certified default and rejects an equal-length
        source tape whose timestamps differ from the fold clock.  Explicit
        ``"legacy_v1"`` preserves historical row-count relabel behavior for
        reproduction only; it is never emitted as a certified calendar route.
    label_horizon_bars, purge_bars, embargo_bars:
        Explicit temporal guards. The train tail affected by labels and purge
        is removed before each OOS start; embargo bars form a declared
        non-trading gap before the next eligible OOS fold.
    warmup_policy, warmup_bars:
        Strategy-only history policy. Warmup observations never enter the
        fold's train/test PnL output.
    fold_account_policy:
        `carry_position`, `replay_prior_state`, `close_at_boundary`, or
        `reset_flat`. Unsupported final execution combinations fail closed;
        no policy is silently converted to carry.
    intent_contract:
        Timing/semantic declaration for output generated by the strategy.
        Omitting it preserves legacy behavior but is recorded as an
        un-certified compatibility adapter.
    """

    split_mode: Union[str, int, pd.Timestamp] = "walk_forward_2022"
    split_frequency: str = "quarterly"
    window_mode: str = "expanding"
    train_window: Optional[str] = None
    min_train_bars: int = 1
    min_test_bars: int = 1
    target_mode: str = "signal_notional"
    fill_value: float = 0.0
    optimization_mode: str = "none"
    optimization_schedule: str = "global"
    fold_boundary_position_policy: str = "carry"
    inner_split_frequency: Optional[str] = None
    inner_window_mode: Optional[str] = None
    inner_train_window: Optional[str] = None
    inner_min_folds: int = 2
    calendar_contract: str = "exact_v2"
    calendar_primary_symbol: Optional[str] = None
    calendar_missing_policy: str = "no_observation"
    label_horizon_bars: int = 0
    purge_bars: int = 0
    embargo_bars: int = 0
    warmup_policy: str = FoldWarmupPolicyV1.NONE.value
    warmup_bars: Optional[int] = None
    fold_account_policy: str = FoldAccountPolicyV1.CARRY_POSITION.value
    intent_contract: Optional[Union[WfoIntentContractV1, Mapping[str, Any]]] = None
    strategy_lifecycle_policy: str = "isolated_v1"
    trusted_strategy_global: bool = False
    proxy_validation_mode: str = "off"
    proxy_validation_top_fraction: float = 0.10
    proxy_min_spearman: float = 0.70
    proxy_min_top_k_overlap: float = 0.50
    proxy_max_winner_regret: float = 0.25
    proxy_max_false_positive_rate: float = 0.25
    optuna_trials: int = 0
    optuna_early_stopping: Optional[int] = None
    random_seed: int = 42
    decay_lambda: float = 0.5
    decay_gamma: float = 0.5
    top_is_fraction: float = 0.10
    top_is_k: Optional[int] = None
    candidate_selection_metric: str = "robust_decay"
    candidate_decay_lambda: Optional[float] = None
    candidate_decay_gamma: Optional[float] = None
    sbb_samples: int = 256
    sbb_block_length: int = 20
    sbb_decay_lambda: float = 0.5
    sbb_std_penalty: float = 0.1
    sbb_simulation: str = "stationary"
    regime_count: int = 3
    regime_lookback: int = 20
    regime_weights: Optional[Dict[Union[int, str], float]] = None
    stress_vol_multiplier: float = 1.0
    garch_p: int = 1
    garch_q: int = 1
    garch_dist: str = "t"
    garch_vol_multiplier: float = 1.0
    flat_top_fraction: float = 0.1
    flat_eps: float = 0.15
    flat_min_samples: int = 3
    flat_selector: str = "medoid"
    plateau_quantile: float = 0.25
    plateau_median_weight: float = 0.25
    plateau_std_penalty: float = 0.50
    plateau_size_bonus: float = 0.01
    is_subperiods: int = 6
    q25_weight: float = 0.30
    dispersion_penalty: float = 0.50
    temporal_weight: float = 0.65
    plateau_weight: float = 0.35
    use_bootstrap_penalty: bool = False
    use_complexity_penalty: bool = False
    scoring_backend: str = "proxy"
    scoring_trading_days: int = 365
    min_trades_per_year: Optional[float] = None
    trade_penalty_factor: Optional[float] = None
    use_numba: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    sampler_config: Optional[Union[SamplerConfig, Mapping[str, Any]]] = None
    sampler_warm_start: Tuple[Mapping[str, Any], ...] = ()
    parameter_constraints: Optional[Callable] = None
    result_constraints: Optional[Callable] = None
    meta_selection: Any = None
    mode5_calibration: Any = None

    def __post_init__(self) -> None:
        if self.mode5_calibration is not None:
            from .mode5.integration_contracts import Mode5Calibration
            if not isinstance(self.mode5_calibration, Mode5Calibration):
                raise TypeError("mode5_calibration requires sealed Mode5Calibration")
        if self.meta_selection is not None:
            from .optimization.meta_selection.config import normalize_meta_config
            object.__setattr__(self, "meta_selection", normalize_meta_config(self.meta_selection))
        if self.sampler_config is not None and not isinstance(self.sampler_config, SamplerConfig):
            object.__setattr__(self, "sampler_config", SamplerConfig(**dict(self.sampler_config)))
        for name in ("parameter_constraints", "result_constraints"):
            if getattr(self, name) is not None and not callable(getattr(self, name)):
                raise TypeError(f"{name} must be callable")
        freq = self.split_frequency.lower().strip()
        if freq not in {"single", "yearly", "semi_yearly", "quarterly", "monthly", "weekly"}:
            raise ValueError("split_frequency must be single, yearly, semi_yearly, quarterly, monthly, or weekly")
        object.__setattr__(self, "split_frequency", freq)

        mode = self.window_mode.lower().strip()
        if mode not in {"expanding", "rolling"}:
            raise ValueError("window_mode must be expanding or rolling")
        if mode == "rolling" and self.train_window is None:
            raise ValueError("rolling window_mode requires train_window")
        object.__setattr__(self, "window_mode", mode)

        if self.min_train_bars <= 0 or self.min_test_bars <= 0:
            raise ValueError("min_train_bars and min_test_bars must be > 0")
        opt_mode = self.optimization_mode.lower().strip()
        if opt_mode not in {
            "none",
            "mode_1_decay",
            "mode_2_sbb",
            "mode_3_flat_minima",
            "mode_4_is_only_robust",
            "mode_5_full_robust",
        }:
            raise NotImplementedError(
                "optimization_mode must be one of: none, mode_1_decay, mode_2_sbb, mode_3_flat_minima, "
                "mode_4_is_only_robust, mode_5_full_robust"
            )
        object.__setattr__(self, "optimization_mode", opt_mode)
        schedule = self.optimization_schedule.lower().strip()
        if schedule not in {"global", "per_fold_decay", "per_fold_causal"}:
            raise ValueError(
                "optimization_schedule must be global, per_fold_decay, or per_fold_causal"
            )
        if schedule == "per_fold_decay":
            if opt_mode != "mode_1_decay":
                raise NotImplementedError(
                    "optimization_schedule='per_fold_decay' currently requires "
                    "optimization_mode='mode_1_decay'"
                )
            if self.candidate_selection_metric.lower().strip() != "robust_decay":
                raise ValueError(
                    "per_fold_decay requires candidate_selection_metric='robust_decay' "
                    "to preserve the certified Mode 1 objective"
                )
        elif schedule == "per_fold_causal" and opt_mode not in {"mode_1_decay", "mode_4_is_only_robust"}:
            raise NotImplementedError(
                "optimization_schedule='per_fold_causal' currently requires "
                "optimization_mode='mode_1_decay' with nested inner validation or "
                "optimization_mode='mode_4_is_only_robust'"
            )
        if schedule == "per_fold_causal" and opt_mode == "mode_1_decay":
            if self.candidate_selection_metric.lower().strip() != "robust_decay":
                raise ValueError(
                    "causal Mode 1 requires candidate_selection_metric='robust_decay' "
                    "to preserve the certified inner-fold decay objective"
                )
            if self.inner_split_frequency is None or self.inner_window_mode is None or self.inner_train_window is None:
                raise ValueError(
                    "causal Mode 1 requires inner_split_frequency, inner_window_mode, "
                    "and inner_train_window so all decay selection stays inside outer IS"
                )
            inner_frequency = str(self.inner_split_frequency).lower().strip()
            if inner_frequency not in {"single", "yearly", "semi_yearly", "quarterly", "monthly", "weekly"}:
                raise ValueError(
                    "inner_split_frequency must be single, yearly, semi_yearly, quarterly, monthly, or weekly"
                )
            inner_window_mode = str(self.inner_window_mode).lower().strip()
            if inner_window_mode not in {"expanding", "rolling"}:
                raise ValueError("inner_window_mode must be expanding or rolling")
            try:
                inner_window = pd.Timedelta(self.inner_train_window)
            except (TypeError, ValueError) as exc:
                raise ValueError("inner_train_window must be a positive pandas Timedelta string such as '180D'") from exc
            if inner_window <= pd.Timedelta(0):
                raise ValueError("inner_train_window must be positive")
            if int(self.inner_min_folds) <= 0:
                raise ValueError("inner_min_folds must be > 0")
            object.__setattr__(self, "inner_split_frequency", inner_frequency)
            object.__setattr__(self, "inner_window_mode", inner_window_mode)
            object.__setattr__(self, "inner_train_window", str(self.inner_train_window))
            object.__setattr__(self, "inner_min_folds", int(self.inner_min_folds))
        if schedule != "global" and self.optuna_trials <= 0:
            raise ValueError("per-fold optimization schedules require optuna_trials > 0")
        object.__setattr__(self, "optimization_schedule", schedule)

        invalid_intent = self.metadata.get("invalid_execution_intent_policy", "raise")
        if invalid_intent not in {"raise", "prune_nonpositive_price_v1"}:
            raise ValueError("invalid_execution_intent_policy must be raise or prune_nonpositive_price_v1")
        price_pruning_schedule = (
            (schedule == "per_fold_causal" and opt_mode == "mode_4_is_only_robust")
            or (schedule == "global" and opt_mode == "mode_5_full_robust"
                and self.mode5_calibration is None)
        )
        if invalid_intent != "raise" and (
                not price_pruning_schedule
                or self.target_mode not in {"intrabar", "event_driven", "order_commands", "delivery_arbitrage"}):
            raise NotImplementedError(
                "non-positive-price pruning requires causal Mode 4 or legacy global Mode 5 execution WFO"
            )

        financial_undefined = self.metadata.get("financial_undefined_is_policy", "raise")
        if type(financial_undefined) is not str or financial_undefined not in {
                "raise", "prune_undefined_v1"}:
            raise ValueError("financial_undefined_is_policy must be raise or prune_undefined_v1")
        if financial_undefined != "raise" and (
                self.scoring_backend.lower().strip() != "endpoint" or self.target_mode != "event_driven"
                or opt_mode not in {"mode_1_decay", "mode_3_flat_minima", "mode_4_is_only_robust", "mode_5_full_robust"}
                or self.optuna_trials <= 0 or self.mode5_calibration is not None):
            raise NotImplementedError("financial undefined IS pruning requires an optimizing financial endpoint scorer")

        from .backends.financial_wfo_policy import validate_oos_policy
        validate_oos_policy(self)

        calendar_contract = str(self.calendar_contract).lower().strip()
        if calendar_contract not in {"exact_v2", "intersection_v2", "legacy_v1"}:
            raise ValueError("calendar_contract must be exact_v2, intersection_v2, or legacy_v1")
        object.__setattr__(self, "calendar_contract", calendar_contract)
        missing_policy = str(self.calendar_missing_policy).lower().strip()
        try:
            missing_policy = MissingObservationPolicyV1(missing_policy).value
        except ValueError as exc:
            allowed = ", ".join(item.value for item in MissingObservationPolicyV1)
            raise ValueError(f"calendar_missing_policy must be one of: {allowed}") from exc
        if calendar_contract == "intersection_v2" and missing_policy != MissingObservationPolicyV1.NO_OBSERVATION.value:
            raise ValueError("intersection_v2 requires calendar_missing_policy='no_observation'")
        object.__setattr__(self, "calendar_missing_policy", missing_policy)

        boundary_policy = self.fold_boundary_position_policy.lower().strip()
        boundary_aliases = {
            "carry": FoldAccountPolicyV1.CARRY_POSITION.value,
            "carry_position": FoldAccountPolicyV1.CARRY_POSITION.value,
            "reset_flat": FoldAccountPolicyV1.RESET_FLAT.value,
            "close_at_boundary": FoldAccountPolicyV1.CLOSE_AT_BOUNDARY.value,
            "replay_prior_state": FoldAccountPolicyV1.REPLAY_PRIOR_STATE.value,
        }
        if boundary_policy not in boundary_aliases:
            allowed = ", ".join(boundary_aliases)
            raise NotImplementedError(
                "fold_boundary_position_policy currently supports 'carry' only for legacy callers; "
                f"new explicit policies must be one of: {allowed}"
            )
        object.__setattr__(self, "fold_boundary_position_policy", boundary_policy)
        try:
            raw_account_policy = str(self.fold_account_policy).lower().strip()
            account_policy = FoldAccountPolicyV1(
                boundary_aliases.get(raw_account_policy, raw_account_policy)
            )
        except ValueError as exc:
            allowed = ", ".join(item.value for item in FoldAccountPolicyV1)
            raise ValueError(f"fold_account_policy must be one of: {allowed}") from exc
        alias_policy = boundary_aliases[boundary_policy]
        if boundary_policy != "carry" and account_policy.value != alias_policy:
            raise ValueError(
                "fold_boundary_position_policy and fold_account_policy disagree; "
                "use the same explicit policy or leave the legacy alias as 'carry'"
            )
        if boundary_policy == "carry" and account_policy is not FoldAccountPolicyV1.CARRY_POSITION:
            object.__setattr__(self, "fold_boundary_position_policy", account_policy.value)
        object.__setattr__(self, "fold_account_policy", account_policy.value)

        for name in ("label_horizon_bars", "purge_bars", "embargo_bars"):
            value = getattr(self, name)
            if not isinstance(value, (int, np.integer)) or isinstance(value, bool) or int(value) < 0:
                raise ValueError(f"{name} must be a non-negative integer")
            object.__setattr__(self, name, int(value))
        try:
            warmup_policy = FoldWarmupPolicyV1(str(self.warmup_policy).lower().strip())
        except ValueError as exc:
            allowed = ", ".join(item.value for item in FoldWarmupPolicyV1)
            raise ValueError(f"warmup_policy must be one of: {allowed}") from exc
        warmup_bars = self.warmup_bars
        if warmup_policy is FoldWarmupPolicyV1.EXPLICIT_BARS:
            if not isinstance(warmup_bars, (int, np.integer)) or isinstance(warmup_bars, bool) or int(warmup_bars) <= 0:
                raise ValueError("warmup_policy='explicit_bars' requires warmup_bars > 0")
            warmup_bars = int(warmup_bars)
        elif warmup_bars is not None:
            if not isinstance(warmup_bars, (int, np.integer)) or isinstance(warmup_bars, bool) or int(warmup_bars) < 0:
                raise ValueError("warmup_bars must be a non-negative integer when provided")
            warmup_bars = int(warmup_bars)
        object.__setattr__(self, "warmup_policy", warmup_policy.value)
        object.__setattr__(self, "warmup_bars", warmup_bars)
        object.__setattr__(self, "intent_contract", WfoIntentContractV1.from_value(self.intent_contract))
        lifecycle_policy = str(self.strategy_lifecycle_policy).lower().strip()
        if lifecycle_policy not in {"isolated_v1", "legacy_reuse_v1"}:
            raise ValueError("strategy_lifecycle_policy must be isolated_v1 or legacy_reuse_v1")
        object.__setattr__(self, "strategy_lifecycle_policy", lifecycle_policy)
        proxy_mode = str(self.proxy_validation_mode).lower().strip()
        if proxy_mode not in {"off", "record", "enforce"}:
            raise ValueError("proxy_validation_mode must be off, record, or enforce")
        if self.scoring_backend != "proxy" and proxy_mode != "off":
            raise ValueError("proxy_validation_mode is only valid with scoring_backend='proxy'")
        for name, minimum, maximum in (
            ("proxy_validation_top_fraction", 0.0, 1.0),
            ("proxy_min_spearman", -1.0, 1.0),
            ("proxy_min_top_k_overlap", 0.0, 1.0),
            ("proxy_max_false_positive_rate", 0.0, 1.0),
        ):
            value = float(getattr(self, name))
            if name == "proxy_validation_top_fraction":
                valid = minimum < value <= maximum
                message = f"{name} must be in ({minimum}, {maximum}]"
            else:
                valid = minimum <= value <= maximum
                message = f"{name} must be in [{minimum}, {maximum}]"
            if not valid:
                raise ValueError(message)
            object.__setattr__(self, name, value)
        regret = float(self.proxy_max_winner_regret)
        if regret < 0.0:
            raise ValueError("proxy_max_winner_regret must be >= 0")
        object.__setattr__(self, "proxy_max_winner_regret", regret)
        object.__setattr__(self, "proxy_validation_mode", proxy_mode)
        if self.optuna_trials < 0:
            raise ValueError("optuna_trials must be >= 0")
        if self.optuna_early_stopping is not None and self.optuna_early_stopping <= 0:
            raise ValueError("optuna_early_stopping must be > 0")
        if not 0.0 < self.top_is_fraction <= 1.0:
            raise ValueError("top_is_fraction must be in (0, 1]")
        if self.top_is_k is not None and self.top_is_k <= 0:
            raise ValueError("top_is_k must be > 0 when provided")
        metric = self.candidate_selection_metric.lower().strip()
        if opt_mode == "mode_4_is_only_robust" and metric == "robust_decay":
            metric = "is_only_robust"
        if opt_mode == "mode_5_full_robust" and metric == "robust_decay":
            metric = "full_robust"
        valid_metrics = {
            "robust_decay",
            "mean_oos_sharpe",
            "mean_is_sharpe",
            "is_plateau_robust",
            "is_only_robust",
            "full_robust",
            "full_plateau_robust",
            "full_temporal_robust",
            "full_best",
        }
        if metric not in valid_metrics:
            raise ValueError(
                "candidate_selection_metric must be robust_decay, mean_oos_sharpe, "
                "mean_is_sharpe, is_plateau_robust, is_only_robust, full_robust, "
                "full_plateau_robust, full_temporal_robust, or full_best"
            )
        object.__setattr__(self, "candidate_selection_metric", metric)
        if opt_mode == "mode_4_is_only_robust" and metric != "is_only_robust":
            raise ValueError("mode_4_is_only_robust requires candidate_selection_metric='is_only_robust'")
        if opt_mode == "mode_5_full_robust" and metric not in {
            "full_robust",
            "full_plateau_robust",
            "full_temporal_robust",
            "full_best",
        }:
            raise ValueError(
                "mode_5_full_robust requires candidate_selection_metric to be one of: "
                "full_robust, full_plateau_robust, full_temporal_robust, full_best"
            )
        candidate_decay_lambda = None if self.candidate_decay_lambda is None else float(self.candidate_decay_lambda)
        if candidate_decay_lambda is not None and candidate_decay_lambda < 0.0:
            raise ValueError("candidate_decay_lambda must be >= 0 when provided")
        object.__setattr__(self, "candidate_decay_lambda", candidate_decay_lambda)
        candidate_decay_gamma = None if self.candidate_decay_gamma is None else float(self.candidate_decay_gamma)
        if candidate_decay_gamma is not None and candidate_decay_gamma < 0.0:
            raise ValueError("candidate_decay_gamma must be >= 0 when provided")
        object.__setattr__(self, "candidate_decay_gamma", candidate_decay_gamma)
        if self.sbb_samples <= 0:
            raise ValueError("sbb_samples must be > 0")
        if self.sbb_block_length <= 0:
            raise ValueError("sbb_block_length must be > 0")
        sim = self.sbb_simulation.lower().strip()
        if sim not in {"stationary", "regime", "stress", "garch"}:
            raise ValueError("sbb_simulation must be stationary, regime, stress, or garch")
        object.__setattr__(self, "sbb_simulation", sim)
        if self.regime_count < 2:
            raise ValueError("regime_count must be >= 2")
        if self.regime_lookback <= 0:
            raise ValueError("regime_lookback must be > 0")
        weights = None
        if self.regime_weights is not None:
            weights = _normalize_regime_weights(self.regime_weights, int(self.regime_count))
        object.__setattr__(self, "regime_weights", weights)
        if self.stress_vol_multiplier <= 0.0:
            raise ValueError("stress_vol_multiplier must be > 0")
        if self.garch_p <= 0 or self.garch_q <= 0:
            raise ValueError("garch_p and garch_q must be > 0")
        garch_dist = self.garch_dist.lower().strip()
        if garch_dist not in {"normal", "gaussian", "t", "studentst"}:
            raise ValueError("garch_dist must be normal, gaussian, t, or studentst")
        object.__setattr__(self, "garch_dist", "normal" if garch_dist == "gaussian" else garch_dist)
        if self.garch_vol_multiplier <= 0.0:
            raise ValueError("garch_vol_multiplier must be > 0")
        if not 0.0 < self.flat_top_fraction <= 1.0:
            raise ValueError("flat_top_fraction must be in (0, 1]")
        if self.flat_eps <= 0.0:
            raise ValueError("flat_eps must be > 0")
        if self.flat_min_samples <= 0:
            raise ValueError("flat_min_samples must be > 0")
        selector = self.flat_selector.lower().strip()
        if selector not in {"medoid", "centroid", "feasible_support_projection_v1"}:
            raise ValueError("flat_selector must be medoid, centroid or feasible_support_projection_v1")
        object.__setattr__(self, "flat_selector", selector)
        if not 0.0 <= self.plateau_quantile <= 1.0:
            raise ValueError("plateau_quantile must be in [0, 1]")
        if self.plateau_median_weight < 0.0:
            raise ValueError("plateau_median_weight must be >= 0")
        if self.plateau_std_penalty < 0.0:
            raise ValueError("plateau_std_penalty must be >= 0")
        if self.is_subperiods <= 0:
            raise ValueError("is_subperiods must be > 0")
        if self.q25_weight < 0.0:
            raise ValueError("q25_weight must be >= 0")
        if self.dispersion_penalty < 0.0:
            raise ValueError("dispersion_penalty must be >= 0")
        if self.temporal_weight < 0.0 or self.plateau_weight < 0.0:
            raise ValueError("temporal_weight and plateau_weight must be >= 0")
        scoring_backend = self.scoring_backend.lower().strip()
        if scoring_backend not in {"proxy", "endpoint"}:
            raise ValueError("scoring_backend must be proxy or endpoint")
        if opt_mode == "mode_2_sbb" and scoring_backend == "endpoint":
            raise ValueError("mode_2_sbb requires scoring_backend='proxy' because it simulates train return paths")
        object.__setattr__(self, "scoring_backend", scoring_backend)
        try:
            scoring_days = int(self.scoring_trading_days)
        except (TypeError, ValueError) as exc:
            raise ValueError("scoring_trading_days must be a positive integer") from exc
        if scoring_days <= 0:
            raise ValueError("scoring_trading_days must be > 0")
        object.__setattr__(self, "scoring_trading_days", scoring_days)
        min_trades = None if self.min_trades_per_year is None else float(self.min_trades_per_year)
        if min_trades is not None and min_trades < 0.0:
            raise ValueError("min_trades_per_year must be >= 0 when provided")
        object.__setattr__(self, "min_trades_per_year", min_trades)
        penalty_factor = None if self.trade_penalty_factor is None else float(self.trade_penalty_factor)
        if penalty_factor is not None and penalty_factor < 0.0:
            raise ValueError("trade_penalty_factor must be >= 0 when provided")
        object.__setattr__(self, "trade_penalty_factor", penalty_factor)


@dataclass
class WalkForwardResult:
    """Phase 1 walk-forward artifact returned before/after final backtest."""

    folds: List[WalkForwardFold]
    oos_output: Optional[StrategyOutput]
    fold_table: pd.DataFrame
    params: Dict[str, Any]
    backtest_result: Any = None
    trial_table: pd.DataFrame = field(default_factory=pd.DataFrame)
    candidate_table: pd.DataFrame = field(default_factory=pd.DataFrame)
    best_trial: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    mode5_continuous_accounts: Any = None

    @property
    def oos_positions(self) -> Optional[StrategyOutput]:
        """Alias for `oos_output` used by portfolio-style callers."""
        return self.oos_output


@dataclass(frozen=True)
class WalkForwardTrialRecord:
    """Audit row for one parameter trial."""

    trial_id: int
    params: Dict[str, Any]
    objective: float
    mean_is_sharpe: float
    mean_oos_sharpe: float
    mean_decay: float
    std_decay: float
    fold_metrics: List[Dict[str, Any]]
    pruned: bool = False
    selection_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class _PerFoldScheduleRun:
    """Internal Phase 49A artifact before chronological OOS stitching."""

    outputs: List[StrategyOutput]
    selected_records: List[WalkForwardTrialRecord]
    trial_records: List[WalkForwardTrialRecord]
    candidate_records: List[WalkForwardTrialRecord]
    params_by_fold: Dict[int, Dict[str, Any]]
    selection_rows: List[Dict[str, Any]]
    inner_fold_rows: List[Dict[str, Any]]


class EarlyStoppingCallback(_OptimizationEarlyStopping):
    """Stop Optuna if best value does not improve after N trials."""

    def __init__(self, early_stopping_rounds: int, direction: str = "maximize"):
        super().__init__(patience=int(early_stopping_rounds), direction=direction, min_delta=0.0)
        self.early_stopping_rounds = int(early_stopping_rounds)


class DuplicatePruner:
    """Optuna pruner that avoids running duplicate parameter sets."""

    def __init__(self):
        self.trial_params = set()

    def prune(self, study, trial) -> bool:
        params_key = stable_params_key(trial.params)
        if params_key in self.trial_params:
            return True
        self.trial_params.add(params_key)
        return False


def logging_callback(study, frozen_trial) -> None:
    """Record previous best value when Optuna improves."""
    previous_best_value = study.user_attrs.get("previous_best_value", None)
    if previous_best_value != study.best_value:
        study.set_user_attr("previous_best_value", study.best_value)


def walkforward_support_matrix(as_dataframe: bool = True):
    """
    Return the current walk-forward compatibility matrix.

    This is intentionally public so notebooks/services can validate a route
    before wiring a strategy into `QuantBTEndpoint.walk_forward(...)`.
    """
    entries = [
        WalkForwardCompatibilityEntry(
            target_mode="signal_notional",
            expected_output="pd.Series scalar signal",
            final_engine="native_vectorized or native_event",
            status="supported",
            notes="Recommended default for single-symbol systematic alpha.",
        ),
        WalkForwardCompatibilityEntry(
            target_mode="notional",
            expected_output="pd.Series scalar target",
            final_engine="native_vectorized or native_event",
            status="supported",
            notes="Explicit notional sizing route.",
        ),
        WalkForwardCompatibilityEntry(
            target_mode="unit",
            expected_output="pd.Series scalar target",
            final_engine="native_vectorized or native_event",
            status="supported",
            notes="Explicit unit sizing route.",
        ),
        WalkForwardCompatibilityEntry(
            target_mode="pct_equity",
            expected_output="pd.Series scalar weight",
            final_engine="legacy BacktestEngine",
            status="supported",
            notes="Legacy `%_equity` accounting route.",
        ),
        WalkForwardCompatibilityEntry(
            target_mode="dca_ladder",
            expected_output="pd.Series structural ladder level",
            final_engine="legacy BacktestEngine",
            status="supported",
            notes="Requires high/low data for intrabar ladder fills.",
        ),
        WalkForwardCompatibilityEntry(
            target_mode="portfolio",
            expected_output="pd.DataFrame or dict[str, pd.Series]",
            final_engine="PortfolioBacktestEngine",
            status="supported",
            notes="Multi-symbol portfolio positions stitched across OOS folds.",
        ),
        WalkForwardCompatibilityEntry(
            target_mode="basket",
            expected_output="pd.Series scalar basket signal",
            final_engine="native_event basket route",
            status="supported",
            notes="Requires BasketSpec on the endpoint.",
        ),
        WalkForwardCompatibilityEntry(
            target_mode="arbitrage",
            expected_output="pd.Series scalar package signal",
            final_engine="supported arbitrage package route",
            status="partial",
            notes="Current supported arbitrage specs only; future specialized engines reserved.",
        ),
        WalkForwardCompatibilityEntry(
            target_mode="nautilus_validation",
            expected_output="pd.Series scalar signal",
            final_engine="Nautilus adapter",
            status="reserved",
            notes="Reserved for future WFO parity validation, not routed by walk-forward today.",
        ),
    ]
    from .wfo_execution import EXECUTION_ROUTES
    entries.extend(WalkForwardCompatibilityEntry(target_mode=route,
        expected_output="WfoExecutionWindow", final_engine="explicit existing execution_endpoint",
        status="opt_in", notes="Original reset diagnostics; continuous final account; synthetic qualification only.")
        for route in sorted(EXECUTION_ROUTES))
    from .optimization.meta_selection.domains.registry import check_route_inventory, route_metadata

    check_route_inventory(entry.target_mode for entry in entries)
    rows = [{**entry.__dict__, **route_metadata(entry.target_mode)} for entry in entries]
    if as_dataframe:
        return pd.DataFrame(rows)
    return rows


class WalkForwardEngine:
    """
    Time-safe walk-forward splitter and OOS stitcher.

    The engine can use fixed `params`, Optuna decay search, SBB robustness, or
    flat-minima selection. The final output is always stitched OOS only;
    endpoint simulation is still delegated to QuantBT's normal backtest routes.
    """

    def __init__(
        self,
        strategy: Any,
        config: Optional[WalkForwardConfig] = None,
        scorer: Optional[Callable[..., Dict[str, float]]] = None,
        native_scorer: Optional[Callable[..., Dict[str, float]]] = None,
        *,
        is_pool_observer=None,
    ):
        if strategy is None:
            raise ValueError("WalkForwardEngine requires a strategy callable or strategy class/object")
        self.strategy = strategy
        self.config = config or WalkForwardConfig()
        self._research_retention_plan = ResearchRetentionPlanV1.from_config(self.config)
        self._research_full_trial_records: List[WalkForwardTrialRecord] = []
        self._research_full_candidate_records: List[WalkForwardTrialRecord] = []
        self.scorer = scorer
        self.native_scorer = native_scorer
        self._is_pool_observer = is_pool_observer
        if is_pool_observer is not None:
            is_pool_observer.validate(self.config, scorer)
        if self.config.scoring_backend == "endpoint" and self.scorer is None:
            raise ValueError("scoring_backend='endpoint' requires a scorer callback")
        if any(self.config.metadata.get(key, "raise") != "raise" for key in
               ("financial_undefined_is_policy", "financial_undefined_oos_policy")):
            from .backends.financial_wfo_scorer import FinancialWfoEndpointScorerV1
            if type(self.scorer) is not FinancialWfoEndpointScorerV1:
                raise NotImplementedError("financial undefined policy requires FinancialWfoEndpointScorerV1")
        if self.config.scoring_backend == "proxy" and self.config.proxy_validation_mode == "enforce" and self.native_scorer is None:
            raise ValueError(
                "proxy_validation_mode='enforce' requires a native_scorer; "
                "use an endpoint-backed scorer or disable proxy enforcement"
            )
        if self.config.meta_selection is not None:
            from .optimization.meta_selection.config import validate_meta_route
            validate_meta_route(self.config)

    def run(
        self,
        data,
        params: Optional[Dict[str, Any]] = None,
        param_ranges: Optional[Dict[str, Any]] = None,
        datetime_index: Optional[Union[pd.DatetimeIndex, pd.Series]] = None,
        *,
        meta_history=None,
    ) -> WalkForwardResult:
        """Build folds, call the strategy per fold, and stitch OOS output."""
        reset_deployment(self)
        self._meta_runtime = None
        if self.config.meta_selection is not None:
            from .optimization.meta_selection.runtime import PublicMetaRuntime
            if params is not None or not param_ranges:
                raise ValueError("META_METHODOLOGY_UNSUPPORTED: optimizing param_ranges required")
            self._meta_runtime = PublicMetaRuntime(self, meta_history, param_ranges)
            self._is_pool_observer = self._meta_runtime.capture
        elif getattr(meta_history, "regime_gate", None) is not None:
            raise ValueError("RI_REGIME_POLICY_UNSUPPORTED: the efficiency gate requires active Meta Selection")
        profile_enabled = bool(self.config.metadata.get("profile_walkforward", False))
        perf01_enabled = bool(self.config.metadata.get("perf_01_profile", False))
        self._performance_profile = {"enabled": profile_enabled, "strategy_calls": 0, "score_calls": 0}
        self._perf01_profile_enabled = perf01_enabled
        self._required_computation_plan: RequiredComputationPlanV1 = compile_walkforward_computation_plan(self.config)
        self._research_retention_plan = ResearchRetentionPlanV1.from_config(self.config)
        self._research_full_trial_records = []
        self._research_full_candidate_records = []
        self._perf01_profiler = ExclusiveWorkProfilerV1(
            enabled=perf01_enabled,
            route_id="QuantBTEndpoint.walk_forward",
        )
        self._lifecycle_records: List[Dict[str, Any]] = []
        self._lifecycle_records_dropped = 0
        self._strategy_market_fingerprints: Dict[int, str] = {}
        self._prepared_wfo_strategy_adapter: PreparedWfoStrategyAdapterV1 | None = None
        self._prepared_wfo_strategy_metadata: Dict[str, Any] = {
            "schema": "quantbt-prepared-wfo-strategy-v1",
            "requested_policy": "off",
            "resolved_adapter": "w0",
            "reason": "not_prepared",
        }
        self._prepared_wfo_strategy_lifecycle_record: Dict[str, Any] | None = None
        self._proxy_validation: Dict[str, Any] = {
            "mode": self.config.proxy_validation_mode,
            "status": "not_requested" if self.config.proxy_validation_mode == "off" else "pending",
            "selection_mutated": False,
            "selection_scope": "is_only",
        }
        self._wfo_execution_scope: Dict[str, object] | None = None
        self._wfo_execution_runtime: WfoExecutionReuseRuntimeV1 | None = None
        prepare_started = time.perf_counter()
        with self._perf01_profiler.stage("prepare_validate_ingest"):
            requested_index = _infer_datetime_index(data, datetime_index)
            positional_clock = requested_index if datetime_index is not None else None
            calendar_plan = _prepare_walkforward_calendar_plan(
                data,
                requested_index=requested_index,
                config=self.config,
                positional_clock=positional_clock,
            )
            idx = requested_index if calendar_plan is None else calendar_plan.datetime_index
            if datetime_index is not None and not requested_index.equals(idx):
                raise ValueError(
                    "walk-forward datetime_index must exactly match the CalendarPlanV2 canonical clock; "
                    "omit datetime_index to use the configured canonical calendar"
                )
            data_for_strategy = _align_data_to_datetime_index(
                data,
                idx,
                calendar_contract=self.config.calendar_contract,
                calendar_plan=calendar_plan,
                positional_clock=positional_clock,
                require_clock=self.config.optimization_schedule != "global",
            )
            account_index = idx
            if self.config.mode5_calibration is not None:
                from .mode5.continuous_binding import ContinuousMode5Calibration
                from .mode5.continuous_scope import ContinuousAccountScope
                if isinstance(self.config.mode5_calibration, ContinuousMode5Calibration):
                    account_index = ContinuousAccountScope.from_contract(
                        self.config.mode5_calibration.continuous_contract, idx).scored_index
            folds = self.build_folds(account_index)
            self._mode5_runtime = None
            if self.config.mode5_calibration is not None:
                from .mode5.continuous_binding import ContinuousMode5Calibration
                from .mode5.continuous_runtime import PublicContinuousMode5Runtime
                from .mode5.runtime import PublicMode5Runtime
                if params is not None or not param_ranges:
                    raise ValueError("diagnostics-first Mode5 requires sealed optimizing ranges")
                runtime = (PublicContinuousMode5Runtime
                    if isinstance(self.config.mode5_calibration, ContinuousMode5Calibration)
                    else PublicMode5Runtime)
                self._mode5_runtime = runtime(self, self.config.mode5_calibration,
                    data_for_strategy, idx, param_ranges)
            if self._meta_runtime is not None:
                self._meta_runtime.validate_market(data_for_strategy, idx, folds)
            self._sampler_studies = []
            self._sampler_bridges = None
            sampler_requested = (self.config.sampler_config is not None or self.config.sampler_warm_start
                or self.config.flat_selector == "feasible_support_projection_v1"
                or self.config.parameter_constraints is not None or self.config.result_constraints is not None
                or any(isinstance(spec, Mapping) for spec in (param_ranges or {}).values()))
            if sampler_requested:
                from .optimization.wfo_study import prepare_wfo_studies
                if params is not None or self.config.optimization_mode == "none" or self.config.optuna_trials <= 0:
                    raise ValueError("SAMPLER_SPACE_UNSUPPORTED: sampler configuration requires an optimizing WFO study")
                groups = [(0, folds)] if self.config.optimization_schedule == "global" else [
                    (fold.fold_id, _build_inner_folds(fold, self.config) if
                     self.config.optimization_schedule == "per_fold_causal" and self.config.optimization_mode == "mode_1_decay"
                     else [fold]) for fold in folds]
                self._sampler_bridges = prepare_wfo_studies(self.config, param_ranges, groups,
                    strategy_identity=strategy_fingerprint(self.strategy), derive_seed=_derive_fold_seed)
            use_prepared_context = bool(self.config.metadata.get("use_prepared_wfo_context", True))
            prepared_context = (
                PreparedWalkForwardContext.prepare(
                    data=data_for_strategy,
                    datetime_index=idx,
                    folds=folds,
                    config=self.config,
                    calendar_plan=calendar_plan,
                )
                if use_prepared_context
                else None
            )
        for scorer in (self.scorer, self.native_scorer):
            plan_validator = getattr(scorer, "validate_walkforward_plan", None)
            if callable(plan_validator):
                plan_validator(idx, folds)
        if profile_enabled:
            self._performance_profile["data_alignment_fold_prepare_seconds"] = time.perf_counter() - prepare_started
        self._prepared_context = prepared_context
        with self._perf01_profiler.stage("prepare_validate_ingest"):
            if prepared_context is not None and hasattr(self.scorer, "bind_walkforward_context"):
                self.scorer.bind_walkforward_context(prepared_context)
            if prepared_context is not None and hasattr(self.native_scorer, "bind_walkforward_context"):
                self.native_scorer.bind_walkforward_context(prepared_context)
            for scorer in (self.scorer, self.native_scorer):
                if scorer is not None and hasattr(scorer, "bind_computation_plan"):
                    scorer.bind_computation_plan(self._required_computation_plan)
                if scorer is not None and hasattr(scorer, "bind_performance_profiler"):
                    scorer.bind_performance_profiler(self._perf01_profiler)
            self._wfo_execution_runtime = WfoExecutionReuseRuntimeV1(
                config=self.config,
                prepared_context=prepared_context,
                strategy_fingerprint=strategy_fingerprint(self.strategy),
                scorer=self.scorer,
            )
        result: WalkForwardResult | None = None
        try:
            (
                self._prepared_wfo_strategy_adapter,
                self._prepared_wfo_strategy_metadata,
                self._prepared_wfo_strategy_lifecycle_record,
            ) = prepare_public_wfo_strategy(
                strategy=self.strategy,
                data=data_for_strategy,
                datetime_index=idx,
                folds=folds,
                config=self.config,
            )
            result = self._run_aligned(
                data_for_strategy=data_for_strategy,
                idx=account_index,
                folds=folds,
                params=params,
                param_ranges=param_ranges,
                prepared_context=prepared_context,
                calendar_plan=calendar_plan,
            )
            if self._meta_runtime is not None:
                self._meta_runtime.finalize(result)
            if self._mode5_runtime is not None:
                if isinstance(self._mode5_runtime, PublicContinuousMode5Runtime):
                    result.mode5_continuous_accounts = self._mode5_runtime.detach_account_retention()
                result.metadata["mode5_diagnostics_first"] = self._mode5_runtime.metadata
            if prepared_context is not None and prepared_context._witness_owners:
                prepared_context.validate_source(data_for_strategy)
            return result
        finally:
            adapter = self._prepared_wfo_strategy_adapter
            if adapter is not None:
                adapter.close()
                self._prepared_wfo_strategy_metadata = adapter.metadata()
            lifecycle_record = self._prepared_wfo_strategy_lifecycle_record
            if lifecycle_record is not None:
                self._append_lifecycle_record(lifecycle_record)
            runtime = self._wfo_execution_runtime
            runtime_metadata = runtime.close() if runtime is not None else None
            if result is not None:
                result.metadata["prepared_wfo_strategy"] = dict(self._prepared_wfo_strategy_metadata)
                result.metadata["strategy_lifecycle_table"] = pd.DataFrame(self._lifecycle_records)
                result.metadata["required_computation_plan"] = self._required_computation_plan.metadata()
                result.metadata["perf_01_profile"] = self._perf01_profiler.snapshot()
                if runtime_metadata is not None:
                    result.metadata["wfo_evaluation_runtime"] = runtime_metadata
                research_audit = result.metadata.get("research_audit")
                if research_audit is not None:
                    research_audit.finalize_runtime(
                        runtime=runtime_metadata,
                        performance=result.metadata.get("perf_01_profile"),
                    )
                    result.metadata["research_audit_summary"] = research_audit.metadata()
            self._prepared_wfo_strategy_adapter = None
            self._prepared_wfo_strategy_lifecycle_record = None
            self._prepared_context = None
            self._wfo_execution_runtime = None
            self._strategy_market_fingerprints = {}
            if self._meta_runtime is not None:
                self._is_pool_observer = None
                self._meta_runtime.close()
            if prepared_context is not None:
                prepared_context.close_witnesses()
            mode5_runtime = getattr(self, "_mode5_runtime", None)
            if mode5_runtime is not None:
                mode5_runtime.close()
                self._mode5_runtime = None

    def _run_aligned(
        self,
        *,
        data_for_strategy,
        idx: pd.DatetimeIndex,
        folds: Sequence[WalkForwardFold],
        params: Optional[Dict[str, Any]],
        param_ranges: Optional[Dict[str, Any]],
        prepared_context: Optional[PreparedWalkForwardContext],
        calendar_plan: Optional[CalendarPlanV2],
    ) -> WalkForwardResult:
        schedule = self.config.optimization_schedule
        params_by_fold: Dict[int, Dict[str, Any]] = {}
        selection_rows: List[Dict[str, Any]] = []
        inner_fold_rows: List[Dict[str, Any]] = []

        if schedule == "global":
            optimization_requested = (
                params is None
                and self.config.optimization_mode in {
                    "mode_1_decay",
                    "mode_2_sbb",
                    "mode_3_flat_minima",
                    "mode_4_is_only_robust",
                    "mode_5_full_robust",
                }
                and self.config.optuna_trials > 0
            )
            trial_records: List[WalkForwardTrialRecord] = []
            candidate_records: List[WalkForwardTrialRecord] = []
            if params is not None:
                chosen_params = dict(params)
                selected_record = self.evaluate_params(
                    data=data_for_strategy,
                    folds=folds,
                    params=chosen_params,
                    trial_id=0,
                )
                trial_records.append(selected_record)
            elif optimization_requested:
                selected_record, trial_records, candidate_records = self.optimize_params(
                    data=data_for_strategy,
                    folds=folds,
                    param_ranges=param_ranges or {},
                )
                chosen_params = dict(selected_record.params)
            else:
                chosen_params = dict(_default_params_from_ranges(param_ranges or {}))
                selected_record = self.evaluate_params(
                    data=data_for_strategy,
                    folds=folds,
                    params=chosen_params,
                    trial_id=0,
                )
                trial_records.append(selected_record)

            outputs: List[StrategyOutput] = []
            for fold in folds:
                out = self._call_strategy(data=data_for_strategy, params=chosen_params, fold=fold)
                outputs.append(_slice_output_to_test(out, fold.test_index))
                deployment_generation(self)
        else:
            if params is not None:
                raise ValueError(
                    "per-fold optimization schedules require param_ranges and do not "
                    "accept one fixed params dictionary"
                )
            scheduled = self._run_per_fold_schedule(
                data=data_for_strategy,
                folds=folds,
                param_ranges=param_ranges or {},
            )
            outputs = scheduled.outputs
            trial_records = scheduled.trial_records
            candidate_records = scheduled.candidate_records
            params_by_fold = scheduled.params_by_fold
            selection_rows = scheduled.selection_rows
            inner_fold_rows = scheduled.inner_fold_rows
            selected_record = scheduled.selected_records[-1]
            chosen_params = dict(selected_record.params)

        self._validate_proxy_screening(
            data=data_for_strategy,
            folds=folds,
            records=(candidate_records or trial_records),
            selected=selected_record,
        )

        result_adaptation_started = time.perf_counter()
        stitched = stitch_oos_outputs(
            outputs=outputs,
            folds=folds,
            full_index=idx,
            fill_value=self.config.fill_value,
        )
        from .wfo_execution import EXECUTION_ROUTES, assemble_final_execution
        assembly_metadata = {}
        if (self.config.target_mode in EXECUTION_ROUTES
                and getattr(self.strategy, "assemble_wfo_execution", None) is not None):
            stitched, assembly_metadata = assemble_final_execution(
                self.strategy, route=self.config.target_mode, index=idx, folds=folds,
                params_by_fold=params_by_fold or {f.fold_id: chosen_params for f in folds},
                windows=outputs, data=data_for_strategy,
            )
        fold_table = _fold_table(folds)
        boundary_table = _fold_boundary_table(
            stitched,
            folds=folds,
            full_index=idx,
            fill_value=self.config.fill_value,
            account_policy=self.config.fold_account_policy,
        )
        account_execution_plan = _fold_account_execution_plan(
            folds=folds,
            full_index=idx,
            policy=self.config.fold_account_policy,
        )
        schedule_contract = resolve_causality_schedule_v2(
            optimization_schedule=self.config.optimization_schedule,
            optimization_mode=self.config.optimization_mode,
            trusted_strategy_global=bool(self.config.trusted_strategy_global),
        )
        prepared_strategy_active = self._prepared_wfo_strategy_adapter is not None
        if prepared_strategy_active:
            signal_causality_scope = "prepared_strategy_declared_parameter_independent_cache_v1"
        elif schedule_contract is WfoCausalityScheduleV2.RETROSPECTIVE_GLOBAL:
            signal_causality_scope = "retrospective_global_strategy_data"
        elif bool(self.config.intent_contract.certified):
            signal_causality_scope = "strategy_declared_timing_contract"
        else:
            signal_causality_scope = "legacy_series_adapter_timing_unverified"
        if schedule == "per_fold_decay":
            validation_claim = "selection_adjusted_oos"
            causality_claim = "fold_local_decay_calibration"
            chronological_validation_claim = "selection_adjusted_outer_oos"
            oos_used_for_selection = True
            params_semantics = "last_completed_fold_selected_params"
        elif schedule == "per_fold_causal":
            strict_claim = (
                "strict_nested_fold_local_retraining"
                if self.config.optimization_mode == "mode_1_decay"
                else "strict_fold_local_retraining"
            )
            validation_claim = strict_claim
            causality_claim = strict_claim
            chronological_validation_claim = "strict_outer_oos_after_frozen_selection"
            oos_used_for_selection = False
            params_semantics = "last_completed_fold_selected_params"
        else:
            validation_claim = (
                "none_full_sample_calibration"
                if self.config.optimization_mode == "mode_5_full_robust"
                else "walk_forward_oos"
            )
            causality_claim = "retrospective_global_calibration"
            chronological_validation_claim = "not_causal_multi_fold_global_calibration"
            oos_used_for_selection = bool(
                optimization_requested
                and selected_record.selection_metadata.get("stage") == "oos_candidate_selection"
                and selected_record.selection_metadata.get("selected_by")
                in {"robust_decay", "mean_oos_sharpe"}
            )
            params_semantics = "single_global_parameter_set"

        execution_runtime = getattr(self, "_wfo_execution_runtime", None)
        if execution_runtime is not None:
            execution_runtime.finalize_selection(
                selected_params=chosen_params,
                deployment_scope={
                    "fold_count": int(len(folds)),
                    "fold_account_policy": self.config.fold_account_policy,
                    "target_mode": self.config.target_mode,
                    "stitched_output": "oos_only",
                },
            )

        result = WalkForwardResult(
            folds=folds,
            oos_output=stitched,
            fold_table=fold_table,
            params=chosen_params,
            trial_table=_trial_table(trial_records),
            candidate_table=_trial_table(candidate_records),
            best_trial=_trial_to_dict(selected_record),
            metadata={
                **self.config.metadata,
                **assembly_metadata,
                "engine": "walk_forward_phase49a" if schedule != "global" else "walk_forward_phase4",
                "split_mode": str(self.config.split_mode),
                "split_frequency": self.config.split_frequency,
                "window_mode": self.config.window_mode,
                "target_mode": self.config.target_mode,
                "optimization_mode": self.config.optimization_mode,
                "optimization_schedule": schedule,
                "causality_schedule_v2": schedule_contract.value,
                "wfo_contract_schema": "quantbt-wfo-contract-v1",
                "signal_causality_scope": signal_causality_scope,
                "fold_boundary_position_policy": self.config.fold_boundary_position_policy,
                "fold_account_policy": self.config.fold_account_policy,
                "intent_contract": self.config.intent_contract.metadata(),
                "strategy_lifecycle_policy": self.config.strategy_lifecycle_policy,
                "strategy_fingerprint": strategy_fingerprint(self.strategy),
                "strategy_lifecycle_table": pd.DataFrame(self._lifecycle_records),
                "strategy_lifecycle_records_dropped": int(self._lifecycle_records_dropped),
                "prepared_wfo_strategy": dict(self._prepared_wfo_strategy_metadata),
                "calendar_plan": None if calendar_plan is None else calendar_plan.metadata(),
                "calendar_contract": self.config.calendar_contract,
                "label_horizon_bars": int(self.config.label_horizon_bars),
                "purge_bars": int(self.config.purge_bars),
                "embargo_bars": int(self.config.embargo_bars),
                "warmup_policy": self.config.warmup_policy,
                "warmup_bars": self.config.warmup_bars,
                "validation_claim": validation_claim,
                "causality_claim": causality_claim,
                "full_sample_used_for_selection": self.config.optimization_mode == "mode_5_full_robust",
                "oos_used_for_selection": oos_used_for_selection,
                "params_semantics": params_semantics,
                "params_by_fold": params_by_fold,
                "fold_selection_table": pd.DataFrame(selection_rows),
                "inner_fold_table": pd.DataFrame(inner_fold_rows),
                "fold_boundary_table": boundary_table,
                "account_execution": account_execution_plan["execution_mode"],
                "account_execution_plan": account_execution_plan,
                "n_folds": len(folds),
                "n_studies": len(folds) if schedule != "global" else int(optimization_requested),
                "optuna_trials_scope": (
                    "per_fold" if schedule != "global" else ("global" if optimization_requested else "none")
                ),
                "optuna_trials_configured_per_study": int(self.config.optuna_trials),
                "n_optuna_trial_rows": _optuna_record_count(trial_records),
                "n_trials": len(trial_records),
                "n_candidates": len(candidate_records),
                "trial_ledger_mode": (
                    "compact" if self.config.metadata.get("compact_trial_ledger", True) else "full"
                ),
                "full_trial_metrics_retained": 1 if selected_record.fold_metrics else 0,
                "top_is_fraction": self.config.top_is_fraction,
                "top_is_k": self.config.top_is_k,
                "candidate_selection_metric": self.config.candidate_selection_metric,
                "chronological_validation_claim": chronological_validation_claim,
                "inner_validation": _inner_validation_metadata(self.config),
                "data_hash": _data_hash(data_for_strategy),
                "config_hash": _config_hash(self.config),
                "random_seed": self.config.random_seed,
                "scoring_trading_days": self.config.scoring_trading_days,
                "min_trades_per_year": self.config.min_trades_per_year,
                "trade_penalty_factor": self.config.trade_penalty_factor,
                "sbb_simulation": self.config.sbb_simulation,
                "sbb_samples": self.config.sbb_samples,
                "sbb_block_length": self.config.sbb_block_length,
                "regime_count": self.config.regime_count,
                "regime_lookback": self.config.regime_lookback,
                "regime_weights": self.config.regime_weights,
                "stress_vol_multiplier": self.config.stress_vol_multiplier,
                "garch_p": self.config.garch_p,
                "garch_q": self.config.garch_q,
                "garch_dist": self.config.garch_dist,
                "garch_vol_multiplier": self.config.garch_vol_multiplier,
                "numba_enabled": bool(self.config.use_numba and _NUMBA_AVAILABLE),
                "plateau_quantile": self.config.plateau_quantile,
                "plateau_median_weight": self.config.plateau_median_weight,
                "plateau_std_penalty": self.config.plateau_std_penalty,
                "plateau_size_bonus": self.config.plateau_size_bonus,
                "is_subperiods": self.config.is_subperiods,
                "q25_weight": self.config.q25_weight,
                "dispersion_penalty": self.config.dispersion_penalty,
                "temporal_weight": self.config.temporal_weight,
                "plateau_weight": self.config.plateau_weight,
                "use_bootstrap_penalty": self.config.use_bootstrap_penalty,
                "use_complexity_penalty": self.config.use_complexity_penalty,
                "scoring_backend": self.config.scoring_backend,
                "proxy_validation": self._proxy_validation_metadata(),
                "prepared_wfo_context": (
                    prepared_context.metadata
                    if prepared_context is not None
                    else {"enabled": False, "run_local": True}
                ),
                "required_computation_plan": self._required_computation_plan.metadata(),
                "performance_profile": dict(getattr(self, "_performance_profile", {})),
                "wfo_evaluation_runtime": (
                    execution_runtime.metadata()
                    if execution_runtime is not None
                    else {"schema": "quantbt-wfo-evaluation-runtime-v1", "resolved_policy": "unavailable"}
                ),
            },
        )
        if self._sampler_bridges is not None:
            result.metadata["sampler_studies"] = list(self._sampler_studies)
        audit_requested = (
            self._research_retention_plan.research_retention != "none"
            or self._research_retention_plan.financial_retention != "score"
        )
        if audit_requested:
            audit_trial_records = (
                self._research_full_trial_records
                if self._research_retention_plan.research_retention == "full_trial_ledger"
                and self._research_full_trial_records
                else trial_records
            )
            audit_candidate_records = (
                self._research_full_candidate_records
                if self._research_retention_plan.research_retention == "full_trial_ledger"
                and self._research_full_candidate_records
                else candidate_records
            )
            research_audit = build_walkforward_research_audit(
                config=self.config,
                result_metadata=result.metadata,
                param_ranges=param_ranges,
                trial_records=audit_trial_records,
                candidate_records=audit_candidate_records,
                selected_record=selected_record,
                folds=folds,
                params_by_fold=params_by_fold,
                result_kind="signal_wfo",
            )
            result.metadata["research_audit"] = research_audit
            result.metadata["research_audit_summary"] = research_audit.metadata()
        else:
            result.metadata["research_audit"] = None
            result.metadata["research_audit_summary"] = {
                "schema": "quantbt-research-audit-v1",
                "enabled": False,
                "retention": self._research_retention_plan.metadata(),
                "reason": "research_retention='none' and financial_retention='score'",
            }
        if bool(getattr(self, "_perf01_profile_enabled", False)):
            self._perf01_profile_add(
                "metrics_analysis_audit_encode_flush_public_adapt",
                elapsed_ns=int((time.perf_counter() - result_adaptation_started) * 1_000_000_000.0),
            )
        return result

    def _run_per_fold_schedule(
        self,
        data,
        folds: Sequence[WalkForwardFold],
        param_ranges: Dict[str, Any],
    ) -> _PerFoldScheduleRun:
        """Run independent chronological studies under the Phase 49A contract."""
        schedule = self.config.optimization_schedule
        outputs: List[StrategyOutput] = []
        selected_records: List[WalkForwardTrialRecord] = []
        trial_records: List[WalkForwardTrialRecord] = []
        candidate_records: List[WalkForwardTrialRecord] = []
        params_by_fold: Dict[int, Dict[str, Any]] = {}
        selection_rows: List[Dict[str, Any]] = []
        inner_fold_rows: List[Dict[str, Any]] = []

        for fold in folds:
            begin_causal = getattr(self.scorer, "begin_causal_fold", None)
            if schedule == "per_fold_causal" and callable(begin_causal):
                begin_causal(fold)
            if self._meta_runtime is not None:
                self._meta_runtime.begin_fold(fold)
            fold_seed = _derive_fold_seed(self.config.random_seed, fold.fold_id)
            is_nested_mode1 = (
                schedule == "per_fold_causal"
                and self.config.optimization_mode == "mode_1_decay"
            )
            inner_folds: List[WalkForwardFold] = []
            if is_nested_mode1:
                inner_folds = list(self._prepared_inner_folds(fold))
            common_metadata = {
                "optimization_schedule": schedule,
                "schedule_fold_id": int(fold.fold_id),
                "study_id": int(fold.fold_id),
                "fold_seed": int(fold_seed),
                "selection_data_start": fold.train_start,
                "selection_data_end": fold.train_end,
                "test_start": fold.test_start,
                "test_end": fold.test_end,
                "inner_fold_count": int(len(inner_folds)),
                "inner_validation": _inner_validation_metadata(self.config),
            }
            if is_nested_mode1:
                selected, fold_trials, fold_candidates = self.optimize_params(
                    data=data,
                    folds=inner_folds,
                    param_ranges=param_ranges,
                    random_seed=fold_seed,
                    study_id=int(fold.fold_id),
                    evaluate_oos_candidates=True,
                    research_context=common_metadata,
                )
                inner_fold_rows.extend(
                    _inner_fold_audit_rows(
                        outer_fold=fold,
                        inner_folds=inner_folds,
                    )
                )
            else:
                selected, fold_trials, fold_candidates = self.optimize_params(
                    data=data,
                    folds=[fold],
                    param_ranges=param_ranges,
                    random_seed=fold_seed,
                    study_id=int(fold.fold_id),
                    evaluate_oos_candidates=schedule == "per_fold_decay",
                    research_context=common_metadata,
                )

            oos_used = schedule == "per_fold_decay"
            selection_label = (
                "fold_local_decay_calibration"
                if oos_used
                else (
                    "strict_nested_fold_local_retraining"
                    if is_nested_mode1
                    else "strict_fold_local_retraining"
                )
            )
            tagged_trials = [
                _with_selection_metadata(
                    record,
                    {**record.selection_metadata, **common_metadata},
                )
                for record in fold_trials
            ]
            tagged_candidates = [
                _with_selection_metadata(
                    record,
                    {**record.selection_metadata, **common_metadata},
                )
                for record in fold_candidates
            ]

            selected = _with_selection_metadata(
                selected,
                {
                    **selected.selection_metadata,
                    **common_metadata,
                    "causality_claim": selection_label,
                    "outer_oos_used_for_selection": bool(oos_used),
                    "oos_used_for_selection": bool(oos_used),
                    "selection_adjustment_note": (
                        "same_fold_oos_used_for_candidate_decay_selection"
                        if oos_used
                        else (
                            "outer_oos_excluded_from_nested_inner_decay_selection"
                            if is_nested_mode1
                            else "outer_oos_excluded_from_parameter_selection"
                        )
                    ),
                },
            )
            if self._meta_runtime is not None:
                selected = self._meta_runtime.select(fold, selected)
            seal_causal = getattr(self.scorer, "seal_causal_fold", None)
            if schedule == "per_fold_causal" and callable(seal_causal):
                seal_causal(fold)
            params_by_fold[int(fold.fold_id)] = dict(selected.params)

            out = self._call_strategy(data=data, params=dict(selected.params), fold=fold)
            out = _slice_output_to_test(out, fold.test_index)
            outputs.append(out)
            deployment_generation(self)
            if self._meta_runtime is not None:
                self._meta_runtime.observe(data, fold)

            oos_disposition = {}
            if oos_used:
                outer_is = float(selected.mean_is_sharpe)
                outer_oos = float(selected.mean_oos_sharpe)
                outer_decay = float(selected.mean_decay)
            else:
                oos_metrics = self._score_strategy_output(
                    data,
                    out,
                    fold.test_index,
                    fold=fold,
                    params=dict(selected.params),
                    context="post-selection outer OOS realization",
                    trial_id=int(selected.trial_id),
                )
                required = self._required_trades(fold.test_index)
                factor = 1.0 if self.config.trade_penalty_factor is None else float(self.config.trade_penalty_factor)
                penalty = trade_frequency_penalty(oos_metrics["trade_count"], required, factor)
                outer_is = float(selected.mean_is_sharpe)
                outer_oos = float(oos_metrics["sharpe"] - penalty)
                outer_decay = float(outer_is - outer_oos)
                if self.config.metadata.get("financial_undefined_oos_policy", "raise") != "raise":
                    from .backends.financial_wfo_policy import OOS_REPORT_FIELDS
                    oos_disposition = {key: oos_metrics.get(key) for key in OOS_REPORT_FIELDS}
                missing_oos = bool(oos_disposition.get("financial_undefined_oos_measurement"))
                selected = _with_selection_metadata(
                    selected,
                    {
                        **selected.selection_metadata,
                        "outer_is_metric": outer_is,
                        "outer_oos_metric": None if missing_oos else outer_oos,
                        "outer_realized_decay": None if missing_oos else outer_decay,
                        **oos_disposition,
                        "outer_oos_trade_count": float(oos_metrics["trade_count"]),
                        "outer_oos_trade_penalty": float(penalty),
                    },
                )

            selected_records.append(selected)
            trial_records.extend(tagged_trials)
            candidate_records.extend(tagged_candidates)
            optuna_rows = sum(
                1
                for record in tagged_trials
                if record.pruned or record.selection_metadata.get("stage") == "is_search"
            )
            selection_rows.append(
                {
                    "fold_id": int(fold.fold_id),
                    "study_id": int(fold.fold_id),
                    "fold_seed": int(fold_seed),
                    "train_start": fold.train_start,
                    "train_end": fold.train_end,
                    "test_start": fold.test_start,
                    "test_end": fold.test_end,
                    "selected_trial_id": int(selected.trial_id),
                    "selected_params": dict(selected.params),
                    "selected_is_objective": float(selected.mean_is_sharpe),
                    "candidate_is_metric": outer_is,
                    "candidate_oos_metric": None if oos_disposition.get("financial_undefined_oos_measurement") else outer_oos,
                    "candidate_decay": None if oos_disposition.get("financial_undefined_oos_measurement") else outer_decay,
                    **oos_disposition,
                    "candidate_count": int(len(tagged_candidates)),
                    "study_trial_rows": int(optuna_rows),
                    "outer_oos_used_for_selection": bool(oos_used),
                    "causality_claim": selection_label,
                    "inner_fold_count": int(len(inner_folds)),
                    "inner_validation": _inner_validation_metadata(self.config),
                }
            )

        return _PerFoldScheduleRun(
            outputs=outputs,
            selected_records=selected_records,
            trial_records=trial_records,
            candidate_records=candidate_records,
            params_by_fold=params_by_fold,
            selection_rows=selection_rows,
            inner_fold_rows=inner_fold_rows,
        )

    def _capture_research_records(
        self,
        *,
        trial_records: Sequence[WalkForwardTrialRecord],
        candidate_records: Sequence[WalkForwardTrialRecord],
        context: Mapping[str, Any] | None = None,
    ) -> None:
        """Keep full records only for an explicitly requested research ledger.

        Public ``trial_table`` may stay compact for compatibility.  This side
        channel is populated before compaction and is never used by selection,
        pruning, score reuse, or the final stitched account.
        """

        if self._research_retention_plan.research_retention != "full_trial_ledger":
            return
        common = dict(context or {})

        def tagged(records: Sequence[WalkForwardTrialRecord]) -> list[WalkForwardTrialRecord]:
            if not common:
                return list(records)
            return [
                _with_selection_metadata(
                    record,
                    {**dict(record.selection_metadata), **common},
                )
                for record in records
            ]

        self._research_full_trial_records.extend(tagged(trial_records))
        self._research_full_candidate_records.extend(tagged(candidate_records))

    def optimize_params(
        self,
        data,
        folds: Sequence[WalkForwardFold],
        param_ranges: Dict[str, Any],
        random_seed: Optional[int] = None,
        evaluate_oos_candidates: bool = True,
        *,
        study_id: int = 0,
        research_context: Mapping[str, Any] | None = None,
    ) -> tuple[WalkForwardTrialRecord, List[WalkForwardTrialRecord], List[WalkForwardTrialRecord]]:
        """Run anti-leakage two-stage optimization and return selected params plus ledgers."""
        mode5_runtime = getattr(self, "_mode5_runtime", None)
        if mode5_runtime is not None:
            return mode5_runtime.optimize(data, folds, param_ranges)
        if not param_ranges:
            raise ValueError(f"{self.config.optimization_mode} optimization requires param_ranges")
        validate_param_ranges(param_ranges, context=self.config.optimization_mode)
        try:
            import optuna
        except ImportError as exc:  # pragma: no cover - environment guard
            raise ImportError("WalkForwardEngine optimization requires optuna") from exc

        records: List[WalkForwardTrialRecord] = []
        seen_params = set()
        financial_undefined = self.config.metadata.get("financial_undefined_is_policy", "raise")
        from .backends.financial_wfo_scorer import FinancialWfoMeasurementError
        compact_ledger = bool(self.config.metadata.get("compact_trial_ledger", True))
        study_seed = int(self.config.random_seed if random_seed is None else random_seed)
        study_identifier = int(study_id)
        bridge = (getattr(self, "_sampler_bridges", None) or {}).get(study_identifier)
        if bridge is None and (self.config.sampler_config is not None or self.config.sampler_warm_start
            or self.config.flat_selector == "feasible_support_projection_v1"
            or self.config.parameter_constraints is not None or self.config.result_constraints is not None
            or any(isinstance(spec, Mapping) for spec in param_ranges.values())):
            from .optimization.wfo_study import prepare_wfo_studies
            bridge = prepare_wfo_studies(self.config, param_ranges, [(study_identifier, folds)],
                strategy_identity=strategy_fingerprint(self.strategy), derive_seed=_derive_fold_seed)[study_identifier]
            if bridge.seed != study_seed:
                raise ValueError("resolved sampler stage seed differs from execution seed")
            if not hasattr(self, "_sampler_studies"):
                self._sampler_studies = []

        def rejected_record(trial, params, reason, *, failure=None, financial_failure=None):
            trial.set_user_attr("qms_rejection_reason", reason)
            unavailable = np.nan if financial_failure is not None else 0.0
            records.append(WalkForwardTrialRecord(trial_id=int(trial.number), params=dict(params),
                objective=-np.inf, mean_is_sharpe=unavailable, mean_oos_sharpe=unavailable,
                mean_decay=unavailable, std_decay=unavailable, fold_metrics=[], pruned=True,
                selection_metadata={"reason": reason, "state": "PRUNED",
                    **({"stage": "is_search", "financial_undefined_measurement": financial_failure}
                       if financial_failure is not None else {}),
                    **({"invalid_execution_intent": failure} if failure is not None else {})}))
            raise optuna.TrialPruned(reason)

        def objective(trial):
            requested, params = bridge.suggest(trial) if bridge else (None, _sample_params(trial, param_ranges))
            params_key = stable_params_key(params)
            if params_key in seen_params:
                if bridge:
                    rejected_record(trial, params, "DUPLICATE_EFFECTIVE_PARAMS")
                record = WalkForwardTrialRecord(
                    trial_id=int(trial.number),
                    params=dict(params),
                    objective=-np.inf,
                    mean_is_sharpe=0.0,
                    mean_oos_sharpe=0.0,
                    mean_decay=0.0,
                    std_decay=0.0,
                    fold_metrics=[],
                    pruned=True,
                )
                records.append(record)
                raise optuna.TrialPruned("duplicate parameter set")
            seen_params.add(params_key)
            if bridge and self.config.parameter_constraints is not None:
                if not bridge.constraints(trial, self.config.parameter_constraints(dict(params))):
                    rejected_record(trial, params, "PARAMETER_CONSTRAINT")
            try:
                if self.config.optimization_mode == "mode_2_sbb":
                    record = self.evaluate_params_sbb(
                        data=data,
                        folds=folds,
                        params=params,
                        trial_id=trial.number,
                        execution_seed=study_seed,
                        study_id=study_identifier,
                    )
                else:
                    record = self.evaluate_params_is(
                        data=data,
                        folds=folds,
                        params=params,
                        trial_id=trial.number,
                        execution_seed=study_seed,
                        study_id=study_identifier,
                    )
            except FinancialWfoMeasurementError as error:
                if financial_undefined != "prune_undefined_v1":
                    raise
                failure = error.undefined_is_metadata()
                if failure is None:
                    raise
                trial.set_user_attr("financial_undefined_measurement", failure)
                rejected_record(trial, params, error.score.reason, financial_failure=failure)
            except Exception as error:
                failure = nonpositive_price_cause(error)
                if (self.config.metadata.get("invalid_execution_intent_policy", "raise")
                        != "prune_nonpositive_price_v1" or failure is None):
                    raise
                trial.set_user_attr("invalid_execution_intent", failure.metadata())
                rejected_record(trial, params, failure.reason, failure=failure.metadata())
            if bridge:
                if not np.isfinite(record.objective):
                    rejected_record(trial, params, "NONFINITE_OBJECTIVE")
                feasible = True
                if self.config.result_constraints is not None:
                    feasible = bridge.constraints(trial, self.config.result_constraints(record))
                record = _with_selection_metadata(record, {**record.selection_metadata,
                    "requested_params": requested, "effective_params": dict(params),
                    "candidate_id": trial.user_attrs["qms_candidate_id"], "feasible": feasible,
                    "source": trial.user_attrs["qms_source"], "optuna_state": "COMPLETE"})
                if not feasible:
                    trial.set_user_attr("qms_rejection_reason", "RESULT_CONSTRAINT")
            records.append(record)
            if not compact_ledger:
                trial.set_user_attr("fold_metrics", record.fold_metrics)
                trial.set_user_attr("params", record.params)
                trial.set_user_attr("mean_is_sharpe", record.mean_is_sharpe)
                trial.set_user_attr("mean_oos_sharpe", record.mean_oos_sharpe)
                trial.set_user_attr("mean_decay", record.mean_decay)
                trial.set_user_attr("std_decay", record.std_decay)
            return record.objective

        sampler = bridge.observed if bridge else build_sampler(SamplerConfig(), seed=study_seed,
            search_space=param_ranges, objective_count=1)
        pruner = DuplicatePruner()
        study = optuna.create_study(direction="maximize", sampler=sampler, pruner=pruner)
        if bridge:
            bridge.enqueue(study, self.config.sampler_warm_start)
        completion_safe_logging = (bridge is not None or financial_undefined != "raise"
            or self.config.metadata.get("invalid_execution_intent_policy") == "prune_nonpositive_price_v1")
        if completion_safe_logging:
            from .optimization.wfo_study import logging_completed
        callbacks = [logging_completed if completion_safe_logging else logging_callback]
        if self.config.optuna_early_stopping is not None:
            callbacks.append(EarlyStoppingCallback(self.config.optuna_early_stopping))
        study.optimize(
            objective,
            n_trials=int(self.config.optuna_trials),
            callbacks=callbacks,
            show_progress_bar=False,
        )
        if bridge:
            self._sampler_studies.append({**bridge.metadata(study), "study_id": study_identifier,
                "optimization_mode": self.config.optimization_mode,
                "optimization_schedule": self.config.optimization_schedule})
        del study
        selectable = records if bridge is None else [r for r in records if r.selection_metadata.get("feasible", True)]
        candidates = _select_is_candidate_records(selectable, param_ranges, self.config)
        if self.config.optimization_mode == "mode_5_full_robust":
            if not candidates:
                raise ValueError("full-sample robust optimization produced no candidates")
            selected = _with_selection_metadata(
                candidates[0],
                {
                    **candidates[0].selection_metadata,
                    "stage": "full_sample_candidate_selection",
                    "candidate_selection_complete": True,
                    "oos_seen_by_optuna": False,
                    "oos_used_for_selection": False,
                    "full_sample_used_for_selection": True,
                    "validation_claim": "none_full_sample_calibration",
                    "intended_use": "production_calibration",
                },
            )
            records.extend(candidates)
            self._capture_research_records(
                trial_records=records,
                candidate_records=candidates,
                context=research_context,
            )
            return selected, self._compact_trial_records(records), self._compact_trial_records(candidates)
        if not evaluate_oos_candidates:
            if self.config.optimization_mode != "mode_4_is_only_robust":
                raise NotImplementedError(
                    "OOS-free candidate selection is currently certified for Mode 4 only"
                )
            if not candidates:
                raise ValueError("IS-only robust optimization produced no candidates")
            selected = _with_selection_metadata(
                candidates[0],
                {
                    **candidates[0].selection_metadata,
                    "stage": "is_only_candidate_selection",
                    "candidate_selection_complete": True,
                    "oos_seen_by_optuna": False,
                    "oos_used_for_selection": False,
                },
            )
            if self._is_pool_observer is not None:
                self._is_pool_observer.capture(engine=self, data=data, folds=folds,
                    param_ranges=param_ranges, selected=selected, records=records,
                    study_id=study_identifier, seed=study_seed)
                selected = self._is_pool_observer.strip_support(selected)
                records = [self._is_pool_observer.strip_support(record) for record in records]
                candidates = [self._is_pool_observer.strip_support(record) for record in candidates]
            self._capture_research_records(
                trial_records=records,
                candidate_records=candidates,
                context=research_context,
            )
            return selected, self._compact_trial_records(records), self._compact_trial_records(candidates)
        candidate_records = []
        seen_candidate_params = set()
        for candidate_id, candidate in enumerate(candidates):
            params_key = tuple(sorted(candidate.params.items()))
            if params_key in seen_candidate_params:
                continue
            seen_candidate_params.add(params_key)
            evaluated = self.evaluate_params(
                data=data,
                folds=folds,
                params=dict(candidate.params),
                trial_id=int(candidate.trial_id),
                stage="oos_candidate_selection",
                adaptive_optimizer=False,
                execution_seed=study_seed,
                study_id=study_identifier,
            )
            evaluated = _with_selection_metadata(
                evaluated,
                {
                    **candidate.selection_metadata,
                    "stage": "oos_candidate_selection",
                    "candidate_id": int(candidate_id),
                    "source_trial_id": int(candidate.trial_id),
                    "source_is_objective": float(candidate.objective),
                    "oos_seen_by_optuna": False,
                },
            )
            candidate_records.append(evaluated)
        if not candidate_records:
            raise ValueError("anti-leakage optimization produced no OOS candidates")
        best = _select_oos_candidate_record(candidate_records, self.config)
        if self._is_pool_observer is not None:
            self._is_pool_observer.capture(engine=self, data=data, folds=folds,
                param_ranges=param_ranges, selected=best, records=records,
                candidate_records=candidate_records, study_id=study_identifier, seed=study_seed)
            best = self._is_pool_observer.strip_support(best)
            records = [self._is_pool_observer.strip_support(r) for r in records]
            candidate_records = [self._is_pool_observer.strip_support(r) for r in candidate_records]
        records.extend(candidate_records)
        self._capture_research_records(
            trial_records=records,
            candidate_records=candidate_records,
            context=research_context,
        )
        return best, self._compact_trial_records(records), self._compact_trial_records(candidate_records)

    def _compact_trial_records(
        self,
        records: Sequence[WalkForwardTrialRecord],
    ) -> List[WalkForwardTrialRecord]:
        if not bool(self.config.metadata.get("compact_trial_ledger", True)):
            return list(records)
        return [_without_fold_metrics(record) for record in records]

    def evaluate_params_is(
        self,
        data,
        folds: Sequence[WalkForwardFold],
        params: Dict[str, Any],
        trial_id: int = 0,
        *,
        execution_seed: Optional[int] = None,
        study_id: int = 0,
    ) -> WalkForwardTrialRecord:
        """Score params on in-sample folds only for anti-leakage Optuna search."""
        fold_metrics = []
        is_scores = []
        score_tasks = []
        fold_work = []
        exact_is_shard_aliases = {}
        work_generations = []
        reuse_full_is_shard = (
            self.config.scoring_backend == "endpoint"
            and self.config.optimization_mode in {"mode_4_is_only_robust", "mode_5_full_robust"}
            and self.config.is_subperiods == 1
            and qualifies_exact_is_shard_reuse(self.scorer)
        )
        for fold in folds:
            is_output = self._call_strategy_for_indices(
                data=data,
                params=params,
                train_index=fold.train_index,
                test_index=fold.train_index,
                fold=fold,
                context="anti-leakage in-sample search",
            )
            is_task = len(score_tasks)
            score_tasks.append(
                (is_output, fold.train_index, fold, params, "anti-leakage in-sample search")
            )
            generated = generation_ids(self)
            work_generations.append(generated)
            shard_tasks = []
            if self.config.optimization_mode in {"mode_4_is_only_robust", "mode_5_full_robust"}:
                for shard_id, shard_index in enumerate(
                    self._prepared_subperiods(fold.train_index)
                ):
                    if len(shard_index) < 2:
                        continue
                    shard_tasks.append((shard_id, shard_index, len(score_tasks)))
                    if reuse_full_is_shard and shard_index.equals(fold.train_index):
                        exact_is_shard_aliases[len(score_tasks)] = is_task
                    score_tasks.append(
                        (
                            _slice_output_to_test(is_output, shard_index),
                            shard_index,
                            fold,
                            params,
                            f"is-only robustness subperiod {shard_id}",
                        )
                    )
                    work_generations.append(generated)
            fold_work.append((fold, is_task, shard_tasks))

        scored = self._score_strategy_outputs_with_scope(
            data,
            score_tasks,
            trial_id=trial_id,
            params=params,
            stage="is_search",
            adaptive_optimizer=True,
            execution_seed=execution_seed,
            study_id=study_id,
            exact_is_shard_aliases=exact_is_shard_aliases,
            work_roles=("candidate_is",) * len(score_tasks),
            work_generations=tuple(work_generations),
        )
        for fold, is_task, shard_tasks in fold_work:
            is_metrics = scored[is_task]
            required_trades = self._required_trades(fold.train_index)
            factor = 1.0 if self.config.trade_penalty_factor is None else float(self.config.trade_penalty_factor)
            penalty = trade_frequency_penalty(is_metrics["trade_count"], required_trades, factor)
            is_sharpe = is_metrics["sharpe"] - penalty
            shard_stats = self._summarize_is_subperiod_metrics(
                [
                    (shard_index, scored[task_index])
                    for _shard_id, shard_index, task_index in shard_tasks
                ]
            )
            is_scores.append(is_sharpe)
            fold_metrics.append(
                {
                    "fold_id": fold.fold_id,
                    "train_start": fold.train_start,
                    "train_end": fold.train_end,
                    "test_start": fold.test_start,
                    "test_end": fold.test_end,
                    "is_sharpe": is_sharpe,
                    "is_sharpe_raw": is_metrics["sharpe"],
                    "is_turnover": is_metrics["turnover"],
                    "is_trade_count": is_metrics["trade_count"],
                    "is_required_trades": required_trades,
                    "is_trade_penalty": penalty,
                    "oos_evaluated": False,
                    **{key: is_metrics[key] for key in ("financial_metric_identity",
                        "financial_metric_status", "original_fill_count", "activity_definition")
                        if key in is_metrics},
                    **({"meta_observation": is_metrics["meta_observation"]}
                       if "meta_observation" in is_metrics else {}),
                    **shard_stats,
                }
            )

        mean_is = float(np.mean(is_scores)) if is_scores else 0.0
        shard_values = _collect_subperiod_sharpes(fold_metrics)
        temporal_stats = _temporal_robustness_stats(
            shard_values,
            q25_weight=float(self.config.q25_weight),
            dispersion_penalty=float(self.config.dispersion_penalty),
            fallback=mean_is,
        )
        temporal_stats["is_subperiod_count"] = temporal_stats["temporal_count"]
        record = WalkForwardTrialRecord(
            trial_id=int(trial_id),
            params=dict(params),
            objective=mean_is,
            mean_is_sharpe=mean_is,
            mean_oos_sharpe=0.0,
            mean_decay=0.0,
            std_decay=0.0,
            fold_metrics=fold_metrics,
            selection_metadata={
                "stage": "is_search",
                "objective_mode": self.config.optimization_mode,
                "oos_seen_by_optuna": False,
                **temporal_stats,
            },
        )
        if self.config.flat_selector == "feasible_support_projection_v1":
            from .optimization.representatives import bind_is_record
            record = bind_is_record(self, data, folds, record, execution_seed, study_id)
        return record

    def _summarize_is_subperiod_metrics(
        self,
        shard_metrics: Sequence[tuple[pd.DatetimeIndex, Dict[str, float]]],
    ) -> Dict[str, Any]:
        """Apply the existing temporal score formula to pre-scored IS shards."""

        if self.config.optimization_mode not in {"mode_4_is_only_robust", "mode_5_full_robust"}:
            return {}
        scores = []
        raw_scores = []
        trade_counts = []
        factor = 1.0 if self.config.trade_penalty_factor is None else float(self.config.trade_penalty_factor)
        for shard_index, metrics in shard_metrics:
            required = self._required_trades(shard_index)
            penalty = trade_frequency_penalty(metrics["trade_count"], required, factor)
            raw = float(metrics["sharpe"])
            raw_scores.append(raw)
            scores.append(float(raw - penalty))
            trade_counts.append(float(metrics["trade_count"]))
        stats = _temporal_robustness_stats(
            scores,
            q25_weight=float(self.config.q25_weight),
            dispersion_penalty=float(self.config.dispersion_penalty),
            fallback=0.0,
        )
        return {
            "is_subperiod_sharpes": [float(x) for x in scores],
            "is_subperiod_sharpes_raw": [float(x) for x in raw_scores],
            "is_subperiod_trade_counts": [float(x) for x in trade_counts],
            "is_subperiod_count": int(len(scores)),
            "is_subperiod_median": stats["temporal_median"],
            "is_subperiod_q25": stats["temporal_q25"],
            "is_subperiod_mad": stats["temporal_mad"],
            "is_temporal_score": stats["temporal_score"],
        }

    def _score_is_subperiods(
        self,
        data,
        is_output: StrategyOutput,
        train_index: pd.DatetimeIndex,
        fold: WalkForwardFold,
        params: Dict[str, Any],
    ) -> Dict[str, Any]:
        if self.config.optimization_mode not in {"mode_4_is_only_robust", "mode_5_full_robust"}:
            return {}
        tasks = []
        shard_indices = []
        for shard_id, shard_index in enumerate(
            self._prepared_subperiods(train_index)
        ):
            if len(shard_index) < 2:
                continue
            shard_indices.append(shard_index)
            tasks.append(
                (
                    _slice_output_to_test(is_output, shard_index),
                    shard_index,
                    fold,
                    params,
                    f"is-only robustness subperiod {shard_id}",
                )
            )
        metrics = self._score_strategy_outputs_batch(data, tasks)
        return self._summarize_is_subperiod_metrics(list(zip(shard_indices, metrics, strict=True)))

    def evaluate_params(
        self,
        data,
        folds: Sequence[WalkForwardFold],
        params: Dict[str, Any],
        trial_id: int = 0,
        *,
        stage: str = "fixed_or_post_selection_evaluation",
        adaptive_optimizer: bool = False,
        execution_seed: Optional[int] = None,
        study_id: int = 0,
    ) -> WalkForwardTrialRecord:
        """Score params with mode_1_decay return-proxy metrics."""
        fold_metrics = []
        is_scores = []
        oos_scores = []
        decay = []
        score_tasks = []
        work_generations = []
        fold_work = []
        for fold in folds:
            is_output = self._call_strategy_for_indices(
                data=data,
                params=params,
                train_index=fold.train_index,
                test_index=fold.train_index,
                fold=fold,
                context="in-sample scoring",
            )
            is_generation = generation_ids(self)
            oos_output = self._call_strategy_for_indices(
                data=data,
                params=params,
                train_index=fold.train_index,
                test_index=fold.test_index,
                fold=fold,
                context="out-of-sample scoring",
            )
            work_generations.extend((is_generation, generation_ids(self)))
            is_task = len(score_tasks)
            score_tasks.append(
                (is_output, fold.train_index, fold, params, "in-sample scoring")
            )
            oos_task = len(score_tasks)
            score_tasks.append(
                (oos_output, fold.test_index, fold, params, "out-of-sample scoring")
            )
            fold_work.append((fold, is_task, oos_task))

        scored = self._score_strategy_outputs_with_scope(
            data,
            score_tasks,
            trial_id=trial_id,
            params=params,
            stage=stage,
            adaptive_optimizer=adaptive_optimizer,
            execution_seed=execution_seed,
            study_id=study_id,
            work_roles=("candidate_is", "counterfactual_forward") * len(folds),
            work_generations=tuple(work_generations),
        )
        for fold, is_task, oos_task in fold_work:
            is_metrics = scored[is_task]
            oos_metrics = scored[oos_task]
            is_required_trades = self._required_trades(fold.train_index)
            oos_required_trades = self._required_trades(fold.test_index)
            factor = 1.0 if self.config.trade_penalty_factor is None else float(self.config.trade_penalty_factor)
            is_penalty = trade_frequency_penalty(is_metrics["trade_count"], is_required_trades, factor)
            oos_penalty = trade_frequency_penalty(oos_metrics["trade_count"], oos_required_trades, factor)
            is_sharpe = is_metrics["sharpe"] - is_penalty
            oos_sharpe = oos_metrics["sharpe"] - oos_penalty
            d = is_sharpe - oos_sharpe
            is_scores.append(is_sharpe)
            oos_scores.append(oos_sharpe)
            decay.append(d)
            fold_metrics.append(
                {
                    "fold_id": fold.fold_id,
                    "train_start": fold.train_start,
                    "train_end": fold.train_end,
                    "test_start": fold.test_start,
                    "test_end": fold.test_end,
                    "is_sharpe": is_sharpe,
                    "oos_sharpe": oos_sharpe,
                    "is_sharpe_raw": is_metrics["sharpe"],
                    "oos_sharpe_raw": oos_metrics["sharpe"],
                    "decay": d,
                    "is_turnover": is_metrics["turnover"],
                    "oos_turnover": oos_metrics["turnover"],
                    "is_trade_count": is_metrics["trade_count"],
                    "oos_trade_count": oos_metrics["trade_count"],
                    "is_required_trades": is_required_trades,
                    "oos_required_trades": oos_required_trades,
                    "is_trade_penalty": is_penalty,
                    "oos_trade_penalty": oos_penalty,
                }
            )

        mean_oos = float(np.mean(oos_scores)) if oos_scores else 0.0
        mean_is = float(np.mean(is_scores)) if is_scores else 0.0
        mean_decay = float(np.mean(decay)) if decay else 0.0
        std_decay = float(np.std(decay, ddof=1)) if len(decay) > 1 else 0.0
        decay_lambda = self.config.decay_lambda if self.config.candidate_decay_lambda is None else self.config.candidate_decay_lambda
        decay_gamma = self.config.decay_gamma if self.config.candidate_decay_gamma is None else self.config.candidate_decay_gamma
        objective = (
            mean_oos
            - float(decay_lambda) * std_decay
            - float(decay_gamma) * max(0.0, mean_decay)
        )
        return WalkForwardTrialRecord(
            trial_id=int(trial_id),
            params=dict(params),
            objective=float(objective),
            mean_is_sharpe=mean_is,
            mean_oos_sharpe=mean_oos,
            mean_decay=mean_decay,
            std_decay=std_decay,
            fold_metrics=fold_metrics,
        )

    def evaluate_params_sbb(
        self,
        data,
        folds: Sequence[WalkForwardFold],
        params: Dict[str, Any],
        trial_id: int = 0,
        *,
        execution_seed: Optional[int] = None,
        study_id: int = 0,
    ) -> WalkForwardTrialRecord:
        """
        Score params with train-only synthetic OOS robustness.

        The strategy is evaluated on each train fold, then its train return
        proxy is simulated with the selected Mode 2 generator. The selected
        objective rewards high synthetic Sharpe and penalizes estimated decay
        from original IS Sharpe to synthetic Sharpe. OOS bars are not evaluated
        inside the Optuna objective.
        """
        fold_metrics = []
        is_scores = []
        synthetic_scores = []
        synthetic_stds = []
        decay = []
        score_tasks = []
        work_generations = []
        fold_work = []
        for fold in folds:
            is_output = self._call_strategy_for_indices(
                data=data,
                params=params,
                train_index=fold.train_index,
                test_index=fold.train_index,
                fold=fold,
                context="sbb train scoring",
            )
            is_task = len(score_tasks)
            score_tasks.append(
                (is_output, fold.train_index, fold, params, "sbb train scoring")
            )
            work_generations.append(generation_ids(self))
            fold_work.append((fold, is_output, is_task))

        scored = self._score_strategy_outputs_with_scope(
            data,
            score_tasks,
            trial_id=trial_id,
            params=params,
            stage="sbb_search",
            adaptive_optimizer=True,
            execution_seed=execution_seed,
            study_id=study_id,
            work_roles=("candidate_is",) * len(score_tasks),
            work_generations=tuple(work_generations),
        )
        for fold, is_output, is_task in fold_work:
            is_metrics = scored[is_task]
            returns = strategy_return_series(
                data,
                is_output,
                fold.train_index,
            ).to_numpy(dtype=np.float64)
            seed = int(self.config.random_seed) + int(trial_id) * 100_003 + int(fold.fold_id) * 9_176
            boot = synthetic_walkforward_sharpes(
                returns=returns,
                n_samples=int(self.config.sbb_samples),
                block_length=int(self.config.sbb_block_length),
                seed=seed,
                trading_days=int(self.config.scoring_trading_days),
                use_numba=bool(self.config.use_numba),
                simulation=self.config.sbb_simulation,
                regime_count=int(self.config.regime_count),
                regime_lookback=int(self.config.regime_lookback),
                regime_weights=self.config.regime_weights,
                stress_vol_multiplier=float(self.config.stress_vol_multiplier),
                garch_p=int(self.config.garch_p),
                garch_q=int(self.config.garch_q),
                garch_dist=self.config.garch_dist,
                garch_vol_multiplier=float(self.config.garch_vol_multiplier),
            )
            synthetic_mean = float(np.mean(boot)) if len(boot) else 0.0
            synthetic_std = float(np.std(boot, ddof=1)) if len(boot) > 1 else 0.0
            required_trades = self._required_trades(fold.train_index)
            factor = 1.0 if self.config.trade_penalty_factor is None else float(self.config.trade_penalty_factor)
            penalty = trade_frequency_penalty(is_metrics["trade_count"], required_trades, factor)
            is_sharpe = is_metrics["sharpe"] - penalty
            synthetic_sharpe = synthetic_mean - penalty
            d = float(is_sharpe - synthetic_sharpe)
            fold_objective = (
                synthetic_sharpe
                - float(self.config.sbb_decay_lambda) * max(0.0, d)
                - float(self.config.sbb_std_penalty) * synthetic_std
            )
            is_scores.append(is_sharpe)
            synthetic_scores.append(synthetic_sharpe)
            synthetic_stds.append(synthetic_std)
            decay.append(d)
            fold_metrics.append(
                {
                    "fold_id": fold.fold_id,
                    "train_start": fold.train_start,
                    "train_end": fold.train_end,
                    "test_start": fold.test_start,
                    "test_end": fold.test_end,
                    "is_sharpe": is_sharpe,
                    "synthetic_oos_sharpe": synthetic_sharpe,
                    "is_sharpe_raw": is_metrics["sharpe"],
                    "synthetic_oos_sharpe_raw": synthetic_mean,
                    "synthetic_oos_std": synthetic_std,
                    "decay": d,
                    "sbb_objective": float(fold_objective),
                    "sbb_samples": int(self.config.sbb_samples),
                    "sbb_block_length": int(self.config.sbb_block_length),
                    "sbb_simulation": self.config.sbb_simulation,
                    "regime_count": int(self.config.regime_count),
                    "regime_lookback": int(self.config.regime_lookback),
                    "regime_weights": self.config.regime_weights,
                    "stress_vol_multiplier": float(self.config.stress_vol_multiplier),
                    "garch_p": int(self.config.garch_p),
                    "garch_q": int(self.config.garch_q),
                    "garch_dist": self.config.garch_dist,
                    "garch_vol_multiplier": float(self.config.garch_vol_multiplier),
                    "is_turnover": is_metrics["turnover"],
                    "is_trade_count": is_metrics["trade_count"],
                    "is_required_trades": required_trades,
                    "is_trade_penalty": penalty,
                }
            )

        mean_is = float(np.mean(is_scores)) if is_scores else 0.0
        mean_synthetic = float(np.mean(synthetic_scores)) if synthetic_scores else 0.0
        mean_synthetic_std = float(np.mean(synthetic_stds)) if synthetic_stds else 0.0
        mean_decay = float(np.mean(decay)) if decay else 0.0
        std_decay = float(np.std(decay, ddof=1)) if len(decay) > 1 else 0.0
        objective = (
            mean_synthetic
            - float(self.config.sbb_decay_lambda) * max(0.0, mean_decay)
            - float(self.config.sbb_std_penalty) * mean_synthetic_std
        )
        return WalkForwardTrialRecord(
            trial_id=int(trial_id),
            params=dict(params),
            objective=float(objective),
            mean_is_sharpe=mean_is,
            mean_oos_sharpe=mean_synthetic,
            mean_decay=mean_decay,
            std_decay=std_decay,
            fold_metrics=fold_metrics,
            selection_metadata={
                "stage": "is_search",
                "objective_mode": "mode_2_sbb",
                "sbb_samples": int(self.config.sbb_samples),
                "sbb_block_length": int(self.config.sbb_block_length),
                "sbb_simulation": self.config.sbb_simulation,
                "regime_count": int(self.config.regime_count),
                "regime_lookback": int(self.config.regime_lookback),
                "regime_weights": self.config.regime_weights,
                "stress_vol_multiplier": float(self.config.stress_vol_multiplier),
                "garch_p": int(self.config.garch_p),
                "garch_q": int(self.config.garch_q),
                "garch_dist": self.config.garch_dist,
                "garch_vol_multiplier": float(self.config.garch_vol_multiplier),
                "oos_seen_by_optuna": False,
            },
        )

    def build_folds(self, idx: pd.DatetimeIndex) -> List[WalkForwardFold]:
        """Return canonical-clock chronological folds without lookahead.

        The raw calendar spans are converted once into integer boundaries.  A
        fold's train tail is then purged before its test range, while an
        embargo is an explicit non-trading gap before the next eligible OOS
        range.  This makes all temporal exclusions inspectable rather than a
        hidden boolean mask inside strategy or optimizer code.
        """
        idx = validate_datetime(idx)
        if len(idx) == 0:
            raise ValueError("walk-forward datetime index is empty")

        if self.config.optimization_mode == "mode_5_full_robust":
            if len(idx) < self.config.min_train_bars:
                raise ValueError("full-sample robust calibration produced too few bars")
            return [
                WalkForwardFold(
                    fold_id=0,
                    train_start=idx[0],
                    train_end=idx[-1],
                    test_start=idx[0],
                    test_end=idx[-1],
                    train_index=idx,
                    test_index=idx,
                    cutoff_timestamp=idx[-1],
                    account_policy=self.config.fold_account_policy,
                )
            ]

        first_oos = _first_oos_timestamp(self.config.split_mode)
        if first_oos <= idx[0]:
            raise ValueError("first OOS timestamp must be after the first data timestamp")
        if first_oos > idx[-1]:
            raise ValueError("first OOS timestamp is after the available data")

        first_test_start = int(idx.searchsorted(first_oos, side="left"))
        if first_test_start >= len(idx):
            raise ValueError("first OOS timestamp is after the available data")

        if self.config.split_frequency == "single":
            raw_train_start = (
                0
                if self.config.window_mode == "expanding"
                else int(idx.searchsorted(first_oos - pd.Timedelta(self.config.train_window), side="left"))
            )
            fold = _build_fold_v2(
                idx,
                fold_id=0,
                raw_train_start=raw_train_start,
                test_start=first_test_start,
                test_stop=len(idx),
                config=self.config,
            )
            if fold is None or len(fold.train_index) < self.config.min_train_bars:
                raise ValueError("train/test split produced too few train bars")
            if len(fold.test_index) < self.config.min_test_bars:
                raise ValueError("train/test split produced too few test bars")
            return [fold]

        step = _frequency_offset(self.config.split_frequency)
        folds: List[WalkForwardFold] = []
        test_start_position = first_test_start
        fold_id = 0
        while test_start_position < len(idx):
            test_start = idx[test_start_position]
            test_stop_timestamp = test_start + step
            test_stop_position = int(idx.searchsorted(test_stop_timestamp, side="left"))
            if test_stop_position <= test_start_position:
                test_stop_position = min(len(idx), test_start_position + 1)
            test_bars = test_stop_position - test_start_position
            if test_bars < self.config.min_test_bars:
                test_start_position = test_stop_position
                continue

            if self.config.window_mode == "expanding":
                raw_train_start = 0
            else:
                raw_train_start = int(
                    idx.searchsorted(test_start - pd.Timedelta(self.config.train_window), side="left")
                )
            fold = _build_fold_v2(
                idx,
                fold_id=fold_id,
                raw_train_start=raw_train_start,
                test_start=test_start_position,
                test_stop=test_stop_position,
                config=self.config,
            )
            if fold is None or len(fold.train_index) < self.config.min_train_bars:
                test_start_position = test_stop_position
                continue
            folds.append(fold)
            fold_id += 1
            test_start_position = test_stop_position + int(self.config.embargo_bars)

        if not folds:
            raise ValueError("walk-forward split produced no folds")
        return folds

    def _score_strategy_output(
        self,
        data,
        output: StrategyOutput,
        index: pd.DatetimeIndex,
        fold: WalkForwardFold,
        params: Dict[str, Any],
        context: str,
        trial_id: int = -1,
    ) -> Dict[str, float]:
        return self._score_strategy_outputs_with_scope(
            data,
            [(output, index, fold, params, context)],
            trial_id=-1,
            params=params,
            stage=context,
            adaptive_optimizer=False,
            execution_seed=int(self.config.random_seed),
            study_id=int(fold.fold_id),
            work_roles=("selected_replay",),
            work_generations=(generation_ids(self),),
            work_trial_id=trial_id,
        )[0]

    def _score_strategy_outputs_with_scope(
        self,
        data,
        tasks: Sequence[tuple[StrategyOutput, pd.DatetimeIndex, WalkForwardFold, Dict[str, Any], str]],
        *,
        trial_id: int,
        params: Mapping[str, Any],
        stage: str,
        adaptive_optimizer: bool,
        execution_seed: Optional[int] = None,
        study_id: int = 0,
        exact_is_shard_aliases: Optional[Mapping[int, int]] = None,
        work_roles=None,
        work_generations=None,
        work_trial_id=None,
    ) -> list[Dict[str, float]]:
        """Score a batch while attaching an explicit optimizer interaction scope.

        The scope is observation-only.  It lets the run-local reuse runtime
        prove that adaptive Optuna objective evaluation always executes rather
        than reading a terminal result produced by another interaction.
        """

        previous = getattr(self, "_wfo_execution_scope", None)
        self._wfo_execution_scope = {
            "trial_id": int(trial_id),
            "candidate_id": _strategy_candidate_id(params),
            "stage": str(stage),
            "adaptive_optimizer": bool(adaptive_optimizer),
            "rng_seed": int(self.config.random_seed if execution_seed is None else execution_seed),
            "study_id": int(study_id),
            "_work_roles": tuple(work_roles) if work_roles is not None else (None,) * len(tasks),
            "_work_generations": tuple(work_generations) if work_generations is not None else ((),) * len(tasks),
            "_work_trial_id": work_trial_id,
        }
        try:
            if exact_is_shard_aliases:
                return self._score_strategy_outputs_batch(
                    data, tasks, exact_is_shard_aliases=exact_is_shard_aliases,
                )
            return self._score_strategy_outputs_batch(data, tasks)
        finally:
            self._wfo_execution_scope = previous

    def _score_strategy_outputs_batch(
        self,
        data,
        tasks: Sequence[tuple[StrategyOutput, pd.DatetimeIndex, WalkForwardFold, Dict[str, Any], str]],
        *,
        exact_is_shard_aliases: Optional[Mapping[int, int]] = None,
    ) -> list[Dict[str, float]]:
        """Score ordered WFO fold/shard work without changing its formulas.

        Strategy execution remains above this method and is still lifecycle
        isolated.  This method only groups *already-produced* outputs for an
        optional endpoint scorer batch.  The proxy route and scorers without a
        batch hook retain their historic per-task call order.
        """

        entries = tuple(tasks)
        if not entries:
            return []
        score_started = time.perf_counter()
        reuse_runtime = getattr(self, "_wfo_execution_runtime", None)
        reuse_lookup = None
        if reuse_runtime is not None and reuse_runtime.enabled:
            reuse_lookup = reuse_runtime.lookup(
                entries,
                scope=getattr(self, "_wfo_execution_scope", None),
            )
            missing_positions = tuple(reuse_lookup.miss_positions)
        else:
            missing_positions = tuple(range(len(entries)))

        # Only evaluate_params_is supplies same-candidate, same-fold aliases.
        # Keep the separate terminal reuse runtime's accounting unchanged.
        aliases = dict(exact_is_shard_aliases or {}) if reuse_lookup is None else {}
        physical_positions = tuple(position for position in missing_positions if position not in aliases)
        endpoint_batch = (
            getattr(self.scorer, "score_batch", None)
            if self.config.scoring_backend == "endpoint" and self.scorer is not None
            else None
        )
        accepts_prepared_window = callable(endpoint_batch)
        with logical_batch(self, entries, physical_positions, aliases, reuse_lookup):
            payloads = self._prepare_score_payloads(data, entries, physical_positions, accepts_prepared_window)
            try:
                scored_misses = self._dispatch_score_payloads(payloads, endpoint_batch, accepts_prepared_window)
            except Exception:
                if reuse_runtime is not None and reuse_lookup is not None:
                    reuse_runtime.mark_batch_failure(reuse_lookup)
                raise
        if len(scored_misses) != len(physical_positions):
            raise RuntimeError("walk-forward scorer returned a metric row count different from its task batch")
        if aliases:
            physical_metrics = dict(zip(physical_positions, scored_misses, strict=True))
            scored_misses = [
                deepcopy(physical_metrics[aliases[position]]) if position in aliases else physical_metrics[position]
                for position in missing_positions
            ]

        metrics: list[Dict[str, float] | None]
        if reuse_lookup is None:
            metrics = list(scored_misses)
        else:
            metrics = list(reuse_lookup.cached_metrics)
            completed = {
                int(position): dict(metric)
                for position, metric in zip(missing_positions, scored_misses, strict=True)
            }
            reuse_runtime.commit(reuse_lookup, metrics_by_position=completed)
            for position, metric in completed.items():
                metrics[position] = metric
            profiler = getattr(self, "_perf01_profiler", None)
            if profiler is not None and profiler.enabled and reuse_lookup.lookup_count:
                profiler.add_activity("cache_lookup_events", int(reuse_lookup.lookup_count))
        if any(metric is None for metric in metrics):
            raise RuntimeError("walk-forward execution reuse left a score task unresolved")
        profile = getattr(self, "_performance_profile", None)
        score_elapsed = time.perf_counter() - score_started
        if profile and profile.get("enabled"):
            profile["score_seconds"] = float(profile.get("score_seconds", 0.0)) + score_elapsed
            profile["score_calls"] = int(profile.get("score_calls", 0)) + len(entries)
        if bool(getattr(self, "_perf01_profile_enabled", False)):
            self._perf01_profile_add(
                "advance_match_account_wake",
                elapsed_ns=int(score_elapsed * 1_000_000_000.0),
                activity={"metric_observation_passes": len(entries)},
            )
        return [dict(metric) for metric in metrics if metric is not None]

    def _prepare_score_payloads(self, data, entries, physical_positions, accepts_prepared_window):
        payloads = []
        for position in physical_positions:
            output, index, fold, params, context = entries[position]
            scoring_data = (data if self.config.optimization_schedule == "global"
                else self._prepared_data_through(data, index[-1], strategy_copy=False))
            payload = dict(data=scoring_data, output=output, index=index, fold=fold,
                params=params, context=context, trading_days=int(self.config.scoring_trading_days))
            prepared_window = self._prepared_window_for(index)
            if accepts_prepared_window and prepared_window is not None:
                payload["_quantbt_prepared_window"] = prepared_window
            payloads.append(payload)
        return payloads

    def _dispatch_score_payloads(self, payloads, endpoint_batch, accepts_prepared_window):
        from .optimization.work_lineage import physical_task
        if not payloads:
            return []
        if self.config.scoring_backend == "endpoint" and accepts_prepared_window:
            return list(endpoint_batch(payloads))
        if self.config.scoring_backend == "endpoint":
            assert self.scorer is not None
        scored = []
        for ordinal, payload in enumerate(payloads):
            with physical_task(ordinal):
                if self.config.scoring_backend == "endpoint":
                    scored.append(self.scorer(**payload))
                else:
                    scored.append(score_strategy_output(payload["data"], payload["output"],
                        payload["index"], trading_days=int(self.config.scoring_trading_days),
                        use_numba=bool(self.config.use_numba)))
        return scored

    def _validate_proxy_screening(
        self,
        *,
        data,
        folds: Sequence[WalkForwardFold],
        records: Sequence[WalkForwardTrialRecord],
        selected: WalkForwardTrialRecord,
    ) -> None:
        """Audit a proxy ranking against native IS accounting without selecting.

        The comparison deliberately sees only each fold's declared train range.
        It runs after the optimizer has selected its candidate and can only
        record or reject the *proxy contract*; it cannot substitute a native
        winner and thereby introduce an undeclared selection path.
        """

        if self.config.scoring_backend != "proxy" or self.config.proxy_validation_mode == "off":
            return
        if self.native_scorer is None:
            self._proxy_validation = {
                "mode": self.config.proxy_validation_mode,
                "status": "native_scorer_unavailable",
                "selection_mutated": False,
                "selection_scope": "is_only",
            }
            if self.config.proxy_validation_mode == "enforce":  # constructor normally catches this
                raise RuntimeError("proxy screening enforcement requires a native scorer")
            return

        deduplicated: Dict[str, WalkForwardTrialRecord] = {}
        for record in records:
            key = _strategy_candidate_id(record.params)
            prior = deduplicated.get(key)
            if prior is None or float(record.objective) > float(prior.objective):
                deduplicated[key] = record
        ordered = sorted(
            deduplicated.values(),
            key=lambda record: (-float(record.objective), _strategy_candidate_id(record.params)),
        )
        if len(ordered) < 2:
            self._proxy_validation = {
                "mode": self.config.proxy_validation_mode,
                "status": "insufficient_candidates",
                "candidate_count": int(len(ordered)),
                "selection_mutated": False,
                "selection_scope": "is_only",
            }
            if self.config.proxy_validation_mode == "enforce":
                raise RuntimeError("proxy screening enforcement requires at least two distinct candidates")
            return

        top_count = max(1, int(np.ceil(len(ordered) * float(self.config.proxy_validation_top_fraction))))
        # Native accounting is intentionally bounded to the candidates whose
        # proxy ranking is relevant to a screening decision, plus the chosen
        # candidate for a deterministic winner-regret calculation.
        sample = ordered[:top_count]
        selected_key = _strategy_candidate_id(selected.params)
        if selected_key not in {_strategy_candidate_id(record.params) for record in sample}:
            sample = [*sample, selected]
        rows: List[Dict[str, Any]] = []
        for record in sample:
            native_scores: List[float] = []
            for fold in folds:
                output = self._call_strategy_for_indices(
                    data=data,
                    params=dict(record.params),
                    train_index=fold.train_index,
                    test_index=fold.train_index,
                    fold=fold,
                    context="proxy native IS certification",
                )
                score_data = self._prepared_data_through(data, fold.train_end, strategy_copy=False)
                metrics = self.native_scorer(
                    data=score_data,
                    output=output,
                    index=fold.train_index,
                    fold=fold,
                    params=dict(record.params),
                    context="proxy native IS certification",
                    trading_days=int(self.config.scoring_trading_days),
                )
                native_scores.append(float(metrics["sharpe"]))
            rows.append(
                {
                    "candidate_id": _strategy_candidate_id(record.params),
                    "trial_id": int(record.trial_id),
                    "proxy_objective": float(record.objective),
                    "native_is_score": float(np.mean(native_scores)) if native_scores else 0.0,
                    "params": dict(record.params),
                }
            )

        audit = pd.DataFrame(rows)
        proxy_rank = audit["proxy_objective"].rank(method="average")
        native_rank = audit["native_is_score"].rank(method="average")
        spearman = float(proxy_rank.corr(native_rank, method="pearson"))
        if not np.isfinite(spearman):
            spearman = 1.0 if audit["proxy_objective"].nunique() == 1 and audit["native_is_score"].nunique() == 1 else 0.0
        sample_top_count = max(1, int(np.ceil(len(audit) * float(self.config.proxy_validation_top_fraction))))
        proxy_top = set(audit.nlargest(sample_top_count, "proxy_objective")["candidate_id"])
        native_top = set(audit.nlargest(sample_top_count, "native_is_score")["candidate_id"])
        overlap = float(len(proxy_top & native_top) / sample_top_count)
        proxy_winner = audit.sort_values(["proxy_objective", "candidate_id"], ascending=[False, True]).iloc[0]
        native_best = float(audit["native_is_score"].max())
        winner_regret = max(0.0, native_best - float(proxy_winner["native_is_score"]))
        false_positive_rate = float(1.0 - overlap)
        passed = bool(
            spearman >= float(self.config.proxy_min_spearman)
            and overlap >= float(self.config.proxy_min_top_k_overlap)
            and winner_regret <= float(self.config.proxy_max_winner_regret)
            and false_positive_rate <= float(self.config.proxy_max_false_positive_rate)
        )
        self._proxy_validation = {
            "mode": self.config.proxy_validation_mode,
            "status": "passed" if passed else "failed",
            "selection_mutated": False,
            "selection_scope": "is_only",
            "candidate_count": int(len(ordered)),
            "sampled_candidate_count": int(len(audit)),
            "top_k": int(sample_top_count),
            "spearman_rank": spearman,
            "top_k_overlap": overlap,
            "winner_regret": winner_regret,
            "false_positive_rate": false_positive_rate,
            "thresholds": {
                "min_spearman": float(self.config.proxy_min_spearman),
                "min_top_k_overlap": float(self.config.proxy_min_top_k_overlap),
                "max_winner_regret": float(self.config.proxy_max_winner_regret),
                "max_false_positive_rate": float(self.config.proxy_max_false_positive_rate),
            },
            "rows": audit,
        }
        if self.config.proxy_validation_mode == "enforce" and not passed:
            raise RuntimeError(
                "proxy screening contract failed native IS ranking gates; "
                "disable proxy use or adjust the declared proxy contract"
            )

    def _proxy_validation_metadata(self) -> Dict[str, Any]:
        """Return the bounded audit record without mutating candidate selection."""

        return dict(getattr(self, "_proxy_validation", {"status": "not_run"}))

    def _call_strategy(self, data, params: Dict[str, Any], fold: WalkForwardFold) -> StrategyOutput:
        return self._call_strategy_for_indices(
            data=data,
            params=params,
            train_index=fold.train_index,
            test_index=fold.test_index,
            fold=fold,
        )

    def _call_strategy_for_indices(
        self,
        data,
        params: Dict[str, Any],
        train_index: pd.DatetimeIndex,
        test_index: pd.DatetimeIndex,
        fold: WalkForwardFold,
        context: str = "out-of-sample generation",
    ) -> StrategyOutput:
        strategy_started = time.perf_counter()
        work_cursor = generation_cursor(self)
        work_labels = ()
        if current_capture() is not None:
            work_labels = (("candidate_id", _strategy_candidate_id(params)),
                           ("context", context),
                           ("cutoff_ns", int(pd.Timestamp(test_index[-1]).value)),
                           ("fold_id", int(fold.fold_id)),
                           ("schedule", self.config.optimization_schedule))
        prepared_adapter = getattr(self, "_prepared_wfo_strategy_adapter", None)
        if prepared_adapter is not None:
            try:
                output = prepared_adapter.generate(
                    params=params,
                    fold_id=int(fold.fold_id),
                    expected_index=test_index,
                    context=context,
                    _work_labels=work_labels,
                )
                validated = validate_walkforward_strategy_output(
                    output,
                    expected_index=test_index,
                    context=f"{context} prepared WFO fold_id={fold.fold_id}",
                    intent_contract=self.config.intent_contract,
                )
            except Exception as exc:
                raise RuntimeError(
                    "prepared walk-forward strategy failed during "
                    f"{context} for fold_id={fold.fold_id}, "
                    f"train=[{fold.train_start}, {fold.train_end}], "
                    f"test=[{test_index[0]}, {test_index[-1]}]: {exc}"
                ) from exc
            strategy_elapsed = time.perf_counter() - strategy_started
            self._profile_add("strategy_seconds", strategy_elapsed, count_key="strategy_calls")
            if bool(getattr(self, "_perf01_profile_enabled", False)):
                self._perf01_profile_add(
                    "projection_python_decision_command_write_ingest",
                    elapsed_ns=int(strategy_elapsed * 1_000_000_000.0),
                    activity={"python_strategy_entries": 1},
                )
            finish_generation(self, work_cursor)
            return validated
        strategy_data = (
            data
            if self.config.optimization_schedule == "global"
            else self._prepared_data_through(data, test_index[-1], strategy_copy=True)
        )
        candidate_id = _strategy_candidate_id(params)
        # Context signatures include the full source tape for cache
        # invalidation. They must not seed a causal fold because appending a
        # later bar would otherwise change an already-completed fold.
        run_id = hashlib.sha256(
            f"{_config_hash(self.config, strategy_rng=True)}:{strategy_fingerprint(self.strategy)}".encode("utf-8")
        ).hexdigest()
        prepared_context = getattr(self, "_prepared_context", None)
        cutoff = pd.Timestamp(test_index[-1])
        market_fingerprint = (
            (
                str(prepared_context.data_signature)
                if prepared_context is not None
                else _complete_data_hash(data)
            )
            if self.config.optimization_schedule == "global"
            else self._strategy_market_fingerprint(data, cutoff)
        )
        seed = derive_strategy_seed(
            base_seed=int(self.config.random_seed),
            run_id=str(run_id),
            candidate_id=candidate_id,
            fold_id=int(fold.fold_id),
            cutoff_ns=int(cutoff.value),
            purpose=context,
        )
        record: Optional[Dict[str, Any]] = None
        try:
            with isolated_strategy_instance(
                self.strategy,
                run_id=str(run_id),
                candidate_id=candidate_id,
                fold_id=int(fold.fold_id),
                seed=seed,
                market_fingerprint=market_fingerprint,
                cutoff=cutoff,
                policy=self.config.strategy_lifecycle_policy,
            ) as (strategy, lifecycle_record):
                record = lifecycle_record
                warmup = getattr(strategy, "warmup", None)
                if callable(warmup) and len(fold.warmup_index):
                    warmup_data = _slice_strategy_data_for_index(strategy_data, fold.warmup_index)
                    warmup(
                        data=warmup_data,
                        index=fold.warmup_index,
                        params=params,
                        fold=fold,
                    )
                    record["warmup_called"] = True
                    record["warmup_start"] = fold.warmup_index[0]
                    record["warmup_end"] = fold.warmup_index[-1]
                    record["warmup_bars"] = int(len(fold.warmup_index))
                else:
                    record["warmup_called"] = False
                    record["warmup_bars"] = 0
                if hasattr(strategy, "build_signal"):
                    generate = strategy.build_signal
                    with work_span("strategy_evaluation", "WalkForwardEngine.strategy.build_signal", labels=work_labels):
                        output = generate(
                            data=strategy_data,
                            params=params,
                            train_index=train_index,
                            test_index=test_index,
                            fold=fold,
                        )
                elif hasattr(strategy, "generate_signal"):
                    generate = strategy.generate_signal
                    with work_span("strategy_evaluation", "WalkForwardEngine.strategy.generate_signal", labels=work_labels):
                        output = generate(
                            data=strategy_data,
                            params=params,
                            train_index=train_index,
                            test_index=test_index,
                            fold=fold,
                        )
                elif callable(strategy):
                    with work_span("strategy_evaluation", "WalkForwardEngine.strategy.__call__", labels=work_labels):
                        output = strategy(
                            data=strategy_data,
                            params=params,
                            train_index=train_index,
                            test_index=test_index,
                            fold=fold,
                        )
                else:
                    raise TypeError("strategy must be callable or expose build_signal/generate_signal")
        except Exception as exc:
            raise RuntimeError(
                "walk-forward strategy failed during "
                f"{context} for fold_id={fold.fold_id}, "
                f"train=[{fold.train_start}, {fold.train_end}], "
                f"test=[{test_index[0]}, {test_index[-1]}]: {exc}"
            ) from exc
        finally:
            if record is not None:
                record["context"] = str(context)
                record["train_start"] = train_index[0]
                record["train_end"] = train_index[-1]
                record["test_start"] = test_index[0]
                record["test_end"] = test_index[-1]
                self._append_lifecycle_record(record)
        validated = validate_walkforward_strategy_output(
            output,
            expected_index=test_index,
            context=f"{context} fold_id={fold.fold_id}",
            intent_contract=self.config.intent_contract,
        )
        strategy_elapsed = time.perf_counter() - strategy_started
        self._profile_add("strategy_seconds", strategy_elapsed, count_key="strategy_calls")
        if bool(getattr(self, "_perf01_profile_enabled", False)):
            self._perf01_profile_add(
                "projection_python_decision_command_write_ingest",
                elapsed_ns=int(strategy_elapsed * 1_000_000_000.0),
                activity={"python_strategy_entries": 1},
            )
        finish_generation(self, work_cursor)
        return validated

    def _prepared_data_through(self, data, end: pd.Timestamp, *, strategy_copy: bool):
        prepared = getattr(self, "_prepared_context", None)
        if prepared is not None and data is prepared.data:
            return prepared.data_through(end, strategy_copy=strategy_copy)
        return _slice_strategy_data_through(data, end)

    def _prepared_window_for(self, index: pd.DatetimeIndex) -> PreparedWfoWindowV1 | None:
        """Return a run-local positional score view without widening reuse.

        Only the exact canonical index object registered during WFO setup is
        eligible.  An independently-created but equal index deliberately uses
        the established scorer path.
        """

        prepared = getattr(self, "_prepared_context", None)
        if prepared is None:
            return None
        return prepared.window_for(index)

    def _prepared_subperiods(self, index: pd.DatetimeIndex) -> Tuple[pd.DatetimeIndex, ...]:
        """Return immutable precomputed temporal shards or the exact fallback."""

        prepared = getattr(self, "_prepared_context", None)
        if prepared is not None:
            shards = prepared.subperiods_for(index, int(self.config.is_subperiods))
            if shards is not None:
                return shards
        return tuple(_split_index_into_subperiods(index, int(self.config.is_subperiods)))

    def _prepared_inner_folds(self, outer_fold: WalkForwardFold) -> Tuple[WalkForwardFold, ...]:
        """Reuse the nested Mode 1 plan prepared before any Optuna trial."""

        prepared = getattr(self, "_prepared_context", None)
        if prepared is not None:
            inner = prepared.inner_folds_for(outer_fold)
            if inner is not None:
                return inner
        return tuple(_build_inner_folds(outer_fold, self.config))

    def _required_trades(self, index: pd.DatetimeIndex) -> float:
        """Use a prepared calendar value only when it belongs to this run."""

        prepared = getattr(self, "_prepared_context", None)
        if prepared is not None:
            value = prepared.required_trades_for(index, self.config.min_trades_per_year)
            if value is not None:
                return float(value)
        return _required_trades_for_index(index, self.config.min_trades_per_year)

    def _strategy_market_fingerprint(self, data, cutoff: pd.Timestamp) -> str:
        """Hash only the causal market view available to one strategy call."""

        cache = getattr(self, "_strategy_market_fingerprints", None)
        if cache is None:
            cache = {}
            self._strategy_market_fingerprints = cache
        key = int(pd.Timestamp(cutoff).value)
        if key not in cache:
            causal_view = self._prepared_data_through(data, cutoff, strategy_copy=False)
            cache[key] = _complete_data_hash(causal_view)
        return str(cache[key])

    def _profile_add(self, key: str, elapsed: float, *, count_key: str) -> None:
        profile = getattr(self, "_performance_profile", None)
        if not profile or not profile.get("enabled"):
            return
        profile[key] = float(profile.get(key, 0.0)) + float(elapsed)
        profile[count_key] = int(profile.get(count_key, 0)) + 1

    def _perf01_profile_add(
        self,
        stage: str,
        *,
        elapsed_ns: int,
        activity: Mapping[str, int] | None = None,
    ) -> None:
        """Record one non-overlapping public-WFO phase without affecting execution."""

        profiler = getattr(self, "_perf01_profiler", None)
        if profiler is None or not profiler.enabled:
            return
        profiler.record_elapsed(stage, elapsed_ns)
        for name, amount in dict(activity or {}).items():
            profiler.add_activity(name, amount)

    def _append_lifecycle_record(self, record: Dict[str, Any]) -> None:
        """Keep lifecycle provenance bounded during large Optuna WFO runs."""

        limit = int(self.config.metadata.get("lifecycle_ledger_max_rows", 2_000))
        if limit < 0:
            raise ValueError("metadata['lifecycle_ledger_max_rows'] must be >= 0")
        records = getattr(self, "_lifecycle_records", None)
        if records is None:
            records = []
            self._lifecycle_records = records
        if not hasattr(self, "_lifecycle_records_dropped"):
            self._lifecycle_records_dropped = 0
        if len(records) < limit:
            records.append(record)
        else:
            self._lifecycle_records_dropped += 1


def _strategy_candidate_id(params: Mapping[str, Any]) -> str:
    """Return a stable candidate identity independent of Optuna worker order."""

    payload = json.dumps(dict(params), sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:24]


def _index_bounds_payload(index: Optional[pd.DatetimeIndex]) -> Optional[tuple[int, int, int]]:
    """Return a compact immutable range witness for a fold-local index."""

    if index is None or len(index) == 0:
        return None
    return (int(index[0].value), int(index[-1].value), int(len(index)))


def _build_fold_v2(
    idx: pd.DatetimeIndex,
    *,
    fold_id: int,
    raw_train_start: int,
    test_start: int,
    test_stop: int,
    config: WalkForwardConfig,
) -> Optional[WalkForwardFold]:
    """Materialize one fold from canonical integer spans and temporal guards."""

    n_bars = len(idx)
    start = max(0, int(raw_train_start))
    test_start = int(test_start)
    test_stop = min(n_bars, int(test_stop))
    if start >= test_start or test_start >= test_stop:
        return None
    label_start = test_start - int(config.label_horizon_bars)
    train_stop = label_start - int(config.purge_bars)
    if train_stop <= start:
        return None
    train_index = idx[start:train_stop]
    test_index = idx[test_start:test_stop]
    purge_index = idx[train_stop:label_start]
    label_horizon_index = idx[label_start:test_start]
    embargo_stop = min(n_bars, test_stop + int(config.embargo_bars))
    embargo_index = idx[test_stop:embargo_stop]

    policy = FoldWarmupPolicyV1(config.warmup_policy)
    width = int(config.warmup_bars or 0)
    if policy is FoldWarmupPolicyV1.NONE or width == 0:
        warmup_index = pd.DatetimeIndex([], tz="UTC")
    elif policy is FoldWarmupPolicyV1.PRE_TRAIN_ONLY:
        warmup_index = idx[max(0, start - width):start]
    elif policy in {FoldWarmupPolicyV1.PRE_TEST_FROM_TRAIN_TAIL, FoldWarmupPolicyV1.EXPLICIT_BARS}:
        warmup_index = train_index[max(0, len(train_index) - width):]
    else:  # pragma: no cover - enum validation happens in WalkForwardConfig
        raise RuntimeError(f"unsupported warmup policy {policy.value!r}")

    return WalkForwardFold(
        fold_id=int(fold_id),
        train_start=train_index[0],
        train_end=train_index[-1],
        test_start=test_index[0],
        test_end=test_index[-1],
        train_index=train_index,
        test_index=test_index,
        warmup_index=warmup_index,
        label_horizon_index=label_horizon_index,
        purge_index=purge_index,
        embargo_index=embargo_index,
        cutoff_timestamp=test_index[-1],
        account_policy=config.fold_account_policy,
    )


def _fold_account_execution_plan(
    *,
    folds: Sequence[WalkForwardFold],
    full_index: pd.DatetimeIndex,
    policy: str,
) -> Dict[str, Any]:
    """Describe final account treatment without inventing hidden executions."""

    account_policy = FoldAccountPolicyV1(str(policy).lower().strip())
    boundary_events: List[Dict[str, Any]] = []
    for prior, current in zip(folds[:-1], folds[1:]):
        gap = full_index[(full_index > prior.test_end) & (full_index < current.test_start)]
        event: Dict[str, Any] = {
            "previous_fold_id": int(prior.fold_id),
            "fold_id": int(current.fold_id),
            "boundary_timestamp": prior.test_end,
            "next_test_start": current.test_start,
            "gap_bars": int(len(gap)),
            "policy": account_policy.value,
        }
        if account_policy is FoldAccountPolicyV1.CARRY_POSITION:
            event["event"] = "carry_position"
        elif account_policy is FoldAccountPolicyV1.REPLAY_PRIOR_STATE:
            event["event"] = "replay_prior_state"
        elif account_policy is FoldAccountPolicyV1.CLOSE_AT_BOUNDARY:
            event["event"] = "target_flatten_in_declared_gap"
            event["requires_gap"] = True
        else:
            event["event"] = "fresh_segment_account"
        boundary_events.append(event)

    if account_policy is FoldAccountPolicyV1.CARRY_POSITION:
        mode = "single_stitched_run"
    elif account_policy is FoldAccountPolicyV1.REPLAY_PRIOR_STATE:
        mode = "explicit_replay_required"
    elif account_policy is FoldAccountPolicyV1.CLOSE_AT_BOUNDARY:
        mode = "single_stitched_run_with_declared_flatten_gaps"
    else:
        mode = "segmented_reset_flat_required"
    return {
        "schema": "wfo-account-boundary-v1",
        "policy": account_policy.value,
        "execution_mode": mode,
        "boundary_events": boundary_events,
        "all_boundaries_have_gap": all(int(item["gap_bars"]) > 0 for item in boundary_events),
        "final_accounting_supported": account_policy in {
            FoldAccountPolicyV1.CARRY_POSITION,
            FoldAccountPolicyV1.CLOSE_AT_BOUNDARY,
        },
    }


def validate_walkforward_strategy_output(
    output: StrategyOutput,
    expected_index: pd.DatetimeIndex,
    context: str = "walk-forward strategy output",
    intent_contract: Optional[WfoIntentContractV1] = None,
) -> StrategyOutput:
    """
    Validate strategy output before slicing/stitching.

    Walk-forward output must be timestamp-indexed. Accepting RangeIndex or
    array-like output would silently reindex to all zeros, which is dangerous in
    production research.
    """
    from .wfo_execution import WfoExecutionWindow
    if isinstance(output, WfoExecutionWindow):
        output.slice(expected_index)
        return output
    contract = WfoIntentContractV1.from_value(intent_contract)
    if contract.kind is WfoIntentKindV1.DESIRED_ORDER:
        raise NotImplementedError(
            "WFO desired_order intent requires the explicit order-tape adapter; "
            "a generic Series/DataFrame strategy output cannot be treated as orders"
        )
    idx = validate_datetime(expected_index)
    if len(idx) == 0:
        raise ValueError(f"{context}: expected_index is empty")

    if isinstance(output, pd.Series):
        _validate_timestamped_index(output.index, context=context)
        _validate_index_coverage(output.index, idx, context=context)
        return output

    if isinstance(output, pd.DataFrame):
        if len(output.columns) == 0:
            raise ValueError(f"{context}: DataFrame output must have at least one column")
        _validate_timestamped_index(output.index, context=context)
        _validate_index_coverage(output.index, idx, context=context)
        return output

    if isinstance(output, dict):
        if not output:
            raise ValueError(f"{context}: dict output must contain at least one symbol")
        for symbol, series in output.items():
            if not isinstance(symbol, str) or not symbol:
                raise ValueError(f"{context}: dict output keys must be non-empty symbol strings")
            if not isinstance(series, pd.Series):
                raise TypeError(f"{context}: dict output for {symbol!r} must be a pandas Series")
            _validate_timestamped_index(series.index, context=f"{context} symbol={symbol}")
            _validate_index_coverage(series.index, idx, context=f"{context} symbol={symbol}")
        return output

    raise TypeError(
        f"{context}: strategy output must be pd.Series, pd.DataFrame, or dict[str, pd.Series]; "
        f"got {type(output).__name__}"
    )


def validate_param_ranges(param_ranges: Dict[str, Any], context: str = "walk-forward optimization") -> Dict[str, Any]:
    """Validate Optuna/default parameter ranges and return the original mapping."""
    if not isinstance(param_ranges, dict):
        raise TypeError(f"{context}: param_ranges must be a dict, got {type(param_ranges).__name__}")
    if not param_ranges:
        raise ValueError(f"{context}: param_ranges must not be empty")
    for name, spec in param_ranges.items():
        if not isinstance(name, str) or not name:
            raise ValueError(f"{context}: parameter names must be non-empty strings")
        if isinstance(spec, Mapping):
            from .optimization.parameter_space import NormalizedSearchSpace
            NormalizedSearchSpace(param_ranges)
            break
        if isinstance(spec, tuple) and len(spec) in (2, 3) and all(_is_number(x) for x in spec):
            low = float(spec[0])
            high = float(spec[1])
            if high < low:
                raise ValueError(f"{context}: param_ranges[{name!r}] high must be >= low")
            if len(spec) == 3 and float(spec[2]) <= 0.0:
                raise ValueError(f"{context}: param_ranges[{name!r}] step must be > 0")
        elif isinstance(spec, (list, tuple)):
            if not spec:
                raise ValueError(f"{context}: param_ranges[{name!r}] categorical choices must not be empty")
        elif spec is None:
            raise ValueError(f"{context}: param_ranges[{name!r}] fixed value must not be None")
    return param_ranges


def trade_frequency_penalty(
    actual_trades: float,
    required_trades: float,
    penalty_factor: Optional[float],
) -> float:
    """
    Smooth normalized linear penalty for under-trading.

    Returns zero when disabled, when required trades are non-positive, or when
    actual trades meet/exceed the required count.
    """
    if penalty_factor is None or penalty_factor <= 0.0 or required_trades <= 0.0:
        return 0.0
    actual = max(0.0, float(actual_trades))
    required = max(0.0, float(required_trades))
    return float(penalty_factor) * max(0.0, 1.0 - actual / required)


def _required_trades_for_index(index: pd.DatetimeIndex, min_trades_per_year: Optional[float]) -> float:
    if min_trades_per_year is None or min_trades_per_year <= 0.0 or len(index) == 0:
        return 0.0
    idx = validate_datetime(index)
    if len(idx) <= 1:
        duration_days = 1.0 / 365.0
    else:
        duration_days = max((idx[-1] - idx[0]).total_seconds() / 86_400.0, 1.0 / 365.0)
    return float(min_trades_per_year) * (duration_days / 365.0)


def _validate_timestamped_index(index, context: str) -> None:
    if not isinstance(index, pd.DatetimeIndex):
        raise TypeError(f"{context}: output must use a pandas DatetimeIndex, got {type(index).__name__}")
    if len(index) == 0:
        raise ValueError(f"{context}: output index is empty")


def _validate_index_coverage(index: pd.DatetimeIndex, expected_index: pd.DatetimeIndex, context: str) -> None:
    output_index = validate_datetime(index)
    missing = expected_index.difference(output_index)
    if len(missing) > 0:
        sample = ", ".join(str(ts) for ts in missing[:3])
        raise ValueError(
            f"{context}: output index must cover every expected fold timestamp; "
            f"missing {len(missing)} of {len(expected_index)} timestamps, first missing: {sample}"
        )


def score_strategy_output(
    data,
    output: StrategyOutput,
    index: pd.DatetimeIndex,
    trading_days: int = 365,
    use_numba: bool = True,
) -> Dict[str, float]:
    """
    Score strategy output with a transparent return proxy.

    This is an optimization-time metric, not the final accounting simulation.
    Final PnL/fees/slippage/margin still come from the endpoint backtest after
    OOS stitching.
    """
    idx = validate_datetime(index)
    if len(idx) < 2:
        return {"sharpe": 0.0, "turnover": 0.0, "mean_return": 0.0, "volatility": 0.0}
    strat_returns = strategy_return_series(data, output, idx)
    position_matrix = strategy_position_frame(output, idx)
    returns_arr = strat_returns.to_numpy(dtype=np.float64)
    pos_arr = position_matrix.to_numpy(dtype=np.float64)
    if bool(use_numba) and _NUMBA_AVAILABLE:
        mean, sd, sharpe, turnover, trade_count = _score_returns_positions_numba(returns_arr, pos_arr, float(trading_days))
    else:
        mean, sd, sharpe, turnover, trade_count = _score_returns_positions_python(returns_arr, pos_arr, float(trading_days))
    return {
        "sharpe": float(sharpe),
        "turnover": float(turnover),
        "trade_count": float(trade_count),
        "mean_return": float(mean),
        "volatility": float(sd),
    }


def strategy_position_frame(output: StrategyOutput, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Return strategy output as a float position DataFrame on `index`."""
    idx = validate_datetime(index)
    if isinstance(output, pd.DataFrame):
        return _normalize_frame_output(output).reindex(idx).fillna(0.0)
    if isinstance(output, dict):
        return pd.DataFrame(
            {symbol: _normalize_series_output(series).reindex(idx).fillna(0.0) for symbol, series in output.items()},
            index=idx,
        )
    return pd.DataFrame({"DEFAULT": _normalize_series_output(output).reindex(idx).fillna(0.0)}, index=idx)


def strategy_return_series(data, output: StrategyOutput, index: pd.DatetimeIndex) -> pd.Series:
    """Return the transparent position return proxy used by WFO scoring."""
    idx = validate_datetime(index)
    if len(idx) == 0:
        return pd.Series(dtype=float, index=idx)
    close_map = _close_map_from_data(data)
    if isinstance(output, pd.DataFrame):
        symbols = list(output.columns)
        pos = _normalize_frame_output(output, symbols).reindex(idx).fillna(0.0)
        returns = pd.DataFrame({s: close_map[s].reindex(idx).pct_change().fillna(0.0) for s in symbols})
        strat_returns = (pos * returns).mean(axis=1)
    elif isinstance(output, dict):
        symbols = list(output.keys())
        pos = pd.DataFrame({s: _normalize_series_output(output[s]).reindex(idx).fillna(0.0) for s in symbols})
        returns = pd.DataFrame({s: close_map[s].reindex(idx).pct_change().fillna(0.0) for s in symbols})
        strat_returns = (pos * returns).mean(axis=1)
    else:
        series = _normalize_series_output(output).reindex(idx).fillna(0.0)
        close = next(iter(close_map.values())).reindex(idx)
        strat_returns = series * close.pct_change().fillna(0.0)
    return strat_returns.fillna(0.0).astype(float)


def stationary_bootstrap_sharpes(
    returns: np.ndarray,
    n_samples: int,
    block_length: int,
    seed: int,
    trading_days: int = 365,
    use_numba: bool = True,
) -> np.ndarray:
    """
    Generate Sharpe values from stationary block bootstrap samples.

    The index and scoring loops are numba-accelerated when requested. Index
    generation uses the same NumPy Generator and draw order as the reference.
    """
    clean = np.asarray(returns, dtype=np.float64)
    clean = clean[np.isfinite(clean)]
    if clean.size < 2:
        return np.zeros(int(n_samples), dtype=np.float64)
    indices = _stationary_bootstrap_indices(
        n_obs=int(clean.size),
        n_samples=int(n_samples),
        block_length=int(block_length),
        seed=int(seed),
        use_numba=bool(use_numba) and _NUMBA_AVAILABLE,
    )
    if bool(use_numba) and _NUMBA_AVAILABLE:
        return _bootstrap_sharpes_numba(clean, indices, float(trading_days))
    return _bootstrap_sharpes_python(clean, indices, float(trading_days))


def synthetic_walkforward_sharpes(
    returns: np.ndarray,
    n_samples: int,
    block_length: int,
    seed: int,
    trading_days: int = 365,
    use_numba: bool = True,
    simulation: str = "stationary",
    regime_count: int = 3,
    regime_lookback: int = 20,
    regime_weights: Optional[Dict[Union[int, str], float]] = None,
    stress_vol_multiplier: float = 1.0,
    garch_p: int = 1,
    garch_q: int = 1,
    garch_dist: str = "t",
    garch_vol_multiplier: float = 1.0,
) -> np.ndarray:
    """
    Generate train-only synthetic Sharpe samples for Mode 2 WFO scoring.

    `stationary` preserves the legacy SBB behavior. `regime` bootstraps blocks
    from volatility regimes estimated on the IS return proxy. `stress` keeps the
    SBB dependence model but scales demeaned returns before sampling. `garch`
    fits a GARCH(p, q) model on IS returns and simulates volatility-clustered
    paths with a deterministic seed.
    """
    sim = str(simulation).lower().strip()
    clean = np.asarray(returns, dtype=np.float64)
    clean = clean[np.isfinite(clean)]
    if clean.size < 2:
        return np.zeros(int(n_samples), dtype=np.float64)
    if sim == "stationary":
        return stationary_bootstrap_sharpes(clean, n_samples, block_length, seed, trading_days, use_numba)
    if sim == "stress":
        stressed = _stress_returns(clean, float(stress_vol_multiplier))
        return stationary_bootstrap_sharpes(stressed, n_samples, block_length, seed, trading_days, use_numba)
    if sim == "regime":
        labels = volatility_regime_labels(clean, regime_count=int(regime_count), lookback=int(regime_lookback))
        weights = _normalize_regime_weights(regime_weights, int(regime_count)) if regime_weights is not None else None
        indices = _regime_bootstrap_indices(
            labels=labels,
            n_samples=int(n_samples),
            block_length=int(block_length),
            seed=int(seed),
            regime_weights=weights,
            regime_count=int(regime_count),
        )
        if bool(use_numba) and _NUMBA_AVAILABLE:
            return _bootstrap_sharpes_numba(clean, indices, float(trading_days))
        return _bootstrap_sharpes_python(clean, indices, float(trading_days))
    if sim == "garch":
        paths = _garch_simulated_paths(
            clean,
            n_samples=int(n_samples),
            seed=int(seed),
            p=int(garch_p),
            q=int(garch_q),
            dist=str(garch_dist),
            vol_multiplier=float(garch_vol_multiplier),
        )
        if bool(use_numba) and _NUMBA_AVAILABLE:
            return _path_sharpes_numba(paths, float(trading_days))
        return _path_sharpes_python(paths, float(trading_days))
    raise ValueError("simulation must be stationary, regime, stress, or garch")


def volatility_regime_labels(returns: np.ndarray, regime_count: int = 3, lookback: int = 20) -> np.ndarray:
    """
    Assign trailing-volatility regime labels from 0 (low vol) to N-1 (high vol).

    The function uses only the in-sample return proxy passed by the caller. It
    does not inspect future OOS bars, so it is safe inside the WFO objective.
    """
    clean = np.asarray(returns, dtype=np.float64)
    clean = clean[np.isfinite(clean)]
    if clean.size == 0:
        return np.zeros(0, dtype=np.int64)
    n_regimes = max(2, int(regime_count))
    window = max(1, int(lookback))
    trailing_vol = np.empty(clean.size, dtype=np.float64)
    abs_ret = np.abs(clean)
    cumsum = np.concatenate(([0.0], np.cumsum(abs_ret)))
    for i in range(clean.size):
        start = max(0, i + 1 - window)
        trailing_vol[i] = (cumsum[i + 1] - cumsum[start]) / float(i + 1 - start)
    quantiles = np.linspace(0.0, 1.0, n_regimes + 1)[1:-1]
    cuts = np.quantile(trailing_vol, quantiles) if quantiles.size else np.array([], dtype=np.float64)
    labels = np.searchsorted(cuts, trailing_vol, side="right").astype(np.int64)
    return np.minimum(labels, n_regimes - 1)


def benchmark_walkforward_kernels(
    n_obs: int = 2_000,
    n_samples: int = 128,
    seed: int = 42,
    use_numba: bool = True,
) -> WalkForwardBenchmarkSnapshot:
    """
    Run a deterministic lightweight benchmark for WFO numeric kernels.

    The snapshot is intended for smoke/performance-regression tracking. Unit
    tests should assert finite timings and numerical equivalence, not hard wall
    clock thresholds.
    """
    if n_obs < 2:
        raise ValueError("n_obs must be >= 2")
    if n_samples < 1:
        raise ValueError("n_samples must be >= 1")
    rng = np.random.default_rng(int(seed))
    returns = rng.normal(loc=0.0002, scale=0.01, size=int(n_obs)).astype(np.float64)
    positions = rng.choice(np.array([-1.0, 0.0, 1.0], dtype=np.float64), size=(int(n_obs), 3))
    indices = _stationary_bootstrap_indices(
        n_obs=int(n_obs),
        n_samples=int(n_samples),
        block_length=max(2, int(np.sqrt(n_obs))),
        seed=int(seed),
    )

    start = time.perf_counter()
    py_score = _score_returns_positions_python(returns, positions, 365.0)
    python_score_seconds = time.perf_counter() - start

    start = time.perf_counter()
    accelerated_score = (
        _score_returns_positions_numba(returns, positions, 365.0)
        if bool(use_numba) and _NUMBA_AVAILABLE
        else _score_returns_positions_python(returns, positions, 365.0)
    )
    accelerated_score_seconds = time.perf_counter() - start

    start = time.perf_counter()
    py_boot = _bootstrap_sharpes_python(returns, indices, 365.0)
    python_bootstrap_seconds = time.perf_counter() - start

    start = time.perf_counter()
    accelerated_boot = (
        _bootstrap_sharpes_numba(returns, indices, 365.0)
        if bool(use_numba) and _NUMBA_AVAILABLE
        else _bootstrap_sharpes_python(returns, indices, 365.0)
    )
    accelerated_bootstrap_seconds = time.perf_counter() - start

    return WalkForwardBenchmarkSnapshot(
        n_obs=int(n_obs),
        n_samples=int(n_samples),
        seed=int(seed),
        numba_available=bool(_NUMBA_AVAILABLE),
        numba_requested=bool(use_numba),
        python_score_seconds=float(python_score_seconds),
        accelerated_score_seconds=float(accelerated_score_seconds),
        python_bootstrap_seconds=float(python_bootstrap_seconds),
        accelerated_bootstrap_seconds=float(accelerated_bootstrap_seconds),
        max_score_abs_diff=float(np.max(np.abs(np.asarray(py_score) - np.asarray(accelerated_score)))),
        max_bootstrap_abs_diff=float(np.max(np.abs(py_boot - accelerated_boot))),
    )


def _stationary_bootstrap_indices(
    n_obs: int, n_samples: int, block_length: int, seed: int, *, use_numba: bool = False
) -> np.ndarray:
    from .optimization.bootstrap import stationary_indices

    return stationary_indices(n_obs, n_samples, block_length, seed, use_numba=use_numba)


def _regime_bootstrap_indices(
    labels: np.ndarray,
    n_samples: int,
    block_length: int,
    seed: int,
    regime_weights: Optional[Dict[Union[int, str], float]] = None,
    regime_count: Optional[int] = None,
) -> np.ndarray:
    labels = np.asarray(labels, dtype=np.int64)
    if labels.size <= 0:
        raise ValueError("labels must not be empty")
    n_obs = int(labels.size)
    n_regimes = max(int(np.max(labels)) + 1, 2 if regime_count is None else int(regime_count))
    rng = np.random.default_rng(int(seed))
    p = 1.0 / max(1.0, float(block_length))
    if regime_weights is None:
        counts = np.bincount(labels, minlength=n_regimes).astype(np.float64)
        probs = counts / counts.sum()
    else:
        probs = np.zeros(n_regimes, dtype=np.float64)
        for key, value in regime_weights.items():
            idx = _regime_key_to_index(key, n_regimes)
            probs[idx] = float(value)
        total = float(probs.sum())
        if total <= 0.0:
            raise ValueError("regime_weights must sum to a positive value")
        probs = probs / total

    starts_by_regime = [np.flatnonzero(labels == regime) for regime in range(n_regimes)]
    all_starts = np.arange(n_obs, dtype=np.int64)
    indices = np.empty((int(n_samples), n_obs), dtype=np.int64)
    for sample in range(int(n_samples)):
        current_regime = int(rng.choice(n_regimes, p=probs))
        choices = starts_by_regime[current_regime]
        if choices.size == 0:
            choices = all_starts
        current = int(rng.choice(choices))
        indices[sample, 0] = current
        for i in range(1, n_obs):
            next_current = (current + 1) % n_obs
            if rng.random() < p or labels[next_current] != current_regime:
                current_regime = int(rng.choice(n_regimes, p=probs))
                choices = starts_by_regime[current_regime]
                if choices.size == 0:
                    choices = all_starts
                current = int(rng.choice(choices))
            else:
                current = next_current
            indices[sample, i] = current
    return indices


def _stress_returns(returns: np.ndarray, vol_multiplier: float) -> np.ndarray:
    clean = np.asarray(returns, dtype=np.float64)
    mean = float(np.mean(clean)) if clean.size else 0.0
    return mean + (clean - mean) * float(vol_multiplier)


def _normalize_regime_weights(
    weights: Optional[Dict[Union[int, str], float]],
    regime_count: int,
) -> Optional[Dict[int, float]]:
    if weights is None:
        return None
    n_regimes = max(2, int(regime_count))
    out: Dict[int, float] = {}
    for key, value in weights.items():
        idx = _regime_key_to_index(key, n_regimes)
        val = float(value)
        if val < 0.0:
            raise ValueError("regime_weights values must be >= 0")
        out[idx] = out.get(idx, 0.0) + val
    total = sum(out.values())
    if total <= 0.0:
        raise ValueError("regime_weights must sum to a positive value")
    return {key: value / total for key, value in out.items()}


def _regime_key_to_index(key: Union[int, str], regime_count: int) -> int:
    n_regimes = max(2, int(regime_count))
    if isinstance(key, (int, np.integer)):
        idx = int(key)
    else:
        raw = str(key).lower().strip()
        aliases = {
            "low": 0,
            "low_vol": 0,
            "calm": 0,
            "mid": n_regimes // 2,
            "medium": n_regimes // 2,
            "normal": n_regimes // 2,
            "high": n_regimes - 1,
            "high_vol": n_regimes - 1,
            "crash": n_regimes - 1,
            "stress": n_regimes - 1,
        }
        idx = aliases[raw] if raw in aliases else int(raw)
    if idx < 0 or idx >= n_regimes:
        raise ValueError(f"regime key {key!r} is outside [0, {n_regimes - 1}]")
    return idx


def _garch_simulated_paths(
    returns: np.ndarray,
    n_samples: int,
    seed: int,
    p: int,
    q: int,
    dist: str,
    vol_multiplier: float,
) -> np.ndarray:
    clean = np.asarray(returns, dtype=np.float64)
    clean = clean[np.isfinite(clean)]
    min_obs = max(30, (int(p) + int(q)) * 12)
    if clean.size < min_obs:
        raise ValueError(f"garch simulation requires at least {min_obs} finite IS returns")
    try:
        from arch import arch_model
    except Exception as exc:  # pragma: no cover - optional dependency guard
        raise ImportError("sbb_simulation='garch' requires the optional arch package") from exc

    scaled = clean * 100.0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = arch_model(
            scaled,
            mean="Constant",
            vol="GARCH",
            p=int(p),
            q=int(q),
            dist=str(dist),
            rescale=False,
        )
        result = model.fit(disp="off", show_warning=False)

    params = result.params
    mu = float(params.get("mu", 0.0))
    omega = max(float(params.get("omega", np.var(scaled) * 0.01)), 1e-12)
    alphas = np.array([max(float(params.get(f"alpha[{i}]", 0.0)), 0.0) for i in range(1, int(p) + 1)])
    betas = np.array([max(float(params.get(f"beta[{i}]", 0.0)), 0.0) for i in range(1, int(q) + 1)])
    total_persistence = float(alphas.sum() + betas.sum())
    unconditional_var = float(np.var(scaled, ddof=1))
    if total_persistence < 0.999:
        unconditional_var = max(omega / max(1e-12, 1.0 - total_persistence), 1e-12)
    rng = np.random.default_rng(int(seed))
    paths_pct = np.empty((int(n_samples), clean.size), dtype=np.float64)
    max_lag = max(int(p), int(q), 1)
    nu = max(float(params.get("nu", 8.0)), 2.1)
    for sample_id in range(int(n_samples)):
        eps = np.zeros(clean.size + max_lag, dtype=np.float64)
        sigma2 = np.full(clean.size + max_lag, unconditional_var, dtype=np.float64)
        for t in range(max_lag, clean.size + max_lag):
            var_t = omega
            for i, alpha in enumerate(alphas, start=1):
                var_t += float(alpha) * eps[t - i] * eps[t - i]
            for j, beta in enumerate(betas, start=1):
                var_t += float(beta) * sigma2[t - j]
            sigma2[t] = max(var_t, 1e-12)
            if str(dist).lower() in {"t", "studentst"}:
                shock = float(rng.standard_t(nu)) * float(np.sqrt((nu - 2.0) / nu))
            else:
                shock = float(rng.normal())
            eps[t] = float(np.sqrt(sigma2[t])) * shock
            paths_pct[sample_id, t - max_lag] = mu + eps[t]
    paths = paths_pct / 100.0
    return _stress_paths(paths, float(vol_multiplier))


def _stress_paths(paths: np.ndarray, vol_multiplier: float) -> np.ndarray:
    arr = np.asarray(paths, dtype=np.float64)
    means = np.mean(arr, axis=1, keepdims=True)
    return means + (arr - means) * float(vol_multiplier)


def _score_returns_positions_python(
    returns: np.ndarray,
    positions: np.ndarray,
    trading_days: float,
) -> Tuple[float, float, float, float, float]:
    returns = np.asarray(returns, dtype=np.float64)
    positions = np.asarray(positions, dtype=np.float64)
    if returns.size == 0:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    mean = float(np.mean(returns))
    sd = float(np.std(returns, ddof=1)) if returns.size > 1 else 0.0
    sharpe = (mean / sd) * float(np.sqrt(trading_days)) if sd > 0.0 else 0.0
    turnover = 0.0
    trade_count = 0.0
    if positions.ndim == 1:
        positions = positions.reshape((-1, 1))
    if positions.shape[0] > 0:
        trade_count += float(np.count_nonzero(np.abs(positions[0, :]) > 0.0))
    if positions.shape[0] > 1:
        diffs = np.diff(positions, axis=0)
        turnover = float(np.abs(diffs).sum())
        trade_count = float(np.count_nonzero(np.abs(diffs) > 0.0))
        trade_count += float(np.count_nonzero(np.abs(positions[0, :]) > 0.0))
    return mean, sd, sharpe, turnover, trade_count


def _bootstrap_sharpes_python(returns: np.ndarray, indices: np.ndarray, trading_days: float) -> np.ndarray:
    out = np.empty(indices.shape[0], dtype=np.float64)
    for i in range(indices.shape[0]):
        sample = returns[indices[i]]
        mean = float(np.mean(sample))
        sd = float(np.std(sample, ddof=1)) if sample.size > 1 else 0.0
        out[i] = (mean / sd) * float(np.sqrt(trading_days)) if sd > 0.0 else 0.0
    return out


def _path_sharpes_python(paths: np.ndarray, trading_days: float) -> np.ndarray:
    arr = np.asarray(paths, dtype=np.float64)
    out = np.empty(arr.shape[0], dtype=np.float64)
    for i in range(arr.shape[0]):
        sample = arr[i]
        mean = float(np.mean(sample))
        sd = float(np.std(sample, ddof=1)) if sample.size > 1 else 0.0
        out[i] = (mean / sd) * float(np.sqrt(trading_days)) if sd > 0.0 else 0.0
    return out


if _NUMBA_AVAILABLE:

    @njit(cache=True)
    def _score_returns_positions_numba(returns, positions, trading_days):  # pragma: no cover - compared via tests
        n = returns.shape[0]
        if n == 0:
            return 0.0, 0.0, 0.0, 0.0, 0.0
        total = 0.0
        for i in range(n):
            total += returns[i]
        mean = total / n
        sd = 0.0
        if n > 1:
            var = 0.0
            for i in range(n):
                diff = returns[i] - mean
                var += diff * diff
            sd = (var / (n - 1)) ** 0.5
        sharpe = 0.0
        if sd > 0.0:
            sharpe = (mean / sd) * (trading_days ** 0.5)
        turnover = 0.0
        trade_count = 0.0
        if positions.shape[0] > 0:
            for j in range(positions.shape[1]):
                if abs(positions[0, j]) > 0.0:
                    trade_count += 1.0
        if positions.shape[0] > 1:
            for i in range(1, positions.shape[0]):
                for j in range(positions.shape[1]):
                    diff = positions[i, j] - positions[i - 1, j]
                    turnover += abs(diff)
                    if abs(diff) > 0.0:
                        trade_count += 1.0
        return mean, sd, sharpe, turnover, trade_count

    @njit(cache=True)
    def _bootstrap_sharpes_numba(returns, indices, trading_days):  # pragma: no cover - compared via tests
        n_samples = indices.shape[0]
        n_obs = indices.shape[1]
        out = np.empty(n_samples, dtype=np.float64)
        for sample_id in range(n_samples):
            total = 0.0
            for i in range(n_obs):
                total += returns[indices[sample_id, i]]
            mean = total / n_obs
            sd = 0.0
            if n_obs > 1:
                var = 0.0
                for i in range(n_obs):
                    diff = returns[indices[sample_id, i]] - mean
                    var += diff * diff
                sd = (var / (n_obs - 1)) ** 0.5
            if sd > 0.0:
                out[sample_id] = (mean / sd) * (trading_days ** 0.5)
            else:
                out[sample_id] = 0.0
        return out

    @njit(cache=True)
    def _path_sharpes_numba(paths, trading_days):  # pragma: no cover - compared via tests
        n_samples = paths.shape[0]
        n_obs = paths.shape[1]
        out = np.empty(n_samples, dtype=np.float64)
        for sample_id in range(n_samples):
            total = 0.0
            for i in range(n_obs):
                total += paths[sample_id, i]
            mean = total / n_obs
            sd = 0.0
            if n_obs > 1:
                var = 0.0
                for i in range(n_obs):
                    diff = paths[sample_id, i] - mean
                    var += diff * diff
                sd = (var / (n_obs - 1)) ** 0.5
            if sd > 0.0:
                out[sample_id] = (mean / sd) * (trading_days ** 0.5)
            else:
                out[sample_id] = 0.0
        return out

else:

    def _score_returns_positions_numba(returns, positions, trading_days):  # pragma: no cover - fallback alias
        return _score_returns_positions_python(returns, positions, trading_days)

    def _bootstrap_sharpes_numba(returns, indices, trading_days):  # pragma: no cover - fallback alias
        return _bootstrap_sharpes_python(returns, indices, trading_days)

    def _path_sharpes_numba(paths, trading_days):  # pragma: no cover - fallback alias
        return _path_sharpes_python(paths, trading_days)


def select_flat_minima_record(
    records: Sequence[WalkForwardTrialRecord],
    param_ranges: Dict[str, Any],
    config: WalkForwardConfig,
) -> WalkForwardTrialRecord:
    """
    Select a robust top-trial cluster member instead of a sharp isolated peak.

    This implements the Phase 3 flat-minima selector with a small deterministic
    DBSCAN-style clustering pass over normalized parameter coordinates.
    """
    candidates = [r for r in records if not r.pruned and np.isfinite(r.objective)]
    if not candidates:
        raise ValueError("flat-minima selection received no completed trials")
    ranked = sorted(candidates, key=lambda record: record.objective, reverse=True)
    top_n = max(1, int(np.ceil(len(ranked) * float(config.flat_top_fraction))))
    top_n = min(len(ranked), max(top_n, int(config.flat_min_samples)))
    top = ranked[:top_n]
    matrix, names = _param_matrix(top, param_ranges)
    if matrix.shape[0] == 1 or matrix.shape[1] == 0:
        return _with_selection_metadata(
            top[0],
            {
                "objective_mode": "mode_3_flat_minima",
                "selector": "fallback_best",
                "reason": "insufficient_cluster_points",
                "top_trials": int(top_n),
            },
        )

    labels, cluster_method = _dbscan_cluster_labels(
        matrix,
        eps=float(config.flat_eps),
        min_samples=int(config.flat_min_samples),
    )
    cluster_ids = sorted(label for label in set(labels.tolist()) if label >= 0)
    if not cluster_ids:
        return _with_selection_metadata(
            top[0],
            {
                "objective_mode": "mode_3_flat_minima",
                "selector": "fallback_best",
                "reason": "no_dense_cluster",
                "top_trials": int(top_n),
                "eps": float(config.flat_eps),
                "min_samples": int(config.flat_min_samples),
                "cluster_method": cluster_method,
            },
        )

    best_cluster = None
    best_key = None
    for cluster_id in cluster_ids:
        member_idx = np.flatnonzero(labels == cluster_id)
        member_objectives = np.array([top[i].objective for i in member_idx], dtype=np.float64)
        key = (len(member_idx), float(np.mean(member_objectives)), float(np.max(member_objectives)))
        if best_key is None or key > best_key:
            best_key = key
            best_cluster = member_idx
    assert best_cluster is not None
    centroid = np.mean(matrix[best_cluster], axis=0)
    distances = np.sqrt(((matrix[best_cluster] - centroid) ** 2).sum(axis=1))
    selected_idx = int(best_cluster[int(np.argmin(distances))])
    medoid = top[selected_idx]
    centroid_params = _centroid_params(
        centroid=centroid,
        names=names,
        param_ranges=param_ranges,
        base_params=medoid.params,
        require_admissible=config.flat_selector == "centroid",
    )
    selected = medoid
    requires_evaluation = False
    if config.flat_selector == "centroid":
        selected = WalkForwardTrialRecord(
            trial_id=-1,
            params=centroid_params,
            objective=float(np.mean([top[i].objective for i in best_cluster])),
            mean_is_sharpe=float(np.mean([top[i].mean_is_sharpe for i in best_cluster])),
            mean_oos_sharpe=float(np.mean([top[i].mean_oos_sharpe for i in best_cluster])),
            mean_decay=float(np.mean([top[i].mean_decay for i in best_cluster])),
            std_decay=float(np.mean([top[i].std_decay for i in best_cluster])),
            fold_metrics=[],
        )
        requires_evaluation = True
    return _with_selection_metadata(
        selected,
        {
            "objective_mode": "mode_3_flat_minima",
            "selector": str(config.flat_selector),
            "param_names": names,
            "selected_trial_id": int(selected.trial_id),
            "medoid_trial_id": int(medoid.trial_id),
            "medoid_params": dict(medoid.params),
            "centroid_params": centroid_params,
            "centroid_normalized": [float(x) for x in centroid.tolist()],
            "requires_evaluation": requires_evaluation,
            "cluster_size": int(len(best_cluster)),
            "cluster_mean_objective": float(np.mean([top[i].objective for i in best_cluster])),
            "cluster_best_objective": float(np.max([top[i].objective for i in best_cluster])),
            "top_trials": int(top_n),
            "eps": float(config.flat_eps),
            "min_samples": int(config.flat_min_samples),
            "cluster_method": cluster_method,
        },
    )


def select_is_plateau_robust_record(
    records: Sequence[WalkForwardTrialRecord],
    param_ranges: Dict[str, Any],
    config: WalkForwardConfig,
) -> WalkForwardTrialRecord:
    """
    Select robust train-only params from the top IS/search trial plateau.

    The selector first takes the top `top_is_fraction`/`top_is_k` trials by the
    train-side objective.  Inside that candidate pool it prefers dense parameter
    regions whose lower-tail and median scores remain strong while penalizing
    noisy, isolated peaks.  OOS metrics are intentionally not used.
    """
    completed = [record for record in records if not record.pruned and np.isfinite(record.objective)]
    if not completed:
        raise ValueError("is_plateau_robust selection received no completed trials")
    projection = None
    if config.flat_selector == "feasible_support_projection_v1":
        from .optimization.representatives import EvaluatedSupport
        projection = EvaluatedSupport(completed, param_ranges)
    ranked = sorted(completed, key=lambda record: record.objective, reverse=True)
    top_n = _candidate_count(len(ranked), config)
    top = ranked[:top_n]
    matrix, names = _param_matrix(top, param_ranges)
    if matrix.shape[0] == 1 or matrix.shape[1] == 0:
        if projection is not None:
            return projection.select([top[0]], details=dict(selected_by="is_plateau_robust",
                objective_mode=config.optimization_mode, reason="insufficient_cluster_points"))
        return _with_selection_metadata(
            top[0],
            {
                "objective_mode": config.optimization_mode,
                "selector": "fallback_best_train_objective",
                "selected_by": "is_plateau_robust",
                "oos_used_for_selection": False,
                "reason": "insufficient_cluster_points",
                "top_trials": int(top_n),
            },
        )

    labels, cluster_method = _dbscan_cluster_labels(
        matrix,
        eps=float(config.flat_eps),
        min_samples=int(config.flat_min_samples),
    )
    cluster_ids = sorted(label for label in set(labels.tolist()) if label >= 0)
    if not cluster_ids:
        if projection is not None:
            return projection.select([top[0]], details=dict(selected_by="is_plateau_robust",
                objective_mode=config.optimization_mode, reason="no_dense_train_plateau"))
        return _with_selection_metadata(
            top[0],
            {
                "objective_mode": config.optimization_mode,
                "selector": "fallback_best_train_objective",
                "selected_by": "is_plateau_robust",
                "oos_used_for_selection": False,
                "reason": "no_dense_train_plateau",
                "top_trials": int(top_n),
                "eps": float(config.flat_eps),
                "min_samples": int(config.flat_min_samples),
                "cluster_method": cluster_method,
            },
        )

    best_cluster = None
    best_key = None
    best_cluster_stats = None
    for cluster_id in cluster_ids:
        member_idx = np.flatnonzero(labels == cluster_id)
        values = np.array([top[i].objective for i in member_idx], dtype=np.float64)
        q = float(np.quantile(values, float(config.plateau_quantile)))
        median = float(np.median(values))
        std = float(np.std(values, ddof=1)) if len(values) > 1 else 0.0
        cluster_score = (
            q
            + float(config.plateau_median_weight) * median
            - float(config.plateau_std_penalty) * std
            + float(config.plateau_size_bonus) * float(np.log1p(len(member_idx)))
        )
        key = (cluster_score, q, median, len(member_idx), float(np.max(values)))
        if best_key is None or key > best_key:
            best_key = key
            best_cluster = member_idx
            best_cluster_stats = {
                "plateau_score": float(cluster_score),
                "plateau_quantile_score": q,
                "plateau_median_score": median,
                "plateau_std_score": std,
                "cluster_best_objective": float(np.max(values)),
            }
    assert best_cluster is not None and best_cluster_stats is not None
    if projection is not None:
        return projection.select([top[i] for i in best_cluster], details={**best_cluster_stats,
            "selected_by": "is_plateau_robust", "objective_mode": config.optimization_mode,
            "cluster_size": len(best_cluster), "cluster_method": cluster_method})
    centroid = np.mean(matrix[best_cluster], axis=0)
    distances = np.sqrt(((matrix[best_cluster] - centroid) ** 2).sum(axis=1))
    selected_idx = int(best_cluster[int(np.argmin(distances))])
    medoid = top[selected_idx]
    centroid_params = _centroid_params(
        centroid=centroid,
        names=names,
        param_ranges=param_ranges,
        base_params=medoid.params,
        require_admissible=config.flat_selector == "centroid",
    )
    selected = medoid
    requires_evaluation = False
    if config.flat_selector == "centroid":
        selected = WalkForwardTrialRecord(
            trial_id=-1,
            params=centroid_params,
            objective=float(best_cluster_stats["plateau_score"]),
            mean_is_sharpe=float(np.mean([top[i].mean_is_sharpe for i in best_cluster])),
            mean_oos_sharpe=0.0,
            mean_decay=0.0,
            std_decay=0.0,
            fold_metrics=[],
        )
        requires_evaluation = True

    return _with_selection_metadata(
        selected,
        {
            **best_cluster_stats,
            "objective_mode": config.optimization_mode,
            "selector": str(config.flat_selector),
            "selected_by": "is_plateau_robust",
            "oos_used_for_selection": False,
            "param_names": names,
            "selected_trial_id": int(selected.trial_id),
            "medoid_trial_id": int(medoid.trial_id),
            "medoid_params": dict(medoid.params),
            "centroid_params": centroid_params,
            "centroid_normalized": [float(x) for x in centroid.tolist()],
            "requires_evaluation": requires_evaluation,
            "cluster_size": int(len(best_cluster)),
            "top_trials": int(top_n),
            "eps": float(config.flat_eps),
            "min_samples": int(config.flat_min_samples),
            "plateau_quantile": float(config.plateau_quantile),
            "plateau_median_weight": float(config.plateau_median_weight),
            "plateau_std_penalty": float(config.plateau_std_penalty),
            "plateau_size_bonus": float(config.plateau_size_bonus),
            "cluster_method": cluster_method,
        },
    )


def select_is_only_robust_record(
    records: Sequence[WalkForwardTrialRecord],
    param_ranges: Dict[str, Any],
    config: WalkForwardConfig,
) -> WalkForwardTrialRecord:
    """
    Select strict train-only robust params from IS temporal stability + plateau.

    This selector is designed for `mode_4_is_only_robust`.  It never reads OOS
    metrics.  It combines two IS-only robustness signals:

    * temporal robustness across train subperiod shards;
    * plateau robustness across dense top-trial parameter regions.
    """
    completed = [record for record in records if not record.pruned and np.isfinite(record.objective)]
    if not completed:
        raise ValueError("is_only_robust selection received no completed trials")
    projection = None
    if config.flat_selector == "feasible_support_projection_v1":
        from .optimization.representatives import EvaluatedSupport
        projection = EvaluatedSupport(completed, param_ranges)
    ranked = sorted(completed, key=lambda record: record.objective, reverse=True)
    top_n = _candidate_count(len(ranked), config)
    top = ranked[:top_n]
    matrix, names = _param_matrix(top, param_ranges)
    if matrix.shape[0] == 1 or matrix.shape[1] == 0:
        selected = _best_temporal_record(top)
        if projection is not None:
            return projection.select([selected], details=dict(selected_by="is_only_robust",
                objective_mode=config.optimization_mode, reason="insufficient_cluster_points",
                candidate_selection_complete=True))
        return _with_selection_metadata(
            selected,
            {
                **selected.selection_metadata,
                "objective_mode": config.optimization_mode,
                "selector": "fallback_best_is_temporal",
                "selected_by": "is_only_robust",
                "oos_used_for_selection": False,
                "reason": "insufficient_cluster_points",
                "top_trials": int(top_n),
                "candidate_selection_complete": True,
            },
        )

    labels, cluster_method = _dbscan_cluster_labels(
        matrix,
        eps=float(config.flat_eps),
        min_samples=int(config.flat_min_samples),
    )
    cluster_ids = sorted(label for label in set(labels.tolist()) if label >= 0)
    if not cluster_ids:
        selected = _best_temporal_record(top)
        if projection is not None:
            return projection.select([selected], details=dict(selected_by="is_only_robust",
                objective_mode=config.optimization_mode, reason="no_dense_train_plateau",
                candidate_selection_complete=True))
        return _with_selection_metadata(
            selected,
            {
                **selected.selection_metadata,
                "objective_mode": config.optimization_mode,
                "selector": "fallback_best_is_temporal",
                "selected_by": "is_only_robust",
                "oos_used_for_selection": False,
                "reason": "no_dense_train_plateau",
                "top_trials": int(top_n),
                "eps": float(config.flat_eps),
                "min_samples": int(config.flat_min_samples),
                "cluster_method": cluster_method,
                "candidate_selection_complete": True,
            },
        )

    best_cluster = None
    best_key = None
    best_cluster_stats = None
    for cluster_id in cluster_ids:
        member_idx = np.flatnonzero(labels == cluster_id)
        objective_values = np.array([top[i].objective for i in member_idx], dtype=np.float64)
        temporal_values = np.array(
            [float(top[i].selection_metadata.get("temporal_score", top[i].mean_is_sharpe)) for i in member_idx],
            dtype=np.float64,
        )
        q = float(np.quantile(objective_values, float(config.plateau_quantile)))
        median = float(np.median(objective_values))
        std = float(np.std(objective_values, ddof=1)) if len(objective_values) > 1 else 0.0
        plateau_score = (
            q
            + float(config.plateau_median_weight) * median
            - float(config.plateau_std_penalty) * std
            + float(config.plateau_size_bonus) * float(np.log1p(len(member_idx)))
        )
        temporal_stats = _temporal_robustness_stats(
            temporal_values,
            q25_weight=float(config.q25_weight),
            dispersion_penalty=float(config.dispersion_penalty),
            fallback=float(np.mean(temporal_values)) if len(temporal_values) else 0.0,
        )
        bootstrap_penalty = 0.0
        complexity_penalty = 0.0
        final_score = (
            float(config.temporal_weight) * float(temporal_stats["temporal_score"])
            + float(config.plateau_weight) * float(plateau_score)
            - bootstrap_penalty
            - complexity_penalty
        )
        key = (
            final_score,
            float(temporal_stats["temporal_q25"]),
            float(temporal_stats["temporal_median"]),
            plateau_score,
            len(member_idx),
            float(np.max(objective_values)),
        )
        if best_key is None or key > best_key:
            best_key = key
            best_cluster = member_idx
            best_cluster_stats = {
                "is_only_robust_score": float(final_score),
                "temporal_score": float(temporal_stats["temporal_score"]),
                "temporal_median": float(temporal_stats["temporal_median"]),
                "temporal_q25": float(temporal_stats["temporal_q25"]),
                "temporal_mad": float(temporal_stats["temporal_mad"]),
                "plateau_score": float(plateau_score),
                "plateau_quantile_score": q,
                "plateau_median_score": median,
                "plateau_std_score": std,
                "cluster_best_objective": float(np.max(objective_values)),
                "bootstrap_penalty": bootstrap_penalty,
                "complexity_penalty": complexity_penalty,
            }
    assert best_cluster is not None and best_cluster_stats is not None
    if projection is not None:
        return projection.select([top[i] for i in best_cluster], details={**best_cluster_stats,
            "selected_by": "is_only_robust", "objective_mode": config.optimization_mode,
            "cluster_size": len(best_cluster), "cluster_method": cluster_method})
    centroid = np.mean(matrix[best_cluster], axis=0)
    distances = np.sqrt(((matrix[best_cluster] - centroid) ** 2).sum(axis=1))
    selected_idx = int(best_cluster[int(np.argmin(distances))])
    medoid = top[selected_idx]
    centroid_params = _centroid_params(
        centroid=centroid,
        names=names,
        param_ranges=param_ranges,
        base_params=medoid.params,
        require_admissible=config.flat_selector == "centroid",
    )
    selected = medoid
    requires_evaluation = False
    if config.flat_selector == "centroid":
        selected = WalkForwardTrialRecord(
            trial_id=-1,
            params=centroid_params,
            objective=float(best_cluster_stats["is_only_robust_score"]),
            mean_is_sharpe=float(np.mean([top[i].mean_is_sharpe for i in best_cluster])),
            mean_oos_sharpe=0.0,
            mean_decay=0.0,
            std_decay=0.0,
            fold_metrics=[],
        )
        requires_evaluation = True

    return _with_selection_metadata(
        selected,
        {
            **selected.selection_metadata,
            **best_cluster_stats,
            "objective_mode": config.optimization_mode,
            "selector": str(config.flat_selector),
            "selected_by": "is_only_robust",
            "oos_used_for_selection": False,
            "param_names": names,
            "selected_trial_id": int(selected.trial_id),
            "medoid_trial_id": int(medoid.trial_id),
            "medoid_params": dict(medoid.params),
            "centroid_params": centroid_params,
            "centroid_normalized": [float(x) for x in centroid.tolist()],
            "requires_evaluation": requires_evaluation,
            "cluster_size": int(len(best_cluster)),
            "top_trials": int(top_n),
            "eps": float(config.flat_eps),
            "min_samples": int(config.flat_min_samples),
            "plateau_quantile": float(config.plateau_quantile),
            "plateau_median_weight": float(config.plateau_median_weight),
            "plateau_std_penalty": float(config.plateau_std_penalty),
            "plateau_size_bonus": float(config.plateau_size_bonus),
            "is_subperiods": int(config.is_subperiods),
            "q25_weight": float(config.q25_weight),
            "dispersion_penalty": float(config.dispersion_penalty),
            "temporal_weight": float(config.temporal_weight),
            "plateau_weight": float(config.plateau_weight),
            "use_bootstrap_penalty": bool(config.use_bootstrap_penalty),
            "use_complexity_penalty": bool(config.use_complexity_penalty),
            "cluster_method": cluster_method,
        },
    )


def select_full_sample_robust_record(
    records: Sequence[WalkForwardTrialRecord],
    param_ranges: Dict[str, Any],
    config: WalkForwardConfig,
) -> WalkForwardTrialRecord:
    """
    Select params for full-sample robust calibration.

    This is not an OOS validation selector.  The whole supplied history is
    treated as one calibration sample, then top trials are filtered by temporal
    subperiod robustness and parameter-surface plateau robustness.
    """
    metric = config.candidate_selection_metric
    completed = [record for record in records if not record.pruned and np.isfinite(record.objective)]
    if not completed:
        raise ValueError("full-sample robust selection received no completed trials")
    ranked = sorted(completed, key=lambda record: record.objective, reverse=True)

    if metric == "full_best":
        return _with_selection_metadata(
            ranked[0],
            {
                **ranked[0].selection_metadata,
                "objective_mode": config.optimization_mode,
                "selected_by": "full_best",
                "selector": "best_full_sample_objective",
                "oos_used_for_selection": False,
                "full_sample_used_for_selection": True,
                "validation_claim": "none_full_sample_calibration",
                "candidate_selection_complete": True,
            },
        )

    if metric == "full_temporal_robust":
        top_n = _candidate_count(len(ranked), config)
        top = ranked[:top_n]
        selected = _best_temporal_record(top)
        return _with_selection_metadata(
            selected,
            {
                **selected.selection_metadata,
                "objective_mode": config.optimization_mode,
                "selected_by": "full_temporal_robust",
                "selector": "best_full_sample_temporal_score",
                "oos_used_for_selection": False,
                "full_sample_used_for_selection": True,
                "validation_claim": "none_full_sample_calibration",
                "top_trials": int(top_n),
                "candidate_selection_complete": True,
            },
        )

    if metric == "full_plateau_robust":
        selected = select_is_plateau_robust_record(completed, param_ranges, config=config)
        selected_by = "full_plateau_robust"
    else:
        selected = select_is_only_robust_record(completed, param_ranges, config=config)
        selected_by = "full_robust"

    return _with_selection_metadata(
        selected,
        {
            **selected.selection_metadata,
            "objective_mode": config.optimization_mode,
            "selected_by": selected_by,
            "oos_used_for_selection": False,
            "full_sample_used_for_selection": True,
            "validation_claim": "none_full_sample_calibration",
            "candidate_selection_complete": True,
        },
    )


def _select_is_candidate_records(
    records: Sequence[WalkForwardTrialRecord],
    param_ranges: Dict[str, Any],
    config: WalkForwardConfig,
) -> List[WalkForwardTrialRecord]:
    completed = [record for record in records if not record.pruned and np.isfinite(record.objective)]
    if not completed:
        raise ValueError("anti-leakage optimization completed no valid in-sample trials")
    ranked = sorted(completed, key=lambda record: record.objective, reverse=True)
    top_n = _candidate_count(len(ranked), config)
    top = ranked[:top_n]
    if config.optimization_mode == "mode_5_full_robust":
        full = select_full_sample_robust_record(completed, param_ranges, config=config)
        return [full, *top]
    if config.candidate_selection_metric == "is_only_robust" or config.optimization_mode == "mode_4_is_only_robust":
        robust = select_is_only_robust_record(completed, param_ranges, config=config)
        return [robust, *top]
    if config.candidate_selection_metric == "is_plateau_robust":
        plateau = select_is_plateau_robust_record(completed, param_ranges, config=config)
        return [plateau, *top]
    if config.optimization_mode == "mode_3_flat_minima":
        flat = select_flat_minima_record(completed, param_ranges, config=config)
        return [flat, *top]
    return top


def _candidate_count(n_records: int, config: WalkForwardConfig) -> int:
    if n_records <= 0:
        return 0
    if config.top_is_k is not None:
        return max(1, min(n_records, int(config.top_is_k)))
    return max(1, min(n_records, int(np.ceil(n_records * float(config.top_is_fraction)))))


def _best_temporal_record(records: Sequence[WalkForwardTrialRecord]) -> WalkForwardTrialRecord:
    return max(
        records,
        key=lambda record: (
            float(record.selection_metadata.get("temporal_score", record.mean_is_sharpe)),
            float(record.selection_metadata.get("temporal_q25", record.mean_is_sharpe)),
            float(record.objective),
        ),
    )


def _split_index_into_subperiods(index: pd.DatetimeIndex, n_parts: int) -> List[pd.DatetimeIndex]:
    """Return the historic shard surface through the positional helper."""

    return list(split_datetime_index_into_subperiods_v1(index, int(n_parts)))


def _collect_subperiod_sharpes(fold_metrics: Sequence[Dict[str, Any]]) -> List[float]:
    values: List[float] = []
    for metrics in fold_metrics:
        for value in metrics.get("is_subperiod_sharpes", []) or []:
            try:
                numeric = float(value)
            except (TypeError, ValueError):
                continue
            if np.isfinite(numeric):
                values.append(numeric)
    return values


def _temporal_robustness_stats(
    values,
    q25_weight: float,
    dispersion_penalty: float,
    fallback: float,
) -> Dict[str, float]:
    arr = np.asarray(list(values), dtype=np.float64)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        fallback_value = float(fallback)
        return {
            "temporal_score": fallback_value,
            "temporal_median": fallback_value,
            "temporal_q25": fallback_value,
            "temporal_mad": 0.0,
            "temporal_count": 0.0,
        }
    median = float(np.median(arr))
    q25 = float(np.quantile(arr, 0.25))
    mad = float(np.median(np.abs(arr - median)))
    score = median + float(q25_weight) * q25 - float(dispersion_penalty) * mad
    return {
        "temporal_score": float(score),
        "temporal_median": median,
        "temporal_q25": q25,
        "temporal_mad": mad,
        "temporal_count": float(arr.size),
    }


def _select_oos_candidate_record(
    records: Sequence[WalkForwardTrialRecord],
    config: WalkForwardConfig,
) -> WalkForwardTrialRecord:
    metric = config.candidate_selection_metric
    if metric == "robust_decay":
        key = lambda record: record.objective
    elif metric == "mean_oos_sharpe":
        key = lambda record: record.mean_oos_sharpe
    elif metric == "mean_is_sharpe":
        key = lambda record: record.mean_is_sharpe
    elif metric == "is_plateau_robust":
        selected = next(
            (
                record
                for record in records
                if record.selection_metadata.get("selected_by") == "is_plateau_robust"
            ),
            None,
        )
        if selected is None:
            key = lambda record: record.selection_metadata.get("plateau_score", record.mean_is_sharpe)
            selected = max(records, key=key)
        return _with_selection_metadata(
            selected,
            {
                **selected.selection_metadata,
                "selected_by": metric,
                "candidate_selection_complete": True,
                "oos_seen_by_optuna": False,
                "oos_used_for_selection": False,
            },
        )
    elif metric == "is_only_robust":
        selected = next(
            (
                record
                for record in records
                if record.selection_metadata.get("selected_by") == "is_only_robust"
            ),
            None,
        )
        if selected is None:
            key = lambda record: record.selection_metadata.get("is_only_robust_score", record.selection_metadata.get("temporal_score", record.mean_is_sharpe))
            selected = max(records, key=key)
        return _with_selection_metadata(
            selected,
            {
                **selected.selection_metadata,
                "selected_by": metric,
                "candidate_selection_complete": True,
                "oos_seen_by_optuna": False,
                "oos_used_for_selection": False,
            },
        )
    else:  # pragma: no cover - validated in config
        raise ValueError(f"unsupported candidate_selection_metric: {metric}")
    selected = max(records, key=key)
    return _with_selection_metadata(
        selected,
        {
            **selected.selection_metadata,
            "selected_by": metric,
            "candidate_selection_complete": True,
            "oos_seen_by_optuna": False,
        },
    )


def _with_selection_metadata(record: WalkForwardTrialRecord, metadata: Dict[str, Any]) -> WalkForwardTrialRecord:
    return WalkForwardTrialRecord(
        trial_id=record.trial_id,
        params=dict(record.params),
        objective=record.objective,
        mean_is_sharpe=record.mean_is_sharpe,
        mean_oos_sharpe=record.mean_oos_sharpe,
        mean_decay=record.mean_decay,
        std_decay=record.std_decay,
        fold_metrics=list(record.fold_metrics),
        pruned=record.pruned,
        selection_metadata=dict(metadata),
    )


def _without_fold_metrics(record: WalkForwardTrialRecord) -> WalkForwardTrialRecord:
    """Compact a completed trial ledger row after all selectors have finished."""
    if not record.fold_metrics:
        return record
    return WalkForwardTrialRecord(
        trial_id=int(record.trial_id),
        params=dict(record.params),
        objective=float(record.objective),
        mean_is_sharpe=float(record.mean_is_sharpe),
        mean_oos_sharpe=float(record.mean_oos_sharpe),
        mean_decay=float(record.mean_decay),
        std_decay=float(record.std_decay),
        fold_metrics=[],
        pruned=bool(record.pruned),
        selection_metadata=dict(record.selection_metadata),
    )


def _param_matrix(
    records: Sequence[WalkForwardTrialRecord],
    param_ranges: Dict[str, Any],
) -> Tuple[np.ndarray, List[str]]:
    names = [name for name in param_ranges.keys() if _is_clusterable_param(name, param_ranges[name], records)]
    if not names:
        return np.zeros((len(records), 0), dtype=np.float64), []
    matrix = np.zeros((len(records), len(names)), dtype=np.float64)
    geometry_names = list(names)
    extra_geometry_names = []
    for col, name in enumerate(names):
        spec = param_ranges[name]
        values = [record.params.get(name) for record in records]
        if isinstance(spec, Mapping) and spec.get("kind") in {"categorical", "boolean"}:
            # New categorical geometry is unordered; legacy ordinal syntax stays unchanged.
            choices = spec.get("choices", [True, False])
            activity = np.array([float(name in record.params) for record in records])
            blocks = [np.array([float(v == choice) for v in values]) * activity / np.sqrt(2.0) for choice in choices]
            matrix[:, col] = blocks[0]
            geometry_names[col] = f"{name}=={choices[0]}"
            matrix = np.column_stack([matrix, *blocks[1:]])
            extra_geometry_names.extend(f"{name}=={value}" for value in choices[1:])
            if spec.get("active_if"):
                matrix = np.column_stack([matrix, activity])
                extra_geometry_names.append(f"{name}__active")
        else:
            matrix[:, col] = _normalize_param_values(values, spec)
            if isinstance(spec, Mapping) and spec.get("active_if"):
                matrix = np.column_stack([matrix, [float(v is not None) for v in values]])
                extra_geometry_names.append(f"{name}__active")
    return matrix, geometry_names + extra_geometry_names


def _is_clusterable_param(name: str, spec: Any, records: Sequence[WalkForwardTrialRecord]) -> bool:
    if isinstance(spec, Mapping):
        if spec.get("kind") == "fixed":
            return False
        return len({stable_params_key({"active": name in record.params, "value": record.params.get(name)})
                    for record in records}) > 1
    values = [record.params.get(name) for record in records]
    return any(value is not None for value in values) and len(set(map(str, values))) > 1


def _normalize_param_values(values: Sequence[Any], spec: Any) -> np.ndarray:
    if isinstance(spec, Mapping):
        from .optimization.parameter_space import _parse
        parsed = _parse("geometry", spec)
        if parsed.fixed:
            return np.zeros(len(values), dtype=np.float64)
        low, high = float(parsed.low), float(parsed.high)
        transform = np.log if parsed.log else float
        low, high = transform(low), transform(high)
        return np.array([0.0 if v is None or high == low else (transform(float(v)) - low) / (high - low) for v in values])
    if isinstance(spec, tuple) and len(spec) in (2, 3) and all(_is_number(x) for x in spec):
        low = float(spec[0])
        high = float(spec[1])
        denom = high - low
        if denom == 0.0:
            return np.zeros(len(values), dtype=np.float64)
        return np.array([(float(value) - low) / denom for value in values], dtype=np.float64)
    if isinstance(spec, (list, tuple)):
        choices = list(spec)
        denom = max(1, len(choices) - 1)
        encoded = []
        for value in values:
            try:
                encoded.append(float(choices.index(value)) / float(denom))
            except ValueError:
                encoded.append(0.0)
        return np.array(encoded, dtype=np.float64)
    numeric = np.array([float(value) if _is_number(value) else 0.0 for value in values], dtype=np.float64)
    span = float(np.max(numeric) - np.min(numeric))
    if span == 0.0:
        return np.zeros(len(values), dtype=np.float64)
    return (numeric - float(np.min(numeric))) / span


def _centroid_params(
    centroid: np.ndarray,
    names: Sequence[str],
    param_ranges: Dict[str, Any],
    base_params: Dict[str, Any],
    *,
    require_admissible: bool = True,
) -> Optional[Dict[str, Any]]:
    if any(isinstance(spec, Mapping) and (spec.get("active_if") or spec.get("kind") in {"categorical", "boolean"})
           for spec in param_ranges.values()):
        if require_admissible:
            raise ValueError("SAMPLER_SPACE_UNSUPPORTED: categorical/conditional centroid is not an admissible parameter vector; use medoid")
        return None
    params = dict(base_params)
    for value, name in zip(centroid, names):
        params[name] = _denormalize_param_value(float(value), param_ranges[name])
    return params


def _denormalize_param_value(value: float, spec: Any) -> Any:
    clipped = min(1.0, max(0.0, float(value)))
    if isinstance(spec, Mapping):
        from .optimization.parameter_space import _parse
        parsed = _parse("centroid", spec)
        if parsed.fixed:
            return parsed.value
        low, high = float(parsed.low), float(parsed.high)
        raw = np.exp(np.log(low) + clipped * (np.log(high) - np.log(low))) if parsed.log else low + clipped * (high - low)
        step = parsed.step or (1 if parsed.kind == "integer" else None)
        if step:
            raw = low + round((raw - low) / step) * step
            high = low + np.floor((high - low) / step + 1e-10) * step
        raw = min(high, max(low, raw))
        return int(round(raw)) if parsed.kind == "integer" else float(raw)
    if isinstance(spec, tuple) and len(spec) in (2, 3) and all(_is_number(x) for x in spec):
        low = float(spec[0])
        high = float(spec[1])
        raw = low + clipped * (high - low)
        step = spec[2] if len(spec) == 3 else None
        if step is not None:
            step_f = float(step)
            if step_f > 0.0:
                raw = low + round((raw - low) / step_f) * step_f
        raw = min(high, max(low, raw))
        if _looks_int(spec[0]) and _looks_int(spec[1]) and (step is None or _looks_int(step)):
            return int(round(raw))
        return float(raw)
    if isinstance(spec, (list, tuple)):
        choices = list(spec)
        if not choices:
            raise ValueError("cannot denormalize an empty categorical parameter range")
        idx = int(round(clipped * (len(choices) - 1)))
        return choices[min(len(choices) - 1, max(0, idx))]
    return spec


def _dbscan_cluster_labels(matrix: np.ndarray, eps: float, min_samples: int) -> Tuple[np.ndarray, str]:
    try:
        from sklearn.cluster import DBSCAN

        labels = DBSCAN(eps=float(eps), min_samples=int(min_samples), metric="euclidean").fit_predict(matrix)
        return labels.astype(np.int64), "sklearn.DBSCAN"
    except Exception:
        return _density_cluster_labels(matrix, eps=float(eps), min_samples=int(min_samples)), "numpy_dbscan_fallback"


def _density_cluster_labels(matrix: np.ndarray, eps: float, min_samples: int) -> np.ndarray:
    n = matrix.shape[0]
    labels = np.full(n, -1, dtype=np.int64)
    visited = np.zeros(n, dtype=bool)
    cluster_id = 0
    for point in range(n):
        if visited[point]:
            continue
        visited[point] = True
        neighbors = _region_query(matrix, point, eps)
        if len(neighbors) < min_samples:
            continue
        labels[point] = cluster_id
        seeds = list(neighbors)
        cursor = 0
        while cursor < len(seeds):
            neighbor = seeds[cursor]
            if not visited[neighbor]:
                visited[neighbor] = True
                neighbor_neighbors = _region_query(matrix, int(neighbor), eps)
                if len(neighbor_neighbors) >= min_samples:
                    for candidate in neighbor_neighbors:
                        if int(candidate) not in seeds:
                            seeds.append(int(candidate))
            if labels[neighbor] < 0:
                labels[neighbor] = cluster_id
            cursor += 1
        cluster_id += 1
    return labels


def _region_query(matrix: np.ndarray, point: int, eps: float) -> List[int]:
    diff = matrix - matrix[int(point)]
    distances = np.sqrt((diff * diff).sum(axis=1))
    return [int(i) for i in np.flatnonzero(distances <= eps)]


def stitch_oos_outputs(
    outputs: Sequence[StrategyOutput],
    folds: Sequence[WalkForwardFold],
    full_index: Union[pd.DatetimeIndex, pd.Series],
    fill_value: float = 0.0,
) -> Optional[StrategyOutput]:
    """Stitch per-fold OOS strategy output into one full-index object."""
    idx = validate_datetime(full_index)
    if len(outputs) != len(folds):
        raise ValueError("outputs and folds must have the same length")
    if not outputs:
        return None

    first = outputs[0]
    from .wfo_execution import WfoExecutionWindow, stitch_execution_windows
    if isinstance(first, WfoExecutionWindow):
        return stitch_execution_windows(outputs, idx)
    if isinstance(first, pd.DataFrame):
        columns = list(first.columns)
        stitched = pd.DataFrame(fill_value, index=idx, columns=columns, dtype=float)
        for out, fold in zip(outputs, folds):
            frame = _normalize_frame_output(out, columns)
            stitched.loc[fold.test_index, columns] = frame.reindex(fold.test_index).fillna(fill_value).values
        return stitched

    if isinstance(first, dict):
        symbols = list(first.keys())
        stitched = {symbol: pd.Series(fill_value, index=idx, dtype=float) for symbol in symbols}
        for out, fold in zip(outputs, folds):
            if not isinstance(out, dict) or set(out.keys()) != set(symbols):
                raise TypeError("all walk-forward dict outputs must have the same symbol keys")
            for symbol in symbols:
                series = _normalize_series_output(out[symbol])
                stitched[symbol].loc[fold.test_index] = series.reindex(fold.test_index).fillna(fill_value).values
        return stitched

    stitched = pd.Series(fill_value, index=idx, dtype=float)
    for out, fold in zip(outputs, folds):
        series = _normalize_series_output(out)
        stitched.loc[fold.test_index] = series.reindex(fold.test_index).fillna(fill_value).values
    return stitched


def _infer_datetime_index(data, datetime_index) -> pd.DatetimeIndex:
    if datetime_index is not None:
        return _strict_wfo_datetime_index(datetime_index, label="datetime_index")
    if isinstance(data, pd.DataFrame):
        return _walkforward_market_index(data, label="data")
    if isinstance(data, dict):
        if not data:
            raise ValueError("walk-forward data dict is empty")
        first_key = sorted(data, key=str)[0]
        first = data[first_key]
        if isinstance(first, pd.DataFrame) or isinstance(first, pd.Series):
            return _walkforward_market_index(first, label=f"data[{first_key!r}]")
    raise ValueError("datetime_index is required when data has no DatetimeIndex")


def _strict_wfo_datetime_index(values, *, label: str) -> pd.DatetimeIndex:
    """Normalize timezone without sorting, deduplicating, or relabeling rows."""
    index = market_utc_index(values)
    if len(index) == 0:
        raise ValueError(f"walk-forward {label} calendar is empty")
    if index.has_duplicates:
        duplicate = index[index.duplicated()][0]
        raise ValueError(f"walk-forward {label} calendar has duplicate timestamp {duplicate.isoformat()}")
    if not index.is_monotonic_increasing:
        raise ValueError(f"walk-forward {label} calendar must be strictly increasing")
    return index


def _walkforward_market_index(
    data, *, label: str, positional_clock: Optional[pd.DatetimeIndex] = None,
) -> pd.DatetimeIndex:
    """Resolve the row clock shared by calendar validation and strategy slicing."""
    labeled = labeled_market_index(data.index)
    if isinstance(data, pd.DataFrame):
        column = market_clock_column(data.columns)
        if column is not None:
            clock = _strict_wfo_datetime_index(data[column], label=label)
            if labeled is not None:
                require_same_market_clock(labeled, clock)
            return clock
    if labeled is not None:
        return _strict_wfo_datetime_index(labeled, label=label)
    if positional_clock is None or len(data) != len(positional_clock):
        raise ValueError(f"walk-forward {label} requires a timestamp per row or an exact explicit datetime_index")
    return positional_clock


def _first_wfo_calendar_divergence(reference: pd.DatetimeIndex, candidate: pd.DatetimeIndex):
    """Return the first exact-clock mismatch without boxing every timestamp.

    Both callers pass indexes already normalized by
    :func:`_strict_wfo_datetime_index`, so their int64 UTC nanosecond values
    are the canonical equality surface.  Comparing those arrays avoids one
    Python ``Timestamp`` allocation per bar on every fresh WFO study, while
    retaining the historical timestamp objects in the diagnostic only when a
    mismatch actually exists.
    """

    shared = min(len(reference), len(candidate))
    if shared:
        mismatch = np.flatnonzero(reference.asi8[:shared] != candidate.asi8[:shared])
        if len(mismatch):
            row = int(mismatch[0])
            return row, reference[row], candidate[row]
    if len(reference) != len(candidate):
        row = shared
        return row, reference[row] if row < len(reference) else "<end>", candidate[row] if row < len(candidate) else "<end>"
    return None


def _prepare_walkforward_calendar_plan(
    data,
    *,
    requested_index: pd.DatetimeIndex,
    config: WalkForwardConfig,
    positional_clock: Optional[pd.DatetimeIndex] = None,
) -> Optional[CalendarPlanV2]:
    """Build the WFO canonical clock before any fold or strategy work."""

    if config.calendar_contract == "legacy_v1":
        return None
    if isinstance(data, (pd.DataFrame, pd.Series)):
        sources = {"DEFAULT": _walkforward_market_index(data, label="data", positional_clock=positional_clock)}
    elif isinstance(data, Mapping):
        sources = {
            str(symbol): _walkforward_market_index(
                value, label=f"data[{symbol!r}]", positional_clock=positional_clock,
            )
            for symbol, value in data.items()
            if isinstance(value, (pd.DataFrame, pd.Series))
        }
        if not sources:
            raise TypeError("walk-forward CalendarPlanV2 requires timestamp-indexed DataFrame/Series input")
    else:
        sources = {"DEFAULT": requested_index}
    policy = CalendarPolicyV2.EXACT if config.calendar_contract == "exact_v2" else CalendarPolicyV2.INTERSECTION
    plan = prepare_calendar_plan_v2(
        sources,
        calendar_policy=policy,
        missing_policy=config.calendar_missing_policy,
        primary_symbol=config.calendar_primary_symbol,
    )
    if policy is CalendarPolicyV2.EXACT and not requested_index.equals(plan.datetime_index):
        raise ValueError(
            "walk-forward CalendarPlanV2 Exact canonical clock differs from the supplied datetime_index"
        )
    return plan


def _align_data_to_datetime_index(
    data,
    idx: pd.DatetimeIndex,
    *,
    calendar_contract: str = "exact_v2",
    calendar_plan: Optional[CalendarPlanV2] = None,
    positional_clock: Optional[pd.DatetimeIndex] = None,
    require_clock: bool = False,
):
    """
    Return a data view/copy whose timestamp index matches WFO fold indices.

    Real research frames are often tz-naive; passing them unchanged into a
    strategy makes common code like ``series.reindex(test_index)`` silently
    return all NaN. The V2 contract first normalizes the source clock, then
    compares or intersects instants. It never changes source instants merely
    because a source happens to have the same number of rows.
    """
    contract = str(calendar_contract).lower().strip()
    legacy = contract == "legacy_v1"
    intersection = contract == "intersection_v2"

    def normalize_item(value, label: str):
        if not isinstance(value, (pd.DataFrame, pd.Series)):
            if require_clock and value is not None:
                raise ValueError(f"walk-forward {label} requires a timestamped DataFrame or Series for fold-local evaluation")
            return value
        if legacy and not require_clock and not isinstance(value.index, pd.DatetimeIndex):
            return value
        source_index = _walkforward_market_index(value, label=label, positional_clock=positional_clock)
        out = value.copy(deep=False)
        out.index = source_index
        divergence = _first_wfo_calendar_divergence(idx, source_index)
        if divergence is not None:
            if intersection:
                if not idx.isin(source_index).all():
                    raise ValueError(
                        "walk-forward CalendarPlanV2 Intersection alignment lost an observation; "
                        f"{label} does not fully cover the canonical clock"
                    )
                return out.reindex(idx)
            row, expected, actual = divergence
            if not legacy or require_clock:
                raise ValueError(
                    "walk-forward CalendarPlanV2 Exact mismatch: "
                    f"{label} diverges from canonical clock at row {row}: {expected} != {actual}"
                )
            if len(value) != len(idx):
                return out
        # A shallow copy replaces only index metadata. Strategy isolation still
        # occurs at the prepared-context slice boundary.
        out.index = idx
        return out

    if isinstance(data, Mapping):
        return {key: normalize_item(value, f"data[{key!r}]") for key, value in data.items()}
    return normalize_item(data, "data")


def _slice_strategy_data_through(data, end: pd.Timestamp):
    """Expose no market rows after the declared fold evaluation boundary."""
    cutoff = pd.Timestamp(end)
    if isinstance(data, (pd.DataFrame, pd.Series)):
        return data.loc[data.index <= cutoff]
    if isinstance(data, dict):
        out = {}
        for key, value in data.items():
            if isinstance(value, (pd.DataFrame, pd.Series)) and isinstance(value.index, pd.DatetimeIndex):
                out[key] = value.loc[value.index <= cutoff]
            else:
                out[key] = value
        return out
    return data


def _slice_strategy_data_for_index(data, index: pd.DatetimeIndex):
    """Project a declared warmup range without manufacturing observations."""

    if isinstance(data, (pd.DataFrame, pd.Series)):
        return data.reindex(index)
    if isinstance(data, dict):
        out = {}
        for key, value in data.items():
            if isinstance(value, (pd.DataFrame, pd.Series)) and isinstance(value.index, pd.DatetimeIndex):
                out[key] = value.reindex(index)
            else:
                out[key] = value
        return out
    return data


def _slice_strategy_data_by_stop(
    data,
    *,
    stop: int,
    end: pd.Timestamp,
    strategy_copy: bool,
):
    """Integer-slice prepared data while preserving strategy mutation isolation."""
    if isinstance(data, (pd.DataFrame, pd.Series)):
        sliced = data.iloc[:stop]
        return sliced.copy(deep=True) if strategy_copy else sliced
    if isinstance(data, dict):
        out = {}
        for key, value in data.items():
            if isinstance(value, (pd.DataFrame, pd.Series)) and isinstance(value.index, pd.DatetimeIndex):
                item_stop = int(value.index.searchsorted(pd.Timestamp(end), side="right"))
                sliced = value.iloc[:item_stop]
                out[key] = sliced.copy(deep=True) if strategy_copy else sliced
            else:
                out[key] = value
        return out
    return data


def _derive_fold_seed(base_seed: int, fold_id: int) -> int:
    """Return a deterministic independent uint32-compatible study seed."""
    return int((int(base_seed) + int(fold_id) * 1_000_003) % (2**32))


def _fold_boundary_table(
    stitched: Optional[StrategyOutput],
    folds: Sequence[WalkForwardFold],
    full_index: pd.DatetimeIndex,
    fill_value: float = 0.0,
    account_policy: str = FoldAccountPolicyV1.CARRY_POSITION.value,
) -> pd.DataFrame:
    """Describe target continuity at adjacent fold boundaries without trading."""
    columns = [
        "previous_fold_id",
        "fold_id",
        "previous_test_end",
        "test_start",
        "gap_bars",
        "gap_policy",
        "gap_fill_value",
        "target_before",
        "target_after",
        "changed_targets",
                "position_policy",
                "account_policy",
                "warmup_bars",
                "label_horizon_bars",
                "purge_bars",
                "embargo_bars",
                "cutoff_timestamp",
    ]
    if stitched is None or len(folds) < 2:
        return pd.DataFrame(columns=columns)

    idx = validate_datetime(full_index)
    rows = []
    for previous, current in zip(folds[:-1], folds[1:]):
        previous_position = int(idx.get_indexer([previous.test_end])[0])
        current_position = int(idx.get_indexer([current.test_start])[0])
        if previous_position < 0 or current_position < 0:
            raise ValueError("walk-forward boundary timestamp is missing from the stitched index")
        before = _target_snapshot(stitched, previous.test_end)
        after = _target_snapshot(stitched, current.test_start)
        rows.append(
            {
                "previous_fold_id": int(previous.fold_id),
                "fold_id": int(current.fold_id),
                "previous_test_end": previous.test_end,
                "test_start": current.test_start,
                "gap_bars": max(0, current_position - previous_position - 1),
                "gap_policy": "fill_value" if current_position - previous_position > 1 else "contiguous",
                "gap_fill_value": float(fill_value),
                "target_before": before,
                "target_after": after,
                "changed_targets": _changed_target_count(before, after),
                "position_policy": "carry" if account_policy == FoldAccountPolicyV1.CARRY_POSITION.value else account_policy,
                "account_policy": account_policy,
                "warmup_bars": int(len(current.warmup_index)),
                "label_horizon_bars": int(len(current.label_horizon_index)),
                "purge_bars": int(len(current.purge_index)),
                "embargo_bars": int(len(previous.embargo_index)),
                "cutoff_timestamp": current.cutoff_timestamp,
            }
        )
    return pd.DataFrame(rows, columns=columns)


def _target_snapshot(output: StrategyOutput, timestamp: pd.Timestamp):
    from .wfo_execution import WfoExecutionWindow
    if isinstance(output, WfoExecutionWindow):
        return None  # Actual holdings belong to the execution result, not intent.
    if isinstance(output, pd.Series):
        return float(output.loc[timestamp])
    if isinstance(output, pd.DataFrame):
        return {str(key): float(value) for key, value in output.loc[timestamp].items()}
    if isinstance(output, dict):
        return {str(key): float(series.loc[timestamp]) for key, series in output.items()}
    raise TypeError("unsupported stitched walk-forward target type")


def _changed_target_count(before, after, tolerance: float = 1e-12) -> Optional[int]:
    if before is None or after is None:
        return None
    if isinstance(before, dict) and isinstance(after, dict):
        keys = set(before) | set(after)
        return int(
            sum(abs(float(after.get(key, 0.0)) - float(before.get(key, 0.0))) > tolerance for key in keys)
        )
    return int(abs(float(after) - float(before)) > tolerance)


def _inner_validation_metadata(config: WalkForwardConfig) -> Optional[Dict[str, Any]]:
    """Return the explicit nested-validation contract, when Mode 1 uses it."""
    if not (
        config.optimization_mode == "mode_1_decay"
        and config.optimization_schedule == "per_fold_causal"
    ):
        return None
    return {
        "enabled": True,
        "selection_scope": "outer_is_only",
        "inner_split_frequency": config.inner_split_frequency,
        "inner_window_mode": config.inner_window_mode,
        "inner_train_window": config.inner_train_window,
        "inner_min_folds": int(config.inner_min_folds),
        "outer_oos_used_for_selection": False,
    }


def _build_inner_folds(outer_fold: WalkForwardFold, config: WalkForwardConfig) -> List[WalkForwardFold]:
    """Build nested chronological folds strictly inside one outer IS window."""
    if (
        config.inner_split_frequency is None
        or config.inner_window_mode is None
        or config.inner_train_window is None
    ):
        raise ValueError(
            "causal Mode 1 nested validation is missing inner fold configuration"
        )

    idx = validate_datetime(outer_fold.train_index)
    minimum_train_end = idx[0] + pd.Timedelta(config.inner_train_window)
    first_position = int(idx.searchsorted(minimum_train_end, side="left"))
    if first_position >= len(idx):
        raise ValueError(
            "causal Mode 1 outer fold "
            f"{outer_fold.fold_id} has no room for an inner OOS window after "
            f"inner_train_window={config.inner_train_window!r}"
        )

    first_oos = idx[first_position]
    frequency = str(config.inner_split_frequency)
    window_mode = str(config.inner_window_mode)
    train_window = pd.Timedelta(config.inner_train_window)
    folds: List[WalkForwardFold] = []

    if frequency == "single":
        test_start_position = int(idx.searchsorted(first_oos, side="left"))
        raw_train_start = (
            0
            if window_mode == "expanding"
            else int(idx.searchsorted(first_oos - train_window, side="left"))
        )
        fold = _build_fold_v2(
            idx,
            fold_id=0,
            raw_train_start=raw_train_start,
            test_start=test_start_position,
            test_stop=len(idx),
            config=config,
        )
        if fold is not None and len(fold.train_index) >= config.min_train_bars and len(fold.test_index) >= config.min_test_bars:
            folds.append(fold)
    else:
        step = _frequency_offset(frequency)
        test_start_position = int(idx.searchsorted(first_oos, side="left"))
        inner_fold_id = 0
        while test_start_position < len(idx):
            test_start = idx[test_start_position]
            test_stop = test_start + step
            test_stop_position = int(idx.searchsorted(test_stop, side="left"))
            if test_stop_position <= test_start_position:
                test_stop_position = min(len(idx), test_start_position + 1)
            if test_stop_position - test_start_position < config.min_test_bars:
                test_start_position = test_stop_position
                continue

            raw_train_start = (
                0
                if window_mode == "expanding"
                else int(idx.searchsorted(test_start - train_window, side="left"))
            )
            fold = _build_fold_v2(
                idx,
                fold_id=inner_fold_id,
                raw_train_start=raw_train_start,
                test_start=test_start_position,
                test_stop=test_stop_position,
                config=config,
            )
            if fold is not None and len(fold.train_index) >= config.min_train_bars:
                folds.append(fold)
                inner_fold_id += 1
            test_start_position = test_stop_position + int(config.embargo_bars)

    if len(folds) < int(config.inner_min_folds):
        raise ValueError(
            "causal Mode 1 outer fold "
            f"{outer_fold.fold_id} produced {len(folds)} inner folds; "
            f"inner_min_folds={config.inner_min_folds} is required. "
            "Use an earlier outer OOS start, a shorter inner_train_window, "
            "or a coarser inner_split_frequency."
        )
    if any(inner_fold.test_end > outer_fold.train_end for inner_fold in folds):
        raise RuntimeError("nested Mode 1 construction leaked beyond the outer IS boundary")
    return folds


def _inner_fold_audit_rows(
    *,
    outer_fold: WalkForwardFold,
    inner_folds: Sequence[WalkForwardFold],
) -> List[Dict[str, Any]]:
    """Create immutable provenance rows for nested Mode 1 validation."""
    return [
        {
            "outer_fold_id": int(outer_fold.fold_id),
            "outer_train_start": outer_fold.train_start,
            "outer_train_end": outer_fold.train_end,
            "outer_test_start": outer_fold.test_start,
            "inner_fold_id": int(inner_fold.fold_id),
            "inner_train_start": inner_fold.train_start,
            "inner_train_end": inner_fold.train_end,
            "inner_test_start": inner_fold.test_start,
            "inner_test_end": inner_fold.test_end,
            "outer_oos_used_for_selection": False,
        }
        for inner_fold in inner_folds
    ]


def _first_oos_timestamp(split_mode) -> pd.Timestamp:
    if isinstance(split_mode, int):
        ts = pd.Timestamp(year=int(split_mode), month=1, day=1, tz="UTC")
    else:
        raw = str(split_mode)
        if raw.startswith("walk_forward_"):
            raw = raw.replace("walk_forward_", "", 1)
        if raw.isdigit() and len(raw) == 4:
            ts = pd.Timestamp(year=int(raw), month=1, day=1, tz="UTC")
        else:
            ts = pd.Timestamp(raw)
    if ts.tz is None:
        return ts.tz_localize("UTC")
    return ts.tz_convert("UTC")


def _frequency_offset(split_frequency: str) -> pd.DateOffset:
    if split_frequency == "yearly":
        return pd.DateOffset(years=1)
    if split_frequency == "semi_yearly":
        return pd.DateOffset(months=6)
    if split_frequency == "quarterly":
        return pd.DateOffset(months=3)
    if split_frequency == "monthly":
        return pd.DateOffset(months=1)
    if split_frequency == "weekly":
        return pd.DateOffset(weeks=1)
    raise ValueError("unsupported split_frequency")


def _default_params_from_ranges(param_ranges: Dict[str, Any]) -> Dict[str, Any]:
    params: Dict[str, Any] = {}
    for key, value in param_ranges.items():
        if isinstance(value, (list, tuple)):
            if len(value) == 0:
                raise ValueError(f"param_ranges[{key!r}] is empty")
            params[key] = value[0]
        else:
            params[key] = value
    return params


def _slice_output_to_test(output: StrategyOutput, test_index: pd.DatetimeIndex) -> StrategyOutput:
    from .wfo_execution import WfoExecutionWindow
    if isinstance(output, WfoExecutionWindow):
        return output.slice(test_index)
    if isinstance(output, pd.DataFrame):
        return _normalize_frame_output(output).reindex(test_index).fillna(0.0)
    if isinstance(output, dict):
        return {key: _normalize_series_output(value).reindex(test_index).fillna(0.0) for key, value in output.items()}
    return _normalize_series_output(output).reindex(test_index).fillna(0.0)


def _normalize_series_output(output) -> pd.Series:
    if not isinstance(output, pd.Series):
        output = pd.Series(output)
    series = output.copy()
    if isinstance(series.index, pd.DatetimeIndex):
        series.index = series.index.tz_localize("UTC") if series.index.tz is None else series.index.tz_convert("UTC")
    return series[~series.index.duplicated(keep="first")].astype(float)


def _normalize_frame_output(output, columns: Optional[List[str]] = None) -> pd.DataFrame:
    if not isinstance(output, pd.DataFrame):
        raise TypeError("walk-forward output must be a pandas DataFrame")
    frame = output.copy()
    if isinstance(frame.index, pd.DatetimeIndex):
        frame.index = frame.index.tz_localize("UTC") if frame.index.tz is None else frame.index.tz_convert("UTC")
    frame = frame[~frame.index.duplicated(keep="first")]
    if columns is not None:
        missing = set(columns) - set(frame.columns)
        if missing:
            raise ValueError(f"walk-forward output missing columns: {sorted(missing)}")
        frame = frame[columns]
    return frame.astype(float)


def _fold_table(folds: Sequence[WalkForwardFold]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "fold_id": fold.fold_id,
                "train_start": fold.train_start,
                "train_end": fold.train_end,
                "test_start": fold.test_start,
                "test_end": fold.test_end,
                "train_bars": len(fold.train_index),
                "test_bars": len(fold.test_index),
                "validation_start": None if fold.validation_index is None or len(fold.validation_index) == 0 else fold.validation_index[0],
                "validation_end": None if fold.validation_index is None or len(fold.validation_index) == 0 else fold.validation_index[-1],
                "validation_bars": 0 if fold.validation_index is None else len(fold.validation_index),
                "warmup_start": None if len(fold.warmup_index) == 0 else fold.warmup_index[0],
                "warmup_end": None if len(fold.warmup_index) == 0 else fold.warmup_index[-1],
                "warmup_bars": len(fold.warmup_index),
                "label_horizon_start": None if len(fold.label_horizon_index) == 0 else fold.label_horizon_index[0],
                "label_horizon_end": None if len(fold.label_horizon_index) == 0 else fold.label_horizon_index[-1],
                "label_horizon_bars": len(fold.label_horizon_index),
                "purge_start": None if len(fold.purge_index) == 0 else fold.purge_index[0],
                "purge_end": None if len(fold.purge_index) == 0 else fold.purge_index[-1],
                "purge_bars": len(fold.purge_index),
                "embargo_start": None if len(fold.embargo_index) == 0 else fold.embargo_index[0],
                "embargo_end": None if len(fold.embargo_index) == 0 else fold.embargo_index[-1],
                "embargo_bars": len(fold.embargo_index),
                "cutoff_timestamp": fold.cutoff_timestamp,
                "account_policy": fold.account_policy,
            }
            for fold in folds
        ]
    )


def _sample_params(trial, param_ranges: Dict[str, Any]) -> Dict[str, Any]:
    return _optimization_suggest_params(trial, param_ranges)


def _looks_int(value: Any) -> bool:
    return isinstance(value, (int, np.integer)) or (isinstance(value, float) and float(value).is_integer())


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float, np.integer, np.floating))


def _trial_table(records: Sequence[WalkForwardTrialRecord]) -> pd.DataFrame:
    return pd.DataFrame([_trial_to_dict(record, include_fold_metrics=False) for record in records])


def _optuna_record_count(records: Sequence[WalkForwardTrialRecord]) -> int:
    return int(
        sum(
            record.pruned or record.selection_metadata.get("stage") in {"is_search", "sbb_search"}
            for record in records
        )
    )


def _trial_to_dict(record: WalkForwardTrialRecord, include_fold_metrics: bool = True) -> Dict[str, Any]:
    out = {
        "trial_id": record.trial_id,
        "params": record.params,
        "objective": record.objective,
        "mean_is_sharpe": record.mean_is_sharpe,
        "mean_oos_sharpe": record.mean_oos_sharpe,
        "mean_decay": record.mean_decay,
        "std_decay": record.std_decay,
        "pruned": record.pruned,
    }
    if include_fold_metrics:
        out["fold_metrics"] = record.fold_metrics
    if record.selection_metadata:
        out["selection_metadata"] = record.selection_metadata
        for key in (
            "temporal_score",
            "temporal_median",
            "temporal_q25",
            "temporal_mad",
            "temporal_count",
            "is_subperiod_count",
            "is_only_robust_score",
            "plateau_score",
            "schedule_fold_id",
            "study_id",
            "fold_seed",
            "outer_oos_used_for_selection",
        ):
            if key in record.selection_metadata:
                out[key] = record.selection_metadata[key]
    return out


def _close_map_from_data(data) -> Dict[str, pd.Series]:
    if isinstance(data, pd.DataFrame):
        if "close" not in data.columns:
            raise ValueError("walk-forward scoring requires a close column")
        return {"DEFAULT": _series_utc(data["close"])}
    if isinstance(data, dict):
        out: Dict[str, pd.Series] = {}
        for key, value in data.items():
            if isinstance(value, pd.DataFrame):
                if "close" not in value.columns:
                    raise ValueError(f"walk-forward scoring data[{key!r}] requires a close column")
                out[key] = _series_utc(value["close"])
            elif isinstance(value, pd.Series):
                out[key] = _series_utc(value)
            else:
                raise TypeError("walk-forward scoring dict values must be DataFrame or Series")
        if not out:
            raise ValueError("walk-forward scoring data dict is empty")
        return out
    raise TypeError("walk-forward scoring requires DataFrame or dict data")


def _series_utc(series: pd.Series) -> pd.Series:
    out = series.copy()
    if isinstance(out.index, pd.DatetimeIndex):
        out.index = out.index.tz_localize("UTC") if out.index.tz is None else out.index.tz_convert("UTC")
    return out[~out.index.duplicated(keep="first")].astype(float)


def _data_hash(data) -> str:
    try:
        if isinstance(data, pd.DataFrame):
            idx = validate_datetime(data.index)
            payload = {"kind": "frame", "rows": len(data), "start": str(idx[0]), "end": str(idx[-1]), "columns": list(data.columns)}
        elif isinstance(data, dict):
            payload = {"kind": "dict", "keys": sorted(data.keys())}
            spans = {}
            for key, value in data.items():
                if isinstance(value, (pd.DataFrame, pd.Series)):
                    idx = validate_datetime(value.index)
                    spans[key] = {"rows": len(value), "start": str(idx[0]), "end": str(idx[-1])}
            payload["spans"] = spans
        else:
            payload = {"kind": type(data).__name__}
        return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()
    except Exception:
        return "unavailable"


def _complete_data_hash(data) -> str:
    """Hash all timestamped values which can affect a prepared WFO replay."""
    digest = hashlib.sha256()

    def update(value, label: str) -> None:
        digest.update(label.encode("utf-8"))
        digest.update(type(value).__name__.encode("utf-8"))
        if isinstance(value, pd.DataFrame):
            digest.update(json.dumps([str(column) for column in value.columns]).encode("utf-8"))
            hashed = pd.util.hash_pandas_object(value, index=True, categorize=True)
            digest.update(np.ascontiguousarray(hashed.to_numpy(dtype=np.uint64)).tobytes())
        elif isinstance(value, pd.Series):
            digest.update(str(value.name).encode("utf-8"))
            hashed = pd.util.hash_pandas_object(value, index=True, categorize=True)
            digest.update(np.ascontiguousarray(hashed.to_numpy(dtype=np.uint64)).tobytes())
        elif isinstance(value, dict):
            for key in sorted(value, key=lambda item: str(item)):
                update(value[key], f"{label}.{key}")
        else:
            digest.update(json.dumps(value, sort_keys=True, default=str).encode("utf-8"))

    try:
        update(data, "market")
        return digest.hexdigest()
    except Exception:
        # Object-heavy research columns can be unhashable to pandas. Preserve a
        # deterministic fallback rather than permitting an identity-only cache.
        digest = hashlib.sha256()
        digest.update(_data_hash(data).encode("utf-8"))
        digest.update(repr(data).encode("utf-8"))
        return digest.hexdigest()


def _config_hash(config: WalkForwardConfig, *, strategy_rng: bool = False) -> str:
    payload = {
        "split_mode": str(config.split_mode),
        "split_frequency": config.split_frequency,
        "window_mode": config.window_mode,
        "train_window": config.train_window,
        "min_train_bars": config.min_train_bars,
        "min_test_bars": config.min_test_bars,
        "target_mode": config.target_mode,
        "optimization_mode": config.optimization_mode,
        "optimization_schedule": config.optimization_schedule,
        "fold_boundary_position_policy": config.fold_boundary_position_policy,
        "fold_account_policy": config.fold_account_policy,
        "calendar_contract": config.calendar_contract,
        "calendar_primary_symbol": config.calendar_primary_symbol,
        "calendar_missing_policy": config.calendar_missing_policy,
        "label_horizon_bars": config.label_horizon_bars,
        "purge_bars": config.purge_bars,
        "embargo_bars": config.embargo_bars,
        "warmup_policy": config.warmup_policy,
        "warmup_bars": config.warmup_bars,
        "intent_contract": config.intent_contract.metadata(),
        "strategy_lifecycle_policy": config.strategy_lifecycle_policy,
        "trusted_strategy_global": config.trusted_strategy_global,
        "proxy_validation_mode": config.proxy_validation_mode,
        "proxy_validation_top_fraction": config.proxy_validation_top_fraction,
        "proxy_min_spearman": config.proxy_min_spearman,
        "proxy_min_top_k_overlap": config.proxy_min_top_k_overlap,
        "proxy_max_winner_regret": config.proxy_max_winner_regret,
        "proxy_max_false_positive_rate": config.proxy_max_false_positive_rate,
        "optuna_trials": config.optuna_trials,
        "optuna_early_stopping": config.optuna_early_stopping,
        "random_seed": config.random_seed,
        "decay_lambda": config.decay_lambda,
        "decay_gamma": config.decay_gamma,
        "top_is_fraction": config.top_is_fraction,
        "top_is_k": config.top_is_k,
        "candidate_selection_metric": config.candidate_selection_metric,
        "candidate_decay_lambda": config.candidate_decay_lambda,
        "candidate_decay_gamma": config.candidate_decay_gamma,
        "sbb_samples": config.sbb_samples,
        "sbb_block_length": config.sbb_block_length,
        "sbb_decay_lambda": config.sbb_decay_lambda,
        "sbb_std_penalty": config.sbb_std_penalty,
        "sbb_simulation": config.sbb_simulation,
        "regime_count": config.regime_count,
        "regime_lookback": config.regime_lookback,
        "regime_weights": config.regime_weights,
        "stress_vol_multiplier": config.stress_vol_multiplier,
        "garch_p": config.garch_p,
        "garch_q": config.garch_q,
        "garch_dist": config.garch_dist,
        "garch_vol_multiplier": config.garch_vol_multiplier,
        "flat_top_fraction": config.flat_top_fraction,
        "flat_eps": config.flat_eps,
        "flat_min_samples": config.flat_min_samples,
        "flat_selector": config.flat_selector,
        "plateau_quantile": config.plateau_quantile,
        "plateau_median_weight": config.plateau_median_weight,
        "plateau_std_penalty": config.plateau_std_penalty,
        "plateau_size_bonus": config.plateau_size_bonus,
        "is_subperiods": config.is_subperiods,
        "q25_weight": config.q25_weight,
        "dispersion_penalty": config.dispersion_penalty,
        "temporal_weight": config.temporal_weight,
        "plateau_weight": config.plateau_weight,
        "use_bootstrap_penalty": config.use_bootstrap_penalty,
        "use_complexity_penalty": config.use_complexity_penalty,
        "scoring_backend": config.scoring_backend,
        "scoring_trading_days": config.scoring_trading_days,
        "min_trades_per_year": config.min_trades_per_year,
        "trade_penalty_factor": config.trade_penalty_factor,
        "use_numba": config.use_numba,
    }
    if config.mode5_calibration is not None:
        payload["mode5_calibration"] = config.mode5_calibration.identity
    invalid_intent = config.metadata.get("invalid_execution_intent_policy", "raise")
    if invalid_intent != "raise" and not strategy_rng:
        # Admission changes provenance, not the RNG of an otherwise valid call.
        payload["invalid_execution_intent_policy"] = invalid_intent
    financial_undefined = config.metadata.get("financial_undefined_is_policy", "raise")
    if financial_undefined != "raise" and not strategy_rng:
        payload["financial_undefined_is_policy"] = financial_undefined
    financial_oos = config.metadata.get("financial_undefined_oos_policy", "raise")
    if financial_oos != "raise" and not strategy_rng:
        payload["financial_undefined_oos_policy"] = financial_oos
    if config.sampler_config is not None or config.sampler_warm_start or config.parameter_constraints or config.result_constraints:
        payload["sampler_policy"] = {
            "config": None if config.sampler_config is None else config.sampler_config.metadata(),
            "warm_start": config.sampler_warm_start,
            "parameter_constraints": None if config.parameter_constraints is None else strategy_fingerprint(config.parameter_constraints),
            "result_constraints": None if config.result_constraints is None else strategy_fingerprint(config.result_constraints),
        }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()
