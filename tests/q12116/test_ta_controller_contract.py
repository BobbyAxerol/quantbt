"""Prospective source-only modeled controller checks; no native invocation."""
from dataclasses import FrozenInstanceError, replace

import pytest

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
    OrderExecutionOpportunity, OrderExecutionProfile, OrderExecutionScheduledCommand,
)
from quantbt.core.product_lifecycle import ProductBundle
from quantbt.core.order_risk_observations import OrderRiskObservationPlan
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest
from quantbt.core import order_bar_controller as controller

HOUR = controller.HOUR_NS
MS = 1_000_000


def identity(event_id, economic_at, delay=0):
    return dict(event_id=event_id, source_id=991, source_sequence=event_id,
        economic_at=economic_at, available_at=economic_at + delay, received_at=economic_at + delay)


def tape():
    return (
        controller.configure_event(controller_id=1, budget_count=100 * 10**8, idbase=2_000_000,
            **identity(101, 5 * MS)),
        controller.open_event(controller_id=1, bar_id=HOUR, open_ticks=200000, signal_side=1,
            dist_num=3, dist_den=100, finite_capacity_lots=50, **identity(102, HOUR, 2 * MS)),
        controller.range_event(controller_id=1, bar_id=HOUR, open_ticks=200000, high_ticks=205000,
            low_ticks=190000, close_ticks=199000, finite_capacity_lots=20, **identity(103, 2 * HOUR, MS)),
        controller.open_event(controller_id=1, bar_id=2 * HOUR, open_ticks=199100, signal_side=-1,
            dist_num=3, dist_den=100, finite_capacity_lots=0, **identity(104, 2 * HOUR, 2 * MS)),
    )


def request(events=None):
    profile = OrderExecutionProfile(revision=1, maximum_orders=32, maximum_reports_per_order=64,
        maximum_commands_per_callback=8, submit_latency_ns=0, cancel_latency_ns=0,
        amend_latency_ns=0, feedback_latency_ns=0)
    binding = OrderExecutionInstrument(symbol=2, definition_revision=1, kind="position", instrument=1,
        price_quantum="0.01", quantity_quantum="0.001", minimum_lots=1, maximum_lots=100000,
        minimum_quote_notional_count=0)
    price = lambda value: FinancialPrice(value, 0, 0, maximum_age_ns=3 * HOUR)
    # Supplied model-only risk inputs; USDT/USD is explicitly not fixed at one.
    fx, marks = (price(1.001), price(2000.0), price(1.0)), (price(2000.0), price(2000.0))
    risk = RiskRequest(frame=RiskFrame(0, 2, fx, marks), profiles=(RiskProfile(
        account=0, profile_id=1, revision=1, effective_at=0, available_at=0,
        maximum_age_ns=3 * HOUR, method="gross",
        collateral=tuple(CollateralSchedule(currency, (CollateralTier(None, 1.0),)) for currency in (0, 1, 2)),
        margin=MarginParameters(0.1, 0.005)),))
    return FinancialReplayRequest(accounts=(0,), currencies=tuple(FinancialCurrency("0.00000001") for _ in range(3)),
        operations=(), as_of=2 * HOUR + 2 * MS, reporting_currency=2, fx=fx, marks=marks,
        instruments=(FinancialInstrument(0, "0.001"), FinancialInstrument(2, "0.001")),
        admission="model_proposal", carry_bundle=CarryBundle(tape() if events is None else events),
        order_bundle=OrderExecutionBundle(profile=profile, instruments=(binding,), initial_risk=risk,
            risk_observation_plan=OrderRiskObservationPlan()))


def test_payload_and_modeled_clock_contract_is_explicit_and_frozen():
    config, opening, completed, next_open = tape()
    assert controller.CAPABILITY == "financial_ohlc_controller_v1"
    assert config.payload == (1, 0, 2, 1, 100 * 10**8, 2_000_000)
    assert opening.payload == (1, HOUR, 200000, 1, 3, 100, 50)
    assert completed.payload == (1, HOUR, 200000, 205000, 190000, 199000, 20)
    assert completed.economic_at == next_open.economic_at
    assert completed.available_at + MS == next_open.available_at
    assert opening.received_at == opening.economic_at + 2 * MS
    assert all(type(event) is CarryEvent for event in tape())
    with pytest.raises(FrozenInstanceError):
        config.payload = ()
    value = request()
    original = value.carry_bundle.events
    assert controller.validate_request(value) is True
    assert value.carry_bundle.events is original


