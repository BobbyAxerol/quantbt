"""Exact adapter/caller method bodies with registered stubs, no account calls."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS
import sys

import pytest

from quantbt.adapters.venue_attached import VenueAttachedBindingV1
from quantbt.core.event_contracts import reject_retired_event_contract
from quantbt.core.order_contingent import validate_modeled_bar_path_protection_feedback
from quantbt.endpoint import EndpointConfig, _validate_native_order_ambiguity_config
from tests.q12116.test_venue_attached_binding import binding, request

ROOT = Path(__file__).resolve().parents[2]


def adapter(log):
    from quantbt.core.financial_replay import FinancialReplayRequest
    path = ROOT / "src/quantbt/backends/financial_order_adapter.py"
    node = next(n for n in ast.parse(path.read_bytes()).body
                if isinstance(n, ast.FunctionDef) and n.name == "run_native_financial_orders")
    namespace = dict(__package__="quantbt.backends", FinancialReplayRequest=FinancialReplayRequest,
        validate_modeled_bar_path_protection_feedback=validate_modeled_bar_path_protection_feedback,
        run_financial_replay=lambda r: log.append(("registered_stub_not_account", r)) or "raw-stub",
        adapt_native_financial_result=lambda r, raw, extra_metadata, execution_binding: dict(
            raw=raw, metadata=extra_metadata, execution_binding=execution_binding))
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), namespace)
    return namespace[node.name]


def test_adapter_validates_before_any_registered_stub_and_preserves_request():
    b = binding(); r = request(b); log = []
    result = adapter(log)(r, strategy=None, input_mode="orders", report_level="score", venue_binding=b)
    assert log == [("registered_stub_not_account", r)]
    assert result["raw"] == "raw-stub"
    assert result["execution_binding"] is None
    assert result["metadata"]["venue_attached_binding_v1"]["fingerprint"] == b.fingerprint
    assert result["metadata"]["algorithm_profile_scope"] == "GENERIC_MODELED_NOT_VENUE_NATIVE_CERTIFICATION"


def test_default_adapter_has_no_added_binding_metadata():
    b = binding(); r = request(b); log = []
    result = adapter(log)(r, strategy=None, input_mode="orders", report_level="score")
    assert len(log) == 1 and "venue_attached_binding_v1" not in result["metadata"]


@pytest.mark.parametrize("invalid", [object(), NS(task="foreign")])
def test_wrong_binding_never_calls_execution_stub(invalid):
    log = []
    with pytest.raises(TypeError): adapter(log)(request(binding()), strategy=None,
        input_mode="orders", report_level="score", venue_binding=invalid)
    assert not log


def test_foreign_request_never_calls_execution_stub():
    from dataclasses import replace
    b = binding(); log = []
    with pytest.raises(ValueError): adapter(log)(replace(request(b), accounts=(1,)), strategy=None,
        input_mode="orders", report_level="score", venue_binding=b)
    assert not log


def test_feedback_binding_rejects_before_native_access():
    log = []
    with pytest.raises(NotImplementedError): adapter(log)(request(binding()),
        strategy=NS(on_order_event=lambda c: None), input_mode="strategy", report_level="score",
        venue_binding=binding())
    assert not log


def route():
    path = ROOT / "src/quantbt/endpoint.py"
    cls = next(n for n in ast.parse(path.read_bytes()).body if isinstance(n, ast.ClassDef)
               and n.name == "QuantBTEndpoint")
    original = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "backtest")
    body = []
    for node in original.body:
        body.append(node)
        if isinstance(node, ast.If) and isinstance(node.test, ast.Name) and node.test.id == "financial_orders":
            break
    assert body and body[-1].test.id == "financial_orders"
    function = ast.FunctionDef(name="route_method_proof_not_backtest", args=original.args,
        body=body + [ast.Return(value=ast.Constant(value="nonfinancial-fallthrough"))],
        decorator_list=[], returns=None, type_params=[])
    module = ast.Module(body=[ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0), function], type_ignores=[])
    namespace = dict(
        __package__="quantbt",
        reject_retired_event_contract=reject_retired_event_contract,
        _validate_native_order_ambiguity_config=_validate_native_order_ambiguity_config,
    )
    exec(compile(ast.fix_missing_locations(module), str(path), "exec"), namespace)
    return namespace[function.name]


@pytest.mark.parametrize("mode,metadata", [
    ("orders", {}), ("walk_forward", {"event_accounting_backend": "native_currency_v1"}),
    ("orders", {"event_accounting_backend": "native_currency_v1", "financial_family_spec": "family"}),
    ("fill_replay", {"fill_replay_accounting_backend": "native_currency_v1"}),
])
def test_nonfinancial_family_wfo_binding_rejected_before_backend(mode, metadata):
    endpoint = NS(config=EndpointConfig(mode=mode, metadata=metadata))
    with pytest.raises(ValueError, match="venue_binding requires"):
        route()(endpoint, venue_binding=binding())


def test_existing_financial_route_passes_exact_binding_and_request(monkeypatch):
    calls = []
    def registered_stub(r, **kwargs):
        calls.append((r, kwargs)); return "typed-static-result-stub"
    monkeypatch.setitem(sys.modules, "quantbt.backends.financial_order_adapter",
        NS(run_native_financial_orders=registered_stub))
    b = binding(); r = request(b)
    endpoint = NS(config=EndpointConfig(mode="orders", report_level="score",
        metadata=dict(event_accounting_backend="native_currency_v1", financial_order_input_mode="orders")), result=None)
    assert route()(endpoint, financial_request=r, venue_binding=b) == "typed-static-result-stub"
    assert calls == [(r, dict(strategy=None, input_mode="orders", report_level="score", venue_binding=b))]
    assert endpoint.result == "typed-static-result-stub"


def test_simulate_preserves_existing_keyword_forwarding():
    path = ROOT / "src/quantbt/endpoint.py"
    cls = next(n for n in ast.parse(path.read_bytes()).body if isinstance(n, ast.ClassDef)
               and n.name == "QuantBTEndpoint")
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "simulate")
    call = next(n for n in ast.walk(method) if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute) and n.func.attr == "backtest")
    assert any(k.arg is None and isinstance(k.value, ast.Name) and k.value.id == "kwargs" for k in call.keywords)
