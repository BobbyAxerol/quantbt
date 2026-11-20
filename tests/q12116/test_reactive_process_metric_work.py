"""Cold source contracts only; no IPC, native execution or financial work."""
from __future__ import annotations

import ast
import builtins
from copy import deepcopy
import importlib.util
import os
from pathlib import Path
import pickle
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parents[2]
F1, F2, REV = "a" * 64, "b" * 64, "c" * 64
PID = 123
IDENTITY = dict(session_id="session", generation=2, request_id=3, worker_pid=PID)


@pytest.fixture
def cold(monkeypatch):
    package = "_q121_process_metric_work_cold"
    for suffix in ("", ".optimization", ".backends", ".metrics"):
        module = ModuleType(package + suffix)
        module.__path__ = []
        monkeypatch.setitem(sys.modules, module.__name__, module)
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {"quantbt", "_quantbt_native", "numba", "optuna"}, name
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    monkeypatch.setattr(os, "register_at_fork", lambda **kwargs: None)
    modules = NS()
    for name, suffix in (("physical", "optimization.reactive_native_work"),
                         ("process", "backends.reactive_process_work"),
                         ("scoring", "backends.reactive_process_scoring"),
                         ("core", "metrics.work_capture"),
                         ("metric", "backends.reactive_process_metric_work")):
        path = ROOT / "src/quantbt" / (suffix.replace(".", "/") + ".py")
        spec = importlib.util.spec_from_file_location(package + "." + suffix, path)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        setattr(modules, name, module)
    return modules


def binding(cold, *, batch=False):
    return cold.physical.ReactiveWorkBindingV1((F1, F2), REV) if batch else (
        cold.physical.ReactiveWorkBindingV1((F1,)))


def settings(cold, maximum=256):
    return dict(schema=cold.metric.REQUEST_SCHEMA, producer_revision=REV, maximum_records=maximum)


def packet(cold, *, outcome="COMPLETE", count=0):
    rows = tuple(cold.core.MetricWorkRecordV1(index, None, "pure.report", "report_request",
        binding=F1, outcome=outcome,
        exception_type="builtins.LookupError" if outcome in {"FAILED", "CANCELLED"} else None)
        for index in range(1, count + 1))
    capture = cold.core.MetricWorkSnapshotV1("session/2/3/metric", REV, F1, PID,
                                            256, rows, True).metadata()
    envelope = dict(schema=cold.metric.SCHEMA, **IDENTITY, binding=binding(cold).to_payload(),
                    settings=settings(cold), capture=capture, capture_error_type=None)
    physical = dict(binding=binding(cold).to_payload(), producer_pid=PID,
                    execution_outcome="COMPLETE")
    return envelope, physical


def validate(cold, envelope, physical, **identity):
    return cold.metric.validate_process_metric_work(envelope, binding(cold), settings(cold),
        physical_capture=physical, **{**IDENTITY, **identity})


def harvest(cold, response, physical):
    return cold.metric.harvest_metric_response(response, binding(cold), settings(cold),
                                              physical_capture=physical, **IDENTITY)


def worker_request(cold):
    return dict(metric_work=settings(cold), physical_work=binding(cold).to_payload(), request_id=3)


def test_exports_and_existing_harvest_type(cold):
    assert cold.metric.SCHEMA == "quantbt.reactive.process_metric_work.v1"
    assert cold.metric.REQUEST_SCHEMA == "quantbt.metric_work.request.v1"
    assert cold.metric.ScoringHarvest is cold.scoring.ScoringHarvest
    assert "detach_metric_payload" in cold.metric.__all__


def test_disabled_does_not_probe_binding_executor_or_capture(cold, monkeypatch):
    class NoProbe:
        def __getattribute__(self, name):
            pytest.fail("disabled path probed " + name)

    def forbidden(**kwargs):
        pytest.fail("disabled capture entered")

    monkeypatch.setattr(cold.core, "capture_metric_work", forbidden)
    assert cold.metric.validate_metric_request(None, NoProbe(), NoProbe()) is None
    for request in ({}, {"metric_work": None}):
        assert cold.metric.begin_worker_metric_work(request, None, None) is None
        assert cold.metric.finish_worker_metric_work(None, request, None, None) == {}


