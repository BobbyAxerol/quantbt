"""
quantbt.core.preprocessor
--------------------------
Data alignment and numpy array assembly for the simulation kernels.
Keeps BacktestEngine clean; all pandas wrangling lives here.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from hashlib import sha256
from numbers import Real
from typing import Dict, Optional, Union

import numpy as np
import pandas as pd

from .funding_clock import (
    FundingEventRates,
    LEGACY_FUNDING_STEP_NS,
    default_funding_events,
    funding_index,
    funding_mask,
)
from .market_tape import labeled_market_index, market_utc_index


@dataclass(frozen=True)
class MarketDataSignature:
    length: int
    first_timestamp_ns: Optional[int]
    last_timestamp_ns: Optional[int]
    symbols: tuple
    shape: tuple
    # Keep the historical primitive tape representation while comparing the
    # full calendar at cache binding.
    calendar_sha256: Optional[str] = field(default=None, repr=False)


@dataclass(frozen=True)
class PreparedMarketArrays:
    idx: pd.DatetimeIndex
    symbols: tuple
    closes: np.ndarray
    highs: np.ndarray
    lows: np.ndarray
    funding: np.ndarray
    is_funding_bar: np.ndarray
    signature: MarketDataSignature
    portfolio_tradable: Optional[np.ndarray] = None
    portfolio_policy: Optional[tuple[bool, int]] = None
    observed_close: Optional[np.ndarray] = None
    observed_hlc: Optional[np.ndarray] = None


def native_market_core_key(market: PreparedMarketArrays, opens: np.ndarray, volumes: np.ndarray) -> tuple[str, ...]:
    """Bind a reusable native core to the exact observations and symbol axis."""
    digest = sha256()
    for name, array in (
        ("timestamps", market.idx.asi8),
        ("opens", opens),
        ("highs", market.highs),
        ("lows", market.lows),
        ("closes", market.closes),
        ("volumes", volumes),
        ("funding", market.funding),
        ("funding_mask", market.is_funding_bar),
        ("observed_close", market.observed_close),
        ("observed_hlc", market.observed_hlc),
    ):
        digest.update(name.encode("ascii"))
        if array is None:
            digest.update(b"absent")
            continue
        contiguous = np.ascontiguousarray(array)
        digest.update(str(contiguous.dtype).encode("ascii"))
        digest.update(str(contiguous.shape).encode("ascii"))
        if contiguous.size:
            digest.update(memoryview(contiguous).cast("B"))
    return ("event-native-market", str(market.signature), digest.hexdigest())


def validate_datetime(dt_input) -> pd.DatetimeIndex:
    """Return a sorted, unique market calendar using UTC nanoseconds."""
    return market_utc_index(dt_input).drop_duplicates().sort_values()


def normalize_series_clock(series: pd.Series) -> pd.Series:
    """Normalize a labeled clock without assigning times to positional IDs."""
    index = series.index
    if isinstance(index, pd.DatetimeIndex) and str(index.tz) == "UTC" and index.unit == "ns":
        return series
    clock = labeled_market_index(index)
    if clock is None:
        return series
    normalized = series.copy(deep=False)
    normalized.index = clock
    return normalized


def reindex_series_asof(series: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    """Carry a value from the latest observation at or before each instant."""
    series = normalize_series_clock(series)
    if not series.index.is_monotonic_increasing:
        # Pandas forward-fills in index order, including on a descending index.
        series = series.sort_index(kind="stable")
    return series.reindex(index, method="ffill")


def align_series(
    data: Union[pd.Series, Dict[str, pd.Series]],
    symbols: list,
    idx: pd.DatetimeIndex,
    fill_val: float = np.nan,
    fallback: Optional[Dict[str, pd.Series]] = None,
    *,
    forward_fill: bool = True,
) -> Dict[str, pd.Series]:
    """
    Reindex each symbol's series to idx with optional forward-fill.
    If data is a bare Series (single-symbol case), map it to symbols[0].
    """
    is_single = (len(symbols) == 1 and symbols[0] == "DEFAULT")
    out: Dict[str, pd.Series] = {}

    for sym in symbols:
        if isinstance(data, dict):
            s = data.get(sym)
        elif is_single:
            s = data
        else:
            s = None

        if s is None:
            if fallback is not None:
                out[sym] = fallback[sym]
            else:
                out[sym] = pd.Series(fill_val, index=idx)
            continue

        if not isinstance(s, pd.Series):
            s = pd.Series(s, index=idx)
        else:
            s = normalize_series_clock(s)
            s = s[~s.index.duplicated(keep="first")]
            s = reindex_series_asof(s, idx) if forward_fill else s.reindex(idx)

        out[sym] = s

    return out


def align_portfolio_targets(positions, symbols, idx):
    normalized = {}
    for symbol, target in positions.items():
        if isinstance(target, pd.Series):
            target = normalize_series_clock(target)
            if not target.index.is_unique:
                raise ValueError("portfolio target timestamps must be unique")
        normalized[symbol] = target
    return align_series(normalized, symbols, idx, fill_val=0.0)


def align_portfolio_prices(closes, highs, lows, symbols, idx, *, sanitize_ranges=False):
    """Carry eligible marks while retaining exact close and range observations."""
    observed = align_series(closes, symbols, idx, forward_fill=False)
    high = align_series(highs, symbols, idx, fallback=observed, forward_fill=False)
    low = align_series(lows, symbols, idx, fallback=observed, forward_fill=False)
    valid_closes = {}
    for symbol in symbols:
        source = closes.get(symbol)
        if source is None:
            source = observed[symbol]
        if not isinstance(source, pd.Series):
            source = pd.Series(source, index=idx)
        source = normalize_series_clock(source)
        source = source[~source.index.duplicated(keep="first")]
        valid_closes[symbol] = source.where(np.isfinite(source) & (source > 0.)).dropna().sort_index()
        observed_close = observed[symbol]
        has_bar = np.isfinite(observed_close) & (observed_close > 0.)
        high_usable = low_usable = has_bar
        if sanitize_ranges:
            high_usable = has_bar & np.isfinite(high[symbol]) & (high[symbol] >= observed_close)
            low_usable = has_bar & (low[symbol] > 0.) & (low[symbol] <= observed_close)
        high[symbol] = high[symbol].where(high_usable)
        low[symbol] = low[symbol].where(low_usable)
    return align_series(valid_closes, symbols, idx), high, low, observed


def build_event_market_arrays(symbols, idx, closes, highs, lows, funding):
    """Retain observations separately from the valuation close carried forward."""
    marks, _, _, observed = align_portfolio_prices(closes, None, None, symbols, idx)
    return build_market_arrays(
        symbols, idx, marks,
        align_series(highs, symbols, idx, forward_fill=False),
        align_series(lows, symbols, idx, forward_fill=False), funding,
        observed_closes=observed,
    )


def require_matching_prepared_market(prepared, observed, *, highs, lows, funding):
    """Bind a raw market snapshot to the consumer's normalized prepared input."""
    fields = ["closes", "observed_close"]
    if highs:
        fields.append("highs")
    if lows:
        fields.append("lows")
    if highs and lows:
        fields.append("observed_hlc")
    if funding:
        fields.extend(("funding", "is_funding_bar"))
    for field in fields:
        _require_matching_prepared_field(field, getattr(prepared, field), getattr(observed, field))


