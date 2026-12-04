"""Pure Packet A contracts and Python capability stubs; no native/account run."""
import copy
from dataclasses import FrozenInstanceError, fields, replace
import pickle
import sys
from types import SimpleNamespace

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.core import financial_transport
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialReplayRequest, native_financial_module, run_financial_replay,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import (
    AlgorithmBracket, ExecutionAlgorithmBundle, ExecutionAlgorithmTask, ProfitTarget,
)
from quantbt.core.order_business import OrderBusinessResponse, OrderBusinessResponsePlan
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
    OrderExecutionOpportunity, OrderExecutionProfile, OrderExecutionScheduledCommand,
)
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade


def response(**changes):
    values = dict(event_id=20, source_id=20, source_sequence=0, economic_at=4,
                  effective_at=5, available_at=5, received_at=7, command_id=1,
                  order_id=100, revision_id=1, outcome="place_rejected")
    values.update(changes)
    return OrderBusinessResponse(**values)


def plan(**changes):
    values = dict(responses=(response(),))
    values.update(changes)
    return OrderBusinessResponsePlan(**values)


def place(**changes):
    values = dict(command_id=1, action="place", order_id=100, task_id=77,
                  revision_id=1, account=0, symbol=0, side=1, style="limit",
                  price_ticks=100, tif="gtc", demand_unit="lots", demand_count=10,
                  reduce_only=False, post_only=False)
    values.update(changes)
    return OrderExecutionCommand(**values)


def scheduled(**changes):
    values = dict(command=place(), event_id=10, source_id=10, source_sequence=0,
                  economic_at=0, available_at=0, received_at=0)
    values.update(changes)
    return OrderExecutionScheduledCommand(**values)


def orders(**changes):
    values = dict(
        profile=OrderExecutionProfile(
            revision=1, maximum_orders=16, maximum_reports_per_order=16,
            maximum_commands_per_callback=8, submit_latency_ns=0,
            cancel_latency_ns=2, amend_latency_ns=0, feedback_latency_ns=0),
        instruments=(OrderExecutionInstrument(
            symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
            price_quantum="1", quantity_quantum="1", minimum_lots=1,
            maximum_lots=100, minimum_quote_notional_count=0),),
        scheduled_commands=(scheduled(),),
    )
    values.update(changes)
    return OrderExecutionBundle(**values)


def algorithms(*, stop_expires_at=None, **changes):
    values = dict(
        policy_id=1, profile_revision=1, locus="native", starts_at=0, submit_at=0,
        deadline_at=100, maximum_actions=16, command_id_base=10_000, template=place(),
        policy=AlgorithmBracket(activation="incremental", oco="fill", source="last",
            stop_ticks=95, stop_limit_ticks=94, stop_expires_at=stop_expires_at,
            take_profits=(ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=4),)),
    )
    values.update(changes)
    return ExecutionAlgorithmBundle(tasks=(ExecutionAlgorithmTask(**values),))


def packages():
    return PackageExecutionBundle(plans=(PackagePlan(
        package_id=1, profile_revision=1, account=0, starts_at=0, deadline_at=100,
        policy="sequential", nodes=(PackageTrade(node_id=1, command=place(
            command_id=100_000, order_id=200_000)),)),))


def financial(bundle):
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("1"),
        FinancialCurrency("1")), operations=(), as_of=100, reporting_currency=0,
        fx=(), order_bundle=bundle)


def reader(monkeypatch, capabilities=(), *, descriptor=True):
    calls = []
    value = SimpleNamespace(run_financial_account_v1=lambda request: calls.append(request),
        ORDER_EXECUTION_SCHEMA_VERSION=1, ORDER_ALGORITHMS_SCHEMA_VERSION=1,
        PACKAGE_EXECUTION_SCHEMA_VERSION=1)
    if descriptor:
        handshake = BoundaryHandshakeV1(required_capabilities=capabilities)
        value.q121_boundary_descriptor = lambda: {
            item.name: getattr(handshake, item.name) for item in fields(handshake)}
    monkeypatch.setitem(sys.modules, "_quantbt_native", value)
    return value, calls


