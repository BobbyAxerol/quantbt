"""Cold source/legacy reconciliation, not producer or financial qualification.

Generation dispatches, Python execution crossings and native input rows are
disjoint populations. No account, metric, array or live native owner is read.
"""
from dataclasses import asdict, dataclass, field
import json

from .legacy_native_work import ROUTE_UNITS, SCORING_UNIT
from .legacy_work_capture import LegacyCaptureSnapshot
from .source_work_plan import WorkPlanSnapshotV1
from .work_capture import _text
from .work_telemetry import (
    CounterEvidence, DEFINITIONS, ROLES, SOURCES, _reduce_counter_evidence,
)

SCHEMA = "quantbt.actual_work.legacy_ledger.v1"
_NATIVE = frozenset({"fills", "commands", "scored_bars"})
_KINDS = frozenset({"strategy_dispatch", "legacy_bridge", "legacy_preflight",
                    "native_row", "legacy_unresolved"})
_TARGETS = frozenset({"DIRECT_TARGET", "SHARED_PORTFOLIO_TARGET"})
_U64_MAX = (1 << 64) - 1


def _need(value, reason):
    if not value:
        raise ValueError("legacy work ledger: " + reason)


def _counter(name, revision, value=None, *, status="MEASURED", reason=""):
    source = (SOURCES[name] if status == "MEASURED" else
              "missing_producer" if status == "UNAVAILABLE" else
              "execution_contract.not_applicable")
    return CounterEvidence(name, status, value, source, revision, reason)


def _na(name, revision, reason):
    return _counter(name, revision, status="NOT_APPLICABLE", reason=reason)


def _missing(name, revision, reason):
    return _counter(name, revision, status="UNAVAILABLE", reason=reason)


@dataclass(frozen=True, slots=True)
class LegacyWorkUnitV1:
    unit_id: str
    kind: str
    source_span_id: int | None
    role: str | None
    task_ids: tuple[int, ...]
    bridge_invocation: int | None
    native_call_id: int | None
    input_ordinal: int | None
    terminal: bool
    capture_complete: bool
    outcome: str
    counters: tuple[CounterEvidence, ...]
    reasons: tuple[str, ...] = ()
    scoring_unit: str | None = None

    def __post_init__(self):
        _text(self.unit_id, "unit_id")
        _need(type(self.kind) is str and self.kind in _KINDS, "known unit kind")
        _need(self.role is None or type(self.role) is str and self.role in ROLES,
              "known role or explicit unbound role")
        for name in ("source_span_id", "bridge_invocation", "native_call_id", "input_ordinal"):
            value = getattr(self, name)
            _need(value is None or type(value) is int and value >= (0 if name == "input_ordinal" else 1),
                  "strict optional unit identity")
        _need(type(self.task_ids) is tuple and all(type(i) is int and i > 0 for i in self.task_ids)
              and len(set(self.task_ids)) == len(self.task_ids), "immutable unique consumers")
        _need(type(self.terminal) is bool and type(self.capture_complete) is bool,
              "explicit unit completeness")
        _need(type(self.outcome) is str and self.outcome in {"COMPLETE", "FAILED", "CANCELLED", "PARTIAL"},
              "known unit outcome")
        _need(self.terminal or self.outcome == "PARTIAL", "nonterminal unit must be partial")
        _need(self.outcome != "PARTIAL" or not self.capture_complete, "partial capture is incomplete")
        _need(type(self.counters) is tuple and len(self.counters) == len(DEFINITIONS)
              and all(type(c) is CounterEvidence for c in self.counters)
              and {c.name for c in self.counters} == set(DEFINITIONS), "six typed immutable counters")
        _need(type(self.reasons) is tuple, "immutable unit reasons")
        for reason in self.reasons:
            _text(reason, "unit reason")
        _need(self.scoring_unit is None or self.scoring_unit in ROUTE_UNITS.values(),
              "known scoring unit")
        _need(self.scoring_unit is None or self.kind == "native_row", "native unit authority")
        if self.kind == "strategy_dispatch":
            _need(self.source_span_id is not None and self.bridge_invocation is None
                  and self.native_call_id is None and self.input_ordinal is None,
                  "generation is not a native row")
        if self.kind == "native_row":
            _need(self.bridge_invocation is not None and self.input_ordinal is not None,
                  "native row requires its bridge and input ordinal")