def _require_matching_prepared_field(field, cached, values):
    if not np.array_equal(cached, values):
        raise ValueError(f"prepared market arrays contradict raw market data ({field})")


def require_matching_prepared_overlay(prepared, *, highs, lows, funding, sanitize_ranges=True, funding_event_mask=None):
    """Verify fields supplied alongside a snapshot that owns the close prices."""
    idx, symbols = prepared.idx, list(prepared.symbols)
    if highs is not None or lows is not None:
        observed_close = prepared.observed_close
        if observed_close is None:
            observed_close = np.isfinite(prepared.closes) & (prepared.closes > 0.)
        range_observations = []
        for field, supplied in (("highs", highs), ("lows", lows)):
            if supplied is None:
                continue
            columns = (
                np.array([supplied.get(symbol) is not None for symbol in symbols], dtype=bool)
                if isinstance(supplied, dict) else np.ones(len(symbols), dtype=bool)
            )
            if not columns.any():
                continue
            aligned = align_series(supplied, symbols, idx, forward_fill=False)
            values = np.column_stack([aligned[symbol].to_numpy(dtype=float) for symbol in symbols])
            normalized, observed = _normalize_market_range(
                values, prepared.closes, observed_close, sanitize_ranges,
            )
            _require_matching_prepared_field(field, getattr(prepared, field)[:, columns], normalized[:, columns])
            range_observations.append((columns, observed))
        if len(range_observations) == 2:
            (high_columns, high_observed), (low_columns, low_observed) = range_observations
            paired = high_columns & low_columns
            actual = (high_observed & low_observed)[:, paired]
            cached = prepared.observed_hlc
            expected = np.ones_like(actual) if cached is None else cached[:, paired]
            _require_matching_prepared_field("observed_hlc", expected, actual)
    if funding is not None:
        values = np.column_stack([funding[symbol].fillna(0).to_numpy() for symbol in symbols])
        _require_matching_prepared_field("funding", prepared.funding, values)
        expected_mask = make_funding_mask(idx) if funding_event_mask is None else funding_event_mask
        _require_matching_prepared_field("is_funding_bar", prepared.is_funding_bar, expected_mask)


