"""V4 static command custody for a producer given only its declared market window."""
from dataclasses import dataclass, fields
from hashlib import sha256
import json

import numpy as np
import pandas as pd

from .event_chronology_contract import ChronologicalOHLCV1
from .order_compiler import validate_v4_effective_labels
from .orders import OrderActivationPolicy, OrderAction, OrderCommand
from .schema import OrderSide, OrderType, TimeInForce


_SCHEMA = "quantbt.v4-static-producer-tape.v1"
_MARKET_COLUMNS = ("open", "high", "low", "close", "volume")
_COMMAND_ENUMS = dict(action=OrderAction, activation_policy=OrderActivationPolicy, side=OrderSide,
                      order_type=OrderType, tif=TimeInForce)
# Keep the canonical V1 representation of ordinary commands byte-identical.
_COMMAND_FIELDS = tuple(field.name for field in fields(OrderCommand) if field.name != "venue_digest")
_NESTED = ("actual_fill_group", "owned_protection", "portfolio_target")


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _hash(value):
    return sha256(_canonical(value).encode("ascii")).hexdigest()


def _require_sha(value, name):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError(f"causal tape requires a pinned {name} SHA-256")


def _clock(value):
    if type(value) is int:
        return value
    stamp = pd.Timestamp(value)
    if stamp.tz is None or pd.isna(stamp):
        raise ValueError("causal tape requires an explicit aware UTC clock")
    return stamp.value


def _command_record(command):
    if type(command) is not OrderCommand or any(getattr(command, key) is not None for key in _NESTED):
        raise ValueError("causal tape v1 requires ordinary typed V4 lifecycle commands")
    body = {key: getattr(command, key) for key in _COMMAND_FIELDS}
    if command.venue_digest is not None:
        body["venue_digest"] = command.venue_digest
    for key in ("timestamp", "expires_at"):
        if body[key] is not None:
            body[key] = _clock(body[key])
    for key, enum in _COMMAND_ENUMS.items():
        if body[key] is not None:
            if not isinstance(body[key], enum):
                raise TypeError(f"causal tape requires a canonical {key} enum")
            body[key] = body[key].value
    return json.loads(_canonical(body))


def _command(body):
    if type(body) is not dict or body.keys() - {"venue_digest"} != set(_COMMAND_FIELDS):
        raise ValueError("causal tape command field mismatch")
    values = dict(body)
    for key in ("timestamp", "expires_at"):
        if values[key] is not None:
            values[key] = pd.Timestamp(values[key], unit="ns", tz="UTC")
    for key, enum in _COMMAND_ENUMS.items():
        if values[key] is not None:
            values[key] = enum(values[key])
    command = OrderCommand(**values)
    if _canonical(_command_record(command)) != _canonical(body):
        raise ValueError("causal tape command is not canonical")
    return command


@dataclass(frozen=True, slots=True)
class ProducerWindowV1:
    effective_close_ns: int
    cutoff_ns: int
    symbols: tuple[str, ...]
    columns: tuple[str, ...]
    open_ns: tuple[int, ...]
    close_ns: tuple[int, ...]
    market: tuple[tuple[tuple[float, ...], ...], ...]
    # market[symbol_index][bar_index][column_index]. All values are detached.

    @property
    def identity(self):
        return _hash([self.effective_close_ns, self.cutoff_ns, self.symbols, self.columns,
                      self.open_ns, self.close_ns, self.market])


