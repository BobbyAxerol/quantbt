"""Undefined selected OOS retention with original typed evidence; no execution."""
from dataclasses import replace
import json
import random
from types import MappingProxyType, SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.backends import financial_wfo_scorer as scorer_module
from quantbt.backends.financial_wfo_policy import preserved_oos_evidence
from quantbt.backends.financial_wfo_scorer import (
    FinancialWfoEndpointScorerV1,
    FinancialWfoMeasurementError,
)
from quantbt.metrics.financial_wfo import FinancialWfoStatus as Status
from quantbt.optimization.meta_selection.common import MetaRecordError
from quantbt.optimization.meta_selection.descriptors import DescriptorSchema
from quantbt.optimization.meta_selection.financial_metrics import FinancialMetricAdapterV1
from quantbt.optimization.meta_selection.records import OutcomeStatus
from quantbt.optimization.meta_selection.runtime import PublicMetaRuntime
from quantbt.walkforward import WalkForwardEngine, WalkForwardFold, _config_hash, _trial_table

from .test_undefined_policy import ECONOMICS, HOUR, config, delegate, measured, ordered, setup


KEY, POLICY = "financial_undefined_oos_policy", "preserve_undefined_v1"
CONTEXT = "post-selection outer OOS realization"
MODES = ("mode_1_decay", "mode_4_is_only_robust")
FIELDS = ("financial_metric_status", "financial_metric_reason",
          "financial_undefined_oos_measurement")
UNDEFINED = (Status.ZERO_VARIANCE, Status.INSUFFICIENT)


@pytest.fixture(autouse=True)
def preserve_rng():
    python, numpy = random.getstate(), np.random.get_state()
    yield
    random.setstate(python)
    np.random.set_state(numpy)


def _config(metadata=None, *, mode="mode_4_is_only_robust", **changes):
    values = dict(optimization_mode=mode)
    if mode == "mode_1_decay":
        values.update(candidate_selection_metric="robust_decay",
            inner_split_frequency="single", inner_window_mode="expanding",
            inner_train_window="2D", inner_min_folds=1)
    values.update(changes)
    return config(metadata, **values)


def _payload(engine, data, fold, *, status=Status.ZERO_VARIANCE, context=CONTEXT):
    # Insufficient support is one complete day, not a missing second NAV close.
    index = fold.test_index[:24] if status is Status.INSUFFICIENT else fold.test_index
    params = {"x": 2}
    output = engine.strategy(data, params, fold.train_index, index, fold)
    return dict(data=data, output=output, index=index, fold=fold, params=params,
        context=context, trading_days=365)


def _install_result(monkeypatch, result):
    monkeypatch.setattr(scorer_module, "execute_window", lambda *args, **kwargs: result)


def _assert_evidence(evidence, score, fold_id):
    assert evidence["schema"] == "financial-wfo-undefined-oos-v1"
    assert evidence["status"] == score.status.value
    assert evidence["reason"] == score.reason and evidence["raw_sharpe"] is None
    assert evidence["outcome_status"] == (
        "NO_VARIANCE" if score.status is Status.ZERO_VARIANCE else "INSUFFICIENT_SAMPLE")
    assert evidence["score_identity"] == score.identity
    assert evidence["source_identity"] == score.source_identity
    assert evidence["metric_identity"] == score.metric_identity
    assert evidence["context"] == CONTEXT and evidence["fold_id"] == fold_id
    assert evidence["opening_at_ns"] == score.opening_at_ns
    assert evidence["opening_nav"] == score.opening_nav
    assert evidence["sample_count"] == score.sample_count
    assert evidence["original_fill_count"] == score.original_fill_count
    assert evidence["physical_observation_count"] == len(score.physical_times_ns)
    for field in ("end_times_ns", "nav", "unit_nav", "returns", "valid"):
        assert evidence[field] == getattr(score, field).tolist()
    assert evidence["sample_status"] == [status.value for status in score.sample_status]
    assert evidence["sample_reasons"] == list(score.sample_reasons)
    assert json.loads(json.dumps(evidence, allow_nan=False)) == evidence


