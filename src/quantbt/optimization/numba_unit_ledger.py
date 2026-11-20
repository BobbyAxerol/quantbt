"""Detached Numba/source reconciliation, never an executor or producer attestation."""
from dataclasses import asdict, dataclass, field
import json

from ..core.numba_units_work import (
    WORK_COMMITTED_FILLS, WORK_EXECUTABLE_COMPLETED, WORK_FIELDS, WORK_INTEGRITY_MASK,
    WORK_LAYOUT_VERSION, WORK_OVERFLOW_MASK, WORK_RETURNED, WORK_SIZE, WORK_SUBMITTED_COMMANDS,
)
from .numba_unit_capture import (
    NumbaUnitCaptureSnapshot, NumbaUnitRecord, SCORING_UNIT,
)
from .source_work_plan import WorkPlanSnapshotV1
from .source_work_reconciliation import claim_physical_tasks, reconcile_generation_plan
from .work_telemetry import (
    CounterEvidence, DEFINITIONS, ROLES, SOURCES, _reduce_counter_evidence, _sha, _text,
)

SCHEMA = "quantbt.actual_work.numba_unit_ledger.v1"
_OWNED = {"fills": WORK_COMMITTED_FILLS, "commands": WORK_SUBMITTED_COMMANDS,
          "scored_bars": WORK_EXECUTABLE_COMPLETED}
_TERMINAL = frozenset({"COMPLETE", "FAILED", "CANCELLED"})
_FRESH_WORDS = (WORK_LAYOUT_VERSION,) + (0,) * (WORK_SIZE - 1)


def _need(value, reason):
    if not value:
        raise ValueError("Numba unit ledger: " + reason)


def _counter(name, revision, value=None, *, status="MEASURED", reason=""):
    source = (SOURCES[name] if status == "MEASURED" else
              "missing_producer" if status == "UNAVAILABLE" else
              "execution_contract.not_applicable")
    return CounterEvidence(name, status, value, source, revision, reason)


def _missing(name, revision, reason):
    return _counter(name, revision, status="UNAVAILABLE", reason=reason)


def _na(name, revision, reason):
    return _counter(name, revision, status="NOT_APPLICABLE", reason=reason)


@dataclass(frozen=True, slots=True)
class NumbaUnitWorkUnitV1:
    unit_id: str
    kind: str
    source_span_id: int | None
    role: str | None
    task_ids: tuple[int, ...]
    request_contract: str | None
    invocation: int | None
    terminal: bool
    capture_complete: bool
    outcome: str
    counters: tuple[CounterEvidence, ...]
    reasons: tuple[str, ...] = ()
    dispatch_outcome: str | None = None
    kernel_returned: int | None = None
    raw_owner_words: tuple[int, ...] | None = None

    def __post_init__(self):
        _text(self.unit_id, "unit_id")
        _need(type(self.kind) is str and self.kind in {
            "strategy_dispatch", "numba_account", "numba_preflight", "numba_unresolved"},
            "known disjoint work-unit kind")
        _need(self.role is None or type(self.role) is str and self.role in ROLES,
              "known role or explicit unbound role")
        for value in (self.source_span_id, self.invocation):
            _need(value is None or type(value) is int and value > 0, "positive optional identity")
        _need(type(self.task_ids) is tuple and len(set(self.task_ids)) == len(self.task_ids)
              and all(type(i) is int and i > 0 for i in self.task_ids), "immutable unique task links")
        if self.request_contract is not None:
            _sha(self.request_contract, "request_contract")
        _need(type(self.terminal) is bool and type(self.capture_complete) is bool,
              "explicit work-unit completeness")
        _need(type(self.outcome) is str and self.outcome in {*_TERMINAL, "PARTIAL"}, "known outcome")
        _need(self.terminal or self.outcome == "PARTIAL", "nonterminal work is partial")
        _need(self.outcome != "PARTIAL" or not self.capture_complete, "partial work is incomplete")
        _need(type(self.counters) is tuple and len(self.counters) == len(DEFINITIONS)
              and all(type(c) is CounterEvidence for c in self.counters)
              and {c.name for c in self.counters} == set(DEFINITIONS), "six immutable counter observations")
        _need(type(self.reasons) is tuple, "immutable reasons")
        for reason in self.reasons:
            _text(reason, "unit reason")
        _need(self.dispatch_outcome is None or type(self.dispatch_outcome) is str
              and self.dispatch_outcome in {*_TERMINAL, "ACTIVE", "NOT_DISPATCHED"}, "dispatcher outcome")
        _need(self.kernel_returned is None or type(self.kernel_returned) is int
              and self.kernel_returned in (0, 1), "raw tuple-ready marker")
        _need(self.raw_owner_words is None or type(self.raw_owner_words) is tuple
              and len(self.raw_owner_words) == WORK_SIZE
              and all(type(v) is int and 0 <= v < 1 << 64 for v in self.raw_owner_words),
              "immutable original raw owner words")
        if self.kind == "strategy_dispatch":
            _need(self.source_span_id is not None and self.invocation is None
                  and self.request_contract is None and self.raw_owner_words is None,
                  "generation is not an executable request or account")
        else:
            _need(len(self.task_ids) == 1, "account unit needs one independent physical task")


