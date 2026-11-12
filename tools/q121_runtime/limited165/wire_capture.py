"""Versioned closed capture of declared outputs, including committed partials."""
from collections.abc import Mapping
from dataclasses import dataclass
import math
import re
import hashlib
import json
import sys
import traceback
from types import SimpleNamespace
from math import prod

import numpy as np

from .wire_schema import Layout, MaskLink, WHEEL_SHA256, fingerprint, need, roster, validate_roster, wire_bounds

SIGNED_ALIAS_ERROR = "legacy signed reservation metadata cannot represent these IDs; use reservation_metadata_u64"
NATIVE_CODES = frozenset(("Overflow", "UnknownAccount", "UnknownCurrency", "UnknownInstrument",
    "InsufficientSpendable", "BorrowCapacity", "InsufficientLiability", "InvalidReservation",
    "StalePreview", "DuplicateConflict", "UnsupportedCorrection", "Capacity", "Poisoned",
    "InjectedPrecommit", "CommittedOutputIncomplete"))


def object_layout(**fields):
    return Layout("object", fields=tuple(sorted(fields.items())))


def error_layout():
    marker = object_layout(present=Layout("bool"), value=Layout("int", maximum=64, nullable=True))
    return object_layout(module=Layout("str", maximum=32), type=Layout("str", maximum=64),
        message=Layout("str", maximum=2048), args=Layout("list", maximum=1, item=Layout("str", maximum=2048)),
        traceback=Layout("str", maximum=8192), attributes=object_layout(failed_operation=marker, uncertain_operation=marker),
        partial_location=Layout("str", maximum=16), classification=Layout("str", maximum=32))


@dataclass(frozen=True, slots=True)
class CapturePlan:
    native: Layout
    metadata: Layout
    history: Layout = Layout("null")
    masks: tuple[MaskLink, ...] = ()
    wheel_sha256: str = WHEEL_SHA256
    header_mode: str = "legacy"

    def __post_init__(self):
        need(all(type(n) is Layout for n in (self.native, self.metadata, self.history)), "typed root layout")
        need(type(self.masks) is tuple and all(type(m) is MaskLink for m in self.masks), "immutable mask links")
        need(self.wheel_sha256 == WHEEL_SHA256, "artifact not registered")
        need(self.header_mode in {"legacy", "indent2_v1"}, "header bound policy")
        validate_roster(self.native)
        validate_roster(self.history)

    @property
    def root(self):
        from dataclasses import replace
        fault = object_layout(path=Layout("str", maximum=512), message=Layout("str", maximum=len(SIGNED_ALIAS_ERROR)))
        return object_layout(native=self.native, metadata=self.metadata, observation_history=self.history,
            exception=replace(error_layout(), nullable=True), capture_errors=Layout("list", maximum=1, item=fault))

    @property
    def identity(self):
        from dataclasses import asdict
        value = dict(schema="quantbt.q121165.closed_capture.v1", layout=fingerprint(self.root),
                     masks=[asdict(link) for link in self.masks], wheel=self.wheel_sha256,
                     numpy=np.__version__, python=list(sys.version_info[:3]))
        if self.header_mode != "legacy":
            value["header_mode"] = self.header_mode
        return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def preflight(self):
        limits = wire_bounds(self.root, header_mode=self.header_mode)
        nodes = {}
        def visit(node, path):
            nodes[path] = node
            for name, child in node.fields:
                visit(child, path + "." + name)
        for path, node in (("native", self.native), ("metadata", self.metadata), ("history", self.history)):
            visit(node, path)
        for link in self.masks:
            value, mask = nodes.get(link.value), nodes.get(link.mask)
            if value is None or mask is None or value.kind == "unknown" or mask.kind == "unknown":
                return dict(status="HOLD_OUTPUT_BOUND", reason="MASK_PATH_UNKNOWN", actual_source_certified=False)
            if value.kind != "array" or mask.kind != "array" or mask.dtype != "|b1":
                return dict(status="REJECT_OUTPUT_BOUND", reason="MASK_LAYOUT_INVALID", actual_source_certified=False)
            if any(d is None for d in (*value.shape, *mask.shape)):
                return dict(status="HOLD_OUTPUT_BOUND", reason="MASK_CARDINALITY_UNKNOWN", actual_source_certified=False)
            if prod(value.shape) != prod(mask.shape) * link.width:
                return dict(status="REJECT_OUTPUT_BOUND", reason="MASK_ROW_CARDINALITY", actual_source_certified=False)
        return limits


