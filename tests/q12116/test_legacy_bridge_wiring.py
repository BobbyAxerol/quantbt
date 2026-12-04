"""Exact production bridge/scorer bodies, using no native or account engine."""
import ast
from pathlib import Path
from threading import RLock
from time import perf_counter_ns
from types import MethodType, SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from quantbt.optimization.work_capture import capture_actual_work, work_span
from quantbt.optimization.work_lineage import TaskSpec, batch_scope, task_scope
from quantbt.optimization.legacy_work_capture import direct_identity, legacy_invocation

ROOT = Path(__file__).resolve().parents[2]
SHA = "a" * 64


def methods(path, cls, names, namespace, package):
    tree = ast.parse((ROOT / path).read_bytes())
    owner = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)
    nodes = [n for n in owner.body if getattr(n, "name", None) in names]
    assert {n.name for n in nodes} == set(names)
    namespace.update(__name__="_legacy_bridge_exact_cold", __package__=package)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(ROOT / path), "exec",
        flags=__import__("__future__").annotations.compiler_flag), namespace)
    return namespace


def direct(*, failure=None, adapt_failure=False, bad_owner=False):
    calls = []
    output = NS(fill_count=True if bad_owner else 3, command_count=5)
    def execute():
        calls.append("execute")
        if failure is not None: raise failure
        return output
    request = NS(signature=SHA, request_bytes=128, core=NS(execute_typed=execute))
    class Cache:
        diagnostics = dict(literal=True)
        def prepare_market(self, **kw): return "literal market"
        def prepare_template(self, market, **kw): return "literal template"
        def direct_target_request(self, template, **kw): return request
    ns = methods("src/quantbt/backends/native_vectorized.py", "NativeVectorizedBackend", {"_rust_target_payload"},
        dict(np=np, NativeExecutionPreparationCache=Cache), "quantbt.backends")
    def metadata(*args, **kwargs):
        if adapt_failure: raise ArithmeticError("literal target adaptation failure")
        return dict(literal=True)
    owner = NS(_rust_target_preparation=None, config=NS(account=NS(initial_capital=20000., maintenance_ratio=.005),
        execution=NS(slippage_rate=0.), use_funding=True), _rust_target_execution_metadata=metadata)
    owner.run = MethodType(ns["_rust_target_payload"], owner)
    market = np.ones((3, 1))
    kwargs = dict(idx=pd.date_range("2024", periods=3, tz="UTC"), symbol_list=["A"],
        closes_m=market, highs_m=market, lows_m=market, target_m=market, funding_m=np.zeros((3, 1)),
        is_funding=np.zeros(3, dtype=bool), contract_sizes=np.ones(1), leverages=np.ones(1),
        fee_rates=np.zeros(1), constraints=NS(qty_step=np.zeros(1), min_qty=np.zeros(1), min_notional=np.zeros(1)),
        target_kind="units", equity_fraction=np.ones(1), output_profile=0)
    return owner, kwargs, calls, output


@pytest.mark.parametrize("enabled", [False, True])
def test_exact_target_preserves_result_and_native_call(enabled):
    owner, kwargs, calls, output = direct()
    with capture_actual_work(run_id="direct", producer_revision=SHA, lineage=True, legacy=enabled) as capture:
        with task_scope("candidate_is"):
            actual, metadata, cache = owner.run(**kwargs)
    assert actual is output and metadata == cache == dict(literal=True) and calls == ["execute"]
    snapshot = capture.legacy_snapshot()
    if not enabled: assert snapshot is None
    else:
        row = snapshot.records[0]
        assert row.task_ids == (1,) and row.execution_crossings == 1
        assert (row.raw_owner_fills, row.raw_owner_commands) == (3, 5)
        assert row.execution_outcome == "COMPLETE" and row.closed
        assert snapshot.metadata()["records"][0]["scored_bars"] is None


@pytest.mark.parametrize("kind", ["native", "cancel", "adapt", "owner"])
def test_target_failure_custody_does_not_repeat_execution(kind):
    failure = LookupError("literal native failure") if kind == "native" else KeyboardInterrupt("literal cancellation") if kind == "cancel" else None
    owner, kwargs, calls, _ = direct(failure=failure, adapt_failure=kind == "adapt", bad_owner=kind == "owner")
    with capture_actual_work(run_id="failed", producer_revision=SHA, lineage=True, legacy=True) as capture:
        with pytest.raises((LookupError, KeyboardInterrupt, ArithmeticError, ValueError)):
            owner.run(**kwargs)
    row = capture.legacy_snapshot().records[0]
    assert calls == ["execute"] and row.closed and row.execution_crossings == 1
    assert row.execution_outcome == ("FAILED" if kind == "native" else "CANCELLED" if kind == "cancel" else "COMPLETE")
    if kind in ("adapt", "owner"): assert row.post_execution_exception_type is not None
    assert capture.legacy_snapshot().metadata()["unbound_bridge_ids"] == [1]