class _Market:
    def __init__(self, data, chronology, symbols):
        if type(chronology) is not ChronologicalOHLCV1:
            raise ValueError("causal producer tape requires V4 chronological OHLCV")
        if (type(symbols) is not tuple or not symbols or
                any(type(symbol) is not str or not symbol for symbol in symbols)
                or len(set(symbols)) != len(symbols)):
            raise ValueError("causal tape requires an ordered immutable symbol roster")
        self.direct = isinstance(data, pd.DataFrame)
        if self.direct and len(symbols) == 1:
            data = {symbols[0]: data}
        if not isinstance(data, dict) or set(data) != set(symbols) or any(
                not isinstance(frame, pd.DataFrame) or not frame.columns.is_unique
                for frame in data.values()):
            raise ValueError("causal tape requires an exact data frame for every symbol")
        idx = data[symbols[0]].index
        if (not isinstance(idx, pd.DatetimeIndex) or idx.tz is None or not idx.is_monotonic_increasing
                or not idx.is_unique or idx.hasnans or any(not frame.index.equals(idx) for frame in data.values())):
            raise ValueError("causal tape requires one exact strictly ordered aware close calendar")
        chronology.validate_calendar(idx)
        columns = _MARKET_COLUMNS if "volume" in data[symbols[0]] else _MARKET_COLUMNS[:-1]
        arrays = []
        for symbol in symbols:
            frame = data[symbol]
            if set(frame.columns) != set(columns):
                raise ValueError("causal tape requires exact lowercase OHLC and optional volume columns; use the index for time")
            series = tuple(frame[column].to_numpy() for column in columns)
            if any(array.dtype.kind not in "iuf" for array in series):
                raise ValueError("causal market columns require real numeric values")
            array = np.ascontiguousarray(np.column_stack(series), dtype="<f8")
            if (not np.isfinite(array).all() or np.any(array[:, :4] <= 0.)
                    or np.any(array[:, 1] < np.maximum(array[:, 0], array[:, 3]))
                    or np.any(array[:, 2] > np.minimum(array[:, 0], array[:, 3]))
                    or len(columns) == 5 and np.any(array[:, 4] < 0.)):
                raise ValueError("causal tape requires finite valid modeled OHLCV")
            arrays.append(array)
        self.idx = idx.as_unit("ns").tz_convert("UTC").copy(deep=True)
        self.opens, self.closes = tuple(map(int, chronology.opening_ns)), self.idx.asi8
        self.symbols, self.columns, self.arrays = symbols, columns, tuple(arrays)
        self.identity = _hash([chronology.fingerprint, symbols, columns, self.closes.tolist(),
                               [sha256(array.tobytes()).hexdigest() for array in arrays]])

    def execution_data(self):
        frames = {symbol: pd.DataFrame(array, index=self.idx, columns=self.columns)
                  for symbol, array in zip(self.symbols, self.arrays, strict=True)}
        return frames[self.symbols[0]] if self.direct else frames

    def window_bounds(self, close, cutoff, lookback_bars):
        if type(close) is not int or type(cutoff) is not int or cutoff > close:
            raise ValueError("causal producer requires ordered integer decision clocks")
        decision = int(self.closes.searchsorted(close))
        if decision >= len(self.closes) or self.closes[decision] != close:
            raise ValueError("causal producer decision must use an exact V4 close label")
        if cutoff > self.opens[decision]:
            raise ValueError("causal producer cutoff must precede or equal the effective V4 Open")
        stop = int(self.closes.searchsorted(cutoff, side="right"))
        if stop == 0:
            raise ValueError("causal producer needs a market observation available at cutoff")
        return max(0, stop - lookback_bars), stop

    def window(self, close, cutoff, bounds):
        start, stop = bounds
        return ProducerWindowV1(close, cutoff, self.symbols, self.columns, self.opens[start:stop],
                                tuple(map(int, self.closes[start:stop])),
                                tuple(tuple(map(tuple, array[start:stop].tolist())) for array in self.arrays))


