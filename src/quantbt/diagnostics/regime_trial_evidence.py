"""Read-only registration and coverage for one frozen regime candidate bank."""

from collections import Counter
from dataclasses import asdict, replace

from quantbt.mode5.dossier.records import Record

from .contracts import DiagnosticObservation, require_diagnostic_access
from .identity import digest
from .regime_catalog import _is_sha256, require_regime_catalog_sources
from .research_contracts import DiagnosticResearch


_BANK = "quantbt.ri.regime_candidate_bank.v1"
_LEDGER = "quantbt.ri.regime_trial_ledger.v1"
_PATHS = {"CONTINUOUS_ACCOUNT_ATTRIBUTION", "INDEPENDENT_RESET_ENVIRONMENTS"}


def freeze_regime_trial_ledger(research, observations, *, path_kind):
    """Bind existing attempt and observation identities into a catalog record."""
    if not isinstance(research, DiagnosticResearch) or type(observations) is not tuple or any(
        not isinstance(row, DiagnosticObservation) for row in observations
    ):
        raise TypeError("typed diagnostic research and immutable observation tuple required")
    if type(path_kind) is not str or path_kind not in _PATHS:
        raise ValueError("explicit supported evaluation path kind required")
    snapshot = dict(
        context_id=research.context_id, witness=asdict(research.witness),
        source_ref=research.source_ref, view=research.view, requested_trials=research.requested_trials,
        trials=[asdict(trial) for trial in research.trials],
        observations=sorted((row.evaluation_id, digest(asdict(row))) for row in observations),
        path_kind=path_kind,
    )
    return Record.of(dict(schema=_LEDGER, path_kind=path_kind, context_id=research.context_id,
                          snapshot_id=digest(snapshot)))


def _admit_bank(owner, bank):
    required = {"schema", "context_id", "geometry_id", "objective", "path_kind", "candidate_ids"}
    if type(bank) is not dict or set(bank) != required or bank["schema"] != _BANK:
        raise ValueError("versioned frozen candidate bank required")
    if type(bank["path_kind"]) is not str or bank["path_kind"] not in _PATHS:
        raise ValueError("explicit supported bank evaluation path kind required")
    context = owner.context
    objective = dict(metric_id=context.primary_metric, unit=dict(context.metric_units)[context.primary_metric],
                     direction=context.direction)
    if (bank["context_id"] != context.identity or bank["geometry_id"] != owner.geometry.identity
            or bank["objective"] != objective):
        raise ValueError("bank context, active schema or objective differs from the diagnostic contract")
    members = bank["candidate_ids"]
    if (type(members) is not list or not members or len(members) > owner.budget.max_observations
            or any(not _is_sha256(candidate) for candidate in members)
            or len(set(members)) != len(members)):
        raise ValueError("bounded distinct canonical effective candidate IDs required")
    return members


def _coverage(rows, research, bank, metric):
    by_id = {row.evaluation_id: row for row in rows}
    members = set(bank)
    linked, supported_ids, off_bank, eligible_evaluations = set(), set(), set(), set()
    attempts = []
    window = research.witness.start_ns, research.witness.end_ns
    for trial in research.trials:
        row = by_id.get(trial.evaluation_id)
        candidate_id, active_axes = None, None
        if row is not None:
            linked.add(row.evaluation_id)
            candidate_id, active_axes = row.point.identity, row.point.active_names
            if candidate_id not in members:
                off_bank.add(candidate_id)
        if trial.status != "COMPLETE":
            eligibility = "ATTEMPT_" + trial.status
        elif candidate_id not in members:
            eligibility = "OUTSIDE_FROZEN_BANK"
        elif (row.witness.start_ns, row.witness.end_ns) != window:
            eligibility = "SCORED_WINDOW_MISMATCH"
        elif row.metrics.data[metric] is None:
            eligibility = "PRIMARY_METRIC_UNAVAILABLE"
        else:
            eligibility = "ELIGIBLE_RETAINED_SCALAR"
            supported_ids.add(candidate_id)
            eligible_evaluations.add(row.evaluation_id)
        attempts.append(dict(trial_id=trial.trial_id, ordinal=trial.ordinal, status=trial.status,
                             reason=trial.reason, evaluation_id=trial.evaluation_id,
                             candidate_id=candidate_id, active_axes=active_axes, eligibility=eligibility))

    # Repeated attempt links to the same evaluation never create new support.
    supported = [candidate for candidate in bank if candidate in supported_ids]
    missing = [candidate for candidate in bank if candidate not in supported_ids]
    unlinked = sorted(by_id.keys() - linked)
    status = "COMPLETE" if not missing and not unlinked else "PARTIAL" if supported else "UNAVAILABLE"
    return dict(
        status=status, candidate_ids=bank, supported_candidate_ids=supported, missing_candidate_ids=missing,
        off_bank_candidate_ids=sorted(off_bank), unlinked_observation_ids=unlinked,
        distinct_eligible_evaluations=len(eligible_evaluations),
        status_counts=dict(Counter(trial.status for trial in research.trials)),
        declared_trial_budget=research.requested_trials, attempts=attempts,
    )


