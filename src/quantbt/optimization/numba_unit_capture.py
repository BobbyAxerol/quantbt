"""Opt-in serial Numba-units owner custody; not a native/financial executor."""
from dataclasses import asdict, dataclass, replace
import json
import weakref

import numpy as np

from ..core.numba_units_work import (
    NumbaUnitOwnerSnapshot, WORK_SIZE, WORK_RETURNED, new_numba_units_work,
    validate_numba_units_work, freeze_numba_units_work,
)
from .work_capture import CaptureCapacityError, _exception_type, _finalize, _limit, _sha, _text

SCHEMA = "quantbt.actual_work.numba_units.v1"
SCORING_UNIT = "numba_units_executable_calendar_steps_v1"
_OUTCOMES = frozenset({"NOT_DISPATCHED", "ACTIVE", "COMPLETE", "FAILED", "CANCELLED"})


def _need(ok, reason):
    if not ok:
        raise ValueError("Numba units capture: " + reason)


@dataclass(frozen=True, slots=True)
class NumbaUnitRecord:
    invocation: int
    task_ids: tuple[int, ...]
    parent_span_id: int | None
    request_sha256: str | None = None
    dispatches: int = 0
    dispatch_outcome: str = "NOT_DISPATCHED"
    dispatch_exception_type: str | None = None
    preparation_exception_type: str | None = None
    adapter_exception_type: str | None = None
    owner: NumbaUnitOwnerSnapshot | None = None
    raw_owner_words: tuple[int, ...] | None = None
    owner_error_type: str | None = None
    closed: bool = False

    def __post_init__(self):
        _need(type(self.invocation) is int and self.invocation > 0, "positive invocation")
        _need(type(self.task_ids) is tuple and len(self.task_ids) <= 1
            and all(type(i) is int and i > 0 for i in self.task_ids), "unambiguous original task IDs")
        _need(self.parent_span_id is None or type(self.parent_span_id) is int and self.parent_span_id > 0,
            "optional original parent span")
        if self.request_sha256 is not None: _sha(self.request_sha256, "Numba request")
        _need(type(self.dispatches) is int and self.dispatches in (0, 1), "once-only dispatcher")
        _need(type(self.dispatch_outcome) is str and self.dispatch_outcome in _OUTCOMES, "dispatcher outcome")
        _need(type(self.closed) is bool, "explicit closure")
        _need((self.dispatches == 0) == (self.dispatch_outcome == "NOT_DISPATCHED"), "dispatch/outcome relation")
        _need(not self.dispatches or self.request_sha256 is not None, "request binding before dispatch")
        _need(not self.closed or self.dispatch_outcome != "ACTIVE", "active dispatch cannot close")
        _need(self.owner is None or type(self.owner) is NumbaUnitOwnerSnapshot, "typed original raw owner")
        if self.raw_owner_words is not None:
            _need(type(self.raw_owner_words) is tuple and len(self.raw_owner_words) == WORK_SIZE
                and all(type(v) is int and 0 <= v < 1 << 64 for v in self.raw_owner_words), "immutable raw words")
        if self.owner is not None:
            _need(self.dispatches == 1 and self.dispatch_outcome not in ("NOT_DISPATCHED", "ACTIVE")
                and self.raw_owner_words == self.owner.values and self.owner_error_type is None,
                "owner publication follows dispatcher termination")
        for name in ("dispatch_exception_type", "preparation_exception_type", "adapter_exception_type", "owner_error_type"):
            value = getattr(self, name)
            if value is not None: _text(value, name)
        _need((self.dispatch_outcome in ("FAILED", "CANCELLED")) == (self.dispatch_exception_type is not None),
            "dispatcher error disposition")
        _need(self.preparation_exception_type is None or not self.dispatches, "preparation failure before dispatch")
        _need(not self.closed or not self.dispatches or self.owner is not None or self.owner_error_type is not None,
            "terminated dispatch needs owner or explicit capture error")


