"""Financial original-report source doubles, NOT_RUN until Main seals writers.

Real source/lineage/metric recorders and Python bridge snapshots are used here.
Literal native/score/parent facts are not native, account or public-run proof.
"""
from __future__ import annotations

import ast
from contextlib import contextmanager
from copy import copy, deepcopy
from dataclasses import dataclass, fields, replace
import gc
import importlib
import inspect
from pathlib import Path
import pickle
import sys
from types import MappingProxyType, ModuleType, SimpleNamespace as NS
import weakref

import pytest

from .test_metric_source_capture import source, invoke, REVISION, REQUEST
from .test_metric_work_boundaries import cold_factory, cold, literal_result
from .test_reactive_result_report_work import report_work


ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "src/quantbt/backends/financial_wfo_runtime.py"
FOREIGN = "f" * 64
ROLES = ("candidate_is", "counterfactual_forward", "history_label",
         "observer_forward", "deployment", "selected_replay")
UNBOUND = {"source_span_id": None, "task_ids": ()}


@dataclass
class NativeDouble:
    summary_calls: int = 0

    def summary(self):
        self.summary_calls += 1
        return {"literal_parent": 17}

    @property
    def actual_work(self):
        raise AssertionError("report provenance read a native getter")

    def financial_actual_work_snapshot(self):
        raise AssertionError("report provenance reread native work")


@dataclass
class ScoreDouble:
    calls: int = 0
    failure: object = None
    reason: object = None
    metric_identity: str = "b" * 64
    identity: str = "c" * 64
    raw_sharpe: float = 1.25
    total_return: float = 0.1
    max_drawdown: float = 0.02
    mean_return: float = 0.01
    sample_count: int = 2
    opening_nav: float = 100.0
    opening_at_ns: int = 0
    original_fill_count: int = 3
    activity_status: str = "ACTIVE"

    @property
    def status(self):
        return NS(value="VALID")

    def validate_snapshot(self):
        self.calls += 1
        if self.failure is not None:
            raise self.failure


@dataclass(frozen=True, slots=True)
class ReplayDouble:
    native: object
    metadata: object
    observation_history: object = None

    def summary(self):
        return self.native.summary()


class CollectorDouble:
    """Only the collector shell is fake; invocation/snapshot code is real."""
    def __init__(self, owner):
        self.capture = owner
        self.records = []
        self.closed = False

    def close(self):
        self.closed = True

    def snapshot(self):
        return NS(run_id=self.capture._run_id, producer_revision=self.capture._revision,
            binding="literal-source-only", identity_status="OPEN",
            records=tuple(row.snapshot() for row in self.records))


@pytest.fixture
def financial(report_work, monkeypatch):
    source = report_work
    package = source.work.__name__.split(".")[0]
    source.bridge = importlib.import_module(package + ".optimization.financial_work_capture")
    source.native_work = importlib.import_module(package + ".optimization.native_work_snapshot")
    module = ModuleType(package + ".backends._financial_report_source_double")
    module.__package__ = package + ".backends"
    monkeypatch.setitem(sys.modules, module.__name__, module)
    module.__dict__.update(dataclass=dataclass, replace=replace, MappingProxyType=MappingProxyType,
        NativeFinancialReplayResult=ReplayDouble, FinancialWfoScore=ScoreDouble,
        observe_metric_call=source.work.observe_metric_call,
        observe_original_result_report=source.report_work.observe_original_result_report,
        transfer_financial_result=source.report_work.transfer_financial_result,
        current_capture=source.capture.current_capture)
    parsed = ast.parse(RUNTIME.read_bytes())
    nodes = [node for node in parsed.body
             if getattr(node, "name", None) in {"FinancialWfoResultV1", "attach_financial_wfo_result"}]
    assert len(nodes) == 2
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(RUNTIME), "exec"), vars(module))
    source.runtime = module
    return source


def result_of(source):
    return source.runtime.FinancialWfoResultV1(NativeDouble(), {}, ("retained-history",), ScoreDouble())


@contextmanager
def capture(source, *, collector=True, **options):
    settings = dict(lineage=True, metrics=True)
    settings.update(options)
    with source.capture.capture_actual_work(run_id="financial-original-reports",
            producer_revision=REVISION, **settings) as owner:
        if collector:
            owner._financial_work = CollectorDouble(owner)
        yield owner