@pytest.mark.parametrize("change", [
    lambda p: p.update(extra=1), lambda p: p.pop("schema"), lambda p: p.update(schema="future"),
    lambda p: p.update(producer_revision="C" * 64), lambda p: p.update(producer_revision="a" * 63),
    lambda p: p.update(producer_revision=1), lambda p: p.update(maximum_records=True),
    lambda p: p.update(maximum_records=0), lambda p: p.update(maximum_records=257),
    lambda p: p.update(maximum_records=1.0),
])
def test_request_rejects_inexact_or_unknown_settings(cold, change):
    source = settings(cold)
    change(source)
    with pytest.raises(ValueError):
        cold.metric.validate_metric_request(source, binding(cold))


@pytest.mark.parametrize("value", [False, True, 0, 1, [], "on"])
def test_request_is_not_a_boolean_flag(cold, value):
    with pytest.raises(ValueError):
        cold.metric.validate_metric_request(value, binding(cold))


def test_request_binding_capability_and_detachment_are_exact(cold):
    class Text(str):
        pass

    source = settings(cold)
    copied = cold.metric.validate_metric_request(source, binding(cold),
        NS(metric_work_schema="quantbt.metric_work.capture.v1"))
    assert copied == source and copied is not source
    copied["maximum_records"] = 1
    assert source["maximum_records"] == 256
    for executor in (NS(), NS(metric_work_schema=True), NS(metric_work_schema="future"),
                     NS(metric_work_schema=Text("quantbt.metric_work.capture.v1"))):
        with pytest.raises(TypeError):
            cold.metric.validate_metric_request(source, binding(cold), executor)
    for declared in (None, binding(cold).to_payload(), binding(cold, batch=True)):
        with pytest.raises(TypeError):
            cold.metric.validate_metric_request(source, declared)


def test_metric_detacher_supports_256_records_without_widening_generic_guard(cold):
    envelope, physical = packet(cold, count=256)
    with pytest.raises(ValueError):
        cold.process.detach_process_work_candidate(envelope)
    original = deepcopy(envelope)
    result = validate(cold, envelope, physical)
    assert len(result["capture"]["records"]) == 256
    assert pickle.loads(pickle.dumps(result)) == result
    result["capture"]["records"][0]["source"] = "changed"
    assert envelope == original


@pytest.mark.parametrize("value", [1.0, float("nan"), (), b"bytes", 1 << 64,
    -(1 << 63) - 1, "x" * 2049, [None] * 257, {str(i): None for i in range(65)}])
def test_metric_detacher_rejects_unbounded_or_nonprimitive_values(cold, value):
    with pytest.raises(ValueError):
        cold.metric.detach_metric_payload(value)


def test_metric_detacher_never_calls_arbitrary_protocols_or_accepts_subclasses(cold):
    class Hostile:
        def __deepcopy__(self, memo):
            pytest.fail("deepcopy protocol")

        def __reduce__(self):
            pytest.fail("pickle protocol")

        def metadata(self):
            pytest.fail("metadata protocol")

    class Text(str):
        pass

    class Mapping(dict):
        pass

    for value in (Hostile(), Text("x"), Mapping(a=1), {Text("a"): 1}):
        with pytest.raises(ValueError):
            cold.metric.detach_metric_payload(value)


def test_metric_detacher_exact_node_depth_text_and_encoded_bounds(cold):
    detach = cold.metric.detach_metric_payload
    assert detach([list(range(256)) for _ in range(255)])
    with pytest.raises(ValueError, match="node/depth"):
        detach([list(range(256)) for _ in range(256)])
    nested = None
    for _ in range(16):
        nested = [nested]
    assert detach(nested) == nested
    with pytest.raises(ValueError, match="node/depth"):
        detach([nested])
    assert detach("x" * 2048) == "x" * 2048
    with pytest.raises(ValueError, match="encoded"):
        detach(["\u2603" * 2048] * 256)


