"""Cold exact bridge methods with explicit doubles, never native execution."""
import ast
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import functools
import hashlib
import importlib.machinery
import json
from pathlib import Path
import pickle
import sys
from threading import Thread
from types import ModuleType, SimpleNamespace as NS

import pytest

from quantbt.optimization.work_capture import capture_actual_work, CaptureCapacityError, _safe_note
from quantbt.optimization.financial_work_capture import NativeWorkBinding, financial_execution_work
from quantbt.backends._financial_callback import FinancialCallbackPolicy, dispatch_callback
from quantbt.backends.financial_order_adapter import RequestBoundOrders, require_feedback_delivery
from quantbt.contracts.compatibility import BoundaryHandshakeV1

ROOT = Path(__file__).resolve().parents[2]
SHA, REQUEST = "a" * 64, "b" * 64


def exact(path, names, namespace):
    tree = ast.parse((ROOT / path).read_bytes())
    nodes = [node for node in tree.body if getattr(node, "name", None) in names]
    assert {node.name for node in nodes} == set(names)
    namespace.setdefault("__name__", "_financial_work_cold_exact_method")
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(ROOT / path), "exec",
        flags=__import__("__future__").annotations.compiler_flag), namespace)
    return namespace


@pytest.fixture
def setup(tmp_path, monkeypatch):
    # A preloaded real extension is not the implementation of this unit double.
    monkeypatch.delitem(sys.modules, "_quantbt_native._quantbt_native", raising=False)
    path = tmp_path / ("_quantbt_native" + importlib.machinery.EXTENSION_SUFFIXES[0])
    path.write_bytes(b"literal cold fixture, not a native extension")
    binding = NativeWorkBinding(str(path), hashlib.sha256(path.read_bytes()).hexdigest(), "c" * 64, "d" * 64)
    class NativeSnapshot:
        def __init__(self, **changes):
            self.__dict__.update(schema_version=1, account_owner=1, account_generation=0,
                fill_definition="committed_nonzero_execution_fill_events_v1",
                command_definition="submitted_execution_commands_including_rejected_v1",
                scored_bar_definition="actually_executed_scoring_bars_v1",
                original_nonzero_fills=3, order_contract=True, submitted_commands=5,
                command_status="MEASURED", static_external_submissions=1,
                callback_submissions=4, typed_callback_submissions=2,
                algorithm_submissions=0, package_submissions=0, bar_controller_submissions=0,
                atomic_package_submissions=0, bar_controller_contract=False, scored_bars=None,
                scored_bars_status="NOT_APPLICABLE",
                scored_bars_reason="EVENT_ONLY_FINANCIAL_OWNER_HAS_NO_SCORING_BAR_POPULATION_V1",
                capture_complete=True)
            self.__dict__.update(changes)
    module = NS(__file__=str(path), __spec__=importlib.machinery.ModuleSpec("_quantbt_native", None, origin=str(path)),
        FINANCIAL_ACTUAL_WORK_SCHEMA_VERSION=1, FinancialActualWorkCore=NativeSnapshot,
        run_financial_account_v1=lambda request: NS(actual_work=NativeSnapshot()),
        q121_boundary_descriptor=lambda: vars(BoundaryHandshakeV1(required_capabilities=("financial_actual_work_v1",))))
    for name, method, function in (
        ("quantbt.metrics.financial_wfo", "financial_wfo_request_identity", lambda request: REQUEST),
        ("quantbt.core.financial_transport", "financial_component", lambda request: request)):
        shim = ModuleType(name)
        setattr(shim, method, function)
        monkeypatch.setitem(sys.modules, name, shim)
    return NS(path=path, binding=binding, module=module, Snapshot=NativeSnapshot,
        request=NS(), capture=lambda **kw: capture_actual_work(run_id="cold", producer_revision=SHA,
            native_work_binding=binding, **kw))


def test_compact_counts_are_detached_and_not_one_row_per_callback(setup):
    with setup.capture() as capture:
        with financial_execution_work(setup.request, setup.module, "feedback") as work:
            for _ in range(20_000):
                work.callback()
                work.call("submit", lambda: None)
            work.result(NS(actual_work=setup.Snapshot()))
    snapshot = capture.financial_snapshot()
    row = snapshot.records[0]
    assert len(snapshot.records) == 1 and capture.snapshot().records == ()
    assert row.user_callbacks == row.execution_crossings == 20_000
    assert dict(row.calls)["getter"] == 1 and row.capture_complete
    assert pickle.loads(pickle.dumps(snapshot)) == deepcopy(snapshot) == snapshot
    data = snapshot.metadata()
    json.dumps(data, allow_nan=False)
    data["records"][0]["native_work"]["account_owner"] = 999
    assert row.native_work.account_owner == 1
    with pytest.raises(FrozenInstanceError): row.user_callbacks = 9


