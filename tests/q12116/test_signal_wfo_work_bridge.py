"""Exact Python adapter bodies with pure doubles, never native/account imports."""

import ast
import builtins
from copy import deepcopy
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from numbers import Integral, Real
from pathlib import Path
import sys
from types import MethodType, ModuleType, SimpleNamespace as NS

import numpy as np
import pytest

from .test_signal_wfo_work import work_fixture, unknown_tail

ROOT = Path(__file__).resolve().parents[2]
FUTURE_ANNOTATIONS = __import__("__future__").annotations.compiler_flag


@pytest.fixture
def bridge(monkeypatch):
    original = builtins.__import__

    def cold_import(name, *args, **kwargs):
        if (name == "_quantbt_native" or name.startswith("numba")
                or name.startswith("quantbt.core") or name.startswith("quantbt.account")):
            raise AssertionError("cold signal-WFO tests cannot import execution owners")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", cold_import)
    module = ModuleType("_q121_signal_wfo_work_cold")
    module.__package__ = "quantbt.backends"
    path = ROOT / "src/quantbt/backends/target_wfo_work.py"
    exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)
    return module


def runtime(monkeypatch, bridge):
    events = []
    controls = NS(native_failure=None, snapshot_failure=None, adapt_failure=None,
                  matrix_failure=None, matrix_mode=None, terminal_mode=None)

    class Snapshot:
        def __init__(self, payload): self.payload = deepcopy(payload)
        @property
        def call_id(self): return self.payload["call_id"]
        def as_dict(self):
            events.append("snapshot_dict")
            return deepcopy(self.payload)

    class ForeignSnapshot(Snapshot):
        pass

    class Capsule:
        def __init__(self, *, max_rows):
            events.append("capsule")
            self.max_rows, self.payload = max_rows, None
        def snapshot(self):
            events.append("snapshot")
            if controls.snapshot_failure is not None: raise controls.snapshot_failure
            assert self.payload is not None
            if controls.terminal_mode == "foreign_type": return ForeignSnapshot(self.payload)
            payload = deepcopy(self.payload)
            if controls.terminal_mode == "target_schema":
                payload["schema"] = bridge.TargetWfoWorkSnapshot.SCHEMA
            if controls.terminal_mode == "noncomplete_call":
                payload["call_status"] = "FAILED"
                for row in payload["rows"]: row["output_ordinal"] = None
            return Snapshot(payload)

    class BatchCore:
        rows, bars, intent_ingest_bytes, per_fold = 2, 10, 160, False
        intent_fingerprint = "b" * 64
        def __init__(self): self.work_candidate_ids = [22, 11]

    class Matrix:
        def __init__(self, payload):
            self.payload = deepcopy(payload)
            if controls.matrix_mode == "missing_getter": self.actual_signal_work_v1 = None
        def actual_signal_work_v1(self):
            events.append("matrix_work")
            if controls.matrix_failure is not None: raise controls.matrix_failure
            if controls.matrix_mode == "foreign_type": return ForeignSnapshot(self.payload)
            payload = deepcopy(self.payload)
            if controls.matrix_mode == "foreign_id": payload["call_id"] += 1
            if controls.matrix_mode == "bool_id": payload["call_id"] = True
            return Snapshot(payload)
        def actual_work_v1(self):
            raise AssertionError("signal capture must not use the target matrix getter")

    class RuntimeCore:
        work_runtime_id, generation, closed, calls = 17, 4, False, 0
        def execute(self, batch, selected=None, **kwargs):
            self.calls += 1
            retention = "score" if selected is None else "audit"
            events.append(("execute", retention, batch, selected, kwargs))
            roster = tuple((candidate, fold) for fold in (20, 10)
                           for candidate in batch.work_candidate_ids
                           if selected is None or candidate in selected)
            payload, _ = work_fixture(retention=retention, roster=roster,
                generation=self.generation, runtime_id=self.work_runtime_id, call_id=70 + self.calls)
            if controls.native_failure is not None:
                unknown_tail(payload, call_status="FAILED" if isinstance(
                    controls.native_failure, Exception) else "UNWOUND")
            capsule = kwargs.get("work_capture")
            if capsule is not None:
                assert type(capsule) is Capsule
                capsule.payload = payload
            if controls.native_failure is not None: raise controls.native_failure
            return Matrix(payload)
        def score_prepared(self, batch, **kwargs): return self.execute(batch, **kwargs)
        def audit_prepared(self, batch, selected, fingerprint, **kwargs):
            if fingerprint != batch.intent_fingerprint:
                raise ValueError("foreign intent fingerprint")
            return self.execute(batch, selected, **kwargs)
        def reset(self):
            events.append("reset")
            self.generation += 1

    native = NS(SIGNAL_WFO_ACTUAL_WORK_SCHEMA_VERSION=1,
        capabilities=lambda: {"native_wfo_signal_actual_work_v1": True},
        NativeWfoRuntimeV2=RuntimeCore, NativeWfoPreparedSignalBatchV2=BatchCore,
        NativeSignalWfoWorkCaptureV1=Capsule, NativeSignalWfoWorkSnapshotV1=Snapshot)
    monkeypatch.setitem(sys.modules, "_quantbt_native", native)
    result = object()

    def adapt(matrix):
        events.append("adapt")
        if controls.adapt_failure is not None: raise controls.adapt_failure
        return result

    def identity(generation):
        return NS(session_id="session", generation=generation,
                  next_generation=lambda: identity(generation + 1))

    path = ROOT / "src/quantbt/backends/native_wfo.py"
    tree = ast.parse(path.read_bytes())
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
               and node.name == "NativeWfoRuntimeV2")
    batch_cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                     and node.name == "NativeWfoPreparedSignalBatchV2")
    names = {"score_prepared_batch", "audit_prepared_batch", "score_shared", "score_per_fold",
             "audit_shared", "audit_per_fold", "_validate_prepared_batch", "_check_batch_budget", "reset"}
    nodes = [node for node in cls.body if getattr(node, "name", None) in names]
    assert {node.name for node in nodes} == names
    support = ROOT / "src/quantbt/backends/native_wfo_support.py"
    helper_names = {"_candidate_ids", "_signal_audit_preflight", "_validate_signal_batch", "_signal_batch_budget"}
    helpers = [node for node in ast.parse(support.read_bytes()).body
               if isinstance(node, ast.FunctionDef) and node.name in helper_names]
    assert {node.name for node in helpers} == helper_names
    module = ModuleType("_q121_signal_wfo_runtime_cold")
    monkeypatch.setitem(sys.modules, module.__name__, module)
    namespace = module.__dict__
    namespace.update(dataclass=dataclass, np=np, Decimal=Decimal, InvalidOperation=InvalidOperation,
        Integral=Integral, Real=Real, NativeWfoMetricMatrixV2=NS(_from_core=adapt),
        signal_wfo_work_result=bridge.signal_wfo_work_result,
        signal_wfo_work_preflight=bridge.signal_wfo_work_preflight,
        _estimated_runner_market_bytes=lambda runner: 0)
    exec(compile(ast.Module(body=[batch_cls, *helpers, *nodes], type_ignores=[]),
                 str(path), "exec", flags=FUTURE_ANNOTATIONS), namespace)
    batch = namespace["NativeWfoPreparedSignalBatchV2"](BatchCore(), "a" * 64, "session")
    owner = NS(_core=RuntimeCore(), _identity=identity(4), closed=False, plan_fingerprint="a" * 64,
        folds=(NS(fold_id=20), NS(fold_id=10)), runner=NS(full_runner=NS(idx=range(10))), workers=2,
        runtime_budget=NS(require_preflight=lambda **kwargs: events.append(("preflight", kwargs))))
    for name in names: setattr(owner, name, MethodType(namespace[name], owner))
    return owner, batch, events, result, native, controls


