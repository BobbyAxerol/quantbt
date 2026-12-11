"""Pure config, identity, source and rejection checks; no native execution."""

import ast
from copy import deepcopy
from dataclasses import dataclass, fields, replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt import AccountConfig, ExecutionConfig
from quantbt.api import event_driven as event_api
from quantbt.backends import reactive_wfo_work
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.order_ambiguity import native_order_ambiguity_request_metadata
from quantbt.endpoint import (
    EndpointConfig,
    PreparedNativeEventStrategyRunner,
    QuantBTEndpoint,
    _endpoint_run_config_payload,
)
from quantbt.engines import BacktestEngineV2
from quantbt.optimization.meta_selection import common, observer
from quantbt.planning import BacktestRequest
from quantbt.preparation.native_chronological_requests import prepare_chronological_command_request
from quantbt.preparation.native_execution import NativeExecutionPreparationCache


OPTION = "native_order_ambiguity_capture_limit"
TAG = "native_order_ambiguity_capture_v1"
ROOT = Path(__file__).resolve().parents[2]


class Integer(int):
    pass


def config(**changes):
    return replace(EndpointConfig(mode="orders", backend="native_event", native_backend="rust"), **changes)


def api_kwargs(**changes):
    values = dict(
        datetime_index=(0,), commands=(), closes=None, highs=None, lows=None,
        opens=None, volumes=None, symbols=("asset",),
        account=AccountConfig(initial_capital=10_000.0), execution=ExecutionConfig(),
        native_backend="rust", backend_policy=None, execution_contract=None,
        report_level="score", audit_sink="none", audit_sink_path=None,
        funding_rate=0.0, use_funding=False, contract_size=1.0, leverage=1.0,
        fee_rate=0.0, instruments=None, qty_step=None, lot_size=None, slot_size=None,
        min_qty=None, min_notional=None,
    )
    values.update(changes)
    return values


@pytest.mark.parametrize("limit", [None, 1, 65_536])
def test_exact_optional_limit_on_endpoint_and_engine_config(limit):
    value = config(**{OPTION: limit})
    assert value.native_order_ambiguity_capture_limit is limit
    engine = BacktestEngineV2(
        backend="native_event", native_backend="rust", order_commands=[],
        account=AccountConfig(initial_capital=10_000.0), execution=ExecutionConfig(),
        auto_run=False, **{OPTION: limit},
    )
    assert engine.native_order_ambiguity_capture_limit is limit
    assert engine._explicit_order_commands is True


@pytest.mark.parametrize("limit", [False, True, 0, -1, 65_537, 1.0, "1", Integer(1), np.int64(1), np.bool_(True)])
def test_invalid_limit_rejected_at_all_config_ingress(limit):
    with pytest.raises(ValueError, match=OPTION):
        config(**{OPTION: limit})
    with pytest.raises(ValueError, match=OPTION):
        BacktestEngineV2(auto_run=False, **{OPTION: limit})
    with pytest.raises(ValueError, match=OPTION):
        event_api.execute_native_event_lifecycle(**api_kwargs(**{OPTION: limit}))
    cache = NativeExecutionPreparationCache(module=object())
    with pytest.raises(ValueError, match=OPTION):
        cache.command_request(None, command_ptr=None, command_codes=None,
                              command_values=None, command_expiry=None, **{OPTION: limit})


def test_active_metadata_is_fresh_and_none_has_no_identity_tag():
    assert native_order_ambiguity_request_metadata(None) == {}
    first = native_order_ambiguity_request_metadata(7)
    assert first == {TAG: {"limit": 7}}
    first[TAG]["limit"] = 9
    assert native_order_ambiguity_request_metadata(7) == {TAG: {"limit": 7}}
    assert OPTION not in {field.name for field in fields(BacktestRequest)}


