"""Strict work scalar/ownership source tests; no native or account execution."""
from __future__ import annotations

import ast
import builtins
from copy import deepcopy
import importlib.util
from pathlib import Path
import pickle
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parents[2]
F1, F2, FB = "a" * 64, "b" * 64, "c" * 64


@pytest.fixture
def cold(monkeypatch):
    import numpy as np

    package = "_q121_reactive_work_cold"
    for suffix in ("", ".optimization", ".backends", ".core", ".strategies"):
        module = ModuleType(package + suffix)
        module.__path__ = []
        monkeypatch.setitem(sys.modules, module.__name__, module)
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {"quantbt", "_quantbt_native", "numba", "optuna"}, name
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)

    def load(suffix, path):
        spec = importlib.util.spec_from_file_location(package + suffix, ROOT / path)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        return module

    load(".optimization.work_capture", "src/quantbt/optimization/work_capture.py")
    codec = load(".optimization.reactive_native_work", "src/quantbt/optimization/reactive_native_work.py")
    bridge = load(".backends.reactive_work", "src/quantbt/backends/reactive_work.py")
    process = load(".backends.reactive_process_work", "src/quantbt/backends/reactive_process_work.py")

    class BudgetError(RuntimeError):
        def __init__(self, code, message):
            self.code = code
            super().__init__(message)

    runtime = ModuleType(package + ".core.runtime_governance")
    runtime.ParallelismPlanV1 = object
    runtime.RuntimeBudgetError = BudgetError
    runtime.RuntimeCanceledError = type("RuntimeCanceledError", (RuntimeError,), {})
    runtime.RuntimeIdentityV1 = object
    monkeypatch.setitem(sys.modules, runtime.__name__, runtime)
    sys.modules[package + ".strategies"].resolve_strategy_requirements = lambda strategy: NS(context_mode="numeric")
    workers = load(".backends.reactive_wfo_workers", "src/quantbt/backends/reactive_wfo_workers.py")
    return NS(codec=codec, bridge=bridge, process=process, workers=workers, np=np, package=package)


def work(fingerprint=F1, *, scalar=True, status="COMPLETE", role="SINGLE_RUN", index=None, batch=None):
    physical = dict(schema="quantbt.session.physical_work.v1", request_fingerprint=fingerprint,
        status=status, account_starts=1, execution_attempts=6, successful_attempts=6, committed_steps=6,
        commands=2, committed_fills=2, pending_fills=0, last_committed_bar=5, transaction_active=False,
        uncertain_step=False, physical_capture_complete=status != "ACTIVE", scored_bars=None,
        scoring_status="UNAVAILABLE_EXTERNAL_REDUCER_NOT_OBSERVED", six_counter_complete=False)
    root = role == "SHARED_BATCH_CALLBACK_OWNER"
    scalar = scalar and not root
    result = dict(schema="quantbt.reactive.physical_work.v1", request_fingerprint=fingerprint,
        role=role, status=status, candidate_index=index, shared_callback_owner=batch,
        python_callback_dispatches=None if role == "BATCH_PARTICIPANT" else 6,
        callback_unavailable_reason="SHARED_BATCH_CALLBACK_NOT_ALLOCATED_TO_CANDIDATE" if role == "BATCH_PARTICIPANT" else None,
        metric_observations_entered=6 if scalar else None, metric_observations_completed=6 if scalar else None,
        metric_observation_unit="reactive_online_reducer_observations_v1" if scalar else None,
        metric_unavailable_reason=None if scalar else "CALLBACK_ONLY_OWNER" if root else "SCALAR_METRICS_DISABLED",
        last_metric_entered_bar=5 if scalar else None, last_metric_completed_bar=5 if scalar else None,
        metric_observation_failed=False, invalid_reason=None, physical=None if root else physical,
        six_counter_complete=False)
    if root:
        result["candidate_work"] = [work(F1, role="BATCH_PARTICIPANT", index=0, batch=FB),
                                    work(F2, role="BATCH_PARTICIPANT", index=1, batch=FB)]
    return result


