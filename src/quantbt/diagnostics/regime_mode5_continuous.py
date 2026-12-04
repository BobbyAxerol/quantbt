"""Source-bound descriptive RI cells from original continuous Mode 5 accounts."""

from math import isfinite

import numpy as np

from quantbt.metrics.report_contracts import ReportingContractV1
from quantbt.metrics.reporting.inputs import derived_returns
from quantbt.mode5.continuous import CONTINUOUS_POLICY, DAY_NS
from quantbt.mode5.continuous_binding import ContinuousMode5Calibration, restore_geometry
from quantbt.mode5.continuous_retention import ContinuousAccountRetention
from quantbt.mode5.decision_report import DecisionReport
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record
from quantbt.mode5.evaluation import array_identity

from .contracts import DiagnosticContext
from .regime_mode5_panel import _mode5_inputs, _project_mode5_paths


_PROFILE = "MODE5_ORIGINAL_ENDPOINT_DAILY_CONTINUOUS_V1"
_STUDY = "quantbt.ri.mode5_continuous_study.v1"
_PREFIX = "mode5-continuous"
_WHOLE = "whole_path"


def freeze_mode5_continuous_study(result, calibration, *, max_marks=20_000):
    """Read immutable producer-owned trial accounts and separate selected replay."""
    if type(calibration) is not ContinuousMode5Calibration:
        raise TypeError("sealed continuous Mode 5 calibration required")
    if type(max_marks) is not int or max_marks <= 0:
        raise ValueError("positive retained account mark budget required")
    calibration.catalog.verify_current()
    calibration.dossier.verify(calibration.catalog)
    calibration.plan.verify(calibration.dossier)
    metadata = result.metadata["walk_forward"]
    runtime = metadata["mode5_diagnostics_first"]
    report = DecisionReport.read(runtime, selected_params=metadata["best_trial"]["params"])
    if (runtime["calibration_plan_id"], runtime["dossier_id"], runtime["runtime_binding_identity"]) != (
            calibration.plan.record.identity, calibration.dossier.record.identity, calibration.binding.identity):
        raise ValueError("result does not belong to the exact sealed continuous calibration")
    retained = result.metadata["walk_forward_result"].mode5_continuous_accounts
    if (type(retained) is not ContinuousAccountRetention
            or retained.metadata() != runtime["continuous_account_retention"]):
        raise ValueError("original continuous trial retention required")
    retained.validate_snapshot()
    contract = calibration.continuous_contract
    observations = dict(retained.entries)
    trials = runtime["trial_ledger"]
    original = {str(row["trial_id"]): row for row in trials if row.get("continuous_observation_ref")}
    accounts = {}
    used = 0
    for trial_id, row in original.items():
        query = row["continuous_observation_ref"]
        account = observations.get(query)
        if account is None:
            continue
        expected = digest(("mode5.search", row["trial_id"], row["candidate_id"], account.identity))
        if (query != expected or account.to_metadata() != runtime["continuous_observations"][query]
                or account.request.contract_identity != contract.identity
                or account.request.point.params != row["effective_params"]):
            raise ValueError("retained continuous scorer account differs from the original trial")
        used += len(account.observations.equity)
        if used > max_marks:
            raise ValueError("continuous Mode 5 retained mark budget exceeded")
        accounts[trial_id] = dict(query=query, evaluation_identity=account.identity,
            point_id=account.request.point.identity, execution_id=account.execution.execution_id,
            preload_start_ns=account.request.warmup_start_ns, clock=account.execution.clock.data,
            terminal=account.execution.terminal_state.data,
            times_ns=account.observations.times_ns.tolist(), equity=account.observations.equity.tolist())
    replay_refs = [query for query, account in retained.entries
                   if query == digest(("mode5.selected_audit", -1, runtime["selected_params_digest"], account.identity))]
    if len(replay_refs) != 1:
        raise ValueError("original selected continuous replay required")
    replay, = replay_refs
    replay_account = observations[replay]
    if replay_account.to_metadata() != runtime["continuous_observations"][replay]:
        raise ValueError("selected continuous replay provenance differs")
    return Record.of(dict(schema=_STUDY, context=calibration.dossier.record.data["context"],
        binding=calibration.binding.data, decision=report.record.data, accounts=accounts,
        replay=dict(query=replay, evaluation_identity=replay_account.identity,
                    equity_id=replay_account.whole.data["finance"]["equity"]),
        final_account=dict(equity_id=array_identity(result.equity), marks=len(result.equity),
                           final_equity=float(result.equity.iloc[-1]), scope=runtime["final_account_policy"])))


