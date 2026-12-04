"""Original-witness/source IPC custody with doubles; no actual account/fork."""
from __future__ import annotations

import ast
from contextlib import nullcontext
from copy import deepcopy
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest

from .test_reactive_native_work import F1, cold, fixture, adapter
from .test_reactive_process_work import parent_fixture

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def witness(cold, monkeypatch):
    package = cold.package
    events = []

    def module(suffix, **values):
        result = ModuleType(package + suffix)
        result.__dict__.update(values)
        monkeypatch.setitem(sys.modules, result.__name__, result)
        return result

    def load(suffix, path):
        spec = importlib.util.spec_from_file_location(package + suffix, ROOT / path)
        result = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, result)
        spec.loader.exec_module(result)
        return result

    class MetricAdapter:
        def __init__(self, contract):
            self.contract = contract
        def observe(self, result, **kwargs):
            events.append("observe")
            return NS(verification="original_result")

    class Packet:
        def __init__(self, binding=None, row=None):
            self.binding, self._row = binding, row or {"sharpe": 1.5}
        @classmethod
        def prepare(cls, binding, row, observation):
            events.append("packet")
            return cls(binding, row)
        @classmethod
        def from_payload(cls, payload):
            return cls()
        def validate(self, **kwargs):
            events.append("validate")
            return self
        def to_payload(self):
            return dict(cold_packet=True)
        def row(self):
            return dict(self._row, meta_observation={})

    class Binding:
        @classmethod
        def prepare(cls, marker, **kwargs):
            events.append("binding")
            return NS(market_id=F1, observer_seed=kwargs["observer_seed"])

    module(".optimization.meta_selection", __path__=[])
    module(".optimization.meta_selection.observer", ResultMetricAdapter=MetricAdapter,
        canonical_metric_contract=lambda **kw: NS(metric_id=F1), economics_identity=lambda *a, **kw: F1)
    module(".optimization.meta_selection.reactive_transport", DetachedReactiveWitnessV1=Packet,
        ReactiveWitnessBindingV1=Binding, ReactiveDetachedMetricAdapter=MetricAdapter)
    module(".optimization.meta_selection.runtime", isolated_observer_rng=lambda seed: nullcontext(), PublicMetaRuntime=object)
    module(".optimization.meta_selection.witness", PreparedMetricWitness=object)
    module(".optimization.meta_selection.common", MetaRecordError=type("MetaRecordError", (ValueError,), {}))
    module(".endpoint", _attach_endpoint_run_config=lambda result, config: events.append("attach_config"))
    execution = load(".optimization.meta_selection.reactive_execution", "src/quantbt/optimization/meta_selection/reactive_execution.py")
    boundary = load(".optimization.meta_selection.reactive", "src/quantbt/optimization/meta_selection/reactive.py")
    return NS(cold=cold, execution=execution, boundary=boundary, events=events, Packet=Packet)


def executor_fixture(witness, *, failure=None, preparation_failure=False):
    cold = witness.cold
    owner, _, native_events, _ = fixture(cold, failure=failure)
    runner = adapter(cold, owner)
    runner.set_deadline_ms = lambda value: witness.events.append(("deadline", value))
    config = NS(account=NS(initial_capital=1000))
    factory_calls = []

    def build(**kw):
        factory_calls.append(kw)
        if preparation_failure:
            raise LookupError("cold factory failed")
        return NS()

    def run_window(strategy, *, start_bar, end_bar, report_level,
                   _metric_witness_trading_days, _metric_witness_control):
        capture = _metric_witness_control.attach(runner)
        try:
            _, payload = runner.run(strategy, include_detail_reports=False,
                **({} if capture is None else dict(work_capture=capture)))
        finally:
            _metric_witness_control.detach()
        return NS(metadata={"reactive_numeric_observability": {"same_pass_score": payload}})

    prepared = NS(endpoint=NS(config=config), symbols=("ETH",), idx=tuple(range(6)), run_window=run_window)
    prepared_witness = NS(metadata={"source": "cold"}, validate_source=lambda: witness.events.append("validate_source"),
                          close=lambda: witness.events.append("close"))
    executor = witness.execution.OriginalReactiveWitnessExecutor(adapter=NS(build_strategy=build),
        prepared_runner=prepared, data=object(), trading_days=365, witness=prepared_witness)
    marker = NS(params={"p": 1}, task=NS(start_bar=0, end_bar=6, stage="IS", fold_id=0, candidate_id=F1))
    return executor, marker, factory_calls, native_events


