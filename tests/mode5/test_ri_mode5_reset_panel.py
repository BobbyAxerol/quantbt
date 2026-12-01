"""Actual sealed reset study through the existing Mode 5 and RI owners."""

from dataclasses import asdict, replace
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import mean
from time import perf_counter

import numpy as np
import optuna
import pytest

from examples.ri_research_panel import seal_panel
from public_fixtures import alpha, public_setup
from quantbt.core.wfo_contracts import strategy_fingerprint
from quantbt.diagnostics import AccessPolicy, AccessWitness, AlphaDiagnostics, DiagnosticContext, freeze_regime_trial_ledger
from quantbt.diagnostics.regime_mode5_panel import (
    MODE5_RESET_PROFILE, MODE5_RESET_SCHEMA, freeze_mode5_reset_study, mode5_reset_context, mode5_reset_inputs,
)
from quantbt.diagnostics.regime_native_panel import RESET_PATH
from quantbt.mode5 import Mode5Calibration
from quantbt.mode5.dossier.governance import GovernanceLog
from quantbt.mode5.dossier.plans import CalibrationPlan
from quantbt.mode5.dossier.records import Record
from quantbt.mode5.evaluation import Mode5MetricPolicy, array_identity
from quantbt.mode5.integration_contracts import RI_RESET_CLOCK
from quantbt.optimization.parameter_space import NormalizedSearchSpace

DAY = 86_400_000_000_000
HOUR = DAY // 24
RANGES = {"period": (7, 9, 1)}
COORDINATES = (7, 8, 9)


def save(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, allow_nan=False, indent=2)
        stream.write("\n")


def _bank(owner):
    return Record.of(dict(schema="quantbt.ri.regime_candidate_bank.v1",
        context_id=owner.context.identity, geometry_id=owner.geometry.identity, path_kind=RESET_PATH,
        objective=dict(metric_id=owner.context.primary_metric, unit="decimal_return", direction="maximize"),
        candidate_ids=[owner.geometry.resolve({"period": n}).identity for n in COORDINATES]))


def _window(owner, environment, start, end, ready):
    witness = AccessWitness(f"mode5-panel:{environment}", "synthetic", start, end, ready)
    part_clocks = tuple(range(start, end, DAY))
    bank = _bank(owner)
    binding = dict(context_id=owner.context.identity, bank_id=bank.identity, path_kind=RESET_PATH,
                   role=witness.role, window=dict(start_ns=start, end_ns=end))
    intervals = [dict(id=f"{environment}/{i}", start_ns=t, end_ns=t+DAY,
        state="early" if i < len(part_clocks)//2 else "late",
        vintage=f"registered-calendar:{environment}:{t}", available_ns=start-DAY)
        for i, t in enumerate(part_clocks)]
    partition = Record.of(dict(schema="quantbt.ri.regime_scoring_partition.v1", binding=binding,
        axis_id="registered-calendar-v1", states=["early","late","UNKNOWN"], intervals=intervals))
    return witness, bank, partition


def _read(path, owner, study, environment, witness, bank, partition, *, mutate=None):
    rows, research = mode5_reset_inputs(owner, study, environment, witness)
    ledger = freeze_regime_trial_ledger(research, rows, path_kind=RESET_PATH)
    paths = dict(schema=MODE5_RESET_SCHEMA, binding=partition.data["binding"], partition_id=partition.identity,
        ledger_snapshot_id=ledger.data["snapshot_id"], environment_id=environment, study=study.data,
        metric=dict(bank.data["objective"], estimator="arithmetic_mean.v1",
                    channel="RETAINED_PERIOD_NET_SIMPLE_RETURN"))
    if mutate is not None:
        mutate(paths)
    records = dict(bank=bank, ledger=ledger, partition=partition, paths=Record.of(paths))
    start, end, ready = witness.start_ns, witness.end_ns, witness.ready_ns
    clocks = dict(bank=(start-2*DAY,start-DAY,start-DAY), ledger=(start,end,ready),
                  partition=(start,end,ready), paths=(start,end,ready))
    request = seal_panel(path, owner, research, records, clocks=clocks)
    return owner.qualify_regime_panel(rows, **request), rows, request


