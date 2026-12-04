"""NOT_RUN until main seals all writers. Synthetic doubles, not native/IPC proof.

Load only isolated source modules; no SDK, native extension, account, optimizer,
fit, build or network execution is part of this authored suite.
"""
from __future__ import annotations

import asyncio
import builtins
from contextlib import contextmanager
from dataclasses import FrozenInstanceError
import gc
import importlib.util
import json
import os
from pathlib import Path
import sys
from threading import Thread
from types import ModuleType, SimpleNamespace as NS
import weakref

import pytest

ROOT = Path(__file__).resolve().parents[2]
F1, F2, FB, REVISION = (letter * 64 for letter in "abcd")


@pytest.fixture
def cold(monkeypatch):
    package = "_q12116_shared_reactive_cold"
    for suffix in ("", ".optimization", ".backends"):
        module = ModuleType(package + suffix)
        module.__path__ = []
        monkeypatch.setitem(sys.modules, module.__name__, module)
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {"quantbt", "_quantbt_native", "numpy", "numba", "optuna"}, name
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)

    def load(suffix, path):
        spec = importlib.util.spec_from_file_location(package + suffix, ROOT / path)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        return module

    work = load(".optimization.work_capture", "src/quantbt/optimization/work_capture.py")
    load(".optimization.work_telemetry", "src/quantbt/optimization/work_telemetry.py")
    lineage = load(".optimization.work_lineage", "src/quantbt/optimization/work_lineage.py")
    codec = load(".optimization.reactive_native_work", "src/quantbt/optimization/reactive_native_work.py")
    load(".backends.reactive_process_work", "src/quantbt/backends/reactive_process_work.py")
    collector = load(".optimization.reactive_wfo_capture", "src/quantbt/optimization/reactive_wfo_capture.py")
    return NS(work=work, lineage=lineage, codec=codec, collector=collector)


@contextmanager
def captured(cold, **options):
    with cold.work.capture_actual_work(run_id="synthetic-reactive", producer_revision=REVISION,
                                       lineage=True, reactive=True, **options) as capture:
        yield capture, capture._reactive_work


def native(fingerprint=F1, *, role="SINGLE_RUN", index=None, batch=None, status="COMPLETE", metric=True):
    shared = role == "SHARED_BATCH_CALLBACK_OWNER"
    metric = metric and not shared
    physical = dict(schema="quantbt.session.physical_work.v1", request_fingerprint=fingerprint,
        status=status, account_starts=1, execution_attempts=3, successful_attempts=3, committed_steps=3,
        commands=2, committed_fills=1, pending_fills=0, last_committed_bar=2, transaction_active=False,
        uncertain_step=False, physical_capture_complete=status != "ACTIVE", scored_bars=None,
        scoring_status="UNAVAILABLE_EXTERNAL_REDUCER_NOT_OBSERVED", six_counter_complete=False)
    value = dict(schema="quantbt.reactive.physical_work.v1", request_fingerprint=fingerprint,
        role=role, status=status, candidate_index=index, shared_callback_owner=batch,
        python_callback_dispatches=None if role == "BATCH_PARTICIPANT" else 3,
        callback_unavailable_reason="SHARED_BATCH_CALLBACK_NOT_ALLOCATED_TO_CANDIDATE"
            if role == "BATCH_PARTICIPANT" else None,
        metric_observations_entered=2 if metric else None, metric_observations_completed=2 if metric else None,
        metric_observation_unit="reactive_online_reducer_observations_v1" if metric else None,
        metric_unavailable_reason=None if metric else "CALLBACK_ONLY_OWNER" if shared else "SCALAR_METRICS_DISABLED",
        last_metric_entered_bar=2 if metric else None, last_metric_completed_bar=2 if metric else None,
        metric_observation_failed=False, invalid_reason=None, physical=None if shared else physical,
        six_counter_complete=False)
    if shared:
        value["candidate_work"] = [native(F1, role="BATCH_PARTICIPANT", index=0, batch=FB),
                                   native(F2, role="BATCH_PARTICIPANT", index=1, batch=FB)]
    return value


