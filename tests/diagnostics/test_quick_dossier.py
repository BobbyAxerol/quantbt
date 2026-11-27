"""Public Quick presentation, scoped coverage, and export boundary controls."""

from dataclasses import replace
from hashlib import sha256
import json
import os

import pytest

from quantbt.diagnostics import DirectoryEvidenceSource, InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.diagnostics.apf import ArchiveSecurityError, ResourceLimit, export_evidence
from quantbt.diagnostics.apf.__main__ import main
from quantbt.mode5.dossier.records import Record, pointer
from tests.diagnostics.test_quick_preflight import account, inputs, state


def dossier_request(*outputs, labels=("A", None, "A"), values=(100., 110., 88., 96.8)):
    evidence = account(values=values, end=len(values) - 1)
    observations = tuple(state(i - 1, i, label=label, revision=f"v{i}", expires=i + 1)
                         for i, label in enumerate(labels) if label is not None)
    return evidence, inputs(evidence, observations, outputs=outputs)


def test_dossier_preserves_values_refs_and_partial_coverage_across_sources(tmp_path):
    evidence, request = dossier_request("STATE_NET_PNL", "STATE_PERIOD_RETURNS", "EPISODES", "CLOSED_ACTION_RECOVERY")
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    export_evidence(evidence, tmp_path / "archive")
    directory = QuantBTDiagnostics(DirectoryEvidenceSource(tmp_path / "archive"))
    result = memory.quick_dossier(**request)
    numeric = memory.analyze_quick(**request)
    assert result == directory.quick_dossier(**request)
    data = result.data
    assert data["analysis_id"] == numeric.identity
    assert data["analysis"] == numeric.data
    assert data["coverage"]["status"] == "PARTIAL"
    assert data["coverage"]["fulfilled"] == ["STATE_NET_PNL", "STATE_PERIOD_RETURNS"]
    assert data["coverage"]["partial"] == ["EPISODES"]
    assert data["coverage"]["blocked"] == ["CLOSED_ACTION_RECOVERY"]
    for view in data["coverage"]["views"][:3]:
        assert Record.of(pointer(data, view["data_ref"])).identity == view["data_id"]
    assert data["coverage"]["views"][-1]["reasons"] == ["CLOSED_ACTION_ROSTER_REQUIRED"]
    assert data["interpretation"]["hypotheses"] == []
    data["coverage"]["views"].clear()
    assert result.data["coverage"]["views"]
    assert memory.work["normalizations"] == memory.work["cache_hits"] == 1
    before = dict(memory.work)
    assert "/analysis/state_net_pnl" in result.markdown()
    assert "UNKNOWN | -22" in result.markdown()
    result.export(tmp_path / "result")
    assert memory.work == before and memory.work["financial_replays"] == 0
    assert result.identity == memory.quick_dossier(**request).identity


def test_optional_population_uses_exact_authorization_even_after_a_warm_run():
    evidence, request = dossier_request("DOSSIER", "STATE_NET_PNL", "EPISODES")
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    all_views = memory.quick_dossier(**request)
    restricted = replace(request["access"], manifests=request["access"].manifests[:2])
    with pytest.raises(PermissionError, match="authorized"):
        memory.quick_dossier(**(request | {"access": restricted}))
    detached = memory.quick_dossier(**(request | {"access": restricted, "outputs": ("DOSSIER",)}))
    assert detached.data["coverage"]["fulfilled"] == ["DOSSIER"]
    assert detached.data["analysis"]["canonical"] is None
    assert detached.data["analysis"]["qualification"]["binding"]["periods"] == []
    assert memory.work["normalizations"] == 1 and memory.work["cache_hits"] == 0
    view = memory.quick_dossier(**(request | {"outputs": ("STATE_NET_PNL",)}))
    assert view.data["coverage"]["views"][0]["data_id"] == all_views.data["coverage"]["views"][1]["data_id"]