@dataclass(frozen=True, slots=True)
class NumbaUnitLedgerV1:
    plan: WorkPlanSnapshotV1
    snapshot: NumbaUnitCaptureSnapshot | None
    units: tuple[NumbaUnitWorkUnitV1, ...] = field(init=False)
    expected_unit_ids: tuple[str, ...] = field(init=False)
    population_reasons: tuple[str, ...] = field(init=False)
    reasons: tuple[str, ...] = field(init=False)

    def __post_init__(self):
        units, population = _reconcile(self.plan, self.snapshot)
        expected = tuple(f"{self.plan.run_id}/generation/{s.id}" for s in self.plan.source_spans
                         if s.kind == "strategy_evaluation") + tuple(
            f"{self.plan.run_id}/task/{t.id}" for t in self.plan.logical_tasks if t.disposition == "PHYSICAL")
        _need(tuple(u.unit_id for u in units) == expected and len(set(expected)) == len(expected),
              "work units must follow the independent source/physical planner roster")
        reasons = set(population)
        if self.snapshot is None:
            reasons.add("numba_capture_missing")
        for unit in units:
            reasons.update(unit.reasons)
            if not unit.terminal or not unit.capture_complete:
                reasons.add("work_capture_incomplete:" + unit.unit_id)
        object.__setattr__(self, "units", units)
        object.__setattr__(self, "expected_unit_ids", expected)
        object.__setattr__(self, "population_reasons", population)
        object.__setattr__(self, "reasons", tuple(sorted(reasons)))

    def metadata(self) -> dict:
        records = {}
        for unit in self.units:
            owned = {"strategy_evaluations"} if unit.kind == "strategy_dispatch" else _OWNED
            records[unit.unit_id] = tuple(
                _missing(c.name, c.producer_revision, "WORK_UNIT_CAPTURE_INCOMPLETE")
                if c.name in owned and not unit.capture_complete and c.status == "MEASURED" else c
                for c in unit.counters)
        counters = _reduce_counter_evidence(enabled=True, expected_ids=self.expected_unit_ids,
            records=records, incomplete_ids=frozenset())
        if self.population_reasons:
            counters = {name: {**value, "status": "UNAVAILABLE", "value": None,
                "qualification_reasons": list(self.population_reasons)} for name, value in counters.items()}
        available = all(c["status"] != "UNAVAILABLE" for c in counters.values())
        snapshot = self.snapshot
        result = dict(schema=SCHEMA, source="quantbt.core.numba_units_work", enabled=True,
            scope="DISJOINT_SOURCE_DISPATCH_AND_NUMBA_PHYSICAL_TASK_UNITS_NOT_ALL_ROUTES",
            run_id=self.plan.run_id, producer_revision=self.plan.producer_revision,
            source_plan_schema=self.plan.schema, maximum_records=self.plan.maximum_records,
            numba_capture_schema=None if snapshot is None else snapshot.schema,
            numba_maximum_records=None if snapshot is None else snapshot.maximum_records,
            capture_closed=self.plan.capture_closed and snapshot is not None and snapshot.capture_closed,
            coverage_complete=not self.reasons and available, capture_complete=not self.reasons and available,
            counters_available=available, reasons=list(self.reasons), coverage_reasons=list(self.reasons),
            expected_unit_ids=list(self.expected_unit_ids), counters=counters,
            work_units=[asdict(u) for u in self.units],
            logical_tasks=[asdict(t) for t in self.plan.logical_tasks],
            logical_task_semantics="ORIGINAL_PLANNER_FIELDS_NOT_NUMBA_ACCOUNT_ENTRY_STATUS",
            source_spans=[asdict(s) for s in self.plan.source_spans],
            numba_records=[] if snapshot is None else [asdict(r) for r in snapshot.records],
            generation_dispatches=sum(u.kind == "strategy_dispatch" for u in self.units),
            expected_physical_tasks=sum(t.disposition == "PHYSICAL" for t in self.plan.logical_tasks),
            numba_records_received=0 if snapshot is None else len(snapshot.records),
            generation_ownership="ONE_SOURCE_DISPATCH_FIRST_CONSUMER_ROLE_ALL_CONSUMERS_RETAINED",
            scoring_unit=SCORING_UNIT,
            scoring_calendar=dict(owner_field="WORK_EXECUTABLE_COMPLETED", opening_included=False,
                liquidation_transitions_included=True, liquidation_tails_included=True,
                cross_route_equivalence="NOT_ESTABLISHED_WITH_OPENING_INCLUSIVE_ROUTES"),
            source_clock_qualification="NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION",
            financial_qualification="NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION",
            producer_attestation="REQUIRES_SEPARATE_SOURCE_AND_COMPILED_PRODUCER_QUALIFICATION",
            full_study_qualified=False, historical_timing_gates_changed=False)
        return json.loads(json.dumps(result, allow_nan=False))