def native_snapshot(source, account_owner):
    return source.native_work.NativeWorkSnapshotV1(schema_version=1, account_owner=account_owner,
        account_generation=0, fill_definition="committed_nonzero_execution_fill_events_v1",
        command_definition="submitted_execution_commands_including_rejected_v1",
        scored_bar_definition="actually_executed_scoring_bars_v1", original_nonzero_fills=3,
        order_contract=True, submitted_commands=1, command_status="MEASURED",
        static_external_submissions=1, callback_submissions=0, typed_callback_submissions=0,
        algorithm_submissions=0, package_submissions=0, bar_controller_submissions=0,
        atomic_package_submissions=0, bar_controller_contract=False, scored_bars=None,
        scored_bars_status="NOT_APPLICABLE",
        scored_bars_reason="EVENT_ONLY_FINANCIAL_OWNER_HAS_NO_SCORING_BAR_POPULATION_V1",
        capture_complete=True)


@contextmanager
def window(source, owner):
    with source.capture.work_span("financial_window", "test.original_financial_window") as span:
        with source.lineage.account_scope(span.id) as task:
            span.bind_request(REQUEST)
            task.bind_request(REQUEST)
            span.set_phase("execution")
            collector = owner._financial_work
            row = source.bridge._FinancialInvocation(collector, len(collector.records) + 1,
                span.id, REQUEST, "static")
            collector.records.append(row)
            row.native_work = native_snapshot(source, row.invocation)
            row.finish(None)
            span.set_phase("measurement")
            yield row


def original(source, owner, result, *, role="candidate_is"):
    with source.lineage.task_scope(role):
        with window(source, owner):
            source.report_work.register_financial_result(result, REQUEST)
    return result


def context(row):
    return dict(row.context)


@pytest.mark.parametrize("role", ROLES)
def test_original_post_task_report_has_exact_context_without_snapshot_enrichment(financial, role):
    source = financial
    result = result_of(source)
    expected = result.full_report()
    with capture(source) as owner:
        assert original(source, owner, result, role=role) is result
        task, = owner._lineage._tasks
        assert task.outcome == task.window_outcome == "COMPLETE"
        assert task.bridge_invocations == () and not task.account_entered and task.account_outcome is None
        assert result.score.calls == result.native.summary_calls == 1
        before = (tuple(owner._records), tuple(owner._lineage._tasks))
        assert result.full_report(scope="oos") == expected
        assert source.lineage.active_task_ids() == () and source.capture._PARENT.get() is None
        assert (tuple(owner._records), tuple(owner._lineage._tasks)) == before
        assert len(owner._financial_work.records) == 1
    row, = owner.metric_snapshot().records
    assert context(row) == {"source_span_id": 1, "task_ids": (1,)}
    assert (row.source, row.operation, row.binding, row.outcome) == (
        "FinancialWfoResultV1.full_report", "report_read", None, "COMPLETE")
    assert row.sample_count is row.sample_unit is None
    assert result.score.calls == result.native.summary_calls == 2


def test_report_after_window_close_inside_own_still_partial_task_is_valid(financial):
    source, result = financial, result_of(financial)
    with capture(source) as owner:
        with source.lineage.task_scope("deployment"):
            with window(source, owner):
                source.report_work.register_financial_result(result, REQUEST)
            task, = owner._lineage._tasks
            assert task.outcome == "PARTIAL" and task.window_outcome == "COMPLETE"
            assert owner._records[0].outcome == "COMPLETE"
            result.full_report()
            assert source.lineage.active_task_ids() == (1,)
        assert owner._lineage._tasks[0].outcome == "COMPLETE"
    assert context(owner.metric_snapshot().records[0]) == {"source_span_id": 1, "task_ids": (1,)}


@pytest.mark.parametrize("enabled", [False, True])
def test_decorator_preserves_dispatch_return_identity_arguments_and_signature(financial, enabled):
    source, result, returned = financial, result_of(financial), object()
    calls = []

    def delegate(self, *args, **kwargs):
        calls.append((self, args, kwargs))
        return returned

    observed = source.report_work.observe_original_result_report(
        source.work.observe_metric_call("test.financial_report", "report_read")(delegate))
    assert inspect.signature(observed) == inspect.signature(delegate)
    assert inspect.unwrap(observed) is delegate
    with capture(source, metrics=enabled) as owner:
        original(source, owner, result)
        assert observed(result, returned, scope="oos") is returned
    assert calls == [(result, (returned,), {"scope": "oos"})]
    assert result.score.calls == result.native.summary_calls == 0
    if enabled:
        assert context(owner.metric_snapshot().records[0])["task_ids"] == (1,)
    else:
        assert owner.metric_snapshot() is None and owner._metric_results is None


