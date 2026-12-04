"""Original portfolio-dispatch custody, not a financial executor or WFO ledger.

Callers keep request storage and aliases quiescent while identity is streamed.
Constructor work and adaptation outside the observed backend are not covered.
"""
from dataclasses import asdict, dataclass, replace
import hashlib
import json
import weakref

import numpy as np

from ..core.numba_portfolio_work import (
    NumbaPortfolioOwnerSnapshot, WORK_SIZE, new_numba_portfolio_work,
    validate_numba_portfolio_work, freeze_numba_portfolio_work,
)
from .numba_unit_identity import _frame, _write_value
from .work_capture import CaptureCapacityError, _exception_type, _finalize, _limit, _sha, _text

SCHEMA = "quantbt.actual_work.numba_portfolio.capture.v1"
_COMMON = frozenset("n_bars n_syms highs lows closes funding_rates is_funding_bar init_capital "
    "leverages maint_ratio fee_rate slippage_rate contract_sizes use_funding tradable".split())
_OPTIONAL = frozenset("qty_steps min_qtys min_notionals funding_paid attribution".split())
_EQUITY = frozenset("raw_signals allocs sizing_mode_id portfolio_mode_id use_pyramiding "
    "exposure_scalar beta inv_vol qty_steps min_qtys min_notionals".split())
_OUTCOMES = frozenset({"NOT_DISPATCHED", "ACTIVE", "COMPLETE", "FAILED", "CANCELLED"})


def _need(ok, reason):
    if not ok:
        raise ValueError("Numba portfolio capture: " + reason)


def _array(value, name, shape):
    if (type(value) is not np.ndarray or value.dtype.kind not in "biuf"
            or not value.dtype.isnative or value.dtype.metadata is not None):
        raise TypeError(name + " requires an exact native numeric/bool ndarray")
    _need(value.shape == shape and value.flags.c_contiguous, name + " shape/C-contiguity")


def _configuration(timestamps_ns, symbols, output_kind, trading_days, base_currency,
                   report_level, asset_type, sizing_mode, portfolio_mode, caller_contract):
    if type(symbols) not in (tuple, list):
        raise TypeError("symbols must be an exact list or tuple")
    _need(bool(symbols) and all(type(s) is str and s for s in symbols)
        and len(set(symbols)) == len(symbols), "nonempty unique ordered symbols")
    _array(timestamps_ns, "timestamps_ns", (len(timestamps_ns),))
    _need(timestamps_ns.dtype == np.dtype("int64") and len(timestamps_ns) > 0, "exact int64 clock")
    _need(type(output_kind) is str and output_kind in ("full_result", "scalar_score"), "output profile")
    _need(trading_days is None if output_kind == "full_result" else
        type(trading_days) is int and trading_days > 0, "output trading days")
    if base_currency is not None:
        _text(base_currency, "base_currency")
    for name, value in (("report_level", report_level), ("asset_type", asset_type),
                        ("sizing_mode", sizing_mode), ("portfolio_mode", portfolio_mode),
                        ("caller_contract", caller_contract)):
        _text(value, name)
    _need(report_level in ("full", "standard", "minimal", "legacy_full"), "declared report level")
    return dict(timestamps_ns=timestamps_ns, symbols=symbols, output_kind=output_kind,
        trading_days=trading_days, base_currency=base_currency, report_level=report_level,
        asset_type=asset_type, sizing_mode=sizing_mode, portfolio_mode=portfolio_mode,
        caller_contract=caller_contract)


