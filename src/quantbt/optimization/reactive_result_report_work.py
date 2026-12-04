"""Capture-local weak provenance for reports on original execution results."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import wraps
import weakref

_REPORT = ContextVar("reactive_original_result_report", default=None)


@dataclass(frozen=True, slots=True)
class _Origin:
    result: weakref.ReferenceType
    invocation: int
    task_ids: tuple[int, ...]
    source_span_id: int
    request: str


@dataclass(frozen=True, slots=True)
class _FinancialOrigin(_Origin):
    pass


def _capture():
    from .work_capture import current_capture

    capture = current_capture()
    return capture if capture is not None and capture._metrics_enabled else None


def register_original_result(result, binding):
    """Bind only while the original cold execution is returning, without getters."""
    capture = _capture()
    if capture is None:
        return
    from .work_lineage import active_task_ids

    collector = capture._reactive_work
    capture._check()
    if collector is None or not collector.records:
        raise RuntimeError("original result report requires its active reactive invocation")
    row = collector.records[-1]
    tasks = active_task_ids()
    if (row.route != "cold_oos" or row.closed or row.outcome != "PARTIAL"
            or row.binding != binding or len(tasks) != 1 or row.task_ids != tasks
            or row.source_span_id is None or len(binding.request_fingerprints) != 1):
        raise RuntimeError("original result report source/task/request does not match active cold invocation")
    _register(capture, result, _Origin, row.invocation, tasks,
              row.source_span_id, binding.request_fingerprints[0])


def _register(capture, result, origin_type, invocation, tasks, span, request, *, replacing=None):
    key = id(result)
    previous = capture._metric_results.get(key)
    if previous is not None and previous.result() is result:
        raise RuntimeError("original result already belongs to another report invocation")
    if len(capture._metric_results) - int(replacing is not None) >= capture._maximum_records:
        raise RuntimeError("original result report provenance capacity exceeded")
    owner = weakref.ref(capture)

    def released(reference):
        current = owner()
        if current is not None:
            origin = current._metric_results.get(key)
            if origin is not None and origin.result is reference:
                del current._metric_results[key]

    reference = weakref.ref(result, released)
    if replacing is not None:
        del capture._metric_results[replacing]
    capture._metric_results[key] = origin_type(reference, invocation, tasks, span, request)


def _financial_source(capture, origin, *, registering=False):
    from .work_lineage import active_task_ids

    capture._check()
    collector, lineage = capture._financial_work, capture._lineage
    if not capture._open or collector is None or lineage is None or origin.result() is None:
        raise RuntimeError("original financial report owner was closed or released")
    if not 1 <= origin.invocation <= len(collector.records):
        raise RuntimeError("original financial report invocation is missing")
    # This snapshots Python-owned scalars only; it never reads the native owner.
    row = collector.records[origin.invocation - 1].snapshot()
    if (row.invocation != origin.invocation or row.source_span_id != origin.source_span_id
            or row.request_contract != origin.request or row.outcome != "COMPLETE"
            or row.exception_type is not None or not row.capture_complete):
        raise RuntimeError("original financial report has no complete physical source custody")
    if len(origin.task_ids) != 1 or not 1 <= origin.task_ids[0] <= len(lineage._tasks):
        raise RuntimeError("original financial report task is missing")
    task = lineage._tasks[origin.task_ids[0] - 1]
    if (task.id != origin.task_ids[0] or task.disposition != "PHYSICAL"
            or task.source_task_id is not None or task.financial_span_id != origin.source_span_id
            or task.request_contract != origin.request
            or lineage._claims.get(origin.source_span_id) != task.id):
        raise RuntimeError("original financial report task/request source differs")
    source = lineage._source(origin.source_span_id, "financial_window")
    active = active_task_ids()
    expected = "PARTIAL" if registering else "COMPLETE"
    task_expected = "PARTIAL" if registering or active == origin.task_ids else "COMPLETE"
    if (task.outcome != task_expected or task.window_outcome != expected or source.outcome != expected
            or source.request_contract != origin.request or source.phase != "measurement"
            or task.exception_type is not None or task.window_exception_type is not None
            or source.exception_type is not None):
        raise RuntimeError("original financial report window/task source is not complete")
    if active and active != origin.task_ids or registering and active != origin.task_ids:
        raise RuntimeError("original financial report conflicts with another active task")


def register_financial_result(result, request_contract):
    """Register only the original result returning from its measured window."""
    capture = _capture()
    if capture is None or capture._financial_work is None or capture._lineage is None:
        return
    from .work_capture import _PARENT, _sha
    from .work_lineage import active_task_ids

    _sha(request_contract, "original financial report request")
    collector = capture._financial_work
    if not collector.records:
        raise RuntimeError("original financial report requires its native invocation")
    row = collector.records[-1].snapshot()
    origin = _FinancialOrigin(weakref.ref(result), row.invocation, active_task_ids(),
                              _PARENT.get(), request_contract)
    _financial_source(capture, origin, registering=True)
    _register(capture, result, _FinancialOrigin, origin.invocation, origin.task_ids,
              origin.source_span_id, origin.request)


def transfer_financial_result(source, replacement):
    """Allow only the runtime's metadata-only wrapper to keep original rights."""
    capture = _capture()
    origin = None if capture is None else capture._metric_results.get(id(source))
    if origin is None or origin.result() is not source:
        return
    if type(origin) is not _FinancialOrigin or type(source) is not type(replacement) or any(
            getattr(source, name) is not getattr(replacement, name)
            for name in ("native", "observation_history", "score")):
        raise RuntimeError("financial report transfer requires the same original result facts")
    _financial_source(capture, origin)
    _register(capture, replacement, _FinancialOrigin, origin.invocation, origin.task_ids,
              origin.source_span_id, origin.request, replacing=id(source))


