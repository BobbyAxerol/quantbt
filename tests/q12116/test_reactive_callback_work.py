"""Cold callback-source witnesses, never a native or financial execution."""

from __future__ import annotations

import ast
import builtins
from contextlib import contextmanager, nullcontext
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest


ROOT = Path(__file__).resolve().parents[2]
REVISION = "a" * 64
MODES = ("compatibility", "numeric", "legacy")


@pytest.fixture
def cold(monkeypatch):
    package = "_q12116_reactive_callback_cold"
    real_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert name.split(".")[0] not in {
            "quantbt", "_quantbt_native", "numba", "optuna",
        }, f"unexpected eager/native import: {name}"
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)

    def module(suffix, **values):
        name = package + suffix
        result = ModuleType(name)
        result.__dict__.update(values)
        monkeypatch.setitem(sys.modules, name, result)
        return result

    def load(suffix, path):
        spec = importlib.util.spec_from_file_location(package + suffix, ROOT / path)
        result = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, result)
        spec.loader.exec_module(result)
        return result

    for suffix in ("", ".core", ".strategies", ".optimization", ".backends"):
        module(suffix, __path__=[])

    class CallbackError(RuntimeError):
        def __init__(self, callback, bar_index, timestamp, original, *, strategy_id=None):
            self.callback = callback
            self.bar_index = bar_index
            self.timestamp = timestamp
            self.original = original
            self.strategy_id = strategy_id
            super().__init__(str(original))

    class Writer:
        def __init__(self, *args):
            self.rows = []
            self.reset_count = self.finish_count = 0
            self.reset_error = self.finish_error = None
            self.before_reset = lambda: None
            self.growth_count = self.high_water_mark = 0

        def reset(self):
            self.before_reset()
            self.reset_count += 1
            if self.reset_error is not None:
                raise self.reset_error
            self.rows.clear()

        def finish(self):
            self.finish_count += 1
            if self.finish_error is not None:
                raise self.finish_error
            return tuple(self.rows)

    class View:
        def __init__(self, session, bar, requirements, generation):
            session.before_context()
            if session.context_error is not None:
                raise session.context_error
            self.bar_index = bar
            self.timestamp = session.idx[bar]
            self.generation = generation
            self.invalidated = False
            session.views.append(self)

        def invalidate(self):
            self.invalidated = True

    module(".core.reactive", NativeEventStrategyError=CallbackError)
    module(".strategies.commands", CommandBatchView=tuple, CommandWriter=Writer)
    module(".strategies.context", StrategyContextView=View)
    for name in ("schema", "fill_group_policy", "owned_protection", "orders"):
        load(f".core.{name}", f"src/quantbt/core/{name}.py")
    requirements = load(".strategies.requirements", "src/quantbt/strategies/requirements.py")
    capture = load(".optimization.work_capture", "src/quantbt/optimization/work_capture.py")
    driver = load(".strategies.driver", "src/quantbt/strategies/driver.py")

    path = ROOT / "src/quantbt/backends/native_event.py"
    tree = ast.parse(path.read_bytes())
    backend = next(node for node in tree.body
                   if isinstance(node, ast.ClassDef) and node.name == "NativeEventBackend")
    helper = next(node for node in backend.body
                  if isinstance(node, ast.FunctionDef) and node.name == "_call_strategy_callback")
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    selected = ast.fix_missing_locations(ast.Module(body=[future, helper], type_ignores=[]))
    namespace = dict(__name__=package + ".backends.exact_helper",
                     __package__=package + ".backends", NativeEventStrategyError=CallbackError)
    exec(compile(selected, str(path), "exec"), namespace)
    return NS(Adapter=driver.PreparedStrategyAdapter, driver=driver, requirements=requirements,
              capture=capture, Error=CallbackError,
              legacy=namespace["_call_strategy_callback"].__func__)


class Session:
    def __init__(self):
        self.idx = ("timestamp-0", "timestamp-1")
        self.generation = 0
        self.poisoned = False
        self.context_error = None
        self.context_calls = []
        self.views = []
        self.before_context = lambda: None
        self.contexts = tuple(NS(bar_index=bar, timestamp=timestamp)
                              for bar, timestamp in enumerate(self.idx))

    def context(self, bar):
        self.before_context()
        self.context_calls.append(bar)
        if self.context_error is not None:
            raise self.context_error
        return self.contexts[bar]


