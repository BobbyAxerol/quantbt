"""Cold disjoint reactive work reconciliation, never an execution authority."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..metrics.work_capture import MetricWorkSnapshotV1
    from .reactive_metric_source import MetricSourceSnapshot

from .reactive_calendar_source import CalendarSourceSnapshot
from .reactive_scoring_capture import ReducerSourceSnapshot
from .reactive_wfo_capture import ReactiveCaptureSnapshot
from .source_work_plan import WorkPlanSnapshotV1
from .work_telemetry import CounterEvidence, DEFINITIONS, SOURCES, _reduce_counter_evidence

SCHEMA = "quantbt.actual_work.reactive_ledger.v1"
_MAX = (1 << 64) - 1
_KINDS = {"strategy_dispatch", "execution_bridge", "shared_callback", "native_account"}


def _need(value, reason):
    if not value:
        raise ValueError("reactive work ledger: " + reason)


def _counter(name, revision, value=None, *, reason=None, applicable=True):
    status = "UNAVAILABLE" if reason else "MEASURED" if applicable else "NOT_APPLICABLE"
    source = ("missing_producer" if reason else SOURCES[name] if applicable else
              "execution_contract.not_applicable")
    return CounterEvidence(name, status, value, source, revision,
                           reason or ("" if applicable else "OWNED_BY_DISJOINT_WORK_UNIT"))


@dataclass(frozen=True, slots=True)
class ReactiveWorkUnitV1:
    unit_id: str
    kind: str
    task_ids: tuple[int, ...]
    invocation: int | None
    request_fingerprint: str | None
    outcome: str
    capture_complete: bool
    counters: tuple[CounterEvidence, ...]
    dispatch_outcome: str | None = None

    def __post_init__(self):
        from .work_capture import _sha, _text

        _text(self.unit_id, "unit_id")
        _need(type(self.kind) is str and self.kind in _KINDS, "exact work-unit kind")
        _need(type(self.task_ids) is tuple and len(set(self.task_ids)) == len(self.task_ids)
              and all(type(i) is int and i > 0 for i in self.task_ids), "exact immutable consumer IDs")
        _need(self.invocation is None or type(self.invocation) is int and self.invocation > 0,
              "exact optional invocation")
        if self.request_fingerprint is not None:
            _sha(self.request_fingerprint, "request_fingerprint")
        _need(type(self.outcome) is str and self.outcome in
              {"NOT_DISPATCHED", "PARTIAL", "COMPLETE", "FAILED", "CANCELLED"}, "explicit outcome")
        _need(self.dispatch_outcome is None or type(self.dispatch_outcome) is str and
              self.dispatch_outcome in {"NOT_DISPATCHED", "PARTIAL", "COMPLETE", "FAILED", "CANCELLED"},
              "exact optional enclosing dispatch outcome")
        _need(type(self.capture_complete) is bool and
              (self.outcome != "PARTIAL" or not self.capture_complete), "explicit unit completeness")
        _need(type(self.counters) is tuple and len(self.counters) == len(DEFINITIONS)
              and all(type(c) is CounterEvidence for c in self.counters)
              and {c.name for c in self.counters} == set(DEFINITIONS), "six immutable counter records")


@dataclass(frozen=True, slots=True)
class ReactiveWorkLedgerV1:
    """Join original owner snapshots; absent work never becomes a measured zero.

    A detached match does not attest its producer, source clocks or accounting.
    Native scalar observations are not Python metric work or accepted samples.
    """

    plan: WorkPlanSnapshotV1
    reactive: ReactiveCaptureSnapshot | None
    reducer: ReducerSourceSnapshot | None = None
    calendar: CalendarSourceSnapshot | None = None
    metric: MetricSourceSnapshot | None = None
    outer_metric: MetricWorkSnapshotV1 | None = None
    scoring_unit: str | None = field(default=None, kw_only=True)
    units: tuple[ReactiveWorkUnitV1, ...] = field(init=False)
    reasons: tuple[str, ...] = field(init=False)

    def __post_init__(self):
        if self.scoring_unit is not None:
            from .reactive_scoring_units import validate_scoring_unit

            validate_scoring_unit(self.scoring_unit)
        _need(type(self.plan) is WorkPlanSnapshotV1, "typed original source plan required")
        owners = ((self.reactive, ReactiveCaptureSnapshot), (self.reducer, ReducerSourceSnapshot),
                  (self.calendar, CalendarSourceSnapshot))
        if self.metric is not None:
            from .reactive_metric_source import MetricSourceSnapshot

            owners += ((self.metric, MetricSourceSnapshot),)
        if self.outer_metric is not None:
            from ..metrics.work_capture import MetricWorkSnapshotV1

            _need(self.metric is not None, "outer metric view requires reactive metric ownership")
            owners += ((self.outer_metric, MetricWorkSnapshotV1),)
        for snapshot, cls in owners:
            _need(snapshot is None or type(snapshot) is cls, "exact optional owner snapshot")
            if snapshot is not None:
                _need((snapshot.run_id, snapshot.producer_revision) ==
                      (self.plan.run_id, self.plan.producer_revision), "source identity mismatch")
        units, reasons = _reconcile(self)
        _need(len({u.unit_id for u in units}) == len(units), "unique disjoint unit IDs")
        object.__setattr__(self, "units", tuple(units))
        object.__setattr__(self, "reasons", tuple(sorted(reasons)))

    def metadata(self):
        records = {u.unit_id: u.counters for u in self.units}
        incomplete = frozenset(u.unit_id for u in self.units if not u.capture_complete)
        counters = _reduce_counter_evidence(enabled=True, expected_ids=tuple(records),
            records=records, incomplete_ids=incomplete)
        if self.scoring_unit is None:
            counters["scored_bars"] = {**counters["scored_bars"], "status": "UNAVAILABLE", "value": None,
                "qualification_reasons": ["ROUTE_SCORING_UNIT_NOT_QUALIFIED"]}
        for name, counter in counters.items():
            blocked = list(self.reasons)
            if counter["value"] is not None and counter["value"] > _MAX:
                blocked.append("counter_overflow:" + name)
            if blocked:
                counters[name] = {**counter, "status": "UNAVAILABLE", "value": None,
                                  "qualification_reasons": blocked}
        tasks = self.plan.logical_tasks
        value = dict(schema=SCHEMA, enabled=True, run_id=self.plan.run_id,
            producer_revision=self.plan.producer_revision,
            scope="DISJOINT_REACTIVE_SOURCE_BRIDGE_CALLBACK_AND_ACCOUNT_UNITS",
            producer_attestation="REQUIRES_SEPARATE_SOURCE_AND_ARTIFACT_QUALIFICATION",
            financial_qualification="NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION",
            capture_closed=self.plan.capture_closed and self.reactive is not None
                and self.reactive.capture_closed,
            source_coverage_complete=not self.reasons,
            coverage_complete=False, six_counter_complete=False, whole_study_qualified=False,
            reasons=list(self.reasons), counters=counters,
            scored_bars=None, scoring_status="UNAVAILABLE_ROUTE_SCORING_UNIT_NOT_QUALIFIED",
            external_metric_work="NOT_OBSERVED_NOT_ZERO",
            work_units=[asdict(u) for u in self.units],
            logical_tasks=[asdict(t) for t in tasks],
            task_counts=dict(planned=len(tasks),
                physical=sum(t.disposition == "PHYSICAL" for t in tasks),
                cache_hit=sum(t.disposition == "CACHE_HIT" for t in tasks),
                alias=sum(t.disposition == "ALIAS" for t in tasks),
                not_started=sum(t.outcome == "NOT_STARTED" for t in tasks),
                unreturned=sum(t.outcome == "PARTIAL" for t in tasks),
                failed=sum(t.outcome == "FAILED" for t in tasks),
                cancelled=sum(t.outcome == "CANCELLED" for t in tasks)),
            physical_invocations=0 if self.reactive is None else len(self.reactive.records),
            native_account_slots=sum(u.kind == "native_account" for u in self.units),
            historical_timing_gates_changed=False)
        if self.metric is not None:
            from .reactive_metric_source import validate_physical_metric_join

            _need(self.reactive is not None and len(self.metric.records) == len(self.reactive.records),
                  "metric/physical source roster mismatch")
            for observed, physical in zip(self.metric.records, self.reactive.records, strict=True):
                _need((observed.invocation, observed.task_ids, observed.binding, observed.route,
                       observed.outcome, observed.closed, observed.producer_pid) ==
                      (physical.invocation, physical.task_ids, physical.binding, physical.route,
                       physical.outcome, physical.closed, physical.producer_pid),
                      "metric/physical original source identity mismatch")
                validate_physical_metric_join(observed, physical, self.plan.producer_revision)
            metric = self.metric.metadata()
            value.update(schema="quantbt.actual_work.reactive_ledger.v2",
                external_metric_work="CAPTURED_DISPATCHES_NOT_BAR_COUNTERS" if metric["coverage_complete"]
                                     else "INCOMPLETE_DISPATCH_CUSTODY_NOT_ZERO",
                external_metric_capture=metric,
                external_metric_outside_invocations=None,
                external_metric_outside_invocations_status="NOT_CAPTURED_NOT_ZERO",
                external_metric_instrumented_capture_complete=False)
            if self.outer_metric is not None:
                _need(self.outer_metric.binding is None, "outer report work has no invented financial request")
                task_ids = {task.id for task in tasks}
                spans = {span.id for span in self.plan.source_spans}
                for record in self.outer_metric.records:
                    context = dict(record.context)
                    _need(set(context) == {"source_span_id", "task_ids"}
                          and type(context["task_ids"]) is tuple
                          and all(task in task_ids for task in context["task_ids"])
                          and (context["source_span_id"] is None or context["source_span_id"] in spans),
                          "foreign/missing outer report source context")
                terminal = self.outer_metric.capture_error_type is None and all(
                    r.outcome != "PARTIAL" for r in self.outer_metric.records)
                value.update(external_metric_outside_invocations=self.outer_metric.metadata(),
                    external_metric_outside_invocations_status="OPEN_SCOPE_NOT_COMPLETE" if not
                        self.outer_metric.capture_closed else "CLOSED_DISPATCH_SCOPE" if terminal
                        else "CLOSED_PREFIX_NOT_COMPLETE",
                    external_metric_instrumented_capture_complete=metric["coverage_complete"] and
                        self.outer_metric.capture_closed and terminal,
                    report_dispatches_without_financial_task=[r.id for r in self.outer_metric.records
                                                              if not dict(r.context)["task_ids"]])
        if self.scoring_unit is not None:
            from .reactive_scoring_units import mapping_metadata

            value.update(mapping_metadata(counters))
        return json.loads(json.dumps(value, allow_nan=False))


def _reconcile(ledger):
    plan, reactive = ledger.plan, ledger.reactive
    reasons, units = set(plan.reasons), []
    tasks = {t.id: t for t in plan.logical_tasks}
    if not plan.capture_closed:
        reasons.add("source_capture_open")
    if reactive is None:
        reasons.add("reactive_capture_missing")
    elif not reactive.capture_closed:
        reasons.add("reactive_capture_open")
    for name, snapshot in (("reducer", ledger.reducer), ("calendar", ledger.calendar)):
        if snapshot is None:
            reasons.add(name + "_capture_missing")
        else:
            _need(len(snapshot.records) == (0 if reactive is None else len(reactive.records)),
                  name + " roster mismatch")
            if not snapshot.capture_closed:
                reasons.add(name + "_capture_open")
    linked, consumers = {}, {}
    sources = {s.id: s for s in plan.source_spans}
    for task in tasks.values():
        if task.role is None:
            reasons.add(f"task_role_unbound:{task.id}")
        if task.outcome in {"NOT_STARTED", "PARTIAL"}:
            reasons.add(f"task_{task.outcome.lower()}:{task.id}")
        if task.financial_span_id is not None or task.account_entered or task.bridge_invocations:
            reasons.add(f"foreign_owner_scope:{task.id}")
        for generation in task.generation_ids:
            consumers.setdefault(generation, []).append(task.id)
            if generation not in sources or sources[generation].kind != "strategy_evaluation":
                reasons.add(f"generation_source_missing:{task.id}:{generation}")
        if task.disposition != "PHYSICAL":
            origin = tasks.get(task.source_task_id)
            if (origin is None or origin.id >= task.id or origin.disposition != "PHYSICAL"
                    or origin.outcome != "COMPLETE" or task.outcome != "REUSED"
                    or task.disposition == "CACHE_HIT" and not _cache_relation(task, origin)):
                reasons.add(f"unresolved_{task.disposition.lower()}:{task.id}")
    revision = plan.producer_revision
    for source in plan.source_spans:
        if source.kind != "strategy_evaluation":
            reasons.add(f"unsupported_source_owner:{source.id}:{source.kind}")
            continue
        ids = tuple(consumers.get(source.id, ()))
        if not ids:
            reasons.add(f"generation_consumers_missing:{source.id}")
        values = tuple(_counter(name, revision, 1) if name == "strategy_evaluations"
                       else _counter(name, revision, applicable=False) for name in DEFINITIONS)
        units.append(ReactiveWorkUnitV1(f"{plan.run_id}/generation/{source.id}",
            "strategy_dispatch", ids, None, None, source.outcome, source.outcome != "PARTIAL", values))
    for row in (() if reactive is None else reactive.records):
        for task_id in row.task_ids:
            linked.setdefault(task_id, []).append(row.invocation)
            task = tasks.get(task_id)
            if task is None or task.disposition != "PHYSICAL":
                reasons.add(f"foreign_or_nonphysical_task:{row.invocation}:{task_id}")
            elif task.outcome == "COMPLETE" and row.outcome != "COMPLETE":
                reasons.add(f"task_invocation_outcome_mismatch:{row.invocation}:{task_id}")
            if task is not None and (not task.generations_bound
                    or row.source_span_id not in task.generation_ids):
                reasons.add(f"source_generation_mismatch:{row.invocation}:{task_id}")
        if len(row.task_ids) != len(row.binding.request_fingerprints):
            reasons.add(f"task_slot_alignment_missing:{row.invocation}")
        if (row.source_span_id not in sources
                or sources[row.source_span_id].kind != "strategy_evaluation"):
            reasons.add(f"source_span_missing:{row.invocation}")
        if not row.closed or row.capture_status != "CAPTURED" or row.capture_errors:
            reasons.add(f"reactive_capture_incomplete:{row.invocation}")
        _sidecars(ledger, row, reasons)
        prefix = f"{plan.run_id}/reactive/{row.invocation}"
        owned = {"native_boundary_calls": row.execution_crossings}
        units.append(_unit(prefix + "/bridge", "execution_bridge", row, revision, owned))
        if row.native_work is None:
            if row.execution_crossings != 0:
                reasons.add(f"native_owner_missing:{row.invocation}")
            continue
        native = row.native_work.as_dict()
        if row.binding.batch_fingerprint is not None:
            units.append(_unit(prefix + "/callbacks", "shared_callback", row, revision,
                {"callbacks": native["python_callback_dispatches"]}))
            accounts = native["candidate_work"]
        else:
            accounts = [native]
        calendars = _account_calendars(ledger, row, native, accounts)
        for ordinal, account in enumerate(accounts):
            physical = account["physical"]
            if physical is None or not physical["physical_capture_complete"]:
                reasons.add(f"native_physical_capture_incomplete:{row.invocation}:{ordinal}")
            values = {"commands": None if physical is None else physical["commands"],
                      "fills": None if physical is None else physical["committed_fills"],
                      "scored_bars": None}
            if row.binding.batch_fingerprint is None:
                values["callbacks"] = account["python_callback_dispatches"]
            units.append(_unit(prefix + f"/account/{ordinal}", "native_account", row,
                               revision, values, physical=physical, ordinal=ordinal,
                               scoring=calendars[ordinal]))
    for task in tasks.values():
        if task.disposition == "PHYSICAL":
            count = len(linked.get(task.id, ()))
            if task.outcome in {"COMPLETE", "FAILED", "CANCELLED"} and count == 0:
                reasons.add(f"physical_task_owner_missing:{task.id}")
            if count > 1:
                reasons.add(f"physical_task_owner_duplicated:{task.id}")
    return units, reasons


def _cache_relation(task, origin):
    if task.execution_key is not None:
        return (task.execution_key == origin.execution_key and origin.execution_attempt_id is not None
                and task.reused_from_execution_attempt_id == origin.execution_attempt_id)
    labels, original = dict(task.labels), dict(origin.labels)
    return (labels.get("reuse_kind") == "reactive_precomputed_score"
            and task.execution_attempt_id is None and task.reused_from_execution_attempt_id is None
            and origin.execution_key is None and origin.execution_attempt_id is None
            and task.role == origin.role and task.generations_bound and origin.generations_bound
            and bool(task.generation_ids) and task.generation_ids == origin.generation_ids
            and all(key in labels and key in original and type(labels[key]) is type(original[key])
                    and labels[key] == original[key] for key in ("candidate_id", "fold_id", "stage")))


def _account_calendars(ledger, row, native, accounts):
    if ledger.scoring_unit is None:
        return [None] * len(accounts)
    from .reactive_scoring_units import calendar_bar_counter

    revision = ledger.plan.producer_revision
    payloads, reason = [], None
    if (not ledger.reactive.capture_closed or not row.closed or row.capture_status != "CAPTURED" or row.capture_errors
            or row.capture_error_type is not None or row.native_capture_error_type is not None
            or native["invalid_reason"] is not None):
        reason = "SCORING_PHYSICAL_CUSTODY_INCOMPLETE"
    for name, source in (("CALENDAR", ledger.calendar), ("REDUCER", ledger.reducer)):
        side = None if source is None else source.records[row.invocation - 1]
        if (source is None or not source.capture_closed or not side.closed
                or side.capture_status != "CAPTURED" or side.errors or side.native_work is None
                or side.outcome != row.outcome):
            reason = reason or "SCORING_" + name + "_CUSTODY_INCOMPLETE"
            payloads.append(None)
        else:
            payload = side.native_work.as_dict()
            payloads.append(payload["candidate_work"] if row.binding.batch_fingerprint is not None else [payload])
    result = []
    for ordinal, account in enumerate(accounts):
        physical = account["physical"]
        blocked = reason
        if (account["invalid_reason"] is not None or physical is None
                or not physical["physical_capture_complete"]):
            blocked = blocked or "SCORING_PHYSICAL_OWNER_INCOMPLETE"
        if blocked is None and payloads[1][ordinal]["scoring_status"] == "INVALID":
            blocked = "SCORING_REDUCER_INVALID"
        result.append(_counter("scored_bars", revision, reason=blocked) if blocked else
                      calendar_bar_counter(payloads[0][ordinal], revision))
    return result


def _unit(identity, kind, row, revision, owned, *, physical=None, ordinal=None, scoring=None):
    complete = row.closed and row.capture_status == "CAPTURED" and not row.capture_errors
    if kind == "native_account":
        complete = complete and physical is not None and physical["physical_capture_complete"]
        if scoring is not None:
            complete = complete and scoring.status != "UNAVAILABLE"
    values = tuple(scoring if name == "scored_bars" and scoring is not None else _counter(name, revision, owned[name],
        reason=("ROUTE_SCORING_UNIT_NOT_QUALIFIED" if name == "scored_bars" else
                "OWNER_COUNTER_UNAVAILABLE") if owned[name] is None else None)
        if name in owned else _counter(name, revision, applicable=False) for name in DEFINITIONS)
    task_ids = row.task_ids
    fingerprint = row.binding.batch_fingerprint or row.binding.request_fingerprints[0]
    if ordinal is not None:
        fingerprint = row.binding.request_fingerprints[ordinal]
        task_ids = row.task_ids[ordinal:ordinal + 1]
    outcome = row.outcome
    if kind == "native_account" and physical is not None:
        outcome = ("PARTIAL" if physical["status"] == "ACTIVE" else "COMPLETE"
            if physical["status"] == "COMPLETE" else "CANCELLED"
            if row.execution_outcome == "CANCELLED" else "FAILED")
    return ReactiveWorkUnitV1(identity, kind, task_ids, row.invocation, fingerprint,
                              outcome, complete, values, row.outcome)


def _sidecars(ledger, row, reasons):
    for name, snapshot in (("reducer", ledger.reducer), ("calendar", ledger.calendar)):
        if snapshot is None:
            reasons.add(name + "_capture_missing")
            continue
        _need(len(snapshot.records) == len(ledger.reactive.records), name + " roster mismatch")
        side = snapshot.records[row.invocation - 1]
        _need((side.invocation, side.task_ids, side.binding, side.route, side.producer_pid) ==
              (row.invocation, row.task_ids, row.binding, row.route, row.producer_pid),
              name + " original invocation mismatch")
        if (not snapshot.capture_closed or not side.closed or side.capture_status != "CAPTURED"
                or side.errors or side.outcome != row.outcome):
            reasons.add(f"{name}_capture_incomplete:{row.invocation}")
    if ledger.calendar is not None and ledger.reducer is not None:
        from .reactive_scoring_calendar import (
            validate_calendar_physical_join, validate_calendar_reducer_join,
        )
        from .reactive_reducer_work import validate_reducer_physical_join

        calendar = ledger.calendar.records[row.invocation - 1].native_work
        reducer = ledger.reducer.records[row.invocation - 1].native_work
        if row.native_work is not None and calendar is not None and reducer is not None:
            native, reduction, visits = row.native_work.as_dict(), reducer.as_dict(), calendar.as_dict()
            returned = row.execution_outcome == "COMPLETE"
            validate_reducer_physical_join(reduction, native, returned=returned)
            validate_calendar_physical_join(visits, native, returned=returned)
            validate_calendar_reducer_join(visits, reduction, returned=returned)
        elif row.execution_crossings not in (0, None):
            reasons.add(f"executed_sidecar_owner_missing:{row.invocation}")


def build_reactive_work_ledger(plan, reactive, reducer=None, calendar=None, *, metric=None, outer_metric=None,
                               scoring_unit=None):
    return ReactiveWorkLedgerV1(plan, reactive, reducer, calendar, metric, outer_metric,
                                scoring_unit=scoring_unit)
