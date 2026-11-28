"""Independent synthetic oracles for the bounded RI Research mechanism view."""

from dataclasses import replace

import pytest

from examples.ri_research_mechanism import HOUR, mechanism_example, mechanism_inputs, seal_mechanism
from quantbt.diagnostics import InMemoryEvidenceSource, QuantBTDiagnostics


def read_case(tmp_path, change=None):
    account, request, source = mechanism_inputs()
    if change:
        change(source)
    options = seal_mechanism(tmp_path / "mechanisms.json", request, source)
    owner = QuantBTDiagnostics(InMemoryEvidenceSource((account,)))
    return owner.analyze_regime_mechanism(**options).data


def test_literal_funnel_duration_recognition_loss_and_archive_parity(tmp_path):
    result = mechanism_example(tmp_path / "paired").data
    assert result["status"] == "COMPLETE"
    flow, time, money = (result["components"][key] for key in
                         ("PARTICIPATION", "REALIZED_EXPOSURE_TIME", "COST_ATTRIBUTION"))
    assert flow["registered_roots"] == 5
    assert flow["outside_known_window_roots"] == 1
    assert flow["account"] == dict(
        roots=4, mature_roots=3, pending_roots=1, attempted_mature_roots=2,
        admitted_mature_roots=1, any_fill_mature_roots=1, late_opportunity_reports=1,
        observed_fills=2, rejected_attempts=1, excluded_attempts=1, attempt_rate=2 / 3,
        admission_rate_given_attempt=.5, observed_any_fill_given_admission=1.,
    )
    assert flow["attempts"][1]["exclusion"] == "OPPORTUNITY_EXPIRED"
    assert flow["roots"][1]["cohort_label"] == "CHOP_LIKE"
    assert flow["roots"][3]["maturity"] == "PENDING_HORIZON"
    assert flow["roots"][4]["cohort_label"] is None
    half = HOUR // 2
    assert time["account"] == dict(label=None, calendar_ns=3 * HOUR, covered_ns=3 * HOUR,
                                   active_ns=HOUR, inactive_ns=2 * HOUR, uncovered_ns=0)
    assert [row["active_ns"] for row in time["states"]] == [half, half]
    assert money["account"]["observed_components"] == pytest.approx(
        dict(gross_before_fee_carry=22.8, fee=-25., carry=-1., net_pnl=-3.2))
    assert money["periods"][1]["net_pnl"] == -22.
    assert money["periods"][1]["fee_ids"] == ["fee-2"]
    assert money["periods"][2]["carry_ids"] == ["carry-1"]
    assert result["interpretation"]["hypotheses"][0]["label"] == "CHOP_LIKE"


def test_sparse_account_keeps_blockers_and_does_no_financial_work():
    account, request, _ = mechanism_inputs()
    service = QuantBTDiagnostics(InMemoryEvidenceSource((account,)))
    data = service.analyze_regime_mechanism(**request).data
    assert data["status"] == "UNAVAILABLE"
    assert {row["reason"] for row in data["components"].values()} == {
        "PARTICIPATION_EVENT_ROSTER_REQUIRED", "REALIZED_EXPOSURE_INTERVALS_REQUIRED",
        "RECONCILED_COST_POSTINGS_REQUIRED",
    }
    assert data["inventory"]["REALIZED_EXPOSURE_TIME"]["opening_samples"]["missing"] == 3
    assert data["interpretation"]["status"] == "ABSTAINED"
    assert service.work["normalizations"] == service.work["financial_replays"] == 0


def test_registered_zero_and_uncovered_duration_are_distinct(tmp_path):
    def change(source):
        for name in ("opportunities", "attempts", "fills"):
            source["tables"][name] = source["roster"][name] = []
        source["roster"]["exposure"] = ["exposure-1"]
        source["tables"]["exposure"] = source["tables"]["exposure"][:1]

    result = read_case(tmp_path, change)
    components = result["components"]
    assert components["PARTICIPATION"]["account"]["roots"] == 0
    assert components["PARTICIPATION"]["account"]["attempt_rate"] is None
    time = components["REALIZED_EXPOSURE_TIME"]
    assert time["status"] == "PARTIAL"
    assert time["account"]["active_ns"] == 0
    assert time["states"][0]["active_ns"] is None
    assert result["interpretation"]["status"] == "ABSTAINED"


def test_unreconciled_posting_preserves_observed_loss_and_refuses_attribution(tmp_path):
    def change(source):
        source["tables"]["costs"][1]["amount"] = -20.

    result = read_case(tmp_path, change)
    costs = result["components"]["COST_ATTRIBUTION"]
    assert costs["status"] == "PARTIAL"
    assert costs["periods"][1]["net_pnl"] == -22.
    assert costs["periods"][1]["reason"] == "COMPONENTS_DO_NOT_RECONCILE"
    assert costs["states"][0]["observed_components"] is None
    assert result["interpretation"]["status"] == "ABSTAINED"


def test_unknown_state_keeps_money_and_coverage_and_abstains(tmp_path):
    account, request, source = mechanism_inputs()
    request["context"] = replace(request["context"], observations=())
    owner = QuantBTDiagnostics(InMemoryEvidenceSource((account,)))
    options = seal_mechanism(tmp_path / "unknown.json", request, source)
    result = owner.analyze_regime_mechanism(**options).data
    states = result["components"]["COST_ATTRIBUTION"]["states"]
    assert [row["label"] for row in states] == ["UNKNOWN"]
    assert states[0]["observed_components"]["net_pnl"] == pytest.approx(-3.2)
    assert result["interpretation"]["status"] == "ABSTAINED"


@pytest.mark.parametrize("fault, expected", [
    ("drop_fill", "exact producer roster"), ("late_fact", "publication clock"),
    ("expired_admission", "outside the opportunity eligibility window"),
    ("rejected_fill", "prior admitted attempt"), ("wrong_axis", "exact account and regime axis"),
    ("overlap", "overlapping realized exposure intervals"),
])
def test_unqualified_evidence_fails_closed(tmp_path, fault, expected):
    def change(source):
        tables = source["tables"]
        if fault == "drop_fill":
            tables["fills"].pop()
        elif fault == "late_fact":
            tables["costs"][1]["available_ns"] = 4 * HOUR
        elif fault == "expired_admission":
            tables["attempts"][1]["disposition"] = "ADMITTED"
        elif fault == "rejected_fill":
            tables["fills"][0]["attempt_id"] = "attempt-2"
        elif fault == "wrong_axis":
            source["binding"]["axis_id"] = "wrong"
        elif fault == "overlap":
            tables["exposure"][1]["start_ns"] = 0

    with pytest.raises(ValueError, match=expected):
        read_case(tmp_path, change)


def test_archive_permissions_cutoff_and_tamper_rechecked_on_warm_read(tmp_path):
    account, request, source = mechanism_inputs()
    owner = QuantBTDiagnostics(InMemoryEvidenceSource((account,)))
    location = tmp_path / "reviewed.json"
    options = seal_mechanism(location, request, source)
    assert owner.analyze_regime_mechanism(**options).data["status"] == "COMPLETE"
    with pytest.raises(PermissionError, match="authorized"):
        owner.analyze_regime_mechanism(**dict(options, access=request["access"]))
    location.write_text("{}")
    with pytest.raises(ValueError, match="source changed"):
        owner.analyze_regime_mechanism(**options)
    future = seal_mechanism(tmp_path / "future.json", request, source, ready_ns=4 * HOUR)
    with pytest.raises(PermissionError, match="snapshot cutoff"):
        owner.analyze_regime_mechanism(**future)
