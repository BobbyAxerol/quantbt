"""Pure audit-input witnesses; no SDK initialization, native account or JIT.

The parent source harness supplies no-runtime quantbt package namespaces. Native
boundary tests install only synthetic modules and never execute their runners.
"""
import builtins
from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, asdict, fields, replace
import inspect
import pickle
import sys
from types import ModuleType

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.core import financial_audit as audit, financial_transport as transport
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOpeningReservation,
    FinancialOpeningTransferClaim, FinancialOperation, FinancialPrice,
    FinancialReplayRequest, native_financial_module,
)
from quantbt.core.product_lifecycle import ProductBundle


I64_MIN, I64_MAX, U64_MAX = -(1 << 63), (1 << 63) - 1, (1 << 64) - 1
ROW_CAPS = (
    "maximum_operations", "maximum_cash_postings", "maximum_position_postings",
    "maximum_state_cells", "maximum_auxiliary_rows",
)
LEGACY_FIELDS = (
    "accounts", "currencies", "operations", "as_of", "reporting_currency", "fx",
    "instruments", "opening_balances", "opening_positions", "opening_reservations",
    "opening_transfer_claims", "marks", "haircuts", "locked_collateral",
    "profile_revision", "admission", "retention", "maximum_operations", "carry_bundle",
    "product_bundle", "risk_request", "order_bundle", "observation_plan", "schema_version",
)


class Integer(int):
    pass


class Text(str):
    pass


def plan(**changes):
    return FinancialAuditPlanV1(**(dict(opening_at=0,
        maximum_operations=100, maximum_cash_postings=200, maximum_position_postings=300,
        maximum_state_cells=400, maximum_auxiliary_rows=500) | changes))


def legacy(**changes):
    return FinancialReplayRequest(**(dict(accounts=(0,), currencies=(FinancialCurrency("0.01"),),
        operations=(), as_of=10, reporting_currency=0, fx=(FinancialPrice(1.0, 0, 0),)) | changes))


def audited(**changes):
    audit_plan = changes.pop("audit_plan", None)
    return FinancialAuditedReplayRequestV2.from_financial(legacy(retention="audit", **changes),
        audit_plan=plan() if audit_plan is None else audit_plan)


def wire(component, route):
    if route == "raw":
        return component
    envelope = transport.FinancialExecutionRequestV1(financial=component)
    if route == "envelope":
        return envelope
    return dict(schema_version=1, financial=component, handshake=asdict(envelope.handshake))


@pytest.fixture
def forbid_native_import(monkeypatch):
    original = builtins.__import__
    attempted = []

    def guarded(name, *args, **kwargs):
        if name.split(".")[0] in {"_quantbt_native", "quantbt_native", "numba", "optuna"}:
            attempted.append(name)
            pytest.fail("invalid audit input reached native/JIT import: " + name)
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    return attempted


def test_legacy_fields_slots_defaults_and_asdict_are_unchanged():
    value = legacy()
    assert tuple(item.name for item in fields(FinancialReplayRequest)) == LEGACY_FIELDS
    assert FinancialReplayRequest.__slots__ == LEGACY_FIELDS
    assert tuple(asdict(value)) == LEGACY_FIELDS
    assert asdict(value) == dict(accounts=(0,), currencies=(dict(quantum="0.01",
        rounding="half_even", principal_limit=0),), operations=(), as_of=10,
        reporting_currency=0, fx=(dict(value=1.0, economic_at=0, available_at=0,
        revision=0, maximum_age_ns=0),), instruments=(), opening_balances=(),
        opening_positions=(), opening_reservations=(), opening_transfer_claims=(), marks=(),
        haircuts=(), locked_collateral=(), profile_revision=0, admission="recorded_fact",
        retention="score", maximum_operations=100_000, carry_bundle=None, product_bundle=None,
        risk_request=None, order_bundle=None, observation_plan=None, schema_version=1)
    assert value.__getstate__() == [getattr(value, name) for name in LEGACY_FIELDS]
    assert not hasattr(value, "audit_plan") and not hasattr(value, "__dict__")
    assert inspect.signature(FinancialReplayRequest).parameters["accounts"].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    assert FinancialReplayRequest((0,), (), (), 0, 0, ()).retention == "score"
    assert fields(FinancialReplayRequest)[-1].init is False


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_legacy_pickle_shape_and_defaults_remain_legacy(protocol):
    value = legacy()
    restored = pickle.loads(pickle.dumps(value, protocol=protocol))
    assert type(restored) is FinancialReplayRequest
    assert restored == value and asdict(restored) == asdict(value)
    assert restored.__getstate__() == value.__getstate__()
    assert not hasattr(restored, "audit_plan") and restored.retention == "score"


