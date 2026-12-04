from dataclasses import replace

import pytest

from quantbt.diagnostics import AccessPolicy, bind_regime_evidence_source
from quantbt.diagnostics.apf import ExecutionStageReview, reconcile_execution
from quantbt.diagnostics.apf.bridge import validate_execution_bridge
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.apf.execution_stages import STAGES, STAGE_SCHEMA
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record
from tests.apf_q12114.test_bridge import bindings, evidence, event


def stage_fact(stage, clock, value, *, side, known=None, revision="v0", supersedes=None, missing=None):
    return dict(origin="origin-1", stage=stage, economic_ns=clock, known_ns=clock if known is None else known,
                context="frozen-decision-context", source=f"{side}-{stage}-{revision}",
                revision=f"{stage}-{revision}", supersedes=supersedes, value=value, unavailable=missing)


def stage_source(anchor, rows, **changes):
    match = dict(deployment="frozen-control-deployment", account="registered-account", sizing="two-lots",
                 cost="same-fee-schedule", cohort="exact-aperture", currency="USD")
    return dict(schema=STAGE_SCHEMA, anchor=anchor, bindings=match | changes, watermark_ns=35, facts=rows)


def review(directory, expected, observed, *, as_known=24, ready=35, end=35):
    sources = []
    for side, data in (("expected", expected), ("observed", observed)):
        record = Record.of(data)
        path = directory / (side + ".json")
        path.write_text(record.payload)
        witness = bind_regime_evidence_source(record.identity, role="development", start_ns=0, end_ns=end, ready_ns=ready)
        sources.append(Source(side, str(path), record.identity, path.stat().st_size, witness))
    access = AccessPolicy("sealed-stage", ("development",), tuple(s.witness.manifest_id for s in sources), ready, "diagnostic")
    catalog = EvidenceCatalog(sources, access)
    return ExecutionStageReview(catalog, catalog.ref("expected"), catalog.ref("observed"), access, as_known)


def synthetic(expected, observed, *, corrected=4, missing=None, **changes):
    left, right = ([stage_fact(stage, clock, 1, side=side) for clock, stage in enumerate(STAGES, 1)]
                   for side in ("expected", "observed"))
    if missing is not None:
        row = right[STAGES.index(missing)]
        row.update(value=None, unavailable="MARK_OR_STAGE_FACT_NOT_RETAINED")
    right.append(stage_fact("CARRY", 5, corrected, side="observed", known=31, revision="v1", supersedes="CARRY-v0"))
    return stage_source(expected.record.identity, left), stage_source(observed.record.identity, right, **changes)


def test_as_known_immutable_and_restated_source_bound(tmp_path):
    expected, observed = evidence(), evidence("observed_record")
    a, b = synthetic(expected, observed)
    bridge = reconcile_execution(expected, observed, mode="recorded_fill_accounting", asof_ns=35,
                                 stage_review=review(tmp_path, a, b))
    out = validate_execution_bridge(bridge)
    assert out["claims"]["financial_reconciliation"] is True
    stages = out["stage_comparison"]
    assert stages["as_known"]["verdict"] == "NO_VISIBLE_DIFFERENCE"
    final = stages["restated_diagnostic"]
    first = final["first_attributable"]
    assert final["verdict"] == "FIRST_VERIFIED_DIFFERENCE"
    assert first["stage"] == "CARRY"
    assert first["observed"]["known_ns"] == 31
    assert first["observed"]["supersedes"] == "CARRY-v0"
    assert first["expected"]["value"] == 1 and first["observed"]["value"] == 4
    c, d = synthetic(expected, observed, corrected=21)
    alternate = reconcile_execution(expected, observed, mode="recorded_fill_accounting", asof_ns=35,
                                    stage_review=review(tmp_path, c, d)).data["stage_comparison"]
    assert alternate["as_known"] == stages["as_known"]
    assert alternate["restated_diagnostic"]["first_attributable"]["observed"]["value"] == 21


