"""Cold joins of original bridge observations and controller account prefixes.

Prefixes may include inherited checkpoint work. They are neither execution
deltas nor scored bars, daily NAV observations or Sharpe input samples.
"""
from dataclasses import asdict, dataclass, field
import json

from .financial_controller_capture import (
    FinancialControllerCaptureV1, FinancialControllerObservationV1, SCHEMA as CAPTURE_SCHEMA,
)
from .financial_controller_work import NativeControllerWorkSnapshotV1, _COUNTERS, _UNIT
from .financial_metric_work import FinancialMetricWorkLedgerV2
from .financial_work_capture import NativeWorkBinding
from .financial_work_ledger import FinancialWorkLedgerV1
from .source_work_reconciliation import validate_reuse_identity

SCHEMA = "quantbt.actual_work.financial_ledger.v3"
_COUNTER_UNITS = {
    "open_dispatch_attempts":"native_bar_controller_open_dispatch_attempts_v1",
    "range_dispatch_attempts":"native_bar_controller_range_dispatch_attempts_v1",
    "opened_bar_phases":"native_bar_controller_installed_open_bar_phases_v1",
    "started_range_phases":"native_bar_controller_started_ohlc_range_phases_v1",
    "completed_range_phases":_UNIT,
    "duplicate_open_dispatches":"native_bar_controller_duplicate_open_dispatches_v1",
    "duplicate_range_dispatches":"native_bar_controller_duplicate_range_dispatches_v1",
}


def _need(value, reason):
    if not value:
        raise ValueError("financial controller join: " + reason)


def _same_known(left, right, reason):
    _need(left is None or right is None or left == right, reason)


def _validate(base, controller):
    _need(type(base) in (FinancialWorkLedgerV1, FinancialMetricWorkLedgerV2),
          "typed original V1 or V2 financial ledger required")
    _need(type(controller) is FinancialControllerCaptureV1, "typed original controller capture required")
    _need(controller.schema == CAPTURE_SCHEMA and type(controller.capture_closed) is bool,
          "supported controller schema and exact closed state")
    _need(type(controller.binding) is NativeWorkBinding, "typed original native binding required")
    _need((controller.run_id, controller.producer_revision)
          == (base.lineage.run_id, base.lineage.producer_revision), "controller/source run or revision differs")
    _need(type(controller.records) is tuple
          and all(type(r) is FinancialControllerObservationV1 for r in controller.records),
          "immutable typed controller observations required")
    financial = base.financial
    rows = () if financial is None else financial.records
    _need(tuple(r.invocation for r in controller.records) == tuple(r.invocation for r in rows),
          "full original bridge invocation population required")
    if financial is not None:
        _need(controller.binding == financial.binding, "controller/native binding differs")
    for row, observed in zip(rows, controller.records, strict=True):
        _need((observed.source_span_id, observed.request_contract, observed.route)
              == (row.source_span_id, row.request_contract, row.route),
              "controller/original bridge source, request or route differs")
        work, legacy = observed.native_work, row.native_work
        _need(type(observed.getter_observed) is bool
              and (work is None or type(work) is NativeControllerWorkSnapshotV1),
              "exact controller getter state and snapshot required")
        _need(work is None or observed.getter_observed, "controller data without observed getter")
        if work is not None and legacy is not None:
            _need((work.account_owner, work.account_generation, work.request_declares_controller)
                  == (legacy.account_owner, legacy.account_generation, legacy.bar_controller_contract),
                  "controller/native owner, generation or contract differs")
    return rows


def _consumers(lineage):
    tasks = {t.id: t for t in lineage.logical_tasks}
    consumers = {t.id: [] for t in tasks.values() if t.disposition == "PHYSICAL"}
    for task in tasks.values():
        if task.disposition == "PHYSICAL":
            continue
        origin = tasks.get(task.source_task_id)
        validate_reuse_identity(task, origin)
        _need(not (task.financial_span_id is not None or task.bridge_invocations
                   or task.account_entered or task.account_outcome is not None
                   or task.window_outcome is not None or task.window_exception_type is not None),
              "reused task claims fresh controller execution")
        if origin is None:
            continue
        if task.disposition == "CACHE_HIT":
            _same_known(task.execution_key, origin.execution_key, "cache execution key differs")
            _same_known(task.reused_from_execution_attempt_id, origin.execution_attempt_id,
                        "cache execution attempt differs")
        resolved = (origin.id < task.id and origin.disposition == "PHYSICAL"
                    and origin.outcome == "COMPLETE" and task.outcome == "REUSED"
                    and (not task.generation_ids or task.generations_bound)
                    and task.disposition in {"ALIAS", "CACHE_HIT"})
        if task.disposition == "CACHE_HIT":
            resolved = (resolved and task.execution_key is not None
                        and task.execution_key == origin.execution_key
                        and origin.execution_attempt_id is not None
                        and task.reused_from_execution_attempt_id == origin.execution_attempt_id)
        if resolved:
            consumers[origin.id].append(dict(task_id=task.id, disposition=task.disposition,
                                           ownership="CONSUMER_NOT_NEW_EXECUTION"))
    return tasks, consumers


