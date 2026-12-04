"""Cold source-capture contracts; no account, native, or finance execution."""

import asyncio
import builtins
from contextvars import copy_context
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import importlib.util
import json
from pathlib import Path
import pickle
import sys
from threading import Thread

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "src/quantbt/optimization/work_capture.py"
SPEC = importlib.util.spec_from_file_location("_q12116_work_capture_cold", SOURCE)
capture_module = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = capture_module
SPEC.loader.exec_module(capture_module)
capture_actual_work = capture_module.capture_actual_work
current_capture = capture_module.current_capture
work_span = capture_module.work_span
REVISION = "a" * 64
REQUEST = "b" * 64


def capture(run_id="run"):
    return capture_actual_work(run_id=run_id, producer_revision=REVISION)


def test_disabled_dispatch_avoids_asyncio_and_payload_validation(monkeypatch):
    real_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert name != "asyncio"
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    assert current_capture() is None
    with work_span([], object(), labels={}) as span:
        assert span is None
    failure = RuntimeError("execution secret")
    with pytest.raises(RuntimeError) as raised:
        with work_span("strategy_evaluation", "fake.delegate"):
            raise failure
    assert raised.value is failure


def test_intent_precedes_fake_delegate_and_inner_scope_restores_parent():
    with capture() as owner:
        assert current_capture() is owner
        with work_span("strategy_evaluation", "fake.delegate"):
            before = owner.snapshot()
            assert before.records[0].outcome == "PARTIAL"
            with work_span("user_callback", "fake.callback"):
                assert owner.snapshot().records[1].parent_id == 1
            with work_span("external_submission", "fake.submit"):
                assert owner.snapshot().records[2].parent_id == 1
        with work_span("execution_crossing", "fake.bridge"):
            pass
    records = owner.snapshot().records
    assert [record.id for record in records] == [1, 2, 3, 4]
    assert records[-1].parent_id is None
    assert all(record.outcome == "COMPLETE" for record in records)
    assert before.records[0].outcome == "PARTIAL"
    assert current_capture() is None


def test_financial_request_is_null_until_bound_and_phase_is_explicit():
    with capture() as owner:
        with work_span("financial_window", "fake.window") as span:
            pending = owner.snapshot()
            assert pending.records[0].request_contract is None
            assert pending.records[0].phase == "prepare"
            span.bind_request(REQUEST)
            with pytest.raises(RuntimeError, match="rebinding"):
                span.bind_request(REQUEST)
            span.set_phase("execution")
            executing = owner.snapshot()
            span.set_phase("measurement")
        with pytest.raises(RuntimeError, match="closed"):
            span.bind_request(REQUEST)
        with pytest.raises(RuntimeError, match="closed"):
            span.set_phase("prepare")
    assert pending.records[0].request_contract is None
    assert executing.records[0].phase == "execution"
    assert owner.snapshot().records[0].phase == "measurement"


@pytest.mark.parametrize("phase", ["prepare", "execution", "measurement"])
def test_failure_preserves_phase_and_only_prepared_request_has_identity(phase):
    failure = ValueError("private strategy account payload")
    with capture() as owner:
        with pytest.raises(ValueError) as raised:
            with work_span("financial_window", "fake.window") as span:
                if phase != "prepare":
                    span.bind_request(REQUEST)
                span.set_phase(phase)
                raise failure
        assert raised.value is failure
    record = owner.snapshot().records[0]
    assert record.outcome == "FAILED" and record.phase == phase
    assert record.request_contract == (None if phase == "prepare" else REQUEST)
    assert record.exception_type == "builtins.ValueError"
    assert "private" not in json.dumps(owner.metadata())
    assert "traceback" not in owner.metadata()["records"][0]


@pytest.mark.parametrize("error_type", [KeyboardInterrupt, SystemExit, asyncio.CancelledError])
def test_baseexception_cancellation_is_retained_and_scope_always_resets(error_type):
    failure = error_type("cancel secret")
    with pytest.raises(error_type) as raised:
        with capture() as owner:
            with work_span("strategy_evaluation", "fake.delegate"):
                raise failure
    assert raised.value is failure
    record = owner.snapshot().records[0]
    assert record.outcome == "CANCELLED"
    assert record.exception_type == f"{error_type.__module__}.{error_type.__qualname__}"
    assert current_capture() is None
    with capture("later") as later:
        assert later.snapshot().records == ()


