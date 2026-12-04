"""Cold legacy observations: pure capture modules and literal delegate doubles."""
import asyncio
from contextlib import contextmanager, nullcontext
from contextvars import copy_context
from dataclasses import FrozenInstanceError, replace
from enum import IntEnum
import json
from threading import Thread
from types import SimpleNamespace as NS

import pytest

from quantbt.optimization import work_capture
from quantbt.optimization.legacy_work_capture import (
    LegacyBridgeRecord,
    LegacyCaptureSnapshot,
    LegacyRequestIdentity,
    batch_identity,
    direct_identity,
    integer,
    legacy_invocation,
)
from quantbt.optimization.work_capture import CaptureCapacityError, capture_actual_work, work_span
from quantbt.optimization.work_lineage import (
    TaskSpec,
    active_task_ids,
    batch_scope,
    physical_task,
    task_scope,
)

REVISION, SIGNATURE, BINDING = "c" * 64, "a" * 64, "b" * 64
U64_MAX = (1 << 64) - 1


@contextmanager
def captured(**options):
    with capture_actual_work(run_id="cold-legacy", producer_revision=REVISION,
                             lineage=True, legacy=True, **options) as capture:
        yield capture


def direct():
    return direct_identity(NS(signature=SIGNATURE))


def entries(count=2):
    return tuple(NS(request=NS(signature=SIGNATURE), binding_fingerprint=BINDING,
                    candidate_id=i, fold_id=2, scenario_id=0) for i in range(count))


def batch(count=2):
    return batch_identity(entries(count))


def qualified(error):
    return f"{type(error).__module__}.{type(error).__qualname__}"


def generation():
    with work_span("strategy_evaluation", "cold.legacy.generation") as span:
        return span.id


@pytest.mark.parametrize("mode", ["absent", "source-only", "lineage-only"])
@pytest.mark.parametrize("failure", [None, ValueError("private failure"), KeyboardInterrupt("private cancel")])
def test_disabled_parity_never_dispatches_identity_factory(mode, failure):
    calls, factories, argument, result = [], [], object(), object()

    def factory():
        factories.append(True)
        raise AssertionError("disabled identity factory dispatched")

    def delegate(value):
        calls.append(value)
        if failure is not None:
            raise failure
        return result

    scope = (nullcontext(None) if mode == "absent" else capture_actual_work(
        run_id="disabled", producer_revision=REVISION, lineage=mode == "lineage-only"))
    with scope as capture:
        expectation = nullcontext() if failure is None else pytest.raises(type(failure))
        with expectation as raised:
            with legacy_invocation(factory) as handle:
                assert handle is None
                assert delegate(argument) is result
        if failure is not None:
            assert raised.value is failure
        if capture is not None:
            assert capture.legacy_snapshot() is None
            assert capture.snapshot().records == ()
    assert calls == [argument] and factories == []


@pytest.mark.parametrize("options", [
    {"legacy": True}, {"legacy": 1, "lineage": True},
    {"legacy": "true", "lineage": True}, {"legacy": None, "lineage": True},
    {"legacy": True, "lineage": 1}, {"legacy": True, "lineage": None},
])
def test_legacy_requires_explicit_boolean_and_enabled_lineage(options):
    with pytest.raises(TypeError):
        with capture_actual_work(run_id="invalid", producer_revision=REVISION, **options):
            pytest.fail("invalid capture options admitted")


def test_normal_delegate_is_once_only_and_raw_zero_is_not_qualification():
    calls, argument, result = [], object(), object()

    def delegate(value):
        calls.append(value)
        return result

    with captured() as capture:
        with legacy_invocation(direct) as handle:
            assert handle.call(delegate, argument) is result
            handle.owner_counts(0, 0)
            with pytest.raises(RuntimeError, match="retry"):
                handle.call(delegate, argument)
    snapshot = capture.legacy_snapshot()
    row = snapshot.records[0]
    assert calls == [argument]
    assert row.execution_crossings == 1 and row.execution_outcome == "COMPLETE"
    assert row.raw_owner_fills == row.raw_owner_commands == 0
    assert row.raw_rows is None and row.closed
    data = snapshot.metadata()
    assert data["execution_crossings"] == 1
    assert data["raw_owner_observations_qualified"] is False
    assert data["full_study_qualified"] is False
    assert data["scope"] == "LEGACY_EXECUTION_BRIDGE_ATTEMPTS_NOT_SIX_COUNTER_COMPLETION"
    assert "legacy_physical_account_start_progress" in data["missing_authorities"]
    observed = data["records"][0]
    for name in ("scored_bars", "native_account_starts"):
        assert observed[name] is None and observed[name + "_status"] == "UNAVAILABLE"
    assert capture.financial_snapshot() is None
    assert capture.lineage_snapshot().physical_accounts == ()


