"""AG-R004 (a): End-to-end QuantBTEndpoint.walk_forward clock `.freq` preservation.

Verifies:
  1. When the stitched OOS index matches the original market clock timestamp-by-timestamp
     (same instants, no gaps/shifts), `result.equity.index.freq` matches `direct.equity.index.freq`.
  2. When the market clock has a gap (missing interior bar, `freq=None`), the endpoint
     MUST NOT invent or attach a `.freq` to `result.equity.index`.
"""
from __future__ import annotations

import pandas as pd

from quantbt import QuantBTEndpoint
from tests.test_phase49a_walkforward_schedules import _bars, _constant_strategy


def _run_wfo(data: pd.DataFrame):
    ep = QuantBTEndpoint.walk_forward(
        strategy_class=_constant_strategy(),
        split_mode="2021-01-01",
        split_frequency="quarterly",
        window_mode="rolling",
        train_window="180D",
        target_mode="signal_notional",
        optimization_mode="mode_4_is_only_robust",
        optimization_schedule="per_fold_causal",
        optimization_config={
            "candidate_selection_metric": "is_only_robust",
            "top_is_fraction": 1.0,
            "flat_eps": 1.0,
            "flat_min_samples": 1,
            "is_subperiods": 2,
            "scoring_backend": "proxy",
        },
        optuna_trials=1,
        random_seed=41,
        initial_capital=20_000.0,
        leverage=1.0,
        alloc_per_trade=1_000.0,
        fee_rate=0.0005,
        slippage=0.0001,
        use_funding=False,
    )
    return ep.backtest(data=data, symbols=["BTC"], param_ranges={"side": [1]})


def test_wfo_identical_clock_preserves_freq_matches_direct():
    data = _bars()
    assert data.index.freq is not None
    result = _run_wfo(data)
    wf_result = result.metadata["walk_forward_result"]
    direct = QuantBTEndpoint.signal_notional(
        initial_capital=20_000.0,
        leverage=1.0,
        alloc_per_trade=1_000.0,
        fee_rate=0.0005,
        slippage=0.0001,
        use_funding=False,
    ).backtest(data=data, signal=wf_result.oos_output, symbols=["BTC"])
    assert result.equity.index.freq == direct.equity.index.freq == data.index.freq
    pd.testing.assert_series_equal(result.equity, direct.equity)


def test_wfo_gapped_clock_negative_control_keeps_freq_none():
    data = _bars()
    gapped = data.drop(data.index[len(data) // 2])
    assert gapped.index.freq is None
    result = _run_wfo(gapped)
    assert result.equity.index.freq is None
