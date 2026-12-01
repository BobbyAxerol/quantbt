"""Finite API-35/36 controls; main owns the no-native execution namespace."""

from dataclasses import asdict, replace
from functools import wraps
from importlib import import_module
import json
import math
import os
from pathlib import Path
import traceback

import numpy as np
import pytest

from quantbt.diagnostics.apf.contracts import EvidenceBudget
from quantbt.diagnostics.apf.dependence import metric
from quantbt.diagnostics.apf.models import fit_research as source_fit_research
from quantbt.diagnostics.apf.recipes import APFRecipe
import quantbt.diagnostics.apf.research as research
from quantbt.diagnostics.apf.service import QuantBTDiagnostics
from quantbt.diagnostics.apf.sources import InMemoryEvidenceSource
from quantbt.mode5.dossier.records import Record

from .test_prefix_refit_cache import CUTOFF, DAY, END, _bundle, _plan


RECIPE_IDENTITIES = (
    "b75ae6235e4bed58a4557461c5f26052205bb909280458ecc712851bfab9b234",
    "1c08cb66c60fecc970ed3682f59ed0984fa5559ae9bf9a0732374e916adabc20",
)
PANEL_METRICS = {
    "total_return", "cagr", "investment_max_drawdown", "physical_funds_max_drawdown",
    "physical_funds_growth", "closed_trade_profit_factor", "closed_action_win_rate",
    "worst_period_return", "drawdown.mean_recovered_duration_ns", "drawdown.longest_recovered_duration_ns",
    "drawdown.current_open_duration_ns", "drawdown.longest_duration_ns", "drawdown.deepest_duration_ns",
    "drawdown.mean_all_episode_duration_ns", "drawdown.episode_count", "drawdown.recovered_episode_count",
}


def _persist(label, data):
    destination = os.environ.get("Q121_EVIDENCE_DIR")
    if destination is None:
        return
    root = Path(destination)
    root.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    with (root / ("cache_literal_" + label + ".json")).open("x", encoding="ascii") as stream:
        stream.write(payload + "\n")
    if len(payload.encode("ascii")) + 1 > 2 * 1024**2:
        raise AssertionError("complete cache evidence retained; JSON exceeded registered 2MiB cap")


def _record(result):
    return dict(identity=result.identity, payload=result.to_json())