@pytest.mark.parametrize("factory,kwargs", [
    ("orders", {"native_backend": "rust"}),
    ("native_event_lifecycle", {"native_backend": "rust"}),
    ("native_event_strategy", {"native_backend": "rust"}),
    ("event_driven", {"backend": "rust", "input_mode": "orders"}),
    ("event_driven", {"backend": "rust", "input_mode": "strategy"}),
])
def test_public_factories_retain_capture_without_constructing_backend(factory, kwargs):
    endpoint = getattr(QuantBTEndpoint, factory)(**kwargs, **{OPTION: 3})
    assert endpoint.config.native_order_ambiguity_capture_limit == 3
    assert endpoint.result is None and endpoint.engine is None


def test_matching_event_wfo_config_is_admitted_without_changing_execution_policy():
    execution = config(mode="native_event_strategy", **{OPTION: 3})
    endpoint = QuantBTEndpoint(replace(execution, mode="walk_forward", wfo_execution_config=execution))
    assert endpoint.config.wfo_execution_config is execution
    assert endpoint.config.native_order_ambiguity_capture_limit == 3


def test_public_payload_adds_only_active_top_level_limit_not_economics():
    default = config()
    baseline = _endpoint_run_config_payload(default)
    assert OPTION not in baseline
    assert baseline == _endpoint_run_config_payload(replace(default, **{OPTION: None}))
    expected_keys = {
        "mode", "backend", "event_engine_version", "execution_contract", "portfolio_mode",
        "asset_type", "account", "execution", "fees", "sizing", "funding", "dca_kwargs",
        "structured_order_spec", "symbols", "metadata", "report_level", "audit_sink", "audit_sink_path",
    }
    assert set(baseline) == expected_keys
    for limit in (1, 65_536):
        active = replace(default, **{OPTION: limit})
        payload = _endpoint_run_config_payload(active)
        assert payload.pop(OPTION) == limit
        assert payload == baseline
        assert observer.economics_identity(active) == observer.economics_identity(default)


class StopPlanning(Exception):
    pass


@pytest.mark.parametrize("chronology", [None, ChronologicalOHLCV1((0,), "OHLC")])
def test_static_request_metadata_preserves_default_and_chronology(monkeypatch, chronology):
    requests = []

    def stop(request):
        requests.append(request)
        raise StopPlanning

    monkeypatch.setattr(event_api, "resolve_execution_plan", stop)
    for limit in (None, 3, 4):
        with pytest.raises(StopPlanning):
            event_api.execute_native_event_lifecycle(**api_kwargs(
                execution_contract=chronology, **{OPTION: limit},
            ))
    baseline, first, second = requests
    expected = () if chronology is None else (("chronology_profile_fingerprint", chronology.fingerprint),)
    assert baseline.metadata == expected
    assert replace(first, metadata=expected).fingerprint == baseline.fingerprint
    assert replace(second, metadata=expected).fingerprint == baseline.fingerprint
    assert dict(first.metadata) == {**dict(expected), TAG: {"limit": 3}}
    assert len({item.fingerprint for item in requests}) == 3


@pytest.mark.parametrize("backend", ["python", "replay_certified"])
def test_static_api_rejects_explicit_unsupported_backend_before_planning(monkeypatch, backend):
    def forbidden(*args, **kwargs):
        pytest.fail("unsupported capture must not reach planning or preparation")

    monkeypatch.setattr(event_api, "resolve_execution_plan", forbidden)
    monkeypatch.setattr(event_api, "prepare_native_event_lifecycle", forbidden)
    with pytest.raises(NotImplementedError, match="Rust"):
        event_api.execute_native_event_lifecycle(**api_kwargs(native_backend=backend, **{OPTION: 2}))


def test_static_api_rejects_resolved_fallback_before_preparation(monkeypatch):
    monkeypatch.setattr(event_api, "resolve_execution_plan", lambda request:
                        SimpleNamespace(backend=SimpleNamespace(value="python")))

    def forbidden(*args, **kwargs):
        pytest.fail("resolved fallback must not prepare or create an account owner")

    monkeypatch.setattr(event_api, "prepare_native_event_lifecycle", forbidden)
    with pytest.raises(NotImplementedError, match="Rust"):
        event_api.execute_native_event_lifecycle(**api_kwargs(native_backend="auto", **{OPTION: 2}))


