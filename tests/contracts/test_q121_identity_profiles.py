"""Small independent witnesses; no claim to a new matcher or accounting engine."""

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import pickle
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt import AccountConfig, QuantBTEndpoint, InstrumentSpec, OrderCommand, OrderSide, OrderType
from quantbt.contracts._shared import ContractError, canonical_json, strict_json, timestamp_ns
from quantbt.contracts.catalog import InstrumentCatalogV1
from quantbt.contracts.compatibility import (BoundaryHandshakeV1, ChartFieldContractV1,
    read_known_request_schema, require_native_boundary)
from quantbt.contracts.identity import (AccountIdentityV1, AssetIdentityV1, AttributionKeyV1,
    IdentityRegistryV1, InstrumentAliasV1, InstrumentIdentityV1, PhysicalPositionKeyV1)
from quantbt.contracts.numeric import DecimalQuantumV1, PriceDomain, QuantityUnit
from quantbt.contracts.bundle import QualifiedMiniBundle
from quantbt.contracts.data import DataCapabilityRequestV1
from quantbt.contracts.profiles import (InstrumentDefinitionV1, ProductUnitsV1, ProfileRefV1,
    ProfileRevisionV1, RevisionWindowV1, resolve_revision)


START = timestamp_ns("2024-01-01T00:00:00Z")
HOUR = 3_600_000_000_000


def catalog_fixture(alias="PAIR", *, multiplier="10", price_tick="0.01", namespace=""):
    base = AssetIdentityV1(namespace + "issuer", namespace + "network", namespace + "base")
    quote = AssetIdentityV1(namespace + "issuer", namespace + "network", namespace + "cash")
    identity = InstrumentIdentityV1(namespace + "venue", namespace + "entity", namespace + "linear-product")
    identities = IdentityRegistryV1((base, quote), (identity,), (InstrumentAliasV1(alias, identity.key),))
    window = RevisionWindowV1(START, START)
    policies = {"product": {"policy": "linear_quote_v1"},
                "fee": {"policy": "one_way_quote_rate_v1", "rate": "0"},
                "carry": {"policy": "disabled_v1"},
                "risk": {"policy": "linear_gross_cross_v1", "leverage_limit": "1"},
                "settlement": {"policy": "quote_cash_v1"}}
    profiles = tuple(ProfileRevisionV1(ProfileRefV1(kind, kind, "1"), window,
                    canonical_json(payload), (identity.key,)) for kind, payload in policies.items())
    definition = InstrumentDefinitionV1(identity.key, "1", window,
        ProductUnitsV1(base.key, quote.key, quote.key, QuantityUnit.CONTRACTS, multiplier),
        DecimalQuantumV1(price_tick), DecimalQuantumV1("0.1"), tuple(p.ref for p in profiles))
    return InstrumentCatalogV1(identities, (definition,), profiles)


def prepared_fixture(alias="PAIR", catalog=None):
    catalog = catalog or catalog_fixture(alias)
    definition = catalog.bind((alias,), effective_at=START, known_at=START).definitions[0]
    closes = np.array([100., 110., 90., 105.])
    frame = pd.DataFrame({"open": closes, "high": closes + 1, "low": closes - 1,
                          "close": closes, "volume": 10.},
                         index=pd.date_range("2024-01-01", periods=4, freq="h", tz="UTC"))
    market = QuantBTEndpoint.prepare_market({alias: frame})
    spec = InstrumentSpec(alias, tick_size=float(definition.price_tick.step), lot_size=.1, contract_size=10., metadata={
        "venue": catalog.identities.instruments[0].venue,
        "settlement_currency": definition.units.settlement_asset})
    registry = QuantBTEndpoint.prepare_instruments(specs=[spec], catalog=catalog,
                effective_at=START, known_at=START)
    return catalog, market, registry


def test_stable_identity_excludes_rules_and_attribution():
    catalog = catalog_fixture()
    old = catalog.definitions[0]
    new = replace(old, revision="2", price_tick=DecimalQuantumV1("0.05"))
    assert old.instrument_id == new.instrument_id
    assert old.fingerprint != new.fingerprint
    account = AccountIdentityV1("venue", "entity", "account", "sub")
    position = PhysicalPositionKeyV1(account.key, old.instrument_id)
    books = (AttributionKeyV1(position, "book-1", "alpha-a"), AttributionKeyV1(position, "book-2", "alpha-b"))
    assert len({book.physical_position for book in books}) == 1
    assert AssetIdentityV1("other-issuer", "network", "base").key != catalog.identities.assets[0].key
    assert AccountIdentityV1("venue", "entity", "account", "other-sub").key != account.key


