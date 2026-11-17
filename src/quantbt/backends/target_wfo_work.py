"""Opt-in WFO capsule transport without importing or executing native code."""
from __future__ import annotations

from collections.abc import Mapping
from contextlib import contextmanager
from numbers import Integral
import sys
from typing import ClassVar

from ..optimization.signal_wfo_work import ExpectedSignalWfoWork, SignalWfoWorkSnapshot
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

    LABEL: ClassVar[str] = "target-WFO"
    SCHEMA: ClassVar[str] = TargetWfoWorkSnapshot.SCHEMA
    MARKER: ClassVar[str] = "TARGET_WFO_ACTUAL_WORK_SCHEMA_VERSION"
    CAPABILITY: ClassVar[str | None] = None
    MISSING_CAPABILITY_UNAVAILABLE: ClassVar[bool] = True
    NATIVE_RUNTIME: ClassVar[str] = "NativeTargetWfoRuntimeV2"
    NATIVE_BATCH: ClassVar[str] = "NativeWfoPreparedTargetBatchV1"
    NATIVE_CAPTURE: ClassVar[str] = "NativeTargetWfoWorkCaptureV1"
    NATIVE_SNAPSHOT: ClassVar[str] = "NativeTargetWfoWorkSnapshotV1"
    EXPECTED_TYPE: ClassVar[type[ExpectedTargetWfoWork]] = ExpectedTargetWfoWork
    SNAPSHOT_TYPE: ClassVar[type[TargetWfoWorkSnapshot]] = TargetWfoWorkSnapshot
    MATRIX_GETTER: ClassVar[str] = "actual_work_v1"
    ROUTE: ClassVar[str | None] = None
    REQUIRE_SELECTED_ROSTER: ClassVar[bool] = False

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

    def _native_types(self):
        module = sys.modules.get("_quantbt_native")
        marker = _MISSING if module is None else getattr(module, self.MARKER, _MISSING)
        if marker is _MISSING:
            if not self.MISSING_CAPABILITY_UNAVAILABLE:
                raise ValueError(f"{self.LABEL} actual-work capability unavailable")
            self.status, self.unavailable_reason = "UNAVAILABLE", "NATIVE_CAPABILITY_UNAVAILABLE"
            return None
        if type(marker) is not int or marker != 1:
            raise ValueError(f"unsupported {self.LABEL} actual-work capability version")
        if self.CAPABILITY is not None:
            getter = getattr(module, "capabilities", None)
            capabilities = getter() if callable(getter) else None
            if not isinstance(capabilities, Mapping) or capabilities.get(self.CAPABILITY) is not True:
                raise ValueError(f"{self.LABEL} actual-work capability unavailable: {self.CAPABILITY}")
        classes = {}
        for name in (self.NATIVE_RUNTIME, self.NATIVE_BATCH, self.NATIVE_CAPTURE, self.NATIVE_SNAPSHOT):
            classes[name] = getattr(module, name, None)
            if not isinstance(classes[name], type):
                raise TypeError(f"{self.LABEL} actual-work capability missing class {name}")
        return classes

    def _prepare(self, owner, batch, retention, selected):
        if self._used:
            raise RuntimeError(f"{self.LABEL} work requires a fresh capture per physical invocation")
        self._used = True
        classes = self._native_types()
        if classes is None:
            return None
        if (type(owner._core) is not classes[self.NATIVE_RUNTIME]
                or type(batch._require_open()) is not classes[self.NATIVE_BATCH]):
            raise TypeError(f"{self.LABEL} work runtime/batch owner type mismatch")
        core_batch = batch._require_open()
        candidates = core_batch.work_candidate_ids
        if type(candidates) is not list or len(candidates) != batch.rows:
            raise ValueError(f"{self.LABEL} work requires the exact native candidate roster")
        candidates = tuple(_uint(value, "candidate_id") for value in candidates)
        if len(set(candidates)) != len(candidates):
            raise ValueError(f"{self.LABEL} work requires unique native candidate IDs")
        selected_ids = None if selected is None else frozenset(
            _integral_id(value, "candidate_id") for value in selected)
        if self.REQUIRE_SELECTED_ROSTER and selected_ids is not None and (
                not selected_ids or not selected_ids.issubset(candidates)):
            raise ValueError(f"{self.LABEL} selected candidate IDs must belong to the native roster")
        roster = tuple((candidate, _integral_id(fold.fold_id, "fold_id", (1 << 32) - 1))
                       for fold in owner.folds for candidate in candidates
                       if selected_ids is None or candidate in selected_ids)
        if len(roster) > self.max_rows:
            raise ValueError(f"{self.LABEL} work roster exceeds capture capacity before dispatch")
        expected = self.EXPECTED_TYPE(
            _uint(owner._core.work_runtime_id, "runtime_id", minimum=1),
            _uint(owner._core.generation, "runtime_generation", minimum=1),
            owner.plan_fingerprint, batch.intent_fingerprint, retention,
            self.ROUTE or ("SHARED_PORTFOLIO_TARGET" if owner.admission_policy is not None else "DIRECT_TARGET"),
            roster,
        )
        capsule = classes[self.NATIVE_CAPTURE](max_rows=self.max_rows)
        if (type(capsule) is not classes[self.NATIVE_CAPTURE]
                or type(capsule.max_rows) is not int or capsule.max_rows != self.max_rows
                or not callable(getattr(capsule, "snapshot", None))
                or not callable(getattr(classes[self.NATIVE_SNAPSHOT], "as_dict", None))):
            raise TypeError(f"{self.LABEL} actual-work capsule contract mismatch")
        self.native_capsule = capsule
        return expected, classes[self.NATIVE_SNAPSHOT]

    def _read(self, plan, returned):
        expected, snapshot_type = plan
        native = self.native_capsule.snapshot()
        if type(native) is not snapshot_type:
            raise TypeError(f"{self.LABEL} work terminal owner type mismatch")
        snapshot = self.SNAPSHOT_TYPE.parse(native.as_dict(), expected)
        self._snapshot, self.status = snapshot, snapshot.capture_status
        if returned:
            if snapshot.call_status != "COMPLETE":
                raise ValueError(f"returned {self.LABEL} batch has a non-complete native call capture")
            getter = getattr(self.output_owner, self.MATRIX_GETTER, None)
            if not callable(getter):
                raise TypeError(f"{self.LABEL} metric matrix lacks detached work getter")
            matrix_work = getter()
            if (type(matrix_work) is not snapshot_type
                    or type(matrix_work.call_id) is not int
                    or matrix_work.call_id != snapshot.call_id):
                raise ValueError(f"{self.LABEL} matrix and invocation capsule disagree")