@pytest.mark.parametrize("failure,outcome", [
    (LookupError("private delegate failure"), "FAILED"),
    (KeyboardInterrupt("private interruption"), "CANCELLED"),
    (asyncio.CancelledError("private task cancellation"), "CANCELLED"),
])
def test_delegate_failure_preserves_original_and_does_not_retry(failure, outcome):
    calls = []

    def delegate():
        calls.append(True)
        raise failure

    with captured() as capture:
        with pytest.raises(type(failure)) as raised:
            with legacy_invocation(direct) as handle:
                handle.call(delegate)
        assert raised.value is failure
    row = capture.legacy_snapshot().records[0]
    assert calls == [True] and row.execution_crossings == 1
    assert row.execution_outcome == outcome and row.execution_exception_type == qualified(failure)
    assert row.pre_execution_exception_type is row.post_execution_exception_type is None
    assert row.raw_owner_fills is row.raw_owner_commands is row.raw_rows is None
    assert row.closed and "private" not in json.dumps(capture.legacy_snapshot().metadata())


def test_scope_failure_before_call_is_not_an_execution_failure():
    failure = ArithmeticError("private preparation")
    with captured() as capture:
        with pytest.raises(ArithmeticError) as raised:
            with legacy_invocation(direct):
                raise failure
    row = capture.legacy_snapshot().records[0]
    assert raised.value is failure and row.closed
    assert row.execution_crossings == 0 and row.execution_outcome == "NOT_DISPATCHED"
    assert row.pre_execution_exception_type == qualified(failure)
    assert row.execution_exception_type is row.post_execution_exception_type is None


@pytest.mark.parametrize("failure", [ValueError("failed"), KeyboardInterrupt("cancelled")])
def test_retry_after_caught_delegate_failure_is_denied_before_second_delegate(failure):
    calls = []

    def delegate():
        calls.append(True)
        raise failure

    with captured() as capture:
        with legacy_invocation(direct) as handle:
            with pytest.raises(type(failure)) as raised:
                handle.call(delegate)
            assert raised.value is failure
            with pytest.raises(RuntimeError, match="retry"):
                handle.call(delegate)
    row = capture.legacy_snapshot().records[0]
    assert calls == [True] and row.execution_crossings == 1
    assert row.execution_exception_type == qualified(failure)


@pytest.mark.parametrize("identity", [None, NS(), "not-an-identity"])
def test_untyped_factory_result_denies_delegate_without_reserving_record(identity):
    calls, factories = [], []
    with captured() as capture:
        with pytest.raises(TypeError):
            with legacy_invocation(lambda: factories.append(True) or identity) as handle:
                handle.call(lambda: calls.append(True))
        assert capture.legacy_snapshot().records == ()
    assert factories == [True] and calls == []


def test_adaptation_failure_after_return_preserves_execution_and_observations():
    failure, result, calls = ValueError("private adaptation"), object(), []
    with captured() as capture:
        with pytest.raises(ValueError) as raised:
            with legacy_invocation(direct) as handle:
                assert handle.call(lambda: calls.append(True) or result) is result
                handle.owner_counts(3, 5)
                raise failure
    row = capture.legacy_snapshot().records[0]
    assert raised.value is failure and calls == [True]
    assert row.execution_outcome == "COMPLETE" and row.execution_crossings == 1
    assert row.post_execution_exception_type == qualified(failure)
    assert row.execution_exception_type is row.pre_execution_exception_type is row.capture_error_type is None
    assert (row.raw_owner_fills, row.raw_owner_commands) == (3, 5)


