"""Bounded native-account qualification, not public-alpha or study evidence.

The seven legacy mode/schedule cells use four attempts on 35 synthetic days.
Four sampler recipes use at most 16 attempts per study, including an explicit
zero-income control. Declared receivable/interest facts are not trades; only
the existing native owner produces accounts and the daily financial scorer.
"""

from dataclasses import replace
import random
from types import SimpleNamespace

import numpy as np
import optuna
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends import financial_wfo_runtime, financial_wfo_scorer
from quantbt.backends.financial_wfo_scorer import (
    FinancialWfoEndpointScorerV1,
    FinancialWfoMeasurementError,
)
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_wfo import FinancialWfoExecutionV1
from quantbt.core.wfo_contracts import strategy_fingerprint
from quantbt.metrics.financial_wfo import METRIC_IDENTITY, FinancialWfoStatus
from quantbt.optimization import NormalizedSearchSpace, SamplerConfig
from quantbt.optimization.samplers import build_sampler
from quantbt.walkforward import _derive_fold_seed
from quantbt.wfo_execution import execute_window

from . import test_public_runtime as literal


DAY, HOUR = literal.DAY, literal.HOUR
MODE_CASES = (
    pytest.param("mode_1_decay", "global", id="mode1-global"),
    pytest.param("mode_1_decay", "per_fold_decay", id="mode1-decay"),
    pytest.param("mode_1_decay", "per_fold_causal", id="mode1-nested"),
    pytest.param("mode_3_flat_minima", "global", id="mode3-global"),
    pytest.param("mode_4_is_only_robust", "global", id="mode4-global"),
    pytest.param("mode_4_is_only_robust", "per_fold_causal", id="mode4-causal"),
    pytest.param("mode_5_full_robust", "global", id="mode5-retrospective"),
)
RECIPES = ("tpe_legacy", "tpe_multivariate_group", "cmaes", "sobol")
NUMERIC_SPACE = {
    "scale": {"kind": "float", "low": 0.0, "high": 2.0},
    "tilt": {"kind": "float", "low": 0.0, "high": 1.0},
    "fixture_tag": {"kind": "fixed", "value": 7},
}
ZERO_PARAMS = {"scale": 0.0, "tilt": 0.0, "fixture_tag": 7}


@pytest.fixture(autouse=True)
def preserve_fixture_state():
    python, numpy = random.getstate(), np.random.get_state()
    builds = list(literal.BUILDS)
    yield
    random.setstate(python)
    np.random.set_state(numpy)
    literal.BUILDS[:] = builds


@pytest.fixture
def native_evaluations(monkeypatch):
    calls = []
    original = financial_wfo_scorer.execute_window

    def observed(config, data, window, **kwargs):
        result = original(config, data, window, **kwargs)
        calls.append((window, result))
        return result

    monkeypatch.setattr(financial_wfo_scorer, "execute_window", observed)
    return calls


def _numeric_execution(value):
    # Reuse the literal native account/rules; coordinates specify counted facts,
    # not a synthetic equity path. Rounding is an explicit fixture input policy.
    unit_policies = tuple(replace(policy, params={"scale": 1}) for policy in value.policies)
    request = literal.build(replace(value, policies=unit_policies)).request
    operations = []
    for policy in value.policies:
        for at in policy.period.daily_grid:
            day = at // DAY % 5
            amount = int(round(100 * (
                (3, -2, 4, -1, 2)[day] * policy.params["scale"]
                + (1, -1, 0, 2, -2)[day] * policy.params["tilt"]
            )))
            if amount:
                operations.append(FinancialOperation(
                    len(operations) + 1, len(operations) + 1,
                    "accrue_receivable" if amount > 0 else "accrue_interest",
                    (0, 0, abs(amount)), at - HOUR, at - HOUR,
                ))
    return FinancialWfoExecutionV1(request=replace(request, operations=tuple(operations)))


