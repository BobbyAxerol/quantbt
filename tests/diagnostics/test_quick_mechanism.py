"""RI-05 qualification controls over supplied completed evidence only."""

from dataclasses import replace

import pytest

from quantbt.diagnostics import DirectoryEvidenceSource, EvidenceBundle, InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.diagnostics.apf import export_evidence
from quantbt.diagnostics.apf.sources import _DirectoryEntry
from quantbt.mode5.dossier.records import Record, pointer
from tests.apf_q12113.fixtures import mark
from tests.diagnostics.test_quick_preflight import HOUR, account, inputs, state


OUTPUTS = ("PARTICIPATION", "REALIZED_EXPOSURE_TIME", "COST_ATTRIBUTION")
BLOCKERS = {
    "PARTICIPATION": "PARTICIPATION_EVENT_ROSTER_REQUIRED",
    "REALIZED_EXPOSURE_TIME": "REALIZED_EXPOSURE_INTERVALS_REQUIRED",
    "COST_ATTRIBUTION": "RECONCILED_COST_POSTINGS_REQUIRED",
}


def inventory_fixture(*, exposure=None):
    points = [
        dict(mark(0, 100.), active_exposure=0., event_refs=["fill-at-open"]),
        dict(mark(HOUR, 110.), active_exposure=-2., available_at_ns=2 * HOUR),
        mark(2 * HOUR, 88.),
        dict(mark(3 * HOUR, 96.8), active_exposure=7., event_refs=["close"]),
    ]
    bundle = account(points=points, end=3)
    meta = bundle.manifest.record.data
    meta.pop("table_digest")
    for name in ("fill", "fee", "carry", "settlement", "capital"):
        dependencies = [dict(source_id="fill", revision="1")] if name == "fee" else []
        meta["source_revisions"].append(dict(source_id=name, revision="1", kind=name,
                                             depends_on=dependencies, independent=not dependencies))
    tables = {"economic_path": points}
    if exposure is not None:
        tables["exposure"] = exposure
    return EvidenceBundle.from_frames(meta, **tables)


def test_inventory_preserves_zero_missing_late_and_closing_mark_population(tmp_path):
    # The APF gross-exposure row is a snapshot independently of its amount.
    snapshot = dict(schema="quantbt.apf.gross_exposure_observation.v1",
                    time_ns=HOUR, available_at_ns=HOUR, scope_id="account", currency="USD",
                    source_id="capital", revision="1", gross_notional=99.,
                    measure_id="gross", sizing_policy_digest="b" * 64)
    evidence = inventory_fixture(exposure=[snapshot])
    request = inputs(evidence, outputs=OUTPUTS)
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    export_evidence(evidence, tmp_path / "archive")
    folder = QuantBTDiagnostics(DirectoryEvidenceSource(tmp_path / "archive"))
    record = memory.preflight_quick(**request)
    assert folder.preflight_quick(**request) == record
    data = record.data
    assert data["binding"]["evidence_id"] == evidence.identity
    assert data["binding"]["periods"] == []
    mechanism = data["mechanism"]
    assert mechanism["status"] == "ABSTAINED" and mechanism["hypotheses"] == []
    views = mechanism["inventory"]
    exposure = views["REALIZED_EXPOSURE_TIME"]
    assert exposure["opening_samples"] == dict(
        basis="RETAINED_OPENING_MARK_SAMPLES", openings=3, missing=1,
        reported_zero=1, reported_nonzero=1, late_reported=1, source_ref="/tables/economic_path",
    )
    assert exposure["detached_table"] == dict(status="ROWS_RETAINED_UNQUALIFIED_FOR_INTERVALS",
                                              rows=1, source_ref="/tables/exposure")
    assert views["PARTICIPATION"]["marks_with_event_refs"] == 2
    assert views["PARTICIPATION"]["observed_marks"] == 4
    assert views["COST_ATTRIBUTION"] == dict(basis="DECLARED_SOURCE_REVISIONS", fee_revisions=1,
                                             carry_revisions=1, settlement_revisions=1,
                                             source_ref="/manifest/source_revisions")
    assert {row["output"]: row["reason"] for row in data["outputs"]} == BLOCKERS
    assert all(row["status"] == "missing_evidence" for row in data["outputs"])
    assert memory.work["normalizations"] == memory.work["financial_replays"] == 0


