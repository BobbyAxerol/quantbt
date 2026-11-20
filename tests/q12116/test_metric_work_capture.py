"""Authored source-only challenges; NOT_RUN until main seals all writers.

Isolated package imports only: no native, accounts, forks, fits, or network.
"""
from __future__ import annotations

import asyncio
import builtins
from contextvars import ContextVar, copy_context
from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, replace
import gc
import importlib.util
import json
import os
from pathlib import Path
import pickle
import sys
from threading import Thread
from types import ModuleType
import weakref

import pytest

ROOT = Path(__file__).resolve().parents[2]
REVISION, BINDING, CHILD = (letter * 64 for letter in "abc")


@pytest.fixture
def cold(monkeypatch):
    # Match the existing q12116 cold helpers without importing quantbt.__init__.
    package = "_q12116_metric_work_cold"
    for suffix in ("", ".metrics"):
        module = ModuleType(package + suffix)
        module.__path__ = []
        monkeypatch.setitem(sys.modules, module.__name__, module)
    original = builtins.__import__
    loading = True

    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {
            "quantbt", "_quantbt_native", "numpy", "numba", "optuna"}, name
        assert ".optimization" not in name, name
        assert not (loading and name == "asyncio"), "eager asyncio import"
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    hooks = []
    monkeypatch.setattr(os, "register_at_fork", lambda **kw: hooks.append(kw), raising=False)
    spec = importlib.util.spec_from_file_location(package + ".metrics.work_capture",
        ROOT / "src/quantbt/metrics/work_capture.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    loading = False
    module._test_fork_hooks = hooks
    return module


def capture(module, **options):
    return module.capture_metric_work(run_id="synthetic", producer_revision=REVISION, **options)


def dispatch(module, **options):
    return module.metric_work_scope("full_report", "report_request", **options)


def payload(module):
    with capture(module, binding=BINDING, context_provider=lambda: (("task_ids", (1, 2)),)) as owner:
        with dispatch(module):
            with module.metric_work_scope("canonical.support", "return_sample_support") as handle:
                handle.record_sample_count(0)
    return owner.snapshot().metadata()


@pytest.mark.parametrize("value", [-1, True, 1.0, 1 << 64])
def test_sample_counts_are_bounded_exact_uint64(cold, value):
    with capture(cold) as owner:
        with cold.metric_work_scope("canonical.support", "return_sample_support") as handle:
            with pytest.raises(ValueError, match="exact integer"):
                handle.record_sample_count(value)
    assert owner.snapshot().records[0].sample_count is None


@pytest.mark.parametrize("value", [-(1 << 63)-1, 1 << 64])
def test_context_provider_cannot_create_untransportable_integer_values(cold, value):
    with capture(cold, context_provider=lambda: (("source", value),)) as owner:
        with pytest.raises(ValueError, match="portable metric-work bounds"):
            with dispatch(cold):
                raise AssertionError("not dispatched")
    assert owner.snapshot().records == ()


def test_disabled_scope_and_decorator_are_exact_uninspected_fast_paths(cold, monkeypatch):
    class Opaque:
        def __getattribute__(self, name):
            raise AssertionError("argument was inspected")

    value, calls = Opaque(), []
    def original(arg, *, flag):
        calls.append(flag)
        return arg
    decorated = cold.observe_metric_call([], object())(original)
    assert decorated.__wrapped__ is original and decorated.__name__ == original.__name__
    def forbidden(*args, **kwargs):
        pytest.fail("disabled telemetry work")
    monkeypatch.setattr(cold, "_task", forbidden)
    monkeypatch.setattr(cold, "_sha", forbidden)
    assert cold.current_metric_capture() is None
    with cold.metric_work_scope([], object(), binding=object()) as handle:
        assert handle is None
    monkeypatch.setattr(cold, "metric_work_scope", forbidden)
    monkeypatch.setattr(cold, "current_metric_capture", forbidden)
    assert decorated(value, flag=True) is value and calls == [True]
    error = ValueError("original private error")
    @cold.observe_metric_call(object(), [])
    def failing():
        raise error
    with pytest.raises(ValueError) as raised:
        failing()
    assert raised.value is error


def test_prefix_parent_binding_and_close_lifecycle(cold):
    with capture(cold, binding=BINDING) as owner:
        empty = owner.snapshot()
        assert not empty.capture_closed and empty.records == ()
        with dispatch(cold, binding=CHILD) as parent:
            prefix = owner.snapshot()
            assert prefix.records[0].outcome == "PARTIAL" and parent.id == 1
            with pytest.raises(RuntimeError, match="live"):
                owner.close()
            with cold.metric_work_scope("observer", "observation"):
                assert owner.snapshot().records[1].binding == CHILD
            with cold.metric_work_scope("contract", "report_contract", binding=BINDING):
                pass
        with cold.metric_work_scope("cached_report", "report_read"):
            pass
    snapshot = owner.snapshot()
    assert snapshot.capture_closed and prefix.records[0].outcome == "PARTIAL"
    assert [row.id for row in snapshot.records] == [1, 2, 3, 4]
    assert [row.parent_id for row in snapshot.records] == [None, 1, 1, None]
    assert [row.binding for row in snapshot.records] == [CHILD, CHILD, BINDING, BINDING]
    assert all(row.outcome == "COMPLETE" for row in snapshot.records)
    owner.close()
    owner.close()
    assert owner.snapshot() == snapshot and cold.current_metric_capture() is None
    assert cold.MetricWorkSnapshotV1.from_payload(empty.metadata()) == empty
    with capture(cold) as zero:
        zero.close()
        zero.close()
        with pytest.raises(RuntimeError, match="closed"):
            with dispatch(cold):
                pytest.fail("dispatch after close")
    assert zero.snapshot().capture_closed and zero.snapshot().records == ()


def test_decorator_records_before_original_and_counts_boundaries_only(cold):
    result, events = object(), []
    @cold.observe_metric_call("observer", "observation")
    def observe(value):
        events.append("observer")
        return value
    @cold.observe_metric_call("full_report", "report_request")
    def report(value):
        assert owner.snapshot().records[0].outcome == "PARTIAL"
        events.append("report")
        return observe(value)
    with capture(cold) as owner:
        assert report(result) is result
    assert events == ["report", "observer"]
    metadata = owner.snapshot().metadata()
    assert len(metadata["records"]) == 2
    assert metadata["records"][1]["parent_id"] == 1
    assert metadata["scored_bars"] is None
    assert metadata["six_counter_complete"] is metadata["whole_study_qualified"] is False
    assert set(metadata) == {"run_id", "producer_revision", "binding", "producer_pid",
        "maximum_records", "records", "capture_closed", "schema", "scored_bars",
        "capture_error_type", "six_counter_complete", "whole_study_qualified"}


def test_sample_count_is_exact_once_explicit_and_support_only(cold):
    with capture(cold) as owner:
        with cold.metric_work_scope("support", "return_sample_support") as handle:
            for count, unit in [(True, "canonical_returns_v1"), (-1, "canonical_returns_v1"),
                    (1.0, "canonical_returns_v1"), (None, None), (1, "bars"), (1, None)]:
                with pytest.raises(ValueError):
                    handle.record_sample_count(count, unit)
            handle.record_sample_count(0)
            with pytest.raises(RuntimeError, match="once"):
                handle.record_sample_count(0)
        with pytest.raises(RuntimeError, match="closed"):
            handle.record_sample_count(1)
        with dispatch(cold) as other:
            with pytest.raises(ValueError, match="return_sample_support"):
                other.record_sample_count(1)
        with cold.metric_work_scope("unobserved_support", "return_sample_support"):
            pass
    records = owner.snapshot().records
    assert records[0].sample_count == 0 and records[0].sample_unit == "canonical_returns_v1"
    assert records[1].sample_count is records[2].sample_count is None


def test_frozen_detached_json_copy_pickle_and_parser_ownership(cold):
    raw = payload(cold)
    original = deepcopy(raw)
    snapshot = cold.MetricWorkSnapshotV1.from_payload(raw)
    assert snapshot.schema == "quantbt.metric_work.capture.v1" == cold.SCHEMA
    assert copy(snapshot) == deepcopy(snapshot) == pickle.loads(pickle.dumps(snapshot)) == snapshot
    with pytest.raises(FrozenInstanceError):
        snapshot.capture_closed = False
    with pytest.raises(FrozenInstanceError):
        snapshot.records[0].context = ()
    raw["records"][0]["context"][0][1].append(99)
    raw["records"].clear()
    detached = snapshot.metadata()
    detached["records"][1]["context"][0][1].clear()
    assert snapshot.metadata() == original
    assert json.loads(json.dumps(snapshot.metadata(), allow_nan=False)) == original
    assert snapshot.records[0].context == (("task_ids", (1, 2)),)


def test_payload_rejects_schema_fields_nonclaims_bool_counts_and_mutable_aliases(cold):
    original = payload(cold)
    faults = [lambda p: p.update(schema="future"), lambda p: p.pop("capture_closed"),
        lambda p: p.update(extra=None), lambda p: p.update(capture_closed=1),
        lambda p: p.update(capture_error_type=True), lambda p: p.update(capture_error_type="unqualified"),
        lambda p: p.update(producer_pid=True), lambda p: p.update(maximum_records=True),
        lambda p: p.update(maximum_records=100001), lambda p: p.update(binding="A" * 64),
        lambda p: p.update(producer_revision="a" * 40), lambda p: p.update(scored_bars=0),
        lambda p: p.update(six_counter_complete=0), lambda p: p.update(whole_study_qualified=True),
        lambda p: p.update(records=tuple(p["records"])),
        lambda p: p["records"][0].update(id=True),
        lambda p: p["records"][1].update(parent_id=2),
        lambda p: p["records"][1].update(id=3),
        lambda p: p["records"][1].update(sample_count=True),
        lambda p: p["records"][1].update(sample_unit="scored_bars"),
        lambda p: p["records"][0].update(context=(("task_ids", (1,)),)),
        lambda p: p["records"][0].update(context=[["task_ids", (1,)]]),
        lambda p: p["records"][0].update(context=[["x", float("nan")]]),
        lambda p: p["records"][0].update(outcome="COMPLETE", exception_type="builtins.ValueError"),
        lambda p: p["records"][0].update(outcome="FAILED", exception_type=None)]
    for fault in faults:
        changed = deepcopy(original)
        fault(changed)
        with pytest.raises(ValueError):
            cold.MetricWorkSnapshotV1.from_payload(changed)
    class Object(dict):
        pass
    with pytest.raises(ValueError):
        cold.MetricWorkSnapshotV1.from_payload(Object(original))


def test_direct_values_and_capture_flags_are_strict(cold):
    record = cold.MetricWorkRecordV1(1, None, "full_report", "report_request")
    for changes in ({"id": True}, {"parent_id": False}, {"operation": "primitive"},
            {"binding": "b" * 63}, {"source": object()}, {"context": []},
            {"outcome": "FAILED", "exception_type": "unqualified"},
            {"sample_count": 1, "sample_unit": "canonical_returns_v1"}):
        with pytest.raises(ValueError):
            replace(record, **changes)
    for options in ({"maximum_records": True}, {"maximum_records": 0},
            {"maximum_records": 100001}, {"binding": "B" * 64},
            {"allow_nested": 1}, {"allow_nested": None}, {"context_provider": ()}):
        with pytest.raises((ValueError, TypeError)):
            with capture(cold, **options):
                pytest.fail("invalid capture entered")
        assert cold.current_metric_capture() is None
    with capture(cold) as owner:
        with dispatch(cold):
            pass
    snapshot = owner.snapshot()
    for changes in ({"producer_pid": 0}, {"producer_pid": True}, {"capture_closed": 1},
            {"records": list(snapshot.records)}, {"schema": "future"}):
        with pytest.raises(ValueError):
            replace(snapshot, **changes)


def test_context_provider_is_lazy_canonical_bounded_and_task_id_aware(cold):
    calls = []
    labels = (("attempt", 2), ("enabled", True), ("none", None),
              ("route", "report"), ("task_ids", (1, 3)))
    def provider():
        calls.append(1)
        return labels
    with capture(cold, context_provider=provider) as owner:
        assert calls == [] and owner.snapshot().records == ()
        with dispatch(cold):
            assert owner.snapshot().records[0].context == labels
    assert calls == [1] and owner._provider is None
    valid = [(), (("task_ids", ()),), (("k" * 256, "v" * 256),),
             tuple((f"k{i:03}", i) for i in range(256)), (("task_ids", tuple(range(1, 257))),)]
    invalid = [[], (("x", []),), (("x", 1.0),), (("x", object()),),
        (("x", 1), ("x", 2)), (("z", 1), ("a", 2)), ((" k", 1),),
        (("k" * 257, 1),), (("k", "v" * 257),),
        tuple((f"k{i:03}", i) for i in range(257)),
        (("task_ids", (True,)),), (("task_ids", (0,)),),
        (("task_ids", tuple(range(1, 258))),)]
    for context in valid + invalid:
        with capture(cold, context_provider=lambda: context) as owner:
            if context in valid:
                with dispatch(cold):
                    pass
            else:
                with pytest.raises(ValueError):
                    with dispatch(cold):
                        pytest.fail("invalid context admitted")
                assert owner.snapshot().records == ()


def test_provider_failure_reentrancy_and_close_restore_clean_state(cold):
    mode = "error"
    failure = ValueError("provider private state")
    def provider():
        if mode == "error":
            raise failure
        if mode == "reenter":
            with dispatch(cold):
                pass
        if mode == "close":
            owner.close()
        return ()
    with capture(cold, context_provider=provider) as owner:
        with pytest.raises(ValueError) as raised:
            with dispatch(cold):
                pytest.fail("provider failed before delegation")
        assert raised.value is failure
        for mode in ("reenter", "close"):
            with pytest.raises(RuntimeError):
                with dispatch(cold):
                    pytest.fail("invalid provider delegate")
        assert owner.snapshot().records == ()
        mode = "valid"
        with dispatch(cold):
            pass
    assert len(owner.snapshot().records) == 1
    assert owner.snapshot().capture_error_type == "builtins.ValueError"


def test_capacity_fails_before_delegate_and_provider_without_truncating(cold):
    calls, providers = [], []
    @cold.observe_metric_call("full_report", "report_request")
    def delegate():
        calls.append(1)
    with capture(cold, maximum_records=1, context_provider=lambda: providers.append(1) or ()) as owner:
        delegate()
        with pytest.raises(cold.CaptureCapacityError):
            delegate()
    assert calls == providers == [1]
    assert len(owner.snapshot().records) == 1 and owner.snapshot().capture_closed
    snapshot = owner.snapshot()
    assert snapshot.capture_error_type == cold.__name__ + ".CaptureCapacityError"
    assert cold.MetricWorkSnapshotV1.from_payload(snapshot.metadata()) == snapshot


def test_nested_capture_suspends_outer_restores_parent_and_never_double_counts(cold):
    failure = LookupError("inner original")
    with capture(cold, binding=BINDING) as outer:
        with dispatch(cold) as parent:
            with pytest.raises(RuntimeError, match="nested"):
                with capture(cold):
                    pytest.fail("default nested capture")
            with pytest.raises(ValueError):
                with capture(cold, allow_nested=True, binding="invalid"):
                    pytest.fail("invalid nested capture")
            with pytest.raises(LookupError) as raised:
                with capture(cold, allow_nested=True) as inner:
                    assert cold.current_metric_capture() is inner
                    with pytest.raises(RuntimeError, match="inactive"):
                        parent.record_sample_count(1)
                    with dispatch(cold):
                        raise failure
            assert raised.value is failure and cold.current_metric_capture() is outer
            with cold.metric_work_scope("observer", "observation"):
                pass
    assert [r.parent_id for r in outer.snapshot().records] == [None, 1]
    assert len(inner.snapshot().records) == 1 and inner.snapshot().capture_closed
    assert inner.snapshot().records[0].parent_id is inner.snapshot().records[0].binding is None
    assert inner.snapshot().records[0].outcome == "FAILED"


@pytest.mark.parametrize("kind", [ValueError, KeyboardInterrupt, SystemExit, asyncio.CancelledError])
def test_original_errors_and_cancellation_retain_only_qualified_type(cold, kind):
    error = kind("private result state")
    with pytest.raises(kind) as raised:
        with capture(cold) as owner:
            with cold.metric_work_scope("support", "return_sample_support") as handle:
                handle.record_sample_count(7)
                raise error
    assert raised.value is error and cold.current_metric_capture() is None
    snapshot = owner.snapshot()
    row = snapshot.records[0]
    assert row.outcome == ("FAILED" if issubclass(kind, Exception) else "CANCELLED")
    assert row.exception_type == f"{kind.__module__}.{kind.__qualname__}"
    assert row.sample_count == 7 and snapshot.capture_closed
    assert "private" not in json.dumps(snapshot.metadata())


@pytest.mark.parametrize("target", ["_finish", "_seal", "close"])
def test_finalize_failures_preserve_original_restore_context_and_closed_prefix(cold, monkeypatch, target):
    error = KeyboardInterrupt("private original")
    def broken(*args):
        raise ValueError("private telemetry")
    cls = cold._Capture if target == "close" else cold._Handle
    with monkeypatch.context() as patch:
        patch.setattr(cls, target, broken)
        with pytest.raises(KeyboardInterrupt) as raised:
            with capture(cold) as owner:
                with dispatch(cold):
                    raise error
    assert raised.value is error and cold.current_metric_capture() is None
    assert any("builtins.ValueError" in note for note in error.__notes__)
    assert all("private" not in note for note in error.__notes__)
    snapshot = owner.snapshot()
    assert snapshot.capture_closed is (target == "_finish")
    if target == "_finish":
        assert snapshot.records[0].outcome == "PARTIAL"
    assert cold.MetricWorkSnapshotV1.from_payload(snapshot.metadata()) == snapshot
    with capture(cold) as next_owner:
        with dispatch(cold):
            pass
    assert next_owner.snapshot().records[0].parent_id is None


def test_telemetry_failure_without_original_is_visible_and_nested_sink_restored(cold, monkeypatch):
    error = RuntimeError("close failed")
    with capture(cold) as outer:
        with dispatch(cold):
            with monkeypatch.context() as patch:
                def broken(self):
                    raise error
                patch.setattr(cold._Capture, "close", broken)
                with pytest.raises(RuntimeError) as raised:
                    with capture(cold, allow_nested=True):
                        pass
            assert raised.value is error and cold.current_metric_capture() is outer
            with cold.metric_work_scope("observer", "observation"):
                pass
    assert outer.snapshot().records[1].parent_id == 1


def owner_actions(module, owner, handle):
    return (module.current_metric_capture, owner.snapshot, owner.close,
            lambda: handle.record_sample_count(1), lambda: dispatch(module).__enter__())


def test_thread_and_copied_context_reject_every_owner_mutation(cold):
    failures = []
    with capture(cold) as owner:
        with cold.metric_work_scope("support", "return_sample_support") as handle:
            context = copy_context()
            def foreign():
                for action in owner_actions(cold, owner, handle):
                    try:
                        action()
                    except RuntimeError as error:
                        failures.append(str(error))
            thread = Thread(target=lambda: context.run(foreign))
            thread.start()
            thread.join(timeout=5)
            assert not thread.is_alive()
            assert len(failures) == 5 and all("owner" in item for item in failures)
            handle.record_sample_count(1)
    assert len(owner.snapshot().records) == 1


def test_async_child_task_and_sync_to_async_owner_mismatch(cold):
    async def scenario():
        with capture(cold) as owner:
            with cold.metric_work_scope("support", "return_sample_support") as handle:
                async def child():
                    for action in owner_actions(cold, owner, handle):
                        with pytest.raises(RuntimeError, match="task"):
                            action()
                await asyncio.create_task(child())
                assert cold.current_metric_capture() is owner
                handle.record_sample_count(1)
        assert owner.snapshot().capture_closed
    asyncio.run(scenario())
    with capture(cold) as owner:
        async def foreign():
            with pytest.raises(RuntimeError, match="task"):
                owner.snapshot()
        asyncio.run(foreign())


def test_simulated_pid_mismatch_and_registered_hook_clear_only_telemetry(cold, monkeypatch):
    with capture(cold) as owner:
        with cold.metric_work_scope("support", "return_sample_support") as handle:
            pid = os.getpid()
            with monkeypatch.context() as patch:
                patch.setattr(cold.os, "getpid", lambda: pid + 1)
                for action in owner_actions(cold, owner, handle):
                    with pytest.raises(RuntimeError, match="PID/thread"):
                        action()
            handle.record_sample_count(1)
    unrelated = ContextVar("unrelated", default=None)
    unrelated.set("preserved")
    cold._ACTIVE.set(owner)
    cold._PARENT.set(1)
    assert len(cold._test_fork_hooks) == 1
    cold._test_fork_hooks[0]["after_in_child"]()
    assert cold._ACTIVE.get() is cold._PARENT.get() is None
    assert unrelated.get() == "preserved"


def test_records_do_not_retain_result_exception_or_provider_state(cold):
    class State:
        def __call__(self):
            return ()
    class Failure(Exception):
        pass
    def exercise():
        result, provider, error = State(), State(), Failure("private")
        refs = tuple(weakref.ref(value) for value in (result, provider, error))
        @cold.observe_metric_call("full_report", "report_request")
        def delegate():
            return result
        with capture(cold, context_provider=provider) as owner:
            assert delegate() is result
            try:
                with dispatch(cold):
                    raise error
            except Failure:
                pass
        return owner, refs
    owner, refs = exercise()
    gc.collect()
    assert all(ref() is None for ref in refs)
    assert len(owner.snapshot().records) == 2
    assert "private" not in json.dumps(owner.snapshot().metadata())