def _endpoint(mode, schedule, *, sampler=None, trials=4, numeric=False,
              reuse=False, warm_start=False, options=None):
    builds = []
    owner = literal.provider()

    def prepare(value):
        builds.append(value)
        return _numeric_execution(value) if numeric else literal.build(value)

    owner = replace(owner, provider_id="qualification-numeric-v1" if numeric
                    else "qualification-literal-v1", build=prepare)

    class Bound(literal.LiteralStrategy):
        pass

    Bound.owner = owner
    frame = pd.DataFrame({"close": 100.0 + np.arange(35 * 24) % 7},
        index=pd.date_range("2021-01-01T01:00Z", periods=35 * 24, freq="h"))
    ranges = NUMERIC_SPACE if numeric else {"scale": (1, 3)}
    config = dict(is_subperiods=1, top_is_fraction=1.0, flat_min_samples=1,
        flat_eps=2.0, compact_trial_ledger=False, profile_walkforward=True,
        financial_retention="score", research_retention="full_trial_ledger")
    if mode == "mode_3_flat_minima":
        config["candidate_selection_metric"] = "is_plateau_robust"
    if mode == "mode_1_decay" and schedule == "per_fold_causal":
        config.update(inner_split_frequency="weekly", inner_window_mode="rolling",
            inner_train_window="7D", inner_min_folds=2)
    if sampler is not None:
        config["sampler_config"] = sampler
    if reuse:
        config["metadata"] = {"deterministic_is_shard_reuse": "no_rng_v1"}
    if warm_start:
        config["sampler_warm_start"] = (dict(params=ZERO_PARAMS,
            available_at="2020-12-31T00:00:00Z",
            space_identity=NormalizedSearchSpace(ranges).identity,
            strategy_identity=strategy_fingerprint(Bound)),)
    config.update(options or {})
    execution = QuantBTEndpoint.event_driven(input_mode="orders", profile="optimize",
        backend="rust", accounting_backend="native_currency_v1")
    endpoint = QuantBTEndpoint.walk_forward(Bound,
        split_mode=pd.Timestamp("2021-01-22T01:00Z"), split_frequency="weekly",
        window_mode="rolling", train_window="21D", target_mode="event_driven",
        execution_endpoint=execution, financial_wfo_provider=owner,
        optimization_mode=mode, optimization_schedule=schedule, optuna_trials=trials,
        optuna_early_stopping=None, random_seed=731, optimization_config=config)
    return SimpleNamespace(endpoint=endpoint, data=frame, ranges=ranges,
        owner=owner, builds=builds)


def _run(mode, schedule, **kwargs):
    run = _endpoint(mode, schedule, **kwargs)
    original = run.data.copy(deep=True)
    run.result = run.endpoint.backtest(data=run.data, param_ranges=run.ranges)
    pd.testing.assert_frame_equal(run.data, original, check_exact=True)
    return run


def _assert_daily(result, opening, closing):
    score = result.score
    assert score.status is FinancialWfoStatus.VALID
    assert score.metric_identity == METRIC_IDENTITY
    assert score.opening_at_ns == opening and score.opening_nav == 20_000.0
    np.testing.assert_array_equal(score.end_times_ns, np.arange(opening + DAY, closing + 1, DAY))
    assert score.sample_count == (closing - opening) // DAY
    nav = np.r_[score.opening_nav, score.nav]
    returns = np.diff(nav) / nav[:-1]
    np.testing.assert_allclose(score.returns, returns, rtol=0.0, atol=1e-15)
    assert score.raw_sharpe == pytest.approx(
        np.mean(returns) / np.std(returns, ddof=1) * np.sqrt(365), rel=1e-12, abs=1e-12)
    assert score.original_fill_count == result.native.order_execution.original_fill_count == 0
    report = result.full_report()
    assert report["raw_sharpe"] == score.raw_sharpe
    assert report["daily_observations"] == score.sample_count
    assert report["original_fill_count"] == 0