@pytest.mark.parametrize("case", ["alias_collision", "missing_alias", "duplicate_inventory", "missing_asset", "duplicate_revision"])
def test_identity_conflicts_fail_before_execution(case):
    catalog = catalog_fixture()
    with pytest.raises(ContractError):
        if case == "alias_collision":
            replace(catalog.identities, aliases=catalog.identities.aliases * 2)
        elif case == "missing_alias":
            catalog.identities.resolve("undeclared")
        elif case == "duplicate_inventory":
            ids = replace(catalog.identities, aliases=(*catalog.identities.aliases,
                InstrumentAliasV1("SECOND", catalog.definitions[0].instrument_id)))
            ids.dense_ids(("PAIR", "SECOND"))
        elif case == "missing_asset":
            replace(catalog, definitions=(replace(catalog.definitions[0], units=replace(
                catalog.definitions[0].units, quote_asset="unknown")),))
        else:
            replace(catalog, definitions=catalog.definitions * 2)


@pytest.mark.parametrize("transport", [deepcopy, lambda x: pickle.loads(pickle.dumps(x))])
def test_catalog_and_json_payload_are_immutable_after_transport(transport):
    original = catalog_fixture()
    clone = transport(original)
    assert clone.fingerprint == original.fingerprint
    payload = clone.profiles[0].payload
    payload["policy"] = "mutated"
    assert clone.profiles[0].payload != payload
    with pytest.raises(AttributeError):
        clone.definitions[0].revision = "mutated"


def test_effective_time_and_knowledge_time_are_independent():
    catalog = catalog_fixture()
    old = catalog.definitions[0]
    corrected = replace(old, revision="2", price_tick=DecimalQuantumV1("0.05"),
                        window=RevisionWindowV1(START, START + 2 * HOUR))
    changed = replace(catalog, definitions=(old, corrected))
    before = changed.bind(("PAIR",), effective_at=START + HOUR, known_at=START + HOUR)
    after = changed.bind(("PAIR",), effective_at=START + HOUR, known_at=START + 2 * HOUR)
    assert before.definitions == (old,)
    assert after.definitions == (corrected,)
    assert before.instrument_ids == after.instrument_ids
    assert before.fingerprint != after.fingerprint


def test_future_revision_mutation_does_not_change_prefix_binding():
    catalog = catalog_fixture()
    old = catalog.definitions[0]
    future = replace(old, revision="future", window=RevisionWindowV1(START + 20 * HOUR, START + 20 * HOUR))
    mutated = replace(future, price_tick=DecimalQuantumV1("0.05"))
    a = replace(catalog, definitions=(old, future)).bind(("PAIR",), effective_at=START, known_at=START)
    b = replace(catalog, definitions=(old, mutated)).bind(("PAIR",), effective_at=START, known_at=START)
    assert a.definitions == b.definitions
    assert a.profiles == b.profiles
    # Full-source custody digest changes, selected causal economic content does not.
    assert a.catalog_digest != b.catalog_digest


def test_current_only_profile_requires_explicit_counterfactual_consent():
    window = RevisionWindowV1(START, START + 100 * HOUR, basis="current_rules_counterfactual")
    definition = replace(catalog_fixture().definitions[0], window=window)
    with pytest.raises(ContractError, match="PROFILE_HISTORY_GAP"):
        resolve_revision((definition,), effective_at=START, known_at=START)
    assert resolve_revision((definition,), effective_at=START, known_at=START,
                            allow_counterfactual=True) == definition


@pytest.mark.parametrize("payoff,domain,price", [("signed_spread", PriceDomain.SIGNED, "-2"),
                                                ("option_premium", PriceDomain.NONNEGATIVE, "0")])
def test_product_schema_does_not_force_all_prices_positive(payoff, domain, price):
    definition = catalog_fixture().definitions[0]
    units = replace(definition.units, payoff=payoff, price_domain=domain)
    assert units.price_domain == domain
    # Valid type is not a claim that old linear execution can consume it.
    catalog = catalog_fixture()
    catalog = replace(catalog, definitions=(replace(definition, units=units),))
    with pytest.raises(ContractError, match="UNSUPPORTED_PRODUCT_LOWERING"):
        prepared_fixture(catalog=catalog)