def _only_plan_identity_differs(item):
    return {key: value for key, value in item.items() if key != "plan_identity"}


def _equal_selection(a, b):
    assert a["selected_params_digest"] == b["selected_params_digest"]
    for left, right in zip(a["trial_ledger"], b["trial_ledger"], strict=True):
        assert {k:v for k,v in left.items() if k != "components"} == {
            k:v for k,v in right.items() if k != "components"}
        if "components" in left:
            assert _only_plan_identity_differs(left["components"]) == _only_plan_identity_differs(right["components"])
    assert a["sampler"]["ask_tell_digest"] == b["sampler"]["ask_tell_digest"]
    assert a["selected_audit"] == b["selected_audit"]
    for key in ("resolved_selector", "chosen_candidate", "formula_identity",
                "reference_identity", "channel", "evidence_refs"):
        assert a["decision"][key] == b["decision"][key]
    assert [_only_plan_identity_differs(row) for row in a["decision"]["component_rows"]] == [
        _only_plan_identity_differs(row) for row in b["decision"]["component_rows"]]


def test_public_mode5_ri_reset_panel(tmp_path, monkeypatch):
    root = Path(os.environ.get("QUANTBT_RI_MODE5_ORIGINALS", str(tmp_path)))
    fixture = root/"registration"
    warm = tuple(dict(params={"period": n}, available_at="2022-01-01T00:00:00Z",
        strategy_identity=strategy_fingerprint(alpha), space_identity=NormalizedSearchSpace(RANGES).identity)
        for n in COORDINATES)
    endpoint, frame, ranges, original = public_setup(fixture/"original", ranges=RANGES,
        two_windows=True, trials=4, warm_start=warm)
    recipe = original.plan.record.data["recipe"]
    recipe["search_budget"] = original.plan.record.data["search_budget"]
    recipe["retention"]["ri_reset_clock"] = RI_RESET_CLOCK
    plan = CalibrationPlan.search(original.dossier, recipe, original.plan.record.data["reason"])
    journal = GovernanceLog(fixture/"retained-journal")
    journal.seal_dossier(original.dossier, original.catalog)
    journal.seal_plan(original.dossier, plan, original.catalog, researcher="synthetic test author",
                      reason=plan.record.data["reason"])
    calibration = Mode5Calibration(original.dossier, plan, original.catalog, journal, original.binding)
    cfg = endpoint.config.walkforward_config
    opted = type(endpoint)(replace(endpoint.config, walkforward_config=replace(cfg, mode5_calibration=calibration)))
    raw_context = original.dossier.record.data["context"]
    context = DiagnosticContext(raw_context["alpha"], raw_context["data"], raw_context["economics"], MODE5_RESET_PROFILE,
        (("net_simple_mean.v1", "decimal_return"),), "net_simple_mean.v1", "maximize", "frozen-mode5-development-bank")
    windows = calibration.windows
    ready = original.access.cutoff_ns
    owner = AlphaDiagnostics(RANGES, context=context, access=AccessPolicy("review-mode5-reset", ("synthetic",),
        tuple(f"mode5-panel:{w.environment_id}" for w in windows), ready, "diagnostic"))
    preimages = [_window(owner, w.environment_id, w.start_ns-HOUR, w.end_ns, ready) for w in windows]
    save(root/"registered.json", dict(calibration=plan.record.data, original_calibration=original.plan.record.data,
        binding=calibration.binding.data, context=asdict(context), parameter_geometry=owner.geometry.identity,
        ordered_bank=[dict(period=n) for n in COORDINATES], selector="full_dro_cvar", sampler="tpe_legacy",
        starts=[dict(witness=asdict(witness), bank=bank.data, partition=partition.data)
                for witness,bank,partition in preimages], market_rows=len(frame),
        market_sha256=sha256(frame.to_csv().encode()).hexdigest(), observations_ceiling=24))

    observed, scheduler = [], []
    observe, ask, tell = Mode5MetricPolicy.observe, optuna.study.Study.ask, optuna.study.Study.tell

    def observe_original(self, result, index, **options):
        marks = result.equity
        observed.append(dict(times_ns=index.as_unit("ns").asi8.tolist(), equity=marks.tolist(),
            initial=float(result.initial_capital), equity_id=array_identity(marks)))
        return observe(self, result, index, **options)

    def ask_original(self, *args, **kwargs):
        trial=ask(self,*args,**kwargs)
        scheduler.append(("ask",trial.number))
        return trial

    def tell_original(self, trial, *args, **kwargs):
        scheduler.append(("tell",trial.number if hasattr(trial,"number") else trial))
        return tell(self,trial,*args,**kwargs)

    monkeypatch.setattr(Mode5MetricPolicy, "observe", observe_original)
    monkeypatch.setattr(optuna.study.Study,"ask",ask_original)
    monkeypatch.setattr(optuna.study.Study,"tell",tell_original)
    begin=perf_counter()
    result=opted.backtest(data=frame,param_ranges=ranges)
    elapsed=perf_counter()-begin
    original_paths=tuple(observed)
    original_schedule=tuple(scheduler)
    save(root/"original-observations.json",list(original_paths))
    study=freeze_mode5_reset_study(result,calibration)
    save(root/"original-study.json",study.data)
    save(root/"final-account.json",dict(times_ns=result.equity.index.as_unit("ns").asi8.tolist(),
        equity=result.equity.tolist(), initial_capital=float(result.initial_capital)))
    observed.clear()
    scheduler.clear()
    control=endpoint.backtest(data=frame,param_ranges=ranges)
    runtime = result.metadata["walk_forward"]["mode5_diagnostics_first"]
    old_runtime = control.metadata["walk_forward"]["mode5_diagnostics_first"]
    save(root/"control-final-account.json",dict(times_ns=control.equity.index.as_unit("ns").asi8.tolist(),
        equity=control.equity.tolist(), initial_capital=float(control.initial_capital)))
    save(root/"control.json",dict(trials=[dict(trial_id=row["trial_id"], state=row["state"], objective=row.get("objective"),
        candidate_id=row["candidate_id"], evaluation_ref=row["evaluation_ref"]) for row in old_runtime["trial_ledger"]],
        scheduler=original_schedule, control_scheduler=scheduler, ask_tell=old_runtime["sampler"]["ask_tell_digest"],
        selected_params_digest=old_runtime["selected_params_digest"], final_account_equity_id=array_identity(control.equity),
        selected_replay_ids=[o["finance"]["equity"] for o in old_runtime["selected_audit"]]))
    assert tuple(observed)==original_paths and tuple(scheduler)==original_schedule
    assert tuple(kind for kind,_ in scheduler)==("ask","tell")*4
    assert len(original_paths)==8
    for field in ("equity", "fees", "funding", "positions"):
        actual = getattr(result, field, None)
        expected = getattr(control, field, None)
        if actual is not None or expected is not None:
            np.testing.assert_array_equal(actual, expected)
    assert "ri_reset_clock" not in old_runtime
    _equal_selection(runtime, old_runtime)
    assert [row["state"] for row in runtime["trial_ledger"]]==["COMPLETE"]*3+["PRUNED"]
    assert runtime["trial_ledger"][-1]["reason"]=="DUPLICATE_EFFECTIVE_PARAMS"
    assert runtime["compute_bill"]["original_account_observations"]==8
    before=(len(observed),len(scheduler))
    read_started = perf_counter()
    reports = _assert_panels(root, tmp_path, owner, study, preimages, original_paths)
    read_elapsed = perf_counter() - read_started
    assert (len(observed),len(scheduler))==before
    save(root/"result.json",dict(study_sha256=study.identity, panels=reports, studies=2,
       trials_per_study=4, reset_observations_per_study=8, final_accounts_per_study=1,
       readback_original_account_runs=0, readback_ask_tell=0,
       observed_elapsed_seconds=elapsed, readback_and_adverse_controls_seconds=read_elapsed,
       outputs_bytes=len(study.payload.encode())))


