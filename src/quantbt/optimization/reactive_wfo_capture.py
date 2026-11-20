"""Opt-in custody of original reactive work, not an executor or work ledger."""
from __future__ import annotations

from dataclasses import dataclass, fields, replace
import json
import math
import weakref

from .reactive_native_work import ReactiveWorkBindingV1, ReactiveWorkSnapshotV1
from .work_capture import (CaptureCapacityError, _exception_type, _finalize, _labels,
                           _limit, _sha, _text)

SCHEMA = "quantbt.actual_work.reactive.v1"
_PYTHON_SCHEMA = "quantbt.reactive.python_work_capture.v1"
_PROCESS_SCHEMA = "quantbt.reactive.process_work.v1"
_ROUTES = frozenset({"scalar", "process", "metric", "metric_process", "batch", "cold_oos"})
_PROCESS_ROUTES = frozenset({"process", "metric_process"})
_OUTCOMES = frozenset({"NOT_DISPATCHED", "PARTIAL", "COMPLETE", "FAILED", "CANCELLED"})
_CAPTURE_FIELDS = {"schema", "binding", "producer_pid", "execution_crossings", "execution_outcome",
                   "execution_exception_type", "capture_error_type", "post_execution_exception_type",
                   "native_work", "caller_lineage_qualified", "six_counter_complete"}


def _need(condition, reason):
    if not condition:
        raise ValueError("reactive source capture: " + reason)


def _error_name(value):
    _need(value is None or type(value) is str and 0 < len(value) <= 1024,
          "bounded nullable exception identity required")


def _detach(value):
    """Exact primitives only: no copy, iteration or serialization protocols."""
    remaining = 16384

    def clone(item, depth):
        nonlocal remaining
        remaining -= 1
        _need(remaining >= 0 and depth <= 12, "JSON node/depth bound exceeded")
        if item is None or type(item) is bool:
            return item
        if type(item) is int and -(1 << 63) <= item < 1 << 64:
            return item
        if type(item) is float and math.isfinite(item):
            return item
        if type(item) is str and len(item) <= 2048:
            return item
        if type(item) is list and len(item) <= 64:
            return [clone(child, depth + 1) for child in item]
        if type(item) is dict and len(item) <= 64:
            _need(all(type(key) is str and len(key) <= 2048 for key in item), "bounded exact JSON keys")
            return {key: clone(child, depth + 1) for key, child in item.items()}
        raise ValueError("reactive source capture requires bounded exact JSON primitives")

    result = clone(value, 0)
    canonical = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)
    _need(len(canonical) <= 2 * 1024 * 1024, "encoded JSON bound exceeded")
    return result, canonical


