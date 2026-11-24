"""Composed public identity/clock controls; main owns installed execution/capture.

A121-05/API-18 remain OPEN in identity-risk-review.json: current APF does not
qualify leverage/risk-sizing schedules. No profile-label proxy is tested here.
"""

from dataclasses import asdict

import numpy as np
import pytest

from quantbt.diagnostics.apf import (
    APFMandate, APFPlan, APFRecipe, InMemoryEvidenceSource, PortfolioBaseline,
    QuantBTDiagnostics,
)
from tests.apf_q12113.fixtures import reseal

from .fixtures import DAY, evidence


END = 64
CAPITAL = 20000.


def _baseline(*allocations):
    return PortfolioBaseline.from_dict(dict(
        schema="quantbt.apf_baseline.v1", baseline_id="composed-public-book",
        revision="1", available_at_ns=0, scope_id="synthetic-fund",
        capital_source_digest="d" * 64,
        constituents=[dict(run_key=asdict(bundle.manifest.key),
            alpha_family_id=bundle.manifest.record.data["alpha"]["family_id"],
            allocated_capital=capital) for bundle, capital in allocations]))


def _mandate(**changes):
    options = dict(candidate_role="replacement", funding_rule="specific_sleeve",
        initial_capital=CAPITAL, sizes=(0., .5), cash_return_per_period=0.,
        allocator_cost_per_period=0., materiality=.00005,
        dd_noninferiority=.02, es_noninferiority=.002)
    return APFMandate(**(options | changes))


def test_a121_02_namespace_revision_schedule_update_conserves_family_capital():
    incumbent = evidence("identity-incumbent", np.resize([-.125, .125, 0., 0.], END))
    other = evidence("identity-other", np.resize([.0625, 0., -.0625, 0.], END))
    data = evidence("identity-incumbent", np.resize([.125, -.125, 0., 0.], END),
                    revision="7").record.data
    data["manifest"]["key"]["source_namespace"] = "synthetic-candidate-archive"
    data["manifest"]["alpha"]["version_id"] = "v2"
    data["manifest"]["alpha"]["parameter_binding"] = dict(kind="SCHEDULE", digest="e" * 64)
    candidate = reseal(data)
    bundles = (incumbent, other, candidate)
    sealed_inputs = tuple(bundle.record.payload for bundle in bundles)
    runs = tuple(bundle.manifest.key for bundle in bundles)
    baseline = _baseline((incumbent, CAPITAL / 2), (other, CAPITAL / 2))
    sealed_baseline = baseline.record.payload
    service = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    plan = APFPlan(END * DAY, "USD", "USD", "UTC_24x7", DAY, purpose="CONTRIBUTION")
    request = dict(runs=runs, plan=plan, baseline=baseline, candidate=runs[-1])

    preflight = service.apf(**request).to_dict()
    guard = preflight["baseline_preflight"]
    assert guard["already_constituent"] is True
    assert guard["status"] == "ACTION_REQUIRED"
    assert guard["reason"] == "EXPLICIT_REPLACE_OR_UPDATE_REQUIRED"
    assert guard["action"] is None
    assert "analysis" not in preflight
    old_meta, new_meta = (bundle.manifest.record.data for bundle in (incumbent, candidate))
    assert old_meta["key"]["run_id"] == new_meta["key"]["run_id"]
    for field in ("source_namespace", "revision"):
        assert old_meta["key"][field] != new_meta["key"][field]
    assert old_meta["alpha"]["family_id"] == new_meta["alpha"]["family_id"]
    assert old_meta["alpha"]["parameter_binding"] != new_meta["alpha"]["parameter_binding"]
    assert new_meta["alpha"]["parameter_binding"]["kind"] == "SCHEDULE"
    assert preflight["input_inventory"][-1]["parameter_schedule"] == "DIGEST_ONLY"

    recipe = APFRecipe(0, END * DAY, "composed-identity-v1", draws=2)
    mandate = _mandate(replacement=runs[0])
    for action in ("replace_current_version", "incremental_weight_change"):
        report = service.apf(**request, analysis_recipe=recipe, mandate=mandate,
                             constituent_action=action).to_dict()
        guard = report["baseline_preflight"]
        assert guard["status"] == "IDENTITY_QUALIFIED_ONLY"
        assert guard["already_constituent"] is True
        assert guard["action"] == action and guard["reason"] is None
        assert guard["candidate"] == asdict(runs[-1])
        assert [entry["manifest"]["key"] for entry in report["series"]] == [
            asdict(key) for key in runs]
        analysis = report["analysis"]
        contribution = analysis["contribution"]
        assert contribution["status"] == "RETURN_SCREEN_NOT_EXECUTION_VERIFIED"
        assert contribution["mandate"]["replacement"] == asdict(runs[0])
        zero, updated = contribution["surface"]
        assert zero["effective_weights"]["candidate_book"] == [.5, .5, 0.]
        assert updated["status"] == "APPROXIMATE_INDEPENDENT_SLEEVE_SCREEN"
        weights = updated["effective_weights"]
        assert weights["incumbent"] == [.5, .5, 0.]
        assert weights["candidate_book"] == [0., .5, .5]
        assert weights["cash"] == 0.
        assert sum(weights["candidate_book"]) + weights["cash"] == 1.
        assert weights["candidate_book"][0] + weights["candidate_book"][2] == .5
        assert updated["capital_required"] == CAPITAL
        assert updated["execution_status"] == "REQUIRES_ACTUAL_JOINT_REPLAY"
        assert updated["contrasts"]["new_minus_p0"]["intervals"]["status"] == "INSUFFICIENT"
        assert analysis["allocator"]["status"] == "UNAVAILABLE"
        assert analysis["factor_replication"]["status"] == "UNAVAILABLE"
        assert analysis["score_or_capital_mutation"] is False
    assert service.work["analysis_runs"] == 2
    assert service.work["normalizations"] == 3
    assert service.work["financial_replays"] == 0
    assert baseline.record.payload == sealed_baseline
    assert tuple(bundle.record.payload for bundle in bundles) == sealed_inputs


