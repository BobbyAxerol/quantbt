"""Strict canonical ingress checks before the legacy adapters lose precision.

These helpers do not round commands, infer fill prices, or maintain order state.
The ordinary unbound legacy command path remains unchanged.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from fractions import Fraction
from types import SimpleNamespace

from ..core.orders import OrderAction, OrderCommand
from ..core.schema import InstrumentSpec
from ._shared import ContractError, require_identifier
from .catalog import DefinitionBindingV1, InstrumentCatalogV1
from .numeric import I128_MAX, DecimalQuantumV1, PriceDomain, PricePolicyV1
from .preparation import bind_legacy_rules


_SCALAR = PricePolicyV1(DecimalQuantumV1("1"), PriceDomain.SIGNED)


def _number(value, field):
    try:
        return _SCALAR.validate(value)
    except ContractError as error:
        raise ContractError(error.code, field, "expected a finite exact decimal within numeric-policy bounds") from error


def _nonnegative(value, field):
    number = _number(value, field)
    if number < 0:
        raise ContractError("INVALID_NUMERIC_DOMAIN", field, "expected a nonnegative amount")
    return number


def _legacy_representable(number, field):
    if Decimal(str(float(number))) != number:
        raise ContractError("LEGACY_NUMERIC_PRECISION", field,
                            "legacy f64 projection changes this exact value; no silent precision downgrade")


def _raw_value(value, symbol, fallback):
    if value is None:
        return fallback
    return value.get(symbol, fallback) if isinstance(value, Mapping) else value


def validate_raw_catalog_inputs(
    spec_map, symbols, catalog, *, effective_at, known_at, allow_counterfactual,
    contract_size, leverage, fee_rate, qty_step, min_qty, min_notional,
) -> DefinitionBindingV1:
    """Return the resolved binding after comparing raw, not float-cast, fields.

    ``symbols`` is the factory's normalized column order and ``spec_map`` its
    checked spec mapping. Overrides, missing mapping keys and None use exactly
    the existing factory precedence. The caller still performs normal lowering.
    """
    if not isinstance(catalog, InstrumentCatalogV1):
        raise ContractError("CATALOG_TYPE", "catalog", "expected InstrumentCatalogV1")
    if not isinstance(spec_map, Mapping):
        raise ContractError("INVALID_SCHEMA", "spec_map", "expected a symbol-to-InstrumentSpec mapping")
    symbols = tuple(symbols)
    raw_rules = []
    for symbol in symbols:
        spec = spec_map.get(symbol)
        if spec is not None and (not isinstance(spec, InstrumentSpec) or spec.symbol != symbol):
            raise ContractError("INVALID_SCHEMA", "spec_map", "spec keys must match InstrumentSpec.symbol")
        metadata = dict(spec.metadata or {}) if spec is not None else {}
        values = {
            "price_tick": spec.tick_size if spec is not None else 0,
            "quantity_step": _raw_value(qty_step, symbol, spec.lot_size if spec is not None else 0),
            "contract_multiplier": _raw_value(contract_size, symbol, spec.contract_size if spec is not None else 1),
            "leverage_limit": _raw_value(leverage, symbol, metadata.get("leverage_limit", 1)),
            "one_way_fee_rate": _raw_value(fee_rate, symbol, spec.fee_model.taker if spec is not None else 0),
            "min_quantity": _raw_value(min_qty, symbol, spec.min_qty if spec is not None else 0),
            "min_notional": _raw_value(min_notional, symbol, spec.min_notional if spec is not None else 0),
        }
        values = {name: _nonnegative(value, name) for name, value in values.items()}
        for name in ("contract_multiplier", "leverage_limit"):
            if values[name] == 0:
                raise ContractError("INVALID_NUMERIC_DOMAIN", name, "expected a strictly positive value")
        for name in ("min_quantity", "min_notional"):
            _legacy_representable(values[name], name)
        maximum = metadata.get("max_qty", metadata.get("max_quantity"))
        if maximum is not None:
            maximum = _nonnegative(maximum, "max_quantity")
            _legacy_representable(maximum, "max_quantity")
            if maximum > 0 and maximum < values["min_quantity"]:
                raise ContractError("INVALID_NUMERIC_DOMAIN", "max_quantity", "positive maximum must not be below the minimum")
        raw_rules.append(SimpleNamespace(
            symbol=symbol, venue=str(metadata.get("venue", metadata.get("venue_id", ""))),
            settlement_currency=str(metadata.get("settlement_currency", metadata.get("settlement", "USD"))),
            fee_schedule_id=str(metadata.get("fee_schedule_id", "default")),
            funding_schedule_id=metadata.get("funding_schedule_id"), **values,
        ))
    binding = bind_legacy_rules(raw_rules, catalog, effective_at=effective_at, known_at=known_at,
                                allow_counterfactual=allow_counterfactual)
    for rule in raw_rules:
        for name in ("price_tick", "quantity_step", "contract_multiplier", "one_way_fee_rate", "leverage_limit"):
            _legacy_representable(getattr(rule, name), name)
    return binding


def _grid_value(quantum, value, field):
    number = _number(value, field)
    try:
        quantum.count(number)
    except ContractError as error:
        raise ContractError(error.code, field,
                            "value must be an exact int64 grid multiple; quantize explicitly before ingress",
                            action="Correct the value or apply the declared purpose-aware quantization policy") from error
    _legacy_representable(number, field)
    return number


def _notional(price, quantity, multiplier, field):
    result = Fraction(1)
    for value in (price, quantity, multiplier):
        value = Fraction(value)
        numerator = result.numerator * value.numerator
        denominator = result.denominator * value.denominator
        if abs(numerator) > I128_MAX or denominator > I128_MAX:
            raise ContractError("NUMERIC_OVERFLOW", field, "notional intermediate exceeds symmetric signed-128")
        result = Fraction(numerator, denominator)
    return result


def validate_canonical_commands(commands, registry) -> tuple[OrderCommand, ...]:
    """Return the same commands, in the same order, materialized as a tuple.

    Unbound registries are a no-op. Only supplied numeric fields are checked;
    omitted amendment fields are never filled from presumed active-order state.
    Tape order IDs (or a sole bound instrument) can identify symbol-less amends.
    Unknown/ambiguous multi-instrument numeric targets require an explicit symbol.
    A notional minimum needs both supplied quantity and price; no market/trigger
    price or old-order quantity is substituted for a missing operand.
    """
    commands = tuple(commands)
    binding = registry.canonical_binding
    if binding is None:
        return commands
    if (not isinstance(binding, DefinitionBindingV1)
            or len(registry.rules) != len(binding.definitions)
            or tuple(item.instrument_id for item in binding.definitions) != binding.instrument_ids):
        raise ContractError("BINDING_MISMATCH", "registry", "canonical definitions must match the registry layout")
    entries = {rule.symbol: (rule, definition)
               for rule, definition in zip(registry.rules, binding.definitions)}
    owners = {}
    for index, command in enumerate(commands):
        if not isinstance(command, OrderCommand):
            raise ContractError("INVALID_COMMAND", f"commands[{index}]", "expected OrderCommand")
        for field in ("symbol", "order_id", "target_order_id"):
            value = getattr(command, field)
            if value is not None:
                require_identifier(value, f"commands[{index}].{field}")
        if command.action in (OrderAction.PLACE, OrderAction.REPLACE) and command.order_id is not None:
            owners.setdefault(command.order_id, set()).add(command.symbol)
    for index, command in enumerate(commands):
        prefix = f"commands[{index}]"
        supplied = any(getattr(command, field) is not None for field in ("price", "trigger_price", "qty"))
        target_symbols = owners.get(command.target_order_id, set())
        symbol = command.symbol
        if symbol is not None and target_symbols and target_symbols != {symbol}:
            raise ContractError("COMMAND_IDENTITY_MISMATCH", prefix + ".symbol",
                                "explicit symbol conflicts with the target order's tape identity")
        if symbol is None and supplied:
            if len(target_symbols) == 1:
                symbol = next(iter(target_symbols))
            elif not target_symbols and len(entries) == 1:
                symbol = next(iter(entries))
            else:
                raise ContractError("COMMAND_SYMBOL_REQUIRED", prefix + ".symbol",
                                    "numeric amendment needs an unambiguous target instrument or an explicit symbol")
        if symbol is not None and symbol not in entries:
            raise ContractError("MISSING_BINDING", prefix + ".symbol", "command symbol is not in the canonical registry")
        if not supplied:
            continue
        rule, definition = entries[symbol]
        units = definition.units
        policy = PricePolicyV1(definition.price_tick, units.price_domain, units.price_min, units.price_max)
        price = None
        for field in ("price", "trigger_price"):
            value = getattr(command, field)
            if value is not None:
                name = prefix + "." + field
                number = _grid_value(definition.price_tick, value, name)
                try:
                    policy.validate(number)
                except ContractError as error:
                    raise ContractError(error.code, name, "command price violates the canonical price domain") from error
                if field == "price":
                    price = number
        if command.qty is None:
            continue
        quantity = _grid_value(definition.quantity_step, command.qty, prefix + ".qty")
        if quantity <= 0:
            raise ContractError("INVALID_NUMERIC_DOMAIN", prefix + ".qty", "order quantity must be strictly positive")
        if quantity < _nonnegative(rule.min_quantity, "min_quantity"):
            raise ContractError("MIN_QTY", prefix + ".qty", "quantity is below the declared minimum")
        if rule.max_quantity is not None and quantity > _nonnegative(rule.max_quantity, "max_quantity"):
            raise ContractError("MAX_QTY", prefix + ".qty", "quantity exceeds the declared maximum")
        minimum = _nonnegative(rule.min_notional, "min_notional")
        if price is not None and minimum > 0:
            amount = _notional(price, quantity, units.multiplier, prefix + ".notional")
            if amount < Fraction(minimum):
                raise ContractError("MIN_NOTIONAL", prefix + ".notional", "supplied price/quantity is below the declared notional minimum")
    return commands
