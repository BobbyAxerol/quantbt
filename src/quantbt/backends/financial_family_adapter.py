"""Cold family validation and JSON metadata, never execution or account math."""
from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from ..contracts._shared import ContractError, canonical_json
from ..core.financial_family import ARBITRAGE_FAMILIES, GUARDED_FAMILY_DOMAINS, FamilyExecutionSpec
from ..core.financial_replay import FinancialReplayRequest
from ..core.package_execution import PackageFinancial, PackageTrade, _CARRY_PAYLOADS


def family_factory_metadata(family_spec, *, facade, arb_type=None, input_mode="orders",
                            report_level="audit", legacy_overrides=None):
    """Arbitrage passes spec directly; options/portfolio pass financial_family.

    legacy_overrides contains only explicitly supplied legacy keywords. Even an
    explicitly supplied legacy default must not override the native request.
    """
    if type(family_spec) is not FamilyExecutionSpec:
        raise TypeError("family_spec must be FamilyExecutionSpec; legacy arbitrage specs cannot be mixed with this opt-in")
    if facade not in ("arbitrage", "options", "portfolio"):
        raise ContractError("FAMILY_FACADE", "facade", "expected arbitrage, options or portfolio")
    if input_mode not in ("orders", "strategy"):
        raise ContractError("FAMILY_INPUT_MODE", "input_mode", "expected orders or strategy")
    if report_level not in ("score", "compact", "audit"):
        raise ContractError("FAMILY_RETENTION", "report_level", "expected score, compact or audit")
    if legacy_overrides is not None and not isinstance(legacy_overrides, Mapping):
        raise TypeError("legacy_overrides must be a mapping of explicitly supplied keywords")
    if legacy_overrides:
        raise ContractError("FAMILY_LEGACY_OVERRIDE", "factory", "put economics in financial_request; legacy overrides are forbidden",
                            details={"keywords": tuple(sorted(legacy_overrides))})
    guarded = tuple(value for value in family_spec.domain_requirements if value in GUARDED_FAMILY_DOMAINS)
    if guarded:
        raise ContractError("FAMILY_UNSUPPORTED_DOMAIN", "domain_requirements", "no qualified adapter for requested domains",
                            details={"domains": guarded})
    if family_spec.profile_scope == "historical_profile_requested":
        raise ContractError("FAMILY_PROFILE_NOT_QUALIFIED", "profile_scope", "historical profile qualification requires a separate receipt")
    if facade == "arbitrage":
        if family_spec.family not in (*ARBITRAGE_FAMILIES, "receipt_debt_hedge"):
            raise ContractError("FAMILY_FACADE", "family", "family does not bind the arbitrage facade")
        if type(arb_type) is not str or arb_type != family_spec.family:
            raise ContractError("FAMILY_SOURCE_MISMATCH", "arb_type", "arb_type must equal the supplied family spec family")
    else:
        if arb_type is not None:
            raise ContractError("FAMILY_SOURCE_SPEC", "arb_type", "arb_type belongs only to arbitrage")
        if facade == "options" and family_spec.family not in ("european_options_hedge", "options_vol"):
            raise ContractError("FAMILY_FACADE", "family", "options requires an option family")
    return MappingProxyType({
        "financial_contract": "native_currency_v1",
        "event_accounting_backend": "native_currency_v1",
        "financial_order_input_mode": input_mode,
        "financial_family_json": canonical_json(family_spec),
        "family_schema": family_spec.schema_version,
        "family": family_spec.family,
        "family_spec_digest": family_spec.fingerprint,
        "family_facade": facade,
        "family_profile_scope": family_spec.profile_scope,
        "family_profile_refs": tuple((value.kind, value.profile_id, value.revision) for value in family_spec.profiles),
        "family_domain_requirements": family_spec.domain_requirements,
        "family_retention": report_level,
        "family_source_role": "TYPED_SUPPLIED_INTENT_NOT_LEGACY_SPEC_TRANSLATION",
        "family_binding_status": "DECLARED_NOT_EXECUTED",
        "family_execution_route": "existing_native_financial_orders",
        "family_financial_owner": "CarrySessionV1/FinancialAccountV1",
        "family_certification": "NOT_CERTIFIED_BY_BINDING",
    })


