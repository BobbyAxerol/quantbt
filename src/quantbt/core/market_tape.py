"""
Market frame normalization and strict tape preparation for execution-certified engines.

Compatibility routes normalize labeled bars for legacy inputs. Phase 31 engines
require strict validation and a certificate before kernels run.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
from typing import Dict, Optional, Sequence, Union

import numpy as np
import pandas as pd

from .ohlcv_observations import require_executable_candles


SeriesMap = Dict[str, pd.Series]
FrameMap = Dict[str, pd.DataFrame]
_MARKET_TAPE_VALIDATOR_VERSION = "market_tape_v2"


@dataclass(frozen=True)
class MarketValidationCertificate:
    """V2 certifies UTC-ns clocks and finite OHLCV plus packed funding rates."""

    signature: str
    row_count: int
    symbol_count: int
    timezone: str
    first_timestamp_ns: int
    last_timestamp_ns: int
    finite_ok: bool
    ohlc_ok: bool
    monotonic_ok: bool
    unique_ok: bool
    alignment_ok: bool
    bar_timestamp_semantics: str = "close"
    validator_version: str = _MARKET_TAPE_VALIDATOR_VERSION


@dataclass(frozen=True)
class PreparedMarketTape:
    timestamps_ns: np.ndarray
    symbols: tuple[str, ...]
    opens: np.ndarray
    highs: np.ndarray
    lows: np.ndarray
    closes: np.ndarray
    volumes: np.ndarray
    funding_rates: np.ndarray
    funding_event_mask: np.ndarray
    bar_timestamp_semantics: str
    signature: str
    validation_certificate: MarketValidationCertificate

    @property
    def n_bars(self) -> int:
        return int(self.opens.shape[0])

    @property
    def n_symbols(self) -> int:
        return int(self.opens.shape[1])


def prepare_market_tape(
    *,
    data: Optional[Union[pd.DataFrame, FrameMap]] = None,
    opens: Optional[Union[pd.Series, SeriesMap]] = None,
    highs: Optional[Union[pd.Series, SeriesMap]] = None,
    lows: Optional[Union[pd.Series, SeriesMap]] = None,
    closes: Optional[Union[pd.Series, SeriesMap]] = None,
    volumes: Optional[Union[pd.Series, SeriesMap]] = None,
    datetime_index: Optional[pd.DatetimeIndex] = None,
    symbols: Optional[Sequence[str]] = None,
    funding_rate: Union[float, pd.Series, Dict[str, Union[float, pd.Series]]] = 0.0,
    funding_event_timestamps: Optional[Union[pd.DatetimeIndex, Sequence]] = None,
    funding_event_rates: Optional[Union[Sequence, pd.Series, Dict[str, Union[Sequence, pd.Series]]]] = None,
    use_funding: bool = True,
    validation_mode: str = "strict",
    missing_funding_policy: str = "raise",
    source_timezone: Optional[str] = None,
    bar_timestamp_semantics: str = "close",
) -> PreparedMarketTape:
    """
    Build a strict, immutable OHLCV/funding tape.

    `validation_mode="strict"` rejects unsorted, duplicate, missing, NaN, and
    invalid OHLC data. It does not forward-fill or fallback high/low to close.
    Clocks normalize to UTC nanoseconds; naive clocks require source_timezone.
    Active funding must be finite, including aligned first-row values.
    """
    mode = str(validation_mode).lower().strip()
    if mode not in {"strict", "trusted_prepared", "debug"}:
        raise ValueError("validation_mode must be strict, trusted_prepared, or debug")
    timestamp_semantics = _normalize_bar_timestamp_semantics(bar_timestamp_semantics)
    if isinstance(data, PreparedMarketTape):
        if data.validation_certificate.validator_version != _MARKET_TAPE_VALIDATOR_VERSION:
            raise ValueError("obsolete prepared market tape certificate; reprepare from source data")
        if data.bar_timestamp_semantics != timestamp_semantics:
            raise ValueError(
                "prepared market tape bar_timestamp_semantics does not match requested semantics"
            )
        if symbols is not None and tuple(symbols) != data.symbols:
            raise ValueError("prepared market tape symbols must match the requested order")
        check_funding = use_funding and (funding_event_timestamps is not None or funding_event_rates is not None)
        if datetime_index is not None or check_funding:
            index = pd.to_datetime(data.timestamps_ns, utc=True)
            if datetime_index is not None:
                require_same_market_clock(index, _strict_index(
                    datetime_index, name="datetime_index", source_timezone=source_timezone,
                ))
            if check_funding:
                rates, events = _prepare_funding_matrix(
                    funding_rate=funding_rate, funding_event_timestamps=funding_event_timestamps,
                    funding_event_rates=funding_event_rates, use_funding=True, symbols=list(data.symbols),
                    idx=index, missing_funding_policy=missing_funding_policy, source_timezone=source_timezone,
                )
                if (not np.array_equal(events, data.funding_event_mask)
                        or not np.array_equal(rates[events], data.funding_rates[events])):
                    raise ValueError("explicit funding events conflict with prepared funding")
        if not use_funding and (np.any(data.funding_event_mask) or np.any(data.funding_rates)):
            rates = np.zeros_like(data.funding_rates)
            mask = np.zeros_like(data.funding_event_mask)
            rates.setflags(write=False)
            mask.setflags(write=False)
            return _bind_market_tape(data, data.timestamps_ns, timestamp_semantics, rates, mask)
        return data

    frames, symbol_list = _frames_from_inputs(
        data=data,
        opens=opens,
        highs=highs,
        lows=lows,
        closes=closes,
        volumes=volumes,
        datetime_index=datetime_index,
        symbols=symbols,
        source_timezone=source_timezone,
    )
    if not symbol_list:
        raise ValueError("at least one symbol is required")
    idx = frames[symbol_list[0]].index
    _validate_index(idx, name=symbol_list[0])
    for symbol in symbol_list[1:]:
        if not frames[symbol].index.equals(idx):
            raise ValueError(f"symbol {symbol!r} index is not aligned to {symbol_list[0]!r}")

    n = len(idx)
    m = len(symbol_list)
    opens_m = np.empty((n, m), dtype=np.float64)
    highs_m = np.empty((n, m), dtype=np.float64)
    lows_m = np.empty((n, m), dtype=np.float64)
    closes_m = np.empty((n, m), dtype=np.float64)
    volumes_m = np.empty((n, m), dtype=np.float64)
    for j, symbol in enumerate(symbol_list):
        frame = frames[symbol]
        _validate_ohlcv_frame(frame, symbol)
        opens_m[:, j] = frame["open"].to_numpy(dtype=np.float64)
        highs_m[:, j] = frame["high"].to_numpy(dtype=np.float64)
        lows_m[:, j] = frame["low"].to_numpy(dtype=np.float64)
        closes_m[:, j] = frame["close"].to_numpy(dtype=np.float64)
        volumes_m[:, j] = frame["volume"].to_numpy(dtype=np.float64)

    ohlcv = np.stack((opens_m, highs_m, lows_m, closes_m, volumes_m), axis=2)
    finite_ok = bool(np.isfinite(ohlcv).all())
    if not finite_ok:
        raise ValueError("OHLCV contains NaN or infinite values")
    ohlc_ok = bool(
        (
            (lows_m <= opens_m)
            & (lows_m <= closes_m)
            & (highs_m >= opens_m)
            & (highs_m >= closes_m)
            & (highs_m >= lows_m)
            & (opens_m > 0.0)
            & (highs_m > 0.0)
            & (lows_m > 0.0)
            & (closes_m > 0.0)
            & (volumes_m >= 0.0)
        ).all()
    )
    if not ohlc_ok:
        raise ValueError("invalid OHLCV invariant")

    timestamps_ns = idx.asi8.copy()
    funding_m, funding_mask = _prepare_funding_matrix(
        funding_rate=funding_rate,
        funding_event_timestamps=funding_event_timestamps,
        funding_event_rates=funding_event_rates,
        use_funding=use_funding,
        symbols=symbol_list,
        idx=idx,
        missing_funding_policy=missing_funding_policy,
        source_timezone=source_timezone,
    )
    finite_ok = finite_ok and bool(np.isfinite(funding_m).all())
    if not finite_ok:
        raise ValueError("funding rates must be finite; NaN or infinite values are not valid")
    signature = _signature(
        timestamps_ns,
        symbol_list,
        opens_m,
        highs_m,
        lows_m,
        closes_m,
        volumes_m,
        funding_m,
        funding_mask.astype(np.float64),
        metadata=f"validator={_MARKET_TAPE_VALIDATOR_VERSION};bar_timestamp_semantics={timestamp_semantics}",
    )
    cert = MarketValidationCertificate(
        signature=signature,
        row_count=int(n),
        symbol_count=int(m),
        timezone=str(idx.tz),
        first_timestamp_ns=int(timestamps_ns[0]),
        last_timestamp_ns=int(timestamps_ns[-1]),
        finite_ok=finite_ok,
        ohlc_ok=ohlc_ok,
        monotonic_ok=True,
        unique_ok=True,
        alignment_ok=True,
        bar_timestamp_semantics=timestamp_semantics,
    )
    arrays = (timestamps_ns, opens_m, highs_m, lows_m, closes_m, volumes_m, funding_m, funding_mask)
    for arr in arrays:
        arr.setflags(write=False)
    return PreparedMarketTape(
        timestamps_ns=np.ascontiguousarray(timestamps_ns),
        symbols=tuple(symbol_list),
        opens=np.ascontiguousarray(opens_m),
        highs=np.ascontiguousarray(highs_m),
        lows=np.ascontiguousarray(lows_m),
        closes=np.ascontiguousarray(closes_m),
        volumes=np.ascontiguousarray(volumes_m),
        funding_rates=np.ascontiguousarray(funding_m),
        funding_event_mask=np.ascontiguousarray(funding_mask),
        bar_timestamp_semantics=timestamp_semantics,
        signature=signature,
        validation_certificate=cert,
    )


def bind_replay_close_axis(tape: PreparedMarketTape, close_timestamps, *,
                           source_timezone: Optional[str] = None) -> PreparedMarketTape:
    """Give an open-labeled tape explicit close boundaries without reordering rows."""
    if tape.bar_timestamp_semantics != "open":
        raise ValueError("replay close axis binding requires open-labeled bars")
    if np.any(tape.funding_event_mask):
        raise ValueError("open-labeled replay requires funding_replay at the declared close boundaries")
    close_ns = _strict_index(
        close_timestamps, name="replay close datetime_index", source_timezone=source_timezone,
    ).asi8
    if len(close_ns) != tape.n_bars:
        raise ValueError("replay close datetime_index must supply one close per source open")
    open_ns = tape.timestamps_ns
    if np.any(close_ns <= open_ns) or np.any(open_ns[1:] < close_ns[:-1]):
        raise ValueError("replay open/close intervals overlap or do not have positive duration")
    timestamps_ns = np.frombuffer(close_ns.tobytes(), dtype=np.int64)
    return _bind_market_tape(tape, timestamps_ns, "close", tape.funding_rates, tape.funding_event_mask)


def _bind_market_tape(tape, timestamps_ns, semantics, rates, mask):
    signature = _signature(
        timestamps_ns, list(tape.symbols), tape.opens, tape.highs, tape.lows, tape.closes, tape.volumes,
        rates, mask.astype(np.float64),
        metadata=f"validator={_MARKET_TAPE_VALIDATOR_VERSION};bar_timestamp_semantics={semantics}",
    )
    certificate = replace(
        tape.validation_certificate, signature=signature, bar_timestamp_semantics=semantics,
        first_timestamp_ns=int(timestamps_ns[0]), last_timestamp_ns=int(timestamps_ns[-1]),
    )
    return replace(tape, timestamps_ns=timestamps_ns, bar_timestamp_semantics=semantics,
                   funding_rates=rates, funding_event_mask=mask,
                   signature=signature, validation_certificate=certificate)


def _frames_from_inputs(
    *,
    data,
    opens,
    highs,
    lows,
    closes,
    volumes,
    datetime_index,
    symbols,
    source_timezone,
) -> tuple[FrameMap, list[str]]:
    if data is not None:
        if isinstance(data, pd.DataFrame):
            symbol_list = list(symbols or ["DEFAULT"])
            if len(symbol_list) != 1:
                raise ValueError("single DataFrame market tape requires one symbol")
            return {symbol_list[0]: _standard_frame(data, datetime_index, source_timezone=source_timezone)}, symbol_list
        symbol_list = list(symbols or data.keys())
        return {symbol: _standard_frame(data[symbol], datetime_index, source_timezone=source_timezone)
                for symbol in symbol_list}, symbol_list

    if closes is None:
        raise ValueError("closes or data is required")
    if isinstance(closes, pd.Series):
        symbol_list = list(symbols or ["DEFAULT"])
        if len(symbol_list) != 1:
            raise ValueError("single Series market tape requires one symbol")
        symbol = symbol_list[0]
        idx = _strict_index(datetime_index if datetime_index is not None else closes.index, name=symbol, source_timezone=source_timezone)
        frame = pd.DataFrame(
            {
                "open": _series_for_symbol(opens, symbol, idx, required=True, source_timezone=source_timezone),
                "high": _series_for_symbol(highs, symbol, idx, required=True, source_timezone=source_timezone),
                "low": _series_for_symbol(lows, symbol, idx, required=True, source_timezone=source_timezone),
                "close": _align_exact(closes, idx, "close", source_timezone=source_timezone),
                "volume": _series_for_symbol(volumes, symbol, idx, required=False, source_timezone=source_timezone),
            },
            index=idx,
        )
        return {symbol: frame}, symbol_list

    symbol_list = list(symbols or closes.keys())
    idx = _strict_index(datetime_index if datetime_index is not None else closes[symbol_list[0]].index, name=symbol_list[0], source_timezone=source_timezone)
    frames = {}
    for symbol in symbol_list:
        frames[symbol] = pd.DataFrame(
            {
                "open": _series_for_symbol(opens, symbol, idx, required=True, source_timezone=source_timezone),
                "high": _series_for_symbol(highs, symbol, idx, required=True, source_timezone=source_timezone),
                "low": _series_for_symbol(lows, symbol, idx, required=True, source_timezone=source_timezone),
                "close": _align_exact(closes[symbol], idx, "close", source_timezone=source_timezone),
                "volume": _series_for_symbol(volumes, symbol, idx, required=False, source_timezone=source_timezone),
            },
            index=idx,
        )
    return frames, symbol_list


def standardize_compatibility_frame(data, datetime_index=None, *, require_unique_clock=False) -> pd.DataFrame:
    """Normalize labeled bar rows, including compatibility close-only inputs."""
    if not isinstance(data, pd.DataFrame):
        raise ValueError("data must be a pandas DataFrame")
    require_executable_candles(data, source="execution market")
    frame = data.copy()
    frame = frame.rename(
        columns={
            "Datetime": "timestamp",
            "Date": "timestamp",
            "Timestamp": "timestamp",
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
    )
    clock_column = market_clock_column(frame.columns)
    index_clock = (labeled_market_index(frame.index)
                   if datetime_index is not None or clock_column is not None else None)
    if datetime_index is not None:
        explicit = market_utc_index(datetime_index)
        if clock_column is not None:
            require_same_market_clock(market_utc_index(frame[clock_column]), explicit)
        if index_clock is not None:
            require_same_market_clock(index_clock, explicit)
        frame.index = explicit
    elif clock_column is not None:
        column_clock = market_utc_index(frame[clock_column], allow_missing=index_clock is None and not require_unique_clock)
        if index_clock is not None:
            require_same_market_clock(index_clock, column_clock)
        frame[clock_column] = column_clock
        frame = frame.dropna(subset=[clock_column]).set_index(clock_column).rename_axis("timestamp")
    else:
        frame.index = market_utc_index(frame.index)
    if require_unique_clock and not frame.index.is_unique:
        raise ValueError("execution frame requires unique timestamps")
    frame = frame[~frame.index.duplicated(keep="first")].sort_index()
    if "close" not in frame.columns:
        raise ValueError("data must contain close/Close")
    for col in ("high", "low"):
        if col not in frame.columns:
            frame[col] = frame["close"]
    if "open" not in frame.columns:
        frame["open"] = frame["close"]
    if "volume" not in frame.columns:
        frame["volume"] = 0.0
    return frame


def market_clock_column(columns):
    """Find the candle's single timestamp column across supported aliases."""
    clocks = [name for name in columns if str(name).lower() in {"timestamp", "datetime", "date"}]
    if len(clocks) > 1:
        raise ValueError("market data has multiple timestamp columns")
    return clocks[0] if clocks else None


