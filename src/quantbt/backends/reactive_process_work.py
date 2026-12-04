"""Detached opt-in scalar-worker work packets; no process/account execution."""
from __future__ import annotations

import json
import os

from ..optimization.reactive_native_work import ReactiveWorkBindingV1, ReactiveWorkSnapshotV1

SCHEMA = "quantbt.reactive.process_work.v1"
_FIELDS = {"schema", "session_id", "generation", "request_id", "worker_pid", "binding", "capture"}
_CAPTURE_FIELDS = {"schema", "binding", "producer_pid", "execution_crossings", "execution_outcome",
                   "execution_exception_type", "capture_error_type", "post_execution_exception_type",
                   "native_work", "caller_lineage_qualified", "six_counter_complete"}


def detach_process_work_candidate(value):
    """Never invoke arbitrary worker objects' copy/serialization protocols."""
    remaining = 512

    def clone(item, depth):
        nonlocal remaining
        remaining -= 1
        if remaining < 0 or depth > 8:
            raise ValueError("reactive work packet node/depth bound exceeded")
        if item is None or type(item) is bool:
            return item
        if type(item) is int and -(1 << 63) <= item <= (1 << 64) - 1:
            return item
        if type(item) is str and len(item) <= 2048:
            return item
        if type(item) is list and len(item) <= 64:
            return [clone(child, depth + 1) for child in item]
        if type(item) is dict and len(item) <= 64:
            if any(type(key) is not str or len(key) > 2048 for key in item):
                raise ValueError("exact bounded work packet keys required")
            return {key: clone(child, depth + 1) for key, child in item.items()}
        raise ValueError("reactive work packet requires bounded exact JSON scalars")

    result = clone(value, 0)
    if len(json.dumps(result, ensure_ascii=True, allow_nan=False).encode()) > 64 * 1024:
        raise ValueError("reactive work packet exceeds encoded bound")
    return result


def scalar_work_binding(value):
    if type(value) is not ReactiveWorkBindingV1 or value.batch_fingerprint is not None:
        raise TypeError("scalar process work requires a typed single-request binding")
    return value


def process_work_packet(binding, capture, *, session_id, generation, request_id):
    scalar_work_binding(binding)
    return dict(schema=SCHEMA, session_id=session_id, generation=generation, request_id=request_id,
                worker_pid=os.getpid(), binding=binding.to_payload(), capture=capture)


def validate_process_work(value, binding, *, session_id, generation, request_id, worker_pid):
    """Validate transport lineage before returning fresh detached JSON containers."""
    scalar_work_binding(binding)
    if type(value) is not dict or set(value) != _FIELDS or value["schema"] != SCHEMA:
        raise ValueError("exact reactive process work envelope required")
    for name, expected in (("session_id", session_id), ("generation", generation),
                           ("request_id", request_id), ("worker_pid", worker_pid)):
        actual = value[name]
        if type(actual) is not type(expected) or actual != expected:
            raise ValueError("stale/foreign reactive process work " + name)
        if name == "session_id":
            if type(actual) is not str or not actual:
                raise ValueError("nonempty runtime session ID required")
        elif type(actual) is not int or actual < 1:
            raise ValueError("exact positive process identity required")
    if ReactiveWorkBindingV1.from_payload(value["binding"]) != binding:
        raise ValueError("reactive process request binding mismatch")
    capture = value["capture"]
    if capture is not None:
        if (type(capture) is not dict or set(capture) != _CAPTURE_FIELDS
                or capture["schema"] != "quantbt.reactive.python_work_capture.v1"
                or ReactiveWorkBindingV1.from_payload(capture["binding"]) != binding
                or type(capture["producer_pid"]) is not int or capture["producer_pid"] != worker_pid
                or capture["caller_lineage_qualified"] is not False or capture["six_counter_complete"] is not False):
            raise ValueError("invalid detached child capture identity/schema")
        crossings, outcome = capture["execution_crossings"], capture["execution_outcome"]
        if (type(crossings) is not int or crossings not in (0, 1)
                or outcome not in {"NOT_DISPATCHED", "PARTIAL", "COMPLETE", "FAILED", "CANCELLED"}
                or (crossings == 0) != (outcome == "NOT_DISPATCHED")):
            raise ValueError("invalid child execution crossing/outcome")
        for name in ("execution_exception_type", "capture_error_type", "post_execution_exception_type"):
            item = capture[name]
            if item is not None and (type(item) is not str or not 0 < len(item) <= 1024):
                raise ValueError("bounded nullable exception type required")
        if (capture["execution_exception_type"] is not None) != (outcome in {"FAILED", "CANCELLED"}):
            raise ValueError("child failure is missing original exception identity")
        native = capture["native_work"]
        if crossings and native is None and capture["capture_error_type"] is None:
            raise ValueError("missing native work requires an explicit capture failure")
        if native is not None:
            ReactiveWorkSnapshotV1.parse(native, binding)
            if crossings != 1 or native["status"] == "ACTIVE":
                raise ValueError("child terminal work requires a terminated execution crossing")
            if outcome == "COMPLETE" and native["status"] != "COMPLETE":
                raise ValueError("child output/native status mismatch")
    return json.loads(json.dumps(value, sort_keys=True, allow_nan=False))


__all__ = []
