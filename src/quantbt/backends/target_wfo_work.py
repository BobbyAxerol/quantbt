"""Opt-in target-WFO capsule transport without importing or executing native code."""
from __future__ import annotations

from contextlib import contextmanager
from numbers import Integral
import sys

from ..optimization.target_wfo_work import (
    ExpectedTargetWfoWork, MAX_ROWS, TargetWfoWorkSnapshot, _uint,
)
from ..optimization.work_capture import _exception_type, _finalize

_MISSING = object()


def _integral_id(value, name, maximum=(1 << 64) - 1):
    if not isinstance(value, Integral) or isinstance(value, bool):
        raise ValueError(name + ": integer identity required, never bool or float")
    return _uint(int(value), name, maximum)


class TargetWfoWorkCapture:
    """One physical batch crossing and its detached terminal work snapshot.

    Use a fresh object for score and selected audit. Missing wheel capability
    stays unavailable; this object never enables a fallback producer or replay.
    """

    def __init__(self, *, max_rows=MAX_ROWS):
        self.max_rows = _uint(max_rows, "max_rows", MAX_ROWS, minimum=1)
        self.status = "NOT_REQUESTED"
        self.unavailable_reason = None
        self.error_type = None
        self.execution_crossings = 0
        self.execution_outcome = "NOT_DISPATCHED"
        self.execution_exception_type = None
        self.pre_execution_exception_type = None
        self.post_execution_exception_type = None
        self.native_capsule = None
        self.output_owner = None
        self._snapshot = None
        self._used = False

    def snapshot(self) -> TargetWfoWorkSnapshot | None:
        return self._snapshot

    def _prepare(self, owner, batch, retention, selected):
        if self._used:
            raise RuntimeError("target-WFO work requires a fresh capture per physical invocation")
        self._used = True
        module = sys.modules.get("_quantbt_native")
        marker = _MISSING if module is None else getattr(module, "TARGET_WFO_ACTUAL_WORK_SCHEMA_VERSION", _MISSING)
        if marker is _MISSING:
            self.status, self.unavailable_reason = "UNAVAILABLE", "NATIVE_CAPABILITY_UNAVAILABLE"
            return None
        if type(marker) is not int or marker != 1:
            raise ValueError("unsupported target-WFO actual-work capability version")
        classes = {}
        for name in ("NativeTargetWfoRuntimeV2", "NativeWfoPreparedTargetBatchV1",
                     "NativeTargetWfoWorkCaptureV1", "NativeTargetWfoWorkSnapshotV1"):
            classes[name] = getattr(module, name, None)
            if not isinstance(classes[name], type):
                raise TypeError(f"target-WFO actual-work capability missing class {name}")
        if (type(owner._core) is not classes["NativeTargetWfoRuntimeV2"]
                or type(batch._require_open()) is not classes["NativeWfoPreparedTargetBatchV1"]):
            raise TypeError("target-WFO work runtime/batch owner type mismatch")
        core_batch = batch._require_open()
        candidates = core_batch.work_candidate_ids
        if type(candidates) is not list or len(candidates) != batch.rows:
            raise ValueError("target-WFO work requires the exact native candidate roster")
        candidates = tuple(_uint(value, "candidate_id") for value in candidates)
        if len(set(candidates)) != len(candidates):
            raise ValueError("target-WFO work requires unique native candidate IDs")
        selected_ids = None if selected is None else frozenset(
            _integral_id(value, "candidate_id") for value in selected)
        roster = tuple((candidate, _integral_id(fold.fold_id, "fold_id", (1 << 32) - 1))
                       for fold in owner.folds for candidate in candidates
                       if selected_ids is None or candidate in selected_ids)
        if len(roster) > self.max_rows:
            raise ValueError("target-WFO work roster exceeds capture capacity before dispatch")
        expected = ExpectedTargetWfoWork(
            _uint(owner._core.work_runtime_id, "runtime_id", minimum=1),
            _uint(owner._core.generation, "runtime_generation", minimum=1),
            owner.plan_fingerprint, batch.intent_fingerprint, retention,
            "SHARED_PORTFOLIO_TARGET" if owner.admission_policy is not None else "DIRECT_TARGET",
            roster,
        )
        capsule = classes["NativeTargetWfoWorkCaptureV1"](max_rows=self.max_rows)
        if (type(capsule) is not classes["NativeTargetWfoWorkCaptureV1"]
                or type(capsule.max_rows) is not int or capsule.max_rows != self.max_rows
                or not callable(getattr(capsule, "snapshot", None))
                or not callable(getattr(classes["NativeTargetWfoWorkSnapshotV1"], "as_dict", None))):
            raise TypeError("target-WFO actual-work capsule contract mismatch")
        self.native_capsule = capsule
        return expected, classes["NativeTargetWfoWorkSnapshotV1"]

    def _read(self, plan, returned):
        expected, snapshot_type = plan
        native = self.native_capsule.snapshot()
        if type(native) is not snapshot_type:
            raise TypeError("target-WFO work terminal owner type mismatch")
        snapshot = TargetWfoWorkSnapshot.parse(native.as_dict(), expected)
        self._snapshot, self.status = snapshot, snapshot.capture_status
        if returned:
            if snapshot.call_status != "COMPLETE":
                raise ValueError("returned target-WFO batch has a non-complete native call capture")
            getter = getattr(self.output_owner, "actual_work_v1", None)
            if not callable(getter):
                raise TypeError("target-WFO metric matrix lacks detached work getter")
            matrix_work = getter()
            if (type(matrix_work) is not snapshot_type
                    or type(matrix_work.call_id) is not int
                    or matrix_work.call_id != snapshot.call_id):
                raise ValueError("target-WFO matrix and invocation capsule disagree")