def metadata(binding, *, crossings=1, outcome="COMPLETE", error=None, capture_error=None, post=None, pid=None):
    work = None if crossings == 0 else native(FB, role="SHARED_BATCH_CALLBACK_OWNER") \
        if binding.batch_fingerprint else native(status="FAILED" if outcome in {"FAILED", "CANCELLED"} else "COMPLETE")
    return dict(schema="quantbt.reactive.python_work_capture.v1", binding=binding.to_payload(),
        producer_pid=os.getpid() if pid is None else pid, execution_crossings=crossings,
        execution_outcome=outcome, execution_exception_type=error, capture_error_type=capture_error,
        post_execution_exception_type=post, native_work=work, caller_lineage_qualified=False,
        six_counter_complete=False)


def process(binding, *, generation=2, request=3, pid=None, capture=None):
    pid = os.getpid() + 100 if pid is None else pid
    return dict(schema="quantbt.reactive.process_work.v1", session_id="synthetic-session",
        generation=generation, request_id=request, worker_pid=pid, binding=binding.to_payload(),
        capture=metadata(binding, pid=pid) if capture is None else capture)


def transport(value, *, error=None, producer_error=None):
    result = dict(response=dict(request_id=value["request_id"], generation=value["generation"],
        kind="score", physical_work=json.loads(json.dumps(value))), validation_error_type=error)
    if producer_error is not None:
        result["producer_capture_error_type"] = producer_error
    return result


def qualified(error):
    return f"{type(error).__module__}.{type(error).__qualname__}"


def test_default_off_and_explicit_lineage_gate_are_lazy(cold, monkeypatch):
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert not name.endswith("reactive_wfo_capture"), "disabled path imported collector"
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    with cold.work.capture_actual_work(run_id="off", producer_revision=REVISION) as capture:
        assert capture._reactive_work is None and capture.reactive_snapshot() is None
    for options in ({"reactive": True}, {"reactive": 1, "lineage": True}):
        with pytest.raises(TypeError, match="reactive"):
            with cold.work.capture_actual_work(run_id="bad", producer_revision=REVISION, **options):
                pytest.fail("invalid option entered capture")


@pytest.mark.parametrize("route", ["scalar", "metric", "cold_oos", "batch", "process", "metric_process"])
def test_original_once_route_schema_and_detached_result(cold, route):
    batch = route == "batch"
    binding = cold.codec.ReactiveWorkBindingV1((F1, F2), FB) if batch else cold.codec.ReactiveWorkBindingV1((F1,))
    payload = process(binding) if route in {"process", "metric_process"} else metadata(binding)
    events, result = [], object()
    with captured(cold) as (capture, collector):
        with cold.work.work_span("strategy_evaluation", "synthetic.dispatch") as source:
            handle = collector.begin(binding, route=route, labels=(("synthetic", True),))
            def delegate():
                events.append("original")
                return result
            def snapshot():
                events.append("snapshot")
                return payload
            def custody():
                events.append("transport")
                return transport(payload)
            assert handle.run(delegate, snapshot=snapshot,
                transport=custody if route in {"process", "metric_process"} else None) is result
            with pytest.raises(RuntimeError, match="once-only"):
                handle.run(delegate, snapshot=snapshot)
            assert collector.snapshot().records[0].source_span_id == source.id
    assert events == (["original", "snapshot", "transport"] if route in {"process", "metric_process"}
                      else ["original", "snapshot"])
    row = capture.reactive_snapshot().records[0]
    assert row.dispatches == row.execution_crossings == 1 and row.outcome == "COMPLETE"
    assert row.native_work.binding == binding and row.closed
    if route in {"process", "metric_process"}:
        assert (row.generation, row.request_id, row.worker_pid) == (2, 3, os.getpid() + 100)
        assert row.producer_pid == os.getpid() and row.worker_pid != row.producer_pid