def _walk(value, path=()):
    yield path, value
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _walk(item, (*path, key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _walk(item, (*path, index))


def _metric_paths(value):
    return {path: item for path, item in _walk(value)
            if isinstance(item, dict) and "value" in item}


def _strict_load(payload):
    def refuse(token):
        raise AssertionError("nonfinite JSON token: " + token)
    return json.loads(payload, parse_constant=refuse)


@pytest.fixture(scope="module")
def literal_cache_case():
    # One shared execution: two default fits per cold recipe, none for warm repeats.
    left = np.tile(np.array([-2., -1., 1., 2.]) / 128., 16)
    right = np.r_[np.tile(np.array([-1., -2., 2., 1.]) / 128., 8), np.zeros(32)]
    returns = dict(a=left, b=right)
    for values in returns.values():
        values.setflags(write=False)
    prefix = tuple(_bundle(run, values, start=0, end=CUTOFF, prefix=True)
                   for run, values in returns.items())
    full = tuple(_bundle(run, values, start=0, end=END)
                 for run, values in returns.items())
    budget = EvidenceBudget(max_runs=2, max_rows=130, max_scan_entries=2,
                            max_manifest_bytes=16 * 1024, max_artifact_bytes=128 * 1024,
                            max_total_bytes=2 * 1024**2, cache_bytes=4 * 1024**2)
    training_owner = QuantBTDiagnostics(InMemoryEvidenceSource(prefix, budget=budget), budget=budget)
    owner = QuantBTDiagnostics(InMemoryEvidenceSource(full, budget=budget), budget=budget)
    runs, training_runs = (tuple(bundle.manifest.key for bundle in roster)
                           for roster in (full, prefix))
    plan, training_plan = _plan(END), _plan(CUTOFF)
    zero = APFRecipe(CUTOFF * DAY, END * DAY, "api35-api36-fixed-prefix-v1",
                     min_pair=16, rolling_window=32, lags=(0,), tail_mass=.25,
                     min_tail_mass=4., block_size=2, min_blocks=16, draws=8,
                     shrinkage=0., mi_bins=(-1., 0., 1.))
    recipes = zero, replace(zero, shrinkage=.5)
    state = dict(inputs=dict(
        returns={run: values.tolist() for run, values in returns.items()},
        prefix=[dict(identity=b.identity, payload=b.record.payload) for b in prefix],
        full=[dict(identity=b.identity, payload=b.record.payload) for b in full],
        budget=asdict(budget), plan=asdict(plan), training_plan=asdict(training_plan),
        runs=[asdict(k) for k in runs], training_runs=[asdict(k) for k in training_runs],
        candidate=asdict(runs[-1]), baseline=None, mandate=None,
        recipes=[dict(identity=r.identity, fields=asdict(r)) for r in recipes]),
        fits=[], requests=[], actual_fit_research_calls=0, denied_dispatches=[])
    results, active = {}, dict(label=None)
    training = None

    def work():
        return dict(training=dict(training_owner.work), evaluation=dict(owner.work),
                    training_cache_bytes=training_owner.retained_cache_bytes,
                    evaluation_cache_bytes=owner.retained_cache_bytes)

    original_fit = research.fit_research

    @wraps(source_fit_research)
    def observe_fit(training, evaluation, keys, recipe):
        ordinal = len(state["fits"]) + 1
        observed = dict(call=ordinal, label=active["label"],
                        training=training.identity, evaluation=evaluation.identity,
                        runs=[asdict(k) for k in keys], recipe=asdict(recipe),
                        recipe_identity=recipe.identity, disposition="STARTED")
        state["fits"].append(observed)
        if state["actual_fit_research_calls"] >= 4:
            observed["disposition"] = "DENIED_FIFTH_ACTUAL_FIT"
            _persist("fit_%02d_denied" % ordinal, observed)
            raise AssertionError("API-35/36 refuses a fifth actual fit_research call")
        _persist("fit_%02d_request" % ordinal, observed)
        state["actual_fit_research_calls"] += 1
        fitted = original_fit(training, evaluation, keys, recipe)
        observed.update(disposition="RETURNED", identity=fitted.identity, payload=fitted.payload)
        _persist("fit_%02d_result" % ordinal, observed)
        return fitted

    def forbidden(*args, **kwargs):
        event = dict(label=active["label"], reason="CONTRIBUTION_OR_CONTRAST_BOOTSTRAP_NOT_ADMITTED")
        state["denied_dispatches"].append(event)
        _persist("denied_%02d" % len(state["denied_dispatches"]), event)
        raise AssertionError(event["reason"])

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(research, "fit_research", observe_fit)
        patch.setattr(research, "contribution", forbidden)
        patch.setattr(research, "baseline_weights", forbidden)
        contribution = import_module("quantbt.diagnostics.apf.contribution")
        inference = import_module("quantbt.diagnostics.apf.inference")
        patch.setattr(contribution, "contrast_intervals", forbidden)
        patch.setattr(inference, "contrast_intervals", forbidden)
        patch.setattr(inference, "paired_indices", forbidden)
        try:
            _persist("inputs", state["inputs"])
            training = training_owner.prepare_returns(runs=training_runs, plan=training_plan)
            state["training"] = dict(**_record(training), work=work())
            _persist("training", state["training"])
            for label, recipe in zip(("zero_cold", "zero_warm", "half_cold", "half_warm"),
                                     (recipes[0], recipes[0], recipes[1], recipes[1])):
                active["label"] = label
                request = dict(label=label, recipe=asdict(recipe), recipe_identity=recipe.identity,
                               runs=[asdict(k) for k in runs], candidate=asdict(runs[-1]),
                               plan=asdict(plan), training=training.identity, baseline=None, mandate=None,
                               before=work(), fits_before=state["actual_fit_research_calls"])
                state["requests"].append(request)
                _persist(label + "_request", request)
                result = owner.apf(runs=runs, plan=plan, analysis_recipe=recipe,
                                   candidate=runs[-1], training=training)
                results[label] = result
                request.update(result=_record(result), after=work(),
                               fits_after=state["actual_fit_research_calls"])
                _persist(label + "_result", request)
            controls = [("finite", .25), ("none", None), ("nan", math.nan),
                        ("positive_infinity", math.inf), ("negative_infinity", -math.inf)]
            state["metric_controls"] = [dict(input=name, output=metric(value, n=32))
                                        for name, value in controls]
            state["metric_controls"].append(dict(input="withheld", output=metric(1., "WITHHELD", 32)))
            state["custody_after"] = dict(
                prefix=[dict(identity=b.identity, payload=b.record.payload) for b in prefix],
                full=[dict(identity=b.identity, payload=b.record.payload) for b in full],
                returns={run: values.tolist() for run, values in returns.items()})
            state["work"] = work()
            _persist("complete", state)
        except BaseException as error:
            state["failure"] = dict(type=type(error).__name__, message=str(error),
                                    notes=list(getattr(error, "__notes__", ())),
                                    traceback=traceback.format_exc())
            state["work"] = work()
            try:
                _persist("failure", state)
            except BaseException as capture_error:
                error.add_note("Failure evidence capture also failed: " + repr(capture_error))
            raise
        yield dict(state=state, results=results, training=training, training_owner=training_owner,
                   owner=owner, runs=runs, training_runs=training_runs, recipes=recipes,
                   prefix=prefix, full=full, returns=returns)


def _assert_metric_record(item):
    assert {"value", "status", "reason", "unit"} <= item.keys()
    assert isinstance(item["status"], str) and item["status"]
    assert isinstance(item["unit"], str) and item["unit"]
    if item["value"] is None:
        assert item["status"].lower() != "valid"
        assert isinstance(item["reason"], str) and item["reason"].strip()
    else:
        assert type(item["value"]) in (int, float) and math.isfinite(item["value"])
        assert item["status"].lower() == "valid" and item["reason"] is None


def _expected_dependence_metric_paths():
    correlations = ("pearson_simple", "pearson_log", "spearman")
    paths = {("unconditional", name) for name in (*correlations, "mutual_information")}
    paths.update(("lags", 0, name) for name in correlations)
    paths.update(("rolling", "windows", 0, name) for name in correlations)
    paths.update(("active_only", name) for name in (
        *correlations, "mutual_information", "activity_mi", "overlap", "joint_frequency"))
    paths.update(("baseline_loss", name) for name in (
        "mean_left", "mean_right", "pearson", "right_loss_probability"))
    paths.update(("own_tail", name) for name in ("es_left", "es_right"))
    paths.update(("co_loss", name) for name in ("frequency", "severity_left", "severity_right"))
    paths.update(("finite_quantile_coexceedance", name) for name in (
        "threshold_left", "threshold_right", "probability"))
    return paths


def test_api35_fitted_metrics_strict_json_and_caller_ownership(literal_cache_case):
    case = literal_cache_case
    for label, result in case["results"].items():
        payload, identity = result.to_json(), result.identity
        data = _strict_load(payload)
        assert _strict_load(json.dumps(data, allow_nan=False)) == data == result.to_dict()
        records = _metric_paths(data)
        assert records
        for path, value in _walk(data):
            if isinstance(value, float):
                assert math.isfinite(value), (label, path)
        for item in records.values():
            _assert_metric_record(item)
        for index, series in enumerate(data["series"]):
            assert set(series["panel"]["metrics"]) == PANEL_METRICS
            for name in PANEL_METRICS:
                assert ("series", index, "panel", "metrics", name) in records
            assert series["manifest"]["supersedes"] is None
            assert "reason" not in series["manifest"]
            assert series["panel"]["metrics"]["closed_trade_profit_factor"] == dict(
                value=None, status="UNAVAILABLE", reason="AUTHORITATIVE_CLOSED_TRADE_LEDGER_REQUIRED", unit="ratio")
        assert all(item["runtime_metadata"] is None for item in data["input_inventory"])
        replication = data["analysis"]["factor_replication"]
        r2 = dict(value=replication["oos_r2_train_mean_baseline"],
                  status=replication["oos_r2_train_mean_baseline_status"],
                  reason=replication["oos_r2_train_mean_baseline_reason"], unit="ratio")
        _assert_metric_record(r2)
        if r2["value"] is not None:
            assert r2["status"] == "VALID" and r2["reason"] is None
        assert r2 == dict(value=None, status="UNDEFINED",
                          reason="ZERO_TRAIN_MEAN_BASELINE_VARIATION", unit="ratio")
        allocator = data["analysis"]["allocator"]
        assert allocator["capital_risk"]["capital"] is None
        assert allocator["capital_risk"]["reason"] == "EXPLICIT_CAPITAL_MANDATE_REQUIRED"
        for evaluation, expected_es in ((allocator["evaluation"], 1 / 128.),
                (allocator["same_allocator_without_candidate"]["evaluation"], 2 / 128.)):
            assert evaluation["status"] == "SUPPORTED_RETURN_SCREEN"
            assert {"account.total_return", "period.sharpe", "period.loss_es"} <= evaluation["metrics"].keys()
            for item in evaluation["metrics"].values():
                _assert_metric_record(item)
            assert evaluation["metrics"]["period.loss_es"]["value"] == pytest.approx(expected_es, abs=1e-14)

        diagnostics = data["analysis"]["dependence"][0]["diagnostics"]
        assert set(_metric_paths(diagnostics)) == _expected_dependence_metric_paths()
        assert diagnostics["n"] == diagnostics["finite_pair_n"] == 32
        for panel in (diagnostics["unconditional"], diagnostics["lags"][0],
                      diagnostics["rolling"]["windows"][0], diagnostics["active_only"]):
            for name in ("pearson_simple", "pearson_log", "spearman"):
                assert panel[name] == dict(value=None, reason="CONSTANT_SERIES", n=32,
                                          unit="ratio", status="UNDEFINED")
        assert diagnostics["unconditional"]["mutual_information"]["value"] == 0.
        assert diagnostics["baseline_loss"]["n"] == 16
        assert diagnostics["own_tail"]["effective_tail_n"] == 8.
        assert diagnostics["own_tail"]["es_left"]["value"] == pytest.approx(2 / 128., abs=1e-14)
        assert diagnostics["own_tail"]["es_right"]["value"] == 0.
        assert diagnostics["co_loss"]["n"] == diagnostics["co_loss"]["frequency"]["value"] == 0
        for name in ("severity_left", "severity_right"):
            assert diagnostics["co_loss"][name] == dict(value=None, reason="BELOW_CONDITIONAL_SUPPORT",
                n=0, unit="decimal_return", status="INSUFFICIENT")
        tail = diagnostics["finite_quantile_coexceedance"]
        assert (tail["left_n"], tail["right_n"], tail["joint_n"]) == (8, 32, 8)
        assert tail["threshold_left"]["value"] == pytest.approx(-5 / 512., abs=1e-14)
        assert tail["threshold_right"]["value"] == 0. and tail["probability"]["value"] == 1.

        # These are caller-owned copies, including the nested cached fit and metrics.
        detached = result.to_dict()
        detached["analysis"]["allocator"]["fit"]["covariance"]["matrix"][0][0] = -999.
        detached["series"][0]["panel"]["metrics"]["total_return"]["reason"] = "CALLER_MUTATION"
        detached["limitations"].append("CALLER_MUTATION")
        record_copy = result.record.data
        record_copy["analysis"]["recipe"]["shrinkage"] = -1.
        for nonfinite in (math.nan, math.inf, -math.inf):
            detached["analysis"]["allocator"]["fit"]["covariance"]["matrix"][0][0] = nonfinite
            with pytest.raises(ValueError):
                Record.of(detached)
        assert result.to_json() == payload and result.identity == identity
        assert result.to_dict() == data == result.record.data
        cold = "zero_cold" if label.startswith("zero") else "half_cold"
        assert case["results"][cold].to_json() == payload
    for control in case["state"]["metric_controls"]:
        item = control["output"]
        _assert_metric_record(item)
        assert Record.of(item).data == _strict_load(json.dumps(item, allow_nan=False))
        expected_reason = {"finite": None, "none": "VALUE_UNAVAILABLE", "nan": "NONFINITE_RESULT",
                           "positive_infinity": "NONFINITE_RESULT", "negative_infinity": "NONFINITE_RESULT",
                           "withheld": "WITHHELD"}[control["input"]]
        assert item["reason"] == expected_reason
    for name in ("prefix", "full", "returns"):
        assert case["state"]["custody_after"][name] == case["state"]["inputs"][name]
    for run, values in case["returns"].items():
        assert not values.flags.writeable
        np.testing.assert_array_equal(values, case["state"]["inputs"]["returns"][run])


def test_api36_same_owner_shrinkage_invalidates_only_fitted_cache(literal_cache_case):
    case, denominator = literal_cache_case, 31 * 128**2
    state, results, training = case["state"], case["results"], case["training"]
    assert state["actual_fit_research_calls"] == len(state["fits"]) == 4
    assert state["denied_dispatches"] == []
    assert [r.identity for r in case["recipes"]] == list(RECIPE_IDENTITIES)
    left, right = (asdict(recipe) for recipe in case["recipes"])
    assert left.pop("shrinkage") == 0. and right.pop("shrinkage") == .5
    assert left == right and left["factor_runs"] == ()
    assert training.record.data["status"] == "QUALIFIED_LEVEL_R"
    assert training.record.data["plan"]["asof_ns"] == CUTOFF * DAY
    assert case["training_owner"].work["normalizations"] == 2
    for bundle in case["prefix"]:
        manifest = bundle.manifest.record.data
        assert manifest["status"] == "SEALED_PREFIX"
        assert all(manifest["clock"][key] == CUTOFF * DAY
                   for key in ("end_ns", "available_at_ns", "watermark_ns"))
        assert all(row["time_ns"] <= CUTOFF * DAY and row["available_at_ns"] <= CUTOFF * DAY
                   for row in bundle.record.data["tables"]["economic_path"])
    prior = {s["manifest"]["key"]["run_id"]: s for s in training.record.data["series"]}
    intervals = [[i * DAY, (i + 1) * DAY] for i in range(CUTOFF)]
    for run, series in prior.items():
        rows = series["panel"]["rows"][1:]
        assert [[r["period_start_ns"], r["period_end_ns"]] for r in rows] == intervals
        assert all(not r["reasons"] and r["data_role"] == "strict_OOS"
                   and r["available_at_ns"] <= CUTOFF * DAY for r in rows)
        np.testing.assert_allclose([r["simple_net_return"] for r in rows],
                                   case["returns"][run][:CUTOFF], rtol=0., atol=1e-14)

    fits = []
    for index, observed in enumerate(state["fits"]):
        recipe = case["recipes"][index // 2]
        keys = case["runs"] if index % 2 == 0 else case["runs"][:1]
        train_keys = case["training_runs"] if index % 2 == 0 else case["training_runs"][:1]
        fit = _strict_load(observed["payload"])
        fits.append(fit)
        assert observed["disposition"] == "RETURNED"
        assert observed["label"] == ("zero_cold" if index < 2 else "half_cold")
        assert observed["training"] == training.identity
        assert observed["recipe_identity"] == fit["recipe_id"] == recipe.identity
        assert observed["identity"] == Record.of(fit).identity
        assert fit["status"] == "FITTED_TRAIN_ONLY"
        assert fit["snapshot_id"] == training.record.data["snapshot_id"]
        assert fit["interval"] == [0, CUTOFF * DAY] and fit["intervals"] == intervals
        assert fit["observations"] == 32 and fit["fit_available_at_ns"] == CUTOFF * DAY
        assert fit["run_keys"] == observed["runs"] == [asdict(k) for k in keys]
        assert fit["train_run_keys"] == [asdict(k) for k in train_keys]
        assert fit["selection"] == "NO_EVALUATION_OUTCOMES_CONSUMED"
        covariance = fit["covariance"]
        assert covariance["estimator"] == "sample_ddof1_shrink_diagonal_v1"
        assert covariance["observations"] == 32 and covariance["shrinkage"] == recipe.shrinkage
        # Fixed rational oracle, independent of production covariance/alignment code.
        offdiag = 64 * (1 - recipe.shrinkage)
        expected = (np.array([[80., offdiag], [offdiag, 80.]]) / denominator
                    if len(keys) == 2 else np.array([[80.]]) / denominator)
        np.testing.assert_allclose(covariance["matrix"], expected, rtol=2e-12, atol=2e-18)
        np.testing.assert_allclose(fit["weights"]["weights"], [.5, .5] if len(keys) == 2 else [1.],
                                   rtol=2e-12, atol=1e-14)
        assert fit["weights"]["cash_weight"] == pytest.approx(0., abs=1e-14)
    assert len({fit["identity"] for fit in state["fits"]}) == 4
    zero_matrix, half_matrix = (np.asarray(fits[i]["covariance"]["matrix"]) for i in (0, 2))
    np.testing.assert_array_equal(np.diag(zero_matrix), np.diag(half_matrix))
    assert zero_matrix[0, 1] != 0.
    np.testing.assert_array_equal(half_matrix[[0, 1], [1, 0]], .5 * zero_matrix[[0, 1], [1, 0]])
    assert fits[1]["covariance"]["matrix"] == fits[3]["covariance"]["matrix"]
    stable = ("snapshot_id", "fit_available_at_ns", "interval", "intervals", "run_keys",
              "train_run_keys", "observations", "selection", "weights")
    for before, after in ((fits[0], fits[2]), (fits[1], fits[3])):
        assert {k: before[k] for k in stable} == {k: after[k] for k in stable}

    for index, request in enumerate(state["requests"]):
        warm = index % 2 == 1
        before, after = request["before"]["evaluation"], request["after"]["evaluation"]
        assert request["fits_after"] - request["fits_before"] == (0 if warm else 2)
        assert after["normalizations"] - before["normalizations"] == (2 if index == 0 else 0)
        assert after.get("cache_hits", 0) - before.get("cache_hits", 0) == (2 if index == 2 else 0)
        assert after.get("analysis_runs", 0) - before.get("analysis_runs", 0) == (0 if warm else 1)
        assert after.get("analysis_cache_hits", 0) - before.get("analysis_cache_hits", 0) == int(warm)
        data = results[request["label"]].record.data
        analysis = data["analysis"]
        assert data["plan"]["purpose"] == "POSITIONING"
        assert analysis["contribution"] == dict(status="NOT_REQUESTED", surface=[])
        assert analysis["support"]["joint_observations"] == 32
        assert analysis["support"]["complete_calendar"] is True
        assert analysis["recipe"]["factor_runs"] == []
        allocator = analysis["allocator"]
        fit_index = 0 if index < 2 else 2
        assert allocator["fit"] == fits[fit_index]
        assert allocator["same_allocator_without_candidate"]["fit"] == fits[fit_index + 1]
        expected_variance = (72 if index < 2 else 56) / denominator
        assert allocator["risk"]["variance"] == pytest.approx(expected_variance, rel=2e-12)
        assert allocator["size_selection"].startswith("NO_EVALUATION_WINNER_SELECTION;")
        if warm:
            cold = state["requests"][index - 1]["label"]
            assert results[cold].to_json() == results[request["label"]].to_json()
            assert results[cold].identity == results[request["label"]].identity
    assert results["zero_cold"].identity != results["half_cold"].identity
    assert results["zero_cold"].record.data["snapshot_id"] == results["half_cold"].record.data["snapshot_id"]
    assert case["owner"].work["normalizations"] == case["owner"].work["analysis_runs"] == 2
    assert case["owner"].work["analysis_cache_hits"] == 2
    for service in (case["training_owner"], case["owner"]):
        assert service.work["financial_replays"] == service.work["cache_evictions"] == 0
        assert 0 < service.retained_cache_bytes <= service.budget.cache_bytes
