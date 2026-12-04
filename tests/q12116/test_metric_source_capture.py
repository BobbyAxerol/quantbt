"""Actual pure report work joins source tasks; fake execution is not native proof."""
from copy import deepcopy
from dataclasses import replace
import importlib
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest

from .test_metric_work_boundaries import cold_factory, cold, literal_result
from .test_reactive_wfo_capture import metadata

REVISION, REQUEST = "d" * 64, "a" * 64


@pytest.fixture
def source(cold, monkeypatch):
    package = cold.work.__name__.split(".")[0]
    module = ModuleType(package + ".backends")
    module.__path__ = [str(Path(__file__).resolve().parents[2] / "src/quantbt/backends")]
    monkeypatch.setitem(sys.modules, module.__name__, module)
    for key, name in (("capture", "optimization.work_capture"), ("lineage", "optimization.work_lineage"),
                      ("binding", "optimization.reactive_native_work"),
                      ("metric_source", "optimization.reactive_metric_source")):
        setattr(cold, key, importlib.import_module(package + "." + name))
    cold.request = cold.binding.ReactiveWorkBindingV1((REQUEST,))
    return cold


def invoke(source, collector, action, *, route="scalar", **options):
    with source.capture.work_span("strategy_evaluation", "test.original_source") as generation:
        with source.lineage.task_scope("candidate_is", generation_ids=(generation.id,)):
            handle = collector.begin(source.request, route=route)
            return handle.run(action, snapshot=lambda: metadata(source.request), **options)


def test_metrics_disabled_does_not_create_a_view_or_enable_neutral_capture(source):
    result = literal_result(source)
    with source.capture.capture_actual_work(run_id="disabled", producer_revision=REVISION,
                                          lineage=True, reactive=True) as capture:
        assert source.work.current_metric_capture() is None
        invoke(source, capture._reactive_work, result.full_report)
    assert capture.metric_snapshot() is None
    assert capture.reactive_metric_snapshot() is None


@pytest.mark.parametrize("value", [None, 0, 1, 0.0, "true", [], {}])
def test_metrics_is_an_exact_bool_before_capture_mutation(source, value):
    with pytest.raises(TypeError, match="metrics requires an explicit boolean"):
        with source.capture.capture_actual_work(run_id="bad", producer_revision=REVISION, metrics=value):
            raise AssertionError("not entered")
    assert source.capture.current_capture() is None
    assert source.work.current_metric_capture() is None


def test_generic_report_scope_records_real_pure_report_once_without_requiring_wfo(source):
    result = literal_result(source)
    before = result.full_report()
    with source.capture.capture_actual_work(run_id="report-only", producer_revision=REVISION, metrics=True) as capture:
        assert result.full_report() == before
    snapshot = capture.metric_snapshot()
    assert snapshot.capture_closed and len(snapshot.records) == 1
    record = snapshot.records[0]
    assert record.source == "BacktestResult.full_report" and record.operation == "report_request"
    assert dict(record.context) == {"source_span_id": None, "task_ids": ()}
    assert record.binding is None


def test_per_invocation_suspension_keeps_source_report_disjoint_and_bound(source):
    result, calls = literal_result(source), []
    with source.capture.capture_actual_work(run_id="joined", producer_revision=REVISION,
                                          lineage=True, reactive=True, metrics=True) as capture:
        def original():
            calls.append("original")
            return result.full_report()
        returned = invoke(source, capture._reactive_work, original)
        result.full_report()
    assert calls == ["original"]
    assert returned["sharpe"] == result.full_report()["sharpe"]
    outer = capture.metric_snapshot()
    assert len(outer.records) == 1 and outer.records[0].binding is None
    snapshot = capture.reactive_metric_snapshot()
    assert snapshot.capture_closed
    row = snapshot.records[0]
    local = source.work.MetricWorkSnapshotV1.from_payload(json.loads(row.local_json))
    assert row.capture_status == "CAPTURED" and len(local.records) == 1
    assert local.binding == REQUEST and local.producer_revision == REVISION
    assert dict(local.records[0].context)["task_ids"] == row.task_ids == (1,)
    assert dict(local.records[0].context)["source_span_id"] == 1
    assert source.work.current_metric_capture() is None
    assert capture.reactive_metric_snapshot().metadata()["coverage_complete"] is True
    detached = snapshot.metadata()
    detached["records"][0]["local"]["records"].clear()
    assert len(snapshot.metadata()["records"][0]["local"]["records"]) == 1