def market_utc_index(values, *, allow_missing: bool = False) -> pd.DatetimeIndex:
    """Parse the clock, including ISO timestamps written with different formats."""
    clock = pd.DatetimeIndex(pd.to_datetime(values, utc=True, errors="coerce"))
    if clock.hasnans and not isinstance(values, pd.DatetimeIndex):
        iso_clock = pd.to_datetime(values, utc=True, errors="coerce", format="ISO8601")
        clock = clock.where(clock.notna(), pd.DatetimeIndex(iso_clock))
    if clock.hasnans and not allow_missing:
        raise ValueError("market calendar must not contain missing or invalid timestamps")
    return clock.as_unit("ns")


def is_positional_market_index(index: pd.Index) -> bool:
    return pd.api.types.is_numeric_dtype(index.dtype) or index.inferred_type in {
        "integer", "floating", "mixed-integer-float",
    }


def labeled_market_index(index: pd.Index) -> Optional[pd.DatetimeIndex]:
    """Recognize a market clock stored as timestamp labels, including text."""
    if isinstance(index, pd.DatetimeIndex):
        return market_utc_index(index)
    if is_positional_market_index(index):
        return None
    try:
        parsed = pd.to_datetime(index, utc=True, errors="coerce", format="mixed")
    except TypeError:
        return None
    if parsed.isna().all():
        return None
    if parsed.hasnans:
        raise ValueError("source market index has invalid timestamp labels")
    return parsed.as_unit("ns")


