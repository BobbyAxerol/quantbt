"""Consumer preflight/ownership only, never a native financial certificate."""
from copy import deepcopy
from threading import RLock
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt import AccountConfig, OrderCommand, OrderSide, OrderType
from quantbt.backends import native_order_ambiguity_capture as capture
from quantbt.backends._native_event_rust import RustFullRunner, RustReactiveSessionAdapter
from quantbt.backends.native_event import NativeEventBackend, NativeEventConfig
from quantbt.backends.native_order_ambiguity import native_history_from_snapshot


def packet(*, empty=False):
    return {"header": dict(schema="quantbt.native_event.order_ambiguity.v1", version=1,
        population="ACCEPTED_NATIVE_ORDER_CREATIONS", identity_kind="native_creation_sequence",
        source_start_bar=2, source_end_bar=5, executed_end_bar=2, complete=False,
        capture_limit=8, record_count=0 if empty else 1),
        "integers": np.empty((0, 6), dtype=np.int64) if empty else
            np.array([[0, 9, 0, 1, 1, 2]], dtype=np.int64)}


def parsed():
    return native_history_from_snapshot(packet(), order_ids={0: "parent"}, capability=True)


def binding(**changes):
    values = dict(limit=8, aliases={0: "parent"}, start=2, end=5, committed_end=4)
    values.update(changes)
    return values


class Forbidden:
    def __getattribute__(self, name):
        raise AssertionError("disabled capture must not inspect its native owner: " + name)


def test_none_does_not_probe_owner_module_capabilities_or_snapshot():
    capture.require_native_capture(Forbidden(), Forbidden(), limit=None, typed=True)
    capture.configure_native_capture(Forbidden(), limit=None, start=None, end=None, total_bars=None)
    assert capture.capture_after_run(Forbidden(), limit=None, aliases=None, start=None, end=None) is None


def module():
    class Full:
        set_order_ambiguity_capture_v1 = lambda *args: None
        set_order_ambiguity_capture_window_v1 = lambda *args: None
        order_ambiguity_snapshot_v1 = lambda *args: None

    return SimpleNamespace(FullReactiveSessionCore=Full,
        NativeExecutionRequestCore=SimpleNamespace(with_order_ambiguity_capture_v1=lambda: None),
        NativeExecutionRunnerCore=SimpleNamespace(order_ambiguity_snapshot_v1=lambda: None))


@pytest.mark.parametrize("typed,windowed,flag", [
    (False, False, "native_event_order_ambiguity_history_v1"),
    (False, True, "native_event_order_ambiguity_window_v1"),
    (True, False, "native_event_typed_order_ambiguity_v1"),
])
@pytest.mark.parametrize("value", [None, False, 1, "true"])
def test_exact_route_capability_is_required(typed, windowed, flag, value):
    flags = dict.fromkeys(("native_event_order_ambiguity_history_v1",
        "native_event_order_ambiguity_window_v1", "native_event_typed_order_ambiguity_v1"), True)
    capture.require_native_capture(module(), flags, limit=8, typed=typed, windowed=windowed)
    flags[flag] = value
    with pytest.raises(NotImplementedError, match="exact route"):
        capture.require_native_capture(module(), flags, limit=8, typed=typed, windowed=windowed)


@pytest.mark.parametrize("flags", [None, (), False])
def test_malformed_capability_mapping_rejects(flags):
    with pytest.raises(NotImplementedError, match="exact route"):
        capture.require_native_capture(module(), flags, limit=8)


@pytest.mark.parametrize("typed,windowed,cls,method", [
    (False, False, "FullReactiveSessionCore", "set_order_ambiguity_capture_v1"),
    (False, True, "FullReactiveSessionCore", "set_order_ambiguity_capture_window_v1"),
    (False, False, "FullReactiveSessionCore", "order_ambiguity_snapshot_v1"),
    (True, False, "NativeExecutionRequestCore", "with_order_ambiguity_capture_v1"),
    (True, False, "NativeExecutionRunnerCore", "order_ambiguity_snapshot_v1"),
])
def test_exact_owner_methods_are_required(typed, windowed, cls, method):
    native = module()
    setattr(getattr(native, cls), method, None)
    flags = dict.fromkeys(("native_event_order_ambiguity_history_v1",
        "native_event_order_ambiguity_window_v1", "native_event_typed_order_ambiguity_v1"), True)
    with pytest.raises(NotImplementedError, match="owner methods"):
        capture.require_native_capture(native, flags, limit=8, typed=typed, windowed=windowed)