def test_inverse_and_quanto_require_complete_payoff_units():
    units = catalog_fixture().definitions[0].units
    with pytest.raises(ContractError, match="INVERSE_PREREQUISITE"):
        replace(units, payoff="inverse")
    inverse = replace(units, payoff="inverse", settlement_asset=units.base_asset, fixed_quote_face="100")
    assert inverse.fixed_quote_face == Decimal(100)
    with pytest.raises(ContractError, match="quanto_fx_ref"):
        replace(units, payoff="quanto")
    with pytest.raises(ContractError, match="quanto_payoff_ref"):
        replace(units, payoff="quanto", quanto_fx_ref="fx-profile")
    assert replace(units, payoff="quanto", quanto_fx_ref="fx-profile", quanto_payoff_ref="payoff-v1").quanto_fx_ref == "fx-profile"


def test_public_preparation_preserves_multiplier_and_static_profile_metadata():
    catalog, market, registry = prepared_fixture()
    plan = QuantBTEndpoint.prepare_execution_plan(market=market, instruments=registry, catalog=catalog)
    rule = registry.rule_for("PAIR")
    assert rule.cash_notional(100, .1) == 100
    assert rule.pnl(100, 110, .1, "buy") == 10
    assert registry.canonical_binding.instrument_ids == (catalog.definitions[0].instrument_id,)
    assert plan.metadata()["boundary"]["qualification"] == "PREPARATION_ONLY_NOT_NATIVE_EXECUTION"
    metadata = plan.metadata()
    metadata["boundary"]["definitions"]["instrument_ids"].clear()
    assert plan.metadata()["boundary"]["definitions"]["instrument_ids"]


def test_dynamic_definition_cannot_be_silently_frozen_by_direct_execution():
    catalog = catalog_fixture()
    definition = catalog.definitions[0]
    future = replace(definition, revision="2", price_tick=DecimalQuantumV1("0.05"),
                     window=RevisionWindowV1(START + HOUR, START))
    old = replace(definition, window=RevisionWindowV1(START, START, START + HOUR))
    catalog = replace(catalog, definitions=(old, future))
    _, market, registry = prepared_fixture(catalog=catalog)
    with pytest.raises(ContractError, match="DEFINITION_SCHEDULER_REQUIRED"):
        QuantBTEndpoint.prepare_execution_plan(market=market, instruments=registry, catalog=catalog)
    with pytest.raises(ContractError, match="DEFINITION_SCHEDULER_REQUIRED"):
        registry.validate_execution(market, use_funding=False)


@pytest.mark.parametrize("field,value", [("contract_size", 1.), ("qty_step", .2), ("fee_rate", .01)])
def test_public_legacy_fields_must_match_canonical_definition(field, value):
    catalog = catalog_fixture()
    spec = InstrumentSpec("PAIR", tick_size=.01, lot_size=.1, contract_size=10., metadata={
        "venue": catalog.identities.instruments[0].venue,
        "settlement_currency": catalog.definitions[0].units.settlement_asset})
    with pytest.raises(ContractError, match="LEGACY_FIELD_MISMATCH"):
        QuantBTEndpoint.prepare_instruments(specs=[spec], catalog=catalog,
            effective_at=START, known_at=START, **{field: value})


def test_no_suffix_inference_or_accepted_but_ignored_profile_options():
    catalog = catalog_fixture()
    carry = next(p for p in catalog.profiles if p.ref.kind == "carry")
    bad = replace(carry, payload_json=canonical_json({"policy": "disabled_v1", "borrow_rate": "-0.01"}))
    catalog = replace(catalog, profiles=tuple(bad if p == carry else p for p in catalog.profiles))
    with pytest.raises(ContractError, match="PROFILE_FIELDS"):
        prepared_fixture(catalog=catalog)
    _, market, registry = prepared_fixture()
    with pytest.raises(ContractError, match="disabled carry"):
        registry.validate_execution(market, use_funding=True)


def test_legacy_input_collision_cannot_overwrite_an_instrument():
    spec = InstrumentSpec("PAIR")
    with pytest.raises(ValueError, match="duplicate"):
        QuantBTEndpoint.prepare_instruments(specs=[spec, spec])
    with pytest.raises(ValueError, match="keys must match"):
        QuantBTEndpoint.prepare_instruments(specs={"OTHER": spec})


