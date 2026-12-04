"""Finite projection/render controls using retained JSON, not research fits."""
from dataclasses import FrozenInstanceError, replace
import importlib
import pickle

import numpy as np
import pytest

from quantbt.diagnostics.apf.errors import ArchiveSecurityError, EvidenceError
from quantbt.diagnostics.apf.results import APFResult
from quantbt.mode5.dossier.records import Record


def _key(run_id, revision="evaluation"):
    return dict(source_namespace="coverage-fixture", producer_id="retained-json",
        run_id=run_id, revision=revision)


def _pair(left, right, valid, eligible):
    return dict(left=left, right=right, status="DESCRIPTIVE_ONLY", intervals=valid,
        eligible_intervals=eligible, simple_overlap=len(valid), log_overlap=len(valid),
        eligible_overlap=len(eligible), role_eligibility="QUALIFIED",
        reasons=[], warnings=["PARTIAL_RETURN_COVERAGE"])


def _data():
    a, b, c = (_key(name) for name in ("alpha", "beta", "gamma"))
    fit_order = [c, a, b]
    return dict(schema="quantbt.apf_result.v1", status="PARTIAL_EVIDENCE",
        snapshot_id="evaluation-snapshot", plan_id="retained-plan",
        plan=dict(asof_ns=60, allowed_roles=["strict_OOS"], allowed_stages=["research"],
            frequency_ns=10, calendar="UTC", min_overlap=1, purpose="POSITIONING"),
        field_manifest=dict(interval="(period_start, period_end]"),
        series=[dict(manifest=dict(key=key, stage="research", evidence_role="strict_OOS",
            clock=dict(start_ns=10, end_ns=50, watermark_ns=50, available_at_ns=60,
                frequency_ns=10, calendar="UTC")), panel=dict(rows=[dict(not_consumed=True)]))
            for key in (a, b, c)],
        comparability=dict(schema="quantbt.apf_comparability.v1", pairs=[
            _pair(a, b, [[10, 20], [20, 30], [40, 50]], [[20, 30], [40, 50]]),
            _pair(a, c, [[20, 30], [30, 40], [40, 50]], [[20, 30], [30, 40]]),
            _pair(b, c, [[20, 30], [40, 50]], [[20, 30]])],
            sample_plan=dict(pairwise="EXACT_COINCIDENT_INTERVALS", joint_intervals=[[20, 30]],
                universe=["bundle-alpha", "bundle-beta", "bundle-gamma"],
                covariance="NOT_RUN_Q12114_REESTIMATE_ON_SAMPLE_OR_UNIVERSE_CHANGE")),
        analysis=dict(schema="quantbt.apf_research.v1", recipe_id="retained-recipe",
            recipe=dict(evaluation_start_ns=10, evaluation_end_ns=50),
            allocator=dict(status="FROZEN_TRAIN_ONLY_RESEARCH_NOT_DEPLOYABLE", fit=dict(
                schema="quantbt.apf_fit.v1", status="FITTED_TRAIN_ONLY", snapshot_id="train-snapshot",
                fit_available_at_ns=10, interval=[-10, 10], intervals=[[-10, 0], [0, 10]],
                run_keys=fit_order, train_run_keys=[_key(key["run_id"], "train") for key in fit_order],
                recipe_id="retained-recipe", observations=2,
                selection="NO_EVALUATION_OUTCOMES_CONSUMED",
                covariance=dict(matrix=[[.09, .003, .004], [.003, .01, .002], [.004, .002, .04]],
                    observations=2, estimator="sample_ddof1_shrink_diagonal_v1", shrinkage=.2,
                    status="PSD")))))


def _result(data=None):
    return APFResult(Record.of(_data() if data is None else data))


