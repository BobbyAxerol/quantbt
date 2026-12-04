from dataclasses import asdict, replace
import math

import numpy as np
import pandas as pd
import pytest

from quantbt.diagnostics.apf import (
    APFMandate, APFPlan, APFRecipe, APFRegimeComparisonV1, APFRegimeRunAccessV1, APFRiskComparisonV1,
    DirectoryEvidenceSource, EvidenceBundle, EvidenceError, InMemoryEvidenceSource,
    PortfolioBaseline, QuantBTDiagnostics, export_evidence,
)
from quantbt.diagnostics.quick_context import QuickContextV1, QuickSourceAccessV1, QuickStateV1
from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness
from tests.apf_q12113.fixtures import DAY, manifest, mark


SLEEVES = (
    (.02, .08, -.04, .08, -.05, .04, -.02, .07),
    (.01, -.02, .01, -.01, .04, -.02, .02, -.01),
    (-.03, .02, -.02, .01, .06, -.01, .04, .01),
)
LABELS = ("UNKNOWN", "A", "A", "A", "A", "B", "B", "B")


def setup(*, stale=False, terminal=False):
    bundles = []
    for i, (name, returns) in enumerate(zip(("incumbent-a", "incumbent-b", "candidate"), SLEEVES)):
        m = manifest(run=name, end=8*DAY, evidence_role="IS")
        m["scope"]["scope_id"] = name
        m["clock"]["frequency_ns"] = DAY
        equity = 100.0
        points = [mark(0, equity)]
        for j, r in enumerate(returns, 1):
            equity *= 1+r
            points.append(mark(j*DAY, equity))
        if i == 2 and stale:
            points[-2]["status"] = "STALE"
        if i == 2 and terminal:
            points[-1]["equity"] = 0.
        bundles.append(EvidenceBundle.from_frames(m, economic_path=pd.DataFrame(points)))
    keys = tuple(b.manifest.key for b in bundles)
    baseline = PortfolioBaseline.from_dict(dict(schema="quantbt.apf_baseline.v1", baseline_id="p0",
        revision="1", available_at_ns=0, scope_id="experiment", capital_source_digest="c"*64,
        constituents=[dict(run_key=asdict(k), alpha_family_id=k.run_id, allocated_capital=50.)
                      for k in keys[:-1]]))
    states, grants = [], []
    for i, label in enumerate(LABELS[1:], 1):
        witness = AccessWitness(f"feature-{i}", "development", (i-1)*DAY, i*DAY, i*DAY)
        states.append(QuickStateV1((i-1)*DAY, i*DAY, i*DAY, i*DAY, 1, (i+1)*DAY,
                                  f"v{i}", label, "development", (witness,)))
    context = QuickContextV1("hard-state", "experiment", tuple(states))
    identities = [item for state in states for item in
                  (context.witness(state).manifest_id, state.dependencies[0].manifest_id)]
    for b in bundles:
        source = QuickSourceAccessV1.bind(b.manifest.identity, "nav", "1", role="development",
                                         start_ns=0, end_ns=8*DAY, ready_ns=8*DAY)
        grants.append(APFRegimeRunAccessV1(b.manifest.key, (source,)))
        identities.extend([b.manifest.identity, source.witness.manifest_id])
    access = AccessPolicy("scoped", ("development",), tuple(identities), 8*DAY, "diagnostic")
    plan = APFPlan(8*DAY, "USD", "USD", "UTC_24x7", DAY, purpose="CONTRIBUTION", allowed_roles=("IS",))
    recipe = APFRecipe(0,8*DAY,"literal-regime-v1", min_pair=2, tail_mass=.25, min_tail_mass=.5)
    mandate = APFMandate("diversifier","proportional",100.,(0.,.1),0.,0.,0.,0.,0.)
    request = APFRegimeComparisonV1(context,keys[0],tuple(grants),baseline,keys[-1],mandate,recipe)
    return bundles, plan, request, access


def invoke(bundles, plan, request, access):
    return QuantBTDiagnostics(InMemoryEvidenceSource(bundles)).compare_regimes(
        plan=plan, comparison=request, access=access)