@pytest.mark.parametrize("change", ["binary", "origin", "spec", "capability", "schema", "class", "reexport", "feedback_reexport"])
def test_invalid_native_identity_rejected_before_dispatch(setup, monkeypatch, change):
    entered = []
    if change == "binary": setup.path.write_bytes(b"changed")
    elif change == "origin": setup.module.__file__ = "/wrong.so"
    elif change == "spec": setup.module.__spec__.origin = "/wrong.so"
    elif change == "capability": setup.module.q121_boundary_descriptor = lambda: vars(BoundaryHandshakeV1())
    elif change == "schema": setup.module.FINANCIAL_ACTUAL_WORK_SCHEMA_VERSION = True
    elif change == "class": setup.module.FinancialActualWorkCore = object()
    elif change == "reexport":
        monkeypatch.setitem(sys.modules, "_quantbt_native._quantbt_native", NS(
            __file__=str(setup.path), __spec__=setup.module.__spec__, FinancialActualWorkCore=type("Wrong", (), {})))
    else:
        implementation = NS(**vars(setup.module))
        setup.module.NativeFeedbackSessionCore = object()
        monkeypatch.setitem(sys.modules, "_quantbt_native._quantbt_native", implementation)
    with pytest.raises((ValueError, TypeError)):
        with setup.capture():
            with financial_execution_work(setup.request, setup.module, "static"):
                entered.append(True)
    assert not entered


def test_module_identity_change_between_owners_rejected(setup):
    with setup.capture() as capture:
        with financial_execution_work(setup.request, setup.module, "static") as work:
            work.result(NS(actual_work=setup.Snapshot()))
        clone = NS(**vars(setup.module))
        with pytest.raises(ValueError, match="changed"):
            with financial_execution_work(setup.request, clone, "static"):
                pytest.fail("changed native module admitted")
    assert len(capture.financial_snapshot().records) == 1


def test_capacity_precedes_second_dispatch_and_zero_is_observed(setup):
    with setup.capture(maximum_records=1) as capture:
        with financial_execution_work(setup.request, setup.module, "static") as work:
            work.result(NS(actual_work=setup.Snapshot(original_nonzero_fills=0)))
        with pytest.raises(CaptureCapacityError):
            with financial_execution_work(setup.request, setup.module, "static"):
                pytest.fail("overflow account dispatched")
    row = capture.financial_snapshot().records[0]
    assert row.user_callbacks == 0 and row.native_work.original_nonzero_fills == 0


def test_failed_native_snapshot_retains_result_without_claiming_complete(setup):
    native = NS(actual_work=object())
    with setup.capture() as capture:
        with pytest.raises(TypeError) as raised:
            with financial_execution_work(setup.request, setup.module, "static") as work:
                work.call("batch", lambda: native)
                work.result(native)
    assert raised.value.quantbt_financial_partial is native
    row = capture.financial_snapshot().records[0]
    assert row.outcome == "FAILED" and not row.capture_complete and row.native_work is None
    assert row.execution_crossings == 1 and row.capture_error_type == "builtins.TypeError"


def test_failure_recovery_does_not_mask_original_or_retain_exception(setup):
    original = KeyboardInterrupt("not retained secret")
    def broken(): raise ValueError("not retained getter secret")
    with setup.capture() as capture:
        with pytest.raises(KeyboardInterrupt) as raised:
            with financial_execution_work(setup.request, setup.module, "feedback") as work:
                work.recover(NS(financial_actual_work_snapshot=broken), original)
                raise original
    row = capture.financial_snapshot().records[0]
    assert raised.value is original and row.outcome == "CANCELLED" and not row.capture_complete
    assert "secret" not in json.dumps(capture.financial_snapshot().metadata())


