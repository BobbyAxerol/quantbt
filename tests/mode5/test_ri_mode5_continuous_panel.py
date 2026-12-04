"""Actual continuous Mode 5 trial accounts through the existing regime panel."""

from dataclasses import replace
from pathlib import Path
import os
from statistics import mean

import numpy as np
import pytest

from examples.ri_research_panel import seal_panel
from public_fixtures import alpha
from test_continuous_runtime import continuous_setup
from quantbt.core.wfo_contracts import strategy_fingerprint
from quantbt.diagnostics import AccessPolicy, AccessWitness, AlphaDiagnostics, freeze_regime_trial_ledger
from quantbt.diagnostics.regime_mode5_continuous import (
    freeze_mode5_continuous_study, mode5_continuous_context, mode5_continuous_inputs,
)
from quantbt.diagnostics.regime_parameter_panel import MODE5_CONTINUOUS_SCHEMA
from quantbt.mode5.continuous import DAY_NS
from quantbt.mode5.dossier.records import Record
from quantbt.optimization.parameter_space import NormalizedSearchSpace

RANGES = {"period": (7, 9, 1)}
WARM = tuple(dict(params={"period": n}, available_at="2019-01-01T00:00:00Z",
                  strategy_identity=strategy_fingerprint(alpha), space_identity=NormalizedSearchSpace(RANGES).identity)
             for n in (7, 8, 9))
PATH = "CONTINUOUS_ACCOUNT_ATTRIBUTION"
METRIC = "net_simple_mean.v1"