def test_independent_population_oracle_and_signed_volatility():
    bundles, plan, request, access = setup()
    data = invoke(bundles,plan,request,access).data
    assert data["status"] == "FULL_COMMON_COHORT"
    assert [row["label"] for row in data["cohort"]["periods"]] == list(LABELS)
    assert data["cohort"]["eligible"] == 8 and data["cohort"]["unknown"] == 1
    cov = data["covariance"]
    for a in range(3):
        for b in range(3):
            ma, mb = [math.fsum(SLEEVES[i])/8 for i in (a,b)]
            expected = math.fsum((x-ma)*(y-mb) for x,y in zip(SLEEVES[a],SLEEVES[b]))/8
            within = 0.
            for label in set(LABELS):
                rows = [i for i,l in enumerate(LABELS) if l==label]
                ca, cb = (math.fsum(SLEEVES[i][j] for j in rows)/len(rows) for i in (a,b))
                within += math.fsum((SLEEVES[a][j]-ca)*(SLEEVES[b][j]-cb) for j in rows)/8
            assert cov["total"][a][b] == pytest.approx(expected)
            assert cov["within"][a][b] == pytest.approx(within)
            assert cov["between"][a][b] == pytest.approx(expected-within)
    assert cov["variance_contributions"]["total"][1] < 0.
    assert sum(sum(cov["contributions_to_total_volatility"][k]) for k in ("within","between")) == pytest.approx(cov["volatility"])
    for field in ("total","within","between"):
        assert min(np.linalg.eigvalsh(cov[field])) >= -1e-14
    assert data["risk"]["native"]["status"] == "UNAVAILABLE"
    assert data["log_dependence"]["A"]["common_log_observations"] == 4


def test_same_capital_paths_and_three_tail_questions():
    bundles, plan, request, access = setup()
    data = invoke(bundles,plan,request,access).data
    zero, live = data["screen"]["surface"]
    s = zero["summaries"]
    assert s["p0"] == s["pcash"] == s["pnew"]
    assert live["initial_capital"] == 100. and live["realized_fills"] is None
    controls = [(.5,.5,0.),(.45,.45,0.),(.45,.45,.1)]
    for (name, path), weights in zip(live["summaries"].items(), controls):
        returns = [sum(w*r for r,w in zip(row,weights)) for row in zip(*SLEEVES)]
        assert path["path"][-1]["unit_nav"] == pytest.approx(math.prod(1+r for r in returns))
        assert sum(row[name+"_pnl"] for row in live["state_contribution"].values()) == pytest.approx(
            100.*(math.prod(1+r for r in returns)-1.))
    tails = data["tails"]
    assert tails["own_tail"]["candidate_minus_baseline_es"] is not None
    assert set(tails["by_state"]) == {"UNKNOWN","A","B"}
    assert tails["by_state"]["A"]["global_baseline_stress"]["threshold"] == tails["global_baseline_cutoff"]
    assert tails["by_state"]["A"]["within_state_tail"]["threshold_left"]["value"] != tails["global_baseline_cutoff"]


def test_terminal_loss_preserved_with_separate_log_mask_and_stale_exclusion():
    ends = setup(terminal=True)
    data = invoke(*ends).data
    assert data["cohort"]["periods"][-1]["simple_returns"][-1] == -1.
    assert data["log_dependence"]["B"]["log_excluded"] == 1
    assert data["cohort"]["eligible"] == 8
    data = invoke(*setup(stale=True)).data
    assert data["status"] == "OBSERVED_COHORT_ONLY"
    assert data["cohort"]["eligible"] <= 6
    assert data["cohort"]["periods"][-2]["exclusions"][0]["column"] == 2
    assert "VALUATION_STALE" in data["cohort"]["periods"][-2]["exclusions"][0]["reasons"]
    assert data["screen"]["surface"][1]["reason"] == "COMPLETE_COMMON_CALENDAR_REQUIRED"
    assert data["tails"]["status"] == "OBSERVED_COHORT_ONLY"


def test_immutable_prefix_and_directory_frame_parity(tmp_path):
    bundles, plan, request, access = setup()
    expected = invoke(bundles,plan,request,access)
    for bundle in bundles:
        export_evidence(bundle,tmp_path/bundle.manifest.key.run_id)
    service = QuantBTDiagnostics(DirectoryEvidenceSource(tmp_path))
    assert service.compare_regimes(plan=plan,comparison=request,access=access).payload == expected.payload
    future = AccessWitness("ungranted-future","development",8*DAY,9*DAY,9*DAY)
    future_state = QuickStateV1(8*DAY,9*DAY,9*DAY,9*DAY,1,10*DAY,"future","C","development",(future,))
    ctx = replace(request.context, observations=(*request.context.observations,future_state))
    assert service.compare_regimes(plan=plan,comparison=replace(request,context=ctx),access=access).identity == expected.identity
    with pytest.raises(PermissionError, match="role/manifest"):
        service.compare_regimes(plan=plan,comparison=request,access=replace(access,manifests=access.manifests[1:]))