def adapter(cold, mode, strategy, *, schedule=None):
    if mode == "numeric" or schedule is not None:
        strategy.quantbt_requirements = cold.requirements.StrategyContextRequirements(
            context_mode=mode, market=(), callback=schedule or cold.requirements.CallbackSchedule())
    return cold.Adapter.prepare(strategy)


def scope(cold, enabled):
    return (cold.capture.capture_actual_work(run_id="reactive", producer_revision=REVISION)
            if enabled else nullcontext(None))


def records(capture):
    return () if capture is None else capture.snapshot().records


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("raises", [False, True])
def test_actual_dispatch_success_and_raise_preserve_commands_and_errors(cold, mode, enabled, raises):
    session = Session()
    commands = (object(), object())
    calls = []
    failure = LookupError("private callback details")
    owner = None

    def callback(context, *writers):
        calls.append(context)
        if owner is not None:
            assert owner.callback_count == 1
        if enabled:
            row = capture.snapshot().records[-1]
            assert row.kind == "user_callback" and row.outcome == "PARTIAL"
            assert row.parent_id is None
        if writers:
            assert writers == (owner.writer,) and owner.writer.reset_count == 1
            owner.writer.rows.extend(commands)
        if raises:
            raise failure
        return None if writers else iter(commands)

    strategy = NS(on_bar_close=callback)
    if mode != "legacy":
        owner = adapter(cold, mode, strategy)
    with scope(cold, enabled) as capture:
        def no_dispatch_yet():
            assert records(capture) == ()
            assert owner.callback_count == 0

        if owner is not None:
            owner.writer.before_reset = no_dispatch_yet
            session.before_context = no_dispatch_yet

        invoke = (lambda: cold.legacy(strategy, "on_bar_close", session.contexts[1])) if owner is None else (
            lambda: owner.call(session, "on_bar_close", 1))
        if raises:
            with pytest.raises(cold.Error) as raised:
                invoke()
            assert raised.value.original is raised.value.__cause__ is failure
            assert (raised.value.callback, raised.value.bar_index, raised.value.timestamp) == (
                "on_bar_close", 1, "timestamp-1")
            assert raised.value.strategy_id == (None if owner is None else owner.strategy_id)
        else:
            actual = invoke()
            assert actual == commands
            assert all(actual[index] is command for index, command in enumerate(commands))
    assert len(calls) == 1
    if owner is not None:
        assert owner.callback_count == 1 and session.poisoned is raises
        if raises:
            assert owner.callback_ns == 0
        assert owner.legacy_command_objects == (2 if mode == "compatibility" and not raises else 0)
        assert owner.writer_command_rows == (2 if mode == "numeric" and not raises else 0)
    if mode == "numeric":
        assert calls[0] is session.views[0] and session.views[0].invalidated
        assert owner.writer.finish_count == (0 if raises else 1)
    else:
        assert calls == [session.contexts[1]]
    rows = records(capture)
    assert len(rows) == int(enabled)
    if enabled:
        row = rows[0]
        assert row.source == ("NativeEventBackend._call_strategy_callback" if mode == "legacy"
                              else "PreparedStrategyAdapter.call")
        assert dict(row.labels) == ({"callback": "on_bar_close"} if mode == "legacy" else
                                    {"callback": "on_bar_close", "context_mode": mode})
        assert row.outcome == ("FAILED" if raises else "COMPLETE")
        assert row.exception_type == ("builtins.LookupError" if raises else None)
        assert "private callback details" not in str(capture.metadata())


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("enabled", [False, True])
def test_missing_callback_never_projects_or_dispatches(cold, mode, enabled):
    session = Session()
    session.context_error = AssertionError("missing callback must not construct context")
    strategy = NS()
    owner = None if mode == "legacy" else adapter(cold, mode, strategy)
    with scope(cold, enabled) as capture:
        actual = (cold.legacy(strategy, "on_bar_close", object()) if owner is None
                  else owner.call(session, "on_bar_close", 1))
    assert actual == () and records(capture) == ()
    assert session.context_calls == session.views == []
    if owner is not None:
        assert owner.callback_count == owner.writer.reset_count == 0