def prepare_funding(
    fr_input: Union[float, int, pd.Series, Dict, FundingEventRates],
    symbols: list,
    idx: pd.DatetimeIndex,
) -> Dict[str, pd.Series]:
    """Align legacy observations or explicitly declared settled event rates.

    Legacy observation settlement belongs to (previous timestamp, current
    timestamp], using the carried position/current-close proxy in the close
    kernels. This does not reconstruct intrabar position/mark changes or select
    a caller's execution phase. Bare Series retain their observation/ffill
    meaning. FundingEventRates never fills or repeats a supplied settlement;
    explicit coarse tapes require an entitlement-aware event caller instead.
    """
    idx = funding_index(idx, name="funding calendar")
    if len(set(symbols)) != len(symbols):
        raise ValueError("funding symbols must be unique")
    if isinstance(fr_input, dict):
        missing = set(symbols) - fr_input.keys()
        unknown = fr_input.keys() - set(symbols)
        if missing:
            raise KeyError(
                f"funding_rate dict is missing symbol(s) {sorted(missing)!r}; "
                "pass 0.0 explicitly or set use_funding=False"
            )
        if unknown:
            raise KeyError(f"funding_rate dict has unknown symbol(s) {sorted(unknown)!r}")
    event_index, event_bars = None, None
    out: Dict[str, pd.Series] = {}
    for sym in symbols:
        val = fr_input[sym] if isinstance(fr_input, dict) else fr_input
        if isinstance(val, FundingEventRates):
            out[sym] = _prepare_settled_funding(val, idx)
            continue
        if val is None:
            raise ValueError(f"missing funding rate for {sym!r}; pass 0.0 explicitly")
        if event_index is None:
            event_index, event_bars = default_funding_events(idx)
        if np.isscalar(val):
            rate = float(val)
            if not np.isfinite(rate):
                raise ValueError("funding rates must be finite")
            aligned = pd.Series(rate, index=idx)
            event_rates = np.full(len(event_index), rate)
        else:
            source = _funding_rate_series(val)
            aligned = source.reindex(idx, method="ffill").fillna(0.0)
            event_rates = source.reindex(event_index, method="ffill").to_numpy(dtype=float)
            if not np.isfinite(event_rates).all():
                raise ValueError(f"missing funding rate at required settlement for {sym!r}")
        if len(event_index):
            values = aligned.to_numpy(dtype=float, copy=True)
            sums = np.bincount(event_bars, weights=event_rates, minlength=len(idx))
            if not np.isfinite(sums).all():
                raise ValueError("funding interval sums must be finite")
            bars = np.unique(event_bars)
            values[bars] = sums[bars]
            aligned = pd.Series(values, index=idx)
        out[sym] = aligned

    return out


def _funding_rate_series(value) -> pd.Series:
    if not isinstance(value, pd.Series):
        raise TypeError("funding rates must be scalar, Series or FundingEventRates")
    source = value.copy(deep=False)
    # Sorting observations is compatible; duplicate instants are not an event ID.
    source.index = market_utc_index(source.index)
    source = source.sort_index()
    source.index = funding_index(source.index, name="funding rate timestamps")
    values = source.to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("funding rates must be finite")
    return pd.Series(values, index=source.index)


