"""Account view from retained marks and the existing observed-drawdown law."""

import numpy as np

from ..metrics.reporting.drawdown import scan_ordered_mark_depth
from .domain_data import clock_ns, metadata_of, numeric, series_panel, unavailable, unit_for
from .domain_types import DomainSeries


def account_panels(result):
    import pandas as pd

    equity = getattr(result, "equity", None)
    if not isinstance(equity, pd.Series):
        return (unavailable("equity", "Observed account equity", "No retained account path; no implicit rerun"),
                unavailable("drawdown", "Observed account drawdown", "Account path unavailable", "fraction"))
    if equity.empty:
        return (unavailable("equity", "Observed account equity", "Empty retained account path"),
                unavailable("drawdown", "Observed account drawdown", "Empty retained account path", "fraction"))
    times, values, unit = clock_ns(equity.index), numeric(equity), unit_for(result)
    baseline = getattr(result, "initial_capital", None)
    facts = (("Baseline", str(baseline)), ("Baseline source", "initial_capital; not first retained mark"))
    panels = [series_panel("equity", "Observed account equity", unit,
        (DomainSeries("equity", "Observed equity", times, values, unit),), facts=facts)]
    if baseline is None or not np.isfinite(baseline) or baseline <= 0:
        panels.append(unavailable("drawdown", "Observed account drawdown",
                                  "Positive explicit initial capital required", "fraction"))
        return tuple(panels)
    finite = np.isfinite(values)
    if not finite.any():
        panels.append(unavailable("drawdown", "Observed account drawdown", "No valid marks", "fraction"))
        return tuple(panels)
    # Same observed-mark law as reporting.drawdown._scan, anchored before first fees.
    maximum = scan_ordered_mark_depth(np.r_[times[0], times[finite]], np.r_[baseline, values[finite]])
    peaks = np.maximum.accumulate(np.r_[baseline, np.where(finite, values, -np.inf)])[1:]
    depths = np.where(finite, 1. - values / peaks, np.nan)
    panels.append(series_panel("drawdown", "Observed account drawdown", "fraction",
        (DomainSeries("drawdown", "Observed drawdown", times, depths, "fraction", role="loss"),),
        facts=(("Maximum observed depth", str(maximum)), ("Baseline", str(baseline)))))
    return tuple(panels)


def scope_unavailable(result, scope):
    metadata = metadata_of(result)
    if scope not in {"auto", "full", "test", "oos"}:
        raise ValueError("scope must be auto, full, test, or oos")
    if "walk_forward" in metadata or metadata.get("report_scope", "full") not in {"full", "auto"}:
        return unavailable("wfo", "Walk-forward scope", "Canonical fold/scope-entry baseline handoff unavailable; "
                           "initial_capital on a sliced result is not an authoritative scope-entry baseline")
    if scope in {"test", "oos"}:
        raise ValueError("test/oos needs a canonical walk-forward scope handoff")
    return None