class SignalWfoWorkCapture(TargetWfoWorkCapture):
    """One signal batch crossing, never strategy generation or a full WFO ledger."""

    LABEL = "signal-WFO"
    SCHEMA = SignalWfoWorkSnapshot.SCHEMA
    MARKER = "SIGNAL_WFO_ACTUAL_WORK_SCHEMA_VERSION"
    CAPABILITY = "native_wfo_signal_actual_work_v1"
    MISSING_CAPABILITY_UNAVAILABLE = False
    NATIVE_RUNTIME = "NativeWfoRuntimeV2"
    NATIVE_BATCH = "NativeWfoPreparedSignalBatchV2"
    NATIVE_CAPTURE = "NativeSignalWfoWorkCaptureV1"
    NATIVE_SNAPSHOT = "NativeSignalWfoWorkSnapshotV1"
    EXPECTED_TYPE = ExpectedSignalWfoWork
    SNAPSHOT_TYPE = SignalWfoWorkSnapshot
    MATRIX_GETTER = "actual_signal_work_v1"
    ROUTE = "GENERIC_EXECUTION"
    REQUIRE_SELECTED_ROSTER = True


@contextmanager
def target_wfo_work_invocation(owner, batch, *, retention, selected=None, capture=None,
                               capture_type=TargetWfoWorkCapture):
    """Keep adaptation inside custody; read the probe before any matrix getters."""
    if capture is None:
        yield lambda delegate, *args: delegate(*args)
        return
    if type(capture) is not capture_type:
        raise TypeError(f"work_capture must be {capture_type.__name__}")
    if capture._used:
        raise RuntimeError(f"{capture.LABEL} work requires a fresh capture per physical invocation")
    original = None
    try:
        try:
            plan = capture._prepare(owner, batch, retention, selected)
        except BaseException as error:
            capture.status, capture.error_type = "ERROR", _exception_type(error)
            raise

        def invoke(delegate, *args):
            if capture.execution_crossings:
                raise RuntimeError(f"{capture.LABEL} work invocation cannot replay execution")
            if not callable(delegate):
                raise TypeError(f"callable {capture.LABEL} delegate required")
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


def signal_wfo_work_invocation(owner, batch, *, retention, selected=None, capture=None):
    return target_wfo_work_invocation(owner, batch, retention=retention, selected=selected,
                                      capture=capture, capture_type=SignalWfoWorkCapture)


def signal_wfo_work_result(owner, batch, *, retention, delegate, arguments, adapt, capture=None, selected=None):
    """Keep the original fast call off, and adaptation inside optional custody."""
    if capture is None:
        return adapt(delegate(*arguments))
    with signal_wfo_work_invocation(owner, batch, retention=retention, selected=selected, capture=capture) as invoke:
        return adapt(invoke(delegate, *arguments))


def signal_wfo_work_preflight(capture):
    """Check explicit support before a convenience call ingests native inputs."""
    if type(capture) is not SignalWfoWorkCapture:
        raise TypeError("work_capture must be SignalWfoWorkCapture")
    if capture._used:
        raise RuntimeError("signal-WFO work requires a fresh capture per physical invocation")
    try:
        capture._native_types()
    except BaseException as error:
        capture._used = True
        capture.status = "ERROR"
        capture.error_type = capture.pre_execution_exception_type = _exception_type(error)
        raise


__all__ = ["TargetWfoWorkCapture", "SignalWfoWorkCapture"]