def ingress(request, kind):
    if kind == "direct":
        return request
    envelope = FinancialExecutionRequestV1(financial=request)
    if kind == "mapping":
        return dict(schema_version=1, financial=request, handshake=envelope.handshake)
    return envelope


def test_response_fields_are_exact_and_do_not_expose_financial_or_provenance_injection():
    assert tuple(item.name for item in fields(OrderBusinessResponse)) == (
        "event_id", "source_id", "source_sequence", "economic_at", "effective_at",
        "available_at", "received_at", "microstep", "command_id", "order_id",
        "revision_id", "outcome")
    for name in ("quantity_lots", "fees", "operation", "postings", "provenance", "callback"):
        with pytest.raises(TypeError):
            response(**{name: None})


def test_records_are_frozen_slotted_keyword_only_and_plan_constants_are_not_constructor_inputs():
    value = plan()
    assert value.schema_version == 1
    assert value.fidelity == "declared_modeled_business_responses_v1"
    assert value.capture_frontiers is True
    assert value.maximum_frontiers == 4096
    assert value.responses[0].microstep == 0
    assert not hasattr(value, "__dict__")
    assert not hasattr(value.responses[0], "__dict__")
    with pytest.raises(FrozenInstanceError):
        value.capture_frontiers = False
    with pytest.raises(FrozenInstanceError):
        value.responses[0].outcome = "place_accepted"
    with pytest.raises(TypeError):
        OrderBusinessResponsePlan(value.responses)
    with pytest.raises(TypeError):
        plan(schema_version=1)
    with pytest.raises(TypeError):
        plan(fidelity="historical")


@pytest.mark.parametrize("transform", [copy.copy, copy.deepcopy,
    lambda value: pickle.loads(pickle.dumps(value))])
def test_copy_and_pickle_preserve_exact_typed_immutable_inputs(transform):
    value = orders(business_response_plan=plan())
    restored = transform(value)
    assert restored == value
    assert type(restored.business_response_plan.responses) is tuple
    assert type(restored.business_response_plan.responses[0]) is OrderBusinessResponse
    FinancialExecutionRequestV1(financial=financial(restored)).validate_components()


@pytest.mark.parametrize("name,value", [
    ("event_id", True), ("event_id", -1), ("event_id", 1 << 56),
    ("source_id", 0), ("source_id", 1 << 63), ("source_id", 1.0),
    ("source_sequence", True), ("source_sequence", -1), ("source_sequence", 1 << 64),
    ("command_id", True), ("command_id", -1), ("command_id", 1 << 64),
    ("order_id", True), ("order_id", -1), ("order_id", 1 << 63),
    ("revision_id", True), ("revision_id", -1), ("revision_id", 1 << 64),
    ("microstep", True), ("microstep", -1), ("microstep", 1 << 32),
    ("economic_at", True), ("economic_at", -(1 << 63) - 1),
    ("effective_at", True), ("effective_at", 1.0), ("effective_at", 1 << 63),
    ("available_at", True), ("available_at", 1 << 63), ("received_at", True),
    ("received_at", 1 << 63),
])
def test_response_integer_namespaces_and_clocks_are_exact_and_bounded(name, value):
    with pytest.raises((TypeError, ValueError)):
        response(**{name: value})


@pytest.mark.parametrize("changes", [dict(economic_at=6), dict(effective_at=3),
    dict(effective_at=7), dict(available_at=4), dict(received_at=4)])
def test_all_four_clock_orderings_fail_cold(changes):
    with pytest.raises(ValueError):
        response(**changes)


def test_v1_rejects_delayed_exchange_effect_without_rounding_or_backdating():
    with pytest.raises(ValueError, match="unsupported delayed exchange effect"):
        response(effective_at=5, available_at=6, received_at=7)
    value = response()
    assert (value.economic_at, value.effective_at, value.available_at, value.received_at) == (4, 5, 5, 7)


def test_selected_response_cannot_race_local_dispatch_at_the_same_timestamp():
    value = response(economic_at=0,effective_at=0,available_at=0,received_at=1)
    with pytest.raises(ValueError,match="same-clock acknowledgement unsupported"):
        orders(business_response_plan=plan(responses=(value,)))


