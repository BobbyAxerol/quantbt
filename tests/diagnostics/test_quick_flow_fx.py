"""Exact APF-origin Quick portfolio cash, FX, and terminal controls."""

from dataclasses import asdict, replace
import json
from math import log
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from quantbt.diagnostics import DirectoryEvidenceSource, EvidenceBundle, InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.diagnostics.apf import export_evidence
from quantbt.mode5.dossier.records import Record
from tests.apf_q12113.fixtures import bundle, flow, flow_manifest, manifest, mark
from tests.diagnostics.test_quick_preflight import HOUR, inputs, state


PROFILE = "CANONICAL_FLOW_FX_V1"
OUTPUTS = ("OCCUPANCY", "STATE_NET_PNL", "STATE_PERIOD_RETURNS", "EPISODES", "CLOSED_ACTION_RECOVERY")


def audit(kind, result):
    base = os.environ.get("QUANTBT_RI_FLOW_FX_EVIDENCE")
    if base:
        (Path(base) / f"{kind}.json").write_text(result.payload)


def report_inputs(evidence, *, stress_at=2):
    rows = (state(-1,0,label="OBSERVED",revision="first",expires=24),
            state(stress_at-1,stress_at,label="STRESS",revision="second",expires=24))
    return inputs(evidence, rows, outputs=OUTPUTS) | {"economics_profile":PROFILE}


def canonical_parity(service, request, analysis):
    native = service.prepare_returns(runs=(request["run"],),plan=request["plan"]).record.data["series"][0]["panel"]
    assert analysis["canonical"]["panel_id"] == Record.of(native).identity
    for reduced, original in zip(analysis["canonical"]["periods"],native["rows"][1:],strict=True):
        assert reduced == {key:original[key] for key in reduced}
    return native


