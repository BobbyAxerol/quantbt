"""Cold typed-envelope contracts; no native execution or economic oracle."""
import copy
from dataclasses import FrozenInstanceError, dataclass, fields, replace
import pickle
import sys
from types import MappingProxyType, SimpleNamespace

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
from quantbt.core import financial_transport
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
    FinancialReplayRequest, native_financial_module,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1, financial_component
from quantbt.core.liquidity_execution import (
    MODELED_BAR_PATH_CAPABILITY, LiquidityExecutionBundle, LiquidityExecutionEvent,
    LiquidityExecutionProfile, ModeledBarPathEventV1,
)
from quantbt.core.order_algorithms import (
    AlgorithmBbo, BboReference, ExecutionAlgorithmBundle, ExecutionAlgorithmTask,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument, OrderExecutionProfile,
)
from quantbt.core.order_execution_rules import (
    OrderExecutionDefinition, OrderExecutionFeeProfile, OrderExecutionFeeSchedule, OrderExecutionFeeTier,
)
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from quantbt.core.package_events import PackageRiskUpdate
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from quantbt.core.product_lifecycle import ProductBundle
from quantbt.core.risk import RiskFrame, RiskRequest

BASE_CAPS = ("financial_account_v1", "financial_envelope_v1")


def financial(**changes):
    values = dict(
        accounts=(0,), currencies=(FinancialCurrency("0.0100"), FinancialCurrency("1e-8")),
        operations=(), as_of=10, reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0), FinancialPrice(2, 0, 0)),
        instruments=(FinancialInstrument(0, "0.0001", multiplier="1.000"),),
        opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 1, 2.0, 0),),
    )
    values.update(changes)
    return FinancialReplayRequest(**values)


def operation(**changes):
    values = dict(operation_id=1, source_event_id=1, kind="external_flow",
                  payload=(0, 0, 1), economic_at=0, available_at=0, price="1.2300e+0")
    values.update(changes)
    return FinancialOperation(**values)


def command(identity=100):
    return OrderExecutionCommand(
        command_id=identity, order_id=identity, action="place", task_id=identity,
        revision_id=1, account=0, symbol=0, side=1, style="limit", price_ticks=1,
        tif="gtc", demand_unit="lots", demand_count=1, reduce_only=False, post_only=False,
    )


def orders(**changes):
    values = dict(
        profile=OrderExecutionProfile(
            revision=1, maximum_orders=4, maximum_reports_per_order=8,
            maximum_commands_per_callback=4, submit_latency_ns=0, cancel_latency_ns=0,
            amend_latency_ns=0, feedback_latency_ns=0,
        ),
        instruments=(OrderExecutionInstrument(
            symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
            price_quantum="1", quantity_quantum="1", minimum_lots=1, maximum_lots=100,
            minimum_quote_notional_count=0,
        ),),
    )
    values.update(changes)
    return OrderExecutionBundle(**values)


def recorded_report(**changes):
    values = dict(
        event_id=1, source_id=1, source_sequence=0, economic_at=0, available_at=0,
        received_at=0, order_id=100, report_id=1, order_revision_id=1,
        mode="incremental", quantity_lots=1, fill_id=1, price_ticks=1,
    )
    values.update(changes)
    return OrderExecutionRecordedReport(**values)


def carry_event(**changes):
    values = dict(event_id=1, kind="funding_entitlement", payload=(0, 0, 1),
                  economic_at=0, available_at=0, source_id=1, source_sequence=0)
    values.update(changes)
    return CarryEvent(**values)


def risk_request():
    return RiskRequest(frame=RiskFrame(0, 0, (FinancialPrice(1.0, 0, 0),)), profiles=())


def fee_profile():
    return OrderExecutionFeeProfile(account=0, currency=0, opening_volume_count=0,
        schedules=(OrderExecutionFeeSchedule(revision=1, effective_at=0, available_at=0,
            tiers=(OrderExecutionFeeTier(minimum_committed_count=0),)),))