def test_signed_clock_endpoints_equal_clocks_and_maximum_identities_are_retained():
    for instant in (-(1 << 63), 0, (1 << 63) - 1):
        value = response(economic_at=instant, effective_at=instant,
            available_at=instant, received_at=instant, event_id=(1 << 56) - 1,
            source_id=(1 << 63) - 1, source_sequence=(1 << 64) - 1,
            command_id=(1 << 64) - 1, order_id=(1 << 63) - 1,
            revision_id=(1 << 64) - 1, microstep=(1 << 32) - 1)
        assert value.effective_at == instant


@pytest.mark.parametrize("outcome", ["place_accepted", "place_rejected", "cancel_accepted", "cancel_rejected",
                                    "amend_accepted", "amend_rejected"])
def test_only_declared_business_outcomes_are_supported(outcome):
    assert response(outcome=outcome).outcome == outcome


@pytest.mark.parametrize("outcome", ["fill", "expired", "amended", "amend_pending", None, 1])
def test_business_plan_is_not_a_generic_status_hook(outcome):
    with pytest.raises(ValueError):
        response(outcome=outcome)


@pytest.mark.parametrize("changes", [dict(responses=[]), dict(responses=(SimpleNamespace(),)),
    dict(capture_frontiers=1), dict(capture_frontiers=None), dict(maximum_frontiers=True),
    dict(maximum_frontiers=0), dict(maximum_frontiers=4097), dict(maximum_frontiers=1.0)])
def test_plan_collections_flags_and_frontier_capacity_are_strict(changes):
    with pytest.raises((TypeError, ValueError)):
        plan(**changes)


def test_response_capacity_is_bounded_and_not_silently_deduplicated_or_grown():
    row = response()
    value = plan(responses=(row,) * 4096, maximum_frontiers=1)
    assert len(value.responses) == 4096
    assert value.maximum_frontiers == 1
    with pytest.raises(ValueError, match="4096"):
        plan(responses=(row,) * 4097)


def test_exact_event_retries_are_preserved_but_each_command_has_one_authoritative_identity():
    first = response()
    retry = replace(first)
    value = plan(responses=(first, retry))
    assert value.responses == (first, retry)
    assert value.responses[0] is first
    assert value.responses[1] is retry
    with pytest.raises(ValueError, match="command_id"):
        plan(responses=(first, response(event_id=21, source_id=21)))


@pytest.mark.parametrize("changes,label", [
    (dict(outcome="place_accepted"), "event_id"),
    (dict(effective_at=4, available_at=4), "event_id"),
    (dict(order_id=101), "event_id"),
    (dict(revision_id=2), "event_id"),
    (dict(event_id=21, command_id=2), "source identity"),
    (dict(event_id=21, source_id=21, outcome="place_accepted"), "command_id"),
])
def test_conflicting_event_source_or_command_identities_fail_cold(changes, label):
    with pytest.raises(ValueError, match=label):
        plan(responses=(response(), response(**changes)))


def test_plan_keeps_input_order_and_future_knowledge_clocks_without_projecting_them():
    late = response(event_id=21, source_id=21, command_id=2, economic_at=20,
                    effective_at=21, available_at=21, received_at=30)
    value = plan(responses=(late, response()))
    assert value.responses[0] is late
    assert value.responses[0].received_at == 30


def test_default_none_and_empty_frontier_only_plan_have_distinct_event_budgets():
    assert orders().business_response_plan is None
    empty = plan(responses=())
    value = orders(scheduled_commands=(), business_response_plan=empty, maximum_events=2)
    assert value.business_response_plan is empty
    with pytest.raises(ValueError, match="maximum_events"):
        replace(value, maximum_events=1)
    with pytest.raises(ValueError, match="capture_frontiers"):
        plan(responses=(), capture_frontiers=False)


def test_input_capacity_counts_configuration_and_each_response_including_exact_retries():
    value = orders(business_response_plan=plan(), maximum_events=4)
    with pytest.raises(ValueError, match="maximum_events"):
        replace(value, maximum_events=3)
    duplicate = plan(responses=(response(), response()))
    with pytest.raises(ValueError, match="maximum_events"):
        replace(value, business_response_plan=duplicate)
    assert replace(value, business_response_plan=duplicate, maximum_events=5).maximum_events == 5