def _validate(capture, origin):
    if type(origin) is _FinancialOrigin:
        _financial_source(capture, origin)
        return
    from .work_lineage import active_task_ids

    capture._check()
    if not capture._open or capture._reactive_work is None or origin.result() is None:
        raise RuntimeError("original result report owner was closed or released")
    rows = capture._reactive_work.records
    if not 1 <= origin.invocation <= len(rows):
        raise RuntimeError("original result report invocation is missing")
    row = rows[origin.invocation - 1]
    if (row.invocation != origin.invocation or row.task_ids != origin.task_ids
            or row.source_span_id != origin.source_span_id
            or row.binding.request_fingerprints != (origin.request,)
            or not row.closed or row.outcome != "COMPLETE" or row.capture_status != "CAPTURED"
            or row.capture_errors or row.native_work is None):
        raise RuntimeError("original result report has no complete physical source custody")
    tasks = capture._lineage._tasks
    if not 1 <= origin.task_ids[0] <= len(tasks):
        raise RuntimeError("original result report task is missing")
    task = tasks[origin.task_ids[0] - 1]
    if task.outcome != "COMPLETE" or origin.source_span_id not in task.generation_ids:
        raise RuntimeError("original result report task/generation is not complete")
    active = active_task_ids()
    if active and active != origin.task_ids:
        raise RuntimeError("original result report conflicts with another active task")


@contextmanager
def original_result_report_scope(result, *, unregistered_unattributed=False):
    """Restore metric context only; never reactivate a source task or account."""
    capture = _capture()
    origin = None if capture is None else capture._metric_results.get(id(result))
    if origin is None or origin.result() is not result:
        token = None
        if (unregistered_unattributed and capture is not None
                and capture._financial_work is not None and capture._lineage is not None):
            token = _REPORT.set((weakref.ref(capture), None))
        try:
            yield
        finally:
            if token is not None:
                _REPORT.reset(token)
        return
    _validate(capture, origin)
    token = _REPORT.set((weakref.ref(capture), origin))
    try:
        yield
    finally:
        _REPORT.reset(token)


def original_report_context(capture):
    scoped = _REPORT.get()
    if scoped is None:
        return None
    reference, origin = scoped
    if reference() is not capture:
        raise RuntimeError("original result report belongs to a different capture")
    if origin is None:
        return (("source_span_id", None), ("task_ids", ()))
    _validate(capture, origin)
    return (("source_span_id", origin.source_span_id), ("task_ids", origin.task_ids))


def observe_original_result_report(function):
    """Set provenance before the existing metric-dispatch decorator observes it."""
    @wraps(function)
    def observed(result, *args, **kwargs):
        with original_result_report_scope(result, unregistered_unattributed=True):
            return function(result, *args, **kwargs)
    return observed
