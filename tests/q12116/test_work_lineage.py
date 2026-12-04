"""Cold lineage evidence only: real source capture, no native/account dispatch."""
import ast
import asyncio
from contextlib import contextmanager
from contextvars import copy_context
from dataclasses import FrozenInstanceError, dataclass
import gc
import inspect
import json
from threading import Thread
import textwrap
import weakref

import pytest

from quantbt.optimization import work_lineage as lineage
from quantbt.optimization.work_capture import CaptureCapacityError, capture_actual_work, work_span
from quantbt.optimization.work_lineage import TaskSpec, account_scope, batch_scope, physical_task, task_scope

REVISION, REQUEST = "a" * 64, "b" * 64
PREBUILT = "prebuilt_financial_window_no_strategy_dispatch_v1"


@dataclass(frozen=True, slots=True)
class Bridge:
    invocation: int
    source_span_id: int | None
    request_contract: str = REQUEST
    outcome: str = "COMPLETE"
    exception_type: str | None = None
    capture_complete: bool = True
    capture_error_type: str | None = None
    cleanup_error_type: str | None = None


@dataclass(frozen=True, slots=True)
class FinancialSnapshot:
    run_id: str
    producer_revision: str
    records: tuple[Bridge, ...]
    identity_status: str
    binding: str = "cold immutable binding double, not native qualification"


@dataclass
class Lookup:
    keys: tuple[str | None, ...]
    attempt_rows: tuple[dict[str, object], ...]


class FinancialDouble:
    def __init__(self, capture):
        self.run_id, self.revision = capture._run_id, capture._revision
        self.records, self.closed = [], False

    def snapshot(self):
        return FinancialSnapshot(self.run_id, self.revision, tuple(self.records),
                                 "VERIFIED_CLOSED" if self.closed else "OPEN")

    def close(self):
        self.closed = True


@contextmanager
def captured(*, financial=True, **options):
    with capture_actual_work(run_id="cold", producer_revision=REVISION, lineage=True, **options) as capture:
        if financial:
            capture._financial_work = FinancialDouble(capture)
        yield capture


def generation():
    with work_span("strategy_evaluation", "cold.generation") as span:
        return span.id


def qualified(error):
    return f"{type(error).__module__}.{type(error).__qualname__}"


def window(capture, *, prep_error=None, execution_error=None, metric_error=None, bridge=True):
    labels = (("closing_at_ns", 20), ("opening_at_ns", 10), ("retention", "standard"))
    with work_span("financial_window", "cold.window", labels=labels) as source, account_scope(source.id) as handle:
        span_id = source.id
        if prep_error is not None:
            raise prep_error
        source.bind_request(REQUEST)
        handle.bind_request(REQUEST)
        source.set_phase("execution")
        if bridge and capture._financial_work is not None:
            rows = capture._financial_work.records
            rows.append(Bridge(len(rows) + 1, source.id, outcome="COMPLETE" if execution_error is None else "FAILED",
                               exception_type=None if execution_error is None else qualified(execution_error)))
        if execution_error is not None:
            raise execution_error
        source.set_phase("measurement")
        if metric_error is not None:
            raise metric_error
    return span_id


def test_disabled_scopes_do_not_validate_or_create_tasks():
    assert lineage.owner() is None
    with task_scope(object(), labels={}) as task, batch_scope(object(), object(), object(), object()) as batch:
        with physical_task(object()) as physical, account_scope(object()) as account:
            assert task is batch is physical is account is None


def test_alias_has_two_logical_tasks_one_generation_and_one_bridge():
    with captured() as capture:
        gen = generation()
        specs = (TaskSpec("candidate_is", (("part", "full"),), (gen,)),
                 TaskSpec("candidate_is", (("part", "shard"),), (gen,)))
        with batch_scope(specs, (0,), {1: 0}):
            before = capture.lineage_snapshot()
            assert [t.outcome for t in before.logical_tasks] == ["NOT_STARTED", "REUSED"]
            with physical_task(0):
                span_id = window(capture)
    data = capture.lineage_snapshot().metadata()
    first, alias = data["logical_tasks"]
    assert first["financial_span_id"] == span_id and first["account_entered"]
    assert alias["disposition"] == "ALIAS" and alias["source_task_id"] == first["id"]
    assert alias["financial_span_id"] is None and not alias["account_entered"]
    assert data["generation_ids"] == [gen] and data["strategy_evaluations"] == 1
    assert data["physical_account_count"] == 1 and data["coverage_complete"]
    assert not data["full_study_qualified"]
    assert before.logical_tasks[0].outcome == "NOT_STARTED"