def test_missing_stage_retains_visible_difference_and_withholds_earliest_claim(tmp_path):
    expected = evidence()
    observed = evidence("observed_record", events=[event(nav=None)])
    a, b = synthetic(expected, observed, missing="ADMISSION")
    out = reconcile_execution(expected, observed, mode="recorded_fill_accounting", asof_ns=35,
                              stage_review=review(tmp_path, a, b)).data
    assert out["claims"]["financial_reconciliation"] is False
    stages = out["stage_comparison"]["restated_diagnostic"]
    assert stages["earlier_stage_gaps"] == ["ADMISSION"]
    assert stages["verdict"] == "EARLIER_STAGE_COVERAGE_INCOMPLETE"
    assert stages["first_observed_difference"]["stage"] == "CARRY"
    assert stages["first_attributable"] is None


@pytest.mark.parametrize(("predecessor", "clock"), [("FILL", 6), ("DECISION", 3)])
def test_matched_predecessors_must_be_in_economic_order(tmp_path, predecessor, clock):
    expected, observed = evidence(), evidence("observed_record")
    left, right = synthetic(expected, observed)
    for record in (left, right):
        row = next(row for row in record["facts"] if row["stage"] == predecessor)
        row.update(economic_ns=clock, known_ns=clock)
    result = reconcile_execution(expected, observed, mode="recorded_fill_accounting", asof_ns=35,
                                 stage_review=review(tmp_path, left, right)).data
    stages = result["stage_comparison"]["restated_diagnostic"]
    assert next(row["status"] for row in stages["stage_rows"] if row["stage"] == predecessor) == "MATCH"
    assert stages["first_observed_difference"]["stage"] == "CARRY"
    assert stages["earlier_stage_gaps"] == [predecessor]
    assert stages["first_attributable"] is None
    assert stages["verdict"] == "EARLIER_STAGE_COVERAGE_INCOMPLETE"


def test_equal_economic_clock_with_late_receipts_can_support_restated_attribution(tmp_path):
    expected, observed = evidence(), evidence("observed_record")
    left, right = synthetic(expected, observed)
    for record in (left, right):
        row = next(row for row in record["facts"] if row["stage"] == "FILL")
        row.update(economic_ns=5, known_ns=27)
    result = reconcile_execution(expected, observed, mode="recorded_fill_accounting", asof_ns=35,
                                 stage_review=review(tmp_path, left, right)).data["stage_comparison"]
    assert all(row["stage"] != "FILL" for row in result["as_known"]["stage_rows"])
    assert result["as_known"]["first_attributable"] is None
    assert result["restated_diagnostic"]["earlier_stage_gaps"] == []
    assert result["restated_diagnostic"]["first_attributable"]["stage"] == "CARRY"


def test_mismatch_blocks_paired_claim_and_policy_scope_stays_separate(tmp_path):
    expected = evidence("policy_replay")
    observed = evidence("observed_record", bindings=bindings(capital_policy_digest="f"*64))
    a, b = synthetic(expected, observed, sizing="different-size", cohort="nonmatching-cohort")
    out = reconcile_execution(expected, observed, mode="policy_replay", asof_ns=35,
                              stage_review=review(tmp_path, a, b)).data
    assert out["status"] == "BLOCKED"
    assert out["claims"]["policy_rerun_question"] and not out["claims"]["financial_reconciliation"]
    assert set(out["blockers"]) == {"EXECUTION_BINDING_MISMATCH:capital_policy_digest",
                                   "STAGE_TUPLE_MISMATCH:sizing", "STAGE_TUPLE_MISMATCH:cohort"}
    assert out["stage_comparison"]["restated_diagnostic"]["first_attributable"] is None


def test_rejects_invalid_anchor_forged_revision_and_revoked_grant(tmp_path):
    expected, observed = evidence(), evidence("observed_record")
    a, b = synthetic(expected, observed)
    with pytest.raises(EvidenceError, match="anchor"):
        rethink = review(tmp_path, a, dict(b, anchor="0"*64))
        reconcile_execution(expected, observed, mode="recorded_fill_accounting", asof_ns=35, stage_review=rethink)
    b["facts"][-1]["supersedes"] = None
    rethink = review(tmp_path, a, b)
    with pytest.raises(PermissionError, match="role/manifest"):
        reconcile_execution(expected, observed, mode="recorded_fill_accounting", asof_ns=35,
                            stage_review=replace(rethink, access=replace(rethink.access, manifests=("revoked",))))
    with pytest.raises(EvidenceError, match="supersession"):
        reconcile_execution(expected, observed, mode="recorded_fill_accounting", asof_ns=35, stage_review=rethink)
