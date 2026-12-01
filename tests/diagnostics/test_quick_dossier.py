"""Public Quick presentation, scoped coverage, and export boundary controls."""

from dataclasses import asdict, replace
from hashlib import sha256
import json
from math import log1p
import os

import pytest

from quantbt.diagnostics import DirectoryEvidenceSource, InMemoryEvidenceSource, QuantBTDiagnostics, QuickDossier
from quantbt.diagnostics.apf import ArchiveSecurityError, EvidenceError, ResourceLimit, export_evidence
from quantbt.diagnostics.apf.__main__ import main
from quantbt.diagnostics.apf.safe_io import SafeDirectory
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


@pytest.mark.parametrize("middle_label", ("B", None))
def test_selected_growth_uses_original_intervals_and_survives_export(tmp_path, capsys, middle_label):
    output = "SELECTED_INTERVAL_GROWTH"
    evidence, request = dossier_request(output, labels=("A", middle_label, "A"))
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    archive = export_evidence(evidence, tmp_path / "archive")
    directory = QuantBTDiagnostics(DirectoryEvidenceSource(archive))
    dossier = memory.quick_dossier(**request)
    assert dossier == directory.quick_dossier(**request)
    analysis = dossier.data["analysis"]
    view = dossier.data["coverage"]["views"][0]
    assert view["status"] == "COMPLETE" and view["output"] == output
    growth = pointer(dossier.data, view["data_ref"])
    assert Record.of(growth).identity == view["data_id"]
    assert growth["basis"] == "CANONICAL_LOG_NET_RETURN"
    assert growth["scope"] == "DESCRIPTIVE_SELECTED_INTERVALS"
    (segment,) = growth["segments"]
    states = {row["label"]: row for row in segment["states"]}
    assert states["A"]["periods"] == states["A"]["eligible_periods"] == 2
    assert states["A"]["compounded_growth"] == pytest.approx(.21)
    assert states["A"]["log_growth"] == pytest.approx(2 * log1p(.1))
    assert states[middle_label or "UNKNOWN"]["compounded_growth"] == pytest.approx(-.2)
    assert segment["account"]["compounded_growth"] == pytest.approx(-.032)
    assert segment["log_reconciliation"]["status"] == "RECONCILED"
    assert analysis["canonical"]["investment_max_drawdown"]["value"] == pytest.approx(.2)
    assert "Selected-interval compounded growth" in dossier.markdown()
    exported = dossier.export(tmp_path / "dossier")
    assert QuickDossier.read_export(exported) == dossier
    settings = {key: request[key] for key in ("path_kind", "outputs")}
    settings.update(schema="quantbt.ri.quick_request.v1", access=asdict(request["access"]),
                    context=asdict(request["context"]), source_dependencies=[asdict(dep) for dep in request["source_dependencies"]])
    (tmp_path / "request.json").write_text(json.dumps(settings))
    (tmp_path / "plan.json").write_text(json.dumps(asdict(request["plan"])))
    main(["--root", str(archive), "--plan", str(tmp_path / "plan.json"),
          "--quick-request", str(tmp_path / "request.json"), "--run", json.dumps(asdict(request["run"])),
          "--output", str(tmp_path / "cli")])
    assert capsys.readouterr().out.rstrip("\n") == dossier.to_json()
    default = memory.analyze_quick(**(request | {"outputs": ("STATE_NET_PNL",)})).data
    assert "selected_interval_growth" not in default
    assert memory.work["financial_replays"] == directory.work["financial_replays"] == 0


def test_selected_growth_does_not_hide_terminal_or_compound_a_surviving_subset():
    evidence, request = dossier_request(
        "SELECTED_INTERVAL_GROWTH", "STATE_NET_PNL", labels=("A", "B", "B", "C"),
        values=(100., 110., 121., 0., 0.),
    )
    dossier = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))).quick_dossier(**request).data
    (segment,) = dossier["analysis"]["selected_interval_growth"]["segments"]
    states = {row["label"]: row for row in segment["states"]}
    assert states["A"]["compounded_growth"] == pytest.approx(.1)
    assert states["B"]["periods"] == 2 and states["B"]["eligible_periods"] == 1
    assert states["B"]["compounded_growth"] is states["B"]["log_growth"] is None
    assert states["B"]["reasons"] == ["NONPOSITIVE_GROSS_RETURN"]
    assert states["C"]["reasons"] == ["NONPOSITIVE_CAPITAL_CONTINUATION"]
    assert segment["account"]["compounded_growth"] is None
    assert segment["log_reconciliation"]["status"] == "UNAVAILABLE"
    assert dossier["coverage"]["views"][0]["status"] == "PARTIAL"
    assert dossier["analysis"]["state_net_pnl"]["account"]["net_pnl"] == -100.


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


