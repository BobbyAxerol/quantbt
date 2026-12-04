"""Synthetic return-support gates using the actual Python MET reducer only."""

from unittest.mock import Mock

import numpy as np
import pytest

from quantbt.metrics import financial_wfo, work_capture
from quantbt.metrics.financial_wfo import _report
from quantbt.metrics.work_capture import capture_metric_work, metric_work_scope


SOURCE = "b" * 64
REVISION = "a" * 64
SAMPLE_SOURCE = "FinancialWfo.daily_nav_return_sample"
MEASUREMENT_SOURCE = "FinancialWfo.original_daily_nav_measurement"


@pytest.fixture
def daily_inputs():
    times = np.array(
        ["2026-11-18T00:00:00", "2026-11-19T00:00:00", "2026-11-20T00:00:00"],
        dtype="datetime64[ns]",
    ).astype(np.int64)
    opening_at = int(np.datetime64("2026-11-17T00:00:00", "ns").astype(np.int64))
    return (
        times,
        np.array([101.0, 99.0, 104.0], dtype=np.float64),
        np.array([0.01, 99.0 / 101.0 - 1.0, 104.0 / 99.0 - 1.0], dtype=np.float64),
        opening_at,
        100.0,
        SOURCE,
    )


def test_enabled_report_captures_one_canonical_return_support(daily_inputs):
    with capture_metric_work(
        run_id="financial-return-support", producer_revision=REVISION, maximum_records=1,
    ) as capture:
        report = _report(*daily_inputs)

    snapshot = capture.snapshot()
    record, = snapshot.records
    assert snapshot.capture_closed is True
    assert snapshot.capture_error_type is None
    assert (record.source, record.operation, record.sample_count, record.sample_unit) == (
        SAMPLE_SOURCE, "return_sample_support", 3, "canonical_returns_v1",
    )
    assert record.outcome == "COMPLETE"
    assert record.exception_type is record.parent_id is record.binding is None
    assert report.metric("period.count").value == 3.0
    metadata = snapshot.metadata()
    assert metadata["scored_bars"] is None
    assert metadata["six_counter_complete"] is False
    assert metadata["whole_study_qualified"] is False


def test_capture_preserves_exact_report_metrics_and_expected_values(daily_inputs):
    disabled = _report(*daily_inputs)
    with capture_metric_work(
        run_id="financial-return-parity", producer_revision=REVISION, maximum_records=1,
    ):
        enabled = _report(*daily_inputs)

    assert enabled.metrics == disabled.metrics
    assert enabled.to_metadata() == disabled.to_metadata()
    returns = daily_inputs[2]
    expected = {
        "account.total_return": 0.04,
        "account.final_equity": 104.0,
        "account.elapsed_days": 3.0,
        "drawdown.max_depth": 2.0 / 101.0,
        "period.count": 3.0,
        "period.mean_arithmetic": float(np.mean(returns)),
        "period.mean_geometric": 1.04 ** (1.0 / 3.0) - 1.0,
        "period.sharpe": float(np.mean(returns) / np.std(returns, ddof=1) * np.sqrt(365.0)),
        "period.win_rate": 2.0 / 3.0,
    }
    for name, value in expected.items():
        metric = enabled.metric(name)
        assert metric.status == "valid", name
        assert metric.value == pytest.approx(value), name
        assert metric.sample_count == 3, name


def test_return_support_inherits_measurement_parent_and_binding(daily_inputs):
    with capture_metric_work(
        run_id="financial-return-parent", producer_revision=REVISION,
        binding="c" * 64, maximum_records=2,
    ) as capture:
        with metric_work_scope(MEASUREMENT_SOURCE, "observation", binding=SOURCE) as parent:
            _report(*daily_inputs)
            assert capture.snapshot().records[-1].parent_id == parent.id

    measurement, sample = capture.snapshot().records
    assert (measurement.source, measurement.operation, measurement.binding) == (
        MEASUREMENT_SOURCE, "observation", SOURCE,
    )
    assert measurement.parent_id is None
    assert measurement.sample_count is measurement.sample_unit is None
    assert sample.parent_id == measurement.id
    assert sample.binding == SOURCE
    assert (sample.source, sample.operation, sample.sample_count, sample.sample_unit) == (
        SAMPLE_SOURCE, "return_sample_support", 3, "canonical_returns_v1",
    )
    assert measurement.outcome == sample.outcome == "COMPLETE"


def test_failed_reducer_retains_support_without_retry_and_restores_context(daily_inputs, monkeypatch):
    active_before = work_capture._ACTIVE.get()
    parent_before = work_capture._PARENT.get()
    error = ValueError("literal MET reducer failure")
    reducer = Mock(side_effect=error)
    monkeypatch.setattr(financial_wfo, "reduce_account", reducer)

    with pytest.raises(ValueError) as caught:
        with capture_metric_work(
            run_id="financial-return-failure", producer_revision=REVISION, maximum_records=2,
        ) as capture:
            with metric_work_scope(MEASUREMENT_SOURCE, "observation", binding=SOURCE):
                _report(*daily_inputs)

    assert caught.value is error
    reducer.assert_called_once()
    assert reducer.call_args.kwargs == {"backend": "python"}
    np.testing.assert_array_equal(reducer.call_args.args[0].returns.values, daily_inputs[2])
    snapshot = capture.snapshot()
    measurement, sample = snapshot.records
    assert snapshot.capture_closed is True
    assert snapshot.capture_error_type is None
    assert sample.parent_id == measurement.id
    assert sample.binding == SOURCE
    assert (sample.source, sample.operation, sample.sample_count, sample.sample_unit) == (
        SAMPLE_SOURCE, "return_sample_support", 3, "canonical_returns_v1",
    )
    assert measurement.outcome == sample.outcome == "FAILED"
    assert measurement.exception_type == sample.exception_type == "builtins.ValueError"
    assert work_capture._ACTIVE.get() is active_before
    assert work_capture._PARENT.get() is parent_before


def test_capture_off_does_not_start_recorder(daily_inputs, monkeypatch):
    assert work_capture.current_metric_capture() is None
    start = Mock(side_effect=AssertionError("capture-off inspected recorder start"))
    monkeypatch.setattr(work_capture._Capture, "_start", start)

    report = _report(*daily_inputs)

    start.assert_not_called()
    assert report.metric("period.count").value == 3.0
    assert report.metric("account.total_return").value == pytest.approx(0.04)
    assert work_capture.current_metric_capture() is None


def test_repeated_reports_count_each_reduction_not_unique_days(daily_inputs):
    with capture_metric_work(
        run_id="financial-return-repeated", producer_revision=REVISION, maximum_records=2,
    ) as capture:
        first = _report(*daily_inputs)
        second = _report(*daily_inputs)

    records = capture.snapshot().records
    assert len(records) == 2
    assert [record.id for record in records] == [1, 2]
    assert [record.sample_count for record in records] == [3, 3]
    assert sum(record.sample_count for record in records) == 6
    for record in records:
        assert (record.source, record.operation, record.sample_unit, record.outcome) == (
            SAMPLE_SOURCE, "return_sample_support", "canonical_returns_v1", "COMPLETE",
        )
        assert record.parent_id is None
    assert first.metrics == second.metrics
