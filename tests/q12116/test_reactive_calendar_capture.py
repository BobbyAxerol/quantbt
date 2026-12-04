"""Calendar custody through the existing once-only bridge; no native accounts."""
from copy import deepcopy
import importlib.util
import os
from pathlib import Path
import sys

import pytest

from .test_reactive_reducer_capture import fixture as original_fixture, invoke
from .test_reactive_reducer_work import F1, F2, FB, binding, cold

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def calendar(cold, monkeypatch):
    def load(suffix, path):
        spec = importlib.util.spec_from_file_location(cold.package + suffix, ROOT / path)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        return module
    cold.calendar = load(".optimization.reactive_scoring_calendar", "src/quantbt/optimization/reactive_scoring_calendar.py")
    load(".backends.reactive_calendar_capture", "src/quantbt/backends/reactive_calendar_capture.py")
    return cold


def row(module, fingerprint=F1, *, role="SINGLE_RUN", index=None, batch=None,
        status="COMPLETE", scalar=True):
    shared = role == "SHARED_BATCH_CALLBACK_OWNER"
    receipt = None if shared or not scalar else dict(window_start_bar=1, window_end_bar=6,
        entered_scoring_bars=5, scored_bars=5, last_entered_bar=5, last_completed_bar=5,
        pending_bar=None, invalid_reason=None, finalized=True, coverage_complete=status == "COMPLETE")
    return dict(schema=module.SCHEMA, request_fingerprint=fingerprint, role=role, status=status,
        candidate_index=index, shared_callback_owner=batch,
        calendar_status=("NOT_APPLICABLE_CALLBACK_ONLY_OWNER" if shared else
            "NOT_APPLICABLE_SCALAR_METRICS_DISABLED" if not scalar else
            "COMPLETE" if status == "COMPLETE" else "PREFIX"),
        owner_invalid_reason=None, unit=None if receipt is None else module.UNIT,
        receipt=receipt, six_counter_complete=False)


def fixture(calendar, monkeypatch, *, batch=False, scalar=True, failure=None, requested=True):
    owner, _, events, state = original_fixture(calendar, batch=batch, scalar=scalar, failure=failure)
    status = "FAILED" if failure is not None else "COMPLETE"
    value = row(calendar.calendar, FB if batch else F1,
        role="SHARED_BATCH_CALLBACK_OWNER" if batch else "SINGLE_RUN", status=status, scalar=scalar)
    if batch:
        value["candidate_work"] = [row(calendar.calendar, fingerprint, role="BATCH_PARTICIPANT",
            index=index, batch=FB, status=status, scalar=scalar) for index, fingerprint in enumerate((F1, F2))]
    state.calendar = value
    state.output_calendar = state.calendar_error = state.output_calendar_error = state.enable_error = None
    state.calendar_enabled = False

    def enable(core):
        events.append("enable_calendar")
        if state.enable_error is not None:
            raise state.enable_error
        state.calendar_enabled = True

    def owner_snapshot(core):
        events.append("owner_calendar")
        if state.calendar_error is not None:
            raise state.calendar_error
        return deepcopy(state.calendar)

    def output_snapshot(output):
        events.append("output_calendar")
        if state.output_calendar_error is not None:
            raise state.output_calendar_error
        return deepcopy(state.calendar if state.output_calendar is None else state.output_calendar)

    monkeypatch.setattr(type(owner._core), "enable_scoring_calendar_capture", enable, raising=False)
    monkeypatch.setattr(type(owner._core), "scoring_calendar_snapshot", owner_snapshot, raising=False)
    output_type = owner._module.ReactiveNumericRunOutputV1
    monkeypatch.setattr(output_type, "scoring_calendar_snapshot", output_snapshot, raising=False)
    owner._module.REACTIVE_SCORING_CALENDAR_SCHEMA_V1 = calendar.calendar.SCHEMA
    capture = calendar.bridge.ReactiveWorkCaptureV1(binding(calendar, batch=batch), scoring=True, calendar=requested)
    return owner, capture, events, state


@pytest.mark.parametrize("value", [None, 0, 1, 0.0, 1.0, "true", [], {}])
def test_calendar_flag_is_an_exact_keyword_only_boolean(calendar, value):
    with pytest.raises(TypeError, match="calendar must be an exact bool"):
        calendar.bridge.ReactiveWorkCaptureV1(binding(calendar), scoring=True, calendar=value)


