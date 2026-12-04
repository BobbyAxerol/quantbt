"""Cold declaration tests; no native run or second financial oracle."""
from dataclasses import FrozenInstanceError, replace

import pytest

from quantbt.backends.financial_family_adapter import family_factory_metadata, validate_family_request
from quantbt.contracts._shared import ContractError, strict_json
from quantbt.contracts.identity import AccountIdentityV1, AssetIdentityV1, InstrumentIdentityV1
from quantbt.core.financial_family import (
    GUARDED_FAMILY_DOMAINS, FamilyAccountBinding, FamilyAssetBinding,
    FamilyExecutionSpec, FamilyInstrumentBinding,
)
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialReplayRequest
from quantbt.core.carry import CarryEvent
from quantbt.core.order_algorithms import AlgorithmBbo, BboReference, ExecutionAlgorithmBundle, ExecutionAlgorithmTask
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
    OrderExecutionProfile, OrderExecutionScheduledCommand,
)
from quantbt.core.package_execution import PackageExecutionBundle, PackageFinancial, PackagePlan, PackageTrade
from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile


def family(**changes):
    assets = tuple(FamilyAssetBinding(identity=AssetIdentityV1("issuer", "network", name), currency=i)
                   for i, name in enumerate(("A", "B", "C")))
    account = FamilyAccountBinding(identity=AccountIdentityV1("venue", "entity", "account", "sub"), account=0)
    instruments = tuple(FamilyInstrumentBinding(
        identity=InstrumentIdentityV1("venue", "entity", alias), alias=alias, accounts=(0,),
        definition=OrderExecutionInstrument(symbol=i, definition_revision=1, kind="spot", base=base, quote=quote,
            price_quantum="1", quantity_quantum="0.0001", minimum_lots=1, maximum_lots=100_000,
            minimum_quote_notional_count=0))
        for i, (alias, base, quote) in enumerate((("AB", 0, 1), ("BC", 1, 2), ("AC", 0, 2))))
    return replace(FamilyExecutionSpec(family="portfolio", assets=assets, accounts=(account,), instruments=instruments), **changes)


def position(binding, instrument):
    return replace(binding, definition=replace(binding.definition, kind="position", base=None, quote=None, instrument=instrument))


def request(value, **changes):
    profile = OrderExecutionProfile(revision=1, maximum_orders=8, maximum_reports_per_order=8,
        maximum_commands_per_callback=8, submit_latency_ns=0, cancel_latency_ns=0,
        amend_latency_ns=0, feedback_latency_ns=0)
    return replace(FinancialReplayRequest(accounts=tuple(item.account for item in value.accounts),
        currencies=(FinancialCurrency("0.0001"),) * 3, operations=(), as_of=100,
        reporting_currency=0, fx=(None,) * 3, retention="audit",
        order_bundle=OrderExecutionBundle(profile=profile, instruments=tuple(item.definition for item in value.instruments))), **changes)


def command(symbol=0, *, account=0, side=-1):
    return OrderExecutionCommand(command_id=10_000 * (symbol + 1), order_id=10_000 * (symbol + 1),
        task_id=symbol + 1, revision_id=1, action="place", account=account, symbol=symbol,
        side=side, style="limit", price_ticks=2, tif="gtc", demand_unit="lots", demand_count=10,
        reduce_only=False, post_only=False)


def scheduled(value):
    return OrderExecutionScheduledCommand(command=value, event_id=1, source_id=1,
        source_sequence=0, economic_at=5, available_at=5, received_at=5)


def product(index, kind, expiry):
    profile = ProductProfile(index, kind, 0, 0, expiry - 1, expiry, expiry, expiry, expiry + 1)
    return ProductEvent(index + 1, "definition", (), 0, 0, 1, index, profile=profile)


def test_immutable_typed_identity_bindings_and_stable_digest():
    value = family()
    assert value.fingerprint == family().fingerprint
    with pytest.raises(FrozenInstanceError):
        value.family = "basis"
    with pytest.raises(TypeError, match="immutable tuple"):
        replace(value, assets=list(value.assets))
    with pytest.raises(TypeError, match="not bool"):
        replace(value.assets[0], currency=True)


@pytest.mark.parametrize("field", ["assets", "accounts", "instruments"])
def test_duplicate_native_or_physical_ids_reject(field):
    value = family()
    with pytest.raises(ContractError, match="FAMILY_DUPLICATE_BINDING"):
        replace(value, **{field: getattr(value, field) + (getattr(value, field)[0],)})