@pytest.mark.parametrize("field,bad", [
    ("session_id", "foreign"), ("session_id", ""), ("session_id", "x" * 2049),
    ("generation", True), ("generation", 3), ("generation", 2.0),
    ("request_id", 4), ("request_id", False), ("worker_pid", PID + 1),
    ("worker_pid", True), ("worker_pid", 0), ("worker_pid", 1 << 64),
])
def test_stale_and_coerced_process_ids_precede_core_parser(cold, monkeypatch, field, bad):
    envelope, physical = packet(cold)
    envelope[field] = bad

    def forbidden(*args, **kwargs):
        pytest.fail("core parser reached before process identity check")

    monkeypatch.setattr(cold.core.MetricWorkSnapshotV1, "from_payload", forbidden)
    with pytest.raises(ValueError):
        validate(cold, envelope, physical)


@pytest.mark.parametrize("field,bad", [("session_id", ""), ("generation", True),
    ("generation", 0), ("request_id", -1), ("worker_pid", True), ("worker_pid", 1 << 64)])
def test_invalid_expected_identity_cannot_authorize_same_invalid_actual(cold, field, bad):
    envelope, physical = packet(cold)
    envelope[field] = bad
    with pytest.raises(ValueError):
        validate(cold, envelope, physical, **{field: bad})


@pytest.mark.parametrize("target,field,bad", [
    ("capture", "run_id", "foreign/2/3/metric"), ("capture", "producer_revision", F2),
    ("capture", "binding", F2), ("capture", "producer_pid", PID + 1),
    ("capture", "producer_pid", True), ("capture", "maximum_records", True),
    ("capture", "maximum_records", 255), ("capture", "capture_closed", False),
    ("capture", "capture_closed", 1), ("physical", "producer_pid", True),
    ("physical", "producer_pid", PID + 1),
])
def test_all_producer_identity_and_lifecycle_checks_precede_parser(
        cold, monkeypatch, target, field, bad):
    envelope, physical = packet(cold)
    (envelope["capture"] if target == "capture" else physical)[field] = bad

    def forbidden(*args, **kwargs):
        pytest.fail("core parser reached before producer identity check")

    monkeypatch.setattr(cold.core.MetricWorkSnapshotV1, "from_payload", forbidden)
    with pytest.raises(ValueError):
        validate(cold, envelope, physical)


@pytest.mark.parametrize("bad", [None, F2, True, 1])
def test_each_remote_record_binding_precedes_core_parser(cold, monkeypatch, bad):
    envelope, physical = packet(cold, count=1)
    envelope["capture"]["records"][0]["binding"] = bad

    def forbidden(*args, **kwargs):
        pytest.fail("core parser reached before record/request binding check")

    monkeypatch.setattr(cold.core.MetricWorkSnapshotV1, "from_payload", forbidden)
    with pytest.raises(ValueError, match="record/request binding mismatch"):
        validate(cold, envelope, physical)
    response = dict(kind="score", metric_work=envelope)
    result = harvest(cold, response, physical)
    assert result.snapshot is None and isinstance(result.error, ValueError)
    assert result.transport["response"]["metric_work"] == envelope
    assert result.transport["response"]["metric_work"] is not envelope


def test_worker_capture_fault_never_certifies_a_returned_score(cold):
    envelope, physical = packet(cold, count=1)
    envelope["capture"]["capture_error_type"] = "builtins.RuntimeError"
    rejected = harvest(cold, dict(kind="score", metric_work=envelope), physical)
    assert rejected.snapshot is None and isinstance(rejected.error, ValueError)
    assert rejected.transport["response"]["metric_work"] == envelope
    retained = harvest(cold, dict(kind="error", metric_work=envelope), physical)
    assert retained.error is None and retained.snapshot == envelope


@pytest.mark.parametrize("change", [
    lambda p, c: p.update(extra=1), lambda p, c: p.pop("capture_error_type"),
    lambda p, c: p.update(schema="future"), lambda p, c: p.update(settings=None),
    lambda p, c: p["settings"].update(maximum_records=255),
    lambda p, c: p["binding"].update(request_fingerprints=[F2]),
    lambda p, c: p["binding"].update(request_fingerprints=(F1,)),
    lambda p, c: c["binding"].update(request_fingerprints=[F2]),
    lambda p, c: p.update(capture_error_type=""),
    lambda p, c: p.update(capture_error_type="unqualified"),
    lambda p, c: p.update(capture_error_type="x" * 1025),
    lambda p, c: p.update(capture_error_type=True),
    lambda p, c: p["capture"].update(scored_bars=0),
    lambda p, c: p["capture"].update(six_counter_complete=0),
    lambda p, c: p["capture"].update(whole_study_qualified=True),
])
def test_envelope_settings_binding_flags_and_errors_are_strict(cold, change):
    envelope, physical = packet(cold)
    change(envelope, physical)
    original = deepcopy((envelope, physical))
    with pytest.raises((ValueError, TypeError)):
        validate(cold, envelope, physical)
    assert (envelope, physical) == original