def test_calendar_requires_the_existing_scoring_capture(calendar):
    with pytest.raises(ValueError, match="requires scoring=True"):
        calendar.bridge.ReactiveWorkCaptureV1(binding(calendar), calendar=True)
    with pytest.raises(TypeError):
        calendar.bridge.ReactiveWorkCaptureV1(binding(calendar), True, True)


@pytest.mark.parametrize("batch", [False, True])
@pytest.mark.parametrize("method", ["run", "run_window"])
def test_requested_calendar_is_one_run_and_detached_from_live_outputs(calendar, monkeypatch, batch, method):
    owner, capture, events, state = fixture(calendar, monkeypatch, batch=batch)
    assert capture.calendar_snapshot() is None
    assert capture.calendar_metadata()["native_work"] is None
    result = invoke(calendar, owner, capture, method, "strategy", "policy")
    assert events.count("run") == events.count("begin") == events.count("enable_calendar") == 1
    assert events.index("enable_calendar") < events.index("run")
    assert events.index("owner_calendar") < events.index("consume")
    assert capture.calendar_snapshot().as_dict() == state.calendar
    assert capture.calendar_metadata()["producer_pid"] == os.getpid()
    metadata = capture.calendar_metadata()
    assert metadata["six_counter_complete"] is metadata["caller_lineage_qualified"] is False
    assert result == {**state.finance, "physical_work": state.physical}
    metadata["binding"]["request_fingerprints"][0] = F2
    state.calendar["owner_invalid_reason"] = "LATER_MUTATION"
    assert capture.calendar_snapshot().as_dict()["owner_invalid_reason"] is None
    assert capture.calendar_metadata()["binding"] == binding(calendar, batch=batch).to_payload()


@pytest.mark.parametrize("batch", [False, True])
@pytest.mark.parametrize("scalar", [False, True])
def test_false_preserves_v1_calls_and_never_requires_new_marker(calendar, monkeypatch, batch, scalar):
    owner, capture, events, state = fixture(calendar, monkeypatch, batch=batch, scalar=scalar, requested=False)
    del owner._module.REACTIVE_SCORING_CALENDAR_SCHEMA_V1
    monkeypatch.delattr(type(owner._core), "enable_scoring_calendar_capture")
    monkeypatch.delattr(type(owner._core), "scoring_calendar_snapshot")
    monkeypatch.delattr(owner._module.ReactiveNumericRunOutputV1, "scoring_calendar_snapshot")
    invoke(calendar, owner, capture)
    assert capture.calendar_snapshot() is capture.calendar_metadata() is None
    assert not any("calendar" in name for name in events)
    assert not state.calendar_enabled


@pytest.mark.parametrize("fault", ["missing_marker", "wrong_marker", "bool_marker", "subclass_marker",
                                  "enable", "owner_getter", "output_getter", "instance_only_getter"])
def test_calendar_preflight_fails_before_any_native_begin_or_run(calendar, monkeypatch, fault):
    owner, capture, events, state = fixture(calendar, monkeypatch)
    module = owner._module
    if fault == "missing_marker":
        del module.REACTIVE_SCORING_CALENDAR_SCHEMA_V1
    elif fault == "wrong_marker":
        module.REACTIVE_SCORING_CALENDAR_SCHEMA_V1 = "future"
    elif fault == "bool_marker":
        module.REACTIVE_SCORING_CALENDAR_SCHEMA_V1 = True
    elif fault == "subclass_marker":
        class Text(str):
            pass
        module.REACTIVE_SCORING_CALENDAR_SCHEMA_V1 = Text(calendar.calendar.SCHEMA)
    elif fault == "enable":
        monkeypatch.delattr(type(owner._core), "enable_scoring_calendar_capture")
    elif fault in {"owner_getter", "instance_only_getter"}:
        monkeypatch.delattr(type(owner._core), "scoring_calendar_snapshot")
        if fault == "instance_only_getter":
            owner._core.scoring_calendar_snapshot = lambda: state.calendar
    else:
        monkeypatch.delattr(module.ReactiveNumericRunOutputV1, "scoring_calendar_snapshot")
    with pytest.raises((TypeError, ValueError)):
        invoke(calendar, owner, capture)
    assert events == [] and not state.begun
    assert capture.calendar_metadata()["capture_error_type"] is not None
    assert capture.metadata()["execution_crossings"] == 0


