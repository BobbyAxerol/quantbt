"""Independent finite-price/stale-age oracle; no financial execution."""
import numpy as np
import pandas as pd
import pytest

from quantbt.core.preprocessor import build_tradable_matrix


def oracle(closes, idx, symbols, market, *, max_stale_bars=0):
    out = np.isfinite(market) & (market > 0)
    if closes is None: return np.ascontiguousarray(out, dtype=bool)
    limit = max(0, int(max_stale_bars))
    for col, symbol in enumerate(symbols):
        raw = closes[symbol] if isinstance(closes, dict) else closes
        series = raw.copy(deep=False) if isinstance(raw, pd.Series) else pd.Series(raw, index=idx)
        clock = pd.DatetimeIndex(series.index)
        series.index = clock.tz_localize("UTC") if clock.tz is None else clock.tz_convert("UTC")
        observed = series[~series.index.duplicated(keep="first")].reindex(idx).to_numpy(dtype=float)
        last = None
        for row, price in enumerate(observed):
            if np.isfinite(price) and price > 0: last = row
            out[row, col] = bool(out[row, col] and last is not None and row - last <= limit)
    return np.ascontiguousarray(out, dtype=bool)


@pytest.mark.parametrize("size", [0, 1, 2, 7, 365, 4096])
@pytest.mark.parametrize("symbols", [(), ("A",), ("A", "B", "C")])
@pytest.mark.parametrize("stale", [0, 2, -1, False, True, 10**50])
def test_finite_and_gap_masks_match_age_oracle(size, symbols, stale):
    idx = pd.date_range("2024-01-01", periods=size, freq="h", tz="UTC")
    rng = np.random.default_rng(731)
    market = rng.uniform(1., 100., (size, len(symbols)))
    raw = {}
    for j, symbol in enumerate(symbols):
        values = rng.choice([np.nan, np.inf, -np.inf, 0., -1., 10., 20.], size=size)
        raw[symbol] = pd.Series(values, index=idx)
        if size: market[::7, j] = np.nan
    original = {k: v.copy(deep=True) for k, v in raw.items()}
    market_before = market.copy()
    actual = build_tradable_matrix(raw, idx, symbols, market, max_stale_bars=stale)
    np.testing.assert_array_equal(actual, oracle(raw, idx, symbols, market, max_stale_bars=stale))
    assert actual.dtype == np.bool_ and actual.flags.c_contiguous
    np.testing.assert_array_equal(market, market_before)
    for key in raw: pd.testing.assert_series_equal(raw[key], original[key])


@pytest.mark.parametrize("clock", ["naive", "UTC", "America/New_York", "microseconds"])
@pytest.mark.parametrize("stale", [0, 1])
def test_duplicate_unsorted_partial_source_clock(clock, stale):
    idx = pd.date_range("2024-01-01", periods=7, freq="h", tz="UTC")
    observed = idx[[3, 1, 1, 5]]
    if clock == "naive": observed = observed.tz_localize(None)
    elif clock == "America/New_York": observed = observed.tz_convert(clock)
    elif clock == "microseconds": observed = observed.as_unit("us")
    source = pd.Series([10., np.nan, 99., 11.], index=observed)
    market = np.full((7, 1), 10.)
    before = source.copy()
    np.testing.assert_array_equal(build_tradable_matrix(source, idx, ["A"], market, max_stale_bars=stale),
        oracle(source, idx, ["A"], market, max_stale_bars=stale))
    pd.testing.assert_series_equal(source, before)


@pytest.mark.parametrize("source", [None, [10., np.nan, -1.], np.array([10., np.inf, 11.])])
def test_bare_array_and_no_source(source):
    idx = pd.date_range("2024", periods=3, tz="UTC")
    market = np.array([[10.], [10.], [10.]])
    np.testing.assert_array_equal(build_tradable_matrix(source, idx, ["A"], market), oracle(source, idx, ["A"], market))


@pytest.mark.parametrize("shape", [(4, 1), (2, 1), (3,), (3, 0), (3, 1, 1)])
def test_irregular_shapes_retain_original_error_or_result(shape):
    idx = pd.date_range("2024", periods=3, tz="UTC")
    source = pd.Series([10., np.nan, 12.], index=idx)
    market = np.ones(shape)
    try: expected = oracle(source, idx, ["A"], market)
    except Exception as error:
        with pytest.raises(type(error)): build_tradable_matrix(source, idx, ["A"], market)
    else: np.testing.assert_array_equal(build_tradable_matrix(source, idx, ["A"], market), expected)


def test_masked_market_retains_loop_semantics():
    idx = pd.date_range("2024", periods=3, tz="UTC")
    market = np.ma.array([[1.], [1.], [1.]], mask=[[False], [True], [False]])
    source = pd.Series([10., 11., np.nan], index=idx)
    np.testing.assert_array_equal(build_tradable_matrix(source, idx, ["A"], market), oracle(source, idx, ["A"], market))


@pytest.mark.parametrize("kind", ["fortran", "strided", "readonly"])
def test_market_layout_and_ownership(kind):
    idx = pd.date_range("2024", periods=5, tz="UTC")
    market = np.arange(20, dtype=float).reshape(5, 4) + 1.
    market = np.asfortranarray(market) if kind == "fortran" else market[:, ::2] if kind == "strided" else market
    if kind == "readonly": market.setflags(write=False)
    symbols = [str(j) for j in range(market.shape[1])]
    sources = {s: pd.Series([1., np.nan, -1., np.inf, 4.], index=idx) for s in symbols}
    np.testing.assert_array_equal(build_tradable_matrix(sources, idx, symbols, market), oracle(sources, idx, symbols, market))


def test_valid_raw_does_not_authorize_nonpositive_or_nonfinite_valuation():
    idx = pd.date_range("2024", periods=7, tz="UTC")
    market = np.array([np.nan, np.inf, -np.inf, 0., -1., 1., 2.]).reshape(-1, 1)
    source = pd.Series(np.full(7, 10.), index=idx)
    expected = [[False], [False], [False], [False], [False], [True], [True]]
    np.testing.assert_array_equal(build_tradable_matrix(source, idx, ["A"], market), expected)


@pytest.mark.parametrize("stale", [float("nan"), float("inf"), "invalid"])
def test_invalid_staleness_preserves_failure(stale):
    idx = pd.date_range("2024", periods=1, tz="UTC")
    source, market = pd.Series([1.], index=idx), np.ones((1, 1))
    with pytest.raises((ValueError, OverflowError)):
        build_tradable_matrix(source, idx, ["A"], market, max_stale_bars=stale)
    np.testing.assert_array_equal(build_tradable_matrix(None, idx, ["A"], market, max_stale_bars=stale), [[True]])