def _prepare_settled_funding(value: FundingEventRates, idx: pd.DatetimeIndex) -> pd.Series:
    if value.rate_unit != "decimal_per_event" or value.data_role != "settled":
        raise ValueError("FundingEventRates requires settled decimal_per_event rates")
    if value.contract_version != "settled_events_exact_v1":
        raise ValueError("unsupported funding event contract version")
    source = _funding_rate_series(value.rates)
    if np.any(source.index.asi8 % LEGACY_FUNDING_STEP_NS):
        raise ValueError("unsupported funding schedule; legacy bar funding supports UTC 00/08/16 only")
    values = np.zeros(len(idx), dtype=np.float64)
    if not len(idx):
        if len(source):
            raise ValueError("funding events require a nonempty reporting calendar")
        return pd.Series(values, index=idx)
    if idx[0] in source.index:
        raise ValueError("funding event on first bar has no representable carried entitlement")
    source = source.loc[(source.index > idx[0]) & (source.index <= idx[-1])]
    bars = np.searchsorted(idx.asi8, source.index.asi8, side="left")
    if not source.index.equals(idx.take(bars)):
        raise ValueError(
            "funding events between reporting bars require an entitlement-aware "
            "event caller; legacy observation aggregation is not settled-event parity"
        )
    values += np.bincount(bars, weights=source.to_numpy(dtype=float), minlength=len(idx))
    if not np.isfinite(values).all():
        raise ValueError("funding interval sums must be finite")
    return pd.Series(values, index=idx)


def make_funding_mask(idx: pd.DatetimeIndex) -> np.ndarray:
    """
    True when an interval crosses at least one UTC 00/08/16 funding event.

    ``prepare_funding`` aggregates multiple event rates for coarse/gapped bars.
    The first bar is the initial state and has no carried-position settlement.
    """
    return funding_mask(idx)


def build_tradable_matrix(closes, idx, symbols, market_closes, *, max_stale_bars=0):
    """Keep carried valuation prices separate from permission to execute."""
    out = np.isfinite(market_closes) & (market_closes > 0.0)
    if closes is None:
        return np.ascontiguousarray(out, dtype=np.bool_)
    max_stale = max(0, int(max_stale_bars))
    for j, symbol in enumerate(symbols):
        raw = closes[symbol] if isinstance(closes, dict) else closes
        raw = raw.copy(deep=False) if isinstance(raw, pd.Series) else pd.Series(raw, index=idx)
        raw.index = pd.DatetimeIndex(raw.index)
        raw.index = raw.index.tz_localize("UTC") if raw.index.tz is None else raw.index.tz_convert("UTC")
        observed = raw[~raw.index.duplicated(keep="first")].reindex(idx).to_numpy(dtype=float)
        # Array subclasses and irregular shapes retain the scalar behavior.
        if (max_stale == 0 and type(out) is np.ndarray and out.ndim == 2
                and out.shape[0] == len(idx) and j < out.shape[1]):
            out[:, j] &= np.isfinite(observed) & (observed > 0.0)
            continue
        stale = max_stale + 1
        for i in range(len(idx)):
            stale = 0 if np.isfinite(observed[i]) and observed[i] > 0.0 else stale + 1
            out[i, j] = bool(out[i, j] and stale <= max_stale)
    return np.ascontiguousarray(out, dtype=np.bool_)


def build_arrays(
    symbols:       list,
    idx:           pd.DatetimeIndex,
    closes_dict:   Dict[str, pd.Series],
    highs_dict:    Dict[str, pd.Series],
    lows_dict:     Dict[str, pd.Series],
    signals_dict:  Dict[str, pd.Series],
    funding_dict:  Dict[str, pd.Series],
    preserve_signal_nan: bool = False,
    *,
    observed_closes: Optional[Dict[str, pd.Series]] = None,
    sanitize_ranges: bool = True,
) -> tuple:
    """
    Pack all per-symbol Series into contiguous float64 numpy arrays
    ready for the numba kernels.

    Returns
    -------
    closes, highs, lows, signals, funding  each shape (n_bars, n_syms)
    is_funding_bar                          shape (n_bars,) bool
    """
    market = build_market_arrays(
        symbols=symbols,
        idx=idx,
        closes_dict=closes_dict,
        highs_dict=highs_dict,
        lows_dict=lows_dict,
        funding_dict=funding_dict,
        observed_closes=observed_closes,
        sanitize_ranges=sanitize_ranges,
    )
    signals = build_signal_matrix(
        symbols=symbols,
        idx=idx,
        signals_dict=signals_dict,
        preserve_nan=preserve_signal_nan,
    )
    return market.closes, market.highs, market.lows, signals, market.funding, market.is_funding_bar


def _normalize_market_range(values, marks, observed_close, sanitize_ranges):
    observed = observed_close & np.isfinite(values) & (values > 0.)
    usable = observed if sanitize_ranges else observed_close & ~np.isnan(values)
    return np.where(usable, values, marks), observed