def _pyplot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def test_pairwise_joint_and_train_samples_keep_distinct_exact_identities():
    result = _result()
    source = result.to_dict()
    view = result.sample_coverage().data
    assert view["schema"] == "quantbt.apf_sample_coverage.v1"
    assert view["result_id"] == result.identity
    assert view["result_schema"] == source["schema"]
    assert view["snapshot_id"] == source["snapshot_id"]
    assert view["plan_id"] == source["plan_id"]
    assert view["plan"] == source["plan"]
    assert view["series"][0]["clock"] == source["series"][0]["manifest"]["clock"]
    assert view["analysis_schema"] == "quantbt.apf_research.v1"
    assert view["recipe_id"] == "retained-recipe"
    assert view["evaluation_interval"] == [10, 50]
    assert view["interval_convention"] == "(period_start, period_end]"
    pairwise = view["pairwise"]
    assert pairwise["source_schema"] == "quantbt.apf_comparability.v1"
    assert pairwise["valid_counts"] == [[None, 3, 3], [3, None, 2], [3, 2, None]]
    assert pairwise["eligible_counts"] == [[None, 2, 2], [2, None, 1], [2, 1, None]]
    assert view["joint"]["sample_plan"] == source["comparability"]["sample_plan"]
    assert view["joint"]["support"] == dict(n=1, intervals=[[20, 30]], start_ns=20, end_ns=30)
    fit = view["training"]["fit"]
    original_fit = source["analysis"]["allocator"]["fit"]
    assert fit["schema"] == original_fit["schema"]
    assert fit["snapshot_id"] == "train-snapshot"
    assert fit["fit_available_at_ns"] == 10
    assert fit["interval"] == [-10, 10]
    assert fit["support"] == dict(n=2, intervals=[[-10, 0], [0, 10]], start_ns=-10, end_ns=10)
    assert fit["run_keys"] == original_fit["run_keys"]
    assert fit["train_run_keys"] == original_fit["train_run_keys"]
    assert fit["run_keys"] != pairwise["run_keys"]
    assert fit["covariance"] == original_fit["covariance"]


def test_actual_public_fitted_dossier_projects_separate_train_and_pair_samples():
    from quantbt.diagnostics.apf import APFPlan, APFRecipe, InMemoryEvidenceSource, QuantBTDiagnostics
    from .fixtures import DAY, evidence

    values = (np.resize([-.012, .013, .003, -.002], 48),
              np.resize([.004, .001, -.003, .002], 48),
              np.resize([-.003, .006, .004, -.001], 48))
    prefix = tuple(evidence(run, rows[:16], revision="prefix") for run, rows in zip(("a", "b", "c"), values))
    full = tuple(evidence(run, rows, revision="evaluation") for run, rows in zip(("a", "b", "c"), values))
    prior = QuantBTDiagnostics(InMemoryEvidenceSource(prefix)).apf(
        runs=tuple(bundle.manifest.key for bundle in prefix), plan=APFPlan(16 * DAY, "USD", "USD", "UTC_24x7", DAY))
    owner = QuantBTDiagnostics(InMemoryEvidenceSource(full))
    result = owner.apf(runs=tuple(bundle.manifest.key for bundle in full),
        plan=APFPlan(48 * DAY, "USD", "USD", "UTC_24x7", DAY),
        analysis_recipe=APFRecipe(16 * DAY, 48 * DAY, "coverage-actual-frozen-fit", lags=(0,), rolling_window=16),
        candidate=full[-1].manifest.key, training=prior)
    data = result.to_dict()
    view = result.sample_coverage().data
    fit = data["analysis"]["allocator"]["fit"]
    assert fit["status"] == "FITTED_TRAIN_ONLY"
    assert view["training"]["fit"]["covariance"] == fit["covariance"]
    assert view["training"]["fit"]["intervals"] == [[i * DAY, (i + 1) * DAY] for i in range(16)]
    assert view["training"]["fit"]["support"]["n"] == 16
    assert view["training"]["fit"]["fit_available_at_ns"] == 16 * DAY
    assert view["pairwise"]["valid_counts"] == [[None, 48, 48], [48, None, 48], [48, 48, None]]
    assert view["joint"]["support"]["n"] == 48
    assert data["analysis"]["support"]["joint_observations"] == 32
    assert view["evaluation_support"]["joint_observations"] == 32
    assert view["training"]["fit"]["run_keys"] == fit["run_keys"]
    before = result.to_json()
    plt = _pyplot()
    figure = result.plot(view="coverage")
    try:
        figure.canvas.draw()
        assert "Dossier joint eligible N=48" in figure._suptitle.get_text()
        assert "Joint train N=16" in figure._suptitle.get_text()
        assert "Evaluation joint N=32" in figure._suptitle.get_text()
        assert result.to_json() == before
    finally:
        plt.close(figure)


