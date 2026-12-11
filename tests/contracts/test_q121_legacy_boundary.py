"""Q121-02-W02/W03/W06 strict canonical ingress, without executing an engine."""

from dataclasses import replace
from decimal import Decimal, Inexact, Rounded, localcontext

import pytest

from test_q121_identity_profiles import START, catalog_fixture

from quantbt.contracts._shared import ContractError, canonical_json
from quantbt.contracts.catalog import InstrumentCatalogV1
from quantbt.contracts.identity import IdentityRegistryV1
from quantbt.contracts.legacy_validation import (
    validate_canonical_commands,
    validate_raw_catalog_inputs,
)
from quantbt.contracts.numeric import DecimalQuantumV1
from quantbt.core.instrument_registry_v2 import prepare_instrument_registry_v2
from quantbt.core.orders import OrderAction, OrderCommand
from quantbt.core.schema import FeeModel, InstrumentSpec, OrderSide, OrderType


def _inputs(*, multiplier="10", tick="0.05", step="0.1", fee="0", leverage="1"):
    catalog = catalog_fixture(multiplier=multiplier, price_tick=tick)
    catalog = replace(catalog, definitions=(replace(catalog.definitions[0],
                      quantity_step=DecimalQuantumV1(step)),))
    profiles = []
    for profile in catalog.profiles:
        payload = profile.payload
        if profile.ref.kind == "fee":
            payload["rate"] = fee
        elif profile.ref.kind == "risk":
            payload["leverage_limit"] = leverage
        profiles.append(replace(profile, payload_json=canonical_json(payload)))
    catalog = replace(catalog, profiles=tuple(profiles))
    spec = InstrumentSpec("PAIR", contract_size=Decimal(multiplier), tick_size=Decimal(tick),
        lot_size=Decimal(step), fee_model=FeeModel(taker=Decimal(fee)), metadata={
            "venue": catalog.identities.instruments[0].venue,
            "settlement_currency": catalog.definitions[0].units.settlement_asset,
            "leverage_limit": Decimal(leverage),
        })
    return catalog, spec


def _raw(catalog, spec, **overrides):
    options = dict(contract_size=None, leverage=1.0, fee_rate=0.0,
                   qty_step=None, min_qty=None, min_notional=None)
    options.update(overrides)
    return validate_raw_catalog_inputs({"PAIR": spec}, ("PAIR",), catalog,
        effective_at=START, known_at=START, allow_counterfactual=False, **options)


def _registry(*, minimum="0.1", maximum="0.2", min_notional="0", step="0.1", multiplier="10"):
    catalog, spec = _inputs(step=step, multiplier=multiplier)
    spec = replace(spec, min_qty=Decimal(minimum), min_notional=Decimal(min_notional),
                   metadata={**spec.metadata, "max_qty": Decimal(maximum)})
    return prepare_instrument_registry_v2(specs={"PAIR": spec}, catalog=catalog,
        effective_at=START, known_at=START, leverage=1, fee_rate=0)


def _place(**overrides):
    values = dict(timestamp=START, symbol="PAIR", side=OrderSide.BUY,
                  order_type=OrderType.LIMIT, qty=Decimal("0.1"),
                  price=Decimal("100.05"), order_id="entry")
    values.update(overrides)
    return OrderCommand(**values)


def _assert_error(code, operation, *, field=None):
    with pytest.raises(ContractError) as caught:
        operation()
    assert caught.value.code == code
    if field is not None:
        assert caught.value.field == field
    assert caught.value.action


def test_q121_raw_exact_fields_return_the_original_resolved_binding():
    catalog, spec = _inputs()
    before = spec.metadata.copy()
    result = _raw(catalog, spec)
    assert result == catalog.bind(("PAIR",), effective_at=START, known_at=START)
    assert spec.metadata == before


@pytest.mark.parametrize("name,value,field", [
    ("qty_step", Decimal("0.100000000000000001"), "quantity_step"),
    ("leverage", Decimal("1.000000000000000001"), "leverage_limit"),
])
def test_q121_raw_scalar_mismatch_cannot_disappear_in_float_cast(name, value, field):
    catalog, spec = _inputs()
    assert float(value) == (0.1 if name == "qty_step" else 1.0)
    _assert_error("LEGACY_FIELD_MISMATCH", lambda: _raw(catalog, spec, **{name: value}), field=field)


