"""Cold budget and transport contracts; fake wheels never execute accounting."""
import copy
from dataclasses import MISSING, FrozenInstanceError, asdict, fields
import pickle
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.backends.financial_observations import lower_financial_observation_plan
from quantbt.contracts._shared import ContractError, canonical_json, content_digest
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.core import financial_observations, financial_transport
from quantbt.core.financial_observations import FinancialObservationPlan, FinancialObservationPlanV2
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialReplayRequest, native_financial_module, run_financial_replay,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1, financial_component


V1_CAPS = ("financial_account_v1", "financial_envelope_v1", "financial_observations_v1")
V2_CAPS = (
    "financial_account_v1", "financial_envelope_v1",
    "financial_observation_budget_v2", "financial_observations_v1",
)
V1_PLAN_JSON = (
    '{"capture_events":true,"grid_times":[],"maximum_snapshots":100000,'
    '"opening_at":0,"schema_version":1}'
)
FINANCIAL_JSON_PREFIX = (
    '{"accounts":[0],"admission":"recorded_fact","as_of":10,"carry_bundle":null,'
    '"currencies":[{"principal_limit":0,"quantum":"1","rounding":"half_even"}],'
    '"fx":[null],"haircuts":[],"instruments":[],"locked_collateral":[],"marks":[],'
    '"maximum_operations":100000,"observation_plan":'
)
FINANCIAL_JSON_SUFFIX = (
    ',"opening_balances":[],"opening_positions":[],"opening_reservations":[],'
    '"opening_transfer_claims":[],"operations":[],"order_bundle":null,"product_bundle":null,'
    '"profile_revision":0,"reporting_currency":0,"retention":"score","risk_request":null,"schema_version":1}'
)


class Integer(int):
    pass


class ClockTuple(tuple):
    pass


class DerivedPlanV2(FinancialObservationPlanV2):
    def validate_horizon(self, as_of):
        raise AssertionError("subclass validators must not run")


def plan_v2(**changes):
    values = dict(opening_at=0, grid_times=(0, 5, 10))
    values.update(changes)
    return FinancialObservationPlanV2(**values)


def request(plan=None, *, as_of=10):
    return FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency("1"),), operations=(),
        as_of=as_of, reporting_currency=0, fx=(None,), observation_plan=plan,
    )


def transported(value, form):
    if form == "direct":
        return value
    envelope = FinancialExecutionRequestV1(financial=value)
    if form == "envelope":
        return envelope
    return dict(schema_version=1, financial=value, handshake=asdict(envelope.handshake))


def fake_wheel(monkeypatch, *, caps=V1_CAPS):
    native = SimpleNamespace(
        FINANCIAL_OBSERVATION_SCHEMA_VERSION=1, execute_count=0,
        last_request=None, result=object(),
        q121_boundary_descriptor=lambda: asdict(BoundaryHandshakeV1(required_capabilities=caps)),
    )

    def execute(value):
        native.execute_count += 1
        native.last_request = value
        return native.result

    native.run_financial_account_v1 = execute
    monkeypatch.setitem(sys.modules, "_quantbt_native", native)
    return native


def test_v1_dataclass_defaults_reduce_and_literal_lowering_are_unchanged():
    value = FinancialObservationPlan(opening_at=0)
    assert tuple((item.name, item.default, item.init, item.kw_only) for item in fields(value)) == (
        ("opening_at", MISSING, True, True),
        ("grid_times", (), True, True),
        ("capture_events", True, True, True),
        ("maximum_snapshots", 100_000, True, True),
        ("schema_version", 1, False, True),
    )
    assert value.__reduce__() == (financial_observations._restore_plan, (0, (), True, 100_000))
    assert canonical_json(value) == V1_PLAN_JSON
    lowered = lower_financial_observation_plan(value, as_of=10)
    assert dict(lowered) == {
        "schema_version": 1, "opening_at": 0, "grid_times": (),
        "capture_events": True, "maximum_snapshots": 100_000,
    }
    assert tuple(lowered) == (
        "schema_version", "opening_at", "grid_times", "capture_events", "maximum_snapshots",
    )
    assert canonical_json(lowered) == V1_PLAN_JSON
    assert not hasattr(value, "maximum_cells")