def _planner_units(plan):
    tasks, sources, generations, reasons = reconcile_generation_plan(plan)
    units = []
    for generation in generations:
        counters = tuple(_counter(name, plan.producer_revision, 1) if name == "strategy_evaluations" else
            _na(name, plan.producer_revision, "OWNED_BY_NUMBA_ACCOUNT_NOT_GENERATION_DISPATCH")
            for name in DEFINITIONS)
        units.append(NumbaUnitWorkUnitV1(f"{plan.run_id}/generation/{generation.source_span_id}", "strategy_dispatch",
            generation.source_span_id, generation.role, generation.task_ids, None, None,
            generation.terminal, generation.terminal, generation.outcome, counters))
    return tasks, sources, units, reasons


def _account_counters(row, revision, preflight):
    result = []
    for name in DEFINITIONS:
        if name == "strategy_evaluations":
            counter = _na(name, revision, "OWNED_BY_DISJOINT_GENERATION_UNITS")
        elif name == "callbacks":
            counter = _na(name, revision, "NUMBA_UNITS_HAS_NO_USER_EVENT_CALLBACK_DISPATCH")
        elif name == "native_boundary_calls":
            counter = _na(name, revision, "NUMBA_JIT_ENTRY_IS_NOT_EXECUTION_FFI")
        elif preflight:
            counter = _counter(name, revision, 0)
        elif row is None or row.owner is None or row.owner_error_type is not None:
            counter = _missing(name, revision, "NUMBA_OWNER_SNAPSHOT_UNAVAILABLE")
        else:
            slot = _OWNED[name]
            value = row.owner.value(slot)
            counter = (_missing(name, revision, "NUMBA_OWNER_FIELD_UNAVAILABLE:" + WORK_FIELDS[slot])
                       if value is None else _counter(name, revision, value))
        result.append(counter)
    return tuple(result)


