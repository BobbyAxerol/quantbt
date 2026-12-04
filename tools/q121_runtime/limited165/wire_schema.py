"""Closed, immutable output layouts; finite domains are not input certificates."""
from dataclasses import dataclass
import hashlib
import io
import json
from math import prod
from pathlib import Path
from types import MappingProxyType

import numpy as np

WHEEL_SHA256 = "e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa"
SCHEMA = "quantbt.q121165.actual_wire.v1"
ROSTER_SHA256 = "e233ceab6b24648d800fc13122366f0238dc4ed5f5be3baf56c380f825419faa"
DTYPES = MappingProxyType({"|b1": 1, "|i1": 1, "|u1": 1, "<u4": 4, "<u8": 8, "<i8": 8, "<f8": 8})
DTYPE_NAMES = MappingProxyType({"bool": "|b1", "int8": "|i1", "uint8": "|u1", "uint32": "<u4",
                               "uint64": "<u8", "int64": "<i8", "float64": "<f8"})


def need(condition, message):
    if not condition:
        raise ValueError("actual wire: " + message)


def natural(value):
    return type(value) is int and 0 <= value <= 2**63 - 1


def canonical_dtype(value):
    """Normalize declarations only; runtime arrays still require exact dtype."""
    need(type(value) is str, "primitive dtype")
    result = DTYPE_NAMES.get(value, value)
    need(result in DTYPES, "primitive dtype")
    return result


@dataclass(frozen=True, slots=True)
class Layout:
    kind: str
    dtype: str | None = None
    shape: tuple[int | None, ...] = ()
    maximum: int | None = None
    fields: tuple[tuple[str, "Layout"], ...] = ()
    item: "Layout | None" = None
    class_name: str | None = None
    nullable: bool = False
    tagged: bool = False
    text_domain: str = "utf8"

    def __post_init__(self):
        need(self.kind in {"unknown", "null", "bool", "int", "float", "str", "array", "list", "tuple", "object"}, "layout kind")
        need(type(self.nullable) is bool and type(self.tagged) is bool
             and (self.maximum is None or natural(self.maximum)), "layout limit")
        need(self.text_domain in {"utf8", "printable_ascii", "printable_ascii_2escapes"}
             and (self.kind == "str" or self.text_domain == "utf8"), "text domain")
        need(self.class_name is None or type(self.class_name) is str and bool(self.class_name), "class name")
        need(type(self.shape) is tuple and len(self.shape) <= 8
             and all(d is None or natural(d) for d in self.shape), "immutable shape")
        need(type(self.fields) is tuple and all(type(p) is tuple and len(p) == 2 and type(p[0]) is str
             and p[0] and not p[0].startswith("$") and type(p[1]) is Layout for p in self.fields), "immutable fields")
        need(len({p[0] for p in self.fields}) == len(self.fields), "duplicate field")
        if self.kind == "tuple":
            need(tuple(name for name, _ in self.fields) == tuple(map(str, range(len(self.fields))))
                 and self.item is None and self.class_name is None, "fixed tuple fields")
        if self.kind == "array":
            object.__setattr__(self, "dtype", canonical_dtype(self.dtype))
        if self.kind == "list":
            need(type(self.item) is Layout, "list item layout")
        if self.kind == "int":
            need(self.maximum is None or 1 <= self.maximum <= 128, "integer bit domain")


@dataclass(frozen=True, slots=True)
class MaskLink:
    value: str
    mask: str
    width: int = 1

    def __post_init__(self):
        need(type(self.value) is str and type(self.mask) is str and self.value != self.mask
             and natural(self.width) and self.width > 0, "mask link")


def roster():
    path = Path(__file__).with_name("actual_roster.json")
    raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == ROSTER_SHA256, "roster source seal")
    value = json.loads(raw)
    need(value["schema"] == "quantbt.q121165.actual_roster.v1" and value["wheel_sha256"] == WHEEL_SHA256,
         "code-owned roster identity")
    return value


def validate_roster(layout, declared=None):
    """Source-class coverage only, not a live wheel or cardinality assertion."""
    declared = roster() if declared is None else declared
    if layout.class_name is not None:
        need(layout.kind == "object" and layout.class_name in declared["classes"], "unregistered native class")
        spec = declared["classes"][layout.class_name]
        fields = dict(layout.fields)
        need(set(fields) == set(spec["getters"]) | set(spec["methods"]), "complete getter/method roster")
        for name, info in spec["getters"].items():
            child = fields[name]
            if info["dtype"] is not None:
                need((child.kind == "null" and info["optional"]) or
                     child.kind in {"array", "unknown"} and (child.kind == "unknown"
                     or child.dtype == canonical_dtype(info["dtype"])), "getter dtype: " + name)
    for _, child in layout.fields:
        validate_roster(child, declared)
    if layout.item is not None:
        validate_roster(layout.item, declared)


def native_layout(class_name, fields):
    """Missing obligations are UNKNOWN; they never acquire guessed row counts."""
    spec = roster()["classes"][class_name]
    names = set(spec["getters"]) | set(spec["methods"])
    need(set(fields) <= names, "unknown getter declaration")
    result = Layout("object", class_name=class_name,
                    fields=tuple((name, fields.get(name, Layout("unknown"))) for name in sorted(names)))
    validate_roster(result)
    return result