def test_q121_raw_fee_rate_matches_before_float_cast():
    catalog, spec = _inputs(fee="0.1")
    rate = Decimal("0.100000000000000001")
    assert float(rate) == 0.1
    _assert_error("LEGACY_FIELD_MISMATCH", lambda: _raw(catalog, spec, fee_rate=rate),
                  field="one_way_fee_rate")


@pytest.mark.parametrize("source", ["override", "spec"])
def test_q121_raw_integer_multiplier_does_not_lose_the_53rd_bit(source):
    catalog, spec = _inputs(multiplier=str(2**53))
    assert float(2**53 + 1) == float(2**53)
    if source == "spec":
        spec = replace(spec, contract_size=2**53 + 1)
    options = {"contract_size": 2**53 + 1} if source == "override" else {}
    _assert_error("LEGACY_FIELD_MISMATCH", lambda: _raw(catalog, spec, **options),
                  field="contract_multiplier")


@pytest.mark.parametrize("name,field", [("tick_size", "price_tick"), ("lot_size", "quantity_step")])
def test_q121_raw_exact_spec_grids_are_not_normalized_through_float(name, field):
    catalog, spec = _inputs(tick="0.1")
    spec = replace(spec, **{name: Decimal("0.100000000000000001")})
    _assert_error("LEGACY_FIELD_MISMATCH", lambda: _raw(catalog, spec), field=field)


def test_q121_raw_mapping_override_is_checked_without_float_cast():
    catalog, spec = _inputs()
    _assert_error("LEGACY_FIELD_MISMATCH", lambda: _raw(catalog, spec,
        qty_step={"PAIR": Decimal("0.100000000000000001")}), field="quantity_step")


@pytest.mark.parametrize("options,field", [
    (dict(step="0.100000000000000001"), "quantity_step"),
    (dict(multiplier=str(2**53 + 1)), "contract_multiplier"),
])
def test_q121_matching_exact_catalog_value_must_also_survive_legacy_projection(options, field):
    catalog, spec = _inputs(**options)
    _assert_error("LEGACY_NUMERIC_PRECISION", lambda: _raw(catalog, spec), field=field)


def test_q121_raw_precedence_matches_current_factory_overrides():
    catalog, spec = _inputs()
    spec = replace(spec, contract_size=20, lot_size=Decimal("0.2"),
        fee_model=FeeModel(taker=Decimal("0.2")), metadata={**spec.metadata, "leverage_limit": 5})
    binding = _raw(catalog, spec, contract_size={"PAIR": 10}, qty_step={"PAIR": Decimal("0.1")})
    assert binding.definitions == catalog.definitions


def test_q121_raw_none_and_missing_mapping_keys_use_spec_metadata_fallbacks():
    catalog, spec = _inputs(fee="0.1", leverage="3")
    expected = catalog.bind(("PAIR",), effective_at=START, known_at=START)
    assert _raw(catalog, spec, fee_rate=None, leverage=None) == expected
    assert _raw(catalog, spec, fee_rate={}, leverage={}, contract_size={}, qty_step={}) == expected
    assert _raw(catalog, spec, fee_rate={"unrequested": Decimal("NaN")}, leverage={}) == expected


@pytest.mark.parametrize("name", ["min_qty", "min_notional"])
def test_q121_raw_minima_cannot_be_silently_weakened_by_float_cast(name):
    catalog, spec = _inputs()
    field = "min_quantity" if name == "min_qty" else "min_notional"
    _assert_error("LEGACY_NUMERIC_PRECISION", lambda: _raw(catalog, spec,
        **{name: Decimal("0.100000000000000001")}), field=field)
    _assert_error("INVALID_NUMERIC_DOMAIN", lambda: _raw(catalog, spec, **{name: -1}), field=field)
    assert _raw(catalog, spec, **{name: Decimal("0.2")}).instrument_ids