def liquidity():
    return LiquidityExecutionBundle(profile=LiquidityExecutionProfile(
        revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=10), events=())


def algorithms():
    return ExecutionAlgorithmBundle(tasks=(ExecutionAlgorithmTask(
        policy_id=1, profile_revision=1, locus="client", starts_at=0, submit_at=0,
        deadline_at=10, maximum_actions=2, command_id_base=10_000, template=command(10_000),
        policy=AlgorithmBbo(reference=BboReference(same_side=True, level=1, offset_ticks=0,
            maximum_age_ns=10, resolve="decision")),
    ),))


def packages(**changes):
    values = dict(plans=(PackagePlan(package_id=1, profile_revision=1, account=0,
        starts_at=0, deadline_at=10, policy="sequential",
        nodes=(PackageTrade(node_id=1, command=command()),)),))
    values.update(changes)
    return PackageExecutionBundle(**values)


def mapping(value):
    return dict(schema_version=1, financial=value.financial, handshake=value.handshake)


def handshake_mapping(value):
    return {item.name: getattr(value, item.name) for item in fields(BoundaryHandshakeV1)}


def test_envelope_is_frozen_slotted_keyword_only_and_retains_component_identity():
    component = financial()
    value = FinancialExecutionRequestV1(financial=component)
    assert value.schema_version == 1
    assert value.financial is component
    assert value.handshake.required_capabilities == BASE_CAPS
    assert value.validate() is None
    assert value.validate_components() is None
    assert financial_component(value) is component
    assert not hasattr(value, "__dict__")
    with pytest.raises(TypeError):
        FinancialExecutionRequestV1(component)
    with pytest.raises(TypeError):
        FinancialExecutionRequestV1(financial=component, schema_version=1)
    with pytest.raises(TypeError):
        FinancialExecutionRequestV1(financial=component, unexpected=True)
    with pytest.raises(FrozenInstanceError):
        value.financial = financial()


def test_legacy_component_path_does_not_add_envelope_validation():
    class LegacyComponent(FinancialReplayRequest):
        pass

    component = financial(operations=[object()])
    assert financial_component(component) is component
    legacy = LegacyComponent(accounts=(), currencies=(), operations=(), as_of=0,
                             reporting_currency=0, fx=())
    assert financial_component(legacy) is legacy
    with pytest.raises(ContractError, match="exact FinancialReplayRequest"):
        FinancialExecutionRequestV1(financial=legacy)


@pytest.mark.parametrize("value", [None, {}, (), object(), SimpleNamespace(financial=None)])
def test_unwrap_rejects_other_inputs_without_deserializing_them(value):
    with pytest.raises(ContractError):
        financial_component(value)


@pytest.mark.parametrize("field_name,factory,capability", [
    ("carry_bundle", lambda: CarryBundle(events=()), "financial_carry_v1"),
    ("product_bundle", lambda: ProductBundle(events=()), "financial_products_v1"),
    ("risk_request", risk_request, "financial_risk_v1"),
    ("observation_plan", lambda: FinancialObservationPlan(opening_at=0), "financial_observations_v1"),
    ("order_bundle", orders, "order_execution_v1"),
])
def test_default_handshake_infers_only_used_top_level_components(field_name, factory, capability):
    value = FinancialExecutionRequestV1(financial=financial(**{field_name: factory()}))
    assert value.handshake.required_capabilities == tuple(sorted((*BASE_CAPS, capability)))
    value.validate_components()


