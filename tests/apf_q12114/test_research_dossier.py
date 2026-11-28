"""Public Python and CLI archive trust, rendering and atomicity checks."""

from hashlib import sha256
import json
import os
import subprocess
import sys

import pytest

from examples.regime_intelligence_research import run_example
from examples.ri_research_mechanism import mechanism_inputs
from quantbt.diagnostics import DirectoryEvidenceSource, EvidenceBudget, InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.apf.research_dossier import ResearchDossier, read_research_request
from quantbt.mode5.dossier.records import Record


def _member_hash(root, name):
    return sha256((root / name).read_bytes()).hexdigest()


def _verify_export(folder, record):
    assert (folder / "COMMITTED").read_text() == _member_hash(folder, "ri_manifest.json")
    metadata = json.loads((folder / "ri_manifest.json").read_bytes())
    assert metadata["dossier_id"] == record.identity
    assert metadata["section_ids"] == record.data["section_ids"]
    for name, member in metadata["members"].items():
        assert _member_hash(folder, name) == member["sha256"]
        assert (folder / name).stat().st_size == member["bytes"]


@pytest.fixture
def dossier(tmp_path):
    root = tmp_path / "research"
    report, request_id = run_example(root)
    return root, report, request_id


def test_public_example_and_cli_export_are_byte_identical(tmp_path, dossier):
    root, report, request_id = dossier
    output = tmp_path / "cli"
    argv = [sys.executable, "-B", "-m", "quantbt.diagnostics.apf",
            "--research-dossier-request", str(root / "request"),
            "--research-dossier-request-id", request_id, "--output", str(output)]
    run = subprocess.run(argv, check=True, capture_output=True)
    assert run.stdout.decode().rstrip("\n") == report.to_json()
    assert run.stderr == b""
    _verify_export(root / "dossier", report)
    for name in ("dossier.json", "report.md", "ri_manifest.json", "COMMITTED"):
        assert (output / name).read_bytes() == (root / "dossier" / name).read_bytes()
    data = report.data
    assert data["sections"]["forward"]["summary"]["mean_difference"] == pytest.approx(.18125)
    assert data["sections"]["mechanism"]["components"]["COST_ATTRIBUTION"]["periods"][1]["net_pnl"] == -22.
    assert data["sections"]["parameter_panel"]["panel"]["states"][0]["cells"][0]["rank"] == 1
    assert data["provenance"]["mechanism"]["refs"]["source"]["source"] == "mechanisms"
    assert data["provenance"]["forward"]["cutoff_ns"] != data["provenance"]["parameter_panel"]["cutoff_ns"]
    assert "INDEPENDENT_CONFIRMATION_REQUIRED" in report.markdown()
    assert ResearchDossier.read_export(output, expected_id=report.identity) == report


