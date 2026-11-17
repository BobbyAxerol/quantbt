"""Exact adapter bodies and injected capsule doubles; no backend/native imports."""

import ast
import builtins
from copy import deepcopy
from pathlib import Path
import sys
from types import MethodType, ModuleType, SimpleNamespace as NS

import pytest

from .test_target_wfo_work import work_fixture

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def bridge(monkeypatch):
    original = builtins.__import__

    def cold_import(name, *args, **kwargs):
        if (name == "_quantbt_native" or name.startswith("numba")
                or name.startswith("quantbt.core") or name.startswith("quantbt.account")):
            raise AssertionError("cold target-WFO tests cannot import execution owners")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", cold_import)
    module = ModuleType("_q121_target_wfo_work_cold")
    module.__package__ = "quantbt.backends"
    path = ROOT / "src/quantbt/backends/target_wfo_work.py"
    exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)
    return module


def runtime(monkeypatch, bridge, *, old=False, failure=None, snapshot_failure=False,
            adapt_failure=False, foreign_matrix=False, matrix_failure=False, shared=False,
            candidate_ids=(22, 11)):
    events = []

    class Snapshot:
        def __init__(self, payload): self.payload = deepcopy(payload)
        @property
        def call_id(self): return self.payload["call_id"]
        def as_dict(self): return deepcopy(self.payload)

    class Capsule:
        def __init__(self, *, max_rows): self.max_rows, self.payload = max_rows, None
        def snapshot(self):
            events.append("snapshot")
            if snapshot_failure: raise RuntimeError("injected snapshot failure")
            if self.payload is None: raise RuntimeError("not terminated")
            return Snapshot(self.payload)

    class BatchCore:
        rows = 2
        work_candidate_ids = list(candidate_ids)
        intent_fingerprint = "b" * 64

    class Matrix:
        def __init__(self, payload): self.payload = payload
        def actual_work_v1(self):
            events.append("matrix_work")
            if matrix_failure: raise TypeError("injected matrix getter failure")
            payload = deepcopy(self.payload)
            if foreign_matrix: payload["call_id"] += 1
            return Snapshot(payload)

    class RuntimeCore:
        work_runtime_id, generation = 17, 4
        calls = 0

        def execute(self, batch, selected=None, *, work_capture=None):
            self.calls += 1
            retention = "score" if selected is None else "audit"
            events.append(("execute", retention, batch, selected, work_capture))
            roster = tuple((candidate, fold) for fold in (20, 10) for candidate in candidate_ids
                           if selected is None or candidate in selected)
            payload, _ = work_fixture(retention=retention, roster=roster,
                route="SHARED_PORTFOLIO_TARGET" if shared else "DIRECT_TARGET")
            payload["call_id"] = 70 + self.calls
            if failure is not None:
                payload.update(call_status="FAILED", received_rows=1,
                               capture_complete=False, capture_status="INCOMPLETE")
                for row in payload["rows"]:
                    row["output_ordinal"] = None
                for row in payload["rows"][1:]:
                    row.update(received=False, outcome=None, native_work=None, request_fingerprint=None)
            if work_capture is not None: work_capture.payload = payload
            if failure is not None: raise failure
            return Matrix(payload)

        def score_prepared(self, batch, **kwargs):
            if old: assert not kwargs
            return self.execute(batch, **kwargs)
        def audit_prepared(self, batch, selected, fingerprint, **kwargs):
            assert fingerprint == "b" * 64
            return self.execute(batch, selected, **kwargs)

    native = NS() if old else NS(
        TARGET_WFO_ACTUAL_WORK_SCHEMA_VERSION=1, NativeTargetWfoRuntimeV2=RuntimeCore,
        NativeWfoPreparedTargetBatchV1=BatchCore, NativeTargetWfoWorkCaptureV1=Capsule,
        NativeTargetWfoWorkSnapshotV1=Snapshot,
    )
    monkeypatch.setitem(sys.modules, "_quantbt_native", native)
    batch_core = BatchCore()
    batch = NS(_require_open=lambda: batch_core, rows=2, intent_fingerprint="b" * 64,
               intent_ingest_bytes=160)
    result = object()

    def adapt(matrix):
        events.append("adapt")
        if adapt_failure: raise ArithmeticError("injected adaptation failure")
        return result

    owner = NS(_core=RuntimeCore(), folds=(NS(fold_id=20), NS(fold_id=10)),
        plan_fingerprint="a" * 64, admission_policy="sequential_legacy" if shared else None,
        _validate_prepared_batch=lambda batch: None, _adapt_matrix=adapt,
        template=NS(core=NS(bars=10)), runtime_budget=NS(require_preflight=lambda **kw: None))
    path = ROOT / "src/quantbt/backends/native_wfo_target.py"
    tree = ast.parse(path.read_bytes())
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "NativeTargetWfoRuntimeV2")
    names = {"score_prepared_batch", "audit_prepared_batch"}
    nodes = [node for node in cls.body if getattr(node, "name", None) in names]
    assert {node.name for node in nodes} == names
    namespace = dict(target_wfo_work_invocation=bridge.target_wfo_work_invocation,
        _candidate_ids=lambda values, **kwargs: tuple(values), _template_native_bytes=lambda template: 0)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec",
        flags=__import__("__future__").annotations.compiler_flag), namespace)
    for name in names: setattr(owner, name, MethodType(namespace[name], owner))
    return owner, batch, events, result, native


