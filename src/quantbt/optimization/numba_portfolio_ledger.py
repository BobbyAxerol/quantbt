"""Cold portfolio/source reconciliation; not an executor or producer certificate."""
from dataclasses import asdict, dataclass, field
import json

from ..core.numba_portfolio_work import (
    EXECUTED_LEGS, FIELDS, INTEGRITY, OVERFLOW, STEP_UNIT, STEPS_COMPLETED,
    SUBMITTED_LEGS, WORK_SIZE,
)
from .numba_portfolio_capture import NumbaPortfolioCaptureSnapshot, NumbaPortfolioRecord
from .portfolio_scoring_unit import UNIT, validate_scoring_unit
from .source_work_plan import WorkPlanSnapshotV1
from .source_work_reconciliation import claim_physical_tasks, reconcile_generation_plan
from .work_telemetry import CounterEvidence, DEFINITIONS, ROLES, SOURCES, _reduce_counter_evidence, _sha, _text

SCHEMA = "quantbt.actual_work.numba_portfolio.ledger.v1"
_OWNED = {"commands": SUBMITTED_LEGS, "fills": EXECUTED_LEGS, "scored_bars": STEPS_COMPLETED}
_TERMINAL = frozenset({"COMPLETE", "FAILED", "CANCELLED"})
_MAX = (1 << 64) - 1


def _need(value, reason):
    if not value:
        raise ValueError("Numba portfolio ledger: " + reason)


def _counter(name, revision, value=None, *, status="MEASURED", reason=""):
    source = (SOURCES[name] if status == "MEASURED" else "missing_producer"
              if status == "UNAVAILABLE" else "execution_contract.not_applicable")
    return CounterEvidence(name, status, value, source, revision, reason)


def _missing(name, revision, reason):
    return _counter(name, revision, status="UNAVAILABLE", reason=reason)


def _na(name, revision, reason):
    return _counter(name, revision, status="NOT_APPLICABLE", reason=reason)


@dataclass(frozen=True, slots=True)
class NumbaPortfolioWorkUnitV1:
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
    kernel_returned: bool | None = None
    raw_owner_words: tuple[int, ...] | None = None

    def __post_init__(self):
        _text(self.unit_id, "unit_id")
        _need(type(self.kind) is str and self.kind in {"strategy_dispatch", "portfolio_account",
              "portfolio_preflight", "portfolio_unresolved"}, "known disjoint work-unit kind")
        _need(self.role is None or type(self.role) is str and self.role in ROLES, "known role or explicit unbound role")
        for value in (self.source_span_id, self.invocation):
            _need(value is None or type(value) is int and value > 0, "positive optional identity")
        _need(type(self.task_ids) is tuple and len(set(self.task_ids)) == len(self.task_ids)
              and all(type(i) is int and i > 0 for i in self.task_ids), "immutable unique task IDs")
        if self.request_contract is not None:
            _sha(self.request_contract, "request_contract")
        _need(type(self.terminal) is bool and type(self.capture_complete) is bool
              and type(self.outcome) is str and self.outcome in {*_TERMINAL, "PARTIAL"}, "explicit work disposition")
        _need((self.terminal or self.outcome == "PARTIAL") and
              (self.outcome != "PARTIAL" or not self.capture_complete), "partial work cannot claim complete capture")
        _need(type(self.counters) is tuple and len(self.counters) == len(DEFINITIONS)
              and all(type(c) is CounterEvidence for c in self.counters)
              and {c.name for c in self.counters} == set(DEFINITIONS), "six immutable counter records")
        _need(type(self.reasons) is tuple and len(set(self.reasons)) == len(self.reasons), "immutable unique reasons")
        for reason in self.reasons:
            _text(reason, "unit reason")
        _need(self.dispatch_outcome is None or type(self.dispatch_outcome) is str
              and self.dispatch_outcome in {*_TERMINAL, "ACTIVE", "NOT_DISPATCHED"}, "explicit dispatcher outcome")
        _need(self.kernel_returned is None or type(self.kernel_returned) is bool, "optional exact tuple-ready bool")
        _need(self.raw_owner_words is None or type(self.raw_owner_words) is tuple
              and len(self.raw_owner_words) == WORK_SIZE
              and all(type(v) is int and 0 <= v <= _MAX for v in self.raw_owner_words), "immutable original owner words")
        if self.kind == "strategy_dispatch":
            _need(self.source_span_id is not None and self.invocation is None
                  and self.request_contract is None and self.raw_owner_words is None, "generation is not an account")
        else:
            _need(len(self.task_ids) == 1, "one independently planned physical task required")