def test_gapped_pair_support_retains_masks_bounds_and_status():
    data = _data()
    pair = data["comparability"]["pairs"][0]
    pair["status"] = "INSUFFICIENT_OVERLAP"
    pair["reasons"] = ["INSUFFICIENT_OVERLAP"]
    pair["eligible_intervals"] = []
    pair["eligible_overlap"] = 0
    pair["role_eligibility"] = "INSUFFICIENT_ELIGIBLE_ROLE_SUPPORT"
    data["comparability"]["pairs"].pop()
    view = _result(data).sample_coverage().data["pairwise"]
    assert view["interval_axis"] == [[10, 20], [20, 30], [30, 40], [40, 50]]
    cell = view["pairs"][0]
    assert cell["valid"] == dict(n=3, intervals=[[10, 20], [20, 30], [40, 50]],
        start_ns=10, end_ns=50, mask=[True, True, False, True])
    assert cell["eligible"] == dict(n=0, intervals=[], start_ns=None, end_ns=None,
        mask=[False, False, False, False])
    assert cell["status"] == pair["status"]
    assert cell["role_eligibility"] == pair["role_eligibility"]
    assert cell["warnings"] == pair["warnings"]
    assert cell["reasons"] == pair["reasons"]
    assert view["eligible_counts"][0][1] == 0
    assert view["eligible_counts"][1][2] is None
    assert view["valid_counts"][1][2] is None


def test_missing_analysis_keeps_coverage_available_without_fabricated_fit():
    data = _data()
    del data["analysis"]
    result = _result(data)
    view = result.sample_coverage().data
    assert view["analysis_schema"] is None
    assert view["evaluation_interval"] == [None, None]
    assert view["training"]["allocator_status"] == "NOT_REQUESTED"
    assert view["training"]["fit_status"] == "UNAVAILABLE_NOT_RETAINED"
    assert view["training"]["reason"] == "FIT_NOT_RETAINED_IN_RESULT"
    assert view["training"]["fit"] is None
    plt = _pyplot()
    figure = result.plot(view="coverage")
    try:
        figure.canvas.draw()
        assert len([ax for ax in figure.axes if ax.images]) == 2
        assert "UNAVAILABLE_NOT_RETAINED" in figure._suptitle.get_text()
    finally:
        plt.close(figure)


def test_insufficient_fit_preserves_status_without_inventing_sample():
    data = _data()
    data["analysis"]["allocator"] = dict(status="UNAVAILABLE", reason="COMPLETE_EVALUATION_REQUIRED",
        fit=dict(schema="quantbt.apf_fit.v1", status="INSUFFICIENT_TRAIN_SUPPORT",
            snapshot_id="gapped-training-snapshot", weights=None, covariance=None))
    result = _result(data)
    training = result.sample_coverage().data["training"]
    assert training["allocator_status"] == "UNAVAILABLE"
    assert training["allocator_reason"] == "COMPLETE_EVALUATION_REQUIRED"
    assert training["fit_status"] == "INSUFFICIENT_TRAIN_SUPPORT"
    assert training["fit"]["snapshot_id"] == "gapped-training-snapshot"
    assert training["fit"]["covariance"] is None
    assert training["fit"]["intervals"] is None
    assert training["fit"]["support"] == dict(n=None, intervals=None, start_ns=None, end_ns=None)
    del data["analysis"]["allocator"]["fit"]
    missing = _result(data).sample_coverage().data["training"]
    assert missing["allocator_status"] == "UNAVAILABLE"
    assert missing["fit_status"] == "UNAVAILABLE_NOT_RETAINED"
    assert missing["fit"] is None


