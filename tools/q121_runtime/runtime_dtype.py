"""Closed, non-executable NumPy dtype descriptors for research output custody.

Only dtype reconstruction is supported, not arbitrary Python object restore or
live snapshot-pointer reconstruction. Unsupported metadata fails explicitly.
"""
from collections.abc import Mapping
import struct

SCHEMA = "quantbt.research.numpy_dtype.v1"
MAX_DEPTH, MAX_FIELDS, MAX_TEXT, MAX_NODES = 16, 256, 4096, 4096


def require(ok, message):
    if not ok:
        raise ValueError("dtype custody: " + message)


def _text(value):
    require(type(value) is str and len(value.encode("utf-8")) <= MAX_TEXT, "bounded text required")
    return value


class Metadata:
    def __init__(self):
        self.nodes = 0

    def tick(self, depth):
        self.nodes += 1
        require(depth <= MAX_DEPTH and self.nodes <= MAX_NODES, "metadata depth/node limit")

    def encode(self, value, depth=0):
        self.tick(depth)
        if value is None or type(value) in (bool, int, str):
            if type(value) is str:
                _text(value)
            if type(value) is int:
                require(value.bit_length() <= 512, "metadata integer limit")
            return {"kind": type(value).__name__, "value": value}
        if type(value) is float:
            return dict(kind="float64", bits=struct.pack(">d", value).hex())
        if type(value) is bytes:
            require(len(value) <= MAX_TEXT, "metadata byte limit")
            return dict(kind="bytes", hex=value.hex())
        if type(value) in (tuple, list):
            require(len(value) <= MAX_FIELDS, "metadata sequence limit")
            return dict(kind=type(value).__name__, items=[self.encode(v, depth+1) for v in value])
        if isinstance(value, Mapping):
            require(len(value) <= MAX_FIELDS and all(type(k) is str for k in value), "metadata mapping keys")
            return dict(kind="dict", items=[[_text(k), self.encode(v, depth+1)] for k, v in value.items()])
        raise ValueError("dtype custody: unsupported metadata type " + type(value).__qualname__)

    def decode(self, node, depth=0):
        self.tick(depth)
        require(type(node) is dict and type(node.get("kind")) is str, "metadata node schema")
        kind = node["kind"]
        if kind in ("NoneType", "bool", "int", "str"):
            require(set(node) == {"kind", "value"}, "metadata scalar fields")
            value = node["value"]
            expected = {"NoneType": type(None), "bool": bool, "int": int, "str": str}[kind]
            require(type(value) is expected, "metadata scalar type")
            if kind == "str":
                _text(value)
            if kind == "int":
                require(value.bit_length() <= 512, "metadata integer limit")
            return value
        if kind == "float64":
            require(set(node) == {"kind", "bits"} and type(node["bits"]) is str
                    and len(node["bits"]) == 16
                    and all(c in "0123456789abcdefABCDEF" for c in node["bits"]), "metadata float bits")
            return struct.unpack(">d", bytes.fromhex(node["bits"]))[0]
        if kind == "bytes":
            require(set(node) == {"kind", "hex"} and type(node["hex"]) is str
                    and len(node["hex"]) <= 2 * MAX_TEXT and len(node["hex"]) % 2 == 0
                    and all(c in "0123456789abcdefABCDEF" for c in node["hex"]), "metadata bytes schema")
            return bytes.fromhex(node["hex"])
        require(kind in ("tuple", "list", "dict") and set(node) == {"kind", "items"}
                and type(node["items"]) is list and len(node["items"]) <= MAX_FIELDS,
                "metadata collection schema")
        if kind == "dict":
            output = {}
            for pair in node["items"]:
                require(type(pair) is list and len(pair) == 2, "metadata pair")
                key = _text(pair[0]); require(key not in output, "duplicate metadata key")
                output[key] = self.decode(pair[1], depth+1)
            return output
        values = [self.decode(v, depth+1) for v in node["items"]]
        return tuple(values) if kind == "tuple" else values