@pytest.mark.parametrize("counts", [(-1, 0), (True, 0), (0, False), (1.0, 0), (0, "1"), (0, U64_MAX + 1)])
def test_malformed_owner_counts_are_atomic_and_mark_capture_error(counts):
    with captured() as capture:
        with pytest.raises(ValueError):
            with legacy_invocation(direct) as handle:
                handle.call(lambda: None)
                handle.owner_counts(*counts)
    row = capture.legacy_snapshot().records[0]
    assert row.execution_outcome == "COMPLETE" and row.execution_crossings == 1
    assert row.raw_owner_fills is row.raw_owner_commands is None
    assert row.capture_error_type == row.post_execution_exception_type == "builtins.ValueError"


def test_owner_counts_cannot_be_rebound_even_when_zero():
    with captured() as capture:
        with legacy_invocation(direct) as handle:
            handle.call(lambda: None)
            handle.owner_counts(0, 0)
            with pytest.raises(RuntimeError):
                handle.owner_counts(7, 9)
    row = capture.legacy_snapshot().records[0]
    assert (row.raw_owner_fills, row.raw_owner_commands) == (0, 0)
    assert row.capture_error_type == "builtins.RuntimeError"


@pytest.mark.parametrize("observation", ["owner", "rows"])
def test_observations_require_returned_execution(observation):
    with captured() as capture:
        with legacy_invocation(lambda: batch(1)) as handle:
            with pytest.raises(RuntimeError):
                handle.owner_counts(0, 0) if observation == "owner" else handle.rows(())
    row = capture.legacy_snapshot().records[0]
    assert row.execution_crossings == 0 and row.raw_rows is None
    assert row.raw_owner_fills is row.raw_owner_commands is None
    assert row.capture_error_type == "builtins.RuntimeError"


@pytest.mark.parametrize("rows", [
    ((0, 2, 0, 0),), ((0, 2, 0, 0, -1, 7),), ((99, 2, 0, 0, -1),),
    ((0, 2, 0, 0, -1), (0, 2, 0, 1, -1)), ((True, 2, 0, 0, -1),),
    ((0, 2, 0, 1.0, -1),), ((0, 2, 0, -1, -1),),
    ((0, 2, 0, 0, -2),), ((0, 2, 0, 0, U64_MAX + 1),),
])
def test_malformed_raw_rows_keep_valid_prefix_and_do_not_change_execution(rows):
    with captured() as capture:
        with pytest.raises(ValueError):
            with legacy_invocation(lambda: batch(1)) as handle:
                handle.call(lambda: None)
                handle.rows(rows)
    row = capture.legacy_snapshot().records[0]
    expected = ((0, 2, 0, 0, -1),) if len(rows) == 2 else ()
    assert row.raw_rows == expected and not row.rows_complete and row.execution_outcome == "COMPLETE"
    assert row.capture_error_type == row.post_execution_exception_type == "builtins.ValueError"


def test_raw_rows_are_detached_and_cannot_be_rebound():
    returned = [[0, 2, 0, 1, -1]]
    with captured() as capture:
        with legacy_invocation(lambda: batch(1)) as handle:
            handle.call(lambda: None)
            handle.rows(returned)
            returned[0][3] = 99
            with pytest.raises(RuntimeError):
                handle.rows(((0, 2, 0, 2, 0),))
    row = capture.legacy_snapshot().records[0]
    assert row.raw_rows == ((0, 2, 0, 1, -1),)
    assert row.capture_error_type == "builtins.RuntimeError"


def test_row_getter_failure_after_partial_parse_keeps_prefix_and_original_error():
    failure = LookupError("private getter payload")

    class BrokenRows:
        def __iter__(self):
            yield (0, 2, 0, 0, -1)
            raise failure

    with captured() as capture:
        with pytest.raises(LookupError) as raised:
            with legacy_invocation(lambda: batch(1)) as handle:
                handle.call(lambda: None)
                handle.rows(BrokenRows())
    row = capture.legacy_snapshot().records[0]
    assert raised.value is failure and row.raw_rows == ((0, 2, 0, 0, -1),) and not row.rows_complete
    assert row.execution_outcome == "COMPLETE" and row.execution_crossings == 1
    assert row.capture_error_type == row.post_execution_exception_type == qualified(failure)
    assert row.execution_exception_type is None
    assert "private" not in json.dumps(capture.legacy_snapshot().metadata())


