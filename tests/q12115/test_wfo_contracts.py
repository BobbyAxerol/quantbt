"""Q121-15 bounded public WFO contracts, not alpha or adaptive-search evidence.

Six existing Mode1/4/5 schedules use 366 daily bars, two attempts per study,
one native worker, and the Phase74 strategy/economics. Paired runs are shared;
only the two causal schedules execute an additional future-mutation run.
Full trial metrics and compact final finance remain retained on every run.

Main runs the existing sampler/continuation/mature-meta suites separately:
tests/meta_selection/test_c03_schedulers.py
tests/meta_selection/test_c04_continuation.py
tests/meta_selection/test_c04_checkpoint_safety.py
tests/meta_selection/test_c04_financial_replay.py
tests/meta_selection/test_qms05_public.py
tests/meta_selection/test_qms06_prepared.py
These tests do not reproduce those experiments or claim full WFO resume.
"""

from __future__ import annotations

from dataclasses import asdict, replace
import random
from types import SimpleNamespace

import numpy as np
import optuna
import pandas as pd
import pytest

from examples.completed_research_reporting import example_result
from quantbt import QuantBTEndpoint
from quantbt.core.types import BacktestResult
from quantbt.diagnostics import ResearchDecisionReport
from quantbt.mode5.diagnostics.identity import canonical
from quantbt.optimization import SamplerConfig
from quantbt.optimization.meta_selection.common import wire
from quantbt.optimization.meta_selection.model import RidgeLearner
from quantbt.walkforward import WalkForwardEngine
from tests.test_phase74_public_wfo_native import (
    _assert_public_parity,
    _bars,
    _mode_config,
    _transition_strategy,
)


PERIODS = 366
TRIALS_PER_STUDY = 2
PARAM_RANGES = {"direction": [-1.0, 1.0]}
STUDY_CASES = (
    pytest.param("mode_1_decay", "global", id="mode1-global"),
    pytest.param("mode_1_decay", "per_fold_decay", id="mode1-per-fold-decay"),
    pytest.param("mode_1_decay", "per_fold_causal", id="mode1-nested-causal"),
    pytest.param("mode_4_is_only_robust", "global", id="mode4-global"),
    pytest.param("mode_4_is_only_robust", "per_fold_causal", id="mode4-per-fold-causal"),
    pytest.param("mode_5_full_robust", "global", id="mode5-full-development"),
)
CAUSAL_CASES = (STUDY_CASES[2], STUDY_CASES[4])


def _run_study(data, *, mode, schedule, native_policy):
    options = {
        **_mode_config(mode, native_policy=native_policy),
        "sampler_config": SamplerConfig(name="tpe_legacy"),
        "research_retention": "full_trial_ledger",
        "financial_retention": "compact",
    }
    if mode == "mode_1_decay" and schedule == "per_fold_causal":
        options.update(
            inner_split_frequency="monthly",
            inner_window_mode="rolling",
            inner_train_window="60D",
            inner_min_folds=2,
        )
    endpoint = QuantBTEndpoint.walk_forward(
        strategy_class=_transition_strategy,
        split_mode="2020-07-01",
        split_frequency="quarterly",
        window_mode="rolling",
        train_window="180D",
        target_mode="signal_notional",
        optimization_mode=mode,
        optimization_schedule=schedule,
        optimization_config=options,
        optuna_trials=TRIALS_PER_STUDY,
        optuna_early_stopping=None,
        random_seed=71,
        initial_capital=20_000.0,
        leverage=3.0,
        maintenance_ratio=0.005,
        alloc_per_trade=1_000.0,
        fee_rate=0.0002,
        slippage=0.0001,
        use_funding=True,
        funding_rate=data["funding_rate"],
        target_runtime="rust",
    )
    original = data.copy(deep=True)
    result = endpoint.backtest(data=data, symbols=["BTC"], param_ranges=PARAM_RANGES)
    pd.testing.assert_frame_equal(data, original, check_exact=True)
    # ObservedSampler already records genuine delegated calls. Its digest also
    # binds scalar floats; compare order/state exactly and finance numerically.
    order = {
        study_id: tuple(tuple(event[:3]) for event in bridge.observed.events)
        for study_id, bridge in endpoint.engine._sampler_bridges.items()
    }
    return SimpleNamespace(result=result, order=order)