@pytest.mark.parametrize("enabled,digest", [
    (False, "6508eaafc2a87f1b8e9612f0b947044f76150e326e4019ecfecef799b15ac3e9"),
    (True, "b56a57d58ba456906b73a600a016ab0b74e449dea6d0f9a5c05239b1a65ea2b0"),
])
def test_v1_request_and_envelope_literal_canonical_identity(enabled, digest):
    value = request(FinancialObservationPlan(opening_at=0) if enabled else None)
    assert tuple(item.name for item in fields(value)) == (
        "accounts", "currencies", "operations", "as_of", "reporting_currency", "fx",
        "instruments", "opening_balances", "opening_positions", "opening_reservations",
        "opening_transfer_claims", "marks", "haircuts", "locked_collateral",
        "profile_revision", "admission", "retention", "maximum_operations", "carry_bundle",
        "product_bundle", "risk_request", "order_bundle", "observation_plan", "schema_version",
    )
    financial_json = FINANCIAL_JSON_PREFIX + (V1_PLAN_JSON if enabled else "null") + FINANCIAL_JSON_SUFFIX
    assert canonical_json(value) == financial_json
    capabilities = (
        '["financial_account_v1","financial_envelope_v1","financial_observations_v1"]'
        if enabled else '["financial_account_v1","financial_envelope_v1"]'
    )
    literal = (
        '{"financial":' + financial_json
        + ',"handshake":{"core_abi":"0.5","data_schema":"quantbt.data_capability_manifest.v1",'
        '"instrument_schema":"quantbt.instrument_definition.v1","native_api":"0.4",'
        '"numeric_policy":"quantbt.numeric_policy.v1","request_schema":"quantbt.execution_request.q121.v1",'
        '"required_capabilities":' + capabilities
        + ',"result_schema":"quantbt.execution_result.q121.v1"},"schema_version":1}'
    )
    envelope = FinancialExecutionRequestV1(financial=value)
    assert canonical_json(envelope) == literal
    assert content_digest(envelope) == digest
    assert BoundaryHandshakeV1().required_capabilities == ()


def test_v2_is_separate_frozen_slotted_and_keyword_only_with_its_own_defaults():
    value = FinancialObservationPlanV2(opening_at=0)
    assert not isinstance(value, FinancialObservationPlan)
    assert value.grid_times == () and value.capture_events is True
    assert value.maximum_snapshots == 200_000 and value.maximum_cells == 2_000_000
    assert value.schema_version == 2 and not hasattr(value, "__dict__")
    assert "FinancialObservationPlanV2" in financial_observations.__all__
    with pytest.raises(TypeError):
        FinancialObservationPlanV2(0)
    with pytest.raises(TypeError):
        FinancialObservationPlanV2(opening_at=0, schema_version=2)
    for name in ("opening_at", "grid_times", "capture_events", "maximum_snapshots", "maximum_cells", "schema_version"):
        with pytest.raises(FrozenInstanceError):
            setattr(value, name, None)


@pytest.mark.parametrize("name", ["maximum_snapshots", "maximum_cells"])
@pytest.mark.parametrize("value", [True, False, 2.0, np.int64(2), Integer(2), "2", None])
def test_v2_caps_require_exact_python_ints(name, value):
    with pytest.raises(TypeError, match=name):
        plan_v2(**{name: value})


@pytest.mark.parametrize("name,value", [
    ("maximum_snapshots", -1), ("maximum_snapshots", 0), ("maximum_snapshots", 1),
    ("maximum_snapshots", 200_001), ("maximum_snapshots", 1 << 63),
    ("maximum_cells", -1), ("maximum_cells", 0), ("maximum_cells", 2_000_001),
    ("maximum_cells", 1 << 63),
])
def test_v2_caps_reject_out_of_range_values(name, value):
    with pytest.raises(ValueError, match=name):
        plan_v2(**{name: value})


@pytest.mark.parametrize("snapshots,cells", [(2, 1), (100_001, 1_000_001), (200_000, 2_000_000)])
def test_v2_cap_boundaries_lower_without_inferred_native_cell_accounting(snapshots, cells):
    value = plan_v2(grid_times=(), maximum_snapshots=snapshots, maximum_cells=cells)
    assert dict(lower_financial_observation_plan(value, as_of=0)) == {
        "schema_version": 2, "opening_at": 0, "grid_times": (), "capture_events": True,
        "maximum_snapshots": snapshots, "maximum_cells": cells,
    }


