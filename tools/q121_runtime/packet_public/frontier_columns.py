"""Versioned lossless JSON columns in byte arrays, never financial arithmetic."""
import hashlib
import json
from types import SimpleNamespace

import numpy as np

from ..packet_native.surface import FRONTIER_GETTERS

SCHEMA = "quantbt.report_frontiers.columns.v2"
TAG = "$frontier_columns_v2"
FIELDS = tuple(sorted(FRONTIER_GETTERS))
FINGERPRINT = hashlib.sha256(json.dumps((SCHEMA, FIELDS, "utf8-json-columns-i128-v1")).encode()).hexdigest()
MAX_ROWS, MAX_BYTES, MAX_NODES = 128, 4*1024**2, 250000


def need(ok, reason):
    if not ok:
        raise ValueError("frontier columns: "+reason)


def _json(raw):
    def unique(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
        parse_float=lambda _: (_ for _ in ()).throw(ValueError("frontier columns: float not allowed")),
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("frontier columns: nonfinite value")))


class FrontierColumnsV2:
    schema = SCHEMA
    fingerprint = FINGERPRINT

    @staticmethod
    def handles(path):
        return path == "native.order_execution.report_frontiers"

    def capture(self, rows, capture_array):
        if rows is None:
            return None
        need(type(rows) in (tuple, list) and len(rows) <= MAX_ROWS, "row cardinality")
        strings, ids, nodes = [], {}, 0
        def value(item, depth=0):
            nonlocal nodes
            nodes += 1
            need(depth <= 24 and nodes <= MAX_NODES, "tree depth/node bound")
            if item is None or type(item) is bool:
                return item
            if type(item) is int:
                need(-(2**127) <= item < 2**127, "integer i128/u64 domain")
                return item
            if type(item) is str:
                if item not in ids:
                    ids[item] = len(strings)
                    strings.append(item)
                return {"s": ids[item]}
            need(type(item) in (tuple, list), "unsupported scalar/container")
            return [value(child, depth+1) for child in item]
        columns = [[] for _ in FIELDS]
        for row in rows:
            need(type(row) is SimpleNamespace or
                 type(row).__module__ == "_quantbt_native" and type(row).__name__ == "OrderReportFrontierCore",
                 "frontier class")
            need({name for name in dir(row) if not name.startswith("_")} == set(FIELDS), "complete field roster")
            for column, name in zip(columns, FIELDS, strict=True):
                column.append(value(getattr(row, name)))
        total = 0
        def array(item):
            nonlocal total
            raw = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()
            total += len(raw)
            need(total <= MAX_BYTES, "raw column-byte budget")
            return capture_array(np.frombuffer(raw, dtype="uint8"))
        encoded = [array(column) for column in columns]
        dictionary = array(strings)
        return {TAG: dict(schema=SCHEMA, fingerprint=FINGERPRINT, fields=list(FIELDS),
            rows=len(rows), columns=encoded, strings=dictionary)}

    def decode(self, tag, unpack):
        need(type(tag) is dict and set(tag) == {TAG}, "tag shape")
        spec = tag[TAG]
        need(type(spec) is dict and set(spec) == {"schema", "fingerprint", "fields", "rows", "columns", "strings"},
             "encoded schema fields")
        need(spec["schema"] == SCHEMA and spec["fingerprint"] == FINGERPRINT and spec["fields"] == list(FIELDS),
             "schema/fingerprint/field identity")
        count = spec["rows"]
        need(type(count) is int and 0 <= count <= MAX_ROWS and type(spec["columns"]) is list
             and len(spec["columns"]) == len(FIELDS), "row/column cardinality")
        total, nodes = 0, 0
        def raw(ref):
            nonlocal total
            array = unpack(ref)
            need(type(array) is np.ndarray and array.ndim == 1 and array.dtype == np.dtype("uint8")
                 and not array.flags.writeable, "immutable byte-column dtype")
            total += array.nbytes
            need(total <= MAX_BYTES, "raw column-byte budget")
            return _json(array.tobytes())
        strings = raw(spec["strings"])
        need(type(strings) is list and all(type(s) is str for s in strings) and len(strings) == len(set(strings)),
             "unique exact text dictionary")
        used = set()
        def value(item, depth=0):
            nonlocal nodes
            nodes += 1
            need(depth <= 24 and nodes <= MAX_NODES, "tree depth/node bound")
            if item is None or type(item) is bool:
                return item
            if type(item) is int:
                need(-(2**127) <= item < 2**127, "integer i128/u64 domain")
                return item
            if type(item) is dict:
                need(set(item) == {"s"} and type(item["s"]) is int and 0 <= item["s"] < len(strings), "text dictionary reference")
                used.add(item["s"])
                return strings[item["s"]]
            need(type(item) is list, "unsupported decoded scalar/container")
            return [value(child, depth+1) for child in item]
        columns = [raw(ref) for ref in spec["columns"]]
        need(all(type(column) is list and len(column) == count for column in columns), "aligned column lengths")
        decoded = [[value(item) for item in column] for column in columns]
        need(used == set(range(len(strings))), "orphan dictionary entries")
        return [SimpleNamespace(**{name: column[i] for name, column in zip(FIELDS, decoded, strict=True)})
                for i in range(count)]