@pytest.mark.parametrize("changes,capability", [
    (lambda: dict(initial_risk=risk_request()), "financial_risk_v1"),
    (lambda: dict(fee_profiles=(fee_profile(),)), "order_effective_rules_v1"),
    (lambda: dict(definition_events=(OrderExecutionDefinition(
        event_id=1, source_id=1, source_sequence=0, economic_at=0, available_at=0,
        received_at=0, binding=orders().instruments[0], display_alias="asset", price_tick_multiple=1,
    ),)), "order_effective_rules_v1"),
    (lambda: dict(liquidity_bundle=liquidity()), "liquidity_execution_v1"),
    (lambda: dict(algorithm_bundle=algorithms()), "order_algorithms_v1"),
    (lambda: dict(package_bundle=packages()), "package_execution_v1"),
    (lambda: dict(recorded_reports=(recorded_report(),)), "order_recorded_reports_v1"),
])
def test_default_handshake_infers_only_used_order_components(changes, capability):
    value = FinancialExecutionRequestV1(financial=financial(order_bundle=orders(**changes())))
    assert value.handshake.required_capabilities == tuple(sorted((*BASE_CAPS, "order_execution_v1", capability)))
    value.validate_components()


@pytest.mark.parametrize("include_event", (False, True), ids=("stream-root", "full-path"))
def test_modeled_bar_path_capability_survives_strict_mapping_and_checks_reader(include_event, monkeypatch):
    clocks = dict(event_id=1, source_id=1, source_sequence=1, symbol=0, epoch=1, sequence=1,
                  bar_open_at=0, economic_at=5, available_at=5, received_at=6)
    path = ModeledBarPathEventV1(**clocks, path="OHLC", open_ticks=100, high_ticks=110, low_ticks=90,
                                close_ticks=100, volume_lots=3)
    profile = LiquidityExecutionProfile(revision=1, model_id=1, fidelity=MODELED_BAR_PATH_CAPABILITY,
                                        maximum_age_ns=10, participation_ppm=1_000_000)
    bundle = LiquidityExecutionBundle(profile=profile, events=(path,) if include_event else ())
    bare = financial(order_bundle=orders(liquidity_bundle=bundle), admission="model_proposal",
                     instruments=(), opening_positions=(), retention="audit")
    request = FinancialExecutionRequestV1(financial=bare)
    assert request.handshake.required_capabilities == tuple(sorted(
        (*BASE_CAPS, "order_execution_v1", "liquidity_execution_v1", MODELED_BAR_PATH_CAPABILITY)))
    mapped = {**mapping(request), "handshake": handshake_mapping(request.handshake)}
    assert FinancialExecutionRequestV1.from_mapping(mapped) == request
    request.validate_components()

    old = replace(request.handshake, required_capabilities=tuple(
        cap for cap in request.handshake.required_capabilities if cap != MODELED_BAR_PATH_CAPABILITY))
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY.*modeled_bar_path_v1"):
        FinancialExecutionRequestV1.from_mapping({**mapped, "handshake": handshake_mapping(old)})
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(
        q121_boundary_descriptor=lambda: handshake_mapping(old)))
    for candidate in (bare, request, mapped):
        with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY.*modeled_bar_path_v1"):
            native_financial_module(candidate)

    old_bar = LiquidityExecutionEvent(**clocks, kind="bar", price_ticks=100, lots=3)
    assert tuple(field.name for field in fields(old_bar)) == (
        "event_id", "source_id", "source_sequence", "economic_at", "available_at", "received_at",
        "kind", "symbol", "epoch", "sequence", "microstep", "previous_sequence", "levels", "reset",
        "trade_id", "aggressor_side", "price_ticks", "lots", "bar_open_at")
    old_bundle = LiquidityExecutionBundle(profile=replace(profile, fidelity="bar_conditional"), events=(old_bar,))
    old_request = FinancialExecutionRequestV1(financial=replace(bare, order_bundle=orders(liquidity_bundle=old_bundle)))
    assert old_request.handshake == old
    old_request.validate_components()


@pytest.mark.parametrize("kind,economic,available,historical", [
    ("funding_entitlement", 0, 0, False), ("funding_entitlement", 0, 1, True),
    ("funding_payment", 0, 1, False), ("funding_entitlement", 2, 1, False),
])
def test_historical_funding_capability_uses_actual_event_kind_and_clocks(kind, economic, available, historical):
    event = carry_event(kind=kind, economic_at=economic, available_at=available)
    value = FinancialExecutionRequestV1(financial=financial(carry_bundle=CarryBundle(events=(event,))))
    expected = (*BASE_CAPS, "financial_carry_v1")
    if historical:
        expected += ("historical_funding_entitlement_v1",)
    assert value.handshake.required_capabilities == tuple(sorted(expected))