@dataclass(frozen=True, slots=True)
class NumbaUnitCaptureSnapshot:
    run_id: str
    producer_revision: str
    records: tuple[NumbaUnitRecord, ...]
    capture_closed: bool
    maximum_records: int = 100000
    schema: str = SCHEMA

    def __post_init__(self):
        _text(self.run_id, "run_id"); _sha(self.producer_revision, "producer_revision")
        _limit(self.maximum_records)
        _need(type(self.capture_closed) is bool and type(self.schema) is str and self.schema == SCHEMA,
            "capture schema/closure")
        _need(type(self.records) is tuple and len(self.records) <= self.maximum_records
            and all(type(r) is NumbaUnitRecord and r.invocation == i for i, r in enumerate(self.records, 1)),
            "immutable contiguous invocation roster")

    def metadata(self):
        value = json.loads(json.dumps(asdict(self), allow_nan=False))
        value.update(scope="NUMBA_UNITS_ORIGINAL_DISPATCH_NOT_FINANCIAL_OR_SOURCE_CERTIFICATION",
            scoring_unit=SCORING_UNIT, full_study_qualified=False,
            producer_attestation="REQUIRES_SEPARATE_SOURCE_AND_COMPILED_PRODUCER_QUALIFICATION")
        for original, row in zip(self.records, value["records"], strict=True):
            row["owner"] = None if original.owner is None else original.owner.metadata()
            row["body_tuple_ready"] = None if original.owner is None else original.owner.value(WORK_RETURNED) == 1
        return value


class NumbaUnitCollector:
    def __init__(self, capture):
        self._capture = weakref.ref(capture)
        self.records, self._handles, self._open = [], {}, True

    def check(self, *, live=True):
        from .work_capture import current_capture
        capture = self._capture()
        if capture is None:
            raise RuntimeError("Numba source owner has been released")
        capture._check()
        if live and (not self._open or not capture._open or current_capture() is not capture):
            raise RuntimeError("closed or foreign Numba source owner")
        return capture

    def begin(self):
        from .work_capture import _PARENT
        from .work_lineage import active_task_ids
        capture = self.check()
        ids = active_task_ids()
        if len(ids) > 1:
            raise RuntimeError("Numba requires one resolved physical task, not an unresolved batch")
        if len(self.records) >= capture._maximum_records:
            raise CaptureCapacityError("Numba invocation capacity exhausted before preparation")
        row = NumbaUnitRecord(len(self.records) + 1, ids, _PARENT.get())
        self.records.append(row)
        handle = NumbaUnitHandle(self, len(self.records) - 1)
        self._handles[row.invocation] = handle
        return handle

    def snapshot(self):
        capture = self.check(live=False)
        if any(handle._running for handle in self._handles.values()):
            raise RuntimeError("live Numba dispatcher observations are not exposed")
        return NumbaUnitCaptureSnapshot(capture._run_id, capture._revision, tuple(self.records),
            not self._open, capture._maximum_records)

    def close(self):
        self.check(live=False)
        if any(handle._running for handle in self._handles.values()):
            raise RuntimeError("cannot close a live Numba dispatcher")
        self._open = False
        for handle in self._handles.values():
            handle._work = handle._configuration = handle._return_owner = None
        self._handles.clear()