def _schedule_setup(metadata, mode, *, short_middle=True):
    engine, _, _ = setup(_config(metadata, mode=mode, optuna_trials=2))
    index = pd.date_range("1970-01-01T01:00Z", periods=240, freq="h")
    data = pd.DataFrame({"close": np.arange(len(index), dtype=float) + 100.}, index=index)
    boundaries = ((96, 144), (144, 168), (168, 216)) if short_middle else (
        (96, 144), (144, 192), (192, 240))
    folds = []
    for fold_id, (start, stop) in enumerate(boundaries):
        train, test = index[:start], index[start:stop]
        folds.append(WalkForwardFold(fold_id=fold_id, train_start=train[0], train_end=train[-1],
            test_start=test[0], test_end=test[-1], train_index=train, test_index=test))
    engine._meta_runtime = None
    return engine, data, folds


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("metadata", [{}, {KEY: "raise"}, {KEY: POLICY}])
def test_supported_policy_configs_require_no_execution(mode, metadata):
    engine, _, _ = setup(_config(metadata, mode=mode))
    assert type(engine.scorer) is FinancialWfoEndpointScorerV1
    assert engine.config.metadata.get(KEY, "raise") == metadata.get(KEY, "raise")


@pytest.mark.parametrize("value", [None, True, 1, [], {}, "", "preserve",
    "prune_undefined_v1", "PRESERVE_UNDEFINED_V1", POLICY + " "])
def test_policy_metadata_requires_an_exact_known_string(value):
    with pytest.raises(ValueError, match=KEY):
        _config({KEY: value})


@pytest.mark.parametrize("changes", [
    dict(scoring_backend="proxy"),
    dict(target_mode="signal_notional"),
    dict(target_mode="pct_equity"),
    dict(target_mode="order_commands"),
    dict(target_mode="intrabar"),
    dict(optimization_schedule="global"),
    dict(optimization_mode="mode_1_decay", optimization_schedule="per_fold_decay",
         candidate_selection_metric="robust_decay"),
    dict(optimization_mode="mode_2_sbb", optimization_schedule="global", scoring_backend="proxy"),
    dict(optimization_mode="mode_3_flat_minima", optimization_schedule="global"),
    dict(optimization_mode="mode_5_full_robust", optimization_schedule="global",
         candidate_selection_metric="full_robust"),
    dict(optimization_mode="none", optimization_schedule="global", optuna_trials=0),
])
def test_policy_rejects_other_routes_modes_schedules_and_nonsearch(changes):
    with pytest.raises(NotImplementedError, match="financial"):
        _config({KEY: POLICY}, **changes)


@pytest.mark.parametrize("kind", ["callback", "wrapper", "subclass", "route_lookalike"])
def test_policy_requires_the_exact_original_financial_scorer(kind):
    engine, _, _ = setup(_config())
    if kind == "subclass":
        class DerivedScorer(FinancialWfoEndpointScorerV1):
            pass
        scorer = object.__new__(DerivedScorer)
    elif kind == "route_lookalike":
        scorer = SimpleNamespace(meta_route_id=engine.scorer.meta_route_id)
    elif kind == "wrapper":
        scorer = lambda **kwargs: engine.scorer(**kwargs)
    else:
        scorer = lambda **kwargs: {}
    with pytest.raises(NotImplementedError, match="FinancialWfoEndpointScorerV1"):
        WalkForwardEngine(engine.strategy, _config({KEY: POLICY}), scorer)