def test_plan_is_frozen_slotted_keyword_only_and_has_explicit_budgets():
    value = plan()
    assert value.schema_version == 1 and value.page_rows == 64 and value.maximum_page_cells == 4096
    assert not hasattr(value, "__dict__")
    parameters = inspect.signature(FinancialAuditPlanV1).parameters
    for name in ("opening_at", *ROW_CAPS):
        assert parameters[name].default is inspect.Parameter.empty
        assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
        values = {item.name: getattr(value, item.name) for item in fields(value) if item.init}
        del values[name]
        with pytest.raises(TypeError):
            FinancialAuditPlanV1(**values)
    with pytest.raises(TypeError):
        FinancialAuditPlanV1(0)
    with pytest.raises(TypeError):
        plan(schema_version=1)
    for item in fields(value):
        with pytest.raises(FrozenInstanceError):
            setattr(value, item.name, None)


@pytest.mark.parametrize("name", (*ROW_CAPS, "page_rows", "maximum_page_cells", "opening_at"))
@pytest.mark.parametrize("value", [True, False, 1.0, "1", None, Integer(1)])
def test_plan_numbers_require_exact_ints(name, value):
    with pytest.raises(TypeError, match=name):
        plan(**{name: value})


@pytest.mark.parametrize("name", ROW_CAPS)
@pytest.mark.parametrize("value", [0, -1, 1 << 64])
def test_capture_caps_reject_nonpositive_and_unrepresentable_counts(name, value):
    with pytest.raises(ValueError, match=name):
        plan(**{name: value})


@pytest.mark.parametrize("name", ROW_CAPS)
@pytest.mark.parametrize("value", [1, U64_MAX])
def test_capture_caps_preserve_exact_uint64_boundaries(name, value):
    value_plan = plan(**{name: value})
    assert getattr(value_plan, name) == value
    assert getattr(pickle.loads(pickle.dumps(value_plan)), name) == value


@pytest.mark.parametrize("name,value", [
    ("page_rows", 0), ("page_rows", -1), ("page_rows", 65),
    ("maximum_page_cells", 0), ("maximum_page_cells", -1), ("maximum_page_cells", 4097),
    ("opening_at", I64_MIN - 1), ("opening_at", I64_MAX + 1),
])
def test_page_and_clock_limits_reject_instead_of_clamping(name, value):
    with pytest.raises(ValueError, match=name):
        plan(**{name: value})


@pytest.mark.parametrize("rows,cells", [(1, 1), (17, 87), (64, 4096)])
def test_page_budgets_are_preserved_without_inferred_row_width(rows, cells):
    value = plan(page_rows=rows, maximum_page_cells=cells)
    assert (value.page_rows, value.maximum_page_cells) == (rows, cells)


@pytest.mark.parametrize("opening,as_of", [(I64_MIN, I64_MIN), (I64_MIN, I64_MAX), (I64_MAX, I64_MAX)])
def test_signed_opening_clock_boundaries_and_equal_horizon(opening, as_of):
    value = audited(audit_plan=plan(opening_at=opening), as_of=as_of)
    assert value.audit_plan.opening_at == opening
    assert audit.required_capabilities(value) == (audit.CAPABILITY,)


@pytest.mark.parametrize("as_of", [True, False, 10.0, "10", Integer(10), None])
def test_horizon_requires_exact_int_before_dispatch(as_of, forbid_native_import):
    with pytest.raises(TypeError, match="as_of"):
        audited(as_of=as_of)
    assert not forbid_native_import