def test_sample_coverage_is_detached_immutable_and_preserves_raw_result():
    result = _result()
    before_json, before_id = result.to_json(), result.identity
    coverage = result.sample_coverage()
    assert isinstance(coverage, Record)
    original = coverage.payload
    detached = coverage.data
    detached["pairwise"]["valid_counts"][0][1] = 999
    detached["pairwise"]["pairs"][0]["valid"]["intervals"][0][0] = -999
    detached["training"]["fit"]["covariance"]["matrix"][0][0] = 999
    detached["plan"]["asof_ns"] = 999
    assert coverage.payload == original
    assert result.sample_coverage().payload == original
    assert pickle.loads(pickle.dumps(coverage)).payload == original
    with pytest.raises(FrozenInstanceError):
        coverage.payload = "{}"
    assert result.to_json() == before_json
    assert result.identity == before_id
    assert "sample_coverage" not in result.to_dict()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_heatmap_images_equal_projected_support_counts(theme):
    plt = _pyplot()
    result = _result()
    coverage = result.sample_coverage().data
    figure = result.plot(view="coverage", theme=theme, figsize=(10, 6))
    try:
        figure.canvas.draw()
        assert figure.get_size_inches().tolist() == [10., 6.]
        heatmaps = [ax for ax in figure.axes if ax.images]
        assert len(heatmaps) == 2
        for ax, field in zip(heatmaps, ("valid_counts", "eligible_counts"), strict=True):
            assert ax.images[0].get_array().tolist() == coverage["pairwise"][field]
            assert [tick.get_text() for tick in ax.get_xticklabels()] == [
                "1: alpha\nevaluation", "2: beta\nevaluation", "3: gamma\nevaluation"]
            assert len(ax.texts) == 9
            assert [text.get_text() for text in ax.texts] == [
                "N/A" if value is None else str(value) for row in coverage["pairwise"][field] for value in row]
        title = figure._suptitle.get_text()
        assert "Not Covariance" in title
        assert "Dossier joint eligible N=1" in title
        assert "Joint train N=2" in title
        assert "Fit available-at=10 ns" in title
    finally:
        plt.close(figure)


def test_projection_and_render_do_not_fit_reduce_or_execute(monkeypatch):
    plt = _pyplot()
    result = _result()
    before = result.to_json()

    def forbidden(*args, **kwargs):
        raise AssertionError("projection/render must consume retained JSON only")

    targets = {
        "quantbt.diagnostics.apf.models": ("fit_research", "covariance", "replication", "risk_components"),
        "quantbt.diagnostics.apf.research": ("build_research", "fit_research", "path_metrics"),
        "quantbt.diagnostics.apf.research_inputs": ("aligned",),
        "quantbt.diagnostics.apf.normalization": ("normalize",),
        "quantbt.diagnostics.apf.dependence": ("pair_diagnostics",),
        "quantbt.diagnostics.apf.joint_replay": ("compare_joint_replays",),
        "quantbt.diagnostics.apf.research_metrics": ("path_metrics", "reduce_account"),
    }
    for name, attributes in targets.items():
        module = importlib.import_module(name)
        for attribute in attributes:
            monkeypatch.setattr(module, attribute, forbidden)
    service = importlib.import_module("quantbt.diagnostics.apf.service")
    for attribute in ("apf", "prepare_returns", "_prepare_validated", "compare_joint_replays"):
        monkeypatch.setattr(service.QuantBTDiagnostics, attribute, forbidden)
    endpoint = importlib.import_module("quantbt.endpoint")
    for attribute in ("backtest", "_run_walk_forward", "_run_single", "_run_fill_replay"):
        monkeypatch.setattr(endpoint.QuantBTEndpoint, attribute, forbidden)
    assert result.sample_coverage().data["pairwise"]["valid_counts"][0][1] == 3
    figure = result.plot(view="coverage")
    try:
        figure.canvas.draw()
        assert result.to_json() == before
    finally:
        plt.close(figure)


def test_coverage_plot_preserves_export_guards(tmp_path):
    plt = _pyplot()
    result = _result()
    target = tmp_path / "coverage.png"
    figure = result.plot(view="coverage", export=target)
    try:
        assert target.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        with pytest.raises(FileExistsError):
            result.plot(view="coverage", export=target)
        protected = replace(result, protected_roots=(str(tmp_path),))
        with pytest.raises(ArchiveSecurityError, match="protected"):
            protected.plot(view="coverage", export=tmp_path / "blocked.png")
        assert not (tmp_path / "blocked.png").exists()
    finally:
        plt.close("all")


def test_coverage_options_and_legacy_default_routing_remain_explicit(monkeypatch):
    result = _result()
    for options in (dict(size=.1), dict(preset="apf")):
        with pytest.raises(EvidenceError, match="coverage retains all runs"):
            result.plot(view="coverage", **options)
    with pytest.raises(EvidenceError, match="theme must be light or dark"):
        result.plot(view="coverage", theme="unknown")
    views = importlib.import_module("quantbt.diagnostics.apf.research_views")
    seen = []
    sentinel = object()

    def legacy(analysis, **options):
        seen.append((analysis, options))
        return sentinel

    monkeypatch.setattr(views, "plot_analysis", legacy)
    assert result.plot() is sentinel
    assert seen == [(result.to_dict()["analysis"], dict(theme="light", size=None, view="contribution"))]
