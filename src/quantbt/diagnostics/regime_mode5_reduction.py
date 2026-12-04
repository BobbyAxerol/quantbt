"""Bounded, prefix-resumable reduction of paid-for continuous Mode 5 paths."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite

from quantbt.core.runtime_governance import RuntimeCancellationV1
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record
from quantbt.optimization.space import stable_params_key

from .access import AccessWitness
from .apf.errors import EvidenceError, ResourceLimit
from .contracts import DiagnosticObservation, require_diagnostic_access
from .regime_catalog import bind_regime_evidence_source
from .regime_mode5_continuous import _PREFIX, _WHOLE, _prepare_study, _reduce_original_trial, _require_cohort
from .regime_mode5_panel import _mode5_inputs
from .research_contracts import DiagnosticResearch


_PLAN = "quantbt.ri.frozen_mode5_reduction_plan.v1"
_PREFIX_SCHEMA = "quantbt.ri.frozen_mode5_reduction_prefix.v1"
_REDUCER = "canonical_continuous_observed_daily_v1"


@dataclass(frozen=True, slots=True)
class FrozenMode5Reduction:
    status: str
    checkpoint: Record
    observations: tuple[DiagnosticObservation, ...] | None = None
    research: DiagnosticResearch | None = None


def _prepare(owner, study, archive_witness, cohort_witness):
    require_diagnostic_access(owner.access)
    if (type(study) is not Record or type(archive_witness) is not AccessWitness
            or type(cohort_witness) is not AccessWitness):
        raise TypeError("sealed Mode 5 study and typed archive and cohort witnesses required")
    owner.access.require(archive_witness)
    owner.access.require(cohort_witness)
    expected = bind_regime_evidence_source(study.identity, role=archive_witness.role, start_ns=archive_witness.start_ns,
                                           end_ns=archive_witness.end_ns, ready_ns=archive_witness.ready_ns)
    if expected != archive_witness or archive_witness.role != cohort_witness.role:
        raise PermissionError("archive grant must bind the exact frozen study and cohort role")
    raw, runtime, bound, window = _prepare_study(owner, study)
    _require_cohort(cohort_witness, bound, window)
    if (archive_witness.start_ns > bound["witness"]["start_ns"]
            or archive_witness.end_ns < bound["stop_ns"]
            or archive_witness.ready_ns < cohort_witness.ready_ns):
        raise PermissionError("study archive witness omits the original full account and availability")
    return raw, runtime, bound


def _plan(study, runtime, bound, archive_witness, cohort_witness, maximum_workers, maximum_bytes):
    sampler = runtime["sampler"]
    roster = [row["trial_id"] for row in runtime["trial_ledger"]]
    if roster != [row["trial_id"] for row in sampler["rows"]]:
        raise EvidenceError("retained sampler order differs from the frozen trial roster")
    events = [event for row in sampler["rows"] for event in (
        ("ask", row["trial_id"]), ("tell", row["trial_id"], row["state"], row["objective"]),
    )]
    trace = sha256(stable_params_key({"events": events}).encode()).hexdigest()
    if trace != sampler["ask_tell_digest"]:
        raise EvidenceError("original sequential ask/tell trace cannot be reconstructed")
    return Record.of(dict(schema=_PLAN, study_id=study.identity, archive_witness=archive_witness.identity,
        cohort_witness=cohort_witness.identity, provider_id=digest(bound["source"]),
        evaluator_id=digest(bound["execution"]), runtime_binding_id=runtime["runtime_binding_identity"],
        sampler=dict(recipe=sampler["recipe"], schedule=runtime["optimizer_schedule"], seed=sampler["seed"],
                     trace_sha256=trace, trajectory_scope=sampler["resume"],
                     geometry_rng_draws=sampler.get("rng_draws_added_by_geometry")),
        retention_id=digest(runtime["compute_bill"]), reducer=_REDUCER,
        roster=roster,
        maximum_workers=maximum_workers, maximum_bytes=maximum_bytes))


def register_mode5_reduction(owner, study, *, archive_witness, cohort_witness, maximum_workers=2, maximum_bytes=None):
    """Register one diagnostic read of the exact original tuple and full attempt roster."""
    if maximum_bytes is None:
        maximum_bytes = owner.budget.max_account_bytes
    _bounds(owner, maximum_workers, maximum_bytes)
    _, runtime, bound = _prepare(owner, study, archive_witness, cohort_witness)
    return _plan(study, runtime, bound, archive_witness, cohort_witness, maximum_workers, maximum_bytes)


def _bounds(owner, workers, maximum_bytes):
    if type(workers) is not int or workers not in (1, 2):
        raise ResourceLimit("frozen Mode 5 reduction supports one or two workers")
    if type(maximum_bytes) is not int or not 1 <= maximum_bytes <= owner.budget.max_account_bytes:
        raise ResourceLimit("frozen Mode 5 prefix byte limit exceeds the current admission")


def _initial_prefix(checkpoint, expected_id, plan, roster, archive, maximum):
    if checkpoint is None:
        if expected_id is not None:
            raise EvidenceError("checkpoint identity requires an exact checkpoint")
        return []
    if type(checkpoint) is not Record or checkpoint.identity != expected_id:
        raise EvidenceError("exact reviewed frozen Mode 5 checkpoint identity required")
    if len(checkpoint.payload.encode()) > maximum:
        raise ResourceLimit("frozen Mode 5 partial payload exceeds the registered limit")
    value = checkpoint.data
    if (set(value) != {"schema","plan_id","rows"} or value["schema"] != _PREFIX_SCHEMA
            or value["plan_id"] != plan.identity or type(value["rows"]) is not list
            or len(value["rows"]) > len(roster)):
        raise EvidenceError("frozen Mode 5 checkpoint differs from the registered prefix")
    rows = value["rows"]
    for row, ordinal in zip(rows, roster[:len(rows)], strict=True):
        if type(row) is not dict or set(row) != {"trial_id","daily","reason","source_id"} or row["trial_id"] != ordinal:
            raise EvidenceError("checkpoint rows do not match immutable trial order")
        account = archive.get(str(ordinal))
        if row["source_id"] != (account["query"] if account is not None else None):
            raise EvidenceError("checkpoint row differs from the retained trial path")
        daily = row["daily"]
        if daily is None:
            if type(row["reason"]) is not str or not row["reason"]:
                raise EvidenceError("checkpoint must preserve a missing attempt disposition")
        elif (row["reason"] is not None or account is None or type(daily) is not list or len(daily) != 2
                or any(type(column) is not list for column in daily)
                or not len(daily[0]) == len(daily[1]) > 0
                or any(type(time) is not int for time in daily[0])
                or any(type(value) not in (float, int) or not isfinite(value) for value in daily[1])):
            raise EvidenceError("invalid retained daily checkpoint columns")
    return rows


def _checkpoint(plan, rows, maximum):
    record = Record.of(dict(schema=_PREFIX_SCHEMA, plan_id=plan.identity, rows=rows))
    if len(record.payload.encode()) > maximum:
        raise ResourceLimit("frozen Mode 5 partial payload exceeds the registered limit")
    return record


def reduce_frozen_mode5(owner, study, *, plan, archive_witness, cohort_witness, workers=1,
                        checkpoint=None, expected_checkpoint_id=None, attempt_limit=None, cancellation=None):
    """Reduce independent retained paths in original order with a bounded commit prefix."""
    if type(plan) is not Record:
        raise TypeError("immutable frozen Mode 5 reduction plan required")
    config = plan.data
    _bounds(owner, workers, config.get("maximum_bytes"))
    if (config.get("schema") != _PLAN or type(config.get("maximum_workers")) is not int
            or not workers <= config["maximum_workers"] <= 2 or config.get("reducer") != _REDUCER):
        raise EvidenceError("worker or reducer version differs from the registered plan")
    if attempt_limit is not None and (type(attempt_limit) is not int or attempt_limit < 1):
        raise ResourceLimit("a positive attempt limit is required")
    if cancellation is not None and type(cancellation) is not RuntimeCancellationV1:
        raise TypeError("typed runtime cancellation token required")
    raw, runtime, bound = _prepare(owner, study, archive_witness, cohort_witness)
    if plan != _plan(study, runtime, bound, archive_witness, cohort_witness,
                     config["maximum_workers"], config["maximum_bytes"]):
        raise EvidenceError("requested provider, evaluator, sampler or retention differs from the frozen tuple")
    maximum = config["maximum_bytes"]
    attempts = runtime["trial_ledger"]
    rows = _initial_prefix(checkpoint, expected_checkpoint_id, plan, config["roster"], raw["accounts"], maximum)
    prefix_bytes = len(_checkpoint(plan, rows, maximum).payload.encode())

    def reduce_one(trial):
        _, values, reason = _reduce_original_trial(owner, raw, bound, trial)
        ordinal = trial["trial_id"]
        account = raw["accounts"].get(str(ordinal))
        return dict(trial_id=ordinal, daily=list(values) if values is not None else None, reason=reason,
                    source_id=account["query"] if account is not None else None)

    end = len(attempts) if attempt_limit is None else min(len(attempts), len(rows) + attempt_limit)
    canceled = cancellation is not None and cancellation.canceled
    if not canceled and len(rows) < end:
        pool = ThreadPoolExecutor(workers, thread_name_prefix="quantbt-ri-frozen") if workers > 1 else nullcontext()
        with pool as executor:
            for index in range(len(rows), end, workers):
                if cancellation is not None and cancellation.canceled:
                    canceled = True
                    break
                batch = attempts[index:min(end, index + workers)]
                reduced = map(reduce_one, batch) if executor is None else executor.map(reduce_one, batch)
                for row in reduced:
                    prefix_bytes += len(Record.of(row).payload.encode()) + bool(rows)
                    if prefix_bytes > maximum:
                        raise ResourceLimit("frozen Mode 5 partial payload exceeds the registered limit")
                    rows.append(row)
    result = _checkpoint(plan, rows, maximum)
    if len(rows) < len(attempts):
        return FrozenMode5Reduction("CANCELED" if canceled else "PARTIAL", result)
    retained = [(trial, row["daily"], row["reason"]) for trial, row in zip(attempts, rows, strict=True)]
    observed, research = _mode5_inputs(owner, study.identity, _WHOLE, _PREFIX, cohort_witness, retained,
                                       runtime["sampler"]["requested_trials"])
    return FrozenMode5Reduction("COMPLETE", result, observed, research)