def executions(events):
    return [event for event in events if type(event) is tuple and event[0] == "execute"]


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("shared", [False, True])
def test_exact_score_adapter_preserves_result_and_one_batch_crossing(monkeypatch, bridge, enabled, shared):
    owner, batch, events, expected, _ = runtime(monkeypatch, bridge, shared=shared)
    capture = bridge.TargetWfoWorkCapture() if enabled else None
    assert owner.score_prepared_batch(batch, work_capture=capture) is expected
    assert len(executions(events)) == 1
    if enabled:
        assert events.index("snapshot") < events.index("matrix_work") < events.index("adapt")
        assert capture.execution_crossings == 1 and capture.execution_outcome == "COMPLETE"
        assert capture.snapshot().capture_complete and len(capture.snapshot().rows) == 4
        assert [row.output_ordinal for row in capture.snapshot().rows] == [3, 1, 2, 0]
    else:
        assert events[-1] == "adapt" and "snapshot" not in events and "matrix_work" not in events
        assert executions(events)[0][-1] is None


@pytest.mark.parametrize("missing_module", [False, True])
def test_old_wheel_is_unavailable_without_new_kwargs_or_fake_zero(monkeypatch, bridge, missing_module):
    owner, batch, events, expected, _ = runtime(monkeypatch, bridge, old=True)
    if missing_module: monkeypatch.delitem(sys.modules, "_quantbt_native")
    capture = bridge.TargetWfoWorkCapture()
    assert owner.score_prepared_batch(batch, work_capture=capture) is expected
    assert capture.status == "UNAVAILABLE" and capture.unavailable_reason == "NATIVE_CAPABILITY_UNAVAILABLE"
    assert capture.snapshot() is None and capture.native_capsule is None
    assert len(executions(events)) == 1 and executions(events)[0][-1] is None


def test_selected_audit_is_a_separate_crossing_and_physical_account_roster(monkeypatch, bridge):
    owner, batch, events, expected, _ = runtime(monkeypatch, bridge)
    score, audit = bridge.TargetWfoWorkCapture(), bridge.TargetWfoWorkCapture()
    assert owner.score_prepared_batch(batch, work_capture=score) is expected
    assert owner.audit_prepared_batch(batch, selected_candidate_ids=(22,),
        expected_intent_fingerprint="b" * 64, work_capture=audit) is expected
    assert len(executions(events)) == 2
    assert score.native_capsule is not audit.native_capsule
    assert score.snapshot().retention == "score" and audit.snapshot().retention == "audit"
    assert score.snapshot().call_id != audit.snapshot().call_id
    assert [(row.candidate_id, row.fold_id) for row in audit.snapshot().rows] == [(22, 20), (22, 10)]
    assert all(row.counts()["account_starts"] == 1 for row in audit.snapshot().rows)


@pytest.mark.parametrize("kind", ["native", "cancel", "adapt", "snapshot", "matrix", "foreign"])
def test_failures_keep_original_owner_prefix_and_never_repeat_execution(monkeypatch, bridge, kind):
    failure = LookupError("injected native failure") if kind == "native" else KeyboardInterrupt("injected cancellation") if kind == "cancel" else None
    owner, batch, events, _, _ = runtime(monkeypatch, bridge, failure=failure,
        adapt_failure=kind == "adapt", snapshot_failure=kind == "snapshot",
        matrix_failure=kind == "matrix", foreign_matrix=kind == "foreign")
    capture = bridge.TargetWfoWorkCapture()
    with pytest.raises((LookupError, KeyboardInterrupt, ArithmeticError, RuntimeError, TypeError, ValueError)) as caught:
        owner.score_prepared_batch(batch, work_capture=capture)
    assert len(executions(events)) == 1 and capture.execution_crossings == 1
    assert caught.value.quantbt_native_work_capture is capture.native_capsule
    if failure is not None:
        assert caught.value is failure
        assert capture.snapshot().received_rows == 1
        assert capture.snapshot().rows[0].counts()["fills"] == 3
        assert capture.snapshot().rows[1].counts()["fills"] is None
    else:
        assert caught.value.quantbt_native_output_owner is capture.output_owner
        assert capture.execution_outcome == "COMPLETE" and capture.post_execution_exception_type
    if kind in {"adapt", "matrix", "foreign"}:
        assert capture.snapshot().capture_complete


