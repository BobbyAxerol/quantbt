"""Public synthetic account and canonical domain exports; no private inputs."""

from pathlib import Path

import numpy as np
import pandas as pd

from quantbt import QuantBTEndpoint


def example(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    index = pd.date_range("2025-01-01", periods=128, freq="h", tz="UTC")
    close = 100. + np.sin(np.arange(len(index)) / 9.) * 3.
    data = pd.DataFrame(dict(open=close, high=close + 1., low=close - 1.,
                            close=close, volume=10_000.), index=index)
    signal = pd.Series(np.where(np.arange(len(index)) % 32 < 16, 1., -1.), index=index)
    endpoint = QuantBTEndpoint.pct_equity(initial_capital=20_000., leverage=1.,
        alloc_per_trade=.1, fee=.0008, fee_rate=.0004, target_runtime="rust", report_level="audit")
    result = endpoint.backtest(data=data, signal=signal, symbols=["SYNTHETIC"])
    financial_before = result.equity.copy(deep=True)
    figures = []
    for theme in ("light", "dark"):
        figures.append(endpoint.quick_plot(view="canonical", preset="target", theme=theme,
            figsize=(14, 9), export=output / f"target-{theme}.png"))
    for extension in ("svg", "pdf"):
        figures.append(result.quick_plot(view="canonical", preset="account", theme="light",
            export=output / f"account.{extension}"))
    pd.testing.assert_series_equal(result.equity, financial_before, check_exact=True)
    return result, figures


if __name__ == "__main__":
    import sys

    example(sys.argv[1])