def _family_shape(family_spec, request, plans):
    family = family_spec.family
    definitions = tuple(value.definition for value in family_spec.instruments)
    spots = tuple(value for value in definitions if value.kind == "spot")
    positions = tuple(value.instrument for value in definitions if value.kind == "position")
    events = () if request.product_bundle is None else request.product_bundle.events
    profiles = tuple(event.profile for event in events if event.kind == "definition" and event.profile is not None)
    for profile in profiles:
        if profile.exercise_style != "european" or profile.delivery_style != "cash" or "quanto" in profile.kind:
            raise ContractError("FAMILY_UNSUPPORTED_DOMAIN", "products", "exercise/delivery/quanto profile is not supported")
    if any(instrument.product == "quanto" for instrument in request.instruments):
        raise ContractError("FAMILY_UNSUPPORTED_DOMAIN", "instruments", "quanto needs a qualified payoff adapter")
    if family == "calendar_spread":
        dated = tuple(profile for profile in profiles if profile.instrument in positions
                      and (profile.kind, request.instruments[profile.instrument].product)
                      in (("linear_future", "linear"), ("inverse_future", "inverse")))
        if len(positions) < 2 or {profile.instrument for profile in dated} != set(positions) or len({p.expires_at for p in dated}) < 2:
            raise ContractError("FAMILY_SHAPE", "products", "calendar requires distinct actual dated contract definitions")
    if family in ("options_vol", "european_options_hedge"):
        options = {profile.instrument for profile in profiles if profile.kind in
                   ("premium_call", "premium_put", "inverse_call", "inverse_put")
                   and profile.instrument in positions and request.instruments[profile.instrument].product == "premium"}
        option_profiles = {profile.instrument for profile in profiles if profile.kind.endswith(("_call", "_put"))}
        hedge = spots or tuple(index for index in positions if index not in option_profiles
                              and request.instruments[index].product in ("linear", "inverse"))
        if not options or not hedge:
            raise ContractError("FAMILY_SHAPE", "products", "options requires a premium option definition plus spot/position hedge")
    if family == "spot_perp_cash_carry":
        if not spots or not any(request.instruments[index].product in ("linear", "inverse") for index in positions):
            raise ContractError("FAMILY_SHAPE", "instruments", "spot-perp needs spot plus a linear/inverse hedge position")
    if family == "triangular":
        by_symbol = {value.symbol: value for value in definitions}
        for plan in plans:
            trades = tuple(node.command for node in plan.nodes if isinstance(node, PackageTrade) and not node.recovery)
            if len(trades) != 3 or {command.symbol for command in trades} != set(by_symbol):
                raise ContractError("FAMILY_SHAPE", "packages", "triangle needs three bound directed trade legs")
            edges = tuple((by_symbol[c.symbol].base, by_symbol[c.symbol].quote) if c.side == -1
                          else (by_symbol[c.symbol].quote, by_symbol[c.symbol].base) for c in trades)
            if len({edge[0] for edge in edges}) != 3 or {edge[0] for edge in edges} != {edge[1] for edge in edges}:
                raise ContractError("FAMILY_SHAPE", "packages", "trade directions must form a three-asset cycle")