def _assert_same_account(actual, expected):
    assert actual.score.identity == expected.score.identity
    for name in ("nav", "unit_nav", "returns", "end_times_ns", "valid",
                 "physical_times_ns", "physical_nav", "physical_kinds", "physical_valid"):
        np.testing.assert_array_equal(getattr(actual.score, name), getattr(expected.score, name))
    for name in ("balance_keys", "balance_counts", "position_keys", "position_lots", "position_basis"):
        np.testing.assert_array_equal(getattr(actual.native, name), getattr(expected.native, name))
    assert actual.nav == expected.nav
    assert actual.full_report() == expected.full_report()


def _find_native(calls, params, start, end):
    matches = [(window, result) for window, result in calls
        if dict(window.params) == dict(params)
        and window.index[0] == start and window.index[-1] == end]
    assert matches, (params, start, end)
    return matches[0]


def _search_records(run):
    records = {}
    for record in run.endpoint.engine._research_full_trial_records:
        if not record.pruned and record.selection_metadata.get("stage") == "is_search":
            key = (record.selection_metadata.get("study_id", 0), record.trial_id)
            records.setdefault(key, record)
    return records


def _assert_original_scores_and_applied_params(run, calls, budget):
    engine, result = run.endpoint.engine, run.result
    wf = result.metadata["walk_forward"]
    search = _search_records(run)
    assert search
    for record in search.values():
        sharpes = []
        for metric in record.fold_metrics:
            window, original = _find_native(calls, record.params,
                metric["train_start"], metric["train_end"])
            _assert_daily(original, window.period.opening_at_ns, window.period.closing_at_ns)
            assert metric["is_sharpe_raw"] == original.score.raw_sharpe
            assert metric["is_sharpe"] == original.score.raw_sharpe
            assert metric["is_trade_penalty"] == 0.0 and np.isnan(metric["is_trade_count"])
            assert metric["financial_metric_identity"] == original.score.identity
            assert metric["financial_metric_status"] == "VALID"
            assert metric["original_fill_count"] == 0
            assert metric["activity_definition"] == "native_original_fill_count_v1"
            sharpes.append(original.score.raw_sharpe)
        assert record.objective == pytest.approx(np.mean(sharpes), rel=1e-12)
    config = engine.config
    for record in engine._research_full_candidate_records:
        if not record.fold_metrics or "oos_sharpe_raw" not in record.fold_metrics[0]:
            continue
        forward, decays = [], []
        for metric in record.fold_metrics:
            _, original_is = _find_native(calls, record.params,
                metric["train_start"], metric["train_end"])
            _, original_oos = _find_native(calls, record.params,
                metric["test_start"], metric["test_end"])
            assert metric["is_sharpe_raw"] == original_is.score.raw_sharpe
            assert metric["oos_sharpe_raw"] == original_oos.score.raw_sharpe
            assert np.isnan(metric["is_trade_count"]) and np.isnan(metric["oos_trade_count"])
            forward.append(original_oos.score.raw_sharpe)
            decays.append(original_is.score.raw_sharpe - original_oos.score.raw_sharpe)
        lam = config.decay_lambda if config.candidate_decay_lambda is None else config.candidate_decay_lambda
        gamma = config.decay_gamma if config.candidate_decay_gamma is None else config.candidate_decay_gamma
        expected = (np.mean(forward) - lam * (np.std(decays, ddof=1) if len(decays) > 1 else 0.0)
            - gamma * max(0.0, np.mean(decays)))
        assert record.objective == pytest.approx(expected, rel=1e-12, abs=1e-12)
    for study in wf["sampler_studies"]:
        assert study["attempts"] == study["requested_trials"] == budget
        assert sum(study["states"].values()) == budget
        for row in study["rows"]:
            if row["state"] == "COMPLETE":
                record = search[study["study_id"], row["trial_id"]]
                assert row["effective_params"] == record.params
                assert row["objective"] == [record.objective]
            else:
                assert row["state"] == "PRUNED" and row["objective"] is None
        bridge = engine._sampler_bridges[study["study_id"]]
        expected = []
        for row in study["rows"]:
            expected.extend((("ask", row["trial_id"]),
                ("tell", row["trial_id"], row["state"])))
        assert [tuple(event[:3]) for event in bridge.observed.events] == expected

    output = result.metadata["walk_forward_result"].oos_output
    applied = wf["params_by_fold"] or {fold.fold_id: wf["params"]
        for fold in result.metadata["walk_forward_result"].folds}
    assert [dict(part.params) for part in output.parts] == [applied[key] for key in sorted(applied)]
    for row in wf["fold_selection_table"].itertuples():
        assert row.selected_params == applied[row.fold_id]
        _, original = _find_native(calls, row.selected_params, row.test_start, row.test_end)
        assert row.candidate_oos_metric == original.score.raw_sharpe
    finals = [value for value in run.builds if value.account_role == "continuous_deployment"]
    assert len(finals) == 1
    assert [dict(policy.params) for policy in finals[0].policies] == [dict(p.params) for p in output.parts]
    _assert_daily(result, finals[0].period.opening_at_ns, finals[0].period.closing_at_ns)
    replay = execute_window(run.endpoint.config.wfo_execution_config, run.data, output)
    _assert_same_account(result, replay)

    best = wf["best_trial"]
    metric = best["fold_metrics"][0]
    window, original = _find_native(calls, best["params"], metric["train_start"], metric["train_end"])
    replay = execute_window(run.endpoint.config.wfo_execution_config, run.data, window)
    _assert_same_account(original, replay)
    if "oos_sharpe_raw" in metric:
        window, original = _find_native(calls, best["params"], metric["test_start"], metric["test_end"])
        replay = execute_window(run.endpoint.config.wfo_execution_config, run.data, window)
        _assert_same_account(original, replay)
        assert metric["oos_sharpe_raw"] == replay.score.raw_sharpe