@pytest.mark.parametrize("changes", [
    {"mode": "single_signal"}, {"mode": "basket"}, {"mode": "arbitrage"},
    {"mode": "options"}, {"mode": "fill_replay"}, {"mode": "intrabar_bracket"},
    {"backend": "native_vectorized"}, {"native_backend": "python"},
    {"native_backend": "replay_certified"}, {"reactive_runtime": "numeric_every_bar_v1"},
    {"metadata": {"event_accounting_backend": "native_currency_v1"}},
    {"metadata": {"fill_replay_accounting_backend": "native_currency_v1"}},
    {"wfo_financial_provider": object()}, {"mode": "walk_forward"},
])
def test_endpoint_unsupported_config_rejects_before_result_mutation(changes):
    endpoint = QuantBTEndpoint(config())
    previous = object()
    endpoint.result = previous
    endpoint.engine = previous
    endpoint.config = config(**{OPTION: 2}, **changes)
    with pytest.raises(NotImplementedError):
        endpoint.backtest()
    assert endpoint.result is previous and endpoint.engine is previous


@pytest.mark.parametrize("inputs", [{"orders": [object()]}, {"signal": object()}, {"positions": {}}, {"basket": object()}])
def test_endpoint_legacy_and_signal_inputs_reject_without_changing_result(inputs):
    endpoint = QuantBTEndpoint(config(**{OPTION: 2}))
    previous = object()
    endpoint.result = previous
    with pytest.raises(NotImplementedError):
        endpoint.backtest(**inputs)
    assert endpoint.result is previous and endpoint.engine is None


@pytest.mark.parametrize("changes", [
    {"backend": "native_vectorized"}, {"native_backend": "python"},
    {"reactive_runtime": "numeric_every_bar_v1"}, {"orders": [object()]},
    {"signals": object()}, {"target_units": {}}, {"basket": object()},
])
def test_engine_unsupported_ingress_rejects_before_account_config(monkeypatch, changes):
    import quantbt.engines as engines

    def forbidden(*args, **kwargs):
        pytest.fail("capture ingress must reject before constructing account config")

    monkeypatch.setattr(engines, "AccountConfig", forbidden)
    kwargs = dict(backend="native_event", native_backend="rust", auto_run=False, **{OPTION: 2})
    kwargs.update(changes)
    with pytest.raises(NotImplementedError):
        BacktestEngineV2(**kwargs)


@pytest.mark.parametrize("method", ["prepare_reactive_candidate_batch_score", "prepare_reactive_scalar_score"])
def test_prepared_numeric_helpers_reject_before_strategy_or_account_work(method):
    runner = object.__new__(PreparedNativeEventStrategyRunner)
    object.__setattr__(runner, "endpoint", SimpleNamespace(config=config(**{OPTION: 2})))
    object.__setattr__(runner, "profile_metadata", {OPTION: 2})
    kwargs = {"candidate_count": 1} if method == "prepare_reactive_candidate_batch_score" else {}
    with pytest.raises(NotImplementedError, match="numeric"):
        getattr(runner, method)(object(), **kwargs)


@pytest.mark.parametrize("prepared,requested", [(None, 2), (2, None), (2, 3)])
@pytest.mark.parametrize("method", ["run", "run_window", "score"])
def test_prepared_runner_rejects_changed_observer_identity_before_dispatch(prepared, requested, method):
    runner = object.__new__(PreparedNativeEventStrategyRunner)
    object.__setattr__(runner, "endpoint", SimpleNamespace(config=config(**{OPTION: requested})))
    object.__setattr__(runner, "profile_metadata", {} if prepared is None else {OPTION: prepared})
    kwargs = {"start_bar": 0, "end_bar": 1} if method == "run_window" else {}
    with pytest.raises(ValueError, match="capture limit changed"):
        getattr(runner, method)(object(), **kwargs)


