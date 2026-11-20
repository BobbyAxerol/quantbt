"""Source-only metric sidecar custody on the existing process channel."""
from __future__ import annotations

from dataclasses import dataclass
import json
import os

from .reactive_process_scoring import ScoringHarvest
from .reactive_process_work import scalar_work_binding

SCHEMA = "quantbt.reactive.process_metric_work.v1"
REQUEST_SCHEMA = "quantbt.metric_work.request.v1"
_CAPTURE_SCHEMA = "quantbt.metric_work.capture.v1"
_FIELDS = {"schema", "session_id", "generation", "request_id", "worker_pid",
           "binding", "settings", "capture", "capture_error_type"}
_SETTINGS = {"schema", "producer_revision", "maximum_records"}


def detach_metric_payload(value):
    """Clone bounded exact JSON primitives without invoking owner protocols."""
    remaining = 65536

    def clone(item, depth):
        nonlocal remaining
        remaining -= 1
        if remaining < 0 or depth > 16:
            raise ValueError("metric payload node/depth bound exceeded")
        if item is None or type(item) is bool:
            return item
        if type(item) is int and -(1 << 63) <= item <= (1 << 64) - 1:
            return item
        if type(item) is str and len(item) <= 2048:
            return item
        if type(item) is list and len(item) <= 256:
            return [clone(child, depth + 1) for child in item]
        if type(item) is dict and len(item) <= 64:
            if any(type(key) is not str or len(key) > 2048 for key in item):
                raise ValueError("exact bounded metric payload keys required")
            return {key: clone(child, depth + 1) for key, child in item.items()}
        raise ValueError("metric payload requires bounded exact JSON primitives")

    result = clone(value, 0)
    if len(json.dumps(result, ensure_ascii=True, allow_nan=False).encode()) > 2 * 1024 * 1024:
        raise ValueError("metric payload exceeds encoded bound")
    return result


def _keys(value, fields):
    if (type(value) is not dict or any(type(key) is not str for key in value)
            or set(value) != fields):
        raise ValueError("exact metric object fields required")


def validate_metric_request(settings, binding, executor=None):
    if settings is None:
        return None
    _keys(settings, _SETTINGS)
    revision, maximum = settings["producer_revision"], settings["maximum_records"]
    if (type(settings["schema"]) is not str or settings["schema"] != REQUEST_SCHEMA
            or type(revision) is not str or len(revision) != 64
            or any(char not in "0123456789abcdef" for char in revision)
            or type(maximum) is not int or not 1 <= maximum <= 256):
        raise ValueError("exact metric schema, lowercase SHA256 and record bound required")
    scalar_work_binding(binding)
    if executor is not None:
        marker = getattr(executor, "metric_work_schema", None)
        if type(marker) is not str or marker != _CAPTURE_SCHEMA:
            raise TypeError("metric work is not supported by this metric executor")
    return detach_metric_payload(settings)


def _binding(value, binding):
    _keys(value, {"request_fingerprints", "batch_fingerprint"})
    if (type(value["request_fingerprints"]) is not list
            or len(value["request_fingerprints"]) != 1
            or type(value["request_fingerprints"][0]) is not str
            or value["batch_fingerprint"] is not None or value != binding.to_payload()):
        raise ValueError("metric process binding mismatch")


def _identity(value, expected):
    for name, wanted in expected.items():
        actual = value.get(name)
        valid = (type(actual) is str and 0 < len(actual) <= 2048) if name == "session_id" else (
            type(actual) is int and 1 <= actual <= (1 << 64) - 1)
        if not valid or type(actual) is not type(wanted) or actual != wanted:
            raise ValueError("stale/foreign metric process " + name)


def _run_id(session_id, generation, request_id):
    return f"{session_id}/{generation}/{request_id}/metric"


@dataclass(slots=True)
class _WorkerMetricState:
    cm: object
    cap: object
    settings: dict
    finalized: dict | None = None