def prepared(*, failure=None, getter_failure=False, adapt_failure=False):
    entries = tuple(NS(request=NS(signature=SHA, request_bytes=128), binding_fingerprint=str(i + 1) * 64,
        candidate_id=5, fold_id=7, scenario_id=i, native_binding="binding-" + str(i)) for i in range(3))
    columns = [np.array([5] * 3), np.array([7] * 3), np.arange(3), np.array([0, 2, 3]),
        *[np.ones(3) for _ in range(5)], np.array([-1, 0, 1])]
    events = []
    class Matrix:
        def score_columns(self):
            if getter_failure: raise TypeError("literal matrix getter failure")
            return tuple(columns)
        def as_dict(self): return {k: columns[i] for i, k in enumerate(("candidate_id", "fold_id", "scenario_id", "status"))} | {"error_slot": columns[9]}
        def errors(self): return ("literal failed row",)
    def execute(bindings):
        events.append(tuple(bindings))
        if failure is not None: raise failure
        return Matrix()
    def adapt(*args, **kwargs):
        if adapt_failure: raise ArithmeticError("literal prepared adaptation failure")
        return "literal adapted result"
    ns = methods("src/quantbt/backends/native_prepared_evaluation.py", "NativePreparedEvaluationRuntimeV1",
        {"evaluate", "evaluate_score_columns"}, dict(perf_counter_ns=perf_counter_ns,
            _shared_native_memory_bytes=lambda entries: 384, _request_bars=lambda request: 3,
            _request_output_profile=lambda request: "score", _adapt_native_matrix=adapt, _adapt_native_score_columns=adapt), "quantbt.backends")
    owner = NS(_assert_open=lambda: None, _validate_bindings=lambda entries: None, workers=1,
        runtime_budget=NS(require_preflight=lambda **kw: None), _lock=RLock(), _active_batches=0,
        _assert_open_locked=lambda: None, _native_runtime=NS(execute_score=execute))
    for name in ("evaluate", "evaluate_score_columns"): setattr(owner, name, MethodType(ns[name], owner))
    return owner, entries, events


@pytest.mark.parametrize("method", ["evaluate", "evaluate_score_columns"])
def test_batch_crossing_is_one_not_one_per_row(method):
    owner, entries, events = prepared()
    specs = tuple(TaskSpec("candidate_is") for _ in entries)
    with capture_actual_work(run_id="batch", producer_revision=SHA, lineage=True, legacy=True) as capture:
        with batch_scope(specs, (0, 1, 2), {}):
            assert getattr(owner, method)(entries) == "literal adapted result"
    row = capture.legacy_snapshot().records[0]
    assert len(events) == 1 and owner._active_batches == 0
    assert row.task_ids == (1, 2, 3) and row.execution_crossings == 1
    assert tuple(r[3] for r in row.raw_rows) == (0, 2, 3)
    data = capture.legacy_snapshot().metadata()
    assert data["execution_crossings"] == 1 and not data["raw_owner_observations_qualified"]
    assert data["records"][0]["native_account_starts"] is None


@pytest.mark.parametrize("method", ["evaluate", "evaluate_score_columns"])
@pytest.mark.parametrize("phase", ["native", "adapt"])
def test_prepared_failure_keeps_execution_and_releases_active_slot(method, phase):
    owner, entries, events = prepared(failure=LookupError("literal execute") if phase == "native" else None, adapt_failure=phase == "adapt")
    with capture_actual_work(run_id="batch-failure", producer_revision=SHA, lineage=True, legacy=True) as capture:
        with pytest.raises((LookupError, ArithmeticError)): getattr(owner, method)(entries)
    row = capture.legacy_snapshot().records[0]
    assert len(events) == 1 and owner._active_batches == 0 and row.closed
    assert row.execution_outcome == ("FAILED" if phase == "native" else "COMPLETE")
    if phase == "adapt": assert row.raw_rows is not None and row.post_execution_exception_type is not None