def _request_digest(kind, kwargs, configuration):
    _need(type(kind) is str and kind in ("fixed", "equity"), "fixed/equity family")
    required = _COMMON | ({"target_pos"} if kind == "fixed" else _EQUITY)
    _need(type(kwargs) is dict and all(type(k) is str for k in kwargs)
        and required <= kwargs.keys() <= required | _OPTIONAL, "exact original keyword roster")
    config = _configuration(**configuration)
    n, s = kwargs["n_bars"], kwargs["n_syms"]
    _need(type(n) is int and type(s) is int and n == len(config["timestamps_ns"])
        and s == len(config["symbols"]), "kernel dimensions differ from clock/symbols")
    for name, value in kwargs.items():
        if name in ("n_bars", "n_syms"):
            continue
        if name in _OPTIONAL | {"tradable"} and value is None:
            continue
        if name in {"use_funding", "use_pyramiding"}:
            if type(value) is not bool:
                raise TypeError(name + " requires an exact bool")
        elif name in {"sizing_mode_id", "portfolio_mode_id"}:
            if type(value) is not int:
                raise TypeError(name + " requires an exact int")
        elif name in {"init_capital", "maint_ratio", "fee_rate", "slippage_rate", "exposure_scalar"}:
            if not (type(value) in (int, float) or isinstance(value, np.generic)
                    and value.dtype.kind in "iuf" and value.dtype.isnative and value.dtype.metadata is None):
                raise TypeError(name + " requires a native numeric scalar")
            _need(bool(np.isfinite(value)), name + " must be finite")
        else:
            shape = ((n, s, 4) if name == "attribution" else (n,) if name in
                {"is_funding_bar", "funding_paid"} else (s,) if name in
                {"leverages", "contract_sizes", "qty_steps", "min_qtys", "min_notionals", "allocs", "beta"}
                else (n, s))
            _array(value, name, shape)
    digest = hashlib.sha256()
    _frame(digest, b"quantbt.actual_work.numba_portfolio.request.v1")
    _write_value(digest, kind)
    for namespace, fields in ((b"configuration", config), (b"original_kwargs", kwargs)):
        _frame(digest, namespace)
        _write_value(digest, len(fields))
        for name in sorted(fields):
            _write_value(digest, name)
            _write_value(digest, fields[name])
    return digest.hexdigest()


@dataclass(frozen=True, slots=True)
class NumbaPortfolioRecord:
    invocation: int
    task_ids: tuple[int, ...]
    parent_span_id: int | None
    request_sha256: str | None = None
    dispatches: int = 0
    dispatch_outcome: str = "NOT_DISPATCHED"
    dispatch_exception_type: str | None = None
    preparation_exception_type: str | None = None
    adapter_exception_type: str | None = None
    owner: NumbaPortfolioOwnerSnapshot | None = None
    raw_owner_words: tuple[int, ...] | None = None
    owner_error_type: str | None = None
    closed: bool = False

    def __post_init__(self):
        _need(type(self.invocation) is int and self.invocation > 0, "positive invocation")
        _need(type(self.task_ids) is tuple and len(self.task_ids) <= 1
            and all(type(i) is int and i > 0 for i in self.task_ids), "unambiguous original task IDs")
        _need(self.parent_span_id is None or type(self.parent_span_id) is int
            and self.parent_span_id > 0, "optional original parent span")
        if self.request_sha256 is not None:
            _sha(self.request_sha256, "portfolio request")
        _need(type(self.dispatches) is int and self.dispatches in (0, 1), "once-only dispatcher")
        _need(type(self.dispatch_outcome) is str and self.dispatch_outcome in _OUTCOMES, "dispatch outcome")
        _need(type(self.closed) is bool and (self.dispatches == 0) ==
            (self.dispatch_outcome == "NOT_DISPATCHED"), "dispatch/outcome/closure")
        _need(not self.dispatches or self.request_sha256 is not None, "request binding before dispatch")
        _need(not self.closed or self.dispatch_outcome != "ACTIVE", "active dispatch cannot close")
        _need(self.owner is None or type(self.owner) is NumbaPortfolioOwnerSnapshot, "typed raw owner")
        if self.raw_owner_words is not None:
            _need(type(self.raw_owner_words) is tuple and len(self.raw_owner_words) == WORK_SIZE
                and all(type(v) is int and 0 <= v < 1 << 64 for v in self.raw_owner_words), "immutable raw words")
        if self.owner is not None:
            _need(self.dispatches == 1 and self.dispatch_outcome not in ("NOT_DISPATCHED", "ACTIVE")
                and self.raw_owner_words == self.owner.values and self.owner_error_type is None, "owner publication")
            _need(self.dispatch_outcome != "COMPLETE" or self.owner.kernel_returned is not False,
                "successful dispatcher requires tuple-ready or explicit unknown")
        for name in ("dispatch_exception_type", "preparation_exception_type", "adapter_exception_type", "owner_error_type"):
            if getattr(self, name) is not None:
                _text(getattr(self, name), name)
        _need((self.dispatch_outcome in ("FAILED", "CANCELLED")) ==
            (self.dispatch_exception_type is not None), "dispatch error disposition")
        _need(self.preparation_exception_type is None or not self.dispatches, "preparation precedes dispatch")
        _need(self.adapter_exception_type is None or self.dispatch_outcome == "COMPLETE", "adaptation after dispatch")
        _need(self.owner_error_type is None or self.dispatches == 1 and self.owner is None
            and self.dispatch_outcome not in ("NOT_DISPATCHED", "ACTIVE"), "terminal owner failure")
        _need(self.raw_owner_words is None or self.dispatches == 1
            and self.dispatch_outcome not in ("NOT_DISPATCHED", "ACTIVE"), "raw owner follows dispatch")
        _need(not self.closed or not self.dispatches or self.owner is not None
            or self.owner_error_type is not None, "owner or explicit unknown status required")

    @property
    def owner_status(self):
        return "OBSERVED" if self.owner is not None else "UNKNOWN"