def test_noncontroller_inputs_keep_legacy_path_without_profile_validation():
    assert controller.validate_request(replace(request(), carry_bundle=None, order_bundle=None)) is False
    assert controller.validate_request(replace(request(()), order_bundle=None, admission="recorded_fact")) is False
    funding = CarryEvent(500, "funding_entitlement", (0, 0, -5), HOUR, HOUR, 800, 1)
    value = request((funding,))
    assert controller.validate_request(value) is False
    assert value.carry_bundle.events[0] is funding


@pytest.mark.parametrize("length", (1, 2, 3, 4))
def test_configured_and_terminal_open_prefixes_are_valid(length):
    events = tape()[:length]
    value = replace(request(events), as_of=events[-1].available_at)
    assert controller.validate_request(value)


@pytest.mark.parametrize("kind", ("ta_bar_open_v2", "ta_bar_open_v1_suffix", "ta_bar_unknown", "ta_bar"))
def test_unknown_controller_prefix_is_never_silently_legacy(kind):
    with pytest.raises(ValueError, match="unsupported"):
        controller.validate_request(request((replace(tape()[1], kind=kind),)))


@pytest.mark.parametrize("changes", [dict(event_id=True), dict(source_id=1.0), dict(source_sequence=False),
    dict(event_id=2**63), dict(economic_at=2**63), dict(received_at=None), dict(microstep=True),
    dict(microstep=1), dict(revision=1), dict(rate="0.0"), dict(reference="100"), dict(law="nominal_apr"),
    dict(fees=((0, 2, 1),)), dict(fees=[]), dict(causes=(101,)), dict(available_at=HOUR),
    dict(received_at=HOUR + 3 * MS)])
def test_event_field_and_unused_value_negatives(changes):
    events = list(tape())
    events[1] = replace(events[1], **changes)
    with pytest.raises((ValueError, TypeError)):
        controller.validate_request(request(tuple(events)))


@pytest.mark.parametrize("index,value", ((0, False), (1, -1), (2, 200000.0), (3, 2),
    (4, 0), (5, 0), (6, -1), (6, 2**63)))
def test_open_payload_is_strict_int64_without_float_or_bool_coercion(index, value):
    events = list(tape())
    payload = list(events[1].payload)
    payload[index] = value
    events[1] = replace(events[1], payload=tuple(payload))
    with pytest.raises((ValueError, TypeError)):
        controller.validate_request(request(tuple(events)))


@pytest.mark.parametrize("mutate", [
    lambda e: (e[1], e[0], *e[2:]),
    lambda e: (e[0], e[0], *e[1:]),
    lambda e: (e[0], e[2]),
    lambda e: (e[0], e[1], e[3]),
    lambda e: (e[0], e[1], replace(e[2], payload=(2, *e[2].payload[1:]))),
    lambda e: (e[0], e[1], replace(e[2], payload=(1, 2 * HOUR, *e[2].payload[2:]))),
    lambda e: (e[0], e[1], replace(e[2], payload=(1, HOUR, 200001, *e[2].payload[3:]))),
    lambda e: (e[0], e[1], replace(e[2], economic_at=3 * HOUR,
        available_at=3 * HOUR + MS, received_at=3 * HOUR + MS)),
    lambda e: (*e[:3], replace(e[3], payload=(1, 3 * HOUR, *e[3].payload[2:]))),
    lambda e: (*e[:3], replace(e[3], economic_at=3 * HOUR,
        available_at=3 * HOUR + 2 * MS, received_at=3 * HOUR + 2 * MS)),
    lambda e: (e[0], replace(e[1], event_id=e[0].event_id), *e[2:]),
    lambda e: (e[0], replace(e[1], source_sequence=e[0].source_sequence), *e[2:]),
])
def test_config_bar_identity_causality_and_continuity_negatives(mutate):
    with pytest.raises((ValueError, TypeError)):
        controller.validate_request(request(tuple(mutate(tape()))))