def test_nested_capture_rejected_without_disturbing_outer():
    with capture() as outer:
        with work_span("strategy_evaluation", "fake.outer"):
            with pytest.raises(RuntimeError, match="nested"):
                with capture("nested"):
                    pytest.fail("nested capture entered")
            assert current_capture() is outer
            with work_span("user_callback", "fake.inner"):
                pass
    assert outer.snapshot().records[1].parent_id == 1


def test_frozen_snapshots_detached_json_deepcopy_pickle_and_no_cross_run_state():
    labels = (("attempt", 3), ("enabled", True), ("optional", None), ("route", "fake"))
    with capture() as owner:
        with work_span("strategy_evaluation", "fake.delegate", labels=labels):
            partial = owner.snapshot()
    frozen = owner.snapshot()
    assert frozen.schema == capture_module.SCHEMA
    assert frozen.run_id == "run" and frozen.producer_revision == REVISION
    assert deepcopy(frozen) == pickle.loads(pickle.dumps(frozen)) == frozen
    assert deepcopy(partial) == pickle.loads(pickle.dumps(partial)) == partial
    with pytest.raises(FrozenInstanceError):
        frozen.records[0].outcome = "FAILED"
    with pytest.raises(FrozenInstanceError):
        frozen.run_id = "different"
    metadata = frozen.metadata()
    assert json.loads(json.dumps(metadata)) == metadata
    metadata["records"][0]["labels"][0][1] = 99
    metadata["records"].clear()
    assert owner.metadata()["records"][0]["labels"][0] == ["attempt", 3]
    assert not any(key in frozen.metadata() for key in ("coverage_complete", "counters"))
    with capture("next") as next_owner:
        assert next_owner.snapshot().records == ()
    assert frozen == owner.snapshot()


@pytest.mark.parametrize("labels", [[], (("x", []),), (("x", {}),),
    (("x", object()),), (("x", 1.0),), (["x", 1],), (("x", 1), ("x", 2)),
    (("z", 1), ("a", 2)), ((" x", 1),), (("x", "bad\nvalue"),)])
def test_noncanonical_or_mutable_labels_rejected_without_retaining_payload(labels):
    with capture() as owner:
        with pytest.raises(ValueError):
            with work_span("user_callback", "fake.callback", labels=labels):
                pytest.fail("invalid payload admitted")
        assert owner.snapshot().records == ()


@pytest.mark.parametrize("revision", [None, [], "a" * 40, "A" * 64, "g" * 64, "a" * 63])
def test_revisions_are_exact_lowercase_sha256(revision):
    with pytest.raises(ValueError):
        with capture_actual_work(run_id="run", producer_revision=revision):
            pytest.fail("invalid revision admitted")
    assert current_capture() is None


@pytest.mark.parametrize("kind", ["unknown", [], None])
def test_unknown_kinds_rejected(kind):
    with capture() as owner:
        with pytest.raises(ValueError):
            with work_span(kind, "fake.source"):
                pytest.fail("unknown kind admitted")
        assert owner.snapshot().records == ()


def test_request_phase_validation_and_nonfinancial_handles():
    with capture() as owner:
        with work_span("financial_window", "fake.window") as span:
            for invalid in (None, [], "b" * 40, "B" * 64, "b" * 63):
                with pytest.raises(ValueError):
                    span.bind_request(invalid)
            for invalid in (None, [], "complete", " execution"):
                with pytest.raises(ValueError):
                    span.set_phase(invalid)
            span.bind_request(REQUEST)
        with work_span("user_callback", "fake.callback") as span:
            with pytest.raises(ValueError):
                span.bind_request(REQUEST)
            with pytest.raises(ValueError):
                span.set_phase("execution")
    assert owner.snapshot().records[1].phase is None


def test_copied_context_and_direct_handles_reject_foreign_thread():
    failures = []
    with capture() as owner:
        with work_span("financial_window", "fake.window") as span:
            context = copy_context()

            def foreign():
                actions = (current_capture, owner.snapshot,
                           lambda: span.bind_request(REQUEST),
                           lambda: span.set_phase("execution"),
                           lambda: work_span("user_callback", "fake.foreign").__enter__())
                for action in actions:
                    try:
                        action()
                    except RuntimeError as error:
                        failures.append(str(error))

            thread = Thread(target=lambda: context.run(foreign))
            thread.start()
            thread.join()
            assert len(failures) == 5 and all("owner" in error for error in failures)
            assert len(owner.snapshot().records) == 1
    def after_exit():
        try:
            owner.snapshot()
        except RuntimeError as error:
            failures.append(str(error))
    thread = Thread(target=after_exit)
    thread.start()
    thread.join()
    assert len(failures) == 6 and "owner" in failures[-1]


