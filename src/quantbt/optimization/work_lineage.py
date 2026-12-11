"""Explicit planner/source/bridge joins, never an account or reuse authority."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, replace
import json
import weakref

from .work_capture import (CapturedSpan, CaptureCapacityError, Label, _exception_type, _finalize,
                           _labels, _sha, _text, current_capture)
from .work_telemetry import ROLES

SCHEMA = "quantbt.actual_work.lineage.v1"
_TASK: ContextVar[_TaskHandle | None] = ContextVar("actual_work_task", default=None)
_BATCH: ContextVar[_Batch | None] = ContextVar("actual_work_batch", default=None)


@dataclass(frozen=True, slots=True)
class TaskSpec:
    role: str | None
    labels: tuple[Label, ...] = ()
    generation_ids: tuple[int, ...] = ()

    def __post_init__(self):
        if self.role is not None and (type(self.role) is not str or self.role not in ROLES):
            raise ValueError("explicit work role required")
        _labels(self.labels)
        _generation_ids(self.generation_ids)


def _generation_ids(ids):
    if (type(ids) is not tuple or any(type(i) is not int or i < 1 for i in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("unique positive strategy_evaluation ID tuple required")


def _outcome(error):
    return "COMPLETE" if error is None else "FAILED" if isinstance(error, Exception) else "CANCELLED"


@dataclass(frozen=True, slots=True)
class LogicalTask:
    id: int
    role: str | None
    labels: tuple[Label, ...]
    generation_ids: tuple[int, ...]
    disposition: str = "PHYSICAL"
    outcome: str = "NOT_STARTED"
    exception_type: str | None = None
    execution_key: str | None = None
    execution_attempt_id: str | None = None
    reused_from_execution_attempt_id: str | None = None
    source_task_id: int | None = None
    financial_span_id: int | None = None
    request_contract: str | None = None
    window_outcome: str | None = None
    window_exception_type: str | None = None
    interruption_type: str | None = None
    generations_bound: bool = False
    account_entered: bool = False
    account_outcome: str | None = None
    bridge_invocations: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class FinancialWindow(CapturedSpan):
    task_id: int | None = None


@dataclass(frozen=True, slots=True)
class PhysicalAccount:
    invocation: int
    source_span_id: int | None
    task_id: int | None
    request_contract: str
    outcome: str
    exception_type: str | None
    capture_complete: bool
    capture_error_type: str | None
    cleanup_error_type: str | None


@dataclass(frozen=True, slots=True)
class LineageSnapshot:
    run_id: str
    producer_revision: str
    logical_tasks: tuple[LogicalTask, ...]
    source_spans: tuple[CapturedSpan, ...]
    physical_accounts: tuple[PhysicalAccount, ...]
    capture_closed: bool
    reasons: tuple[str, ...]
    schema: str = SCHEMA

    @property
    def coverage_complete(self):
        return not self.reasons

    @property
    def financial_windows(self):
        claims = {t.financial_span_id: t.id for t in self.logical_tasks if t.financial_span_id is not None}
        return tuple(FinancialWindow(**asdict(s), task_id=claims.get(s.id))
                     for s in self.source_spans if s.kind == "financial_window")

    def metadata(self):
        value = asdict(self)
        value["financial_windows"] = [asdict(row) for row in self.financial_windows]
        value = json.loads(json.dumps(value))
        links = {}
        for task in self.logical_tasks:
            for span_id in task.generation_ids:
                links.setdefault(span_id, []).append(task.id)
        generations = {row["id"]: row for row in value["source_spans"] if row["kind"] == "strategy_evaluation"}
        for span_id, row in generations.items():
            row["task_ids"] = links.get(span_id, [])
        value.update(coverage_complete=self.coverage_complete,
            generation_ids=list(generations), generations=list(generations.values()),
            orphan_generation_ids=[i for i, row in generations.items() if not row["task_ids"]],
            strategy_evaluations=len(generations), logical_task_count=len(self.logical_tasks),
            physical_account_count=len(self.physical_accounts), full_study_qualified=False,
            scope="SOURCE_FINANCIAL_LINEAGE_ONLY")
        return value


@dataclass(frozen=True, slots=True)
class _TaskHandle:
    _owner: WorkLineageCollector
    id: int

    def bind_generations(self, ids):
        task = self._owner._current(self.id)
        if task.generations_bound or task.financial_span_id is not None:
            raise RuntimeError("generation rebinding or binding after financial claim is forbidden")
        self._owner._generations(ids)
        self._owner._put(task, generation_ids=ids, generations_bound=True)


    def bind_request(self, sha):
        task = self._owner._current(self.id)
        if task.window_outcome != "PARTIAL" or task.request_contract is not None:
            raise RuntimeError("financial claim is closed or request is already bound")
        _sha(sha, "request_contract")
        source = self._owner._source(task.financial_span_id, "financial_window")
        if source.outcome != "PARTIAL" or source.phase != "prepare":
            raise RuntimeError("request binding requires an active preparation span")
        if source.request_contract is not None and source.request_contract != sha:
            raise ValueError("financial request identity mismatch")
        self._owner._put(task, request_contract=sha)


class _Batch:
    def __init__(self, collector, ids, positions):
        self.collector, self.ids, self.positions = collector, ids, positions
        parent = _TASK.get()
        self.parent_task_id = parent.id if parent is not None and parent._owner is collector else None
        self.open = True


class WorkLineageCollector:
    def __init__(self, capture):
        capture._check()
        self._capture = weakref.ref(capture)
        self._run_id, self._revision = capture._run_id, capture._revision
        self._maximum_records = capture._maximum_records
        self._tasks, self._attempts, self._claims, self._issues = [], {}, {}, set()
        self._sealed, self._closed = (), False

    def _check(self, live=True):
        capture = self._capture()
        if capture is None:
            raise RuntimeError("lineage capture was released")
        capture._check()
        if live and (self._closed or not capture._open):
            raise RuntimeError("lineage capture is closed")
        return capture

    def _source(self, span_id, kind):
        capture = self._check()
        if (type(span_id) is not int or not 1 <= span_id <= len(capture._records)
                or capture._records[span_id - 1].kind != kind):
            raise ValueError(f"existing {kind} source span ID required")
        return capture._records[span_id - 1]

    def _generations(self, ids):
        _generation_ids(ids)
        for span_id in ids:
            self._source(span_id, "strategy_evaluation")

    def _reserve(self, specs):
        self._check()
        if type(specs) is not tuple or any(type(spec) is not TaskSpec for spec in specs):
            raise ValueError("immutable TaskSpec tuple required")
        if len(self._tasks) + len(specs) > self._maximum_records:
            self._issues.add("capacity_exceeded")
            raise CaptureCapacityError("lineage maximum_records capacity exceeded before work")
        for spec in specs:
            self._generations(spec.generation_ids)

    def _put(self, task, **changes):
        self._tasks[task.id - 1] = replace(task, **changes)

    def _current(self, task_id):
        self._check()
        handle = _TASK.get()
        if handle is None or handle._owner is not self or handle.id != task_id:
            raise RuntimeError("logical task is not current")
        task = self._tasks[task_id - 1]
        if task.outcome != "PARTIAL":
            raise RuntimeError("logical task is closed")
        return task

    def _register(self, spec, **changes):
        task = LogicalTask(len(self._tasks) + 1, spec.role, spec.labels,
                           spec.generation_ids, generations_bound=bool(spec.generation_ids))
        task = replace(task, **changes)
        self._tasks.append(task)
        return task.id

    def _plan(self, specs, positions, aliases, lookup):
        self._reserve(specs)
        if (type(positions) is not tuple or any(type(p) is not int or not 0 <= p < len(specs)
                for p in positions) or len(set(positions)) != len(positions)):
            raise ValueError("ordered unique physical position tuple required")
        physical, base, rows = set(positions), len(self._tasks), []
        if lookup is None:
            aliases = dict(aliases)
            if (any(type(p) is not int or type(target) is not int or not 0 <= target < p < len(specs)
                    or target not in physical or p in physical for p, target in aliases.items())
                    or physical | aliases.keys() != set(range(len(specs)))):
                raise ValueError("aliases must target earlier physical tasks and cover only nonphysical tasks")
            rows = [dict(disposition="ALIAS", outcome="REUSED", source_task_id=base + aliases[p] + 1)
                    if p in aliases else {} for p in range(len(specs))]
        else:
            if aliases or len(lookup.keys) != len(specs) or len(lookup.attempt_rows) != len(specs):
                raise ValueError("lookup requires matching rows and no aliases")
            attempts = set()
            for p in range(len(specs)):
                key, row = lookup.keys[p], lookup.attempt_rows[p]
                attempt, reused = row["execution_attempt_id"], row["reused_from_execution_attempt_id"]
                for name, value in (("execution_key", key), ("execution_attempt_id", attempt),
                                    ("reused_from_execution_attempt_id", reused)):
                    if value is not None:
                        _text(value, name)
                if (attempt is None or attempt in self._attempts or attempt in attempts
                        or p in physical and reused is not None):
                    raise ValueError("unique attempt IDs and consistent physical reuse references required")
                attempts.add(attempt)
                rows.append(dict(execution_key=key, execution_attempt_id=attempt,
                    reused_from_execution_attempt_id=reused, source_task_id=self._attempts.get(reused),
                    **({} if p in physical else dict(disposition="CACHE_HIT", outcome="REUSED"))))
        ids = tuple(self._register(spec, **row) for spec, row in zip(specs, rows, strict=True))
        for task_id in ids:
            task = self._tasks[task_id - 1]
            if task.execution_attempt_id is not None:
                self._attempts[task.execution_attempt_id] = task_id
        return _Batch(self, ids, positions)

    def close(self):
        self._check(False)
        if not self._closed:
            self._sealed, self._closed = tuple(self._tasks), True
            self._issues = frozenset(self._issues)
            self._tasks.clear()
            self._attempts.clear()
            self._claims.clear()
        if _TASK.get() is not None and _TASK.get()._owner is self:
            _TASK.set(None)
        batch = _BATCH.get()
        if batch is not None and batch.collector is self:
            batch.open = False
            _BATCH.set(None)

    def snapshot(self, source_snapshot, financial_snapshot):
        capture = self._check(False)
        tasks = self._sealed if self._closed else tuple(self._tasks)
        reasons = set(self._issues)
        closed = self._closed and not capture._open
        if not closed:
            reasons.add("capture_open")
        # Copy into the source owner's frozen schema, including cold immutable doubles.
        spans = () if source_snapshot is None else tuple(CapturedSpan(s.id, s.parent_id,
            s.kind, s.source, s.labels, s.request_contract, s.phase, s.outcome, s.exception_type)
            for s in source_snapshot.records)
        sources = {s.id: s for s in spans}
        if not sources:
            reasons.add("source_spans_missing")
        for name, snapshot in (("source", source_snapshot), ("financial", financial_snapshot)):
            if snapshot is not None and (snapshot.run_id, snapshot.producer_revision) != (self._run_id, self._revision):
                reasons.add(f"{name}_identity_mismatch")
        if financial_snapshot is None or getattr(financial_snapshot, "binding", None) is None:
            reasons.add("financial_binding_missing")
        if financial_snapshot is not None and getattr(financial_snapshot, "identity_status", None) != "VERIFIED_CLOSED":
            reasons.add("financial_capture_incomplete")
        claims = {t.financial_span_id: t.id for t in tasks if t.financial_span_id is not None}
        accounts, by_span = [], {}
        for row in (() if financial_snapshot is None else financial_snapshot.records):
            source, task_id = sources.get(row.source_span_id), claims.get(row.source_span_id)
            if task_id is None or source is None or source.kind != "financial_window":
                reasons.add(f"unmatched_bridge:{row.invocation}")
                task_id = None
            account = PhysicalAccount(row.invocation, row.source_span_id, task_id,
                row.request_contract, row.outcome, row.exception_type, row.capture_complete is True,
                getattr(row, "capture_error_type", None), getattr(row, "cleanup_error_type", None))
            accounts.append(account)
            by_span.setdefault(row.source_span_id, []).append(account)
            if not account.capture_complete or account.outcome == "PARTIAL":
                reasons.add(f"bridge_capture_incomplete:{row.invocation}")
        joined = []
        for task in tasks:
            if task.role is None:
                reasons.add(f"unbound_role:{task.id}")
            if task.outcome in ("NOT_STARTED", "PARTIAL"):
                reasons.add(f"task_{task.outcome.lower()}:{task.id}")
            if any(i not in sources or sources[i].kind != "strategy_evaluation" for i in task.generation_ids):
                reasons.add(f"generation_source_missing:{task.id}")
            if task.disposition != "PHYSICAL":
                origin = None if task.source_task_id is None else tasks[task.source_task_id - 1]
                if (origin is None or origin.disposition != "PHYSICAL" or origin.outcome != "COMPLETE"
                        or task.disposition == "CACHE_HIT" and (task.execution_key is None
                            or task.execution_key != origin.execution_key)):
                    reasons.add(f"unresolved_{task.disposition.lower()}:{task.id}")
                joined.append(task)
                continue
            source, rows = sources.get(task.financial_span_id), by_span.get(task.financial_span_id, [])
            prebuilt = (task.role == "selected_replay" and dict(task.labels).get("generation_contract")
                        == "prebuilt_financial_window_no_strategy_dispatch_v1")
            if not task.generation_ids and not prebuilt:
                reasons.add(f"generation_link_missing:{task.id}")
            if source is None or source.kind != "financial_window":
                reasons.add(f"financial_span_missing:{task.id}")
            else:
                if source.request_contract != task.request_contract:
                    reasons.add(f"request_mismatch:{task.id}")
                before_account = (source.phase == "prepare"
                                  and source.outcome in ("FAILED", "CANCELLED"))
                if not rows and not before_account:
                    reasons.add(f"bridge_missing:{task.id}")
            if len(rows) > 1:
                reasons.add(f"duplicate_bridge:{task.id}")
            if any(row.request_contract != task.request_contract for row in rows):
                reasons.add(f"bridge_request_mismatch:{task.id}")
            if task.window_outcome == "PARTIAL":
                reasons.add(f"financial_scope_partial:{task.id}")
            joined.append(replace(task, account_entered=bool(rows),
                account_outcome=rows[0].outcome if len(rows) == 1 else None,
                bridge_invocations=tuple(row.invocation for row in rows)))
        for source in sources.values():
            if source.outcome == "PARTIAL":
                reasons.add(f"source_partial:{source.id}")
            if source.kind == "financial_window" and source.id not in claims:
                reasons.add(f"unclaimed_financial_span:{source.id}")
        return LineageSnapshot(self._run_id, self._revision, tuple(joined), spans,
            tuple(accounts), closed, tuple(sorted(reasons)))

    def plan_snapshot(self, source_snapshot):
        """Keep the independent planner roster without fabricating a financial join."""
        from .source_work_plan import WorkPlanSnapshotV1
        from .work_capture import CaptureSnapshot
        capture = self._check(False)
        if type(source_snapshot) is not CaptureSnapshot:
            raise TypeError("typed source capture snapshot required")
        tasks = self._sealed if self._closed else tuple(self._tasks)
        reasons = set(self._issues)
        closed = self._closed and not capture._open
        if not closed: reasons.add("capture_open")
        if (source_snapshot.run_id, source_snapshot.producer_revision) != (self._run_id, self._revision):
            reasons.add("source_identity_mismatch")
        if tasks and not source_snapshot.records: reasons.add("source_spans_missing")
        for source in source_snapshot.records:
            if source.outcome == "PARTIAL": reasons.add(f"source_partial:{source.id}")
        return WorkPlanSnapshotV1(self._run_id, self._revision, tuple(tasks), source_snapshot.records,
            closed, tuple(sorted(reasons)), self._maximum_records)


def owner():
    capture = current_capture()
    return None if capture is None else capture._lineage


def active_task_ids():
    """Read existing planner IDs without starting accounts or mutating tasks."""
    collector = owner()
    if collector is None: return ()
    collector._check()
    current, batch = _TASK.get(), _BATCH.get()
    if batch is not None and batch.collector is collector and batch.open:
        if current is None or current._owner is collector and current.id == batch.parent_task_id:
            return tuple(batch.ids[p] for p in batch.positions)
    if current is not None and current._owner is collector:
        return (collector._current(current.id).id,)
    return ()


def current_task_handle():
    """Return only the current live handle owned by this source capture."""
    collector = owner()
    current = _TASK.get()
    if collector is None or current is None or current._owner is not collector:
        return None
    collector._current(current.id)
    return current


def observe_prepared_score_batch(delegate, entries):
    """Seal this planned batch once, using the existing ordered native bridge."""
    collector, batch = owner(), _BATCH.get()
    if collector is None or batch is None or batch.collector is not collector:
        return delegate(entries)
    task_ids = active_task_ids()
    if task_ids != tuple(batch.ids[p] for p in batch.positions) or len(entries) != len(task_ids):
        return delegate(entries)
    legacy = collector._check()._legacy_work
    first_record = 0 if legacy is None else len(legacy.records)
    try:
        metrics = delegate(entries)
    except BaseException as error:
        _finalize(lambda: _publish_prepared_score_batch(collector, task_ids, legacy, first_record, error), error)
        raise
    if metrics is not None:
        # The planner remains responsible for rejecting a short metric result.
        error = None if len(metrics) == len(task_ids) else RuntimeError("incomplete prepared score return")
        _finalize(lambda: _publish_prepared_score_batch(collector, task_ids, legacy, first_record, error), error)
    return metrics


def _publish_prepared_score_batch(collector, task_ids, legacy, first_record, error):
    observed = () if legacy is None else tuple(legacy.records[first_record:])
    if observed and (len(observed) != 1 or observed[0].task_ids != task_ids
                     or observed[0].request.route != "rust_prepared_batch" or not observed[0].closed):
        raise ValueError("prepared score batch must match one closed native bridge invocation")
    tasks = tuple(collector._tasks[task_id - 1] for task_id in task_ids)
    if any(task.outcome != "NOT_STARTED" for task in tasks):
        raise RuntimeError("prepared score batch cannot republish task outcomes")
    bridge = observed[0] if observed else None
    if error is None:
        for task in tasks:
            collector._put(task, outcome="COMPLETE")
    elif bridge is not None:
        interruption = _exception_type(error)
        if bridge.execution_crossings == 0:
            for task in tasks:
                collector._put(task, outcome=_outcome(error), exception_type=interruption)
            return
        native_rows = bridge.native_work.rows if bridge.native_work is not None else (None,) * len(tasks)
        for task, row in zip(tasks, native_rows, strict=True):
            # A dispatched row can have observable native work without having
            # returned a score to WFO. Leave its numerical work to the bridge.
            outcome = "PARTIAL"
            if row is not None and row.received and row.capture_status != "INVALID":
                if row.outcome == "QUEUED_CANCELED":
                    outcome = "CANCELLED"
                elif row.native_status == "FAILED":
                    outcome = "FAILED"
            collector._put(task, outcome=outcome, interruption_type=interruption,
                           exception_type=interruption if outcome != "PARTIAL" else None)


@contextmanager
def _finishing(finish, reset=lambda: None):
    original = None
    try:
        yield
    except BaseException as error:
        original = error
        raise
    finally:
        try:
            _finalize(lambda: finish(original), original)
        finally:
            _finalize(reset, original)


@contextmanager
def _running(collector, task_id):
    collector._check()
    task = collector._tasks[task_id - 1]
    if task.outcome != "NOT_STARTED":
        raise RuntimeError("physical task can start only once")
    collector._put(task, outcome="PARTIAL")
    handle = _TaskHandle(collector, task_id)
    token = _TASK.set(handle)
    def finish(error):
        collector._put(collector._current(task_id), outcome=_outcome(error),
                       exception_type=None if error is None else _exception_type(error))
    with _finishing(finish, lambda: _TASK.reset(token)):
        yield handle


@contextmanager
def task_scope(role, *, labels=(), generation_ids=()):
    collector = owner()
    if collector is None:
        yield None
        return
    spec = TaskSpec(role, labels, generation_ids)
    collector._reserve((spec,))
    with _running(collector, collector._register(spec)) as handle:
        yield handle


@contextmanager
def batch_scope(specs, physical_positions, aliases, lookup=None):
    collector = owner()
    if collector is None:
        yield None
        return
    batch = collector._plan(specs, physical_positions, aliases, lookup)
    del specs, physical_positions, aliases, lookup
    token = _BATCH.set(batch)
    def finish(error):
        collector._check()
        batch.open = False
        if error is not None:
            for p in batch.positions:
                task = collector._tasks[batch.ids[p] - 1]
                if task.outcome == "NOT_STARTED":
                    collector._put(task, interruption_type=_exception_type(error))
    with _finishing(finish, lambda: _BATCH.reset(token)):
        yield batch.ids


@contextmanager
def physical_task(ordinal, *, allow_unplanned=False):
    collector = owner()
    if collector is None:
        yield None
        return
    batch = _BATCH.get()
    if batch is None and allow_unplanned is True:
        yield None
        return
    if batch is None or batch.collector is not collector or not batch.open:
        raise RuntimeError("physical task requires an active batch")
    if type(ordinal) is not int or not 0 <= ordinal < len(batch.positions):
        raise ValueError("physical ordinal outside ordered positions")
    if ordinal and collector._tasks[batch.ids[batch.positions[ordinal - 1]] - 1].outcome != "COMPLETE":
        raise RuntimeError("physical tasks must start in planner order")
    with _running(collector, batch.ids[batch.positions[ordinal]]) as handle:
        yield handle


@contextmanager
def physical_batch():
    """Enter one shared dispatch without inventing serial participant calls."""
    collector = owner()
    if collector is None:
        yield ()
        return
    collector._check()
    batch = _BATCH.get()
    current = _TASK.get()
    if (batch is None or batch.collector is not collector or not batch.open
            or current is not None and (current._owner is not collector or current.id != batch.parent_task_id)):
        raise RuntimeError("shared dispatch requires its active original batch")
    ids = tuple(batch.ids[p] for p in batch.positions)
    if not ids or any(collector._tasks[i - 1].outcome != "NOT_STARTED" for i in ids):
        raise RuntimeError("shared physical participants can start only once")
    for task_id in ids:
        collector._put(collector._tasks[task_id - 1], outcome="PARTIAL")

    def finish(error):
        collector._check()
        for task_id in ids:
            task = collector._tasks[task_id - 1]
            if task.outcome != "PARTIAL":
                raise RuntimeError("shared physical participant changed while dispatch was live")
            collector._put(task, outcome=_outcome(error),
                exception_type=None if error is None else _exception_type(error))

    with _finishing(finish):
        yield ids


def reused_tasks(origins):
    """Reserve source-local reuse relations atomically, without execution."""
    collector = owner()
    if collector is None:
        return ()
    collector._check()
    if type(origins) is not tuple:
        raise TypeError("immutable original reuse roster required")
    specs = []
    for row in origins:
        if type(row) is not tuple or len(row) != 3:
            raise ValueError("source task, role and labels required for each reuse")
        source_task_id, role, labels = row
        if type(source_task_id) is not int or not 1 <= source_task_id <= len(collector._tasks):
            raise ValueError("existing capture-local source task required for reuse")
        source = collector._tasks[source_task_id - 1]
        if source.disposition != "PHYSICAL" or source.outcome != "COMPLETE":
            raise ValueError("reuse requires a completed original source evaluation")
        specs.append(TaskSpec(role, labels, source.generation_ids))
    collector._reserve(tuple(specs))
    return tuple(collector._register(spec, disposition="CACHE_HIT", outcome="REUSED", source_task_id=row[0])
                 for spec, row in zip(specs, origins, strict=True))


@contextmanager
def account_scope(span_id):
    collector = owner()
    if collector is None:
        yield None
        return
    current = _TASK.get()
    if current is None:
        with task_scope(None):
            with account_scope(span_id) as handle:
                yield handle
        return
    task = collector._current(current.id)
    source = collector._source(span_id, "financial_window")
    if (task.financial_span_id is not None or span_id in collector._claims
            or source.outcome != "PARTIAL" or source.phase != "prepare"
            or source.request_contract is not None):
        raise RuntimeError("financial span/task already claimed or source span closed")
    collector._claims[span_id] = task.id
    collector._put(task, financial_span_id=span_id, window_outcome="PARTIAL")
    def finish(error):
        collector._put(collector._current(task.id), window_outcome=_outcome(error),
            window_exception_type=None if error is None else _exception_type(error))
    with _finishing(finish):
        yield _TaskHandle(collector, task.id)