def test_family_spec_itself_is_arbitrage_spec_and_arb_type_cannot_be_ignored():
    value = family(family="basis")
    metadata = family_factory_metadata(value, facade="arbitrage", arb_type="basis", input_mode="strategy")
    assert strict_json(metadata["financial_family_json"])["family"] == "basis"
    assert metadata["financial_order_input_mode"] == "strategy"
    assert metadata["family_certification"] == "NOT_CERTIFIED_BY_BINDING"
    with pytest.raises(TypeError):
        metadata["family"] = "calendar_spread"
    with pytest.raises(ContractError, match="FAMILY_SOURCE_MISMATCH"):
        family_factory_metadata(value, facade="arbitrage", arb_type="triangular")
    from quantbt.core.arbitrage import ArbitrageSpec
    with pytest.raises(TypeError, match="legacy arbitrage specs"):
        family_factory_metadata(object.__new__(ArbitrageSpec), facade="arbitrage", arb_type="basis")
    with pytest.raises(ContractError, match="FAMILY_LEGACY_OVERRIDE"):
        family_factory_metadata(value, facade="arbitrage", arb_type="basis", legacy_overrides={"legacy_spec": object()})


def test_receipt_family_is_accepted_by_the_same_arbitrage_contract():
    value = family(family="receipt_debt_hedge")
    assert family_factory_metadata(value, facade="arbitrage", arb_type=value.family)["family"] == value.family


@pytest.mark.parametrize("facade,keyword", [("options", "option_config"), ("options", "initial_balances"),
                                           ("portfolio", "initial_capital"), ("portfolio", "portfolio_mode")])
def test_explicit_legacy_defaults_cannot_be_silently_dropped(facade, keyword):
    with pytest.raises(ContractError, match="FAMILY_LEGACY_OVERRIDE"):
        family_factory_metadata(family(), facade=facade, legacy_overrides={keyword: None})


@pytest.mark.parametrize("domain", GUARDED_FAMILY_DOMAINS)
def test_guard_rejection_is_not_support(domain):
    value = family(domain_requirements=("orders", domain))
    with pytest.raises(ContractError, match="FAMILY_UNSUPPORTED_DOMAIN") as error:
        family_factory_metadata(value, facade="portfolio")
    assert error.value.details["domains"] == (domain,)


def test_profile_label_alone_cannot_grant_historical_qualification():
    with pytest.raises(ContractError, match="FAMILY_PROFILE_NOT_QUALIFIED"):
        family_factory_metadata(family(profile_scope="historical_profile_requested"), facade="portfolio")


def test_scheduled_only_packet_has_no_universal_package_requirement_or_execution():
    value = family(family="basis")
    native_request = request(value)
    bundle = replace(native_request.order_bundle, scheduled_commands=(scheduled(command()),))
    native_request = replace(native_request, order_bundle=bundle)
    metadata = validate_family_request(value, native_request, facade="arbitrage", arb_type="basis")
    assert native_request.order_bundle is bundle
    assert metadata["family_binding_status"] == "STRUCTURAL_BINDINGS_VALIDATED_NOT_EXECUTED"
    assert metadata["family_financial_owner"] == "CarrySessionV1/FinancialAccountV1"


@pytest.mark.parametrize("source", ["scheduled", "package", "algorithm"])
def test_all_supplied_command_sources_require_account_symbol_binding(source):
    value = family()
    other = replace(value.accounts[0], account=1, identity=AccountIdentityV1("venue", "entity", "other", "sub"))
    value = replace(value, accounts=(*value.accounts, other))
    native_request = request(value)
    bundle = native_request.order_bundle
    wrong = command(account=1)
    if source == "scheduled":
        bundle = replace(bundle, scheduled_commands=(scheduled(wrong),))
    elif source == "package":
        plan = PackagePlan(package_id=1, profile_revision=1, account=1, starts_at=2, deadline_at=90,
            policy="sequential", nodes=(PackageTrade(node_id=1, command=wrong),))
        bundle = replace(bundle, package_bundle=PackageExecutionBundle(plans=(plan,)))
    else:
        policy = AlgorithmBbo(reference=BboReference(same_side=False, level=1, offset_ticks=0,
                                           maximum_age_ns=10, resolve="decision"))
        task = ExecutionAlgorithmTask(policy_id=1, profile_revision=1, locus="client", starts_at=0,
            submit_at=2, deadline_at=90, maximum_actions=4, command_id_base=40_000, template=wrong, policy=policy)
        bundle = replace(bundle, algorithm_bundle=ExecutionAlgorithmBundle(tasks=(task,)))
    with pytest.raises(ContractError, match="FAMILY_PARTITION"):
        validate_family_request(value, replace(native_request, order_bundle=bundle), facade="portfolio")


@pytest.mark.parametrize("domain", ["packages", "carry", "products", "joint_risk", "liquidity", "transfers"])
def test_required_domain_inputs_cannot_be_silently_omitted(domain):
    value = family(domain_requirements=("orders", domain))
    with pytest.raises(ContractError, match="FAMILY_MISSING_DOMAIN_INPUT"):
        validate_family_request(value, request(value), facade="portfolio")


def test_spot_perp_and_basket_need_semantic_instrument_shapes():
    with pytest.raises(ContractError, match="FAMILY_SHAPE"):
        family(family="spot_perp_cash_carry")
    with pytest.raises(ContractError, match="FAMILY_SHAPE"):
        family(family="index_basket", instruments=family().instruments[:2])
    with pytest.raises(ContractError, match="FAMILY_PARTITION"):
        family(family="cross_exchange", domain_requirements=("orders", "packages", "prefunded_partitions"))