@pytest.mark.parametrize("value", [True, False, 0.0, np.int64(0), Integer(0), None])
@pytest.mark.parametrize("name", ["opening_at", "grid_times"])
def test_v2_clocks_require_exact_python_ints(name, value):
    with pytest.raises(TypeError):
        plan_v2(**{name: (value,) if name == "grid_times" else value})


@pytest.mark.parametrize("name,value", [
    ("opening_at", -(1 << 63) - 1), ("opening_at", 1 << 63),
    ("grid_times", (-(1 << 63) - 1,)), ("grid_times", (1 << 63,)),
])
def test_v2_clocks_must_fit_signed_i64(name, value):
    with pytest.raises(ValueError, match="int64"):
        plan_v2(**{name: value})


@pytest.mark.parametrize("value", [[0, 5], None, ClockTuple((0, 5))])
def test_v2_requires_an_exact_immutable_grid_tuple(value):
    with pytest.raises(TypeError, match="immutable tuple"):
        plan_v2(grid_times=value)


@pytest.mark.parametrize("value", [0, 1, None, np.bool_(True)])
def test_v2_capture_events_requires_exact_bool(value):
    with pytest.raises(TypeError, match="capture_events"):
        plan_v2(capture_events=value)


@pytest.mark.parametrize("changes,reason", [
    ({"grid_times": (-1, 5)}, "opening_at"),
    ({"grid_times": (0, 0)}, "strictly increasing"),
    ({"grid_times": (5, 0)}, "strictly increasing"),
    ({"maximum_snapshots": 4}, "maximum_snapshots"),
])
def test_v2_preserves_v1_grid_order_and_capacity_rules(changes, reason):
    with pytest.raises(ValueError, match=reason):
        plan_v2(**changes)


@pytest.mark.parametrize("as_of", [True, 10.0, np.int64(10), Integer(10), -(1 << 63) - 1, 1 << 63, -1, 9])
def test_v2_horizon_rejects_invalid_or_early_request_clocks(as_of):
    with pytest.raises((TypeError, ValueError)):
        lower_financial_observation_plan(plan_v2(), as_of=as_of)


def test_v2_exact_capacity_equal_boundaries_and_i64_extremes():
    assert plan_v2(grid_times=(), maximum_snapshots=2).validate_horizon(0) is None
    assert plan_v2(maximum_snapshots=5).validate_horizon(10) is None
    with pytest.raises(ValueError, match="opening_at"):
        plan_v2(opening_at=11, grid_times=()).validate_horizon(10)
    value = plan_v2(opening_at=-(1 << 63), grid_times=(-(1 << 63), (1 << 63) - 1))
    assert lower_financial_observation_plan(value, as_of=(1 << 63) - 1)["grid_times"] == value.grid_times


def test_v2_grid_ownership_and_lowering_are_immutable_without_a_transport_envelope():
    source = [0, 5, 10]
    value = plan_v2(grid_times=tuple(source), capture_events=False, maximum_snapshots=12, maximum_cells=42)
    lowered = lower_financial_observation_plan(value, as_of=10)
    source[:] = [99]
    assert value.grid_times == (0, 5, 10)
    assert lowered["grid_times"] is value.grid_times
    assert dict(lowered) == {
        "schema_version": 2, "opening_at": 0, "grid_times": (0, 5, 10),
        "capture_events": False, "maximum_snapshots": 12, "maximum_cells": 42,
    }
    with pytest.raises(TypeError):
        lowered["maximum_cells"] = 1
    assert lower_financial_observation_plan(None, as_of=object()) is None


@pytest.mark.parametrize("transform", [copy.copy, copy.deepcopy])
def test_v2_copy_preserves_exact_type_and_frozen_values(transform):
    value = plan_v2(capture_events=False, maximum_snapshots=12, maximum_cells=42)
    restored = transform(value)
    assert type(restored) is FinancialObservationPlanV2 and restored == value
    assert type(restored.grid_times) is tuple
    with pytest.raises(FrozenInstanceError):
        restored.maximum_cells = 1


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_v2_pickle_roundtrip_revalidates_and_preserves_budget(protocol):
    value = plan_v2(capture_events=False, maximum_snapshots=12, maximum_cells=42)
    restored = pickle.loads(pickle.dumps(value, protocol=protocol))
    assert type(restored) is FinancialObservationPlanV2 and restored == value
    restored.validate_horizon(10)
    with pytest.raises(FrozenInstanceError):
        restored.grid_times = ()


