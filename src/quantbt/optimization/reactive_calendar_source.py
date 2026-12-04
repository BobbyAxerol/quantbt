"""Immutable calendar custody beside original physical and reducer invocations."""
from __future__ import annotations

from dataclasses import dataclass, replace
import json

from .reactive_native_work import ReactiveWorkBindingV1
from .reactive_scoring_calendar import (
    ReactiveScoringCalendarSnapshotV1,
    validate_calendar_capture,
    validate_calendar_physical_join,
    validate_calendar_reducer_join,
)
from .work_capture import _exception_type, _sha, _text

SCHEMA = "quantbt.actual_work.reactive_calendar.v1"
_MAX_RECORDS = 100_000
_MAX_RAW_BYTES = 2 * 1024 * 1024
_UINT64_MAX = (1 << 64) - 1
_ROUTES = frozenset({"scalar", "process", "metric", "metric_process", "batch", "cold_oos"})
_PROCESS_ROUTES = frozenset({"process", "metric_process"})
_OUTCOMES = frozenset({"NOT_DISPATCHED", "PARTIAL", "COMPLETE", "FAILED", "CANCELLED"})
_CAPTURE_STATUSES = frozenset({"NOT_OBSERVED", "CAPTURED", "MISSING", "ERROR"})


def _require(value, reason):
    if not value:
        raise ValueError("calendar source capture: " + reason)


def _raw_json(value):
    if value is None:
        return
    from .reactive_wfo_capture import _detach

    _require(type(value) is str and len(value) <= _MAX_RAW_BYTES,
             "bounded immutable raw calendar custody required")
    try:
        _, canonical = _detach(json.loads(value))
    except (ValueError, RecursionError) as error:
        raise ValueError("calendar source capture: bounded exact JSON custody required") from error
    _require(value == canonical, "canonical lossless raw calendar custody required")


@dataclass(frozen=True, slots=True)
class CalendarSourceRecord:
    invocation: int
    task_ids: tuple[int, ...]
    binding: ReactiveWorkBindingV1
    route: str
    producer_pid: int
    outcome: str = "NOT_DISPATCHED"
    closed: bool = False
    capture_status: str = "NOT_OBSERVED"
    native_work: ReactiveScoringCalendarSnapshotV1 | None = None
    raw_capture_json: str | None = None
    raw_transport_json: str | None = None
    errors: tuple[tuple[str, str], ...] = ()

    def __post_init__(self):
        _require(type(self.invocation) is int and 1 <= self.invocation <= _MAX_RECORDS
                 and type(self.producer_pid) is int and 1 <= self.producer_pid <= _UINT64_MAX,
                 "exact bounded calendar source invocation/producer identity required")
        _require(type(self.binding) is ReactiveWorkBindingV1, "exact calendar source binding required")
        ReactiveWorkBindingV1(self.binding.request_fingerprints, self.binding.batch_fingerprint)
        size = 1 if self.binding.batch_fingerprint is None else len(self.binding.request_fingerprints)
        _require(type(self.task_ids) is tuple and len(self.task_ids) in (0, size)
                 and all(type(i) is int and 1 <= i <= _UINT64_MAX for i in self.task_ids)
                 and len(set(self.task_ids)) == len(self.task_ids),
                 "immutable unambiguous original calendar source task IDs required")
        _require(type(self.route) is str and self.route in _ROUTES, "unknown calendar source route")
        _require((self.route == "batch") == (self.binding.batch_fingerprint is not None),
                 "calendar source route and scalar/batch binding disagree")
        _require(type(self.outcome) is str and self.outcome in _OUTCOMES
                 and type(self.closed) is bool and (not self.closed or self.outcome != "PARTIAL")
                 and type(self.capture_status) is str and self.capture_status in _CAPTURE_STATUSES,
                 "explicit calendar source status/closure required")
        _require(self.native_work is None or (type(self.native_work) is ReactiveScoringCalendarSnapshotV1
                 and self.native_work.binding == self.binding), "bound typed calendar source snapshot required")
        for raw in (self.raw_capture_json, self.raw_transport_json):
            _raw_json(raw)
        _require(type(self.errors) is tuple and len(self.errors) <= 16
                 and all(type(pair) is tuple and len(pair) == 2
                 and all(type(s) is str and 0 < len(s) <= 1024 for s in pair) for pair in self.errors),
                 "bounded immutable calendar source error identities required")

    @property
    def six_counter_complete(self):
        return False

    @property
    def whole_study_qualified(self):
        return False

    def metadata(self):
        return dict(invocation=self.invocation, physical_invocation=self.invocation,
            task_ids=list(self.task_ids), binding=self.binding.to_payload(), route=self.route,
            producer_pid=self.producer_pid, outcome=self.outcome, closed=self.closed,
            capture_status=self.capture_status,
            native_work=None if self.native_work is None else self.native_work.as_dict(),
            raw_capture=None if self.raw_capture_json is None else json.loads(self.raw_capture_json),
            raw_transport=None if self.raw_transport_json is None else json.loads(self.raw_transport_json),
            errors=[list(pair) for pair in self.errors], scored_bars=None,
            six_counter_complete=False, whole_study_qualified=False)