def test_public_execution_alias_rename_preserves_single_instrument_economics():
    results = []
    for alias, namespace, tick in (("BTC-LIKE", "", ".01"), ("UNRELATED-NAME", "renamed-", ".05")):
        catalog = catalog_fixture(alias, namespace=namespace, price_tick=tick)
        _, market, registry = prepared_fixture(alias, catalog)
        endpoint = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit", backend="python",
            account=AccountConfig(initial_capital=1000., leverage=1.,
                base_currency=registry.canonical_binding.definitions[0].units.settlement_asset),
            fee_rate=0., use_funding=False,
            execution_contract="event_lifecycle_v2_next_bar_close")
        result = endpoint.backtest(data=None, symbols=[alias], prepared_market=market, prepared_instruments=registry,
            calendar_contract="exact_v2", order_commands=(OrderCommand(timestamp=market.datetime_index[1], symbol=alias,
                side=OrderSide.BUY, order_type=OrderType.MARKET, qty=.1, order_id="entry"),))
        results.append(result)
    np.testing.assert_array_equal(results[0].equity.values, results[1].equity.values)
    np.testing.assert_array_equal(results[0].positions.values, results[1].positions.values)
    np.testing.assert_array_equal(results[0].fees.values, results[1].fees.values)
    assert results[0].metadata["fills_count"] == 1
    assert results[0].equity.iloc[-1] == pytest.approx(995.)  # activation open110 to terminal105, .1*10


@pytest.mark.parametrize("field", ["request_schema", "result_schema", "instrument_schema", "data_schema", "numeric_policy", "native_api", "core_abi"])
def test_handshake_versions_are_independent(field):
    request = BoundaryHandshakeV1(required_capabilities=("q121.numeric.v1",))
    with pytest.raises(ContractError, match="SCHEMA_VERSION_MISMATCH"):
        request.require_reader(replace(request, **{field: "mismatched"}))
    assert request.require_reader(request) == request.fingerprint


def test_old_native_cannot_gain_q121_capabilities_from_candidate_version():
    request = BoundaryHandshakeV1(required_capabilities=("q121.numeric.v1",))
    for version in ("0.4.3", "0.4.4"):
        with pytest.raises(ContractError, match="SCHEMA_HANDSHAKE_REQUIRED"):
            require_native_boundary(request, SimpleNamespace(__version__=version))
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY"):
        request.require_reader(BoundaryHandshakeV1())
    with pytest.raises(ContractError, match="SEMANTIC_DOWNGRADE"):
        read_known_request_schema("prepared-execution-v2", required_capabilities=request.required_capabilities)
    assert read_known_request_schema("prepared-execution-v2") == "prepared-execution-v2"