@pytest.mark.parametrize("key", ["max_qty", "max_quantity"])
@pytest.mark.parametrize("value,code", [
    (-1, "INVALID_NUMERIC_DOMAIN"),
    (Decimal("NaN"), "NONFINITE_NUMBER"),
    (float("inf"), "NONFINITE_NUMBER"),
    (Decimal("0.200000000000000001"), "LEGACY_NUMERIC_PRECISION"),
])
def test_q121_raw_maximum_rejects_negative_nonfinite_and_precision_loss(key, value, code):
    catalog, spec = _inputs()
    spec = replace(spec, metadata={**spec.metadata, key: value})
    _assert_error(code, lambda: _raw(catalog, spec), field="max_quantity")


def test_q121_raw_maximum_zero_means_no_cap_and_alias_precedence_is_preserved():
    catalog, spec = _inputs()
    for key in ("max_qty", "max_quantity"):
        for maximum in (None, 0, Decimal("0.2")):
            configured = replace(spec, metadata={**spec.metadata, key: maximum})
            assert _raw(catalog, configured, min_qty=Decimal("0.1")).instrument_ids
    configured = replace(spec, metadata={**spec.metadata, "max_qty": 0,
                                        "max_quantity": Decimal("0.200000000000000001")})
    assert _raw(catalog, configured, min_qty=Decimal("0.3")).instrument_ids
    configured = replace(spec, metadata={**spec.metadata, "max_qty": Decimal("0.1")})
    _assert_error("INVALID_NUMERIC_DOMAIN", lambda: _raw(catalog, configured, min_qty=Decimal("0.2")),
                  field="max_quantity")


@pytest.mark.parametrize("schedule", [None, "fee"])
def test_q121_raw_fee_schedule_identity_is_forwarded_to_the_shared_bind_guard(monkeypatch, schedule):
    from quantbt.contracts import legacy_validation

    catalog, spec = _inputs()
    if schedule is not None:
        spec = replace(spec, metadata={**spec.metadata, "fee_schedule_id": schedule})
    original = legacy_validation.bind_legacy_rules
    seen = []

    def checked(rules, *args, **kwargs):
        seen.append(rules[0].fee_schedule_id)
        return original(rules, *args, **kwargs)

    monkeypatch.setattr(legacy_validation, "bind_legacy_rules", checked)
    assert _raw(catalog, spec).instrument_ids
    assert seen == [schedule or "default"]


@pytest.mark.parametrize("value,code", [(True, "INVALID_NUMBER"),
    (Decimal("NaN"), "NONFINITE_NUMBER"), (float("inf"), "NONFINITE_NUMBER")])
def test_q121_raw_invalid_scalar_errors_are_actionable(value, code):
    catalog, spec = _inputs()
    _assert_error(code, lambda: _raw(catalog, spec, qty_step=value), field="quantity_step")


@pytest.mark.parametrize("field,value,code", [
    ("price", Decimal("100.03"), "OFF_GRID"),
    ("trigger_price", Decimal("100.03"), "OFF_GRID"),
    ("qty", Decimal("0.15"), "OFF_GRID"),
    ("qty", Decimal("0.3"), "MAX_QTY"),
    ("qty", float("inf"), "NONFINITE_NUMBER"),
    ("qty", True, "INVALID_NUMBER"),
])
def test_q121_canonical_command_supplied_values_fail_before_any_rounding(field, value, code):
    registry = _registry()
    if code == "NONFINITE_NUMBER":
        command = _place()
        # Exercise the catalog guard on an order restored from before typed validation.
        object.__setattr__(command, field, value)
    else:
        command = _place(**{field: value})
    _assert_error(code, lambda: validate_canonical_commands((command,), registry),
                  field=f"commands[0].{field}")


def test_q121_amend_nonfinite_price_reaches_the_canonical_guard():
    registry = _registry()
    command = OrderCommand(START, action=OrderAction.AMEND, target_order_id="prior-run",
                           symbol="PAIR", price=100.05)
    object.__setattr__(command, "price", float("nan"))
    _assert_error("NONFINITE_NUMBER", lambda: validate_canonical_commands((command,), registry),
                  field="commands[0].price")