@pytest.mark.parametrize("mode,schedule", MODE_CASES)
def test_financial_mode_schedule_matrix_original_accounts(mode, schedule, native_evaluations):
    run = _run(mode, schedule, sampler=SamplerConfig(name="tpe_legacy"))
    _assert_original_scores_and_applied_params(run, native_evaluations, 4)
    wf = run.result.metadata["walk_forward"]
    folds = run.result.metadata["walk_forward_result"].folds
    assert wf["optimization_mode"] == mode and wf["optimization_schedule"] == schedule
    assert "meta_selection" not in wf and "mode5_diagnostics_first" not in wf
    assert wf["full_sample_used_for_selection"] is (mode == "mode_5_full_robust")
    assert len(folds) == (1 if mode == "mode_5_full_robust" else 2)
    assert len(wf["sampler_studies"]) == (1 if schedule == "global" else 2)
    best = wf["best_trial"]
    assert best["params"] == wf["params"]
    assert best["selection_metadata"]["selected_by"] == {
        "mode_1_decay": "robust_decay", "mode_3_flat_minima": "is_plateau_robust",
        "mode_4_is_only_robust": "is_only_robust", "mode_5_full_robust": "full_robust",
    }[mode]
    if mode == "mode_1_decay":
        candidates = run.endpoint.engine._research_full_candidate_records
        if schedule == "global":
            assert best["objective"] == max(record.objective for record in candidates)
        else:
            for row in wf["fold_selection_table"].itertuples():
                eligible = [record for record in candidates
                    if record.selection_metadata["study_id"] == row.study_id]
                winner = max(eligible, key=lambda record: record.objective)
                assert row.selected_trial_id == winner.trial_id
                assert row.selected_params == winner.params
    for study in wf["sampler_studies"]:
        assert study["stage"] == "is_search"
        assert study["seed"] == (731 if schedule == "global"
            else _derive_fold_seed(731, study["study_id"]))
    if schedule == "per_fold_causal":
        nested = mode == "mode_1_decay"
        assert wf["oos_used_for_selection"] is False
        assert wf["validation_claim"] == ("strict_nested_fold_local_retraining"
            if nested else "strict_fold_local_retraining")
        assert not wf["fold_selection_table"].outer_oos_used_for_selection.any()
        if nested:
            inner = wf["inner_fold_table"]
            assert len(inner) == 4 and (inner.inner_test_end <= inner.outer_train_end).all()
    elif schedule == "per_fold_decay":
        assert wf["oos_used_for_selection"] is True
        assert wf["validation_claim"] == "selection_adjusted_oos"
    else:
        assert wf["chronological_validation_claim"] == "not_causal_multi_fold_global_calibration"
        assert wf["oos_used_for_selection"] is (mode == "mode_1_decay")
    if mode == "mode_5_full_robust":
        assert wf["validation_claim"] == "none_full_sample_calibration"
        assert folds[0].train_index.equals(folds[0].test_index)
        assert run.result.score.sample_count == 35