def closed_exception(error):
    """Only known native ValueError shapes; arbitrary user exceptions stay held.

    Preserve optional marker presence, not just a defaulted null. The native
    partial is captured through the same full native layout, never repr/pickle.
    """
    if error is None:
        return None, None
    need(type(error) is ValueError and len(error.args) == 1 and type(error.args[0]) is str, "unregistered exception")
    attrs = vars(error)
    need(set(attrs) <= {"quantbt_financial_partial", "failed_operation", "uncertain_operation"}
         and error.__cause__ is None and error.__context__ is None, "unclosed exception attributes/chain")
    message = error.args[0]
    reason = message.removeprefix("financial order session: ").removeprefix("risk assessment failed after financial replay: ")
    reason = re.sub(r"; failed_operation=(?:None|Some\([0-9]+\))$", "", reason)
    need(reason in NATIVE_CODES or re.fullmatch(r'(?:InvalidInput|NumericContract)\("[^"\n]{1,512}"(?:, "[^"\n]{1,512}")?\)', reason),
         "unregistered native error reason")
    markers = {}
    for name in ("failed_operation", "uncertain_operation"):
        value = attrs.get(name)
        need(value is None or type(value) is int and 0 <= value < 2**64, "operation marker")
        markers[name] = dict(present=name in attrs, value=value)
    partial = attrs.get("quantbt_financial_partial")
    return dict(module="builtins", type="ValueError", message=message, args=[message],
        traceback="".join(traceback.format_exception(error, chain=False)), attributes=markers,
        partial_location="native" if partial is not None else "none",
        classification="NATIVE_PARTIAL" if partial is not None else "NO_PARTIAL_EXPOSED"), partial