def fixture(cold, *, batch=False, failure=None, consume_failure=False, getter_failure=False, old=False,
            scalar=True, foreign=False):
    events = []
    state = NS(enabled=False)
    observed = work(FB, role="SHARED_BATCH_CALLBACK_OWNER") if batch else work(scalar=scalar)
    if failure is not None:
        observed["status"] = "FAILED"
        if not batch:
            observed["physical"]["status"] = "FAILED"

    class Output:
        def physical_work_snapshot(self):
            events.append("output_snapshot")
            value = deepcopy(observed)
            if foreign:
                value["request_fingerprint"] = F2
            return value

        def consume(self):
            events.append("consume")
            if consume_failure:
                raise ArithmeticError("cold consume failed")
            fields = ("equity", "positions", "fees", "turnover", "funding", "initial_margin",
                      "maintenance_margin", "command_bar", "callback_bar", "terminal_active_order_id")
            payload = {name: [] for name in fields}
            payload.update(physical_work=deepcopy(observed), score_metrics_present=True,
                score_sharpe=1.5, total_turnover=2.0, score_num_trades=2, score_total_return_pct=3.0,
                score_max_drawdown_pct=0.5, score_profit_factor=2.0,
                runtime_class="cold", native_entry_calls=1, bars_processed=6, python_callback_calls=6,
                gil_acquisitions=6, gil_policy="held_for_session", context_copy_bytes=0,
                command_ingest_bytes=0, command_rows=2, command_rows_dropped=0, command_rows_quantized=0,
                python_callback_ns=12, context_projection_ns=0, command_ingest_ns=0, engine_ns=0,
                result_materialization_ns=0)
            if batch:
                payload["candidate_outputs"] = [dict(payload), dict(payload)]
            if not state.enabled:
                payload.pop("physical_work")
            return payload

    class Core:
        def begin_physical_work_capture(self, *args):
            events.append(("begin", args))
            state.enabled = True

        def physical_work_snapshot(self):
            events.append("core_snapshot")
            if getter_failure:
                raise TypeError("cold snapshot failed")
            return deepcopy(observed)

        def run(self, *args):
            events.append(("run", args))
            if failure is not None:
                raise failure
            return Output()

        run_sparse = run_block = run_window = run_sparse_window = run_block_window = run

    module = NS(REACTIVE_PHYSICAL_WORK_SCHEMA_V1=cold.codec.SCHEMA,
        ReactiveNumericRunnerCore=Core, ReactiveCandidateBatchRunnerCore=Core,
        ReactiveNumericRunOutputV1=Output, ReactiveCandidateBatchRunOutputV1=Output)
    if old:
        del module.REACTIVE_PHYSICAL_WORK_SCHEMA_V1
    owner = NS(_core=Core(), _module=module, candidate_count=2, idx=tuple(range(6)), scalar_score=scalar,
               runtime="numeric_every_bar_v1", symbols=("ETH",), retain_metric_paths=False)
    binding = cold.codec.ReactiveWorkBindingV1((F1, F2), FB) if batch else cold.codec.ReactiveWorkBindingV1((F1,))
    return owner, cold.bridge.ReactiveWorkCaptureV1(binding), events, observed


@pytest.mark.parametrize("scalar", [False, True])
def test_snapshot_detached_copy_pickle_and_unknown_units(cold, scalar):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    source = work(scalar=scalar)
    snapshot = cold.codec.ReactiveWorkSnapshotV1.parse(source, binding)
    source["physical"]["commands"] = 100
    returned = snapshot.as_dict()
    returned["physical"]["committed_fills"] = 999
    assert snapshot.as_dict()["physical"]["commands"] == 2
    assert snapshot.as_dict()["physical"]["committed_fills"] == 2
    assert deepcopy(snapshot) == pickle.loads(pickle.dumps(snapshot)) == snapshot
    assert snapshot.as_dict()["six_counter_complete"] is False


@pytest.mark.parametrize("value", [True, 1.0, -1, 1 << 64, "1"])
def test_exact_counter_never_coerces(cold, value):
    payload = work()
    payload["physical"]["commands"] = value
    with pytest.raises(ValueError, match="exact uint64"):
        cold.codec.ReactiveWorkSnapshotV1.parse(payload, cold.codec.ReactiveWorkBindingV1((F1,)))


