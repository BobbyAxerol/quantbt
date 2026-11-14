"""Lossless controller audit columns and the shared full-getter tree traversal."""
from types import SimpleNamespace

import numpy as np

from .campaign164_store import require
from .controller_controls_output import AUDIT_FIELDS
from .limited165 import packets

SCHEMA = "quantbt.q121166.joint.audit_columns.v1"
TAG = "$joint_audit"
KINDS = dict.fromkeys(("bar_id", "source_event_id", "order_id"), "u64")
KINDS.update(dict.fromkeys(("source_economic_at", "committed_at", "requested_lots",
    "actual_fill_lots", "actual_position_lots", "stop_ticks", "take_ticks"), "i64"))
KINDS.update(dict.fromkeys(("raw_stop_numerator", "raw_take_numerator", "level_denominator"), "i128"))
KINDS.update(average_entry="f64", ambiguous="bool", reason="str", status="str")
NULLABLE = {"order_id", "stop_ticks", "take_ticks", "raw_stop_numerator",
            "raw_take_numerator", "level_denominator", "reason", "status"}
DTYPES = dict(u64="<u8", i64="<i8", i128="|u1", f64="<f8", bool="|b1", str="<u4")
MAX_ERRORS = 256


def _need(ok, message):
    require(ok, "joint archive columns: " + message)


def _values(rows, field):
    kind, values, valid = KINDS[field], [], []
    for row in rows:
        item = row[field]
        _need(item is not None or field in NULLABLE, field + " cannot be null")
        valid.append(item is not None)
        if item is None:
            values.append("" if kind == "str" else 0)
            continue
        if kind in ("u64", "i64", "i128"):
            bits = 128 if kind == "i128" else 64
            lower, upper = (0, 2**64) if kind == "u64" else (-(2**(bits-1)), 2**(bits-1))
            _need(type(item) is int and lower <= item < upper, field + " integer domain")
        else:
            _need(type(item) is {"f64": float, "bool": bool, "str": str}[kind], field + " scalar type")
        values.append(item)
    return values, np.asarray(valid, dtype="bool")


def encode_audit(rows, emit):
    _need(type(rows) is list and len(rows) <= 200000, "finite audit row budget")
    _need(all(type(row) is dict and set(row) == set(AUDIT_FIELDS) for row in rows),
          "complete audit field roster")
    columns = {}
    for field in AUDIT_FIELDS:
        kind = KINDS[field]
        values, valid = _values(rows, field)
        spec = dict(kind=kind)
        if kind == "i128":
            raw = b"".join(value.to_bytes(16, "little", signed=True) for value in values)
            data = np.frombuffer(raw, dtype="uint8").reshape(len(rows), 16)
        elif kind == "str":
            strings, ids, codes, offsets, parts = [], {}, [], [0], []
            for value, present in zip(values, valid, strict=True):
                if present and value not in ids:
                    ids[value] = len(strings)
                    strings.append(value)
                    parts.append(value.encode("utf-8", errors="surrogatepass"))
                    offsets.append(offsets[-1] + len(parts[-1]))
                codes.append(ids[value] if present else 0)
            data = np.asarray(codes, dtype=DTYPES[kind])
            spec["text"] = emit(np.frombuffer(b"".join(parts), dtype="uint8"))
            spec["offsets"] = emit(np.asarray(offsets, dtype="<u8"))
        else:
            data = np.asarray(values, dtype=DTYPES[kind])
        spec["values"] = emit(data)
        if field in NULLABLE:
            spec["valid"] = emit(valid)
        columns[field] = spec
    return {TAG: dict(schema=SCHEMA, rows=len(rows), columns=columns)}