@pytest.mark.parametrize("name,value", [
    ("maximum_snapshots", True), ("maximum_cells", False),
    ("opening_at", True), ("grid_times", (10, 5)),
    ("capture_events", 1), ("schema_version", 1), ("schema_version", 2.0),
])
def test_v2_horizon_and_native_preflight_revalidate_tampered_state(monkeypatch, name, value):
    native = fake_wheel(monkeypatch)
    native.FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION = 2
    plan = plan_v2()
    object.__setattr__(plan, name, value)
    with pytest.raises((TypeError, ValueError)):
        lower_financial_observation_plan(plan, as_of=10)
    with pytest.raises((TypeError, ValueError)):
        run_financial_replay(request(plan))
    assert native.execute_count == 0


@pytest.mark.parametrize("transform", [copy.deepcopy, lambda value: pickle.loads(pickle.dumps(value))])
def test_v2_restore_does_not_bypass_cap_validation(transform):
    value = plan_v2()
    object.__setattr__(value, "maximum_cells", 2_000_001)
    with pytest.raises(ValueError, match="maximum_cells"):
        transform(value)


@pytest.mark.parametrize("value", [DerivedPlanV2(opening_at=0), {}, (), False, object()])
def test_v2_lowering_and_native_preflight_reject_nonexact_plan_types(monkeypatch, value):
    native = fake_wheel(monkeypatch)
    native.FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION = 2
    with pytest.raises(TypeError, match="FinancialObservationPlan"):
        lower_financial_observation_plan(value, as_of=10)
    with pytest.raises(TypeError, match="FinancialObservationPlan"):
        run_financial_replay(request(value))
    assert native.execute_count == 0


@pytest.mark.parametrize("form", ["direct", "envelope", "mapping"])
def test_old_wheel_rejects_v2_before_mutating_execute_but_still_accepts_v1(monkeypatch, form):
    native = fake_wheel(monkeypatch)
    value = transported(request(plan_v2()), form)
    error, reason = (RuntimeError, "budget v2") if form == "direct" else (ContractError, "MISSING_NATIVE_CAPABILITY")
    with pytest.raises(error, match=reason):
        run_financial_replay(value)
    assert native.execute_count == 0 and native.last_request is None
    legacy = transported(request(FinancialObservationPlan(opening_at=0)), form)
    assert native_financial_module(legacy) is native
    assert native.execute_count == 0
    assert run_financial_replay(legacy) is native.result
    assert native.execute_count == 1 and native.last_request is legacy


@pytest.mark.parametrize("form", ["direct", "envelope", "mapping"])
def test_new_wheel_accepts_v2_without_changing_dispatch_identity(monkeypatch, form):
    native = fake_wheel(monkeypatch, caps=V2_CAPS)
    native.FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION = 2
    value = transported(request(plan_v2()), form)
    assert native_financial_module(value) is native
    assert native.execute_count == 0
    assert run_financial_replay(value) is native.result
    assert native.execute_count == 1 and native.last_request is value


@pytest.mark.parametrize("name,value", [
    ("FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION", None),
    ("FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION", True),
    ("FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION", 1),
    ("FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION", 3),
    ("FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION", 2.0),
    ("FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION", np.int64(2)),
    ("FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION", Integer(2)),
    ("FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION", "2"),
    ("FINANCIAL_OBSERVATION_SCHEMA_VERSION", None),
    ("FINANCIAL_OBSERVATION_SCHEMA_VERSION", True),
    ("FINANCIAL_OBSERVATION_SCHEMA_VERSION", 2),
    ("FINANCIAL_OBSERVATION_SCHEMA_VERSION", 1.0),
    ("FINANCIAL_OBSERVATION_SCHEMA_VERSION", np.int64(1)),
    ("FINANCIAL_OBSERVATION_SCHEMA_VERSION", Integer(1)),
    ("FINANCIAL_OBSERVATION_SCHEMA_VERSION", "1"),
])
def test_v2_requires_exact_native_budget_2_and_output_1(monkeypatch, name, value):
    native = fake_wheel(monkeypatch, caps=V2_CAPS)
    native.FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION = 2
    setattr(native, name, value)
    with pytest.raises(RuntimeError, match="budget v2"):
        run_financial_replay(request(plan_v2()))
    assert native.execute_count == 0