def begin_worker_metric_work(request, session_id, generation):
    if request.get("metric_work") is None:
        return None
    from ..optimization.reactive_native_work import ReactiveWorkBindingV1
    from ..metrics.work_capture import capture_metric_work

    payload = request.get("physical_work")
    binding = scalar_work_binding(ReactiveWorkBindingV1.from_payload(payload))
    _binding(payload, binding)
    settings = validate_metric_request(request["metric_work"], binding)
    _identity(dict(session_id=session_id, generation=generation, request_id=request["request_id"]),
              dict(session_id=session_id, generation=generation, request_id=request["request_id"]))
    cm = capture_metric_work(run_id=_run_id(session_id, generation, request["request_id"]),
        producer_revision=settings["producer_revision"], binding=binding.request_fingerprints[0],
        maximum_records=settings["maximum_records"], allow_nested=True)
    return _WorkerMetricState(cm, cm.__enter__(), settings)


def _error_name(error):
    return (type(error).__module__ + "." + type(error).__qualname__)[:1024]


def _note(original, name):
    if original is not None:
        try:
            BaseException.add_note(original, "metric-work telemetry finalize failed: " + name)
        except BaseException:
            pass


def finish_worker_metric_work(state, request, session_id, generation, *, original=None):
    if state is None and request.get("metric_work") is None:
        return {}
    if state is not None and state.finalized is not None:
        return state.finalized
    envelope = dict(schema=SCHEMA, session_id=session_id, generation=generation,
        request_id=request.get("request_id"), worker_pid=os.getpid(), binding=None,
        settings=None, capture=None, capture_error_type=None)
    sidecar = {"metric_work": envelope}
    for name, value in (("binding", request.get("physical_work")),
                        ("settings", request.get("metric_work") if state is None else state.settings)):
        try:
            envelope[name] = detach_metric_payload(value)
        except Exception as error:
            if envelope["capture_error_type"] is None:
                envelope["capture_error_type"] = _error_name(error)
            _note(original, _error_name(error))
    if state is None:
        if envelope["capture_error_type"] is None:
            envelope["capture_error_type"] = "builtins.RuntimeError" if original is None else _error_name(original)
        return sidecar
    # Memoize before finalization, including control-flow failures, to close only once.
    state.finalized = sidecar
    control = None
    try:
        try:
            state.cm.__exit__(None if original is None else type(original), original,
                              None if original is None else original.__traceback__)
        except BaseException as error:
            if envelope["capture_error_type"] is None:
                envelope["capture_error_type"] = _error_name(error)
            _note(original, _error_name(error))
            if original is None and not isinstance(error, Exception):
                control = error
        try:
            envelope["capture"] = state.cap.snapshot().metadata()
            if envelope["capture"].get("capture_closed") is not True:
                raise RuntimeError("metric capture did not close")
        except BaseException as error:
            if envelope["capture_error_type"] is None:
                envelope["capture_error_type"] = _error_name(error)
            _note(original, _error_name(error))
            if original is None and control is None and not isinstance(error, Exception):
                control = error
    finally:
        state.cm = state.cap = None
    if control is not None:
        raise control
    return sidecar