def executions(events):
    return [event for event in events if type(event) is tuple and event[0] == "execute"]


@pytest.mark.parametrize("audit", [False, True])
@pytest.mark.parametrize("enabled", [False, True])
def test_exact_adapters_preserve_output_and_single_crossing(monkeypatch, bridge, audit, enabled):
    owner, batch, events, result, _, _ = runtime(monkeypatch, bridge)
    capture = bridge.SignalWfoWorkCapture() if enabled else None
    if audit:
        actual = owner.audit_prepared_batch(batch, selected_candidate_ids=(22,),
            expected_intent_fingerprint="b" * 64, work_capture=capture)
    else:
        actual = owner.score_prepared_batch(batch, work_capture=capture)
    assert actual is result and len(executions(events)) == 1
    if enabled:
        assert executions(events)[0][-1] == {"work_capture": capture.native_capsule}
        assert events.index("snapshot") < events.index("snapshot_dict") < events.index("matrix_work") < events.index("adapt")
        assert capture.execution_crossings == 1 and capture.execution_outcome == "COMPLETE"
        assert type(capture.snapshot()) is bridge.SignalWfoWorkSnapshot
        assert capture.snapshot().route == "GENERIC_EXECUTION"
        assert capture.snapshot().capture_complete
        assert len(capture.snapshot().rows) == (2 if audit else 4)
        if not audit: assert [row.output_ordinal for row in capture.snapshot().rows] == [3, 1, 2, 0]
    else:
        assert executions(events)[0][-1] == {}
        assert not {"capsule", "snapshot", "snapshot_dict", "matrix_work"}.intersection(
            event for event in events if type(event) is str)


