"""Shared generation/physical-task joins; no backend, metric or executor."""
from dataclasses import dataclass

from .source_work_plan import WorkPlanSnapshotV1
from .work_telemetry import ROLES


def _need(value, reason):
    if not value:
        raise ValueError("source work reconciliation: " + reason)


@dataclass(frozen=True, slots=True)
class GenerationDispatch:
    source_span_id: int
    role: str | None
    task_ids: tuple[int, ...]
    terminal: bool
    outcome: str


def claim_physical_execution_attempt(task, attempts):
    """Reject a duplicated supplied execution identity, not an absent identity."""
    if task.execution_attempt_id is not None:
        _need(task.execution_attempt_id not in attempts, "duplicate physical execution attempt ID")
        attempts.add(task.execution_attempt_id)


def validate_reuse_identity(task, origin):
    """Check optional reuse claims without imposing a source-owner policy."""
    if origin is None:
        return
    if task.request_contract is not None:
        _need(task.request_contract == origin.request_contract, "reused task request identity mismatch")
    if task.disposition == "ALIAS":
        _need(task.execution_key is None or task.execution_key == origin.execution_key,
              "alias execution key identity mismatch")
        _need(task.reused_from_execution_attempt_id is None
              or task.reused_from_execution_attempt_id == origin.execution_attempt_id,
              "alias reused attempt identity mismatch")


def reconcile_generation_plan(plan):
    """Validate the independent source roster once, without allocating accounts."""
    _need(type(plan) is WorkPlanSnapshotV1, "typed neutral source plan required")
    tasks = {task.id: task for task in plan.logical_tasks}
    sources = {span.id: span for span in plan.source_spans}
    reasons, consumers, attempts = set(plan.reasons), {}, set()
    if not plan.capture_closed:
        reasons.add("source_capture_open")
    for source in plan.source_spans:
        _need(source.parent_id is None or type(source.parent_id) is int
              and 0 < source.parent_id < source.id and source.parent_id in sources,
              "source parents must be existing earlier spans")
    for task in plan.logical_tasks:
        if task.role not in ROLES:
            reasons.add(f"task_role_unbound:{task.id}")
        if task.outcome in {"NOT_STARTED", "PARTIAL"}:
            reasons.add(f"task_{task.outcome.lower()}:{task.id}")
        if (task.financial_span_id is not None or task.window_outcome is not None
                or task.window_exception_type is not None or task.account_entered
                or task.account_outcome is not None or task.bridge_invocations):
            reasons.add(f"unsupported_financial_owner_scope:{task.id}")
        for generation in task.generation_ids:
            consumers.setdefault(generation, []).append(task.id)
            if generation not in sources or sources[generation].kind != "strategy_evaluation":
                reasons.add(f"generation_source_missing:{task.id}:{generation}")
        if task.generation_ids and not task.generations_bound:
            reasons.add(f"generation_binding_missing:{task.id}")
        if task.disposition == "PHYSICAL":
            if not task.generation_ids or not task.generations_bound:
                reasons.add(f"generation_binding_missing:{task.id}")
            if (task.source_task_id is not None or task.reused_from_execution_attempt_id is not None
                    or task.outcome == "REUSED"):
                reasons.add(f"physical_task_disposition_mismatch:{task.id}")
            claim_physical_execution_attempt(task, attempts)
        else:
            origin = tasks.get(task.source_task_id)
            if (origin is None or origin.id >= task.id or origin.disposition != "PHYSICAL"
                    or origin.outcome != "COMPLETE" or task.outcome != "REUSED"
                    or task.disposition == "CACHE_HIT" and (task.execution_key is None
                        or task.execution_key != origin.execution_key or origin.execution_attempt_id is None
                        or task.reused_from_execution_attempt_id != origin.execution_attempt_id)):
                reasons.add(f"unresolved_{task.disposition.lower()}:{task.id}")
            validate_reuse_identity(task, origin)
    generations = []
    for source in plan.source_spans:
        if source.kind != "strategy_evaluation":
            reasons.add(f"unsupported_source_owner_scope:{source.id}:{source.kind}")
            continue
        ids = tuple(consumers.get(source.id, ()))
        if not ids:
            reasons.add(f"generation_consumers_missing:{source.id}")
        role = None if not ids or tasks[ids[0]].role not in ROLES else tasks[ids[0]].role
        generations.append(GenerationDispatch(source.id, role, ids, source.outcome != "PARTIAL", source.outcome))
    return tasks, sources, tuple(generations), reasons


def claim_physical_tasks(rows, tasks, sources, reasons, *, owner):
    """Join already typed single-task records; identity conflicts always reject."""
    _need(type(owner) is str and owner in {"numba", "numba_portfolio"}, "known physical owner")
    _need(tuple(r.invocation for r in rows) == tuple(range(1, len(rows) + 1)), "contiguous invocation IDs")
    claimed = {}
    for row in rows:
        _need(row.parent_span_id is None or row.parent_span_id in sources, "foreign parent source span")
        if not row.task_ids:
            reasons.add(f"{owner}_task_unbound:{row.invocation}")
            continue
        _need(len(row.task_ids) == 1, "one original physical task per Numba account")
        task = tasks.get(row.task_ids[0])
        _need(task is not None, "foreign Numba request task")
        _need(task.disposition == "PHYSICAL", "nonphysical task cannot claim fresh Numba execution")
        _need(task.id not in claimed, "duplicate/conflicting owner for physical task")
        if task.request_contract is not None:
            _need(task.request_contract == row.request_sha256, "task request identity mismatch")
        parent = row.parent_span_id
        while parent is not None:
            source = sources[parent]
            if source.kind == "strategy_evaluation":
                _need(parent in task.generation_ids, "task/source generation identity mismatch")
            parent = source.parent_id
            _need(parent is None or parent in sources, "foreign source ancestor")
        if task.outcome == "COMPLETE" and (row.preparation_exception_type is not None
                or row.dispatch_outcome in {"FAILED", "CANCELLED"} or row.adapter_exception_type is not None):
            reasons.add(f"task_{owner}_outcome_mismatch:{task.id}")
        claimed[task.id] = row
    return claimed