def test_hot_getter_failure_is_not_zero_account_work():
    owner, entries, events = prepared(getter_failure=True)
    with capture_actual_work(run_id="getter", producer_revision=SHA, lineage=True, legacy=True) as capture:
        with pytest.raises(TypeError): owner.evaluate_score_columns(entries)
    row = capture.legacy_snapshot().records[0]
    assert len(events) == 1 and row.execution_outcome == "COMPLETE"
    assert row.raw_rows is None and row.post_execution_exception_type == "builtins.TypeError"


@pytest.mark.parametrize("enabled", [False, True])
def test_prepared_missing_columns_keeps_original_error_and_once_only_dispatch(enabled):
    from quantbt.optimization.legacy_work_capture import prepared_score_invocation
    calls = []
    runtime = NS(execute_score=lambda bindings: calls.append(tuple(bindings)) or NS())
    entry = NS(request=NS(signature=SHA), binding_fingerprint=SHA, candidate_id=0,
               fold_id=0, scenario_id=0, native_binding="literal")
    with capture_actual_work(run_id="missing-columns", producer_revision=SHA, lineage=True, legacy=enabled) as capture:
        with pytest.raises(RuntimeError, match="lacks the scalar-columns prepared-score API"):
            with prepared_score_invocation(runtime, (entry,), columns=True):
                pytest.fail("missing getter cannot enter adaptation")
    assert calls == [("literal",)]
    if enabled:
        row = capture.legacy_snapshot().records[0]
        assert row.execution_outcome == "COMPLETE" and row.post_execution_exception_type == "builtins.RuntimeError"


@pytest.mark.parametrize("enabled", [False, True])
def test_prepared_cold_getter_failure_preserves_error_without_second_execution(enabled):
    from quantbt.optimization.legacy_work_capture import prepared_score_invocation
    calls, failure = [], LookupError("literal cold getter")
    class Matrix:
        def as_dict(self): raise failure
    runtime = NS(execute_score=lambda bindings: calls.append(tuple(bindings)) or Matrix())
    entry = NS(request=NS(signature=SHA), binding_fingerprint=SHA, candidate_id=0,
               fold_id=0, scenario_id=0, native_binding="literal")
    with capture_actual_work(run_id="cold-getter", producer_revision=SHA, lineage=True, legacy=enabled) as capture:
        with pytest.raises(LookupError) as error:
            with prepared_score_invocation(runtime, (entry,)):
                pytest.fail("getter failure cannot enter adaptation")
        assert error.value is failure
    assert calls == [("literal",)]
    if enabled:
        row = capture.legacy_snapshot().records[0]
        assert row.raw_rows is None and row.execution_outcome == "COMPLETE" and row.closed


def test_noncallable_delegate_does_not_claim_crossing():
    with capture_actual_work(run_id="not-callable", producer_revision=SHA, lineage=True, legacy=True) as capture:
        with pytest.raises(TypeError):
            with legacy_invocation(lambda: direct_identity(NS(signature=SHA))) as work:
                work.call(None)
    row = capture.legacy_snapshot().records[0]
    assert row.execution_crossings == 0 and row.execution_outcome == "NOT_DISPATCHED"
    assert row.pre_execution_exception_type == "builtins.TypeError"


@pytest.mark.parametrize("size", [1, 3])
def test_nested_batch_uses_new_roster_not_enclosing_task(size):
    from quantbt.optimization.work_lineage import active_task_ids, physical_task
    with capture_actual_work(run_id="nested", producer_revision=SHA, lineage=True, legacy=True) as capture:
        with task_scope("observer_forward") as parent:
            with batch_scope(tuple(TaskSpec("candidate_is") for _ in range(size)), tuple(range(size)), {}) as ids:
                assert active_task_ids() == ids and parent.id not in ids
                with physical_task(0): assert active_task_ids() == (ids[0],)
                with task_scope("selected_replay") as inner: assert active_task_ids() == (inner.id,)
                assert active_task_ids() == ids
            assert active_task_ids() == (parent.id,)


def test_invocation_cannot_dispatch_under_nested_task_or_fresh_context():
    from contextvars import Context
    calls = []
    with capture_actual_work(run_id="context", producer_revision=SHA, lineage=True, legacy=True) as capture:
        with task_scope("candidate_is"):
            with legacy_invocation(lambda: direct_identity(NS(signature=SHA))) as work:
                with task_scope("observer_forward"):
                    with pytest.raises(RuntimeError, match="task context changed"):
                        work.call(lambda: calls.append("wrong-task"))
                with pytest.raises(RuntimeError, match="not active"):
                    Context().run(lambda: work.call(lambda: calls.append("wrong-context")))
                work.call(lambda: calls.append("permitted"))
    assert calls == ["permitted"] and capture.legacy_snapshot().records[0].execution_crossings == 1