def _sampler(recipe):
    return SamplerConfig(name=recipe, constraint_mode="post_filter",
        kwargs={"popsize": 4} if recipe == "cmaes" else {})


def _assert_factory_trajectory(run, study):
    config = run.endpoint.config.walkforward_config
    replay = optuna.create_study(direction="maximize", sampler=build_sampler(
        config.sampler_config, seed=study["seed"], search_space=run.ranges, objective_count=1))
    replay.enqueue_trial({key: value for key, value in ZERO_PARAMS.items() if key != "fixture_tag"})
    space = NormalizedSearchSpace(run.ranges)
    for row in study["rows"]:
        trial = replay.ask()
        assert space.suggest(trial) == row["effective_params"]
        if row["state"] == "PRUNED":
            replay.tell(trial, state=optuna.trial.TrialState.PRUNED)
        else:
            replay.tell(trial, row["objective"][0])


@pytest.mark.parametrize("recipe", RECIPES)
def test_financial_four_samplers_bind_native_objectives_after_startup(recipe, native_evaluations):
    config = _sampler(recipe)
    before = config.metadata()
    first = _run("mode_4_is_only_robust", "per_fold_causal", sampler=config,
        trials=16, numeric=True, warm_start=True,
        options={"metadata": {"financial_undefined_is_policy": "prune_undefined_v1"}})
    calls = list(native_evaluations)
    _assert_original_scores_and_applied_params(first, calls, 16)
    second = _run("mode_4_is_only_robust", "per_fold_causal", sampler=config,
        trials=16, numeric=True, warm_start=True,
        options={"metadata": {"financial_undefined_is_policy": "prune_undefined_v1"}})
    assert config.metadata() == before
    _assert_same_account(first.result, second.result)
    left, right = (run.result.metadata["walk_forward"] for run in (first, second))
    assert left["params_by_fold"] == right["params_by_fold"]
    pd.testing.assert_frame_equal(left["trial_table"], right["trial_table"])
    for study, other in zip(left["sampler_studies"], right["sampler_studies"], strict=True):
        for key in ("rows", "states", "ask_tell_digest", "seed", "kwargs", "space_identity"):
            assert study[key] == other[key]
        assert study["recipe"] == recipe
        assert study["sampler_class"] == {"cmaes": "CmaEsSampler", "sobol": "QMCSampler"}.get(recipe, "TPESampler")
        assert study["mixed_space_policy"] == "reject" and study["conditional_branches"] == {}
        assert study["constraint_mode"] == "post_filter"
        assert study["warm_start_attempts"] == 1 and study["states"]["COMPLETE"] >= 11
        assert study["rows"][0]["state"] == "PRUNED"
        assert study["rows"][0]["effective_params"] == ZERO_PARAMS
        if recipe.startswith("tpe"):
            assert study["startup_policy"] == 10
            assert any(row["trial_id"] >= 10 and row["state"] == "COMPLETE" for row in study["rows"])
        if recipe != "tpe_legacy":
            assert study["relative_proposal_trials"] > 0
            assert any(set(row["relative_dimensions"]) == {"scale", "tilt"}
                and row["state"] == "COMPLETE" for row in study["rows"])
        if recipe in {"cmaes", "sobol"}:
            assert study["joint_numeric_candidates"] == ["scale", "tilt"]
        if recipe == "cmaes":
            assert study["kwargs"]["popsize"] == 4
        if recipe == "sobol":
            assert study["kwargs"]["scramble"] is True
            assert study["qmc_dimension_order"] == ["scale", "tilt"]
            assert study["qmc_sequence_position"] == sum(bool(row["relative_dimensions"]) for row in study["rows"])
        _assert_factory_trajectory(first, study)
    rejected = [record for record in first.endpoint.engine._research_full_trial_records
        if record.pruned and "financial_undefined_measurement" in record.selection_metadata]
    assert len(rejected) == 2
    for record in rejected:
        evidence = record.selection_metadata["financial_undefined_measurement"]
        original = next(result for _window, result in calls if result.score.identity == evidence["score_identity"])
        assert original.score.status is FinancialWfoStatus.ZERO_VARIANCE
        assert evidence["raw_sharpe"] is None and evidence["returns"] == original.score.returns.tolist()
        assert original.score.original_fill_count == evidence["original_fill_count"] == 0


