"""Opt-in cold supplement references to one authenticated original native tree.

Paths are data, never import/getter instructions. References preserve C-order
element bytes and logical shape, not strides or mutable native owner identity.
"""
import json
import math
import re
from types import MappingProxyType, SimpleNamespace

import numpy as np

from . import campaign164_store as store
from . import carry167_score_supplement as codec
from .carry167_overlap import arrays

SCHEMA = "quantbt.q121167.native_reference_supplement.v1"
MARKER = "$carry167_native_array"
# At most half of the original logical nodes can be arrays. Each reference
# adds three vectors of at most MAX_DEPTH entries plus a fixed small record.
WIRE_NODES = 64


def _need(ok, reason):
    if not ok: raise ValueError("native reference: " + reason)


def _sha(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _binding(value):
    _need(type(value) is dict and set(value) == {"account", "native_manifest_sha256", "native_binding_sha256"}
        and type(value["account"]) is int and value["account"] >= 0
        and _sha(value["native_manifest_sha256"]) and _sha(value["native_binding_sha256"]),
        "exact original account/manifest/native binding required")
    return dict(value)


def _path(tree, path):
    _need(type(path) is list and len(path) <= 32, "bounded native path required")
    value = tree
    for key in path:
        if type(value) in (dict, MappingProxyType) or type(value) is SimpleNamespace:
            fields = vars(value) if type(value) is SimpleNamespace else value
            _need(type(key) is str and key in fields, "unknown native field path")
            value = fields[key]
        else:
            _need(type(value) in (list, tuple) and type(key) is int and 0 <= key < len(value),
                "unknown native sequence path")
            value = value[key]
    _need(type(value) is np.ndarray, "native path must name an array")
    return value


def _inventory(native):
    rows = arrays(native, max_raw_bytes=store.MAX_DECODED)
    return {tuple(row["path"]): row for row in rows}


def _walk(value, visit, depth=0, nodes=None):
    if nodes is None: nodes = [0]
    nodes[0] += 1
    # Declared dataclass records add physical fields/type dictionaries. Their
    # logical budgets are checked by declared(), not charged twice here.
    _need(depth <= 2 * codec.MAX_DEPTH + 8 and nodes[0] <= 4 * codec.MAX_NODES, "tree node/depth budget")
    replaced, result = visit(value)
    if replaced: return result
    if type(value) is dict:
        return {key: _walk(item, visit, depth + 1, nodes) for key, item in value.items()}
    if type(value) in (list, tuple):
        result = [_walk(item, visit, depth + 1, nodes) for item in value]
        return tuple(result) if type(value) is tuple else result
    return value


def _wire(raw, limit):
    wire = json.loads(raw.decode("utf-8"), object_pairs_hook=codec._unique, parse_constant=codec._invalid_constant)
    codec._wire(wire, limit, max_nodes=WIRE_NODES * codec.MAX_NODES, max_depth=3 * codec.MAX_DEPTH + 32)
    return wire


def encode(value, *, native, binding, max_bytes=None):
    """Encode all fields; only exact original-native array bytes become refs."""
    limit, binding = codec._max_bytes(max_bytes), _binding(binding)
    tree, inventory = codec.declared(value, max_bytes=limit), _inventory(native)
    by_bytes = {}
    for row in inventory.values():
        key = (row["dtype"], row["raw_bytes"], row["sha256"])
        by_bytes.setdefault(key, []).append(row)

    def visit(item):
        _need(type(item) is not dict or MARKER not in item, "reserved reference marker collision")
        if type(item) is not np.ndarray or item.nbytes == 0: return False, None
        raw = item.tobytes(order="C")
        candidates = by_bytes.get((item.dtype.str, len(raw), store.digest(raw)), ())
        exact = [row for row in candidates if row["shape"] == list(item.shape)]
        if not candidates: return False, None
        row = (exact or candidates)[0]
        _need(_path(native, row["path"]).tobytes(order="C") == raw, "native byte equality differs")
        return True, {MARKER: dict(path=row["path"], dtype=row["dtype"], native_shape=row["shape"],
            shape=list(item.shape), raw_bytes=len(raw), sha256=row["sha256"])}

    envelope = dict(schema=SCHEMA, binding=binding, value=_walk(tree, visit))
    raw = codec._canonical_bytes(dict(schema=codec.SCHEMA, value=envelope))
    _need(0 < len(raw) <= limit, "reference raw byte budget")
    _wire(raw, limit)
    return raw


def _decode(raw, *, native, binding, max_bytes=None):
    limit, binding = codec._max_bytes(max_bytes), _binding(binding)
    _need(type(raw) is bytes and 0 < len(raw) <= limit, "reference raw byte budget/type")
    # Metadata has its own finite wire allowance. The restored value is still
    # subject to the original logical depth/node/byte limits after resolution.
    wire = _wire(raw, limit)
    outer = codec._restore_value(wire)
    _need(type(outer) is dict and set(outer) == {"schema", "value"} and outer["schema"] == codec.SCHEMA
        and codec._canonical_bytes(outer) == raw, "canonical reference envelope required")
    envelope = outer["value"]
    _need(type(envelope) is dict and set(envelope) == {"schema", "binding", "value"}
        and envelope["schema"] == SCHEMA and _binding(envelope["binding"]) == binding,
        "envelope schema/original binding differs")
    inventory, raw_bytes = _inventory(native), 0

    def visit(item):
        nonlocal raw_bytes
        if type(item) is np.ndarray:
            raw_bytes += item.nbytes
            _need(raw_bytes <= limit, "decoded array byte budget")
            return False, None
        if type(item) is not dict or MARKER not in item: return False, None
        spec = item[MARKER]
        _need(set(item) == {MARKER} and type(spec) is dict and set(spec) == {
            "path", "dtype", "native_shape", "shape", "raw_bytes", "sha256"}, "reference descriptor schema")
        path = spec["path"]
        _need(type(path) is list and all(type(key) in (str, int) for key in path), "native path schema")
        _need(tuple(path) in inventory, "unknown native array path")
        row, shape = inventory[tuple(path)], spec["shape"]
        _need(type(spec["dtype"]) is str and spec["dtype"] == row["dtype"]
            and type(spec["native_shape"]) is list
            and all(type(d) is int for d in spec["native_shape"]) and spec["native_shape"] == row["shape"]
            and type(shape) is list and len(shape) <= codec.MAX_DEPTH
            and all(type(d) is int and 0 <= d <= limit for d in shape)
            and type(spec["raw_bytes"]) is int and 0 < spec["raw_bytes"] == row["raw_bytes"] <= limit
            and _sha(spec["sha256"]) and spec["sha256"] == row["sha256"]
            and math.prod(shape) * np.dtype(spec["dtype"]).itemsize == spec["raw_bytes"],
            "native dtype/shape/byte/hash reference differs")
        raw_bytes += spec["raw_bytes"]
        _need(raw_bytes <= limit, "decoded array byte budget")
        data = _path(native, path).tobytes(order="C")
        _need(len(data) == spec["raw_bytes"] and store.digest(data) == spec["sha256"], "native element bytes differ")
        return True, np.frombuffer(data, dtype=spec["dtype"]).reshape(shape)

    result = _walk(envelope["value"], visit)
    return codec.declared(result, max_bytes=limit)


def decode(raw, *, native, binding, max_bytes=None):
    """Resolve same-account references, fail closed, return a sealed cold tree."""
    try:
        return _decode(raw, native=native, binding=binding, max_bytes=max_bytes)
    except (RecursionError, OverflowError, TypeError, KeyError, AttributeError) as error:
        raise ValueError("invalid native reference schema or nesting") from error
