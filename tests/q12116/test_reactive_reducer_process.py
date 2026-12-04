"""Exact process source with injected IPC; no fork, native or account execution."""
from copy import deepcopy
import importlib.util
import os
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import pytest

from .test_reactive_native_work import cold as native_cold, F1, F2
from .test_reactive_process_work import packet, parent_fixture, pool_fixture
from .test_reactive_reducer_work import work, receipt

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def cold(native_cold, monkeypatch):
    for suffix, file in ((".optimization.reactive_reducer_work", "optimization/reactive_reducer_work.py"),
                         (".backends.reactive_process_scoring", "backends/reactive_process_scoring.py")):
        spec = importlib.util.spec_from_file_location(native_cold.package + suffix, ROOT / "src/quantbt" / file)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        setattr(native_cold, "reducer" if "optimization" in suffix else "scoring", module)
    return native_cold


def scoring_packet(cold, *, failed=False):
    physical = packet(cold, failed=failed)
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    native = work(status="FAILED" if failed else "COMPLETE",
                  receipt=receipt(entered_marks=6, completed_marks=6))
    capture = dict(schema=cold.reducer.PYTHON_CAPTURE_SCHEMA, binding=binding.to_payload(),
        producer_pid=os.getpid(), required=True, capture_error_type=None, native_work=native,
        caller_lineage_qualified=False, six_counter_complete=False)
    return dict(schema=cold.scoring.SCHEMA, session_id="session", generation=2, request_id=3,
                worker_pid=os.getpid(), binding=binding.to_payload(), capture=capture), physical


def validate(cold, value, physical):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    valid = cold.process.validate_process_work(physical, binding, session_id="session", generation=2,
                                             request_id=3, worker_pid=os.getpid())
    return cold.scoring.validate_process_scoring_work(value, binding, session_id="session", generation=2,
        request_id=3, worker_pid=os.getpid(), physical_capture=valid["capture"])


@pytest.mark.parametrize("failed", [False, True])
def test_exact_detached_join_and_no_bar_conversion(cold, failed):
    value, physical = scoring_packet(cold, failed=failed)
    observed = validate(cold, value, physical)
    assert observed == value
    value["capture"]["native_work"]["receipt"]["bar_samples"] = 999
    assert observed["capture"]["native_work"]["receipt"]["bar_samples"] == 5
    assert observed["capture"]["native_work"]["scored_bars"] is None
    assert observed["capture"]["six_counter_complete"] is False


@pytest.mark.parametrize("change", [
    lambda p: p.update(generation=True), lambda p: p.update(request_id=4),
    lambda p: p.update(worker_pid=-1), lambda p: p.update(session_id="foreign"),
    lambda p: p.update(extra=1), lambda p: p.update(schema="future"),
    lambda p: p["binding"].update(request_fingerprints=[F2]),
    lambda p: p["capture"].update(producer_pid=True),
    lambda p: p["capture"].update(native_work=None),
    lambda p: p["capture"].update(capture_error_type="builtins.ValueError"),
    lambda p: p["capture"]["native_work"].update(status="ACTIVE"),
    lambda p: p["capture"]["native_work"].update(scoring_status="NOT_OBSERVED", receipt=None),
    lambda p: p["capture"]["native_work"].update(scoring_status="PREFIX", receipt=receipt(finalized=False)),
    lambda p: p["capture"]["native_work"].update(scoring_status="INVALID", owner_invalid_reason="WORK_LOCK_POISONED"),
    lambda p: p["capture"]["native_work"]["receipt"].update(entered_marks=7),
])
def test_foreign_stale_missing_or_unfinalized_score_cannot_pass(cold, change):
    value, physical = scoring_packet(cold)
    change(value)
    with pytest.raises((ValueError, TypeError)):
        validate(cold, value, physical)


@pytest.mark.parametrize("failed,malformed", [(False, False), (False, True), (True, False), (True, True)])
def test_parent_preserves_original_error_and_reducer_custody_before_discard(cold, failed, malformed):
    value, physical = scoring_packet(cold, failed=failed)
    response = dict(kind="error" if failed else "score", request_id=3, generation=2,
        row={"sharpe": 1.5}, physical_work=physical, scoring_work=value,
        error_type="LookupError", message="original")
    if malformed:
        value["request_id"] = 4
    parent, sent, discarded = parent_fixture(cold, response)
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    if failed:
        with pytest.raises(cold.workers.ReactiveWfoWorkerError, match="LookupError: original"):
            parent.score(NS(), canceled=lambda: False, physical_work=binding, scoring_work=True)
    elif malformed:
        with pytest.raises(ValueError, match="request_id"):
            parent.score(NS(), canceled=lambda: False, physical_work=binding, scoring_work=True)
    else:
        assert parent.score(NS(), canceled=lambda: False, physical_work=binding, scoring_work=True) == {"sharpe": 1.5}
    assert sent[0]["scoring_work"] is True
    assert bool(discarded) == (failed or malformed)
    custody = parent.scoring_work_transport_snapshot()
    assert custody["response"]["scoring_work"] == value
    assert (custody["validation_error_type"] is not None) == malformed
    assert (parent.scoring_work_snapshot() is None) == malformed


