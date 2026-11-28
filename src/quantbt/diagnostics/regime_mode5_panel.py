"""Read a sealed Mode 5 reset calibration through the existing RI panel."""

from collections import defaultdict
from math import isfinite
from statistics import mean

from quantbt.mode5.decision_report import DecisionReport
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record
from quantbt.mode5.evaluation import array_identity
from quantbt.mode5.integration_contracts import Mode5Calibration

from .contracts import DiagnosticContext, DiagnosticObservation
from .regime_parameter_panel import MODE5_RESET_SCHEMA  # Public retained-path schema
from .research_contracts import DiagnosticResearch, DiagnosticTrial

MODE5_RESET_PROFILE = "MODE5_ORIGINAL_ENDPOINT_DAILY_RESET_V1"
_STUDY = "quantbt.ri.mode5_reset_study.v1"
_METRIC = "net_simple_mean.v1"
_DAY = 86_400_000_000_000


def freeze_mode5_reset_study(result, calibration):
    """Detach original reset observations and their separate retention clock."""
    if type(calibration) is not Mode5Calibration or not calibration.retain_ri_reset_clock:
        raise ValueError("sealed Mode 5 reset calibration with opted-in daily clock required")
    calibration.catalog.verify_current()
    calibration.dossier.verify(calibration.catalog)
    calibration.plan.verify(calibration.dossier)
    wf = result.metadata["walk_forward"]
    runtime = wf["mode5_diagnostics_first"]
    decision = DecisionReport.read(runtime, selected_params=wf["best_trial"]["params"])
    if ((runtime["dossier_id"], runtime["calibration_plan_id"], runtime["runtime_binding_identity"]) !=
            (calibration.dossier.record.identity, calibration.plan.record.identity, calibration.binding.identity)):
        raise ValueError("actual Mode 5 result differs from the sealed calibration and binding")
    selected = runtime["selected_audit"]
    index = result.equity.index
    retained = runtime["ri_reset_clock"]
    clocks = retained["search"]
    paths = {str(row["trial_id"]): dict(observations=list(row["observations"]), clocks=clocks[str(row["trial_id"])])
             for row in runtime["trial_ledger"] if "observations" in row}
    if set(paths) != set(clocks) or len(selected) != len(retained["selected_replay"]):
        raise ValueError("original Mode 5 observations and retained clocks disagree")
    return Record.of(dict(schema=_STUDY, context=calibration.dossier.record.data["context"],
        binding=calibration.binding.data, decision=decision.record.data, paths=paths,
        selected_replay=dict(observations=list(selected), clocks=retained["selected_replay"]),
        final_account=dict(scope=runtime["final_account_policy"], equity_id=array_identity(result.equity),
            opening_equity=float(result.initial_capital), final_equity=float(result.equity.iloc[-1]),
            start_ns=int(index[0].value), end_ns=int(index[-1].value), marks=len(index))))


def mode5_reset_context(study):
    """Return the RI context for the sealed original calibration provenance."""
    if not isinstance(study, Record):
        raise TypeError("frozen Mode 5 study record required")
    source = study.data["context"]
    return DiagnosticContext(source["alpha"], source["data"], source["economics"], MODE5_RESET_PROFILE,
        ((_METRIC, "decimal_return"),), _METRIC, "maximize", "frozen-mode5-development-bank")


