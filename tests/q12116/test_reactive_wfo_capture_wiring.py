"""Cold marker/fork wiring with doubles; no native account or real fork proof."""
from contextvars import ContextVar, copy_context
from dataclasses import dataclass, replace
import ast
import importlib.util
import json
import os
from pathlib import Path
import sys
import subprocess
from types import ModuleType, SimpleNamespace as NS

import pandas as pd
import pytest

from .test_reactive_native_work import cold, work

ROOT = Path(__file__).resolve().parents[2]
REVISION = "f" * 64


@dataclass(frozen=True)
class ColdTask:
    run_id: str = "cold-prepared-run"
    candidate_id: str = "cold-candidate"
    fold_id: int = 2
    stage: str = "anti-leakage in-sample search"
    start_bar: int = 0
    end_bar: int = 6
    history_start_bar: int = 0
    history_end_bar: int = 5
    seed: int = 731
    market_signature: str = "a" * 64

    @property
    def bars(self):
        return self.end_bar - self.start_bar


@pytest.fixture
def wiring(cold, monkeypatch):
    package = cold.package

    def load(suffix, relative):
        spec = importlib.util.spec_from_file_location(package + suffix, ROOT / relative)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        return module

    capture = sys.modules[package + ".optimization.work_capture"]
    load(".core.order_ambiguity", "src/quantbt/core/order_ambiguity.py")
    load(".optimization.work_telemetry", "src/quantbt/optimization/work_telemetry.py")
    lineage = load(".optimization.work_lineage", "src/quantbt/optimization/work_lineage.py")
    load(".optimization.source_work_plan", "src/quantbt/optimization/source_work_plan.py")
    plan = load(".optimization.wfo_work_lineage", "src/quantbt/optimization/wfo_work_lineage.py")
    load(".optimization.reactive_wfo_capture", "src/quantbt/optimization/reactive_wfo_capture.py")
    meta = ModuleType(package + ".optimization.meta_selection");meta.__path__ = []
    monkeypatch.setitem(sys.modules, meta.__name__, meta)
    common = load(".optimization.meta_selection.common", "src/quantbt/optimization/meta_selection/common.py")
    observer = ModuleType(meta.__name__ + ".observer")
    observer.economics_identity = lambda config, **kwargs: common.digest(dict(fee=config.fee))
    observer.canonical_metric_contract = lambda **kwargs: NS(metric_id=common.digest(kwargs))
    monkeypatch.setitem(sys.modules, observer.__name__, observer)
    helper = load(".backends.reactive_wfo_work", "src/quantbt/backends/reactive_wfo_work.py")
    return NS(cold=cold, capture=capture, lineage=lineage, plan=plan, helper=helper)


def runtime_fixture(wiring, *, process=False, failure=None):
    calls = []
    index = pd.date_range("2022-01-01", periods=6, freq="h", tz="UTC")
    marker = NS(task=ColdTask(), params={"p": 2})
    config = NS(scoring_trading_days=365, fold_account_policy="reset_flat")

    class Session:
        def __init__(self):
            self.last = None

        def score(self, marker, *, physical_work=None, canceled=None):
            calls.append((marker, physical_work))
            if physical_work is not None:
                native = work(physical_work.request_fingerprints[0], status="FAILED" if failure else "COMPLETE")
                value = dict(schema="quantbt.reactive.python_work_capture.v1", binding=physical_work.to_payload(),
                    producer_pid=os.getpid(), execution_crossings=1,
                    execution_outcome="FAILED" if failure else "COMPLETE",
                    execution_exception_type="builtins.LookupError" if failure else None,
                    capture_error_type=None, post_execution_exception_type=None,
                    native_work=native, caller_lineage_qualified=False, six_counter_complete=False)
                self.last = wiring.cold.process.process_work_packet(physical_work, value,
                    session_id="cold", generation=1, request_id=1) if process else value
            if failure is not None:
                raise failure
            return {"sharpe": 1.5} if process else ({"sharpe": 1.5}, None)

        def physical_work_snapshot(self):
            return self.last

        def physical_work_transport_snapshot(self):
            if not process or self.last is None:
                return None
            return dict(response=dict(request_id=self.last["request_id"], generation=self.last["generation"],
                kind="error" if failure else "score", physical_work=json.loads(json.dumps(self.last))),
                validation_error_type=None)

    session = Session()
    runtime = NS(_adapter=NS(market_signature=marker.task.market_signature, run_id=marker.task.run_id),
        _prepared_runner=NS(idx=index), config=config, endpoint=NS(config=NS(fee=0.0004)),
        symbols=("ETH",), runtime_config=NS(worker_mode="process" if process else "inprocess"),
        _meta_boundary=None, _scalar_sessions=session if not process else None,
        _process_worker=session if process else None, _cancel=NS(canceled=False),
        _ensure_scalar_sessions=lambda: session, _ensure_process_worker=lambda: session)
    return runtime, marker, calls, session


