"""
quantbt.core.types
------------------
Shared dataclasses.  BacktestResult is the single output contract used by
metrics, viz, and optimizer modules — nothing downstream imports BacktestEngine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .capital_returns import POSITIVE_CAPITAL_PREFIX, capital_prefix_daily_returns


@dataclass
class BacktestResult:
    """
    Immutable output of a single backtest run.

    Attributes
    ----------
    equity        Equity curve indexed by DatetimeIndex (UTC).
    returns       Bar-frequency net return series.
    positions     DataFrame, one column per symbol, target units per bar.
    closes        DataFrame, one column per symbol, close prices.
    symbols       Ordered list of symbol names.
    initial_capital
    leverage
    liquidated    True if the account was margin-called.
    liquidation_bar   Integer bar index of liquidation, -1 if none.
    metadata      Arbitrary dict for storing run parameters.
    """

    equity:             pd.Series
    returns:            pd.Series
    positions:          pd.DataFrame
    closes:             pd.DataFrame
    symbols:            List[str]
    initial_capital:    float
    leverage:           float
    liquidated:         bool                    = False
    liquidation_bar:    int                     = -1
    metadata:           Dict                    = field(default_factory=dict)

    def research_report(self, *, access, source_ref, **options):
        """Read original WFO evidence without rerunning this result."""
        from ..diagnostics import ResearchDecisionReport

        return ResearchDecisionReport.from_result(self, access=access, source_ref=source_ref, **options)

    # ── computed on first access ──────────────────────────────────────────
    @property
    def drawdown(self) -> pd.Series:
        """Drawdown series as a positive fraction (0 = at peak, 1 = 100% loss)."""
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
        """Plot cumulative return and drawdown for this result."""
        if view is not None or preset is not None or export is not None:
            from ..viz.domain_api import plot_domain_result
            return plot_domain_result(self, view=view, preset=preset, export=export, reporting=reporting,
                                      scope=scope, theme=theme, figsize=figsize)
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
                raise ValueError("domain comparisons require canonical baseline data")
            from ..viz.domain_api import plot_domain_result
            return plot_domain_result(self, view=view, preset=preset, export=export,
                                      scope=scope, theme=theme, figsize=figsize or (14, 9))
        from ..viz import tearsheet

        options = {} if figsize is None else {"figsize": figsize}
        return tearsheet(self, theme=theme, benchmark=benchmark, scope=scope, **options)


# Bind the result before metrics.__init__ imports performance's result type.
from ..metrics.work_capture import observe_metric_call

BacktestResult.full_report = observe_metric_call(
    source="BacktestResult.full_report", operation="report_request",
)(BacktestResult.full_report)