@pytest.fixture(scope="module")
def public_studies():
    paired = {}

    def get(mode, schedule):
        key = (mode, schedule)
        if key not in paired:
            # Preserve the original failure without spending another study in
            # a dependent prefix test if preparation or execution failed.
            paired[key] = None
            data = _bars(periods=PERIODS)
            reference = _run_study(data, mode=mode, schedule=schedule, native_policy="off")
            native = _run_study(data, mode=mode, schedule=schedule, native_policy="require")
            paired[key] = (native, reference)
        if paired[key] is None:
            pytest.fail("paired WFO study already failed; no automatic optimizer rerun")
        return paired[key]

    return get


def _assert_studies_equal(left, right):
    assert len(left) == len(right) > 0
    for actual, expected in zip(left, right, strict=True):
        for field in (
            "study_id", "recipe", "kwargs", "seed", "stage", "is_cutoff",
            "space_identity", "attempts", "states", "requested_trials",
        ):
            assert actual[field] == expected[field], field
        assert actual["attempts"] == actual["requested_trials"] == TRIALS_PER_STUDY
        assert sum(actual["states"].values()) == TRIALS_PER_STUDY
        assert actual["states"].get("COMPLETE", 0) > 0
        assert len(actual["rows"]) == len(expected["rows"]) == TRIALS_PER_STUDY
        for row, other in zip(actual["rows"], expected["rows"], strict=True):
            for field in (
                "trial_id", "state", "requested_params", "effective_params",
                "candidate_id", "source", "constraints", "reason",
            ):
                assert row[field] == other[field], field
            if row["objective"] is None:
                assert other["objective"] is None
            else:
                np.testing.assert_allclose(row["objective"], other["objective"], rtol=0.0, atol=1e-10)


def _assert_complete_work(run, *, native_policy):
    result = run.result
    metadata = result.metadata["walk_forward"]
    assert float(np.abs(result.positions.to_numpy(dtype=float)).sum()) > 0.0
    assert float(result.positions.diff().abs().sum().sum()) > 0.0
    assert float(result.fees.to_numpy(dtype=float).sum()) > 0.0
    assert float(np.abs(result.funding.to_numpy(dtype=float)).sum()) > 0.0
    assert set(result.metadata["walk_forward_result"].oos_output.unique()) >= {-1.0, 1.0}
    assert metadata["fold_account_policy"] == "carry_position"
    assert metadata["account_execution"] == "single_stitched_run"
    assert "meta_selection" not in metadata
    assert "mode5_diagnostics_first" not in metadata
    cache = metadata["prepared_scoring_cache"]
    assert cache["released_after_run"] is True
    prepared = cache["native_prepared_wfo"]
    assert prepared["requested_policy"] == native_policy
    assert prepared["fresh_account_policy"] == "fresh_account_per_evaluation"
    assert prepared["final_account_policy"] == "endpoint_stitched_continuous_account"
    if native_policy == "require":
        assert prepared["resolved_policy"] == "native_prepared"
        assert prepared["native_batches"] > 0
        assert prepared["native_rows"] > 0
        assert prepared["native_scored_bars"] > 0
        assert prepared["fallback_rows"] == 0
    else:
        assert prepared["resolved_policy"] == "off"
        assert prepared["native_rows"] == 0
    audit = metadata["research_audit"]
    assert audit.metadata()["writer"]["memory_result_complete"] is True
    assert audit.metadata()["financial"]["financial_completion"] == "compact_complete_selected_final_path"
    full = audit.legacy_exports()["trial_table_full"]
    assert len(full) == len(metadata["trial_table"])
    assert full["params"].tolist() == metadata["trial_table"]["params"].tolist()
    assert full["pruned"].tolist() == metadata["trial_table"]["pruned"].tolist()
    assert any(bool(metrics) for metrics in full["fold_metrics"])
    assert len(audit.to_pandas("financial_path")) == len(result.equity)
    for study in metadata["sampler_studies"]:
        expected_order = []
        for row in study["rows"]:
            expected_order.extend((("ask", row["trial_id"]), ("tell", row["trial_id"], row["state"])))
        assert run.order[study["study_id"]] == tuple(expected_order)


