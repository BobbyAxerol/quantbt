"""AG-R004 (b): nautilus_diagnostics reads requested_generic_fees.one_way_fee_rate fallback."""
from __future__ import annotations

import numpy as np
import pandas as pd

from quantbt.core.results import BacktestResultV2
from quantbt.reporting.nautilus_diagnostics import build_nautilus_pct_equity_diagnostic


def _make_result(*, fee_rate, requested_one_way):
    idx = pd.date_range("2026-01-01", periods=4, freq="1h", tz="UTC")
    data = pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "volume": 10.0}, index=idx)
    sig = pd.Series([0.0, 1.0, 1.0, 0.0], index=idx)
    equity = pd.Series(np.full(4, 10_000.0), index=idx)
    returns = pd.Series(np.zeros(4), index=idx)
    positions = pd.DataFrame({"BTC": np.zeros(4)}, index=idx)
    meta = {
        "sizing_mode": "pct_equity",
        "orders_count": 2,
        "fills_count": 2,
        "fee_rate": fee_rate,
        "run_config": {
            "requested_execution": {"legacy_slippage_rate": 0.0},
            "requested_generic_fees": {"one_way_fee_rate": requested_one_way},
        },
    }
    res = BacktestResultV2(
        equity=equity, returns=returns, positions=positions, trades=[],
        closes=pd.DataFrame({"BTC": np.full(4, 100.0)}, index=idx),
        symbols=["BTC"],
        initial_capital=10_000.0, metadata=meta,
    )
    return res, data, sig


def test_fee_convention_uses_requested_generic_fees_when_fee_rate_is_none():
    res, data, sig = _make_result(fee_rate=None, requested_one_way=0.0005)
    aligned = build_nautilus_pct_equity_diagnostic(
        res, data=data, signal=sig, native_fee_one_way=0.0005, native_slippage=0.0, native_use_funding=False,
    )
    assert aligned["checks"]["fee_convention_matches_native"] is True

    mismatch = build_nautilus_pct_equity_diagnostic(
        res, data=data, signal=sig, native_fee_one_way=0.001, native_slippage=0.0, native_use_funding=False,
    )
    assert mismatch["checks"]["fee_convention_matches_native"] is False


def test_explicit_metadata_fee_rate_takes_precedence():
    res, data, sig = _make_result(fee_rate=0.0004, requested_one_way=0.0009)
    out = build_nautilus_pct_equity_diagnostic(
        res, data=data, signal=sig, native_fee_one_way=0.0004, native_slippage=0.0, native_use_funding=False,
    )
    assert out["checks"]["fee_convention_matches_native"] is True


def test_explicit_zero_fee_rate_stays_zero_without_fallback():
    res, data, sig = _make_result(fee_rate=0.0, requested_one_way=0.0009)
    zero_ok = build_nautilus_pct_equity_diagnostic(
        res, data=data, signal=sig, native_fee_one_way=0.0, native_slippage=0.0, native_use_funding=False,
    )
    assert zero_ok["checks"]["fee_convention_matches_native"] is True

    fallback_would_match = build_nautilus_pct_equity_diagnostic(
        res, data=data, signal=sig, native_fee_one_way=0.0009, native_slippage=0.0, native_use_funding=False,
    )
    assert fallback_would_match["checks"]["fee_convention_matches_native"] is False
