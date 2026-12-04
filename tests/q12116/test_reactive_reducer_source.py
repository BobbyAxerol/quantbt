"""Opt-in WFO source custody with doubles, not public/native WFO execution."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
import importlib.util
import json
import os
from pathlib import Path
import pickle
import sys
from types import SimpleNamespace as NS

import pytest

from .test_reactive_reducer_process import cold, native_cold
from .test_reactive_reducer_work import work, receipt
from .test_reactive_wfo_capture import F1, FB, metadata, process, transport
from .test_reactive_wfo_capture_wiring import wiring, runtime_fixture, source_owner
from .test_reactive_wfo_batch_work import batch, fixture as batch_fixture
from .test_reactive_wfo_cold_work import audit, prepared

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def source(wiring, monkeypatch):
    name = wiring.cold.package + ".optimization.reactive_scoring_capture"
    spec = importlib.util.spec_from_file_location(name, ROOT / "src/quantbt/optimization/reactive_scoring_capture.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return wiring


def scoring(source, binding, physical, *, process_route=False):
    original = physical["capture"] if process_route else physical
    def row(p):
        value = work(p["request_fingerprint"], role=p["role"], index=p["candidate_index"],
            batch=p["shared_callback_owner"], status=p["status"])
        if p["role"] == "SHARED_BATCH_CALLBACK_OWNER":
            value.update(scoring_status="NOT_APPLICABLE_CALLBACK_ONLY_OWNER", receipt=None,
                         candidate_work=[row(part) for part in p["candidate_work"]])
        elif p["metric_observation_unit"] is None:
            value.update(scoring_status="NOT_APPLICABLE_SCALAR_METRICS_DISABLED", receipt=None)
        else:
            count = p["metric_observations_entered"]
            value["receipt"] = receipt(entered_marks=count, completed_marks=count,
                bar_samples=count, selected_samples=count)
        return value
    capture = dict(schema=source.cold.reducer.PYTHON_CAPTURE_SCHEMA, binding=binding.to_payload(),
        producer_pid=original["producer_pid"], required=True, capture_error_type=None,
        native_work=None if original["native_work"] is None else row(original["native_work"]),
        caller_lineage_qualified=False, six_counter_complete=False)
    if not process_route:
        return capture
    return dict(schema=source.cold.scoring.SCHEMA, session_id=physical["session_id"],
        generation=physical["generation"], request_id=physical["request_id"],
        worker_pid=physical["worker_pid"], binding=binding.to_payload(), capture=capture)


def scoring_transport(value):
    return dict(response=dict(request_id=value["request_id"], generation=value["generation"],
        kind="score", scoring_work=deepcopy(value)), validation_error_type=None)


@pytest.mark.parametrize("route", ["scalar", "metric", "process", "metric_process", "batch", "cold_oos"])
def test_original_invocation_joined_once_and_immutable(source, route):
    codec = source.cold.codec
    batch = route == "batch"
    binding = codec.ReactiveWorkBindingV1((F1, "b" * 64), FB) if batch else codec.ReactiveWorkBindingV1((F1,))
    process_route = route in {"process", "metric_process"}
    physical = process(binding) if process_route else metadata(binding)
    value = scoring(source, binding, physical, process_route=process_route)
    calls, result = [], object()
    with source_owner(source, reactive_scoring=True) as capture:
        handle = capture._reactive_work.begin(binding, route=route)
        assert handle.run(lambda: calls.append("original") or result,
            snapshot=lambda: physical, transport=(lambda: transport(physical)) if process_route else None,
            scoring_snapshot=lambda: value,
            scoring_transport=(lambda: scoring_transport(value)) if process_route else None) is result
    assert calls == ["original"]
    old = capture.reactive_snapshot()
    new = capture.reactive_scoring_snapshot()
    row = new.records[0]
    assert new.capture_closed and row.closed and row.capture_status == "CAPTURED"
    assert row.invocation == old.records[0].invocation == 1 and row.task_ids == old.records[0].task_ids
    original = new.metadata()
    assert deepcopy(new) == pickle.loads(pickle.dumps(new)) == new
    with pytest.raises(FrozenInstanceError):
        row.closed = False
    value.clear()
    new.metadata()["records"].clear()
    assert new.metadata() == original and original["scored_bars"] is None
    assert original["whole_study_qualified"] is original["six_counter_complete"] is False
    assert "native_work" in old.metadata()["records"][0]
    assert "reducer" not in old.metadata() and "scoring_records" not in old.metadata()


@pytest.mark.parametrize("value", [None, 0, 1, "true", []])
def test_exact_option_and_reactive_lineage_prerequisite(source, value):
    with pytest.raises(TypeError, match="reactive_scoring"):
        with source_owner(source, reactive_scoring=value):
            pytest.fail("bad option entered")
    with pytest.raises(TypeError, match="reactive"):
        with source.capture.capture_actual_work(run_id="bad", producer_revision="f" * 64,
                                               lineage=True, reactive_scoring=True):
            pytest.fail("missing physical collector entered")


def test_missing_getter_stops_before_original_dispatch(source):
    binding = source.cold.codec.ReactiveWorkBindingV1((F1,))
    with source_owner(source, reactive_scoring=True) as capture:
        handle = capture._reactive_work.begin(binding, route="scalar")
        with pytest.raises(TypeError, match="getter"):
            handle.run(lambda: pytest.fail("original entered"), snapshot=lambda: metadata(binding))
    assert capture.reactive_snapshot().records[0].dispatches == 0
    assert capture.reactive_scoring_snapshot().records[0].outcome == "NOT_DISPATCHED"


@pytest.mark.parametrize("fault", ["missing", "prefix", "counts", "capture_error", "physical_getter"])
@pytest.mark.parametrize("failed", [False, True])
def test_required_receipt_failure_retains_prefix_and_original_error(source, fault, failed):
    binding = source.cold.codec.ReactiveWorkBindingV1((F1,))
    original = LookupError("original callback") if failed else None
    physical = metadata(binding, outcome="FAILED" if failed else "COMPLETE",
                        error="builtins.LookupError" if failed else None)
    value = scoring(source, binding, physical)
    if fault == "missing":
        value["native_work"] = None
    elif fault == "prefix":
        value["native_work"].update(scoring_status="PREFIX", receipt=receipt(finalized=False,
            entered_marks=2, completed_marks=2, bar_samples=2))
    elif fault == "counts":
        value["native_work"]["receipt"].update(entered_marks=3, completed_marks=3)
    elif fault == "capture_error":
        value["capture_error_type"] = "builtins.ArithmeticError"
    def execute():
        if original is not None:
            raise original
        return object()
    def snapshot():
        if fault == "physical_getter":
            raise ArithmeticError("physical getter")
        return physical
    # A failed execution may legitimately retain an unfinished reducer prefix.
    expected_failure = not (failed and fault == "prefix")
    with source_owner(source, reactive_scoring=True) as capture:
        handle = capture._reactive_work.begin(binding, route="scalar")
        with pytest.raises(LookupError if failed else (ValueError, ArithmeticError)) as caught:
            handle.run(execute, snapshot=snapshot, scoring_snapshot=lambda: value)
        if failed:
            assert caught.value is original
    row = capture.reactive_scoring_snapshot().records[0]
    assert row.capture_status == ("ERROR" if expected_failure else "CAPTURED")
    assert json.loads(row.raw_capture_json) == value
    if fault not in {"missing", "physical_getter"}:
        assert row.native_work is not None


def test_both_reducer_getters_run_after_original_failure(source):
    binding = source.cold.codec.ReactiveWorkBindingV1((F1,))
    physical = process(binding, capture=metadata(binding, outcome="FAILED", error="builtins.LookupError",
                                               pid=os.getpid() + 100))
    original = LookupError("original")
    calls = []
    def fail():
        calls.append("scoring")
        raise ArithmeticError("getter")
    def execute():
        raise original
    with source_owner(source, reactive_scoring=True) as capture:
        handle = capture._reactive_work.begin(binding, route="process")
        with pytest.raises(LookupError) as caught:
            handle.run(execute, snapshot=lambda: physical, transport=lambda: transport(physical),
                scoring_snapshot=fail, scoring_transport=lambda: calls.append("transport") or None)
        assert caught.value is original
    assert calls == ["scoring", "transport"]
    assert capture.reactive_scoring_snapshot().records[0].errors


@pytest.mark.parametrize("process_route", [False, True])
def test_real_score_marker_wiring_passes_opt_in_and_versions_identity(source, process_route):
    runtime, marker, _, session = runtime_fixture(source, process=process_route)
    original_score = session.score
    seen = []
    def score(*args, scoring_work=False, **kwargs):
        seen.append(scoring_work)
        result = original_score(*args, **kwargs)
        if scoring_work:
            session.reducer = scoring(source, kwargs["physical_work"], session.last, process_route=process_route)
        return result
    session.score = score
    session.scoring_work_snapshot = lambda: session.reducer
    session.scoring_work_transport_snapshot = lambda: scoring_transport(session.reducer)
    with source_owner(source) as capture:
        old_binding = source.helper.request_binding(runtime, marker, retention="score")
        assert source.helper.score_marker(runtime, marker, 0) == {"sharpe": 1.5}
    assert capture.reactive_scoring_snapshot() is None
    with source_owner(source, reactive_scoring=True) as capture:
        new_binding = source.helper.request_binding(runtime, marker, retention="score")
        assert source.helper.score_marker(runtime, marker, 0) == {"sharpe": 1.5}
    assert old_binding != new_binding and seen == [False, True]
    assert capture.reactive_scoring_snapshot().records[0].capture_status == "CAPTURED"
    assert capture.reactive_snapshot().records[0].task_ids == (1,)


def test_batch_opt_in_and_pool_reuse_do_not_create_extra_reducer_invocations(source, batch, monkeypatch):
    original = source.cold.bridge.ReactiveWorkCaptureV1
    flags = []
    class Capture(original):
        def __init__(self, binding, *, scoring=False):
            super().__init__(binding)
            self.required = scoring
            flags.append(scoring)
        def scoring_metadata(self):
            return scoring(source, self.binding, self.metadata()) if self.required else None
    monkeypatch.setattr(source.cold.bridge, "ReactiveWorkCaptureV1", Capture)
    runtime, scheduler, markers, calls = batch_fixture(batch)
    engine = NS(_reactive_runtime=runtime, _precomputed_work_capture=None)
    with source_owner(source, reactive_scoring=True) as capture:
        assert len(scheduler.score_markers(markers)) == 2
        batch.helper.remember_origins(engine, scheduler)
        batch.helper.reuse_origins(engine, markers)
        batch.helper.reuse_origins(engine, markers)
    assert flags == [True] and len([c for c in calls if c[0] == "native"]) == 1
    row, = capture.reactive_scoring_snapshot().records
    assert row.route == "batch" and row.task_ids == (1, 2)
    assert row.capture_status == "CAPTURED" and len(row.native_work.as_dict()["candidate_work"]) == 2


def test_cold_audit_keeps_disabled_reducer_unavailable_not_zero(source, audit):
    runtime, marker, state = prepared(source)
    core = state.owner._core
    module = state.owner._module
    module.REACTIVE_REDUCER_WORK_SCHEMA_V1 = source.cold.reducer.SCHEMA
    def current():
        fingerprint = state.observed["request_fingerprint"]
        return work(fingerprint, scoring_status="NOT_APPLICABLE_SCALAR_METRICS_DISABLED")
    type(core).scoring_work_snapshot = lambda self: current()
    module.ReactiveNumericRunOutputV1.scoring_work_snapshot = lambda self: current()
    with source_owner(source, reactive_scoring=True) as capture:
        result, strategy = audit.run_cold_audit(runtime, marker.task, marker.params)
    assert result is state.result and strategy is state.strategies[0]
    assert len(state.windows) == len(state.builds) == 1
    row, = capture.reactive_scoring_snapshot().records
    value = row.native_work.as_dict()
    assert row.route == "cold_oos" and row.capture_status == "CAPTURED"
    assert value["scoring_status"] == "NOT_APPLICABLE_SCALAR_METRICS_DISABLED"
    assert value["receipt"] is value["scored_bars"] is None