@pytest.mark.parametrize("capability,method,getter", [
    (None, True, True), (False, True, True), (1, True, True),
    (True, False, True), (True, True, False),
])
def test_typed_capture_requires_exact_capability_and_methods_before_native_request(capability, method, getter):
    class Request:
        @staticmethod
        def from_template_command_tape(*args, **kwargs):
            pytest.fail("missing capture support must not construct a native request")

    if method:
        Request.with_order_ambiguity_capture_v1 = lambda self, limit: pytest.fail("not admitted")

    class Runner:
        pass

    if getter:
        Runner.order_ambiguity_snapshot_v1 = lambda self: pytest.fail("no account may be constructed")
    native = SimpleNamespace(
        FullPreparedMarketCore=object, NativeExecutionTemplateCore=object,
        NativeExecutionRequestCore=Request, NativeExecutionRunnerCore=Runner,
        capabilities=lambda: {
            "native_event_order_ambiguity_history_v1": True,
            "native_event_typed_order_ambiguity_v1": capability,
        },
    )
    cache = NativeExecutionPreparationCache(module=native)
    template = SimpleNamespace(core=SimpleNamespace(bars=1), signature="template")
    with pytest.raises(RuntimeError, match="native_event_typed_order_ambiguity_v1"):
        cache.command_request(
            template, command_ptr=np.zeros(2, dtype=np.int64),
            command_codes=np.empty((0, 16), dtype=np.int64),
            command_values=np.empty((0, 3)), command_expiry=np.empty(0, dtype=np.int64),
            **{OPTION: 2},
        )


def test_unbridged_typed_requests_reject_before_touching_cache_or_template():
    with pytest.raises(NotImplementedError, match="general typed chronological"):
        prepare_chronological_command_request(
            None, None, command_ptr=None, command_codes=None, command_values=None,
            expiry_ns=None, expiry_present=None, **{OPTION: 2},
        )
    with pytest.raises(NotImplementedError, match="strategy IR"):
        NativeExecutionPreparationCache.strategy_ir_request(
            None, None, program=None, signal=None, **{OPTION: 2},
        )


@dataclass(frozen=True)
class Task:
    market_signature: str = "market"
    run_id: str = "run"
    start_bar: int = 0
    end_bar: int = 2
    bars: int = 2


def test_wfo_observer_partitions_only_request_identity(monkeypatch):
    payloads = []
    original_digest = common.digest

    def digest(payload):
        payloads.append(deepcopy(payload))
        return original_digest(payload)

    monkeypatch.setattr(common, "digest", digest)
    monkeypatch.setattr(reactive_wfo_work, "active_collector", lambda: None)
    monkeypatch.setattr(observer, "canonical_metric_contract", lambda **kwargs:
                        SimpleNamespace(metric_id="metric"))
    runtime = SimpleNamespace(
        _adapter=SimpleNamespace(market_signature="market", run_id="run"),
        _prepared_runner=SimpleNamespace(idx=pd.date_range("2026-01-01", periods=2, tz="UTC")),
        endpoint=SimpleNamespace(config=config()), symbols=["asset"],
        config=SimpleNamespace(scoring_trading_days=365, fold_account_policy="reset_flat"),
    )
    marker = SimpleNamespace(task=Task(), params={"parameter": 7})
    bindings = []
    for limit in (None, 2, 3):
        runtime.endpoint.config = config(**{OPTION: limit})
        bindings.append(reactive_wfo_work.request_binding(runtime, marker, retention="score"))
    baseline, first, second = payloads
    assert TAG not in baseline
    assert set(baseline) == {
        "schema", "task", "params", "prepared_market_id", "economics_id", "metric_id",
        "calendar_ns", "fold_account_policy", "retention", "trading_days", "observer_seed",
    }
    assert first.pop(TAG) == {"limit": 2}
    assert second.pop(TAG) == {"limit": 3}
    assert first == second == baseline
    assert len({value.request_fingerprints for value in bindings}) == 3


