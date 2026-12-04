"""Closed, source-only FullCodec result transport (not an execution endpoint).

Record construction deliberately uses object.__new__/object.__setattr__, never
__init__ or __post_init__: captured state is not repaired or recomputed. The
TRANSPORT_CONSTRUCTION constant records that policy without adding result fields.

Only captured value state and explicit graph identity are restored. FullCodec
omits pandas frequency, RangeIndex parameters, array strides/writeability and
storage sharing between distinct objects. Frequency is therefore unset; arrays
are independent C-order writable buffers. RangeIndex is accepted only with at
least two values and unit positive/negative step, where start/stop/step are
uniquely recoverable. Other ranges require a separately versioned producer
custody sidecar, not inference. Extension pandas dtypes and object-containing
structured numpy dtypes require such a sidecar too. Scalar timestamp ISO leaves
capture an offset, not a named timezone or original scalar resolution.
Any contract requiring original frequency, strides, writeability or storage
aliasing also requires that sidecar; this API does not qualify such a contract.

The versioned capture_result wrapper additionally retains exact index parameters
and frequency from the producer. It does not add unrecorded memory layout state.
Input is a FullCodec graph/wrapper, JSON text/bytes, or one gzip JSON member.
max_nodes counts all wire values; max_depth counts wire nesting; max_bytes
charges wire scalar bytes/container slots plus reconstructed buffers. These are
conservative transport budgets, not a process RSS guarantee. No input file is
opened; timezone resolution uses the local timezone database.
"""
from __future__ import annotations

import base64
import binascii
from dataclasses import fields
from datetime import date, datetime, timedelta
from functools import lru_cache
import hashlib
import json
import math
import re
import zlib
from zoneinfo import ZoneInfo


TRANSPORT_CONSTRUCTION = "validated-field-set/object.__new__/no-post-init"
TRANSPORT_SCHEMA = "quantbt.q121166.public_result_transport.v1"
_BASE = (
    "equity returns positions closes symbols initial_capital leverage liquidated "
    "liquidation_bar orders fills trades fees funding margin diagnostics metadata"
).split()
_OPTIONS = (
    "fills_report packages_report cash_report marks_report greeks_report "
    "settlements_report margin_report attribution_report hedge_report "
    "option_equity combined_equity combined_returns run_manifest"
).split()
_RECORD_NAMES = frozenset((
    "quantbt.core.results.BacktestResultV2", "quantbt.core.results.OptionBacktestResult",
    "quantbt.core.intrabar_reference.IntrabarFill", "quantbt.core.orders.Fill",
))
_PANDAS = {
    "pandas.core.frame.DataFrame": "frame",
    "pandas.core.series.Series": "series",
    "pandas.core.indexes.base.Index": "index",
    "pandas.core.indexes.range.RangeIndex": "range",
    "pandas.core.indexes.datetimes.DatetimeIndex": "datetimeindex",
}
_KINDS = {"builtins.list": "list", "builtins.tuple": "tuple",
          "builtins.dict": "dict", "numpy.ndarray": "array", **_PANDAS}


class ResultCodecError(ValueError):
    """Incomplete, unsupported, malformed or out-of-budget transport state."""


def _require(ok, message):
    if not ok:
        raise ResultCodecError(message)


@lru_cache(maxsize=1)
def _trusted_registry():
    # These fixed imports are the entire record/enum registry, never wire names.
    import numpy as np
    import pandas as pd
    from quantbt.core.results import BacktestResultV2, OptionBacktestResult
    from quantbt.core.intrabar_reference import IntrabarFill, IntrabarFillReason
    from quantbt.core.orders import Fill
    from quantbt.core.schema import OrderSide, LiquiditySide

    records = {}
    for cls in (BacktestResultV2, OptionBacktestResult, IntrabarFill, Fill):
        name = cls.__module__ + "." + cls.__qualname__
        records[name] = (cls, frozenset(f.name for f in fields(cls)))
    _require(records["quantbt.core.results.BacktestResultV2"][1] == frozenset(_BASE),
             "trusted base field schema changed")
    _require(records["quantbt.core.results.OptionBacktestResult"][1]
             == frozenset(_BASE + _OPTIONS), "trusted options field schema changed")
    enums = {cls.__qualname__: cls for cls in
             (IntrabarFillReason, OrderSide, LiquiditySide)}
    return np, pd, records, enums


