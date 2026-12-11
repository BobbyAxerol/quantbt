"""Pure routing/product witnesses: no native import, account, callback, or JIT."""

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
from types import ModuleType, SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.backends import _native_event_rust as bridge
from quantbt.backends import native_event as routing
from quantbt.core.event_chronology_contract import (
    CHRONOLOGY_BUNDLE_FINGERPRINT, EVENT_LIFECYCLE_V4_CHRONOLOGICAL, ChronologicalOHLCV1,
)
from quantbt.core.event_contracts import EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE, EVENT_LIFECYCLE_V3_NEXT_OPEN
from quantbt.core.generated_product_contracts import NATIVE_EVENT_EXTENSION_CAPABILITIES
from quantbt.core.native_event_capabilities import native_event_semantic_descriptor, normalize_native_event_capabilities
from quantbt.core.native_event_promotion import (
    NativePromotionContext, NativePromotionError, native_event_workload_id, resolve_native_event_promotion,
)
from quantbt.core.product_contracts import native_runtime_product_descriptor
from quantbt.core.schema import AccountConfig, ExecutionConfig
from quantbt.planning import BacktestRequest, RunProfile, StrategyMode, WorkloadClass, resolve_execution_plan
from quantbt.planning.capabilities import CapabilitySnapshot
from tools import generate_product_contracts as generator


ROOT = Path(__file__).resolve().parents[2]
BASELINE_PRODUCT_FINGERPRINT = "e70e73d02d91c4715787012f3e620bef2ca8b06301e7fef0b0b9fc78d0156af1"
CAPABILITIES = (
    "native_event_chronological_step_v1",
    "native_event_chronological_order_views_v1",
    "native_event_chronological_order_journal_v1",
)
BATCH_CAPABILITY = "native_event_chronological_batch_v1"
STATIC_CAPABILITIES = (*CAPABILITIES, BATCH_CAPABILITY)
NORMALIZED = ("chronological_step_v1", "chronological_order_views_v1", "chronological_order_journal_v1")
LEGACY_CLOCKS = (EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE, EVENT_LIFECYCLE_V3_NEXT_OPEN)


def forbidden(*args, **kwargs):
    pytest.fail("routing-only test reached a financial owner, native import, callback, or preparation")


@pytest.fixture(autouse=True)
def no_financial_owner_or_native_import(monkeypatch):
    monkeypatch.setattr(bridge, "_load_extension", forbidden)
    for name in ("_NativeEventReactiveSession", "RustReactiveSessionAdapter", "RustFullRunner"):
        monkeypatch.setattr(routing, name, forbidden)


def profile():
    return ChronologicalOHLCV1((0, 10), "OHLC")


def wheel_status(*, missing=(), old_product=False):
    descriptor = native_runtime_product_descriptor()
    if old_product:
        descriptor["product_registry_fingerprint"] = BASELINE_PRODUCT_FINGERPRINT
    raw = {name: True for name in NATIVE_EVENT_EXTENSION_CAPABILITIES}
    raw.update({name: True for name in STATIC_CAPABILITIES})
    raw.update({name: False for name in missing})
    raw[EVENT_LIFECYCLE_V4_CHRONOLOGICAL] = True  # Not a routing capability.
    module = ModuleType("_quantbt_native")
    module.version = lambda: descriptor["native_package_version"]
    module.api_version = lambda: "0.4"
    module.capabilities = lambda: raw
    module.semantic_descriptor = native_event_semantic_descriptor
    module.product_descriptor = lambda: descriptor
    module.event_chronology_descriptor_v1 = lambda: {
        "schema": "quantbt.native_event.chronology_descriptor.v1",
        "contract_id": EVENT_LIFECYCLE_V4_CHRONOLOGICAL, "contract_code": 4,
        "bundle_fingerprint": CHRONOLOGY_BUNDLE_FINGERPRINT,
        "routes": ("full_session_typed_step",),
        "snapshot_schema": "quantbt.native_event.chronology_step.v1",
        "legacy_registry_unchanged": True,
    }
    module.FullReactiveSessionCore = forbidden
    return bridge.probe_native_event_rust_extension(module=module)