def test_headless_chart_reopens_committed_quick_values_and_has_no_source_work(tmp_path, monkeypatch):
    import matplotlib
    import matplotlib.pyplot as plt
    import numpy as np

    evidence, request = dossier_request("STATE_NET_PNL", "STATE_PERIOD_RETURNS")
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    dossier = service.quick_dossier(**request)
    before = dict(service.work)
    root = dossier.export(tmp_path / "dossier")
    reopened = QuickDossier.read_export(root)
    assert reopened == dossier
    with pytest.raises(ArchiveSecurityError, match="outside"):
        reopened.plot(export=root / "chart.png")

    original_figures = plt.get_fignums()
    backend, theme = matplotlib.get_backend(), matplotlib.rcParams["axes.facecolor"]

    def unexpected_work(*args, **kwargs):
        pytest.fail("headless dossier rendering invoked interactive or financial work")

    monkeypatch.setattr(plt, "show", unexpected_work)
    monkeypatch.setattr(QuantBTDiagnostics, "analyze_quick", unexpected_work)
    fresh = dossier.plot()
    figure = reopened.plot(export=tmp_path / "chart.png")
    assert figure.quantbt_export_paths
    assert all(path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n") for path in figure.quantbt_export_paths)
    for expected, actual in zip(fresh.quantbt_view.panels, figure.quantbt_view.panels, strict=True):
        np.testing.assert_array_equal(expected.series[0].y, actual.series[0].y)
    states = figure.quantbt_view.panels
    assert states[0].series[0].labels == ("A (2/2)", "UNKNOWN (1/1)")
    np.testing.assert_allclose(states[0].series[0].y, (18.8, -22.))
    np.testing.assert_allclose(states[1].series[0].y, (.1, -.2))
    assert [panel.unit for panel in states] == ["USD", "fraction per period"]
    assert service.work == before and service.work["financial_replays"] == 0
    assert plt.get_fignums() == original_figures
    assert (matplotlib.get_backend(), matplotlib.rcParams["axes.facecolor"]) == (backend, theme)
    with pytest.raises(FileExistsError):
        reopened.plot(export=tmp_path / "chart.png")


def test_headless_chart_preserves_terminal_gap_and_unrequested_panel():
    evidence, request = dossier_request("STATE_NET_PNL", labels=("A", "B"), values=(100., 0., 0.))
    dossier = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))).quick_dossier(**request)
    figure = dossier.plot()
    pnl, returns = figure.quantbt_view.panels
    assert pnl.status == "PARTIAL" and pnl.series[0].y[0] == -100.
    assert pnl.series[0].valid.tolist() == [True, False]
    assert ("B", "NO_OBSERVED_NET_PNL") in pnl.facts
    assert returns.status == "UNAVAILABLE" and not returns.series
    assert figure.axes[0].get_yscale() == "linear"


def test_quick_categories_paginate_without_losing_values_or_support():
    labels = tuple(f"State {index} with a long operator-defined regime label" for index in range(9))
    values = (100., 110., 93., 96., 90., 121., 125., 123., 90., 120.)
    evidence, request = dossier_request("STATE_NET_PNL", labels=labels, values=values)
    dossier = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))).quick_dossier(**request)
    figure = dossier.plot(figsize=(10, 7))
    series = figure.quantbt_view.panels[0].series[0]
    assert tuple(series.labels) == tuple(f"{label} (1/1)" for label in labels)
    assert series.y.tolist() == [closing - opening for opening, closing in zip(values, values[1:])]
    assert len(figure.quantbt_pages) > 1
    detail = [row for page in figure.quantbt_pages for ax in page.axes
              for row in getattr(ax, "quantbt_fact_rows", ()) if row.index >= 0]
    assert set(series.labels) == {row.value_fragment for row in detail}


def test_cold_dossier_rejects_budget_tampering_and_links(tmp_path, monkeypatch):
    evidence, request = dossier_request("STATE_NET_PNL")
    dossier = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))).quick_dossier(**request)
    root = dossier.export(tmp_path / "dossier")
    read_bytes = SafeDirectory.read_bytes

    def read_payload(directory, path, **kwargs):
        assert path != "report.md", "the cold reader should only verify Markdown bytes"
        return read_bytes(directory, path, **kwargs)

    monkeypatch.setattr(SafeDirectory, "read_bytes", read_payload)
    exact_bytes = sum(member.stat().st_size for member in root.iterdir())
    assert QuickDossier.read_export(root, max_bytes=exact_bytes).identity == dossier.identity
    with pytest.raises(ResourceLimit, match="total source byte budget"):
        QuickDossier.read_export(root, max_bytes=exact_bytes - 1)
    with pytest.raises(ResourceLimit):
        QuickDossier.read_export(root, max_bytes=63)
    link = tmp_path / "linked"
    link.symlink_to(root, target_is_directory=True)
    with pytest.raises(ArchiveSecurityError, match="linked"):
        QuickDossier.read_export(link)
    report = root / "report.md"
    report.write_bytes(b"!" + report.read_bytes()[1:])
    with pytest.raises(EvidenceError, match="SHA256"):
        QuickDossier.read_export(root)


@pytest.mark.parametrize("extra", [("--run", "{}"), ("--analysis-recipe", "recipe.json")])
def test_quick_cli_rejects_multi_run_or_apf_research_before_reading_sources(extra, capsys):
    with pytest.raises(SystemExit) as error:
        main(["--root", "unused", "--plan", "unused", "--run", "{}",
              "--quick-request", "unused", *extra])
    assert error.value.code == 2
    assert "Quick requires exactly one --run and no APF research options" in capsys.readouterr().err