def validate_process_metric_work(envelope, binding, settings, *, session_id, generation,
                                 request_id, worker_pid, physical_capture):
    scalar_work_binding(binding)
    declared = validate_metric_request(settings, binding)
    if declared is None:
        raise ValueError("enabled metric settings required")
    _keys(envelope, _FIELDS)
    if type(envelope["schema"]) is not str or envelope["schema"] != SCHEMA:
        raise ValueError("exact metric process schema required")
    _identity(envelope, dict(session_id=session_id, generation=generation,
                            request_id=request_id, worker_pid=worker_pid))
    _binding(envelope["binding"], binding)
    if validate_metric_request(envelope["settings"], binding) != declared:
        raise ValueError("metric process settings mismatch")
    if type(physical_capture) is not dict:
        raise ValueError("validated physical capture required for metric join")
    _binding(physical_capture.get("binding"), binding)
    pid = physical_capture.get("producer_pid")
    if type(pid) is not int or pid != worker_pid:
        raise ValueError("metric/physical producer PID mismatch")
    error = envelope["capture_error_type"]
    if error is not None and (type(error) is not str or not 0 < len(error) <= 1024
            or "." not in error or any(not (part.isidentifier() or part == "<locals>")
                                       for part in error.split("."))):
        raise ValueError("bounded qualified metric capture error type required")
    capture = envelope["capture"]
    if capture is None:
        if error is None:
            raise ValueError("missing metric capture requires explicit capture error")
        return detach_metric_payload(envelope)
    if type(capture) is not dict:
        raise ValueError("exact metric capture required")
    for name, expected in (("run_id", _run_id(session_id, generation, request_id)),
            ("producer_revision", declared["producer_revision"]),
            ("binding", binding.request_fingerprints[0]), ("producer_pid", worker_pid),
            ("maximum_records", declared["maximum_records"]), ("capture_closed", True)):
        actual = capture.get(name)
        if type(actual) is not type(expected) or actual != expected:
            raise ValueError("metric capture identity/lifecycle mismatch: " + name)
    records = capture.get("records")
    if type(records) is not list or len(records) > declared["maximum_records"]:
        raise ValueError("bounded exact metric records required")
    for record in records:
        if (type(record) is not dict or type(record.get("binding")) is not str
                or record["binding"] != binding.request_fingerprints[0]):
            raise ValueError("metric record/request binding mismatch")
    # No core parser is reached until all process, physical and metric IDs agree.
    from ..metrics.work_capture import MetricWorkSnapshotV1

    detached = detach_metric_payload(envelope)
    snapshot = MetricWorkSnapshotV1.from_payload(detached["capture"])
    detached["capture"] = snapshot.metadata()
    return detach_metric_payload(detached)


def harvest_metric_response(response, binding, settings, *, session_id, generation,
                            request_id, worker_pid, physical_capture):
    raw = response.get("metric_work")
    transport = dict(response=dict(request_id=request_id, generation=generation,
        kind="error" if response.get("kind") == "error" else "score", metric_work=None),
        validation_error_type=None)
    snapshot, error = None, None
    try:
        detached = detach_metric_payload(raw)
        transport["response"]["metric_work"] = detached
        producer = detached.get("capture_error_type") if type(detached) is dict else None
        if type(producer) is str and 0 < len(producer) <= 1024:
            transport["producer_capture_error_type"] = producer
        kind = response.get("kind")
        if type(kind) is not str or kind not in {"score", "error"}:
            raise ValueError("exact metric response kind required")
        validated = validate_process_metric_work(detached, binding, settings, session_id=session_id,
            generation=generation, request_id=request_id, worker_pid=worker_pid,
            physical_capture=physical_capture)
        if kind == "score":
            capture = validated["capture"]
            if (validated["capture_error_type"] is not None or capture is None
                    or capture["capture_error_type"] is not None
                    or any(record["outcome"] != "COMPLETE" for record in capture["records"])):
                raise ValueError("returned score carries incomplete metric work")
        snapshot = validated
    except Exception as caught:
        error = caught
        transport["validation_error_type"] = _error_name(caught)
    return ScoringHarvest(snapshot, transport, raw, error)


def reject_metric_response(response):
    """Preserve bounded out-of-order custody without accepting a foreign owner."""
    raw = response.get("metric_work")
    fields = dict(request_id=None, generation=None, kind=None, metric_work=None)
    for name in fields:
        try:
            fields[name] = detach_metric_payload(response.get(name))
        except Exception:
            pass
    transport = dict(response=fields, validation_error_type="builtins.ValueError")
    detached = fields["metric_work"]
    producer = detached.get("capture_error_type") if type(detached) is dict else None
    if type(producer) is str and 0 < len(producer) <= 1024:
        transport["producer_capture_error_type"] = producer
    return ScoringHarvest(None, transport, raw, ValueError("out-of-order/stale metric response"))


__all__ = ["SCHEMA", "REQUEST_SCHEMA", "detach_metric_payload", "validate_metric_request",
           "begin_worker_metric_work", "finish_worker_metric_work", "validate_process_metric_work",
           "harvest_metric_response", "reject_metric_response"]