def resolve(*, requested="rust", status=None, mode="static_commands", report="audit"):
    return bridge.resolve_native_event_backend(
        requested=requested, extension_status=status, workload_id="event_chronological_v4",
        execution_contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL, strategy_mode=mode,
        profile=report,
        required_capabilities=STATIC_CAPABILITIES if mode == "static_commands" else CAPABILITIES,
        environment={},
    )


def test_product_workload_is_explicit_experimental_without_legacy_registry_extension():
    product, lifecycle, product_fingerprint, _ = generator.load_and_validate()
    workload = next(row for row in product["workloads"] if row["id"] == "event_chronological_v4")
    assert workload["contracts"] == [EVENT_LIFECYCLE_V4_CHRONOLOGICAL]
    assert workload["strategy_modes"] == ["static_commands", "python_callback_compat"]
    assert workload["profiles"] == ["score", "minimal", "standard", "audit"]
    assert workload["maturity"] == "experimental" and workload["auto_promotion"] is False
    assert tuple(product["runtime_descriptor"]["contracts"]) == LEGACY_CLOCKS
    assert EVENT_LIFECYCLE_V4_CHRONOLOGICAL not in {row["contract_id"] for row in lifecycle["contracts"]}
    assert not any(row["workload_id"] == workload["id"] and row["enabled"] for row in product["promotion_policy"]["rules"])
    sidecar = json.loads((ROOT / "contracts/native_event_chronology_v1.json").read_text())
    assert sha256(json.dumps(sidecar, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest() == CHRONOLOGY_BUNDLE_FINGERPRINT
    assert product_fingerprint != BASELINE_PRODUCT_FINGERPRINT


def test_generator_sidecar_does_not_authorize_v4_in_legacy_runtime_descriptor(monkeypatch):
    read_json = generator._read_json
    product = deepcopy(read_json(generator.PRODUCT_REGISTRY))
    product["runtime_descriptor"]["contracts"].append(EVENT_LIFECYCLE_V4_CHRONOLOGICAL)
    monkeypatch.setattr(generator, "_read_json", lambda path: product if path == generator.PRODUCT_REGISTRY else read_json(path))
    with pytest.raises(ValueError, match="runtime descriptor references unknown lifecycle"):
        generator.load_and_validate()


@pytest.mark.parametrize("field,value", (("maturity", "promoted"), ("auto_promotion", True)))
def test_generator_rejects_v4_promotion_declaration(monkeypatch, field, value):
    read_json = generator._read_json
    product = deepcopy(read_json(generator.PRODUCT_REGISTRY))
    workload = next(row for row in product["workloads"] if row["id"] == "event_chronological_v4")
    workload[field] = value
    monkeypatch.setattr(generator, "_read_json", lambda path: product if path == generator.PRODUCT_REGISTRY else read_json(path))
    with pytest.raises(ValueError, match="explicit-only experimental"):
        generator.load_and_validate()


@pytest.mark.parametrize("enabled", STATIC_CAPABILITIES)
def test_transport_capabilities_normalize_independently(enabled):
    normalized = normalize_native_event_capabilities({"native_event_v2_full_contract": True, enabled: True})
    names = (*NORMALIZED, "chronological_batch_v1")
    for raw, canonical in zip(STATIC_CAPABILITIES, names):
        assert normalized[canonical] is (raw == enabled)
    old = normalize_native_event_capabilities({EVENT_LIFECYCLE_V4_CHRONOLOGICAL: True})
    assert not any(old[name] for name in names)


def test_batch_capability_is_not_implied_by_base_v4_or_legacy_batch_flags():
    raw = {name: True for name in CAPABILITIES}
    raw.update(native_event_v2_full_contract=True, rust_batched_tape=True, core_abi_0_5=True)
    normalized = normalize_native_event_capabilities(raw)
    assert all(normalized[name] for name in NORMALIZED)
    assert normalized["chronological_batch_v1"] is False


def test_missing_batch_rejects_static_routing_but_not_callbacks():
    status = wheel_status(missing=(BATCH_CAPABILITY,))
    assert status.compatible
    with pytest.raises(bridge.NativeEventRustBackendError, match="native_missing_capabilities"):
        resolve(status=status, mode="static_commands")
    assert resolve(status=status, mode="python_callback_compat").resolved == "rust"


@pytest.mark.parametrize("mode", ("static_commands", "python_callback_compat"))
@pytest.mark.parametrize("report", ("score", "minimal", "standard", "audit"))
def test_explicit_rust_uses_shared_v4_workload_for_every_public_profile(mode, report):
    selection = resolve(status=wheel_status(), mode=mode, report=report)
    assert selection.resolved == "rust"
    assert selection.promotion.workload_id == "event_chronological_v4"
    assert selection.promotion.workload_maturity == "experimental"


@pytest.mark.parametrize("missing", (*[(name,) for name in CAPABILITIES], CAPABILITIES))
def test_each_raw_transport_is_required_even_with_historical_v4_classification_flag(missing):
    status = wheel_status(missing=missing)
    assert status.compatible
    with pytest.raises(bridge.NativeEventRustBackendError, match="native_missing_capabilities"):
        resolve(status=status)


def test_old_product_fingerprint_is_not_waived_for_explicit_v4():
    assert native_runtime_product_descriptor()["product_registry_fingerprint"] != BASELINE_PRODUCT_FINGERPRINT
    status = wheel_status(old_product=True)
    assert not status.compatible and not status.executable
    assert "product_registry_fingerprint" in status.reason
    with pytest.raises(bridge.NativeEventRustBackendError, match="product_registry_fingerprint"):
        resolve(status=status)


@pytest.mark.parametrize("policy", ("certified_only", "prefer_native", "prefer_compatibility"))
def test_auto_v4_remains_python_without_native_probe(policy):
    context = NativePromotionContext(
        requested_backend="auto", backend_policy=policy, workload_id="event_chronological_v4",
        execution_contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL, strategy_mode="static_commands",
        profile="audit", account_model="linear_quote_settled_gross_cross", bars=1_000_000,
        required_capabilities=CAPABILITIES, platform_tags=("cpython-3.12+", "linux-x86_64-local"),
    )
    decision = resolve_native_event_promotion(context, environment={"QUANTBT_NATIVE_PROMOTION_MAX": "package"})
    assert decision.resolved_backend == "python" and not decision.native_probe_required


@pytest.mark.parametrize("clock", (None, *LEGACY_CLOCKS))
@pytest.mark.parametrize("workload,mode,expected", (
    ("static_command_tape", "static_commands", "event_static_tape_v2_v3"),
    ("python_callback", "python_callback_compat", "event_python_callback_v2_v3"),
    ("signal_tape", "signal", "native_strategy_ir_v1"),
    ("signal_tape", "ir_v1", "native_strategy_ir_v1"),
    ("portfolio_target", "portfolio", "portfolio_target_preflight_v1"),
    ("package_transaction", "package", "package_transaction_preflight_v1"),
    ("portfolio_target", "portfolio_target_market", "portfolio_target_market_v1"),
    ("package_transaction", "package_atomic_market", "package_atomic_market_v1"),
))
def test_shared_workload_mapping_preserves_legacy_and_clockless_callers(clock, workload, mode, expected):
    kwargs = {} if clock is None else {"execution_contract_id": clock}
    assert native_event_workload_id(workload=workload, strategy_mode=mode, **kwargs) == expected


@pytest.mark.parametrize("workload,mode", (
    ("static_command_tape", "static_commands"),
    ("python_callback", "python_callback_compat"),
))
def test_shared_workload_mapping_requires_the_exact_explicit_v4_clock(workload, mode):
    assert native_event_workload_id(workload=workload, strategy_mode=mode,
        execution_contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL) == "event_chronological_v4"
    assert native_event_workload_id(workload=workload, strategy_mode=mode,
        execution_contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL + "_other") != "event_chronological_v4"


@pytest.mark.parametrize("clock", (None, *LEGACY_CLOCKS))
def test_shared_workload_mapping_keeps_unknown_mode_rejection(clock):
    with pytest.raises(NativePromotionError, match="no native promotion workload is registered"):
        native_event_workload_id(workload="static_command_tape", strategy_mode="unknown",
            execution_contract_id=clock)


@pytest.mark.parametrize("workload,mode", (
    ("signal_tape", "signal"),
    ("signal_tape", "ir_v1"),
    ("portfolio_target", "portfolio"),
    ("package_transaction", "package"),
    ("portfolio_target", "portfolio_target_market"),
    ("package_transaction", "package_atomic_market"),
    ("static_command_tape", "python_callback_compat"),
    ("python_callback", "static_commands"),
))
def test_shared_workload_mapping_does_not_admit_unsupported_v4_modes(workload, mode):
    with pytest.raises(NativePromotionError, match="chronological V4 supports only"):
        native_event_workload_id(workload=workload, strategy_mode=mode,
            execution_contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL)


@pytest.mark.parametrize("clock", (*LEGACY_CLOCKS, EVENT_LIFECYCLE_V4_CHRONOLOGICAL))
def test_initial_backend_selection_declares_the_clock_workload_and_defers_errors(monkeypatch, clock):
    seen = []
    monkeypatch.setattr(routing, "resolve_native_event_backend", lambda **kwargs: seen.append(kwargs) or SimpleNamespace(resolved="python"))
    options = dict(account=AccountConfig(initial_capital=1000.0), native_backend="rust",
        execution_contract=profile() if clock == EVENT_LIFECYCLE_V4_CHRONOLOGICAL else clock)
    if clock == EVENT_LIFECYCLE_V3_NEXT_OPEN:
        with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
            routing.NativeEventBackend(routing.NativeEventConfig(**options))
        assert seen == []
        return
    routing.NativeEventBackend(routing.NativeEventConfig(**options))
    request = seen[0]
    assert request["defer_explicit_error"] is True
    assert request["execution_contract_id"] == clock
    assert request["workload_id"] == ("event_chronological_v4" if clock == EVENT_LIFECYCLE_V4_CHRONOLOGICAL else "event_python_callback_v2_v3")
    assert set(request["required_capabilities"]) == (set(CAPABILITIES) if clock == EVENT_LIFECYCLE_V4_CHRONOLOGICAL else set())


@pytest.mark.parametrize("resolved", ("python", "rust"))
@pytest.mark.parametrize("override", (False, True))
def test_existing_session_factory_passes_profile_without_overriding_static_request(monkeypatch, resolved, override):
    configured = profile()
    engine = routing.NativeEventBackend(routing.NativeEventConfig(
        account=AccountConfig(initial_capital=1000.0), native_backend="python", execution_contract=configured))
    seen = []
    def stub(**kwargs):
        seen.append(kwargs)
        return SimpleNamespace(prepared_market_core=None)
    monkeypatch.setattr(routing, "RustReactiveSessionAdapter", stub)
    monkeypatch.setattr(routing, "_NativeEventReactiveSession", stub)
    monkeypatch.setattr(engine, "_reactive_market_cache_key", lambda kwargs: ("routing-test",))
    explicit = ChronologicalOHLCV1((0, 10), "OLHC")
    engine._create_reactive_session(backend_selection=SimpleNamespace(resolved=resolved), **({"chronology": explicit} if override else {}))
    assert seen[0]["chronology"] is (explicit if override else configured)


class CapturedPlan(Exception):
    def __init__(self, request):
        self.request = request


@pytest.mark.parametrize("clock", (*LEGACY_CLOCKS, EVENT_LIFECYCLE_V4_CHRONOLOGICAL))
def test_api_declares_exact_clock_and_capabilities_before_any_preparation(monkeypatch, clock):
    api = import_module("quantbt.api.event_driven")
    def capture(request):
        raise CapturedPlan(request)
    monkeypatch.setattr(api, "resolve_execution_plan", capture)
    monkeypatch.setattr(api, "prepare_native_event_lifecycle", forbidden)
    monkeypatch.setattr(api, "NativeEventBackend", forbidden)
    options = dict(datetime_index=(0, 1), commands=(), closes={}, highs={}, lows={}, opens=None, volumes=None,
        symbols=("x",), account=AccountConfig(initial_capital=1000.0), execution=ExecutionConfig(),
        native_backend="rust", backend_policy=None,
        execution_contract=profile() if clock == EVENT_LIFECYCLE_V4_CHRONOLOGICAL else clock,
        report_level="audit", audit_sink="memory", audit_sink_path=None,
        funding_rate=0.0, use_funding=False, contract_size=1.0, leverage=1.0, fee_rate=0.0,
        instruments=None, qty_step=None, lot_size=None, slot_size=None, min_qty=None, min_notional=None)
    if clock == EVENT_LIFECYCLE_V3_NEXT_OPEN:
        with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
            api.execute_native_event_lifecycle(**options)
        return
    with pytest.raises(CapturedPlan) as caught:
        api.execute_native_event_lifecycle(**options)
    request = caught.value.request
    assert request.execution_contract_id == clock
    assert set(CAPABILITIES).issubset(request.required_capabilities) is (clock == EVENT_LIFECYCLE_V4_CHRONOLOGICAL)
    assert EVENT_LIFECYCLE_V4_CHRONOLOGICAL not in request.required_capabilities


@pytest.mark.parametrize("workload,mode,legacy_id", (
    (WorkloadClass.STATIC_COMMAND_TAPE, StrategyMode.STATIC_COMMANDS, "event_static_tape_v2_v3"),
    (WorkloadClass.PYTHON_CALLBACK, StrategyMode.PYTHON_CALLBACK_COMPAT, "event_python_callback_v2_v3"),
))
@pytest.mark.parametrize("clock", (*LEGACY_CLOCKS, EVENT_LIFECYCLE_V4_CHRONOLOGICAL))
def test_planner_resolves_workload_by_clock_with_mock_metadata(monkeypatch, workload, mode, legacy_id, clock):
    planner = import_module("quantbt.planning.resolve")
    original = planner.resolve_native_event_promotion
    seen = []
    def observe(context, **kwargs):
        seen.append(context)
        return original(context, **kwargs)
    monkeypatch.setattr(planner, "resolve_native_event_promotion", observe)
    status = wheel_status()
    capability = CapabilitySnapshot(available=True, compatible=True, executable=True,
        capabilities=tuple(status.capabilities.items()), semantic_descriptor=(), fingerprint="mock-metadata")
    request = BacktestRequest(endpoint_mode="orders", input_mode="orders", requested_backend="rust",
        execution_contract_id=clock, strategy_mode=mode, workload=workload, profile=RunProfile.AUDIT,
        report_level="audit", audit_sink="memory", symbols=("x",), required_capabilities=CAPABILITIES if clock == EVENT_LIFECYCLE_V4_CHRONOLOGICAL else ())
    if clock == EVENT_LIFECYCLE_V3_NEXT_OPEN:
        with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
            resolve_execution_plan(request, rust_capability_loader=forbidden, environment={})
        assert seen == []
        return
    plan = resolve_execution_plan(request, rust_capability_loader=lambda: capability, environment={})
    assert plan.backend.value == "rust"
    expected = "event_chronological_v4" if clock == EVENT_LIFECYCLE_V4_CHRONOLOGICAL else legacy_id
    assert len(seen) == 2 and all(context.workload_id == expected for context in seen)
    assert all(context.execution_contract_id == clock for context in seen)


@pytest.mark.parametrize("workload,mode", (
    (WorkloadClass.STATIC_COMMAND_TAPE, StrategyMode.STATIC_COMMANDS),
    (WorkloadClass.PYTHON_CALLBACK, StrategyMode.PYTHON_CALLBACK_COMPAT),
))
@pytest.mark.parametrize("policy", ("certified_only", "prefer_native", "prefer_compatibility"))
def test_planner_auto_v4_uses_chronology_workload_without_native_probe(monkeypatch, workload, mode, policy):
    planner = import_module("quantbt.planning.resolve")
    original = planner.resolve_native_event_promotion
    seen = []
    def observe(context, **kwargs):
        seen.append(context)
        return original(context, **kwargs)
    monkeypatch.setattr(planner, "resolve_native_event_promotion", observe)
    request = BacktestRequest(endpoint_mode="orders", input_mode="orders", requested_backend="auto",
        execution_contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL, strategy_mode=mode, workload=workload,
        profile=RunProfile.AUDIT, report_level="audit", audit_sink="memory", symbols=("x",),
        bars=1_000_000, backend_policy=policy, required_capabilities=CAPABILITIES)
    plan = resolve_execution_plan(request, rust_capability_loader=forbidden,
        environment={"QUANTBT_NATIVE_PROMOTION_MAX": "package"})
    assert plan.backend.value == "python"
    assert len(seen) == 1 and seen[0].workload_id == "event_chronological_v4"
    assert plan.promotion_rule_id is None


@pytest.mark.parametrize("workload,mode", (
    (WorkloadClass.STATIC_COMMAND_TAPE, StrategyMode.STATIC_COMMANDS),
    (WorkloadClass.PYTHON_CALLBACK, StrategyMode.PYTHON_CALLBACK_COMPAT),
))
@pytest.mark.parametrize("missing", CAPABILITIES)
def test_planner_explicit_v4_still_requires_each_raw_transport(workload, mode, missing):
    planner = import_module("quantbt.planning.resolve")
    status = wheel_status(missing=(missing,))
    capability = CapabilitySnapshot(available=True, compatible=True, executable=True,
        capabilities=tuple(status.capabilities.items()), semantic_descriptor=(), fingerprint="mock-metadata")
    request = BacktestRequest(endpoint_mode="orders", input_mode="orders", requested_backend="rust",
        execution_contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL, strategy_mode=mode, workload=workload,
        profile=RunProfile.AUDIT, report_level="audit", audit_sink="memory", symbols=("x",),
        required_capabilities=CAPABILITIES)
    with pytest.raises(planner.PlanningError, match=missing):
        resolve_execution_plan(request, rust_capability_loader=lambda: capability, environment={})


@pytest.mark.parametrize("workload,mode", (
    (WorkloadClass.SIGNAL_TAPE, StrategyMode.NATIVE_IR),
    (WorkloadClass.STATIC_COMMAND_TAPE, StrategyMode.PYTHON_CALLBACK_COMPAT),
))
@pytest.mark.parametrize("backend", ("auto", "python", "rust"))
def test_planner_unsupported_v4_modes_reject_before_native_probe(workload, mode, backend):
    planner = import_module("quantbt.planning.resolve")
    request = BacktestRequest(endpoint_mode="orders", input_mode="orders", requested_backend=backend,
        execution_contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL, strategy_mode=mode, workload=workload,
        profile=RunProfile.AUDIT, report_level="audit", audit_sink="memory", symbols=("x",),
        required_capabilities=CAPABILITIES)
    with pytest.raises(planner.PlanningError, match="chronological V4 supports only"):
        resolve_execution_plan(request, rust_capability_loader=forbidden, environment={})


@pytest.mark.parametrize("missing_batch", (False, True))
def test_static_rust_v4_requires_batch_before_existing_chronology_handoff(monkeypatch, missing_batch):
    idx = pd.date_range("2026-01-01", periods=2, freq="h", tz="UTC")
    chronology = ChronologicalOHLCV1(tuple(int(value) - 1 for value in idx.asi8), "OHLC")
    engine = routing.NativeEventBackend(routing.NativeEventConfig(
        account=AccountConfig(initial_capital=1000.0), native_backend="python", execution_contract=chronology))
    engine.config = replace(engine.config, native_backend="rust")
    observed = {"x": pd.Series(100.0, index=idx)}
    market = engine.prepare_market_arrays(idx, observed, observed, observed)
    status = wheel_status(missing=(BATCH_CAPABILITY,) if missing_batch else ())
    seen = {}
    def select(**kwargs):
        seen["selection"] = kwargs
        return bridge.resolve_native_event_backend(extension_status=status, environment={}, **kwargs)
    def quantities(**kwargs):
        seen["defer_notional"] = kwargs["defer_notional"]
        return (), {"changed_count": 0, "dropped_count": 0}
    marker = object()
    def handoff(owner, **kwargs):
        seen["handoff"] = True
        assert owner is engine
        assert kwargs["selection"].resolved == "rust" and kwargs["chronology"] is chronology
        return marker
    monkeypatch.setattr(routing, "resolve_native_event_backend", select)
    monkeypatch.setattr(engine, "_runtime_route_selection", lambda selection: selection)
    monkeypatch.setattr(engine, "_record_runtime_route", lambda selection: None)
    monkeypatch.setattr(engine, "_apply_command_quantity_constraints", quantities)
    monkeypatch.setattr(engine, "compile_order_commands", lambda **kwargs: SimpleNamespace())
    monkeypatch.setattr(import_module("quantbt.backends.native_event_chronological_public"), "run_static", handoff)
    kwargs = dict(datetime_index=idx, commands=(), closes={}, market_arrays=market,
        symbols=["x"], _prepared_opens_arr=np.full((2, 1), 100.0))
    if missing_batch:
        with pytest.raises(bridge.NativeEventRustBackendError, match="native_missing_capabilities"):
            engine.run_order_commands(**kwargs)
        assert "handoff" not in seen and "defer_notional" not in seen
    else:
        assert engine.run_order_commands(**kwargs) is marker
        assert seen["defer_notional"] is True and seen["handoff"] is True
    assert seen["selection"]["workload_id"] == "event_chronological_v4"
    assert set(STATIC_CAPABILITIES).issubset(seen["selection"]["required_capabilities"])


@pytest.mark.parametrize("missing_batch", (False, True))
def test_callback_rust_v4_declares_transports_without_callback_or_owner_creation(monkeypatch, missing_batch):
    idx = pd.date_range("2026-01-01", periods=2, freq="h", tz="UTC")
    chronology = ChronologicalOHLCV1(tuple(int(value) - 1 for value in idx.asi8), "OHLC")
    engine = routing.NativeEventBackend(routing.NativeEventConfig(
        account=AccountConfig(initial_capital=1000.0), native_backend="python",
        execution_contract=chronology, reactive_kernel_mode="single_pass", audit_mode="native_trace"))
    engine.config = replace(engine.config, native_backend="rust")
    status = wheel_status(missing=(BATCH_CAPABILITY,) if missing_batch else ())
    engine._backend_selection = resolve(status=status, mode="python_callback_compat")
    monkeypatch.setattr(engine, "_runtime_route_selection", lambda selection: selection)
    monkeypatch.setattr(engine, "_record_runtime_route", lambda selection: None)
    adapter = SimpleNamespace(requirements=SimpleNamespace(active_orders="none", context_mode="view"), strategy_id="routing-only")
    monkeypatch.setattr(routing.PreparedStrategyAdapter, "prepare", lambda strategy: adapter)
    monkeypatch.setattr(routing.NativeEventScoreRequirements, "from_strategy", lambda strategy, *, base: base)
    monkeypatch.setattr(engine, "_create_reactive_session", forbidden)
    def capture(request):
        raise CapturedPlan(request)
    monkeypatch.setattr(routing, "resolve_execution_plan", capture)
    observed = {"x": pd.Series(100.0, index=idx)}
    with pytest.raises(CapturedPlan) as caught:
        engine.run_strategy(
            datetime_index=idx, closes=observed, highs=observed, lows=observed, opens=observed,
            symbols=["x"], strategy=SimpleNamespace(on_bar=forbidden),
        )
    request = caught.value.request
    assert request.requested_backend == "rust"
    assert request.execution_contract_id == EVENT_LIFECYCLE_V4_CHRONOLOGICAL
    assert request.strategy_mode == StrategyMode.PYTHON_CALLBACK_COMPAT
    assert set(request.required_capabilities) == set(CAPABILITIES)


@pytest.mark.parametrize("override", (
    {"reactive_kernel_mode": "replay_certified"},
    {"reactive_runtime": "numeric_every_bar_v1"},
    {"audit_mode": "dual_run_sampled"},
    {"audit_mode": "verify_against_oracle"},
))
def test_v4_callback_rejects_hidden_or_unsupported_execution_before_preparation(monkeypatch, override):
    engine = routing.NativeEventBackend(routing.NativeEventConfig(
        account=AccountConfig(initial_capital=1000.0), native_backend="python",
        execution_contract=profile(), reactive_kernel_mode="single_pass", audit_mode="native_trace"))
    kwargs = {key: value for key, value in override.items() if key != "audit_mode"}
    if "audit_mode" in override:
        engine.config = replace(engine.config, audit_mode=override["audit_mode"])
    monkeypatch.setattr(engine, "_runtime_route_selection", lambda selection: selection)
    monkeypatch.setattr(engine, "_record_runtime_route", lambda selection: None)
    monkeypatch.setattr(routing.PreparedStrategyAdapter, "prepare", forbidden)
    monkeypatch.setattr(routing, "resolve_execution_plan", forbidden)
    with pytest.raises(NotImplementedError, match="without hidden replay"):
        engine.run_strategy(datetime_index=(), closes={}, strategy=SimpleNamespace(on_bar=forbidden), **kwargs)


@pytest.mark.parametrize("route", ("ir", "batch"))
def test_v4_unimplemented_routes_stay_guarded_without_preparation(monkeypatch, route):
    engine = routing.NativeEventBackend(routing.NativeEventConfig(
        account=AccountConfig(initial_capital=1000.0), native_backend="python", execution_contract=profile()))
    monkeypatch.setattr(engine, "prepare_market_arrays", forbidden)
    with pytest.raises(NotImplementedError, match="chronological V4"):
        if route == "ir":
            engine.prepare_native_strategy_ir(datetime_index=(), closes={}, program=None)
        elif route == "batch":
            engine.prepare_rust_batched_runner(datetime_index=pd.date_range("2026-01-01", periods=2, tz="UTC"), closes={})


@pytest.mark.parametrize("runtime", ("numeric_every_bar_v1", "numeric_sparse_wake_v1", "numeric_block_intent_v1"))
def test_v4_numeric_runtime_guard_remains(runtime):
    with pytest.raises(NotImplementedError, match="numeric"):
        routing.NativeEventConfig(account=AccountConfig(initial_capital=1000.0), native_backend="rust",
            execution_contract=profile(), reactive_runtime=runtime)


def test_v4_replay_guard_remains():
    with pytest.raises(NotImplementedError, match="replay"):
        routing.NativeEventConfig(account=AccountConfig(initial_capital=1000.0), native_backend="replay_certified",
            execution_contract=profile())