@pytest.mark.parametrize("change", [
    lambda p: p.update(extra=1), lambda p: p.update(schema="future"),
    lambda p: p.update(six_counter_complete=True), lambda p: p.update(request_fingerprint=F2),
    lambda p: p.update(metric_observation_unit="target_calendar"),
    lambda p: p["physical"].update(pending_fills=1),
    lambda p: p["physical"].update(scored_bars=6),
    lambda p: p["physical"].update(transaction_active=True),
    lambda p: p["physical"].update(successful_attempts=7),
    lambda p: p.update(metric_observations_completed=7),
])
def test_schema_and_false_completeness_fail_closed(cold, change):
    payload = work()
    change(payload)
    with pytest.raises(ValueError):
        cold.codec.ReactiveWorkSnapshotV1.parse(payload, cold.codec.ReactiveWorkBindingV1((F1,)))


def test_batch_callback_has_one_shared_owner(cold):
    binding = cold.codec.ReactiveWorkBindingV1((F1, F2), FB)
    payload = work(FB, role="SHARED_BATCH_CALLBACK_OWNER")
    result = cold.codec.ReactiveWorkSnapshotV1.parse(payload, binding).as_dict()
    assert result["python_callback_dispatches"] == 6
    assert [p["python_callback_dispatches"] for p in result["candidate_work"]] == [None, None]
    payload["candidate_work"][0]["python_callback_dispatches"] = 6
    with pytest.raises(ValueError, match="allocated"):
        cold.codec.ReactiveWorkSnapshotV1.parse(payload, binding)


@pytest.mark.parametrize("identities,batch", [([], None), ((F1, F2), None), ((F1, F1), FB),
    ((F1,), F1), (("A" * 64,), None), (("z" * 64,), None), (("a" * 63,), None)])
def test_binding_rejects_ambiguous_or_lossy_identity(cold, identities, batch):
    with pytest.raises(ValueError):
        cold.codec.ReactiveWorkBindingV1(identities, batch)


@pytest.mark.parametrize("method", ["run", "run_sparse", "run_block", "run_window", "run_sparse_window", "run_block_window"])
def test_capture_before_consume_and_frozen_lifetime(cold, method):
    owner, capture, events, observed = fixture(cold)
    result = cold.bridge.consume_reactive_output(owner, method, object(), "policy", work_capture=capture)
    assert events[0] == ("begin", (F1,))
    assert events[2:] == ["core_snapshot", "output_snapshot", "consume"]
    assert capture.execution_crossings == 1 and capture.execution_outcome == "COMPLETE"
    assert result["score_sharpe"] == 1.5
    observed["physical"]["commands"] = 99
    assert capture.snapshot().as_dict()["physical"]["commands"] == 2
    with pytest.raises(RuntimeError, match="fresh capture"):
        cold.bridge.consume_reactive_output(owner, method, work_capture=capture)
    assert sum(isinstance(e, tuple) and e[0] == "run" for e in events) == 1


def test_off_path_has_no_capability_requirement_or_probe(cold):
    owner, _, events, _ = fixture(cold, old=True)
    payload = cold.bridge.consume_reactive_output(owner, "run", "strategy", "policy")
    assert events == [("run", ("strategy", "policy")), "consume"]
    assert payload["score_sharpe"] == 1.5
    assert "physical_work" not in payload


def test_old_wheel_rejects_before_execution(cold):
    owner, capture, events, _ = fixture(cold, old=True)
    with pytest.raises(ValueError, match="capability unavailable"):
        cold.bridge.consume_reactive_output(owner, "run", work_capture=capture)
    assert not events and capture.execution_crossings == 0


@pytest.mark.parametrize("batch", [False, True])
def test_rust_struct_name_is_not_an_export_alias(cold, batch):
    owner, capture, events, _ = fixture(cold, batch=batch)
    exported = "ReactiveCandidateBatchRunOutputV1" if batch else "ReactiveNumericRunOutputV1"
    rust_name = exported.removesuffix("V1") + "Core"
    setattr(owner._module, rust_name, getattr(owner._module, exported))
    delattr(owner._module, exported)
    with pytest.raises(TypeError, match="output work capability"):
        cold.bridge.consume_reactive_output(owner, "run", work_capture=capture)
    assert events == [] and capture.execution_crossings == 0