def test_capture_read_error_does_not_replace_original_native_exception(monkeypatch, bridge):
    original = LookupError("original native failure")
    owner, batch, events, _, _ = runtime(monkeypatch, bridge, failure=original, snapshot_failure=True)
    capture = bridge.TargetWfoWorkCapture()
    with pytest.raises(LookupError) as caught:
        owner.score_prepared_batch(batch, work_capture=capture)
    assert caught.value is original and capture.status == "ERROR"
    assert any("telemetry finalize failed" in note for note in original.__notes__)
    assert len(executions(events)) == 1


def test_capacity_and_reused_capture_fail_before_dispatch(monkeypatch, bridge):
    owner, batch, events, _, _ = runtime(monkeypatch, bridge)
    small = bridge.TargetWfoWorkCapture(max_rows=3)
    with pytest.raises(ValueError, match="capacity"):
        owner.score_prepared_batch(batch, work_capture=small)
    assert not executions(events) and small.execution_crossings == 0
    capture = bridge.TargetWfoWorkCapture()
    owner.score_prepared_batch(batch, work_capture=capture)
    saved = capture.snapshot()
    with pytest.raises(RuntimeError, match="fresh capture"):
        owner.score_prepared_batch(batch, work_capture=capture)
    assert len(executions(events)) == 1
    assert capture.snapshot() is saved and capture.status == "COMPLETE"


@pytest.mark.parametrize("marker", [None, 0, 2, True, "1"])
def test_malformed_advertised_capability_fails_before_dispatch(monkeypatch, bridge, marker):
    owner, batch, events, _, native = runtime(monkeypatch, bridge)
    native.TARGET_WFO_ACTUAL_WORK_SCHEMA_VERSION = marker
    capture = bridge.TargetWfoWorkCapture()
    with pytest.raises(ValueError, match="capability version"):
        owner.score_prepared_batch(batch, work_capture=capture)
    assert not executions(events) and capture.status == "ERROR"


def test_disabled_capture_does_not_inspect_malformed_optional_capability(monkeypatch, bridge):
    owner, batch, events, expected, native = runtime(monkeypatch, bridge)
    native.TARGET_WFO_ACTUAL_WORK_SCHEMA_VERSION = False
    assert owner.score_prepared_batch(batch) is expected
    assert len(executions(events)) == 1 and "snapshot" not in events


@pytest.mark.parametrize("value", [True, 20.0, 20.5, "20", -1, 1 << 32])
def test_capture_does_not_coerce_invalid_fold_id_before_dispatch(monkeypatch, bridge, value):
    owner, batch, events, _, _ = runtime(monkeypatch, bridge)
    owner.folds = (NS(fold_id=value), NS(fold_id=10))
    capture = bridge.TargetWfoWorkCapture()
    with pytest.raises(ValueError, match="integer|bounded"):
        owner.score_prepared_batch(batch, work_capture=capture)
    assert not executions(events) and capture.execution_crossings == 0


@pytest.mark.parametrize("value", [True, 22.0, 22.5, "22", -1, 1 << 64])
def test_capture_does_not_coerce_invalid_selected_id_before_dispatch(monkeypatch, bridge, value):
    owner, batch, events, _, _ = runtime(monkeypatch, bridge)
    capture = bridge.TargetWfoWorkCapture()
    with pytest.raises(ValueError, match="integer|bounded"):
        owner.audit_prepared_batch(batch, selected_candidate_ids=(value,),
            expected_intent_fingerprint="b" * 64, work_capture=capture)
    assert not executions(events) and capture.execution_crossings == 0


def test_capture_accepts_lossless_numpy_integer_fold_identities(monkeypatch, bridge):
    import numpy as np
    owner, batch, events, expected, _ = runtime(monkeypatch, bridge)
    owner.folds = (NS(fold_id=np.uint32(20)), NS(fold_id=np.int64(10)))
    capture = bridge.TargetWfoWorkCapture()
    assert owner.score_prepared_batch(batch, work_capture=capture) is expected
    assert capture.snapshot().capture_complete and len(executions(events)) == 1