@pytest.mark.parametrize("as_of", [I64_MIN - 1, I64_MAX + 1])
def test_horizon_requires_int64(as_of):
    with pytest.raises(ValueError, match="as_of"):
        audited(as_of=as_of)


def test_future_opening_clock_is_not_inferred_from_operations():
    with pytest.raises(ValueError, match="opening_at.*as_of"):
        audited(audit_plan=plan(opening_at=11), as_of=10)


def test_v2_is_a_separate_frozen_slotted_keyword_only_schema():
    value = audited()
    assert isinstance(value, FinancialReplayRequest)
    assert type(value) is FinancialAuditedReplayRequestV2 and value.schema_version == 2
    assert not hasattr(value, "__dict__")
    assert tuple(item.name for item in fields(value)) == (*LEGACY_FIELDS, "audit_plan")
    assert asdict(value)["audit_plan"] == asdict(value.audit_plan)
    assert all(parameter.kind in (inspect.Parameter.KEYWORD_ONLY, inspect.Parameter.VAR_KEYWORD)
        for parameter in inspect.signature(FinancialAuditedReplayRequestV2).parameters.values())
    with pytest.raises(TypeError):
        FinancialAuditedReplayRequestV2((0,), (), (), 0, 0, (), audit_plan=plan())
    with pytest.raises(TypeError):
        FinancialAuditedReplayRequestV2(accounts=(), currencies=(), operations=(), as_of=0,
            reporting_currency=0, fx=(), retention="audit")
    with pytest.raises(TypeError):
        FinancialAuditedReplayRequestV2(audit_plan=plan(), schema_version=2)
    for item in fields(value):
        with pytest.raises(FrozenInstanceError):
            setattr(value, item.name, None)
    assert fields(FinancialReplayRequest)[-1].default == 1
    assert fields(FinancialAuditedReplayRequestV2)[-2].default == 2


@pytest.mark.parametrize("retention", ["score", "compact", "minimal", "standard", "", None, Text("audit")])
def test_complete_audit_requires_explicit_audit_retention(retention):
    original = legacy(retention=retention)
    with pytest.raises(ValueError, match="retention='audit'"):
        FinancialAuditedReplayRequestV2.from_financial(original, audit_plan=plan())
    assert original.retention is retention


def test_direct_v2_constructor_does_not_change_legacy_score_default():
    with pytest.raises(ValueError, match="retention='audit'"):
        FinancialAuditedReplayRequestV2(accounts=(), currencies=(), operations=(), as_of=0,
            reporting_currency=0, fx=(), audit_plan=plan())
    assert legacy().retention == "score"


@pytest.mark.parametrize("value", [None, {}, object(), FinancialObservationPlan(opening_at=0)])
def test_request_requires_exact_audit_plan(value):
    with pytest.raises(TypeError, match="exact FinancialAuditPlanV1"):
        FinancialAuditedReplayRequestV2.from_financial(legacy(retention="audit"), audit_plan=value)