@pytest.mark.parametrize("options", [dict(metrics=False), dict(collector=False, lineage=False),
    dict(collector=False), dict(lineage=False)])
def test_disabled_or_missing_collectors_leave_registration_unbound_without_inspection(financial, options):
    source, result = financial, result_of(financial)
    expected = result.full_report()
    with capture(source, **options) as owner:
        source.report_work.register_financial_result(object(), object())
        source.report_work.transfer_financial_result(object(), object())
        assert result.full_report() == expected
        assert not owner._metric_results
    if options.get("metrics", True):
        assert context(owner.metric_snapshot().records[0]) == UNBOUND
    else:
        assert owner.metric_snapshot() is None


@pytest.mark.parametrize("missing", ["financial", "lineage"])
def test_missing_collector_preserves_ordinary_caller_source_context(financial, missing):
    source, result = financial, result_of(financial)
    with capture(source, collector=missing != "financial", lineage=missing != "lineage") as owner:
        with source.capture.work_span("strategy_evaluation", "test.ordinary_caller"):
            with source.lineage.task_scope("candidate_is"):
                result.full_report()
        with source.work.metric_work_scope("test.after_ordinary_caller", "report_read"):
            pass
    report, outside = owner.metric_snapshot().records
    assert context(report) == {"source_span_id": 1, "task_ids": (1,) if missing == "financial" else ()}
    assert context(outside) == UNBOUND


def pickle_copy(value):
    return pickle.loads(pickle.dumps(value))


@pytest.mark.parametrize("copier", [copy, deepcopy, pickle_copy])
def test_ordinary_copies_preserve_values_but_never_original_report_rights(financial, copier):
    source, result = financial, result_of(financial)
    with capture(source) as owner:
        original(source, owner, result)
        other = copier(result)
        assert other is not result and type(other) is type(result)
        assert other.metadata == result.metadata and other.observation_history == result.observation_history
        assert other.full_report() == result.full_report()
        assert id(other) not in owner._metric_results
    assert [context(row)["task_ids"] for row in owner.metric_snapshot().records] == [(), (1,)]


def test_foreign_capture_and_unregistered_results_do_not_inherit_last_account(financial):
    source, result = financial, result_of(financial)
    with capture(source) as first:
        original(source, first, result)
    with capture(source) as second:
        original(source, second, result_of(source))
        result.full_report()
        result_of(source).full_report()
        assert id(result) not in second._metric_results
    assert all(context(row) == UNBOUND for row in second.metric_snapshot().records)


def test_result_registry_is_weak_and_capture_can_be_released(financial):
    source, result = financial, result_of(financial)
    reference = weakref.ref(result)
    with capture(source) as owner:
        original(source, owner, result)
        assert len(owner._metric_results) == 1
        del result
        gc.collect()
        assert reference() is None and owner._metric_results == {}
    reference = weakref.ref(owner)
    del owner
    gc.collect()
    assert reference() is None


def test_nested_registered_reports_restore_metric_only_context(financial, monkeypatch):
    source = financial
    outer, inner = result_of(source), result_of(source)
    summary = ReplayDouble.summary

    def nested(self):
        assert source.lineage.active_task_ids() == () and source.capture._PARENT.get() is None
        if self is outer:
            inner.full_report()
            with source.work.metric_work_scope("test.after_inner", "report_read"):
                pass
        return summary(self)

    monkeypatch.setattr(ReplayDouble, "summary", nested)
    with capture(source) as owner:
        original(source, owner, outer)
        original(source, owner, inner)
        outer.full_report()
        assert source.report_work.original_report_context(owner) is None
        with source.work.metric_work_scope("test.outside", "report_read"):
            pass
    rows = owner.metric_snapshot().records
    assert [context(row)["task_ids"] for row in rows] == [(1,), (2,), (1,), ()]
    assert [row.parent_id for row in rows] == [None, 1, 1, None]