@dataclass(frozen=True, slots=True)
class NumbaPortfolioLedgerV1:
    plan: WorkPlanSnapshotV1
    snapshot: NumbaPortfolioCaptureSnapshot | None
    scoring_unit: str | None = field(default=None, kw_only=True)
    units: tuple[NumbaPortfolioWorkUnitV1, ...] = field(init=False)
    population_reasons: tuple[str, ...] = field(init=False)
    reasons: tuple[str, ...] = field(init=False)

    def __post_init__(self):
        validate_scoring_unit(self.scoring_unit)
        _need(UNIT == STEP_UNIT, "qualified unit must match the actual portfolio owner unit")
        _need(type(self.plan) is WorkPlanSnapshotV1, "typed original source plan required")
        _need(self.snapshot is None or type(self.snapshot) is NumbaPortfolioCaptureSnapshot, "typed portfolio capture required")
        if self.snapshot is not None:
            _need((self.plan.run_id, self.plan.producer_revision) ==
                  (self.snapshot.run_id, self.snapshot.producer_revision), "source/capture identity mismatch")
        tasks, sources, generations, population = reconcile_generation_plan(self.plan)
        if self.snapshot is None:
            population.add("portfolio_capture_missing")
        elif not self.snapshot.capture_closed:
            population.add("portfolio_capture_open")
        rows = () if self.snapshot is None else self.snapshot.records
        _need(type(rows) is tuple and all(type(r) is NumbaPortfolioRecord for r in rows), "immutable typed portfolio records")
        claimed = claim_physical_tasks(rows, tasks, sources, population, owner="numba_portfolio")
        units = [_generation_unit(self.plan, generation) for generation in generations]
        units.extend(_account_unit(self, task, claimed.get(task.id)) for task in self.plan.logical_tasks
                     if task.disposition == "PHYSICAL")
        if not units:
            population.add("source_work_units_missing")
        _need(len({u.unit_id for u in units}) == len(units), "unique disjoint work-unit IDs")
        reasons = set(population)
        for unit in units:
            reasons.update(unit.reasons)
            if not unit.terminal or not unit.capture_complete:
                reasons.add("work_capture_incomplete:" + unit.unit_id)
        object.__setattr__(self, "units", tuple(units))
        object.__setattr__(self, "population_reasons", tuple(sorted(population)))
        object.__setattr__(self, "reasons", tuple(sorted(reasons)))

    def metadata(self):
        records = {}
        for unit in self.units:
            owned = {"strategy_evaluations"} if unit.kind == "strategy_dispatch" else _OWNED
            records[unit.unit_id] = tuple(_missing(c.name, c.producer_revision, "WORK_UNIT_CAPTURE_INCOMPLETE")
                if c.name in owned and not unit.capture_complete and c.status == "MEASURED" else c
                for c in unit.counters)
        counters = _reduce_counter_evidence(enabled=True, expected_ids=tuple(u.unit_id for u in self.units),
            records=records, incomplete_ids=frozenset())
        for name, counter in counters.items():
            blocked = list(self.population_reasons)
            if counter["value"] is not None and counter["value"] > _MAX:
                blocked.append("counter_overflow:" + name)
            if blocked:
                counters[name] = {**counter, "status":"UNAVAILABLE", "value":None, "qualification_reasons":blocked}
        available = all(c["status"] != "UNAVAILABLE" for c in counters.values())
        value = dict(schema=SCHEMA if self.scoring_unit is None else "quantbt.actual_work.numba_portfolio.ledger.v2",
            enabled=True, run_id=self.plan.run_id, producer_revision=self.plan.producer_revision,
            scope="DISJOINT_GENERATION_AND_PORTFOLIO_PHYSICAL_TASK_UNITS_NOT_ALL_ROUTES",
            capture_closed=self.plan.capture_closed and self.snapshot is not None and self.snapshot.capture_closed,
            coverage_complete=not self.reasons and available, counters_available=available,
            reasons=list(self.reasons), population_reasons=list(self.population_reasons), counters=counters,
            work_units=[asdict(u) for u in self.units], logical_tasks=[asdict(t) for t in self.plan.logical_tasks],
            source_spans=[asdict(s) for s in self.plan.source_spans],
            portfolio_records=[] if self.snapshot is None else [asdict(r) for r in self.snapshot.records],
            source_plan_schema=self.plan.schema, portfolio_capture_schema=None if self.snapshot is None else self.snapshot.schema,
            scoring_unit=self.scoring_unit,
            execution_calendar=dict(owner_field="STEPS_COMPLETED", unit=STEP_UNIT, opening_included=False,
                liquidation_transitions_included=True, liquidation_tails_included=True,
                symbol_multiplier=False, external_metric_reducer_observed=False,
                cross_route_equivalence="NOT_ESTABLISHED"),
            expected_physical_tasks=sum(t.disposition == "PHYSICAL" for t in self.plan.logical_tasks),
            portfolio_records_received=0 if self.snapshot is None else len(self.snapshot.records),
            producer_attestation="REQUIRES_SEPARATE_SOURCE_AND_COMPILED_PRODUCER_QUALIFICATION",
            financial_qualification="NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION",
            full_study_qualified=False, six_counter_complete=False, historical_timing_gates_changed=False)
        return json.loads(json.dumps(value, allow_nan=False))