def test_envelope_and_settings_subclasses_are_not_normalized(cold):
    class Text(str):
        pass

    class Mapping(dict):
        pass

    envelope, physical = packet(cold)
    keyed = deepcopy(envelope)
    keyed[Text("schema")] = keyed.pop("schema")
    variants = [Mapping(envelope), keyed, {**envelope, "schema": Text(envelope["schema"])},
                {**envelope, "settings": Mapping(envelope["settings"])},
                {**envelope, "binding": Mapping(envelope["binding"])}]
    for value in variants:
        with pytest.raises(ValueError):
            validate(cold, value, physical)


def test_closed_empty_is_observed_zero_but_missing_is_unknown(cold):
    envelope, physical = packet(cold)
    accepted = harvest(cold, dict(kind="score", metric_work=envelope), physical)
    assert accepted.error is None and accepted.snapshot["capture"]["records"] == []
    envelope["capture"] = None
    rejected = harvest(cold, dict(kind="error", metric_work=envelope), physical)
    assert rejected.snapshot is None and rejected.error is not None
    envelope["capture_error_type"] = "builtins.RuntimeError"
    unknown = harvest(cold, dict(kind="error", metric_work=envelope), physical)
    assert unknown.error is None and unknown.snapshot["capture"] is None
    assert unknown.transport["producer_capture_error_type"] == "builtins.RuntimeError"
    assert harvest(cold, dict(kind="score", metric_work=envelope), physical).snapshot is None


@pytest.mark.parametrize("outcome", ["PARTIAL", "FAILED", "CANCELLED"])
def test_error_prefix_is_preserved_but_score_cannot_claim_failed_records(cold, outcome):
    envelope, physical = packet(cold, outcome=outcome, count=1)
    failed = harvest(cold, dict(kind="error", metric_work=envelope), physical)
    assert failed.error is None and failed.snapshot["capture"]["records"][0]["outcome"] == outcome
    scored = harvest(cold, dict(kind="score", metric_work=envelope), physical)
    assert scored.snapshot is None and isinstance(scored.error, ValueError)
    assert scored.transport["response"]["metric_work"] == envelope


def test_capture_error_does_not_replace_original_error_response_and_keeps_raw(cold):
    envelope, physical = packet(cold, count=1)
    envelope["capture_error_type"] = "builtins.ArithmeticError"
    original = dict(kind="error", error="original failure", metric_work=envelope)
    before = deepcopy(original)
    result = harvest(cold, original, physical)
    assert result.error is None and result.snapshot == envelope
    assert original == before
    scored = harvest(cold, dict(kind="score", metric_work=envelope), physical)
    assert scored.snapshot is None and scored.error is not None
    assert scored.raw_owner is envelope
    assert scored.transport["response"]["metric_work"] == envelope
    assert scored.transport["validation_error_type"] == "builtins.ValueError"


def test_raw_is_retained_before_validation_and_rejected_owner_is_never_accepted(cold):
    envelope, physical = packet(cold)
    envelope["generation"] = 1
    response = dict(request_id=99, generation=1, kind="score", metric_work=envelope)
    for result in (harvest(cold, response, physical), cold.metric.reject_metric_response(response)):
        assert result.snapshot is None and isinstance(result.error, ValueError)
        assert result.raw_owner is envelope
        assert result.transport["response"]["metric_work"] == envelope
        assert result.transport["response"]["metric_work"] is not envelope
    assert cold.metric.reject_metric_response(response).transport["response"]["request_id"] == 99
    missing = harvest(cold, dict(kind="error"), physical)
    assert missing.snapshot is None and missing.transport["response"]["metric_work"] is None


