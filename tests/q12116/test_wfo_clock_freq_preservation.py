"""AG-R004 (a): End-to-end QuantBTEndpoint.walk_forward clock `.freq` preservation.

Verifies:
  1. When the stitched OOS index matches the original market clock timestamp-by-timestamp
     (same instants, no gaps/shifts), `result.equity.index.freq` matches `direct.equity.index.freq`.
  2. When the market clock has a gap (missing interior bar, `freq=None`), the endpoint
     MUST NOT invent or attach a `.freq` to `result.equity.index`.
"""
from __future__ import annotations

import pandas as pd
import pytest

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


def test_wfo_same_length_shifted_clock_does_not_inherit_freq(monkeypatch):
    from quantbt.walkforward import WalkForwardEngine

    data = _bars()
    assert data.index.freq is not None
    orig_run = WalkForwardEngine.run

    def _shifted_run(self, *args, **kwargs):
        wf_res = orig_run(self, *args, **kwargs)
        stitched = wf_res.oos_output
        values = stitched.index.to_numpy().copy()
        mid = len(values) // 2
        values[mid] = values[mid] + pd.Timedelta(hours=1).to_timedelta64()
        shifted = pd.DatetimeIndex(values, tz=stitched.index.tz)
        assert len(shifted) == len(data.index)
        assert shifted.freq is None
        assert not data.index.equals(shifted)
        wf_res.oos_output = stitched.set_axis(shifted)
        return wf_res

    monkeypatch.setattr(WalkForwardEngine, "run", _shifted_run)
    with pytest.raises(ValueError, match="Exact mismatch"):
        _run_wfo(data)


def test_wfo_different_timezone_same_instants_does_not_overwrite_tz_or_freq(monkeypatch):
    import quantbt.walkforward as wf_mod
    from quantbt.walkforward import WalkForwardEngine

    data = _bars()
    assert data.index.freq is not None
    other_tz = "America/New_York" if str(data.index.tz) == "UTC" else "UTC"
    orig_run = WalkForwardEngine.run
    orig_align = wf_mod._align_data_to_datetime_index
    seen = []

    def _tz_run(self, *args, **kwargs):
        wf_res = orig_run(self, *args, **kwargs)
        stitched = wf_res.oos_output
        reindexed = pd.DatetimeIndex(stitched.index.tz_convert(other_tz).to_numpy(), tz=other_tz)
        assert reindexed.freq is None
        assert stitched.index.tz != reindexed.tz
        wf_res.oos_output = stitched.set_axis(reindexed)
        return wf_res

    def _spy_align(d, dt_idx, *args, **kwargs):
        seen.append(dt_idx)
        return orig_align(d, dt_idx, *args, **kwargs)

    monkeypatch.setattr(WalkForwardEngine, "run", _tz_run)
    monkeypatch.setattr(wf_mod, "_align_data_to_datetime_index", _spy_align)
    result = _run_wfo(data)
    assert len(seen) >= 1
    assert str(seen[-1].tz) == other_tz
    assert seen[-1].freq is None
    assert result.equity.index.freq is None