@pytest.mark.parametrize("aliases", [{0: 1}, {1: 2}, {1: 0, 2: 1}, {True: 0, 2: 0}])
def test_alias_rejects_future_nonphysical_and_noninteger_sources(aliases):
    with captured() as capture:
        with pytest.raises(ValueError, match="aliases"):
            with batch_scope((TaskSpec("candidate_is"),) * 3, (0,), aliases):
                pytest.fail("invalid plan dispatched")
        assert capture.lineage_snapshot().logical_tasks == ()


def lookup(attempt, reused=None):
    return Lookup(keys=("exact-planner-key",), attempt_rows=({
        "execution_attempt_id": attempt, "reused_from_execution_attempt_id": reused},))


def test_cache_references_prior_attempt_without_retaining_lookup_or_creating_account():
    with captured() as capture:
        gen = generation()
        specs = (TaskSpec("candidate_is", generation_ids=(gen,)),)
        planned = lookup("first")
        reference = weakref.ref(planned)
        with batch_scope(specs, (0,), {}, planned):
            planned.attempt_rows[0]["execution_attempt_id"] = "mutated"
            del planned
            gc.collect()
            assert reference() is None
            with physical_task(0):
                window(capture)
        reused = lookup("second", "first")
        with batch_scope(specs, (), {}, reused):
            reused.attempt_rows[0]["reused_from_execution_attempt_id"] = "outside"
    data = capture.lineage_snapshot().metadata()
    original, cached = data["logical_tasks"]
    assert original["execution_attempt_id"] == "first"
    assert cached["disposition"] == "CACHE_HIT" and cached["source_task_id"] == original["id"]
    assert cached["reused_from_execution_attempt_id"] == "first"
    assert cached["financial_span_id"] is None and cached["bridge_invocations"] == []
    assert data["physical_account_count"] == 1 and data["coverage_complete"]


def test_cache_source_outside_capture_stays_unresolved():
    with captured() as capture:
        with batch_scope((TaskSpec("candidate_is"),), (), {}, lookup("hit", "outside")):
            pass
    data = capture.lineage_snapshot().metadata()
    assert data["logical_tasks"][0]["source_task_id"] is None
    assert "unresolved_cache_hit:1" in data["reasons"] and not data["coverage_complete"]
    assert data["physical_account_count"] == 0


def test_batch_failure_keeps_completed_failed_and_unstarted_prefix():
    failure = LookupError("private execution payload")
    with captured() as capture:
        gen = generation()
        with pytest.raises(LookupError) as raised:
            with batch_scope((TaskSpec("candidate_is", generation_ids=(gen,)),) * 3, (0, 1, 2), {}):
                for ordinal in range(3):
                    with physical_task(ordinal):
                        window(capture, execution_error=failure if ordinal == 1 else None)
        assert raised.value is failure
    data = capture.lineage_snapshot().metadata()
    first, second, third = data["logical_tasks"]
    assert [r["outcome"] for r in (first, second, third)] == ["COMPLETE", "FAILED", "NOT_STARTED"]
    assert first["account_outcome"] == "COMPLETE" and second["account_outcome"] == "FAILED"
    assert third["financial_span_id"] is None and third["interruption_type"] == "builtins.LookupError"
    assert data["physical_account_count"] == 2 and "private" not in json.dumps(data)


@pytest.mark.parametrize("failure", [ValueError("failed"), KeyboardInterrupt("cancelled")])
def test_physical_task_cannot_continue_after_failure_or_cancellation(failure):
    with captured() as capture:
        with batch_scope((TaskSpec("candidate_is"),) * 2, (0, 1), {}):
            with pytest.raises(type(failure)):
                with physical_task(0):
                    raise failure
            with pytest.raises(RuntimeError, match="planner order"):
                with physical_task(1):
                    pytest.fail("dispatch continued after failed prefix")
    assert capture.lineage_snapshot().logical_tasks[1].outcome == "NOT_STARTED"


def test_physical_order_and_duplicate_start_reject_before_work():
    with captured():
        with batch_scope((TaskSpec("candidate_is"),) * 2, (0, 1), {}):
            with pytest.raises(RuntimeError, match="planner order"):
                with physical_task(1):
                    pytest.fail("out-of-order work")
            with physical_task(0):
                pass
            with pytest.raises(RuntimeError, match="once"):
                with physical_task(0):
                    pytest.fail("duplicate work")
            with physical_task(1):
                pass