def _generation_unit(plan, generation):
    counters = tuple(_counter(name, plan.producer_revision, 1) if name == "strategy_evaluations"
        else _na(name, plan.producer_revision, "OWNED_BY_PORTFOLIO_ACCOUNT_NOT_GENERATION") for name in DEFINITIONS)
    return NumbaPortfolioWorkUnitV1(f"{plan.run_id}/generation/{generation.source_span_id}", "strategy_dispatch",
        generation.source_span_id, generation.role, generation.task_ids, None, None,
        generation.terminal, generation.terminal, generation.outcome, counters)


def _account_counters(row, revision, scoring_unit, preflight, complete):
    counters = []
    for name in DEFINITIONS:
        if name == "strategy_evaluations":
            counter = _na(name, revision, "OWNED_BY_DISJOINT_GENERATION_UNITS")
        elif name == "callbacks":
            counter = _na(name, revision, "NUMBA_PORTFOLIO_HAS_NO_USER_EVENT_CALLBACK_DISPATCH")
        elif name == "native_boundary_calls":
            counter = _na(name, revision, "NUMBA_JIT_ENTRY_IS_NOT_EXECUTION_FFI")
        elif name == "scored_bars" and scoring_unit is None:
            counter = _missing(name, revision, "PORTFOLIO_SCORING_UNIT_NOT_REQUESTED")
        elif not complete:
            counter = _missing(name, revision, "PORTFOLIO_OWNER_CAPTURE_INCOMPLETE")
        elif preflight:
            counter = _counter(name, revision, 0)
        else:
            slot = _OWNED[name]
            value = row.owner.value(slot)
            counter = (_missing(name, revision, "PORTFOLIO_OWNER_FIELD_UNAVAILABLE:" + FIELDS[slot])
                       if value is None else _counter(name, revision, value))
        counters.append(counter)
    return tuple(counters)


def _account_unit(ledger, task, row):
    preflight = (row is not None and row.closed and row.dispatches == 0
        and row.dispatch_outcome == "NOT_DISPATCHED" and row.preparation_exception_type is not None
        and row.owner_error_type is None and row.raw_owner_words is None)
    terminal = row is not None and row.closed and (row.dispatch_outcome in _TERMINAL or preflight)
    complete = terminal and (preflight or row.owner is not None and row.owner_error_type is None)
    outcome = (task.outcome if preflight and task.outcome in _TERMINAL else
               row.dispatch_outcome if terminal and not preflight else "PARTIAL")
    if outcome == "PARTIAL":
        complete = False
    counters = _account_counters(row, ledger.plan.producer_revision, ledger.scoring_unit, preflight, complete)
    reasons = tuple(f"portfolio_counter_unavailable:{task.id}:{c.name}" for c in counters if c.status == "UNAVAILABLE")
    if row is None:
        reasons = (*reasons, f"portfolio_owner_missing:{task.id}")
    elif row.owner_error_type is not None:
        reasons = (*reasons, f"portfolio_owner_error:{task.id}:{row.owner_error_type}")
    elif row.owner is not None and (row.owner.values[OVERFLOW] or row.owner.values[INTEGRITY]):
        reasons = (*reasons, f"portfolio_owner_flags_present:{task.id}")
    return NumbaPortfolioWorkUnitV1(f"{ledger.plan.run_id}/task/{task.id}",
        "portfolio_unresolved" if row is None else "portfolio_preflight" if preflight else "portfolio_account",
        None if row is None else row.parent_span_id, task.role if task.role in ROLES else None, (task.id,),
        task.request_contract if row is None else row.request_sha256,
        None if row is None else row.invocation, terminal, complete, outcome, counters, reasons,
        None if row is None else row.dispatch_outcome,
        None if row is None or row.owner is None else row.owner.kernel_returned,
        None if row is None else row.raw_owner_words)


def build_numba_portfolio_ledger(plan, snapshot, *, scoring_unit=None):
    return NumbaPortfolioLedgerV1(plan, snapshot, scoring_unit=scoring_unit)