@contextmanager
def caller_context(source, owner, known, location):
    if location == "known_report":
        with source.report_work.original_result_report_scope(known):
            yield {"source_span_id": 1, "task_ids": (1,)}
    else:
        with source.lineage.task_scope("selected_replay"):
            with window(source, owner) as row:
                yield {"source_span_id": row.parent, "task_ids": (2,)}


@pytest.mark.parametrize("location", ["known_report", "other_financial_task"])
@pytest.mark.parametrize("copied", [False, True])
@pytest.mark.parametrize("failed", [False, True])
def test_unregistered_nested_reads_suppress_borrowed_context_and_restore_it(financial, location, copied, failed):
    source, known = financial, result_of(financial)
    failure = LookupError("unregistered report failure")
    with capture(source) as owner:
        original(source, owner, known)
        other = deepcopy(known) if copied else result_of(source)
        other.score.failure = failure if failed else None
        with caller_context(source, owner, known, location) as expected:
            if failed:
                with pytest.raises(LookupError) as caught:
                    other.full_report()
                assert caught.value is failure
            else:
                other.full_report()
            with source.work.metric_work_scope("test.ordinary_after_unregistered", "report_read"):
                pass
        assert source.report_work.original_report_context(owner) is None
        with source.work.metric_work_scope("test.outside_unregistered", "report_read"):
            pass
    unregistered, ordinary, outside = owner.metric_snapshot().records
    assert context(unregistered) == context(outside) == UNBOUND
    assert context(ordinary) == expected
    assert unregistered.outcome == ("FAILED" if failed else "COMPLETE")
    assert unregistered.exception_type == ("builtins.LookupError" if failed else None)


@pytest.mark.parametrize("error_type", [ArithmeticError, KeyboardInterrupt])
def test_registered_report_failure_keeps_exception_and_completed_source_unchanged(financial, error_type):
    source, result = financial, result_of(financial)
    failure = error_type("original financial report failure")
    result.score.failure = failure
    with capture(source) as owner:
        original(source, owner, result)
        with pytest.raises(error_type) as caught:
            result.full_report()
        assert caught.value is failure and result.score.calls == 1 and result.native.summary_calls == 0
        assert owner._lineage._tasks[0].outcome == owner._records[0].outcome == "COMPLETE"
        assert owner._financial_work.records[0].outcome == "COMPLETE"
        assert source.report_work.original_report_context(owner) is None
        with source.work.metric_work_scope("test.after_failure", "report_read"):
            pass
    failed, unbound = owner.metric_snapshot().records
    assert failed.outcome == ("FAILED" if error_type is ArithmeticError else "CANCELLED")
    assert context(failed)["task_ids"] == (1,) and context(unbound) == UNBOUND


@contextmanager
def corrupt(owner, target, changes):
    """Inject producer corruption without publishing forged typed snapshots."""
    if target == "bridge":
        row = owner._financial_work.records[0]
        saved = {name: getattr(row, name) for name in changes}
        for name, value in changes.items():
            setattr(row, name, value)
        try:
            yield
        finally:
            for name, value in saved.items():
                setattr(row, name, value)
    elif target == "claim":
        saved = owner._lineage._claims.copy()
        owner._lineage._claims[1] = changes["task_id"]
        try:
            yield
        finally:
            owner._lineage._claims.clear()
            owner._lineage._claims.update(saved)
    else:
        rows = owner._lineage._tasks if target == "task" else owner._records
        saved = rows[0]
        values = {field.name: getattr(saved, field.name) for field in fields(saved)}
        rows[0] = NS(**{**values, **changes})
        try:
            yield
        finally:
            rows[0] = saved