@pytest.mark.parametrize("name,control,mismatch,multiplier,field", [
    ("qty_step", Decimal("0.1"), Decimal("0.100000000000000001"), "10", "quantity_step"),
    ("contract_size", 2**53, 2**53 + 1, str(2**53), "contract_multiplier"),
])
def test_q121_public_factory_rejects_precision_hidden_mismatches(name, control, mismatch, multiplier, field):
    from quantbt import QuantBTEndpoint

    catalog, spec = _inputs(multiplier=multiplier)
    options = dict(specs={"PAIR": spec}, catalog=catalog, effective_at=START,
                   known_at=START, leverage=1, fee_rate=0)
    registry = QuantBTEndpoint.prepare_instruments(**options, **{name: control})
    assert registry.canonical_binding.definitions == catalog.definitions
    _assert_error("LEGACY_FIELD_MISMATCH", lambda: QuantBTEndpoint.prepare_instruments(
        **options, **{name: mismatch}), field=field)


def test_q121_canonical_command_explicit_purpose_rounding_is_a_caller_decision():
    registry = _registry()
    command = _place(price=registry.rule_for("PAIR").quantize_price(100.03, "limit_buy"))
    assert command.price == 100
    assert validate_canonical_commands((command,), registry) == (command,)


def test_q121_canonical_quantity_and_notional_minima_have_exact_boundaries():
    registry = _registry(minimum="0.2", maximum="0.3", min_notional="200.1")
    below = _place(qty=Decimal("0.1"))
    _assert_error("MIN_QTY", lambda: validate_canonical_commands((below,), registry))
    under_notional = _place(qty=Decimal("0.2"), price=Decimal("100.00"))
    _assert_error("MIN_NOTIONAL", lambda: validate_canonical_commands((under_notional,), registry),
                  field="commands[0].notional")
    boundary = _place(qty=Decimal("0.2"), price=Decimal("100.05"))
    assert validate_canonical_commands((boundary,), registry) == (boundary,)


def test_q121_valid_commands_and_control_fields_are_preserved_without_replacement():
    registry = _registry()
    commands = (
        _place(qty=Decimal("0.2"), metadata={"caller": "retained"}),
        _place(action=OrderAction.REPLACE, target_order_id="entry", order_id="replacement"),
        OrderCommand(START, action=OrderAction.AMEND, target_order_id="replacement", qty=Decimal("0.1")),
        OrderCommand(START, action=OrderAction.CANCEL, target_order_id="unknown"),
        OrderCommand(START, action=OrderAction.CANCEL_ALL),
    )
    result = validate_canonical_commands(commands, registry)
    assert result is commands
    assert all(left is right for left, right in zip(result, commands))
    assert result[2].symbol is None and result[2].price is None
    assert result[0].metadata == {"caller": "retained"}
    assert validate_canonical_commands((), registry) == ()


@pytest.mark.parametrize("fields", [dict(price=Decimal("100.05")), dict(qty=Decimal("0.1")),
    dict(trigger_price=Decimal("100.05")), {}])
def test_q121_partial_amendments_do_not_invent_missing_notional_operands(fields):
    registry = _registry(min_notional="1000")
    command = OrderCommand(START, action=OrderAction.AMEND, target_order_id="prior-run", **fields)
    assert validate_canonical_commands((command,), registry) == (command,)


def test_q121_stop_market_trigger_is_not_substituted_for_execution_price():
    registry = _registry(min_notional="1000")
    command = _place(order_type=OrderType.STOP_MARKET, price=None, trigger_price=Decimal("100.05"))
    assert validate_canonical_commands((command,), registry) == (command,)


def test_q121_symbol_less_amendment_still_checks_each_supplied_field():
    registry = _registry()
    command = OrderCommand(START, action=OrderAction.AMEND, target_order_id="prior-run", price=Decimal("100.03"))
    _assert_error("OFF_GRID", lambda: validate_canonical_commands((command,), registry),
                  field="commands[0].price")