@pytest.mark.parametrize("field,value", (("price_quantum", "0.001"), ("quantity_quantum", "0.01")))
def test_order_definition_units_cannot_change(field, value):
    value_request = request()
    bundle = value_request.order_bundle
    wrong = replace(bundle.instruments[0], **{field: value})
    with pytest.raises(ValueError, match="unit mismatch"):
        controller.validate_request(replace(value_request, order_bundle=replace(bundle, instruments=(wrong,))))


@pytest.mark.parametrize("field,value", (("settlement", 0), ("quantity_quantum", "0.01"),
    ("multiplier", "2"), ("product", "inverse"), ("price_domain", "signed")))
def test_financial_instrument_is_explicit_modeled_usd_linear(field, value):
    value_request = request()
    wrong = replace(value_request.instruments[1], **{field: value})
    with pytest.raises(ValueError):
        controller.validate_request(replace(value_request, instruments=(value_request.instruments[0], wrong)))


@pytest.mark.parametrize("latency", ("submit_latency_ns", "cancel_latency_ns", "amend_latency_ns", "feedback_latency_ns"))
def test_delayed_ordinary_order_profiles_are_not_supported(latency):
    value = request()
    bundle = value.order_bundle
    with pytest.raises(ValueError, match="zero-latency"):
        controller.validate_request(replace(value, order_bundle=replace(bundle,
            profile=replace(bundle.profile, **{latency: 1}))))


def test_wrong_currency_missing_binding_alias_and_past_horizon_reject():
    value = request()
    wrong_currency = (*value.currencies[:2], FinancialCurrency("0.01"))
    bundle = value.order_bundle
    alias = replace(bundle.instruments[0], symbol=3)
    invalid = (replace(value, currencies=wrong_currency), replace(value, accounts=(1,)),
        replace(value, as_of=HOUR), replace(value, admission="recorded_fact"),
        replace(value, order_bundle=None),
        replace(value, order_bundle=replace(bundle, instruments=(alias,))),
        replace(value, order_bundle=replace(bundle, instruments=(*bundle.instruments, alias))))
    for item in invalid:
        with pytest.raises((ValueError, TypeError)):
            controller.validate_request(item)


@pytest.mark.parametrize("index,value", ((0, 0), (1, 1), (2, 1), (3, 0), (4, 0), (5, 0), (5, 2**63)))
def test_configuration_payload_is_fixed_and_bounded(index, value):
    events = list(tape())
    payload = list(events[0].payload)
    payload[index] = value
    events[0] = replace(events[0], payload=tuple(payload))
    with pytest.raises((ValueError, TypeError)):
        controller.validate_request(request(tuple(events)))


@pytest.mark.parametrize("payload", ((1, HOUR, 200000, 199000, 190000, 200000, 20),
    (1, HOUR, 200000, 205000, 201000, 200000, 20), (1, HOUR, 200000, 205000, 190000, 206000, 20),
    (1, HOUR, 200000, 205000, 0, 199000, 20), (1, HOUR, 200000, 205000, 190000, 199000, True)))
def test_completed_range_rejects_invalid_ohlc_or_boolean_capacity(payload):
    events = list(tape())
    events[2] = replace(events[2], payload=payload)
    with pytest.raises((ValueError, TypeError)):
        controller.validate_request(request(tuple(events)))


@pytest.mark.parametrize("field", ("recorded_reports", "liquidity_bundle", "algorithm_bundle",
    "package_bundle", "business_response_plan"))
def test_incompatible_modes_reject_even_if_frozen_bundle_was_tampered(field):
    value = request()
    bundle = replace(value.order_bundle)
    object.__setattr__(bundle, field, (object(),) if field == "recorded_reports" else object())
    with pytest.raises((ValueError, TypeError)):
        controller.validate_request(replace(value, order_bundle=bundle))