def source_tree(path):
    return ast.parse((ROOT / "src" / "quantbt" / path).read_text())


def function(tree, name):
    return next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == name)


@pytest.mark.parametrize("path", ["endpoint.py", "engines.py", "api/event_driven.py"])
def test_all_event_config_constructions_forward_limit(path):
    calls = [node for node in ast.walk(source_tree(path)) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Name) and node.func.id == "NativeEventConfig"]
    assert calls
    assert all(OPTION in {keyword.arg for keyword in call.keywords} for call in calls)


def test_prepared_builder_uses_immutable_opt_in_and_conditional_cache_partition():
    node = function(source_tree("preparation/native_execution.py"), "command_request")
    calls = [item for item in ast.walk(node) if isinstance(item, ast.Call)]
    opt_in = next(item for item in calls if isinstance(item.func, ast.Attribute)
                  and item.func.attr == "with_order_ambiguity_capture_v1")
    builder = next(item for item in calls if isinstance(item.func, ast.Attribute)
                   and item.func.attr == "from_template_command_tape")
    default_digest = next(item for item in node.body if isinstance(item, ast.Assign)
                          and any(isinstance(target, ast.Name) and target.id == "signature"
                                  for target in item.targets))
    expected = ast.parse(
        "_digest(_REQUEST_SCHEMA, _PREPARATION_SCHEMA, template.signature, 'command_tape_v5', "
        "int(output_profile), ptr, codes, values, expiry)", mode="eval",
    ).body
    assert ast.dump(default_digest.value) == ast.dump(expected)
    assert builder.lineno < opt_in.lineno
    assert any(isinstance(item, ast.Assign) and item.value is opt_in
               and any(isinstance(target, ast.Name) and target.id == "core" for target in item.targets)
               for item in ast.walk(node))
    guards = [item for item in ast.walk(node) if isinstance(item, ast.If)
              and ast.unparse(item.test) == f"{OPTION} is not None"]
    assert any(opt_in in list(ast.walk(guard)) for guard in guards)
    assert any(any(isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
                   and item.func.id == "_digest" for item in ast.walk(guard)) for guard in guards)


@pytest.mark.parametrize("prepared", [False, True], ids=["direct", "prepared"])
def test_empty_capture_tape_stays_on_lifecycle_route_including_prepared_market(monkeypatch, prepared):
    import quantbt.engines as engines

    idx = pd.date_range("2026-01-01", periods=2, freq="h", tz="UTC")
    frame = pd.DataFrame({"open": 100., "high": 101., "low": 99., "close": 100.}, index=idx)
    market = None
    inputs = {"data": {"asset": frame}}
    if prepared:
        market = QuantBTEndpoint.prepare_market(inputs["data"])
        inputs = {"prepared_market": market, "prepared_instruments": QuantBTEndpoint.prepare_instruments(symbols=["asset"])}
    engine = BacktestEngineV2(backend="native_event", native_backend="rust", order_commands=(),
                              auto_run=False, **inputs, **{OPTION: 2})
    calls = []

    def stop(**kwargs):
        calls.append(kwargs)
        raise StopPlanning

    monkeypatch.setattr(engines, "execute_native_event_lifecycle", stop)
    with pytest.raises(StopPlanning):
        engine.run()
    [call] = calls
    assert call["commands"] == () and call[OPTION] == 2
    assert call["market_handle"] is market
    assert engine.result is None


def test_prepared_profile_limit_is_active_only():
    node = function(source_tree("endpoint.py"), "prepare_native_event_strategy")
    guard = next(item for item in ast.walk(node) if isinstance(item, ast.If)
                 and ast.unparse(item.test) == f"config.{OPTION} is not None")
    assert f"profile['{OPTION}']" in ast.unparse(guard)