def test_static_exact_method_counts_actual_call_and_failed_partial(setup):
    method = exact("src/quantbt/core/financial_replay.py", {"run_financial_replay"},
        dict(__package__="quantbt.core", native_financial_module=lambda request: setup.module))["run_financial_replay"]
    failure = ValueError("literal static rejection")
    failure.quantbt_financial_partial = NS(actual_work=setup.Snapshot())
    def broken(request): raise failure
    with setup.capture() as capture:
        first = method(setup.request)
        setup.module.run_financial_account_v1 = broken
        with pytest.raises(ValueError) as raised: method(setup.request)
    rows = capture.financial_snapshot().records
    assert first.actual_work.original_nonzero_fills == 3 and raised.value is failure
    assert [row.outcome for row in rows] == ["COMPLETE", "FAILED"]
    assert all(row.execution_crossings == 1 and row.capture_complete for row in rows)


def feedback_method():
    return exact("src/quantbt/backends/financial_order_adapter.py", {"_feedback_execution"}, dict(
        dispatch_callback=dispatch_callback, _safe_note=_safe_note,
        functools=functools, require_feedback_delivery=require_feedback_delivery, RequestBoundOrders=RequestBoundOrders,
        FinancialOrderContext=lambda observation, maximum, **information: NS(received_at=observation.received_at,
            _finished_commands=lambda returned: tuple(returned or ()))))["_feedback_execution"]


class Owner:
    def __init__(self, setup, *, fail=None):
        self.setup, self.fail, self.trace = setup, fail, []
        self.times = iter((0, 10, 20, None))
    def advance_orders(self):
        self.trace.append("advance")
        value = next(self.times)
        return None if value is None else NS(received_at=value)
    def submit_orders(self, commands):
        self.trace.append("submit")
        if self.fail == "submit": raise ValueError("literal submit failure")
    def fail_order_callback(self): self.trace.append("fail")
    def financial_result(self):
        self.trace.append("result")
        if self.fail == "result": raise LookupError("literal result failure")
        return NS(actual_work=self.setup.Snapshot())
    def financial_actual_work_snapshot(self):
        self.trace.append("getter")
        return self.setup.Snapshot()
    def close(self):
        self.trace.append("close")
        if self.fail == "close": raise OSError("literal close failure")


def invoke_feedback(setup, owner, strategy, work):
    setup.module.NativeFeedbackSessionCore = NS(from_financial_request=lambda request: owner)
    return feedback_method()(setup.request, setup.module, strategy, strategy.on_order_event,
        NS(order_bundle=NS(profile=NS(maximum_commands_per_callback=8))), None, work)


def test_feedback_exact_method_counts_ffi_and_only_permitted_user_callbacks(setup):
    cls = exact("src/quantbt/backends/financial_wfo_runtime.py", {"_PermittedFinancialCallbacks"}, dict(
        FinancialCallbackPolicy=FinancialCallbackPolicy))["_PermittedFinancialCallbacks"]
    seen = []
    strategy = cls(NS(on_order_event=lambda context: seen.append(context.received_at)),
        (NS(first_action_at_ns=10, closing_at_ns=20),))
    owner = Owner(setup)
    with setup.capture() as capture:
        with financial_execution_work(setup.request, setup.module, "feedback") as work:
            native, legacy_calls = invoke_feedback(setup, owner, strategy, work)
    row = capture.financial_snapshot().records[0]
    assert seen == [10] and row.user_callbacks == 1 and legacy_calls == 3
    assert row.execution_crossings == 9 and dict(row.calls)["close"] == dict(row.calls)["getter"] == 1
    assert row.native_work.original_nonzero_fills == native.actual_work.original_nonzero_fills == 3
    assert owner.trace[-2:] == ["result", "close"]


@pytest.mark.parametrize("fail", ["callback", "submit", "result", "close"])
def test_feedback_failure_captures_before_close_and_preserves_errors(setup, fail):
    original = KeyboardInterrupt("literal callback cancellation")
    def callback(context):
        if fail == "callback": raise original
        return ()
    owner = Owner(setup, fail=fail)
    with setup.capture() as capture:
        with pytest.raises((KeyboardInterrupt, ValueError, LookupError, OSError)) as raised:
            with financial_execution_work(setup.request, setup.module, "feedback") as work:
                invoke_feedback(setup, owner, NS(on_order_event=callback), work)
    row = capture.financial_snapshot().records[0]
    assert row.capture_complete is (fail != "close") and owner.trace[-1] == "close"
    assert row.outcome == ("CANCELLED" if fail == "callback" else "FAILED")
    if fail == "callback": assert raised.value is original
    if fail != "close": assert owner.trace[-2] == "getter"
    else: assert row.cleanup_error_type == "builtins.OSError"