class NumbaUnitHandle:
    def __init__(self, collector, index):
        self.collector, self.index = collector, index
        self._running, self._work, self._configuration, self._return_owner = False, None, None, None
        self._call_entered = False

    def row(self):
        from .work_lineage import active_task_ids
        self.collector.check()
        row = self.collector.records[self.index]
        if row.closed:
            raise RuntimeError("Numba invocation is closed")
        if active_task_ids() != row.task_ids:
            raise RuntimeError("Numba logical task context changed")
        return row

    def put(self, **changes):
        self.collector.records[self.index] = replace(self.row(), **changes)

    def configure(self, **metadata):
        row = self.row()
        if self._configuration is not None or row.dispatches or row.request_sha256 is not None:
            raise RuntimeError("Numba request preparation cannot be rebound")
        keys = {"timestamps_ns", "symbols", "qty_step", "output_kind", "trading_days", "retain_attribution", "base_currency"}
        if set(metadata) != keys:
            raise ValueError("explicit clock/symbols/constraints/output request metadata required")
        self._configuration = dict(metadata)

    def kernel(self, original):
        self.row()
        if not callable(original):
            raise TypeError("original Numba dispatcher required")
        def once(**kwargs):
            return self.call(original, kwargs)
        return once

    def call(self, original, kwargs):
        from .numba_unit_identity import numba_unit_request_digest
        row = self.row()
        if row.dispatches or self._running or self._configuration is None or self._call_entered:
            raise RuntimeError("fresh configured once-only Numba invocation required")
        self._call_entered = True
        keys = {"n_bars", "n_syms", "highs", "lows", "closes", "target_units", "funding_rates",
            "is_funding_bar", "init_capital", "leverages", "maint_ratio", "fee_rates", "contract_sizes",
            "slippage", "use_funding", "min_qtys", "min_notionals", "tradable", "attribution"}
        if type(kwargs) is not dict or set(kwargs) != keys:
            raise ValueError("exact original Numba keyword roster required")
        inputs = {k: v for k, v in kwargs.items() if k not in ("n_bars", "n_syms", "attribution")}
        inputs.update(self._configuration)
        if (type(kwargs["n_bars"]) is not int or type(kwargs["n_syms"]) is not int
                or kwargs["n_bars"] != len(inputs["timestamps_ns"])
                or kwargs["n_syms"] != len(inputs["symbols"])):
            raise ValueError("original kernel dimensions differ from request binding")
        if (kwargs["attribution"] is not None) != inputs["retain_attribution"]:
            raise ValueError("original attribution/output contract mismatch")
        digest = numba_unit_request_digest(inputs)
        self.put(request_sha256=digest)
        self._work = new_numba_units_work()
        validate_numba_units_work(self._work, fresh=True)
        self.put(dispatches=1, dispatch_outcome="ACTIVE")
        self._running, error = True, None
        try:
            result = original(**kwargs, work=self._work)
            self._return_owner = result
            return result
        except BaseException as failure:
            error = failure
            raise
        finally:
            self._running = False
            _finalize(lambda: self._complete_dispatch(error), error)

    def _complete_dispatch(self, error):
        outcome = "COMPLETE" if error is None else "FAILED" if isinstance(error, Exception) else "CANCELLED"
        try:
            self.put(dispatch_outcome=outcome,
                dispatch_exception_type=None if error is None else _exception_type(error))
            self._freeze()
        except BaseException:
            if error is not None and type(self._work) is np.ndarray and self._work.size == WORK_SIZE:
                try:
                    error.quantbt_numba_unit_raw_owner = tuple(int(v) for v in self._work.flat)
                except BaseException:
                    pass
            raise

    def _freeze(self):
        raw = None
        if type(self._work) is np.ndarray and self._work.dtype == np.dtype("uint64") and self._work.size == WORK_SIZE:
            raw = tuple(int(v) for v in self._work.flat)
        try:
            owner = freeze_numba_units_work(self._work)
            self.put(owner=owner, raw_owner_words=owner.values)
        except BaseException as error:
            self.put(raw_owner_words=raw, owner_error_type=_exception_type(error))
            raise
        finally:
            self._work = None

    def finish(self, error):
        row = self.row()
        if self._running:
            raise RuntimeError("cannot finalize an active Numba dispatcher")
        if not row.dispatches and error is None:
            raise RuntimeError("Numba backend returned without its admitted dispatcher")
        if error is not None:
            if not row.dispatches:
                self.put(preparation_exception_type=_exception_type(error))
            elif row.dispatch_outcome == "COMPLETE":
                self.put(adapter_exception_type=_exception_type(error))
                if self._return_owner is not None:
                    try:
                        error.quantbt_numba_unit_original_return = self._return_owner
                    except BaseException:
                        pass
        self.put(closed=True)
        self._configuration = self._work = self._return_owner = None
        self.collector._handles.pop(row.invocation, None)
