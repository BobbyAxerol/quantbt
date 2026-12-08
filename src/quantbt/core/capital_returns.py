"""Return sampling for close-target portfolios with no recapitalization."""

from __future__ import annotations

import numpy as np
import pandas as pd


POSITIVE_CAPITAL_PREFIX = "positive_capital_prefix_v1"


def capital_prefix_returns(equity: np.ndarray) -> np.ndarray:
    """Include the loss into insolvency and leave subsequent returns undefined."""
    out = np.full(equity.shape, np.nan, dtype=np.float64)
    if not len(equity) or equity[0] <= 0.0:
        return out
    nonpositive = equity <= 0.0
    first = int(nonpositive.argmax())
    end = first + 1 if nonpositive[first] else len(equity)
    out[0] = 0.0
    previous = equity[:end - 1]
    out[1:end] = (equity[1:end] - previous) / previous
    return out


def retain_capital_prefix_on_deficit(result, maintenance_ratio):
    """Project legacy event returns without dividing by exhausted capital."""
    if maintenance_ratio == 0.:
        values = result.equity.to_numpy(dtype=np.float64)
        if np.any(values <= 0.):
            result.returns = pd.Series(capital_prefix_returns(values), index=result.equity.index,
                                       name=result.returns.name)
            result.metadata["return_contract"] = POSITIVE_CAPITAL_PREFIX
    return result


def capital_return_sample_end(returns: np.ndarray) -> int:
    """Preserve the return cutoff even when the result is sliced for reporting."""
    if not len(returns):
        return 0
    unavailable = ~np.isfinite(returns)
    first = int(unavailable.argmax())
    return first if unavailable[first] else len(returns)


def capital_prefix_daily_returns(equity: pd.Series, returns: pd.Series) -> pd.Series:
    end = capital_return_sample_end(returns.to_numpy(dtype=np.float64))
    return equity.iloc[:end].resample("1D").last().ffill().pct_change().dropna()