def test_capacity_reserved_before_original_and_bad_binding_route_labels(cold):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    with captured(cold, maximum_records=1) as (_, collector):
        for bad in (object(), binding.to_payload()):
            with pytest.raises(TypeError):
                collector.begin(bad, route="scalar")
        with pytest.raises(ValueError):
            collector.begin(binding, route="SCALAR")
        with pytest.raises(ValueError):
            collector.begin(binding, route="scalar", labels=(("z", 1), ("a", 2)))
        handle = collector.begin(binding, route="scalar")
        with pytest.raises(cold.work.CaptureCapacityError):
            collector.begin(binding, route="scalar")
        assert collector.snapshot().records[0].dispatches == 0
        assert handle.run(lambda: "one", snapshot=lambda: metadata(binding)) == "one"


@pytest.mark.parametrize("route", ["scalar", "metric", "cold_oos", "process", "metric_process", "batch"])
def test_route_and_binding_are_checked_before_any_invocation(cold, route):
    single = cold.codec.ReactiveWorkBindingV1((F1,))
    batch = cold.codec.ReactiveWorkBindingV1((F1, F2), FB)
    with captured(cold) as (_, collector):
        with pytest.raises(ValueError, match="route and scalar/batch"):
            collector.begin(single if route == "batch" else batch, route=route)
        assert collector.snapshot().records == ()


def test_tasks_scalar_batch_ambiguity_and_shared_callback_not_allocated(cold):
    scalar = cold.codec.ReactiveWorkBindingV1((F1,))
    batch = cold.codec.ReactiveWorkBindingV1((F1, F2), FB)
    with captured(cold) as (_, collector):
        specs = (cold.lineage.TaskSpec("candidate_is"),) * 2
        with cold.lineage.batch_scope(specs, (0, 1), {}) as ids:
            with pytest.raises(ValueError, match="unambiguous"):
                collector.begin(scalar, route="scalar")
            handle = collector.begin(batch, route="batch")
            handle.run(lambda: None, snapshot=lambda: metadata(batch))
            row = collector.snapshot().records[0]
            assert row.task_ids == ids
            work = row.native_work.as_dict()
            assert work["python_callback_dispatches"] == 3
            assert [child["python_callback_dispatches"] for child in work["candidate_work"]] == [None, None]
        with cold.lineage.task_scope("selected_replay") as task:
            with pytest.raises(ValueError, match="unambiguous"):
                collector.begin(batch, route="batch")
            handle = collector.begin(scalar, route="scalar")
            handle.run(lambda: None, snapshot=lambda: metadata(scalar))
            assert collector.snapshot().records[1].task_ids == (task.id,)


def test_task_source_and_foreign_owner_checked_before_original(cold):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    forbidden = lambda: pytest.fail("invalid context delegated")
    with captured(cold) as (_, collector):
        with cold.lineage.task_scope("candidate_is"):
            task_handle = collector.begin(binding, route="scalar")
        with cold.lineage.task_scope("deployment"):
            with pytest.raises(RuntimeError, match="context changed"):
                task_handle.run(forbidden, snapshot=forbidden)
        source_handle = collector.begin(binding, route="scalar")
        with cold.work.work_span("strategy_evaluation", "other.source"):
            with pytest.raises(RuntimeError, match="context changed"):
                source_handle.run(forbidden, snapshot=forbidden)
        token = cold.work._ACTIVE.set(None)
        try:
            with captured(cold):
                with pytest.raises(RuntimeError, match="foreign"):
                    source_handle.run(forbidden, snapshot=forbidden)
        finally:
            cold.work._ACTIVE.reset(token)
        assert all(row.dispatches == 0 for row in collector.snapshot().records)


def test_pid_thread_and_async_task_ownership(cold, monkeypatch):
    with captured(cold) as (_, collector):
        failures = []
        def foreign():
            try:
                collector.snapshot()
            except RuntimeError as error:
                failures.append(str(error))
        thread = Thread(target=foreign)
        thread.start()
        thread.join()
        assert len(failures) == 1 and "PID/thread" in failures[0]
        async def other_task():
            with pytest.raises(RuntimeError, match="asyncio task"):
                collector.snapshot()
        asyncio.run(other_task())
        with monkeypatch.context() as patch:
            pid = os.getpid()
            patch.setattr(cold.work.os, "getpid", lambda: pid + 1)
            with pytest.raises(RuntimeError, match="PID/thread"):
                collector.snapshot()


