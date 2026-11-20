"""Capture-local weak provenance for reports on original cold-OOS results."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import weakref

_REPORT = ContextVar("reactive_original_result_report", default=None)


@dataclass(frozen=True, slots=True)
class _Origin:
    result: weakref.ReferenceType
    invocation: int
    task_ids: tuple[int, ...]
    source_span_id: int
    request: str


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
    key = id(result)
    previous = capture._metric_results.get(key)
    if previous is not None and previous.result() is result:
        raise RuntimeError("original result already belongs to another report invocation")
    if len(capture._metric_results) >= capture._maximum_records:
        raise RuntimeError("original result report provenance capacity exceeded")
    owner = weakref.ref(capture)

    def released(reference):
        current = owner()
        if current is not None:
            origin = current._metric_results.get(key)
            if origin is not None and origin.result is reference:
                del current._metric_results[key]

    reference = weakref.ref(result, released)
    capture._metric_results[key] = _Origin(reference, row.invocation, tasks,
        row.source_span_id, binding.request_fingerprints[0])


def _validate(capture, origin):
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
def original_result_report_scope(result):
    """Restore metric context only; never reactivate a source task or account."""
    capture = _capture()
    origin = None if capture is None else capture._metric_results.get(id(result))
    if origin is None or origin.result() is not result:
        yield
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
    _validate(capture, origin)
    return (("source_span_id", origin.source_span_id), ("task_ids", origin.task_ids))