def test_default_none_does_not_inspect_capability_or_allocate_capture(monkeypatch, bridge):
    owner, batch, events, result, native, _ = runtime(monkeypatch, bridge)
    def forbidden(*args, **kwargs): raise AssertionError("optional capture touched on default branch")
    native.SIGNAL_WFO_ACTUAL_WORK_SCHEMA_VERSION = False
    native.capabilities = forbidden
    native.NativeSignalWfoWorkCaptureV1 = forbidden
    monkeypatch.setattr(bridge.SignalWfoWorkCapture, "__init__", forbidden)
    assert owner.score_prepared_batch(batch) is result
    assert owner.audit_prepared_batch(batch, selected_candidate_ids=(22,),
        expected_intent_fingerprint="b" * 64) is result
    assert len(executions(events)) == 2
    assert all(event[-1] == {} for event in executions(events))


@pytest.mark.parametrize("missing", ["module", "marker", "capabilities"])
def test_missing_signal_capability_fails_before_native_dispatch(monkeypatch, bridge, missing):
    owner, batch, events, _, native, _ = runtime(monkeypatch, bridge)
    if missing == "module": monkeypatch.delitem(sys.modules, "_quantbt_native")
    elif missing == "marker": del native.SIGNAL_WFO_ACTUAL_WORK_SCHEMA_VERSION
    else: del native.capabilities
    capture = bridge.SignalWfoWorkCapture()
    with pytest.raises(ValueError, match="capability unavailable"):
        owner.score_prepared_batch(batch, work_capture=capture)
    assert not executions(events) and "capsule" not in events
    assert capture.status == "ERROR" and capture.pre_execution_exception_type == "builtins.ValueError"
    assert capture.execution_crossings == 0 and capture.native_capsule is None


@pytest.mark.parametrize("marker", [None, 0, 2, True, "1", 1.0])
def test_wrong_marker_is_not_inferred_from_native_version(monkeypatch, bridge, marker):
    owner, batch, events, _, native, _ = runtime(monkeypatch, bridge)
    native.SIGNAL_WFO_ACTUAL_WORK_SCHEMA_VERSION = marker
    native.__version__ = "0.4.4"
    capture = bridge.SignalWfoWorkCapture()
    with pytest.raises(ValueError, match="capability version"):
        owner.score_prepared_batch(batch, work_capture=capture)
    assert not executions(events) and "capsule" not in events and capture.status == "ERROR"


@pytest.mark.parametrize("capabilities", [None, [], {"native_wfo_signal_actual_work_v1"}, {},
    {"native_wfo_signal_actual_work_v1": False}, {"native_wfo_signal_actual_work_v1": 1},
    {"native_wfo_signal_actual_work_v1": "true"}, {"native_wfo_actual_work_v1": True}])
def test_general_capability_requires_exact_true(monkeypatch, bridge, capabilities):
    owner, batch, events, _, native, _ = runtime(monkeypatch, bridge)
    native.capabilities = lambda: capabilities
    capture = bridge.SignalWfoWorkCapture()
    with pytest.raises(ValueError, match="capability unavailable"):
        owner.score_prepared_batch(batch, work_capture=capture)
    assert not executions(events) and "capsule" not in events