@dataclass(frozen=True, slots=True)
class CalendarSourceSnapshot:
    run_id: str
    producer_revision: str
    records: tuple[CalendarSourceRecord, ...]
    capture_closed: bool

    def __post_init__(self):
        _text(self.run_id, "run_id")
        _sha(self.producer_revision, "producer_revision")
        _require(type(self.capture_closed) is bool and type(self.records) is tuple
                 and len(self.records) <= _MAX_RECORDS
                 and all(type(row) is CalendarSourceRecord and row.invocation == index
                         for index, row in enumerate(self.records, 1)),
                 "bounded contiguous immutable calendar source roster required")
        _require(not self.capture_closed or all(row.closed for row in self.records),
                 "closed calendar source roster requires closed records")

    @property
    def six_counter_complete(self):
        return False

    @property
    def whole_study_qualified(self):
        return False

    def metadata(self):
        return dict(schema=SCHEMA, run_id=self.run_id, producer_revision=self.producer_revision,
            capture_closed=self.capture_closed, records=[row.metadata() for row in self.records],
            scored_bars=None, six_counter_complete=False, whole_study_qualified=False,
            scope="NATIVE_CALENDAR_CUSTODY_NOT_EXTERNAL_METRIC_WORK_OR_COMPLETE_LEDGER")


def new_record(physical):
    return CalendarSourceRecord(physical.invocation, physical.task_ids, physical.binding,
                                physical.route, physical.producer_pid)


def harvest(handle, calendar_snapshot, calendar_transport, original):
    from .reactive_wfo_capture import _detach

    collector = handle.collector
    physical = collector.records[handle.index]
    reducer = collector.scoring_records[handle.index]
    current = collector.calendar_records[handle.index]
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

    # Getter failures are independent; custody is detached before validation.
    for name, getter in (("capture", calendar_snapshot), ("transport", calendar_transport)):
        if getter is None:
            continue
        raw = attempt(name + "_getter", getter)
        detached = attempt(name + "_detach", lambda: _detach(raw))
        if detached is not None:
            values[name], changes["raw_" + name + "_json"] = detached
    value = values.get("capture")

    def observe():
        _source_join(current, physical, reducer, handle.index)
        _observe(physical, reducer, value, changes, original)

    if value is None:
        changes["capture_status"] = "MISSING"
        attempt("missing_capture", lambda: _require(False, "required calendar source capture missing"))
    else:
        attempt("capture_validation", observe)
    custody = values.get("transport")
    if custody is not None and physical.route in _PROCESS_ROUTES:
        attempt("transport_validation", lambda: handle._transport(custody, value, key="calendar_work"))
    if errors:
        changes.update(errors=tuple(errors), capture_status="ERROR")
    collector.calendar_records[handle.index] = replace(current, **changes)
    if first_error is not None:
        raise first_error


def _source_join(current, physical, reducer, index):
    from .reactive_scoring_capture import ReducerSourceRecord
    from .reactive_wfo_capture import ReactiveRecord

    _require(type(current) is CalendarSourceRecord and type(physical) is ReactiveRecord
             and type(reducer) is ReducerSourceRecord, "exact original source records required")
    _require(current.invocation == physical.invocation == reducer.invocation == index + 1,
             "calendar/physical/reducer invocation mismatch")
    for name in ("task_ids", "binding", "route", "producer_pid"):
        expected = getattr(current, name)
        _require(getattr(physical, name) == expected and getattr(reducer, name) == expected,
                 "calendar/physical/reducer original identity mismatch: " + name)
    _require(physical.closed and reducer.closed, "terminal physical/reducer source custody required")


def _observe(physical, reducer, value, changes, original):
    capture = value
    if physical.route in _PROCESS_ROUTES:
        from ..backends.reactive_process_calendar import validate_process_calendar_work

        parent = None if physical.raw_capture_json is None else json.loads(physical.raw_capture_json)
        scoring = None if reducer.raw_capture_json is None else json.loads(reducer.raw_capture_json)
        validated = validate_process_calendar_work(value, physical.binding,
            session_id=physical.session_id, generation=physical.generation,
            request_id=physical.request_id, worker_pid=physical.worker_pid,
            physical_capture=None if parent is None else parent["capture"],
            scoring_capture=None if scoring is None else scoring["capture"])
        capture = validated["capture"]
    else:
        capture = validate_calendar_capture(value, physical.binding, producer_pid=physical.producer_pid)
    native = capture["native_work"]
    if native is not None:
        changes["native_work"] = ReactiveScoringCalendarSnapshotV1.parse(native, physical.binding)
        _require(physical.execution_crossings == 1 and native["status"] != "ACTIVE",
                 "terminal original calendar execution required")
        _require(physical.native_work is not None and reducer.native_work is not None,
                 "original physical and reducer snapshots required for calendar join")
        returned = physical.execution_outcome == "COMPLETE"
        validate_calendar_physical_join(native, physical.native_work.as_dict(), returned=returned)
        validate_calendar_reducer_join(native, reducer.native_work.as_dict(), returned=returned)
    _require(native is not None or physical.execution_crossings == 0,
             "executed calendar capture missing")
    _require(original is not None or physical.execution_outcome == "COMPLETE",
             "returned delegate is not complete")
    _require(capture["capture_error_type"] is None, "producer reported calendar capture failure")
    _require(physical.capture_status == "CAPTURED" and reducer.capture_status == "CAPTURED",
             "original physical/reducer harvest failed")
    changes["capture_status"] = "CAPTURED"


__all__ = ["SCHEMA", "CalendarSourceRecord", "CalendarSourceSnapshot", "new_record", "harvest"]