@pytest.mark.parametrize("requested", [False, True])
def test_actual_executor_body_uses_one_original_pass(witness, requested):
    executor, marker, factories, events = executor_fixture(witness)
    binding = witness.cold.codec.ReactiveWorkBindingV1((F1,))
    packet, fingerprint = executor.execute(marker, observer_seed=731,
        **({"physical_work": binding} if requested else {}))
    assert len(factories) == 1 and fingerprint is None and executor.runs == 1
    assert packet.row()["sharpe"] == 1.5
    assert sum(isinstance(e, tuple) and e[0] == "run" for e in events) == 1
    assert executor.active_runner is None
    snapshot = executor.physical_work_snapshot()
    assert (snapshot is not None) == requested
    if requested:
        assert snapshot["native_work"]["status"] == "COMPLETE"
        executor.close()
        assert executor.physical_work_snapshot() == snapshot


@pytest.mark.parametrize("where", ["factory", "native", "metric"])
def test_executor_keeps_preparation_prefix_or_completed_account(witness, where):
    original = LookupError("original native callback") if where == "native" else None
    executor, marker, factories, events = executor_fixture(witness, failure=original, preparation_failure=where == "factory")
    if where == "metric":
        original = ArithmeticError("original metric error")
        def observe(*args, **kwargs):
            raise original
        executor.metric_adapter.observe = observe
    with pytest.raises(LookupError if where != "metric" else ArithmeticError) as caught:
        executor.execute(marker, physical_work=witness.cold.codec.ReactiveWorkBindingV1((F1,)))
    if original is not None:
        assert caught.value is original
    value = executor.physical_work_snapshot()
    assert value["execution_crossings"] == (0 if where == "factory" else 1)
    assert value["execution_outcome"] == {"factory": "NOT_DISPATCHED", "native": "FAILED", "metric": "COMPLETE"}[where]
    assert len(factories) == 1 and executor.active_runner is None


@pytest.mark.parametrize("requested,failed", [(False, False), (True, False), (True, True)])
def test_metric_child_loop_uses_actual_executor_not_scalar_pool(witness, requested, failed, monkeypatch):
    cold = witness.cold
    executor, marker, _, _ = executor_fixture(witness, failure=LookupError("original") if failed else None)
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    request = dict(kind="score", request_id=3, marker=marker, witness_binding=NS(observer_seed=731))
    if requested:
        request["physical_work"] = binding.to_payload()
    requests, responses = iter([request, None]), []
    monkeypatch.setattr(cold.workers, "_memory_snapshot", lambda _: {})
    cold.workers._fork_score_worker_main(NS(), NS(), NS(recv=lambda: next(requests)),
        NS(send=lambda value: responses.append(deepcopy(value))), trading_days=365, max_wall_time_ms=None,
        environment={}, generation=2, session_id="session", metric_executor=executor)
    response = responses[0]
    assert response["kind"] == ("error" if failed else "score")
    assert response["scalar_sessions"]["schema"] == "quantbt-reactive-original-witness-executor-v1"
    assert ("physical_work" in response) == requested
    if requested:
        raw = cold.process.validate_process_work(response["physical_work"], binding,
            session_id="session", generation=2, request_id=3, worker_pid=cold.workers.os.getpid())
        assert raw["capture"]["native_work"]["status"] == ("FAILED" if failed else "COMPLETE")


def test_parent_accepts_only_schema_declared_metric_executor(witness):
    cold = witness.cold
    executor, _, _, _ = executor_fixture(witness)
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    executor.execute(NS(params={}, task=NS(start_bar=0, end_bar=6)), physical_work=binding)
    sidecar = cold.process.process_work_packet(binding, executor.physical_work_snapshot(),
        session_id="session", generation=2, request_id=3)
    response = dict(kind="score", request_id=3, generation=2, physical_work=sidecar, witness={})
    parent, sent, _ = parent_fixture(cold, response)
    parent._metric_executor = executor
    packet = parent.score(NS(), canceled=lambda: False, witness_binding=NS(), physical_work=binding)
    assert isinstance(packet, witness.Packet)
    assert parent.physical_work_snapshot()["capture"]["execution_crossings"] == 1
    assert sent[0]["physical_work"] == binding.to_payload()