def test_package_risk_snapshot_is_an_actual_risk_requirement_and_allowed_schema_record():
    update = PackageRiskUpdate(event_id=2, source_id=1, source_sequence=0, economic_at=0,
        available_at=0, received_at=0, request=risk_request())
    value = FinancialExecutionRequestV1(financial=financial(
        order_bundle=orders(package_bundle=packages(risk_updates=(update,)))))
    assert value.handshake.required_capabilities == tuple(sorted(
        (*BASE_CAPS, "order_execution_v1", "package_execution_v1", "financial_risk_v1")))
    value.validate_components()


@pytest.mark.parametrize("missing", BASE_CAPS + ("financial_carry_v1",))
def test_explicit_handshake_cannot_omit_an_actual_requirement(missing):
    required = (*BASE_CAPS, "financial_carry_v1")
    handshake = BoundaryHandshakeV1(required_capabilities=tuple(cap for cap in required if cap != missing))
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY"):
        FinancialExecutionRequestV1(financial=financial(carry_bundle=CarryBundle(events=())), handshake=handshake)


def test_explicit_known_additional_capabilities_are_preserved_but_unknown_ones_reject():
    handshake = BoundaryHandshakeV1(required_capabilities=(*BASE_CAPS, "order_recorded_reports_v1"))
    value = FinancialExecutionRequestV1(financial=financial(), handshake=handshake)
    assert value.handshake is handshake
    with pytest.raises(ContractError, match="UNSUPPORTED_CAPABILITY"):
        FinancialExecutionRequestV1(financial=financial(), handshake=BoundaryHandshakeV1(
            required_capabilities=(*BASE_CAPS, "unimplemented_v99")))


@pytest.mark.parametrize("name", [item.name for item in fields(BoundaryHandshakeV1)
                                  if item.name != "required_capabilities"])
def test_every_handshake_schema_api_and_abi_must_match_current_defaults(name):
    handshake = replace(BoundaryHandshakeV1(required_capabilities=BASE_CAPS), **{name: "unsupported"})
    with pytest.raises(ContractError, match="SCHEMA_VERSION_MISMATCH") as error:
        FinancialExecutionRequestV1(financial=financial(), handshake=handshake)
    assert error.value.field == "handshake." + name


def test_from_mapping_reads_only_an_exact_complete_top_dict_and_already_typed_financial():
    original = FinancialExecutionRequestV1(financial=financial())
    for handshake in (original.handshake, handshake_mapping(original.handshake)):
        result = FinancialExecutionRequestV1.from_mapping({**mapping(original), "handshake": handshake})
        assert result == original
        assert result.financial is original.financial
        result.validate_components()
    with pytest.raises(ContractError):
        FinancialExecutionRequestV1.from_mapping({**mapping(original), "financial": {}})
    assert financial_component(mapping(original)) is original.financial


@pytest.mark.parametrize("key", ["schema_version", "handshake", "financial"])
def test_mapping_rejects_every_missing_top_level_field(key):
    value = mapping(FinancialExecutionRequestV1(financial=financial()))
    del value[key]
    with pytest.raises(ContractError):
        FinancialExecutionRequestV1.from_mapping(value)


def test_mapping_rejects_unknown_fields_and_nonexact_dicts():
    class DictSubclass(dict):
        pass

    value = mapping(FinancialExecutionRequestV1(financial=financial()))
    for candidate in ({**value, "unknown": None}, DictSubclass(value), MappingProxyType(value), list(value.items())):
        with pytest.raises(ContractError):
            FinancialExecutionRequestV1.from_mapping(candidate)
    handshake = handshake_mapping(value["handshake"])
    for candidate in (DictSubclass(handshake), {**handshake, "unknown": None}, None, SimpleNamespace(**handshake)):
        with pytest.raises(ContractError):
            FinancialExecutionRequestV1.from_mapping({**value, "handshake": candidate})


