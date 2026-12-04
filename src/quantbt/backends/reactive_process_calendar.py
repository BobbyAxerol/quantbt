"""Opt-in calendar process custody; no dispatch, account or scorer ownership."""
from __future__ import annotations

import os

from .reactive_process_scoring import ScoringHarvest
from .reactive_process_work import (
    detach_process_work_candidate, scalar_work_binding, validate_process_work,
)

SCHEMA = "quantbt.reactive.process_scoring_calendar.v1"
_FIELDS = {"schema", "session_id", "generation", "request_id", "worker_pid", "binding", "capture"}


def check_calendar_request(calendar_work, physical_work, *, scoring_work=False, executor=None):
    if type(calendar_work) is not bool:
        raise TypeError("calendar_work requires an exact boolean")
    if not calendar_work:
        return
    if scoring_work is not True:
        raise TypeError("calendar work requires explicit scoring_work=True")
    scalar_work_binding(physical_work)
    if executor is not None:
        from ..optimization.reactive_scoring_calendar import SCHEMA as native_schema

        marker = getattr(executor, "calendar_work_schema", None)
        if type(marker) is not str or marker != native_schema:
            raise TypeError("calendar work is not supported by this metric executor")


def worker_calendar_sidecar(request, owner, session_id, generation, *, original=None):
    if request.get("calendar_work") is not True:
        return {}
    capture, error_type = None, None
    try:
        capture = owner.calendar_work_snapshot()
    except BaseException as error:
        if original is None and not isinstance(error, Exception):
            raise
        error_type = type(error).__module__ + "." + type(error).__qualname__
    return {"calendar_work": dict(schema=SCHEMA, session_id=session_id, generation=generation,
        request_id=request["request_id"], worker_pid=os.getpid(), binding=request.get("physical_work"),
        capture=capture), **({} if error_type is None else {"calendar_work_error_type": error_type})}


def _binding_payload(value, binding):
    if (type(value) is not dict or len(value) != 2
            or any(type(key) is not str for key in value)
            or set(value) != {"request_fingerprints", "batch_fingerprint"}
            or type(value["request_fingerprints"]) is not list
            or len(value["request_fingerprints"]) != len(binding.request_fingerprints)
            or any(type(item) is not str for item in value["request_fingerprints"])
            or value["batch_fingerprint"] is not None or value != binding.to_payload()):
        raise ValueError("calendar process binding mismatch")


def _capture_identity(value, binding, worker_pid):
    if type(value) is not dict or any(type(key) is not str for key in value):
        raise ValueError("exact calendar triplet capture required")
    _binding_payload(value.get("binding"), binding)
    pid = value.get("producer_pid")
    if type(pid) is not int or pid != worker_pid:
        raise ValueError("calendar triplet capture producer PID mismatch")