@pytest.mark.parametrize("getter_failure", [False, True])
def test_original_callback_error_and_prefix_custody(cold, getter_failure):
    original = LookupError("original callback")
    owner, capture, events, _ = fixture(cold, failure=original, getter_failure=getter_failure)
    with pytest.raises(LookupError) as caught:
        cold.bridge.consume_reactive_output(owner, "run", work_capture=capture)
    assert caught.value is original and capture.execution_outcome == "FAILED"
    assert caught.value.quantbt_reactive_work_capture is capture
    assert (capture.snapshot() is None) == getter_failure
    assert "consume" not in events
    if getter_failure:
        assert capture.capture_error_type.endswith("TypeError")


@pytest.mark.parametrize("consume_failure,foreign", [(True, False), (False, True)])
def test_post_execution_error_keeps_output_owner(cold, consume_failure, foreign):
    owner, capture, _, _ = fixture(cold, consume_failure=consume_failure, foreign=foreign)
    with pytest.raises((ValueError, ArithmeticError)) as caught:
        cold.bridge.consume_reactive_output(owner, "run", work_capture=capture)
    assert capture.snapshot() is not None and capture.execution_crossings == 1
    assert caught.value.quantbt_native_output_owner is capture.output_owner


def adapter(cold, owner, *, batch=False):
    tree = ast.parse((ROOT / "src/quantbt/backends/_native_event_rust.py").read_bytes())
    name = "RustReactiveCandidateBatchCoRuntime" if batch else "RustReactiveNumericCoRuntime"
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
    names = {"run", "run_window", "run_scalar", "run_scalar_window", "_assert_scalar_payload"}
    node = ast.ClassDef(name="Adapter", bases=[], keywords=[], body=[n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in names], decorator_list=[])
    namespace = dict(__package__=cold.package + ".backends", np=cold.np,
        NativeEventRustBackendError=RuntimeError, pd=NS(DataFrame=lambda *a, **k: None),
        RustFullAuditResult=NS(from_audit_payload=lambda *a, **k: "audit"))
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), "<exact-adapter>", "exec"), namespace)
    result = namespace["Adapter"]()
    result.__dict__.update(owner.__dict__)
    result._pad_terminal_paths = lambda payload, **kw: payload
    result._value = lambda payload, name: cold.np.asarray(payload.get(name, []))
    result._external_ids = lambda payload: ()
    return result


@pytest.mark.parametrize("runtime", ["numeric_every_bar_v1", "numeric_sparse_wake_v1", "numeric_block_intent_v1"])
@pytest.mark.parametrize("method", ["run", "run_window", "run_scalar", "run_scalar_window"])
def test_exact_single_adapter_bodies_preserve_work(cold, runtime, method):
    owner, capture, events, _ = fixture(cold)
    runner = adapter(cold, owner)
    runner.runtime = runtime
    kwargs = dict(work_capture=capture)
    if "window" in method:
        kwargs.update(start_bar=0, end_bar=6)
    if method in {"run", "run_window"}:
        kwargs["include_detail_reports"] = False
    result = getattr(runner, method)(NS(), **kwargs)
    payload = result[1] if isinstance(result, tuple) else result
    assert payload["physical_work"] == capture.snapshot().as_dict()
    if method in {"run", "run_window"}:
        assert payload["metadata"]["physical_work"] == payload["physical_work"]
    assert sum(isinstance(e, tuple) and e[0] == "run" for e in events) == 1


@pytest.mark.parametrize("method", ["run", "run_window"])
def test_exact_batch_adapter_bodies_preserve_root(cold, method):
    owner, capture, _, _ = fixture(cold, batch=True)
    runner = adapter(cold, owner, batch=True)
    kwargs = dict(work_capture=capture)
    if method == "run_window":
        kwargs.update(start_bar=0, end_bar=6)
    payload = getattr(runner, method)(NS(), **kwargs)
    assert payload["physical_work"]["python_callback_dispatches"] == 6
    assert capture.snapshot().as_dict() == payload["physical_work"]


def test_capture_rejects_foreign_thread_before_mutation(cold, monkeypatch):
    owner, capture, events, _ = fixture(cold)
    monkeypatch.setattr(cold.bridge.threading, "get_ident", lambda: -1)
    with pytest.raises(RuntimeError, match="ownership"):
        cold.bridge.consume_reactive_output(owner, "run", work_capture=capture)
    assert events == []
