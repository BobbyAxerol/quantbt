"""Detached planner/source facts without claiming a financial or native join."""
from dataclasses import asdict, dataclass
import json

from .work_capture import CapturedSpan, _labels, _limit, _sha, _text
from .work_lineage import LogicalTask, _generation_ids
from .work_telemetry import ROLES

SCHEMA = "quantbt.actual_work.source_plan.v1"


@dataclass(frozen=True, slots=True)
class WorkPlanSnapshotV1:
    run_id: str
    producer_revision: str
    logical_tasks: tuple[LogicalTask, ...]
    source_spans: tuple[CapturedSpan, ...]
    capture_closed: bool
    reasons: tuple[str, ...] = ()
    maximum_records: int = 100_000
    schema: str = SCHEMA

    def __post_init__(self):
        _text(self.run_id, "run_id")
        _sha(self.producer_revision, "producer_revision")
        _limit(self.maximum_records)
        if type(self.schema) is not str or self.schema != SCHEMA or type(self.capture_closed) is not bool:
            raise ValueError("exact source-plan schema and closed flag required")
        for name, cls in (("logical_tasks", LogicalTask), ("source_spans", CapturedSpan)):
            rows = getattr(self, name)
            if (type(rows) is not tuple or len(rows) > self.maximum_records
                    or any(type(row) is not cls or type(row.id) is not int or row.id != i
                        for i, row in enumerate(rows, 1))):
                raise ValueError("immutable contiguous source-plan records required")
        if type(self.reasons) is not tuple or len(set(self.reasons)) != len(self.reasons):
            raise ValueError("immutable unique source-plan reasons required")
        for reason in self.reasons: _text(reason, "source-plan reason")
        for task in self.logical_tasks:
            if task.role is not None and (type(task.role) is not str or task.role not in ROLES):
                raise ValueError("known source-plan role or explicit unbound role required")
            _labels(task.labels)
            _generation_ids(task.generation_ids)
            if (type(task.generations_bound) is not bool or type(task.account_entered) is not bool
                    or type(task.bridge_invocations) is not tuple
                    or len(set(task.bridge_invocations)) != len(task.bridge_invocations)
                    or any(type(i) is not int or i < 1 for i in task.bridge_invocations)):
                raise ValueError("immutable source-plan flags and bridge references required")
            for name in ("source_task_id", "financial_span_id"):
                value = getattr(task, name)
                if value is not None and (type(value) is not int or value < 1):
                    raise ValueError("positive source-plan relation identity required")
            for name in ("execution_key", "execution_attempt_id", "reused_from_execution_attempt_id",
                    "exception_type", "window_outcome", "window_exception_type", "interruption_type", "account_outcome"):
                value = getattr(task, name)
                if value is not None: _text(value, name)
            if task.request_contract is not None: _sha(task.request_contract, "request_contract")
            if (type(task.disposition) is not str or task.disposition not in {"PHYSICAL", "ALIAS", "CACHE_HIT"}
                    or type(task.outcome) is not str or task.outcome not in {
                        "NOT_STARTED", "PARTIAL", "COMPLETE", "FAILED", "CANCELLED", "REUSED"}):
                raise ValueError("explicit source-plan disposition and outcome required")

    def metadata(self):
        value = json.loads(json.dumps(asdict(self), allow_nan=False))
        value.update(scope="PLANNER_AND_SOURCE_FACTS_NOT_ACCOUNT_RECONCILIATION",
            full_study_qualified=False, financial_binding_required=False,
            producer_attestation="REQUIRES_SEPARATE_SOURCE_QUALIFICATION")
        return value