def _source_join(row, tasks, sources, physical, claimed):
    reasons = set()
    account = physical.get(row.invocation)
    candidates = [t for t in tasks.values() if t.disposition == "PHYSICAL" and (
        row.invocation in t.bridge_invocations
        or row.source_span_id is not None and t.financial_span_id == row.source_span_id
        or account is not None and account.task_id == t.id)]
    _need(len(candidates) <= 1, "conflicting physical task/source/bridge claims")
    task = candidates[0] if candidates else None
    source = sources.get(row.source_span_id)
    if source is None:
        reasons.add("financial_source_missing")
    else:
        _need(source.kind == "financial_window", "bridge source is not a financial window")
        _same_known(source.request_contract, row.request_contract, "source/bridge request differs")
        if source.request_contract is None:
            reasons.add("source_request_missing")
        if source.phase == "prepare":
            reasons.add("bridge_before_execution_phase")
        if source.outcome == "PARTIAL":
            reasons.add("financial_source_partial")
    if task is None:
        reasons.add("physical_task_missing")
    else:
        _need(task.id not in claimed, "physical task has multiple original controller bridges")
        claimed.add(task.id)
        _same_known(task.financial_span_id, row.source_span_id, "task/bridge source differs")
        _same_known(task.request_contract, row.request_contract, "task/bridge request differs")
        _need(not task.bridge_invocations or task.bridge_invocations == (row.invocation,),
              "task/original bridge invocation differs")
        if (task.financial_span_id is None or row.source_span_id is None
                or task.request_contract is None or not task.bridge_invocations):
            reasons.add("physical_task_binding_missing")
        if not task.account_entered or task.account_outcome != row.outcome:
            reasons.add("physical_task_account_status_unresolved")
    if account is None:
        reasons.add("physical_account_missing")
    else:
        _same_known(account.source_span_id, row.source_span_id, "physical account/bridge source differs")
        _same_known(account.request_contract, row.request_contract, "physical account/bridge request differs")
        if task is not None:
            _same_known(account.task_id, task.id, "physical account/task differs")
        if account.task_id is not None:
            _need(account.task_id not in tasks or tasks[account.task_id].disposition == "PHYSICAL",
                  "physical account belongs to reused task")
        if account.source_span_id is None or account.task_id is None:
            reasons.add("physical_account_binding_missing")
        if (account.outcome, account.exception_type, account.capture_complete,
                account.capture_error_type, account.cleanup_error_type) != (
                row.outcome, row.exception_type, row.capture_complete,
                row.capture_error_type, row.cleanup_error_type):
            reasons.add("physical_account_status_unresolved")
    return task, reasons


def _support(row, observed, reasons):
    reasons = set(reasons)
    legacy, work = row.native_work, observed.native_work
    if not observed.getter_observed:
        reasons.add("controller_getter_unobserved")
    if observed.capture_error_type is not None:
        reasons.add("controller_capture_error:" + observed.capture_error_type)
    if legacy is None:
        reasons.add("native_account_identity_unavailable")
    if row.outcome == "PARTIAL":
        reasons.add("original_bridge_partial")
    for error in (row.capture_error_type, row.cleanup_error_type):
        if error is not None:
            reasons.add("original_bridge_capture_error:" + error)
    if work is None:
        if legacy is None or legacy.bar_controller_contract:
            reasons.add("controller_snapshot_missing")
    else:
        if not work.request_declares_controller:
            reasons.add("UNDECLARED_CONTROLLER_OBSERVATION")
        if not work.capture_complete:
            reasons.add("controller_prefix_incomplete")
    applicable = legacy is not None and legacy.bar_controller_contract
    status = "UNAVAILABLE" if reasons else "MEASURED" if applicable else "NOT_APPLICABLE"
    return dict(status=status,
        value=work.completed_range_phases if status == "MEASURED" else None, unit=_UNIT,
        counter_support={name:dict(status="UNAVAILABLE" if reasons else status,
            value=getattr(work, name) if status == "MEASURED" else None,
            unit=_COUNTER_UNITS[name]) for name in _COUNTERS},
        reasons=sorted(reasons))


def _legacy_counter_gaps(base, rows):
    """Classify only each exact unsupported-V1-calendar marker, not errors."""
    classified = set()
    for row in rows:
        work = row.native_work
        if (work is None or not work.bar_controller_contract
                or work.original_nonzero_fills is None
                or (work.order_contract and work.command_status != "MEASURED")
                or work.scored_bars_status != "UNAVAILABLE"
                or work.scored_bars_reason != "BAR_CONTROLLER_SCORING_CALENDAR_NOT_QUALIFIED"
                or row.outcome == "PARTIAL"
                or row.capture_error_type is not None or row.cleanup_error_type is not None):
            continue
        classified.add(f"bridge_capture_incomplete:{row.invocation}")
        classified.update(f"work_capture_incomplete:{unit.unit_id}" for unit in base.units
            if unit.kind == "financial_account" and unit.bridge_invocation == row.invocation)
    return classified.intersection(base.reasons)