def test_product_managed_and_mutable_feature_tapes_reject():
    value = request()
    invalid = (replace(value, product_bundle=ProductBundle(())),
        replace(value, carry_bundle=CarryBundle(list(tape()))))
    for item in invalid:
        with pytest.raises((ValueError, TypeError)):
            controller.validate_request(item)


def test_ordinary_funding_event_phase_and_object_are_not_rewritten():
    events = tape()
    funding = CarryEvent(700, "funding_entitlement", (0, 0, -3), 2 * HOUR, 2 * HOUR, 88, 1,
        received_at=2 * HOUR, reference="2000")
    mixed = (*events[:2], funding, *events[2:])
    value = request(mixed)
    assert controller.validate_request(value)
    assert value.carry_bundle.events is mixed
    assert value.carry_bundle.events[2] is funding
    assert funding.available_at < events[2].available_at < events[3].available_at


def test_controller_sources_do_not_alias_ordinary_carry_and_sequences_do_not_reverse():
    events = tape()
    collision = CarryEvent(events[1].event_id, "funding_estimate", (0, 0), 0, 0, 88, 1)
    source_collision = replace(collision, event_id=700, source_id=events[1].source_id,
        source_sequence=events[1].source_sequence)
    reversed_source = (replace(events[0], source_sequence=500), *events[1:])
    for candidate in ((*events, collision), (*events, source_collision), reversed_source):
        with pytest.raises(ValueError):
            controller.validate_request(request(candidate))


def test_no_helper_coercion_or_implicit_publication_clocks():
    opening = tape()[1]
    with pytest.raises(ValueError, match="immutable"):
        controller.controller_event(controller.OPEN, list(opening.payload), **identity(800, HOUR, 2 * MS))
    with pytest.raises(TypeError):
        controller.controller_event(controller.OPEN, opening.payload, event_id=800, source_id=10,
            source_sequence=1, economic_at=HOUR, available_at=HOUR + 2 * MS)
    with pytest.raises(ValueError, match="hourly"):
        controller.controller_event(controller.OPEN, opening.payload, **identity(800, HOUR + 1, 2 * MS))


@pytest.mark.parametrize("ordinal", (0, 1, 2))
def test_bar_id_must_match_economic_start_not_row_ordinal(ordinal):
    events = tape()
    opening = replace(events[1], payload=(1, ordinal, *events[1].payload[2:]))
    completed = replace(events[2], payload=(1, ordinal, *events[2].payload[2:]))
    with pytest.raises(ValueError, match="Unix-nanosecond bar start"):
        controller.validate_request(request((events[0], opening)))
    with pytest.raises(ValueError, match="Unix-nanosecond bar start"):
        controller.validate_request(request((events[0], events[1], completed)))


def test_unix_epoch_zero_is_a_valid_nonnegative_bar_identity():
    config = replace(tape()[0], economic_at=0, available_at=0, received_at=0)
    opening = controller.open_event(controller_id=1, bar_id=0, open_ticks=200000, signal_side=0,
        dist_num=0, dist_den=1, finite_capacity_lots=0, **identity(102, 0, 2 * MS))
    value = request((config, opening))
    risk = value.order_bundle.initial_risk
    fx = tuple(replace(price, economic_at=-1, available_at=-1) for price in risk.frame.fx)
    marks = tuple(replace(price, economic_at=-1, available_at=-1) for price in risk.frame.marks)
    risk = replace(risk, frame=replace(risk.frame, as_of=-1, fx=fx, marks=marks),
        profiles=tuple(replace(profile, effective_at=-1, available_at=-1) for profile in risk.profiles))
    value = replace(value, as_of=2 * MS, order_bundle=replace(value.order_bundle, started_at=-1, initial_risk=risk))
    assert controller.validate_request(value)


