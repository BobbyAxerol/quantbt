"""Once-only numeric reactive capture; never execute or retry an account here."""
from __future__ import annotations

import os
import threading

from ..optimization.reactive_native_work import SCHEMA, ReactiveWorkBindingV1, ReactiveWorkSnapshotV1
from ..optimization.work_capture import _exception_type, _finalize

_METHODS = frozenset({"run", "run_sparse", "run_block", "run_window", "run_sparse_window", "run_block_window"})


class ReactiveWorkCaptureV1:
    """Explicit caller binding plus detached native output/error custody.

    A new object is required for each invocation. This is not a certified
    derivation of the caller's request hash or a whole-study lineage collector.
    """

    def __init__(self, binding: ReactiveWorkBindingV1):
        if type(binding) is not ReactiveWorkBindingV1:
            raise TypeError("typed reactive work binding required")
        self.binding = binding
        self._owner = (os.getpid(), threading.get_ident())
        self._used = False
        self._snapshot = None
        self.output_owner = None
        self.execution_crossings = 0
        self.execution_outcome = "NOT_DISPATCHED"
        self.execution_exception_type = None
        self.capture_error_type = None
        self.post_execution_exception_type = None
        self._output_type = None

    def _check(self):
        if self._owner != (os.getpid(), threading.get_ident()):
            raise RuntimeError("reactive capture cannot cross process/thread ownership")

    def snapshot(self):
        self._check()
        return self._snapshot

    def metadata(self):
        self._check()
        return dict(schema="quantbt.reactive.python_work_capture.v1", binding=self.binding.to_payload(),
            producer_pid=self._owner[0], execution_crossings=self.execution_crossings,
            execution_outcome=self.execution_outcome, execution_exception_type=self.execution_exception_type,
            capture_error_type=self.capture_error_type, post_execution_exception_type=self.post_execution_exception_type,
            native_work=None if self._snapshot is None else self._snapshot.as_dict(),
            caller_lineage_qualified=False, six_counter_complete=False)

    def _prepare(self, owner, method):
        self._check()
        if self._used:
            raise RuntimeError("reactive work requires a fresh capture per invocation")
        self._used = True
        module = owner._module
        if type(getattr(module, "REACTIVE_PHYSICAL_WORK_SCHEMA_V1", None)) is not str or module.REACTIVE_PHYSICAL_WORK_SCHEMA_V1 != SCHEMA:
            raise ValueError("native reactive physical-work capability unavailable or unsupported")
        batch = self.binding.batch_fingerprint is not None
        name = "ReactiveCandidateBatchRunnerCore" if batch else "ReactiveNumericRunnerCore"
        expected = getattr(module, name, None)
        if not isinstance(expected, type) or type(owner._core) is not expected:
            raise TypeError("exact reactive native owner class required")
        output_name = "ReactiveCandidateBatchRunOutputCore" if batch else "ReactiveNumericRunOutputCore"
        self._output_type = getattr(module, output_name, None)
        if not isinstance(self._output_type, type) or not callable(getattr(self._output_type, "physical_work_snapshot", None)):
            raise TypeError("native reactive output work capability unavailable")
        if method not in _METHODS or (batch and method not in {"run", "run_window"}):
            raise ValueError("unsupported reactive work invocation method")
        if batch and (type(owner.candidate_count) is not int
                      or owner.candidate_count != len(self.binding.request_fingerprints)):
            raise ValueError("reactive work binding must cover every candidate")
        core = owner._core
        for name in (method, "begin_physical_work_capture", "physical_work_snapshot"):
            if not callable(getattr(core, name, None)):
                raise TypeError("native reactive work method unavailable: " + name)
        if batch:
            core.begin_physical_work_capture(self.binding.batch_fingerprint, list(self.binding.request_fingerprints))
        else:
            core.begin_physical_work_capture(self.binding.request_fingerprints[0])

    def _read(self, owner):
        value = owner._core.physical_work_snapshot()
        snapshot = ReactiveWorkSnapshotV1.parse(value, self.binding)
        self._snapshot = snapshot
        if value["status"] == "ACTIVE":
            raise ValueError("terminated invocation retained ACTIVE native work")
        if self.execution_outcome == "COMPLETE":
            if value["status"] != "COMPLETE":
                raise ValueError("returned invocation has non-complete work status")
            if type(self.output_owner) is not self._output_type:
                raise TypeError("exact reactive native output owner required")
            output = ReactiveWorkSnapshotV1.parse(self.output_owner.physical_work_snapshot(), self.binding)
            if output != snapshot:
                raise ValueError("reactive output and original work owner disagree")

    def consume(self, owner, method, *args):
        self._prepare(owner, method)
        failure = None
        self.execution_crossings, self.execution_outcome = 1, "PARTIAL"
        try:
            try:
                self.output_owner = getattr(owner._core, method)(*args)
                self.execution_outcome = "COMPLETE"
            except BaseException as error:
                failure = error
                self.execution_outcome = "FAILED" if isinstance(error, Exception) else "CANCELLED"
                self.execution_exception_type = _exception_type(error)
                raise
            finally:
                def read():
                    try:
                        self._read(owner)
                    except BaseException as error:
                        self.capture_error_type = _exception_type(error)
                        raise
                _finalize(read, failure)
            try:
                payload = dict(self.output_owner.consume())
                echoed = ReactiveWorkSnapshotV1.parse(payload["physical_work"], self.binding)
                if echoed != self._snapshot:
                    raise ValueError("consumed output work disagrees with original work owner")
                return payload
            except BaseException as error:
                self.post_execution_exception_type = _exception_type(error)
                raise
        except BaseException as error:
            _finalize(lambda: setattr(error, "quantbt_reactive_work_capture", self), error)
            if self.output_owner is not None:
                _finalize(lambda: setattr(error, "quantbt_native_output_owner", self.output_owner), error)
            raise


def consume_reactive_output(owner, method, *args, work_capture=None):
    """Disabled path has no probe calls or payload changes."""
    if work_capture is None:
        return dict(getattr(owner._core, method)(*args).consume())
    if type(work_capture) is not ReactiveWorkCaptureV1:
        raise TypeError("work_capture must be ReactiveWorkCaptureV1")
    return work_capture.consume(owner, method, *args)


__all__ = ["ReactiveWorkCaptureV1"]