def test_rejection_preserves_bounded_error_identity_even_without_a_capture(cold):
    envelope, _ = packet(cold)
    envelope.update(capture=None, capture_error_type="builtins.LookupError")
    result = cold.metric.reject_metric_response(dict(kind="error", metric_work=envelope))
    assert result.snapshot is None
    assert result.transport["producer_capture_error_type"] == "builtins.LookupError"
    assert result.transport["response"]["metric_work"] == envelope


@pytest.mark.parametrize("kind", [None, True, 1, "future"])
def test_unknown_response_kind_cannot_authorize_a_failed_prefix(cold, kind):
    envelope, physical = packet(cold, outcome="FAILED", count=1)
    result = harvest(cold, dict(kind=kind, metric_work=envelope), physical)
    assert result.snapshot is None and isinstance(result.error, ValueError)
    assert result.transport["response"]["metric_work"] == envelope


def test_worker_enters_nested_scope_with_exact_identity_and_finalizes_once(cold):
    request = worker_request(cold)
    before = deepcopy(request)
    with cold.core.capture_metric_work(run_id="outer", producer_revision=REV) as outer:
        state = cold.metric.begin_worker_metric_work(request, "session", 2)
        assert state.finalized is None and state.settings is not request["metric_work"]
        with cold.core.metric_work_scope("pure.report", "report_request"):
            pass
        result = cold.metric.finish_worker_metric_work(state, request, "session", 2)
        assert cold.metric.finish_worker_metric_work(state, {}, None, None) is result
        assert cold.core.current_metric_capture() is outer
    assert outer.snapshot().records == ()
    assert request == before and set(result) == {"metric_work"}
    envelope = result["metric_work"]
    assert envelope["capture"]["run_id"] == "session/2/3/metric"
    assert envelope["capture"]["producer_revision"] == REV
    assert envelope["capture"]["binding"] == F1
    assert envelope["capture"]["maximum_records"] == 256
    assert envelope["capture"]["producer_pid"] == os.getpid()
    assert envelope["capture"]["capture_closed"] is True
    assert envelope["capture_error_type"] is None
    assert len(envelope["capture"]["records"]) == 1
    assert state.cm is state.cap is None


def test_worker_preserves_samples_without_converting_to_scored_bars(cold):
    request = worker_request(cold)
    state = cold.metric.begin_worker_metric_work(request, "session", 2)
    with cold.core.metric_work_scope("pure.support", "return_sample_support") as handle:
        handle.record_sample_count(7)
    capture = cold.metric.finish_worker_metric_work(state, request, "session", 2)["metric_work"]["capture"]
    assert capture["records"][0]["sample_count"] == 7
    assert capture["scored_bars"] is None
    assert capture["six_counter_complete"] is capture["whole_study_qualified"] is False


@pytest.mark.parametrize("where", ["close", "snapshot", "metadata"])
@pytest.mark.parametrize("original_error", [False, True])
def test_finalization_failures_close_once_keep_prefix_and_note_original(
        cold, monkeypatch, where, original_error):
    envelope, _ = packet(cold)
    events = []

    def metadata():
        events.append("metadata")
        if where == "metadata":
            raise LookupError("metadata")
        return deepcopy(envelope["capture"])

    class Owner:
        def snapshot(self):
            events.append("snapshot")
            if where == "snapshot":
                raise LookupError("snapshot")
            return NS(metadata=metadata)

    class Context:
        def __enter__(self):
            return Owner()

        def __exit__(self, *args):
            events.append("close")
            if where == "close":
                raise ArithmeticError("close")

    monkeypatch.setattr(cold.core, "capture_metric_work", lambda **kwargs: Context())
    request = worker_request(cold)
    state = cold.metric.begin_worker_metric_work(request, "session", 2)
    original = RuntimeError("original") if original_error else None
    result = cold.metric.finish_worker_metric_work(state, request, "session", 2, original=original)
    assert cold.metric.finish_worker_metric_work(state, request, "session", 2) is result
    assert events.count("close") == events.count("snapshot") == 1
    expected = "builtins.ArithmeticError" if where == "close" else "builtins.LookupError"
    assert result["metric_work"]["capture_error_type"] == expected
    assert (result["metric_work"]["capture"] is not None) == (where == "close")
    assert state.cm is state.cap is None
    if original is not None:
        assert any(expected in note for note in original.__notes__)
        assert str(original) == "original"