def test_from_financial_shares_every_immutable_component_without_deepcopy(monkeypatch):
    replacement = FinancialOperation(U64_MAX, U64_MAX - 1, "position_fill", (0, 0, -1), 1, 2,
        price="123456789.000000000000000001", fees=((0, 7, U64_MAX - 2),), resources=((0, 9),))
    operation = FinancialOperation(7, 8, "correction", (6,), 1, 3, replacement=replacement)
    original = legacy(retention="audit", operations=(operation,),
        instruments=(FinancialInstrument(0, "1"),),
        opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 1, 2.0, 0),),
        opening_reservations=(FinancialOpeningReservation(1, 0, 2, 3, ((0, 9),)),),
        opening_transfer_claims=(FinancialOpeningTransferClaim(4, 0, 1, 0, 5),),
        marks=(FinancialPrice(2.0, 0, 0),), haircuts=(0.9,), locked_collateral=(False,),
        carry_bundle=CarryBundle(()), product_bundle=ProductBundle(()),
        observation_plan=FinancialObservationPlan(opening_at=0))
    expected = asdict(original)

    def no_copy(*args):
        pytest.fail("from_financial must not deep-copy financial components")

    monkeypatch.setattr(FinancialOperation, "__deepcopy__", no_copy, raising=False)
    audit_plan = plan()
    value = FinancialAuditedReplayRequestV2.from_financial(original, audit_plan=audit_plan)
    assert value.audit_plan is audit_plan
    for item in fields(original):
        if item.init:
            assert getattr(value, item.name) is getattr(original, item.name)
    assert value.operations[0].replacement is replacement
    assert value.operations[0].replacement.operation_id == U64_MAX
    assert original.schema_version == 1
    envelope = transport.FinancialExecutionRequestV1(financial=value)
    envelope.validate_components()
    assert envelope.financial is value
    # asdict's ordinary copy semantics are unchanged; the helper did not invoke it.
    monkeypatch.undo()
    assert asdict(original) == expected
    assert asdict(value) == (expected | dict(schema_version=2, audit_plan=asdict(audit_plan)))


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_new_plan_request_and_envelope_pickle_roundtrip(protocol):
    value = audited()
    envelope = transport.FinancialExecutionRequestV1(financial=value)
    for original in (value.audit_plan, value, envelope):
        restored = pickle.loads(pickle.dumps(original, protocol=protocol))
        assert type(restored) is type(original) and restored == original
        assert asdict(restored) == asdict(original)
        if type(restored) is transport.FinancialExecutionRequestV1:
            restored.validate_components()


@pytest.mark.parametrize("copier", [copy, deepcopy])
def test_copy_and_dataclass_replace_keep_the_explicit_contract(copier):
    value = audited()
    restored = copier(value)
    assert restored == value and restored.schema_version == 2
    assert replace(restored, as_of=20).as_of == 20
    with pytest.raises(ValueError, match="retention"):
        replace(restored, retention="score")
    with pytest.raises(ValueError, match="opening_at"):
        replace(restored, audit_plan=plan(opening_at=21))


def test_restore_functions_revalidate_instead_of_bypassing_constructors():
    values = {item.name: getattr(plan(), item.name) for item in fields(FinancialAuditPlanV1) if item.init}
    with pytest.raises(ValueError, match="maximum_auxiliary_rows"):
        audit._restore_plan(values | dict(maximum_auxiliary_rows=0))
    value = audited()
    values = {item.name: getattr(value, item.name) for item in fields(value) if item.init}
    with pytest.raises(ValueError, match="retention"):
        audit._restore_request(values | dict(retention="score"))


def test_v2_and_plan_are_registered_as_exact_schema_tree_types():
    contracts = transport._component_contracts()
    assert FinancialAuditPlanV1 in contracts and FinancialAuditedReplayRequestV2 in contracts
    value = audited()
    envelope = transport.FinancialExecutionRequestV1(financial=value)
    envelope.validate_components()
    assert envelope.schema_version == 1 and value.schema_version == 2 and value.audit_plan.schema_version == 1
    assert envelope.handshake.required_capabilities == (
        "financial_account_v1", "financial_envelope_v1", audit.CAPABILITY)
    assert transport.financial_component(envelope) is value
    assert transport.financial_component(value) is value


@pytest.mark.parametrize("route", ["raw", "envelope", "mapping"])
@pytest.mark.parametrize("name,value", [
    ("schema_version", 1), ("schema_version", True), ("as_of", True),
    ("as_of", I64_MAX + 1), ("as_of", -1), ("retention", "score"),
    ("audit_plan", {}), ("audit_plan", None), ("accounts", [0]),
    ("accounts", (Integer(0),)), ("currencies", []), ("operations", []),
    ("opening_positions", ((0, 0, 1, 2.0),)), ("reporting_currency", False),
])
def test_tampered_request_rejected_before_native_import(route, name, value, forbid_native_import):
    component = audited()
    request = wire(component, route)
    object.__setattr__(component, name, value)
    with pytest.raises((ContractError, ValueError, TypeError)):
        native_financial_module(request)
    assert not forbid_native_import


