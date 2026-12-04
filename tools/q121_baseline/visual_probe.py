"""Snapshot existing plot behavior from retained synthetic account observations."""

from __future__ import annotations

import json
from pathlib import Path


def capture(capture_path: Path, output: Path) -> dict:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd
    from quantbt.core.results import BacktestResultV2

    data = json.loads(capture_path.read_text())
    control = next(row for row in data["observations"]["results"] if row["id"] == "ISS68-DAILY")
    equity = np.asarray(control["actual"]["equity"], dtype=float)
    index = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
    result = BacktestResultV2(
        equity=pd.Series(equity, index=index), returns=pd.Series(np.r_[0, equity[1:] / equity[:-1] - 1], index=index),
        positions=pd.DataFrame({"Position_S0": [0., 1., 1., 1.]}, index=index),
        closes=pd.DataFrame({"Close_S0": 100.}, index=index), fees=pd.Series(0., index=index),
        funding=pd.Series([0., 0., 3., 3.], index=index), symbols=["S0"], initial_capital=1000.,
    )
    output.mkdir(parents=True, exist_ok=False)
    before = result.equity.copy(deep=True)
    rows = []
    for theme, figsize in (("light", (7, 4)), ("dark", (14, 6))):
        result.quick_plot(theme=theme, figsize=figsize, scope="full")
        figure = plt.gcf()
        expected = 100 * (equity / equity[0] - 1)
        np.testing.assert_allclose(figure.axes[0].lines[0].get_ydata(), expected, rtol=0, atol=1e-12)
        path = output / f"existing-quick-plot-{theme}.png"
        figure.savefig(path, dpi=100)
        pixels = plt.imread(path)
        assert np.ptp(pixels[..., :3]) > .5
        rows.append({"theme": theme, "figsize": list(figsize), "filename": path.name,
                     "width_px": int(pixels.shape[1]), "height_px": int(pixels.shape[0]),
                     "artist_return_pct": expected.tolist(), "pixel_nonblank": True,
                     "numeric_artist_match": True, "layout_certification": "BASELINE_CAPTURE_ONLY_NOT_ALL_DOMAIN_QA"})
        plt.close(figure)
    pd.testing.assert_series_equal(before, result.equity)
    return {"schema": "quantbt.q121.visual_baseline.v1", "status": "EXISTING_PLOTS_CAPTURED",
            "source": "retained ISS68-DAILY synthetic account; no new execution or fabricated PnL",
            "plots": rows, "renderer_changed": False, "source_account_unchanged": True,
            "required_future_views": ["carry/debt/claims", "actual/projected hedge", "leg/task completion",
                                      "currency liquidity", "options settlement", "WFO R/Q", "APF contribution"],
            "limitations": ["legacy first-displayed-point return baseline", "no full domain panels",
                            "legacy tearsheet price attribution is not full ledger PnL",
                            "full layout/privacy/export qualification remains Q121-15/16"]}
