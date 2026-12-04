"""Original pure reports and source doubles, not actual account execution."""
import ast
from copy import copy, deepcopy
from dataclasses import replace
import gc
import importlib
from pathlib import Path
import pickle
from types import SimpleNamespace
import weakref

import pytest

from .test_metric_source_capture import source, invoke, REVISION, REQUEST
from .test_metric_work_boundaries import cold_factory, cold, literal_result


@pytest.fixture
def report_work(source):
    name = source.work.__name__.split(".")[0]
    source.report_work = importlib.import_module(name + ".optimization.reactive_result_report_work")
    return source


def capture(source, **options):
    return source.capture.capture_actual_work(run_id="result-reports", producer_revision=REVISION,
        lineage=True, reactive=True, metrics=True, **options)


def original(source, owner, result):
    def returned():
        source.report_work.register_original_result(result, source.request)
        return result
    return invoke(source, owner._reactive_work, returned, route="cold_oos")


def report(source, result):
    with source.report_work.original_result_report_scope(result):
        return result.full_report()


def test_original_report_once_after_task_closed_has_exact_context(report_work, monkeypatch):
    source = report_work
    result = literal_result(source)
    before = result.full_report()
    calls = []
    unwrapped = type(result).full_report
    monkeypatch.setattr(type(result), "full_report", lambda self: calls.append(self) or unwrapped(self))
    with capture(source) as owner:
        assert original(source, owner, result) is result
        assert source.lineage.active_task_ids() == ()
        assert report(source, result) == before
        assert source.lineage.active_task_ids() == ()
        assert len(owner._lineage._tasks) == len(owner._reactive_work.records) == 1
        assert owner._lineage._tasks[0].outcome == "COMPLETE"
    assert calls == [result]
    row, = owner.metric_snapshot().records
    assert dict(row.context) == {"source_span_id": 1, "task_ids": (1,)}
    assert row.binding is None and row.outcome == "COMPLETE"
    view = owner.reactive_work_ledger_snapshot().metadata()
    joined = view["external_metric_outer_attribution"]
    assert joined["attribution_complete"] and joined["unresolved_record_ids"] == []
    assert joined["records"][0]["physical_invocations"] == [1]
    assert joined["records"][0]["request_fingerprints"] == [REQUEST]
    assert view["whole_study_qualified"] is False and view["six_counter_complete"] is False


@pytest.mark.parametrize("copier", [copy, deepcopy, lambda item: pickle.loads(pickle.dumps(item))])
def test_copies_do_not_acquire_original_result_rights(report_work, copier):
    source = report_work
    result = literal_result(source)
    with capture(source) as owner:
        original(source, owner, result)
        other = copier(result)
        report(source, other)
        report(source, result)
    assert [dict(row.context)["task_ids"] for row in owner.metric_snapshot().records] == [(), (1,)]


def test_new_capture_does_not_inherit_result_rights(report_work):
    source = report_work
    result = literal_result(source)
    with capture(source) as first:
        original(source, first, result)
    with capture(source) as second:
        report(source, result)
    assert dict(second.metric_snapshot().records[0].context)["task_ids"] == ()


def test_result_and_capture_are_not_kept_alive_by_provenance(report_work):
    source = report_work
    result = literal_result(source)
    reference = weakref.ref(result)
    with capture(source) as owner:
        original(source, owner, result)
        assert len(owner._metric_results) == 1
        del result
        gc.collect()
        assert reference() is None and owner._metric_results == {}
    reference = weakref.ref(owner)
    del owner
    gc.collect()
    assert reference() is None


def test_report_failure_preserves_original_exception_task_and_context(report_work):
    source = report_work
    failure = ArithmeticError("original report failure")
    class Result:
        @source.work.observe_metric_call("test.original_report", "report_request")
        def full_report(self):
            raise failure
    result = Result()
    with capture(source) as owner:
        original(source, owner, result)
        with pytest.raises(ArithmeticError) as caught:
            report(source, result)
        assert caught.value is failure
        assert owner._lineage._tasks[0].outcome == "COMPLETE"
        assert owner._reactive_work.records[0].outcome == "COMPLETE"
        literal_result(source).full_report()
    failed, unbound = owner.metric_snapshot().records
    assert failed.outcome == "FAILED" and dict(failed.context)["task_ids"] == (1,)
    assert dict(unbound.context)["task_ids"] == ()