@dataclass(frozen=True, slots=True)
class LegacyWorkLedgerV1:
    plan: WorkPlanSnapshotV1
    legacy: LegacyCaptureSnapshot | None
    units: tuple[LegacyWorkUnitV1, ...] = field(init=False)
    reasons: tuple[str, ...] = field(init=False)
    population_reasons: tuple[str, ...] = field(init=False)

    def __post_init__(self):
        units, population = _reconcile(self.plan, self.legacy)
        _need(len({u.unit_id for u in units}) == len(units), "unique disjoint unit IDs")
        reasons = set(population)
        for unit in units:
            if not unit.terminal or not unit.capture_complete:
                reasons.add("work_capture_incomplete:" + unit.unit_id)
            reasons.update(unit.reasons)
        object.__setattr__(self, "units", units)
        object.__setattr__(self, "population_reasons", population)
        object.__setattr__(self, "reasons", tuple(sorted(reasons)))

    def metadata(self):
        # Retain measured prefixes in units, but never reduce a prefix as a total.
        records = {}
        for unit in self.units:
            owned = (_NATIVE if unit.kind == "native_row" else
                     {"strategy_evaluations"} if unit.kind == "strategy_dispatch" else
                     {"native_boundary_calls"})
            records[unit.unit_id] = tuple(
                _missing(c.name, c.producer_revision, "WORK_UNIT_CAPTURE_INCOMPLETE")
                if c.name in owned and not unit.capture_complete and c.status == "MEASURED" else c
                for c in unit.counters)
        counters = _reduce_counter_evidence(enabled=True, expected_ids=tuple(records),
            records=records, incomplete_ids=frozenset())
        scoring_units = sorted({u.scoring_unit for u in self.units if u.scoring_unit is not None})
        unit_reasons = []
        if len(scoring_units) > 1:
            unit_reasons.append("incompatible_scoring_units")
            counters["scored_bars"] = {**counters["scored_bars"], "status": "UNAVAILABLE",
                "value": None, "qualification_reasons": unit_reasons}
        for name, value in counters.items():
            blocked = list(self.population_reasons)
            if value["value"] is not None and value["value"] > _U64_MAX:
                blocked.append("counter_overflow:" + name)
            if blocked:
                counters[name] = {**value, "status": "UNAVAILABLE", "value": None,
                                  "qualification_reasons": blocked}
        overflow = tuple("counter_overflow:" + name for name, value in counters.items()
                         if "counter_overflow:" + name in value.get("qualification_reasons", ()))
        reasons = sorted(set((*self.reasons, *overflow, *unit_reasons)))
        available = all(c["status"] != "UNAVAILABLE" for c in counters.values())
        legacy = self.legacy
        result = dict(schema=SCHEMA, enabled=True,
            scope="DISJOINT_SOURCE_BRIDGE_AND_NATIVE_INPUT_UNITS_NOT_ACCOUNT_OR_TRIAL_COUNTS",
            run_id=self.plan.run_id, producer_revision=self.plan.producer_revision,
            source_plan_schema=self.plan.schema,
            maximum_records=self.plan.maximum_records,
            legacy_capture_schema=None if legacy is None else legacy.schema,
            legacy_maximum_records=None if legacy is None else legacy.maximum_records,
            legacy_producer_revision=None if legacy is None else legacy.producer_revision,
            producer_attestation="REQUIRES_SEPARATE_SOURCE_AND_ARTIFACT_QUALIFICATION",
            native_producer_revision="NOT_ATTESTED_BY_DETACHED_LEGACY_SCHEMA",
            source_clock_qualification="NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION",
            financial_qualification="NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION",
            full_study_qualified=False, counters_available=available,
            capture_complete=not reasons and available, coverage_complete=not reasons and available,
            capture_closed=self.plan.capture_closed and legacy is not None and legacy.capture_closed,
            reasons=reasons, coverage_reasons=reasons, counters=counters,
            work_units=[asdict(u) for u in self.units],
            logical_tasks=[asdict(t) for t in self.plan.logical_tasks],
            logical_task_semantics="ORIGINAL_PLANNER_FIELDS_NOT_LEGACY_ACCOUNT_ENTRY_STATUS",
            source_spans=[asdict(s) for s in self.plan.source_spans],
            legacy_records=[] if legacy is None else [asdict(r) for r in legacy.records],
            generation_dispatches=sum(u.kind == "strategy_dispatch" for u in self.units),
            legacy_bridge_records=0 if legacy is None else len(legacy.records),
            native_invocations=None if legacy is None else sum(r.execution_crossings for r in legacy.records),
            native_invocations_scope="CAPTURED_EXECUTION_CROSSINGS_NOT_ACCOUNT_STARTS",
            native_input_rows=sum(u.kind == "native_row" and u.native_call_id is not None for u in self.units),
            native_input_rows_scope="DETACHED_NATIVE_INPUT_SLOTS_NOT_EXECUTED_ACCOUNT_COUNT",
            generation_ownership="ONE_SOURCE_DISPATCH_FIRST_CONSUMER_ROLE_ALL_CONSUMERS_RETAINED",
            scoring_unit=scoring_units[0] if len(scoring_units) == 1 else None if scoring_units else SCORING_UNIT,
            scoring_units=scoring_units, historical_timing_gates_changed=False)
        return json.loads(json.dumps(result, allow_nan=False))


