"""Source-only actor and mocked runtime controls; no SDK/native/account execution."""
from contextlib import nullcontext
from dataclasses import dataclass
import gc
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import weakref

import pytest


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "_quantbt_financial_wfo_actor_ownership_test"


class Actor:
    def on_order_event(self, context):
        raise AssertionError("ownership tests must not dispatch callbacks")


class SlottedActor:
    __slots__ = ()

    def on_order_event(self, context):
        raise AssertionError("ownership tests must not dispatch callbacks")


class ExecutionBoundaryReached(Exception):
    pass


def load_source(monkeypatch, name, relative_path):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def ownership(monkeypatch):
    return load_source(monkeypatch, PACKAGE + ".backends._financial_wfo_ownership",
        "src/quantbt/backends/_financial_wfo_ownership.py")


def test_two_fresh_actors_are_claimed_by_identity(ownership):
    first, second = Actor(), Actor()
    assert ownership.claim_financial_wfo_actor(first) is None
    assert ownership.claim_financial_wfo_actor(second) is None
    assert ownership._LIVE_ACTORS[id(first)] is first
    assert ownership._LIVE_ACTORS[id(second)] is second


def test_live_actor_cannot_be_claimed_twice(ownership):
    actor = Actor()
    ownership.claim_financial_wfo_actor(actor)
    with pytest.raises(ValueError, match="reused a live callback actor"):
        ownership.claim_financial_wfo_actor(actor)
    assert ownership._LIVE_ACTORS[id(actor)] is actor


def test_equal_but_different_instances_do_not_share_ownership(ownership):
    class EqualActor(Actor):
        def __eq__(self, other):
            return isinstance(other, EqualActor)

        __hash__ = None

    first, second = EqualActor(), EqualActor()
    assert first == second and first is not second
    ownership.claim_financial_wfo_actor(first)
    ownership.claim_financial_wfo_actor(second)
    assert len(ownership._LIVE_ACTORS) == 2


def test_dead_actor_is_not_retained_and_fresh_actor_is_admitted(ownership):
    actor = Actor()
    identity, reference = id(actor), weakref.ref(actor)
    ownership.claim_financial_wfo_actor(actor)
    del actor
    gc.collect()
    assert reference() is None
    assert identity not in ownership._LIVE_ACTORS
    assert len(ownership._LIVE_ACTORS) == 0
    fresh = Actor()
    ownership.claim_financial_wfo_actor(fresh)
    assert ownership._LIVE_ACTORS[id(fresh)] is fresh


def test_nonweak_actor_has_explicit_unsupported_ownership_error(ownership):
    actor = SlottedActor()
    with pytest.raises(TypeError, match="ownership unsupported: actor must support weak references"):
        ownership.claim_financial_wfo_actor(actor)
    assert not ownership._LIVE_ACTORS


def test_slot_only_actor_with_weakref_slot_is_supported(ownership):
    class WeakSlottedActor:
        __slots__ = ("__weakref__",)

        def on_order_event(self, context):
            raise AssertionError("ownership tests must not dispatch callbacks")

    actor = WeakSlottedActor()
    ownership.claim_financial_wfo_actor(actor)
    assert weakref.ref(actor)() is actor
    assert ownership._LIVE_ACTORS[id(actor)] is actor


@pytest.mark.parametrize("make_actor", [
    lambda: None,
    object,
    lambda: SimpleNamespace(on_order_event=None),
    lambda: SimpleNamespace(on_order_event=7),
])
def test_missing_or_noncallable_callback_is_rejected(ownership, make_actor):
    with pytest.raises(TypeError, match="must implement on_order_event"):
        ownership.claim_financial_wfo_actor(make_actor())
    assert not ownership._LIVE_ACTORS