def test_contiguous_bar_identity_advances_one_hour_and_reporting_unit_is_not_assumed():
    value = request()
    assert value.carry_bundle.events[3].payload[1] - value.carry_bundle.events[1].payload[1] == HOUR
    assert controller.validate_request(replace(value, reporting_currency=0))
    events = value.carry_bundle.events
    # Both timestamps and IDs agree locally, but a missing hourly bar still rejects.
    skipped = replace(events[3], payload=(1, 3 * HOUR, *events[3].payload[2:]), economic_at=3 * HOUR,
        available_at=3 * HOUR + 2 * MS, received_at=3 * HOUR + 2 * MS)
    with pytest.raises(ValueError, match="continuous"):
        controller.validate_request(replace(value, carry_bundle=CarryBundle((*events[:3], skipped)),
            as_of=skipped.available_at))


def test_controller_binding_is_exclusive_but_ordinary_other_instrument_orders_remain_valid():
    value = request()
    bundle = value.order_bundle
    other = replace(bundle.instruments[0], symbol=1, instrument=0)
    command = OrderExecutionCommand(command_id=10, order_id=10, action="place", task_id=10, revision_id=1,
        account=0, symbol=1, side=1, style="market", tif="gtc", demand_unit="lots", demand_count=1,
        reduce_only=False, post_only=False)
    scheduled = OrderExecutionScheduledCommand(command=command, event_id=700, source_id=800,
        source_sequence=1, economic_at=0, available_at=0, received_at=0)
    opportunity = OrderExecutionOpportunity(event_id=701, source_id=800, source_sequence=2,
        economic_at=0, available_at=0, received_at=0, liquidity_id=10, symbol=1, side=1,
        price_ticks=200000, lots=1, role="taker", maximum_age_ns=0)
    allowed = replace(bundle, instruments=(*bundle.instruments, other), scheduled_commands=(scheduled,),
        opportunities=(opportunity,))
    assert controller.validate_request(replace(value, order_bundle=allowed))
    targeted_command = replace(scheduled, command=replace(command, symbol=2))
    with pytest.raises(ValueError, match="exclusive"):
        controller.validate_request(replace(value, order_bundle=replace(allowed, scheduled_commands=(targeted_command,))))
    with pytest.raises(ValueError, match="ordinary price opportunities"):
        controller.validate_request(replace(value, order_bundle=replace(allowed,
            opportunities=(replace(opportunity, symbol=2),))))
    direct_fill = FinancialOperation(1, 1, "position_fill", (0, 1, 1), 0, 0, price="2000")
    with pytest.raises(ValueError, match="supplied position fills"):
        controller.validate_request(replace(value, operations=(direct_fill,)))


def test_public_envelope_infers_controller_capability_without_replacing_financial_input():
    from quantbt.contracts._shared import ContractError
    from quantbt.core.financial_transport import FinancialExecutionRequestV1

    value = request()
    envelope = FinancialExecutionRequestV1(financial=value)
    assert envelope.financial is value
    assert controller.CAPABILITY in envelope.handshake.required_capabilities
    envelope.validate_components()
    legacy = FinancialExecutionRequestV1(financial=replace(value, carry_bundle=None))
    assert controller.CAPABILITY not in legacy.handshake.required_capabilities
    downgraded = replace(envelope.handshake, required_capabilities=tuple(
        capability for capability in envelope.handshake.required_capabilities if capability != controller.CAPABILITY))
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY"):
        FinancialExecutionRequestV1(financial=value, handshake=downgraded)