def _role(tasks, ids):
    return next((tasks[i].role for i in ids if i in tasks and tasks[i].role in ROLES), None)


def _native_counters(row, revision):
    qualified = (row is not None and row.received and row.route in ROUTE_UNITS
        and row.capture_status != "INVALID" and (
            row.progress_valid is True and row.scoring_unit == ROUTE_UNITS[row.route]
            or row.outcome == "QUEUED_CANCELED" and row.capture_complete))
    result = []
    for name in DEFINITIONS:
        if name == "strategy_evaluations":
            counter = _na(name, revision, "OWNED_BY_DISJOINT_GENERATION_UNITS")
        elif name == "callbacks":
            counter = _na(name, revision, "TARGET_ROUTES_HAVE_NO_USER_EVENT_CALLBACK_DISPATCH"
                          if row is None or row.route in _TARGETS else
                          "NATIVE_REQUEST_OWNER_HAS_NO_USER_EVENT_CALLBACK_DISPATCH")
        elif name == "native_boundary_calls":
            counter = _na(name, revision, "OWNED_BY_ONCE_ONLY_LEGACY_BRIDGE_UNIT")
        else:
            value = None if not qualified else getattr(row, name)
            counter = (_missing(name, revision, "QUALIFIED_NATIVE_OWNER_COUNTER_UNAVAILABLE")
                       if value is None else _counter(name, revision, value))
        result.append(counter)
    return tuple(result)