@pytest.fixture
def runtime(ownership, monkeypatch):
    def module(suffix, **values):
        result = ModuleType(PACKAGE + suffix)
        result.__dict__.update(values)
        monkeypatch.setitem(sys.modules, result.__name__, result)
        return result

    def forbidden(*args, **kwargs):
        raise AssertionError("SDK/native/account/measurement execution is forbidden")

    for suffix in ("", ".backends", ".core", ".metrics", ".optimization"):
        module(suffix, __path__=[])
    module(".core.financial_transport", financial_component=lambda value: value)
    module(".core.financial_wfo_economics", financial_wfo_economics_identity=forbidden)
    module(".metrics.financial_wfo", FinancialWfoScore=object,
        score_financial_wfo=forbidden)
    module(".metrics.work_capture", observe_metric_call=lambda **kwargs: lambda value: value)
    module(".optimization.work_capture", current_capture=lambda: None,
        work_span=lambda *args, **kwargs: nullcontext(None))
    module(".optimization.work_lineage", account_scope=lambda *args: nullcontext(None))
    module(".optimization.reactive_result_report_work",
        observe_original_result_report=lambda value: value,
        register_financial_result=forbidden, transfer_financial_result=forbidden)

    @dataclass(frozen=True, slots=True)
    class Result:
        native: object
        metadata: object
        observation_history: object

    module(".backends.financial_replay_adapter", NativeFinancialReplayResult=Result)
    module(".backends.financial_wfo_adapter", execute_financial_wfo_account=forbidden)
    module(".backends._financial_callback", FinancialCallbackPolicy=type("CallbackPolicy", (), {}))
    endpoints, calls, wrapped, factory_calls = [], [], [], []

    def endpoint(config):
        token = object()
        endpoints.append((config, token))
        return token

    module(".endpoint", QuantBTEndpoint=endpoint)
    actual = load_source(monkeypatch, PACKAGE + ".backends.financial_wfo_runtime",
        "src/quantbt/backends/financial_wfo_runtime.py")
    original_wrapper = actual._PermittedFinancialCallbacks

    def wrap(actor, periods):
        wrapped.append(actor)
        return original_wrapper(actor, periods)

    def stop_before_execution(endpoint, request, *, strategy):
        calls.append((endpoint, request, strategy))
        raise ExecutionBoundaryReached

    monkeypatch.setattr(actual, "_PermittedFinancialCallbacks", wrap)
    monkeypatch.setattr(actual, "execute_financial_wfo_account", stop_before_execution)
    period = object()

    def window(factory, *, provider=None, parts=()):
        request = object()

        def prepare(retention):
            assert retention == "score"
            return SimpleNamespace(request=request, strategy_factory=factory, portfolio=None)

        return SimpleNamespace(prepare=prepare, parts=parts, period=period, provider=provider)

    def factory(actor):
        def build():
            factory_calls.append(actor)
            return actor
        return build

    return SimpleNamespace(actual=actual, ownership=ownership, window=window, factory=factory,
        config=SimpleNamespace(report_level="score"), calls=calls, endpoints=endpoints,
        wrapped=wrapped, factory_calls=factory_calls)


def test_runtime_rejects_same_actor_across_providers_before_wrapper_or_execution(runtime):
    actor = Actor()
    first = runtime.window(runtime.factory(actor), provider=object())
    second = runtime.window(runtime.factory(actor), provider=object(),
        parts=(SimpleNamespace(period=object()),))
    assert first.provider is not second.provider
    with pytest.raises(ExecutionBoundaryReached):
        runtime.actual.execute_financial_window(runtime.config, first)
    other_config = SimpleNamespace(report_level="score")
    with pytest.raises(ValueError, match="reused a live callback actor"):
        runtime.actual.execute_financial_window(other_config, second)
    assert runtime.factory_calls == [actor, actor]
    assert runtime.wrapped == [actor]
    assert len(runtime.calls) == len(runtime.endpoints) == 1
    assert runtime.calls[0][2].strategy is actor
    assert runtime.calls[0][2].periods == (first.period,)


def test_runtime_fresh_actors_reach_only_the_mocked_execution_boundary(runtime):
    actors = (Actor(), Actor())
    for actor in actors:
        window = runtime.window(runtime.factory(actor))
        with pytest.raises(ExecutionBoundaryReached):
            runtime.actual.execute_financial_window(runtime.config, window)
    assert runtime.wrapped == list(actors)
    assert [call[2].strategy for call in runtime.calls] == list(actors)
    assert len(runtime.endpoints) == 2


@pytest.mark.parametrize("make_actor", [SlottedActor, object])
def test_runtime_invalid_actor_never_reaches_wrapper_or_execution(runtime, make_actor):
    window = runtime.window(runtime.factory(make_actor()))
    with pytest.raises(TypeError, match="ownership unsupported|must implement on_order_event"):
        runtime.actual.execute_financial_window(runtime.config, window)
    assert len(runtime.factory_calls) == 1
    assert not runtime.wrapped and not runtime.calls and not runtime.endpoints


@pytest.mark.parametrize("has_factory", [False, True])
def test_runtime_no_callback_preserves_none_without_claim(runtime, has_factory, monkeypatch):
    def forbidden_claim(actor):
        raise AssertionError("None must not be claimed")

    monkeypatch.setattr(runtime.actual, "claim_financial_wfo_actor", forbidden_claim)
    factory = runtime.factory(None) if has_factory else None
    window = runtime.window(factory)
    with pytest.raises(ExecutionBoundaryReached):
        runtime.actual.execute_financial_window(runtime.config, window)
    assert runtime.factory_calls == ([None] if has_factory else [])
    assert not runtime.wrapped
    assert len(runtime.calls) == len(runtime.endpoints) == 1
    assert runtime.calls[0][2] is None