CUSTODY_CHANGES = [
    ("bridge", {"invocation": 2}), ("bridge", {"parent": 99}),
    ("bridge", {"request": FOREIGN}), ("bridge", {"outcome": "PARTIAL"}),
    ("bridge", {"outcome": "FAILED", "exception": "builtins.ValueError"}),
    ("bridge", {"outcome": "CANCELLED", "exception": "builtins.KeyboardInterrupt"}),
    ("bridge", {"capture_error": "builtins.ValueError"}),
    ("bridge", {"cleanup_error": "builtins.OSError"}), ("bridge", {"native_work": None}),
    ("task", {"id": 99}), ("task", {"financial_span_id": 99}),
    ("task", {"request_contract": FOREIGN}), ("task", {"disposition": "ALIAS"}),
    ("task", {"disposition": "CACHE_HIT"}), ("task", {"source_task_id": 2}),
    ("task", {"exception_type": "builtins.ValueError"}),
    ("task", {"window_exception_type": "builtins.ValueError"}),
    ("source", {"kind": "strategy_evaluation"}), ("source", {"request_contract": FOREIGN}),
    ("source", {"phase": "prepare"}), ("source", {"phase": "execution"}),
    ("source", {"exception_type": "builtins.ValueError"}), ("claim", {"task_id": 99}),
]


REGISTRATION_CHANGES = CUSTODY_CHANGES + [
    ("task", {"outcome": "COMPLETE"}), ("task", {"outcome": "FAILED"}),
    ("task", {"window_outcome": "COMPLETE"}), ("task", {"window_outcome": "FAILED"}),
    ("source", {"outcome": "COMPLETE"}), ("source", {"outcome": "FAILED"}),
]


@pytest.mark.parametrize("target,changes", REGISTRATION_CHANGES)
def test_registration_rejects_mismatched_or_failed_live_custody(financial, target, changes):
    source, result = financial, result_of(financial)
    with capture(source) as owner:
        with source.lineage.task_scope("candidate_is"):
            with window(source, owner):
                with corrupt(owner, target, changes):
                    with pytest.raises((RuntimeError, ValueError)):
                        source.report_work.register_financial_result(result, REQUEST)
                assert owner._metric_results == {}
    assert result.score.calls == result.native.summary_calls == 0


POST_CLOSE_CHANGES = CUSTODY_CHANGES + [
    ("task", {"outcome": "PARTIAL"}), ("task", {"outcome": "FAILED"}),
    ("task", {"window_outcome": "PARTIAL"}), ("task", {"window_outcome": "FAILED"}),
    ("source", {"outcome": "PARTIAL"}), ("source", {"outcome": "FAILED"}),
]


@pytest.mark.parametrize("operation", ["report", "transfer"])
@pytest.mark.parametrize("target,changes", POST_CLOSE_CHANGES)
def test_changed_completed_custody_rejects_report_or_transfer_before_dispatch(financial, operation, target, changes):
    source, result = financial, result_of(financial)
    with capture(source) as owner:
        original(source, owner, result)
        replacement = replace(result, metadata={"attached": True})
        origin = owner._metric_results[id(result)]
        with corrupt(owner, target, changes):
            with pytest.raises((RuntimeError, ValueError)):
                if operation == "report":
                    result.full_report()
                else:
                    source.report_work.transfer_financial_result(result, replacement)
        assert owner._metric_results == {id(result): origin}
        assert owner.metric_snapshot().records == ()
    assert result.score.calls == result.native.summary_calls == 0


def test_incomplete_native_snapshot_is_rejected_without_native_getter(financial):
    source, result = financial, result_of(financial)
    with capture(source) as owner:
        with source.lineage.task_scope("candidate_is"):
            with window(source, owner) as row:
                complete = row.native_work
                row.native_work = replace(complete, original_nonzero_fills=None, capture_complete=False)
                with pytest.raises(RuntimeError, match="source custody"):
                    source.report_work.register_financial_result(result, REQUEST)
                row.native_work = complete
                source.report_work.register_financial_result(result, REQUEST)
        row.native_work = replace(complete, original_nonzero_fills=None, capture_complete=False)
        with pytest.raises(RuntimeError, match="source custody"):
            result.full_report()
        assert owner.metric_snapshot().records == ()