class ClosedCapture:
    def __init__(self, plan, *, proof_kind):
        need(type(plan) is CapturePlan and proof_kind in {"synthetic_test", "actual_native"}, "capture plan/provenance")
        need(plan.preflight()["status"] == "DECLARED_WIRE_DOMAIN_FITS", "unknown/oversized wire domain")
        self.plan, self.proof_kind = plan, proof_kind
        self.arrays, self.paths, self.errors = {}, {}, []
        self.absent_objects = set()

    def value(self, node, value, path="root", depth=0):
        need(depth <= 24 and node.kind != "unknown", "unknown/deep capture field: " + path)
        if value is None:
            need(node.nullable or node.kind == "null", "unexpected null: " + path)
            if node.kind == "object" and node.nullable:
                self.absent_objects.add(path)
            return None
        if node.kind == "array":
            need(type(value) is np.ndarray and not np.ma.isMaskedArray(value) and value.dtype.str == node.dtype
                 and len(value.shape) == len(node.shape) and all(a <= b for a, b in zip(value.shape, node.shape, strict=True)),
                 "array dtype/upper shape: " + path)
            need(len(self.arrays) < 256 and sum(a.nbytes for a in self.arrays.values()) + value.nbytes <= 4 * 1024**2,
                 "array budget")
            name = "native__a" + str(len(self.arrays)).zfill(4)
            order = "F" if value.flags.f_contiguous and not value.flags.c_contiguous else "C"
            frozen = np.frombuffer(value.tobytes(order=order), dtype=value.dtype).reshape(value.shape, order=order)
            self.arrays[name] = self.paths[path] = frozen
            return {"$array": name}
        if node.kind == "object":
            fields = dict(node.fields)
            if node.class_name is not None:
                if self.proof_kind == "actual_native":
                    need(type(value).__module__ == "_quantbt_native" and type(value).__name__ == node.class_name,
                         "actual native class identity")
                names = {n for n in dir(value) if not n.startswith("_")}
                need(names == set(fields), "runtime getter roster changed: " + path)
                methods = set(roster()["classes"][node.class_name]["methods"])
            else:
                if path == "history" and type(value).__name__ == "FinancialObservationHistory":
                    from quantbt.backends.financial_observations import FinancialObservationHistory
                    need(type(value) is FinancialObservationHistory, "public history class identity")
                    value = dict(buffers=value.buffers, header=value.header)
                need(isinstance(value, Mapping) or type(value) is SimpleNamespace, "closed mapping/object")
                names = set(value) if isinstance(value, Mapping) else set(vars(value))
                need(names == set(fields), "mapping fields changed: " + path)
                methods = set()
            output = {}
            for name, child in node.fields:
                try:
                    member = value[name] if isinstance(value, Mapping) else getattr(value, name)
                    if name in methods:
                        need(callable(member), "required callable: " + name)
                        member = member()
                except ValueError as error:
                    if name != "reservation_metadata" or str(error) != SIGNED_ALIAS_ERROR or len(self.errors) >= 1:
                        raise
                    output[name] = {"$capture_error": len(self.errors)}
                    self.errors.append(dict(path=path + "." + name, message=SIGNED_ALIAS_ERROR))
                    continue
                output[name] = self.value(child, member, path + "." + name, depth + 1)
            return {"$object": output} if node.class_name is not None or node.tagged else output
        if node.kind == "tuple":
            need(type(value) in (list, tuple) and len(value) == len(node.fields), "fixed tuple arity: " + path)
            return [self.value(child, v, path + f"[{i}]", depth + 1)
                    for i, ((_, child), v) in enumerate(zip(node.fields, value, strict=True))]
        if node.kind == "list":
            need(type(value) in (list, tuple) and len(value) <= node.maximum, "sequence upper count: " + path)
            return [self.value(node.item, v, path + f"[{i}]", depth + 1) for i, v in enumerate(value)]
        valid = {"bool": type(value) is bool, "int": type(value) is int and abs(value) < 2**(node.maximum or 1),
                 "float": type(value) is float and math.isfinite(value),
                 "str": type(value) is str and len(value.encode("utf-8")) <= (node.maximum or 0)}
        need(valid.get(node.kind, False), "scalar domain: " + path)
        if node.kind == "str" and node.text_domain in {"printable_ascii", "printable_ascii_2escapes"}:
            need(all(32 <= ord(c) <= 126 for c in value), "printable ASCII domain: " + path)
            if node.text_domain == "printable_ascii_2escapes":
                need(sum(c in '\\"' for c in value) <= 2, "ASCII escaped character domain: " + path)
        return value

    def capture(self, result, exception=None):
        error, partial = closed_exception(exception)
        native = partial if result is None else result.native
        need(result is None or partial is None or result.native is partial, "conflicting partial/native owners")
        root = dict(native=self.value(self.plan.native, native, "native"),
                    metadata=self.value(self.plan.metadata, None if result is None else result.metadata, "metadata"),
                    observation_history=self.value(self.plan.history, None if result is None else result.observation_history, "history"),
                    exception=None, capture_errors=None)
        root["exception"] = self.value(dict(self.plan.root.fields)["exception"], error, "exception")
        root["capture_errors"] = self.value(dict(self.plan.root.fields)["capture_errors"], self.errors, "capture_errors")
        for link in self.plan.masks:
            values, mask = self.paths.get(link.value), self.paths.get(link.mask)
            if values is None and mask is None and any(
                    link.value.startswith(parent + ".") and link.mask.startswith(parent + ".")
                    for parent in self.absent_objects):
                continue
            need(values is not None and mask is not None and mask.dtype.kind == "b"
                 and values.size == mask.size * link.width, "row mask alignment")
        return root, self.arrays, not self.errors and native is not None