@pytest.mark.parametrize("name", ["FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION", "FINANCIAL_OBSERVATION_SCHEMA_VERSION"])
def test_v2_descriptor_support_cannot_replace_required_native_constants(monkeypatch, name):
    native = fake_wheel(monkeypatch, caps=V2_CAPS)
    native.FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION = 2
    delattr(native, name)
    with pytest.raises(RuntimeError, match="budget v2"):
        run_financial_replay(transported(request(plan_v2()), "envelope"))
    assert native.execute_count == 0


def test_v2_envelope_and_mapping_require_exactly_both_observation_capabilities():
    value = request(plan_v2())
    envelope = FinancialExecutionRequestV1(financial=value)
    assert envelope.schema_version == 1 and envelope.financial is value
    assert envelope.handshake.required_capabilities == V2_CAPS
    assert FinancialObservationPlanV2 in financial_transport._component_contracts()
    envelope.validate_components()
    for handshake in (envelope.handshake, asdict(envelope.handshake)):
        restored = FinancialExecutionRequestV1.from_mapping(dict(
            schema_version=1, financial=value, handshake=handshake,
        ))
        assert restored.financial is value and financial_component(restored) is value
        assert restored.handshake.required_capabilities == V2_CAPS
        restored.validate_components()


@pytest.mark.parametrize("missing", ["financial_observation_budget_v2", "financial_observations_v1"])
def test_v2_envelope_cannot_drop_either_observation_requirement(missing):
    handshake = BoundaryHandshakeV1(required_capabilities=tuple(cap for cap in V2_CAPS if cap != missing))
    with pytest.raises(ContractError, match=missing):
        FinancialExecutionRequestV1(financial=request(plan_v2()), handshake=handshake)
    with pytest.raises(ContractError, match=missing):
        FinancialExecutionRequestV1.from_mapping(dict(
            schema_version=1, financial=request(plan_v2()), handshake=asdict(handshake),
        ))


@pytest.mark.parametrize("version", [None, True, 1, 2.0, np.int64(2), Integer(2), "2", 3])
def test_v2_transport_requires_exact_schema_2_on_the_exact_v2_record(version):
    value = plan_v2()
    envelope = FinancialExecutionRequestV1(financial=request(value))
    object.__setattr__(value, "schema_version", version)
    with pytest.raises(ContractError, match="expected version 2"):
        envelope.validate_components()
    with pytest.raises(ContractError, match="expected version 2"):
        FinancialExecutionRequestV1.from_mapping(dict(
            schema_version=1, financial=envelope.financial, handshake=asdict(envelope.handshake),
        ))


def test_v2_transport_exception_does_not_allow_other_v1_roots_to_use_schema_2():
    legacy = FinancialObservationPlan(opening_at=0)
    object.__setattr__(legacy, "schema_version", 2)
    with pytest.raises(ContractError, match="expected version 1"):
        FinancialExecutionRequestV1(financial=request(legacy))
    value = request(plan_v2())
    object.__setattr__(value, "schema_version", 2)
    with pytest.raises(ContractError, match="expected version 1"):
        FinancialExecutionRequestV1(financial=value)
    with pytest.raises(ContractError, match="expected exact FinancialObservationPlan"):
        FinancialExecutionRequestV1(financial=request(DerivedPlanV2(opening_at=0)))


@pytest.mark.parametrize("name,value", [("maximum_cells", True), ("opening_at", 0.0), ("grid_times", [0])])
def test_v2_deep_component_walk_retains_strict_field_types(name, value):
    plan = plan_v2()
    envelope = FinancialExecutionRequestV1(financial=request(plan))
    object.__setattr__(plan, name, value)
    with pytest.raises(ContractError, match="INVALID_FINANCIAL_COMPONENT"):
        envelope.validate_components()


@pytest.mark.parametrize("transform", [copy.copy, copy.deepcopy, lambda value: pickle.loads(pickle.dumps(value))])
def test_v2_envelope_copy_and_pickle_keep_schema_and_capabilities(transform):
    value = FinancialExecutionRequestV1(financial=request(plan_v2(maximum_cells=42)))
    restored = transform(value)
    assert restored == value and type(restored) is FinancialExecutionRequestV1
    assert type(restored.financial.observation_plan) is FinancialObservationPlanV2
    assert restored.handshake.required_capabilities == V2_CAPS
    restored.validate_components()