def test_empty_rows_are_observed_and_cannot_be_rebound():
    with captured() as capture:
        with legacy_invocation(lambda: batch(1)) as unobserved:
            unobserved.call(lambda: None)
        with legacy_invocation(lambda: batch(1)) as observed:
            observed.call(lambda: None)
            observed.rows(())
            with pytest.raises(RuntimeError):
                observed.rows(((0, 2, 0, 0, -1),))
    first, second = capture.legacy_snapshot().records
    assert first.raw_rows is None and second.raw_rows == ()
    assert second.capture_error_type == "builtins.RuntimeError"
    data = capture.legacy_snapshot().metadata()["records"]
    assert data[0]["raw_rows"] is None and data[1]["raw_rows"] == []


def test_capacity_rejects_second_invocation_before_delegate():
    calls = []
    with captured(maximum_records=1) as capture:
        with legacy_invocation(direct) as handle:
            handle.call(lambda: calls.append("first"))
        with pytest.raises(CaptureCapacityError):
            with legacy_invocation(direct) as handle:
                handle.call(lambda: calls.append("second"))
    snapshot = capture.legacy_snapshot()
    assert calls == ["first"] and len(snapshot.records) == 1
    assert snapshot.maximum_records == 1 and snapshot.records[0].closed


def test_capacity_one_rejects_two_row_batch_atomically_before_delegate():
    calls = []
    with captured(maximum_records=1) as capture:
        with pytest.raises(CaptureCapacityError):
            with legacy_invocation(batch) as handle:
                handle.call(lambda: calls.append("batch"))
        assert capture.legacy_snapshot().records == ()
        with legacy_invocation(direct) as handle:
            handle.call(lambda: calls.append("direct"))
    assert calls == ["direct"]
    assert len(capture.legacy_snapshot().records) == 1


def test_capacity_counts_binding_rows_across_invocations_not_just_bridges():
    calls = []
    with captured(maximum_records=2) as capture:
        with legacy_invocation(batch) as handle:
            handle.call(lambda: calls.append("batch"))
        with pytest.raises(CaptureCapacityError):
            with legacy_invocation(direct) as handle:
                handle.call(lambda: calls.append("direct"))
    assert calls == ["batch"] and len(capture.legacy_snapshot().records) == 1


def test_one_batch_crossing_shares_physical_ids_excludes_alias_and_reuses_generation():
    calls = []
    with captured() as capture:
        gen = generation()
        specs = (TaskSpec("candidate_is", generation_ids=(gen,)),) * 3
        with batch_scope(specs, (0, 2), {1: 0}) as ids:
            assert active_task_ids() == (ids[0], ids[2])
            with legacy_invocation(batch) as handle:
                handle.call(lambda: calls.append("batch"))
                handle.rows(((0, 2, 0, 0, -1), (1, 2, 0, 1, 0)))
            with physical_task(0) as task:
                assert active_task_ids() == (task.id,) == (ids[0],)
            with physical_task(1) as task:
                assert active_task_ids() == (task.id,) == (ids[2],)
        assert active_task_ids() == ()
        with task_scope("selected_replay", generation_ids=(gen,)) as replay:
            with legacy_invocation(direct) as handle:
                handle.call(lambda: calls.append("replay"))
        with task_scope("deployment", generation_ids=(gen,)) as deployment:
            with legacy_invocation(direct) as handle:
                handle.call(lambda: calls.append("deployment"))
    snapshot = capture.legacy_snapshot()
    shared, replay_row, deployment_row = snapshot.records
    assert shared.task_ids == (ids[0], ids[2]) and ids[1] not in shared.task_ids
    assert replay_row.task_ids == (replay.id,) and deployment_row.task_ids == (deployment.id,)
    assert calls == ["batch", "replay", "deployment"]
    assert snapshot.metadata()["execution_crossings"] == 3
    assert all(row["task_row_alignment"] == "MATCHED" for row in snapshot.metadata()["records"])
    lineage = capture.lineage_snapshot().metadata()
    assert lineage["strategy_evaluations"] == 1 and lineage["generation_ids"] == [gen]
    assert lineage["generations"][0]["task_ids"] == [*ids, replay.id, deployment.id]
    assert lineage["logical_tasks"][1]["disposition"] == "ALIAS"
    assert lineage["logical_tasks"][1]["source_task_id"] == ids[0]
    assert lineage["physical_account_count"] == 0 and not lineage["full_study_qualified"]