@pytest.mark.parametrize("metadata", [{}, {KEY: "raise"}])
@pytest.mark.parametrize("status", UNDEFINED)
def test_default_and_explicit_raise_preserve_the_original_typed_error(monkeypatch, metadata, status):
    calls = delegate(monkeypatch, lambda window: status)
    engine, data, folds = setup(_config(metadata))
    with pytest.raises(FinancialWfoMeasurementError) as raised:
        engine.scorer(**_payload(engine, data, folds[0], status=status))
    assert raised.value.score is calls[0][1].score
    assert raised.value.score.status is status and raised.value.score.raw_sharpe is None
    assert raised.value.context == CONTEXT and raised.value.fold_id == folds[0].fold_id


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("meta", [False, True])
@pytest.mark.parametrize("status", UNDEFINED)
def test_exact_outer_oos_context_retains_the_complete_original_daily_evidence(
        monkeypatch, mode, meta, status):
    calls = delegate(monkeypatch, lambda window: status, fills=7)
    engine, data, folds = setup(_config({KEY: POLICY}, mode=mode), meta=meta)
    row = engine.scorer(**_payload(engine, data, folds[0], status=status))
    score = calls[0][1].score
    assert np.isnan(row["sharpe"]) and score.raw_sharpe is None
    assert row["financial_metric_status"] == status.value
    assert row["financial_metric_reason"] == score.reason
    assert row["financial_metric_identity"] == score.identity
    assert row["original_fill_count"] == 7
    _assert_evidence(row["financial_undefined_oos_measurement"], score, folds[0].fold_id)
    if meta:
        observation = row["meta_observation"]
        assert observation["status"] == (
            "NO_VARIANCE" if status is Status.ZERO_VARIANCE else "INSUFFICIENT_SAMPLE")
        assert observation["raw_sharpe"] is None and observation["sample_std"] is None
    else:
        assert "meta_observation" not in row


@pytest.mark.parametrize("status", UNDEFINED)
@pytest.mark.parametrize("context", [None, "out-of-sample", "forward candidate evaluation",
    "anti-leakage in-sample search", "is-only robustness subperiod 0",
    "post-selection outer OOS realization ", " post-selection outer OOS realization",
    "Post-selection outer OOS realization", "post-selection outer OOS realization extra"])
def test_retention_is_not_available_in_any_other_scoring_context(monkeypatch, status, context):
    calls = delegate(monkeypatch, lambda window: status)
    engine, data, folds = setup(_config({KEY: POLICY}))
    with pytest.raises(FinancialWfoMeasurementError) as raised:
        engine.scorer(**_payload(engine, data, folds[0], status=status, context=context))
    assert raised.value.score is calls[0][1].score and raised.value.context == context


@pytest.mark.parametrize("status", [Status.INVALID, Status.CENSORED, Status.BANKRUPT,
    Status.UNSUPPORTED_WITH_ATTACHED_FLOW_FEES])
def test_adverse_or_invalid_overall_status_is_still_fatal(monkeypatch, status):
    calls = delegate(monkeypatch, lambda window: status)
    engine, data, folds = setup(_config({KEY: POLICY}))
    with pytest.raises(FinancialWfoMeasurementError) as raised:
        engine.scorer(**_payload(engine, data, folds[0]))
    assert raised.value.score is calls[0][1].score and raised.value.score.status is status


@pytest.mark.parametrize("status", UNDEFINED)
@pytest.mark.parametrize("fault", [Status.INVALID, Status.CENSORED, Status.BANKRUPT,
    Status.INSUFFICIENT, Status.ZERO_VARIANCE, Status.UNSUPPORTED_WITH_ATTACHED_FLOW_FEES])
def test_sample_status_faults_are_not_excused_by_an_undefined_overall_status(monkeypatch, status, fault):
    engine, data, folds = setup(_config({KEY: POLICY}))
    payload = _payload(engine, data, folds[0], status=status)
    result = measured(payload["output"], status)
    score = replace(result.score, sample_status=(fault, *result.score.sample_status[1:]),
        sample_reasons=("fault in original daily sample", *result.score.sample_reasons[1:]))
    _install_result(monkeypatch, replace(result, score=score))
    with pytest.raises(FinancialWfoMeasurementError) as raised:
        engine.scorer(**payload)
    assert raised.value.score is score