def validate_process_calendar_work(value, binding, *, session_id, generation, request_id,
                                   worker_pid, physical_capture, scoring_capture):
    from ..optimization.reactive_reducer_work import (
        validate_scoring_capture, validate_reducer_physical_join,
    )
    from ..optimization.reactive_scoring_calendar import (
        validate_calendar_capture, validate_calendar_physical_join, validate_calendar_reducer_join,
    )

    scalar_work_binding(binding)
    if (type(value) is not dict or len(value) != len(_FIELDS)
            or any(type(key) is not str for key in value) or set(value) != _FIELDS
            or type(value["schema"]) is not str or value["schema"] != SCHEMA):
        raise ValueError("exact calendar process envelope required")
    for name, expected in (("session_id", session_id), ("generation", generation),
                           ("request_id", request_id), ("worker_pid", worker_pid)):
        actual = value[name]
        if type(actual) is not type(expected) or actual != expected:
            raise ValueError("stale/foreign calendar process " + name)
        if name == "session_id":
            if type(actual) is not str or not 0 < len(actual) <= 2048:
                raise ValueError("bounded nonempty calendar process session required")
        elif type(actual) is not int or not 1 <= actual <= (1 << 64) - 1:
            raise ValueError("positive exact calendar process identity required")
    _binding_payload(value["binding"], binding)
    # Reject every foreign identity before any native snapshot parser runs.
    for capture in (value["capture"], physical_capture, scoring_capture):
        _capture_identity(capture, binding, worker_pid)
    physical = validate_process_work(dict(schema="quantbt.reactive.process_work.v1",
        session_id=session_id, generation=generation, request_id=request_id, worker_pid=worker_pid,
        binding=binding.to_payload(), capture=detach_process_work_candidate(physical_capture)),
        binding, session_id=session_id, generation=generation, request_id=request_id,
        worker_pid=worker_pid)["capture"]
    scoring = validate_scoring_capture(scoring_capture, binding, producer_pid=worker_pid)
    capture = validate_calendar_capture(value["capture"], binding, producer_pid=worker_pid)
    crossed = physical["execution_crossings"]
    returned = physical["execution_outcome"] == "COMPLETE"
    calendar_native, reducer_native = capture["native_work"], scoring["native_work"]
    physical_native = physical["native_work"]
    for sidecar, label in ((capture, "calendar"), (scoring, "reducer")):
        native = sidecar["native_work"]
        if native is not None:
            if crossed != 1 or native["status"] == "ACTIVE":
                raise ValueError(label + " receipt requires a terminated execution")
            if physical_native is not None and native["status"] != physical_native["status"]:
                raise ValueError(label + "/physical execution statuses disagree")
        elif crossed and sidecar["capture_error_type"] is None:
            raise ValueError("missing " + label + " prefix requires explicit capture error")
    if calendar_native is not None and physical_native is not None:
        validate_calendar_physical_join(calendar_native, physical_native, returned=returned)
    if reducer_native is not None and physical_native is not None:
        validate_reducer_physical_join(reducer_native, physical_native, returned=returned)
    if calendar_native is not None and reducer_native is not None:
        validate_calendar_reducer_join(calendar_native, reducer_native, returned=returned)
    if returned:
        for sidecar, label in ((physical, "physical"), (scoring, "reducer"), (capture, "calendar")):
            native = sidecar["native_work"]
            if (sidecar["capture_error_type"] is not None or native is None
                    or native["status"] != "COMPLETE"):
                raise ValueError("completed score lacks required " + label + " capture")
        if (physical_native["invalid_reason"] is not None
                or reducer_native["scoring_status"] == "INVALID"
                or calendar_native["calendar_status"] == "INVALID"):
            raise ValueError("completed score requires a valid calendar triplet")
    return detach_process_work_candidate({**value, "capture": capture})


def harvest_calendar_response(response, binding, *, session_id, generation, request_id,
                               worker_pid, physical_capture, scoring_capture):
    raw = response.get("calendar_work")
    transport = dict(response=dict(request_id=request_id, generation=generation,
        kind="error" if response.get("kind") == "error" else "score", calendar_work=None),
        validation_error_type=None)
    producer_error = response.get("calendar_work_error_type")
    valid_producer_error = type(producer_error) is str and 0 < len(producer_error) <= 1024
    if valid_producer_error:
        transport["producer_capture_error_type"] = producer_error
    snapshot, error = None, None
    try:
        detached = detach_process_work_candidate(raw)
        transport["response"]["calendar_work"] = detached
        if producer_error is not None and not valid_producer_error:
            raise ValueError("bounded calendar producer error identity required")
        snapshot = validate_process_calendar_work(detached, binding, session_id=session_id,
            generation=generation, request_id=request_id, worker_pid=worker_pid,
            physical_capture=physical_capture, scoring_capture=scoring_capture)
        if response.get("kind") == "score" and producer_error is not None:
            snapshot = None
            raise ValueError("returned score carries calendar capture failure")
    except Exception as caught:
        error = caught
        transport["validation_error_type"] = type(caught).__module__ + "." + type(caught).__qualname__
    return ScoringHarvest(snapshot, transport, raw, error)


def reject_calendar_response(response):
    """Keep bounded rejection evidence without validating or accepting a stale owner."""
    raw = response.get("calendar_work")
    fields = dict(request_id=None, generation=None, kind=None, calendar_work=None)
    error = ValueError("out-of-order/stale calendar response")
    for name in fields:
        try:
            fields[name] = detach_process_work_candidate(response.get(name))
        except Exception:
            pass
    transport = dict(response=fields, validation_error_type="builtins.ValueError")
    producer = response.get("calendar_work_error_type")
    if type(producer) is str and 0 < len(producer) <= 1024:
        transport["producer_capture_error_type"] = producer
    return ScoringHarvest(None, transport, raw, error)


__all__ = ["SCHEMA", "check_calendar_request", "worker_calendar_sidecar",
           "validate_process_calendar_work", "harvest_calendar_response", "reject_calendar_response"]
