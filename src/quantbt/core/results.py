"""
quantbt.core.results
--------------------
Richer result contract for upgraded backends.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Sequence

import numpy as np
import pandas as pd

from ..metrics.work_capture import observe_metric_call
from .capital_returns import POSITIVE_CAPITAL_PREFIX, capital_prefix_daily_returns
from .orders import Fill, OrderIntent, Trade
from .types import BacktestResult


@dataclass
class BacktestResultV2:
    equity: pd.Series
    returns: pd.Series
    positions: pd.DataFrame
    closes: pd.DataFrame
    symbols: List[str]
    initial_capital: float
    leverage: float = 1.0
    liquidated: bool = False
    liquidation_bar: int = -1
    orders: Sequence[OrderIntent] = field(default_factory=tuple)
    fills: Sequence[Fill] = field(default_factory=tuple)
    trades: Sequence[Trade] = field(default_factory=tuple)
    fees: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    funding: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    margin: pd.DataFrame = field(default_factory=pd.DataFrame)
    diagnostics: pd.DataFrame = field(default_factory=pd.DataFrame)
    metadata: Dict = field(default_factory=dict)

    def research_report(self, *, access, source_ref, **options):
        """Read original WFO evidence without rerunning this result."""
        from ..diagnostics import ResearchDecisionReport

        return ResearchDecisionReport.from_result(self, access=access, source_ref=source_ref, **options)

    def __post_init__(self) -> None:
        if self.initial_capital <= 0.0:
            raise ValueError("initial_capital must be > 0")
        if self.leverage <= 0.0:
            raise ValueError("leverage must be > 0")
        if not isinstance(self.equity.index, pd.DatetimeIndex):
            raise ValueError("equity must be indexed by DatetimeIndex")
        if len(self.returns) != len(self.equity):
            raise ValueError("returns must have the same length as equity")
        if len(self.positions) != len(self.equity):
            raise ValueError("positions must have the same length as equity")
        if len(self.closes) != len(self.equity):
            raise ValueError("closes must have the same length as equity")

    @property
    def drawdown(self) -> pd.Series:
        peak = self.equity.cummax()
        return (peak - self.equity) / peak.replace(0, np.nan)

    @property
    def daily_equity(self) -> pd.Series:
        return self.equity.resample("1D").last().ffill().dropna()

    @property
    def daily_returns(self) -> pd.Series:
        if self.metadata.get("return_contract") == POSITIVE_CAPITAL_PREFIX:
            return capital_prefix_daily_returns(self.equity, self.returns)
        return self.daily_equity.pct_change().dropna()

    @observe_metric_call(source="BacktestResultV2.full_report", operation="report_request")
    def full_report(self, trading_days: int = 365, scope: str = "auto", *, reporting=None) -> Dict:
        """Return the standard QuantBT metrics dictionary for this result."""
        if reporting is not None:
            from ..metrics.reporting.public import reporting_metadata
            return reporting_metadata(self, reporting, scope=scope)
        from .scopes import scoped_result
        from ..metrics.performance import full_report

        return full_report(scoped_result(self, scope=scope), trading_days=trading_days)

    def show_metrics(self, trading_days: int = 365, scope: str = "auto", *, reporting=None) -> Dict:
        """Print a legacy-style metrics report and return the metrics dict."""
        if reporting is not None:
            from ..metrics.reporting.public import format_reporting_report
            report = self.full_report(scope=scope, reporting=reporting)
            print(format_reporting_report(report))
            return report
        from ..endpoint import format_metrics_report

        report = self.full_report(trading_days=trading_days, scope=scope)
        print(format_metrics_report(report))
        return report

    def quick_plot(self, theme: str = "dark", figsize: tuple = (14, 6), scope: str = "auto", *, reporting=None,
                   view=None, preset=None, export=None):
        """Plot this completed result; canonical domain views return a Figure."""
        if view is not None or preset is not None or export is not None:
            from ..viz.domain_api import plot_domain_result
            return plot_domain_result(self,view=view,preset=preset,export=export,reporting=reporting,
                scope=scope,theme=theme,figsize=figsize)
        if reporting is not None:
            from ..metrics.reporting.public import plot_completed_report
            return plot_completed_report(self, reporting, scope=scope, theme=theme, figsize=figsize)
        from ..viz import quick_plot

        return quick_plot(self, theme=theme, figsize=figsize, scope=scope)

    def tearsheet(self, theme: str = "dark", benchmark=None, scope: str = "auto", *,
                  view=None, preset=None, export=None, figsize=None):
        """Render the QuantBT tearsheet for this result."""
        if view is not None or preset is not None or export is not None:
            if benchmark is not None:
                raise ValueError("domain comparisons require canonical baseline data, not an unqualified benchmark Series")
            from ..viz.domain_api import plot_domain_result
            return plot_domain_result(self,view=view,preset=preset,export=export,
                scope=scope,theme=theme,figsize=figsize or (14,9))
        from ..viz import tearsheet

        options = {} if figsize is None else {"figsize":figsize}
        return tearsheet(self, theme=theme, benchmark=benchmark, scope=scope,**options)

    @classmethod
    def from_legacy(cls, result: BacktestResult) -> "BacktestResultV2":
        return cls(
            equity=result.equity.copy(),
            returns=result.returns.copy(),
            positions=result.positions.copy(),
            closes=result.closes.copy(),
            symbols=list(result.symbols),
            initial_capital=float(result.initial_capital),
            leverage=float(result.leverage),
            liquidated=bool(result.liquidated),
            liquidation_bar=int(result.liquidation_bar),
            metadata=dict(result.metadata),
        )

    def to_legacy(self) -> BacktestResult:
        return BacktestResult(
            equity=self.equity.copy(),
            returns=self.returns.copy(),
            positions=self.positions.copy(),
            closes=self.closes.copy(),
            symbols=list(self.symbols),
            initial_capital=float(self.initial_capital),
            leverage=float(self.leverage),
            liquidated=bool(self.liquidated),
            liquidation_bar=int(self.liquidation_bar),
            metadata=dict(self.metadata),
        )


@dataclass(frozen=True, slots=True)
class BacktestScalarScoreResult:
    """Low-retention score returned by prepared vectorized backends.

    The backend computes these metrics from the same accounting arrays and the
    same :func:`compute_performance_metrics` contract used by public reports,
    then releases the paths instead of materializing pandas report objects.
    This result is intentionally sufficient for optimizer/WFO scoring only.
    """

    final_equity: float
    final_positions: np.ndarray
    metrics: Mapping[str, float]
    liquidated: bool = False
    liquidation_bar: int = -1
    metadata: Mapping[str, object] = field(default_factory=dict)

    def research_report(self, *, access, source_ref, **options):
        """Read retained WFO evidence; missing score-only evidence is explicit."""
        from ..diagnostics import ResearchDecisionReport

        return ResearchDecisionReport.from_result(self, access=access, source_ref=source_ref, **options)

    @observe_metric_call(source="BacktestScalarScoreResult.full_report", operation="report_read")
    def full_report(self, trading_days: int = 365, scope: str = "auto", *, reporting=None) -> Dict:
        """Return the immutable report captured by the score execution."""
        if reporting is not None:
            from ..metrics.reporting.public import reporting_metadata
            return reporting_metadata(self, reporting, scope=scope)
        if str(scope).lower().strip() not in {"auto", "full"}:
            raise ValueError("BacktestScalarScoreResult supports scope='auto' or scope='full'")
        recorded_days = int(self.metadata.get("trading_days", trading_days))
        if int(trading_days) != recorded_days:
            raise ValueError(
                "scalar score metrics were computed with trading_days="
                f"{recorded_days}; rerun the score to use trading_days={int(trading_days)}"
            )
        return dict(self.metrics)


@dataclass(frozen=True)
class NativeAccountingArrays:
    """Accounting paths with UTC epoch-nanosecond timestamps.

    ``datetime_index`` reconstructs a UTC-aware clock, not local wall time.
    Naive result clocks require the reporting convention ``naive_timezone='UTC'``.
    """

    timestamps: np.ndarray
    equity: np.ndarray
    returns: np.ndarray
    positions: np.ndarray
    fees: np.ndarray
    funding: np.ndarray
    initial_margin: np.ndarray
    maintenance_margin: np.ndarray
    symbols: tuple[str, ...]
    initial_capital: float
    leverage: float = 1.0
    liquidated: bool = False
    liquidation_bar: int = -1

    @classmethod
    def from_result(
        cls, result: BacktestResultV2, *, naive_timezone: str | None = None,
    ) -> "NativeAccountingArrays":
        index = result.equity.index
        if not isinstance(index, pd.DatetimeIndex):
            raise ValueError("accounting timestamps require an explicit DatetimeIndex")
        if len(index) == 0 or index.hasnans:
            raise ValueError("accounting timestamps must be nonempty and contain no NaT")
        if naive_timezone not in {None, "UTC"}:
            raise ValueError("only explicit naive_timezone='UTC' is supported")
        if index.tz is None:
            if naive_timezone != "UTC":
                raise ValueError("naive timestamps require explicit naive_timezone='UTC'")
            index = index.tz_localize("UTC")
        # as_unit checks overflow instead of reinterpreting resolution-dependent integers.
        index = index.tz_convert("UTC").as_unit("ns")
        timestamps = index.asi8
        if not bool(np.all(timestamps[1:] > timestamps[:-1])):
            if not index.is_unique:
                raise ValueError("accounting timestamps contain duplicate timestamps")
            raise ValueError("accounting timestamps must be strictly increasing")
        position_cols = [f"Position_{symbol}" for symbol in result.symbols]
        return cls(
            timestamps=timestamps.copy(),
            equity=result.equity.to_numpy(dtype=np.float64, copy=True),
            returns=result.returns.to_numpy(dtype=np.float64, copy=True),
            positions=result.positions[position_cols].to_numpy(dtype=np.float64, copy=True),
            fees=result.fees.to_numpy(dtype=np.float64, copy=True),
            funding=result.funding.to_numpy(dtype=np.float64, copy=True),
            initial_margin=result.margin.get("initial_margin", pd.Series(0.0, index=result.equity.index)).to_numpy(
                dtype=np.float64,
                copy=True,
            ),
            maintenance_margin=result.margin.get(
                "maintenance_margin",
                pd.Series(0.0, index=result.equity.index),
            ).to_numpy(dtype=np.float64, copy=True),
            symbols=tuple(result.symbols),
            initial_capital=float(result.initial_capital),
            leverage=float(result.leverage),
            liquidated=bool(result.liquidated),
            liquidation_bar=int(result.liquidation_bar),
        )

    @property
    def datetime_index(self) -> pd.DatetimeIndex:
        return pd.DatetimeIndex(pd.to_datetime(self.timestamps, unit="ns", utc=True))


@dataclass(frozen=True)
class NativeEventScoreResult:
    accounting: NativeAccountingArrays
    final_positions: np.ndarray
    fill_count: int
    rejection_count: int
    cancellation_count: int
    liquidated: bool
    liquidation_bar: int
    metrics: Mapping[str, float]
    metadata: Mapping[str, object] = field(default_factory=dict)

    def research_report(self, *, access, source_ref, **options):
        """Read retained WFO evidence without account or callback execution."""
        from ..diagnostics import ResearchDecisionReport

        return ResearchDecisionReport.from_result(self, access=access, source_ref=source_ref, **options)

    @property
    def equity(self) -> np.ndarray:
        return self.accounting.equity

    @property
    def returns(self) -> np.ndarray:
        return self.accounting.returns

    @property
    def positions(self) -> np.ndarray:
        return self.accounting.positions

    @property
    def fees(self) -> np.ndarray:
        return self.accounting.fees

    @property
    def funding(self) -> np.ndarray:
        return self.accounting.funding

    @property
    def initial_margin(self) -> np.ndarray:
        return self.accounting.initial_margin

    @property
    def maintenance_margin(self) -> np.ndarray:
        return self.accounting.maintenance_margin

    @observe_metric_call(source="NativeEventScoreResult.full_report", operation="report_request")
    def full_report(self, trading_days: int = 365, scope: str = "auto", *, reporting=None) -> Dict:
        if reporting is not None:
            from ..metrics.reporting.public import reporting_metadata
            return reporting_metadata(self, reporting, scope=scope)
        if str(scope).lower().strip() not in {"auto", "full"}:
            raise ValueError("NativeEventScoreResult supports scope='auto' or scope='full'")

        from ..metrics.performance import compute_performance_metrics

        return compute_performance_metrics(
            timestamps=self.accounting.datetime_index,
            equity=self.accounting.equity,
            returns=self.accounting.returns,
            positions=self.accounting.positions,
            symbols=self.accounting.symbols,
            initial_capital=float(self.accounting.initial_capital),
            liquidated=bool(self.liquidated),
            trading_days=trading_days,
        )


@dataclass(frozen=True, slots=True)
class NativeEventScalarScoreResult:
    """Low-retention score contract for prepared native-event optimization.

    Unlike :class:`NativeEventScoreResult`, this result does not retain an
    equity, position, fee, funding, or margin path.  The reactive session
    computes the same report metrics online and keeps only scalar accounting
    state.  Public audit runs and the compatibility ``score()`` contract keep
    using ``NativeEventScoreResult`` with ndarray accounting.
    """

    final_equity: float
    final_positions: np.ndarray
    fill_count: int
    rejection_count: int
    cancellation_count: int
    liquidated: bool
    liquidation_bar: int
    metrics: Mapping[str, float]
    metadata: Mapping[str, object] = field(default_factory=dict)

    def research_report(self, *, access, source_ref, **options):
        """Read retained WFO evidence; never invent discarded path data."""
        from ..diagnostics import ResearchDecisionReport

        return ResearchDecisionReport.from_result(self, access=access, source_ref=source_ref, **options)

    def _lifecycle_counter(self, name: str, default: int = 0) -> int:
        counters = self.metadata.get("lifecycle_counters", {})
        return int(counters.get(name, default)) if isinstance(counters, Mapping) else int(default)

    @property
    def event_count(self) -> int:
        """Number of lifecycle events emitted by the scalar run."""

        return self._lifecycle_counter("event_count")

    @property
    def rejected_count(self) -> int:
        """Number of rejected commands in the scalar run."""

        return int(self.rejection_count)

    @property
    def canceled_count(self) -> int:
        """Number of canceled commands in the scalar run."""

        return int(self.cancellation_count)

    @property
    def max_initial_margin(self) -> float:
        return float(self.metrics.get("max_initial_margin", 0.0))

    @property
    def max_maintenance_margin(self) -> float:
        return float(self.metrics.get("max_maintenance_margin", 0.0))

    @property
    def total_fee(self) -> float:
        return float(self.metadata.get("total_fee", 0.0))

    @property
    def total_turnover(self) -> float:
        return float(self.metadata.get("total_turnover", 0.0))

    @observe_metric_call(source="NativeEventScalarScoreResult.full_report", operation="report_read")
    def full_report(self, trading_days: int = 365, scope: str = "auto", *, reporting=None) -> Dict:
        """Return the online report captured for this score run.

        A scalar score has no path from which to recompute a different
        annualization convention.  Callers requesting a different
        ``trading_days`` value must rerun the score with that value.
        """
        if reporting is not None:
            from ..metrics.reporting.public import reporting_metadata
            return reporting_metadata(self, reporting, scope=scope)
        if str(scope).lower().strip() not in {"auto", "full"}:
            raise ValueError("NativeEventScalarScoreResult supports scope='auto' or scope='full'")
        recorded_days = int(self.metadata.get("trading_days", trading_days))
        if int(trading_days) != recorded_days:
            raise ValueError(
                "scalar score metrics were computed with trading_days="
                f"{recorded_days}; rerun the score to use trading_days={int(trading_days)}"
            )
        return dict(self.metrics)


@dataclass
class OptionBacktestResult(BacktestResultV2):
    """
    Backtest result contract for native option simulations.

    It intentionally remains a `BacktestResultV2` so existing report helpers
    keep working, while exposing option-domain audit tables explicitly.
    """

    fills_report: pd.DataFrame = field(default_factory=pd.DataFrame)
    packages_report: pd.DataFrame = field(default_factory=pd.DataFrame)
    cash_report: pd.DataFrame = field(default_factory=pd.DataFrame)
    marks_report: pd.DataFrame = field(default_factory=pd.DataFrame)
    greeks_report: pd.DataFrame = field(default_factory=pd.DataFrame)
    settlements_report: pd.DataFrame = field(default_factory=pd.DataFrame)
    margin_report: pd.DataFrame = field(default_factory=pd.DataFrame)
    attribution_report: pd.DataFrame = field(default_factory=pd.DataFrame)
    hedge_report: pd.DataFrame = field(default_factory=pd.DataFrame)
    option_equity: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    combined_equity: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    combined_returns: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    run_manifest: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        super().__post_init__()
        self.metadata.setdefault("fills_report", self.fills_report)
        self.metadata.setdefault("packages_report", self.packages_report)
        self.metadata.setdefault("cash_report", self.cash_report)
        self.metadata.setdefault("marks_report", self.marks_report)
        self.metadata.setdefault("greeks_report", self.greeks_report)
        self.metadata.setdefault("settlements_report", self.settlements_report)
        self.metadata.setdefault("margin_report", self.margin_report)
        self.metadata.setdefault("attribution_report", self.attribution_report)
        self.metadata.setdefault("hedge_report", self.hedge_report)
        self.metadata.setdefault("option_equity", self.option_equity)
        self.metadata.setdefault("combined_equity", self.combined_equity)
        self.metadata.setdefault("combined_returns", self.combined_returns)
        self.metadata.setdefault("run_manifest", self.run_manifest)