def test_cleanup_error_does_not_mask_callback_error(setup):
    original = RuntimeError("original callback")
    def callback(context): raise original
    owner = Owner(setup, fail="close")
    with setup.capture():
        with pytest.raises(RuntimeError) as raised:
            with financial_execution_work(setup.request, setup.module, "feedback") as work:
                invoke_feedback(setup, owner, NS(on_order_event=callback), work)
    assert raised.value is original and any("cleanup" in note for note in original.__notes__)


@pytest.mark.parametrize("failure", ["result", "close", "getter", "partial"])
def test_malformed_exception_notes_cannot_mask_original(setup, failure):
    original = RuntimeError("literal original")
    original.__notes__ = "malformed notes from user exception"
    def broken(*args): raise ValueError("literal auxiliary failure")
    def callback(context): raise original
    with setup.capture() as capture:
        with pytest.raises(RuntimeError) as raised:
            with financial_execution_work(setup.request, setup.module, "feedback") as work:
                if failure == "getter":
                    work.recover(NS(financial_actual_work_snapshot=broken), original)
                    raise original
                if failure == "partial":
                    original.quantbt_financial_partial = NS(actual_work=object())
                    work.partial(original)
                    raise original
                invoke_feedback(setup, Owner(setup, fail=failure), NS(on_order_event=callback), work)
    assert raised.value is original
    assert capture.financial_snapshot().records[0].outcome == "FAILED"


def test_owner_thread_and_closed_handle_cannot_add_work(setup):
    errors = []
    with setup.capture() as capture:
        with financial_execution_work(setup.request, setup.module, "feedback") as work:
            def foreign():
                try: work.callback()
                except RuntimeError as error: errors.append(type(error).__name__)
            thread = Thread(target=foreign); thread.start(); thread.join()
            work.result(NS(actual_work=setup.Snapshot()))
        with pytest.raises(RuntimeError, match="closed"): work.callback()
    assert errors == ["RuntimeError"] and capture.financial_snapshot().records[0].user_callbacks == 0


def test_disabled_capture_does_not_require_binding_or_touch_native_getter(setup):
    with financial_execution_work(setup.request, object(), "static") as work:
        assert work is None
    with capture_actual_work(run_id="source_only", producer_revision=SHA) as capture:
        with financial_execution_work(setup.request, object(), "feedback") as work:
            assert work is None
    assert capture.financial_snapshot() is None


def test_binary_drift_at_close_marks_identity_invalid_and_keeps_original(setup):
    original = RuntimeError("literal financial error")
    with pytest.raises(RuntimeError) as raised:
        with setup.capture() as capture:
            with financial_execution_work(setup.request, setup.module, "static") as work:
                work.result(NS(actual_work=setup.Snapshot()))
            setup.path.write_bytes(b"changed after execution")
            raise original
    assert raised.value is original
    snapshot = capture.financial_snapshot()
    assert snapshot.identity_status == "INVALID" and snapshot.identity_error_type == "builtins.ValueError"
    assert snapshot.records[0].capture_complete
    assert any("telemetry finalize" in note for note in original.__notes__)


def test_constructor_failure_is_retained_with_unavailable_owner_work(setup):
    def broken(request): raise ValueError("literal constructor failure")
    setup.module.NativeFeedbackSessionCore = NS(from_financial_request=broken)
    with setup.capture() as capture:
        with pytest.raises(ValueError):
            with financial_execution_work(setup.request, setup.module, "feedback") as work:
                feedback_method()(setup.request, setup.module, NS(), lambda context: (), NS(), None, work)
    row = capture.financial_snapshot().records[0]
    assert row.outcome == "FAILED" and row.execution_crossings == 1 and not row.capture_complete
    assert row.native_work is None and row.user_callbacks == 0 and dict(row.calls)["close"] == 0


@pytest.mark.parametrize("change", [dict(user_callbacks=True), dict(calls=[]), dict(native_work={}),
    dict(outcome="FAILED"), dict(exception_type="not a type"), dict(invocation=0), dict(route="unknown")])
def test_record_constructor_rejects_mutable_or_inconsistent_evidence(setup, change):
    with setup.capture() as capture:
        with financial_execution_work(setup.request, setup.module, "static") as work:
            work.result(NS(actual_work=setup.Snapshot()))
    with pytest.raises((TypeError, ValueError)):
        replace(capture.financial_snapshot().records[0], **change)