def build_market_arrays(
    symbols:       list,
    idx:           pd.DatetimeIndex,
    closes_dict:   Dict[str, pd.Series],
    highs_dict:    Dict[str, pd.Series],
    lows_dict:     Dict[str, pd.Series],
    funding_dict:  Dict[str, pd.Series],
    *,
    observed_closes: Optional[Dict[str, pd.Series]] = None,
    sanitize_ranges: bool = True,
) -> PreparedMarketArrays:
    """
    Pack immutable market arrays without allocating a dummy signal matrix.

    This is the safe prepared-data object used by event-driven runs and future
    optimizer caches. It stores arrays plus an explicit signature; it does not
    cache results or infer validity from mutable pandas object identity.
    """
    n = len(idx)
    s = len(symbols)
    closes = np.zeros((n, s), dtype=np.float64)
    highs = np.zeros((n, s), dtype=np.float64)
    lows = np.zeros((n, s), dtype=np.float64)
    funding = np.zeros((n, s), dtype=np.float64)
    observed_close = np.ones((n, s), dtype=np.bool_) if observed_closes is not None else None
    observed_hlc = np.ones((n, s), dtype=np.bool_) if observed_closes is not None else None

    for k, sym in enumerate(symbols):
        raw_close = closes_dict[sym]
        c_ser = raw_close.where(np.isfinite(raw_close) & (raw_close > 0.0)).ffill().fillna(0.0)
        c     = c_ser.values
        closes[:, k]  = c
        funding[:, k] = funding_dict[sym].fillna(0).values
        if observed_closes is None:
            highs[:, k] = highs_dict[sym].fillna(c_ser).values
            lows[:, k] = lows_dict[sym].fillna(c_ser).values
        else:
            close = observed_closes[sym].to_numpy()
            high = highs_dict[sym].to_numpy()
            low = lows_dict[sym].to_numpy()
            seen = np.isfinite(close) & (close > 0.)
            highs[:, k], valid_high = _normalize_market_range(high, c, seen, sanitize_ranges)
            lows[:, k], valid_low = _normalize_market_range(low, c, seen, sanitize_ranges)
            observed_close[:, k] = seen
            observed_hlc[:, k] = valid_high & valid_low

    is_funding_bar = make_funding_mask(idx)
    closes = np.ascontiguousarray(closes, dtype=np.float64)
    highs = np.ascontiguousarray(highs, dtype=np.float64)
    lows = np.ascontiguousarray(lows, dtype=np.float64)
    funding = np.ascontiguousarray(funding, dtype=np.float64)
    is_funding_bar = np.ascontiguousarray(is_funding_bar, dtype=np.bool_)
    for arr in (closes, highs, lows, funding, is_funding_bar):
        arr.setflags(write=False)
    if observed_close is not None:
        observed_close.setflags(write=False)
        observed_hlc.setflags(write=False)
    return PreparedMarketArrays(
        idx=idx,
        symbols=tuple(symbols),
        closes=closes,
        highs=highs,
        lows=lows,
        funding=funding,
        is_funding_bar=is_funding_bar,
        signature=market_data_signature(idx, symbols),
        observed_close=None if observed_close is None or observed_close.all() else observed_close,
        observed_hlc=None if observed_hlc is None or observed_hlc.all() else observed_hlc,
    )


