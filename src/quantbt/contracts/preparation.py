"""Checked lowering into existing V2 preparations, never an execution replay."""

from __future__ import annotations

from decimal import Decimal

from ._shared import ContractError, content_digest
from .catalog import InstrumentCatalogV1
from .numeric import PriceDomain, QuantityUnit


def bind_legacy_rules(rules, catalog, *, effective_at, known_at, allow_counterfactual):
    if not isinstance(catalog, InstrumentCatalogV1):
        raise ContractError("CATALOG_TYPE", "catalog", "expected InstrumentCatalogV1")
    binding = catalog.bind(tuple(rule.symbol for rule in rules), effective_at=effective_at,
                           known_at=known_at, allow_counterfactual=allow_counterfactual)
    if len({item.units.settlement_asset for item in binding.definitions}) != 1:
        raise ContractError("FX_RUNTIME_REQUIRED", "settlement_asset", "legacy scalar account cannot aggregate multiple settlement assets")
    for rule, definition in zip(rules, binding.definitions):
        units = definition.units
        if (units.payoff != "linear" or units.price_domain is not PriceDomain.POSITIVE
                or units.quantity_unit is not QuantityUnit.CONTRACTS
                or units.settlement_asset != units.quote_asset):
            raise ContractError("UNSUPPORTED_PRODUCT_LOWERING", "units",
                                "legacy V2 execution supports positive-price linear quote-settled contracts only")
        if getattr(rule, "instrument_kind", "crypto") not in ("crypto", "future", "fx", "linear"):
            raise ContractError("UNSUPPORTED_PRODUCT_LOWERING", "instrument_kind", "legacy asset tag conflicts with canonical linear payoff")
        identity = next(item for item in catalog.identities.instruments if item.key == definition.instrument_id)
        if rule.venue != identity.venue or rule.settlement_currency != units.settlement_asset:
            raise ContractError("LEGACY_IDENTITY_MISMATCH", "venue/settlement_currency", "legacy metadata must explicitly bind venue and canonical settlement asset")
        expected = {"price_tick": definition.price_tick.step, "quantity_step": definition.quantity_step.step,
                    "contract_multiplier": units.multiplier}
        profiles = {profile.ref.kind: profile.payload for profile in binding.profiles
                    if definition.instrument_id in profile.instrument_ids and profile.ref in definition.profiles}
        fee_ref = next(ref for ref in definition.profiles if ref.kind == "fee")
        if getattr(rule, "fee_schedule_id", "default") not in ("default", fee_ref.profile_id):
            raise ContractError("PROFILE_REFERENCE_MISMATCH", "fee_schedule_id", "explicit legacy fee reference conflicts with canonical profile")
        # This is one explicit legacy profile, not support for arbitrary posted fee/risk policies.
        for kind, policy in (("product", "linear_quote_v1"), ("fee", "one_way_quote_rate_v1"),
                             ("carry", "disabled_v1"), ("risk", "linear_gross_cross_v1"),
                             ("settlement", "quote_cash_v1")):
            if profiles[kind].get("policy") != policy:
                raise ContractError("UNSUPPORTED_PROFILE_LOWERING", f"profiles.{kind}",
                                    f"legacy adapter requires {policy}; no fallback or policy substitution")
        allowed = {"product": {"policy"}, "fee": {"policy", "rate"}, "carry": {"policy"},
                   "risk": {"policy", "leverage_limit"}, "settlement": {"policy"}}
        for kind, fields in allowed.items():
            if set(profiles[kind]) != fields:
                raise ContractError("PROFILE_FIELDS", f"profiles.{kind}", "profile contains missing/unsupported policy fields")
        for name, value in (("one_way_fee_rate", profiles["fee"]["rate"]),
                            ("leverage_limit", profiles["risk"]["leverage_limit"])):
            try:
                number = Decimal(str(value))
                if not number.is_finite() or (number < 0 if name == "one_way_fee_rate" else number <= 0):
                    raise ValueError("non-finite or out-of-domain value")
            except (ValueError, ArithmeticError) as error:
                raise ContractError("PROFILE_FIELDS", name, str(error)) from error
            expected[name] = number
        for name, value in expected.items():
            if Decimal(str(getattr(rule, name))) != value:
                raise ContractError("LEGACY_FIELD_MISMATCH", name,
                                    "existing public input differs from the explicit canonical definition",
                                    details={"legacy": str(getattr(rule, name)), "canonical": str(value)})
        if rule.funding_schedule_id is not None:
            raise ContractError("UNSUPPORTED_PROFILE_LOWERING", "funding_schedule_id", "disabled carry cannot accept a funding schedule")
    return binding


def qualify_plan_boundary(market, instruments, *, account_contract, catalog=None):
    binding = instruments.canonical_binding
    witness = market.capability_witness
    result = {}
    if binding is not None:
        if catalog is None:
            raise ContractError("CATALOG_REQUIRED", "catalog", "static-plan validation needs the immutable history used to bind instruments")
        if account_contract != "linear_gross_cross_v1":
            raise ContractError("UNSUPPORTED_ACCOUNT_LOWERING", "account_contract", "canonical legacy profile requires linear gross-cross")
        if binding.known_at_ns > int(market.calendar.timestamps_ns[0]) and not binding.allow_counterfactual:
            raise ContractError("KNOWLEDGE_LOOKAHEAD", "known_at", "static historical preparation cannot use a profile vintage learned after run start")
        catalog.require_static(binding, instruments.symbols,
                               start_ns=int(market.calendar.timestamps_ns[0]),
                               end_ns=int(market.calendar.timestamps_ns[-1]))
        if witness is not None and tuple(witness.instrument_ids) != binding.instrument_ids:
            raise ContractError("MARKET_IDENTITY_MISMATCH", "instrument_ids", "bundle columns differ from canonical physical inventory")
        if witness is not None and witness.rules_basis != binding.metadata()["rules_basis"]:
            raise ContractError("PROFILE_BASIS_MISMATCH", "rules_basis", "market and instruments have different historical/counterfactual roles")
        if witness is not None:
            declared = {row[0]: row for row in witness.market_unit_bindings}
            for definition in binding.definitions:
                row = declared.get(definition.instrument_id)
                units = definition.units
                expected = (definition.instrument_id, "quote_per_base;volume=base", units.base_asset,
                            units.quote_asset, units.settlement_asset)
                if row is None or row[:5] != expected:
                    raise ContractError("UNIT_MISMATCH", "market_unit_bindings", "canonical asset handles and quote/base price/volume units must match the actual manifest")
                if Decimal(row[5]) != 1 or Decimal(row[6]) != 1:
                    raise ContractError("UNIT_SCALE_MISMATCH", "market_unit_bindings", "legacy projection requires canonical scale1; no inferred redenomination or conversion")
        result["definitions"] = binding.metadata()
    elif catalog is not None:
        raise ContractError("BINDING_REQUIRED", "instruments", "prepare instruments with this catalog first")
    elif witness is not None:
        raise ContractError("BINDING_REQUIRED", "instruments", "bundle plan needs canonical instrument identity, not ticker inference")
    if witness is not None:
        result["data"] = witness.to_dict()
    if result:
        result["schema"] = "quantbt.preparation_boundary.v1"
        result["qualification"] = "PREPARATION_ONLY_NOT_NATIVE_EXECUTION"
        result["fingerprint"] = content_digest(result)
    return result
