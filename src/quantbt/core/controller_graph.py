"""Bounded data-only graph codec with an explicit caller-owned type registry.

Only registered dataclass/enum types can be constructed. Packets cannot name a
module, execute pickle hooks, or introduce arbitrary objects. Shared references
survive; cyclic graphs and nonfinite numeric values are explicitly unsupported.
"""
from dataclasses import fields, is_dataclass
from enum import Enum
import json
import math
import struct
from types import MappingProxyType

import numpy as np
import pandas as pd

SCHEMA = "quantbt.controller_graph.v1"
MAX_BYTES = 4 * 1024 * 1024
MAX_OBJECTS = 100_000
MAX_DEPTH = 96
_DTYPES = {"<f8", "<i8", "<u8", "|b1", "|u1"}


def _need(value, message):
    if not value:
        raise ValueError("controller graph: " + message)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def encode_graph(value, registry):
    reverse = {cls: name for name, cls in registry.items()}
    _need(len(reverse) == len(registry), "registry aliases are ambiguous")
    objects, memo, active = [], {}, set()
    budget = 0

    def charge(amount):
        nonlocal budget
        budget += amount
        _need(budget <= MAX_BYTES, "encoded byte budget exceeded")

    def node(item, depth):
        _need(depth <= MAX_DEPTH, "maximum nesting exceeded")
        if item is None or type(item) in (bool, str, int):
            _need(type(item) is not int or -(1 << 64) <= item < (1 << 64), "integer range")
            _need(type(item) is not str or len(item) <= MAX_BYTES, "string byte budget")
            charge(len(json.dumps(item, ensure_ascii=True)) + 1)
            return item
        if isinstance(item, Enum):
            _need(type(item) in reverse, "unregistered enum")
            return ["enum", reverse[type(item)], node(item.value, depth + 1)]
        if isinstance(item, np.generic):
            return node(item.item(), depth + 1)
        if type(item) is float:
            _need(math.isfinite(item), "nonfinite number")
            charge(32)
            return ["f64", struct.pack("<d", item).hex()]
        if type(item) is bytes:
            charge(2 * len(item) + 16)
            return ["bytes", item.hex()]
        identity = id(item)
        _need(identity not in active, "cyclic graph")
        if identity in memo:
            charge(24)
            return ["ref", memo[identity]]
        _need(len(objects) < MAX_OBJECTS, "object population exceeded")
        at = len(objects); memo[identity] = at; objects.append(None); active.add(identity)
        charge(96)
        if type(item) in (dict, MappingProxyType):
            record = ["dict", [[node(k, depth + 1), node(v, depth + 1)] for k, v in item.items()]]
        elif type(item) in (list, tuple, set, frozenset):
            record = [type(item).__name__, [node(v, depth + 1) for v in item]]
        elif type(item) is np.ndarray:
            _need(item.dtype.str in _DTYPES and item.ndim <= 3, "numeric array dtype/dimensions")
            charge(2 * item.nbytes)
            _need(item.dtype.kind != "f" or np.isfinite(item).all(), "nonfinite array")
            record = ["array", item.dtype.str, list(item.shape), item.tobytes(order="C").hex(), bool(item.flags.writeable)]
        elif type(item) is pd.Timestamp:
            _need(item is not pd.NaT and item.tz is not None, "explicit timestamp timezone required")
            record = ["timestamp", int(item.as_unit("ns").value), str(item.tz)]
        elif type(item) in reverse and is_dataclass(item):
            record = ["record", reverse[type(item)],
                      {f.name: node(getattr(item, f.name), depth + 1) for f in fields(item) if f.init}]
        else:
            raise TypeError("controller graph cannot retain " + type(item).__qualname__)
        objects[at] = record; active.remove(identity)
        return ["ref", at]

    root = node(value, 0)
    output = json.dumps(dict(schema=SCHEMA, root=root, objects=objects), ensure_ascii=True,
                        sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")
    _need(len(output) <= MAX_BYTES, "encoded byte budget exceeded")
    return output


def decode_graph(data, registry):
    _need(type(data) is bytes and len(data) <= MAX_BYTES, "bounded graph bytes required")
    raw = json.loads(data.decode("ascii"), object_pairs_hook=_pairs,
                     parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON constant")))
    _need(type(raw) is dict and set(raw) == {"schema", "root", "objects"} and raw["schema"] == SCHEMA,
          "exact graph envelope")
    table = raw["objects"]
    _need(type(table) is list and len(table) <= MAX_OBJECTS, "bounded object table")
    memo, active = {}, set()

    def node(value, depth):
        _need(depth <= MAX_DEPTH, "maximum nesting exceeded")
        if value is None or type(value) in (bool, str, int):
            _need(type(value) is not int or -(1 << 64) <= value < (1 << 64), "integer range")
            return value
        _need(type(value) is list and value, "typed graph node")
        tag = value[0]
        if tag in ("f64", "bytes"):
            _need(len(value) == 2 and type(value[1]) is str, "typed byte value")
            data = bytes.fromhex(value[1])
            if tag == "bytes": return data
            _need(len(data) == 8, "f64 width")
            number, = struct.unpack("<d", data); _need(math.isfinite(number), "nonfinite number")
            return number
        if tag == "enum":
            _need(len(value) == 3 and value[1] in registry and issubclass(registry[value[1]], Enum), "registered enum")
            return registry[value[1]](node(value[2], depth + 1))
        _need(tag == "ref" and len(value) == 2 and type(value[1]) is int
              and 0 <= value[1] < len(table), "object reference range")
        at = value[1]
        _need(at not in active, "cyclic graph")
        if at in memo: return memo[at]
        active.add(at); item = table[at]
        _need(type(item) is list and item, "typed object record")
        kind = item[0]
        if kind in ("list", "tuple", "set", "frozenset"):
            _need(len(item) == 2 and type(item[1]) is list, "container shape")
            values = [node(v, depth + 1) for v in item[1]]
            constructors = dict(list=list, tuple=tuple, set=set, frozenset=frozenset)
            result = constructors[kind](values)
            _need(kind not in ("set", "frozenset") or len(result) == len(values), "duplicate set member")
        elif kind == "dict":
            _need(len(item) == 2 and type(item[1]) is list, "dictionary shape")
            result = {}
            for pair in item[1]:
                _need(type(pair) is list and len(pair) == 2, "dictionary pair")
                key, value = (node(v, depth + 1) for v in pair)
                _need(key not in result, "duplicate dictionary key"); result[key] = value
        elif kind == "array":
            _need(len(item) == 5 and item[1] in _DTYPES and type(item[2]) is list
                  and len(item[2]) <= 3 and type(item[3]) is str and type(item[4]) is bool, "numeric array descriptor")
            size = 1
            for dim in item[2]:
                _need(type(dim) is int and 0 <= dim <= MAX_BYTES, "array extent"); size *= dim
                _need(size <= MAX_BYTES, "array population")
            dtype = np.dtype(item[1]); _need(size * dtype.itemsize <= MAX_BYTES, "array byte budget")
            blob = bytes.fromhex(item[3]); _need(len(blob) == size * dtype.itemsize, "array byte length")
            result = np.frombuffer(blob, dtype=dtype).reshape(item[2])
            _need(dtype.kind != "f" or np.isfinite(result).all(), "nonfinite array")
            if item[4]: result = result.copy()
        elif kind == "timestamp":
            _need(len(item) == 3 and type(item[1]) is int and -(1 << 63) < item[1] < (1 << 63)
                  and type(item[2]) is str and len(item[2]) <= 128, "timestamp descriptor")
            result = pd.Timestamp(item[1], unit="ns", tz="UTC").tz_convert(item[2])
        elif kind == "record":
            _need(len(item) == 3 and item[1] in registry and is_dataclass(registry[item[1]])
                  and type(item[2]) is dict, "allowlisted record")
            cls = registry[item[1]]
            _need(set(item[2]) == {f.name for f in fields(cls) if f.init}, "exact record fields")
            result = cls(**{key: node(value, depth + 1) for key, value in item[2].items()})
        else:
            raise ValueError("controller graph: unknown object kind")
        active.remove(at); memo[at] = result
        return result

    result = node(raw["root"], 0)
    _need(len(memo) == len(table), "unreachable objects")
    return result