@pytest.mark.parametrize("stage", ["no_bridge", "no_active_task", "wrong_parent", "wrong_request", "window_open"])
def test_registration_and_report_require_exact_active_registration_boundary(financial, stage):
    source, result = financial, result_of(financial)
    with capture(source) as owner:
        if stage == "no_bridge":
            with pytest.raises(RuntimeError):
                source.report_work.register_financial_result(result, REQUEST)
        elif stage == "no_active_task":
            original(source, owner, result_of(source))
            with pytest.raises(RuntimeError):
                source.report_work.register_financial_result(result, REQUEST)
        else:
            with source.lineage.task_scope("candidate_is"):
                with window(source, owner):
                    if stage == "wrong_parent":
                        with source.capture.work_span("user_callback", "test.other_parent"):
                            with pytest.raises((RuntimeError, ValueError)):
                                source.report_work.register_financial_result(result, REQUEST)
                    elif stage == "wrong_request":
                        with pytest.raises(RuntimeError):
                            source.report_work.register_financial_result(result, FOREIGN)
                    else:
                        source.report_work.register_financial_result(result, REQUEST)
                        with pytest.raises(RuntimeError):
                            result.full_report()
        assert owner.metric_snapshot().records == ()


def test_registration_requires_one_active_task_not_shared_batch_participants(financial):
    source, result = financial, result_of(financial)
    with capture(source) as owner:
        with source.lineage.task_scope("candidate_is"):
            with window(source, owner):
                specs = tuple(source.lineage.TaskSpec(role) for role in ("candidate_is", "history_label"))
                with source.lineage.batch_scope(specs, (0, 1), ()):
                    assert source.lineage.active_task_ids() == (2, 3)
                    with pytest.raises(RuntimeError):
                        source.report_work.register_financial_result(result, REQUEST)
                assert owner._metric_results == {}


@pytest.mark.parametrize("error_type", [ValueError, KeyboardInterrupt])
def test_later_window_failure_invalidates_registered_original_without_changing_error(financial, error_type):
    source, result = financial, result_of(financial)
    failure = error_type("failure after original registration")
    with capture(source) as owner:
        with pytest.raises(error_type) as caught:
            with source.lineage.task_scope("deployment"):
                with window(source, owner):
                    source.report_work.register_financial_result(result, REQUEST)
                    raise failure
        assert caught.value is failure
        with pytest.raises(RuntimeError):
            result.full_report()
        assert owner._financial_work.records[0].outcome == "COMPLETE"
        assert owner.metric_snapshot().records == ()


def test_conflicting_active_task_cannot_receive_registered_report_or_transfer(financial):
    source, result = financial, result_of(financial)
    with capture(source) as owner:
        original(source, owner, result)
        with source.lineage.task_scope("observer_forward"):
            for action in (result.full_report, lambda: source.report_work.transfer_financial_result(
                    result, replace(result, metadata={"attached": True}))):
                with pytest.raises(RuntimeError, match="another active task"):
                    action()
        assert owner.metric_snapshot().records == ()


def test_registration_never_calls_result_getters_and_duplicate_does_not_rebind(financial):
    source = financial

    class OpaqueResult:
        def __getattribute__(self, name):
            raise AssertionError("registration inspected result: " + name)

    result = OpaqueResult()
    with capture(source) as owner:
        with source.lineage.task_scope("candidate_is"):
            with window(source, owner):
                source.report_work.register_financial_result(result, REQUEST)
                origin = owner._metric_results[id(result)]
                with pytest.raises(RuntimeError, match="another report invocation"):
                    source.report_work.register_financial_result(result, REQUEST)
                assert owner._metric_results[id(result)] is origin


def test_provenance_capacity_precedes_second_registration_without_dropping_first(financial):
    source = financial
    first, second = result_of(source), result_of(source)
    with capture(source, maximum_records=1) as owner:
        with source.lineage.task_scope("candidate_is"):
            with window(source, owner):
                source.report_work.register_financial_result(first, REQUEST)
                with pytest.raises(RuntimeError, match="provenance capacity"):
                    source.report_work.register_financial_result(second, REQUEST)
        assert set(owner._metric_results) == {id(first)}


def test_metadata_transfer_moves_rights_at_capacity_one_without_more_financial_work(financial):
    source, result = financial, result_of(financial)
    with capture(source, maximum_records=1) as owner:
        original(source, owner, result)
        replacement = replace(result, metadata={"walk_forward": {"literal": True}})
        source.report_work.transfer_financial_result(result, replacement)
        assert set(owner._metric_results) == {id(replacement)}
        assert replacement.native is result.native and replacement.score is result.score
        assert replacement.observation_history is result.observation_history
        with source.report_work.original_result_report_scope(result):
            assert source.report_work.original_report_context(owner) is None
        assert replacement.full_report()["raw_sharpe"] == 1.25
        assert len(owner._records) == len(owner._lineage._tasks) == len(owner._financial_work.records) == 1
    assert context(owner.metric_snapshot().records[0])["task_ids"] == (1,)