def fingerprint(layout):
    from dataclasses import asdict
    def defaults(value):
        if isinstance(value, dict):
            return {k: defaults(v) for k, v in value.items()
                    if not (k == "text_domain" and v == "utf8")}
        if isinstance(value, (tuple, list)):
            return [defaults(v) for v in value]
        return value
    return hashlib.sha256(json.dumps(defaults(asdict(layout)), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def npy_bytes(layout):
    need(layout.kind == "array" and all(d is not None for d in layout.shape), "known NPY shape")
    stream = io.BytesIO()
    np.lib.format.write_array_header_1_0(stream, dict(descr=layout.dtype, fortran_order=False, shape=layout.shape))
    return len(stream.getvalue()) + prod(layout.shape) * DTYPES[layout.dtype]


def measure(layout, depth=0):
    """(compact JSON upper, nodes, array bytes, NPY bytes, array count, depth).

    Alias occurrences are deliberately counted independently. Array placeholders
    use fixed <=4-digit indices. Pretty JSON overhead is added by wire_bounds.
    """
    need(depth <= 24, "nesting domain")
    kind = layout.kind
    if kind == "unknown":
        return None
    if kind == "array":
        if any(d is None for d in layout.shape):
            return None
        return (32, 3, prod(layout.shape) * DTYPES[layout.dtype], npy_bytes(layout), 1, depth + 1)
    if kind in {"null", "bool", "float", "int", "str"}:
        if kind in {"int", "str"} and layout.maximum is None:
            return None
        size = {"null": 4, "bool": 5, "float": 32}.get(kind)
        if kind == "int":
            size = len(str(2**layout.maximum - 1)) + 1
        if kind == "str":
            size = 2 + (2 if layout.text_domain == "printable_ascii" else 6) * layout.maximum
            if layout.text_domain == "printable_ascii_2escapes":
                size = 2 + layout.maximum + min(2, layout.maximum)
        return (max(size, 4) if layout.nullable else size, 1, 0, 0, 0, depth)
    if kind == "list" and layout.maximum is None:
        return None
    if kind == "list":
        if layout.maximum == 0:
            return (4 if layout.nullable else 2, 1, 0, 0, 0, depth)
        child = measure(layout.item, depth + 1)
        if child is None:
            return None
        n = layout.maximum
        return (max(4 if layout.nullable else 0, 2 + n * child[0] + max(0, n - 1)),
                1 + n * child[1], n * child[2], n * child[3], n * child[4], child[5])
    children = [measure(node, depth + 1) for _, node in layout.fields]
    if any(child is None for child in children):
        return None
    keys = sum(len(json.dumps(name, ensure_ascii=True)) + 1 for name, _ in layout.fields)
    values = tuple(sum(row[i] for row in children) for i in range(5))
    if kind == "tuple":
        return (max(4 if layout.nullable else 0, 2 + values[0] + max(0, len(children) - 1)),
                1 + values[1], values[2], values[3], values[4],
                max((row[5] for row in children), default=depth))
    # Native objects are wrapped in {"$object":...}; ordinary mappings are not.
    wrap = 12 if layout.class_name is not None or layout.tagged else 0
    return (max(4 if layout.nullable else 0, 2 + keys + values[0] + max(0, len(children) - 1) + wrap),
            1 + values[1] + (2 if wrap else 0), values[2], values[3], values[4],
            max((row[5] for row in children), default=depth) + (1 if wrap else 0))


def deflate_upper(size):
    """zlib default compressBound plus wrapper slack; no compression-ratio bet."""
    return size + (size >> 12) + (size >> 14) + (size >> 25) + 64


def wire_bounds(layout, *, header_mode="legacy"):
    need(header_mode in {"legacy", "indent2_v1"}, "header bound policy")
    row = measure(layout)
    if row is None:
        return dict(status="HOLD_OUTPUT_BOUND", reason="UNKNOWN_FIELD_DOMAIN", actual_source_certified=False)
    compact, nodes, array_bytes, expanded, count, depth = row
    header = compact + nodes * (2 * depth + 8) + 2
    if header_mode == "indent2_v1":
        from .wire_pretty import pretty_upper
        header = pretty_upper(layout) + 1  # Existing store.json_bytes newline.
    # Every NPZ member gets its own deflate framing/slack. Force-ZIP64 local
    # headers and a possible descriptor/central extra are budgeted, even if absent.
    per_member = 30 + 20 + 24 + 46 + 28 + 2 * len("native__a0255.npy")
    archive = (deflate_upper(expanded) + max(0, count - 1) * 64 + count * per_member + 98) if count else 0
    encoded = deflate_upper(header) + (deflate_upper(archive) if count else 0)
    status = "DECLARED_WIRE_DOMAIN_FITS" if (depth <= 24 and count <= 256 and array_bytes <= 4 * 1024**2
             and expanded <= 4 * 1024**2 and header <= 256 * 1024
             and archive + header <= 4 * 1024**2 and encoded <= 4 * 1024**2) else "REJECT_OUTPUT_BOUND"
    return dict(status=status, header_bytes=header, array_bytes=array_bytes, array_count=count,
                expanded_npy_bytes=expanded, archive_bytes=archive, encoded_bytes=encoded,
                actual_source_certified=False, source_inventory="SEPARATE_QUALIFICATION_REQUIRED")