def test_copied_asyncio_context_rejects_child_task_and_keeps_parent_active():
    async def scenario():
        with capture() as owner:
            with work_span("financial_window", "fake.window") as span:
                async def foreign():
                    for action in (current_capture, owner.snapshot,
                                   lambda: span.bind_request(REQUEST),
                                   lambda: span.set_phase("execution")):
                        with pytest.raises(RuntimeError, match="task"):
                            action()
                    with pytest.raises(RuntimeError, match="task"):
                        with work_span("user_callback", "fake.foreign"):
                            pytest.fail("foreign task admitted")
                await asyncio.create_task(foreign())
                assert current_capture() is owner
                span.bind_request(REQUEST)
            assert len(owner.snapshot().records) == 1
        assert owner.snapshot().records[0].outcome == "COMPLETE"
    asyncio.run(scenario())


def test_pid_owner_change_rejected_before_any_mutation(monkeypatch):
    with capture() as owner:
        with work_span("financial_window", "fake.window") as span:
            pid = capture_module.os.getpid()
            with monkeypatch.context() as patch:
                patch.setattr(capture_module.os, "getpid", lambda: pid + 1)
                for action in (current_capture, owner.snapshot,
                               lambda: span.bind_request(REQUEST)):
                    with pytest.raises(RuntimeError, match="PID/thread"):
                        action()
            assert owner.snapshot().records[0].request_contract is None


@pytest.mark.parametrize("target", ["_finish", "_close"])
def test_telemetry_finalize_failure_preserves_original_and_adds_sanitized_note(monkeypatch, target):
    failure = KeyboardInterrupt("execution secret")

    def broken(*args):
        raise ValueError("telemetry secret")

    cls = capture_module._Span if target == "_finish" else capture_module._Capture
    with monkeypatch.context() as patch:
        patch.setattr(cls, target, broken)
        with pytest.raises(KeyboardInterrupt) as raised:
            with capture() as owner:
                with work_span("strategy_evaluation", "fake.delegate"):
                    raise failure
        assert raised.value is failure
        assert failure.__notes__ == ["actual-work telemetry finalize failed: builtins.ValueError"]
        assert current_capture() is None
    assert "secret" not in json.dumps(owner.metadata())
    with capture("after") as later:
        with work_span("user_callback", "fake.callback"):
            pass
    assert later.snapshot().records[0].parent_id is None


def test_finalize_failure_without_execution_error_is_visible_and_context_resets(monkeypatch):
    def broken(*args):
        raise RuntimeError("telemetry failure")

    with monkeypatch.context() as patch:
        patch.setattr(capture_module._Span, "_finish", broken)
        with pytest.raises(RuntimeError, match="telemetry failure"):
            with capture():
                with work_span("user_callback", "fake.callback"):
                    pass
        assert current_capture() is None


@pytest.mark.parametrize("maximum", [True, False, 0, -1, 100_001, 1.0, None, []])
def test_capacity_rejects_noncanonical_limits(maximum):
    with pytest.raises(ValueError, match="maximum_records"):
        with capture_actual_work(run_id="run", producer_revision=REVISION,
                                 maximum_records=maximum):
            pytest.fail("invalid capacity admitted")
    with pytest.raises(ValueError, match="maximum_records"):
        capture_module.CaptureSnapshot("run", REVISION, (), maximum_records=maximum)


def test_capacity_error_precedes_delegation_and_retains_prefix():
    calls = []
    with capture_actual_work(run_id="run", producer_revision=REVISION,
                             maximum_records=1) as owner:
        with work_span("user_callback", "fake.first"):
            calls.append("first")
        with pytest.raises(capture_module.CaptureCapacityError, match="capacity"):
            with work_span("user_callback", "fake.overflow"):
                calls.append("overflow")
        assert len(owner.snapshot().records) == 1
    assert calls == ["first"]
    assert owner.metadata()["maximum_records"] == 1
    assert owner.snapshot().records[0].outcome == "COMPLETE"