@pytest.mark.parametrize("mode,requested", [("inprocess", False), ("inprocess", True), ("process", False), ("process", True)])
def test_boundary_forwards_opt_in_without_changing_default(witness, mode, requested):
    cold = witness.cold
    events = []
    executor, marker, _, _ = executor_fixture(witness)
    binding = executor.binding(marker)
    packet = witness.Packet(binding)
    def execute(marker, **kw):
        events.append(("inprocess", kw))
        return packet, None
    def score(marker, **kw):
        events.append(("process", kw))
        return packet
    executor.execute = execute
    owner = NS(_check_canceled=lambda: None, runtime_config=NS(worker_mode=mode), _cancel=NS(canceled=False),
        _prepared_runner=NS(idx=tuple(range(6))), _ensure_process_worker=lambda: NS(score=score))
    boundary = witness.boundary.ReactiveMetricBoundary.__new__(witness.boundary.ReactiveMetricBoundary)
    boundary.runtime, boundary.score_config = owner, executor.config
    boundary.executor = lambda: executor
    boundary._verified_calls = boundary._packet_bytes = boundary._max_packet_bytes = 0
    boundary.lifecycle = []
    work = cold.codec.ReactiveWorkBindingV1((F1,))
    row, returned, signature = boundary.execute(marker, **({"physical_work": work} if requested else {}))
    assert returned is packet and signature == F1 and row["sharpe"] == 1.5
    assert events[0][0] == mode
    assert ("physical_work" in events[0][1]) == requested
    if requested:
        assert events[0][1]["physical_work"] is work


@pytest.mark.parametrize("requested,window,failed", [(False, False, False), (True, False, False),
    (False, True, False), (True, True, False), (True, False, True), (True, True, True)])
def test_exact_native_control_run_block_forwards_capture_and_always_detaches(cold, requested, window, failed):
    path = ROOT / "src/quantbt/backends/native_event.py"
    tree = ast.parse(path.read_bytes())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and any(
        isinstance(f, ast.FunctionDef) and f.name == "_run_reactive_numeric_coruntime" for f in n.body))
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "_run_reactive_numeric_coruntime")
    block = next(n for n in method.body if isinstance(n, ast.Try) and any(
        isinstance(s, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "work_options" for t in s.targets) for s in n.body))
    capture, events = object(), []
    original = LookupError("original")
    def run(*a, **kw):
        events.append(kw)
        if failed:
            raise original
        return "audit", {}
    runner = NS(run=run, run_window=run, last_callback_name="", last_callback_bar=-1)
    control = NS(attach=lambda r: capture if requested else None, detach=lambda: events.append("detach"))
    namespace = dict(runner=runner, metric_witness_control=control, start_bar=1 if window else 0,
        end_bar=6, idx=tuple(range(6)), strategy=NS(), gil_policy="held_for_session", runtime="numeric_every_bar_v1",
        plan=NS(materialize_python_objects=False), NativeEventStrategyError=RuntimeError)
    code = compile(ast.Module(body=[block], type_ignores=[]), str(path), "exec")
    if failed:
        with pytest.raises(LookupError) as caught:
            exec(code, namespace)
        assert caught.value is original
    else:
        exec(code, namespace)
    assert ("work_capture" in events[0]) == requested
    if requested:
        assert events[0]["work_capture"] is capture
    assert events[-1] == "detach"


@pytest.mark.parametrize("interrupted", [False, True])
def test_auxiliary_metadata_failure_never_replaces_existing_error(cold, interrupted):
    error = KeyboardInterrupt() if interrupted else ArithmeticError("diagnostic getter failed")
    def fail():
        raise error
    owner = NS(metadata=fail)
    if interrupted:
        with pytest.raises(KeyboardInterrupt) as caught:
            cold.workers._worker_owner_diagnostics(owner)
        assert caught.value is error
    else:
        assert cold.workers._worker_owner_diagnostics(owner)["diagnostic_error_type"].endswith("ArithmeticError")
    value = cold.workers._worker_owner_diagnostics(owner, original=LookupError("original"))
    assert value["schema"].endswith("unavailable-v1") and "session_runs" not in value


@pytest.mark.parametrize("failed", [False, True])
def test_requested_missing_capture_is_not_a_successful_work_certificate(cold, failed):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    def fail():
        raise ArithmeticError("work getter failed")
    request = dict(request_id=3, physical_work=binding.to_payload())
    sidecar = cold.workers._worker_work_sidecar(request, NS(physical_work_snapshot=fail), "session", 2,
                                              original=LookupError("original") if failed else None)
    assert sidecar["physical_work"]["capture"] is None
    assert sidecar["physical_work_error_type"].endswith("ArithmeticError")
    response = dict(kind="error" if failed else "score", request_id=3, generation=2,
        row={"sharpe": 1.5}, error_type="LookupError", message="original", **sidecar)
    parent, _, _ = parent_fixture(cold, response)
    if failed:
        with pytest.raises(cold.workers.ReactiveWfoWorkerError, match="LookupError: original"):
            parent.score(NS(), canceled=lambda: False, physical_work=binding)
    else:
        with pytest.raises(ValueError, match="lacks its requested"):
            parent.score(NS(), canceled=lambda: False, physical_work=binding)
    transport = parent.physical_work_transport_snapshot()
    assert transport["producer_capture_error_type"].endswith("ArithmeticError")
    assert (parent.physical_work_snapshot() is None) == (not failed)