def test_mutation_immutable_snapshot_close_no_getter_or_result_owner_retention(cold):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    payload, calls = metadata(binding), []
    class Result:
        pass
    result = Result()
    reference = weakref.ref(result)
    with captured(cold) as (capture, collector):
        handle = collector.begin(binding, route="scalar")
        assert handle.run(lambda: result, snapshot=lambda: calls.append("snapshot") or payload) is result
        before = collector.snapshot()
        payload["native_work"]["physical"]["commands"] = 999
        returned = before.metadata()
        returned["records"][0]["native_work"]["physical"]["committed_fills"] = 999
        assert before.records[0].native_work.as_dict()["physical"]["commands"] == 2
        with pytest.raises(FrozenInstanceError):
            before.records[0].dispatches = 2
        collector.begin(binding, route="scalar")
        collector.close()
        collector.close()
        assert not collector._handles and collector.snapshot().capture_closed
        with pytest.raises(RuntimeError, match="closed"):
            collector.begin(binding, route="scalar")
    del result
    gc.collect()
    assert reference() is None and calls == ["snapshot"]
    assert before.capture_closed is False and capture.reactive_snapshot().capture_closed
    assert capture.reactive_snapshot().records[0].native_work.as_dict()["physical"]["committed_fills"] == 1


def test_close_and_snapshot_forbid_live_delegate_and_weak_source_release(cold):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    with captured(cold) as (_, collector):
        def delegate():
            for action in (collector.close, collector.snapshot):
                with pytest.raises(RuntimeError, match="live"):
                    action()
            with pytest.raises(RuntimeError, match="live"):
                collector.begin(binding, route="scalar")
        collector.begin(binding, route="scalar").run(delegate, snapshot=lambda: metadata(binding))
    capture = cold.work._Capture("weak", REVISION, 10, lineage=True, reactive=True)
    collector, reference = capture._reactive_work, weakref.ref(capture)
    del capture
    gc.collect()
    assert reference() is None
    with pytest.raises(RuntimeError, match="released"):
        collector.snapshot()


@pytest.mark.parametrize("kind", ["preparation", "native", "adapter", "cancel"])
def test_original_exception_wins_and_failure_planes_stay_distinct(cold, kind):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    original = KeyboardInterrupt("cancel") if kind == "cancel" else LookupError(kind)
    if kind == "preparation":
        payload = metadata(binding, crossings=0, outcome="NOT_DISPATCHED")
    elif kind == "adapter":
        payload = metadata(binding, post=qualified(original))
    else:
        payload = metadata(binding, outcome="CANCELLED" if kind == "cancel" else "FAILED", error=qualified(original))
    def fail():
        raise original
    with captured(cold) as (_, collector):
        with pytest.raises(type(original)) as caught:
            collector.begin(binding, route="scalar").run(fail, snapshot=lambda: payload)
        assert caught.value is original
        row = collector.snapshot().records[0]
        assert row.exception_type == qualified(original)
        assert row.outcome == ("CANCELLED" if kind == "cancel" else "FAILED")
        if kind == "preparation":
            assert row.execution_crossings == 0 and row.native_work is None
            assert row.preparation_exception_type == qualified(original)
        elif kind == "adapter":
            assert row.execution_outcome == "COMPLETE" and row.native_work is not None
            assert row.adapter_exception_type == qualified(original)
        else:
            assert row.execution_exception_type == qualified(original) and row.native_work is not None


