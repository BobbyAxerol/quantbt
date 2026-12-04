"""Pure IS policy/scorer wiring; execution is stubbed, never a financial study."""
from dataclasses import replace
import json
import random
from types import MappingProxyType, SimpleNamespace

import numpy as np
import optuna
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends import financial_wfo_scorer as scorer_module
from quantbt.backends.financial_wfo_runtime import FinancialWfoResultV1
from quantbt.backends.financial_wfo_scorer import FinancialWfoEndpointScorerV1, FinancialWfoMeasurementError
from quantbt.core.financial_wfo import FinancialWfoProviderV1
from quantbt.core.research_audit_artifact import _objective_contract, _record_to_rows
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.metrics.financial_wfo import FinancialWfoStatus as Status
from quantbt.optimization.meta_selection.capture import ISPoolCapture
from quantbt.optimization.meta_selection.descriptors import DescriptorSchema
from quantbt.optimization.meta_selection.runtime import PublicMetaRuntime
from quantbt.walkforward import WalkForwardConfig, WalkForwardEngine, _config_hash, _optuna_record_count, _trial_table

from .test_metrics import _daily, _score


KEY, POLICY = "financial_undefined_is_policy", "prune_undefined_v1"
DAY, HOUR = 86_400_000_000_000, 3_600_000_000_000
ECONOMICS = "e" * 64


@pytest.fixture(autouse=True)
def preserve_rng():
    python, numpy = random.getstate(), np.random.get_state()
    yield
    random.setstate(python)
    np.random.set_state(numpy)


def config(metadata=None, **changes):
    values = dict(split_mode="1970-01-03T01:00Z", split_frequency="single",
        target_mode="event_driven", scoring_backend="endpoint",
        optimization_mode="mode_4_is_only_robust", optimization_schedule="per_fold_causal",
        optuna_trials=1, optuna_early_stopping=None, random_seed=731,
        candidate_selection_metric="is_only_robust", flat_min_samples=1, is_subperiods=1,
        use_numba=False, metadata={} if metadata is None else metadata)
    values.update(changes)
    return WalkForwardConfig(**values)


def setup(cfg, *, capture=None, meta=True):
    def no_execution(_):
        raise AssertionError("unit test must not prepare or execute a native account")

    owner = FinancialWfoProviderV1(provider_id="undefined-policy-unit-v1",
        economics_id=ECONOMICS, build=no_execution)
    execution = QuantBTEndpoint.event_driven(input_mode="orders", backend="rust",
        accounting_backend="native_currency_v1", profile="optimize").config
    scorer = FinancialWfoEndpointScorerV1(config=SimpleNamespace(wfo_financial_provider=owner,
        wfo_execution_config=execution, symbols=["X"]), wf_config=cfg, meta_metric_support=meta)

    def strategy(data, params, train_index, test_index, fold):
        return FinancialWfoWindowV1(route="event_driven", index=test_index, provider=owner,
            params=params, source_signature="c" * 64, interval_ns=HOUR)

    engine = WalkForwardEngine(strategy, cfg, scorer, is_pool_observer=capture)
    index = pd.date_range("1970-01-01T01:00Z", "1970-01-05T00:00Z", freq="h")
    frame = pd.DataFrame({"close": np.arange(len(index), dtype=float)+100.}, index=index)
    folds = engine.build_folds(index)
    return engine, frame, folds