@pytest.mark.parametrize("mode,schedule", STUDY_CASES)
def test_public_wfo_prepared_preserves_search_selection_and_finance(public_studies, mode, schedule):
    native, reference = public_studies(mode, schedule)
    _assert_public_parity(native.result, reference.result)
    _assert_complete_work(native, native_policy="require")
    _assert_complete_work(reference, native_policy="off")
    assert native.order == reference.order
    actual = native.result.metadata["walk_forward"]
    expected = reference.result.metadata["walk_forward"]
    _assert_studies_equal(actual["sampler_studies"], expected["sampler_studies"])
    for table in ("trial_table", "candidate_table"):
        pd.testing.assert_frame_equal(
            actual[table][["trial_id", "params", "pruned"]],
            expected[table][["trial_id", "params", "pruned"]],
        )
    assert actual["optimization_mode"] == mode
    assert actual["optimization_schedule"] == schedule
    assert len(actual["sampler_studies"]) == (1 if schedule == "global" else 2)
    assert actual["full_sample_used_for_selection"] is (mode == "mode_5_full_robust")
    assert actual["oos_used_for_selection"] is (mode == "mode_1_decay" and schedule != "per_fold_causal")
    if schedule == "per_fold_causal":
        nested = mode == "mode_1_decay"
        assert actual["causality_schedule_v2"] == (
            "engine_enforced_nested_v2" if nested else "engine_enforced_per_fold_v2"
        )
        assert actual["validation_claim"] == (
            "strict_nested_fold_local_retraining" if nested else "strict_fold_local_retraining"
        )
        if nested:
            inner = actual["inner_fold_table"]
            assert not inner.empty
            assert (inner["inner_test_end"] <= inner["outer_train_end"]).all()
    elif schedule == "per_fold_decay":
        assert actual["validation_claim"] == "selection_adjusted_oos"
    else:
        assert actual["causality_schedule_v2"] == "retrospective_global_v2"
        assert actual["chronological_validation_claim"] == "not_causal_multi_fold_global_calibration"
        if mode == "mode_5_full_robust":
            assert actual["validation_claim"] == "none_full_sample_calibration"


@pytest.mark.parametrize("mode,schedule", CAUSAL_CASES)
def test_causal_public_wfo_future_mutation_preserves_completed_prefix(public_studies, mode, schedule):
    baseline, _ = public_studies(mode, schedule)
    first_fold = baseline.result.metadata["walk_forward_result"].folds[0]
    cutoff = first_fold.test_end
    data = _bars(periods=PERIODS)
    future = data.index > cutoff
    assert future.any()
    data.loc[future, ["open", "high", "low", "close"]] *= 1.5
    data.loc[future, "funding_rate"] = -0.02
    changed = _run_study(data, mode=mode, schedule=schedule, native_policy="require")
    _assert_complete_work(changed, native_policy="require")
    before = baseline.result.metadata["walk_forward"]
    after = changed.result.metadata["walk_forward"]
    # The legacy metadata data_hash identifies the span/schema, not all values.
    # Prove the future mutation reached execution without relabeling that field.
    assert before["data_hash"] == after["data_hash"]
    assert not np.array_equal(baseline.result.equity.loc[future], changed.result.equity.loc[future])
    assert before["params_by_fold"][first_fold.fold_id] == after["params_by_fold"][first_fold.fold_id]
    assert baseline.order[first_fold.fold_id] == changed.order[first_fold.fold_id]
    _assert_studies_equal(before["sampler_studies"][:1], after["sampler_studies"][:1])
    pd.testing.assert_frame_equal(
        before["fold_selection_table"].iloc[:1], after["fold_selection_table"].iloc[:1],
        check_exact=False, atol=1e-10, rtol=0.0,
    )
    for field in ("equity", "returns", "positions", "fees", "funding"):
        left = getattr(baseline.result, field).loc[:cutoff]
        right = getattr(changed.result, field).loc[:cutoff]
        assertion = pd.testing.assert_series_equal if isinstance(left, pd.Series) else pd.testing.assert_frame_equal
        assertion(left, right, check_exact=False, atol=1e-10, rtol=0.0)
    pd.testing.assert_series_equal(
        baseline.result.metadata["walk_forward_result"].oos_output.loc[:cutoff],
        changed.result.metadata["walk_forward_result"].oos_output.loc[:cutoff],
        check_exact=True,
    )