@pytest.mark.parametrize("key", [item.name for item in fields(BoundaryHandshakeV1)])
def test_handshake_dict_requires_every_one_of_its_eight_fields(key):
    value = FinancialExecutionRequestV1(financial=financial())
    handshake = handshake_mapping(value.handshake)
    del handshake[key]
    with pytest.raises(ContractError):
        FinancialExecutionRequestV1.from_mapping({**mapping(value), "handshake": handshake})


@pytest.mark.parametrize("version", [0, 2, True, 1.0, "1", None])
def test_mapping_rejects_unknown_or_noninteger_envelope_versions(version):
    value = mapping(FinancialExecutionRequestV1(financial=financial()))
    with pytest.raises(ContractError, match="SCHEMA_VERSION_MISMATCH"):
        FinancialExecutionRequestV1.from_mapping({**value, "schema_version": version})


def test_handshake_mapping_normalizes_only_capability_strings_without_retaining_a_mutable_list():
    original = FinancialExecutionRequestV1(financial=financial())
    handshake = handshake_mapping(original.handshake)
    caps = list(BASE_CAPS)
    handshake["required_capabilities"] = caps
    restored = FinancialExecutionRequestV1.from_mapping({**mapping(original), "handshake": handshake})
    caps.append("later_mutation")
    handshake["native_api"] = "later_mutation"
    assert restored.handshake.required_capabilities == BASE_CAPS
    assert restored.handshake.native_api == BoundaryHandshakeV1().native_api
    for invalid in ("financial_account_v1", {"financial_account_v1"}, (object(),), (1,), None):
        handshake = handshake_mapping(original.handshake)
        handshake["required_capabilities"] = invalid
        with pytest.raises(ContractError):
            FinancialExecutionRequestV1.from_mapping({**mapping(original), "handshake": handshake})


@pytest.mark.parametrize("transform", [copy.copy, copy.deepcopy, lambda value: pickle.loads(pickle.dumps(value))])
def test_copy_and_pickle_keep_sealed_typed_components_and_exact_decimal_spelling(transform):
    original = FinancialExecutionRequestV1(financial=financial(operations=(operation(),),
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(5,))))
    restored = transform(original)
    assert restored == original
    assert type(restored) is FinancialExecutionRequestV1
    assert type(restored.financial) is FinancialReplayRequest
    assert type(restored.financial.operations) is tuple
    assert restored.financial.currencies[0].quantum == "0.0100"
    assert restored.financial.operations[0].price == "1.2300e+0"
    restored.validate_components()
    with pytest.raises(FrozenInstanceError):
        restored.schema_version = 2
    with pytest.raises(FrozenInstanceError):
        restored.financial.as_of = 20


@pytest.mark.parametrize("name,value", [("schema_version", 2), ("schema_version", True),
                                       ("financial", {}), ("handshake", None)])
def test_validate_rechecks_tampered_envelope_headers(name, value):
    request = FinancialExecutionRequestV1(financial=financial())
    object.__setattr__(request, name, value)
    with pytest.raises(ContractError):
        request.validate()
    with pytest.raises(ContractError):
        financial_component(request)


def test_validate_detects_mutated_component_requirements_and_unknown_handshake_state():
    request = FinancialExecutionRequestV1(financial=financial())
    object.__setattr__(request.financial, "carry_bundle", CarryBundle(events=()))
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY"):
        request.validate()
    request = FinancialExecutionRequestV1(financial=financial())
    object.__setattr__(request.handshake, "undeclared", [])
    with pytest.raises(ContractError, match="declared fields"):
        request.validate()


@pytest.mark.parametrize("caps", [list(BASE_CAPS), (*BASE_CAPS, BASE_CAPS[0]), (*BASE_CAPS, object())])
def test_validate_rejects_tampered_mutable_duplicate_or_untyped_capabilities(caps):
    request = FinancialExecutionRequestV1(financial=financial())
    object.__setattr__(request.handshake, "required_capabilities", caps)
    with pytest.raises(ContractError):
        request.validate()


