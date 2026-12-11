"""Cold financial/Python-metric joins, not native scoring-bar observations."""
from dataclasses import dataclass, field
import json

from ..metrics.work_capture import MetricWorkSnapshotV1
from .work_lineage import PhysicalAccount

SCHEMA = "quantbt.actual_work.financial_ledger.v2"
_MAX = (1 << 64) - 1


def _need(value, reason):
    if not value:
        raise ValueError("financial metric join: " + reason)


def _ancestry(span_id, sources):
    found = set()
    while span_id is not None:
        _need(type(span_id) is int and span_id > 0 and span_id in sources and span_id not in found,
              "foreign/cyclic metric source ancestry")
        found.add(span_id)
        span_id = sources[span_id].parent_id
    return found


def _physical_task(task, tasks):
    if task.disposition == "PHYSICAL":
        return task
    origin = tasks.get(task.source_task_id)
    _need(origin is not None and origin.id < task.id and origin.disposition == "PHYSICAL"
          and origin.outcome == "COMPLETE" and task.outcome == "REUSED"
          and (not task.generation_ids or task.generations_bound), "unresolved metric alias/cache origin")
    _need(task.financial_span_id is None and task.window_outcome is None
          and task.window_exception_type is None and not task.account_entered
          and task.account_outcome is None and not task.bridge_invocations,
          "metric reused task claims fresh financial work")
    if task.disposition == "CACHE_HIT":
        _need(task.execution_key is not None and task.execution_key == origin.execution_key
              and origin.execution_attempt_id is not None
              and task.reused_from_execution_attempt_id == origin.execution_attempt_id,
              "metric cache execution identity differs")
    else:
        _need(task.disposition == "ALIAS", "unknown metric task disposition")
        for name in ("execution_key", "reused_from_execution_attempt_id"):
            supplied = getattr(task, name)
            expected = origin.execution_key if name == "execution_key" else origin.execution_attempt_id
            _need(supplied is None or supplied == expected, "metric alias execution identity differs")
    return origin


def _source_request(origin, sources):
    source = sources.get(origin.financial_span_id)
    _need(source is None or source.kind == "financial_window", "metric task source is not a financial window")
    request = None if source is None else source.request_contract
    _need(request is None or origin.request_contract is None or request == origin.request_contract,
          "metric source window/task request differs")
    return source, request


def _metric_parent(record, context, ancestors, origin_id, earlier):
    if record.parent_id is None:
        return
    parent, parent_context, parent_origin = earlier[record.parent_id]
    span, parent_span = context["source_span_id"], parent_context["source_span_id"]
    _need(span is None or parent_span is None or parent_span in ancestors,
          "metric parent belongs to a sibling source window")
    _need(origin_id is None or parent_origin is None or origin_id == parent_origin,
          "metric parent belongs to a different physical task")
    _need(record.binding is None or parent.binding is None or record.binding == parent.binding,
          "metric child/parent request binding differs")