@dataclass(frozen=True, slots=True)
class ReactiveRecord:
    invocation: int
    task_ids: tuple[int, ...]
    source_span_id: int | None
    binding: ReactiveWorkBindingV1
    route: str
    labels: tuple
    producer_pid: int
    dispatches: int = 0
    outcome: str = "NOT_DISPATCHED"
    exception_type: str | None = None
    preparation_exception_type: str | None = None
    execution_crossings: int | None = None
    execution_outcome: str | None = None
    execution_exception_type: str | None = None
    adapter_exception_type: str | None = None
    post_execution_exception_type: str | None = None
    native_capture_error_type: str | None = None
    capture_status: str = "NOT_OBSERVED"
    capture_error_type: str | None = None
    capture_errors: tuple[tuple[str, str], ...] = ()
    native_work: ReactiveWorkSnapshotV1 | None = None
    raw_capture_json: str | None = None
    raw_transport_json: str | None = None
    session_id: str | None = None
    generation: int | None = None
    request_id: int | None = None
    worker_pid: int | None = None
    closed: bool = False

    def __post_init__(self):
        _need(type(self.binding) is ReactiveWorkBindingV1, "exact reactive binding required")
        ReactiveWorkBindingV1(self.binding.request_fingerprints, self.binding.batch_fingerprint)
        size = 1 if self.binding.batch_fingerprint is None else len(self.binding.request_fingerprints)
        _need(type(self.task_ids) is tuple and len(self.task_ids) in (0, size)
              and all(type(i) is int and i > 0 for i in self.task_ids)
              and len(set(self.task_ids)) == len(self.task_ids), "unambiguous original task roster required")
        for value in (self.invocation, self.producer_pid):
            _need(type(value) is int and value > 0, "positive invocation/producer identity required")
        for value in (self.source_span_id, self.generation, self.request_id, self.worker_pid):
            _need(value is None or type(value) is int and value > 0, "nullable positive source/transport ID")
        _need(type(self.route) is str and self.route in _ROUTES, "unknown route")
        _need((self.route == "batch") == (self.binding.batch_fingerprint is not None),
              "route and scalar/batch binding disagree")
        _labels(self.labels)
        _need(type(self.dispatches) is int and self.dispatches in (0, 1)
              and type(self.outcome) is str and self.outcome in _OUTCOMES
              and (self.dispatches == 0) == (self.outcome == "NOT_DISPATCHED"), "once-only dispatch/outcome")
        _need((self.exception_type is not None) == (self.outcome in {"FAILED", "CANCELLED"}),
              "original exception disposition required")
        _need(self.execution_crossings is None or type(self.execution_crossings) is int
              and self.execution_crossings in (0, 1), "nullable exact execution crossing required")
        _need(self.execution_outcome is None or type(self.execution_outcome) is str
              and self.execution_outcome in _OUTCOMES, "unknown execution outcome")
        _need(type(self.closed) is bool and (not self.closed or self.outcome != "PARTIAL"), "explicit closure")
        _need(self.native_work is None or type(self.native_work) is ReactiveWorkSnapshotV1
              and self.native_work.binding == self.binding, "detached bound native work required")
        _need(type(self.capture_status) is str and self.capture_status in
              {"NOT_OBSERVED", "CAPTURED", "MISSING", "ERROR"}, "explicit capture status")
        _need(type(self.capture_errors) is tuple and all(type(pair) is tuple and len(pair) == 2
              and type(pair[0]) is str and type(pair[1]) is str for pair in self.capture_errors),
              "immutable capture error identities required")
        for field in fields(self):
            if field.name.endswith("exception_type") or field.name.endswith("error_type"):
                _error_name(getattr(self, field.name))
        for value in (self.raw_capture_json, self.raw_transport_json):
            _need(value is None or type(value) is str and len(value) <= 2 * 1024 * 1024,
                  "bounded immutable raw JSON custody required")

    def metadata(self):
        result = {field.name: getattr(self, field.name) for field in fields(self)}
        result.update(binding=self.binding.to_payload(), task_ids=list(self.task_ids),
            labels=[list(pair) for pair in self.labels], capture_errors=[list(pair) for pair in self.capture_errors],
            native_work=None if self.native_work is None else self.native_work.as_dict(),
            six_counter_complete=False, whole_study_qualified=False, scored_bars=None,
            scoring_status="UNAVAILABLE_EXTERNAL_REDUCER_NOT_OBSERVED")
        for name in ("capture", "transport"):
            raw = result.pop("raw_" + name + "_json")
            result["raw_" + name] = None if raw is None else json.loads(raw)
        return result

    @property
    def six_counter_complete(self):
        return False

    @property
    def whole_study_qualified(self):
        return False


