"""R3 small public studies with the same objective, schedule and account work."""

from dataclasses import replace
import json
from pathlib import Path
from time import perf_counter

import pandas as pd
import pytest

from quantbt.backends.reactive_wfo_support import ReactiveWfoRuntimeConfigV1
from quantbt.optimization import SamplerConfig
from tests.meta_selection.reactive_reset_fixture import reactive_reset_endpoint
from tests.test_phase76_reactive_wfo import _bars, _config, _ReactiveFactory


FIELDS = ("equity", "positions", "fees", "funding")


def _run(frame, *, mode, schedule, retention, preparation):
    config = replace(_config(mode=mode),
        optimization_schedule=schedule, optuna_trials=2, scoring_backend="endpoint",
        calendar_contract="exact_v2", strategy_lifecycle_policy="isolated_v1",
        sampler_config=SamplerConfig(name="tpe_legacy"),
        metadata={"research_retention": "full_trial_ledger", "financial_retention": retention})
    started = perf_counter()
    runtime = reactive_reset_endpoint(frame).prepare_reactive_walk_forward(
        data=frame, symbols=["BTC"], strategy_factory=_ReactiveFactory(), walkforward_config=config,
        runtime_config=ReactiveWfoRuntimeConfigV1(preparation_policy=preparation),
    )
    prepared = perf_counter()
    try:
        result = runtime.backtest(param_ranges={"direction": [-1., 1.]})
        completed = perf_counter()
    finally:
        runtime.close()
    meta = result.metadata["runtime"]
    audit = result.metadata["research_audit"]
    summary = audit.metadata()["financial"]
    assert summary["financial_retention"] == retention
    assert summary["continuous_equity_available"] is False
    assert result.fold_results
    assert all(row.result.metadata["native_event_backend_resolved"] == "rust" for row in result.fold_results)
    assert sum(len(row.result.fills) for row in result.fold_results) > 0
    work = {
        "score_calls": meta["score_calls"], "score_bars": meta["score_bars"],
        "final_bars": sum(len(row.result.equity) for row in result.fold_results),
        "final_fills": sum(len(row.result.fills) for row in result.fold_results),
        "final_callbacks": sum(
            row.result.metadata["strategy_boundary"]["python_callbacks"] for row in result.fold_results
        ),
    }
    assert all(value > 0 for value in work.values())
    if retention != "score":
        assert len(audit.to_pandas("financial_path")) == work["final_bars"]
    if retention == "audit":
        assert len(audit.to_pandas("financial_fills")) == work["final_fills"]
    return result, {
        "mode": mode, "schedule": schedule, "retention": retention, "preparation": preparation,
        "seconds": {"prepare": prepared - started, "study": completed - prepared,
                    "score": meta["score_seconds"]}, "work": work,
        "trials": [study["attempts"] for study in result.metadata["sampler_studies"]],
        "selected_final_callback_ns": sum(
            row.result.metadata["strategy_boundary"]["callback_ns"] for row in result.fold_results
        ),
    }


def _same_result(left, right):
    assert left.params_by_fold == right.params_by_fold
    fields = ["trial_id", "params", "pruned", "objective"]
    pd.testing.assert_frame_equal(left.trial_table[fields], right.trial_table[fields], check_exact=True)
    for l, r in zip(left.metadata["sampler_studies"], right.metadata["sampler_studies"], strict=True):
        assert l["ask_tell_digest"] == r["ask_tell_digest"]
        assert l["attempts"] == r["attempts"] == 2
    for l, r in zip(left.fold_results, right.fold_results, strict=True):
        assert l.task == r.task
        assert [(f.signed_qty, f.price, f.fee, f.timestamp) for f in l.result.fills] == [
            (f.signed_qty, f.price, f.fee, f.timestamp) for f in r.result.fills
        ]
        for field in FIELDS:
            a, b = getattr(l.result, field), getattr(r.result, field)
            if isinstance(a, pd.Series):
                pd.testing.assert_series_equal(a, b, check_exact=True)
            else:
                pd.testing.assert_frame_equal(a, b, check_exact=True)


@pytest.mark.parametrize("mode,schedule", [
    ("mode_4_is_only_robust", "per_fold_causal"),
    ("mode_5_full_robust", "global"),
])
def test_public_wfo_retention_and_same_work(mode, schedule, tmp_path: Path):
    frame = _bars(periods=121)
    arms = {name: _run(frame, mode=mode, schedule=schedule, retention=name, preparation="prepared")
            for name in ("score", "compact", "audit")}
    reference, baseline = arms["compact"]
    for actual, witness in arms.values():
        _same_result(actual, reference)
        assert witness["work"] == baseline["work"]
    reference_cold, cold = _run(frame, mode=mode, schedule=schedule,
                               retention="compact", preparation="compatibility")
    _same_result(reference_cold, reference)
    assert cold["work"] == baseline["work"]
    (tmp_path / "r3-d-wfo-work.json").write_text(json.dumps({
        "arms": [witness for _, witness in arms.values()] + [cold],
        "fixture_rows": len(frame), "same_contract_comparison": ["compact/prepared", "compact/compatibility"],
    }, allow_nan=False, indent=2) + "\n")