def _two_instrument_registry():
    first, first_spec = _inputs()
    second = catalog_fixture(alias="OTHER", namespace="other-", multiplier="10", price_tick="0.05")
    profiles = tuple(replace(profile, ref=replace(profile.ref, profile_id="other-" + profile.ref.profile_id))
                     for profile in second.profiles)
    definition = replace(second.definitions[0], profiles=tuple(profile.ref for profile in profiles))
    identities = IdentityRegistryV1(first.identities.assets + second.identities.assets,
        first.identities.instruments + second.identities.instruments,
        first.identities.aliases + second.identities.aliases)
    catalog = InstrumentCatalogV1(identities, first.definitions + (definition,), first.profiles + profiles)
    second_spec = replace(first_spec, symbol="OTHER", metadata={
        "venue": second.identities.instruments[0].venue,
        "settlement_currency": definition.units.settlement_asset})
    # Legacy scalar accounts require one settlement identity, even for two venues.
    definition = replace(definition, units=replace(definition.units,
        quote_asset=first.definitions[0].units.quote_asset,
        settlement_asset=first.definitions[0].units.settlement_asset))
    catalog = replace(catalog, definitions=first.definitions + (definition,))
    second_spec = replace(second_spec, metadata={**second_spec.metadata,
        "settlement_currency": definition.units.settlement_asset})
    return prepare_instrument_registry_v2(specs={"PAIR": first_spec, "OTHER": second_spec}, catalog=catalog,
        effective_at=START, known_at=START, leverage=1, fee_rate=0)


def test_q121_multi_instrument_amendment_resolves_an_explicit_tape_order_id():
    registry = _two_instrument_registry()
    placed = _place()
    amend = OrderCommand(START, action=OrderAction.AMEND, target_order_id="entry", qty=Decimal("0.2"))
    commands = (placed, amend)
    assert validate_canonical_commands(commands, registry) is commands
    assert amend.symbol is None


def test_q121_ambiguous_numeric_target_requires_symbol_but_control_only_does_not():
    registry = _two_instrument_registry()
    numeric = OrderCommand(START, action=OrderAction.AMEND, target_order_id="external", qty=Decimal("0.1"))
    _assert_error("COMMAND_SYMBOL_REQUIRED", lambda: validate_canonical_commands((numeric,), registry))
    explicit = replace(numeric, symbol="PAIR")
    assert validate_canonical_commands((explicit,), registry) == (explicit,)
    cancel = OrderCommand(START, action=OrderAction.CANCEL, target_order_id="external")
    assert validate_canonical_commands((cancel,), registry) == (cancel,)


def test_q121_target_identity_cannot_conflict_with_an_explicit_symbol():
    registry = _two_instrument_registry()
    amend = OrderCommand(START, action=OrderAction.AMEND, target_order_id="entry", symbol="OTHER", qty=Decimal("0.1"))
    _assert_error("COMMAND_IDENTITY_MISMATCH", lambda: validate_canonical_commands((_place(), amend), registry))


def test_q121_legacy_unbound_commands_remain_unvalidated_and_unchanged():
    registry = replace(_registry(), canonical_binding=None, canonical_catalog=None)
    command = _place(price=Decimal("100.03"), qty=Decimal("0.15"))
    commands = (command,)
    assert validate_canonical_commands(commands, registry) is commands


def test_q121_command_iterator_is_materialized_once_and_preserves_objects():
    command = _place()
    assert validate_canonical_commands(iter((command,)), _registry())[0] is command


def test_q121_command_notional_checks_do_not_depend_on_decimal_context():
    registry = _registry(minimum="0.2", min_notional="200.1")
    command = _place(qty=Decimal("0.2"))
    with localcontext() as context:
        context.prec = 2
        context.traps[Inexact] = True
        context.traps[Rounded] = True
        assert validate_canonical_commands((command,), registry) == (command,)


def test_q121_exact_counts_are_checked_before_legacy_float_projection():
    registry = _registry(minimum="0", maximum="0", step="1")
    command = _place(qty=2**63)
    _assert_error("NUMERIC_OVERFLOW", lambda: validate_canonical_commands((command,), registry))
    command = _place(qty=2**53 + 1)
    _assert_error("LEGACY_NUMERIC_PRECISION", lambda: validate_canonical_commands((command,), registry))
