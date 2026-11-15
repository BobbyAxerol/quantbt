"""Bounded, archive-only declared values, not live score reconstruction.

V1 is the research logical codec applied to ``{schema: SCHEMA, value: tree}``.
The cold tree retains lists/tuples and primitive values, with C-order immutable
ndarrays. Special records use TAG and exact key sets: dataclass(type, fields),
enum(type, value), numpy_scalar(dtype, data), and dtype(value). ``type`` is the
fully qualified declared class name, never an import instruction. ``data`` is
the scalar's exact bytes. All dataclass fields, including init=False fields,
are retained; computed properties and undeclared attributes are not inspected.

TAG is reserved: mappings bearing it must already be valid cold records. This
makes declared() idempotent and encode(decode(raw)) byte-identical. Array
strides/aliasing are not archived; dtype, shape and C-order element bytes are.
Integrity pins belong to the owning content-addressed store, not this codec.
Public APIs accept keyword-only max_bytes (default 64 MiB), bounded by the
unchanged store.MAX_DECODED ceiling. Plain mappings have no added root tag.
"""
from __future__ import annotations

import base64
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from enum import Enum
from inspect import getattr_static
import json
import math
from types import MemberDescriptorType
from typing import Any

import numpy as np

from quantbt.core.research_audit import _canonical_bytes, _restore_value

from . import campaign164_store as store

SCHEMA = "quantbt.q121167.score_supplement.v1"
TAG = "$carry167_declared"
MAX_DEPTH = 32
MAX_BYTES = 64 * 1024**2
MAX_NODES = 131_072

__all__ = ["encode", "decode", "declared"]


def _need(condition, message):
    if not condition:
        raise ValueError(message)


class _Budget:
    def __init__(self, max_bytes):
        self.max_bytes = max_bytes
        self.nodes = self.bytes = 0

    def visit(self, depth, size=0):
        self.nodes += 1
        self.bytes += size
        _need(depth <= MAX_DEPTH, "declared nesting depth exceeded")
        _need(self.nodes <= MAX_NODES, "declared node budget exceeded")
        _need(self.bytes <= self.max_bytes, "declared byte budget exceeded")


def _max_bytes(value):
    value = MAX_BYTES if value is None else value
    _need(type(value) is int and 0 < value <= store.MAX_DECODED,
          "max_bytes must be a positive integer within store.MAX_DECODED")
    return value


def _typename(value):
    cls = type(value)
    return cls.__module__ + "." + cls.__qualname__


def _dtype(value):
    _need(isinstance(value, np.dtype) and not value.hasobject
          and value.fields is None and value.subdtype is None
          and value.metadata is None and value.kind in "biufcmMSU"
          and 0 <= value.itemsize <= store.MAX_DECODED, "primitive non-object dtype required")
    return value


def _dtype_text(value):
    _need(type(value) is str and 0 < len(value) <= 128, "dtype text required")
    dtype = _dtype(np.dtype(value))
    _need(dtype.str == value, "noncanonical dtype")
    return dtype


def _field_value(value, name):
    # Static lookup bypasses user __getattribute__ and never calls properties.
    stored = getattr_static(value, name)
    if isinstance(stored, MemberDescriptorType):
        return stored.__get__(value, type(value))
    _need(getattr_static(type(stored), "__get__", None) is None,
          "declared field descriptors/getters are unsupported")
    return stored


def _mapping(value, max_bytes):
    result = {}
    key_bytes = 0
    for key, item in value.items():
        _need(type(key) is str, "mapping keys must be exact strings")
        _need(key not in result, "mapping key collision")
        key_bytes += len(key) * 6
        _need(len(result) < MAX_NODES and key_bytes <= max_bytes,
              "mapping node/key byte budget exceeded")
        result[key] = item
    return result