def _reconcile(plan, legacy):
    _need(type(plan) is WorkPlanSnapshotV1, "typed neutral source plan required")
    _need(legacy is None or type(legacy) is LegacyCaptureSnapshot, "typed legacy snapshot required")
    if legacy is not None:
        _need((plan.run_id, plan.producer_revision) == (legacy.run_id, legacy.producer_revision),
              "source and legacy producer identities must match")
    tasks = {task.id: task for task in plan.logical_tasks}
    sources = {span.id: span for span in plan.source_spans}
    reasons = set(plan.reasons)
    if not plan.capture_closed:
        reasons.add("source_capture_open")
    if legacy is None:
        reasons.add("legacy_capture_missing")
    elif not legacy.capture_closed:
        reasons.add("legacy_capture_open")
    consumers, linked, units = {}, {}, []
    revision = plan.producer_revision
    for task in plan.logical_tasks:
        if task.role not in ROLES:
            reasons.add(f"task_role_unbound:{task.id}")
        if task.outcome in {"NOT_STARTED", "PARTIAL"}:
            reasons.add(f"task_{task.outcome.lower()}:{task.id}")
        if (task.financial_span_id is not None or task.request_contract is not None
                or task.window_outcome is not None or task.account_entered or task.account_outcome is not None):
            reasons.add(f"unsupported_financial_owner_scope:{task.id}")
        for generation in task.generation_ids:
            consumers.setdefault(generation, []).append(task.id)
            if generation not in sources or sources[generation].kind != "strategy_evaluation":
                reasons.add(f"generation_source_missing:{task.id}:{generation}")
        if task.disposition == "PHYSICAL":
            if not task.generation_ids or not task.generations_bound:
                reasons.add(f"generation_binding_missing:{task.id}")
            if task.outcome == "REUSED" or task.source_task_id is not None:
                reasons.add(f"physical_task_disposition_mismatch:{task.id}")
        else:
            origin = tasks.get(task.source_task_id)
            if (origin is None or origin.id >= task.id or origin.disposition != "PHYSICAL"
                    or origin.outcome != "COMPLETE" or task.outcome != "REUSED"
                    or task.disposition == "CACHE_HIT" and (task.execution_key is None
                        or task.execution_key != origin.execution_key or origin.execution_attempt_id is None
                        or task.reused_from_execution_attempt_id != origin.execution_attempt_id)):
                reasons.add(f"unresolved_{task.disposition.lower()}:{task.id}")
    for source in plan.source_spans:
        if source.kind != "strategy_evaluation":
            reasons.add(f"unsupported_source_owner_scope:{source.id}:{source.kind}")
            continue
        ids = tuple(consumers.get(source.id, ()))
        # This explicit feasibility failure never returned an input for scoring.
        # Keep its failed dispatch, without inventing a consumer or account.
        pre_task_rejection = (source.outcome == "FAILED" and source.exception_type
                              == "quantbt.core.wfo_failures.NonPositiveExecutionPrice")
        if not ids and not pre_task_rejection:
            reasons.add(f"generation_consumers_missing:{source.id}")
        complete = source.outcome != "PARTIAL"
        counters = tuple(_counter(name, revision, 1) if name == "strategy_evaluations" else
            _na(name, revision, "OWNED_BY_LEGACY_EXECUTION_NOT_GENERATION_DISPATCH") for name in DEFINITIONS)
        units.append(LegacyWorkUnitV1(f"{plan.run_id}/generation/{source.id}", "strategy_dispatch",
            source.id, _role(tasks, ids), ids, None, None, None, complete, complete,
            source.outcome, counters))
    for bridge in (() if legacy is None else legacy.records):
        ids = bridge.task_ids
        count = len(bridge.request.request_signatures)
        if len(ids) != count:
            reasons.add(f"task_row_alignment_mismatch:{bridge.invocation}")
        for task_id in ids:
            linked.setdefault(task_id, []).append(bridge.invocation)
            task = tasks.get(task_id)
            if task is None:
                reasons.add(f"foreign_bridge_task:{bridge.invocation}:{task_id}")
            elif task.disposition != "PHYSICAL":
                reasons.add(f"nonphysical_bridge_task:{bridge.invocation}:{task_id}")
            elif task.outcome == "COMPLETE" and (bridge.execution_outcome in {"FAILED", "CANCELLED"}
                    or bridge.pre_execution_exception_type is not None
                    or bridge.post_execution_exception_type is not None):
                reasons.add(f"task_bridge_outcome_mismatch:{task_id}")
        preflight = (bridge.closed and bridge.execution_crossings == 0
                     and bridge.pre_execution_exception_type is not None)
        terminal = bridge.closed and bridge.execution_outcome != "PARTIAL"
        preflight_outcomes = {tasks[i].outcome for i in ids if i in tasks}
        if preflight and preflight_outcomes in ({"FAILED"}, {"CANCELLED"}) and len(ids) == count:
            outcome = next(iter(preflight_outcomes))
        elif preflight:
            outcome, terminal = "PARTIAL", False
        else:
            outcome = "PARTIAL" if not terminal else bridge.execution_outcome
        if outcome == "NOT_DISPATCHED":
            outcome = "PARTIAL"
            terminal = False
        notes = tuple(v for v in (bridge.capture_error_type, bridge.native_work_unavailable_reason,
                                  bridge.native_work_error_type) if v is not None)
        counters = tuple(_counter(name, revision, bridge.execution_crossings)
            if name == "native_boundary_calls" else _na(name, revision,
                "NO_ACCOUNT_CROSSING_BEFORE_EXPLICIT_PRE_EXECUTION_FAILURE" if preflight else
                "TARGET_ROUTES_HAVE_NO_USER_EVENT_CALLBACK_DISPATCH" if name == "callbacks" else
                "OWNED_BY_DISJOINT_GENERATION_OR_NATIVE_ROW_UNITS") for name in DEFINITIONS)
        units.append(LegacyWorkUnitV1(f"{plan.run_id}/bridge/{bridge.invocation}",
            "legacy_preflight" if preflight else "legacy_bridge", None, _role(tasks, ids), ids,
            bridge.invocation, None, None, terminal, terminal and bridge.capture_error_type is None,
            outcome, counters, notes))
        if preflight:
            continue
        batch = bridge.native_work
        if batch is not None and bridge.request.route == "rust_prepared_batch":
            owners = {(row.runtime_id, row.runtime_generation) for row in batch.rows}
            if len(owners) != 1:
                reasons.add(f"prepared_runtime_owner_mismatch:{bridge.invocation}")
        if batch is not None and not batch.capture_complete:
            # A batch-wide invalidity blocks row completeness even for a known prefix.
            notes = (*notes, "native_batch_" + batch.capture_status.lower() + f":{bridge.invocation}")
        for ordinal in range(count):
            row = None if batch is None else batch.rows[ordinal]
            row_ids = () if ordinal >= len(ids) else (ids[ordinal],)
            row_notes = list(notes)
            if row is None:
                row_notes.append(f"native_work_unavailable:{bridge.invocation}:{ordinal}")
            elif row.route not in ROUTE_UNITS:
                row_notes.append(f"unsupported_native_owner_scope:{bridge.invocation}:{ordinal}")
                reasons.add(f"unsupported_native_owner_scope:{bridge.invocation}:{ordinal}")
            if row is not None and row.unavailable_reason is not None:
                row_notes.append(f"native_row_unavailable:{bridge.invocation}:{ordinal}:{row.unavailable_reason}")
            if row is not None and bridge.request.route == "rust_prepared_batch":
                task = tasks.get(row_ids[0]) if row_ids else None
                if row.runtime_id is None or row.runtime_generation is None:
                    reasons.add(f"prepared_runtime_identity_missing:{bridge.invocation}:{ordinal}")
                if task is not None:
                    labels = dict(task.labels)
                    # Research candidate hashes are not native batch ordinals.
                    native_ids = dict(candidate_id=labels.get("native_candidate_id"),
                        fold_id=labels.get("native_fold_id", labels.get("fold_id")),
                        scenario_id=labels.get("native_scenario_id", labels.get("scenario_id")))
                    for name, value in native_ids.items():
                        if value is not None and (type(value) is not int or value != getattr(row, name)):
                            reasons.add(f"task_native_identity_mismatch:{task.id}:{name}")
            if row is not None and bridge.request.route == "rust_package_scenario_batch" and row_ids:
                task = tasks.get(row_ids[0])
                if task is not None:
                    labels = dict(task.labels)
                    scenario = labels.get("native_scenario_id", labels.get("scenario_id"))
                    if scenario is not None and (type(scenario) is not int or scenario != row.scenario_id):
                        reasons.add(f"task_native_identity_mismatch:{task.id}:scenario_id")
                    for name in ("candidate_id", "fold_id"):
                        if "native_"+name in labels:
                            reasons.add(f"task_native_identity_mismatch:{task.id}:{name}")
            row_terminal = (row is not None and row.received
                            and (row.native_status is not None or row.outcome == "QUEUED_CANCELED"))
            row_outcome = ("PARTIAL" if not row_terminal else "CANCELLED" if row.outcome == "QUEUED_CANCELED"
                           else "COMPLETE" if row.native_status == "COMPLETE" else "FAILED")
            evidence = _native_counters(row, revision)
            complete = (terminal and batch is not None and batch.capture_complete and row.capture_complete
                        and all(c.status != "UNAVAILABLE" for c in evidence))
            units.append(LegacyWorkUnitV1(f"{plan.run_id}/bridge/{bridge.invocation}/input/{ordinal}",
                "native_row", None, _role(tasks, row_ids), row_ids, bridge.invocation,
                None if batch is None else batch.call_id, ordinal, row_terminal, complete,
                row_outcome, evidence, tuple(row_notes),
                None if row is None else row.scoring_unit or ROUTE_UNITS.get(row.route)))
    for task in plan.logical_tasks:
        invocations = tuple(linked.get(task.id, ()))
        if task.disposition != "PHYSICAL":
            continue
        if len(invocations) > 1:
            reasons.add(f"duplicate_bridge_task:{task.id}")
        if task.bridge_invocations and task.bridge_invocations != invocations:
            reasons.add(f"task_bridge_link_mismatch:{task.id}")
        if invocations:
            continue
        reasons.add(f"bridge_task_missing:{task.id}")
        counters = tuple(_na(name, revision, "OWNED_BY_DISJOINT_GENERATION_UNITS")
            if name == "strategy_evaluations" else _missing(name, revision, "EXPECTED_LEGACY_BRANCH_UNOBSERVED")
            for name in DEFINITIONS)
        units.append(LegacyWorkUnitV1(f"{plan.run_id}/unresolved/{task.id}", "legacy_unresolved",
            None, task.role, (task.id,), None, None, None, False, False, "PARTIAL", counters))
    if not units:
        reasons.add("source_work_units_missing")
    return tuple(units), tuple(sorted(reasons))


def build_legacy_work_ledger(plan, legacy):
    """Join detached typed facts only; never execute, authenticate or replay work."""
    return LegacyWorkLedgerV1(plan, legacy)