@pytest.mark.parametrize("mode", ["compatibility", "numeric"])
@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("callback_allowed", [None, False])
def test_suppressed_callback_does_not_even_lookup_user_function(cold, mode, enabled, callback_allowed):
    class Strategy:
        @property
        def on_bar_close(self):
            raise AssertionError("suppressed callback lookup")

    schedule = cold.requirements.CallbackSchedule(every_n_bars=None, on_fill=False,
                                                  on_order_event=False, on_liquidation=False)
    owner = adapter(cold, mode, Strategy(), schedule=schedule)
    session = Session()
    with scope(cold, enabled) as capture:
        assert owner.call(session, "on_bar_close", 1, callback_allowed=callback_allowed) == ()
    assert owner.callback_count == owner.callback_dynamic_lookup_count == owner.writer.reset_count == 0
    assert owner.skipped_callback_count == 1 and records(capture) == ()
    assert session.context_calls == session.views == []


@pytest.mark.parametrize("failure_at", ["compatibility_context", "numeric_context", "writer_reset"])
@pytest.mark.parametrize("enabled", [False, True])
def test_pre_dispatch_context_and_writer_failure_never_count_or_span(cold, failure_at, enabled):
    mode = "compatibility" if failure_at == "compatibility_context" else "numeric"
    owner = adapter(cold, mode, NS(on_bar_close=lambda *args: pytest.fail("must not dispatch")))
    session = Session()
    failure = ValueError("literal preparation failure")
    if failure_at == "writer_reset":
        owner.writer.reset_error = failure
    else:
        session.context_error = failure
    with scope(cold, enabled) as capture:
        with pytest.raises(ValueError) as raised:
            owner.call(session, "on_bar_close", 1)
    assert raised.value is failure
    assert owner.callback_count == owner.writer.finish_count == 0
    assert records(capture) == () and not session.poisoned


@pytest.mark.parametrize("enabled", [False, True])
def test_writer_constructor_failure_is_not_dispatch(cold, monkeypatch, enabled):
    failure = ValueError("literal writer constructor failure")

    def fail(*args):
        raise failure

    monkeypatch.setattr(cold.driver, "CommandWriter", fail)
    with scope(cold, enabled) as capture:
        with pytest.raises(ValueError) as raised:
            cold.Adapter.prepare(NS(on_bar_close=lambda *args: pytest.fail("must not dispatch")))
    assert raised.value is failure and records(capture) == ()


@pytest.mark.parametrize("failure_at", ["return_contract", "writer_finish"])
@pytest.mark.parametrize("enabled", [False, True])
def test_post_dispatch_numeric_failure_keeps_successful_source_span(cold, failure_at, enabled):
    owner = adapter(cold, "numeric", NS(on_bar_close=lambda *args: 1 if failure_at == "return_contract" else None))
    session = Session()
    failure = ValueError("literal writer finish failure")
    if failure_at == "writer_finish":
        owner.writer.finish_error = failure
    with scope(cold, enabled) as capture:
        with pytest.raises(cold.Error) as raised:
            owner.call(session, "on_bar_close", 1)
    if failure_at == "return_contract":
        assert isinstance(raised.value.original, TypeError)
    else:
        assert raised.value.original is failure
    assert owner.callback_count == 1 and session.poisoned and session.views[0].invalidated
    assert owner.writer_command_rows == 0
    assert all(row.outcome == "COMPLETE" for row in records(capture))
    assert len(records(capture)) == int(enabled)


@pytest.mark.parametrize("mode", ["compatibility", "legacy"])
@pytest.mark.parametrize("enabled", [False, True])
def test_return_iteration_failure_remains_outside_callback_wrapping(cold, mode, enabled):
    failure = ValueError("literal returned iterator failure")

    def commands():
        raise failure
        yield  # The historical contract materializes the iterator after dispatch.

    strategy = NS(on_bar_close=lambda context: commands())
    session = Session()
    owner = None if mode == "legacy" else adapter(cold, mode, strategy)
    with scope(cold, enabled) as capture:
        with pytest.raises(ValueError) as raised:
            if owner is None:
                cold.legacy(strategy, "on_bar_close", session.contexts[1])
            else:
                owner.call(session, "on_bar_close", 1)
    assert raised.value is failure and not session.poisoned
    assert len(records(capture)) == int(enabled)
    assert all(row.outcome == "COMPLETE" for row in records(capture))
    if owner is not None:
        assert owner.callback_count == 1 and owner.legacy_command_objects == 0


