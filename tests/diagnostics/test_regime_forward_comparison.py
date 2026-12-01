"""Independent expected quantities for retained Forward development labels."""

from dataclasses import replace

import pytest

from examples.ri_research_forward import forward_example, forward_inputs, seal_forward
from quantbt.diagnostics import ResearchDecisionReport
from quantbt.mode5.diagnostics.identity import canonical


def _compare(archives, request, **changes):
    return ResearchDecisionReport.compare_forward_origins(archives, **(request | changes))


def _origins(result):
    return {row["fold_id"]: row for row in result.data["origins"]}


def test_literal_paired_summary_retains_every_registered_origin(tmp_path):
    result = forward_example(tmp_path / "complete")
    rows = _origins(result)
    assert len(rows) == 12
    assert rows["positive"]["labels"] == dict(anchor=.5, challenger=.75, challenger_minus_anchor=.25)
    assert rows["null"]["labels"]["challenger_minus_anchor"] == 0
    assert rows["late"]["labels"]["challenger_minus_anchor"] == .125
    assert rows["failed"]["status"] == "FAILED_OPERAND"
    assert rows["missing_operand"]["status"] == "MISSING_OPERAND"
    assert rows["missing_observer"]["status"] == "MISSING_AT_CUTOFF"
    assert rows["same"]["status"] == "SAME_EVALUATION"
    assert rows["overlap"]["reason"] == rows["overlap-alias"]["reason"] == "OVERLAPPING_ORIGIN_GROUP"
    assert rows["purged"]["reason"] == "PURGED_PROTECTED_TARGET_OVERLAP"
    assert rows["embargoed"]["reason"] == "EMBARGOED_TARGET_GROUP"
    summary = result.data["summary"]
    assert summary["matched_origins"] == 4
    assert (summary["positive"], summary["ties"], summary["negative"]) == (3, 1, 0)
    assert summary["mean_difference"] == pytest.approx(.725 / 4)
    assert "NATIVE_EXECUTION_EVIDENCE_REQUIRED" in result.data["blockers"]


def test_aggregate_budget_stops_before_qualifying_later_origins(tmp_path, monkeypatch):
    roster, folds = forward_inputs()
    archives, request = seal_forward(tmp_path / "budget", roster, folds)
    baseline = _compare(archives, request)
    exact_bytes = len(baseline.payload.encode("utf-8"))
    assert _compare(archives, request, max_report_bytes=exact_bytes) == baseline
    with pytest.raises(ValueError, match="forward comparison report budget exceeded"):
        _compare(archives, request, max_report_bytes=exact_bytes - 1)

    first_rows = baseline.data["origins"][:2]
    cap = len(canonical(first_rows).encode("utf-8")) - 1
    assert all(len(canonical(row["qualified_origin"]).encode("utf-8")) < cap for row in first_rows)
    visited = []
    qualify = ResearchDecisionReport.qualify_forward_origin

    def trace(evidence, **kwargs):
        visited.append(evidence.fold_id)
        return qualify(evidence, **kwargs)

    monkeypatch.setattr(ResearchDecisionReport, "qualify_forward_origin", staticmethod(trace))
    with pytest.raises(ValueError, match="forward comparison report budget exceeded"):
        _compare(archives, request, max_report_bytes=cap)
    assert visited == ["positive", "null"]


def test_only_null_pairs_remain_zero_without_claiming_missing_origins(tmp_path):
    roster, folds = forward_inputs(positive_value=.5)
    archives, request = seal_forward(tmp_path / "neutral", roster, folds)
    eligible = tuple(origin for origin in archives if origin.fold.fold_id in {"positive", "null"})
    data = _compare(eligible, request).data
    assert data["summary"]["matched_origins"] == data["summary"]["ties"] == 2
    assert data["summary"]["mean_difference"] == 0
    assert data["coverage"] == "PARTIAL"