def _account_unit(plan, task, row):
    preflight = (row is not None and row.closed and row.dispatches == 0
        and row.dispatch_outcome == "NOT_DISPATCHED" and row.preparation_exception_type is not None
        and row.owner_error_type is None and row.raw_owner_words in (None, _FRESH_WORDS))
    terminal = row is not None and row.closed and (row.dispatch_outcome in _TERMINAL or preflight)
    complete = terminal and (preflight or row.owner is not None and row.owner_error_type is None)
    outcome = (task.outcome if preflight and task.outcome in _TERMINAL else
               row.dispatch_outcome if terminal and not preflight else "PARTIAL")
    if outcome == "PARTIAL":
        complete = False
    counters = _account_counters(row, plan.producer_revision, preflight)
    reasons = tuple(f"numba_counter_unavailable:{task.id}:{c.name}" for c in counters
                    if c.status == "UNAVAILABLE")
    if row is None:
        reasons = (*reasons, f"numba_owner_missing:{task.id}")
    elif row.owner_error_type is not None:
        reasons = (*reasons, f"numba_owner_error:{task.id}:{row.owner_error_type}")
    elif row.dispatches == 0 and row.raw_owner_words not in (None, _FRESH_WORDS):
        reasons = (*reasons, f"numba_predispatch_raw_owner_conflict:{task.id}")
    elif row.owner is not None and (
            row.owner.values[WORK_OVERFLOW_MASK] or row.owner.values[WORK_INTEGRITY_MASK]):
        reasons = (*reasons, f"numba_owner_flags_present:{task.id}")
    return NumbaUnitWorkUnitV1(f"{plan.run_id}/task/{task.id}",
        "numba_unresolved" if row is None else "numba_preflight" if preflight else "numba_account",
        None if row is None else row.parent_span_id, task.role if task.role in ROLES else None, (task.id,),
        task.request_contract if row is None else row.request_sha256,
        None if row is None else row.invocation, terminal, complete, outcome, counters, reasons,
        None if row is None else row.dispatch_outcome,
        None if row is None or row.owner is None else row.owner.value(WORK_RETURNED),
        None if row is None else row.raw_owner_words)


def _reconcile(plan, snapshot):
    _need(type(plan) is WorkPlanSnapshotV1, "typed neutral source plan required")
    _need(snapshot is None or type(snapshot) is NumbaUnitCaptureSnapshot, "typed Numba capture required")
    if snapshot is not None:
        _need((plan.run_id, plan.producer_revision) == (snapshot.run_id, snapshot.producer_revision),
              "source and capture producer identities must match")
    tasks, sources, units, reasons = _planner_units(plan)
    rows = () if snapshot is None else snapshot.records
    _need(type(rows) is tuple and all(type(r) is NumbaUnitRecord for r in rows), "immutable typed records")
    _need(len({r.invocation for r in rows}) == len(rows), "duplicate invocation ID")
    _need(tuple(r.invocation for r in rows) == tuple(range(1, len(rows) + 1)), "contiguous invocation IDs")
    if snapshot is not None and not snapshot.capture_closed:
        reasons.add("numba_capture_open")
    claimed = claim_physical_tasks(rows, tasks, sources, reasons, owner="numba")
    units.extend(_account_unit(plan, task, claimed.get(task.id)) for task in plan.logical_tasks
                 if task.disposition == "PHYSICAL")
    if not units:
        reasons.add("source_work_units_missing")
    return tuple(units), tuple(sorted(reasons))


def build_numba_unit_ledger(
    plan: WorkPlanSnapshotV1, snapshot: NumbaUnitCaptureSnapshot | None,
) -> NumbaUnitLedgerV1:
    """Join frozen source facts to the independent physical roster without running work."""
    return NumbaUnitLedgerV1(plan, snapshot)
