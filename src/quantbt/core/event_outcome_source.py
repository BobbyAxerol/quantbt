"""Detached native event facts and their exact completed-result binding."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from datetime import datetime
import hashlib
import json
import math

import numpy as np
import pandas as pd

from .bar_input_stream import BarInputAdmissionV1, BarInputStatusV1
from .outcome_source import OutcomeInvalid, OutcomeUnavailable, completed_paths_identity
from .schema import LiquiditySide, OrderSide


_SCHEMA = "quantbt.native_event.executed_outcomes.v1"
_COUNTERS = ("capture_limit", "bar_count", "processed_bar", "fill_count", "event_count",
             "retained_rows", "dropped_rows")
_AMOUNTS = ("initial_equity", "terminal_equity", "total_realized", "total_fee",
            "total_funding", "total_account_adjustment", "total_terminated_unrealized")
_FLAGS = ("complete", "invalid", "non_fill_liquidation")
_VECTORS = ("terminal_positions", "terminal_unrealized")
_BINDINGS = ("native_scope_identity", "native_calendar_identity")
_HEADER = {"schema", *_COUNTERS, *_AMOUNTS, *_FLAGS, *_VECTORS, *_BINDINGS}
_RULE_BINDINGS_V2=('source_binding_version','execution_contract_id','owned_execution_fingerprint','quantity_steps')
_AUTHORITY = dict(backend="native_event", execution_contract_id="event_lifecycle_v4_chronological",
                  report_level="audit", audit_sink="memory", native_event_backend_resolved="rust")


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def _finite(value, label):
    if (isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating))
            or not math.isfinite(value)):
        raise OutcomeInvalid("finite native event amount required: " + label)


def stream_outcome_identity(metadata, *, bars, fills):
    stream = metadata.get("native_bar_input_stream_v1")
    if not isinstance(stream, Mapping):
        raise OutcomeInvalid("native event outcome stream authority is missing")
    if (stream.get("schema") != "quantbt.native_event.bar_controller.v1"
            or stream.get("native_authority") != "FullSession"
            or stream.get("source_window") not in {"full_prepared_source_start_zero", "prepared_source_window_fresh_flat"}
            or type(stream.get("durable_callback_restore")) is not bool):
        raise OutcomeInvalid("exact native callback outcome stream authority required")
    if stream.get("input_finalized") is not True:
        raise OutcomeUnavailable("native bar stream inputs must be finalized")
    try:
        native = stream["native"]
        status = BarInputStatusV1.from_payload({"schema": "quantbt.native_event.bar_input_status.v1", **native})
        raw_admissions = stream["admissions"]
        if type(raw_admissions) not in (tuple, list) or len(raw_admissions) != status.generation:
            raise ValueError("complete native outcome stream admission list required")
        admissions = tuple(BarInputAdmissionV1.from_payload(receipt) for receipt in raw_admissions)
    except (ValueError, TypeError, KeyError) as error:
        raise OutcomeInvalid("invalid native callback outcome stream receipts") from error
    start, end = status.market_range
    if stream["source_window"] == "full_prepared_source_start_zero":
        coordinates_match = (start, end, status.source_bars) == (0, bars, bars)
    else:
        coordinates_match = (
            (metadata.get("window_start_bar"), metadata.get("window_end_bar")) == (start, end)
            and metadata.get("prepared_market_total_bars") == status.source_bars
            and metadata.get("window_account_policy") == "fresh_reset_flat"
        )
    if (not status.finalized or not coordinates_match or end - start != bars
            or status.committed_through != bars - 1
            or status.cumulative_work.original_nonzero_fills != fills
            or stream["durable_callback_restore"] is not (status.inherited_work is not None)):
        raise OutcomeInvalid("native outcome population, finalization or restore work differs from stream")
    if ((admissions and (admissions[0].previous_range[0] != start or admissions[-1] != status.last_admission))
            or any(row.generation != idx for idx, row in enumerate(admissions, 1))
            or any(left.market_range != right.previous_range for left, right in zip(admissions, admissions[1:]))):
        raise OutcomeInvalid("native outcome stream admission chain differs")
    identity = dict(schema="quantbt.native_event.outcome_stream_binding.v1",
                    native=asdict(status), admissions=tuple(map(asdict, admissions)),
                    restored=stream["durable_callback_restore"])
    if stream["source_window"] == "prepared_source_window_fresh_flat":
        identity["source_window"] = stream["source_window"]
    return _digest(identity)


def event_authority(result,source=None,*,binding=None):
    metadata = getattr(result, "metadata", None)
    authority=dict(_AUTHORITY)
    if type(source) in (EventOutcomeSourceV2, EventOutcomeSourceV3):
        binding={k:getattr(source,k) for k in _RULE_BINDINGS_V2}
    if binding is not None:
        if (not isinstance(binding,Mapping) or set(binding)!=set(_RULE_BINDINGS_V2)
                or binding['source_binding_version']!=2
                or binding['execution_contract_id'] not in ('event_lifecycle_v4_chronological','event_lifecycle_v5_close_chronological')):
            raise OutcomeInvalid('exact versioned native clock/rule binding required')
        authority['execution_contract_id']=binding['execution_contract_id']
        if not isinstance(metadata,Mapping) or metadata.get('native_event_outcome_binding_v2')!=dict(binding):
            raise OutcomeInvalid('native event clock/rule binding differs from source')
    elif isinstance(metadata,Mapping) and 'native_event_outcome_binding_v2' in metadata:
        raise OutcomeInvalid('native event rule-bound source cannot be downgraded to V1')
    if not isinstance(metadata, Mapping) or any(metadata.get(k) != v for k, v in authority.items()):
        raise OutcomeUnavailable("native event outcomes require matching Rust chronological memory audit authority")
    if metadata.get("audit_detail_truncated") is True:
        raise OutcomeUnavailable("native event actual fill detail is truncated")
    if type(source) is EventOutcomeSourceV3:
        if stream_outcome_identity(metadata, bars=source.bar_count, fills=source.fill_count) != source.stream_identity:
            raise OutcomeInvalid("native event outcome stream identity differs from source")
    elif source is not None and "native_bar_input_stream_v1" in metadata:
        raise OutcomeInvalid("native event stream outcome cannot use a fixed-input source")
    return metadata


def event_calendar(result):
    index = result.equity.index
    if not isinstance(index, pd.DatetimeIndex) or index.tz is None or len(index) == 0:
        raise OutcomeInvalid("native event full timezone-aware calendar required")
    clock = index.as_unit("ns").asi8
    if index.hasnans or not index.is_monotonic_increasing or not index.is_unique:
        raise OutcomeInvalid("native event calendar must be finite and strictly increasing")
    return tuple(map(int, clock))


def native_calendar_identity(calendar):
    from ..verification.canonical_trace_v2 import _stable_hash128
    payload = (b"QBT-EVENT-OUTCOME-CALENDAR-V1\0" + len(calendar).to_bytes(8, "little")
               + np.asarray(calendar, dtype="<i8").tobytes())
    return _stable_hash128(payload)


def event_path_identities(result, symbols):
    event_calendar(result)
    for name in ("equity", "fees", "funding"):
        values = getattr(result, name, None)
        if not isinstance(values, pd.Series) or values.shape != (len(result.equity),):
            raise OutcomeInvalid("native event full financial path required: " + name)
    if (not isinstance(getattr(result, "positions", None), pd.DataFrame)
            or result.positions.shape != (len(result.equity), len(symbols))):
        raise OutcomeInvalid("native event full position path required")
    try:
        paths = completed_paths_identity(result, symbols)
    except (TypeError, ValueError, OverflowError) as error:
        raise OutcomeInvalid("invalid native event completed financial paths") from error
    closes = getattr(result, "closes", None)
    if (not isinstance(closes, pd.DataFrame) or not closes.index.equals(result.equity.index)
            or tuple(closes.columns) != tuple("Close_" + s for s in symbols)):
        raise OutcomeInvalid("native event closes calendar/symbol identity mismatch")
    try:
        values = np.ascontiguousarray(closes.to_numpy(dtype=np.float64), dtype="<f8")
    except (TypeError, ValueError) as error:
        raise OutcomeInvalid("finite native event closes required") from error
    if not np.isfinite(values).all() or (values <= 0).any():
        raise OutcomeInvalid("finite positive native event closes required")
    return paths, hashlib.sha256(values.tobytes()).hexdigest()


def _public_id(value):
    if type(value) not in (type(None), str, int):
        raise OutcomeUnavailable("native event public IDs support exactly None/str/int")
    return [type(value).__name__, value]


def _provenance(value):
    """Type-tag public metadata; never stringify an unsupported identity."""
    if type(value) in (type(None), str, int, bool):
        return [type(value).__name__, value]
    if type(value) is float:
        _finite(value, "fill provenance")
        return ["float", value.hex()]
    if type(value) in (list, tuple):
        return [type(value).__name__, [_provenance(v) for v in value]]
    if type(value) is dict and all(type(k) is str for k in value):
        return ["dict", [[k, _public_id(v) if k.endswith("_id") else _provenance(v)]
                         for k, v in sorted(value.items())]]
    raise OutcomeUnavailable("unsupported native event public fill provenance")


def fill_timestamp_ns(fill):
    value = fill.timestamp
    if not isinstance(value, (pd.Timestamp, datetime)) or value.tzinfo is None or pd.isna(value):
        raise OutcomeInvalid("native event fill needs an aware modeled bar label")
    return int(pd.Timestamp(value).value)


def event_fills_identity(result):
    fills = getattr(result, "fills", None)
    if not isinstance(fills, (tuple, list)):
        raise OutcomeUnavailable("complete native event public fill population is not retained")
    rows = []
    for fill in fills:
        try:
            if (type(fill.symbol) is not str or not fill.symbol or type(fill.side) is not OrderSide
                    or type(fill.liquidity) is not LiquiditySide):
                raise OutcomeInvalid("native event public fill symbol/side/liquidity required")
            for name in ("qty", "price", "fee"):
                _finite(getattr(fill, name), "public fill " + name)
            if fill.qty <= 0 or fill.price <= 0 or fill.fee < 0:
                raise OutcomeInvalid("native event actual positive quantity/price and nonnegative fee required")
            rows.append([fill_timestamp_ns(fill), fill.symbol, fill.side.value, float(fill.qty).hex(),
                         float(fill.price).hex(), float(fill.fee).hex(), fill.liquidity.value,
                         _public_id(fill.order_id), _public_id(fill.trade_id), _provenance(fill.metadata)])
        except AttributeError as error:
            raise OutcomeInvalid("native event public fill fields are incomplete") from error
    return _digest(rows)


@dataclass(frozen=True, slots=True, kw_only=True)
class EventOutcomeSourceV1:
    currency: str
    symbols: tuple[str, ...]
    calendar_ns: tuple[int, ...]
    opening_ns: int
    closing_ns: int
    capture_limit: int
    bar_count: int
    processed_bar: int
    complete: bool
    initial_equity: float
    terminal_equity: float
    terminal_positions: tuple[float, ...]
    terminal_unrealized: tuple[float, ...]
    total_realized: float
    total_fee: float
    total_funding: float
    total_account_adjustment: float
    total_terminated_unrealized: float
    fill_count: int
    event_count: int
    retained_rows: int
    dropped_rows: int
    invalid: bool
    non_fill_liquidation: bool
    integer_data: bytes
    financial_data: bytes
    paths_identity: str
    closes_identity: str
    fills_identity: str
    market_identity: str
    policy_identity: str
    native_scope_identity: str
    native_calendar_identity: str
    schema: str = _SCHEMA
    producer: str = "native_event_v1"
    result_identity: str = field(init=False)

    def __post_init__(self):
        if self.schema != _SCHEMA or self.producer != "native_event_v1":
            raise OutcomeInvalid("unsupported native event outcome source/schema")
        for name in ("currency", "paths_identity", "closes_identity", "fills_identity", "market_identity", "policy_identity"):
            if type(getattr(self, name)) is not str or not getattr(self, name).strip():
                raise OutcomeInvalid("explicit native event source " + name + " required")
        for name in ("market_identity", "policy_identity"):
            value = getattr(self, name)
            if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
                raise OutcomeInvalid("native event SHA256 identity required: " + name)
        for name, size in (("native_scope_identity", 64), ("native_calendar_identity", 32)):
            value = getattr(self, name)
            if type(value) is not str or len(value) != size or any(c not in "0123456789abcdef" for c in value):
                raise OutcomeInvalid("native producer fingerprint required: " + name)
        if (type(self.symbols) is not tuple or not self.symbols
                or any(type(s) is not str or not s for s in self.symbols)
                or len(set(self.symbols)) != len(self.symbols)):
            raise OutcomeInvalid("unique immutable native event symbols required")
        for name in (*_COUNTERS, "opening_ns", "closing_ns"):
            if type(getattr(self, name)) is not int:
                raise OutcomeInvalid("exact native event integer required: " + name)
        if (not 1 <= self.capture_limit <= 16384 or self.bar_count < 1
                or not -1 <= self.processed_bar < self.bar_count
                or min(self.fill_count, self.event_count, self.retained_rows, self.dropped_rows) < 0
                or self.retained_rows > self.capture_limit
                or self.retained_rows + self.dropped_rows != self.event_count
                or self.fill_count > self.event_count):
            raise OutcomeInvalid("native event horizon/counters/row coverage mismatch")
        if (type(self.calendar_ns) is not tuple or len(self.calendar_ns) != self.bar_count
                or any(type(t) is not int for t in self.calendar_ns)
                or any(a >= b for a, b in zip(self.calendar_ns, self.calendar_ns[1:]))
                or (self.opening_ns, self.closing_ns) != (self.calendar_ns[0], self.calendar_ns[-1])):
            raise OutcomeInvalid("immutable full native event calendar required")
        if native_calendar_identity(self.calendar_ns) != self.native_calendar_identity:
            raise OutcomeInvalid("native producer calendar identity mismatch")
        for name in _FLAGS:
            if type(getattr(self, name)) is not bool:
                raise OutcomeInvalid("exact native event boolean required: " + name)
        for name in _AMOUNTS:
            if type(getattr(self, name)) not in (int, float):
                raise OutcomeInvalid("typed native event header amount required: " + name)
            _finite(getattr(self, name), name)
        if self.initial_equity <= 0 or self.total_fee < 0:
            raise OutcomeInvalid("native event opening equity/fee is invalid")
        for name in _VECTORS:
            values = getattr(self, name)
            if type(values) is not tuple or len(values) != len(self.symbols):
                raise OutcomeInvalid("immutable native event per-symbol terminal vectors required")
            for value in values:
                if type(value) not in (int, float):
                    raise OutcomeInvalid("typed native event terminal amount required: " + name)
                _finite(value, name)
        if (type(self.integer_data) is not bytes or type(self.financial_data) is not bytes
                or len(self.integer_data) != self.retained_rows * 5 * 8
                or len(self.financial_data) != self.retained_rows * 8 * 8):
            raise OutcomeInvalid("exact immutable native event fact buffers required")
        if not np.isfinite(self.financial_rows()).all():
            raise OutcomeInvalid("native event facts contain nonfinite amounts")
        object.__setattr__(self, "result_identity", _digest(self.to_metadata()))

    def integer_rows(self):
        return np.frombuffer(self.integer_data, dtype="<i8").reshape(self.retained_rows, 5)

    def financial_rows(self):
        return np.frombuffer(self.financial_data, dtype="<f8").reshape(self.retained_rows, 8)

    def to_metadata(self):
        data = {k: getattr(self, k) for k in self.__dataclass_fields__
                if k not in {"integer_data", "financial_data", "calendar_ns", "result_identity"}}
        for name in ("symbols", *_VECTORS):
            data[name] = list(data[name])
        data.update(integer_data_sha256=hashlib.sha256(self.integer_data).hexdigest(),
                    financial_data_sha256=hashlib.sha256(self.financial_data).hexdigest(),
                    calendar_sha256=hashlib.sha256(np.array(self.calendar_ns, dtype="<i8").tobytes()).hexdigest(),
                    fact_bytes=len(self.integer_data) + len(self.financial_data))
        if hasattr(self, "result_identity"):
            data["result_identity"] = self.result_identity
        return data


@dataclass(frozen=True,slots=True,kw_only=True)
class EventOutcomeSourceV2(EventOutcomeSourceV1):
    """Same actual-delta facts, additionally bound to native clock/lot rules."""
    source_binding_version: int = 2
    execution_contract_id: str
    owned_execution_fingerprint: str
    quantity_steps: tuple[float,...]

    def __post_init__(self):
        from .generated_owned_execution_contracts import OWNED_EXECUTION_FINGERPRINT
        if (type(self.source_binding_version) is not int or self.source_binding_version!=2
                or self.execution_contract_id not in ('event_lifecycle_v4_chronological','event_lifecycle_v5_close_chronological')
                or self.owned_execution_fingerprint!=OWNED_EXECUTION_FINGERPRINT
                or type(self.quantity_steps) is not tuple or len(self.quantity_steps)!=len(self.symbols)
                or any(type(q) is not float or not math.isfinite(q) or q<0. for q in self.quantity_steps)):
            raise OutcomeInvalid('invalid native clock/quantity/owned-execution rule binding')
        EventOutcomeSourceV1.__post_init__(self)


@dataclass(frozen=True, slots=True, kw_only=True)
class EventOutcomeSourceV3(EventOutcomeSourceV2):
    """Native outcome rows bound to the complete finalized input stream."""

    stream_identity: str

    def __post_init__(self):
        if (type(self.stream_identity) is not str or len(self.stream_identity) != 64
                or any(c not in "0123456789abcdef" for c in self.stream_identity)):
            raise OutcomeInvalid("native outcome stream SHA256 identity required")
        EventOutcomeSourceV2.__post_init__(self)


def build_event_outcome_source(*, payload, result, currency, market_identity, policy_identity):
    """Bind a native snapshot, without importing an account or replaying prices."""
    if payload is None:
        raise OutcomeUnavailable("native event outcome snapshot is not retained")
    if type(payload) is not dict or set(payload) != {"header", "integers", "financial"}:
        raise OutcomeInvalid("exact native event payload fields required")
    header = payload["header"]
    v2=type(header) is dict and header.get('source_binding_version')==2
    expected=_HEADER|set(_RULE_BINDINGS_V2) if v2 else _HEADER
    if type(header) is not dict or set(header) != expected or header["schema"] != _SCHEMA:
        raise OutcomeInvalid("exact native event header fields/schema required")
    if header["invalid"] is True:
        raise OutcomeInvalid("native event outcome arithmetic is invalid")
    rows = header["retained_rows"]
    integer, financial = payload["integers"], payload["financial"]
    if (type(rows) is not int or not 0 <= rows <= 16384
            or type(integer) is not np.ndarray or type(financial) is not np.ndarray
            or integer.dtype != np.dtype("<i8") or financial.dtype != np.dtype("<f8")
            or integer.shape != (rows, 5) or financial.shape != (rows, 8)):
        raise OutcomeInvalid("native event fact dtype/shape mismatch; no implicit casting")
    binding={k:header[k] for k in _RULE_BINDINGS_V2} if v2 else None
    if binding is not None:binding['quantity_steps']=tuple(binding['quantity_steps'])
    metadata = event_authority(result,binding=binding)
    if header["native_scope_identity"] != metadata.get("native_event_outcome_scope_identity"):
        raise OutcomeInvalid("native producer scope identity mismatch")
    for name, expected in (("market", market_identity), ("policy", policy_identity)):
        if metadata.get("native_event_outcome_" + name + "_identity") != expected:
            raise OutcomeInvalid("native event " + name + " identity mismatch")
    symbols = tuple(result.symbols)
    calendar = event_calendar(result)
    if native_calendar_identity(calendar) != header["native_calendar_identity"]:
        raise OutcomeInvalid("native producer calendar identity mismatch")
    if type(header["bar_count"]) is int and len(calendar) != header["bar_count"]:
        raise OutcomeUnavailable("automatic native event outcomes require the exact full executed scope")
    paths, closes = event_path_identities(result, symbols)
    values = dict(header)
    if v2:values['quantity_steps']=tuple(values['quantity_steps'])
    for name in _VECTORS:
        if type(values[name]) not in (tuple, list):
            raise OutcomeInvalid("native event terminal header vectors required")
        values[name] = tuple(values[name])
    source_type = EventOutcomeSourceV2 if v2 else EventOutcomeSourceV1
    if "native_bar_input_stream_v1" in metadata:
        if not v2:
            raise OutcomeUnavailable("native stream outcomes require owned execution rule binding")
        values["stream_identity"] = stream_outcome_identity(metadata, bars=header["bar_count"], fills=header["fill_count"])
        source_type = EventOutcomeSourceV3
    source = source_type(currency=currency, symbols=symbols, calendar_ns=calendar,
        opening_ns=calendar[0], closing_ns=calendar[-1], **values,
        integer_data=integer.tobytes(order="C"), financial_data=financial.tobytes(order="C"),
        paths_identity=paths, closes_identity=closes, fills_identity=event_fills_identity(result),
        market_identity=market_identity, policy_identity=policy_identity)
    from .event_outcomes import produce_event_outcomes
    try:
        produce_event_outcomes(result, source)
    except OutcomeUnavailable as error:
        error.executed_outcome_source = source
        raise
    return source
