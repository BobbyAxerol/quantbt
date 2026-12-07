"""Joint APF state, exposure and tail coverage using retained mark inputs."""

from dataclasses import asdict, replace
import json
from math import fsum
import subprocess
import sys

import pytest

from examples.regime_intelligence_apf import run_example
from quantbt.diagnostics import bind_regime_evidence_source
from quantbt.diagnostics.apf import (
    APFMandate, APFPlan, APFRecipe, APFRegimeComparisonV1, APFRegimeRunAccessV1,
    DirectoryEvidenceSource, EvidenceBundle, EvidenceError, InMemoryEvidenceSource,
    PortfolioBaseline, QuantBTDiagnostics,
)
from quantbt.diagnostics.apf.models import risk_components
from quantbt.diagnostics.apf.regime_dossier import APFRegimeDossier
from quantbt.diagnostics.apf.regime_resources import SCHEMA
from quantbt.diagnostics.quick_context import QuickContextV1, QuickSourceAccessV1, QuickStateV1
from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record
from tests.apf_q12113.fixtures import DAY, manifest, mark, reseal
from tests.apf_q12113.test_sources import _directory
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


@pytest.mark.parametrize("delay_index, counts", [(0, (3, 2, 0, 0)), (3, (2, 2, 1, 2))],
                         ids=["opening-mark", "single-closing-mark"])
def test_closing_exposure_uses_its_own_clock_on_archive_readback(tmp_path, delay_index, counts):
    bundles, plan, request, access = outage_inputs(periods=5, stress_start=6, stale_closings=())
    data = bundles[-1].record.data
    data["tables"]["economic_path"][delay_index]["available_at_ns"] = plan.asof_ns + 1
    candidate = reseal(data)
    grant = QuickSourceAccessV1.bind(
        candidate.manifest.identity, "nav", "1", role="development",
        start_ns=0, end_ns=plan.asof_ns, ready_ns=plan.asof_ns,
    )
    request = replace(request, grants=(*request.grants[:-1],
        APFRegimeRunAccessV1(candidate.manifest.key, (grant,))))
    access = replace(access, manifests=(*access.manifests, candidate.manifest.identity, grant.witness.manifest_id))
    bundles[-1] = candidate
    for item in bundles:
        _directory(tmp_path / item.manifest.key.run_id, item)

    for offset in (0, 1):
        cutoff = plan.asof_ns + offset
        reader = QuantBTDiagnostics(DirectoryEvidenceSource(tmp_path))
        result = reader.compare_regimes(
            plan=replace(plan, asof_ns=cutoff), comparison=request,
            access=replace(access, cutoff_ns=cutoff), include_cohort_audit=True,
        ).data
        audit = result["cohort_audit"]
        sleeve = audit["by_state"]["CALM"]["exposure_by_sleeve"][2]
        expected = counts if offset == 0 else (3, 2, 0, 5)
        assert tuple(sleeve[key] for key in (
            "active_samples", "flat_samples", "missing_samples", "matched_return_samples",
        )) == expected
        assert audit["calendar"]["scheduled"] == 5
        assert audit["calendar"]["matched_returns"] == expected[-1]
        assert sleeve["missing_reasons"] == (
            {"CLOSING_EXPOSURE_NOT_AVAILABLE_AT_CUTOFF": 1} if expected[2] else {}
        )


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


def resource_input(path, result, request, access, *, mutation=None, horizon_shift=0, ready_shift=0):
    candidate = asdict(request.candidate)
    data = dict(
        schema=SCHEMA, producer="registered-portfolios-authority",
        binding=dict(plan_id=result["plan_id"], recipe_id=result["recipe_id"], baseline_id=result["baseline_id"],
                     scope=result["context"]["scope"], evaluation=result["evaluation"],
                     currency=result["cohort"]["currency"], initial_capital=result["mandate"]["initial_capital"],
                     candidate=candidate),
        rows=[dict(manifest=row["manifest"],bundle=row["bundle"],available_ns=access.cutoff_ns,
                   collateral=collateral,venue=venue)
              for row,collateral,venue in zip(result["evidence"],
                  (["pool-7"], ["pool-8"], ["pool-7"]), (["X"], [], ["X"]), strict=True)],
    )
    if mutation:
        mutation(data)
    source = Record.of(data)
    path.write_text(source.payload)
    start, stop = result["evaluation"]
    source_witness = bind_regime_evidence_source(
        source.identity, role="development", start_ns=start+horizon_shift, end_ns=stop, ready_ns=stop+ready_shift,
    )
    current = replace(access, manifests=(*access.manifests,source_witness.manifest_id), cutoff_ns=stop+ready_shift)
    catalog = EvidenceCatalog((Source("resources",str(path),source.identity,path.stat().st_size,source_witness),), current)
    return current, dict(resource_catalog=catalog,resource_ref=catalog.ref("resources"))


def test_low_return_correlation_keeps_exact_shared_resource_warning(tmp_path):
    bundles, plan, request, access = outage_inputs(stale_closings=())
    original = audit(bundles,plan,request,access,include_cohort_audit=True).data
    pair = next(row for row in original["log_dependence"]["CALM"]["pairs"] if (row["left"],row["right"]) == (0,2))
    assert abs(pair["pearson"]["value"]) < .12
    current, opts = resource_input(tmp_path/"shared.json",original,request,access)
    result = audit(bundles,plan,request,current,include_cohort_audit=True,**opts).data
    warning = result["cohort_audit"].pop("crowding")
    prior = original["cohort_audit"].pop("crowding")
    assert result == original
    assert warning["lineage"] == prior["lineage"]
    for kind, resource in (("venue","X"),("collateral","pool-7")):
        assert warning[kind]["status"] == "SHARED_RESOURCE"
        assert warning[kind]["candidate_shared"] == [dict(resource_id=resource,columns=[0,2])]
    assert warning["resource_evidence"]["producer"] == "registered-portfolios-authority"


def test_resource_missing_and_invalid_witness_have_distinct_dispositions(tmp_path):
    bundles, plan, request, access = setup()
    original = audit(bundles,plan,request,access,include_cohort_audit=True).data

    def resource_rows(data):
        data["rows"][-1]["venue"] = None
        data["rows"][-1]["collateral"] = []

    current, opts = resource_input(tmp_path/"missing.json",original,request,access,mutation=resource_rows)
    review = audit(bundles,plan,request,current,include_cohort_audit=True,**opts).data["cohort_audit"]["crowding"]
    assert review["venue"]["status"] == "UNAVAILABLE" and review["venue"]["missing_columns"] == [2]
    assert review["collateral"]["status"] == "NO_CANDIDATE_SHARING"
    with pytest.raises(PermissionError,match="role/manifest"):
        audit(bundles,plan,request,access,include_cohort_audit=True,**opts)
    with pytest.raises(TypeError,match="requires an exact"):
        audit(bundles,plan,request,current,**opts)
    current, opts = resource_input(tmp_path/"late.json",original,request,access,ready_shift=1)
    with pytest.raises(PermissionError,match="evaluation window and cutoff"):
        audit(bundles,plan,request,current,include_cohort_audit=True,**opts)

    def wrong_account(data):
        data["rows"][0]["bundle"] = data["rows"][-1]["bundle"]

    current, opts = resource_input(tmp_path/"revision.json",original,request,access,mutation=wrong_account)
    with pytest.raises(EvidenceError,match="exact ordered account revisions"):
        audit(bundles,plan,request,current,include_cohort_audit=True,**opts)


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