def test_capacity_charges_copied_task_rosters_and_cold_snapshot():
    from dataclasses import replace
    from quantbt.optimization.work_capture import CaptureCapacityError
    from quantbt.optimization.legacy_work_capture import LegacyCaptureSnapshot
    with capture_actual_work(run_id="roster", producer_revision=SHA, lineage=True, legacy=True, maximum_records=3) as capture:
        with batch_scope((TaskSpec("candidate_is"),) * 3, (0, 1, 2), {}):
            with legacy_invocation(lambda: direct_identity(NS(signature=SHA))) as work: work.call(lambda: None)
            with pytest.raises(CaptureCapacityError):
                with legacy_invocation(lambda: direct_identity(NS(signature=SHA))): pytest.fail("unbudgeted roster")
    row = capture.legacy_snapshot().records[0]
    with pytest.raises(ValueError, match="capacity"):
        LegacyCaptureSnapshot("cold", SHA, (row, replace(row, invocation=2)), True, maximum_records=3)


@pytest.mark.parametrize("enabled", [False, True])
def test_standalone_endpoint_scorer_preserves_unplanned_call(enabled):
    ns = methods("src/quantbt/endpoint.py", "_WalkForwardEndpointScorer", {"score_batch"}, {}, "quantbt")
    class Scorer:
        _native_prepared_wfo = None
        mode5_metric_policy = None
        def __call__(self, **task):
            with legacy_invocation(lambda: direct_identity(NS(signature=SHA))) as work:
                return {"literal": True} if work is None else work.call(lambda: {"literal": True})
    scorer = Scorer()
    task = dict(data=None, output=None, index=None, fold=None, params={}, context="standalone", trading_days=365)
    with capture_actual_work(run_id="unplanned", producer_revision=SHA, lineage=True, legacy=enabled) as capture:
        assert MethodType(ns["score_batch"], scorer)([task]) == [{"literal": True}]
    if enabled:
        assert capture.legacy_snapshot().metadata()["unbound_bridge_ids"] == [1]
    else: assert capture.legacy_snapshot() is None


@pytest.mark.parametrize("mode5", [False, True])
def test_exact_endpoint_fallback_joins_physical_tasks_and_keeps_failed_prefix(mode5):
    ns = methods("src/quantbt/endpoint.py", "_WalkForwardEndpointScorer", {"score_batch"}, {}, "quantbt")
    calls = []
    class Scorer:
        _native_prepared_wfo = NS(score_batch=lambda entries: None)
        mode5_metric_policy = object() if mode5 else None
        def __call__(self, **task):
            with legacy_invocation(lambda: direct_identity(NS(signature=SHA))) as work:
                def execute():
                    calls.append(task["params"]["ordinal"])
                    if len(calls) == 2: raise LookupError("literal second task failure")
                    return dict(sharpe=1.)
                return execute() if work is None else work.call(execute)
    scorer = Scorer()
    scorer.score_batch = MethodType(ns["score_batch"], scorer)
    entries = [dict(data=None, output=None, index=None, fold=None, params=dict(ordinal=i), context="IS", trading_days=365) for i in range(3)]
    with capture_actual_work(run_id="fallback", producer_revision=SHA, lineage=True, legacy=True) as capture:
        with work_span("strategy_evaluation", "literal_shared_dispatch") as source: generation = source.id
        specs = tuple(TaskSpec("candidate_is", generation_ids=(generation,)) for _ in entries)
        with pytest.raises(LookupError):
            with batch_scope(specs, (0, 1, 2), {}): scorer.score_batch(entries)
    assert calls == [0, 1]
    rows = capture.legacy_snapshot().records
    assert [r.task_ids for r in rows] == [(1,), (2,)]
    assert [r.execution_outcome for r in rows] == ["COMPLETE", "FAILED"]
    tasks = capture.lineage_snapshot().logical_tasks
    assert [t.outcome for t in tasks] == ["COMPLETE", "FAILED", "NOT_STARTED"]
    assert all(t.generation_ids == (generation,) for t in tasks)
    assert all(s.kind != "financial_window" for s in capture.snapshot().records)