def test_unbound_and_mismatched_routes_remain_explicit_not_qualified():
    with captured() as capture:
        with legacy_invocation(direct) as handle:
            handle.call(lambda: None)
        with task_scope(None) as task:
            with legacy_invocation(batch) as handle:
                handle.call(lambda: None)
    data = capture.legacy_snapshot().metadata()
    assert data["unbound_bridge_ids"] == [1]
    assert data["records"][0]["task_row_alignment"] == "UNBOUND"
    assert data["records"][1]["task_ids"] == [task.id]
    assert data["records"][1]["task_row_alignment"] == "MISMATCH"
    assert not data["full_study_qualified"] and not data["raw_owner_observations_qualified"]
    assert f"unbound_role:{task.id}" in capture.lineage_snapshot().reasons


def test_task_scope_ids_restore_and_never_leak_into_a_new_capture():
    assert active_task_ids() == ()
    with captured() as capture:
        with task_scope("candidate_is") as outer:
            assert active_task_ids() == (outer.id,)
            with task_scope("observer_forward") as inner:
                with legacy_invocation(direct) as handle:
                    handle.call(lambda: None)
                assert active_task_ids() == (inner.id,)
            assert active_task_ids() == (outer.id,)
        assert active_task_ids() == ()
    assert capture.legacy_snapshot().records[0].task_ids == (inner.id,)
    assert active_task_ids() == ()
    with captured() as fresh:
        with legacy_invocation(direct) as handle:
            handle.call(lambda: None)
    assert fresh.legacy_snapshot().records[0].task_ids == ()


def test_snapshots_are_frozen_detached_and_retain_open_prefix_and_closed_state():
    with captured() as capture:
        with legacy_invocation(direct) as handle:
            before = capture.legacy_snapshot()
            handle.call(lambda: None)
            handle.owner_counts(2, 4)
        open_snapshot = capture.legacy_snapshot()
    snapshot = capture.legacy_snapshot()
    assert before.records[0].execution_outcome == "NOT_DISPATCHED"
    assert before.metadata()["unclosed_bridge_ids"] == [1]
    assert not before.capture_closed and not open_snapshot.capture_closed and snapshot.capture_closed
    assert snapshot.metadata()["unclosed_bridge_ids"] == []
    with pytest.raises(FrozenInstanceError):
        snapshot.capture_closed = False
    with pytest.raises(FrozenInstanceError):
        snapshot.records[0].raw_owner_fills = 99
    with pytest.raises(FrozenInstanceError):
        snapshot.records[0].request.route = "other"
    data = snapshot.metadata()
    data["records"][0]["request"]["request_signatures"][0] = "mutated"
    data["records"][0]["raw_owner_fills"] = 99
    data["missing_authorities"].clear()
    assert snapshot.metadata()["records"][0]["request"]["request_signatures"] == [SIGNATURE]
    assert snapshot.records[0].raw_owner_fills == 2 and snapshot.metadata()["missing_authorities"]
    json.dumps(snapshot.metadata(), allow_nan=False)
    with pytest.raises(RuntimeError, match="closed"):
        handle.call(lambda: pytest.fail("closed delegate dispatched"))
    assert capture.legacy_snapshot() == snapshot


def test_handle_closes_at_invocation_exit_before_capture_closes():
    with captured() as capture:
        with legacy_invocation(direct) as handle:
            handle.call(lambda: None)
        with pytest.raises(RuntimeError, match="closed"):
            handle.call(lambda: pytest.fail("closed invocation dispatched"))
        assert capture.legacy_snapshot().records[0].execution_crossings == 1


