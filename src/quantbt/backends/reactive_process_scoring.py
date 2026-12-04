"""Versioned reducer-work custody beside unchanged physical process packets."""
from __future__ import annotations

from dataclasses import dataclass
import os

from .reactive_process_work import detach_process_work_candidate, scalar_work_binding

SCHEMA = "quantbt.reactive.process_reducer_work.v1"
_FIELDS = {"schema", "session_id", "generation", "request_id", "worker_pid", "binding", "capture"}


def check_scoring_request(scoring_work, physical_work, executor=None):
    if type(scoring_work) is not bool:
        raise TypeError("scoring_work requires an exact boolean")
    if not scoring_work:
        return
    scalar_work_binding(physical_work)
    if executor is not None:
        from ..optimization.reactive_reducer_work import SCHEMA as native_schema

        if getattr(executor, "scoring_work_schema", None) != native_schema:
            raise TypeError("reducer work is not supported by this metric executor")


def worker_scoring_sidecar(request, owner, session_id, generation, *, original=None):
    if request.get("scoring_work") is not True:
        return {}
    capture, error_type = None, None
    try:
        capture = owner.scoring_work_snapshot()
    except BaseException as error:
        if original is None and not isinstance(error, Exception):
            raise
        error_type = type(error).__module__ + "." + type(error).__qualname__
    return {"scoring_work": dict(schema=SCHEMA, session_id=session_id, generation=generation,
        request_id=request["request_id"], worker_pid=os.getpid(), binding=request.get("physical_work"),
        capture=capture), **({} if error_type is None else {"scoring_work_error_type": error_type})}


def validate_process_scoring_work(value, binding, *, session_id, generation, request_id,
                                  worker_pid, physical_capture):
    from ..optimization.reactive_native_work import ReactiveWorkBindingV1
    from ..optimization.reactive_reducer_work import validate_scoring_capture, validate_reducer_physical_join

    scalar_work_binding(binding)
    if type(value) is not dict or set(value) != _FIELDS or value["schema"] != SCHEMA:
        raise ValueError("exact reducer process envelope required")
    for name, expected in (("session_id", session_id), ("generation", generation),
                           ("request_id", request_id), ("worker_pid", worker_pid)):
        actual = value[name]
        if type(actual) is not type(expected) or actual != expected:
            raise ValueError("stale/foreign reducer process " + name)
        if name == "session_id":
            if type(actual) is not str or not actual:
                raise ValueError("nonempty reducer process session required")
        elif type(actual) is not int or actual < 1:
            raise ValueError("positive exact reducer process identity required")
    if ReactiveWorkBindingV1.from_payload(value["binding"]) != binding:
        raise ValueError("reducer process binding mismatch")
    if type(physical_capture) is not dict:
        raise ValueError("validated physical capture required for reducer join")
    if (physical_capture.get("binding") != binding.to_payload()
            or physical_capture.get("producer_pid") != worker_pid):
        raise ValueError("reducer/physical capture identity mismatch")
    capture = validate_scoring_capture(value["capture"], binding, producer_pid=worker_pid)
    native = capture["native_work"]
    crossed = physical_capture["execution_crossings"]
    if native is not None:
        if crossed != 1 or native["status"] == "ACTIVE":
            raise ValueError("reducer receipt requires a terminated execution")
        physical = physical_capture["native_work"]
        if physical is None or native["status"] != physical["status"]:
            raise ValueError("reducer/physical execution statuses disagree")
        validate_reducer_physical_join(native, physical,
            returned=physical_capture["execution_outcome"] == "COMPLETE")
    if physical_capture["execution_outcome"] == "COMPLETE":
        if capture["capture_error_type"] is not None or native is None or native["status"] != "COMPLETE":
            raise ValueError("completed score lacks required reducer capture")
    elif crossed and native is None and capture["capture_error_type"] is None:
        raise ValueError("missing reducer prefix requires explicit capture error")
    return detach_process_work_candidate({**value, "capture": capture})


@dataclass(frozen=True, slots=True)
class ScoringHarvest:
    snapshot: dict | None
    transport: dict
    raw_owner: object
    error: Exception | None


def harvest_scoring_response(response, binding, *, session_id, generation, request_id,
                              worker_pid, physical_capture):
    raw = response.get("scoring_work")
    transport = dict(response=dict(request_id=request_id, generation=generation,
        kind="error" if response.get("kind") == "error" else "score", scoring_work=None),
        validation_error_type=None)
    snapshot, error = None, None
    try:
        producer_error = response.get("scoring_work_error_type")
        if producer_error is not None:
            if type(producer_error) is not str or not 0 < len(producer_error) <= 1024:
                raise ValueError("bounded reducer producer error identity required")
            transport["producer_capture_error_type"] = producer_error
        detached = detach_process_work_candidate(raw)
        transport["response"]["scoring_work"] = detached
        snapshot = validate_process_scoring_work(detached, binding, session_id=session_id,
            generation=generation, request_id=request_id, worker_pid=worker_pid,
            physical_capture=physical_capture)
        if response.get("kind") == "score" and producer_error is not None:
            raise ValueError("returned score carries reducer capture failure")
    except Exception as caught:
        error = caught
        transport["validation_error_type"] = type(caught).__module__ + "." + type(caught).__qualname__
    return ScoringHarvest(snapshot, transport, raw, error)