def test_closed_empty_metric_scope_is_observed_not_unstarted_work(source):
    with source.capture.capture_actual_work(run_id="empty", producer_revision=REVISION,
                                          lineage=True, reactive=True, metrics=True) as capture:
        invoke(source, capture._reactive_work, lambda: 73)
    row = capture.reactive_metric_snapshot().metadata()["records"][0]
    assert row["local"]["records"] == [] and row["local"]["capture_closed"]
    assert row["capture_status"] == "CAPTURED"
    assert row["local"]["scored_bars"] is None


def test_post_account_pure_metric_error_keeps_original_and_available_snapshot(source):
    failure, calls = ValueError("original metric error"), []
    with source.capture.capture_actual_work(run_id="failed", producer_revision=REVISION,
                                          lineage=True, reactive=True, metrics=True) as capture:
        def original():
            calls.append("once")
            with source.work.metric_work_scope("test.support", "return_sample_support") as handle:
                handle.record_sample_count(0)
                raise failure
        with pytest.raises(ValueError, match="original metric error") as caught:
            invoke(source, capture._reactive_work, original)
    assert caught.value is failure and calls == ["once"]
    row = capture.reactive_metric_snapshot().metadata()["records"][0]
    assert row["outcome"] == "FAILED" and row["capture_status"] == "CAPTURED"
    assert row["local"]["records"][0]["outcome"] == "FAILED"
    assert row["local"]["records"][0]["sample_count"] == 0


def test_process_metrics_require_both_getters_before_delegate(source):
    calls = []
    with source.capture.capture_actual_work(run_id="process", producer_revision=REVISION,
                                          lineage=True, reactive=True, metrics=True) as capture:
        with pytest.raises(TypeError, match="requires both getters"):
            invoke(source, capture._reactive_work, lambda: calls.append("bad"), route="process")
    assert calls == []
    row = capture.reactive_metric_snapshot().metadata()["records"][0]
    assert row["outcome"] == "NOT_DISPATCHED" and row["capture_status"] == "NOT_OBSERVED"


def test_both_worker_getters_are_attempted_and_local_prefix_survives(source):
    calls, original = [], RuntimeError("delegate failed")
    def missing():
        calls.append("snapshot")
        raise LookupError("snapshot failed")
    def transport():
        calls.append("transport")
        return None
    with source.capture.capture_actual_work(run_id="getters", producer_revision=REVISION,
                                          lineage=True, reactive=True, metrics=True) as capture:
        with pytest.raises(RuntimeError, match="delegate failed") as caught:
            invoke(source, capture._reactive_work, lambda: (_ for _ in ()).throw(original), route="process",
                   metric_snapshot=missing, metric_transport=transport)
    assert caught.value is original and calls == ["snapshot", "transport"]
    row = capture.reactive_metric_snapshot().metadata()["records"][0]
    assert row["capture_status"] == "ERROR" and row["local"]["records"] == []
    assert any(stage == "remote_getter" for stage, _ in row["errors"])


def test_metric_source_snapshot_rejects_foreign_revision_or_noncontiguous_roster(source):
    with source.capture.capture_actual_work(run_id="immutable", producer_revision=REVISION,
                                          lineage=True, reactive=True, metrics=True) as capture:
        invoke(source, capture._reactive_work, lambda: None)
    snapshot = capture.reactive_metric_snapshot()
    with pytest.raises(ValueError, match="contiguous"):
        replace(snapshot, records=(replace(snapshot.records[0], invocation=2),))
    with pytest.raises(ValueError, match="producer_revision"):
        replace(snapshot, producer_revision="not-a-digest")