def test_financial_phase_requires_identity_is_monotonic_and_prepare_only_is_legal():
    with capture() as owner:
        with work_span("financial_window", "fake.prepare_only"):
            pass
        with work_span("financial_window", "fake.window") as span:
            with pytest.raises(ValueError, match="bound request"):
                span.set_phase("execution")
            span.bind_request(REQUEST)
            span.set_phase("execution")
            with pytest.raises(ValueError, match="backwards"):
                span.set_phase("prepare")
            with pytest.raises(RuntimeError, match="rebinding"):
                span.bind_request(REQUEST)
            span.set_phase("measurement")
            with pytest.raises(ValueError, match="backwards"):
                span.set_phase("execution")
    assert owner.snapshot().records[0].request_contract is None
    assert owner.snapshot().records[0].outcome == "COMPLETE"


def test_unclosed_manual_span_is_partial_and_cannot_mutate_after_capture_exit():
    with capture() as owner:
        context = work_span("financial_window", "fake.unclosed")
        handle = context.__enter__()
    assert owner.snapshot().records[0].outcome == "PARTIAL"
    with pytest.raises(RuntimeError, match="closed"):
        handle.bind_request(REQUEST)
    with pytest.raises(RuntimeError, match="closed"):
        context.__exit__(None, None, None)
    assert owner.snapshot().records[0].outcome == "PARTIAL"
    assert current_capture() is None


@pytest.mark.parametrize("change", [
    {"id": True}, {"id": 0}, {"parent_id": 1}, {"parent_id": False},
    {"kind": "unknown"}, {"source": " bad"}, {"labels": []},
    {"labels": (("payload", []),)}, {"phase": "execution"},
    {"request_contract": REQUEST}, {"outcome": "unknown"},
    {"outcome": "FAILED"}, {"exception_type": "builtins.ValueError"},
    {"outcome": "CANCELLED", "exception_type": "secret message"},
    {"kind": "financial_window"},
    {"kind": "financial_window", "phase": "execution"},
    {"kind": "financial_window", "phase": "prepare", "request_contract": "B" * 64},
])
def test_exported_span_constructor_rejects_mutable_and_inconsistent_records(change):
    record = capture_module.CapturedSpan(1, None, "user_callback", "fake.callback", ())
    with pytest.raises(ValueError):
        replace(record, **change)


@pytest.mark.parametrize("change", [
    {"run_id": " bad"}, {"producer_revision": "A" * 64}, {"schema": "ledger"},
    {"records": []}, {"records": ({"id": 1},)},
    {"records": (capture_module.CapturedSpan(2, None, "user_callback", "fake", ()),)},
])
def test_exported_snapshot_constructor_validates_identity_schema_and_record_order(change):
    frozen = capture_module.CaptureSnapshot("run", REVISION, ())
    with pytest.raises(ValueError):
        replace(frozen, **change)


def test_snapshot_constructor_enforces_capacity_and_parent_precedence():
    first = capture_module.CapturedSpan(1, None, "user_callback", "fake", ())
    second = replace(first, id=2, parent_id=1)
    with pytest.raises(ValueError):
        capture_module.CaptureSnapshot("run", REVISION, (first, second), maximum_records=1)
    with pytest.raises(ValueError):
        capture_module.CaptureSnapshot("run", REVISION, (second, first))
    assert capture_module.CaptureSnapshot("run", REVISION, (first, second)).records[1] == second


def test_finalize_failure_also_closes_handle_while_retaining_partial_record(monkeypatch):
    def broken(*args):
        raise ValueError("telemetry secret")

    with capture() as owner:
        with monkeypatch.context() as patch:
            patch.setattr(capture_module._Span, "_finish", broken)
            with pytest.raises(KeyboardInterrupt):
                with work_span("financial_window", "fake.window") as span:
                    raise KeyboardInterrupt("execution secret")
        assert owner.snapshot().records[0].outcome == "PARTIAL"
        with pytest.raises(RuntimeError, match="closed"):
            span.bind_request(REQUEST)


def test_capture_close_failure_cannot_leave_a_manual_span_writable(monkeypatch):
    def broken(*args):
        raise RuntimeError("telemetry close failure")

    with monkeypatch.context() as patch:
        patch.setattr(capture_module._Capture, "_close", broken)
        with pytest.raises(RuntimeError, match="telemetry close failure"):
            with capture() as owner:
                context = work_span("financial_window", "fake.unclosed")
                handle = context.__enter__()
    assert current_capture() is None
    assert owner.snapshot().records[0].outcome == "PARTIAL"
    for action in (lambda: handle.bind_request(REQUEST),
                   lambda: handle.set_phase("execution")):
        with pytest.raises(RuntimeError, match="inactive"):
            action()
    with pytest.raises(RuntimeError, match="inactive"):
        context.__exit__(None, None, None)
    assert owner.snapshot().records[0].request_contract is None