@pytest.mark.parametrize("recipe", RECIPES)
def test_financial_sampler_native_undefined_is_fatal_by_default(recipe, native_evaluations, monkeypatch):
    studies = []
    create = optuna.create_study

    def observed(*args, **kwargs):
        study = create(*args, **kwargs)
        studies.append(study)
        return study

    monkeypatch.setattr(optuna, "create_study", observed)
    run = _endpoint("mode_4_is_only_robust", "per_fold_causal", sampler=_sampler(recipe),
        trials=2, numeric=True, warm_start=True)
    with pytest.raises(FinancialWfoMeasurementError) as raised:
        run.endpoint.backtest(data=run.data, param_ranges=run.ranges)
    assert raised.value.score.status is FinancialWfoStatus.ZERO_VARIANCE
    assert native_evaluations and raised.value.score is native_evaluations[0][1].score
    assert len(studies) == 1 and len(studies[0].trials) == 1
    assert studies[0].trials[0].state is optuna.trial.TrialState.FAIL
    assert studies[0].trials[0].value is None
    assert not any(value.account_role == "continuous_deployment" for value in run.builds)


@pytest.mark.parametrize("mode,schedule", [
    ("mode_4_is_only_robust", "per_fold_causal"), ("mode_5_full_robust", "global"),
])
def test_native_full_is_reuse_preserves_logical_work_and_accounts(mode, schedule, native_evaluations):
    runs, counts = [], []
    python, numpy = random.getstate(), np.random.get_state()
    for reuse in (False, True):
        before = len(native_evaluations)
        run = _run(mode, schedule, sampler=SamplerConfig(name="tpe_legacy"), reuse=reuse)
        counts.append(len(native_evaluations) - before)
        runs.append(run)
        assert random.getstate() == python
        np.testing.assert_equal(np.random.get_state(), numpy)
    off, on = runs
    logical_is = sum(len(record.fold_metrics) for record in _search_records(off).values())
    assert logical_is > 0 and counts[0] - counts[1] == logical_is
    assert off.endpoint.engine.scorer.deterministic_is_shard_reuse_contract() is None
    assert on.endpoint.engine.scorer.deterministic_is_shard_reuse_contract() == {
        "schema": "deterministic-is-shard-reuse-v1", "no_rng": True}
    assert off.endpoint.engine._performance_profile["score_calls"] == on.endpoint.engine._performance_profile["score_calls"]
    left, right = (run.result.metadata["walk_forward"] for run in runs)
    assert left["prepared_scoring_cache"]["financial_delegate_calls"] == counts[0]
    assert right["prepared_scoring_cache"]["financial_delegate_calls"] == counts[1]
    for table in ("trial_table", "candidate_table", "fold_selection_table"):
        pd.testing.assert_frame_equal(left[table], right[table])
    assert left["params"] == right["params"] and left["params_by_fold"] == right["params_by_fold"]
    for a, b in zip(left["sampler_studies"], right["sampler_studies"], strict=True):
        assert a["rows"] == b["rows"] and a["ask_tell_digest"] == b["ask_tell_digest"]
    for key, record in _search_records(off).items():
        other = _search_records(on)[key]
        pd.testing.assert_frame_equal(pd.DataFrame(record.fold_metrics), pd.DataFrame(other.fold_metrics))
    _assert_same_account(off.result, on.result)