def source_owner(wiring, **kwargs):
    return wiring.capture.capture_actual_work(run_id="cold-wfo", producer_revision=REVISION,
        lineage=True, reactive=True, **kwargs)


def test_disabled_collection_does_not_prepare_identity_or_read_getters(wiring, monkeypatch):
    monkeypatch.setattr(wiring.helper, "request_binding", lambda *a, **k: pytest.fail("disabled identity"))
    seen = []
    assert wiring.helper.collect_dispatch(None, None, 0, route="scalar", retention="score",
        delegate=lambda binding: seen.append(binding) or 7,
        snapshot=lambda: pytest.fail("disabled getter")) == 7
    assert seen == [None]


@pytest.mark.parametrize("value", [0, 1, None, "yes", []])
def test_reactive_opt_in_rejects_nonbool_before_source_work(wiring, value):
    with pytest.raises(TypeError, match="reactive"):
        with wiring.capture.capture_actual_work(run_id="bad", producer_revision=REVISION,
                lineage=True, reactive=value):
            pytest.fail("invalid opt-in entered")


def test_reactive_requires_shared_lineage(wiring):
    with pytest.raises(TypeError, match="enabled lineage"):
        with wiring.capture.capture_actual_work(run_id="bad", producer_revision=REVISION, reactive=True):
            pytest.fail("missing planner entered")


@pytest.mark.parametrize("process", [False, True])
def test_original_marker_dispatch_joins_planner_once_and_detaches(wiring, process):
    runtime, marker, calls, session = runtime_fixture(wiring, process=process)
    engine = NS(config=NS(optimization_schedule="per_fold_causal"),
        scorer=NS(score_config=NS(report_level="score")),
        _wfo_execution_scope=dict(_work_roles=("candidate_is",), _work_generations=((),),
            study_id=2, trial_id=3, stage="is_search", candidate_id=marker.task.candidate_id, rng_seed=731))
    fold = NS(fold_id=marker.task.fold_id)
    entries = ((marker, runtime._prepared_runner.idx, fold, marker.params, marker.task.stage),)
    with source_owner(wiring) as capture:
        with wiring.plan.logical_batch(engine, entries, (0,), {}, None):
            assert wiring.helper.score_marker(runtime, marker, 0) == {"sharpe": 1.5}
    assert len(calls) == 1 and calls[0][1] is not None
    snapshot = capture.reactive_snapshot()
    assert len(snapshot.records) == 1
    value = snapshot.metadata()
    json.dumps(value, allow_nan=False)
    assert value["six_counter_complete"] is False and value["whole_study_qualified"] is False
    before = snapshot.metadata()
    session.last.clear()
    assert snapshot.metadata() == before
    plan = capture.source_plan_snapshot()
    assert len(plan.logical_tasks) == 1
    assert plan.logical_tasks[0].role == "candidate_is" and plan.logical_tasks[0].outcome == "COMPLETE"
    assert plan.logical_tasks[0].generation_ids == (1,)
    assert plan.source_spans[0].source == "ReactiveWfo.marker_evaluation_dispatch"


def test_marker_failure_keeps_original_exception_and_source_failure(wiring):
    original = LookupError("cold original callback")
    runtime, marker, calls, _ = runtime_fixture(wiring, failure=original)
    with source_owner(wiring) as capture:
        with pytest.raises(LookupError) as caught:
            wiring.helper.score_marker(runtime, marker, 0)
    assert caught.value is original and len(calls) == 1
    assert capture.snapshot().records[0].outcome == "FAILED"
    assert len(capture.reactive_snapshot().records) == 1


def test_metric_original_boundary_is_not_dispatched_twice(wiring):
    runtime, marker, calls, session = runtime_fixture(wiring)
    seen = []
    def execute(marker, **kwargs):
        seen.append(kwargs)
        row, _ = session.score(marker, physical_work=kwargs["physical_work"])
        return row, "original-packet", "market-signature"
    boundary = NS(runtime=runtime, _executor=session, _execute=execute)
    runtime._meta_boundary = boundary
    with source_owner(wiring) as capture:
        assert wiring.helper.score_marker(runtime, marker, 0) == {"sharpe": 1.5}
    assert len(calls) == len(seen) == 1
    assert seen[0]["physical_work"] is not None
    assert capture.reactive_snapshot().records[0].route == "metric"