@pytest.mark.parametrize(
    "input_mode,target_mode",
    (pytest.param("strategy", "event_driven", id="strategy"),
     pytest.param("orders", "order_commands", id="orders")),
)
def test_native_currency_execution_wfo_requires_actionable_guard(monkeypatch, input_mode, target_mode):
    """Fail before work on an existing unsupported lowering; not financial-WFO certification."""
    def forbidden(*args, **kwargs):
        pytest.fail("unsupported financial WFO started strategy, optimizer or execution")

    monkeypatch.setattr(optuna, "create_study", forbidden)
    monkeypatch.setattr(WalkForwardEngine, "run", forbidden)
    financial = QuantBTEndpoint.event_driven(
        input_mode=input_mode, profile="audit", backend="rust",
        accounting_backend="native_currency_v1",
    )
    # No NAV-derived objective, new financial lowering or legacy substitution.
    with pytest.raises(NotImplementedError, match="WFO_NATIVE_CURRENCY_UNSUPPORTED") as caught:
        QuantBTEndpoint.walk_forward(
            strategy_class=forbidden, execution_endpoint=financial,
            target_mode=target_mode, optimization_mode="mode_4_is_only_robust",
            optimization_schedule="per_fold_causal", optuna_trials=TRIALS_PER_STUDY,
            optimization_config={"scoring_backend": "endpoint"},
        )
    message = str(caught.value)
    for guidance in ("native_currency_v1", "financial_request", "walk_forward", "event_driven"):
        assert guidance in message


@pytest.mark.parametrize("denied_scope", ("cutoff", "manifest", "role"))
def test_cold_reporting_reauthorizes_without_work_or_mutation(monkeypatch, denied_scope):
    saved, access, cohorts = example_result(count=2)
    # This is a saved-metadata accessor shell, not a manufactured account/NAV.
    result = object.__new__(BacktestResult)
    object.__setattr__(result, "metadata", saved.metadata)
    endpoint = object.__new__(QuantBTEndpoint)
    endpoint.result = result
    original_metadata = canonical(wire(result.metadata))
    original_access = asdict(access)
    python_rng, numpy_rng = random.getstate(), np.random.get_state()

    def forbidden(*args, **kwargs):
        pytest.fail("cold reporting ran financial, strategy, optimizer or model work")

    for owner, name in (
        (QuantBTEndpoint, "backtest"), (QuantBTEndpoint, "simulate"),
        (WalkForwardEngine, "run"), (WalkForwardEngine, "optimize_params"),
        (RidgeLearner, "fit"), (optuna, "create_study"),
    ):
        monkeypatch.setattr(owner, name, forbidden)
    options = dict(source_ref="q12115-synthetic-retained", role="synthetic", cohorts=cohorts)
    report = endpoint.research_report(access=access, **options)
    retained = report.to_json(private=True, detail=True)
    assert result.research_report(access=access, **options).identity == report.identity
    assert ResearchDecisionReport.from_result(result, access=access, **options).identity == report.identity
    denied = {
        "cutoff": replace(access, cutoff_ns=access.cutoff_ns - 1),
        "manifest": replace(access, manifests=("unregistered",)),
        "role": replace(access, roles=("development",)),
    }[denied_scope]
    with pytest.raises(PermissionError):
        report.authorize(denied)
    with pytest.raises(PermissionError):
        endpoint.research_report(access=denied, **options)
    assert endpoint.research_report(access=access, **options).identity == report.identity
    assert report.to_json(private=True, detail=True) == retained
    assert canonical(wire(result.metadata)) == original_metadata
    assert asdict(access) == original_access
    assert endpoint.result is result
    assert set(endpoint.__dict__) == {"result"}
    assert random.getstate() == python_rng
    restored = np.random.get_state()
    assert restored[0] == numpy_rng[0] and restored[2:] == numpy_rng[2:]
    np.testing.assert_array_equal(restored[1], numpy_rng[1])