@pytest.mark.parametrize("start,end,total,expected", [(0, 5, 5, (8,)), (2, 5, 5, (8, 2, 5)), (0, 3, 5, (8, 0, 3))])
def test_full_and_window_setters_are_disjoint(start, end, total, expected):
    calls = []
    owner = SimpleNamespace(set_order_ambiguity_capture_v1=lambda *args: calls.append(args),
        set_order_ambiguity_capture_window_v1=lambda *args: calls.append(args))
    capture.configure_native_capture(owner, limit=8, start=start, end=end, total_bars=total)
    assert calls == [expected]


@pytest.mark.parametrize("start,end,total", [(True, 3, 5), (0, 3.0, 5), (0, 3, np.int64(5)),
    (-1, 3, 5), (2, 2, 5), (3, 2, 5), (0, 6, 5), (0, 0, 0)])
def test_bad_window_rejects_before_native_setter(start, end, total):
    with pytest.raises(ValueError, match="declared market window"):
        capture.configure_native_capture(Forbidden(), limit=8, start=start, end=end, total_bars=total)


@pytest.mark.parametrize("changes", [dict(limit=7), dict(aliases={0: "other"}), dict(aliases={}),
    dict(aliases=None), dict(start=1), dict(start=True), dict(end=6), dict(end=5.0),
    dict(committed_end=3), dict(committed_end=True), dict(committed_end=4.0), dict(committed_end=6)])
def test_owner_window_limit_id_and_committed_support_cannot_be_substituted(changes):
    with pytest.raises(ValueError):
        capture.validate_capture_binding(parsed(), **binding(**changes))


@pytest.mark.parametrize("empty", [False, True])
def test_requested_primary_snapshot_is_detached_and_not_inferred_from_fills(empty):
    raw = packet(empty=empty)
    calls = []
    owner = SimpleNamespace(order_ambiguity_snapshot_v1=lambda: calls.append("read") or raw)
    result = capture.capture_after_run(owner, **binding())
    frozen = deepcopy(result.metadata())
    raw["integers"][:] = -1
    raw["header"]["source_start_bar"] = 0
    assert calls == ["read"] and result.metadata() == frozen
    assert result.history.status == "AVAILABLE" and result.complete is False
    assert len(result.history.records) == (0 if empty else 1)


@pytest.mark.parametrize("bad", [None, {}, {"header": {}}, "wrong"])
def test_bad_requested_snapshot_retains_original_output_and_raw_before_raising(bad):
    output = object()
    owner = SimpleNamespace(order_ambiguity_snapshot_v1=lambda: bad)
    with pytest.raises(ValueError) as caught:
        capture.capture_after_run(owner, output=output, **binding())
    assert caught.value.quantbt_committed_native_output is output
    assert caught.value.quantbt_native_ambiguity_snapshot is bad
    assert caught.value.quantbt_native_ambiguity_owner is owner


def test_snapshot_getter_failure_preserves_original_exception_and_committed_output():
    original, output = RuntimeError("snapshot unavailable"), object()

    def fail():
        raise original

    with pytest.raises(RuntimeError) as caught:
        capture.capture_after_run(SimpleNamespace(order_ambiguity_snapshot_v1=fail), output=output, **binding())
    assert caught.value is original
    assert original.quantbt_committed_native_output is output
    assert original.quantbt_native_ambiguity_snapshot is None


@pytest.mark.parametrize("omitted", [False, True])
def test_requested_history_survives_all_retention_while_default_stays_unavailable(omitted):
    value = parsed()
    observed = capture.project_native_capture(value, aliases={0: "parent"}, start=2, end=5, omitted=omitted)
    assert observed == value.metadata()
    disabled = capture.project_native_capture(None, aliases={}, start=2, end=5, omitted=omitted)
    assert disabled["status"] == ("OMITTED_BY_RETENTION" if omitted else "UNAVAILABLE")
    assert disabled["records"] == ()


@pytest.mark.parametrize("method", ["run_tape_typed", "run_tape_score", "run_tape_compact", "run_tape_audit"])
def test_request_preflight_failure_clears_previous_cold_sidecar_without_running_account(method):
    runner = object.__new__(RustFullRunner)
    runner._run_lock = RLock()
    runner.order_ambiguity = parsed()
    runner.native_static_abi = "0.5" if method == "run_tape_typed" else "0.4_compat"

    def fail(*args, **kwargs):
        raise ValueError("request preflight")

    runner._typed_request = fail
    runner._tape_arrays = fail
    runner._new_session = lambda: pytest.fail("request preflight opened the account")
    with pytest.raises(ValueError, match="request preflight"):
        kwargs = {"profile": "score"} if method == "run_tape_typed" else {}
        getattr(runner, method)(object(), **kwargs)
    assert runner.order_ambiguity is None


