"""Versioned, immutable modeled-path request for corrected event chronology."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json
from numbers import Integral

import numpy as np
import pandas as pd

from .generated_chronology_contracts import CHRONOLOGY_BUNDLE_FINGERPRINT, CHRONOLOGY_CLOCK_SPEC_JSON
from .market_tape import (
    is_positional_market_index,
    labeled_market_index,
    market_clock_column,
    market_utc_index,
    require_same_market_clock,
)
from .ohlcv_observations import require_executable_candles


EVENT_LIFECYCLE_V4_CHRONOLOGICAL = "event_lifecycle_v4_chronological"
CHRONOLOGICAL_CONTRACT_IDS=frozenset((EVENT_LIFECYCLE_V4_CHRONOLOGICAL,'event_lifecycle_v5_close_chronological'))
FOK_REPLACE_CAPABILITY = "native_event_chronological_fok_replace_v2"


def requires_fok_replace_capability(commands):
    from .orders import OrderAction
    from .schema import TimeInForce

    return any(command.action is OrderAction.REPLACE and command.tif is TimeInForce.FOK for command in commands)


def chronology_clock_spec():
    """An additive bundle; never rewrite the frozen native V2/V3 registry."""
    result = json.loads(CHRONOLOGY_CLOCK_SPEC_JSON)
    result["phase_sequence"] = tuple(result["phase_sequence"])
    return result


@dataclass(frozen=True, slots=True)
class ChronologicalOHLCV1:
    opening_ns: tuple[int, ...]
    path: str
    risk_source: str = "last"
    funding_settlement: str = "close"
    fill_capacity: object = None

    def __post_init__(self):
        if self.fill_capacity is not None:
            from .candle_capacity import CandleFillCapacityV1
            if not isinstance(self.fill_capacity,CandleFillCapacityV1):
                raise TypeError('fill_capacity requires CandleFillCapacityV1')
        if self.path not in {"OHLC", "OLHC"}:
            raise ValueError("chronology requires an explicit joint OHLC or OLHC path")
        if self.risk_source != "last" or self.funding_settlement != "close":
            raise ValueError("chronology supports last risk and modeled close settlement only")
        if not isinstance(self.opening_ns, tuple) or not self.opening_ns:
            raise ValueError("opening_ns requires a nonempty immutable tuple")
        if any(isinstance(value, bool) or not isinstance(value, Integral) for value in self.opening_ns):
            raise TypeError("opening_ns requires integer UTC nanoseconds")
        object.__setattr__(self, "opening_ns", tuple(map(int, self.opening_ns)))

    def __setstate__(self, state):
        names=('opening_ns','path','risk_source','funding_settlement','fill_capacity')
        if not isinstance(state,(list,tuple)) or len(state) not in (4,5):
            raise ValueError('unsupported chronology pickle state')
        for index,name in enumerate(names):
            object.__setattr__(self,name,state[index] if index<len(state) else None)
        self.__post_init__()

    @property
    def fingerprint(self):
        body = dict(contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL,
            bundle=CHRONOLOGY_BUNDLE_FINGERPRINT, path=self.path,
            opening_ns=[int(value) for value in self.opening_ns],
            risk_source=self.risk_source, funding_settlement=self.funding_settlement)
        if self.fill_capacity is not None:body['fill_capacity']=self.fill_capacity.to_metadata()
        return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()

    def to_metadata(self):
        result=dict(schema_version="chronological-ohlc-profile-v1",
            contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL, fingerprint=self.fingerprint,
            bundle_fingerprint=CHRONOLOGY_BUNDLE_FINGERPRINT, path=self.path,
            opening_ns=[int(value) for value in self.opening_ns], risk_source=self.risk_source,
            funding_settlement=self.funding_settlement, observed_path=False,
            command_timestamp_semantics="effective_bar_close_label",
            capacity_model="full_eligible_quantity_no_book", account_model="gross_cross_netting",
            liquidation_model="zero_equity_terminal_allocation", trigger_source="last")
        if self.fill_capacity is not None:
            result.update(capacity_model='predeclared-candle-capacity-v1',fill_capacity=self.fill_capacity.to_metadata())
        return result

    def validate_source(self, idx, symbols, closes, highs, lows, opens):
        for name, mapping in (("closes", closes), ("highs", highs), ("lows", lows), ("opens", opens)):
            _validate_observations(idx, symbols, mapping, name)

    def validate_open_source(self, idx, symbols, opens):
        _validate_observations(idx, symbols, opens, "opens")

    def validate_calendar(self, idx):
        closes = idx.as_unit("ns").asi8
        if idx.tz is None or len(closes) != len(self.opening_ns):
            raise ValueError("chronology requires aligned explicit UTC opening/closing clocks")
        previous = None
        for opening, closing in zip(self.opening_ns, closes):
            if opening <= np.iinfo(np.int64).min or opening >= closing or (previous is not None and opening < previous):
                raise ValueError("chronology opening/closing intervals overlap or are invalid")
            previous = closing

    def validate_market(self, idx, market, opens):
        if not market.idx.equals(idx):
            raise ValueError("chronology prepared market must use the full exact reporting calendar")
        self.validate_calendar(idx)
        arrays = [np.asarray(value) for value in (opens, market.highs, market.lows, market.closes)]
        shape = (len(idx), len(market.symbols))
        for observed in (market.observed_close, market.observed_hlc):
            if observed is not None and (observed.shape != shape or not observed.all()):
                raise ValueError("chronology prepared market requires an observed OHLC bar at every timestamp")
        if self.fill_capacity is not None:self.fill_capacity.validate_shape(*shape)
        if any(value.shape != shape or not np.isfinite(value).all() or np.any(value <= 0) for value in arrays):
            raise ValueError("chronology requires aligned finite positive OHLC arrays")
        if (np.shape(market.funding) != shape or not np.isfinite(market.funding).all()
            or np.shape(market.is_funding_bar) != (len(idx),)):
            raise ValueError("chronology requires aligned finite close-settlement rates")
        opening, high, low, close = arrays
        if np.any(high < np.maximum(opening, close)) or np.any(low > np.minimum(opening, close)) or np.any(low > high):
            raise ValueError("chronology requires a valid OHLC envelope")

    def validate_expiry(self, idx, command):
        if command.expires_at is None:
            return
        expiry = expiry_ns(command.expires_at)
        boundaries = {*self.opening_ns, *idx.as_unit("ns").asi8}
        if expiry not in boundaries:
            raise ValueError("chronology expiry must name an explicit opening or closing boundary")

    def prepare_order_tape(self, data, *, symbols, schedule, lookback_bars, producer, producer_sha256):
        """Seal V4 static commands from a producer called with declared market windows."""
        from .causal_order_tape import prepare_causal_order_tape

        return prepare_causal_order_tape(data, chronology=self, symbols=symbols, schedule=schedule,
                                        lookback_bars=lookback_bars, producer=producer,
                                        producer_sha256=producer_sha256)


def expiry_ns(value):
    timestamp = pd.Timestamp(value)
    if timestamp.tz is None:
        raise ValueError("chronology expiry requires an explicit timezone")
    return timestamp.as_unit("ns").value


def chronological_market_frames(data, *, symbols=None, datetime_index=None):
    """Bind each observed OHLCV row to its source clock before any alignment."""
    if isinstance(data, pd.DataFrame):
        names = tuple(symbols or ("asset",))
        if len(names) != 1:
            raise ValueError("chronology single DataFrame requires exactly one symbol")
        frames = {names[0]: data}
    elif isinstance(data, Mapping):
        names = tuple(symbols or data)
        if not names or len(set(names)) != len(names) or set(names) != set(data):
            raise ValueError("chronology symbols must match the supplied frames exactly")
        frames = data
    else:
        raise ValueError("chronology requires observed OHLC DataFrames")

    expected = None if datetime_index is None else _chronological_index(datetime_index).sort_values()
    normalized = {}
    for symbol in names:
        frame = frames[symbol]
        if not isinstance(frame, pd.DataFrame):
            raise ValueError(f"chronology requires an observed OHLC DataFrame for {symbol!r}")
        columns = frame.columns.map(lambda name: str(name).lower())
        if "mark_px" in columns:
            raise NotImplementedError("chronological OHLC cannot consume mark_px. Use native account mark events.")
        if not columns.is_unique:
            raise ValueError(f"chronology requires unique column names for {symbol!r}")
        missing = set(("open", "high", "low", "close")).difference(columns)
        if missing:
            raise ValueError(f"chronology missing required OHLC columns for {symbol!r}: {sorted(missing)}")

        require_executable_candles(frame, source=f"chronology {symbol!r}")
        item = frame.copy(deep=False)
        item.columns = columns
        clock = market_clock_column(columns)
        if clock is not None:
            index = _chronological_index(item[clock])
            labeled = labeled_market_index(item.index)
            if labeled is not None:
                require_same_market_clock(labeled, index)
            item = item.drop(columns=clock)
        elif is_positional_market_index(item.index):
            if datetime_index is None:
                raise ValueError(f"chronology requires a market calendar for {symbol!r}")
            index = _chronological_index(datetime_index)
        else:
            index = _chronological_index(item.index)
        if len(index) != len(item):
            raise ValueError(f"chronology calendar length differs from OHLC rows for {symbol!r}")
        item.index = index
        if not index.is_monotonic_increasing:
            item = item.sort_index()
        if expected is None:
            expected = item.index
        if not item.index.equals(expected):
            raise ValueError(f"chronology requires one exact OHLCV calendar for {symbol!r}")
        normalized[symbol] = item
    return normalized


def _chronological_index(source):
    index = market_utc_index(source, allow_missing=True)
    if len(index) == 0 or index.hasnans or not index.is_unique:
        raise ValueError("chronology market calendar requires nonempty, unique timestamps without NaT")
    return index


def _validate_observations(idx, symbols, mapping, name):
    if not isinstance(mapping, dict) or any(symbol not in mapping for symbol in symbols):
        raise ValueError(f"chronology requires explicit exact {name} for every symbol")
    for symbol in symbols:
        series = mapping[symbol]
        if not isinstance(series, pd.Series) or not series.index.equals(idx):
            raise ValueError(f"chronology {name} must use the exact reporting calendar")
        values = series.to_numpy()
        if (not np.issubdtype(values.dtype, np.number) or np.issubdtype(values.dtype, np.bool_)
            or not np.isfinite(values).all() or np.any(values <= 0)):
            raise ValueError(f"chronology {name} requires finite positive numeric observations")