@pytest.mark.parametrize("changed", ["params", "fee", "retention", "seed", "window", "observer"])
def test_request_identity_changes_only_by_explicit_request_inputs(wiring, changed):
    runtime, marker, _, _ = runtime_fixture(wiring)
    before = wiring.helper.request_binding(runtime, marker, retention="score")
    options = dict(retention="score")
    if changed == "params": marker.params = {"p": 3}
    elif changed == "fee": runtime.endpoint.config.fee = 0.001
    elif changed == "retention": options["retention"] = "minimal"
    elif changed == "seed": marker.task = replace(marker.task, seed=732)
    elif changed == "window": marker.task = replace(marker.task, start_bar=1)
    else: options["observer_seed"] = 731
    assert wiring.helper.request_binding(runtime, marker, **options) != before


@pytest.mark.parametrize("field", ["run_id", "market_signature"])
def test_foreign_marker_fails_before_dispatch(wiring, field):
    runtime, marker, calls, _ = runtime_fixture(wiring)
    marker.task = replace(marker.task, **{field: "b" * 64})
    with source_owner(wiring):
        with pytest.raises(ValueError, match="another prepared"):
            wiring.helper.score_marker(runtime, marker, 0)
    assert calls == []


def test_unjoined_branches_remain_explicit_source_reasons(wiring):
    with source_owner(wiring) as capture:
        wiring.helper.mark_unjoined_branch("selected_cold_oos")
    assert "reactive_unjoined:selected_cold_oos" in capture.source_plan_snapshot().reasons


def test_same_process_detach_is_noop_and_keeps_user_context(wiring):
    application = ContextVar("cold_application", default="user")
    with source_owner(wiring) as capture:
        assert not wiring.capture.detach_inherited_capture_after_fork()
        assert wiring.capture.current_capture() is capture and application.get() == "user"


def test_child_context_only_drops_parent_telemetry_not_user_or_parent(wiring, monkeypatch):
    application = ContextVar("cold_application", default="user")
    with source_owner(wiring) as capture:
        with wiring.lineage.task_scope("candidate_is") as task:
            with wiring.lineage.batch_scope((wiring.lineage.TaskSpec("candidate_is"),), (0,), {}):
                child = copy_context();pid = os.getpid()
                with monkeypatch.context() as patch:
                    patch.setattr(wiring.capture.os, "getpid", lambda: pid + 1)
                    assert child.run(wiring.capture.detach_inherited_capture_after_fork)
                    assert child.run(wiring.capture.current_capture) is None
                assert child.run(application.get) == "user"
                assert child.run(wiring.lineage._TASK.get) is None
                assert child.run(wiring.lineage._BATCH.get) is None
                assert wiring.capture.current_capture() is capture
                assert wiring.lineage.current_task_handle() is task
                assert wiring.lineage._BATCH.get() is not None


def close_method(source, finalize):
    tree = ast.parse(source)
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "_Capture")
    method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "_close")
    namespace = {"_finalize": finalize}
    exec(compile(ast.Module(body=[method], type_ignores=[]), "sealed_close_method", "exec"), namespace)
    return namespace["_close"]


@pytest.mark.parametrize("failed", [(), ("financial",), ("legacy",), ("lineage",),
    ("numba_units",), ("numba_portfolio",), ("financial", "numba_portfolio")])
def test_disabled_reactive_preserves_current_sealed_financial_close_order(wiring, failed):
    relative = "src/quantbt/optimization/work_capture.py"
    before = subprocess.check_output(["git", "show", "3e65ebc:" + relative], cwd=ROOT)
    results = []
    for source in (before, (ROOT / relative).read_bytes()):
        events = []
        def make(role):
            def close():
                events.append(role)
                if role in failed:
                    raise LookupError(role)
            return NS(close=close)
        owner = NS(_check=lambda: None, _open=True, _financial_work=make("financial"),
            _legacy_work=make("legacy"), _lineage=make("lineage"),
            _numba_units=make("numba_units"), _numba_portfolio=make("numba_portfolio"), _reactive_work=None)
        caught = None
        try:
            close_method(source, wiring.capture._finalize)(owner)
        except LookupError as error:
            caught = error.args
        results.append((events, caught, owner._open))
    assert results[0] == results[1]