@pytest.mark.parametrize("table,retained,rows", [(None, "TABLE_NOT_RETAINED", None), ([], "EMPTY_TABLE", 0)])
def test_detached_exposure_absent_and_explicitly_empty_stay_distinct(table, retained, rows):
    evidence = inventory_fixture(exposure=table)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    result = service.preflight_quick(**inputs(evidence, outputs=("REALIZED_EXPOSURE_TIME",))).data
    inventory = result["mechanism"]["inventory"]
    assert list(inventory) == ["REALIZED_EXPOSURE_TIME"]
    exposure = inventory["REALIZED_EXPOSURE_TIME"]["detached_table"]
    assert (exposure["status"], exposure["rows"]) == (retained, rows)
    assert exposure["source_ref"] == (None if table is None else "/tables/exposure")


def test_cost_grant_is_verified_before_reading_tables(tmp_path, monkeypatch):
    evidence = inventory_fixture()
    archive = export_evidence(evidence, tmp_path / "archive")
    service = QuantBTDiagnostics(DirectoryEvidenceSource(archive))
    request = inputs(evidence, outputs=("COST_ATTRIBUTION",))
    witness = next(dep.witness for dep in request["source_dependencies"] if dep.source_id == "fill")
    allowed = tuple(ref for ref in request["access"].manifests if ref != witness.manifest_id)
    access = replace(request["access"], manifests=allowed)

    def fail_load(*unused):
        pytest.fail("transitive account rights must precede table reads")

    monkeypatch.setattr(_DirectoryEntry, "load", fail_load)
    with pytest.raises(PermissionError, match="authorized"):
        service.preflight_quick(**(request | {"access": access}))


def test_out_of_scope_account_keeps_account_blocker_and_no_mechanism_inventory():
    evidence = inventory_fixture()
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    result = service.preflight_quick(**(inputs(evidence, outputs=OUTPUTS) | {
        "path_kind": "INDEPENDENT_RESET_ENVIRONMENTS",
    })).data
    reason = "CONTINUOUS_PHYSICAL_ACCOUNT_REQUIRED"
    assert result["mechanism"]["reason"] == result["account_reason"] == reason
    assert result["mechanism"]["inventory"] == {}
    assert {(row["status"], row["reason"]) for row in result["outputs"]} == {("unsupported_tuple", reason)}


def test_mechanism_does_not_change_pnl_or_qualify_uninstrumented_costs():
    evidence = inventory_fixture()
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    request = inputs(evidence, (state(-1, 0, expires=3),), outputs=("STATE_NET_PNL",))
    baseline = service.quick_dossier(**request).data
    assert "mechanism" not in baseline["analysis"]["qualification"]
    result = service.quick_dossier(**(request | {"outputs": ("STATE_NET_PNL", *OUTPUTS)}))
    data = result.data
    assert data["analysis"]["state_net_pnl"] == baseline["analysis"]["state_net_pnl"]
    assert data["analysis"]["state_net_pnl"]["account"]["net_pnl"] == pytest.approx(-3.2)
    assert data["coverage"]["status"] == "PARTIAL"
    assert data["coverage"]["fulfilled"] == ["STATE_NET_PNL"]
    assert data["coverage"]["blocked"] == list(OUTPUTS)
    for row in data["coverage"]["views"][1:]:
        assert row["reasons"] == [BLOCKERS[row["output"]]]
        assert Record.of(pointer(data, row["data_ref"])).identity == row["data_id"]
        assert row["data_ref"] in result.markdown()
    assert service.work["normalizations"] == service.work["cache_hits"] == 1
    assert service.work["financial_replays"] == 0


def test_mechanism_only_establishes_no_activity_or_cost_from_equal_or_changed_nav():
    for values in ((100., 100.), (100., 110.)):
        evidence = account(values=values, end=1)
        service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
        result = service.quick_dossier(**inputs(evidence, outputs=OUTPUTS)).data
        views = result["analysis"]["qualification"]["mechanism"]["inventory"]
        openings = views["REALIZED_EXPOSURE_TIME"]["opening_samples"]
        assert openings["missing"] == 1 and openings["reported_zero"] == openings["reported_nonzero"] == 0
        assert views["COST_ATTRIBUTION"]["fee_revisions"] == 0
        assert result["coverage"]["status"] == "BLOCKED"
        assert result["analysis"]["canonical"] is None
        assert service.work["normalizations"] == 0