def test_incompatible_funding_cutoff_and_legacy_path():
    bundles, plan, request, access = setup()
    original = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    before = original.apf(runs=tuple(b.manifest.key for b in bundles),plan=plan)
    original.compare_regimes(plan=plan,comparison=request,access=access)
    after = original.apf(runs=tuple(b.manifest.key for b in bundles),plan=plan)
    assert before.identity == after.identity
    with pytest.raises(EvidenceError, match="same-capital"):
        replace(request,mandate=replace(request.mandate,funding_rule="new_capital"))
    with pytest.raises(PermissionError, match="descriptive access"):
        original.compare_regimes(plan=plan,comparison=request,access=replace(access,cutoff_ns=plan.asof_ns-1))


def test_declared_sizing_preserves_missing_observations():
    bundles, plan, request, access = setup()
    result = QuantBTDiagnostics(InMemoryEvidenceSource(bundles)).compare_regimes(
        plan=plan, comparison=request, access=access, risk_comparison=APFRiskComparisonV1(maximum_age_ns=0))
    data = result.data
    assert data["risk"]["declared_gross_sizing"]["counts"]["UNAVAILABLE"] == 3
    assert all(row["supported_intervals"] == 0 for row in data["risk"]["declared_gross_sizing"]["runs"])
    assert data["screen"]["status"] == "BLOCKED"
    assert "RISK_STANDARDIZATION_OR_ACTUAL_JOINT_REPLAY_REQUIRED" in data["screen"]["reasons"]


def test_required_account_grant_checked_before_table_materialization(monkeypatch):
    from quantbt.diagnostics.apf.sources import Catalog

    bundles, plan, request, access = setup()
    removed = bundles[-1].manifest.identity
    narrower = replace(access, manifests=tuple(ref for ref in access.manifests if ref != removed))

    def forbidden(*args, **kwargs):
        pytest.fail("snapshot was materialized before exact account authorization")

    monkeypatch.setattr(Catalog, "snapshot", forbidden)
    with pytest.raises(PermissionError, match="role/manifest"):
        invoke(bundles, plan, request, narrower)


def test_fixed_multi_size_surface_keeps_common_capital_and_per_size_tail_support(tmp_path):
    from os import environ
    from pathlib import Path

    bundles, plan, request, access = setup()
    sizes = (0., .1, .2, .7)
    mandate = replace(request.mandate, sizes=sizes, candidate_cap=.5)
    grid = replace(request, mandate=mandate)
    service = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    result = service.compare_regimes(plan=plan, comparison=grid, access=access)
    report = result.data
    surface = report["screen"]["surface"]
    assert [row["size"] for row in surface] == list(sizes)
    assert surface[-1] == dict(size=.7, status="BLOCKED", reason="CANDIDATE_CAP")
    assert report["tails"]["status"] == "PARTIAL"
    tails = report["tails"]["by_size"]
    assert [row["size"] for row in tails] == list(sizes[1:])
    assert tails[-1] == dict(size=.7, status="UNAVAILABLE", reason="CANDIDATE_CAP")
    for size, row, tail in zip(sizes[1:3], surface[1:3], tails[:2], strict=True):
        isolated = invoke(bundles, plan, replace(grid, mandate=replace(mandate, sizes=(0., size))), access).data
        assert isolated["screen"]["surface"][1] == row
        assert tail == dict(size=size, **isolated["tails"])
        expected = math.prod(1 + .5*(1-size)*(a+b) + size*c for a,b,c in zip(*SLEEVES, strict=True))
        assert row["summaries"]["pnew"]["path"][-1]["unit_nav"] == pytest.approx(expected)
        assert sum(cell["pnew_pnl"] for cell in row["state_contribution"].values()) == pytest.approx(100*(expected-1))
    assert surface[0]["summaries"]["p0"] == surface[0]["summaries"]["pnew"]
    assert report["risk"]["native"]["status"] == "UNAVAILABLE"
    assert service.work["financial_replays"] == 0
    for bundle in bundles:
        export_evidence(bundle, tmp_path/bundle.manifest.key.run_id)
    assert QuantBTDiagnostics(DirectoryEvidenceSource(tmp_path)).compare_regimes(
        plan=plan, comparison=grid, access=access) == result
    if "QUANTBT_RI_MULTI_SIZE_EVIDENCE" in environ:
        with (Path(environ["QUANTBT_RI_MULTI_SIZE_EVIDENCE"])/"result.json").open("x") as out:
            out.write(result.payload)