@pytest.mark.parametrize("field", ["type", "native", "observation_history", "score"])
def test_transfer_requires_exact_wrapper_type_and_retained_fact_identity(financial, field):
    source, result = financial, result_of(financial)
    with capture(source) as owner:
        original(source, owner, result)
        if field == "type":
            replacement = NS(native=result.native, observation_history=result.observation_history, score=result.score)
        else:
            replacement = replace(result, **{field: deepcopy(getattr(result, field))})
            if getattr(replacement, field) is getattr(result, field):
                replacement = replace(result, **{field: object()})
        with pytest.raises(RuntimeError, match="same original result facts"):
            source.report_work.transfer_financial_result(result, replacement)
        assert set(owner._metric_results) == {id(result)}
        assert owner.metric_snapshot().records == ()


def test_transfer_is_not_an_ordinary_copy_registration_api(financial):
    source, result = financial, result_of(financial)
    with capture(source) as owner:
        original(source, owner, result)
        ordinary = copy(result)
        replacement = replace(ordinary, metadata={"attached": True})
        source.report_work.transfer_financial_result(ordinary, replacement)
        replacement.full_report()
        assert set(owner._metric_results) == {id(result)}
    assert context(owner.metric_snapshot().records[0]) == UNBOUND


def test_transfer_before_window_completion_is_rejected_without_moving_rights(financial):
    source, result = financial, result_of(financial)
    with capture(source) as owner:
        with source.lineage.task_scope("deployment"):
            with window(source, owner):
                source.report_work.register_financial_result(result, REQUEST)
                with pytest.raises(RuntimeError):
                    source.report_work.transfer_financial_result(result, replace(result, metadata={}))
                assert set(owner._metric_results) == {id(result)}


def test_financial_and_reactive_origins_share_registry_without_changing_reactive_validation(financial):
    source, result = financial, result_of(financial)
    reactive = literal_result(source)
    with capture(source, reactive=True) as owner:
        original(source, owner, result)

        def returning():
            source.report_work.register_original_result(reactive, source.request)
            return reactive

        assert invoke(source, owner._reactive_work, returning, route="cold_oos") is reactive
        assert type(owner._metric_results[id(result)]) is source.report_work._FinancialOrigin
        assert type(owner._metric_results[id(reactive)]) is source.report_work._Origin
        with source.report_work.original_result_report_scope(reactive):
            reactive.full_report()
        with pytest.raises(RuntimeError, match="same original result facts"):
            source.report_work.transfer_financial_result(reactive, copy(reactive))
        result.full_report()
    assert [context(row)["task_ids"] for row in owner.metric_snapshot().records] == [(2,), (1,)]


def test_report_uses_indexed_original_invocation_not_latest_or_linear_bridge_scan(financial):
    source = financial
    first, second = result_of(source), result_of(source)

    class IndexOnly(list):
        def __iter__(self):
            raise AssertionError("report scanned all prior financial invocations")

    with capture(source) as owner:
        original(source, owner, first)
        original(source, owner, second)
        owner._financial_work.records = IndexOnly(owner._financial_work.records)
        first.full_report()
        second.full_report()
    assert [context(row)["source_span_id"] for row in owner.metric_snapshot().records] == [1, 2]


def test_exact_attachment_transfers_only_metadata_and_releases_prepared_state_once(financial):
    source, result = financial, result_of(financial)
    calls = []
    wf = NS(metadata={}, params={"p": 1}, fold_table=(), trial_table=(), candidate_table=(), best_trial=None)
    scorer = NS(prepared_cache_metadata=lambda: calls.append("metadata") or {"literal": True},
        release_prepared_state=lambda: calls.append("release"))
    with capture(source) as owner:
        original(source, owner, result)
        attached = source.runtime.attach_financial_wfo_result(result, wf, scorer)
        assert attached is wf.backtest_result and attached is not result
        assert attached.native is result.native and attached.score is result.score
        assert attached.observation_history is result.observation_history
        assert result.metadata == {} and isinstance(attached.metadata, MappingProxyType)
        assert attached.metadata["walk_forward_result"] is wf
        assert attached.metadata["walk_forward"]["params"] is wf.params
        assert set(owner._metric_results) == {id(attached)}
        attached.full_report()
        assert len(owner._financial_work.records) == len(owner._records) == 1
    assert calls == ["metadata", "release"]
    assert context(owner.metric_snapshot().records[0])["task_ids"] == (1,)