def test_recorded_report_guard_stays_in_force_for_empty_and_nonempty_plans_and_algorithms():
    report = OrderExecutionRecordedReport(event_id=30, source_id=30, source_sequence=0,
        economic_at=1, available_at=1, received_at=1, order_id=100, report_id=1,
        order_revision_id=1, mode="incremental", quantity_lots=1, fill_id=1, price_ticks=100)
    for modeled in (plan(), plan(responses=())):
        with pytest.raises(ValueError, match="recorded_reports cannot mix"):
            orders(recorded_reports=(report,), business_response_plan=modeled)
    with pytest.raises(ValueError, match="recorded_reports cannot mix"):
        orders(scheduled_commands=(), recorded_reports=(report,), algorithm_bundle=algorithms())


def test_bundle_rejects_untyped_plan_even_when_it_has_no_responses():
    with pytest.raises(TypeError, match="OrderBusinessResponsePlan"):
        orders(business_response_plan=SimpleNamespace(responses=()))


@pytest.mark.parametrize("changes,label", [
    (dict(command_id=2), "command namespace"), (dict(order_id=101), "action/order_id"),
    (dict(revision_id=2), "revision_id"), (dict(outcome="cancel_rejected"), "action/order_id"),
    (dict(outcome="cancel_accepted"), "action/order_id"),
    (dict(event_id=10), "event_id overlaps"), (dict(source_id=10), "source identity overlaps"),
    (dict(microstep=1025), "max_microstep"),
])
def test_bundle_binds_scheduled_command_identity_and_external_event_namespace(changes, label):
    with pytest.raises(ValueError, match=label):
        orders(business_response_plan=plan(responses=(response(**changes),)))


def test_response_cannot_precede_setup_or_known_command_dispatch():
    late_command = scheduled(economic_at=10, available_at=10, received_at=10)
    with pytest.raises(ValueError, match="command dispatch"):
        orders(scheduled_commands=(late_command,), business_response_plan=plan())
    with pytest.raises(ValueError, match="available_at"):
        orders(scheduled_commands=(late_command,), started_at=10, business_response_plan=plan())
    value = orders(scheduled_commands=(late_command,), started_at=10,
        business_response_plan=plan(responses=(response(economic_at=10, effective_at=11,
            available_at=11, received_at=12),)))
    assert value.business_response_plan.responses[0].effective_at == value.started_at + 1


@pytest.mark.parametrize("outcome", ["cancel_accepted", "cancel_rejected"])
def test_cancel_response_binds_cancel_command_not_a_fabricated_place_or_amend_outcome(outcome):
    cancel = scheduled(command=OrderExecutionCommand(command_id=2, order_id=100, action="cancel"),
        event_id=11, source_id=11, economic_at=4, available_at=4, received_at=4)
    value = orders(scheduled_commands=(scheduled(), cancel), business_response_plan=plan(
        responses=(response(command_id=2, outcome=outcome),)))
    assert value.business_response_plan.responses[0].outcome == outcome
    with pytest.raises(ValueError, match="action/order_id"):
        replace(value, business_response_plan=plan(responses=(response(command_id=2),)))
    amendment = scheduled(command=OrderExecutionCommand(command_id=2, order_id=100,
        action="amend", revision_id=2, demand_unit="lots", demand_count=8),
        event_id=11, source_id=11)
    with pytest.raises(ValueError, match="action/order_id"):
        orders(scheduled_commands=(scheduled(), amendment), business_response_plan=plan(
            responses=(response(command_id=2, revision_id=2),)))


def test_selected_native_corrective_cancel_preserves_explicit_p06_effective_clock():
    selected = response(command_id=10_010, order_id=102, outcome="cancel_accepted",
        economic_at=6, effective_at=8, available_at=8, received_at=8)
    value = orders(scheduled_commands=(), algorithm_bundle=algorithms(),
        business_response_plan=plan(responses=(selected,)))
    assert value.business_response_plan.responses[0] is selected
    assert selected.economic_at == 6
    assert selected.effective_at == selected.available_at == selected.received_at == 8
    assert value.profile.cancel_latency_ns == orders().profile.cancel_latency_ns == 2
    FinancialExecutionRequestV1(financial=financial(value)).validate_components()
    with pytest.raises(ValueError, match="command_id"):
        plan(responses=(selected, replace(selected, event_id=21, source_id=21,
            outcome="cancel_rejected")))