@pytest.mark.parametrize("enabled", [False, True])
def test_raising_numeric_callback_never_finishes_staged_commands(cold, enabled):
    staged, accepted = object(), object()
    failure = LookupError("literal staged callback failure")

    def callback(context, writer):
        writer.rows.append(staged if context.bar_index == 0 else accepted)
        if context.bar_index == 0:
            raise failure

    owner = adapter(cold, "numeric", NS(on_bar_close=callback))
    with scope(cold, enabled) as capture:
        failed_session = Session()
        with pytest.raises(cold.Error) as raised:
            owner.call(failed_session, "on_bar_close", 0)
        assert raised.value.original is failure
        assert owner.writer.finish_count == owner.writer_command_rows == 0
        assert failed_session.poisoned and failed_session.views[0].invalidated
        fresh_session = Session()
        assert owner.call(fresh_session, "on_bar_close", 1) == (accepted,)
    assert owner.callback_count == owner.writer.reset_count == 2
    assert owner.writer.finish_count == owner.writer_command_rows == 1
    assert owner.writer.rows == [accepted] and fresh_session.views[0].invalidated
    assert [row.outcome for row in records(capture)] == (["FAILED", "COMPLETE"] if enabled else [])


@pytest.mark.parametrize("mode", ["compatibility", "numeric"])
def test_nested_callbacks_have_literal_parentage_and_restore_enclosing_scope(cold, mode):
    session = Session()
    command = object()
    inner = NS(on_bar_close=lambda context: (command,))

    def callback(context, *writers):
        actual = cold.legacy(inner, "on_bar_close", session.contexts[1])
        if writers:
            writers[0].rows.extend(actual)
            return None
        return actual

    owner = adapter(cold, mode, NS(on_bar_close=callback))
    with scope(cold, True) as capture:
        with cold.capture.work_span("strategy_evaluation", "cold.reactive_parent"):
            assert owner.call(session, "on_bar_close", 1) == (command,)
            assert cold.legacy(inner, "on_bar_close", session.contexts[1]) == (command,)
        assert cold.legacy(inner, "on_bar_close", session.contexts[1]) == (command,)
    rows = records(capture)
    assert [row.id for row in rows] == [1, 2, 3, 4, 5]
    assert [row.parent_id for row in rows] == [None, 1, 2, 1, None]
    assert [row.kind for row in rows] == ["strategy_evaluation", *["user_callback"] * 4]
    assert all(row.outcome == "COMPLETE" and row.request_contract is None for row in rows)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("enabled", [False, True])
def test_lifecycle_order_retained_context_and_none_returns_are_unchanged(cold, mode, enabled):
    calls = []
    command = object()
    session = Session()

    def callback(name):
        def invoke(context, *writers):
            calls.append((name, context))
            if name == "on_bar_close":
                if writers:
                    writers[0].rows.append(command)
                else:
                    return [command]
            return None
        return invoke

    strategy = NS(**{name: callback(name) for name in ("initialize", "on_bar_close", "finalize")})
    owner = None if mode == "legacy" else adapter(cold, mode, strategy)
    with scope(cold, enabled) as capture:
        outputs = []
        for name, bar in (("initialize", 0), ("on_bar_close", 0), ("on_bar_close", 1), ("finalize", 1)):
            if owner is None:
                outputs.append(cold.legacy(strategy, name, session.contexts[bar]))
            else:
                retained = session.contexts[1] if name == "finalize" else None
                outputs.append(owner.call(session, name, bar, context=retained))
    assert outputs == [(), (command,), (command,), ()]
    assert [name for name, context in calls] == ["initialize", "on_bar_close", "on_bar_close", "finalize"]
    if mode == "numeric":
        assert len(session.views) == 4 and all(view.invalidated for view in session.views)
    else:
        assert calls[-1][1] is calls[-2][1] is session.contexts[1]
    if owner is not None:
        assert owner.callback_count == 4
        assert owner.callback_binding_mode == "dynamic_compatibility_v1"
        assert owner.requirements.context_mode == mode
    if mode == "compatibility":
        assert session.context_calls == [0, 0, 1]
    assert len(records(capture)) == (4 if enabled else 0)