def test_begin_failure_is_explicit_unknown_not_empty_capture(cold, monkeypatch):
    def fail(**kwargs):
        raise LookupError("begin failed")

    monkeypatch.setattr(cold.core, "capture_metric_work", fail)
    request = worker_request(cold)
    with pytest.raises(LookupError) as caught:
        cold.metric.begin_worker_metric_work(request, "session", 2)
    result = cold.metric.finish_worker_metric_work(None, request, "session", 2, original=caught.value)
    assert result["metric_work"]["capture"] is None
    assert result["metric_work"]["capture_error_type"] == "builtins.LookupError"
    assert cold.metric.finish_worker_metric_work(None, request, "session", 2)["metric_work"][
        "capture_error_type"] == "builtins.RuntimeError"


def test_malformed_request_evidence_does_not_mask_original_or_skip_close(cold):
    request = worker_request(cold)
    state = cold.metric.begin_worker_metric_work(request, "session", 2)
    request["physical_work"] = object()
    original = LookupError("original")
    result = cold.metric.finish_worker_metric_work(state, request, "session", 2, original=original)
    assert result["metric_work"]["binding"] is None
    assert result["metric_work"]["capture"]["capture_closed"] is True
    assert result["metric_work"]["capture_error_type"] == "builtins.ValueError"
    assert "builtins.ValueError" in original.__notes__[0]
    assert cold.core.current_metric_capture() is None
    assert state.cm is state.cap is None


def test_unclosed_snapshot_is_retained_as_failure_not_observed_zero(cold, monkeypatch):
    envelope, _ = packet(cold)
    envelope["capture"]["capture_closed"] = False

    class Context:
        def __enter__(self):
            return NS(snapshot=lambda: NS(metadata=lambda: envelope["capture"]))

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(cold.core, "capture_metric_work", lambda **kwargs: Context())
    request = worker_request(cold)
    state = cold.metric.begin_worker_metric_work(request, "session", 2)
    original = LookupError("original")
    result = cold.metric.finish_worker_metric_work(state, request, "session", 2, original=original)
    assert result["metric_work"]["capture"] == envelope["capture"]
    assert result["metric_work"]["capture_error_type"] == "builtins.RuntimeError"
    assert "builtins.RuntimeError" in original.__notes__[0]


@pytest.mark.parametrize("has_original", [False, True])
def test_control_flow_close_error_has_original_priority_and_memoized_custody(
        cold, monkeypatch, has_original):
    envelope, _ = packet(cold)
    events = []

    class Context:
        def __enter__(self):
            return NS(snapshot=lambda: NS(metadata=lambda: envelope["capture"]))

        def __exit__(self, *args):
            events.append("close")
            raise KeyboardInterrupt("telemetry")

    monkeypatch.setattr(cold.core, "capture_metric_work", lambda **kwargs: Context())
    request = worker_request(cold)
    state = cold.metric.begin_worker_metric_work(request, "session", 2)
    if has_original:
        original = RuntimeError("original")
        cold.metric.finish_worker_metric_work(state, request, "session", 2, original=original)
        assert "builtins.KeyboardInterrupt" in original.__notes__[0]
    else:
        with pytest.raises(KeyboardInterrupt):
            cold.metric.finish_worker_metric_work(state, request, "session", 2)
    result = cold.metric.finish_worker_metric_work(state, request, "session", 2)
    assert events == ["close"]
    assert result["metric_work"]["capture_error_type"] == "builtins.KeyboardInterrupt"


def test_helper_is_small_and_does_not_own_a_process_or_native_channel():
    path = ROOT / "src/quantbt/backends/reactive_process_metric_work.py"
    source = path.read_text()
    assert len(source.splitlines()) < 350
    tree = ast.parse(source)
    imports = [node for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))]
    names = [alias.name for node in imports for alias in node.names]
    assert not {"multiprocessing", "subprocess", "_quantbt_native", "numpy", "optuna"} & set(names)
