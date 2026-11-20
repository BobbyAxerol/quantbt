"""Opt-in Python metric dispatch evidence, not primitive or scored-bar work.

Only explicitly instrumented boundaries and canonical return-sample counts are
observed. Closed prefixes may retain PARTIAL records after telemetry failures;
neither a producer identity nor whole-study completeness is attested here.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from functools import wraps
import os
import threading
import weakref

SCHEMA = "quantbt.metric_work.capture.v1"
_MAX_UINT64 = (1 << 64) - 1
OPERATIONS = frozenset({"report_request", "report_read", "report_contract",
                        "observation", "return_sample_support"})
Label = tuple[str, str | int | bool | None | tuple[int, ...]]
_ACTIVE: ContextVar[_Capture | None] = ContextVar("metric_work_capture", default=None)
_PARENT: ContextVar[int | None] = ContextVar("metric_work_parent", default=None)
_RECORD_FIELDS = ("id", "parent_id", "source", "operation", "binding", "context",
                  "outcome", "exception_type", "sample_count", "sample_unit")
_SNAPSHOT_FIELDS = ("run_id", "producer_revision", "binding", "producer_pid",
                    "maximum_records", "records", "capture_closed", "schema",
                    "capture_error_type",
                    "scored_bars", "six_counter_complete", "whole_study_qualified")


class CaptureCapacityError(RuntimeError):
    """Capacity was exhausted before dispatch; the observed prefix is retained."""


def _text(value, name, *, empty=False):
    if (type(value) is not str or len(value) > 256 or (not empty and not value)
            or value != value.strip() or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError(f"{name}: canonical text of at most 256 characters required")


def _integer(value, name, minimum=0, maximum=_MAX_UINT64):
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f"{name}: exact integer in the declared bounds required")


def _sha(value, name):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError(f"{name}: exact lowercase SHA256 required")


def _labels(value):
    if type(value) is not tuple or len(value) > 256:
        raise ValueError("context: canonical tuple of at most 256 labels required")
    previous = None
    for pair in value:
        if type(pair) is not tuple or len(pair) != 2:
            raise ValueError("context: exact immutable key/value pairs required")
        key, item = pair
        _text(key, "context key")
        if previous is not None and key <= previous:
            raise ValueError("context: unique sorted keys required")
        if type(item) is str:
            _text(item, "context value", empty=True)
        elif type(item) is tuple:
            if len(item) > 256:
                raise ValueError("context: at most 256 task IDs required")
            for task_id in item:
                _integer(task_id, "task ID", 1)
        elif item is not None and type(item) not in (int, bool):
            raise ValueError("context: immutable JSON scalars or task ID tuples required")
        elif type(item) is int and not -(1 << 63) <= item <= _MAX_UINT64:
            raise ValueError("context: integer outside portable metric-work bounds")
        previous = key


def _keys(payload, fields):
    if (type(payload) is not dict or any(type(key) is not str for key in payload)
            or set(payload) != set(fields)):
        raise ValueError("payload: exact JSON object fields required")


def _task():
    # Import and task discovery occur only on enabled capture paths.
    import asyncio

    try:
        return asyncio.current_task()
    except RuntimeError:
        return None


def _exception_name(error):
    cls = type(error)
    return f"{cls.__module__}.{cls.__qualname__}"


def _finalize(actions, original):
    failure = original
    for action in actions:
        try:
            action()
        except BaseException as error:
            if failure is None:
                failure = error
            else:
                try:
                    BaseException.add_note(failure,
                        f"metric-work telemetry finalize failed: {_exception_name(error)}")
                except BaseException:
                    pass
    if original is None and failure is not None:
        raise failure


@dataclass(frozen=True, slots=True)
class MetricWorkRecordV1:
    id: int
    parent_id: int | None
    source: str
    operation: str
    binding: str | None = None
    context: tuple[Label, ...] = ()
    outcome: str = "PARTIAL"
    exception_type: str | None = None
    sample_count: int | None = None
    sample_unit: str | None = None

    def __post_init__(self):
        _integer(self.id, "id", 1)
        if self.parent_id is not None:
            _integer(self.parent_id, "parent_id", 1, self.id - 1)
        _text(self.source, "source")
        if type(self.operation) is not str or self.operation not in OPERATIONS:
            raise ValueError("unknown metric-work operation")
        if self.binding is not None:
            _sha(self.binding, "binding")
        _labels(self.context)
        if type(self.outcome) is not str or self.outcome not in {
                "PARTIAL", "COMPLETE", "FAILED", "CANCELLED"}:
            raise ValueError("unknown metric-work outcome")
        if self.outcome in {"FAILED", "CANCELLED"}:
            _text(self.exception_type, "exception_type")
            if "." not in self.exception_type or any(
                    not (part.isidentifier() or part == "<locals>")
                    for part in self.exception_type.split(".")):
                raise ValueError("exception_type: qualified type name required")
        elif self.exception_type is not None:
            raise ValueError("PARTIAL/COMPLETE cannot carry exception_type")
        if self.sample_count is None:
            if self.sample_unit is not None:
                raise ValueError("sample_unit requires an observed sample_count")
        else:
            _integer(self.sample_count, "sample_count")
            if (self.operation != "return_sample_support" or type(self.sample_unit) is not str
                    or self.sample_unit != "canonical_returns_v1"):
                raise ValueError("sample_count requires canonical return_sample_support")


@dataclass(frozen=True, slots=True)
class MetricWorkSnapshotV1:
    run_id: str
    producer_revision: str
    binding: str | None
    producer_pid: int
    maximum_records: int
    records: tuple[MetricWorkRecordV1, ...]
    capture_closed: bool
    schema: str = SCHEMA
    capture_error_type: str | None = None

    def __post_init__(self):
        _text(self.run_id, "run_id")
        _sha(self.producer_revision, "producer_revision")
        if self.binding is not None:
            _sha(self.binding, "binding")
        _integer(self.producer_pid, "producer_pid", 1)
        _integer(self.maximum_records, "maximum_records", 1, 100_000)
        if type(self.capture_closed) is not bool:
            raise ValueError("capture_closed: exact bool required")
        if type(self.schema) is not str or self.schema != SCHEMA:
            raise ValueError("unknown metric-work capture schema")
        if self.capture_error_type is not None:
            _text(self.capture_error_type, "capture_error_type")
            if "." not in self.capture_error_type or any(
                    not (part.isidentifier() or part == "<locals>")
                    for part in self.capture_error_type.split(".")):
                raise ValueError("capture_error_type: qualified type name required")
        if (type(self.records) is not tuple or len(self.records) > self.maximum_records
                or any(type(record) is not MetricWorkRecordV1 or record.id != index
                       for index, record in enumerate(self.records, 1))):
            raise ValueError("records: bounded exact record tuple with contiguous IDs required")

    def metadata(self) -> dict:
        """Return detached strict JSON; dispatches never imply scored bars."""
        records = []
        for record in self.records:
            item = {key: getattr(record, key) for key in _RECORD_FIELDS}
            item["context"] = [[key, list(value) if type(value) is tuple else value]
                               for key, value in record.context]
            records.append(item)
        return dict(run_id=self.run_id, producer_revision=self.producer_revision,
                    binding=self.binding, producer_pid=self.producer_pid,
                    maximum_records=self.maximum_records, records=records,
                    capture_closed=self.capture_closed, schema=self.schema,
                    capture_error_type=self.capture_error_type,
                    scored_bars=None, six_counter_complete=False, whole_study_qualified=False)

    @classmethod
    def from_payload(cls, payload: dict) -> MetricWorkSnapshotV1:
        """Validate without coercion and take ownership of JSON container values."""
        _keys(payload, _SNAPSHOT_FIELDS)
        if (payload["scored_bars"] is not None or payload["six_counter_complete"] is not False
                or payload["whole_study_qualified"] is not False):
            raise ValueError("metric-work payload cannot qualify scored bars or whole-study work")
        _integer(payload["maximum_records"], "maximum_records", 1, 100_000)
        rows = payload["records"]
        if type(rows) is not list or len(rows) > payload["maximum_records"]:
            raise ValueError("records: bounded plain JSON list required")
        records = []
        for row in rows:
            _keys(row, _RECORD_FIELDS)
            labels = row["context"]
            if type(labels) is not list or len(labels) > 256:
                raise ValueError("context: bounded plain JSON list required")
            context = []
            for pair in labels:
                if type(pair) is not list or len(pair) != 2:
                    raise ValueError("context: plain JSON key/value lists required")
                key, value = pair
                if value is not None and type(value) not in (str, int, bool, list):
                    raise ValueError("context: plain JSON scalar or task ID list required")
                context.append((key, tuple(value) if type(value) is list else value))
            values = dict(row)
            values["context"] = tuple(context)
            records.append(MetricWorkRecordV1(**values))
        values = {key: payload[key] for key in _SNAPSHOT_FIELDS[:9]}
        values["records"] = tuple(records)
        return cls(**values)


class _Capture:
    def __init__(self, run_id, revision, binding, maximum_records, context_provider):
        self._run_id, self._revision, self._binding = run_id, revision, binding
        self._maximum_records, self._provider = maximum_records, context_provider
        self._pid, self._thread = os.getpid(), threading.current_thread()
        task = _task()
        self._task_ref = None if task is None else weakref.ref(task)
        self._records, self._live = [], set()
        self._closed = self._starting = False
        self._capture_error_type = None

    def _check(self):
        if os.getpid() != self._pid or threading.current_thread() is not self._thread:
            raise RuntimeError("metric capture owner PID/thread mismatch")
        task = _task()
        if ((self._task_ref is None and task is not None) or (self._task_ref is not None
                and (task is None or task is not self._task_ref()))):
            raise RuntimeError("metric capture owner asyncio task mismatch")

    def _start(self, source, operation, binding):
        self._check()
        if self._closed or _ACTIVE.get() is not self:
            raise RuntimeError("metric capture is closed or inactive")
        if self._starting:
            raise RuntimeError("metric context provider cannot reenter its capture")
        if len(self._records) >= self._maximum_records:
            error = CaptureCapacityError("metric capture maximum_records capacity exceeded")
            if self._capture_error_type is None:
                self._capture_error_type = _exception_name(error)
            raise error
        parent = _PARENT.get()
        if binding is None:
            binding = self._binding if parent is None else self._records[parent - 1].binding
        self._starting = True
        try:
            context = () if self._provider is None else self._provider()
            record = MetricWorkRecordV1(len(self._records) + 1, parent, source,
                                        operation, binding, context)
        except BaseException as error:
            if self._capture_error_type is None:
                self._capture_error_type = _exception_name(error)
            raise
        finally:
            self._starting = False
        self._records.append(record)
        self._live.add(record.id)
        return _Handle(self, record.id - 1)

    def snapshot(self) -> MetricWorkSnapshotV1:
        self._check()
        return MetricWorkSnapshotV1(self._run_id, self._revision, self._binding, self._pid,
            self._maximum_records, tuple(self._records), self._closed,
            capture_error_type=self._capture_error_type)

    def close(self):
        """Seal the prefix, rejecting live scopes; a repeated close is a no-op."""
        self._check()
        if self._closed:
            return
        if self._live or self._starting:
            raise RuntimeError("cannot close metric capture with live scopes")
        self._closed = True
        self._provider = None


class _Handle:
    def __init__(self, capture, index):
        self._capture, self._index = capture, index

    @property
    def id(self):
        self._capture._check()
        return self._index + 1

    def _record(self):
        owner = self._capture
        owner._check()
        if owner._closed or _ACTIVE.get() is not owner or self._index + 1 not in owner._live:
            raise RuntimeError("metric-work handle is closed or inactive")
        return owner._records[self._index]

    def record_sample_count(self, count, unit="canonical_returns_v1"):
        record = self._record()
        if record.operation != "return_sample_support":
            raise ValueError("sample_count requires return_sample_support")
        if record.sample_count is not None:
            raise RuntimeError("sample_count may be recorded exactly once")
        _integer(count, "sample_count")
        self._capture._records[self._index] = replace(record, sample_count=count, sample_unit=unit)

    def _finish(self, error):
        record = self._record()
        outcome = "COMPLETE" if error is None else "FAILED" if isinstance(error, Exception) else "CANCELLED"
        self._capture._records[self._index] = replace(record, outcome=outcome,
            exception_type=None if error is None else _exception_name(error))

    def _seal(self):
        self._capture._check()
        self._capture._live.discard(self._index + 1)


def current_metric_capture():
    """Return the owner-checked current capture; disabled access is one read."""
    owner = _ACTIVE.get()
    if owner is not None:
        owner._check()
    return owner


def _clear_inherited_metric_capture():
    _ACTIVE.set(None)
    _PARENT.set(None)


def _restore(variable, token, pid):
    if os.getpid() != pid:
        _clear_inherited_metric_capture()
    else:
        variable.reset(token)


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_clear_inherited_metric_capture)


@contextmanager
def capture_metric_work(*, run_id, producer_revision, binding=None, maximum_records=100_000,
                        allow_nested=False, context_provider=None):
    """Capture owner-local boundaries, explicitly suspending any allowed parent."""
    if type(allow_nested) is not bool:
        raise TypeError("allow_nested requires an exact bool")
    parent = current_metric_capture()
    if parent is not None and not allow_nested:
        raise RuntimeError("nested metric captures are forbidden")
    _text(run_id, "run_id")
    _sha(producer_revision, "producer_revision")
    if binding is not None:
        _sha(binding, "binding")
    _integer(maximum_records, "maximum_records", 1, 100_000)
    if context_provider is not None and not callable(context_provider):
        raise TypeError("context_provider must be callable or None")
    owner = _Capture(run_id, producer_revision, binding, maximum_records, context_provider)
    token = _ACTIVE.set(owner)
    parent_token = _PARENT.set(None)
    original = None
    try:
        yield owner
    except BaseException as error:
        original = error
        raise
    finally:
        _finalize((owner.close, lambda: _restore(_PARENT, parent_token, owner._pid),
                   lambda: _restore(_ACTIVE, token, owner._pid)), original)


@contextmanager
def metric_work_scope(source, operation, *, binding=None):
    """Record before delegation; disabled scopes do not validate or inspect."""
    owner = current_metric_capture()
    if owner is None:
        yield None
        return
    handle = owner._start(source, operation, binding)
    token = _PARENT.set(handle.id)
    original = None
    try:
        yield handle
    except BaseException as error:
        original = error
        raise
    finally:
        _finalize((lambda: handle._finish(original), handle._seal,
                   lambda: _restore(_PARENT, token, owner._pid)), original)


def observe_metric_call(source, operation):
    """Decorate a synchronous boundary without reading arguments or results."""
    def decorate(function):
        @wraps(function)
        def observed(*args, **kwargs):
            if _ACTIVE.get() is None:
                return function(*args, **kwargs)
            with metric_work_scope(source, operation):
                return function(*args, **kwargs)
        return observed
    return decorate
