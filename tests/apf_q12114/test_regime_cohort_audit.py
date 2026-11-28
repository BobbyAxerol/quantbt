"""Joint APF state, exposure and tail coverage using retained mark inputs."""

from dataclasses import asdict
import json
from math import fsum
import subprocess
import sys

import pytest

from examples.regime_intelligence_apf import run_example
from quantbt.diagnostics.apf import (
    APFMandate, APFPlan, APFRecipe, APFRegimeComparisonV1, APFRegimeRunAccessV1,
    EvidenceBundle, EvidenceError, InMemoryEvidenceSource, PortfolioBaseline, QuantBTDiagnostics,
)
from quantbt.diagnostics.apf.models import risk_components
from quantbt.diagnostics.apf.regime_dossier import APFRegimeDossier
from quantbt.diagnostics.quick_context import QuickContextV1, QuickSourceAccessV1, QuickStateV1
from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness
from tests.apf_q12113.fixtures import DAY, manifest, mark
from tests.apf_q12114.test_regime_comparison import setup


NAMES = ("incumbent-a", "incumbent-b", "candidate")


def outage_inputs(*, periods=100, stress_start=90, stale_closings=range(91, 101), missing_clock_mark=None):
    stop = periods * DAY
    bundles = []
    for column, name in enumerate(NAMES):
        meta = manifest(run=name, end=stop, evidence_role="IS")
        meta["scope"]["scope_id"] = name
        meta["clock"]["frequency_ns"] = DAY
        if column < 2:
            meta["alpha"]["lineage_id"] = "shared-incumbent-lineage"
        equity = 100.0
        points = [mark(0, equity)]
        for i in range(1, periods + 1):
            if column == 0:
                delta = (i % 7 - 3) * .002
            elif column == 1:
                delta = (i % 5 - 2) * .003
            else:
                delta = (i % 3 - 1) * .004
            equity *= 1 + delta
            point = mark(i * DAY, equity)
            point["active_exposure"] = 1.0 if i % 2 else 0.0
            if column == 2 and i in stale_closings:
                point["status"] = "STALE"
            if column != 0 or i != missing_clock_mark:
                points.append(point)
        bundles.append(EvidenceBundle.from_frames(meta, economic_path=points))

    keys = tuple(bundle.manifest.key for bundle in bundles)
    baseline = PortfolioBaseline.from_dict(dict(schema="quantbt.apf_baseline.v1", baseline_id="p0",
        revision="registered", available_at_ns=0, scope_id="synthetic-stress", capital_source_digest="c" * 64,
        constituents=[dict(run_key=asdict(key), alpha_family_id=key.run_id, allocated_capital=50.)
                      for key in keys[:-1]]))
    states = []
    for opening in range(periods):
        start = opening * DAY
        dependency = AccessWitness(f"origin-feature-{opening}", "development", start - DAY, start, start)
        states.append(QuickStateV1(start - DAY, start, start, start, 1, start + DAY, f"state-{opening}",
                                  "STRESS" if opening >= stress_start else "CALM", "development", (dependency,)))
    context = QuickContextV1("registered-state", "synthetic-stress", tuple(states))
    authorized = [witness.manifest_id for state in states
                  for witness in (context.witness(state), state.dependencies[0])]
    grants = []
    for bundle in bundles:
        grant = QuickSourceAccessV1.bind(bundle.manifest.identity, "nav", "1", role="development",
                                         start_ns=0, end_ns=stop, ready_ns=stop)
        grants.append(APFRegimeRunAccessV1(bundle.manifest.key, (grant,)))
        authorized.extend((bundle.manifest.identity, grant.witness.manifest_id))
    access = AccessPolicy("cohort-audit", ("development",), tuple(authorized), stop, "diagnostic")
    plan = APFPlan(stop, "USD", "USD", "UTC_24x7", DAY, purpose="CONTRIBUTION", allowed_roles=("IS",))
    mandate = APFMandate("diversifier", "proportional", 100., (0., .1), 0., 0., 0., 0., 0.)
    recipe = APFRecipe(0, stop, "fixed-outage-study", min_pair=2, tail_mass=.25, min_tail_mass=.5)
    request = APFRegimeComparisonV1(context, keys[0], tuple(grants), baseline, keys[-1], mandate, recipe)
    return bundles, plan, request, access


def audit(bundles, plan, request, access, **options):
    service = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    return service.compare_regimes(plan=plan, comparison=request, access=access, **options)