@pytest.mark.parametrize("name", ["NativeWfoRuntimeV2", "NativeWfoPreparedSignalBatchV2",
    "NativeSignalWfoWorkCaptureV1", "NativeSignalWfoWorkSnapshotV1"])
def test_missing_advertised_class_is_not_coerced(monkeypatch, bridge, name):
    owner, batch, events, _, native, _ = runtime(monkeypatch, bridge)
    setattr(native, name, lambda: None)
    with pytest.raises(TypeError, match="missing class"):
        owner.score_prepared_batch(batch, work_capture=bridge.SignalWfoWorkCapture())
    assert not executions(events) and "capsule" not in events


@pytest.mark.parametrize("which", ["runtime", "batch"])
def test_native_owner_subclasses_are_not_interchangeable(monkeypatch, bridge, which):
    owner, batch, events, _, native, _ = runtime(monkeypatch, bridge)
    if which == "runtime":
        owner._core = type("ForeignRuntime", (native.NativeWfoRuntimeV2,), {})()
    else:
        batch._core = type("ForeignBatch", (native.NativeWfoPreparedSignalBatchV2,), {})()
    with pytest.raises(TypeError, match="owner type mismatch"):
        owner.score_prepared_batch(batch, work_capture=bridge.SignalWfoWorkCapture())
    assert not executions(events) and "capsule" not in events


@pytest.mark.parametrize("foreign", ["target", "subclass", "native_capsule"])
def test_capture_types_are_not_coerced_or_cross_routed(monkeypatch, bridge, foreign):
    owner, batch, events, _, native, _ = runtime(monkeypatch, bridge)
    capture = (bridge.TargetWfoWorkCapture() if foreign == "target" else
               type("Derived", (bridge.SignalWfoWorkCapture,), {})() if foreign == "subclass" else
               native.NativeSignalWfoWorkCaptureV1(max_rows=4))
    with pytest.raises(TypeError, match="must be SignalWfoWorkCapture"):
        owner.score_prepared_batch(batch, work_capture=capture)
    assert not executions(events)
    signal = bridge.SignalWfoWorkCapture()
    with pytest.raises(TypeError, match="must be TargetWfoWorkCapture"):
        with bridge.target_wfo_work_invocation(owner, batch, retention="score", capture=signal):
            pytest.fail("foreign capture entered target invocation")


@pytest.mark.parametrize("mutation", ["capacity", "foreign_session", "foreign_plan", "closed_batch",
    "closed_runtime", "duplicate_ids", "tuple_ids", "missing_id", "bool_id", "float_id",
    "duplicate_folds", "invalid_generation", "invalid_runtime_id"])
def test_preflight_failures_do_not_dispatch_or_allocate_capsules(monkeypatch, bridge, mutation):
    owner, batch, events, _, _, _ = runtime(monkeypatch, bridge)
    capture = bridge.SignalWfoWorkCapture(max_rows=3 if mutation == "capacity" else 4)
    if mutation == "foreign_session": batch._runtime_id = "another session"
    elif mutation == "foreign_plan": batch._plan_fingerprint = "c" * 64
    elif mutation == "closed_batch": batch.close()
    elif mutation == "closed_runtime": owner.closed = True
    elif mutation == "duplicate_ids": batch._core.work_candidate_ids = [22, 22]
    elif mutation == "tuple_ids": batch._core.work_candidate_ids = (22, 11)
    elif mutation == "missing_id": batch._core.work_candidate_ids = [22]
    elif mutation == "bool_id": batch._core.work_candidate_ids = [True, 11]
    elif mutation == "float_id": batch._core.work_candidate_ids = [22.0, 11]
    elif mutation == "duplicate_folds": owner.folds = (NS(fold_id=20), NS(fold_id=20))
    elif mutation == "invalid_generation": owner._core.generation = True
    elif mutation == "invalid_runtime_id": owner._core.work_runtime_id = 0
    before = (owner._core.calls, owner._core.generation, batch._core, owner._identity)
    with pytest.raises((ValueError, RuntimeError)):
        owner.score_prepared_batch(batch, work_capture=capture)
    assert not executions(events) and "capsule" not in events and capture.execution_crossings == 0
    assert before == (owner._core.calls, owner._core.generation, batch._core, owner._identity)