@dataclass(frozen=True, slots=True, init=False)
class CausalOrderTapeV1:
    """A sealed producer tape, portable without a callable or strategy state."""

    payload: str

    @property
    def identity(self):
        return sha256(self.payload.encode("ascii")).hexdigest()

    @classmethod
    def _seal(cls, payload):
        if type(payload) is not str:
            raise TypeError("causal tape requires canonical JSON text")
        tape = object.__new__(cls)
        object.__setattr__(tape, "payload", payload)
        tape._body()
        return tape

    @classmethod
    def from_json(cls, payload, *, expected_sha256):
        _require_sha(expected_sha256, "tape")
        if type(payload) is not str:
            raise TypeError("causal tape requires canonical JSON text")
        tape = cls._seal(payload)
        if tape.identity != expected_sha256:
            raise ValueError("causal tape does not match its independent custody digest")
        return tape

    def _body(self):
        body = json.loads(self.payload)
        if (type(body) is not dict or set(body) != {"schema", "producer_sha256", "market_sha256", "lookback_bars",
                                                   "batches", "commands"}
                or body["schema"] != _SCHEMA or _canonical(body) != self.payload):
            raise ValueError("causal tape requires its exact canonical payload")
        _require_sha(body["producer_sha256"], "producer")
        _require_sha(body["market_sha256"], "market")
        if type(body["lookback_bars"]) is not int or body["lookback_bars"] <= 0:
            raise ValueError("causal tape requires positive declared lookback bars")
        if type(body["batches"]) is not list or not body["batches"] or type(body["commands"]) is not list:
            raise ValueError("causal tape requires a nonempty registered decision schedule")
        return body

    def bind(self, data, chronology, symbols):
        body = self._body()
        market = _Market(data, chronology, symbols)
        if body["market_sha256"] != market.identity:
            raise ValueError("causal tape market, symbol or V4 chronology identity mismatch")
        cursor, previous = 0, None
        commands = tuple(_command(row) for row in body["commands"])
        for batch in body["batches"]:
            if (type(batch) is not list or len(batch) != 5 or type(batch[3]) is not int
                    or type(batch[4]) is not int):
                raise ValueError("causal tape decision row schema mismatch")
            close, cutoff, prefix_sha256, start, end = batch
            bounds = market.window_bounds(close, cutoff, body["lookback_bars"])
            context = market.window(close, cutoff, bounds)
            if (context.identity != prefix_sha256 or start != cursor or not start <= end <= len(commands)
                    or previous is not None and close <= previous
                    or any(_clock(command.timestamp) != close for command in commands[start:end])):
                raise ValueError("causal tape prefix, schedule or command membership mismatch")
            cursor, previous = end, close
        if cursor != len(commands):
            raise ValueError("causal tape does not bind every command to a decision")
        validate_v4_effective_labels(chronology, market.idx, commands)
        for command in commands:
            chronology.validate_expiry(market.idx, command)
        provenance = dict(schema=_SCHEMA, source="registered_producer_prefix_delivery",
                          tape_sha256=self.identity, producer_sha256=body["producer_sha256"],
                          market_sha256=market.identity, lookback_bars=body["lookback_bars"],
                          batches=body["batches"])
        return market.execution_data(), commands, provenance


def prepare_causal_order_tape(data, *, chronology, symbols, schedule, lookback_bars, producer, producer_sha256):
    """Call a producer on immutable close-available windows and seal its exact output."""
    _require_sha(producer_sha256, "producer")
    if not callable(producer) or type(lookback_bars) is not int or lookback_bars <= 0:
        raise ValueError("causal tape requires a producer and positive declared lookback bars")
    if type(schedule) is not tuple or not schedule or any(
            type(decision) is not tuple or len(decision) != 2 for decision in schedule):
        raise ValueError("causal tape requires immutable (effective close, cutoff) decisions")
    market = _Market(data, chronology, symbols)
    decisions = tuple((_clock(close), _clock(cutoff)) for close, cutoff in schedule)
    if any(a[0] >= b[0] for a, b in zip(decisions, decisions[1:])):
        raise ValueError("causal tape decisions must have strictly increasing close labels")
    bounds = tuple(market.window_bounds(close, cutoff, lookback_bars) for close, cutoff in decisions)
    outputs, batches = [], []
    for (close, cutoff), window_bounds in zip(decisions, bounds, strict=True):
        context = market.window(close, cutoff, window_bounds)
        commands = producer(context)
        if type(commands) is not tuple:
            raise ValueError("causal producer must return an immutable command tuple")
        start = len(outputs)
        for command in commands:
            record = _command_record(command)
            if record["timestamp"] != close:
                raise ValueError("causal producer command must use its registered V4 close label")
            outputs.append(record)
        batches.append((close, cutoff, context.identity, start, len(outputs)))
    tape = CausalOrderTapeV1._seal(_canonical(dict(schema=_SCHEMA, producer_sha256=producer_sha256,
        market_sha256=market.identity, lookback_bars=lookback_bars, batches=batches, commands=outputs)))
    tape.bind(data, chronology, symbols)
    return tape