def encode_dtype(dtype):
    import numpy as np

    require(isinstance(dtype, np.dtype), "NumPy dtype required")
    count = 0
    metadata_codec = Metadata()
    def encode(value, depth):
        nonlocal count
        count += 1
        require(depth <= MAX_DEPTH and count <= MAX_NODES, "dtype depth/node limit")
        common = dict(byteorder=value.byteorder, itemsize=value.itemsize, alignment=value.alignment,
            hasobject=value.hasobject, metadata=metadata_codec.encode(None if value.metadata is None else value.metadata))
        if value.fields is not None:
            names = value.names
            require(len(names) <= MAX_FIELDS, "dtype field limit")
            fields = []
            for name in names:
                field = value.fields[name]
                title = field[2] if len(field) == 3 else None
                require(title is None or type(title) is str, "unsupported field title")
                fields.append(dict(name=_text(name), dtype=encode(field[0], depth+1),
                    offset=int(field[1]), title=None if title is None else _text(title)))
            return dict(kind="struct", fields=fields, aligned=value.isalignedstruct, **common)
        if value.subdtype is not None:
            base, shape = value.subdtype
            return dict(kind="subarray", base=encode(base, depth+1), shape=list(shape), **common)
        return dict(kind="plain", code=_text(value.str), **common)
    return dict(schema=SCHEMA, node=encode(dtype, 0))


def decode_dtype(descriptor):
    import numpy as np

    require(type(descriptor) is dict and set(descriptor) == {"schema", "node"}
            and descriptor["schema"] == SCHEMA, "dtype schema")
    count = 0
    metadata_codec = Metadata()
    common = {"kind", "byteorder", "itemsize", "alignment", "hasobject", "metadata"}
    def decode(node, depth):
        nonlocal count
        count += 1
        require(depth <= MAX_DEPTH and count <= MAX_NODES and type(node) is dict, "dtype node limit/schema")
        kind = node.get("kind")
        extra = {"plain": {"code"}, "subarray": {"base", "shape"}, "struct": {"fields", "aligned"}}
        require(type(kind) is str and kind in extra and set(node) == common | extra[kind], "dtype node fields")
        require(node["byteorder"] in ("<", ">", "=", "|")
            and type(node["itemsize"]) is int and 0 <= node["itemsize"] <= 2**31-1
            and type(node["alignment"]) is int and node["alignment"] >= 1
            and type(node["hasobject"]) is bool, "dtype header types")
        metadata = metadata_codec.decode(node["metadata"])
        require(metadata is None or type(metadata) is dict, "dtype metadata mapping")
        kwargs = {} if metadata is None else dict(metadata=metadata)
        if kind == "plain":
            code = _text(node["code"])
            # Plain descriptors cannot smuggle a structured Python specification.
            require(code and code[0] in "<>=|", "canonical plain dtype code")
            value = np.dtype(code, **kwargs)
            require(value.fields is None and value.subdtype is None and value.str == code,
                    "canonical scalar dtype code")
            if value.byteorder != node["byteorder"]:
                value = value.newbyteorder(node["byteorder"])
            require(value.str == code, "contradictory scalar endian header")
        elif kind == "subarray":
            shape = node["shape"]
            require(type(shape) is list and 0 < len(shape) <= 32
                    and all(type(v) is int and 0 <= v <= 2**31-1 for v in shape), "dtype subarray shape")
            value = np.dtype((decode(node["base"], depth+1), tuple(shape)), **kwargs)
        else:
            rows = node["fields"]
            require(type(rows) is list and len(rows) <= MAX_FIELDS and type(node["aligned"]) is bool,
                    "dtype struct fields")
            names, formats, offsets, titles = [], [], [], []
            for row in rows:
                require(type(row) is dict and set(row) == {"name", "dtype", "offset", "title"}, "dtype field schema")
                name = _text(row["name"])
                require(name not in names and type(row["offset"]) is int
                        and 0 <= row["offset"] <= node["itemsize"], "dtype field name/offset")
                title = row["title"]
                require(title is None or type(title) is str, "dtype title type")
                names.append(name); formats.append(decode(row["dtype"], depth+1)); offsets.append(row["offset"])
                titles.append(None if title is None else _text(title))
            value = np.dtype(dict(names=names, formats=formats, offsets=offsets, titles=titles,
                itemsize=node["itemsize"]), align=node["aligned"], **kwargs)
        require(value.itemsize == node["itemsize"] and value.alignment == node["alignment"]
                and value.hasobject == node["hasobject"] and value.byteorder == node["byteorder"],
                "dtype reconstructed header mismatch")
        return value
    return decode(descriptor["node"], 0)