def _standard_frame(data: pd.DataFrame, datetime_index=None, *, source_timezone: Optional[str] = None) -> pd.DataFrame:
    frame = data.copy().rename(
        columns={
            "Datetime": "timestamp",
            "Date": "timestamp",
            "Timestamp": "timestamp",
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
    )
    require_executable_candles(frame, source="strict market tape")
    positional_index = is_positional_market_index(frame.index)
    clock_column = market_clock_column(frame.columns)
    if clock_column is not None:
        source = _strict_index(frame[clock_column], name="timestamp", source_timezone=source_timezone)
        if not positional_index:
            require_same_market_clock(source, _strict_index(frame.index, name="source market index",
                                                           source_timezone=source_timezone))
    elif datetime_index is None or not positional_index:
        source = _strict_index(frame.index, name="source market", source_timezone=source_timezone)
    else:
        source = None
    if datetime_index is not None:
        explicit = _strict_index(datetime_index, name="datetime_index", source_timezone=source_timezone)
        if source is not None:
            require_same_market_clock(source, explicit)
        frame.index = explicit
    else:
        frame.index = source
    required = {"open", "high", "low", "close"}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"market data is missing required columns {missing}")
    if "volume" not in frame.columns:
        frame["volume"] = 0.0
    frame = frame[["open", "high", "low", "close", "volume"]].copy()
    frame.index = _strict_index(frame.index, name="data", source_timezone=source_timezone)
    return frame