@pytest.mark.parametrize("status", UNDEFINED)
@pytest.mark.parametrize("fault", ["missing_opening", "zero_opening", "negative_opening",
    "bankruptcy_clock", "daily_nav_zero", "daily_nav_negative", "daily_nav_nan",
    "unit_nav_zero", "unit_nav_negative", "unit_nav_inf", "physical_nav_zero",
    "physical_nav_negative", "physical_nav_nan", "physical_invalid", "invalid_return"])
def test_undefined_retention_requires_positive_finite_nav_and_valid_physical_samples(
        monkeypatch, status, fault):
    engine, data, folds = setup(_config({KEY: POLICY}), meta=False)
    payload = _payload(engine, data, folds[0], status=status)
    result = measured(payload["output"], status)
    changes = {}
    if fault.endswith("opening"):
        changes["opening_nav"] = {"missing_opening": None, "zero_opening": 0.,
            "negative_opening": -1.}[fault]
    elif fault == "bankruptcy_clock":
        changes["bankruptcy_at_ns"] = int(result.score.physical_times_ns[0])
    elif fault == "physical_invalid":
        changes["physical_valid"] = np.zeros_like(result.score.physical_valid)
    elif fault == "invalid_return":
        changes.update(returns=np.full_like(result.score.returns, np.nan),
            valid=np.zeros_like(result.score.valid))
    else:
        field, value = {
            "daily_nav_zero": ("nav", 0.), "daily_nav_negative": ("nav", -1.),
            "daily_nav_nan": ("nav", np.nan), "unit_nav_zero": ("unit_nav", 0.),
            "unit_nav_negative": ("unit_nav", -1.), "unit_nav_inf": ("unit_nav", np.inf),
            "physical_nav_zero": ("physical_nav", 0.),
            "physical_nav_negative": ("physical_nav", -1.),
            "physical_nav_nan": ("physical_nav", np.nan),
        }[fault]
        values = getattr(result.score, field).copy()
        values[0] = value
        changes[field] = values
    score = replace(result.score, **changes)
    _install_result(monkeypatch, replace(result, score=score))
    with pytest.raises(FinancialWfoMeasurementError) as raised:
        engine.scorer(**payload)
    assert raised.value.score is score


@pytest.mark.parametrize("fault", ["insufficient_with_two_samples", "zero_variance_with_finite_sharpe",
    "zero_variance_without_reporting"])
def test_status_labels_alone_cannot_make_a_measurement_eligible(monkeypatch, fault):
    engine, data, folds = setup(_config({KEY: POLICY}))
    payload = _payload(engine, data, folds[0])
    result = measured(payload["output"], Status.VALID)
    if fault == "insufficient_with_two_samples":
        score = replace(result.score, status=Status.INSUFFICIENT)
    elif fault == "zero_variance_without_reporting":
        score = replace(result.score, status=Status.ZERO_VARIANCE, reporting=None)
    else:
        assert result.score.reporting.metric("period.sharpe").value is not None
        score = replace(result.score, status=Status.ZERO_VARIANCE)
    _install_result(monkeypatch, replace(result, score=score))
    with pytest.raises(FinancialWfoMeasurementError) as raised:
        engine.scorer(**payload)
    assert raised.value.score is score


def test_untyped_score_cannot_supply_undefined_evidence():
    score = SimpleNamespace(status=Status.ZERO_VARIANCE, raw_sharpe=None)
    assert preserved_oos_evidence(score, policy=POLICY, context=CONTEXT, fold_id=0) is None