@pytest.mark.parametrize("pinned", [False, True])
@pytest.mark.parametrize("enabled", [False, True])
def test_dynamic_and_pinned_binding_keep_existing_callback_selection(cold, pinned, enabled):
    calls = []
    first, second = object(), object()
    strategy = NS(quantbt_reactive_callback_binding_v1=pinned)

    def original(context):
        calls.append("original")
        strategy.on_bar_close = lambda context: calls.append("replacement") or (second,)
        return (first,)

    strategy.on_bar_close = original
    owner = cold.Adapter.prepare(strategy)
    with scope(cold, enabled) as capture:
        assert owner.call(Session(), "on_bar_close", 0) == (first,)
        assert owner.call(Session(), "on_bar_close", 1) == ((first,) if pinned else (second,))
    assert calls == ["original", "original" if pinned else "replacement"]
    assert owner.callback_count == 2 and len(records(capture)) == (2 if enabled else 0)


@pytest.mark.parametrize("mode", MODES)
def test_disabled_dispatch_never_constructs_a_work_span(cold, monkeypatch, mode):
    def forbidden(*args, **kwargs):
        pytest.fail("capture-off callback must dispatch directly")

    monkeypatch.setattr(cold.capture, "work_span", forbidden)
    calls = []
    strategy = NS(on_bar_close=lambda *args: calls.append(args))
    session = Session()
    if mode == "legacy":
        assert cold.legacy(strategy, "on_bar_close", session.contexts[1]) == ()
    else:
        owner = adapter(cold, mode, strategy)
        assert owner.call(session, "on_bar_close", 1) == ()
        assert owner.callback_count == 1
    assert len(calls) == 1 and cold.capture.current_capture() is None


@pytest.mark.parametrize("mode", ["compatibility", "numeric"])
@pytest.mark.parametrize("enabled", [False, True])
def test_callback_timer_excludes_span_entry_and_finalization(cold, monkeypatch, mode, enabled):
    clock = [0]
    real_span = cold.capture.work_span

    @contextmanager
    def expensive_span(*args, **kwargs):
        clock[0] += 1_000
        with real_span(*args, **kwargs):
            yield
        clock[0] += 1_000

    def callback(*args):
        clock[0] += 7

    monkeypatch.setattr(cold.capture, "work_span", expensive_span)
    monkeypatch.setattr(cold.driver, "perf_counter_ns", lambda: clock[0])
    owner = adapter(cold, mode, NS(on_bar_close=callback))
    with scope(cold, enabled) as capture:
        assert owner.call(Session(), "on_bar_close", 1) == ()
    assert owner.callback_ns == 7 and owner.callback_count == 1
    assert clock[0] == (2_007 if enabled else 7)
    assert len(records(capture)) == int(enabled)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("enabled", [False, True])
def test_existing_strategy_error_keeps_original_wrapping_policy(cold, mode, enabled):
    failure = cold.Error("initialize", 0, "timestamp-0", ValueError("literal prior error"))

    def callback(*args):
        raise failure

    strategy = NS(on_bar_close=callback)
    session = Session()
    owner = None if mode == "legacy" else adapter(cold, mode, strategy)
    with scope(cold, enabled) as capture:
        with pytest.raises(cold.Error) as raised:
            if owner is None:
                cold.legacy(strategy, "on_bar_close", session.contexts[1])
            else:
                owner.call(session, "on_bar_close", 1)
    if mode == "numeric":
        assert raised.value is failure and session.views[0].invalidated
    else:
        assert raised.value is not failure
        assert raised.value.original is raised.value.__cause__ is failure
    if owner is not None:
        assert owner.callback_count == 1 and session.poisoned
    assert len(records(capture)) == int(enabled)
    assert all(row.outcome == "FAILED" for row in records(capture))