def require_same_market_clock(source: pd.DatetimeIndex, explicit: pd.DatetimeIndex) -> None:
    if not source.equals(explicit):
        raise ValueError("datetime_index must exactly match the source market calendar")


def _strict_index(value, *, name: str, source_timezone: Optional[str] = None, allow_empty: bool = False) -> pd.DatetimeIndex:
    values = pd.Index(value)
    if values.dtype.kind in "OU":
        parsed = [pd.Timestamp(item) for item in values]
        awareness = {item.tz is not None for item in parsed if not pd.isna(item)}
        if len(awareness) > 1:
            raise ValueError(f"{name} index mixes timezone-aware and timezone-naive timestamps")
        # Parse explicitly offset-aware rows directly to UTC, including a DST transition.
        raw = pd.DatetimeIndex(pd.to_datetime(parsed, utc=True)) if True in awareness else pd.DatetimeIndex(parsed)
    else:
        raw = pd.DatetimeIndex(pd.to_datetime(values, errors="raise"))
    if allow_empty and raw.empty:
        return pd.DatetimeIndex([], tz="UTC").as_unit("ns")
    if raw.tz is None:
        if source_timezone is None:
            raise ValueError(f"{name} index is timezone-naive; pass source_timezone for strict market tape")
        raw = raw.tz_localize(source_timezone)
    idx = raw.tz_convert("UTC").as_unit("ns")
    _validate_index(idx, name=name)
    return idx