@pytest.mark.parametrize("value", [True, 20.0, "20", -1, 1 << 32])
def test_fold_id_is_strict_before_dispatch(monkeypatch, bridge, value):
    owner, batch, events, _, _, _ = runtime(monkeypatch, bridge)
    owner.folds = (NS(fold_id=value), NS(fold_id=10))
    with pytest.raises(ValueError):
        owner.score_prepared_batch(batch, work_capture=bridge.SignalWfoWorkCapture())
    assert not executions(events) and "capsule" not in events


@pytest.mark.parametrize("selected", [(99,), (22, 99), (), (True,), (22.0,), ("22",), (-1,), (1 << 64,), (22, 22)])
def test_selected_ids_are_strict_and_subset_of_native_roster(monkeypatch, bridge, selected):
    owner, batch, events, _, _, _ = runtime(monkeypatch, bridge)
    capture = bridge.SignalWfoWorkCapture()
    with pytest.raises(ValueError):
        owner.audit_prepared_batch(batch, selected_candidate_ids=selected,
            expected_intent_fingerprint="b" * 64, work_capture=capture)
    assert not executions(events) and "capsule" not in events


def test_numpy_fold_and_selected_integers_are_lossless(monkeypatch, bridge):
    owner, batch, events, result, _, _ = runtime(monkeypatch, bridge)
    owner.folds = (NS(fold_id=np.uint32(20)), NS(fold_id=np.int64(10)))
    capture = bridge.SignalWfoWorkCapture(max_rows=2)
    assert owner.audit_prepared_batch(batch, selected_candidate_ids=np.array([22], dtype=np.uint64),
        expected_intent_fingerprint="b" * 64, work_capture=capture) is result
    assert [(row.candidate_id, row.fold_id) for row in capture.snapshot().rows] == [(22, 20), (22, 10)]
    assert len(executions(events)) == 1


def test_score_audit_and_reset_keep_unique_call_and_generation_custody(monkeypatch, bridge):
    owner, batch, events, result, _, _ = runtime(monkeypatch, bridge)
    score, audit, reset = (bridge.SignalWfoWorkCapture() for _ in range(3))
    owner.score_prepared_batch(batch, work_capture=score)
    owner.audit_prepared_batch(batch, selected_candidate_ids=(22,),
        expected_intent_fingerprint="b" * 64, work_capture=audit)
    saved = score.snapshot()
    owner.reset()
    assert owner.score_prepared_batch(batch, work_capture=reset) is result
    assert len({capture.snapshot().call_id for capture in (score, audit, reset)}) == 3
    assert len({id(capture.native_capsule) for capture in (score, audit, reset)}) == 3
    assert score.snapshot().runtime_generation == audit.snapshot().runtime_generation == 4
    assert reset.snapshot().runtime_generation == 5 and owner._identity.generation == 5
    with pytest.raises(RuntimeError, match="fresh capture"):
        owner.score_prepared_batch(batch, work_capture=score)
    assert score.snapshot() is saved and score.status == "COMPLETE"
    assert len(executions(events)) == 3


@pytest.mark.parametrize("kind", ["native", "cancel", "adapt", "snapshot", "matrix",
    "foreign_matrix", "foreign_terminal", "target_schema", "noncomplete_call", "bool_id", "missing_getter"])
