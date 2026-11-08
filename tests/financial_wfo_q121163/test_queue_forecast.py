"""Admission must detect limits, not make a long study look certified."""
from types import SimpleNamespace

import pandas as pd
import pytest

from tools.q121_runtime.wfo163_queue_forecast import encoded_size, runtime_forecast, storage_forecast, work_inventory
from tools.q121_runtime.wfo163_carry_admission import exit_controls


def folds():
    result = []
    for i in range(28):
        opening = pd.Timestamp("2022-01-01T00:00Z")+pd.DateOffset(months=i)
        closing = opening+pd.DateOffset(months=1)
        result.append(SimpleNamespace(fold_id=i,
            train_index=pd.date_range(opening-pd.Timedelta(days=730)+pd.Timedelta(hours=1), opening, freq="h"),
            test_index=pd.date_range(opening+pd.Timedelta(hours=1), closing, freq="h")))
    return result


def test_counts_include_label_union_final_replays_and_single_shard_alias():
    result = work_inventory(folds())
    assert result["per_recipe"]["proposal_slots"] == 3584
    assert result["proposal_slots_total"] == 7680
    assert result["physical_account_upper_bound_total"] == 8756
    assert result["per_recipe"]["observer_forward_upper_bound"] == 504
    assert result["per_recipe"]["logical_is_and_full_shard"] == 7168
    assert result["calendar_fit_origins_upper_bound"] == 15
    assert not result["folds"][12]["calendar_fit_possible_not_label_support"]
    assert result["folds"][13]["calendar_fit_possible_not_label_support"]
    with pytest.raises(ValueError, match="preserve"):
        work_inventory(folds(), attempts=16)


def test_runtime_forecast_needs_actual_cells_and_does_not_drop_undefined_accounts():
    work = work_inventory(folds())
    with pytest.raises(ValueError, match="missing measured"):
        runtime_forecast(work, [])
    cells = [dict(recipe=r, scope=s, seconds=2., executed=True, status="ZERO_VARIANCE")
             for r in ("ta", "carry") for s in ("is", "forward", "mode5")]
    result = runtime_forecast(work, cells)
    assert result["serial_planning_seconds"] == 8756*2*1.5
    assert not result["recipes"]["carry"]["tail_or_worst_case_guarantee"]


def test_lossless_storage_measure_rejects_nonfinite_json():
    size = encoded_size({"status": "ZERO_VARIANCE", "raw_sharpe": None, "data": [0.]*730})
    assert size["gzip_bytes"] < size["json_bytes"]
    assert len(size["sha256"]) == 64
    with pytest.raises(ValueError):
        encoded_size({"bad": float("nan")})


def test_storage_forecast_keeps_undefined_population_and_reports_missing_outputs():
    work = work_inventory(folds())
    cells = [dict(recipe=r, scope=s, executed=True) for r in ("ta", "carry") for s in ("is", "mode5")]
    samples = [dict(json_bytes=43000, gzip_bytes=3400) for _ in cells]
    report = storage_forecast(work, cells, samples, existing_bytes=24*1024**2)
    assert not report["fits_even_before_remaining_outputs"]
    assert report["admission"].startswith("NOT_ADMITTED")
    assert sum(r["attempts"] for r in report["rows"]) == 7680
    assert "final audit" in report["excluded_not_zero"]
    with pytest.raises(ValueError, match="lineage"):
        storage_forecast(work, cells, samples[:1], existing_bytes=0)


def test_corrected_policy_preserves_backing_and_recovers_actual_residual():
    # The failed predecessor is preserved in the original admission receipt.
    control = exit_controls()
    assert control["status"] == "CONTROL_PASS"
    assert control["missing_spot_open"]["emitted"] == []
    assert control["residual_short"]["emitted"] == [
        dict(symbol=1, side=1, lots=10, reduce_only=True)]
    assert not control["native_accounting_defect_demonstrated"]


def test_shared_calendar_admission_requires_no_dummy_financial_execution():
    from examples.q121_public_ta import make_endpoint, strategy
    from quantbt.walkforward import WalkForwardEngine
    from tools.q121_runtime.wfo163_queue_probe import calendar_only_scorer
    index = pd.date_range("2020-01-01T01:00Z", "2024-05-01T00:00Z", freq="h")
    engine = WalkForwardEngine(strategy=strategy, config=make_endpoint().config.walkforward_config,
        scorer=calendar_only_scorer)
    actual = engine.build_folds(index)
    assert len(actual) == 28 and len(actual[0].train_index) == 730*24
    with pytest.raises(AssertionError, match="must not invoke"):
        calendar_only_scorer()