@pytest.mark.parametrize("route", ["raw", "envelope", "mapping"])
@pytest.mark.parametrize("name,value", [
    ("schema_version", 2), ("schema_version", True), ("opening_at", 11),
    ("opening_at", True), ("maximum_operations", 0), ("maximum_cash_postings", 1.0),
    ("maximum_position_postings", False), ("maximum_state_cells", -1),
    ("maximum_auxiliary_rows", 0), ("page_rows", 65), ("maximum_page_cells", 4097),
])
def test_tampered_plan_rechecked_before_native_import(route, name, value, forbid_native_import):
    component = audited()
    request = wire(component, route)
    object.__setattr__(component.audit_plan, name, value)
    with pytest.raises((ContractError, ValueError, TypeError)):
        native_financial_module(request)
    assert not forbid_native_import


@pytest.mark.parametrize("target,name", [("plan", "maximum_auxiliary_rows"), ("request", "operations")])
def test_incomplete_slotted_state_is_a_contract_failure(target, name, forbid_native_import):
    component = audited()
    object.__delattr__(component.audit_plan if target == "plan" else component, name)
    with pytest.raises(ContractError, match="incomplete field state"):
        native_financial_module(component)
    assert not forbid_native_import


def test_recursive_operation_tampering_is_checked_without_restatement(forbid_native_import):
    operation = FinancialOperation(1, 1, "correction", (2,), 0, 0)
    component = audited(operations=(operation,))
    object.__setattr__(operation, "replacement", operation)
    with pytest.raises(ContractError, match="cyclic"):
        native_financial_module(component)
    assert not forbid_native_import


def test_plan_subclasses_do_not_gain_the_typed_contract():
    class Other(FinancialAuditPlanV1):
        pass

    with pytest.raises(TypeError, match="exact FinancialAuditPlanV1"):
        Other(**{item.name: getattr(plan(), item.name) for item in fields(FinancialAuditPlanV1) if item.init})
    forged = object.__new__(Other)
    for item in fields(FinancialAuditPlanV1):
        object.__setattr__(forged, item.name, getattr(plan(), item.name))
    with pytest.raises(TypeError, match="exact FinancialAuditPlanV1"):
        FinancialAuditedReplayRequestV2.from_financial(legacy(retention="audit"), audit_plan=forged)


@pytest.mark.parametrize("route", ["raw", "envelope", "mapping"])
def test_forged_v2_subclass_cannot_bypass_exact_root_checks(route, forbid_native_import):
    class Other(FinancialAuditedReplayRequestV2):
        pass

    original = audited()
    forged = object.__new__(Other)
    for item in fields(original):
        object.__setattr__(forged, item.name, getattr(original, item.name))
    with pytest.raises(ContractError, match="expected exact"):
        native_financial_module(wire(forged, route))
    with pytest.raises(TypeError, match="subclasses"):
        Other.from_financial(legacy(retention="audit"), audit_plan=plan())
    assert not forbid_native_import


@pytest.mark.parametrize("value", [None, {}, object()])
def test_helper_does_not_deserialize_or_guess_source_requests(value):
    with pytest.raises(TypeError, match="exact FinancialReplayRequest"):
        FinancialAuditedReplayRequestV2.from_financial(value, audit_plan=plan())
    with pytest.raises(TypeError, match="exact FinancialReplayRequest"):
        FinancialAuditedReplayRequestV2.from_financial(audited(), audit_plan=plan())


@pytest.mark.parametrize("version", [True, 0, 2, "1"])
def test_helper_rechecks_legacy_source_schema_before_promoting(version):
    original = legacy(retention="audit")
    object.__setattr__(original, "schema_version", version)
    with pytest.raises(ValueError, match="legacy schema_version=1"):
        FinancialAuditedReplayRequestV2.from_financial(original, audit_plan=plan())


def test_explicit_handshake_cannot_strip_audit_capability(forbid_native_import):
    component = audited()
    old = BoundaryHandshakeV1(required_capabilities=("financial_account_v1", "financial_envelope_v1"))
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY.*financial_outcome_audit_v1"):
        transport.FinancialExecutionRequestV1(financial=component, handshake=old)
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY"):
        native_financial_module(dict(schema_version=1, financial=component, handshake=asdict(old)))
    assert not forbid_native_import


