"""Cold-OOS custody with source-only doubles; no native/account qualification."""
from contextlib import nullcontext
from dataclasses import replace
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import pytest

from .test_reactive_native_work import fixture as native_fixture
from .test_reactive_wfo_capture_wiring import cold, runtime_fixture, source_owner, wiring


class Untouched:
    def __getattr__(self, name):
        pytest.fail("original result/strategy must not be inspected: " + name)


@pytest.fixture
def audit(wiring, monkeypatch):
    name = wiring.cold.package + ".backends.reactive_wfo_cold_work"
    path = Path(wiring.helper.__file__).with_name("reactive_wfo_cold_work.py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


def prepared(wiring, *, profile="standard", failure_at=None, error=None):
    runtime, marker, _, _ = runtime_fixture(wiring)
    marker.task = replace(marker.task, stage="selected_outer_oos_cold_audit")
    runtime.endpoint.config.report_level = profile
    owner, _, native_events, observed = native_fixture(wiring.cold, scalar=False,
        failure=error if failure_at == "native" else None)
    if failure_at == "native":
        observed["python_callback_dispatches"] = 3
        observed["physical"].update(execution_attempts=3, successful_attempts=2,
            committed_steps=2, commands=1, committed_fills=1, last_committed_bar=1)
    state = NS(events=[], builds=[], windows=[], controls=[], captures=[], result=Untouched(),
        strategies=[], native_events=native_events, owner=owner, observed=observed)

    def build_strategy(**kwargs):
        state.events.append("prepare")
        state.builds.append(kwargs)
        handle = wiring.lineage.current_task_handle()
        task = handle._owner._current(handle.id)
        record = wiring.helper.active_collector().records[-1]
        assert task.role == "selected_replay" and task.generations_bound
        assert len(task.generation_ids) == 1 and record.task_ids == (task.id,)
        assert record.source_span_id == task.generation_ids[0] and record.dispatches == 1
        if failure_at == "strategy":
            raise error
        strategy = Untouched()
        state.strategies.append(strategy)
        return strategy

    def run_window(strategy, **kwargs):
        state.events.append("run")
        state.windows.append((strategy, kwargs))
        if failure_at == "runner":
            raise error
        control = kwargs["_metric_witness_control"]
        state.controls.append(control)
        capture = control.attach(owner)
        state.captures.append(capture)
        fingerprint = capture.binding.request_fingerprints[0]
        observed["request_fingerprint"] = observed["physical"]["request_fingerprint"] = fingerprint
        try:
            wiring.cold.bridge.consume_reactive_output(owner, "run_window", strategy,
                kwargs["start_bar"], kwargs["end_bar"], work_capture=capture)
        finally:
            control.detach()
        if failure_at == "adapter":
            raise error
        return state.result

    runtime._adapter.build_strategy = build_strategy
    runtime._prepared_runner.run_window = run_window
    return runtime, marker, state


@pytest.mark.parametrize("lineage", [False, True])
def test_disabled_is_lazy_and_delegates_exact_original_kwargs(audit, wiring, monkeypatch, lineage):
    def forbidden(*args, **kwargs):
        pytest.fail("disabled telemetry access")

    monkeypatch.setattr(wiring.helper, "request_binding", forbidden)
    monkeypatch.setattr(wiring.helper, "collect_dispatch", forbidden)
    monkeypatch.setattr(wiring.cold.bridge.ReactiveWorkCaptureV1, "__init__", forbidden)
    monkeypatch.setattr(wiring.cold.bridge.ReactiveWorkCaptureV1, "metadata", forbidden)
    monkeypatch.setattr(audit._ColdWorkControl, "__init__", forbidden)
    calls = []
    strategy, result = Untouched(), Untouched()
    task, params = NS(start_bar=2, end_bar=6), {"p": 2}
    runtime = NS(_adapter=NS(build_strategy=lambda **kw: calls.append(("build", kw)) or strategy),
        _prepared_runner=NS(run_window=lambda *a, **kw: calls.append(("run", a, kw)) or result))
    context = wiring.capture.capture_actual_work(run_id="off", producer_revision="f" * 64,
        lineage=True) if lineage else nullcontext()
    with context:
        returned = audit.run_cold_audit(runtime, task, params)
    assert returned == (result, strategy)
    assert calls == [("build", dict(params=params, task=task)),
        ("run", (strategy,), dict(start_bar=2, end_bar=6))]
    assert calls[0][1]["params"] is params and calls[0][1]["task"] is task


@pytest.mark.parametrize("profile", ["score", "minimal", "standard", "audit"])
def test_enabled_reserves_before_prepare_and_preserves_profile(audit, wiring, monkeypatch, profile):
    runtime, marker, state = prepared(wiring, profile=profile)
    original = wiring.cold.bridge.ReactiveWorkCaptureV1.__init__

    def construct(self, binding):
        state.events.append("capture")
        assert wiring.lineage.current_task_handle() is not None
        original(self, binding)

    monkeypatch.setattr(wiring.cold.bridge.ReactiveWorkCaptureV1, "__init__", construct)
    expected = wiring.helper.request_binding(runtime, marker, retention=profile)
    config = vars(runtime.endpoint.config).copy()
    with source_owner(wiring) as capture:
        result, strategy = audit.run_cold_audit(runtime, marker.task, marker.params)
    assert result is state.result and strategy is state.strategies[0]
    assert state.events == ["capture", "prepare", "run"]
    assert state.builds == [dict(params=marker.params, task=marker.task)]
    assert state.windows == [(strategy, dict(start_bar=0, end_bar=6,
        _metric_witness_control=state.controls[0]))]
    assert vars(runtime.endpoint.config) == config
    assert state.controls[0].attach(object()) is None
    record, = capture.reactive_snapshot().records
    assert record.route == "cold_oos" and record.binding == expected
    assert dict(record.labels) == {"retention": profile}
    assert record.execution_crossings == 1 and record.capture_status == "CAPTURED"
    task, = capture.source_plan_snapshot().logical_tasks
    assert task.role == "selected_replay" and task.outcome == "COMPLETE"
    native = record.native_work.as_dict()
    assert native["metric_observations_entered"] is native["metric_observations_completed"] is None
    assert native["metric_observation_unit"] is None
    assert native["metric_unavailable_reason"] == "SCALAR_METRICS_DISABLED"
    assert native["physical"]["scored_bars"] is None and not record.six_counter_complete
    assert not record.whole_study_qualified


@pytest.mark.parametrize("failure_at", ["constructor", "strategy", "runner"])
def test_predispatch_failures_never_fabricate_native_work(audit, wiring, monkeypatch, failure_at):
    error = LookupError("original " + failure_at)
    runtime, marker, state = prepared(wiring, failure_at=failure_at, error=error)
    if failure_at == "constructor":
        def fail(*args, **kwargs):
            raise error
        monkeypatch.setattr(wiring.cold.bridge.ReactiveWorkCaptureV1, "__init__", fail)
    with source_owner(wiring) as capture:
        with pytest.raises(LookupError) as caught:
            audit.run_cold_audit(runtime, marker.task, marker.params)
    assert caught.value is error and state.native_events == []
    assert len(state.builds) == (failure_at != "constructor")
    assert len(state.windows) == (failure_at == "runner")
    record, = capture.reactive_snapshot().records
    assert record.outcome == "FAILED" and record.native_work is None
    if failure_at == "constructor":
        assert record.execution_crossings is None and record.capture_status == "MISSING"
    else:
        assert record.execution_crossings == 0 and record.execution_outcome == "NOT_DISPATCHED"
        assert record.preparation_exception_type == "builtins.LookupError"
        assert record.capture_status == "CAPTURED"


@pytest.mark.parametrize("failure_at", ["native", "adapter"])
def test_original_failure_and_available_native_work_survive(audit, wiring, failure_at):
    error = ArithmeticError("original " + failure_at)
    runtime, marker, state = prepared(wiring, failure_at=failure_at, error=error)
    with source_owner(wiring) as capture:
        with pytest.raises(ArithmeticError) as caught:
            audit.run_cold_audit(runtime, marker.task, marker.params)
    assert caught.value is error and len(state.builds) == len(state.windows) == 1
    assert state.controls[0].attach(object()) is None
    record, = capture.reactive_snapshot().records
    assert record.execution_crossings == 1 and record.capture_status == "CAPTURED"
    native = record.native_work.as_dict()
    if failure_at == "native":
        assert record.execution_outcome == native["status"] == "FAILED"
        assert native["physical"]["committed_steps"] == 2 and native["python_callback_dispatches"] == 3
        assert record.execution_exception_type == "builtins.ArithmeticError"
        assert record.adapter_exception_type is None
    else:
        assert record.execution_outcome == native["status"] == "COMPLETE"
        assert native["physical"]["committed_steps"] == 6
        assert record.adapter_exception_type == "builtins.ArithmeticError"
        assert record.execution_exception_type is None


def test_detached_snapshot_and_fresh_capture_survive_reset(audit, wiring):
    runtime, marker, state = prepared(wiring)
    with source_owner(wiring) as capture:
        audit.run_cold_audit(runtime, marker.task, marker.params)
        frozen = capture.reactive_snapshot()
        before = frozen.metadata()
        state.owner._core = state.owner._module.ReactiveNumericRunnerCore()
        state.observed["physical"]["commands"] = 99
        state.captures[0].output_owner = None
        before["records"][0]["native_work"]["physical"]["commands"] = 123
        audit.run_cold_audit(runtime, marker.task, {"p": 3})
    first, second = capture.reactive_snapshot().records
    assert len(state.builds) == len(state.windows) == 2
    assert state.captures[0] is not state.captures[1]
    assert state.strategies[0] is not state.strategies[1] and first.binding != second.binding
    assert frozen.metadata()["records"][0]["native_work"]["physical"]["commands"] == 2
    assert first.native_work.as_dict()["physical"]["commands"] == 2
    assert second.native_work.as_dict()["physical"]["commands"] == 99


def test_capacity_failure_precedes_original_preparation(audit, wiring):
    runtime, marker, state = prepared(wiring)
    with source_owner(wiring, maximum_records=1):
        audit.run_cold_audit(runtime, marker.task, marker.params)
        with pytest.raises(wiring.capture.CaptureCapacityError):
            audit.run_cold_audit(runtime, marker.task, {"p": 3})
    assert len(state.builds) == len(state.windows) == len(state.captures) == 1