def test_response_identity_cannot_alias_synthetic_liquidity():
    opportunity = OrderExecutionOpportunity(event_id=20, source_id=30, source_sequence=0,
        economic_at=4, available_at=4, received_at=4, liquidity_id=1, symbol=0,
        side=1, price_ticks=100, lots=10, role="taker", maximum_age_ns=0)
    with pytest.raises(ValueError, match="event_id overlaps"):
        orders(opportunities=(opportunity,), business_response_plan=plan())


def test_future_generated_commands_bind_owner_ranges_without_guessing_action_ordinals():
    value = orders(scheduled_commands=(), algorithm_bundle=algorithms(),
        business_response_plan=plan(responses=(response(command_id=10_015,
            order_id=115, revision_id=16),)))
    assert value.business_response_plan.responses[0].command_id == 10_015


@pytest.mark.parametrize("changes,label", [
    (dict(command_id=9_999), "command namespace"),
    (dict(command_id=10_017), "command namespace"),
    (dict(order_id=99), "command owner"), (dict(order_id=117), "command owner"),
    (dict(revision_id=0), "revision_id"), (dict(revision_id=18), "revision_id"),
])
def test_generated_command_foreign_namespaces_fail_cold(changes, label):
    values = dict(command_id=10_010)
    values.update(changes)
    with pytest.raises(ValueError, match=label):
        orders(scheduled_commands=(), algorithm_bundle=algorithms(),
            business_response_plan=plan(responses=(response(**values),)))


def test_generated_response_cannot_precede_its_declared_owner_submission():
    with pytest.raises(ValueError, match="owner submission"):
        orders(scheduled_commands=(), algorithm_bundle=algorithms(submit_at=10),
            business_response_plan=plan(responses=(response(command_id=10_000),)))


def test_package_generated_command_ranges_remain_available_without_guessing_retries():
    value = orders(scheduled_commands=(), package_bundle=packages(),
        business_response_plan=plan(responses=(response(command_id=100_010,
            order_id=200_002, revision_id=2, outcome="cancel_rejected"),)))
    assert value.business_response_plan.responses[0].order_id == 200_002
    with pytest.raises(ValueError, match="command owner"):
        replace(value, business_response_plan=plan(responses=(response(command_id=100_010),)))


@pytest.mark.parametrize("capture,expected", [
    (False, {"order_business_responses_v1"}),
    (True, {"order_business_responses_v1", "order_report_frontiers_v1"}),
])
def test_envelope_adds_only_used_response_and_frontier_capabilities(capture, expected):
    value = FinancialExecutionRequestV1(financial=financial(orders(
        business_response_plan=plan(capture_frontiers=capture))))
    assert set(value.handshake.required_capabilities) == {
        "financial_account_v1", "financial_envelope_v1", "order_execution_v1", *expected}
    value.validate_components()
    assert OrderBusinessResponse in financial_transport._component_contracts()
    assert OrderBusinessResponsePlan in financial_transport._component_contracts()


def test_frontier_only_expiry_and_default_bracket_capabilities_are_independent():
    baseline = FinancialExecutionRequestV1(financial=financial(orders(
        scheduled_commands=(), algorithm_bundle=algorithms())))
    assert not set(baseline.handshake.required_capabilities) & {
        "order_business_responses_v1", "order_report_frontiers_v1", "order_protective_expiry_v1"}
    expiry = replace(baseline.financial.order_bundle, algorithm_bundle=algorithms(stop_expires_at=5))
    expiry_envelope = FinancialExecutionRequestV1(financial=financial(expiry))
    assert set(expiry_envelope.handshake.required_capabilities) == {
        *baseline.handshake.required_capabilities, "order_protective_expiry_v1"}
    captured = replace(expiry, business_response_plan=plan(responses=()))
    value = FinancialExecutionRequestV1(financial=financial(captured))
    assert set(value.handshake.required_capabilities) == {
        *expiry_envelope.handshake.required_capabilities,
        "order_business_responses_v1", "order_report_frontiers_v1"}
    value.validate_components()