def _validate_index(idx: pd.DatetimeIndex, *, name: str) -> None:
    if len(idx) == 0:
        raise ValueError(f"{name} index is empty")
    if idx.hasnans:
        raise ValueError(f"{name} index contains NaT timestamps")
    values = idx.asi8
    if not bool(np.all(values[1:] > values[:-1])):
        if bool(pd.Index(values).duplicated().any()):
            raise ValueError(f"{name} index contains duplicate timestamps")
        raise ValueError(f"{name} index must be strictly increasing")
    if idx.tz is None:
        raise ValueError(f"{name} index must be timezone-aware")


def _validate_ohlcv_frame(frame: pd.DataFrame, symbol: str) -> None:
    if len(frame) == 0:
        raise ValueError(f"{symbol} market data is empty")
    missing = [col for col in ("open", "high", "low", "close", "volume") if col not in frame]
    if missing:
        raise ValueError(f"{symbol} market data is missing columns {missing}")


def _series_for_symbol(
    data, symbol: str, idx: pd.DatetimeIndex, *, required: bool, source_timezone: Optional[str] = None,
) -> pd.Series:
    if data is None:
        if required:
            raise ValueError(f"{symbol} requires explicit open/high/low/close for strict market tape")
        return pd.Series(0.0, index=idx, name="volume")
    if isinstance(data, pd.Series):
        series = data
    else:
        if symbol not in data:
            if required:
                raise KeyError(f"{symbol!r} missing from strict market tape input")
            return pd.Series(0.0, index=idx, name="volume")
        series = data[symbol]
    return _align_exact(series, idx, symbol, source_timezone=source_timezone)