@contextmanager
def target_wfo_work_invocation(owner, batch, *, retention, selected=None, capture=None):
    """Keep adaptation inside custody; read the probe before any matrix getters."""
    if capture is None:
        yield lambda delegate, *args: delegate(*args)
        return
    if type(capture) is not TargetWfoWorkCapture:
        raise TypeError("work_capture must be TargetWfoWorkCapture")
    if capture._used:
        raise RuntimeError("target-WFO work requires a fresh capture per physical invocation")
    original = None
    try:
        try:
            plan = capture._prepare(owner, batch, retention, selected)
        except BaseException as error:
            capture.status, capture.error_type = "ERROR", _exception_type(error)
            raise

        def invoke(delegate, *args):
            if capture.execution_crossings:
                raise RuntimeError("target-WFO work invocation cannot replay execution")
            if not callable(delegate):
                raise TypeError("callable target-WFO delegate required")
            capture.execution_crossings = 1
            capture.execution_outcome = "PARTIAL"
            failure = None
            try:
                capture.output_owner = (delegate(*args) if plan is None
                                        else delegate(*args, work_capture=capture.native_capsule))
                capture.execution_outcome = "COMPLETE"
                return capture.output_owner
            except BaseException as error:
                failure = error
                capture.execution_outcome = "FAILED" if isinstance(error, Exception) else "CANCELLED"
                capture.execution_exception_type = _exception_type(error)
                raise
            finally:
                if plan is not None:
                    def read():
                        try:
                            capture._read(plan, failure is None)
                        except BaseException as error:
                            capture.status, capture.error_type = "ERROR", _exception_type(error)
                            raise
                    _finalize(read, failure)

        yield invoke
    except BaseException as error:
        original = error
        raise
    finally:
        if original is not None:
            if capture.execution_outcome == "NOT_DISPATCHED":
                capture.pre_execution_exception_type = _exception_type(original)
            elif capture.execution_outcome == "COMPLETE":
                capture.post_execution_exception_type = _exception_type(original)
            for name, value in (("quantbt_native_output_owner", capture.output_owner),
                                ("quantbt_native_work_capture", capture.native_capsule)):
                if value is not None:
                    _finalize(lambda n=name, v=value: setattr(original, n, v), original)


__all__ = ["TargetWfoWorkCapture"]