@pytest.mark.parametrize("phase", ["prepare", "metric"])
def test_preparation_failure_and_account_complete_metric_failure_remain_distinct(phase):
    failure = ArithmeticError("private failure payload")
    with captured() as capture:
        gen = generation()
        with pytest.raises(ArithmeticError) as raised:
            with task_scope("candidate_is", generation_ids=(gen,)):
                window(capture, prep_error=failure if phase == "prepare" else None,
                       metric_error=failure if phase == "metric" else None)
        assert raised.value is failure
    data = capture.lineage_snapshot().metadata()
    task = data["logical_tasks"][0]
    assert task["outcome"] == task["window_outcome"] == "FAILED"
    assert task["exception_type"] == "builtins.ArithmeticError"
    assert task["account_entered"] is (phase == "metric")
    assert task["request_contract"] == (None if phase == "prepare" else REQUEST)
    assert task["account_outcome"] == (None if phase == "prepare" else "COMPLETE")
    assert data["physical_account_count"] == (0 if phase == "prepare" else 1)
    assert "bridge_missing:1" not in data["reasons"]


@pytest.mark.parametrize("role,contract,waived", [
    ("selected_replay", PREBUILT, True), ("deployment", PREBUILT, False),
    ("selected_replay", "unknown_contract", False), ("selected_replay", None, False)])
def test_no_generation_contract_is_exact_and_selected_replay_only(role, contract, waived):
    labels = () if contract is None else (("generation_contract", contract),)
    with captured() as capture:
        with task_scope(role, labels=labels):
            window(capture)
    data = capture.lineage_snapshot().metadata()
    assert ("generation_link_missing:1" not in data["reasons"]) is waived
    assert data["coverage_complete"] is waived
    assert data["generation_ids"] == [] and data["physical_account_count"] == 1


def test_observer_generation_binding_is_once_and_forbidden_after_claim():
    with captured() as capture:
        with task_scope("observer_forward") as handle:
            gen = generation()
            handle.bind_generations((gen,))
            with pytest.raises(RuntimeError, match="rebinding"):
                handle.bind_generations((gen,))
            window(capture)
        with task_scope("selected_replay") as replay:
            with work_span("financial_window", "cold.claim") as source, account_scope(source.id):
                with pytest.raises(RuntimeError, match="after financial claim"):
                    replay.bind_generations((gen,))
    assert capture.lineage_snapshot().logical_tasks[0].generation_ids == (gen,)


@pytest.mark.parametrize("ids", [(0,), (True,), (999,), (1,), (1, 1), [1]])
def test_generation_ids_require_existing_unique_positive_strategy_spans(ids):
    with captured():
        with work_span("financial_window", "cold.not_generation"):
            pass
        with pytest.raises(ValueError):
            with task_scope("candidate_is", generation_ids=ids):
                pytest.fail("invalid generation binding dispatched")


def test_duplicate_financial_claim_and_request_binding_reject_before_work():
    with captured():
        with task_scope("candidate_is"):
            with work_span("financial_window", "cold.claim") as source, account_scope(source.id) as handle:
                with pytest.raises(RuntimeError, match="claimed"):
                    with account_scope(source.id):
                        pytest.fail("duplicate claim dispatched")
                source.bind_request(REQUEST)
                handle.bind_request(REQUEST)
                with pytest.raises(RuntimeError, match="already bound"):
                    handle.bind_request(REQUEST)


@pytest.mark.parametrize("role", ["inferred", "", 1, True])
def test_invalid_roles_reject(role):
    with pytest.raises(ValueError, match="role"):
        TaskSpec(role)


def test_capacity_is_atomic_and_missing_source_binding_stays_incomplete():
    with captured(financial=False, maximum_records=1) as capture:
        with pytest.raises(CaptureCapacityError):
            with batch_scope((TaskSpec("candidate_is"),) * 2, (0, 1), {}):
                pytest.fail("capacity overflow dispatched")
    data = capture.lineage_snapshot().metadata()
    assert data["logical_tasks"] == [] and not data["coverage_complete"]
    assert {"capacity_exceeded", "source_spans_missing", "financial_binding_missing"} <= set(data["reasons"])