def test_errors_keep_original_output_capsule_and_prefix_without_retry(monkeypatch, bridge, kind):
    owner, batch, events, _, _, controls = runtime(monkeypatch, bridge)
    original = None
    if kind in {"native", "cancel"}:
        original = LookupError("original native failure") if kind == "native" else KeyboardInterrupt("cancel")
        controls.native_failure = original
    elif kind == "adapt":
        original = ArithmeticError("post-finance adaptation")
        controls.adapt_failure = original
    elif kind == "snapshot": controls.snapshot_failure = RuntimeError("snapshot failure")
    elif kind == "matrix": controls.matrix_failure = TypeError("matrix failure")
    elif kind == "foreign_matrix": controls.matrix_mode = "foreign_type"
    elif kind == "foreign_terminal": controls.terminal_mode = "foreign_type"
    elif kind == "target_schema": controls.terminal_mode = "target_schema"
    elif kind == "noncomplete_call": controls.terminal_mode = "noncomplete_call"
    elif kind == "missing_getter": controls.matrix_mode = "missing_getter"
    else: controls.matrix_mode = "bool_id"
    capture = bridge.SignalWfoWorkCapture()
    with pytest.raises((LookupError, KeyboardInterrupt, ArithmeticError, RuntimeError, TypeError, ValueError)) as caught:
        owner.score_prepared_batch(batch, work_capture=capture)
    assert len(executions(events)) == 1 and capture.execution_crossings == 1
    assert caught.value.quantbt_native_work_capture is capture.native_capsule
    if original is not None: assert caught.value is original
    if kind in {"native", "cancel"}:
        assert capture.snapshot().received_rows == 1
        assert capture.snapshot().rows[0].counts()["fills"] == 3
        assert set(capture.snapshot().rows[1].counts().values()) == {None}
        assert capture.output_owner is None and capture.execution_exception_type
        assert "adapt" not in events and "matrix_work" not in events
    else:
        assert caught.value.quantbt_native_output_owner is capture.output_owner
        assert capture.execution_outcome == "COMPLETE" and capture.post_execution_exception_type
        if kind not in {"snapshot", "foreign_terminal", "target_schema"}:
            assert capture.snapshot().capture_complete
    if kind != "adapt": assert "adapt" not in events
    saved = capture.snapshot()
    with pytest.raises(RuntimeError, match="fresh capture"):
        owner.score_prepared_batch(batch, work_capture=capture)
    assert capture.snapshot() is saved and len(executions(events)) == 1


def test_foreign_matrix_call_id_is_not_repaired(monkeypatch, bridge):
    owner, batch, events, _, _, controls = runtime(monkeypatch, bridge)
    controls.matrix_mode = "foreign_id"
    capture = bridge.SignalWfoWorkCapture()
    with pytest.raises(ValueError, match="capsule disagree"):
        owner.score_prepared_batch(batch, work_capture=capture)
    assert capture.snapshot().call_id == 71 and len(executions(events)) == 1


def test_finalize_failure_never_replaces_original_native_error(monkeypatch, bridge):
    owner, batch, events, _, _, controls = runtime(monkeypatch, bridge)
    original = LookupError("original native exception")
    controls.native_failure, controls.snapshot_failure = original, RuntimeError("read failure")
    capture = bridge.SignalWfoWorkCapture()
    with pytest.raises(LookupError) as caught:
        owner.score_prepared_batch(batch, work_capture=capture)
    assert caught.value is original and capture.status == "ERROR"
    assert original.quantbt_native_work_capture is capture.native_capsule
    assert any("telemetry finalize failed" in note for note in original.__notes__)
    assert len(executions(events)) == 1


def test_delegate_cannot_cross_twice_inside_one_invocation(monkeypatch, bridge):
    owner, batch, events, _, _, _ = runtime(monkeypatch, bridge)
    capture = bridge.SignalWfoWorkCapture()
    with bridge.signal_wfo_work_invocation(owner, batch, retention="score", capture=capture) as invoke:
        invoke(owner._core.score_prepared, batch._require_open())
        with pytest.raises(RuntimeError, match="cannot replay"):
            invoke(owner._core.score_prepared, batch._require_open())
    assert len(executions(events)) == 1 and capture.snapshot().capture_complete


@pytest.mark.parametrize("mode", ["shared", "per_fold"])
@pytest.mark.parametrize("audit", [False, True])
def test_convenience_methods_forward_one_batch_capture(monkeypatch, bridge, mode, audit):
    owner, batch, events, result, _, _ = runtime(monkeypatch, bridge)
    signal, parameters = object(), object()
    def prepare(values, *, candidate_ids, parameter_matrix):
        assert values is signal and parameter_matrix is parameters and candidate_ids == (22, 11)
        events.append("prepare")
        return batch
    setattr(owner, "prepare_" + mode, prepare)
    capture = bridge.SignalWfoWorkCapture()
    kwargs = dict(candidate_ids=(22, 11), parameter_matrix=parameters, work_capture=capture)
    if audit: kwargs.update(selected_candidate_ids=(22,), expected_intent_fingerprint="b" * 64)
    assert getattr(owner, ("audit_" if audit else "score_") + mode)(signal, **kwargs) is result
    assert events.count("prepare") == 1 and len(executions(events)) == 1
    assert capture.snapshot().retention == ("audit" if audit else "score")