@pytest.mark.parametrize("status", UNDEFINED)
@pytest.mark.parametrize("field", ["identity", "source_identity"])
def test_mutated_score_identity_is_rejected_before_retention(monkeypatch, status, field):
    engine, data, folds = setup(_config({KEY: POLICY}), meta=False)
    payload = _payload(engine, data, folds[0], status=status)
    result = measured(payload["output"], status)
    object.__setattr__(result.score, field, "0" * 64)
    _install_result(monkeypatch, result)
    with pytest.raises(ValueError, match="score identity changed"):
        engine.scorer(**payload)


@pytest.mark.parametrize("meta", [False, True])
@pytest.mark.parametrize("fault", ["economics", "source_signature", "source_witness", "request_identity", "backend",
    "horizon", "window", "daily_clock", "physical_clock", "physical_nav", "native_fills"])
def test_original_result_provenance_and_exact_clocks_are_required_even_without_meta(
        monkeypatch, meta, fault):
    engine, data, folds = setup(_config({KEY: POLICY}), meta=meta)
    payload = _payload(engine, data, folds[0])
    result = measured(payload["output"], Status.ZERO_VARIANCE)
    metadata = dict(result.metadata)
    if fault in {"economics", "source_signature", "source_witness", "request_identity", "backend", "horizon"}:
        key, value = {
            "economics": ("financial_wfo_economics_id", "a" * 64),
            "source_signature": ("financial_wfo_source_signature", "missing"),
            "source_witness": ("financial_wfo_source_signature", "f" * 64),
            "request_identity": ("financial_wfo_request_identity", "missing"),
            "backend": ("backend", "legacy"), "horizon": ("valuation_asof_ns", 0),
        }[fault]
        metadata[key] = value
        result = replace(result, metadata=MappingProxyType(metadata))
    elif fault == "window":
        metadata["wfo_execution_window"] = {**metadata["wfo_execution_window"],
            "first_permitted_action_at_ns": 0}
        result = replace(result, metadata=MappingProxyType(metadata))
    elif fault == "daily_clock":
        result = replace(result, score=replace(result.score, end_times_ns=result.score.end_times_ns + HOUR))
    elif fault in {"physical_clock", "physical_nav"}:
        buffers = dict(result.observation_history.buffers)
        field = "clocks" if fault == "physical_clock" else "nav"
        buffers[field] = buffers[field].copy()
        buffers[field][0] += 1
        result = replace(result, observation_history=SimpleNamespace(buffers=buffers))
    else:
        result = replace(result, native=SimpleNamespace(order_execution=SimpleNamespace(original_fill_count=99)))
    _install_result(monkeypatch, result)
    with pytest.raises(MetaRecordError, match="META_DOMAIN_RESULT_UNBOUND"):
        engine.scorer(**payload)


@pytest.mark.parametrize("message", ["MISSING_MARK", "MISSING_FX", "ACCOUNTING_INVARIANT",
    "PROVENANCE_MISMATCH", "FINANCIAL_WFO_MEASUREMENT_ZERO_VARIANCE"])
def test_untyped_execution_errors_are_never_message_matched(monkeypatch, message):
    failure = ValueError(message)
    delegate(monkeypatch, lambda window: failure)
    engine, data, folds = setup(_config({KEY: POLICY}))
    with pytest.raises(ValueError) as raised:
        engine.scorer(**_payload(engine, data, folds[0]))
    assert raised.value is failure


@pytest.mark.parametrize("status,outcome", [
    (Status.ZERO_VARIANCE, OutcomeStatus.NO_VARIANCE),
    (Status.INSUFFICIENT, OutcomeStatus.INSUFFICIENT_SAMPLE),
])
def test_financial_metric_adapter_keeps_undefined_outcomes_nontraining(monkeypatch, status, outcome):
    calls = delegate(monkeypatch, lambda window: status, fills=7)
    engine, data, folds = setup(_config({KEY: POLICY}))
    payload = _payload(engine, data, folds[0], status=status)
    row = engine.scorer(**payload)
    result = calls[0][1]
    observation = FinancialMetricAdapterV1().observe(result, expected_index=payload["index"],
        economics_id=ECONOMICS, input_signature="undefined-oos-unit-test")
    assert observation.status is outcome and observation.status is not OutcomeStatus.VALID
    assert observation.raw_sharpe is None and observation.sample_std is None
    assert observation.sample_count == result.score.sample_count and observation.activity_count == 7
    assert row["meta_observation"]["raw_sharpe"] is None
    assert row["meta_observation"]["status"] == outcome.value


