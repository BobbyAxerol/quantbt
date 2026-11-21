"""Independent declared task census; never an execution or counter producer.

Expectations come from the caller's workflow/registration, not retained success
rows. Matching them does not authenticate that registration or its producer.
"""
from dataclasses import asdict, dataclass
import json

from .source_work_plan import WorkPlanSnapshotV1
from .source_work_reconciliation import claim_physical_execution_attempt, validate_reuse_identity
from .work_capture import _labels, _limit, _sha, _text
from .work_telemetry import ROLES

SCHEMA = "quantbt.actual_work.expected_task_population.v1"
_DISPOSITIONS = frozenset({"PHYSICAL", "ALIAS", "CACHE_HIT"})


def _need(value, reason):
    if not value:
        raise ValueError("expected work population: " + reason)


def _identity(role, disposition, labels):
    # Python's ordinary tuple equality would conflate False with integer zero.
    return role, disposition, tuple((key, type(value).__name__, value) for key, value in labels)


@dataclass(frozen=True, slots=True)
class ExpectedWorkTaskV1:
    key: str
    role: str
    labels: tuple[tuple[str, str | int | bool | None], ...]
    disposition: str = "PHYSICAL"
    source_key: str | None = None
    request_contract: str | None = None

    def __post_init__(self):
        _text(self.key, "expected key")
        _need(type(self.role) is str and self.role in ROLES, "known expected role")
        _labels(self.labels)
        _need(type(self.disposition) is str and self.disposition in _DISPOSITIONS, "known disposition")
        if self.disposition == "PHYSICAL":
            _need(self.source_key is None, "physical expectation cannot name a reuse source")
        else:
            _text(self.source_key, "reuse source key")
        if self.request_contract is not None:
            _sha(self.request_contract, "expected request contract")


@dataclass(frozen=True, slots=True)
class WorkPopulationManifestV1:
    run_id: str
    producer_revision: str
    registration_sha256: str
    tasks: tuple[ExpectedWorkTaskV1, ...]
    maximum_tasks: int = 100_000
    schema: str = SCHEMA

    def __post_init__(self):
        _text(self.run_id, "run_id")
        _sha(self.producer_revision, "producer_revision")
        _sha(self.registration_sha256, "expectation registration")
        _limit(self.maximum_tasks)
        _need(type(self.schema) is str and self.schema == SCHEMA, "exact population schema")
        _need(type(self.tasks) is tuple and len(self.tasks) <= self.maximum_tasks
            and all(type(task) is ExpectedWorkTaskV1 for task in self.tasks), "bounded immutable expectations")
        keys, identities, fields = {}, set(), {}
        for task in self.tasks:
            _need(task.key not in keys, "duplicate expected logical key")
            signature = _identity(task.role, task.disposition, task.labels)
            _need(signature not in identities, "ambiguous expected task identity")
            identity_fields = tuple(key for key, _ in task.labels)
            group = task.role, task.disposition
            _need(group not in fields or fields[group] == identity_fields,
                "one declared label projection per role/disposition")
            fields[group] = identity_fields
            if task.source_key is not None:
                origin = keys.get(task.source_key)
                _need(origin is not None and origin.disposition == "PHYSICAL",
                    "reuse expectation must name an earlier physical key")
            keys[task.key] = task
            identities.add(signature)

    def metadata(self):
        return json.loads(json.dumps(asdict(self), allow_nan=False))