def _assert_panels(root, tmp_path, owner, study, preimages, original_paths):
    assert mode5_reset_context(study)==owner.context
    runtime=study.data["decision"]["runtime"]
    windows=study.data["binding"]["windows"]
    reports={}
    for i,(window,(witness,bank,partition)) in enumerate(zip(windows,preimages,strict=True)):
        environment=window["environment_id"]
        ready=witness.ready_ns
        owner.access=replace(owner.access,manifests=tuple(f"mode5-panel:{w['environment_id']}" for w in windows))
        report,rows,request=_read(root/f"panel-{i}",owner,study,environment,witness,bank,partition)
        panel=report.data["panel"]
        provenance=panel["mode5_reset"]
        assert panel["status"]=="COMPLETE" and provenance["environment_id"]==environment
        assert provenance["objective"]["channel"]==runtime["decision"]["channel"]
        assert provenance["chosen_candidate_id"]==runtime["selected_params_digest"]
        assert provenance["final_account"]["equity_id"]==study.data["final_account"]["equity_id"]
        assert [row["state"] for row in provenance["dispositions"]]==["COMPLETE"]*3+["PRUNED"]
        for state,slice_ in zip(panel["states"][:2],(slice(0,8),slice(8,16)),strict=True):
            expected=[]
            for j,path in enumerate(original_paths[i:6:2]):
                marks=np.asarray(path["equity"])[23::24]
                literal=marks/np.r_[path["initial"],marks[:-1]]-1.
                expected.append(mean(literal[slice_]))
                cell=state["cells"][j]
                assert cell["value"]==pytest.approx(expected[-1],abs=1e-15)
                assert cell["observed_ids"]==state["expected_ids"]
            assert state["comparable_candidates"]==3
            assert [cell["rank"] for cell in state["cells"]]==[
                sorted(expected,reverse=True).index(value)+1 for value in expected]
        assert all(cell["rank"] is None for cell in panel["states"][-1]["cells"])
        save(root/f"panel-{i}-report.json",report.data)
        reports[environment]=report.identity
        if i==0:
            access=owner.access
            owner.access=replace(access,cutoff_ns=ready-1)
            with pytest.raises(PermissionError,match="future or immature"):
                owner.qualify_regime_panel(rows,**request)
            owner.access=replace(access,manifests=access.manifests[:-1])
            with pytest.raises(PermissionError,match="not authorized"):
                owner.qualify_regime_panel(rows,**request)
            owner.access=access
            for fault, mutate, message in (
                ("environment",lambda p:p.update(environment_id="elsewhere"),"exact original Mode 5 environment"),
                ("binding",lambda p:p["study"]["binding"]["metrics"].update(currency="USD"),"admitted reset calibration"),
                ("clock",lambda p:p["study"]["paths"]["1"]["clocks"][0].update(end_ns=witness.end_ns-1),"sealed reset window"),
                ("source",lambda p:p["study"]["paths"]["1"]["observations"][0]["daily_returns"].reverse(),"original trial"),
                ("candidate",lambda p:p["study"]["decision"]["runtime"]["trial_ledger"][1].update(candidate_id="a"*64),
                 "candidate digest"),
            ):
                with pytest.raises(ValueError,match=message):
                    _read(tmp_path/fault,owner,study,environment,witness,bank,partition,mutate=mutate)
            for tag, change in (
                ("incomplete",dict(partial=[True]+[False]*15)),
                ("terminal",dict(disposition="TERMINAL")),
            ):
                data=study.data
                data["paths"]["1"]["clocks"][0].update(change)
                if runtime["trial_ledger"][1]["candidate_id"]==runtime["selected_params_digest"]:
                    data["selected_replay"]["clocks"][0].update(change)
                adverse,_,_=_read(tmp_path/tag,owner,Record.of(data),environment,witness,bank,partition)
                reduced=adverse.data["panel"]
                assert reduced["status"]=="PARTIAL"
                assert reduced["mode5_reset"]["dispositions"][1]["observation_status"]==(
                    "TERMINAL_ACCOUNT" if tag=="terminal" else "INCOMPLETE_OBSERVED_DAILY_SUPPORT")
                assert reduced["states"][0]["cells"][1]["rank"] is None
    return reports