def _record(value, budget, depth):
    kind = value[TAG]
    _need(type(kind) is str, "declared record kind required")
    if kind in ("dataclass", "enum"):
        content = "fields" if kind == "dataclass" else "value"
        _need(set(value) == {TAG, "type", content}, "declared record schema")
        name = value["type"]
        _need(type(name) is str and "." in name and name.strip() == name,
              "declared type metadata required")
        budget.visit(depth, len(name) * 6)
        if kind == "dataclass":
            _need(isinstance(value[content], Mapping), "dataclass fields mapping required")
            items = _mapping(value[content], budget.max_bytes)
            _need(all(key.isidentifier() for key in items), "invalid declared field name")
            budget.visit(depth, sum(len(key) * 6 for key in items))
            result = {key: _project(item, budget, depth + 1) for key, item in items.items()}
        else:
            result = _project(value[content], budget, depth + 1)
        return {TAG: kind, "type": name, content: result}
    if kind == "dtype":
        _need(set(value) == {TAG, "value"}, "dtype record schema")
        return {TAG: kind, "value": _dtype_text(value["value"]).str}
    if kind == "numpy_scalar":
        _need(set(value) == {TAG, "dtype", "data"}, "scalar record schema")
        dtype, raw = _dtype_text(value["dtype"]), value["data"]
        _need(type(raw) is bytes and (len(raw) == dtype.itemsize or
            (dtype.itemsize == 0 and dtype.kind in "SU" and raw == b"\0" * (4 if dtype.kind == "U" else 1))), "scalar byte length")
        budget.visit(depth, len(raw))
        return {TAG: kind, "dtype": dtype.str, "data": raw}
    raise ValueError("unknown declared record kind or reserved mapping key collision")


def _project(value, budget, depth):
    budget.visit(depth)
    if isinstance(value, Enum):
        return _record({TAG: "enum", "type": _typename(value),
                        "value": object.__getattribute__(value, "_value_")}, budget, depth)
    if is_dataclass(value) and not isinstance(value, type):
        return _record({TAG: "dataclass", "type": _typename(value),
                        "fields": {field.name: _field_value(value, field.name)
                                   for field in fields(value)}}, budget, depth)
    if isinstance(value, np.dtype):
        return {TAG: "dtype", "value": _dtype(value).str}
    if isinstance(value, np.generic):
        dtype = _dtype(value.dtype)
        _need(type(value) is dtype.type, "numpy scalar subclasses are unsupported")
        _need(dtype.itemsize <= budget.max_bytes, "scalar byte budget exceeded")
        return _record({TAG: "numpy_scalar", "dtype": dtype.str,
                        "data": value.tobytes()}, budget, depth)
    if type(value) is np.ndarray:
        dtype = _dtype(value.dtype)
        _need(dtype.itemsize > 0, "nonzero primitive array itemsize required")
        budget.visit(depth, value.nbytes)
        _need(value.ndim <= MAX_DEPTH and all(d <= budget.max_bytes for d in value.shape),
              "array shape budget exceeded")
        return np.frombuffer(value.tobytes(order="C"), dtype=dtype).reshape(value.shape)
    if value is None or type(value) in (bool, int, float):
        if type(value) is int:
            budget.visit(depth, len(str(value)))
        return value
    if type(value) in (str, bytes):
        budget.visit(depth, len(value) * (6 if type(value) is str else 1))
        return value
    if type(value) in (list, tuple):
        result = [_project(item, budget, depth + 1) for item in value]
        return tuple(result) if type(value) is tuple else result
    if isinstance(value, Mapping):
        items = _mapping(value, budget.max_bytes)
        if TAG in items:
            return _record(items, budget, depth)
        budget.visit(depth, sum(len(key) * 6 for key in items))
        return {key: _project(item, budget, depth + 1) for key, item in items.items()}
    raise ValueError("unsupported declared value type: " + _typename(value))


def declared(value: Any, *, max_bytes: int | None = None) -> Any:
    """Snapshot every declared field into a cold tree; never traverse getters."""
    return _project(value, _Budget(_max_bytes(max_bytes)), 0)


def encode(value: Any, *, max_bytes: int | None = None) -> bytes:
    """Encode a value or an already-declared tree with the V1 envelope."""
    limit = _max_bytes(max_bytes)
    raw = _canonical_bytes({"schema": SCHEMA, "value": declared(value, max_bytes=limit)})
    _need(0 < len(raw) <= limit, "supplement raw byte budget exceeded")
    return raw


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError("noncanonical JSON constant")