@dataclass(frozen=True, slots=True)
class ReactiveCaptureSnapshot:
    run_id: str
    producer_revision: str
    records: tuple[ReactiveRecord, ...]
    capture_closed: bool
    maximum_records: int
    schema: str = SCHEMA

    def __post_init__(self):
        _text(self.run_id, "run_id")
        _sha(self.producer_revision, "producer_revision")
        _limit(self.maximum_records)
        _need(type(self.schema) is str and self.schema == SCHEMA and type(self.capture_closed) is bool,
              "exact snapshot schema/closure required")
        _need(type(self.records) is tuple and len(self.records) <= self.maximum_records
              and all(type(row) is ReactiveRecord and row.invocation == index
                      for index, row in enumerate(self.records, 1)), "bounded contiguous immutable rows required")

    @property
    def six_counter_complete(self):
        return False

    @property
    def whole_study_qualified(self):
        return False

    def metadata(self):
        return dict(schema=self.schema, run_id=self.run_id, producer_revision=self.producer_revision,
            maximum_records=self.maximum_records, capture_closed=self.capture_closed,
            records=[row.metadata() for row in self.records], six_counter_complete=False,
            whole_study_qualified=False, scored_bars=None,
            scoring_status="UNAVAILABLE_EXTERNAL_REDUCER_NOT_OBSERVED",
            scope="ORIGINAL_REACTIVE_SOURCE_CUSTODY_NOT_WORK_LEDGER")


class ReactiveCollector:
    def __init__(self, capture):
        capture._check()
        if capture._lineage is None:
            raise TypeError("reactive source capture requires enabled lineage")
        self._capture = weakref.ref(capture)
        self.records, self._handles, self._open = [], {}, True
        self.scoring_records = [] if getattr(capture, "_reactive_scoring", False) else None
        self.calendar_records = [] if getattr(capture, "_reactive_calendar", False) else None
        self.metric_records = [] if getattr(capture, "_metrics_enabled", False) else None
        self._epochs = {}

    def check(self, *, live=True):
        from .work_capture import current_capture
        capture = self._capture()
        if capture is None:
            raise RuntimeError("reactive source owner has been released")
        capture._check()
        if live and (not self._open or not capture._open or current_capture() is not capture
                     or capture._reactive_work is not self):
            raise RuntimeError("closed or foreign reactive source owner")
        return capture

    def begin(self, binding: ReactiveWorkBindingV1, *, route: str, labels: tuple = ()):
        from .work_capture import _PARENT
        from .work_lineage import active_task_ids
        capture = self.check()
        if any(handle._running for handle in self._handles.values()):
            raise RuntimeError("cannot reserve another invocation during a live reactive delegate/harvest")
        if type(binding) is not ReactiveWorkBindingV1:
            raise TypeError("exact ReactiveWorkBindingV1 required")
        binding = ReactiveWorkBindingV1(binding.request_fingerprints, binding.batch_fingerprint)
        if len(self.records) >= capture._maximum_records:
            raise CaptureCapacityError("reactive invocation capacity exhausted before original delegation")
        _labels(labels)
        _detach([list(pair) for pair in labels])
        parent = _PARENT.get()
        if parent is not None and (type(parent) is not int or not 1 <= parent <= len(capture._records)):
            raise ValueError("existing original source span required")
        row = ReactiveRecord(len(self.records) + 1, active_task_ids(), parent,
                             binding, route, labels, capture._pid)
        self.records.append(row)
        if self.scoring_records is not None:
            from .reactive_scoring_capture import new_record

            self.scoring_records.append(new_record(row))
        if self.calendar_records is not None:
            from .reactive_calendar_source import new_record

            self.calendar_records.append(new_record(row))
        if self.metric_records is not None:
            from .reactive_metric_source import new_record

            self.metric_records.append(new_record(row))
        handle = ReactiveHandle(self, row.invocation - 1)
        self._handles[row.invocation] = handle
        return handle

    def snapshot(self):
        capture = self.check(live=False)
        if any(handle._running for handle in self._handles.values()):
            raise RuntimeError("live reactive delegate observations are not exposed")
        return ReactiveCaptureSnapshot(capture._run_id, capture._revision, tuple(self.records),
                                       not self._open, capture._maximum_records)

    def close(self):
        self.check(live=False)
        if any(handle._running for handle in self._handles.values()):
            raise RuntimeError("cannot close a live reactive delegate")
        self.records[:] = [replace(row, closed=True) for row in self.records]
        if self.scoring_records is not None:
            self.scoring_records[:] = [replace(row, closed=True) for row in self.scoring_records]
        if self.calendar_records is not None:
            self.calendar_records[:] = [replace(row, closed=True) for row in self.calendar_records]
        if self.metric_records is not None:
            self.metric_records[:] = [replace(row, closed=True) for row in self.metric_records]
        self._open = False
        self._handles.clear()
        self._epochs.clear()

    def scoring_snapshot(self):
        capture = self.check(live=False)
        if self.scoring_records is None:
            return None
        if any(handle._running for handle in self._handles.values()):
            raise RuntimeError("live reducer source observations are not exposed")
        from .reactive_scoring_capture import ReducerSourceSnapshot

        return ReducerSourceSnapshot(capture._run_id, capture._revision,
                                     tuple(self.scoring_records), not self._open)

    def _claim_process(self, value):
        session, generation = value["session_id"], value["generation"]
        previous = self._epochs.get(session)
        if previous is not None:
            old_generation, old_request, pid = previous
            _need(generation >= old_generation, "stale worker epoch")
            if generation == old_generation:
                _need(value["worker_pid"] == pid and value["request_id"] > old_request,
                      "duplicate/stale/foreign worker request")
        self._epochs[session] = (generation, value["request_id"], value["worker_pid"])

    def calendar_snapshot(self):
        capture = self.check(live=False)
        if self.calendar_records is None:
            return None
        if any(handle._running for handle in self._handles.values()):
            raise RuntimeError("live scoring calendar source observations are not exposed")
        from .reactive_calendar_source import CalendarSourceSnapshot

        return CalendarSourceSnapshot(capture._run_id, capture._revision,
                                      tuple(self.calendar_records), not self._open)

    def metric_snapshot(self):
        capture = self.check(live=False)
        if self.metric_records is None:
            return None
        if any(handle._running for handle in self._handles.values()):
            raise RuntimeError("live metric source observations are not exposed")
        from .reactive_metric_source import MetricSourceSnapshot

        return MetricSourceSnapshot(capture._run_id, capture._revision,
                                    tuple(self.metric_records), not self._open)