def measured(window, status=Status.VALID, reason=None):
    count = len(window.period.daily_grid)
    values = ((100.,) * count if status is Status.ZERO_VARIANCE else
        (90.,) if status is Status.INSUFFICIENT else (110., 99.) * (count//2) + (110.,) * (count % 2))
    request, raw = _daily(values)
    score = _score(raw, request)
    offset = window.period.opening_at_ns
    score = replace(score, end_times_ns=score.end_times_ns+offset,
        opening_at_ns=offset, physical_times_ns=score.physical_times_ns+offset,
        status=status, reason=score.reason if reason is None else reason)
    buffers = {**raw.observation_history.buffers,
        "clocks": raw.observation_history.buffers["clocks"]+offset}
    metadata = MappingProxyType({**raw.metadata, "financial_wfo_economics_id": ECONOMICS,
        "financial_wfo_source_signature": window.source_signature,
        "valuation_asof_ns": window.period.closing_at_ns,
        "wfo_execution_window": dict(schema="financial-wfo-window-v1", route="event_driven",
            account_role="independent_diagnostic", opening_at_ns=offset,
            closing_at_ns=window.period.closing_at_ns,
            first_permitted_action_at_ns=window.period.first_action_at_ns)})
    return FinancialWfoResultV1(raw.native, metadata, SimpleNamespace(buffers=buffers), score)


def delegate(monkeypatch, choose=lambda w: Status.VALID, *, fills=None):
    calls = []
    cache = {}

    def execute(cfg, data, window, **kwargs):
        outcome = choose(window)
        if isinstance(outcome, Exception):
            raise outcome
        key = (window.period.opening_at_ns, window.period.closing_at_ns, outcome)
        if key not in cache:
            cache[key] = measured(window, outcome)
            if fills is not None:
                cache[key] = replace(cache[key], score=replace(cache[key].score, original_fill_count=fills),
                    native=SimpleNamespace(schema_version=1,
                        order_execution=SimpleNamespace(original_fill_count=fills)))
        result = cache[key]
        calls.append((window, result))
        return result

    monkeypatch.setattr(scorer_module, "execute_window", execute)
    return calls


def ordered(monkeypatch, values):
    original = optuna.create_study
    studies = []

    def create(*args, **kwargs):
        study = original(*args, **kwargs)
        for value in values:
            study.enqueue_trial({"x": value})
        studies.append(study)
        return study

    monkeypatch.setattr(optuna, "create_study", create)
    return studies


@pytest.mark.parametrize("value", [None, True, 1, [], "prune", "prune_bankruptcy_v1"])
def test_policy_metadata_requires_an_exact_known_value(value):
    with pytest.raises(ValueError, match=KEY):
        config({KEY: value})


@pytest.mark.parametrize("changes", [dict(scoring_backend="proxy"), dict(target_mode="order_commands"),
    dict(optimization_mode="none", optimization_schedule="global", optuna_trials=0),
    dict(optimization_mode="mode_2_sbb", optimization_schedule="global")])
def test_policy_rejects_unsupported_routes_and_nonsearch(changes):
    with pytest.raises(NotImplementedError, match="financial"):
        config({KEY: POLICY}, **changes)


def test_policy_requires_the_original_financial_scorer():
    with pytest.raises(NotImplementedError, match="FinancialWfoEndpointScorerV1"):
        WalkForwardEngine(lambda **kw: None, config({KEY: POLICY}), lambda **kw: {})


@pytest.mark.parametrize("metadata", [{}, {KEY: "raise"}])
@pytest.mark.parametrize("status", [Status.ZERO_VARIANCE, Status.INSUFFICIENT])
def test_default_and_explicit_raise_keep_original_measurement_error(monkeypatch, metadata, status):
    calls = delegate(monkeypatch, lambda w: status)
    ordered(monkeypatch, [0])
    engine, data, folds = setup(config(metadata))
    with pytest.raises(FinancialWfoMeasurementError) as raised:
        engine.optimize_params(data, folds, {"x": (0, 1)}, evaluate_oos_candidates=False)
    assert raised.value.score is calls[0][1].score
    assert raised.value.score.status is status and raised.value.score.raw_sharpe is None


@pytest.mark.parametrize("bridge", [False, True])
def test_128_attempts_preserve_undefined_evidence_and_never_enter_meta_pool(monkeypatch, bridge):
    calls = delegate(monkeypatch, lambda w: {0: Status.ZERO_VARIANCE,
        1: Status.INSUFFICIENT}.get(w.params["x"], Status.VALID))
    studies = ordered(monkeypatch, range(128))
    capture = ISPoolCapture(resolved_at=lambda f: f.train_index[-1]+pd.Timedelta(seconds=1))
    engine, data, folds = setup(config({KEY: POLICY}, optuna_trials=128), capture=capture)
    ranges = {"x": dict(kind="integer", low=0, high=127) if bridge else (0, 127)}
    selected, records, candidates = engine.optimize_params(data, folds, ranges, evaluate_oos_candidates=False)
    assert _optuna_record_count(records) == len(studies[0].trials) == 128
    assert [t.state.name for t in studies[0].trials] == ["PRUNED"]*2+["COMPLETE"]*126
    assert [t.params["x"] for t in studies[0].trials] == list(range(128))
    assert selected.params["x"] >= 2 and all(c.params["x"] >= 2 for c in candidates)
    assert {c.native_trial_id for c in capture.pools[0].candidates} == set(range(2, 128))
    assert all(c.observation.raw_sharpe is not None for c in capture.pools[0].candidates)
    for record, outcome in zip(records[:2], ("NO_VARIANCE", "INSUFFICIENT_SAMPLE")):
        assert record.pruned and record.objective == -np.inf and not record.fold_metrics
        assert all(np.isnan(getattr(record, field)) for field in
            ("mean_is_sharpe", "mean_oos_sharpe", "mean_decay", "std_decay"))
        evidence = record.selection_metadata["financial_undefined_measurement"]
        score = calls[record.trial_id][1].score
        assert evidence == studies[0].trials[record.trial_id].user_attrs["financial_undefined_measurement"]
        assert evidence["status"] == score.status.value and evidence["reason"] == score.reason
        assert evidence["outcome_status"] == outcome and evidence["raw_sharpe"] is None
        assert evidence["score_identity"] == score.identity and evidence["source_identity"] == score.source_identity
        assert evidence["sample_count"] == score.sample_count
        assert evidence["returns"] == score.returns.tolist() and evidence["nav"] == score.nav.tolist()
        assert evidence["valid"] == score.valid.tolist() and evidence["fold_id"] == folds[0].fold_id
        json.dumps(evidence, allow_nan=False)
    if bridge:
        assert engine._sampler_studies[0]["attempts"] == 128


@pytest.mark.parametrize("status", [Status.ZERO_VARIANCE, Status.INSUFFICIENT])
def test_all_undefined_consumes_budget_then_fails_without_a_valid_candidate(monkeypatch, status):
    delegate(monkeypatch, lambda w: status)
    studies = ordered(monkeypatch, range(128))
    engine, data, folds = setup(config({KEY: POLICY}, optuna_trials=128))
    with pytest.raises(ValueError, match="no valid in-sample trials"):
        engine.optimize_params(data, folds, {"x": (0, 127)}, evaluate_oos_candidates=False)
    assert len(studies[0].trials) == 128
    assert all(t.state.name == "PRUNED" and t.value is None for t in studies[0].trials)
    assert all(t.user_attrs["financial_undefined_measurement"]["status"] == status.value
        for t in studies[0].trials)


@pytest.mark.parametrize("status", [Status.BANKRUPT, Status.INVALID, Status.CENSORED,
    Status.UNSUPPORTED_WITH_ATTACHED_FLOW_FEES])
def test_adverse_or_invalid_financial_measurements_remain_fatal(monkeypatch, status):
    calls = delegate(monkeypatch, lambda w: status)
    studies = ordered(monkeypatch, [0])
    engine, data, folds = setup(config({KEY: POLICY}))
    with pytest.raises(FinancialWfoMeasurementError) as raised:
        engine.optimize_params(data, folds, {"x": (0, 1)}, evaluate_oos_candidates=False)
    assert raised.value.score is calls[0][1].score and raised.value.score.status is status
    assert studies[0].trials[0].state.name == "FAIL"
    assert "financial_undefined_measurement" not in studies[0].trials[0].user_attrs


@pytest.mark.parametrize("message", ["MISSING_MARK", "MISSING_FX", "ACCOUNTING_INVARIANT",
    "PROVENANCE_MISMATCH", "FINANCIAL_WFO_MEASUREMENT_ZERO_VARIANCE"])
def test_untyped_execution_errors_are_not_message_matched_or_pruned(monkeypatch, message):
    failure = ValueError(message)
    delegate(monkeypatch, lambda w: failure)
    studies = ordered(monkeypatch, [0])
    engine, data, folds = setup(config({KEY: POLICY}))
    with pytest.raises(ValueError) as raised:
        engine.optimize_params(data, folds, {"x": (0, 1)}, evaluate_oos_candidates=False)
    assert raised.value is failure and studies[0].trials[0].state.name == "FAIL"


@pytest.mark.parametrize("status", [Status.ZERO_VARIANCE, Status.INSUFFICIENT])
def test_forward_candidate_error_is_not_pruned_after_is_search(monkeypatch, status):
    calls = delegate(monkeypatch, lambda w: status if w.period.opening_at_ns >= 2*DAY else Status.VALID)
    studies = ordered(monkeypatch, [2])
    engine, data, folds = setup(config({KEY: POLICY}))
    with pytest.raises(FinancialWfoMeasurementError) as raised:
        engine.optimize_params(data, folds, {"x": (2, 3)}, evaluate_oos_candidates=True)
    assert raised.value.score is calls[-1][1].score and raised.value.score.status is status
    assert studies[0].trials[0].state.name == "COMPLETE"
    assert "in-sample search" not in raised.value.context


def test_score_provenance_mutation_is_not_excused_by_undefined_status(monkeypatch):
    engine, data, folds = setup(config({KEY: POLICY}))
    window = engine.strategy(data, {"x": 0}, folds[0].train_index, folds[0].train_index, folds[0])
    result = measured(window, Status.ZERO_VARIANCE)
    object.__setattr__(result.score, "identity", "0" * 64)
    monkeypatch.setattr(scorer_module, "execute_window", lambda *a, **kw: result)
    studies = ordered(monkeypatch, [0])
    with pytest.raises(ValueError, match="score identity changed"):
        engine.optimize_params(data, folds, {"x": (0, 1)}, evaluate_oos_candidates=False)
    assert studies[0].trials[0].state.name == "FAIL"


@pytest.mark.parametrize("context,allowed", [(None, False), ("out-of-sample", False),
    ("anti-leakage in-sample search", True), ("is-only robustness subperiod 0", True)])
def test_undefined_disposition_requires_an_is_scoring_context(context, allowed):
    request, raw = _daily((100., 100.))
    error = FinancialWfoMeasurementError(_score(raw, request), context=context, fold_id=0)
    assert (error.undefined_is_metadata() is not None) is allowed


def test_nondefault_policy_binds_history_and_provenance_but_not_strategy_rng():
    baseline, _, _ = setup(config())
    explicit, _, _ = setup(config({KEY: "raise"}))
    opted, _, _ = setup(config({KEY: POLICY}))
    schema = DescriptorSchema({"x": (0, 3)})
    context = SimpleNamespace(instrument_id="X", timeframe="1h")
    families = [PublicMetaRuntime.compatibility_family(e, context, schema) for e in (baseline, explicit, opted)]
    assert families[0] == families[1]
    assert families[0].anchor_policy_id != families[2].anchor_policy_id
    assert families[0].metric_contract_id == families[2].metric_contract_id
    assert _config_hash(baseline.config) == _config_hash(explicit.config) != _config_hash(opted.config)
    assert _config_hash(baseline.config, strategy_rng=True) == _config_hash(opted.config, strategy_rng=True)


def test_valid_only_policy_keeps_proposals_selection_metrics_and_rng(monkeypatch):
    delegate(monkeypatch)
    studies = ordered(monkeypatch, [2, 3, 4, 5])
    runs = []
    for metadata in ({}, {KEY: POLICY}):
        engine, data, folds = setup(config(metadata, optuna_trials=4))
        selected, records, _ = engine.optimize_params(data, folds, {"x": (2, 5)}, evaluate_oos_candidates=False)
        runs.append((selected, _trial_table(records), random.getstate(), np.random.get_state()))
    assert runs[0][0].params == runs[1][0].params and runs[0][0].objective == runs[1][0].objective
    pd.testing.assert_frame_equal(runs[0][1], runs[1][1])
    assert runs[0][2] == runs[1][2]
    np.testing.assert_equal(runs[0][3], runs[1][3])
    assert [(t.params, t.state, t.value) for t in studies[0].trials] == [
        (t.params, t.state, t.value) for t in studies[1].trials]


def test_meta_off_original_witness_joins_valid_and_pruned_attempts_to_evaluations(monkeypatch):
    calls = delegate(monkeypatch, lambda w: {0: Status.ZERO_VARIANCE,
        1: Status.INSUFFICIENT}.get(w.params["x"], Status.VALID), fills=7)
    ordered(monkeypatch, [0, 1, 2])
    engine, data, folds = setup(config({KEY: POLICY, "research_retention": "full_trial_ledger"},
        optuna_trials=3), meta=False)
    engine.optimize_params(data, folds, {"x": (0, 2)}, evaluate_oos_candidates=False,
        research_context={"study_id": 9})
    trials, evaluations, _ = _record_to_rows(engine._research_full_trial_records,
        kind="trial", objective_contract=_objective_contract(engine.config, {}))
    joined = pd.DataFrame(trials).merge(pd.DataFrame(evaluations)[[
        "study_id", "trial_id", "candidate_id", "fold_metric"]],
        on=["study_id", "trial_id", "candidate_id"], how="left", validate="one_to_one")
    assert len(joined) == 3 and joined.pruned.tolist() == [True, True, False]
    original = {window.params["x"]: result.score for window, result in calls}
    for row in joined.itertuples():
        if row.pruned:
            evidence = row.selection_metadata["financial_undefined_measurement"]
            assert pd.isna(row.fold_metric) and evidence["score_identity"] == original[row.trial_id].identity
            assert evidence["status"] == original[row.trial_id].status.value
            assert evidence["original_fill_count"] == 7 and evidence["raw_sharpe"] is None
        else:
            metric = row.fold_metric
            assert metric["financial_metric_identity"] == original[row.trial_id].identity
            assert metric["financial_metric_status"] == "VALID" and metric["original_fill_count"] == 7
            assert metric["activity_definition"] == "native_original_fill_count_v1"
            assert np.isnan(metric["is_trade_count"]) and "meta_observation" not in metric


@pytest.mark.parametrize("mode", ["mode_4_is_only_robust", "mode_5_full_robust"])
def test_financial_scorer_full_is_single_shard_reuse_is_explicit_and_exact(monkeypatch, mode):
    calls = delegate(monkeypatch)
    runs = []
    for metadata in ({}, {"deterministic_is_shard_reuse": "no_rng_v1"}):
        engine, data, folds = setup(config(metadata, optimization_mode=mode,
            optimization_schedule="global" if mode == "mode_5_full_robust" else "per_fold_causal",
            candidate_selection_metric="full_robust" if mode == "mode_5_full_robust" else "is_only_robust"))
        engine._performance_profile = {"enabled": True, "score_calls": 0}
        before = len(calls)
        record = engine.evaluate_params_is(data, folds, {"x": 2}, trial_id=7)
        runs.append((record, len(calls)-before, engine))
    assert runs[0][2].scorer.deterministic_is_shard_reuse_contract() is None
    assert runs[1][2].scorer.deterministic_is_shard_reuse_contract() == {
        "schema": "deterministic-is-shard-reuse-v1", "no_rng": True}
    assert [r[1] for r in runs] == [2, 1]
    assert all(r[2]._performance_profile["score_calls"] == 2 for r in runs)
    pd.testing.assert_frame_equal(_trial_table([runs[0][0]]), _trial_table([runs[1][0]]))
    pd.testing.assert_frame_equal(pd.DataFrame(runs[0][0].fold_metrics), pd.DataFrame(runs[1][0].fold_metrics))