def _join(base, controller):
    rows = _validate(base, controller)
    lineage, financial = base.lineage, base.financial
    tasks, consumers = _consumers(lineage)
    sources = {s.id: s for s in lineage.source_spans}
    physical = {p.invocation: p for p in lineage.physical_accounts}
    _need(len(physical) == len(lineage.physical_accounts), "duplicate physical account identities")
    _need(set(physical).issubset({r.invocation for r in rows}), "foreign physical account invocation")
    legacy_counter_gaps = _legacy_counter_gaps(base, rows)
    source_reasons = set(base.reasons) - legacy_counter_gaps
    capture_reasons = set()
    if not controller.capture_closed:
        capture_reasons.add("controller_capture_open")
    if financial is None:
        capture_reasons.add("financial_binding_missing")
    elif financial.identity_status != "VERIFIED_CLOSED":
        capture_reasons.add("financial_identity_not_verified_closed")
    joined, claimed, owners = [], set(), set()
    for row, observed in zip(rows, controller.records, strict=True):
        task, reasons = _source_join(row, tasks, sources, physical, claimed)
        work = observed.native_work
        if work is not None:
            _need(work.account_owner not in owners, "overlapping controller account prefix owner")
            owners.add(work.account_owner)
        source_notes = reasons | source_reasons
        support = _support(row, observed, source_notes | capture_reasons)
        joined.append(dict(bridge_invocation=row.invocation, source_span_id=row.source_span_id,
            request_contract=row.request_contract, route=row.route, outcome=row.outcome,
            exception_type=row.exception_type, physical_task_id=None if task is None else task.id,
            disposition="BOUND_PHYSICAL_ACCOUNT_PREFIX" if not source_notes else "UNRESOLVED_SOURCE_BINDING",
            consumers=[] if task is None else consumers[task.id],
            source_binding_reasons=sorted(source_notes), getter_observed=observed.getter_observed,
            capture_error_type=observed.capture_error_type,
            raw_work=None if work is None else asdict(work), support=support,
            prefix_semantics="ACCOUNT_LIFETIME_PREFIX_MAY_INCLUDE_INHERITED_CHECKPOINT_WORK",
            newly_executed_work=None, checkpoint_delta_qualified=False))
    capture_header = dict(schema=controller.schema, run_id=controller.run_id,
        producer_revision=controller.producer_revision, binding=asdict(controller.binding),
        capture_closed=controller.capture_closed, record_count=len(controller.records))
    return dict(unit=_UNIT, scope="ORIGINAL_BRIDGE_ACCOUNT_PREFIXES_NOT_WHOLE_STUDY",
        capture=capture_header, records=joined, original_bridge_records=len(rows),
        capture_record_layout="LOSSLESS_ORIGINAL_FIELDS_IN_JOINED_RECORDS_RAW_WORK_ONCE",
        source_binding_reasons=sorted(source_reasons), base_reasons=list(base.reasons),
        legacy_counter_support_reasons=sorted(legacy_counter_gaps),
        capture_reasons=sorted(capture_reasons),
        source_binding_complete=not source_reasons and all(not r["source_binding_reasons"] for r in joined),
        instrumented_capture_complete=not capture_reasons and all(
            r["support"]["status"] != "UNAVAILABLE" for r in joined),
        aggregate_status="UNAVAILABLE", aggregate_value=None,
        aggregate_reason="ACCOUNT_PREFIXES_ARE_NOT_DISJOINT_NEW_EXECUTION_DELTAS",
        full_study_qualified=False, required_population_qualified=False,
        scored_bars=None, daily_nav_samples=None, sharpe_input_samples=None)


@dataclass(frozen=True, slots=True)
class FinancialControllerWorkLedgerV3:
    """Add controller evidence without changing V1/V2 counters or pickle layouts."""
    base: FinancialWorkLedgerV1 | FinancialMetricWorkLedgerV2
    controller: FinancialControllerCaptureV1
    _joined_json: str = field(init=False, repr=False)

    def __post_init__(self):
        joined = _join(self.base, self.controller)
        object.__setattr__(self, "_joined_json", json.dumps(joined, sort_keys=True, allow_nan=False))

    @property
    def lineage(self):
        return self.base.lineage

    @property
    def financial(self):
        return self.base.financial

    @property
    def units(self):
        return self.base.units

    @property
    def reasons(self):
        return self.base.reasons

    def metadata(self):
        return {**self.base.metadata(), "native_controller_work":json.loads(self._joined_json), "schema":SCHEMA}