def test_real_boundary_validator_rejects_old_wheel_descriptor_without_finance_or_native_import():
    from dataclasses import asdict
    from types import SimpleNamespace

    from quantbt.contracts._shared import ContractError
    from quantbt.contracts.compatibility import require_native_boundary
    from quantbt.core.financial_transport import FinancialExecutionRequestV1

    handshake = FinancialExecutionRequestV1(financial=request()).handshake
    descriptor = asdict(handshake)
    descriptor["required_capabilities"] = tuple(
        capability for capability in handshake.required_capabilities if capability != controller.CAPABILITY)
    calls = []

    def old_descriptor():
        calls.append("descriptor")
        return descriptor

    old_wheel = SimpleNamespace(__version__="0.4.4", q121_boundary_descriptor=old_descriptor)
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY"):
        require_native_boundary(handshake, old_wheel)
    assert calls == ["descriptor"]
    with pytest.raises(ContractError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        require_native_boundary(handshake, SimpleNamespace(__version__="0.4.4"))
    capable_descriptor = SimpleNamespace(q121_boundary_descriptor=lambda: asdict(handshake))
    assert require_native_boundary(handshake, capable_descriptor) == handshake.fingerprint


def test_delayed_configuration_is_not_a_supported_clock_variant():
    events = tape()
    delayed = replace(events[0], available_at=6 * MS, received_at=6 * MS)
    with pytest.raises(ValueError, match="configure clocks"):
        controller.validate_request(request((delayed, *events[1:])))


@pytest.mark.parametrize("numerator,denominator", ((3, 100), (0, 2), (1, 1), (-1, 1), (False, 1), (0, True)))
def test_neutral_signal_rejects_noncanonical_unused_distance(numerator, denominator):
    events = tape()
    neutral = replace(events[1], payload=(1, HOUR, 200000, 0, numerator, denominator, 0))
    with pytest.raises((ValueError, TypeError)):
        controller.validate_request(request((events[0], neutral)))


def test_neutral_signal_uses_exact_zero_over_one_and_keeps_existing_risk_source():
    events = tape()
    neutral = controller.open_event(controller_id=1, bar_id=HOUR, open_ticks=200000, signal_side=0,
        dist_num=0, dist_den=1, finite_capacity_lots=0, **identity(102, HOUR, 2 * MS))
    value = request((events[0], neutral))
    initial_risk = value.order_bundle.initial_risk
    assert controller.validate_request(value)
    assert value.order_bundle.initial_risk is initial_risk


def test_initial_native_gross_risk_is_required_without_python_valuation():
    value = request()
    bundle, risk = value.order_bundle, value.order_bundle.initial_risk
    invalid = (None, replace(risk, profiles=()),
        replace(risk, profiles=(replace(risk.profiles[0], method="net"),)),
        replace(risk, profiles=(replace(risk.profiles[0], account=1),)))
    for missing_or_wrong in invalid:
        with pytest.raises((ValueError, TypeError), match="initial.*risk"):
            controller.validate_request(replace(value, order_bundle=replace(bundle, initial_risk=missing_or_wrong)))


@pytest.mark.parametrize("bucket", (3, 4))
def test_opening_principal_and_interest_debt_are_not_supported(bucket):
    balances = [100, 0, 0, 0, 0, 0, 0]
    balances[bucket] = 1
    with pytest.raises(ValueError, match="principal or interest debt"):
        controller.validate_request(replace(request(), opening_balances=((0, 2, tuple(balances)),)))


def test_initial_ta_must_be_flat_and_all_borrowing_limits_zero():
    value = request()
    for currency in range(3):
        currencies = list(value.currencies)
        currencies[currency] = replace(currencies[currency], principal_limit=1)
        with pytest.raises(ValueError, match="no-borrow"):
            controller.validate_request(replace(value, currencies=tuple(currencies)))
    with pytest.raises(ValueError, match="initially be flat"):
        controller.validate_request(replace(value, opening_positions=((0, 1, 1, 2000.0, 0),)))
    assert controller.validate_request(replace(value, opening_positions=((0, 1, 0, 0.0, 0),)))


def test_controller_setup_requires_risk_observations_and_strictly_later_configuration():
    value = request()
    bundle = value.order_bundle
    with pytest.raises(TypeError, match="OrderRiskObservationPlan"):
        controller.validate_request(replace(value, order_bundle=replace(bundle, risk_observation_plan=None)))
    events = value.carry_bundle.events
    at_setup = replace(events[0], economic_at=bundle.started_at, available_at=bundle.started_at,
        received_at=bundle.started_at)
    with pytest.raises(ValueError, match="strictly after order setup"):
        controller.validate_request(replace(value, carry_bundle=CarryBundle((at_setup, *events[1:]))))
    assert events[0].economic_at == events[0].available_at == events[0].received_at == 5 * MS
    assert controller.validate_request(replace(value, carry_bundle=CarryBundle(events[:1]), as_of=5 * MS))