@pytest.mark.parametrize("mode", MODES)
def test_per_fold_schedule_continues_after_both_undefined_outcomes_and_keeps_selections(
        monkeypatch, mode):
    engine, data, folds = _schedule_setup({KEY: POLICY}, mode)
    outcomes = {96 * HOUR: Status.ZERO_VARIANCE, 144 * HOUR: Status.INSUFFICIENT}
    calls = delegate(monkeypatch, lambda window: outcomes.get(window.period.opening_at_ns, Status.VALID),
        fills=7)
    studies = ordered(monkeypatch, [2, 3])
    scheduled = engine._run_per_fold_schedule(data, folds, {"x": (2, 3)})
    table = pd.DataFrame(scheduled.selection_rows)
    assert table.fold_id.tolist() == [fold.fold_id for fold in folds]
    assert table.financial_metric_status.tolist() == ["ZERO_VARIANCE", "INSUFFICIENT", "VALID"]
    assert table.candidate_oos_metric.iloc[:2].isna().all()
    assert table.candidate_decay.iloc[:2].isna().all()
    assert np.isfinite(table.candidate_oos_metric.iloc[2])
    assert np.isfinite(table.candidate_decay.iloc[2])
    assert len(scheduled.outputs) == len(scheduled.selected_records) == len(studies) == 3
    assert all(len(study.trials) == 2 for study in studies)
    assert all(trial.state.name == "COMPLETE" for study in studies for trial in study.trials)
    assert not any(record.pruned for record in scheduled.trial_records)
    assert not table.outer_oos_used_for_selection.any()
    assert len(engine.scorer._deadline.records) == 3
    if mode == "mode_1_decay":
        assert scheduled.inner_fold_rows and table.inner_fold_count.eq(1).all()
        assert all(row["inner_test_end"] <= row["outer_train_end"] for row in scheduled.inner_fold_rows)
    for fold, output, selected, row in zip(folds, scheduled.outputs,
            scheduled.selected_records, scheduled.selection_rows, strict=True):
        assert output.index.equals(fold.test_index)
        assert dict(output.params) == selected.params == row["selected_params"]
        assert scheduled.params_by_fold[fold.fold_id] == selected.params
        assert row["selected_trial_id"] == selected.trial_id
        assert np.isfinite(selected.objective) and np.isfinite(row["candidate_is_metric"])
        original = next(result.score for window, result in calls
            if window.index.equals(fold.test_index) and dict(window.params) == selected.params)
        for field in FIELDS:
            assert selected.selection_metadata[field] == row[field]
        evidence = row["financial_undefined_oos_measurement"]
        if original.status in UNDEFINED:
            _assert_evidence(evidence, original, fold.fold_id)
            assert row["candidate_oos_metric"] is None and row["candidate_decay"] is None
            assert selected.selection_metadata["outer_oos_metric"] is None
            assert selected.selection_metadata["outer_realized_decay"] is None
        else:
            assert evidence is None and row["financial_metric_reason"] is None
            assert row["candidate_oos_metric"] == original.raw_sharpe


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("metadata", [{}, {KEY: "raise"}])
def test_per_fold_default_still_aborts_on_undefined_selected_oos(monkeypatch, mode, metadata):
    engine, data, folds = _schedule_setup(metadata, mode)
    calls = delegate(monkeypatch, lambda window: Status.ZERO_VARIANCE
        if window.period.opening_at_ns == 96 * HOUR else Status.VALID)
    studies = ordered(monkeypatch, [2, 3])
    with pytest.raises(FinancialWfoMeasurementError) as raised:
        engine._run_per_fold_schedule(data, folds, {"x": (2, 3)})
    assert raised.value.context == CONTEXT and raised.value.fold_id == folds[0].fold_id
    assert raised.value.score is calls[-1][1].score
    assert len(studies) == 1 and all(trial.state.name == "COMPLETE" for trial in studies[0].trials)