@dataclass(frozen=True, slots=True)
class NumbaPortfolioCaptureSnapshot:
    run_id: str
    producer_revision: str
    records: tuple[NumbaPortfolioRecord, ...]
    capture_closed: bool
    maximum_records: int = 100000
    schema: str = SCHEMA

    def __post_init__(self):
        _text(self.run_id, "run_id"); _sha(self.producer_revision, "producer_revision")
        _limit(self.maximum_records)
        _need(type(self.capture_closed) is bool and type(self.schema) is str and self.schema == SCHEMA, "schema/closure")
        _need(type(self.records) is tuple and len(self.records) <= self.maximum_records
            and all(type(r) is NumbaPortfolioRecord and r.invocation == i
                for i, r in enumerate(self.records, 1)), "immutable contiguous invocation roster")

    def metadata(self):
        value = json.loads(json.dumps(asdict(self), allow_nan=False))
        value.update(scope="ORIGINAL_NUMBA_PORTFOLIO_BACKEND_DISPATCH_ONLY", native_boundary_calls=None,
            scored_bars=None, six_counter_complete=False, full_study_qualified=False,
            producer_attestation="REQUIRES_SEPARATE_SOURCE_AND_COMPILED_PRODUCER_QUALIFICATION")
        for original, row in zip(self.records, value["records"], strict=True):
            row.update(owner_status=original.owner_status,
                owner=None if original.owner is None else original.owner.metadata(),
                body_tuple_ready=None if original.owner is None else original.owner.kernel_returned)
        return value


class NumbaPortfolioCollector:
    def __init__(self, capture):
        self._capture = weakref.ref(capture)
        self.records, self._handles, self._open = [], {}, True

    def check(self, *, live=True):
        from .work_capture import current_capture
        capture = self._capture()
        if capture is None:
            raise RuntimeError("portfolio capture owner has been released")
        capture._check()
        if live and (not self._open or not capture._open or current_capture() is not capture):
            raise RuntimeError("closed or foreign portfolio capture owner")
        return capture

    def begin(self):
        from .work_capture import _PARENT
        from .work_lineage import active_task_ids
        capture, ids = self.check(), active_task_ids()
        if len(ids) > 1:
            raise RuntimeError("portfolio requires one resolved physical task")
        if len(self.records) >= capture._maximum_records:
            raise CaptureCapacityError("portfolio invocation capacity exhausted before preparation")
        row = NumbaPortfolioRecord(len(self.records) + 1, ids, _PARENT.get())
        self.records.append(row)
        handle = NumbaPortfolioHandle(self, len(self.records) - 1)
        self._handles[row.invocation] = handle
        return handle

    def snapshot(self):
        capture = self.check(live=False)
        if any(h._running for h in self._handles.values()):
            raise RuntimeError("live portfolio dispatcher observations are not exposed")
        return NumbaPortfolioCaptureSnapshot(capture._run_id, capture._revision,
            tuple(self.records), not self._open, capture._maximum_records)

    def close(self):
        self.check(live=False)
        if any(h._running for h in self._handles.values()):
            raise RuntimeError("cannot close a live portfolio dispatcher")
        self._open = False
        for handle in self._handles.values():
            self.records[handle.index] = replace(self.records[handle.index], closed=True)
            handle._release()
        self._handles.clear()