@dataclass(frozen=True, slots=True)
class WorkPopulationJoinV1:
    manifest: WorkPopulationManifestV1
    plan: WorkPlanSnapshotV1

    def __post_init__(self):
        _need(type(self.manifest) is WorkPopulationManifestV1 and type(self.plan) is WorkPlanSnapshotV1,
            "exact expectation and source snapshots required")
        _need((self.manifest.run_id, self.manifest.producer_revision) ==
            (self.plan.run_id, self.plan.producer_revision), "expectation/source run or producer mismatch")
        _reconcile(self.manifest, self.plan)

    def metadata(self):
        matches, missing, unexpected, reasons = _reconcile(self.manifest, self.plan)
        physical = [task for task in self.plan.logical_tasks if task.disposition == "PHYSICAL"]
        return dict(schema=SCHEMA, scope="DECLARED_LOGICAL_TASK_CENSUS_NOT_EXECUTION_OR_SCORE_QUALIFICATION",
            run_id=self.plan.run_id, producer_revision=self.plan.producer_revision,
            expectation_registration_sha256=self.manifest.registration_sha256,
            expected_tasks=len(self.manifest.tasks), observed_tasks=len(self.plan.logical_tasks),
            population_complete=not missing and not unexpected and not reasons,
            capture_closed=self.plan.capture_closed, matches=[dict(expected_key=key, task_id=task_id)
                for key, task_id in matches], missing_expected_keys=list(missing),
            unexpected_task_ids=list(unexpected), reasons=list(reasons),
            all_physical_tasks_terminal=self.plan.capture_closed and not missing and not unexpected
                and all(task.outcome in {"COMPLETE", "FAILED", "CANCELLED"} for task in physical),
            failed_tasks=[task.id for task in self.plan.logical_tasks if task.outcome == "FAILED"],
            canceled_tasks=[task.id for task in self.plan.logical_tasks if task.outcome == "CANCELLED"],
            unstarted_tasks=[task.id for task in self.plan.logical_tasks if task.outcome == "NOT_STARTED"],
            partial_tasks=[task.id for task in self.plan.logical_tasks if task.outcome == "PARTIAL"],
            expectations=self.manifest.metadata(), source_plan=self.plan.metadata(),
            producer_attestation="REQUIRES_SEPARATE_EXPECTATION_AND_SOURCE_QUALIFICATION",
            counter_qualification="ROUTE_LEDGER_AND_MEASUREMENT_JOIN_REQUIRED",
            financial_qualification="NOT_ESTABLISHED_BY_TASK_CENSUS", whole_study_qualified=False)


def _reconcile(manifest, plan):
    expected, projections = {}, {}
    for task in manifest.tasks:
        expected[_identity(task.role, task.disposition, task.labels)] = task
        projections[task.role, task.disposition] = tuple(key for key, _ in task.labels)
    matches, matched, unexpected, reasons, attempts = [], {}, [], set(plan.reasons), set()
    if not plan.capture_closed:
        reasons.add("source_capture_open")
    for task in plan.logical_tasks:
        if task.disposition == "PHYSICAL":
            claim_physical_execution_attempt(task, attempts)
        fields = projections.get((task.role, task.disposition))
        values = dict(task.labels)
        if fields is None or any(field not in values for field in fields):
            unexpected.append(task.id)
            continue
        wanted = expected.get(_identity(task.role, task.disposition, tuple((field, values[field]) for field in fields)))
        if wanted is None:
            unexpected.append(task.id)
            continue
        _need(wanted.key not in matched, "duplicate observed task population identity")
        matched[wanted.key] = task
        matches.append((wanted.key, task.id))
        if wanted.request_contract is not None and task.request_contract != wanted.request_contract:
            reasons.add("request_identity_mismatch:" + wanted.key)
        if wanted.disposition == "PHYSICAL":
            if (task.source_task_id is not None or task.reused_from_execution_attempt_id is not None
                    or task.outcome == "REUSED"):
                reasons.add("physical_disposition_mismatch:" + wanted.key)
        elif task.outcome != "REUSED":
            reasons.add("reuse_outcome_mismatch:" + wanted.key)
    for wanted in manifest.tasks:
        task, origin = matched.get(wanted.key), matched.get(wanted.source_key)
        if task is not None and wanted.source_key is not None and (
                origin is None or task.source_task_id != origin.id or origin.id >= task.id):
            reasons.add("reuse_source_mismatch:" + wanted.key)
        elif task is not None and wanted.source_key is not None:
            if origin.outcome != "COMPLETE":
                reasons.add("reuse_origin_not_complete:" + wanted.key)
            validate_reuse_identity(task, origin)
            if task.disposition == "CACHE_HIT":
                _need(task.execution_key is None or task.execution_key == origin.execution_key,
                    "cache execution key identity mismatch")
                _need(task.reused_from_execution_attempt_id is None
                    or task.reused_from_execution_attempt_id == origin.execution_attempt_id,
                    "cache execution attempt identity mismatch")
    missing = tuple(task.key for task in manifest.tasks if task.key not in matched)
    return tuple(matches), missing, tuple(unexpected), tuple(sorted(reasons))


def reconcile_work_population(manifest, plan):
    """Join caller expectations without deriving them from observed successes."""
    return WorkPopulationJoinV1(manifest, plan)