def test_capture_surface_is_keyword_only_and_excludes_generation_and_optimizer():
    path = ROOT / "src/quantbt/backends/native_wfo.py"
    tree = ast.parse(path.read_bytes())
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
               and node.name == "NativeWfoRuntimeV2")
    methods = {node.name: node for node in cls.body if isinstance(node, ast.FunctionDef)}
    for name in ("score_shared", "score_per_fold", "score_prepared_batch",
                 "audit_shared", "audit_per_fold", "audit_prepared_batch"):
        method = methods[name]
        assert "work_capture" not in {arg.arg for arg in method.args.args}
        index = next(i for i, arg in enumerate(method.args.kwonlyargs) if arg.arg == "work_capture")
        assert isinstance(method.args.kw_defaults[index], ast.Constant)
        assert method.args.kw_defaults[index].value is None
    for name in ("score_prepared", "optimize_prepared"):
        assert "work_capture" not in {arg.arg for arg in methods[name].args.kwonlyargs}


@pytest.mark.parametrize("mode", ["shared", "per_fold"])
@pytest.mark.parametrize("audit", [False, True])
def test_convenience_missing_capability_fails_before_ingest(monkeypatch, bridge, mode, audit):
    owner, _, events, _, native, _ = runtime(monkeypatch, bridge)
    def forbidden(*args, **kwargs): pytest.fail("unsupported capture ingested native inputs")
    setattr(owner, "prepare_" + mode, forbidden)
    del native.SIGNAL_WFO_ACTUAL_WORK_SCHEMA_VERSION
    capture = bridge.SignalWfoWorkCapture()
    kwargs = dict(candidate_ids=(22, 11), work_capture=capture)
    if audit: kwargs.update(selected_candidate_ids=(22,), expected_intent_fingerprint="b" * 64)
    call = getattr(owner, ("audit_" if audit else "score_") + mode)
    with pytest.raises(ValueError, match="capability unavailable"):
        call(object(), **kwargs)
    assert capture.status == "ERROR" and capture.execution_crossings == 0
    assert not executions(events) and "capsule" not in events
    native.SIGNAL_WFO_ACTUAL_WORK_SCHEMA_VERSION = 1
    with pytest.raises(RuntimeError, match="fresh capture"):
        call(object(), **kwargs)


@pytest.mark.parametrize("mode", ["shared", "per_fold"])
@pytest.mark.parametrize("audit", [False, True])
def test_convenience_none_keeps_legacy_delegation_keywords(monkeypatch, bridge, mode, audit):
    owner, batch, events, result, native, _ = runtime(monkeypatch, bridge)
    def forbidden(*args, **kwargs): pytest.fail("default-off inspected capture capability")
    native.capabilities = forbidden
    setattr(owner, "prepare_" + mode, lambda *args, **kwargs: batch)
    def score(prepared):
        assert prepared is batch
        return result
    def selected_audit(prepared, *, selected_candidate_ids, expected_intent_fingerprint):
        assert prepared is batch and selected_candidate_ids == (22,)
        assert expected_intent_fingerprint == "b" * 64
        return result
    owner.score_prepared_batch, owner.audit_prepared_batch = score, selected_audit
    kwargs = dict(candidate_ids=(22, 11))
    if audit: kwargs.update(selected_candidate_ids=(22,), expected_intent_fingerprint="b" * 64)
    assert getattr(owner, ("audit_" if audit else "score_") + mode)(object(), **kwargs) is result
    assert not executions(events) and "capsule" not in events


@pytest.mark.parametrize("mutation", ["wrong_capacity", "bool_capacity", "missing_snapshot", "foreign_capsule"])
def test_capsule_constructor_contract_is_exact_before_dispatch(monkeypatch, bridge, mutation):
    owner, batch, events, _, native, _ = runtime(monkeypatch, bridge)
    class BadCapsule:
        def __new__(cls, *, max_rows):
            if mutation == "foreign_capsule": return object()
            return super().__new__(cls)
        def __init__(self, *, max_rows):
            self.max_rows = True if mutation == "bool_capacity" else max_rows - 1 if mutation == "wrong_capacity" else max_rows
            if mutation == "missing_snapshot": self.snapshot = None
        def snapshot(self): pytest.fail("invalid capsule reached snapshot")
    native.NativeSignalWfoWorkCaptureV1 = BadCapsule
    capture = bridge.SignalWfoWorkCapture()
    with pytest.raises(TypeError, match="capsule contract"):
        owner.score_prepared_batch(batch, work_capture=capture)
    assert not executions(events) and capture.execution_crossings == 0 and capture.status == "ERROR"