def test_explicit_flows_use_canonical_boundaries_and_preserve_preset_bytes(tmp_path):
    m = flow_manifest(end=4*HOUR)
    m["evidence_role"] = "IS"
    deposit = flow(HOUR//2,50.,90.,140.)
    withdrawal = flow(3*HOUR//2,10.,154.,144.,source="account",target="investor",kind="WITHDRAWAL") | {"flow_id":"f2"}
    evidence = bundle((100.,154.,144.,0.,0.),times=tuple(i*HOUR for i in range(5)),
                      meta=m,cashflows=[deposit,withdrawal])
    request = report_inputs(evidence)
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    root = export_evidence(evidence,tmp_path/"archive")
    directory = QuantBTDiagnostics(DirectoryEvidenceSource(root))
    result = memory.analyze_quick(**request)
    assert result == directory.analyze_quick(**request)
    data = result.data
    canonical_parity(memory,request,data)
    p = data["canonical"]["periods"]
    assert [row["external_flow"] for row in p] == [50.,-10.,0.,None]
    assert [row["simple_net_return"] for row in p[:3]] == pytest.approx([.9*1.1-1,0.,-1.])
    assert p[2]["log_net_return"] is None and p[2]["log_reason"] == "NONPOSITIVE_GROSS_RETURN"
    assert p[3]["simple_net_return"] is None and "NONPOSITIVE_CAPITAL_CONTINUATION" in p[3]["reasons"]
    assert data["state_net_pnl"]["account"]["net_pnl"] == -140.
    assert data["state_net_pnl"]["reconciliation"]["status"] == "RECONCILED"
    assert data["state_period_returns"]["states"][0]["median"] == pytest.approx((.9*1.1-1)/2)
    assert data["occupancy"]["states"] == [dict(label="OBSERVED",periods=2,duration_ns=2*HOUR),
                                          dict(label="STRESS",periods=2,duration_ns=2*HOUR)]
    observed, terminal = data["episodes"]["episodes"]
    assert observed["local_max_drawdown"] == pytest.approx(.1) and observed["canonical_unit_marks"] == 7
    assert terminal["right_boundary"] == "ACCOUNT_TERMINATED" and terminal["simple_return"] == -1.
    dossier = directory.quick_dossier(**request)
    assert dossier.data["analysis"] == data
    assert {"OCCUPANCY","STATE_NET_PNL"} & set(dossier.data["coverage"]["fulfilled"]) == {"OCCUPANCY"}
    assert "CLOSED_ACTION_RECOVERY" in dossier.data["coverage"]["blocked"]
    legacy = memory.analyze_quick(**(request | {"economics_profile":None}))
    assert legacy.data["qualification"]["account_reason"] == "NO_EXTERNAL_FLOW_ATTESTATION_REQUIRED"
    assert "occupancy" not in legacy.data
    args = {key:request[key] for key in ("path_kind","economics_profile","outputs")}
    args.update(schema="quantbt.ri.quick_request.v1", access=asdict(request["access"]),
                context=asdict(request["context"]), source_dependencies=[asdict(row) for row in request["source_dependencies"]])
    preflight = memory.preflight_quick(**request)
    assert preflight.identity == Record.of(data["qualification"]).identity
    (tmp_path/"request.json").write_text(json.dumps(args))
    (tmp_path/"plan.json").write_text(json.dumps(asdict(request["plan"])))
    stdout = subprocess.check_output([sys.executable,"-B","-m","quantbt.diagnostics.apf","--root",str(root),
        "--plan",str(tmp_path/"plan.json"),"--quick-request",str(tmp_path/"request.json"),
        "--run",json.dumps(asdict(request["run"])),"--output",str(tmp_path/"cli")], text=True)
    assert stdout.rstrip("\n") == dossier.to_json()
    assert memory.work["financial_replays"] == directory.work["financial_replays"] == 0
    audit("flow",result)


@pytest.mark.filterwarnings("error::RuntimeWarning")
@pytest.mark.parametrize(("opening", "post", "physical_depth"), (
    (1e-300, 1e100, 1.), (1e-300, -1e100, None), (1e200, 1e-200, 1.),
), ids=("positive-overflow", "deficit-overflow", "positive-underflow"))
def test_unrepresentable_investment_boundary_blocks_twr_but_keeps_physical_nav(opening, post, physical_depth):
    meta = flow_manifest(end=2 * HOUR)
    meta["evidence_role"] = "IS"
    investment = flow(3 * HOUR // 2, abs(post - opening), opening, post, kind="FUNDING")
    evidence = bundle((opening, opening, opening), times=(0, HOUR, 2 * HOUR), meta=meta, cashflows=[investment])
    request = report_inputs(evidence)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    with np.errstate(over="raise", under="raise"):
        numeric_policy = np.geterr()
        strict = service.analyze_quick(**request)
        analysis = strict.data
        panel = canonical_parity(service, request, analysis)
        assert np.geterr() == numeric_policy

    warning_service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    with np.errstate(over="warn", under="warn"):
        assert warning_service.analyze_quick(**request) == strict
    expected = (dict(value=None, status="UNAVAILABLE", reason="NUMERIC_OVERFLOW", unit="ratio")
                if physical_depth is None else dict(value=physical_depth, status="VALID", reason=None, unit="ratio"))
    assert panel["metrics"]["physical_funds_max_drawdown"] == expected

    prior, affected = analysis["canonical"]["periods"]
    assert prior["simple_net_return"] == 0 and prior["normalization"] == "EXACT"
    assert affected["physical_equity"] == affected["native_equity"] == opening
    assert affected["normalization"] == "BLOCKED" and affected["reasons"] == ["UNITIZATION_NUMERIC_DOMAIN"]
    assert affected["simple_net_return"] is affected["log_net_return"] is affected["unit_nav"] is None
    assert analysis["canonical"]["drawdown_reporting"]["status"] == "OBSERVED_PREFIX_ONLY"
    assert analysis["canonical"]["drawdown_reporting"]["segments"][0]["observed_end_ns"] == HOUR
    assert service.work["financial_replays"] == warning_service.work["financial_replays"] == 0


def test_reporting_fx_keeps_stale_stress_rows_and_revalidates_warm_access():
    m = manifest(end=3*HOUR,currency="EUR",evidence_role="IS")
    m["source_revisions"].append(dict(source_id="fx",revision="observed",kind="fx",depends_on=[],independent=True))
    fx = [dict(time_ns=t,available_at_ns=t,native_currency="EUR",reporting_currency="USD",
               rate=rate,max_age_ns=0,source_id="fx",revision="observed") for t,rate in ((0,1.),(HOUR,1.2))]
    points = [mark(i*HOUR,100.) for i in range(4)]
    points[-1].update(status="STALE")
    evidence = EvidenceBundle.from_frames(m,economic_path=points,fx=fx)
    request = report_inputs(evidence,stress_at=1)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    result = service.analyze_quick(**request)
    data = result.data
    canonical_parity(service,request,data)
    rows = data["canonical"]["periods"]
    assert rows[0]["native_equity"] == 100. and rows[0]["physical_equity"] == 120.
    assert rows[0]["simple_net_return"] == pytest.approx(.2) and rows[0]["net_pnl"] == 20.
    assert rows[1]["simple_net_return"] is None and "FX_MISSING_OR_STALE" in rows[1]["reasons"]
    assert rows[2]["physical_equity"] is None and "VALUATION_STALE" in rows[2]["reasons"]
    states = data["state_period_returns"]["states"]
    assert states[-1]["label"] == "STRESS" and states[-1]["missing_periods"] == 2 and states[-1]["mean"] is None
    assert data["occupancy"]["states"][-1]["periods"] == 2
    access = request["access"]
    fx_grant = next(row.witness.manifest_id for row in request["source_dependencies"] if row.source_id=="fx")
    with pytest.raises(PermissionError,match="role/manifest"):
        service.analyze_quick(**(request | {"access":replace(access,manifests=tuple(x for x in access.manifests if x!=fx_grant))}))
    incomplete = EvidenceBundle.from_frames(m,economic_path=points)
    blocked = QuantBTDiagnostics(InMemoryEvidenceSource((incomplete,))).quick_dossier(
        **report_inputs(incomplete,stress_at=1)).data
    assert blocked["analysis"]["canonical"] is None
    assert blocked["analysis"]["occupancy"]["periods"] == 3
    assert blocked["coverage"]["fulfilled"] == ["OCCUPANCY"]
    assert blocked["analysis"]["qualification"]["account_reason"] == "FX_SOURCE_REQUIRED"
    audit("fx",result)


def _reporting_fx_fixture(defect):
    m = flow_manifest(end=3*HOUR)
    m["evidence_role"] = "IS"
    m["economics"]["native_currency"] = "EUR"
    m["source_revisions"].append(dict(source_id="fx", revision="1", kind="fx", depends_on=[], independent=True))
    flows = [
        flow(HOUR//2, 50., 120., 170.) | {"currency": "EUR"},
        flow(3*HOUR//2, 17., 170., 153., source="account", target="investor", kind="WITHDRAWAL")
        | {"flow_id": "f2", "currency": "EUR"},
    ]
    fx = [dict(time_ns=t, available_at_ns=t, rate=rate, max_age_ns=0, source_id="fx", revision="1",
               native_currency="EUR", reporting_currency="USD")
          for t, rate in ((0,1.), (HOUR//2,1.25), (HOUR,1.), (3*HOUR//2,1.2), (2*HOUR,1.5), (3*HOUR,1.4))]
    if defect == "stale":
        fx[3].update(time_ns=flows[1]["time_ns"] - 1, available_at_ns=flows[1]["time_ns"] - 1)
    elif defect == "late":
        fx[3]["available_at_ns"] += 1
    elif defect == "missing_flow_marks":
        flows[1]["post_equity"] = None
    elif defect == "conflicting_close":
        fx.append(fx[4] | {"rate": 1.6})
    return bundle((100.,187.,153.,0.),times=(0,HOUR,2*HOUR,3*HOUR),meta=m,cashflows=flows,fx=fx)


@pytest.mark.parametrize(("defect", "reason"), (
    (None, None),
    ("stale", "FX_MISSING_OR_STALE"),
    ("late", "FX_MISSING_OR_STALE"),
    ("missing_flow_marks", "finite amount required"),
    ("conflicting_close", "FX_REVISION_CONFLICT"),
))
def test_deposit_withdrawal_and_fx_share_the_same_public_account(tmp_path, defect, reason):
    evidence = _reporting_fx_fixture(defect)
    states = (state(-1,0,label="OPEN",revision="first",expires=1),
              state(0,1,label="AFTER",revision="second",expires=2))
    request = inputs(evidence, states, outputs=OUTPUTS) | {"economics_profile": PROFILE}
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    directory = QuantBTDiagnostics(DirectoryEvidenceSource(export_evidence(evidence, tmp_path/"evidence")))
    result = memory.analyze_quick(**request)
    assert result == directory.analyze_quick(**request)
    analysis = result.data
    canonical_parity(memory, request, analysis)
    rows = analysis["canonical"]["periods"]
    assert rows[0]["external_flow"] == 62.5
    assert rows[0]["simple_net_return"] == pytest.approx((150/100)*(187/212.5)-1)
    assert rows[0]["net_pnl"] == 24.5
    assert memory.work["financial_replays"] == directory.work["financial_replays"] == 0
    if reason:
        assert rows[1]["simple_net_return"] is rows[1]["net_pnl"] is None
        assert rows[1]["normalization"] == "BLOCKED" and reason in rows[1]["reasons"]
        assert rows[2]["simple_net_return"] is None
        if defect == "conflicting_close":
            assert rows[1]["physical_equity"] is None
        else:
            assert rows[1]["physical_equity"] == 229.5
        return
    assert [row["physical_equity"] for row in rows] == [187.,229.5,0.]
    assert [row["external_flow"] for row in rows] == pytest.approx([62.5,-20.4,0.])
    assert [row["simple_net_return"] for row in rows] == pytest.approx([.32,15/11-1,-1.])
    assert [row["net_pnl"] for row in rows] == pytest.approx([24.5,62.9,-229.5])
    assert rows[0]["log_net_return"] == pytest.approx(log(1.32))
    assert rows[1]["log_net_return"] == pytest.approx(log(15/11))
    assert rows[2]["log_net_return"] is None and rows[2]["log_reason"] == "NONPOSITIVE_GROSS_RETURN"
    by_label = {row["label"]: row["net_pnl"] for row in analysis["state_net_pnl"]["states"]}
    assert by_label == pytest.approx({"OPEN":24.5,"AFTER":62.9,"UNKNOWN":-229.5})
    assert analysis["state_net_pnl"]["account"]["net_pnl"] == pytest.approx(-142.1)
    assert [item["label"] for item in analysis["episodes"]["episodes"]] == ["OPEN","AFTER"]
    assert directory.quick_dossier(**request).data["analysis"] == analysis


def test_deficit_and_recapitalization_keep_independent_segments():
    m = flow_manifest(end=4*HOUR)
    m["evidence_role"] = "IS"
    points = [mark(i*HOUR,value) for i,value in enumerate((100.,-20.,-30.,50.,55.))]
    for item in points[3:]:
        item["segment_id"] = "recap"
    evidence = EvidenceBundle.from_frames(m,economic_path=points,cashflows=[flow(3*HOUR,80.,-30.,50.)])
    request = report_inputs(evidence)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    result = service.analyze_quick(**request)
    data = result.data
    canonical_parity(service,request,data)
    rows = data["canonical"]["periods"]
    assert rows[0]["physical_equity"] == -20. and rows[0]["simple_net_return"] == pytest.approx(-1.2)
    assert rows[1]["physical_equity"] == -30. and rows[1]["simple_net_return"] is None
    assert "EXPLICIT_SEGMENT_BOUNDARY_NO_STITCHING" in rows[2]["reasons"]
    assert rows[2]["unit_nav"] == 1. and rows[2]["simple_net_return"] is None
    assert rows[3]["simple_net_return"] == pytest.approx(.1)
    assert [item["capital_segment_id"] for item in data["episodes"]["episodes"]] == ["s1","recap"]
    assert data["episodes"]["episodes"][1]["left_boundary"] == "CAPITAL_SEGMENT_START"
    assert data["canonical"]["drawdown_reporting"]["status"] == "INDEPENDENT_SEGMENTS_ONLY"
    audit("recap",result)

    selected = service.quick_dossier(**(request | {"outputs": ("SELECTED_INTERVAL_GROWTH",)})).data
    growth = selected["analysis"]["selected_interval_growth"]
    assert growth["capital_boundaries"] == [
        dict(start_ns=2*HOUR, end_ns=3*HOUR, opening_segment_id="s1", closing_segment_id="recap",
             reasons=["EXPLICIT_SEGMENT_BOUNDARY_NO_STITCHING"]),
    ]
    original, recap = growth["segments"]
    assert original["segment_id"] == "s1" and original["account"]["compounded_growth"] is None
    assert recap["segment_id"] == "recap" and recap["account"]["compounded_growth"] == pytest.approx(.1)
    assert selected["coverage"]["views"][0]["status"] == "PARTIAL"


def test_selected_growth_keeps_reporting_fx_unavailable_periods():
    evidence = _reporting_fx_fixture("stale")
    request = report_inputs(evidence, stress_at=1) | {"outputs": ("SELECTED_INTERVAL_GROWTH",)}
    dossier = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))).quick_dossier(**request).data
    (segment,) = dossier["analysis"]["selected_interval_growth"]["segments"]
    observed, stress = segment["states"]
    assert observed["label"] == "OBSERVED" and observed["compounded_growth"] == pytest.approx(.32)
    assert stress["label"] == "STRESS" and stress["compounded_growth"] is None
    assert "FX_MISSING_OR_STALE" in stress["reasons"]
    assert segment["account"]["compounded_growth"] is None
    assert dossier["coverage"]["views"][0]["status"] == "PARTIAL"