def _align_exact(
    series: pd.Series, idx: pd.DatetimeIndex, name: str, *, source_timezone: Optional[str] = None,
) -> pd.Series:
    s = series.copy()
    s.index = _strict_index(s.index, name=name, source_timezone=source_timezone)
    if not s.index.equals(idx):
        raise ValueError(f"{name} series index is not exactly aligned")
    return pd.to_numeric(s, errors="raise").astype(float)


def _prepare_funding_matrix(
    *,
    funding_rate,
    funding_event_timestamps,
    funding_event_rates,
    use_funding: bool,
    symbols: list[str],
    idx: pd.DatetimeIndex,
    missing_funding_policy: str,
    source_timezone: Optional[str],
) -> tuple[np.ndarray, np.ndarray]:
    n = len(idx)
    m = len(symbols)
    funding = np.zeros((n, m), dtype=np.float64)
    mask = np.zeros(n, dtype=np.bool_)
    if not use_funding:
        return funding, mask
    policy = str(missing_funding_policy or "raise").lower().strip()
    if policy not in {"raise", "zero"}:
        raise ValueError("missing_funding_policy must be raise or zero")
    if funding_event_timestamps is not None or funding_event_rates is not None:
        if funding_event_timestamps is None or funding_event_rates is None:
            raise ValueError("funding_event_timestamps and funding_event_rates must be provided together")
        return _funding_from_events(
            event_timestamps=funding_event_timestamps,
            event_rates=funding_event_rates,
            symbols=symbols,
            idx=idx,
            source_timezone=source_timezone,
        )
    if isinstance(funding_rate, dict):
        for j, symbol in enumerate(symbols):
            if symbol not in funding_rate:
                if policy == "zero":
                    continue
                raise KeyError(f"funding_rate dict is missing symbol {symbol!r}")
            value = funding_rate[symbol]
            if isinstance(value, pd.Series):
                funding[:, j] = _align_exact(
                    value, idx, f"funding:{symbol}", source_timezone=source_timezone,
                ).to_numpy(dtype=np.float64)
            else:
                scalar = float(value)
                if not np.isfinite(scalar):
                    raise ValueError(f"funding rates for {symbol} must be finite")
                if policy != "zero":
                    raise ValueError("strict funding requires event timestamps/rates or an aligned Series; scalar funding is not event-causal")
                funding[:, j] = scalar
    elif isinstance(funding_rate, pd.Series):
        series = _align_exact(funding_rate, idx, "funding", source_timezone=source_timezone)
        funding[:, :] = series.to_numpy(dtype=np.float64)[:, None]
    else:
        scalar = float(funding_rate)
        if not np.isfinite(scalar):
            raise ValueError("funding rates must be finite")
        if scalar != 0.0 or policy != "zero":
            raise ValueError("strict funding requires funding events or an aligned Series; use_funding=False or missing_funding_policy='zero' for no funding")
        funding[:, :] = 0.0
    mask[1:] = funding[1:].any(axis=1)
    return funding, mask