def test_public_plan_checks_native_handshake_before_execution():
    catalog, market, registry = prepared_fixture()
    with pytest.raises(ContractError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        QuantBTEndpoint.prepare_execution_plan(market=market, instruments=registry, catalog=catalog,
            boundary_handshake=BoundaryHandshakeV1(), native_module=SimpleNamespace(__version__="0.4.3"))


def test_actual_extension_cannot_infer_unimplemented_numeric_reader_from_financial_handshake():
    import _quantbt_native

    # Historical wheels have no reader. The financial-only successor still
    # cannot grant a numeric prepared-request capability from the schema name.
    code = ("MISSING_NATIVE_CAPABILITY" if hasattr(_quantbt_native, "q121_boundary_descriptor")
            else "SCHEMA_HANDSHAKE_REQUIRED")
    with pytest.raises(ContractError, match=code):
        require_native_boundary(BoundaryHandshakeV1(required_capabilities=("q121.numeric.v1",)), _quantbt_native)


@pytest.mark.parametrize("bad", [True, 1.5, float("nan"), "2024-01-01", -(2**63), 2**63])
def test_timestamp_units_are_not_guessed(bad):
    with pytest.raises(ContractError):
        timestamp_ns(bad)
    assert timestamp_ns("2024-01-01T07:00:00+07:00") == START


def test_strict_json_and_chart_contract_do_not_mix_units_or_roles():
    for text in ('{"x":1,"x":2}', '{"x":NaN}'):
        with pytest.raises(ValueError):
            strict_json(text)
    field = ChartFieldContractV1("delta", "base", "asset:base", "account:a", "instrument:a",
                                "native_risk", "available_at", "valid")
    assert field.value_role != "reporting_view"
    with pytest.raises(ContractError, match="CHART_CLOCK"):
        replace(field, clock="local_time_guessed")


def mini_market_fixture(*, extra_requirements=False):
    """Rebind a public synthetic mini pack, not a private market or alpha."""
    root = Path(__file__).parents[1] / "fixtures/q12102_data/adp_core"
    catalog = catalog_fixture()
    identity = catalog.definitions[0].instrument_id
    rows = strict_json((root / "rows.json").read_text())
    manifest = strict_json((root / "manifest.json").read_text())
    request = strict_json((root / "request.json").read_text())
    rows["rows"] = [row for row in rows["rows"] if row["instrument_id"] == "inst-z"]
    manifest["layers"] = [layer for layer in manifest["layers"] if layer["instrument_id"] == "inst-z"]
    request["requirements"] = [need for need in request["requirements"] if need["instrument_id"] == "inst-z"
                               and (extra_requirements or need["kind"] == "ohlcv")]
    for value in (*rows["rows"], *manifest["layers"], *request["requirements"]):
        value["instrument_id"] = identity
    units = catalog.definitions[0].units
    for value in (*manifest["layers"], *request["requirements"]):
        if value["kind"] == "ohlcv":
            value.update(base_asset_id=units.base_asset, quote_asset_id=units.quote_asset,
                         settlement_asset_id=units.settlement_asset)
    raw = canonical_json(rows).encode()
    manifest["rows_sha256"], manifest["row_count"] = sha256(raw).hexdigest(), len(rows["rows"])
    bundle = QualifiedMiniBundle(canonical_json(manifest).encode(), raw, DataCapabilityRequestV1.from_dict(request))
    return catalog, bundle


def test_public_mini_bundle_preparation_cache_identity_and_plan_are_bound():
    from quantbt import PreparedMarketCacheV2

    catalog, bundle = mini_market_fixture()
    cache = PreparedMarketCacheV2(max_entries=2, max_bytes=100_000)
    market = QuantBTEndpoint.prepare_market(bundle, cache=cache)
    assert QuantBTEndpoint.prepare_market(bundle, cache=cache) is market
    identity = market.symbols[0]
    assert identity == catalog.definitions[0].instrument_id
    assert market.closes[:, 0].tolist() == [10., 11.]
    spec = InstrumentSpec(identity, contract_size=10., tick_size=.01, lot_size=.1,
        metadata={"venue": catalog.identities.instruments[0].venue,
                  "settlement_currency": catalog.definitions[0].units.settlement_asset})
    registry = QuantBTEndpoint.prepare_instruments(specs=[spec], catalog=catalog, effective_at=START, known_at=START)
    plan = QuantBTEndpoint.prepare_execution_plan(market=market, instruments=registry, catalog=catalog)
    assert plan.metadata()["boundary"]["data"]["rows_sha256"] == bundle.manifest.rows_sha256
    registry.validate_execution(market, use_funding=False)
    frames = bundle.market_frames()
    frames[identity].iloc[0, 0] = 999
    assert QuantBTEndpoint.prepare_market(bundle, cache=cache) is market
    assert market.opens[0, 0] == 10
    with pytest.raises(ContractError, match="MARKET_IDENTITY_MISMATCH"):
        QuantBTEndpoint.prepare_market(bundle, symbols=["made-up-ticker"])
    with pytest.raises(ContractError, match="BUNDLE_PROJECTION_POLICY"):
        QuantBTEndpoint.prepare_market(bundle, cutoff_timestamp="2024-01-01T00:00:00Z")
    market.close()
    assert QuantBTEndpoint.prepare_market(bundle, cache=cache) is not market


def test_projected_bars_do_not_claim_advanced_financial_events_were_consumed():
    catalog, bundle = mini_market_fixture(extra_requirements=True)
    market = QuantBTEndpoint.prepare_market(bundle)
    identity = market.symbols[0]
    spec = InstrumentSpec(identity, contract_size=10., tick_size=.01, lot_size=.1,
        metadata={"venue": catalog.identities.instruments[0].venue,
                  "settlement_currency": catalog.definitions[0].units.settlement_asset})
    registry = QuantBTEndpoint.prepare_instruments(specs=[spec], catalog=catalog, effective_at=START, known_at=START)
    with pytest.raises(ContractError, match="DATA_RUNTIME_CAPABILITY_REQUIRED"):
        registry.validate_execution(market, use_funding=False)


def test_bounded_product_requires_explicit_finite_bounds():
    units = catalog_fixture().definitions[0].units
    with pytest.raises(ContractError, match="PRICE_DOMAIN"):
        replace(units, price_domain=PriceDomain.BOUNDED)
    assert replace(units, price_domain=PriceDomain.BOUNDED, price_min="-2", price_max="1").price_min == -2


def test_static_historical_execution_cannot_use_future_known_profile():
    catalog, market, registry = prepared_fixture()
    spec = InstrumentSpec("PAIR", tick_size=.01, lot_size=.1, contract_size=10., metadata={
        "venue": catalog.identities.instruments[0].venue,
        "settlement_currency": catalog.definitions[0].units.settlement_asset})
    bad = QuantBTEndpoint.prepare_instruments(specs=[spec], catalog=catalog, effective_at=START, known_at=START + HOUR)
    with pytest.raises(ContractError, match="KNOWLEDGE_LOOKAHEAD"):
        QuantBTEndpoint.prepare_execution_plan(market=market, instruments=bad, catalog=catalog)


def test_public_error_for_account_numeraire_is_not_a_silent_fx_conversion():
    _, market, registry = prepared_fixture()
    endpoint = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit", backend="python",
        account=AccountConfig(initial_capital=1000., base_currency="wrong-asset"),
        fee_rate=0., use_funding=False, execution_contract="event_lifecycle_v2_next_bar_close")
    with pytest.raises(ContractError, match="ACCOUNT_NUMERAIRE_MISMATCH"):
        endpoint.backtest(data=None, symbols=market.symbols, prepared_market=market, prepared_instruments=registry,
            calendar_contract="exact_v2", order_commands=(OrderCommand(timestamp=market.datetime_index[1], symbol="PAIR",
                side=OrderSide.BUY, order_type=OrderType.MARKET, qty=.1, order_id="entry"),))