def test_outage_retains_full_stress_and_exposure_denominators():
    result = audit(*outage_inputs(), include_cohort_audit=True).data
    coverage = result["cohort_audit"]
    assert (result["status"], coverage["status"]) == ("OBSERVED_COHORT_ONLY", "OBSERVED_COHORT_ONLY")
    assert coverage["calendar"] | {"mask_sha256": None} == dict(
        scheduled=100, matched_returns=90, excluded_returns=10, state_known=100, states_unknown=0,
        mask_sha256=None,
    )
    assert coverage["by_state"]["CALM"]["matched_returns"] == 90
    stress = coverage["by_state"]["STRESS"]
    assert (stress["scheduled"], stress["matched_returns"], stress["excluded_returns"]) == (10, 0, 10)
    assert stress["exposure_by_sleeve"][0]["active_samples"] == 5
    assert stress["exposure_by_sleeve"][1]["flat_samples"] == 5
    assert stress["exposure_by_sleeve"][0]["matched_return_samples"] == 0
    assert stress["exposure_by_sleeve"][2] == dict(
        column=2, active_samples=0, flat_samples=0, matched_return_samples=0,
        missing_samples=10, missing_reasons={"CLOSING_VALUATION_STALE": 10},
    )
    assert coverage["crisis_inference"]["reason"] == "JOINT_RETURN_OR_STATE_COVERAGE_MISSING"
    assert result["tails"]["by_state"]["STRESS"]["within_state_tail"]["threshold_left"]["value"] is None
    assert result["tails"]["by_state"]["STRESS"]["global_baseline_stress"]["count"] == 0
    assert result["tails"]["own_tail"]["effective_tail_n"] == 22.5
    assert result["covariance"]["observations"] == 90
    assert result["covariance"]["states"]["STRESS"]["covariance"] is None
    lineage = coverage["crowding"]["lineage"]
    assert lineage["groups"][0]["lineage_id"] == "shared-incumbent-lineage"
    assert lineage["groups"][0]["summed_baseline_weight"] == 1.0
    assert [m["manifest"] for m in lineage["groups"][0]["members"]] == [
        e["manifest"] for e in result["evidence"][:2]
    ]
    assert coverage["crowding"]["venue"]["status"] == coverage["crowding"]["collateral"]["status"] == "UNAVAILABLE"


def test_opt_in_preserves_existing_result_and_matches_signed_covariance_tail_scopes():
    args = setup()
    original = audit(*args)
    record = audit(*args, include_cohort_audit=True).data
    coverage = record.pop("cohort_audit")
    assert record == original.data
    assert coverage["tail_populations"]["common_return_rows"] == 8
    assert coverage["tail_populations"]["within_state"]["counts_by_state"] == {"A": 4, "B": 3, "UNKNOWN": 1}
    assert record["tails"]["by_state"]["A"]["within_state_tail"]["threshold_left"]["value"] != (
        record["tails"]["by_state"]["A"]["global_baseline_stress"]["threshold"]
    )
    covariance = record["covariance"]
    assert covariance["variance_contributions"]["total"][1] < 0
    assert fsum(x for name in ("within", "between")
                for x in covariance["contributions_to_total_volatility"][name]) == pytest.approx(covariance["volatility"])

    pairwise_only = [[1., 1., 1.], [1., 1., -1.], [1., -1., 1.]]
    with pytest.raises(EvidenceError, match="PSD covariance required"):
        risk_components(pairwise_only, [.5, .5, 0.])
    with pytest.raises(TypeError, match="audit flag"):
        audit(*args, include_cohort_audit=1)


def test_missing_decision_grid_retains_unknown_state_mass():
    args = outage_inputs(periods=5, stress_start=3, stale_closings=(), missing_clock_mark=3)
    result = audit(*args, include_cohort_audit=True).data
    coverage = result["cohort_audit"]
    assert coverage["calendar"]["states_unknown"] == 2
    assert coverage["by_state"]["UNKNOWN"]["scheduled"] == 2
    assert coverage["by_state"]["UNKNOWN"]["matched_returns"] == 0
    assert coverage["by_state"]["UNKNOWN"]["exposure_by_sleeve"][0]["missing_samples"] == 2
    assert any(row["reason"] == "EXACT_DECISION_INTERVAL_MISSING" for row in result["cohort"]["periods"])


def test_cli_keeps_audit_and_legacy_result_scope(tmp_path):
    root = tmp_path / "example"
    prior = run_example(root)
    request = json.loads((root / "request.json").read_bytes()) | {"include_cohort_audit": True}
    configuration = root / "request-with-audit.json"
    configuration.write_text(json.dumps(request))
    args = ["--root", str(root / "archive"), "--plan", str(root / "plan.json"),
            "--regime-request", str(configuration), "--output", str(root / "audit")]
    for item in json.loads((root / "runs.json").read_bytes()):
        args.extend(("--run", json.dumps(item)))
    output = subprocess.check_output([sys.executable, "-B", "-m", "quantbt.diagnostics.apf", *args], text=True)
    report = APFRegimeDossier.read_export(root / "audit")
    assert output.strip() == report.to_json()
    result = report.data["comparison"]
    assert result.pop("cohort_audit")["calendar"]["states_unknown"] == 1
    assert result == prior.data["comparison"]
    assert "| UNKNOWN | 1 | 1 | 0 |" in report.markdown()
