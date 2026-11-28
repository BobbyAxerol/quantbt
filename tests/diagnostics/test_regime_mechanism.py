"""Independent synthetic oracles for the bounded RI Research mechanism view."""

from dataclasses import replace

import pytest

from examples.ri_research_mechanism import HOUR, mechanism_example, mechanism_inputs, seal_mechanism
from quantbt.diagnostics import (
    AccessPolicy, AccessWitness, InMemoryEvidenceSource, QuantBTDiagnostics, QuickContextV1,
    QuickStateV1, bind_regime_evidence_source,
)
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record


def read_case(tmp_path, change=None):
    account, request, source = mechanism_inputs()
    if change:
        change(source)
    options = seal_mechanism(tmp_path / "mechanisms.json", request, source)
    owner = QuantBTDiagnostics(InMemoryEvidenceSource((account,)))
    return owner.analyze_regime_mechanism(**options).data


def test_sealed_native_funding_uses_distinct_clocks_and_current_grants(tmp_path):
    source = Record.of(dict(schema="quantbt.ri.native_mechanism_lifecycle.v1", scope_id="registered",
        start_ns=0, end_ns=100, ready_ns=110, owner_id="native-capture", currency="unit",
        profile="NATIVE_LINEAR_PAID_FUNDING", facts=dict(payments=[dict(
            entitlement_ns=15, entitlement_available_ns=30, booking_ns=31, payment_ns=31,
            payment_available_ns=31, amount_count=-20, payment_id="2001", entitlement_id="2000")])))
    path = tmp_path / "lifecycle.json"
    path.write_text(source.payload)
    bound = bind_regime_evidence_source(source.identity, role="development", start_ns=0, end_ns=100, ready_ns=110)
    earlier = AccessWitness("registered-market-source", "development", 0, 5, 5)
    context = QuickContextV1("state", "registered", (
        QuickStateV1(0, 5, 5, 5, 0, 120, "r1", "A", "development", (earlier,)),
        QuickStateV1(5, 25, 25, 25, 0, 120, "r2", "B", "development", (earlier,)),
        QuickStateV1(25, 31, 31, 31, 0, 120, "r3", "C", "development", (earlier,)),
    ))
    a, b, _ = (context.witness(row).manifest_id for row in context.observations)
    grants = (bound.manifest_id, earlier.manifest_id, a, b)
    rights = AccessPolicy("ri-lifecycle", ("development",), grants, 110, "diagnostic")
    catalog = EvidenceCatalog((Source("native", str(path), source.identity, path.stat().st_size, bound),), rights)
    owner = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    request = dict(context=context, catalog=catalog, native_lifecycle_ref=catalog.ref("native"), access=rights)
    result = owner.analyze_regime_mechanism(**request).data
    assert result["native_lifecycle"]["states"] == [
        dict(label="A", entitled_count=-20, recognized_count=0, settled_count=0),
        dict(label="B", entitled_count=0, recognized_count=-20, settled_count=-20),
    ]
    assert result["native_lifecycle"]["payments"][0]["entitlement_available_ns"] == 30
    assert result["interpretation"]["hypotheses"][0]["id"] == "FUNDING_STATE_CLOCK_SENSITIVITY"
    assert owner.work["normalizations"] == owner.work["financial_replays"] == 0
    with pytest.raises(PermissionError, match="role/manifest"):
        owner.analyze_regime_mechanism(**(request | dict(access=replace(rights, manifests=grants[:-1]))))
    with pytest.raises(PermissionError, match="future or immature"):
        owner.analyze_regime_mechanism(**(request | dict(access=replace(rights, cutoff_ns=109))))
    with pytest.raises(TypeError, match="owns its source horizon"):
        owner.analyze_regime_mechanism(**(request | dict(path_kind="CONTINUOUS_ACCOUNT_ATTRIBUTION")))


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