def _base64(value):
    _need(type(value) is str, "base64 text required")
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, TypeError) as error:
        raise ValueError("invalid base64 payload") from error
    _need(base64.b64encode(raw).decode("ascii") == value, "noncanonical base64")
    return raw


def _wire(value, max_bytes, depth=0, count=None, *, max_nodes=4 * MAX_NODES,
          max_depth=3 * MAX_DEPTH + 8):
    """Validate the codec's safe subset before its permissive restore runs."""
    if count is None:
        count = [0]
    count[0] += 1
    _need(depth <= max_depth and count[0] <= max_nodes,
          "wire nesting/node budget exceeded")
    if value is None or type(value) in (str, bool):
        return
    if type(value) is list:
        for item in value:
            _wire(item, max_bytes, depth + 1, count, max_nodes=max_nodes, max_depth=max_depth)
        return
    _need(type(value) is dict and type(value.get("@quantbt")) is str,
          "invalid research codec value")
    marker = value["@quantbt"]
    if marker in ("int", "float"):
        _need(set(value) == {"@quantbt", "value"} and type(value["value"]) is str,
              "numeric codec schema")
        raw = value["value"]
        if marker == "int":
            _need(str(int(raw)) == raw, "noncanonical integer")
        elif raw not in ("nan", "inf", "-inf"):
            number = float.fromhex(raw)
            _need(math.isfinite(number) and number.hex() == raw, "noncanonical float")
        return
    if marker == "bytes":
        _need(set(value) == {"@quantbt", "base64"}, "bytes codec schema")
        _base64(value["base64"])
        return
    if marker == "ndarray":
        _need(set(value) == {"@quantbt", "dtype", "shape", "base64"}, "array codec schema")
        _need(type(value["dtype"]) is str and 0 < len(value["dtype"]) <= 128,
              "array dtype text required")
        dtype = _dtype(np.dtype(value["dtype"]))
        _need(dtype.itemsize > 0, "nonzero primitive array itemsize required")
        _need(str(dtype) == value["dtype"], "noncanonical array dtype")
        shape = value["shape"]
        _need(type(shape) is list and len(shape) <= MAX_DEPTH
              and all(type(d) is int and 0 <= d <= max_bytes for d in shape),
              "array shape budget exceeded")
        size = math.prod(shape) * dtype.itemsize
        _need(size <= max_bytes, "array byte budget exceeded")
        _need(len(_base64(value["base64"])) == size, "array payload/shape mismatch")
        return
    _need(marker in ("mapping", "tuple") and set(value) == {"@quantbt", "items"}
          and type(value["items"]) is list, "unknown research codec marker/schema")
    seen = set()
    for item in value["items"]:
        if marker == "mapping":
            _need(type(item) is list and len(item) == 2 and type(item[0]) is str,
                  "mapping codec entry schema")
            key, item = item
            _need(key not in seen, "mapping key collision")
            seen.add(key)
        _wire(item, max_bytes, depth + 1, count, max_nodes=max_nodes, max_depth=max_depth)


def decode(raw: bytes, *, max_bytes: int | None = None) -> Any:
    """Validate canonical V1 bytes and return a cold tree with sealed arrays."""
    limit = _max_bytes(max_bytes)
    _need(type(raw) is bytes and 0 < len(raw) <= limit,
          "supplement raw byte budget/type")
    try:
        wire = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                          parse_constant=_invalid_constant)
        _wire(wire, limit)
        envelope = _restore_value(wire)
        _need(type(envelope) is dict and set(envelope) == {"schema", "value"}
              and type(envelope["schema"]) is str and envelope["schema"] == SCHEMA,
              "unknown supplement envelope schema/version")
        result = declared(envelope["value"], max_bytes=limit)
        _need(_canonical_bytes({"schema": SCHEMA, "value": result}) == raw,
              "noncanonical supplement bytes")
        return result
    except (RecursionError, OverflowError, TypeError, KeyError, AttributeError) as error:
        raise ValueError("invalid supplement schema or nesting") from error