def _study(study, environment_id, budget):
    raw = study.data
    if raw["schema"] != _STUDY:
        raise ValueError("original Mode 5 reset study profile required")
    runtime = DecisionReport(Record.of(raw["decision"])).record.data["runtime"]
    binding = raw["binding"]
    identity = Record.of(binding).identity
    if (binding["schema"] != "quantbt.mode5.public_binding.v1"
            or runtime["runtime_binding_identity"] != identity or raw["context"]["scope"] != identity
            or runtime["environment_account_policy"] != "independent_reset_flat_v1"
            or runtime["status"] != "SELECTED_REPLAY_VERIFIED"
            or runtime["optimizer_schedule"] != "sequential_exact"
            or len(runtime["trial_ledger"]) > budget
            or len(binding["windows"]) > budget):
        raise ValueError("Mode 5 study differs from the admitted reset calibration")
    environments = {w["environment_id"]: (i, w) for i, w in enumerate(binding["windows"])}
    if len(environments) != len(binding["windows"]) or environment_id not in environments:
        raise ValueError("exact original Mode 5 environment required")
    i, window = environments[environment_id]
    selected = raw["selected_replay"]
    selected_row = next(row for row in runtime["trial_ledger"]
                        if row.get("candidate_id") == runtime["selected_params_digest"] and row["state"] == "COMPLETE")
    searched = raw["paths"][str(selected_row["trial_id"])]
    if (len(selected["observations"]) != len(environments) or len(selected["clocks"]) != len(environments)
            or selected["clocks"] != searched["clocks"]
            or any(any(a[key] != b[key] for key in ("finance", "utility", "psr", "daily_returns"))
                   for a, b in zip(selected["observations"], searched["observations"], strict=True))
            or raw["final_account"]["scope"] != "original_endpoint_full_development_v1"):
        raise ValueError("Mode 5 selected replay or final account differs from its original scope")
    paths = raw["paths"]
    seen = set()
    retained = []
    for trial in runtime["trial_ledger"]:
        key = str(trial["trial_id"])
        payload = paths.get(key)
        if payload is None:
            if "observations" in trial:
                raise ValueError("original Mode 5 observation path omitted")
            retained.append((trial, None, "NO_ORIGINAL_OBSERVATION"))
            continue
        seen.add(key)
        observations, clocks = payload["observations"], payload["clocks"]
        if (len(observations) != len(environments) or len(clocks) != len(environments)
                or digest(observations) != trial["evaluation_ref"]
                or any(observation["account_identity"] != retained["finance"]["equity"]
                       for observation, retained in zip(observations, trial["observations"], strict=True))):
            raise ValueError("Mode 5 retained observations differ from the original trial")
        observed, clock = observations[i], clocks[i]
        start = window["start_ns"] - binding["metrics"]["bar_interval_ns"]
        end = window["end_ns"]
        if ((clock["start_ns"], clock["end_ns"]) != (start, end)
                or clock["disposition"] not in {"OBSERVED", "TERMINAL"}):
            raise ValueError("Mode 5 retained clock differs from the sealed reset window")
        ends, partial = clock["ends_ns"], clock["partial"]
        values = observed["daily_returns"]
        if (len(ends) > budget or len(ends) != len(partial) or len(ends) != len(values)
                or any(type(v) is not bool for v in partial)
                or any(type(t) is not int for t in ends)
                or any(type(r) not in (int, float) or not isfinite(r) or r < -1 for r in values)
                or any(a >= b for a, b in zip((start, *ends), ends))):
            raise ValueError("Mode 5 retention has invalid timestamps, coverage or returns")
        count = end // _DAY - window["start_ns"] // _DAY + 1
        if clock["disposition"] == "TERMINAL":
            retained.append((trial, None, "TERMINAL_ACCOUNT"))
        elif not ends or ends[-1] != end or len(ends) != count or any(partial):
            retained.append((trial, None, "INCOMPLETE_OBSERVED_DAILY_SUPPORT"))
        elif any(b-a != _DAY for a, b in zip((start, *ends), ends)):
            raise ValueError("Mode 5 retained clock does not cover full UTC observed days")
        else:
            retained.append((trial, (ends, values), None))
    if seen != paths.keys():
        raise ValueError("Mode 5 retained path includes an unknown trial")
    return raw, runtime, window, retained


def mode5_reset_inputs(owner, study, environment_id, witness):
    """Build canonical RI observation and trial-ledger inputs from original Mode 5."""
    if owner.context != mode5_reset_context(study):
        raise ValueError("Mode 5 study differs from the exact RI diagnostic context")
    owner.access.require(witness)
    raw, runtime, window, retained = _study(study, environment_id, owner.budget.max_observations)
    original = window["witness"]
    start = window["start_ns"] - raw["binding"]["metrics"]["bar_interval_ns"]
    if ((witness.start_ns, witness.end_ns, witness.role) != (start, window["end_ns"], original["role"])
            or witness.ready_ns < original["ready_ns"]):
        raise PermissionError("exact role, clock and maturity of the original Mode 5 environment required")
    return _mode5_inputs(owner, study.identity, environment_id, "mode5-reset", witness,
                         retained, runtime["sampler"]["requested_trials"])


def _mode5_inputs(owner, identity, environment_id, prefix, witness, retained, budget):
    rows, attempts = [], []
    for trial, path, reason in retained:
        ordinal = trial["trial_id"]
        evaluation = None
        status = trial["state"]
        if trial.get("effective_params") is not None and (status == "COMPLETE" or path is not None):
            evaluation = f"{environment_id}/{ordinal}"
            rows.append(DiagnosticObservation.from_params(geometry=owner.geometry, params=trial["effective_params"],
                metrics={_METRIC: mean(path[1]) if path is not None else None}, context_id=owner.context.identity,
                evaluation_id=evaluation, witness=witness,
                source_ref=f"{prefix}:{identity}:{environment_id}:{trial['evaluation_ref']}"))
        attempts.append(DiagnosticTrial(str(ordinal), ordinal, status, evaluation,
            (trial.get("reason") or trial.get("error_type") or reason or "ORIGINAL_ATTEMPT_UNAVAILABLE")
            if status != "COMPLETE" else None))
    research = DiagnosticResearch(owner.context.identity, witness, identity, view="full_development",
        trials=tuple(attempts), requested_trials=budget)
    return tuple(rows), research