def test_strict_nulls_and_terminal_population_are_independent():
    evidence, request = dossier_request("STATE_NET_PNL", "STATE_PERIOD_RETURNS", "EPISODES",
                                        labels=("A", "B"), values=(100., 0., 0.))
    result = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))).quick_dossier(**request)
    parsed = json.loads(result.to_json(), parse_constant=lambda token: pytest.fail(token))
    assert parsed["coverage"]["partial"] == ["STATE_NET_PNL", "STATE_PERIOD_RETURNS", "EPISODES"]
    a, b = parsed["analysis"]["state_net_pnl"]["states"]
    assert a["net_pnl"] == -100 and b["net_pnl"] is None
    assert b["reason"] == "NO_OBSERVED_NET_PNL"
    assert parsed["analysis"]["episodes"]["episodes"][0]["right_boundary"] == "ACCOUNT_TERMINATED"
    assert parsed["analysis"]["canonical"]["invalidity"][0]["log_reason"] == "NONPOSITIVE_GROSS_RETURN"


def test_unavailable_episode_does_not_mark_missing_population_complete():
    evidence, request = dossier_request("EPISODES", labels=(None, None, None))
    result = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))).quick_dossier(**request).data
    assert result["coverage"]["status"] == "BLOCKED"
    (view,) = result["coverage"]["views"]
    assert view["status"] == "UNAVAILABLE"
    assert view["reasons"] == ["NO_OBSERVED_KNOWN_STATE_EPISODES"]
    assert pointer(result, view["data_ref"])["episodes"] == []


def test_export_commit_is_hash_bound_read_only_and_refuses_overwrite(tmp_path):
    evidence, request = dossier_request("STATE_NET_PNL")
    archive = export_evidence(evidence, tmp_path / "archive")
    before = {path.name: path.read_bytes() for path in archive.iterdir()}
    result = QuantBTDiagnostics(DirectoryEvidenceSource(archive)).quick_dossier(**request)
    with pytest.raises(ArchiveSecurityError, match="outside"):
        result.export(archive / "new")
    result_dir = tmp_path / "dossier"
    with pytest.raises(ResourceLimit, match="exceeds"):
        result.export(result_dir, max_bytes=1)
    assert not result_dir.exists()
    result.export(result_dir)
    envelope = (result_dir / "ri_manifest.json").read_bytes()
    assert (result_dir / "COMMITTED").read_text() == sha256(envelope).hexdigest()
    manifest = json.loads(envelope)
    assert manifest["dossier_id"] == result.identity
    assert manifest["analysis_id"] == result.data["analysis_id"]
    for name, member in manifest["members"].items():
        payload = (result_dir / name).read_bytes()
        assert member == dict(bytes=len(payload), sha256=sha256(payload).hexdigest())
    with pytest.raises(FileExistsError):
        result.export(result_dir)
    assert {path.name: path.read_bytes() for path in archive.iterdir()} == before


def test_export_interrupt_leaves_no_commit_and_a_fresh_destination_works(tmp_path, monkeypatch):
    evidence, request = dossier_request("STATE_NET_PNL")
    result = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))).quick_dossier(**request)
    scratch = tmp_path / "cancelled"
    original = os.fsync
    calls = 0

    def interrupt(fd):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise KeyboardInterrupt
        original(fd)

    with monkeypatch.context() as isolated:
        isolated.setattr(os, "fsync", interrupt)
        with pytest.raises(KeyboardInterrupt):
            result.export(scratch)
    assert (scratch / "dossier.json").is_file()
    assert not (scratch / "COMMITTED").exists()
    assert (result.export(tmp_path / "successor") / "COMMITTED").is_file()


@pytest.mark.parametrize("extra", [("--run", "{}"), ("--analysis-recipe", "recipe.json")])
def test_quick_cli_rejects_multi_run_or_apf_research_before_reading_sources(extra, capsys):
    with pytest.raises(SystemExit) as error:
        main(["--root", "unused", "--plan", "unused", "--run", "{}",
              "--quick-request", "unused", *extra])
    assert error.value.code == 2
    assert "Quick requires exactly one --run and no APF research options" in capsys.readouterr().err