@pytest.mark.parametrize("mode", MODES)
def test_valid_only_policy_preserves_proposals_metrics_outputs_and_rng(monkeypatch, mode):
    delegate(monkeypatch, fills=7)
    studies = ordered(monkeypatch, [2, 3])
    runs = []
    for metadata in ({}, {KEY: "raise"}, {KEY: POLICY}):
        engine, data, folds = _schedule_setup(metadata, mode, short_middle=False)
        scheduled = engine._run_per_fold_schedule(data, folds, {"x": (2, 3)})
        runs.append((scheduled, random.getstate(), np.random.get_state()))
    baseline = runs[0][0]
    for run, python, numpy in runs[1:]:
        assert baseline.params_by_fold == run.params_by_fold
        assert runs[0][1] == python
        np.testing.assert_equal(runs[0][2], numpy)
        pd.testing.assert_frame_equal(_trial_table(baseline.trial_records), _trial_table(run.trial_records))
        pd.testing.assert_frame_equal(_trial_table(baseline.candidate_records), _trial_table(run.candidate_records))
        for original, current in zip(baseline.outputs, run.outputs, strict=True):
            assert original.index.equals(current.index) and original.params == current.params
            assert original.source_signature == current.source_signature
        for original, current in zip(baseline.selected_records, run.selected_records, strict=True):
            assert original.params == current.params and original.objective == current.objective
            clean = {key: value for key, value in current.selection_metadata.items() if key not in FIELDS}
            pd.testing.assert_frame_equal(pd.DataFrame([original.selection_metadata]), pd.DataFrame([clean]))
        clean_rows = [{key: value for key, value in row.items() if key not in FIELDS}
            for row in run.selection_rows]
        pd.testing.assert_frame_equal(pd.DataFrame(baseline.selection_rows), pd.DataFrame(clean_rows))
    for run, _, _ in runs[:2]:
        assert all(not set(FIELDS).intersection(row) for row in run.selection_rows)
        assert all(not set(FIELDS).intersection(record.selection_metadata) for record in run.selected_records)
    for row in runs[2][0].selection_rows:
        assert row["financial_metric_status"] == "VALID"
        assert row["financial_metric_reason"] is None and row["financial_undefined_oos_measurement"] is None
    proposals = [[(trial.params, trial.state, trial.value) for trial in study.trials] for study in studies]
    assert proposals[:3] == proposals[3:6] == proposals[6:]


@pytest.mark.parametrize("mode", MODES)
def test_opt_in_changes_history_family_and_config_identity_but_not_strategy_rng(mode):
    engines = [setup(_config(metadata, mode=mode))[0] for metadata in ({}, {KEY: "raise"}, {KEY: POLICY})]
    schema = DescriptorSchema({"x": (2, 3)})
    context = SimpleNamespace(instrument_id="X", timeframe="1h")
    families = [PublicMetaRuntime.compatibility_family(engine, context, schema) for engine in engines]
    assert families[0] == families[1] and families[0] != families[2]
    assert families[0].anchor_policy_id != families[2].anchor_policy_id
    assert replace(families[2], anchor_policy_id=families[0].anchor_policy_id) == families[0]
    hashes = [_config_hash(engine.config) for engine in engines]
    assert hashes[0] == hashes[1] != hashes[2]
    assert len({_config_hash(engine.config, strategy_rng=True) for engine in engines}) == 1
