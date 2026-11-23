"""Opt-in source dispatch evidence, not a complete physical-work ledger.

No financial objects, exception instances, or inferred counter totals are kept.
Request identities come from the existing financial-request authority. A COMPLETE
prepare-only span does not certify an account, coverage, or ledger completeness.
"""

from __future__ import annotations

from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from dataclasses import asdict, dataclass, replace
import os
import threading
import weakref

SCHEMA = "quantbt.actual_work.source_capture.v1"
KINDS = frozenset({"strategy_evaluation", "financial_window", "user_callback",
                   "execution_crossing", "external_submission"})
PHASES = ("prepare", "execution", "measurement")
Label = tuple[str, str | int | bool | None]
_ACTIVE: ContextVar[_Capture | None] = ContextVar("actual_work_capture", default=None)
_PARENT: ContextVar[int | None] = ContextVar("actual_work_parent", default=None)


class CaptureCapacityError(RuntimeError):
    """The declared source-record capacity was exceeded; the prefix is retained."""


def _limit(value: object) -> None:
    if type(value) is not int or not 1 <= value <= 100_000:
        raise ValueError("maximum_records: exact integer in 1..100000 required")


def _text(value: object, name: str) -> None:
    if (type(value) is not str or not value or value != value.strip()
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError(f"{name}: canonical nonempty text required")


def _sha(value: object, name: str) -> None:
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError(f"{name}: exact lowercase SHA256 required")


def _labels(labels: object) -> None:
    if type(labels) is not tuple:
        raise ValueError("labels: immutable canonical tuple required")
    previous = None
    for pair in labels:
        if type(pair) is not tuple or len(pair) != 2:
            raise ValueError("labels: immutable key/value pairs required")
        key, value = pair
        _text(key, "label key")
        if previous is not None and key <= previous:
            raise ValueError("labels: unique keys in sorted canonical order required")
        if value is not None and type(value) not in (str, int, bool):
            raise ValueError("labels: only immutable JSON scalar values allowed")
        if type(value) is str:
            _text(value, "label value")
        previous = key


def _task():
    # Asyncio stays cold on import and on every disabled dispatch.
    import asyncio

    try:
        return asyncio.current_task()
    except RuntimeError:
        return None


def _exception_type(error: BaseException) -> str:
    cls = type(error)
    return f"{cls.__module__}.{cls.__qualname__}"


def _safe_note(original: BaseException, note: str) -> None:
    try:
        BaseException.add_note(original, note)
    except BaseException:
        pass


def _finalize(action, original: BaseException | None) -> None:
    try:
        action()
    except BaseException as failure:
        if original is None:
            raise
        try:
            BaseException.add_note(original,
                f"actual-work telemetry finalize failed: {_exception_type(failure)}")
        except BaseException:
            pass


@dataclass(frozen=True, slots=True)
class CapturedSpan:
    id: int
    parent_id: int | None
    kind: str
    source: str
    labels: tuple[Label, ...]
    request_contract: str | None = None
    phase: str | None = None
    outcome: str = "PARTIAL"
    exception_type: str | None = None

    def __post_init__(self) -> None:
        if (type(self.id) is not int or self.id < 1
                or (self.parent_id is not None and (type(self.parent_id) is not int
                    or not 1 <= self.parent_id < self.id))):
            raise ValueError("span IDs must be positive and parent must precede child")
        if type(self.kind) is not str or self.kind not in KINDS:
            raise ValueError("unknown source capture kind")
        _text(self.source, "source")
        _labels(self.labels)
        if self.request_contract is not None:
            _sha(self.request_contract, "request_contract")
        if self.kind == "financial_window":
            if type(self.phase) is not str or self.phase not in PHASES:
                raise ValueError("financial_window requires an explicit phase")
            if self.phase != "prepare" and self.request_contract is None:
                raise ValueError("execution/measurement require a bound request")
        elif self.phase is not None or self.request_contract is not None:
            raise ValueError("phase/request require financial_window")
        if type(self.outcome) is not str or self.outcome not in (
                "PARTIAL", "COMPLETE", "FAILED", "CANCELLED"):
            raise ValueError("unknown span outcome")
        if self.outcome in ("FAILED", "CANCELLED"):
            _text(self.exception_type, "exception_type")
            if "." not in self.exception_type or any(
                    not (part.isidentifier() or part == "<locals>")
                    for part in self.exception_type.split(".")):
                raise ValueError("exception_type requires a qualified type name")
        elif self.exception_type is not None:
            raise ValueError("PARTIAL/COMPLETE cannot carry exception_type")


@dataclass(frozen=True, slots=True)
class CaptureSnapshot:
    run_id: str
    producer_revision: str
    records: tuple[CapturedSpan, ...]
    maximum_records: int = 100_000
    schema: str = SCHEMA

    def __post_init__(self) -> None:
        _text(self.run_id, "run_id")
        _sha(self.producer_revision, "producer_revision")
        _limit(self.maximum_records)
        if type(self.schema) is not str or self.schema != SCHEMA:
            raise ValueError("unknown source capture schema")
        if (type(self.records) is not tuple or len(self.records) > self.maximum_records
                or any(type(record) is not CapturedSpan or record.id != index
                       for index, record in enumerate(self.records, 1))):
            raise ValueError("bounded exact span tuple in contiguous ID/parent order required")

    def metadata(self) -> dict[str, object]:
        """Detached JSON values; no completeness or counter qualification claim."""
        records = []
        for record in self.records:
            item = asdict(record)
            item["labels"] = [list(pair) for pair in record.labels]
            records.append(item)
        return dict(schema=self.schema, run_id=self.run_id,
                    producer_revision=self.producer_revision,
                    maximum_records=self.maximum_records, records=records)


class _Capture:
    def __init__(self, run_id: str, producer_revision: str, maximum_records: int, native_work_binding=None,
                 lineage=False, legacy=False, numba_units=False, numba_portfolio=False, reactive=False,
                 reactive_scoring=False, reactive_calendar=False, metrics=False, financial_controller=False):
        self._run_id, self._revision = run_id, producer_revision
        self._maximum_records = maximum_records
        self._pid, self._thread = os.getpid(), threading.current_thread()
        task = _task()
        self._task_ref = None if task is None else weakref.ref(task)
        self._records: list[CapturedSpan] = []
        self._open = True
        self._financial_work = None
        self._lineage = None
        self._legacy_work = None
        self._numba_units = None
        self._numba_portfolio = None
        self._reactive_work = None
        self._reactive_scoring = reactive_scoring
        self._reactive_calendar = reactive_calendar
        self._metrics_enabled, self._metric_work = metrics, None
        self._metric_results = {} if metrics else None
        if lineage:
            from .work_lineage import WorkLineageCollector
            self._lineage = WorkLineageCollector(self)
        if native_work_binding is not None:
            from .financial_work_capture import FinancialWorkCollector
            self._financial_work = FinancialWorkCollector(self, native_work_binding,
                controller_work=financial_controller)
        if legacy:
            from .legacy_work_capture import LegacyWorkCollector
            self._legacy_work = LegacyWorkCollector(self)
        if numba_units:
            from .numba_unit_capture import NumbaUnitCollector
            self._numba_units = NumbaUnitCollector(self)
        if numba_portfolio:
            from .numba_portfolio_capture import NumbaPortfolioCollector
            self._numba_portfolio = NumbaPortfolioCollector(self)
        if reactive:
            from .reactive_wfo_capture import ReactiveCollector
            self._reactive_work = ReactiveCollector(self)

    def _check(self) -> None:
        if os.getpid() != self._pid or threading.current_thread() is not self._thread:
            raise RuntimeError("capture owner PID/thread mismatch")
        task = _task()
        if ((self._task_ref is None and task is not None)
                or (self._task_ref is not None
                    and (task is None or task is not self._task_ref()))):
            raise RuntimeError("capture owner asyncio task mismatch")

    def _start(self, kind: str, source: str, labels: tuple[Label, ...]):
        self._check()
        if not self._open:
            raise RuntimeError("capture is closed")
        if len(self._records) >= self._maximum_records:
            raise CaptureCapacityError("source capture maximum_records capacity exceeded")
        record = CapturedSpan(len(self._records) + 1, _PARENT.get(), kind,
                              source, labels,
                              phase="prepare" if kind == "financial_window" else None)
        self._records.append(record)
        return _Span(self, record.id - 1)

    def _close(self) -> None:
        self._check()
        self._open = False
        original = None
        try:
            try:
                if self._financial_work is not None:
                    self._financial_work.close()
            finally:
                try:
                    if self._legacy_work is not None:
                        self._legacy_work.close()
                finally:
                    if self._lineage is not None:
                        self._lineage.close()
        except BaseException as error:
            original = error
            raise
        finally:
            close_error = original
            try:
                if self._numba_units is not None:
                    _finalize(self._numba_units.close, original)
            except BaseException as error:
                close_error = error
                raise
            finally:
                try:
                    if self._numba_portfolio is not None:
                        _finalize(self._numba_portfolio.close, close_error)
                except BaseException as error:
                    close_error = error
                    raise
                finally:
                    reactive = getattr(self, "_reactive_work", None)
                    if reactive is not None:
                        _finalize(reactive.close, close_error)

    def snapshot(self) -> CaptureSnapshot:
        self._check()
        return CaptureSnapshot(self._run_id, self._revision, tuple(self._records),
                               self._maximum_records)

    def metadata(self) -> dict[str, object]:
        return self.snapshot().metadata()

    def financial_snapshot(self):
        """Detached per-invocation aggregates; no independent leaf-roster claim."""
        self._check()
        return None if self._financial_work is None else self._financial_work.snapshot()

    def financial_controller_snapshot(self):
        """Detached native-controller prefixes; no scoring-bar or delta inference."""
        self._check()
        controller = None if self._financial_work is None else getattr(self._financial_work, "_controller", None)
        return None if controller is None else controller.snapshot()

    def lineage_snapshot(self):
        """Detached planner/dispatch joins; unresolved relations stay explicit."""
        self._check()
        return None if self._lineage is None else self._lineage.snapshot(
            self.snapshot(), self.financial_snapshot())

    def legacy_snapshot(self):
        """Detached bridge attempts; missing physical-owner fields remain explicit."""
        self._check()
        return None if self._legacy_work is None else self._legacy_work.snapshot()

    def source_plan_snapshot(self):
        """Detached planner/source facts; no financial binding is synthesized."""
        self._check()
        return None if self._lineage is None else self._lineage.plan_snapshot(self.snapshot())

    def legacy_work_ledger_snapshot(self):
        """Opt-in cold legacy reconciliation, never another execution or getter."""
        self._check()
        if self._lineage is None or self._legacy_work is None:
            return None
        from .legacy_work_ledger import build_legacy_work_ledger
        return build_legacy_work_ledger(self.source_plan_snapshot(), self.legacy_snapshot())

    def numba_unit_snapshot(self):
        """Detached original Numba units prefix; no native/account inference."""
        self._check()
        return None if self._numba_units is None else self._numba_units.snapshot()

    def numba_portfolio_snapshot(self):
        """Detached portfolio owner facts; not a scored-bar or full-study ledger."""
        self._check()
        return None if self._numba_portfolio is None else self._numba_portfolio.snapshot()

    def numba_portfolio_ledger_snapshot(self, *, scoring_unit=None):
        """Cold portfolio source/physical join; no account getter or execution."""
        self._check()
        if scoring_unit is not None:
            from .portfolio_scoring_unit import validate_scoring_unit

            validate_scoring_unit(scoring_unit)
        if self._lineage is None or self._numba_portfolio is None:
            return None
        from .numba_portfolio_ledger import build_numba_portfolio_ledger

        return build_numba_portfolio_ledger(self.source_plan_snapshot(), self.numba_portfolio_snapshot(),
                                           scoring_unit=scoring_unit)

    def numba_unit_ledger_snapshot(self):
        """Cold source/Numba reconciliation, not mixed-route qualification."""
        self._check()
        if self._lineage is None or self._numba_units is None:
            return None
        from .numba_unit_ledger import build_numba_unit_ledger
        return build_numba_unit_ledger(self.source_plan_snapshot(), self.numba_unit_snapshot())

    def financial_work_ledger_snapshot(self, *, scoring_unit=None, controller_origins=()):
        """Cold disjoint work-unit reduction; never executes or reads a native owner."""
        self._check()
        if type(controller_origins) is not tuple:
            raise TypeError("immutable financial controller origins required")
        if scoring_unit is not None or controller_origins:
            from .financial_controller_units import validate_scoring_unit
            validate_scoring_unit(scoring_unit)
            if scoring_unit is None or self._financial_work is None or getattr(self._financial_work, "_controller", None) is None:
                raise ValueError("financial execution unit requires controller capture and explicit unit")
        if self._lineage is None:
            return None
        from .financial_work_ledger import build_financial_work_ledger
        controller=self.financial_controller_snapshot()
        return build_financial_work_ledger(self.lineage_snapshot(),self.financial_snapshot(),
            **({"metric":self.metric_snapshot()} if self._metrics_enabled else {}),
            **({"controller":controller} if controller is not None else {}),
            **({"scoring_unit":scoring_unit,"controller_origins":controller_origins} if scoring_unit is not None else {}))

    def reactive_snapshot(self):
        """Detached original reactive dispatches; scoring/whole-study proof is separate."""
        self._check()
        return None if self._reactive_work is None else self._reactive_work.snapshot()

    def reactive_scoring_snapshot(self):
        """Detached native reducer custody; not the Python metrics or six-counter ledger."""
        self._check()
        return None if self._reactive_work is None else self._reactive_work.scoring_snapshot()

    def reactive_calendar_snapshot(self):
        """Detached actual native scoring calendars, not external metrics or a whole ledger."""
        self._check()
        return None if self._reactive_work is None else self._reactive_work.calendar_snapshot()

    def reactive_work_ledger_snapshot(self, *, scoring_unit=None):
        """Cold disjoint reconciliation; external metrics and whole-study proof stay separate."""
        self._check()
        if scoring_unit is not None:
            from .reactive_scoring_units import validate_scoring_unit

            validate_scoring_unit(scoring_unit)
        if self._lineage is None or self._reactive_work is None:
            return None
        from .reactive_work_ledger import build_reactive_work_ledger

        return build_reactive_work_ledger(self.source_plan_snapshot(), self.reactive_snapshot(),
                                         self.reactive_scoring_snapshot(), self.reactive_calendar_snapshot(),
                                         **({"scoring_unit": scoring_unit} if scoring_unit is not None else {}),
                                         **({"metric": self.reactive_metric_snapshot(),
                                             "outer_metric": self.metric_snapshot()} if self._metrics_enabled else {}))

    def metric_snapshot(self):
        """Original Python report/support dispatches, never inferred scoring bars."""
        self._check()
        return None if self._metric_work is None else self._metric_work.snapshot()

    def reactive_metric_snapshot(self):
        """Detached local/worker measurement ownership beside native work."""
        self._check()
        return None if self._reactive_work is None else self._reactive_work.metric_snapshot()


class _Span:
    def __init__(self, capture: _Capture, index: int):
        self._capture, self._index = capture, index
        self._open = True

    @property
    def id(self) -> int:
        return self._record().id

    def _record(self) -> CapturedSpan:
        self._capture._check()
        record = self._capture._records[self._index]
        if (_ACTIVE.get() is not self._capture or not self._open
                or not self._capture._open or record.outcome != "PARTIAL"):
            raise RuntimeError("span is closed or inactive")
        return record

    def bind_request(self, request_contract: str) -> None:
        record = self._record()
        if record.kind != "financial_window":
            raise ValueError("request binding requires financial_window")
        _sha(request_contract, "request_contract")
        if record.request_contract is not None:
            raise RuntimeError("request contract rebinding is forbidden")
        if record.phase != "prepare":
            raise RuntimeError("request binding is restricted to prepare")
        self._capture._records[self._index] = replace(record, request_contract=request_contract)

    def set_phase(self, phase: str) -> None:
        record = self._record()
        if record.kind != "financial_window":
            raise ValueError("phase requires financial_window")
        if type(phase) is not str or phase not in PHASES:
            raise ValueError("unknown financial_window phase")
        if PHASES.index(phase) < PHASES.index(record.phase):
            raise ValueError("financial_window phase cannot move backwards")
        self._capture._records[self._index] = replace(record, phase=phase)

    def _seal(self) -> None:
        self._capture._check()
        self._open = False

    def _finish(self, error: BaseException | None) -> None:
        record = self._record()
        outcome = ("COMPLETE" if error is None else
                   "FAILED" if isinstance(error, Exception) else "CANCELLED")
        self._capture._records[self._index] = replace(
            record, outcome=outcome,
            exception_type=None if error is None else _exception_type(error))


def current_capture() -> _Capture | None:
    """Return the active owner-checked capture, without work when disabled."""
    capture = _ACTIVE.get()
    if capture is None or not capture._open:
        return None
    capture._check()
    return capture


def detach_inherited_capture_after_fork() -> bool:
    """Drop only parent-owned telemetry in a fork child, not user context."""
    capture = _ACTIVE.get()
    if capture is None or capture._pid == os.getpid():
        return False
    from .work_lineage import _BATCH, _TASK

    _ACTIVE.set(None)
    _PARENT.set(None)
    _TASK.set(None)
    _BATCH.set(None)
    return True


@contextmanager
def capture_actual_work(*, run_id: str, producer_revision: str,
                        maximum_records: int = 100_000, native_work_binding=None, lineage=False, legacy=False,
                        numba_units=False, numba_portfolio=False, reactive=False, reactive_scoring=False,
                        reactive_calendar=False, metrics=False, financial_controller=False):
    """Owner-local source scope; overflow raises before delegation, never truncates."""
    if current_capture() is not None:
        raise RuntimeError("nested actual-work captures are forbidden")
    _text(run_id, "run_id")
    _sha(producer_revision, "producer_revision")
    _limit(maximum_records)
    if type(lineage) is not bool:
        raise TypeError("lineage requires an explicit boolean")
    if type(legacy) is not bool or legacy and not lineage:
        raise TypeError("legacy requires an explicit boolean and enabled lineage")
    if type(numba_units) is not bool or numba_units and not lineage:
        raise TypeError("numba_units requires an explicit boolean and enabled lineage")
    if type(numba_portfolio) is not bool or numba_portfolio and not lineage:
        raise TypeError("numba_portfolio requires an explicit boolean and enabled lineage")
    if type(reactive) is not bool or reactive and not lineage:
        raise TypeError("reactive requires an explicit boolean and enabled lineage")
    if type(reactive_scoring) is not bool or reactive_scoring and not reactive:
        raise TypeError("reactive_scoring requires an explicit boolean and enabled reactive capture")
    if type(reactive_calendar) is not bool or reactive_calendar and not reactive_scoring:
        raise TypeError("reactive_calendar requires an explicit boolean and enabled reactive_scoring capture")
    if type(metrics) is not bool:
        raise TypeError("metrics requires an explicit boolean")
    if type(financial_controller) is not bool or financial_controller and (native_work_binding is None or not lineage):
        raise TypeError("financial_controller requires an explicit boolean, native binding and enabled lineage")
    capture = _Capture(run_id, producer_revision, maximum_records, native_work_binding, lineage, legacy,
                       numba_units, numba_portfolio, reactive, reactive_scoring, reactive_calendar, metrics, financial_controller)
    metric_context = nullcontext()
    if metrics:
        from .metric_work_source import source_metric_scope

        metric_context = source_metric_scope(capture)
    token = _ACTIVE.set(capture)
    parent_token = _PARENT.set(None)
    original = None
    try:
        with metric_context:
            yield capture
    except BaseException as error:
        original = error
        raise
    finally:
        try:
            _finalize(capture._close, original)
        finally:
            try:
                _finalize(lambda: _PARENT.reset(parent_token), original)
            finally:
                _finalize(lambda: _ACTIVE.reset(token), original)


@contextmanager
def work_span(kind: str, source: str, *, labels: tuple[Label, ...] = ()):
    """Record intent before delegation; disabled scopes simply yield None."""
    capture = current_capture()
    if capture is None:
        yield None
        return
    span = capture._start(kind, source, labels)
    token = _PARENT.set(span._index + 1)
    original = None
    try:
        yield span
    except BaseException as error:
        original = error
        raise
    finally:
        try:
            _finalize(lambda: span._finish(original), original)
        finally:
            try:
                _finalize(span._seal, original)
            finally:
                _finalize(lambda: _PARENT.reset(token), original)