def _keys(value, names):
    _require(type(value) is dict and set(value) == set(names.split()),
             "unexpected or missing fields: " + names)


def _json_pairs(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ResultCodecError("non-JSON numeric constant: " + value)


def _input(encoded, limit):
    if type(encoded) in (bytes, str):
        _require(len(encoded.encode("utf-8") if type(encoded) is str else encoded) <= limit, "input byte limit")
        if type(encoded) is bytes and encoded.startswith(b"\x1f\x8b"):
            unpack = zlib.decompressobj(16 + zlib.MAX_WBITS)
            encoded = unpack.decompress(encoded, limit + 1)
            _require(len(encoded) <= limit and unpack.eof and not unpack.unused_data
                     and not unpack.unconsumed_tail, "gzip size/trailing/member error")
        return json.loads(encoded, object_pairs_hook=_json_pairs,
                          parse_constant=_reject_constant)
    _require(type(encoded) is dict, "expected FullCodec graph or JSON")
    return encoded


class _Decoder:
    def __init__(self, max_nodes, max_bytes, max_depth):
        for limit in (max_nodes, max_bytes, max_depth):
            _require(type(limit) is int and limit >= 0, "invalid resource limit")
        self.max_nodes, self.max_bytes, self.max_depth = max_nodes, max_bytes, max_depth
        self.used = 0
        self.memo = {}
        self.index_custody = {}

    def charge(self, size):
        _require(size >= 0 and size <= self.max_bytes - self.used, "byte limit")
        self.used += size

    def preflight(self, root):
        stack, active, identifiers, references = [(root, 0, False)], set(), set(), set()
        count = 0
        self.index_types = {}
        while stack:
            value, depth, leaving = stack.pop()
            if leaving:
                active.remove(id(value))
                continue
            count += 1
            _require(count <= self.max_nodes, "node limit")
            _require(depth <= self.max_depth, "depth limit")
            cls = type(value)
            _require(cls in (dict, list, tuple, str, int, float, bool, type(None)),
                     "non-wire Python value")
            if cls in (dict, list, tuple):
                _require(id(value) not in active, "cyclic wire container")
                _require(len(value) <= self.max_nodes - count, "node limit")
                active.add(id(value))
                stack.append((value, depth, True))
                self.charge(8 * len(value))
                if cls is dict:
                    _require(all(type(k) is str for k in value), "wire keys must be strings")
                    _require(not ({"capture_errors", "native_capture_errors"} & value.keys()),
                             "incomplete capture")
                    for key in value:
                        self.charge(len(key.encode("utf-8")))
                    if "$id" in value:
                        _keys(value, "$id type value")
                        key, kind = value["$id"], value["type"]
                        _require(type(key) is str and re.fullmatch(r"0|[1-9][0-9]*", key),
                                 "invalid graph ID")
                        _require(key not in identifiers, "duplicate graph ID")
                        _require(type(kind) is str and (kind in _KINDS or kind in _RECORD_NAMES),
                                 "unknown graph type")
                        identifiers.add(key)
                        if kind in (_name for _name,category in _PANDAS.items() if category in ("range","datetimeindex")):
                            self.index_types[key] = kind
                    if "$ref" in value:
                        _keys(value, "$ref")
                        _require(type(value["$ref"]) is str, "invalid graph reference")
                        references.add(value["$ref"])
                    children = value.values()
                else:
                    children = value
                stack.extend((item, depth + 1, False) for item in reversed(list(children)))
            elif cls is str:
                self.charge(len(value.encode("utf-8")))
            elif cls is int:
                self.charge(max(8, (value.bit_length() + 7) // 8))
            elif cls is float:
                _require(math.isfinite(value), "untagged nonfinite scalar")
                self.charge(8)
        _require(references <= identifiers, "dangling graph reference")

    def custody(self, wrapper):
        _keys(wrapper, "schema graph index_custody")
        _require(wrapper["schema"] == TRANSPORT_SCHEMA and type(wrapper["index_custody"]) is dict,
                 "unsupported public result custody schema")
        _require(set(wrapper["index_custody"]) == set(self.index_types), "incomplete or extra index custody")
        for key,row in wrapper["index_custody"].items():
            kind = self.index_types[key]
            _require(type(row) is dict and row.get("type") == kind, "index custody type mismatch")
            if kind.endswith("RangeIndex"):
                _keys(row, "type start stop step")
                _require(all(type(row[n]) is int and -(2**63) < row[n] < 2**63 for n in ("start","stop","step"))
                         and row["step"] != 0, "invalid range custody")
            else:
                _keys(row, "type frequency")
                frequency = row["frequency"]
                _require(frequency is None or type(frequency) is str and 0 < len(frequency) <= 64,
                         "invalid frequency custody")
        self.index_custody = wrapper["index_custody"]

    def value(self, wire):
        if type(wire) is not dict:
            _require(type(wire) in (str, int, bool, float, type(None)),
                     "untagged sequence")
            return wire
        if "$ref" in wire:
            _require(wire["$ref"] in self.memo, "unsafe forward or immutable-cycle reference")
            return self.memo[wire["$ref"]]
        if "$id" not in wire:
            return self.leaf(wire)
        key, name, payload = wire["$id"], wire["type"], wire["value"]
        _require(key not in self.memo, "duplicate materialization")
        if name in self.records:
            cls, names = self.records[name]
            _require(type(payload) is dict and set(payload) == names,
                     "record field set mismatch: " + name)
            result = object.__new__(cls)
            self.memo[key] = result
            for field in sorted(names):
                object.__setattr__(result, field, self.value(payload[field]))
            self.record_types(name, result)
            return result
        kind = _KINDS[name]
        if kind in ("list", "tuple", "dict"):
            return self.container(key, kind, payload)
        if kind == "array":
            return self.array(key, payload)
        return self.pandas(key, kind, payload)

    def record_types(self, name, result):
        if name.endswith(".IntrabarFill"):
            _require(type(result.reason) is self.enums["IntrabarFillReason"], "fill reason must be enum")
            _require(type(result.timestamp) is self.pd.Timestamp, "intrabar timestamp type")
            _require(all(type(getattr(result, n)) is int for n in ("bar_index", "sequence", "side")),
                     "intrabar integer field type")
            return
        if name.endswith(".Fill"):
            _require(type(result.side) is self.enums["OrderSide"]
                     and type(result.liquidity) is self.enums["LiquiditySide"], "fill side/liquidity must be enum")
            _require(type(result.metadata) is dict and type(result.symbol) is str, "fill field type")
            return
        _require(all(type(getattr(result, n)) is self.pd.Series
                     for n in ("equity", "returns", "fees", "funding")), "result Series field type")
        _require(all(type(getattr(result, n)) is self.pd.DataFrame
                     for n in ("positions", "closes", "margin", "diagnostics")), "result frame field type")
        _require(type(result.symbols) is list and all(type(s) is str for s in result.symbols)
                 and type(result.metadata) is dict, "result metadata/symbols field type")
        _require(type(result.liquidated) is bool and type(result.liquidation_bar) is int,
                 "result flag/clock field type")
        _require(all(type(getattr(result, n)) in (int, float) for n in ("initial_capital", "leverage")),
                 "result capital/leverage field type")
        _require(all(type(getattr(result, n)) in (list, tuple) for n in ("orders", "fills", "trades")),
                 "result sequence field type")
        fill_types = tuple(self.records[n][0] for n in _RECORD_NAMES if n.endswith(".Fill") or n.endswith(".IntrabarFill"))
        _require(all(type(f) in fill_types for f in result.fills), "result fills must be typed")
        if name.endswith(".OptionBacktestResult"):
            _require(all(type(getattr(result, n)) is self.pd.DataFrame for n in _OPTIONS if n.endswith("_report")),
                     "options report field type")
            _require(all(type(getattr(result, n)) is self.pd.Series for n in
                         ("option_equity", "combined_equity", "combined_returns"))
                     and type(result.run_manifest) is dict, "options field type")

    def container(self, key, kind, payload):
        _keys(payload, "items")
        _require(type(payload["items"]) is list, "invalid container items")
        if kind == "dict":
            result = {}
            self.memo[key] = result
            for pair in payload["items"]:
                _require(type(pair) is list and len(pair) == 2, "invalid mapping pair")
                name = self.value(pair[0])
                _require(type(name) in (str, int, float, bool, tuple, bytes, type(None))
                         or type(name) in self.enums.values(), "unsafe mapping key")
                _require(name not in result, "duplicate decoded mapping key")
                result[name] = self.value(pair[1])
            return result
        result = []
        if kind == "list":
            self.memo[key] = result
        result.extend(self.value(item) for item in payload["items"])
        if kind == "tuple":
            result = tuple(result)
            self.memo[key] = result
        return result

    def dtype(self, text, description=None):
        _require(type(text) is str and 0 < len(text) < 256, "invalid dtype")
        dtype = self.np.dtype(text)
        _require(dtype.str == text, "noncanonical dtype")
        if description is not None:
            normalized = self.descriptor(description)
            if self.descriptor(dtype.descr) != normalized:
                dtype = self.np.dtype(normalized)
                _require(dtype.str == text and self.descriptor(dtype.descr) == normalized,
                         "inconsistent dtype description")
        _require(dtype.itemsize > 0 and dtype.metadata is None, "unsupported dtype")
        _require(dtype.kind in "biufcSUMmVO", "unsupported dtype kind")
        return dtype

    def descriptor(self, description):
        _require(type(description) in (list, tuple), "invalid dtype description")
        result = []
        for field in description:
            _require(type(field) in (list, tuple) and len(field) in (2, 3),
                     "invalid dtype field")
            name, fmt = field[:2]
            if type(name) in (list, tuple):
                _require(len(name) == 2 and all(type(v) is str for v in name),
                         "invalid dtype title")
                name = tuple(name)
            _require(type(name) in (str, tuple), "invalid dtype name")
            fmt = self.descriptor(fmt) if type(fmt) in (list, tuple) else fmt
            _require(type(fmt) in (str, list), "invalid dtype format")
            entry = (name, fmt)
            if len(field) == 3:
                shape = field[2]
                _require(type(shape) in (list, tuple) and len(shape) <= 32
                         and all(type(n) is int and 0 <= n <= self.max_bytes for n in shape),
                         "invalid dtype subshape")
                entry += (tuple(shape),)
            result.append(entry)
        return result

    def shape(self, shape, itemsize):
        _require(type(shape) is list and len(shape) <= 32, "invalid array shape")
        count = 1
        for size in shape:
            _require(type(size) is int and 0 <= size <= self.max_bytes, "invalid array dimension")
            count *= size
            _require(count <= self.max_bytes, "array shape byte limit")
        self.charge(count * itemsize)
        return count

    def raw(self, text, size=None, digest=None):
        _require(type(text) is str and text.isascii(), "invalid base64")
        if size is not None:
            _require(len(text) == 4 * ((size + 2) // 3), "array byte length mismatch")
        else:
            self.charge(3 * ((len(text) + 3) // 4))
        raw = base64.b64decode(text, validate=True)
        _require(base64.b64encode(raw).decode("ascii") == text, "noncanonical base64")
        if size is not None:
            _require(len(raw) == size, "array byte length mismatch")
        if digest is not None:
            _require(type(digest) is str and re.fullmatch(r"[0-9a-f]{64}", digest),
                     "invalid SHA256")
            _require(hashlib.sha256(raw).hexdigest() == digest, "array SHA256 mismatch")
        return raw

    def array(self, key, payload):
        _require(type(payload) is dict, "invalid array payload")
        if "items" in payload:
            _keys(payload, "dtype shape items")
            dtype = self.dtype(payload["dtype"])
            _require(dtype == self.np.dtype("O"), "object dtype requires custody sidecar")
            count = self.shape(payload["shape"], dtype.itemsize)
            _require(type(payload["items"]) is list and len(payload["items"]) == count,
                     "object array shape mismatch")
            result = self.np.empty(payload["shape"], dtype=dtype)
            self.memo[key] = result
            for i, item in enumerate(payload["items"]):
                result.flat[i] = self.value(item)
            return result
        _keys(payload, "dtype dtype_description shape order bytes_base64 sha256")
        dtype = self.dtype(payload["dtype"], payload["dtype_description"])
        _require(not dtype.hasobject and payload["order"] == "C", "unsafe raw array dtype/order")
        count = self.shape(payload["shape"], dtype.itemsize)
        raw = self.raw(payload["bytes_base64"], count * dtype.itemsize, payload["sha256"])
        result = self.np.frombuffer(bytearray(raw), dtype=dtype).reshape(payload["shape"])
        self.memo[key] = result
        return result

    def leaf(self, wire):
        if "enum" in wire:
            _keys(wire, "enum value")
            _require(type(wire["enum"]) is str and wire["enum"] in self.enums, "unknown enum")
            value = self.value(wire["value"])
            for member in self.enums[wire["enum"]].__members__.values():
                if type(value) is type(member.value) and value == member.value:
                    return member
            raise ResultCodecError("unknown enum value")
        if "nonfinite" in wire:
            _keys(wire, "nonfinite")
            _require(type(wire["nonfinite"]) is str
                     and wire["nonfinite"] in ("nan", "inf", "-inf"), "invalid nonfinite")
            return float(wire["nonfinite"])
        if "pandas_null" in wire:
            _keys(wire, "pandas_null")
            _require(type(wire["pandas_null"]) is str
                     and wire["pandas_null"] in ("NA", "NaT"), "invalid pandas null")
            return self.pd.NA if wire["pandas_null"] == "NA" else self.pd.NaT
        if "bytes_base64" in wire:
            _keys(wire, "bytes_base64")
            return self.raw(wire["bytes_base64"])
        if "iso8601" in wire:
            _keys(wire, "type iso8601")
            _require(type(wire["type"]) is str and type(wire["iso8601"]) is str,
                     "invalid temporal leaf")
            constructors = {"Timestamp": self.pd.Timestamp, "Timedelta": self.pd.Timedelta,
                            "datetime": datetime.fromisoformat, "date": date.fromisoformat}
            _require(wire["type"] in constructors, "unknown temporal type")
            text, kind = wire["iso8601"], wire["type"]
            pattern = (r"P-?[0-9]+DT[0-9]+H[0-9]+M[0-9]+(?:\.[0-9]+)?S" if kind == "Timedelta"
                       else r"[0-9]{4}-[0-9]{2}-[0-9]{2}" if kind == "date"
                       else r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
                            r"(?:\.[0-9]{1,9})?(?:[+-][0-9]{2}:[0-9]{2})?")
            _require(len(text) <= 128 and re.fullmatch(pattern, text), "invalid ISO temporal value")
            return constructors[kind](text)
        if set(wire) == {"days", "seconds", "microseconds"}:
            _require(all(type(v) is int for v in wire.values()), "invalid timedelta")
            return timedelta(**wire)
        raise ResultCodecError("unknown or missing leaf type")

    def names(self, payload):
        names = self.value(payload["names"])
        _require(type(names) is list and len(names) == 1, "unsupported index names")
        hash(names[0])
        return names[0]

    def vector(self, wire):
        result = self.value(wire)
        _require(type(result) is self.np.ndarray and result.ndim == 1, "expected ndarray vector")
        return result

    def plain_dtype(self, text, data):
        _require(type(text) is str and len(text) < 256, "invalid pandas dtype")
        if re.fullmatch(r"datetime64\[(ns|us|ms|s), [A-Za-z0-9_+\-/]+\]",text):
            dtype = self.pd.DatetimeTZDtype.construct_from_string(text)
            _require(str(dtype) == text and data.dtype == object
                     and all(type(v) is self.pd.Timestamp or v is self.pd.NaT for v in data),
                     "timezone column dtype/value mismatch")
            return dtype
        dtype = self.np.dtype(text)
        _require(not dtype.fields and not dtype.subdtype and str(dtype) == text
                 and dtype == data.dtype, "unsupported or mismatched pandas dtype")
        return dtype

    def same_vector(self, restored, original):
        _require(restored.dtype == original.dtype and restored.shape == original.shape,
                 "pandas changed captured dtype/shape")
        if original.dtype.hasobject:
            _require(all(a is b or type(a) is type(b) is self.pd.Timestamp and a.isoformat() == b.isoformat()
                         for a,b in zip(restored,original)), "pandas changed object-cell identity/value")
        else:
            _require(restored.tobytes(order="C") == original.tobytes(order="C"),
                     "pandas changed captured bytes")

    def pandas(self, key, kind, payload):
        if kind in ("index", "range", "datetimeindex"):
            result = self.index(key,kind,payload)
            self.memo[key] = result
            return result
        if kind == "series":
            _keys(payload, "name index dtype data extension_metadata attrs")
            name = self.value(payload["name"])
            index = self.value(payload["index"])
            data = self.vector(payload["data"])
            _require(payload["extension_metadata"] is None, "pandas extension metadata unsupported")
            dtype = self.plain_dtype(payload["dtype"], data)
            _require(isinstance(index, self.pd.Index) and len(index) == len(data), "Series length/index")
            result = self.pd.Series(data,index=index,name=name,dtype=dtype,copy=False)
            result.index = index
            self.same_vector(result.to_numpy(), data)
        else:
            _keys(payload, "index columns dtypes data extension_metadata attrs")
            index = self.value(payload["index"])
            columns = self.value(payload["columns"])
            _require(isinstance(index, self.pd.Index) and isinstance(columns, self.pd.Index),
                     "DataFrame axes must be indexes")
            count = len(columns)
            _require(all(type(payload[n]) is list and len(payload[n]) == count
                         for n in ("data", "dtypes", "extension_metadata")), "DataFrame column shape")
            _require(all(v is None for v in payload["extension_metadata"]),
                     "pandas extension metadata unsupported")
            arrays = [self.vector(item) for item in payload["data"]]
            dtypes = [self.plain_dtype(text,data) for text,data in zip(payload["dtypes"],arrays)]
            for data in arrays:
                _require(len(data) == len(index), "DataFrame row shape")
            result = self.pd.DataFrame({i:self.pd.Series(a,index=index,dtype=dtypes[i],copy=False)
                                        for i,a in enumerate(arrays)},index=index,copy=False)
            result.index, result.columns = index, columns
            for i, data in enumerate(arrays):
                self.same_vector(result.iloc[:, i].to_numpy(), data)
        self.memo[key] = result
        attrs = self.value(payload["attrs"])
        _require(type(attrs) is dict, "pandas attrs must be dict")
        # The public attrs setter copies the mapping, losing explicit graph IDs.
        object.__setattr__(result, "_attrs", attrs)
        return result

    def index(self, key, kind, payload):
        if kind == "datetimeindex":
            _keys(payload, "names timezone dtype unit ticks")
            name = self.names(payload)
            unit, timezone = payload["unit"], payload["timezone"]
            _require(type(unit) is str and unit in ("ns", "us", "ms", "s"), "invalid clock unit")
            _require(type(timezone) is str and len(timezone) <= 128, "invalid timezone")
            zone = None if timezone == "None" else ZoneInfo(timezone)
            expected = f"datetime64[{unit}]" if zone is None else f"datetime64[{unit}, {timezone}]"
            _require(payload["dtype"] == expected, "clock dtype/timezone mismatch")
            ticks = self.vector(payload["ticks"])
            _require(ticks.dtype == self.np.dtype("int64"), "clock ticks must be int64")
            result = self.pd.DatetimeIndex(ticks.view(f"datetime64[{unit}]"), name=name,
                                           copy=False, freq=None)
            if zone is not None:
                result = result.tz_localize("UTC").tz_convert(zone)
            if key in self.index_custody:
                frequency = self.index_custody[key]["frequency"]
                result.freq = frequency
                _require(result.freqstr == frequency, "frequency custody did not roundtrip")
            _require(result.unit == unit and str(result.dtype) == expected,
                     "pandas changed clock unit/timezone")
            self.same_vector(result.asi8, ticks)
            return result
        _keys(payload, "names dtype data")
        name = self.names(payload)
        data = self.vector(payload["data"])
        self.plain_dtype(payload["dtype"], data)
        if kind == "range":
            if key in self.index_custody:
                row = self.index_custody[key]
                values = range(row["start"],row["stop"],row["step"])
                _require(data.dtype == self.np.dtype("int64") and len(values) == len(data)
                         and all(int(v) == expected for v,expected in zip(data,values)), "range custody/value mismatch")
                result = self.pd.RangeIndex(row["start"],row["stop"],row["step"],name=name)
                self.same_vector(result.to_numpy(),data)
                return result
            _require(data.dtype == self.np.dtype("int64") and len(data) >= 2,
                     "RangeIndex parameters require producer custody sidecar")
            start = int(data[0])
            step = int(data[1]) - start
            _require(step in (-1, 1) and all(int(v) == start + i * step for i, v in enumerate(data)),
                     "RangeIndex stop/step require producer custody sidecar")
            result = self.pd.RangeIndex(start, int(data[-1]) + step, step, name=name)
        else:
            result = self.pd.Index(data, dtype=data.dtype, name=name, copy=False,
                                   tupleize_cols=False)
            _require(type(result) is self.pd.Index, "specialized index requires explicit type")
        self.same_vector(result.to_numpy(), data)
        return result


def decode_result(encoded, *, max_nodes=20000, max_bytes=16 * 1024**2, max_depth=100):
    """Decode exactly one trusted public result, with fresh per-call graph state.

    Raises ResultCodecError for schema, capture, reference, dtype, byte, clock,
    unsupported-state or resource violations. No reporting/normalization hooks
    are called. TRANSPORT_CONSTRUCTION describes transport, not finance validity.
    """
    decoder = _Decoder(max_nodes, max_bytes, max_depth)
    try:
        wire = _input(encoded, max_bytes)
        decoder.preflight(wire)
        if type(wire) is dict and "schema" in wire:
            decoder.custody(wire)
            wire = wire["graph"]
        _require(type(wire) is dict and wire.get("type") in (
            "quantbt.core.results.BacktestResultV2", "quantbt.core.results.OptionBacktestResult")
            and "$id" in wire, "root must be a public result")
        decoder.np, decoder.pd, decoder.records, decoder.enums = _trusted_registry()
        return decoder.value(wire)
    except ResultCodecError:
        raise
    except (ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError,
            binascii.Error, zlib.error) as error:
        raise ResultCodecError("invalid result transport: " + str(error)) from error


def capture_result(result):
    """Capture the original value graph and explicit index custody, never run it."""
    from .runtime_installed import FullCodec
    from .night168_consumer import full_value
    import pandas as pd

    codec = FullCodec(full_value)
    graph = codec.encode(result)
    indexes = {}
    for ordinal,value in enumerate(codec.owners):
        key = str(ordinal)
        _require(codec.seen[id(value)] == key, "producer graph ID/owner mismatch")
        kind = type(value).__module__+"."+type(value).__qualname__
        if type(value) is pd.RangeIndex:
            indexes[key] = dict(type=kind,start=value.start,stop=value.stop,step=value.step)
        elif type(value) is pd.DatetimeIndex:
            indexes[key] = dict(type=kind,frequency=value.freqstr)
    return dict(schema=TRANSPORT_SCHEMA,graph=graph,index_custody=indexes)
