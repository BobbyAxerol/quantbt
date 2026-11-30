from dataclasses import asdict
import math

import pytest

from quantbt.diagnostics.apf import (EvidenceBundle, InMemoryEvidenceSource, QuantBTDiagnostics,
                                    PortfolioBaseline)
from quantbt.diagnostics.apf.normalization import normalize
from quantbt.metrics.reporting.flow_units import exact_interval

from .fixtures import DAY, YEAR, bundle, flow, flow_manifest, manifest, plan, reseal


def test_flow_boundary_peak_is_not_hidden_from_drawdown():
    f = flow(YEAR//2,100.,200.,300.)
    p = normalize(bundle((100.,225.),meta=flow_manifest(),cashflows=[f]),plan()).data
    assert p["metrics"]["total_return"]["value"] == pytest.approx(.5)
    assert p["metrics"]["investment_max_drawdown"]["value"] == pytest.approx(.25)
    assert p["rows"][-1]["investment_drawdown"] == pytest.approx(.25)
    assert [r["unit_nav"] for r in p["unit_path"]] == [1.,2.,2.,1.5]


def test_investment_event_boundary_can_reveal_drawdown_without_investor_flow():
    f = flow(YEAR//2,10.,100.,90.,kind="FEE")
    p = normalize(bundle((100.,110.),meta=flow_manifest(),cashflows=[f]),plan()).data
    assert p["metrics"]["total_return"]["value"] == pytest.approx(.1)
    assert p["metrics"]["investment_max_drawdown"]["value"] == pytest.approx(.1)


def test_insolvency_before_deposit_retains_crossing_not_fake_recapitalized_growth():
    f = flow(YEAR//2,150.,-50.,100.)
    p = normalize(bundle((100.,100.),meta=flow_manifest(),cashflows=[f]),plan()).data
    terminal = p["unit_path"][-1]
    assert terminal["unit_nav"] == -.5
    assert terminal["simple_net_return"] == -1.5
    assert terminal["log_net_return"] is None
    assert terminal["log_reason"] == "NONPOSITIVE_GROSS_RETURN"
    assert p["metrics"]["investment_max_drawdown"]["value"] == 1.5
    assert p["metrics"]["total_return"]["value"] is None
    assert "NONPOSITIVE_FLOW_BOUNDARY_REQUIRES_NEW_SEGMENT" in p["reasons"]


def test_explicit_recap_preserves_old_segment_boundary_loss():
    f = flow(YEAR//2,150.,-50.,100.)
    d = bundle((100.,100.),meta=flow_manifest(),cashflows=[f]).record.data
    d["tables"]["economic_path"][-1]["segment_id"] = "recapitalized"
    p = normalize(reseal(d),plan()).data
    old = [r for r in p["unit_path"] if r["segment_id"] == "s1"]
    assert old[-1]["simple_net_return"] == -1.5
    assert old[-1]["unit_nav"] == -.5
    assert p["unit_path"][-1]["unit_nav"] == 1
    assert p["metrics"]["investment_max_drawdown"]["value"] == 1.5
    assert p["metrics"]["total_return"]["value"] is None


def test_full_withdrawal_is_not_a_100_percent_investment_loss():
    f = flow(YEAR,100.,100.,0.,source="account",target="investor",kind="WITHDRAWAL")
    p = normalize(bundle((100.,0.),meta=flow_manifest(),cashflows=[f]),plan()).data
    assert p["unit_path"][-1]["unit_nav"] == 1
    assert p["metrics"]["investment_max_drawdown"]["value"] == 0
    assert "FULL_REDEMPTION_SCOPE_END_REQUIRED" in p["reasons"]
    assert p["metrics"]["physical_funds_max_drawdown"]["value"] == 1


def test_terminal_redemption_keeps_log_when_simple_return_overflows():
    result = exact_interval(1., 1e-200, 0., ((1e200, 0., -1e200),))

    assert result.unit_nav == 1e200
    assert result.simple_return is None
    assert result.simple_reason == "UNITIZATION_NUMERIC_OVERFLOW"
    assert result.log_return == math.log(1e200) - math.log(1e-200)
    assert result.log_reason is None
    assert result.terminal_reason == "FULL_REDEMPTION_SCOPE_END_REQUIRED"


def test_same_timestamp_boundary_peak_and_opening_baseline_are_retained():
    f = flow(0,100.,200.,300.,sequence=3)
    p = normalize(bundle((100.,225.),meta=flow_manifest(),cashflows=[f]),plan()).data
    assert p["metrics"]["total_return"]["value"] == pytest.approx(.5)
    assert p["metrics"]["investment_max_drawdown"]["value"] == pytest.approx(.25)


def test_straddling_is_oos_is_not_labeled_strict_oos():
    m = manifest(evidence_role="mixed")
    m["data_role_intervals"] = [dict(start_ns=0,end_ns=DAY,role="IS"),
                                dict(start_ns=DAY,end_ns=YEAR,role="strict_OOS")]
    p = normalize(bundle((100.,200.),meta=m),plan()).data
    row = p["rows"][-1]
    assert row["data_role"] == "mixed"
    assert row["simple_net_return"] is None
    assert "DATA_ROLE_BOUNDARY_REQUIRES_VALUATION" in row["reasons"]
    p = normalize(bundle((100.,200.,200.),times=(0,DAY,YEAR),meta=m),plan()).data
    assert p["rows"][-1]["data_role"] == "strict_OOS"
    assert p["rows"][-1]["simple_net_return"] == 0


def test_unavailable_valuation_is_masked_from_all_physical_outputs():
    b = bundle((100.,200.))
    d = b.record.data
    d["tables"]["economic_path"][-1]["available_at_ns"] = YEAR+1
    p = normalize(reseal(d),plan()).data
    assert p["rows"][-1]["native_equity"] is None
    assert p["rows"][-1]["physical_equity"] is None
    assert p["metrics"]["physical_funds_growth"]["value"] is None


def test_incomplete_physical_horizon_not_reported_as_full_period():
    p = normalize(bundle((100.,110.),times=(0,DAY),meta=manifest()),plan()).data
    assert "DECLARED_HORIZON_NOT_FULLY_OBSERVED" in p["reasons"]
    assert p["metrics"]["physical_funds_growth"]["value"] is None
    assert p["metrics"]["physical_funds_max_drawdown"]["value"] is None


def test_future_revision_mutation_cannot_change_asof_membership_or_result():
    old = bundle()
    m = manifest()
    m["key"]["revision"] = "2"
    m["supersedes"] = asdict(old.manifest.key)
    m["observation_status"] = "reconciled_revision"
    m["clock"]["available_at_ns"] = YEAR+1
    future_a, future_b = bundle((100.,80.),meta=m),bundle((100.,-1000.),meta=m)
    results = []
    for future in (future_a,future_b):
        s = QuantBTDiagnostics(InMemoryEvidenceSource((old,future)))
        c = s.catalog(asof_ns=YEAR)
        assert tuple(x.key for x in c.manifests) == (old.manifest.key,)
        results.append(s.apf(runs=(old.manifest.key,),plan=plan()))
    assert results[0].identity == results[1].identity
    new = QuantBTDiagnostics(InMemoryEvidenceSource((old,future_a))).apf(
        runs=(future_a.manifest.key,),plan=plan(asof_ns=YEAR+1))
    assert new.to_dict()["series"][0]["panel"]["metrics"]["total_return"]["value"] == pytest.approx(-.2)
    assert results[0].to_dict()["series"][0]["panel"]["metrics"]["total_return"]["value"] == pytest.approx(.1)


def test_baseline_existing_alpha_requires_explicit_update_action():
    b = bundle()
    baseline = PortfolioBaseline.from_dict(dict(schema="quantbt.apf_baseline.v1",baseline_id="p",
        revision="1",available_at_ns=YEAR,scope_id="account",capital_source_digest="d"*64,
        constituents=[dict(run_key=asdict(b.manifest.key),alpha_family_id="r",allocated_capital=100.)]))
    s = QuantBTDiagnostics(InMemoryEvidenceSource((b,)))
    r = s.apf(runs=(b.manifest.key,),plan=plan(),baseline=baseline,candidate=b.manifest.key)
    assert r.to_dict()["baseline_preflight"]["status"] == "ACTION_REQUIRED"
    r = s.apf(runs=(b.manifest.key,),plan=plan(),baseline=baseline,candidate=b.manifest.key,
              constituent_action="replace_current_version")
    assert r.to_dict()["baseline_preflight"]["status"] == "IDENTITY_QUALIFIED_ONLY"
    assert baseline.record.data["constituents"][0]["allocated_capital"] == 100


def test_simple_capital_algebra_is_not_a_log_mix():
    simple = .5*.5+.5*-.5
    incorrect_log_mix = math.expm1(.5*math.log1p(.5)+.5*math.log1p(-.5))
    assert simple == 0 and incorrect_log_mix == pytest.approx(-.13397459621556135)
    # Only algebra is checked here; no Q121-14 portfolio execution is claimed.


def test_public_summary_keeps_requested_role_support_without_private_ids():
    a = bundle((100.,101.,110.),times=(0,DAY,YEAR),meta=manifest(evidence_role="IS"))
    b = bundle((100.,101.,110.),times=(0,DAY,YEAR),meta=manifest(run="b",evidence_role="IS"))
    r = QuantBTDiagnostics(InMemoryEvidenceSource((a,b))).apf(runs=(a.manifest.key,b.manifest.key),plan=plan())
    p = r.to_dict(public=True)
    pair = p["requested_eligibility"]["comparisons"][0]
    assert pair["status"] == "DESCRIPTIVE_ONLY" and pair["eligible_overlap"] == 0
    assert p["panels"][0]["data_role"] == "IS"


def test_exposure_availability_follows_returned_values_not_empty_table_presence():
    p = normalize(bundle(exposure=[]),plan()).data
    assert not p["fields_available"]["exposure"]
    d = bundle().record.data
    d["tables"]["economic_path"][-1]["active_exposure"] = 1
    p = normalize(reseal(d),plan()).data
    assert p["fields_available"]["exposure"]


def test_non_economic_capital_denominator_does_not_become_twr():
    m = manifest()
    m["economics"]["capital_basis"] = "GROSS_NOTIONAL"
    p = normalize(bundle(meta=m),plan()).data
    assert "INCOMPATIBLE_CAPITAL_BASIS" in p["reasons"]
    assert p["metrics"]["total_return"]["value"] is None


def test_shared_account_without_sleeve_attribution_stays_account_only():
    m = manifest()
    m["scope"]["kind"] = "SLEEVE"
    p = normalize(bundle(meta=m),plan()).data
    assert "ATTRIBUTION_UNAVAILABLE" in p["reasons"]
    assert p["metrics"]["total_return"]["value"] is None
    assert normalize(bundle(),plan()).data["status"] == "SUPPORTED_RETURN"


def test_retired_alias_and_worker_retry_do_not_inflate_lineages_or_disappear():
    a = manifest(run="a",promotion_stage="retired")
    b = manifest(run="b",promotion_stage="retired")
    b["alpha"]["family_id"],b["alpha"]["lineage_id"] = a["alpha"]["family_id"],a["alpha"]["lineage_id"]
    b["worker_attempt"],b["research_attempt"] = "retry2",a["research_attempt"]
    first,second = bundle(meta=a),bundle(meta=b)
    r = QuantBTDiagnostics(InMemoryEvidenceSource((first,second))).apf(
        runs=(first.manifest.key,second.manifest.key),plan=plan())
    assert r.to_dict()["comparability"]["counts"] == dict(runs=2,families=1,lineages=1,research_attempts=1)


def test_export_failure_never_leaves_a_successful_commit(tmp_path,monkeypatch):
    import os
    b = bundle()
    r = QuantBTDiagnostics(InMemoryEvidenceSource((b,))).apf(runs=(b.manifest.key,),plan=plan())
    original = b.identity
    def failure(_fd):
        raise OSError("synthetic durable-write failure")
    monkeypatch.setattr(os,"fsync",failure)
    with pytest.raises(OSError):
        r.export(tmp_path/"failed")
    assert not (tmp_path/"failed/COMMITTED").exists()
    assert b.identity == original