@pytest.mark.parametrize("changes", [
    dict(accounts=[0]), dict(accounts=(True,)), dict(operations=[operation()]),
    dict(operations=({},)), dict(operations=(SimpleNamespace(),)),
    dict(operations=(FinancialCurrency("1"),)), dict(currencies=(FinancialCurrency(["1"]),)),
    dict(fx=(FinancialPrice(True, 0, 0),)), dict(opening_balances=((0, 0, [1]),)),
    dict(opening_positions=((0, 0, 1, 1.0),)), dict(haircuts={0: 1.0}),
    dict(locked_collateral=(1,)), dict(as_of="10"),
])
def test_component_walk_rejects_mutable_unknown_wrong_record_or_wrong_scalar_fields(changes):
    value = FinancialExecutionRequestV1(financial=financial(**changes))
    with pytest.raises(ContractError):
        value.validate_components()


def test_component_walk_rejects_custom_subclasses_and_module_name_spoofing():
    class CurrencySubclass(FinancialCurrency):
        pass

    @dataclass(frozen=True, slots=True)
    class PretendCurrency:
        quantum: str

    PretendCurrency.__module__ = FinancialCurrency.__module__
    subclass = CurrencySubclass("1")
    object.__setattr__(subclass, "unknown", [])
    for currency in (subclass, PretendCurrency("1")):
        with pytest.raises(ContractError):
            FinancialExecutionRequestV1(financial=financial(currencies=(currency,))).validate_components()


def test_component_walk_rejects_cycles_and_nested_schema_tampering():
    recursive = operation()
    object.__setattr__(recursive, "replacement", recursive)
    with pytest.raises(ContractError, match="cyclic"):
        FinancialExecutionRequestV1(financial=financial(operations=(recursive,))).validate_components()
    report = recorded_report()
    value = FinancialExecutionRequestV1(financial=financial(order_bundle=orders(recorded_reports=(report,))))
    object.__setattr__(report, "schema_version", True)
    assert value.validate() is None
    with pytest.raises(ContractError, match="SCHEMA_VERSION_MISMATCH"):
        value.validate_components()


def test_recorded_report_is_an_exact_allowed_component_not_an_arbitrary_report_object():
    assert OrderExecutionRecordedReport in financial_transport._component_contracts()
    report = recorded_report()
    value = FinancialExecutionRequestV1(financial=financial(order_bundle=orders(recorded_reports=(report,))))
    value.validate_components()
    object.__setattr__(report, "operation", SimpleNamespace())
    with pytest.raises(ContractError):
        value.validate_components()


def test_header_validation_and_unwrap_do_not_walk_or_copy_payloads(monkeypatch):
    def unexpected(*args, **kwargs):
        raise AssertionError("header path must not walk or copy the financial payload")

    class OpaqueOperation:
        @property
        def kind(self):
            unexpected()

    monkeypatch.setattr(financial_transport, "_validate_tree", unexpected)
    monkeypatch.setattr(copy, "deepcopy", unexpected)
    component = financial(operations=(OpaqueOperation(),))
    value = FinancialExecutionRequestV1(financial=component)
    assert value.validate() is None
    assert financial_component(value) is component
    assert FinancialExecutionRequestV1.from_mapping(mapping(value)).financial is component
    assert financial_component(mapping(value)) is component


def test_native_capability_negotiation_is_a_separate_mandatory_check():
    value = FinancialExecutionRequestV1(financial=financial())
    with pytest.raises(ContractError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        require_native_boundary(value.handshake, SimpleNamespace())
    descriptor = handshake_mapping(BoundaryHandshakeV1())
    reader = SimpleNamespace(q121_boundary_descriptor=lambda: descriptor)
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY"):
        require_native_boundary(value.handshake, reader)
    descriptor["required_capabilities"] = BASE_CAPS
    assert require_native_boundary(value.handshake, reader) == value.handshake.fingerprint
