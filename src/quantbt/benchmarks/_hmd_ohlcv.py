"""Manifest-bound crypto OHLCV for opt-in research and benchmark consumers."""

from __future__ import annotations

from hashlib import sha256
from importlib.metadata import version
import json
import os
import re

import numpy as np
import pandas as pd


OHLCV = ("open", "high", "low", "close", "volume")
_COLUMNS = ("time", "symbol", *OHLCV)
_MINUTE = pd.Timedelta(minutes=1)
_ROLLUP = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
_READERS = {
    ("binance", "perpetual"): "CryptoBinance1m",
    ("binance", "spot"): "CryptoBinanceSpot1m",
    ("okx", "perpetual"): "CryptoOKX1m",
}


def _read_bounds(symbol, start, end):
    return {
        "symbols": symbol,
        "start_date": start.tz_localize(None).isoformat(sep=" "),
        "end_date": (end - pd.Timedelta(milliseconds=1)).tz_localize(None).isoformat(sep=" "),
        "check_val": True,
    }


def _validated_ohlcv(raw, symbol, start, end, interval):
    if len(raw) == 0:
        index = pd.DatetimeIndex([], tz="UTC", name="datetime")
        return pd.DataFrame(columns=["symbol", *OHLCV], index=index)

    frame = raw.loc[:, ["symbol", *OHLCV]].copy()
    frame.index = pd.DatetimeIndex(pd.to_datetime(raw["time"], utc=True), name="datetime")
    index = frame.index
    if (not frame["symbol"].eq(symbol).fillna(False).all() or index.hasnans or not index.is_unique
            or (index < start).any() or (index >= end).any() or not index.equals(index.floor(interval))):
        raise ValueError("HMD returned a mismatched symbol or UTC bar calendar")
    values = frame.loc[:, list(OHLCV)].to_numpy(dtype=np.float64)
    if (not np.isfinite(values).all() or (values[:, :4] <= 0).any() or (values[:, 4] < 0).any()
            or (values[:, 1] < values[:, [0, 2, 3]].max(axis=1)).any()
            or (values[:, 2] > values[:, [0, 1, 3]].min(axis=1)).any()):
        raise ValueError("HMD returned invalid OHLCV")
    return frame.sort_index()


def _load_binance_resampled(reader, symbol, start, end, interval):
    # The SDK's Binance resampler drops the source-minute count. Read projected
    # minutes in monthly windows and carry counts across partition boundaries.
    chunks = []
    while start < end:
        stop = min(end, start.normalize() + pd.offsets.MonthBegin())
        raw = reader.load(**_read_bounds(symbol, start, stop), columns=_COLUMNS)
        minutes = _validated_ohlcv(raw, symbol, start, stop, _MINUTE)
        if not minutes.empty:
            values = minutes.loc[:, list(OHLCV)].astype(np.float64, copy=False)
            groups = values.groupby(minutes.index.floor(interval))
            bars = groups.agg(_ROLLUP)
            bars["observed_bars"] = groups.size()
            chunks.append(bars)
        start = stop

    if not chunks:
        return pd.DataFrame(columns=_COLUMNS)
    bars = pd.concat(chunks)
    if bars.index.has_duplicates:
        bars = bars.groupby(level=0, sort=False).agg({**_ROLLUP, "observed_bars": "sum"})
    expected = interval // _MINUTE
    incomplete = bars["observed_bars"].ne(expected)
    if incomplete.any():
        opening = bars.index[incomplete][0]
        observed = bars.at[opening, "observed_bars"]
        raise ValueError(f"HMD returned an incomplete Binance bar at {opening.isoformat()} "
                         f"({observed} of {expected} minutes)")
    bars["symbol"] = symbol
    return bars.reset_index(names="time")


def load_hmd_ohlcv(
    venue: str,
    market: str,
    symbol: str,
    *,
    start,
    end,
    timeframe: str = "1min",
) -> pd.DataFrame:
    """Read one native symbol over a half-open range of UTC bar openings."""
    reader_name = _READERS.get((venue, market))
    if reader_name is None or not isinstance(symbol, str) or not symbol.strip():
        raise ValueError("declare a supported HMD venue, market and native symbol")
    if venue == "binance" and re.fullmatch(r"[A-Z0-9]+_[0-9]{6}", symbol.strip().upper()):
        raise ValueError(f"Binance quarterly symbol {symbol!r} is unsupported on the {market} HMD route")
    start, end = pd.to_datetime(start, utc=True), pd.to_datetime(end, utc=True)
    interval = pd.Timedelta(timeframe)
    if (pd.isna(start) or pd.isna(end) or pd.isna(interval) or interval < _MINUTE
            or interval % _MINUTE or start >= end
            or start.floor(interval) != start or end.floor(interval) != end):
        raise ValueError("HMD requires a nonempty UTC range aligned to whole-minute bar boundaries")
    root = os.environ.get("HISTORICAL_MARKET_DATA_ROOT")
    if not root:
        raise RuntimeError("set HISTORICAL_MARKET_DATA_ROOT to the HMD read-only mount")
    try:
        import primus.historical_market_data as hmd
        from storage_manifest import release_manifest_path, validate_accepted_release_manifest
    except ModuleNotFoundError as error:
        if error.name not in {"primus", "primus.historical_market_data", "storage_manifest"}:
            raise
        raise RuntimeError("use an environment with the Primus HMD SDK installed") from error

    manifest_path = release_manifest_path(root)
    manifest_bytes = manifest_path.read_bytes()
    manifest = validate_accepted_release_manifest(json.loads(manifest_bytes))
    reader = getattr(hmd, reader_name)()
    dataset = reader.DATASET_ID if venue == "okx" else reader.RELEASE_DATASET_ID
    if interval == _MINUTE:
        engine = "sdk_load"
        raw = reader.load(**_read_bounds(symbol, start, end), columns=_COLUMNS)
    elif venue == "binance":
        engine = "pandas"
        raw = _load_binance_resampled(reader, symbol, start, end, interval)
    else:
        engine = "duckdb"
        raw = reader.load_resampled(
            **_read_bounds(symbol, start, end), timeframe=timeframe, engine=engine,
            columns=(*_COLUMNS, "observed_bars"),
        )
        if not raw["observed_bars"].eq(interval // _MINUTE).fillna(False).all():
            raise ValueError("HMD returned an incomplete OKX bar")
    if manifest_path.read_bytes() != manifest_bytes:
        raise RuntimeError("HMD release manifest changed during the read")

    frame = _validated_ohlcv(raw, symbol, start, end, interval)
    frame.attrs["hmd"] = {
        "dataset": dataset, "venue": venue, "market": market, "symbol": symbol,
        "sdk_version": version("primus-historical-market-data"), "reader_engine": engine,
        "snapshot_id": raw.attrs.get("snapshot_id"), "manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "manifest_updated_at": manifest.get("updated_at", manifest["created_at"]),
        "start_utc": start.isoformat(), "end_exclusive_utc": end.isoformat(), "timeframe": timeframe,
    }
    return frame