def test_a121_08_delayed_stale_missing_clone_keeps_common_clock_dependence():
    # Binary-exact NAV ratios keep clone identity exact across the declared restart.
    returns = np.resize([-.5, 1., 0., 0.], END)
    reference = evidence("clock-reference", returns, lineage="shared-clock-lineage")
    clone = evidence("clock-clone", returns, lineage="shared-clock-lineage")
    data = clone.record.data
    data["manifest"]["key"]["revision"] = "3"
    data["manifest"]["supersedes"] = asdict(clone.manifest.key)
    points = data["tables"]["economic_path"]
    points[33]["available_at_ns"] = (END + 1) * DAY
    points[34]["status"] = "STALE"
    points[34]["equity"] = points[33]["equity"]
    for point in points[36:]:
        point["segment_id"] = "declared-post-outage-restart"
    del points[35]
    outage = reseal(data)
    bundles = (reference, clone, outage)
    sealed_inputs = tuple(bundle.record.payload for bundle in bundles)
    service = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    plan = APFPlan(END * DAY, "USD", "USD", "UTC_24x7", DAY, purpose="CONTRIBUTION")
    recipe = APFRecipe(0, END * DAY, "composed-clock-v1", draws=2)
    baseline = _baseline((reference, CAPITAL))
    mandate = _mandate(candidate_role="diversifier", funding_rule="proportional", sizes=(0., .25))
    reports = []
    for candidate in (clone, outage):
        reports.append(service.apf(runs=(reference.manifest.key, candidate.manifest.key),
            plan=plan, analysis_recipe=recipe, candidate=candidate.manifest.key,
            baseline=baseline, mandate=mandate).to_dict())

    clean, damaged = reports
    expected = [[(end - 1) * DAY, end * DAY]
                for end in (*range(1, 33), *range(37, END + 1))]
    assert clean["status"] == "QUALIFIED_LEVEL_R"
    assert damaged["status"] == "PARTIAL_EVIDENCE"
    assert clean["analysis"]["support"]["joint_observations"] == END
    assert clean["analysis"]["support"]["complete_calendar"] is True
    assert damaged["analysis"]["support"]["joint_observations"] == len(expected) == 60
    assert damaged["analysis"]["support"]["complete_calendar"] is False
    pair = damaged["comparability"]["pairs"][0]
    assert pair["status"] == "DESCRIPTIVE_ONLY"
    assert "PARTIAL_RETURN_COVERAGE" in pair["warnings"]
    assert "SHARED_LINEAGE_NOT_INDEPENDENT_EVIDENCE" in pair["warnings"]
    assert pair["simple_overlap"] == pair["log_overlap"] == pair["eligible_overlap"] == 60
    assert pair["intervals"] == pair["eligible_intervals"] == expected
    assert damaged["comparability"]["sample_plan"]["joint_intervals"] == expected
    for report in reports:
        analysis = report["analysis"]
        diagnostics = analysis["dependence"][0]["diagnostics"]
        assert diagnostics["exact_observed_return_clone"] is True
        assert diagnostics["same_lineage"] is True
        assert diagnostics["unconditional"]["pearson_simple"]["value"] == pytest.approx(1.)
        assert diagnostics["unconditional"]["pearson_log"]["value"] == pytest.approx(1.)
        assert diagnostics["unconditional"]["spearman"]["value"] == pytest.approx(1.)
        assert diagnostics["unconditional"]["pearson_simple"]["n"] == diagnostics["n"]
        assert analysis["return_novelty"] == "EXACT_OBSERVED_CLONE_REWEIGHTING_NOT_NEW_RETURN_DIVERSIFIER"
        assert analysis["allocator"]["status"] == "UNAVAILABLE"
        assert analysis["factor_replication"]["status"] == "UNAVAILABLE"
        assert analysis["score_or_capital_mutation"] is False
    diagnostics = damaged["analysis"]["dependence"][0]["diagnostics"]
    assert diagnostics["intervals"] == expected
    assert diagnostics["calendar_complete"] is False
    assert diagnostics["exclusions"][1]["invalid_or_ineligible_rows"] == 3
    assert diagnostics["lags"] == dict(
        status="BLOCKED", reason="COMPLETE_CALENDAR_REQUIRED_NOT_ROW_NUMBER_SHIFT")
    assert diagnostics["rolling"] == dict(status="BLOCKED", reason="COMPLETE_CALENDAR_REQUIRED")
    assert clean["analysis"]["dependence"][0]["diagnostics"]["rolling"]["status"] == "AVAILABLE"
    contribution = damaged["analysis"]["contribution"]
    assert contribution["status"] == "BLOCKED"
    assert contribution["reason"] == "COMPLETE_COMMON_CALENDAR_REQUIRED"
    assert contribution["surface"] == []
    rows = {row["period_end_ns"]: row for row in damaged["series"][1]["panel"]["rows"]}
    assert "VALUATION_NOT_AVAILABLE" in rows[33 * DAY]["reasons"]
    assert rows[33 * DAY]["native_equity"] is rows[33 * DAY]["physical_equity"] is None
    assert "VALUATION_STALE" in rows[34 * DAY]["reasons"]
    assert 35 * DAY not in rows
    assert "CALENDAR_GAP_OR_FREQUENCY_MISMATCH" in rows[36 * DAY]["reasons"]
    for end in (33, 34, 36):
        assert rows[end * DAY]["simple_net_return"] is None
        assert rows[end * DAY]["log_net_return"] is None
    assert rows[37 * DAY]["simple_net_return"] == -.5
    assert rows[38 * DAY]["simple_net_return"] == 1.
    assert service.work["analysis_runs"] == 2
    assert service.work["normalizations"] == 3
    assert service.work["financial_replays"] == 0
    assert tuple(bundle.record.payload for bundle in bundles) == sealed_inputs
