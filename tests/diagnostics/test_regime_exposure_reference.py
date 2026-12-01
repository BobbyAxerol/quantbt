"""Independent observed interval, comparison and development-bin controls."""

from dataclasses import replace

import pytest

from quantbt.diagnostics import (
    AccessWitness, InMemoryEvidenceSource, QuantBTDiagnostics, QuickStateV1,
    RegimeExposureReferenceV1, RegimeFeatureBinsV1, RegimeScoreV1, bind_regime_evidence_source,
)
from quantbt.diagnostics.apf.regime_contracts import APFRegimeRunAccessV1
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record
from tests.apf_q12113.fixtures import bundle, manifest
from tests.diagnostics.test_quick_preflight import HOUR, inputs


def interval(identifier, left, right, qty, mark=None):
    return dict(id=identifier, start_ns=int(left*HOUR), end_ns=int(right*HOUR),
                available_ns=int(right*HOUR), quantity=qty, step_mark=mark)


def fixture(tmp_path, *, missing_reference=False, equal=False, unmarked=False, registered_bins=False):
    times = tuple(i*HOUR for i in range(6))
    values = (1000., 1010., 1030., 1020., 1040., 1050.)
    candidate = bundle(values, times=times, meta=manifest(run="candidate", end=5*HOUR, evidence_role="IS"))
    reference = bundle(values if equal else (1000., 1000., 1010., 1010., 1020., 1030.), times=times,
                       meta=manifest(run="reference", end=5*HOUR, evidence_role="IS"))
    role = "development"
    a = AccessWitness("before", role, -HOUR, 0, 0)
    b = AccessWitness("interior", role, 0, HOUR//2, HOUR//2)
    rows = (QuickStateV1(-HOUR, 0, 0, 0, 1, 5*HOUR, "before", "A", role, (a,)),
            QuickStateV1(0, HOUR//2, HOUR//2, HOUR//2, 1, 5*HOUR, "inside", "B", role, (b,)))
    args = inputs(candidate, rows)
    ref_args = inputs(reference, rows)
    ref = APFRegimeRunAccessV1(reference.manifest.key, ref_args["source_dependencies"])
    training = tuple(RegimeScoreV1("feature", end-1, end, end, end, 1, value,
                                  AccessWitness(f"fit-{end}", role, end-1, end, end))
                     for end, value in zip((-12,-10,-8,-6), (-2.,0.,2.,4.), strict=True))
    fit = RegimeFeatureBinsV1("feature", training, -3, 3*HOUR, 3) if registered_bins else None
    recipe = RegimeExposureReferenceV1("paired-risk", "original equal-capital incumbent",
                                      "Reject the cost contrast if booked cost has a nonzero residual.",
                                      reference=None if missing_reference else ref, feature_bins=fit)
    series = [dict(kind="POSITION", component="linear", unit="lot", opening_quantity=0., intervals=[
                  interval("zero-0", 0, .25, 0.), interval("inside-0", .25, .75, 2., None if unmarked else 100.),
                  interval("zero-1", .75, 1.5, 0.), interval("risk", 1.5, 5, 2., None if unmarked else 100.)]),
              dict(kind="DEBT", component="loan", unit="USD", opening_quantity=1., intervals=[interval("loan", 0, 5, 1.)]),
              dict(kind="CASH", component="cash", unit="USD", opening_quantity=20., intervals=[interval("cash", 0, 5, 20.)])]

    def arm(evidence, net, fee):
        return dict(bundle_id=evidence.identity, position_roster_complete=True, series=series,
                    economics=dict(gross_before_costs=net-fee, postings=[dict(id="booked", kind="FEE", amount=fee)], complete=True))

    features = [
        dict(id="low", basis_id="feature", effective_ns=-1, available_ns=-1, value=0.),
        dict(id="novel", basis_id="feature", effective_ns=HOUR//2, available_ns=HOUR//2, value=10.),
        dict(id="high", basis_id="feature", effective_ns=2*HOUR-1, available_ns=2*HOUR-1, value=2.),
        dict(id="missing", basis_id="feature", effective_ns=3*HOUR-1, available_ns=3*HOUR-1, value=None),
    ] if fit else None
    evidence = Record.of(dict(schema="quantbt.ri.exposure_reference_evidence.v1", plan_id=recipe.identity,
        axis_id=args["context"].axis_id, scope_id=args["context"].scope_id, currency="USD",
        cost_basis="AUTHORITATIVE_NET", candidate=arm(candidate, 50, -5),
        reference=None if missing_reference else arm(reference, 50 if equal else 30, -2), features=features))
    file = tmp_path/"evidence.json"
    file.write_text(evidence.payload)
    witness = bind_regime_evidence_source(evidence.identity, role=role, start_ns=0, end_ns=5*HOUR, ready_ns=5*HOUR)
    grants = (witness.manifest_id, *args["access"].manifests, *ref_args["access"].manifests,
              *(row.source.manifest_id for row in training))
    access = replace(args["access"], manifests=tuple(dict.fromkeys(grants)))
    catalog = EvidenceCatalog((Source("exposure", str(file), evidence.identity, file.stat().st_size, witness),), access)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((candidate, reference)))
    args.pop("outputs")
    return service, args | dict(access=access, catalog=catalog, evidence_ref=catalog.ref("exposure"),
                               exposure_plan=recipe)


def test_exposure_reference_keeps_duration_components_and_unallocated_money(tmp_path):
    service, request = fixture(tmp_path, registered_bins=True)
    report = service.analyze_regime_mechanism(**request).data
    assert report["status"] == "OBSERVED_COMPARISON" and report["interpretation"]["status"] == "ABSTAINED"
    data = report["candidate"]
    position, debt, cash = data["series"]
    assert [row["kind"] for row in (position, debt, cash)] == ["POSITION", "DEBT", "CASH"]
    opening = position["periods"][0]
    assert opening["activity_at_start"] is False
    assert opening["realized_active_ns"] == HOUR//2
    assert opening["absolute_quantity_ns"] == HOUR
    assert position["periods"][2]["activity_at_start"] is True
    assert position["by_elapsed_state"]["A"]["realized_active_ns"] == HOUR//4
    assert debt["periods"][0]["absolute_quantity_ns"] == HOUR
    assert cash["periods"][0]["absolute_quantity_ns"] == 20*HOUR
    assert data["economics"]["component_status"] == "RECONCILED"
    assert data["economics"]["unallocated_observed_pnl"] == 10
    assert data["efficiency"][0]["reason"] == "MIXED_OR_UNALLOCATED"
    assert data["efficiency"][1]["net_pnl_per_quote_hour"] == pytest.approx(.2)
    assert report["comparison"]["terminal_net_wealth_difference"] == 20
    assert report["comparison"]["booked_components"]["deltas"] == {"FEE": -3.}
    bins = report["feature_bins"]
    assert bins["boundaries"] == [-2.,1.,4.] and bins["fit_eligible"] == 4
    assert [period["bin"] for period in bins["periods"]] == ["LOW","OUT_OF_RANGE","HIGH","MISSING","MISSING"]
    assert bins["groups"]["LOW"]["status"] == bins["groups"]["HIGH"]["status"] == "INSUFFICIENT_PAIRED_SUPPORT"
    assert service.work["financial_replays"] == 0
    no_grant = replace(request["access"], manifests=tuple(
        m for m in request["access"].manifests if m != "fit--12"))
    with pytest.raises(PermissionError, match="role/manifest"):
        service.analyze_regime_mechanism(**(request | dict(access=no_grant)))


def test_equal_comparator_and_unavailable_reference_leave_raw_results(tmp_path):
    service, request = fixture(tmp_path, equal=True, unmarked=True)
    data = service.analyze_regime_mechanism(**request).data
    assert data["comparison"]["terminal_net_wealth_difference"] == 0
    assert data["comparison"]["mean_period_return_difference"] == 0
    assert data["candidate"]["series"][0]["periods"][1]["absolute_quantity_ns"] == HOUR
    assert data["candidate"]["efficiency"][1]["reason"] == "MARKED_POSITION_COVERAGE_REQUIRED"
    service, request = fixture(tmp_path, missing_reference=True)
    data = service.analyze_regime_mechanism(**request).data
    assert data["comparison"]["reason"] == "REFERENCE_UNAVAILABLE"
    assert data["candidate"]["economics"]["observed_net_pnl"] == 50