@pytest.mark.parametrize("primary", [False, True])
@pytest.mark.parametrize("failure", ["missing", "getter", "transport", "native_capture"])
def test_missing_getter_transport_capture_errors_record_before_raise(cold, primary, failure):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    original, getter_error, events = LookupError("primary"), ArithmeticError("getter"), []
    payload = metadata(binding, capture_error="synthetic.NativeCaptureError" if failure == "native_capture" else None)
    def delegate():
        events.append("original")
        if primary:
            raise original
        return "result"
    def snapshot():
        events.append("snapshot")
        if failure == "getter":
            raise getter_error
        return None if failure == "missing" else payload
    def custody():
        events.append("transport")
        if failure == "transport":
            raise getter_error
        return None
    with captured(cold) as (_, collector):
        with pytest.raises(BaseException) as caught:
            collector.begin(binding, route="scalar").run(delegate, snapshot=snapshot, transport=custody)
        if primary:
            assert caught.value is original
        else:
            assert caught.value is not original
        row = collector.snapshot().records[0]
        assert row.capture_error_type is not None and row.closed
        assert row.outcome == ("FAILED" if primary else "COMPLETE")
        if failure in {"missing", "getter"}:
            assert row.execution_crossings is None and row.native_work is None and row.capture_status == "MISSING"
        else:
            assert row.execution_crossings == 1 and row.native_work is not None
        if failure == "native_capture":
            assert row.native_capture_error_type == "synthetic.NativeCaptureError"
    assert events == ["original", "snapshot", "transport"]


@pytest.mark.parametrize("change", [
    lambda p: p.update(execution_crossings=True), lambda p: p.update(execution_crossings=1.0),
    lambda p: p.update(producer_pid=-1), lambda p: p.update(extra=1),
    lambda p: p["binding"].update(request_fingerprints=[F2]),
    lambda p: p["native_work"]["physical"].update(commands=True),
    lambda p: p["native_work"]["physical"].update(commands=1.0),
    lambda p: p["native_work"]["physical"].update(scored_bars=3),
    lambda p: p["native_work"].update(six_counter_complete=True),
    lambda p: p["native_work"].update(metric_observation_unit="scored_bars"),
])
def test_strict_scalar_never_coerces_normalizes_or_qualifies(cold, change):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    payload = metadata(binding)
    change(payload)
    with captured(cold) as (_, collector):
        with pytest.raises(ValueError):
            collector.begin(binding, route="scalar").run(lambda: None, snapshot=lambda: payload)
        assert collector.snapshot().records[0].raw_capture_json is not None


@pytest.mark.parametrize("change", [
    lambda p, t: p.update(generation=True), lambda p, t: p.update(request_id=4),
    lambda p, t: p.update(worker_pid=-1), lambda p, t: p["capture"].update(producer_pid=1),
    lambda p, t: p["binding"].update(request_fingerprints=[F2]),
    lambda p, t: t["response"].update(generation=1),
    lambda p, t: t.update(validation_error_type="synthetic.TransportError"),
    lambda p, t: t.update(producer_capture_error_type="synthetic.ProducerError"),
])
def test_process_schema_epoch_binding_and_raw_error_custody(cold, change):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    payload = process(binding)
    custody = transport(payload)
    change(payload, custody)
    with captured(cold) as (_, collector):
        with pytest.raises(ValueError):
            collector.begin(binding, route="process").run(lambda: None,
                snapshot=lambda: payload, transport=lambda: custody)
        row = collector.snapshot().records[0]
        assert row.raw_capture_json is not None and row.raw_transport_json is not None
        assert row.capture_error_type is not None


def test_process_duplicate_stale_epoch_and_child_not_counted_twice(cold):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    with captured(cold) as (_, collector):
        for index, generation in enumerate((2, 2, 1, 3)):
            payload = process(binding, generation=generation)
            handle = collector.begin(binding, route="process")
            if index in (1, 2):
                with pytest.raises(ValueError, match="duplicate|stale"):
                    handle.run(lambda: None, snapshot=lambda: payload)
            else:
                handle.run(lambda: None, snapshot=lambda: payload)
        rows = collector.snapshot().records
        assert len(rows) == 4 and sum(row.native_work is not None for row in rows) == 2
        assert all(row.dispatches == 1 for row in rows)


