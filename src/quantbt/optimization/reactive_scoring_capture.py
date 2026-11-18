"""Separate reducer custody joined to original physical source invocations."""
from __future__ import annotations

from dataclasses import dataclass, replace
import json

from .reactive_native_work import ReactiveWorkBindingV1
from .reactive_reducer_work import (
    ReactiveReducerWorkSnapshotV1, validate_scoring_capture, validate_reducer_physical_join,
)
from .work_capture import _exception_type, _finalize, _sha, _text

SCHEMA = "quantbt.actual_work.reactive_reducer.v1"


@dataclass(frozen=True, slots=True)
class ReducerSourceRecord:
    invocation: int
    task_ids: tuple[int, ...]
    binding: ReactiveWorkBindingV1
    route: str
    producer_pid: int
    outcome: str = "NOT_DISPATCHED"
    closed: bool = False
    capture_status: str = "NOT_OBSERVED"
    native_work: ReactiveReducerWorkSnapshotV1 | None = None
    raw_capture_json: str | None = None
    raw_transport_json: str | None = None
    errors: tuple[tuple[str, str], ...] = ()

    def __post_init__(self):
        if (type(self.invocation) is not int or self.invocation < 1
                or type(self.producer_pid) is not int or self.producer_pid < 1
                or type(self.binding) is not ReactiveWorkBindingV1):
            raise ValueError("exact reducer source invocation identity required")
        if (type(self.task_ids) is not tuple or any(type(i) is not int or i < 1 for i in self.task_ids)
                or len(set(self.task_ids)) != len(self.task_ids)):
            raise ValueError("immutable original reducer source task IDs required")
        if self.route not in {"scalar", "process", "metric", "metric_process", "batch", "cold_oos"}:
            raise ValueError("unknown reducer source route")
        if (self.outcome not in {"NOT_DISPATCHED", "PARTIAL", "COMPLETE", "FAILED", "CANCELLED"}
                or type(self.closed) is not bool or self.capture_status not in
                {"NOT_OBSERVED", "CAPTURED", "MISSING", "ERROR"}):
            raise ValueError("explicit reducer source status required")
        if (self.native_work is not None and (type(self.native_work) is not ReactiveReducerWorkSnapshotV1
                or self.native_work.binding != self.binding)):
            raise ValueError("bound typed reducer source snapshot required")
        for raw in (self.raw_capture_json, self.raw_transport_json):
            if raw is not None and (type(raw) is not str or len(raw) > 2 * 1024 * 1024):
                raise ValueError("bounded immutable raw reducer custody required")
        if (type(self.errors) is not tuple or any(type(p) is not tuple or len(p) != 2
                or any(type(s) is not str or not 0 < len(s) <= 1024 for s in p) for p in self.errors)):
            raise ValueError("immutable reducer source error identities required")

    def metadata(self):
        return dict(invocation=self.invocation, physical_invocation=self.invocation,
            task_ids=list(self.task_ids), binding=self.binding.to_payload(), route=self.route,
            producer_pid=self.producer_pid, outcome=self.outcome, closed=self.closed,
            capture_status=self.capture_status, native_work=None if self.native_work is None else self.native_work.as_dict(),
            raw_capture=None if self.raw_capture_json is None else json.loads(self.raw_capture_json),
            raw_transport=None if self.raw_transport_json is None else json.loads(self.raw_transport_json),
            errors=[list(pair) for pair in self.errors], scored_bars=None,
            six_counter_complete=False, whole_study_qualified=False)


@dataclass(frozen=True, slots=True)
class ReducerSourceSnapshot:
    run_id: str
    producer_revision: str
    records: tuple[ReducerSourceRecord, ...]
    capture_closed: bool

    def __post_init__(self):
        _text(self.run_id, "run_id")
        _sha(self.producer_revision, "producer_revision")
        if (type(self.capture_closed) is not bool or type(self.records) is not tuple
                or any(type(r) is not ReducerSourceRecord or r.invocation != i
                       for i, r in enumerate(self.records, 1))):
            raise ValueError("contiguous immutable reducer source roster required")

    def metadata(self):
        return dict(schema=SCHEMA, run_id=self.run_id, producer_revision=self.producer_revision,
            capture_closed=self.capture_closed, records=[r.metadata() for r in self.records],
            scored_bars=None, six_counter_complete=False, whole_study_qualified=False,
            scope="NATIVE_REDUCER_CUSTODY_NOT_EXTERNAL_METRIC_WORK_OR_COMPLETE_LEDGER")


def new_record(physical):
    return ReducerSourceRecord(physical.invocation, physical.task_ids, physical.binding,
                              physical.route, physical.producer_pid)


def harvest(handle, scoring_snapshot, scoring_transport, original):
    from .reactive_wfo_capture import _detach

    collector = handle.collector
    physical = collector.records[handle.index]
    current = collector.scoring_records[handle.index]
    changes = dict(outcome=physical.outcome, closed=True)
    errors, first_error, values = [], None, {}

    def attempt(stage, action):
        nonlocal first_error
        try:
            return action()
        except BaseException as error:
            errors.append((stage, _exception_type(error)))
            if first_error is None:
                first_error = error
            return None

    for name, getter in (("capture", scoring_snapshot), ("transport", scoring_transport)):
        if getter is None:
            continue
        raw = attempt(name + "_getter", getter)
        detached = attempt(name + "_detach", lambda: _detach(raw))
        if detached is not None:
            values[name], changes["raw_" + name + "_json"] = detached
    value = values.get("capture")
    if value is None:
        changes["capture_status"] = "MISSING"
        attempt("missing_capture", lambda: _require(False, "required reducer source capture missing"))
    else:
        attempt("capture_validation", lambda: _observe(physical, value, changes, original))
    custody = values.get("transport")
    if custody is not None and physical.route in {"process", "metric_process"}:
        attempt("transport_validation", lambda: handle._transport(custody, value, key="scoring_work"))
    if errors:
        changes.update(errors=tuple(errors), capture_status="ERROR")
    collector.scoring_records[handle.index] = replace(current, **changes)
    if first_error is not None:
        raise first_error


def _require(value, reason):
    if not value:
        raise ValueError("reducer source capture: " + reason)


def _observe(physical, value, changes, original):
    capture = value
    if physical.route in {"process", "metric_process"}:
        from ..backends.reactive_process_scoring import validate_process_scoring_work

        parent = None if physical.raw_capture_json is None else json.loads(physical.raw_capture_json)
        validated = validate_process_scoring_work(value, physical.binding,
            session_id=physical.session_id, generation=physical.generation,
            request_id=physical.request_id, worker_pid=physical.worker_pid,
            physical_capture=None if parent is None else parent["capture"])
        capture = validated["capture"]
    else:
        capture = validate_scoring_capture(value, physical.binding, producer_pid=physical.producer_pid)
    native = capture["native_work"]
    if native is not None:
        changes["native_work"] = ReactiveReducerWorkSnapshotV1.parse(native, physical.binding)
        _require(physical.execution_crossings == 1 and native["status"] != "ACTIVE", "terminal original execution required")
        _require(physical.native_work is not None and native["status"] == physical.native_work.as_dict()["status"],
                 "physical/reducer execution mismatch")
        validate_reducer_physical_join(native, physical.native_work.as_dict(),
                                      returned=physical.execution_outcome == "COMPLETE")
    _require(physical.execution_crossings == 0 or native is not None, "executed reducer capture missing")
    _require(original is not None or physical.execution_outcome == "COMPLETE", "returned delegate is not complete")
    _require(capture["capture_error_type"] is None, "producer reported reducer capture failure")
    changes["capture_status"] = "CAPTURED"