@pytest.mark.parametrize("field,value", [("source_span_id", 99), ("task_ids", (99,)),
    ("outcome", "PARTIAL"), ("capture_status", "MISSING"), ("native_work", None), ("closed", False)])
def test_changed_original_source_cannot_attribute_report(report_work, field, value):
    source = report_work
    result = literal_result(source)
    with capture(source) as owner:
        original(source, owner, result)
        row = owner._reactive_work.records[0]
        # Inject impossible producer state directly; no forged typed snapshot is published.
        owner._reactive_work.records[0] = SimpleNamespace(**{**vars_from(row), field: value})
        with pytest.raises(RuntimeError, match="source custody"):
            report(source, result)
        owner._reactive_work.records[0] = row
        assert owner.metric_snapshot().records == ()


def vars_from(row):
    from dataclasses import fields
    return {field.name: getattr(row, field.name) for field in fields(row)}


def test_unrelated_active_task_does_not_receive_result_report(report_work):
    source = report_work
    result = literal_result(source)
    with capture(source) as owner:
        original(source, owner, result)
        with source.lineage.task_scope("selected_replay"):
            with pytest.raises(RuntimeError, match="another active task"):
                report(source, result)
        assert owner.metric_snapshot().records == ()


def test_same_result_object_cannot_be_rebound_to_another_account(report_work):
    source = report_work
    result = literal_result(source)
    with capture(source) as owner:
        original(source, owner, result)
        with pytest.raises(RuntimeError, match="another report invocation"):
            original(source, owner, result)
        assert owner._metric_results[id(result)].invocation == 1


def test_registry_capacity_is_checked_before_inserting_another_result(report_work):
    source = report_work
    first, second = literal_result(source), literal_result(source)
    with capture(source, maximum_records=1) as owner:
        def returned():
            source.report_work.register_original_result(first, source.request)
            source.report_work.register_original_result(second, source.request)
        with pytest.raises(RuntimeError, match="provenance capacity"):
            invoke(source, owner._reactive_work, returned, route="cold_oos")
        assert len(owner._metric_results) == 1 and id(second) not in owner._metric_results


@pytest.mark.parametrize("enabled", [False, True])
def test_unregistered_results_and_disabled_capture_delegate_unchanged(report_work, enabled):
    source = report_work
    result = literal_result(source)
    before = result.full_report()
    if not enabled:
        assert report(source, result) == before
        source.report_work.register_original_result(object(), object())
    else:
        with capture(source) as owner:
            assert report(source, result) == before
        assert dict(owner.metric_snapshot().records[0].context)["task_ids"] == ()


def test_existing_report_boundaries_use_scope_without_changing_reducer(report_work):
    source = report_work
    path = Path(__file__).resolve().parents[2] / "src/quantbt/backends/reactive_wfo_support.py"
    tree = ast.parse(path.read_bytes())
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                    and node.name == "_original_result_report")
    namespace = {"__package__": source.work.__name__.split(".")[0] + ".backends"}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec"), namespace)
    result = literal_result(source)
    before = result.full_report()
    with capture(source) as owner:
        original(source, owner, result)
        assert namespace["_original_result_report"](result) == before
    assert dict(owner.metric_snapshot().records[0].context)["task_ids"] == (1,)
    klass = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                 and node.name == "ReactiveWalkForwardResultV1")
    method = next(node for node in klass.body if isinstance(node, ast.FunctionDef) and node.name == "fold_metrics")
    calls = [node for node in ast.walk(method) if isinstance(node, ast.Call)]
    assert sum(isinstance(node.func, ast.Name) and node.func.id == "_original_result_report" for node in calls) == 1
    assert not any(isinstance(node.func, ast.Attribute) and node.func.attr == "full_report" for node in calls)