def test_wrong_snapshot_formatter_is_rejected_before_dispatch(monkeypatch, bridge):
    owner, batch, events, _, native, _ = runtime(monkeypatch, bridge)
    native.NativeSignalWfoWorkSnapshotV1 = type("NoFormatter", (), {})
    with pytest.raises(TypeError, match="capsule contract"):
        owner.score_prepared_batch(batch, work_capture=bridge.SignalWfoWorkCapture())
    assert not executions(events)


def test_capability_getter_error_is_original_and_consumes_no_native_call(monkeypatch, bridge):
    owner, batch, events, _, native, _ = runtime(monkeypatch, bridge)
    original = LookupError("capability read failure")
    def fail(): raise original
    native.capabilities = fail
    capture = bridge.SignalWfoWorkCapture()
    with pytest.raises(LookupError) as caught:
        owner.score_prepared_batch(batch, work_capture=capture)
    assert caught.value is original and capture.status == "ERROR"
    assert capture.pre_execution_exception_type == "builtins.LookupError"
    assert not executions(events) and "capsule" not in events
    with pytest.raises(RuntimeError, match="fresh capture"):
        owner.score_prepared_batch(batch, work_capture=capture)


@pytest.mark.parametrize("maximum", [0, -1, True, 1.0, "4", 65_537])
def test_capture_capacity_is_a_bounded_exact_integer(bridge, maximum):
    with pytest.raises(ValueError, match="max_rows"):
        bridge.SignalWfoWorkCapture(max_rows=maximum)


@pytest.mark.parametrize("stage", ["validation", "ingestion", "audit_budget"])
def test_pre_admission_failure_leaves_capture_unarmed_and_reusable(monkeypatch, bridge, stage):
    owner, batch, events, result, _, _ = runtime(monkeypatch, bridge)
    capture = bridge.SignalWfoWorkCapture()
    original = ValueError("pre-admission input failure")
    if stage == "validation":
        batch._runtime_id = "foreign"
        with pytest.raises(ValueError): owner.score_prepared_batch(batch, work_capture=capture)
        batch._runtime_id = "session"
    elif stage == "ingestion":
        def fail(*args, **kwargs): raise original
        owner.prepare_shared = fail
        with pytest.raises(ValueError) as caught: owner.score_shared(object(), work_capture=capture)
        assert caught.value is original
    else:
        previous = owner.runtime_budget.require_preflight
        def fail(**kwargs): raise original
        owner.runtime_budget.require_preflight = fail
        with pytest.raises(ValueError) as caught:
            owner.audit_prepared_batch(batch, selected_candidate_ids=(22,),
                expected_intent_fingerprint="b" * 64, work_capture=capture)
        assert caught.value is original
        owner.runtime_budget.require_preflight = previous
    assert not executions(events) and "capsule" not in events
    assert not capture._used and capture.status == "NOT_REQUESTED"
    assert capture.execution_crossings == 0 and capture.native_capsule is None
    assert capture.error_type is None and capture.pre_execution_exception_type is None
    assert owner.score_prepared_batch(batch, work_capture=capture) is result
    assert capture._used and capture.execution_crossings == 1


@pytest.mark.parametrize("per_fold", [False, True])
@pytest.mark.parametrize("audit", [False, True])
def test_extracted_budget_keeps_candidate_fold_rows_and_ingress_bytes(monkeypatch, bridge, per_fold, audit):
    owner, _, events, _, _, _ = runtime(monkeypatch, bridge)
    values = np.zeros((2, 3, 10) if per_fold else (3, 10), dtype=np.float64)
    owner._check_batch_budget(values, audit=audit)
    preflight = [event[1] for event in events if type(event) is tuple and event[0] == "preflight"]
    assert preflight == [dict(bars=10, workers=2, native_memory_bytes=values.nbytes,
                              metric_rows=6, audit_rows=6 if audit else 0)]
    assert not executions(events)
