from dataclasses import replace
import math

import pytest

from quantbt.diagnostics.apf import (
    APFRegimeAllocationV1, APFRegimeRunAccessV1, EvidenceBundle, EvidenceError,
    InMemoryEvidenceSource, QuantBTDiagnostics,
)
from quantbt.diagnostics.quick_context import QuickSourceAccessV1
from quantbt.mode5.diagnostics.access import AccessPolicy
from tests.apf_q12113.fixtures import DAY
from tests.apf_q12114.test_regime_comparison import SLEEVES, invoke, setup


def planning_setup(*, dormant=False, missing=False, cap=1., fallback="cash", policy="inverse_vol"):
    bundles, plan, comparison, diagnostic = setup()
    evidence = invoke(bundles, plan, comparison, diagnostic)
    evaluations = []
    grants, owned = [], []
    for i, bundle in enumerate(bundles):
        data = bundle.record.data
        manifest = data["manifest"]
        manifest.pop("table_digest")
        manifest["key"]["revision"] = "train-1"
        manifest["clock"].update(end_ns=4*DAY,watermark_ns=4*DAY,available_at_ns=4*DAY)
        marks = data["tables"]["economic_path"][:5]
        if dormant:
            for point in marks:
                point["equity"] = 100.
        if missing and i == 2:
            marks[2]["status"] = "MISSING"
        prefix = EvidenceBundle.from_frames(manifest,economic_path=marks)
        evaluations.append(prefix)
        grant = QuickSourceAccessV1.bind(prefix.manifest.identity,"nav","1",role="development",
                                         start_ns=0,end_ns=4*DAY,ready_ns=4*DAY)
        grants.append(APFRegimeRunAccessV1(prefix.manifest.key,(grant,)))
        owned.extend((prefix.manifest.identity, grant.witness.manifest_id))
    prefix_plan = replace(plan, asof_ns=4*DAY, allowed_stages=("research",))
    access = AccessPolicy("prefix-selection",("development",),tuple(owned),8*DAY,"selection")
    recipe = replace(comparison.recipe, allocator=policy if policy != "fixed" else "equal_weight", max_weight=cap)
    request = APFRegimeAllocationV1(evidence.identity,tuple(grants),0,4*DAY,8*DAY,9*DAY,8*DAY,
                                   (.5,.5,0.),0.,fallback,policy,recipe)
    return evaluations, dict(comparison=evidence,training_plan=prefix_plan,
                             request=request,baseline=comparison.baseline,access=access)


def decide(prefix, options):
    return QuantBTDiagnostics(InMemoryEvidenceSource(prefix)).plan_regime_allocation(**options)


def test_inverse_vol_fits_only_separately_committed_prefix():
    prefix, options = planning_setup()
    result = decide(prefix,options).data
    p = result["plan"]
    assert p["status"] == "PLAN_READY" and p["training_support"] == 4
    assert p["training_interval"] == [0,4*DAY]
    vol = []
    for values in SLEEVES:
        xs = values[:4]
        mean = math.fsum(xs)/4
        vol.append(1/math.sqrt(math.fsum((x-mean)**2 for x in xs)/3))
    expected = [v/sum(vol) for v in vol]
    assert p["sleeve_weights"] == pytest.approx(expected)
    assert p["target_turnover"] == pytest.approx(sum(abs(a-b) for a,b in zip(expected,(.5,.5,0.))))
    assert p["actual_notional_turnover"] is None
    assert result["execution"]["status"] == "PLAN_ONLY"


@pytest.mark.parametrize(("policy","weights"),[("fixed",[.5,.5,0.]),("equal_weight",[1/3]*3)])
def test_reuses_fixed_and_equal_weight_authority(policy,weights):
    prefix, options = planning_setup(policy=policy)
    assert decide(prefix,options).data["plan"]["sleeve_weights"] == pytest.approx(weights)


@pytest.mark.parametrize(("arguments","status","reason"),[
    (dict(dormant=True), "FALLBACK", "NO_POSITIVE_VOL_SUPPORT"),
    (dict(missing=True), "FALLBACK", "INSUFFICIENT_COMPLETE_PREFIX"),
    (dict(missing=True,cap=.4,fallback="incumbent"), "INFEASIBLE", "INSUFFICIENT_COMPLETE_PREFIX"),
])
def test_dormant_missing_and_infeasible_prefix_controls(arguments,status,reason):
    prefix, options = planning_setup(**arguments)
    p = decide(prefix,options).data["plan"]
    assert (p["status"],p["reason"]) == (status,reason)
    if status == "FALLBACK":
        assert p["sleeve_weights"] == [0.]*3 and p["cash_weight"] == 1.
    else:
        assert p["sleeve_weights"] is None and p["target_turnover"] is None


def test_future_archive_suffix_keeps_decision_and_current_grants():
    prefix, options = planning_setup()
    first = decide(prefix,options)
    original = prefix[-1].record.data
    original["manifest"].pop("table_digest")
    original["manifest"]["key"]["revision"] = "future"
    original["manifest"]["clock"]["available_at_ns"] = 10*DAY
    original["tables"]["economic_path"][-1]["equity"] = 777.
    future = EvidenceBundle.from_frames(original["manifest"],**original["tables"])
    assert decide([*prefix, future],options).identity == first.identity
    access = options["access"]
    with pytest.raises(PermissionError,match="role/manifest"):
        decide(prefix,options | {"access":replace(access,manifests=access.manifests[1:])})
    with pytest.raises(PermissionError,match="selection grants"):
        decide(prefix,options | {"access":replace(access,purpose="diagnostic")})
    late_plan = replace(options["training_plan"], asof_ns=9*DAY)
    with pytest.raises(PermissionError,match="selection grants"):
        decide(prefix, options | {"training_plan":late_plan})


def test_observed_comparison_values_do_not_feed_the_plan():
    from quantbt.mode5.dossier.records import Record

    prefix, options = planning_setup()
    first = decide(prefix, options).data
    old = options["comparison"].data
    old["cohort"]["periods"][-1]["simple_returns"] = [.9,.8,.7]
    other = Record.of(old)
    request = replace(options["request"],comparison_id=other.identity)
    second = decide(prefix, options | {"comparison":other,"request":request}).data
    assert second["comparison_id"] != first["comparison_id"]
    assert second["decision_id"] == first["decision_id"]


def test_joint_replay_rejected_before_archive_or_financial_calls(monkeypatch):
    prefix, options = planning_setup()
    service = QuantBTDiagnostics(InMemoryEvidenceSource(prefix))

    def forbidden(*args,**kwargs):
        pytest.fail("joint replay refusal must precede source or account work")

    monkeypatch.setattr(service,"_validated_snapshot",forbidden)
    monkeypatch.setattr(service,"compare_joint_replays",forbidden)
    request = replace(options["request"],mode="joint_replay")
    with pytest.raises(EvidenceError,match="EXECUTION_REPLAY_REQUIRED"):
        service.plan_regime_allocation(**(options | {"request":request}))