def test_headless_exposure_preserves_observed_extrema_and_coverage(dossier, tmp_path, monkeypatch):
    import matplotlib.pyplot as plt

    root, report, _ = dossier
    prior_count = plt.get_fignums()
    reopened = ResearchDossier.read_export(root / "dossier")

    def forbidden(*args, **kwargs):
        pytest.fail("a cold exposure figure requested source work or display")

    monkeypatch.setattr(plt, "show", forbidden)
    monkeypatch.setattr(QuantBTDiagnostics, "analyze_regime_mechanism", forbidden)
    figure = reopened.plot_exposure(export=tmp_path / "exposure.png")
    panel, = figure.quantbt_view.panels
    assert panel.series[0].labels == ("CHOP_LIKE", "EFFICIENT")
    assert panel.series[0].y.tolist() == [1_800_000_000_000, 1_800_000_000_000]
    assert [artist.get_height() for artist in figure.axes[0].patches] == panel.series[0].y.tolist()
    metadata = dict(figure.quantbt_view.metadata)
    assert metadata["dossier_id"] == report.identity and metadata["mechanism_id"] == report.data["section_ids"]["mechanism"]
    assert metadata["table_ref"].endswith("/REALIZED_EXPOSURE_TIME")
    assert len(figure.quantbt_export_paths) == len(figure.quantbt_pages)
    assert all(path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n") for path in figure.quantbt_export_paths)

    data = report.data
    sections = data["sections"]
    exposure = sections["mechanism"]["components"]["REALIZED_EXPOSURE_TIME"]
    exposure.update(status="PARTIAL", reason="REALIZED_EXPOSURE_COVERAGE_GAP")
    last = exposure["states"][-1]
    last.update(covered_ns=0, uncovered_ns=last["calendar_ns"], active_ns=None, inactive_ns=None)
    partial = ResearchDossier.assemble(**{name: Record.of(value) for name, value in sections.items()})
    partial_panel, = partial.plot_exposure().quantbt_view.panels
    assert partial_panel.status == "PARTIAL"
    assert partial_panel.series[0].valid.tolist() == [True, False]
    assert partial_panel.facts[-1] == ("EFFICIENT", "0/7200000000000 ns observed; 7200000000000 ns unobserved")
    assert plt.get_fignums() == prior_count


def test_tamper_and_unknown_request_fields_fail_before_render(dossier):
    root, _, request_id = dossier
    path = root / "request"
    with pytest.raises(EvidenceError, match="reviewed identity"):
        read_research_request(path, "0" * 64, EvidenceBudget())
    target = path / "mechanism.json"
    original = target.read_bytes()
    target.write_bytes(original.replace(b"SYNTHETIC_COMPLETED_ACCOUNT_V1", b"SYNTHETIC_COMPLETED_ACCOUNT_V2"))
    with pytest.raises(EvidenceError, match="SHA256"):
        read_research_request(path, request_id, EvidenceBudget())
    target.write_bytes(original)
    manifest_file = path / "request.json"
    manifest = json.loads(manifest_file.read_bytes())
    manifest["unrecognized_option"] = True
    sealed = Record.of(manifest)
    manifest_file.write_text(sealed.payload)
    (path / "COMMITTED").write_text(sealed.identity)
    with pytest.raises(EvidenceError, match="unsupported Research request"):
        read_research_request(path, sealed.identity, EvidenceBudget())


def test_missing_blocker_display_and_sparse_panel_default_refusal(dossier):
    root, _, request_id = dossier
    records = read_research_request(root / "request", request_id, EvidenceBudget())
    account, request, _ = mechanism_inputs()
    owner = QuantBTDiagnostics(InMemoryEvidenceSource((account,)))
    records["mechanism"] = owner.analyze_regime_mechanism(**request)
    sparse = owner.research_dossier(**records)
    assert "REALIZED_EXPOSURE_INTERVALS_REQUIRED" in sparse.markdown()
    assert sparse.data["provenance"]["mechanism"]["refs"]["source"] is None
    panel = records["parameter_panel"].data
    panel["panel"] = dict(status="MISSING_PREREQUISITES")
    with pytest.raises(EvidenceError, match="qualified bounded Research panel"):
        owner.research_dossier(**dict(records, parameter_panel=Record.of(panel)))


def test_failed_export_and_existing_archive_refuse_without_commit(dossier, tmp_path, monkeypatch):
    root, _, request_id = dossier
    path = root / "request"
    owner = QuantBTDiagnostics(DirectoryEvidenceSource(path))
    report = owner.research_dossier(**read_research_request(path, request_id, owner.budget))
    with pytest.raises(EvidenceError, match="outside source"):
        report.export(path / "within")
    assert not (path / "within").exists()
    normal_open = os.open

    def fail(name, flags, *args, **kwargs):
        if name == "report.md" and flags & os.O_CREAT:
            raise OSError("synthetic report write failure")
        return normal_open(name, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", fail)
    target = tmp_path / "failed-export"
    with pytest.raises(OSError, match="synthetic report write failure"):
        report.export(target)
    assert not (target / "COMMITTED").exists()
    assert (target / "dossier.json").is_file()


def test_dossier_record_rejects_section_substitution(dossier):
    _, report, _ = dossier
    mutable = report.data
    mutable["sections"]["forward"]["summary"]["matched_origins"] += 1
    with pytest.raises(EvidenceError, match="evidence bindings"):
        ResearchDossier(Record.of(mutable))


def test_unsupported_mechanism_component_is_refused(dossier):
    root, _, request_id = dossier
    path = root / "request"
    owner = QuantBTDiagnostics(DirectoryEvidenceSource(path))
    records = read_research_request(path, request_id, owner.budget)
    mechanism = records["mechanism"].data
    mechanism["components"]["UNREGISTERED_FIELD"] = dict(status="COMPLETE")
    with pytest.raises(EvidenceError, match="unsupported mechanism component"):
        owner.research_dossier(**dict(records, mechanism=Record.of(mechanism)))