@pytest.mark.parametrize("mutation,code", [("quote_asset", "UNIT_MISMATCH"), ("scale", "UNIT_SCALE_MISMATCH"),
                                        ("missing_context", "UNIT_MISMATCH")])
def test_actual_bundle_units_cannot_disagree_with_canonical_product(mutation, code):
    catalog, bundle = mini_market_fixture()
    manifest = strict_json(bundle.manifest_bytes.decode())
    requirement = bundle.request.requirements[0]
    layer = next(v for v in manifest["layers"] if v["kind"] == "ohlcv")
    if mutation == "quote_asset":
        layer["quote_asset_id"] = "asset:another-quote"
        requirement = replace(requirement, quote_asset_id="asset:another-quote")
    elif mutation == "scale":
        layer["price_scale"] = "100"
        requirement = replace(requirement, price_scale="100")
    else:
        for name in ("base_asset_id", "quote_asset_id", "settlement_asset_id"):
            layer.pop(name)
        requirement = replace(requirement, base_asset_id=None, quote_asset_id=None, settlement_asset_id=None)
    changed = QualifiedMiniBundle(canonical_json(manifest).encode(), bundle.rows_bytes,
                                   replace(bundle.request, requirements=(requirement,)))
    market = QuantBTEndpoint.prepare_market(changed)
    _, _, registry = prepared_fixture()
    # Bind a registry with the same stable ID but correct, independently declared units.
    identity = market.symbols[0]
    spec = InstrumentSpec(identity, tick_size=.01, lot_size=.1, contract_size=10., metadata={
        "venue": catalog.identities.instruments[0].venue,
        "settlement_currency": catalog.definitions[0].units.settlement_asset})
    registry = QuantBTEndpoint.prepare_instruments(specs=[spec], catalog=catalog, effective_at=START, known_at=START)
    with pytest.raises(ContractError, match=code):
        QuantBTEndpoint.prepare_execution_plan(market=market, instruments=registry, catalog=catalog)


def test_prepared_bundle_witness_is_not_replaceable_under_the_same_cache_key():
    _, bundle = mini_market_fixture()
    market = QuantBTEndpoint.prepare_market(bundle)
    with pytest.raises(AttributeError, match="immutable"):
        market.capability_witness = None