def test_unbound_window_and_unmatched_bridge_are_explicit():
    with captured() as capture:
        window(capture)
        capture._financial_work.records.append(Bridge(2, None))
    data = capture.lineage_snapshot().metadata()
    assert data["logical_tasks"][0]["role"] is None
    assert {"unbound_role:1", "unmatched_bridge:2"} <= set(data["reasons"])
    assert data["physical_account_count"] == 2 and not data["coverage_complete"]


def test_frozen_detached_metadata_preserves_actual_retention_and_orphan_failure():
    with captured() as capture:
        with pytest.raises(ValueError):
            with work_span("strategy_evaluation", "cold.orphan") as orphan:
                orphan_id = orphan.id
                raise ValueError("private generation")
        gen = generation()
        with task_scope("candidate_is", labels=(("requested_retention", "score"),), generation_ids=(gen,)):
            window(capture)
        pending = capture.lineage_snapshot()
    snapshot = capture.lineage_snapshot()
    data = snapshot.metadata()
    assert data["generation_ids"] == [orphan_id, gen] and data["strategy_evaluations"] == 2
    assert data["orphan_generation_ids"] == [orphan_id]
    actual = snapshot.financial_windows[0]
    assert dict(actual.labels)["retention"] == "standard"
    assert dict(data["financial_windows"][0]["labels"])["opening_at_ns"] == 10
    assert dict(data["logical_tasks"][0]["labels"])["requested_retention"] == "score"
    with pytest.raises(FrozenInstanceError):
        actual.labels = ()
    data["logical_tasks"][0]["generation_ids"].clear()
    data["financial_windows"][0]["labels"].clear()
    assert snapshot.metadata()["logical_tasks"][0]["generation_ids"] == [gen]
    assert snapshot.financial_windows[0].labels == actual.labels
    assert not pending.capture_closed and snapshot.capture_closed
    assert capture._lineage._tasks == [] and capture._lineage._claims == {}
    json.dumps(snapshot.metadata(), allow_nan=False)


def test_generation_reverse_join_has_no_per_source_task_membership_scan():
    tree = ast.parse(textwrap.dedent(inspect.getsource(lineage.LineageSnapshot.metadata)))
    assert not any(isinstance(node, ast.Compare) and any(isinstance(op, ast.In) for op in node.ops)
                   and any(isinstance(value, ast.Attribute) and value.attr == "generation_ids"
                           for value in node.comparators) for node in ast.walk(tree))
    with captured() as capture:
        ids = tuple(generation() for _ in range(3))
        with batch_scope((TaskSpec("candidate_is", generation_ids=ids),) * 4, (0, 1, 2, 3), {}):
            for ordinal in range(4):
                with physical_task(ordinal):
                    window(capture)
    data = capture.lineage_snapshot().metadata()
    assert data["generation_ids"] == list(ids)
    assert [row["task_ids"] for row in data["generations"]] == [[1, 2, 3, 4]] * 3


def test_foreign_thread_and_asyncio_task_reject_before_dispatch():
    errors = []
    with captured():
        context = copy_context()
        def foreign():
            try:
                with task_scope("candidate_is"):
                    pytest.fail("foreign thread dispatched")
            except RuntimeError as error:
                errors.append(str(error))
        thread = Thread(target=lambda: context.run(foreign))
        thread.start()
        thread.join()
    assert len(errors) == 1 and "thread mismatch" in errors[0]

    async def run():
        with captured():
            async def foreign_task():
                with task_scope("candidate_is"):
                    pytest.fail("foreign asyncio task dispatched")
            with pytest.raises(RuntimeError, match="asyncio task mismatch"):
                await asyncio.create_task(foreign_task())
    asyncio.run(run())


def test_finalization_failure_preserves_original_error(monkeypatch):
    failure = LookupError("original work failure")
    with captured() as capture:
        original_put = capture._lineage._put
        def put(task, **changes):
            if changes.get("outcome") == "FAILED":
                raise RuntimeError("injected finalization failure")
            original_put(task, **changes)
        monkeypatch.setattr(capture._lineage, "_put", put)
        with pytest.raises(LookupError) as raised:
            with task_scope("candidate_is"):
                raise failure
        assert raised.value is failure
        assert any("finalize failed" in note for note in failure.__notes__)
        monkeypatch.setattr(capture._lineage, "_put", original_put)
        with task_scope("candidate_is"):
            pass