@pytest.mark.parametrize("missing", ["order_business_responses_v1", "order_report_frontiers_v1",
    "order_protective_expiry_v1"])
def test_envelope_cannot_drop_a_used_capability(missing):
    value = FinancialExecutionRequestV1(financial=financial(orders(scheduled_commands=(),
        algorithm_bundle=algorithms(stop_expires_at=5), business_response_plan=plan(responses=()))))
    handshake = replace(value.handshake, required_capabilities=tuple(
        capability for capability in value.handshake.required_capabilities if capability != missing))
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY"):
        replace(value, handshake=handshake)


@pytest.mark.parametrize("name,value", [("fidelity", "historical"), ("schema_version", True),
    ("responses", []), ("capture_frontiers", 1)])
def test_transport_rejects_tampered_plan_constants_and_mutable_fields(name, value):
    envelope = FinancialExecutionRequestV1(financial=financial(orders(business_response_plan=plan())))
    object.__setattr__(envelope.financial.order_bundle.business_response_plan, name, value)
    with pytest.raises(ContractError):
        envelope.validate_components()


@pytest.mark.parametrize("kind", ["direct", "envelope", "mapping"])
@pytest.mark.parametrize("missing", ["order_business_responses_v1", "order_report_frontiers_v1"])
@pytest.mark.parametrize("empty", [False, True])
def test_old_reader_missing_response_or_frontier_capability_fails_before_mutation(monkeypatch, kind, missing, empty):
    request = financial(orders(business_response_plan=plan(responses=() if empty else (response(),))))
    required = FinancialExecutionRequestV1(financial=request).handshake.required_capabilities
    _, calls = reader(monkeypatch, tuple(capability for capability in required if capability != missing))
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY") as error:
        run_financial_replay(ingress(request, kind))
    assert missing in str(error.value)
    assert calls == []


@pytest.mark.parametrize("kind", ["direct", "envelope", "mapping"])
def test_old_reader_missing_expiry_capability_fails_even_without_response_plan(monkeypatch, kind):
    request = financial(orders(scheduled_commands=(), algorithm_bundle=algorithms(stop_expires_at=5)))
    required = FinancialExecutionRequestV1(financial=request).handshake.required_capabilities
    _, calls = reader(monkeypatch, tuple(capability for capability in required
        if capability != "order_protective_expiry_v1"))
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY") as error:
        run_financial_replay(ingress(request, kind))
    assert "order_protective_expiry_v1" in str(error.value)
    assert calls == []


def test_new_features_cannot_use_a_native_module_without_an_explicit_boundary_descriptor(monkeypatch):
    _, calls = reader(monkeypatch, descriptor=False)
    with pytest.raises(ContractError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        run_financial_replay(financial(orders(business_response_plan=plan())))
    assert calls == []


@pytest.mark.parametrize("kind", ["direct", "envelope", "mapping"])
def test_supported_reader_negotiation_is_cold_and_never_executes_an_account(monkeypatch, kind):
    request = financial(orders(business_response_plan=plan()))
    required = FinancialExecutionRequestV1(financial=request).handshake.required_capabilities
    native, calls = reader(monkeypatch, (*required, "order_spot_liquid_owned_reduction_v1"))
    assert native_financial_module(ingress(request, kind)) is native
    assert calls == []


def test_direct_legacy_defaults_do_not_gain_new_handshake_requirements(monkeypatch):
    native, calls = reader(monkeypatch, descriptor=False)
    spot = orders()
    with pytest.raises(ContractError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        native_financial_module(financial(spot))
    linear = replace(spot.instruments[0], kind="position", base=None, quote=None, instrument=0)
    for bundle in (replace(spot, instruments=(linear,)),
                   orders(instruments=(linear,), scheduled_commands=(), algorithm_bundle=algorithms())):
        request = replace(financial(bundle), instruments=(FinancialInstrument(0, "1"),))
        assert native_financial_module(request) is native
    assert calls == []