def test_foreign_pid_rejects_snapshot_factory_and_delegate(monkeypatch):
    factories, calls = [], []
    with captured() as capture:
        with legacy_invocation(direct) as handle:
            with monkeypatch.context() as patch:
                patch.setattr(work_capture.os, "getpid", lambda: capture._pid + 1)
                with pytest.raises(RuntimeError, match="PID/thread mismatch"):
                    capture.legacy_snapshot()
                with pytest.raises(RuntimeError, match="PID/thread mismatch"):
                    with legacy_invocation(lambda: factories.append(True) or direct()):
                        pytest.fail("foreign PID admitted")
                with pytest.raises(RuntimeError, match="PID/thread mismatch"):
                    handle.call(lambda: calls.append(True))
    assert factories == calls == []
    assert capture.legacy_snapshot().records[0].execution_crossings == 0


def test_foreign_thread_rejects_snapshot_factory_and_delegate():
    errors, factories, calls = [], [], []
    with captured() as capture:
        with legacy_invocation(direct) as handle:
            def foreign():
                for action in (capture.legacy_snapshot, lambda: handle.call(lambda: calls.append(True))):
                    try:
                        action()
                    except RuntimeError as error:
                        errors.append(str(error))
                try:
                    with legacy_invocation(lambda: factories.append(True) or direct()):
                        calls.append(True)
                except RuntimeError as error:
                    errors.append(str(error))
            context = copy_context()
            thread = Thread(target=lambda: context.run(foreign))
            thread.start()
            thread.join()
    assert len(errors) == 3 and all("PID/thread mismatch" in error for error in errors)
    assert factories == calls == []


def test_foreign_asyncio_task_rejects_snapshot_factory_and_delegate():
    factories, calls = [], []

    async def run():
        with captured() as capture:
            with legacy_invocation(direct) as handle:
                async def foreign():
                    with pytest.raises(RuntimeError, match="asyncio task mismatch"):
                        capture.legacy_snapshot()
                    with pytest.raises(RuntimeError, match="asyncio task mismatch"):
                        handle.call(lambda: calls.append(True))
                    with pytest.raises(RuntimeError, match="asyncio task mismatch"):
                        with legacy_invocation(lambda: factories.append(True) or direct()):
                            calls.append(True)
                await asyncio.create_task(foreign())
            assert capture.legacy_snapshot().records[0].execution_crossings == 0
    asyncio.run(run())
    assert factories == calls == []


@pytest.mark.parametrize("value", [True, False, -1, U64_MAX + 1, 1.0, "1", None, object()])
def test_cold_integer_validation_rejects_nonintegral_or_out_of_range(value):
    with pytest.raises(ValueError):
        integer(value, "cold")


def test_cold_integer_boundaries_and_error_slot_minus_one():
    assert integer(0, "zero") == 0 and integer(U64_MAX, "maximum") == U64_MAX
    assert integer(-1, "error_slot", minimum=-1) == -1
    with pytest.raises(ValueError):
        integer(-2, "error_slot", minimum=-1)


@pytest.mark.parametrize("changes", [
    {"route": "unknown"}, {"route": True}, {"request_signatures": []},
    {"request_signatures": ()}, {"request_signatures": ("A" * 64,)},
    {"request_signatures": ("a" * 63,)}, {"request_signatures": (None,)},
    {"request_signatures": (SIGNATURE, SIGNATURE)},
    {"binding_rows": [(BINDING, 0, 2, 0)]},
    {"binding_rows": ((BINDING, 0, 2, 0),)},
])
def test_cold_direct_identity_validation(changes):
    with pytest.raises(ValueError):
        replace(direct(), **changes)


@pytest.mark.parametrize("rows", [
    (), ((BINDING, 0, 2),), ([BINDING, 0, 2, 0],),
    (("B" * 64, 0, 2, 0),), ((BINDING, True, 2, 0),),
    ((BINDING, -1, 2, 0),), ((BINDING, 0, 2, U64_MAX + 1),),
    ((BINDING, 0, 2, 0), (BINDING, 0, 2, 0)),
])
def test_cold_batch_identity_requires_exact_unique_matching_bindings(rows):
    signatures = (SIGNATURE,) * max(1, len(rows))
    with pytest.raises(ValueError):
        LegacyRequestIdentity("rust_prepared_batch", signatures, rows)