def test_enable_error_does_not_dispatch_or_retry(calendar, monkeypatch):
    owner, capture, events, state = fixture(calendar, monkeypatch)
    original = RuntimeError("enable failed")
    state.enable_error = original
    with pytest.raises(RuntimeError) as caught:
        invoke(calendar, owner, capture)
    assert caught.value is original
    assert events == ["begin", "enable_calendar"]
    assert capture.metadata()["execution_crossings"] == 0
    assert capture.calendar_metadata()["capture_error_type"] == "builtins.RuntimeError"


@pytest.mark.parametrize("fault", ["owner", "output", "mismatch"])
def test_calendar_error_keeps_existing_native_output_and_never_consumes_or_replays(calendar, monkeypatch, fault):
    owner, capture, events, state = fixture(calendar, monkeypatch)
    if fault == "owner":
        state.calendar_error = ArithmeticError("calendar read failed")
    elif fault == "output":
        state.output_calendar_error = ArithmeticError("calendar echo failed")
    else:
        state.output_calendar = deepcopy(state.calendar)
        state.output_calendar["receipt"].update(window_start_bar=2, window_end_bar=7,
            last_entered_bar=6, last_completed_bar=6)
    with pytest.raises((ValueError, ArithmeticError)) as caught:
        invoke(calendar, owner, capture)
    assert events.count("run") == 1 and "consume" not in events
    assert caught.value.quantbt_native_output_owner is state.output
    assert caught.value.quantbt_reactive_work_capture is capture
    assert capture.calendar_metadata()["capture_error_type"] is not None
    assert capture.metadata()["capture_error_type"] is None
    assert capture.scoring_metadata()["capture_error_type"] is None


@pytest.mark.parametrize("scoring_fault", [False, True])
def test_original_execution_error_remains_primary_while_calendar_prefix_is_harvested(calendar, monkeypatch, scoring_fault):
    original = LookupError("original callback")
    owner, capture, events, state = fixture(calendar, monkeypatch, failure=original)
    if scoring_fault:
        state.scoring_error = ValueError("original reducer getter failed")
    with pytest.raises(LookupError) as caught:
        invoke(calendar, owner, capture)
    assert caught.value is original and events.count("run") == 1
    assert "owner_calendar" in events and "consume" not in events
    assert capture.calendar_snapshot().as_dict()["status"] == "FAILED"
    assert capture.calendar_snapshot().as_dict()["receipt"]["coverage_complete"] is False


def test_calendar_counts_are_cross_checked_not_replaced_from_legacy_receipts(calendar, monkeypatch):
    owner, capture, events, state = fixture(calendar, monkeypatch)
    state.physical.update(metric_observations_entered=4, metric_observations_completed=4)
    state.reducer["receipt"].update(entered_marks=4, completed_marks=4, bar_samples=4, selected_samples=4)
    with pytest.raises(ValueError, match="calendar/physical source observation mismatch"):
        invoke(calendar, owner, capture)
    assert state.calendar["receipt"]["scored_bars"] == 5
    assert capture.calendar_snapshot().as_dict()["receipt"]["scored_bars"] == 5
    assert events.count("run") == 1


def test_terminal_short_prefix_is_not_padded_to_the_declared_horizon(calendar, monkeypatch):
    owner, capture, events, state = fixture(calendar, monkeypatch)
    state.physical.update(metric_observations_entered=3, metric_observations_completed=3,
                          last_metric_entered_bar=3, last_metric_completed_bar=3)
    state.reducer["receipt"].update(entered_marks=3, completed_marks=3, bar_samples=3, selected_samples=3)
    state.calendar.update(calendar_status="PREFIX")
    state.calendar["receipt"].update(entered_scoring_bars=3, scored_bars=3,
        last_entered_bar=3, last_completed_bar=3, coverage_complete=False)
    invoke(calendar, owner, capture)
    value = capture.calendar_snapshot().as_dict()["receipt"]
    assert value["scored_bars"] == 3 and value["window_end_bar"] - value["window_start_bar"] == 5
    assert value["coverage_complete"] is False and events.count("run") == 1
