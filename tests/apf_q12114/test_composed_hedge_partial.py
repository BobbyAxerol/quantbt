"""Public dossier compositions, not kernel-only or new financial simulations."""

from dataclasses import replace
import math

import numpy as np
import pytest

from quantbt.diagnostics.apf import (
    APFPlan, APFRecipe, EvidenceBundle, InMemoryEvidenceSource, QuantBTDiagnostics,
)
from .fixtures import DAY, evidence, execute, study


def test_signed_hedge_high_mi_survives_full_contribution_dossier():
    x = np.resize([-.01, .01], 384)
    options, full = study(candidate_returns=-x)
    # Freeze an exact signed hedge to one incumbent, not an approximate OLS fit.
    a = evidence("a", x)
    prefix_a = evidence("a", x[:128], revision="1")
    prefix_b = evidence("b", np.resize([.004, .001, -.003, .002], 128), revision="1")
    prefix_c = evidence("c", -x[:128], revision="1")
    options["service"] = QuantBTDiagnostics(InMemoryEvidenceSource((a, full[1], full[2])))
    options["training"] = QuantBTDiagnostics(InMemoryEvidenceSource((prefix_a, prefix_b, prefix_c))).apf(
        runs=tuple(b.manifest.key for b in (prefix_a, prefix_b, prefix_c)),
        plan=APFPlan(128*DAY, "USD", "USD", "UTC_24x7", DAY))
    options["analysis_recipe"] = replace(options["analysis_recipe"], mi_bins=(-.1, 0., .1))
    result = execute(options)
    data = result.to_dict()
    analysis = data["analysis"]
    pair = next(p for p in analysis["dependence"] if p["reference"]["run_id"] == "a")["diagnostics"]
    assert pair["unconditional"]["pearson_simple"]["value"] == pytest.approx(-1, abs=1e-12)
    assert pair["unconditional"]["mutual_information"]["value"] == pytest.approx(math.log(2), abs=1e-12)
    assert analysis["allocator"]["status"] == "FROZEN_TRAIN_ONLY_RESEARCH_NOT_DEPLOYABLE"
    assert analysis["allocator"]["fit"]["covariance"]["matrix"][0][2] < 0
    assert analysis["factor_replication"]["coefficients"][1] == pytest.approx(-1, abs=1e-12)
    assert analysis["contribution"]["status"] == "RETURN_SCREEN_NOT_EXECUTION_VERIFIED"
    cell = analysis["contribution"]["surface"][1]
    assert cell["status"] == "APPROXIMATE_INDEPENDENT_SLEEVE_SCREEN"
    assert cell["contrasts"]["new_minus_cash"]["deltas"]["max_drawdown"] <= 0
    assert cell["execution_status"] == "REQUIRES_ACTUAL_JOINT_REPLAY"
    assert "APF Research Dossier" in result.markdown()
    assert "Signed coefficients" in result.markdown()
    assert not analysis["score_or_capital_mutation"]


def test_equity_only_no_overlap_still_returns_useful_qualified_partial_dossier():
    left = evidence("left", np.resize([-.01, .02], 64))
    right_data = evidence("right", np.resize([.005, -.003], 64)).record.data
    right_data["manifest"].pop("table_digest")
    clock = right_data["manifest"]["clock"]
    for key in ("start_ns", "end_ns", "available_at_ns", "watermark_ns"):
        clock[key] += 128*DAY
    for row in right_data["tables"]["economic_path"]:
        row["time_ns"] += 128*DAY
        row["available_at_ns"] += 128*DAY
        row["active_exposure"] = None
    left_data = left.record.data
    left_data["manifest"].pop("table_digest")
    for row in left_data["tables"]["economic_path"]:
        row["active_exposure"] = None
    bundles = (EvidenceBundle.from_frames(left_data["manifest"], **left_data["tables"]),
               EvidenceBundle.from_frames(right_data["manifest"], **right_data["tables"]))
    service = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    runs = tuple(b.manifest.key for b in bundles)
    result = service.apf(runs=runs, plan=APFPlan(192*DAY, "USD", "USD", "UTC_24x7", DAY),
        candidate=runs[1], analysis_recipe=APFRecipe(0, 192*DAY, "equity-only-no-overlap-v1"))
    data = result.to_dict()
    assert all(s["manifest"]["economics"]["flow_contract"] == "ATTESTED_NONE" for s in data["series"])
    assert all(s["panel"]["qualified_intervals"] == 64 for s in data["series"])
    assert all(s["panel"]["metrics"]["total_return"]["value"] is not None for s in data["series"])
    assert data["comparability"]["pairs"][0]["status"] == "INSUFFICIENT_OVERLAP"
    analysis = data["analysis"]
    assert analysis["dependence"][0]["diagnostics"] == dict(status="INSUFFICIENT_OVERLAP", observations=0)
    assert analysis["support"]["joint_observations"] == 0
    assert not analysis["support"]["complete_calendar"]
    assert analysis["allocator"]["status"] == "UNAVAILABLE"
    assert analysis["contribution"]["status"] == "NOT_REQUESTED"
    assert any("exposure" in text for text in analysis["next_inputs"])
    assert any("actual shared-account replay" in text for text in analysis["next_inputs"])
    assert "Required Next Evidence" in result.markdown()
    assert service.work["financial_replays"] == 0