def test_public_continuous_mode5_panel(tmp_path, monkeypatch):
    root = Path(os.environ.get("QUANTBT_RI_CONTINUOUS_ORIGINALS", str(tmp_path)))
    endpoint, frame, ranges, calibration = continuous_setup(root/"calibration", ranges=RANGES,
        trials=4, preload_days=2, warm_start=WARM)
    contract = calibration.continuous_contract
    step = contract.metrics.data["bar_interval_ns"]
    start, end = contract.start_ns-step, contract.stop_ns-step
    cut = start+16*DAY_NS
    witness = AccessWitness("continuous-cohort", contract.witness.role, start, end, contract.witness.ready_ns)
    policy = AccessPolicy("continuous-ri", (witness.role,), (witness.manifest_id,), witness.ready_ns+1, "diagnostic")
    intervals = [dict(id=f"daily-{i}", start_ns=t, end_ns=t+DAY_NS,
                      state="earlier" if t < cut else "later", available_ns=start-DAY_NS, vintage=f"fixture:{t}")
                 for i,t in enumerate(range(start,end,DAY_NS))]
    record = Record.of(dict(plan=calibration.plan.record.data, binding=calibration.binding.data, axis=intervals))
    (root/"registration.json").write_text(record.payload)
    result = endpoint.backtest(data=frame, param_ranges=ranges)
    runtime = result.metadata["walk_forward"]["mode5_diagnostics_first"]
    study = freeze_mode5_continuous_study(result, calibration)
    (root/"original-study.json").write_text(study.payload)
    assert len(study.data["accounts"])==3 and runtime["annual_account_resets"]==0
    assert [row["state"] for row in runtime["trial_ledger"]]==["COMPLETE"]*3+["PRUNED"]

    def no_work(*args, **kwargs):
        pytest.fail("cold report attempted new execution or optimization")
    import optuna
    from quantbt.walkforward import WalkForwardEngine
    monkeypatch.setattr(type(endpoint), "backtest", no_work)
    monkeypatch.setattr(WalkForwardEngine, "_call_strategy", no_work)
    monkeypatch.setattr(optuna.study.Study, "ask", no_work)
    owner = AlphaDiagnostics(RANGES, context=mode5_continuous_context(study), access=policy)
    bank = Record.of(dict(schema="quantbt.ri.regime_candidate_bank.v1", context_id=owner.context.identity,
        geometry_id=owner.geometry.identity,path_kind=PATH,objective=dict(metric_id=METRIC,unit="decimal_return",direction="maximize"),
        candidate_ids=[owner.geometry.resolve(item["params"]).identity for item in WARM]))
    binding = dict(context_id=owner.context.identity,bank_id=bank.identity,path_kind=PATH,role=witness.role,
                   window=dict(start_ns=start,end_ns=end))
    partition = Record.of(dict(schema="quantbt.ri.regime_scoring_partition.v1",binding=binding,
        axis_id="calendar-causal-v1",states=["earlier","later","UNKNOWN"],intervals=intervals))

    def read(destination, source, *, change=None):
        owner.access=policy
        rows,research=mode5_continuous_inputs(owner,source,witness)
        ledger=freeze_regime_trial_ledger(research,rows,path_kind=PATH)
        pathways=dict(schema=MODE5_CONTINUOUS_SCHEMA,binding=binding,
            partition_id=partition.identity,ledger_snapshot_id=ledger.data["snapshot_id"],study=source.data,
            metric=dict(bank.data["objective"],estimator="arithmetic_mean.v1",channel="RETAINED_PERIOD_NET_SIMPLE_RETURN"))
        if change:
            change(pathways)
        opts=seal_panel(destination,owner,research,dict(bank=bank,ledger=ledger,partition=partition,paths=Record.of(pathways)),
            clocks=dict(bank=(start-2*DAY_NS,start-DAY_NS,start-DAY_NS),
                        ledger=(start,end,witness.ready_ns),partition=(start,end,witness.ready_ns),paths=(start,end,witness.ready_ns)))
        return owner.qualify_regime_panel(rows,**opts),rows,opts

    report,rows,opts=read(root/"records",study)
    panel=report.data["panel"]
    assert panel["status"]=="COMPLETE"
    assert panel["mode5_continuous"]["annual_account_resets"]==0
    assert panel["mode5_continuous"]["scope"]["preload_bars"]==48
    assert panel["mode5_continuous"]["chosen_candidate_id"]==runtime["selected_params_digest"]
    assert panel["mode5_continuous"]["replay"]["query"] not in {p["query"] for p in study.data["accounts"].values()}
    for i, original in enumerate(study.data["accounts"].values()):
        equities=np.asarray(original["equity"],dtype=float)[23::24]
        rates=equities/np.r_[result.initial_capital,equities[:-1]]-1.
        assert rates[16]==pytest.approx(equities[16]/equities[15]-1,abs=1e-15)
        assert panel["states"][0]["cells"][i]["value"]==pytest.approx(mean(rates[:16]),abs=1e-15)
        assert panel["states"][1]["cells"][i]["value"]==pytest.approx(mean(rates[16:]),abs=1e-15)
    (root/"report.json").write_text(report.payload)
    access=owner.access
    owner.access=replace(access,manifests=access.manifests[:-1])
    with pytest.raises(PermissionError,match="not authorized"):
        owner.qualify_regime_panel(rows,**opts)

    with pytest.raises(ValueError,match="scored clock"):
        read(tmp_path/"wrong-clock",study,change=lambda p:p["study"]["accounts"]["1"]["times_ns"].__setitem__(0,start))
    with pytest.raises(ValueError,match="original Mode 5 attempt"):
        read(tmp_path/"wrong-point",study,change=lambda p:p["study"]["accounts"]["1"].update(point_id="a"*64))
    with pytest.raises(ValueError,match="retained path metric"):
        read(tmp_path/"reset-profile",study,change=lambda p:p.update(schema="quantbt.ri.mode5_reset_paths.v1",environment_id="2020"))
    data=study.data
    del data["accounts"]["1"]
    partial,_,_=read(tmp_path/"missing-source",Record.of(data))
    assert partial.data["panel"]["status"]=="PARTIAL"
    assert partial.data["panel"]["mode5_continuous"]["dispositions"][1]["observation_status"]=="NO_ORIGINAL_OBSERVATION"
    data=study.data
    data["accounts"]["1"]["terminal"]["liquidated"]=True
    terminal,_,_=read(tmp_path/"terminal-source",Record.of(data))
    cells=terminal.data["panel"]["states"][0]["cells"]
    assert cells[1]["rank"] is None
    assert terminal.data["panel"]["mode5_continuous"]["dispositions"][1]["observation_status"]=="TERMINAL_ACCOUNT"