@pytest.mark.parametrize("route", ["envelope", "mapping"])
def test_post_construction_capability_stripping_is_rechecked(route, forbid_native_import):
    request = wire(audited(), route)
    if route == "envelope":
        caps = request.handshake.required_capabilities
        object.__setattr__(request.handshake, "required_capabilities",
            tuple(capability for capability in caps if capability != audit.CAPABILITY))
    else:
        caps = request["handshake"]["required_capabilities"]
        request["handshake"]["required_capabilities"] = tuple(
            capability for capability in caps if capability != audit.CAPABILITY)
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY.*financial_outcome_audit_v1"):
        native_financial_module(request)
    assert not forbid_native_import


@pytest.mark.parametrize("target,name,value", [
    ("plan", "schema_version", 2), ("plan", "maximum_auxiliary_rows", 0),
    ("request", "schema_version", 1), ("request", "retention", "score"),
])
def test_new_pickle_writers_do_not_silently_repair_tampered_contracts(target, name, value):
    component = audited()
    original = component.audit_plan if target == "plan" else component
    object.__setattr__(original, name, value)
    with pytest.raises(ValueError):
        pickle.dumps(original)


def test_mapping_outer_schema_remains_v1_and_financial_must_already_be_typed(forbid_native_import):
    component = audited()
    request = wire(component, "mapping")
    with pytest.raises(ContractError, match="SCHEMA_VERSION_MISMATCH"):
        native_financial_module(request | dict(schema_version=2))
    with pytest.raises(ContractError, match="expected exact"):
        native_financial_module(request | dict(financial=asdict(component)))
    with pytest.raises(ContractError, match="expected exactly"):
        native_financial_module(request | dict(audit_plan=component.audit_plan))
    assert not forbid_native_import


@pytest.mark.parametrize("route", ["raw", "envelope", "mapping"])
def test_old_native_fails_missing_audit_capability_before_any_runner(route, monkeypatch):
    component = audited()
    request = wire(component, route)
    calls = []
    native = ModuleType("_quantbt_native")

    def descriptor():
        calls.append("descriptor")
        return asdict(BoundaryHandshakeV1(required_capabilities=("financial_account_v1", "financial_envelope_v1")))

    native.q121_boundary_descriptor = descriptor
    native.run_financial_account_v1 = lambda *_: pytest.fail("old native must not execute")
    monkeypatch.setitem(sys.modules, "_quantbt_native", native)
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY.*financial_outcome_audit_v1"):
        native_financial_module(request)
    assert calls == ["descriptor"]
    assert component.retention == "audit" and component.schema_version == 2


@pytest.mark.parametrize("route", ["raw", "envelope", "mapping"])
def test_native_without_descriptor_is_not_assumed_compatible(route, monkeypatch):
    native = ModuleType("_quantbt_native")
    native.run_financial_account_v1 = lambda *_: pytest.fail("unversioned native must not execute")
    monkeypatch.setitem(sys.modules, "_quantbt_native", native)
    with pytest.raises(ContractError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        native_financial_module(wire(audited(), route))


def test_legacy_default_path_does_not_materialize_or_require_audit(monkeypatch):
    original = legacy()
    envelope = transport.FinancialExecutionRequestV1(financial=original)
    assert envelope.financial is original
    assert audit.required_capabilities(original) == ()
    assert audit.CAPABILITY not in envelope.handshake.required_capabilities

    def no_audit(*args):
        pytest.fail("legacy defaults must not invoke audit validation or component copying")

    monkeypatch.setattr(FinancialAuditPlanV1, "validate", no_audit)
    monkeypatch.setattr(transport, "_component_contracts", no_audit)
    native = ModuleType("_quantbt_native")
    native.q121_boundary_descriptor = lambda: asdict(envelope.handshake)
    native.run_financial_account_v1 = lambda *_: pytest.fail("source witness must not execute")
    monkeypatch.setitem(sys.modules, "_quantbt_native", native)
    assert native_financial_module(original) is native
    assert native_financial_module(envelope) is native
    assert original.retention == "score" and original.schema_version == 1