class ReactiveHandle:
    def __init__(self, collector, index):
        self.collector, self.index = collector, index
        self._used, self._running = False, False

    def _row(self):
        from .work_capture import _PARENT
        from .work_lineage import active_task_ids
        self.collector.check()
        row = self.collector.records[self.index]
        if self._used or row.closed:
            raise RuntimeError("reactive invocation requires a fresh once-only handle")
        if active_task_ids() != row.task_ids or _PARENT.get() != row.source_span_id:
            raise RuntimeError("reactive original task/source context changed")
        if any(handle._running for handle in self.collector._handles.values()):
            raise RuntimeError("another reactive delegate/harvest is live")
        return row

    def run(self, delegate_zero_arg, *, snapshot, transport=None,
            scoring_snapshot=None, scoring_transport=None, calendar_snapshot=None, calendar_transport=None,
            metric_snapshot=None, metric_transport=None):
        row = self._row()
        if not callable(delegate_zero_arg) or not callable(snapshot) or transport is not None and not callable(transport):
            raise TypeError("original zero-argument delegate and snapshot/transport callables required")
        if self.collector.scoring_records is not None and (not callable(scoring_snapshot)
                or scoring_transport is not None and not callable(scoring_transport)):
            raise TypeError("requested reducer source requires its getter before delegation")
        if self.collector.calendar_records is not None and (not callable(calendar_snapshot)
                or calendar_transport is not None and not callable(calendar_transport)):
            raise TypeError("requested calendar source requires its getter before delegation")
        if self.collector.metric_records is not None:
            if row.route in _PROCESS_ROUTES and (not callable(metric_snapshot) or not callable(metric_transport)):
                raise TypeError("requested worker metric work requires both getters before delegation")
            self._metric_getter, self._metric_transport = metric_snapshot, metric_transport
        self._used, self._running = True, True
        self.collector.records[self.index] = replace(row, dispatches=1, outcome="PARTIAL")
        original = None
        try:
            if self.collector.metric_records is not None:
                from .metric_work_source import invocation_metric_scope

                with invocation_metric_scope(self):
                    return delegate_zero_arg()
            return delegate_zero_arg()
        except BaseException as error:
            original = error
            raise
        finally:
            try:
                previous = None
                try:
                    _finalize(lambda: self._harvest(snapshot, transport, original,
                        scoring_snapshot, scoring_transport, calendar_snapshot, calendar_transport), original)
                except BaseException as error:
                    previous = error
                    raise
                finally:
                    if self.collector.metric_records is not None:
                        from .reactive_metric_source import harvest

                        _finalize(lambda: harvest(self, original), original if original is not None else previous)
            finally:
                self._metric_getter = self._metric_transport = None
                self._running = False
                self.collector._handles.pop(row.invocation, None)

    def _harvest(self, snapshot, transport, original, scoring_snapshot, scoring_transport,
                 calendar_snapshot, calendar_transport):
        failure = None
        try:
            self._harvest_physical(snapshot, transport, original)
        except BaseException as error:
            failure = error
            raise
        finally:
            prior = original if original is not None else failure
            try:
                if self.collector.scoring_records is not None:
                    from .reactive_scoring_capture import harvest

                    _finalize(lambda: harvest(self, scoring_snapshot, scoring_transport, original), prior)
            except BaseException as error:
                prior = prior if prior is not None else error
                raise
            finally:
                if self.collector.calendar_records is not None:
                    from .reactive_calendar_source import harvest

                    _finalize(lambda: harvest(self, calendar_snapshot, calendar_transport, original), prior)

    def _harvest_physical(self, snapshot, transport, original):
        row = self.collector.records[self.index]
        changes = dict(outcome="COMPLETE" if original is None else
                       "FAILED" if isinstance(original, Exception) else "CANCELLED",
                       exception_type=None if original is None else _exception_type(original), closed=True)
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

        # Both getters run even when either one fails. No getter survives this call.
        for name, getter in (("capture", snapshot), ("transport", transport)):
            if getter is None:
                continue
            raw = attempt(name + "_getter", getter)
            detached = attempt(name + "_detach", lambda: _detach(raw))
            if detached is not None:
                values[name], changes["raw_" + name + "_json"] = detached
        value, custody = values.get("capture"), values.get("transport")
        if value is None:
            changes["capture_status"] = "MISSING"
            attempt("missing_capture", lambda: _need(False, "original capture is explicitly missing"))
        else:
            attempt("capture_validation", lambda: self._observe(row, value, changes, original))
        if custody is not None and row.route in _PROCESS_ROUTES:
            attempt("transport_validation", lambda: self._transport(custody, value))
        if errors:
            changes.update(capture_error_type=errors[0][1], capture_errors=tuple(errors))
            if changes.get("capture_status") != "MISSING":
                changes["capture_status"] = "ERROR"
        self.collector.records[self.index] = replace(row, **changes)
        if first_error is not None:
            raise first_error

    def _observe(self, row, value, changes, original):
        capture = value
        if row.route in _PROCESS_ROUTES:
            from ..backends.reactive_process_work import validate_process_work
            _need(type(value) is dict and value.get("schema") == _PROCESS_SCHEMA, "process envelope required")
            # The caller supplies its already-validated envelope, not a runtime owner.
            validated = validate_process_work(value, row.binding, session_id=value.get("session_id"),
                generation=value.get("generation"), request_id=value.get("request_id"),
                worker_pid=value.get("worker_pid"))
            self.collector._claim_process(validated)
            changes.update({name: validated[name] for name in ("session_id", "generation", "request_id", "worker_pid")})
            capture = validated["capture"]
            if capture is None:
                changes["capture_status"] = "MISSING"
            _need(capture is not None, "process capture is explicitly missing")
        _need(type(capture) is dict and set(capture) == _CAPTURE_FIELDS
              and capture["schema"] == _PYTHON_SCHEMA, "exact Python work capture envelope required")
        _need(ReactiveWorkBindingV1.from_payload(capture["binding"]) == row.binding, "capture binding mismatch")
        pid = changes.get("worker_pid", row.producer_pid)
        _need(type(capture["producer_pid"]) is int and capture["producer_pid"] == pid, "capture producer mismatch")
        _need(capture["caller_lineage_qualified"] is False and capture["six_counter_complete"] is False,
              "source custody cannot certify caller lineage or six counters")
        count, outcome = capture["execution_crossings"], capture["execution_outcome"]
        _need(type(count) is int and count in (0, 1) and type(outcome) is str and outcome in _OUTCOMES
              and (count == 0) == (outcome == "NOT_DISPATCHED"), "exact execution crossing/outcome required")
        for name in ("execution_exception_type", "capture_error_type", "post_execution_exception_type"):
            _error_name(capture[name])
        _need((capture["execution_exception_type"] is not None) == (outcome in {"FAILED", "CANCELLED"}),
              "native failure requires original exception identity")
        changes.update(execution_crossings=count, execution_outcome=outcome,
            execution_exception_type=capture["execution_exception_type"],
            native_capture_error_type=capture["capture_error_type"],
            post_execution_exception_type=capture["post_execution_exception_type"],
            adapter_exception_type=capture["post_execution_exception_type"])
        if original is not None:
            identity = _exception_type(original)
            if count == 0:
                changes["preparation_exception_type"] = identity
            elif outcome == "COMPLETE" and identity != capture["capture_error_type"]:
                changes["adapter_exception_type"] = identity
        native = capture["native_work"]
        if native is not None:
            changes["native_work"] = ReactiveWorkSnapshotV1.parse(native, row.binding)
            _need(count == 1 and native["status"] != "ACTIVE", "terminal original execution work required")
            _need(outcome != "COMPLETE" or native["status"] == "COMPLETE", "execution/native status mismatch")
        _need(count == 0 or native is not None, "native work is explicitly missing")
        _need(original is not None or outcome == "COMPLETE", "returned delegate lacks complete execution")
        _need(original is not None or capture["post_execution_exception_type"] is None,
              "returned delegate carries an adapter failure")
        _need(capture["capture_error_type"] is None, "native producer reported a capture error")
        changes["capture_status"] = "CAPTURED"

    @staticmethod
    def _transport(custody, value, *, key="physical_work"):
        _need(type(custody) is dict and {"response", "validation_error_type"} <= set(custody)
              <= {"response", "validation_error_type", "producer_capture_error_type"}, "exact transport custody required")
        _error_name(custody["validation_error_type"])
        _error_name(custody.get("producer_capture_error_type"))
        response = custody["response"]
        _need(type(response) is dict and set(response) == {"request_id", "generation", "kind", key},
              "exact detached transport response required")
        _need(type(response["kind"]) is str and response["kind"] in {"score", "error"}, "transport response kind")
        for name in ("request_id", "generation"):
            _need(type(response[name]) is int and response[name] > 0, "positive transport identity required")
        if value is not None:
            _need(response[key] == value, "snapshot/raw transport disagreement")
            _need(type(value) is dict and all(response[name] == value.get(name)
                  for name in ("request_id", "generation")), "snapshot/transport epoch disagreement")
        _need(custody["validation_error_type"] is None and custody.get("producer_capture_error_type") is None,
              "transport reported validation/producer failure")


__all__ = ["ReactiveCollector", "ReactiveRecord", "ReactiveCaptureSnapshot"]