def decode_audit(tag, load):
    _need(set(tag) == {TAG}, "audit tag")
    spec = tag[TAG]
    _need(type(spec) is dict and set(spec) == {"schema", "rows", "columns"}
          and spec["schema"] == SCHEMA, "audit schema")
    count, columns = spec["rows"], spec["columns"]
    _need(type(count) is int and 0 <= count <= 200000 and type(columns) is dict
          and set(columns) == set(AUDIT_FIELDS), "audit cardinality/fields")
    decoded = {}
    for field in AUDIT_FIELDS:
        item, kind = columns[field], KINDS[field]
        keys = {"kind", "values"} | ({"valid"} if field in NULLABLE else set())
        keys |= {"text", "offsets"} if kind == "str" else set()
        _need(type(item) is dict and set(item) == keys and item["kind"] == kind, "column schema")
        data = load(item["values"])
        _need(data.dtype.str == DTYPES[kind] and data.shape == ((count, 16) if kind == "i128" else (count,))
              and not data.flags.writeable, "column dtype/shape/ownership")
        valid = load(item["valid"]) if field in NULLABLE else np.ones(count, dtype="bool")
        _need(valid.dtype.str == "|b1" and valid.shape == (count,)
              and (field not in NULLABLE or not valid.flags.writeable), "nullable mask dtype/shape/ownership")
        if kind == "i128":
            values = [int.from_bytes(row.tobytes(), "little", signed=True) for row in data]
        elif kind == "str":
            text, offsets = load(item["text"]), load(item["offsets"])
            _need(text.dtype.str == "|u1" and text.ndim == 1 and offsets.dtype.str == "<u8"
                  and offsets.ndim == 1 and len(offsets) >= 1 and int(offsets[0]) == 0
                  and int(offsets[-1]) == text.nbytes and np.all(offsets[1:] >= offsets[:-1])
                  and not text.flags.writeable and not offsets.flags.writeable,
                  "text dictionary offsets")
            strings = [text[int(a):int(b)].tobytes().decode("utf-8", errors="surrogatepass")
                       for a, b in zip(offsets[:-1], offsets[1:], strict=True)]
            used = {int(code) for code, present in zip(data, valid, strict=True) if present}
            _need(len(set(strings)) == len(strings) and used == set(range(len(strings))),
                  "unknown/orphan/duplicate text dictionary entry")
            values = [strings[int(code)] if present else "" for code, present in zip(data, valid, strict=True)]
        else:
            values = [value.item() for value in data]
        _need(all(present or value == ("" if kind == "str" else 0)
                  for value, present in zip(values, valid, strict=True)), "noncanonical null storage")
        if kind == "str":
            _need(np.all(data[~valid] == 0), "noncanonical null text code")
        decoded[field] = [value if present else None for value, present in zip(values, valid, strict=True)]
    return [{field: decoded[field][index] for field in AUDIT_FIELDS} for index in range(count)]


class _Children:
    """Let the shared walker own getters/errors, delegating its children only."""
    def __init__(self, owner, root, depth):
        self.owner, self.root, self.path, self.depth = owner, root, root, depth

    def handles(self, path):
        self.path = path
        return path != self.root

    def capture(self, value, _capture_array):
        return self.owner.capture(value, self.path, self.depth+1)


class _Errors(list):
    def append(self, value):
        _need(len(self) < MAX_ERRORS, "getter error budget")
        super().append(value)


class Capture:
    def __init__(self, emit):
        self.emit, self.errors, self.partial_root = emit, _Errors(), {}

    def capture(self, value, path, depth=0):
        _need(depth <= 24, "tree depth budget")
        if isinstance(value, np.ndarray):
            return self.emit(value)
        if path == "native.bar_controller" and value is not None:
            _need(type(value) is dict and "audit" in value
                  and all(type(key) is str and not key.startswith("$") for key in value),
                  "full controller dictionary required")
            return {key: encode_audit(member, self.emit) if key == "audit"
                    else self.capture(member, path + "." + key, depth+1) for key, member in value.items()}
        return packets._capture(value, {}, self.errors, path, depth=depth, tree_codec=_Children(self, path, depth))

    def root(self, result, exception):
        native = None if result is None else result.native
        history = None if result is None else result.observation_history
        root = self.partial_root
        root["native"] = self.capture(native, "native")
        root["metadata"] = self.capture(None if result is None else result.metadata, "metadata")
        root["observation_history"] = None if history is None else {"$object": dict(
            buffers=self.capture(history.buffers, "history.buffers"),
            header=self.capture(history.header, "history.header"))}
        root["exception"] = self.capture(packets._exception(exception), "exception")
        root["capture_errors"] = []
        index = 0
        while index < len(self.errors):
            root["capture_errors"].append(self.capture(self.errors[index], "capture_errors[]"))
            index += 1
        return root


def unpack_root(root, load):
    _need(type(root) is dict and set(root) == {"native", "metadata", "observation_history", "exception", "capture_errors"}
          and type(root["capture_errors"]) is list and len(root["capture_errors"]) <= MAX_ERRORS,
          "whole result schema")
    errors, error_refs = root["capture_errors"], set()
    _need(all(type(error) is dict and set(error) == {"path", "exception"}
              and type(error["path"]) is str and type(error["exception"]) is dict for error in errors),
          "getter error roster")

    def unpack(value, path, depth=0):
        _need(depth <= 24, "tree depth budget")
        if type(value) is dict:
            if "$joint_array" in value:
                return load(value)
            if TAG in value:
                _need(path == "native.bar_controller.audit", "audit tag path")
                return decode_audit(value, load)
            if "$object" in value:
                _need(set(value) == {"$object"} and type(value["$object"]) is dict, "object tag")
                return SimpleNamespace(**unpack(value["$object"], path, depth+1))
            if "$capture_error" in value:
                index = value["$capture_error"]
                _need(set(value) == {"$capture_error"} and type(index) is int
                      and 0 <= index < len(errors) and index not in error_refs
                      and errors[index]["path"] == path, "capture error reference/path binding")
                error_refs.add(index)
                return value
            _need(all(type(key) is str and not key.startswith("$") for key in value), "unknown tree tag")
            return {key: unpack(member, path + "." + key if path else key, depth+1)
                    for key, member in value.items()}
        if type(value) is list:
            return [unpack(member, path + "[]", depth+1) for member in value]
        return value

    result = SimpleNamespace(**unpack(root, ""))
    _need(error_refs == set(range(len(errors))), "orphan getter error")
    return result