def test_late_publication_and_future_mutation_cannot_change_earlier_result(tmp_path):
    roster, folds = forward_inputs()
    first, request = seal_forward(tmp_path / "initial", roster, folds)
    changed_roster, changed_folds = forward_inputs(future_value=.05, late_delay=17)
    assert changed_roster == roster
    second, changed = seal_forward(tmp_path / "modified", changed_roster, changed_folds)
    late = next(row for row in roster["origins"] if row["fold_id"] == "late")
    before = replace(request["access"], cutoff_ns=late["nominal_ns"] + 1)
    a = _compare(first, request, access=before)
    b = _compare(second, changed, access=before)
    assert a == b
    assert _origins(a)["late"]["status"] == "MISSING_AT_CUTOFF"
    assert _origins(a)["future"]["status"] == "PENDING_MATURITY"
    exact_ready = replace(before, cutoff_ns=folds["late"].witness.ready_ns)
    assert _origins(_compare(first, request, access=exact_ready))["late"]["labels"] is None
    after_ready = replace(before, cutoff_ns=exact_ready.cutoff_ns + 1)
    late_result = _origins(_compare(first, request, access=after_ready))["late"]
    assert late_result["status"] == "MATCHED_RETAINED_LABELS"
    label = late_result["qualified_origin"]["comparison"]["challenger"]
    assert label["nominal_maturity_ns"] < label["label_available_ns"]


def test_revocation_rejected_before_reading_labels_cold_and_warm(tmp_path, monkeypatch):
    roster, folds = forward_inputs()
    archives, request = seal_forward(tmp_path / "scope", roster, folds)
    target = next(origin for origin in archives if origin.fold.fold_id == "positive")
    role = target.catalog.manifest.data["sources"][1]["witness"]["manifest_id"]
    allowed = request["access"]
    denied = replace(allowed, manifests=tuple(ref for ref in allowed.manifests if ref != role))
    with pytest.raises(PermissionError, match="not authorized"):
        _compare(archives, request, access=denied)
    original = _compare(archives, request)

    def unexpected(*_):
        pytest.fail("revoked source read")

    monkeypatch.setattr(target.catalog, "require_ref", unexpected)
    with pytest.raises(PermissionError, match="not authorized"):
        _compare(archives, request, access=denied)
    assert original.data["summary"]["matched_origins"] == 4


def test_incompatible_horizon_and_protected_groups(tmp_path):
    roster, folds = forward_inputs()
    roster["origins"][0]["stop_ns"] += 1
    archives, request = seal_forward(tmp_path / "wrong", roster, folds)
    with pytest.raises(ValueError, match="equal horizon"):
        _compare(archives, request)


def test_different_original_sample_support_refuses_comparison(tmp_path):
    roster, folds = forward_inputs()
    fold = folds["positive"]
    anchor, challenger = fold.revision.outcomes
    challenger = replace(challenger, observation=replace(challenger.observation, sample_count=89))
    folds["positive"] = replace(fold, revision=replace(fold.revision, outcomes=(anchor, challenger)))
    archives, request = seal_forward(tmp_path / "unmatched", roster, folds)
    row = _origins(_compare(archives, request))["positive"]
    assert row["status"] == "INCOMPATIBLE_OPERAND"
    assert row["reason"] == "EXACT_LABEL_SUPPORT_MISMATCH"
    assert row["labels"] is None


def test_distinct_overlapping_target_groups_are_refused_before_archive_reads(tmp_path):
    roster, folds = forward_inputs()
    original = roster["origins"][0]
    sibling = dict(original, fold_id="new-target", group_id="different-target",
                   **{name: original[name] + 1 for name in
                      ("origin_ns", "information_cutoff_ns", "start_ns", "stop_ns", "nominal_ns")})
    roster["origins"].append(sibling)
    archives, request = seal_forward(tmp_path / "overlap", roster, folds)
    rows = _origins(_compare(archives, request))
    assert rows["new-target"]["reason"] == rows["positive"]["reason"] == "OVERLAPPING_TARGET_GROUP"
    assert rows["positive"]["qualified_origin"] is None