@pytest.mark.parametrize("kind", ["preparation", "native", "missing", "bad_transport"])
def test_process_primary_wrapper_keeps_child_planes_and_raw_custody(cold, kind):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    original = RuntimeError("synthetic remote failure wrapper")
    payload = process(binding)
    if kind == "preparation":
        payload["capture"] = metadata(binding, pid=payload["worker_pid"], crossings=0, outcome="NOT_DISPATCHED")
    elif kind == "native":
        payload["capture"] = metadata(binding, pid=payload["worker_pid"], outcome="FAILED",
                                      error="synthetic.CallbackError")
    elif kind == "missing":
        payload["capture"] = None
    custody = transport(payload)
    custody["response"]["kind"] = "error"
    if kind == "bad_transport":
        custody["validation_error_type"] = "synthetic.TransportError"
    def delegate():
        raise original
    with captured(cold) as (_, collector):
        with pytest.raises(RuntimeError) as caught:
            collector.begin(binding, route="process").run(delegate,
                snapshot=lambda: payload, transport=lambda: custody)
        assert caught.value is original
        row = collector.snapshot().records[0]
        assert row.exception_type == qualified(original) and row.raw_transport_json is not None
        assert row.worker_pid == payload["worker_pid"] and row.dispatches == 1
        if kind == "preparation":
            assert row.execution_crossings == 0 and row.preparation_exception_type == qualified(original)
        elif kind == "native":
            assert row.execution_exception_type == "synthetic.CallbackError" and row.adapter_exception_type is None
            assert row.native_work.as_dict()["status"] == "FAILED"
        elif kind == "missing":
            assert row.execution_crossings is None and row.capture_status == "MISSING"
        else:
            assert row.native_work is not None and row.capture_error_type is not None


def test_active_prefix_and_getter_cancellation_do_not_replace_primary(cold):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    primary, getter_cancel = LookupError("primary"), KeyboardInterrupt("getter cancellation")
    payload = metadata(binding, outcome="FAILED", error=qualified(primary))
    payload["native_work"] = native(status="ACTIVE")
    def delegate():
        raise primary
    def custody():
        raise getter_cancel
    with captured(cold) as (_, collector):
        with pytest.raises(LookupError) as caught:
            collector.begin(binding, route="scalar").run(delegate, snapshot=lambda: payload, transport=custody)
        assert caught.value is primary
        row = collector.snapshot().records[0]
        assert row.native_work.as_dict()["status"] == "ACTIVE"
        assert row.native_work.as_dict()["physical"]["physical_capture_complete"] is False
        assert ("transport_getter", qualified(getter_cancel)) in row.capture_errors
        assert any(stage == "capture_validation" for stage, _ in row.capture_errors)


def test_primitive_bounds_never_call_user_protocols_or_truncate(cold):
    calls = []
    class Hostile:
        def __deepcopy__(self, memo):
            calls.append("copy")
            raise AssertionError
        def __iter__(self):
            calls.append("iter")
            raise AssertionError
        def __str__(self):
            calls.append("str")
            raise AssertionError
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    with captured(cold) as (_, collector):
        for bad in (Hostile(), "x" * 2049, [None] * 65, 1 << 64, float("nan")):
            payload = metadata(binding)
            payload["unexpected"] = bad
            with pytest.raises(ValueError, match="bounded|bound"):
                collector.begin(binding, route="scalar").run(lambda: None, snapshot=lambda: payload)
        assert len(collector.snapshot().records) == 5 and calls == []


def test_unknown_work_and_metric_observation_units_never_become_scored_or_fullpass(cold):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    payload = metadata(binding)
    payload["native_work"]["physical"].update(commands=None, physical_capture_complete=False)
    with captured(cold) as (_, collector):
        collector.begin(binding, route="metric").run(lambda: None, snapshot=lambda: payload)
        snapshot = collector.snapshot()
    row = snapshot.metadata()["records"][0]
    assert row["native_work"]["physical"]["commands"] is None
    assert row["native_work"]["metric_observations_completed"] == 2
    assert row["native_work"]["physical"]["committed_steps"] == 3
    assert row["native_work"]["metric_observation_unit"] == "reactive_online_reducer_observations_v1"
    assert row["scored_bars"] is None and snapshot.metadata()["scored_bars"] is None
    assert snapshot.six_counter_complete is snapshot.whole_study_qualified is False
    assert row["six_counter_complete"] is row["whole_study_qualified"] is False