def project_mode5_reset(study, *, environment_id, owner, admitted, rows, intervals):
    """Reconcile the reader inputs to source-bound financial observation and scope."""
    frozen = Record.of(study)
    raw, runtime, window, retained = _study(frozen, environment_id, owner.budget.max_observations)
    if owner.context != mode5_reset_context(frozen):
        raise ValueError("Mode 5 retained paths differ from the original market or economics")
    candidates = [owner.geometry.resolve(row["params"]).identity for row in raw["binding"]["warm_start"]]
    if (not candidates or candidates != admitted["coverage"]["candidate_ids"]
            or len(candidates) != len(set(candidates))):
        raise ValueError("Mode 5 bank must match the original coordinate-only registration")
    start = window["start_ns"] - raw["binding"]["metrics"]["bar_interval_ns"]
    if (admitted["window"] != dict(start_ns=start, end_ns=window["end_ns"])
            or admitted["role"] != window["witness"]["role"] or admitted["view"] != "full_development"):
        raise ValueError("Mode 5 report scope differs from its original reset environment")
    paths, dispositions = _project_mode5_paths(
        frozen.identity, environment_id, "mode5-reset", window["witness"]["ready_ns"],
        owner, admitted, rows, intervals, retained)
    provenance = dict(profile=MODE5_RESET_PROFILE, study_id=frozen.identity, environment_id=environment_id,
        decision_id=Record.of(raw["decision"]).identity, chosen_candidate_id=runtime["selected_params_digest"],
        objective=dict(formula=runtime["decision"]["formula_identity"],
                       selector=runtime["decision"]["resolved_selector"], channel=runtime["decision"]["channel"]),
        selected_replay_id=Record.of(raw["selected_replay"]).identity, final_account=raw["final_account"], dispositions=dispositions)
    return paths, provenance


def _project_mode5_paths(identity, environment_id, prefix, ready, owner, admitted, rows, intervals, retained):
    clock = list(intervals.values())
    ends = [item["end_ns"] for item in clock]
    attempts = {item["trial_id"]: item for item in admitted["coverage"]["attempts"]}
    observations = {row.evaluation_id: row for row in rows}
    paths, dispositions = [], []
    if set(attempts) != {str(trial["trial_id"]) for trial, _, _ in retained}:
        raise ValueError("Mode 5 report trial membership differs from the original decision")
    for trial, path, reason in retained:
        ordinal = trial["trial_id"]
        attempt = attempts[str(ordinal)]
        params = trial.get("effective_params")
        candidate = owner.geometry.resolve(params).identity if params is not None else None
        expected_evaluation = f"{environment_id}/{ordinal}" if params is not None and (
            trial["state"] == "COMPLETE" or path is not None) else None
        if ((attempt["ordinal"], attempt["status"], attempt["evaluation_id"]) !=
                (ordinal, trial["state"], expected_evaluation)
                or (expected_evaluation is not None and attempt["candidate_id"] != candidate)):
            raise ValueError("Mode 5 report attempt differs from the original trial or effective candidate")
        evaluation = attempt["evaluation_id"]
        if evaluation is not None:
            observation = observations[evaluation]
            ref = f"{prefix}:{identity}:{environment_id}:{trial['evaluation_ref']}"
            if (observation.source_ref != ref or observation.witness.ready_ns < ready
                    or observation.metrics.data[_METRIC] != (mean(path[1]) if path is not None else None)):
                raise ValueError("Mode 5 report differs from the original observation, maturity or metric")
        if path is not None and path[0] != ends:
            raise ValueError("Mode 5 partition differs from the original measured daily clock")
        status = reason or "OBSERVED"
        if path is not None and attempt["eligibility"] == "ELIGIBLE_RETAINED_SCALAR":
            samples, supports = [], defaultdict(list)
            for interval, value in zip(clock, path[1], strict=True):
                samples.append(dict(interval_id=interval["id"], net_simple_return=value))
                supports[interval["state"]].append((interval["id"], value))
            cells = []
            for state, pairs in supports.items():
                ids, values = zip(*pairs)
                cells.append(dict(state=state, interval_ids=list(ids), value=mean(values)))
            paths.append(dict(evaluation_id=evaluation, candidate_id=candidate, source_ref=ref,
                              samples=samples, cells=cells))
        dispositions.append(dict(trial_id=ordinal, source_candidate_id=trial.get("candidate_id"),
            effective_candidate_id=candidate, state=trial["state"], reason=trial.get("reason") or trial.get("error_type"),
            observation_status=status, environment_id=environment_id))
    return paths, dispositions