def test_bad_physical_capture_still_retains_reducer_transport(cold):
    value, physical = scoring_packet(cold)
    physical["worker_pid"] = -1
    response = dict(kind="score", request_id=3, generation=2, row={"sharpe": 1.5},
                    physical_work=physical, scoring_work=value)
    parent, _, discarded = parent_fixture(cold, response)
    with pytest.raises(ValueError, match="worker_pid"):
        parent.score(NS(), canceled=lambda: False,
                     physical_work=cold.codec.ReactiveWorkBindingV1((F1,)), scoring_work=True)
    assert discarded and parent.scoring_work_snapshot() is None
    assert parent.scoring_work_transport_snapshot()["response"]["scoring_work"] == value


@pytest.mark.parametrize("value", [None, 0, 1, "true", []])
def test_invalid_option_and_missing_binding_fail_before_start(cold, value):
    parent, _, _ = parent_fixture(cold, {})
    parent._start = lambda: pytest.fail("preflight must precede worker start")
    with pytest.raises(TypeError):
        parent.score(NS(), canceled=lambda: False, scoring_work=value)
    with pytest.raises(TypeError):
        parent.score(NS(), canceled=lambda: False, scoring_work=True)


def test_metric_capability_required_before_worker_start(cold):
    parent, _, _ = parent_fixture(cold, {})
    parent._metric_executor = NS()
    parent._start = lambda: pytest.fail("incompatible executor started")
    with pytest.raises(TypeError, match="metric executor"):
        parent.score(NS(), canceled=lambda: False,
                     physical_work=cold.codec.ReactiveWorkBindingV1((F1,)), scoring_work=True)


def test_disabled_process_has_no_reducer_probe_or_reply_field(cold):
    parent, sent, _ = parent_fixture(cold, dict(kind="score", request_id=3, generation=2, row={"sharpe": 2.0}))
    assert parent.score(NS(), canceled=lambda: False) == {"sharpe": 2.0}
    assert "scoring_work" not in sent[0]
    assert parent.scoring_work_snapshot() is parent.scoring_work_transport_snapshot() is None
    assert cold.scoring.worker_scoring_sidecar({}, object(), "session", 2) == {}


def test_sidecar_and_harvest_retain_capture_error_without_serializing_owner(cold):
    class Hostile:
        def __deepcopy__(self, memo):
            pytest.fail("arbitrary worker copy protocol executed")

    value, physical = scoring_packet(cold)
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    raw = Hostile()
    response = dict(kind="error", scoring_work=raw)
    observed = cold.scoring.harvest_scoring_response(response, binding, session_id="session",
        generation=2, request_id=3, worker_pid=os.getpid(), physical_capture=physical["capture"])
    assert observed.raw_owner is raw and observed.snapshot is None and observed.error is not None
    assert observed.transport["response"]["scoring_work"] is None
    original = LookupError("original")
    def fail():
        raise ArithmeticError("private getter")
    sidecar = cold.scoring.worker_scoring_sidecar(dict(scoring_work=True, request_id=3,
        physical_work=binding.to_payload()), NS(scoring_work_snapshot=fail), "session", 2, original=original)
    assert sidecar["scoring_work_error_type"] == "builtins.ArithmeticError"
    assert sidecar["scoring_work"]["capture"] is None
    assert "private" not in str(sidecar)


def test_pool_passes_scoring_only_when_opted_in(cold, monkeypatch):
    pool, marker, _, prepared, _ = pool_fixture(cold)
    options = []
    class Capture:
        def __init__(self, binding, **kwargs):
            options.append(kwargs)
        def metadata(self):
            return {"physical": True}
        def scoring_metadata(self):
            return {"scoring": True}
    monkeypatch.setattr(cold.bridge, "ReactiveWorkCaptureV1", Capture)
    payload = dict(
        score_metrics_present=True, score_sharpe=1.5, score_num_trades=0, score_total_return_pct=1.0,
        total_turnover=0.0, score_max_drawdown_pct=0.0, score_profit_factor=0.0,
        runtime_class="mock", native_entry_calls=1, bars_processed=6, python_callback_calls=6,
        gil_acquisitions=6, gil_policy="mock", context_copy_bytes=0, command_ingest_bytes=0,
        command_rows=0, command_rows_dropped=0, command_rows_quantized=0,
        python_callback_ns=0, context_projection_ns=0, command_ingest_ns=0, engine_ns=0, result_materialization_ns=0)
    runner = NS(reset=lambda: None, poisoned=False, run_scalar_window=lambda *a, **kw: payload)
    prepared.prepare_reactive_scalar_score = lambda *a, **kw: (runner, NS(context_mode="numeric"))
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    pool.score(marker, physical_work=binding)
    pool.score(marker, physical_work=binding, scoring_work=True)
    assert options == [{}, {"scoring": True}]
    assert pool.scoring_work_snapshot() == {"scoring": True}
