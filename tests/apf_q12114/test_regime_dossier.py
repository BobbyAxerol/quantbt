from hashlib import sha256
import json
import subprocess
import sys

import pytest

from examples.regime_intelligence_apf import example_inputs, run_example
from quantbt.diagnostics.apf import EvidenceError, InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.diagnostics.apf.regime_cli import dossier_from_config
from quantbt.diagnostics.apf.regime_dossier import APFRegimeDossier
from quantbt.mode5.dossier.records import Record


def test_example_memory_directory_and_actual_cli(tmp_path):
    root = tmp_path/"example"
    dossier = run_example(root)
    args = ["--root",str(root/"archive"),"--plan",str(root/"plan.json"),"--regime-request",str(root/"request.json"),
            "--output",str(root/"cli")]
    for row in json.loads((root/"runs.json").read_bytes()):
        args.extend(("--run",json.dumps(row)))
    out = subprocess.check_output([sys.executable,"-B","-m","quantbt.diagnostics.apf",*args], text=True)
    assert out.strip() == dossier.to_json()
    for name in ("dossier.json","report.md","ri_manifest.json","COMMITTED"):
        assert (root/"cli"/name).read_bytes() == (root/"dossier"/name).read_bytes()
    expected = (root/"cli/COMMITTED").read_text()
    manifest = (root/"cli/ri_manifest.json").read_bytes()
    assert sha256(manifest).hexdigest() == expected
    assert all(sha256((root/"cli"/name).read_bytes()).hexdigest()==meta["sha256"]
               for name,meta in json.loads(manifest)["members"].items())
    assert "MATCHED_NATIVE_RI_SLOT_WITNESSES_REQUIRED" in dossier.markdown()
    assert "NO_EXACT_NATIVE_TELEMETRY_FOR_COMPARISON_SCOPE" in dossier.markdown()
    assert dossier.data["comparison"]["cohort"]["unknown"] == 1
    for label, state in dossier.data["comparison"]["screen"]["surface"][1]["state_contribution"].items():
        assert label in dossier.markdown() and str(state["new_minus_cash_pnl"]) in dossier.markdown()
    assert APFRegimeDossier.read_export(root/"cli", expected_id=dossier.identity) == dossier


def test_headless_dependence_uses_exact_cells_support_and_bounds(tmp_path, monkeypatch):
    import matplotlib
    import matplotlib.pyplot as plt
    import numpy as np
    from quantbt.diagnostics.apf.errors import ArchiveSecurityError

    root = tmp_path / "example"
    dossier = run_example(root)
    original = APFRegimeDossier.read_export(root / "dossier", expected_id=dossier.identity)
    with pytest.raises(EvidenceError, match="expected identity"):
        APFRegimeDossier.read_export(root / "dossier", expected_id="0" * 64)
    with pytest.raises(ArchiveSecurityError, match="outside protected"):
        original.plot_dependence(state="B", export=root / "dossier" / "inside.png")

    def forbidden(*args, **kwargs):
        pytest.fail("a cold figure performed interactive or financial work")

    monkeypatch.setattr(plt, "show", forbidden)
    monkeypatch.setattr(QuantBTDiagnostics, "compare_regimes", forbidden)
    monkeypatch.setattr(QuantBTDiagnostics, "prepare_returns", forbidden)
    figure_numbers, backend = plt.get_fignums(), matplotlib.get_backend()
    axis_theme = matplotlib.rcParams["axes.facecolor"]
    png = tmp_path / "correlation.png"
    figure = original.plot_dependence(state="B", export=png)
    image, = figure.axes[0].images
    assert image.get_clim() == (-1., 1.) and image.norm(0.) == .5
    pairs = dossier.data["comparison"]["log_dependence"]["B"]["pairs"]
    for pair in pairs:
        left, right = pair["left"], pair["right"]
        assert image.get_array()[left, right] == image.get_array()[right, left] == pair["pearson"]["value"]
        assert figure.quantbt_dependence.data["cells"][left][right] == pair["pearson"]
    np.testing.assert_array_equal(np.ma.getmaskarray(image.get_array()), np.eye(3, dtype=bool))
    assert png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert figure.quantbt_dependence == dossier.plot_dependence(state="B").quantbt_dependence
    with pytest.raises(FileExistsError):
        original.plot_dependence(state="B", export=png)
    with pytest.raises(EvidenceError, match="no retained dependence"):
        original.plot_dependence(state="UNREGISTERED")
    low_support = original.plot_dependence(state="UNKNOWN")
    assert np.ma.getmaskarray(low_support.axes[0].images[0].get_array()).all()
    assert len(low_support.axes[0].patches) == 9
    assert any(text.get_text() == "INSUFFICIENT\nN=1" for text in low_support.axes[0].texts)
    assert plt.get_fignums() == figure_numbers and matplotlib.get_backend() == backend
    assert matplotlib.rcParams["axes.facecolor"] == axis_theme


def test_renderer_reads_original_values_without_execution(monkeypatch, tmp_path):
    report = run_example(tmp_path/"original")
    expected = report.markdown()

    def forbidden(*args,**kwargs):
        pytest.fail("projection attempted recalculation")

    for name in ("compare_regimes","plan_regime_allocation","prepare_returns","compare_joint_replays"):
        monkeypatch.setattr(QuantBTDiagnostics,name,forbidden)
    restored = APFRegimeDossier(Record(report.to_json()))
    assert restored.markdown() == expected
    assert restored.identity == report.identity
    payload = restored.data
    payload["allocation"]["plan"]["cash_weight"] = .99
    with pytest.raises(EvidenceError,match="bindings must match"):
        APFRegimeDossier(Record.of(payload))


def test_failed_export_has_no_commit_marker_and_source_is_protected(tmp_path, monkeypatch):
    from quantbt.diagnostics.apf import exports
    from quantbt.diagnostics.apf.errors import ArchiveSecurityError, ResourceLimit

    root = tmp_path/"original"
    report = run_example(root)
    with pytest.raises(ArchiveSecurityError):
        report.export(root/"archive"/"refused")
    with pytest.raises(ResourceLimit):
        report.export(tmp_path/"too-small",max_bytes=1)
    assert not (tmp_path/"too-small").exists()
    original = exports.os.fsync
    calls = []

    def interrupted(fd):
        calls.append(fd)
        if len(calls) == 5:
            raise OSError("synthetic interrupted directory sync")
        original(fd)

    with monkeypatch.context() as scoped:
        scoped.setattr(exports.os,"fsync",interrupted)
        with pytest.raises(OSError,match="interrupted"):
            report.export(tmp_path/"interrupted")
    assert not (tmp_path/"interrupted"/"COMMITTED").exists()
    assert (root/"dossier"/"COMMITTED").is_file()


def test_cli_refuses_changed_runs_and_source_bound_allocation_id():
    bundles, runs, plan, config = example_inputs()
    service = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    with pytest.raises(EvidenceError,match="run order"):
        dossier_from_config(service,config=config,plan=plan,runs=runs[::-1])
    config["allocation"]["comparison_id"] = "a"*64
    with pytest.raises(EvidenceError,match="identity differs"):
        dossier_from_config(service,config=config,plan=plan,runs=runs)