def test_triangle_requires_three_spot_edges_and_actual_cycle_directions():
    value = family(family="triangular", domain_requirements=("orders", "packages"))
    native_request = request(value)
    def packet(last_side):
        nodes = tuple(PackageTrade(node_id=i + 1, command=command(i, side=side))
                      for i, side in enumerate((-1, -1, last_side)))
        plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2,
                           deadline_at=90, policy="sequential", nodes=nodes)
        return replace(native_request, order_bundle=replace(native_request.order_bundle,
                       package_bundle=PackageExecutionBundle(plans=(plan,))))
    validate_family_request(value, packet(1), facade="arbitrage", arb_type=value.family)
    with pytest.raises(ContractError, match="FAMILY_SHAPE"):
        validate_family_request(value, packet(-1), facade="arbitrage", arb_type=value.family)
    with pytest.raises(ContractError, match="FAMILY_SHAPE"):
        replace(value, instruments=value.instruments[:2])


def test_calendar_needs_distinct_actual_dated_contract_definitions():
    original = family()
    value = replace(original, family="calendar_spread", instruments=tuple(position(b, i) for i, b in enumerate(original.instruments[:2])))
    native_request = request(value, instruments=(FinancialInstrument(0, "1"),) * 2)
    with pytest.raises(ContractError, match="FAMILY_SHAPE"):
        validate_family_request(value, native_request, facade="portfolio")
    events = (product(0, "linear_future", 50), product(1, "linear_future", 60))
    validate_family_request(value, replace(native_request, product_bundle=ProductBundle(events)), facade="portfolio")
    with pytest.raises(ContractError, match="FAMILY_SHAPE"):
        validate_family_request(value, replace(native_request,
            product_bundle=ProductBundle((events[0], product(1, "linear_future", 50)))), facade="portfolio")


def test_options_need_premium_option_definition_plus_a_hedge():
    original = family()
    value = replace(original, family="european_options_hedge", domain_requirements=("orders", "products"),
                    instruments=(position(original.instruments[0], 0), original.instruments[1]))
    native_request = request(value, instruments=(FinancialInstrument(0, "1", product="premium"),),
                             product_bundle=ProductBundle((product(0, "premium_call", 50),)))
    validate_family_request(value, native_request, facade="options")
    missing_hedge = replace(value, instruments=value.instruments[:1])
    with pytest.raises(ContractError, match="FAMILY_SHAPE"):
        validate_family_request(missing_hedge, request(missing_hedge, instruments=native_request.instruments,
            product_bundle=native_request.product_bundle), facade="options")
    with pytest.raises(ContractError, match="FAMILY_SHAPE"):
        validate_family_request(value, replace(native_request, instruments=(FinancialInstrument(0, "1"),)), facade="options")


def test_request_changes_cannot_drop_bound_fee_assets_or_definition_fields():
    value = family()
    native_request = request(value)
    changed = replace(native_request.order_bundle.instruments[0], price_quantum="0.1")
    altered = replace(native_request.order_bundle, instruments=(changed, *native_request.order_bundle.instruments[1:]))
    for candidate in (replace(native_request, order_bundle=altered), replace(native_request, accounts=(0, 1)),
                      replace(native_request, currencies=(*native_request.currencies, FinancialCurrency("1")))):
        with pytest.raises(ContractError, match="FAMILY_.*BINDING"):
            validate_family_request(value, candidate, facade="portfolio")


@pytest.mark.parametrize("field,value", [("input_mode", "unknown"), ("report_level", "minimal")])
def test_factory_modes_cannot_be_ignored(field, value):
    with pytest.raises(ContractError):
        family_factory_metadata(family(), facade="portfolio", **{field: value})


def test_request_retention_must_match_factory():
    value = family()
    with pytest.raises(ContractError, match="FAMILY_RETENTION"):
        validate_family_request(value, replace(request(value), retention="score"), facade="portfolio")


def test_unsupported_actual_product_cannot_hide_behind_omitted_domain_label():
    original = family()
    value = replace(original, instruments=(position(original.instruments[0], 0),))
    event = product(0, "premium_call", 50)
    event = replace(event, profile=replace(event.profile, delivery_style="physical"))
    native_request = request(value, instruments=(FinancialInstrument(0, "1", product="premium"),),
                             product_bundle=ProductBundle((event,)))
    with pytest.raises(ContractError, match="FAMILY_UNSUPPORTED_DOMAIN"):
        validate_family_request(value, native_request, facade="portfolio")


def test_financial_package_destination_cannot_escape_declared_accounts():
    value = family()
    native_request = request(value)
    event = CarryEvent(1, "transfer_request", (0, 2, 0, 1), 0, 0, 1, 0)
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2, deadline_at=90,
                       policy="sequential", nodes=(PackageFinancial(node_id=1, event=event),))
    bundle = replace(native_request.order_bundle, package_bundle=PackageExecutionBundle(plans=(plan,)))
    with pytest.raises(ContractError, match="FAMILY_ACCOUNT_BINDING"):
        validate_family_request(value, replace(native_request, order_bundle=bundle), facade="portfolio")