def _funding_from_events(
    *,
    event_timestamps,
    event_rates,
    symbols: list[str],
    idx: pd.DatetimeIndex,
    source_timezone: Optional[str],
) -> tuple[np.ndarray, np.ndarray]:
    event_idx = _strict_index(event_timestamps, name="funding_events", source_timezone=source_timezone, allow_empty=True)
    event_ns = event_idx.asi8
    if isinstance(event_rates, dict):
        rates_by_symbol = {}
        for symbol in symbols:
            if symbol not in event_rates:
                raise KeyError(f"funding_event_rates dict is missing symbol {symbol!r}")
            rates_by_symbol[symbol] = _event_rate_values(
                event_rates[symbol], event_idx, symbol, source_timezone=source_timezone,
            )
    else:
        values = _event_rate_values(
            event_rates, event_idx, "funding_events", source_timezone=source_timezone,
        )
        rates_by_symbol = {symbol: values for symbol in symbols}

    funding = np.zeros((len(idx), len(symbols)), dtype=np.float64)
    mask = np.zeros(len(idx), dtype=np.bool_)
    idx_ns = idx.asi8
    for k, ts_ns in enumerate(event_ns):
        bar = int(np.searchsorted(idx_ns, ts_ns, side="left"))
        if bar >= len(idx_ns) or idx_ns[bar] != ts_ns:
            raise ValueError("funding events must align exactly to a market bar timestamp for POSITION_AT_EVENT certification")
        if bar == 0:
            raise ValueError("funding event at the first bar cannot be certified because no prior position interval exists")
        mask[bar] = True
        for j, symbol in enumerate(symbols):
            funding[bar, j] = rates_by_symbol[symbol][k]
    return funding, mask


def _event_rate_values(
    value, event_idx: pd.DatetimeIndex, name: str, *, source_timezone: Optional[str] = None,
) -> np.ndarray:
    if isinstance(value, pd.Series):
        series = value.copy()
        series.index = _strict_index(
            series.index, name=f"funding_event_rates:{name}", source_timezone=source_timezone, allow_empty=True,
        )
        if not series.index.equals(event_idx):
            raise ValueError(f"funding event rates for {name} must align exactly to funding_event_timestamps")
        arr = pd.to_numeric(series, errors="raise").to_numpy(dtype=np.float64)
    else:
        arr = np.asarray(value, dtype=np.float64)
    if arr.ndim == 0:
        raise ValueError("funding_event_rates scalar is not valid; pass one rate per funding event")
    if arr.ndim != 1:
        raise ValueError("funding_event_rates must be one-dimensional")
    if len(arr) != len(event_idx):
        raise ValueError("funding_event_rates length must match funding_event_timestamps")
    if not bool(np.isfinite(arr).all()):
        raise ValueError(f"funding event rates for {name} must be finite")
    return np.ascontiguousarray(arr, dtype=np.float64)


def _normalize_bar_timestamp_semantics(value: str) -> str:
    semantics = str(value or "close").lower().strip()
    if semantics not in {"open", "close"}:
        raise ValueError("bar_timestamp_semantics must be 'open' or 'close'")
    return semantics


def _signature(timestamps_ns: np.ndarray, symbols: list[str], *arrays: np.ndarray, metadata: str = "") -> str:
    h = hashlib.sha256()
    h.update(np.ascontiguousarray(timestamps_ns).view(np.uint8))
    h.update("|".join(symbols).encode("utf-8"))
    if metadata:
        h.update(str(metadata).encode("utf-8"))
    for arr in arrays:
        h.update(np.ascontiguousarray(arr).view(np.uint8))
    return h.hexdigest()