def mode5_continuous_context(study):
    source=study.data["context"]
    return DiagnosticContext(source["alpha"], source["data"], source["economics"], _PROFILE,
        (("net_simple_mean.v1", "decimal_return"),), "net_simple_mean.v1", "maximize",
        "frozen-mode5-development-bank")


def _original_daily(account, trial, point, bound, metrics, max_marks):
    start, stop, step = bound["start_ns"], bound["stop_ns"], metrics["bar_interval_ns"]
    times, marks = account["times_ns"], account["equity"]
    if (len(times) != len(marks) or not times or len(times) > max_marks
            or type(step) is not int or step <= 0 or stop-start != step*len(times)
            or any(type(t) is not int or t != start+i*step for i,t in enumerate(times))
            or any(type(v) not in (int, float) or not isfinite(v) for v in marks)):
        raise ValueError("continuous account marks differ from the original scored clock")
    equity_id = trial["whole_observation"]["finance"]["equity"]
    if (account["query"] != trial["continuous_observation_ref"]
            or account["query"] != digest(("mode5.search", trial["trial_id"], trial["candidate_id"], account["evaluation_identity"]))
            or account["point_id"] != point.identity or account["clock"] != bound["execution"]["clock"]
            or account["preload_start_ns"] != bound["witness"]["start_ns"]
            or array_identity(marks) != equity_id or marks[-1] != account["terminal"]["equity"]):
        raise ValueError("continuous account identity differs from the original Mode 5 attempt")
    if account["terminal"]["liquidated"] or min(marks) <= 0:
        return None, "TERMINAL_ACCOUNT"
    if start % DAY_NS or stop % DAY_NS:
        return None, "INCOMPLETE_OBSERVED_DAILY_SUPPORT"
    contract = ReportingContractV1(scope="full", unit="account_period", currency=metrics["currency"],
        baseline_equity=bound["execution"]["initial_state"]["equity"], baseline_time_ns=start-step,
        scope_end_ns=stop-step, sampling="observed_daily_utc", annual_periods=metrics["annual_periods"],
        equity_clock="bar_close")
    returns = derived_returns(np.asarray(times, dtype=np.int64), np.asarray(marks, dtype=np.float64), contract,
        partial_mask=np.zeros((stop-start)//DAY_NS, dtype=bool), witness="original continuous Mode 5 close marks")
    return (returns.end_times_ns.tolist(), returns.values.tolist()), None


def _prepare_study(owner, study):
    if type(study) is not Record or owner.context != mode5_continuous_context(study):
        raise ValueError("exact source-bound continuous Mode 5 diagnostic context required")
    if len(study.payload.encode()) > owner.budget.max_account_bytes:
        raise ValueError("continuous Mode 5 source byte budget exceeded")
    raw = study.data
    binding = raw["binding"]
    runtime = DecisionReport(Record.of(raw["decision"])).record.data["runtime"]
    bound, metrics = binding["continuous"], binding["metrics"]
    ident = Record.of(binding).identity
    if (raw["schema"] != _STUDY or runtime["runtime_binding_identity"] != ident or raw["context"]["scope"] != ident
            or bound["account_policy"] != CONTINUOUS_POLICY or runtime["annual_account_resets"] != 0
            or runtime["status"] != "SELECTED_REPLAY_VERIFIED" or runtime["optimizer_schedule"] != "sequential_exact"
            or bound["execution"]["route"] != "pct_equity" or bound["execution"]["backend"] != "legacy"
            or restore_geometry(bound["geometry"]) != owner.geometry):
        raise ValueError("unsupported continuous Mode 5 account, scheduler or effective geometry")
    window = dict(start_ns=bound["start_ns"]-metrics["bar_interval_ns"],
                  end_ns=bound["stop_ns"]-metrics["bar_interval_ns"])
    scope = runtime["account_scope"]
    if (scope["scored_start_ns"], scope["scored_stop_ns"], scope["full_start_ns"]) != (
            bound["start_ns"], bound["stop_ns"], bound["witness"]["start_ns"]):
        raise ValueError("Mode 5 study changes the original scored or preload scope")
    paths = raw["accounts"]
    if len(runtime["trial_ledger"]) > owner.budget.max_observations:
        raise ValueError("continuous Mode 5 trial budget exceeded")
    selected = next(row for row in runtime["trial_ledger"]
                    if row.get("candidate_id") == runtime["selected_params_digest"] and row["state"] == "COMPLETE")
    replay = raw["replay"]
    if (replay["query"] != digest(("mode5.selected_audit", -1, selected["candidate_id"], replay["evaluation_identity"]))
            or replay["equity_id"] != selected["whole_observation"]["finance"]["equity"]
            or raw["final_account"]["scope"] != runtime["final_account_policy"]):
        raise ValueError("continuous selected replay or final account differs from its original scope")
    if not paths.keys() <= {str(row["trial_id"]) for row in runtime["trial_ledger"]}:
        raise ValueError("continuous Mode 5 path includes an unknown trial")
    return raw, runtime, bound, window


def _reduce_original_trial(owner, raw, bound, trial):
    account = raw["accounts"].get(str(trial["trial_id"]))
    if account is None:
        return trial, None, "NO_ORIGINAL_OBSERVATION"
    values, reason = _original_daily(account, trial, owner.geometry.resolve(trial["effective_params"]),
                                     bound, raw["binding"]["metrics"], owner.budget.max_observations)
    return trial, values, reason


def _study(owner, study):
    raw, runtime, bound, window = _prepare_study(owner, study)
    retained = [_reduce_original_trial(owner, raw, bound, trial) for trial in runtime["trial_ledger"]]
    return raw, runtime, bound, window, retained


def mode5_continuous_inputs(owner, study, witness):
    """Match one paid-for continuous account window per original trial."""
    owner.access.require(witness)
    _, runtime, bound, window, retained = _study(owner, study)
    _require_cohort(witness, bound, window)
    return _mode5_inputs(owner, study.identity, _WHOLE, _PREFIX, witness, retained,
                         runtime["sampler"]["requested_trials"])


def _require_cohort(witness, bound, window):
    source = bound["witness"]
    if ((witness.start_ns, witness.end_ns, witness.role) != (window["start_ns"], window["end_ns"], source["role"])
            or witness.ready_ns < source["ready_ns"]):
        raise PermissionError("exact original continuous window and maturity required")


def project_mode5_continuous(study, *, owner, admitted, rows, intervals):
    frozen = Record.of(study)
    raw, runtime, bound, window, retained = _study(owner, frozen)
    bank = [owner.geometry.resolve(row["params"]).identity for row in raw["binding"]["warm_start"]]
    if (not bank or bank != admitted["coverage"]["candidate_ids"] or admitted["window"] != window
            or admitted["role"] != bound["witness"]["role"] or admitted["view"] != "full_development"):
        raise ValueError("continuous Mode 5 scope differs from its original window or frozen bank")
    paths, dispositions = _project_mode5_paths(frozen.identity, _WHOLE, _PREFIX, bound["witness"]["ready_ns"],
                                               owner, admitted, rows, intervals, retained)
    return paths, dict(profile=_PROFILE, study_id=frozen.identity, decision_id=Record.of(raw["decision"]).identity,
        chosen_candidate_id=runtime["selected_params_digest"], objective=runtime["decision"]["channel"],
        annual_account_resets=0, scope=runtime["account_scope"], replay=raw["replay"],
        final_account=raw["final_account"], dispositions=dispositions)