def qualify_regime_panel(owner, observations, *, research, catalog, bank_ref, ledger_ref,
                         partition_ref=None, paths_ref=None, geometry_ref=None):
    from .researcher import require_research

    require_diagnostic_access(owner.access)
    if not isinstance(research, DiagnosticResearch) or research.context_id != owner.context.identity:
        raise ValueError("matching typed research context required")
    owner.access.require(research.witness)
    if (partition_ref is None) != (paths_ref is None):
        raise ValueError("regime partition and retained paths must be supplied together")
    if geometry_ref is not None and partition_ref is None:
        raise ValueError("regime geometry requires the retained panel")
    panel_refs = (partition_ref, paths_ref) if partition_ref is not None else ()
    optional_refs = panel_refs + ((geometry_ref,) if geometry_ref is not None else ())
    bank_witness, ledger_witness, *panel_witnesses = require_regime_catalog_sources(
        catalog, owner.access, bank_ref, ledger_ref, *optional_refs,
    )
    cohort = research.witness
    if any((witness.role, witness.start_ns, witness.end_ns) != (cohort.role, cohort.start_ns, cohort.end_ns)
           or witness.ready_ns < cohort.ready_ns for witness in panel_witnesses):
        raise PermissionError("regime partition and paths must cover the exact role, window and availability")
    if bank_witness.ready_ns >= cohort.start_ns:
        raise PermissionError("common bank must be available before the scored window")
    if (ledger_witness.role != cohort.role or ledger_witness.start_ns > cohort.start_ns
            or ledger_witness.end_ns < cohort.end_ns or ledger_witness.ready_ns < cohort.ready_ns):
        raise PermissionError("ledger source must cover the declared trial role, interval and readiness")

    bank = catalog.require_ref(bank_ref)
    members = _admit_bank(owner, bank)
    rows = owner._qualified_observations(observations)
    if any(row.witness.ready_ns > cohort.ready_ns for row in rows):
        raise PermissionError("frozen trial ledger precedes a retained observation")
    # Account, sampler and dossier data belong to other diagnostic views.
    ledger = replace(research, accounts=(), dossier=None, dossier_geometry_ref=None, sampler_telemetry=None)
    require_research(owner, rows, ledger)
    frozen = freeze_regime_trial_ledger(ledger, rows, path_kind=bank["path_kind"])
    if catalog.require_ref(ledger_ref) != frozen.data:
        raise ValueError("trial ledger or observations differ from the registered snapshot and evaluation path")
    coverage = _coverage(rows, ledger, members, owner.context.primary_metric)
    result = dict(
        schema="quantbt.ri.regime_panel_preflight.v1",
        context_id=owner.context.identity, geometry_id=owner.geometry.identity,
        objective=bank["objective"], path_kind=bank["path_kind"],
        bank_id=Record.of(bank).identity, ledger_snapshot_id=frozen.data["snapshot_id"],
        access_id=owner.access.identity, cutoff_ns=owner.access.cutoff_ns, role=cohort.role,
        window=dict(start_ns=cohort.start_ns, end_ns=cohort.end_ns), view=ledger.view,
        refs=dict(bank=bank_ref, ledger=ledger_ref),
        coverage=coverage,
        panel=dict(status="MISSING_PREREQUISITES",
                   reasons=["CANDIDATE_REGIME_CELLS_REQUIRED", "COMPARABLE_PATH_AND_PARTITION_EVIDENCE_REQUIRED"]),
    )
    if panel_refs:
        from .regime_parameter_panel import describe_regime_panel

        result["panel"] = describe_regime_panel(owner, result, rows, catalog, *panel_refs)
    if geometry_ref is not None:
        from .geometry.regime import describe_regime_geometry

        member_ids = set(members)
        points = {row.point.identity: row.point for row in rows if row.point.identity in member_ids}
        result["geometry"] = describe_regime_geometry(result["panel"], catalog.require_ref(geometry_ref),
            bank_id=result["bank_id"], ledger_snapshot_id=result["ledger_snapshot_id"],
            candidates=members, work_budget=owner.budget.max_observations,
            geometry=owner.geometry, points=points)
        result["geometry"]["plan_ref"] = geometry_ref
    result = Record.of(result)
    if len(result.payload.encode()) > owner.budget.max_report_bytes:
        raise ValueError("regime preflight report byte budget exceeded; evidence not truncated")
    catalog.verify_current()
    return result