def test_identity_factories_detach_inputs_and_fingerprint_all_binding_ids():
    mutable = entries()
    identity = batch_identity(mutable)
    fingerprint = identity.fingerprint
    mutable[0].request.signature = "d" * 64
    mutable[0].candidate_id = 99
    assert identity.request_signatures == (SIGNATURE, SIGNATURE)
    assert identity.binding_rows == ((BINDING, 0, 2, 0), (BINDING, 1, 2, 0))
    assert identity.fingerprint == fingerprint and len(fingerprint) == 64
    assert replace(identity, binding_rows=((BINDING, 0, 3, 0), (BINDING, 1, 2, 0))).fingerprint != fingerprint
    assert direct().fingerprint != fingerprint


@pytest.mark.parametrize("changes", [
    {"invocation": True}, {"invocation": 0}, {"task_ids": [1]},
    {"task_ids": (True,)}, {"task_ids": (0,)}, {"task_ids": (1, 1)},
    {"request": NS()}, {"execution_crossings": True}, {"execution_crossings": 2},
    {"execution_crossings": 1}, {"execution_outcome": "COMPLETE"},
    {"execution_outcome": []}, {"execution_exception_type": "builtins.ValueError"},
    {"post_execution_exception_type": "builtins.ValueError"}, {"closed": 1},
    {"raw_owner_fills": 0}, {"raw_rows": ()},
])
def test_cold_record_validation_rejects_invalid_ids_and_state(changes):
    with pytest.raises((ValueError, TypeError)):
        replace(LegacyBridgeRecord(1, (), direct()), **changes)


@pytest.mark.parametrize("changes", [
    {"raw_owner_fills": True}, {"raw_owner_commands": 1.0},
    {"raw_owner_fills": -1}, {"raw_owner_commands": U64_MAX + 1},
    {"raw_rows": []}, {"raw_rows": ([0, 2, 0, 0, -1],)},
    {"raw_rows": ((99, 2, 0, 0, -1),)},
    {"raw_rows": ((0, 2, 0, True, -1),)},
    {"raw_rows": ((0, 2, 0, 0, -2),)},
    {"raw_rows": ((0, 2, 0, 0, -1), (0, 2, 0, 1, -1))},
    {"pre_execution_exception_type": "builtins.ValueError"},
])
def test_cold_complete_record_validation_does_not_coerce_observations(changes):
    valid = LegacyBridgeRecord(1, (1,), batch(1), execution_crossings=1, execution_outcome="COMPLETE")
    with pytest.raises((ValueError, TypeError)):
        replace(valid, **changes)


def test_observation_integer_normalization_does_not_relax_stored_identity_validation():
    class Count(IntEnum):
        ZERO = 0
    assert type(integer(Count.ZERO, "count")) is int
    with pytest.raises(ValueError):
        LegacyRequestIdentity("rust_prepared_batch", (SIGNATURE,), ((BINDING, Count.ZERO, 2, 0),))


@pytest.mark.parametrize("changes", [
    {"run_id": " bad "}, {"producer_revision": "C" * 64},
    {"records": []}, {"records": (LegacyBridgeRecord(2, (), direct()),)},
    {"capture_closed": 1}, {"maximum_records": True}, {"maximum_records": 0},
    {"schema": "unknown"},
])
def test_cold_snapshot_validation(changes):
    with pytest.raises((ValueError, TypeError)):
        replace(LegacyCaptureSnapshot("cold", REVISION, (), True), **changes)


def test_cold_snapshot_capacity_bounds_records_and_total_binding_rows():
    first = LegacyBridgeRecord(1, (), direct())
    second = LegacyBridgeRecord(2, (), direct())
    with pytest.raises(ValueError):
        LegacyCaptureSnapshot("cold", REVISION, (first, second), True, maximum_records=1)
    with pytest.raises(ValueError):
        LegacyCaptureSnapshot("cold", REVISION, (LegacyBridgeRecord(1, (), batch()),), True,
                              maximum_records=1)