def test_typed_abi_rejection_also_invalidates_old_sidecar(monkeypatch):
    pytest.importorskip("_quantbt_native")
    calendar = pd.date_range("2026-02-01T06:00Z", periods=4, freq="h")
    backend = NativeEventBackend(NativeEventConfig(
        account=AccountConfig(initial_capital=1000., leverage=10.),
        native_backend="rust", native_static_abi="0.4_compat", native_order_ambiguity_capture_limit=8,
    ))
    runner = backend.prepare_rust_batched_runner(calendar, {"A": pd.Series(100., index=calendar)})
    entry = OrderCommand(
        calendar[1], symbol="A", side=OrderSide.BUY, qty=1., order_id="entry", order_type=OrderType.MARKET,
    )
    tape = backend.compile_order_commands(calendar, (entry,), symbols=["A"])
    result = runner.run_tape_score(tape)
    previous = runner.order_ambiguity
    assert (result["fill_count"], result["final_equity"]) == (1, 1000.)
    assert previous.complete and [row.order_id for row in previous.history.records] == ["entry"]

    def unexpected(*args, **kwargs):
        pytest.fail("ABI preflight entered request or account work")

    with monkeypatch.context() as patch:
        patch.setattr(runner, "_typed_request", unexpected)
        patch.setattr(runner, "_new_session", unexpected)
        with pytest.raises(RuntimeError, match="requires native_static_abi"):
            runner.run_tape_typed(tape, profile="score")
    assert runner.order_ambiguity is None
    replay = runner.run_tape_score(tape)
    assert (replay["fill_count"], replay["final_equity"]) == (1, 1000.)
    assert runner.order_ambiguity == previous


def test_reactive_owner_reads_only_its_exact_committed_window(monkeypatch):
    session = object.__new__(RustReactiveSessionAdapter)
    session.closed = session.poisoned = False
    session.native_order_ambiguity_capture_limit = 8
    session._core = SimpleNamespace(order_ambiguity_snapshot_v1=packet)
    session.window = SimpleNamespace(start=2, end=5)
    session.processed_bar = 3
    session._id_values = ["parent"]
    session._ambiguity_last_committed_output = object()
    assert session.order_ambiguity_history() == parsed()
    session.processed_bar = 2
    with pytest.raises(ValueError, match="committed owner prefix") as caught:
        session.order_ambiguity_history()
    assert caught.value.quantbt_partial_owner is session
    session.chronology = object()
    session._chronology_last_batch = object()
    session._chronology_last_payload = object()
    with pytest.raises(ValueError, match="committed owner prefix") as caught:
        session.order_ambiguity_history()
    assert caught.value.quantbt_committed_native_output == dict(
        last_step=session._chronology_last_payload, last_batch=session._chronology_last_batch)
    assert caught.value.quantbt_partial_owner is session
    session.closed = True
    with pytest.raises(RuntimeError, match="live committed session"):
        session.order_ambiguity_history()


def test_scalar_compiled_route_rejects_fallback_before_market_or_account_work():
    backend = object.__new__(NativeEventBackend)
    backend.config = SimpleNamespace(native_order_ambiguity_capture_limit=8, audit_mode=None)
    backend._backend_selection = SimpleNamespace(resolved="python")
    with pytest.raises(NotImplementedError, match="primary full-contract Rust"):
        backend.run_compiled_tape_score(None, None, market_arrays=None)


@pytest.mark.parametrize("limit", [None, 8])
@pytest.mark.parametrize("scalar", [False, True])
def test_static_score_reducer_uses_session_declaration_without_self_or_backend(monkeypatch, limit, scalar):
    from tests.q12116.test_reactive_callback_window_projection import owner, PATHS
    from quantbt.backends.native_event import NativeEventScoreRequirements

    session = owner(2, 5)
    session.native_order_ambiguity_capture_limit = limit
    session.order_ambiguity_history = lambda: parsed() if limit is not None else pytest.fail("disabled history read")
    monkeypatch.setattr("quantbt.metrics.performance.compute_performance_metrics", lambda **kwargs: {})
    if scalar:
        for path in PATHS:
            setattr(session, path, None)
        session.online_score = SimpleNamespace(finish=lambda index: {}, last_equity=1000.,
            max_initial_margin=0., max_maintenance_margin=0.)
    result = NativeEventBackend._reactive_session_score_result(session=session,
        symbol_list=["A"], leverages=np.ones(1), requirements=NativeEventScoreRequirements(),
        trading_days=365, metadata={"source": "original"})
    assert result.metadata["source"] == "original"
    if limit is None:
        assert "native_order_ambiguity_capture_v1" not in result.metadata
        assert "order_ambiguity_history_v1" not in result.metadata
    else:
        assert result.metadata["native_order_ambiguity_capture_v1"] == {"limit": limit}
        assert result.metadata["order_ambiguity_history_v1"] == parsed().metadata()