def _join(base, metric):
    lineage, financial = base.lineage, base.financial
    _need(type(metric) is MetricWorkSnapshotV1, "typed original metric snapshot required")
    _need((metric.run_id, metric.producer_revision) == (lineage.run_id, lineage.producer_revision),
          "metric/source run or revision differs")
    _need(metric.binding is None, "source metric owner has no invented global financial binding")
    tasks = {t.id:t for t in lineage.logical_tasks}
    sources = {s.id:s for s in lineage.source_spans}
    rows = {} if financial is None else {r.invocation:r for r in financial.records}
    accounts = {account.invocation: account for account in lineage.physical_accounts}
    verified_accounts = (financial is not None and financial.identity_status == "VERIFIED_CLOSED"
                         and len(accounts) == len(lineage.physical_accounts))
    request_ids = ({r.request_contract for r in rows.values()}
                   | {t.request_contract for t in tasks.values() if t.request_contract is not None}
                   | {s.request_contract for s in sources.values() if s.request_contract is not None})
    joined, unbound, counts, earlier = [], [], {}, {}
    for record in metric.records:
        context = dict(record.context)
        _need(set(context) == {"source_span_id", "task_ids"}, "missing/foreign metric source context")
        ids, span = context["task_ids"], context["source_span_id"]
        _need(type(ids) is tuple and all(i in tasks for i in ids), "foreign metric task IDs")
        ancestors = _ancestry(span, sources)
        _need(record.binding is None or record.binding in request_ids, "foreign metric request binding")
        actual, status, origin_id = [], "UNATTRIBUTED_NO_SINGLE_TASK", None
        if len(ids) == 1:
            task = tasks[ids[0]]
            origin = _physical_task(task, tasks)
            origin_id = origin.id
            source, source_request = _source_request(origin, sources)
            _need(span is None or origin.financial_span_id in ancestors,
                  "metric source belongs to a different financial window")
            expected = {r for r in (origin.request_contract, source_request) if r is not None}
            _need(record.binding is None or not expected or record.binding in expected,
                  "metric/task source request binding differs")
            actual = [rows[i] for i in origin.bridge_invocations if i in rows]
            _need(len(origin.bridge_invocations) <= 1, "ambiguous original metric bridge")
            if actual:
                row = actual[0]
                _need((row.source_span_id is None or origin.financial_span_id is None
                       or row.source_span_id == origin.financial_span_id)
                      and all(request == row.request_contract for request in expected)
                      and (record.binding is None or record.binding == row.request_contract),
                      "metric/task/native request differs")
                bound = (source is not None and source_request is not None
                         and source_request == origin.request_contract == row.request_contract
                         and row.source_span_id == origin.financial_span_id)
                if not bound:
                    status = "UNRESOLVED_FINANCIAL_SOURCE_REQUEST"
                elif (verified_accounts and row.capture_complete
                      and accounts.get(row.invocation) == PhysicalAccount(
                          row.invocation, row.source_span_id, origin.id, row.request_contract,
                          row.outcome, row.exception_type, row.capture_complete,
                          row.capture_error_type, row.cleanup_error_type)):
                    status = "BOUND_PHYSICAL_TASK" if task is origin else "BOUND_REUSED_TASK_READ"
                else:
                    status = "UNRESOLVED_NATIVE_CUSTODY"
            else:
                status = "BOUND_TASK_NO_NATIVE_CUSTODY"
        _metric_parent(record, context, ancestors, origin_id, earlier)
        earlier[record.id] = record, context, origin_id
        if status not in {"BOUND_PHYSICAL_TASK", "BOUND_REUSED_TASK_READ"}:
            unbound.append(record.id)
        counts[record.operation] = counts.get(record.operation, 0) + 1
        joined.append(dict(record_id=record.id, task_ids=list(ids), source_span_id=span,
            request_binding=record.binding, financial_bridge_invocations=[r.invocation for r in actual],
            attribution=status, outcome=record.outcome))
    terminal = (metric.capture_closed and metric.capture_error_type is None
                and all(r.outcome != "PARTIAL" for r in metric.records))
    samples = tuple(r for r in metric.records if r.operation == "return_sample_support")
    observed = [r.sample_count for r in samples if r.sample_count is not None]
    available = terminal and bool(samples) and len(observed) == len(samples) and sum(observed) <= _MAX
    return dict(external_metric_work="CAPTURED_DISPATCHES_NOT_BAR_COUNTERS" if terminal
                    else "INCOMPLETE_DISPATCH_CUSTODY_NOT_ZERO",
        external_metric_capture=metric.metadata(), external_metric_source_join=joined,
        external_metric_operation_counts=counts, report_dispatches_without_financial_task=unbound,
        external_metric_instrumented_capture_complete=terminal,
        external_metric_attribution_complete=terminal and not unbound,
        external_metric_required_population_qualified=False,
        external_metric_return_sample_support=dict(status="MEASURED" if available else "UNAVAILABLE",
            value=sum(observed) if available else None, unit="canonical_returns_v1",
            observed_counts=observed, scopes=len(samples),
            meaning="INPUT_SAMPLES_OF_ACTUAL_REDUCTIONS_INCLUDING_FAILED_PREFIXES_NOT_UNIQUE_DAYS",
            scored_bars=None, unique_days=None),
        metric_scope="INSTRUMENTED_PYTHON_MEASUREMENT_AND_REPORT_DISPATCHES_ONLY",
        metric_whole_study_qualified=False)


@dataclass(frozen=True, slots=True)
class FinancialMetricWorkLedgerV2:
    """Compose a V2 metric view without altering the existing V1 pickle layout."""
    base: object
    metric: MetricWorkSnapshotV1
    _joined_json: str = field(init=False, repr=False)

    def __post_init__(self):
        from .financial_work_ledger import FinancialWorkLedgerV1

        _need(type(self.base) is FinancialWorkLedgerV1, "typed original financial ledger required")
        joined = _join(self.base, self.metric)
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
        return {**self.base.metadata(), **json.loads(self._joined_json), "schema":SCHEMA}