def slice_prepared_market_arrays(
    market: PreparedMarketArrays,
    *,
    start: int,
    stop: int,
    idx: pd.DatetimeIndex,
) -> PreparedMarketArrays:
    """Create a verified immutable contiguous view of one prepared tape.

    A walk-forward scorer evaluates many overlapping calendar windows over one
    immutable market tape.  Repacking OHLC/funding for each window is needless
    allocation, but a positional shortcut is safe only when its clock is
    proven identical to the parent slice.  This helper performs that proof,
    then returns read-only NumPy views with a fresh window signature.

    It intentionally does not accept an equivalent re-created index: callers
    must pass the run-local canonical ``DatetimeIndex`` that was used to form
    the positional window.  That prevents a cache hit from silently masking a
    calendar normalization or data-alignment error.
    """

    if not isinstance(idx, pd.DatetimeIndex) or len(idx) == 0:
        raise ValueError("prepared market view requires a non-empty DatetimeIndex")
    begin = int(start)
    end = int(stop)
    if not 0 <= begin < end <= len(market.idx):
        raise ValueError("prepared market view bounds are outside the parent tape")
    if end - begin != len(idx):
        raise ValueError("prepared market view bounds do not match its index length")
    # ``equals`` compares values/frequency-compatible clocks without making a
    # mutable market copy.  Identity ownership is enforced by the WFO layer;
    # this lower-level helper validates the data contract independently.
    if not market.idx[begin:end].equals(idx):
        raise ValueError("prepared market view index does not match the parent tape slice")

    arrays = (
        market.closes[begin:end],
        market.highs[begin:end],
        market.lows[begin:end],
        market.funding[begin:end],
        market.is_funding_bar[begin:end],
    )
    for array in arrays:
        if not array.flags.c_contiguous:
            raise ValueError("prepared market view must remain contiguous")
        array.setflags(write=False)
    return PreparedMarketArrays(
        idx=idx,
        symbols=market.symbols,
        closes=arrays[0],
        highs=arrays[1],
        lows=arrays[2],
        funding=arrays[3],
        is_funding_bar=arrays[4],
        signature=market_data_signature(idx, list(market.symbols)),
        observed_close=None if market.observed_close is None else market.observed_close[begin:end],
        observed_hlc=None if market.observed_hlc is None else market.observed_hlc[begin:end],
    )


def build_signal_matrix(
    symbols: list,
    idx: pd.DatetimeIndex,
    signals_dict: Dict[str, pd.Series],
    preserve_nan: bool = False,
) -> np.ndarray:
    n = len(idx)
    s = len(symbols)
    signals = np.zeros((n, s), dtype=np.float64)
    for k, sym in enumerate(symbols):
        series = signals_dict[sym]
        # The historical vectorized signal route treats missing values as flat
        # targets.  Explicit Rust direct-target execution has a stricter
        # reject-run contract: an omitted/invalid target must reach the native
        # request unchanged so it can fail closed rather than becoming zero.
        values = series.values if preserve_nan else series.fillna(0).values
        signals[:, k] = values
    return np.ascontiguousarray(signals, dtype=np.float64)


def market_data_signature(idx: pd.DatetimeIndex, symbols: list) -> MarketDataSignature:
    values = np.asarray(idx.as_unit("ns").asi8, dtype="<i8", order="C")
    if len(idx) == 0:
        first = None
        last = None
    else:
        first = int(values[0])
        last = int(values[-1])
    return MarketDataSignature(
        length=int(len(idx)),
        first_timestamp_ns=first,
        last_timestamp_ns=last,
        symbols=tuple(symbols),
        shape=(int(len(idx)), int(len(symbols))),
        calendar_sha256=sha256(values).hexdigest(),
    )


def _package_number(value: object) -> bool:
    # bool is an int subclass. A zero-dimensional array also converts to float.
    return isinstance(value, (Real, Decimal)) and not isinstance(value, (bool, np.bool_))


def _check_package_values(name: str, value: object) -> None:
    """Accept numeric scalars or a numeric tape without coercing boolean rows."""
    if isinstance(value, pd.Series):
        if pd.api.types.is_integer_dtype(value.dtype) or pd.api.types.is_float_dtype(value.dtype):
            return
        if not pd.api.types.is_bool_dtype(value.dtype) and all(_package_number(v) for v in value):
            return
    elif _package_number(value):
        return
    raise ValueError(f"{name} requires numeric values")


def _check_package_closes(symbols, closes) -> None:
    # Generic alignment keeps the first duplicate. Atomic legs must
    # have one price authority per instant before that information is lost.
    for symbol in symbols:
        source = closes[symbol]
        if isinstance(source, pd.Series):
            clock = normalize_series_clock(source).index
            if not clock.is_unique or clock.hasnans:
                raise ValueError(f"{symbol} requires unique valid close timestamps")
        dtype = getattr(source, "dtype", None)
        if dtype is None:
            dtype = np.asarray(source).dtype
        if not (pd.api.types.is_integer_dtype(dtype) or pd.api.types.is_float_dtype(dtype)):
            raise ValueError(f"{symbol} requires real numeric closes")


def _check_package_sizes(contract_sizes: object) -> None:
    if contract_sizes is not None and (
        not isinstance(contract_sizes, Mapping)
        or any(not _package_number(value) for value in contract_sizes.values())
    ):
        raise ValueError("contract_sizes requires numeric multipliers by symbol")