class NumbaPortfolioHandle:
    def __init__(self, collector, index):
        self.collector, self.index = collector, index
        self._running, self._call_entered = False, False
        self._work = self._configuration = self._return_owner = None

    def row(self):
        from .work_lineage import active_task_ids
        self.collector.check()
        row = self.collector.records[self.index]
        if row.closed or active_task_ids() != row.task_ids:
            raise RuntimeError("closed portfolio invocation or logical task context changed")
        return row

    def put(self, **changes):
        self.collector.records[self.index] = replace(self.row(), **changes)

    def configure(self, timestamps_ns, symbols, output_kind, trading_days, base_currency,
                  report_level, asset_type, sizing_mode, portfolio_mode, caller_contract):
        row = self.row()
        if self._configuration is not None or row.dispatches or self._call_entered:
            raise RuntimeError("portfolio configuration cannot be rebound")
        self._configuration = _configuration(timestamps_ns, symbols, output_kind, trading_days,
            base_currency, report_level, asset_type, sizing_mode, portfolio_mode, caller_contract)

    def kernel(self, original, kind="fixed"):
        self.row()
        if not callable(original) or type(kind) is not str or kind not in ("fixed", "equity"):
            raise TypeError("original portfolio dispatcher and fixed/equity kind required")
        def once(**kwargs):
            return self.call(original, kind, kwargs)
        return once

    def call(self, original, kind, kwargs):
        row = self.row()
        if row.dispatches or self._running or self._configuration is None or self._call_entered:
            raise RuntimeError("fresh configured once-only portfolio invocation required")
        self._call_entered = True
        self.put(request_sha256=_request_digest(kind, kwargs, self._configuration))
        self._work = new_numba_portfolio_work()
        validate_numba_portfolio_work(self._work, fresh=True)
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
        self.put(dispatch_outcome=outcome, dispatch_exception_type=None if error is None else _exception_type(error))
        raw = None
        try:
            if type(self._work) is np.ndarray and self._work.dtype == np.dtype("uint64") and self._work.shape == (WORK_SIZE,):
                raw = tuple(int(v) for v in self._work)
            owner = freeze_numba_portfolio_work(self._work)
            _need(error is not None or owner.kernel_returned is not False, "successful dispatcher lacks tuple-ready")
            self.put(owner=owner, raw_owner_words=owner.values)
        except BaseException as failure:
            self.put(raw_owner_words=raw, owner_error_type=_exception_type(failure))
            target = failure if error is None else error
            try:
                target.quantbt_numba_portfolio_raw_owner = raw
                if error is None:
                    target.quantbt_numba_portfolio_original_return = self._return_owner
            except BaseException:
                pass
            raise
        finally:
            self._work = None

    def _release(self):
        self._configuration = self._work = self._return_owner = None

    def finish(self, error):
        row = self.row()
        if self._running:
            raise RuntimeError("cannot finalize an active portfolio dispatcher")
        missing = not row.dispatches and error is None
        if missing:
            error = RuntimeError("portfolio backend returned without its admitted dispatcher")
        try:
            if error is not None:
                if not row.dispatches:
                    self.put(preparation_exception_type=_exception_type(error))
                elif row.dispatch_outcome == "COMPLETE" and row.owner_error_type is None:
                    self.put(adapter_exception_type=_exception_type(error))
                if self._return_owner is not None:
                    try:
                        error.quantbt_numba_portfolio_original_return = self._return_owner
                    except BaseException:
                        pass
            self.put(closed=True)
        finally:
            self._release()
            self.collector._handles.pop(row.invocation, None)
        if missing:
            raise error