def _forbid_work(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("unsupported financial contract reached strategy, search or native execution")

    monkeypatch.setattr(optuna, "create_study", forbidden)
    monkeypatch.setattr(literal.LiteralStrategy, "build_signal", forbidden)
    monkeypatch.setattr(financial_wfo_scorer, "execute_window", forbidden)
    monkeypatch.setattr(financial_wfo_runtime, "execute_financial_wfo_account", forbidden)


@pytest.mark.parametrize("backend,message", [
    ("endpoint", "mode_2_sbb requires scoring_backend='proxy'"),
    ("proxy", "execution WFO cannot use position/proxy scoring"),
])
def test_financial_mode2_rejects_before_strategy_search_or_native(backend, message, monkeypatch):
    _forbid_work(monkeypatch)
    with pytest.raises((ValueError, NotImplementedError), match=message):
        _endpoint("mode_2_sbb", "global", options={"scoring_backend": backend})


@pytest.mark.parametrize("meta", ["shadow", "active"])
def test_financial_nested_mode1_meta_remains_unsupported(meta, monkeypatch):
    _forbid_work(monkeypatch)
    with pytest.raises(ValueError, match="META_METHODOLOGY_UNSUPPORTED"):
        _endpoint("mode_1_decay", "per_fold_causal", options={"meta_selection": {"mode": meta}})


def test_financial_diagnostics_first_mode5_has_no_metric_projection(monkeypatch):
    """Scorer capability/plan guard only, not a fabricated sealed Mode5 study."""
    _forbid_work(monkeypatch)
    run = _endpoint("mode_5_full_robust", "global")
    config = run.endpoint.config.walkforward_config
    assert config.mode5_calibration is None
    with pytest.raises(TypeError, match="sealed Mode5Calibration"):
        replace(config, mode5_calibration=object())
    # Isolate the existing scorer guard without inventing a compatible dossier
    # or claiming that its financial calibration binding has been qualified.
    policy = SimpleNamespace(scoring_trading_days=365, min_trades_per_year=None,
        mode5_calibration=object())
    scorer = FinancialWfoEndpointScorerV1(config=run.endpoint.config, wf_config=policy)
    assert scorer.mode5_metric_policy is None
    with pytest.raises(NotImplementedError, match="diagnostics-first Mode5 metric projection"):
        scorer.validate_walkforward_plan(run.data.index, ())
    assert not run.builds


@pytest.mark.parametrize("recipe,space", [
    ("cmaes", {**NUMERIC_SPACE, "category": ["a", "b"]}),
    ("sobol", {**NUMERIC_SPACE, "enabled": {"kind": "boolean"},
        "extra": {"kind": "float", "low": 0.0, "high": 1.0,
                  "active_if": {"enabled": True}}}),
])
def test_financial_sampler_unsupported_geometry_fails_before_work(recipe, space, monkeypatch):
    run = _endpoint("mode_4_is_only_robust", "per_fold_causal", sampler=_sampler(recipe), numeric=True)
    _forbid_work(monkeypatch)
    with pytest.raises(ValueError, match="CMA-ES requires|Sobol V1 requires"):
        run.endpoint.backtest(data=run.data, param_ranges=space)
    assert not run.builds