def test_exact_result_class_weakref_fields_and_report_decorator_order(financial):
    klass = next(node for node in ast.parse(RUNTIME.read_bytes()).body
                 if isinstance(node, ast.ClassDef) and node.name == "FinancialWfoResultV1")
    assert [ast.unparse(base) for base in klass.bases] == ["NativeFinancialReplayResult"]
    dataclass_call, = klass.decorator_list
    assert ast.unparse(dataclass_call.func) == "dataclass" and not dataclass_call.args
    assert {kw.arg: ast.literal_eval(kw.value) for kw in dataclass_call.keywords} == {
        "frozen": True, "slots": True, "weakref_slot": True}
    method = next(node for node in klass.body if getattr(node, "name", None) == "full_report")
    assert [ast.unparse(node) for node in method.decorator_list] == [
        "observe_original_result_report",
        "observe_metric_call(source='FinancialWfoResultV1.full_report', operation='report_read')"]
    assert ast.unparse(method.args) == "self, trading_days=365, scope='auto', *, reporting=None"
    body = ast.Module(body=method.body, type_ignores=[])
    calls = [ast.unparse(node.func) for node in ast.walk(body) if isinstance(node, ast.Call)]
    assert sorted(calls) == sorted([
        "score.validate_snapshot", "super(FinancialWfoResultV1, self).summary", "ValueError", "RuntimeError", "super"])
    result = result_of(financial)
    assert tuple(field.name for field in fields(result)) == ("native", "metadata", "observation_history", "score")
    assert weakref.ref(result)() is result and not hasattr(result, "__dict__")


def test_runtime_registration_stays_inside_window_and_attachment_is_metadata_only():
    parsed = ast.parse(RUNTIME.read_bytes())
    execute = next(node for node in parsed.body if getattr(node, "name", None) == "execute_financial_window")
    bound = next(node for node in execute.body if isinstance(node, ast.With))
    constructor, registration, returned = bound.body[-3:]
    assert isinstance(constructor, ast.Assign)
    assert ast.unparse(constructor.value) == (
        "FinancialWfoResultV1(result.native, MappingProxyType(meta), result.observation_history, score)")
    assert ast.unparse(registration) == "register_financial_result(result, identity)"
    assert ast.unparse(returned) == "return result"
    assert [ast.unparse(item.context_expr) for item in bound.items] == [
        "work_span('financial_window', 'execute_financial_window', labels=labels)",
        "account_scope(None if work is None else work.id)"]
    attachment = next(node for node in parsed.body if getattr(node, "name", None) == "attach_financial_wfo_result")
    transfers = [node for node in ast.walk(attachment) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name) and node.func.id == "transfer_financial_result"]
    transfer, = transfers
    assert [ast.unparse(arg) for arg in transfer.args] == ["original", "result"] and not transfer.keywords
    index = next(i for i, node in enumerate(attachment.body)
                 if isinstance(node, ast.Expr) and node.value is transfer)
    replacement = attachment.body[index - 1]
    assert ast.unparse(attachment.body[index - 2]) == "original = result"
    assert isinstance(replacement, ast.Assign) and ast.unparse(replacement.value.func) == "replace"
    assert [ast.unparse(arg) for arg in replacement.value.args] == ["result"]
    assert [kw.arg for kw in replacement.value.keywords] == ["metadata"]
    assert ast.unparse(attachment.body[index + 1]) == "wf_result.backtest_result = result"
    helper = ast.parse((ROOT / "src/quantbt/optimization/reactive_result_report_work.py").read_bytes())
    forbidden = {"financial_actual_work_snapshot", "run_financial_account_v1", "score_financial_wfo",
                 "execute_financial_wfo_account", "account_scope", "task_scope"}
    assert not any(isinstance(node, ast.Call) and (
        isinstance(node.func, ast.Name) and node.func.id in forbidden
        or isinstance(node.func, ast.Attribute) and node.func.attr in forbidden) for node in ast.walk(helper))
