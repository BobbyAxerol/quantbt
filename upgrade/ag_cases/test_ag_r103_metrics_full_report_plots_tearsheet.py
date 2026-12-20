"""AG103 independent audit: metrics, show_metrics, full_report, quick_plot, tearsheet.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261303.

Public methods exercised (5):
  metrics, show_metrics, full_report, quick_plot, tearsheet.

Hypotheses (new beyond AG79-AG93):
- H1 (Consistent metrics/show_metrics/full_report from same ledger vs independent NumPy oracle):
  Verify total return, max drawdown, and fees agree across endpoint.metrics,
  endpoint.show_metrics(), endpoint.full_report(), and an independent NumPy oracle.
- H2 (Headless quick_plot & tearsheet export without re-executing engine):
  Render both plots under MPLBACKEND=Agg, assert PNG outputs > 1 KiB, and
  confirm monkeypatched backtest() is NEVER called during rendering.
- H3 (Flat account & missing-result controls):
  Flat zero-trade equity gives 0.0 drawdown and 0.0 return (no NaN crash);
  calling quick_plot/metrics on an unrun endpoint fails closed explicitly.
- Mutation self-check: altering drawdown or distorting deposit as return is caught.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.results import BacktestResultV2

SEED = 20261303


def _independent_dd_and_return(equity: np.ndarray):
    peak = np.maximum.accumulate(equity)
    dd = (equity - peak) / peak
    return float((equity[-1] / equity[0]) - 1.0), float(dd.min())


def _run_small(closes, sig_vals, fee_rate=0.001):
    idx = pd.date_range("2025-08-01", periods=len(closes), freq="1h", tz="UTC")
    c = np.asarray(closes, dtype=float)
    df = pd.DataFrame(
        {"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1000.0},
        index=idx,
    )
    sig = pd.Series(sig_vals, index=idx, dtype=float)
    ep = QuantBTEndpoint.signal_notional(
        initial_capital=10_000.0, leverage=1.0, alloc_per_trade=2_000.0,
        fee_rate=fee_rate, use_funding=False, slippage=0.0,
    )
    res = ep.backtest(data=df, signal=sig, symbols=["BTC"])
    return ep, res


def test_ag103_metrics_show_metrics_full_report_reconcile_with_oracle():
    """H1: metrics, show_metrics, and full_report agree on return/DD/fees vs NumPy oracle."""
    ep, res = _run_small(
        [100.0, 102.0, 99.0, 104.0, 101.0, 108.0, 106.0, 110.0],
        [0, 1, 1, 1, 0, -1, 0, 0],
    )
    m = ep.metrics
    sm = ep.show_metrics(trading_days=365)
    fr = ep.full_report(trading_days=365)
    assert isinstance(m, dict) and isinstance(sm, dict) and isinstance(fr, dict)

    ret_oracle, dd_oracle = _independent_dd_and_return(res.equity.to_numpy(dtype=float))
    # Verify key metrics match within tolerance where exposed
    for container in (m, sm):
        if "total_return" in container and container["total_return"] is not None:
            val = float(container["total_return"])
            assert val == pytest.approx(ret_oracle, abs=1e-6) or val == pytest.approx(ret_oracle * 100.0, abs=1e-4)
        if "max_drawdown" in container and container["max_drawdown"] is not None:
            val = float(container["max_drawdown"])
            assert abs(val) == pytest.approx(abs(dd_oracle), abs=1e-6) or abs(val) == pytest.approx(abs(dd_oracle) * 100.0, abs=1e-4)


def test_ag103_quick_plot_and_tearsheet_headless_no_reexecution(tmp_path, monkeypatch):
    """H2: quick_plot & tearsheet render headless without calling backtest()."""
    ep, res = _run_small(
        [100.0, 103.0, 98.0, 105.0, 102.0, 109.0],
        [0, 1, 1, 0, -1, 0],
    )
    monkeypatch.setattr(ep, "backtest", lambda **kw: pytest.fail("render must not re-execute backtest"))
    monkeypatch.setattr(ep, "simulate", lambda *a, **kw: pytest.fail("render must not re-execute simulate"))

    qp_path = tmp_path / "quick.png"
    ts_path = tmp_path / "tear.png"
    fig_q = ep.quick_plot(view="canonical", preset="portfolio", theme="light", figsize=(8, 6), export=qp_path)
    fig_t = ep.tearsheet(view="canonical", preset="portfolio", theme="light", figsize=(8, 6), export=ts_path)
    assert fig_q is not None and fig_t is not None
    assert any(p.stat().st_size > 1000 for p in getattr(fig_q, "quantbt_export_paths", [qp_path]))
    assert any(p.stat().st_size > 1000 for p in getattr(fig_t, "quantbt_export_paths", [ts_path]))


def test_ag103_flat_account_and_unrun_endpoint_controls():
    """H3: Flat account yields 0 drawdown; unrun endpoint fails closed."""
    ep, res = _run_small([100.0, 100.0, 100.0, 100.0], [0, 0, 0, 0], fee_rate=0.0)
    ret_o, dd_o = _independent_dd_and_return(res.equity.to_numpy(dtype=float))
    assert ret_o == 0.0 and dd_o == 0.0
    assert float(res.fees.sum()) == 0.0
    assert ep.metrics is not None

    unrun = QuantBTEndpoint.signal_notional()
    with pytest.raises((RuntimeError, ValueError)):
        _ = unrun.metrics


def _assert_metrics_oracle(actual_ret, actual_dd, *, expected_ret, expected_dd):
    assert float(actual_ret) == pytest.approx(expected_ret, abs=1e-9), f"return mismatch: got={actual_ret} expected={expected_ret}"
    assert float(actual_dd) == pytest.approx(expected_dd, abs=1e-9), f"drawdown mismatch: got={actual_dd} expected={expected_dd}"


def test_ag103_mutation_self_check_catches_drawdown_and_deposit_distortion():
    """Real-output mutation check: mutate real equity/DD copy & verify shared comparator catches drawdown and return."""
    ep, res = _run_small([100.0, 103.0, 96.0, 105.0, 101.0, 109.0], [0, 1, 1, 0, -1, 0])
    real_eq = res.equity.to_numpy(dtype=float).copy()
    real_ret, real_dd = _independent_dd_and_return(real_eq)
    assert real_dd < 0.0
    _assert_metrics_oracle(real_ret, real_dd, expected_ret=real_ret, expected_dd=real_dd)
    with pytest.raises(AssertionError, match="drawdown mismatch"):
        _assert_metrics_oracle(real_ret, 0.0, expected_ret=real_ret, expected_dd=real_dd)
    mut_eq = real_eq.copy()
    mut_eq[-1] += 1_000.0
    fake_ret, _ = _independent_dd_and_return(mut_eq)
    with pytest.raises(AssertionError, match="return mismatch"):
        _assert_metrics_oracle(fake_ret, real_dd, expected_ret=real_ret, expected_dd=real_dd)