def validate_family_request(family_spec, request, *, facade, arb_type=None, input_mode="orders", report_level="audit"):
    """Validate supplied intent references without running or adapting a result.

    Main's submit boundary validates callback-generated commands. This cold
    function can only inspect scheduled commands, package nodes and templates.
    """
    metadata = dict(family_factory_metadata(family_spec, facade=facade, arb_type=arb_type,
                                           input_mode=input_mode, report_level=report_level))
    if type(request) is not FinancialReplayRequest or request.order_bundle is None:
        raise TypeError("family execution requires FinancialReplayRequest with order_bundle")
    if request.retention != report_level:
        raise ContractError("FAMILY_RETENTION", "retention", "financial_request retention must match the factory")
    bundle = request.order_bundle
    if {value.account for value in family_spec.accounts} != set(request.accounts):
        raise ContractError("FAMILY_ACCOUNT_BINDING", "accounts", "bind the complete physical request account set")
    if {value.currency for value in family_spec.assets} != set(range(len(request.currencies))):
        raise ContractError("FAMILY_ASSET_BINDING", "assets", "bind every native currency, including fee assets")
    definitions = {value.symbol: value for value in bundle.instruments}
    bindings = {value.definition.symbol: value for value in family_spec.instruments}
    if len(definitions) != len(bundle.instruments) or set(definitions) != set(bindings):
        raise ContractError("FAMILY_INSTRUMENT_BINDING", "instruments", "bind every request order symbol exactly once")
    for symbol, binding in bindings.items():
        if binding.definition != definitions[symbol]:
            raise ContractError("FAMILY_INSTRUMENT_BINDING", "instruments", "request grids, units, fees or revision differ")
        instrument = binding.definition.instrument
        if instrument is not None and instrument >= len(request.instruments):
            raise ContractError("FAMILY_INSTRUMENT_BINDING", "instrument", "position references an unknown financial instrument")
    positions = {value.definition.instrument for value in bindings.values() if value.definition.kind == "position"}
    if positions != set(range(len(request.instruments))):
        raise ContractError("FAMILY_INSTRUMENT_BINDING", "instruments", "bind every financial position instrument")
    required = set(family_spec.domain_requirements)
    presence = {"packages": bundle.package_bundle is not None, "carry": request.carry_bundle is not None,
                "products": request.product_bundle is not None,
                "joint_risk": request.risk_request is not None or bundle.initial_risk is not None,
                "liquidity": bundle.liquidity_bundle is not None}
    for domain, available in presence.items():
        if domain in required and not available:
            raise ContractError("FAMILY_MISSING_DOMAIN_INPUT", domain, "required native bundle is absent")
    if "prefunded_partitions" in required:
        venues = {(value.identity.venue, value.identity.legal_entity) for value in family_spec.accounts}
        if len(venues) < 2:
            raise ContractError("FAMILY_PARTITION", "accounts", "cross-venue execution requires distinct custody scopes")
    commands = [value.command for value in bundle.scheduled_commands]
    if bundle.algorithm_bundle is not None:
        commands.extend(task.template for task in bundle.algorithm_bundle.tasks)
    plans = () if bundle.package_bundle is None else bundle.package_bundle.plans
    account_ids = {value.account for value in family_spec.accounts}
    currency_ids = {value.currency for value in family_spec.assets}
    for plan in plans:
        if plan.account not in account_ids:
            raise ContractError("FAMILY_ACCOUNT_BINDING", "packages", "package account is not declared")
        for node in plan.nodes:
            if isinstance(node, PackageFinancial):
                for field, identifier in zip(_CARRY_PAYLOADS[node.event.kind], node.event.payload, strict=True):
                    if field == "account" and identifier not in account_ids:
                        raise ContractError("FAMILY_ACCOUNT_BINDING", "packages", "financial node account is not declared")
                    if field == "currency" and identifier not in currency_ids:
                        raise ContractError("FAMILY_ASSET_BINDING", "packages", "financial node currency is not declared")
        commands.extend(node.command for node in plan.nodes if isinstance(node, PackageTrade))
    for command in commands:
        if command.action != "place":
            continue
        binding = bindings.get(command.symbol)
        if binding is None or command.account not in binding.accounts:
            raise ContractError("FAMILY_PARTITION", "commands", "command symbol is not bound to its physical account")
    if "transfers" in required:
        carry = () if request.carry_bundle is None else request.carry_bundle.events
        nodes = tuple(node.event for plan in plans for node in plan.nodes if isinstance(node, PackageFinancial))
        if not request.opening_transfer_claims and not any(event.kind.startswith("transfer_") for event in (*carry, *nodes)):
            raise ContractError("FAMILY_MISSING_DOMAIN_INPUT", "transfers", "declare transfer operations or opening in-transit claims")
    _family_shape(family_spec, request, plans)
    metadata["family_binding_status"] = "STRUCTURAL_BINDINGS_VALIDATED_NOT_EXECUTED"
    return MappingProxyType(metadata)
