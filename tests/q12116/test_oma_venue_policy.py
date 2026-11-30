from dataclasses import asdict, replace
from hashlib import sha256

import pandas as pd
import pytest

from quantbt.adapters.binance_usdm_execution import BinanceUsdMExecutionAdapter
from quantbt.adapters.okx_swap_execution import OKXSwapExecutionAdapter
from quantbt.adapters.venue_execution import VenueOrderSpecV1
from quantbt.adapters.venue_policy import VenuePolicyRevisionV1, VenuePolicyScopeV1, resolve_venue_policy
from quantbt.contracts._shared import ContractError, canonical_json
from quantbt.contracts.profiles import RevisionWindowV1
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.order_execution import OrderExecutionOpportunity
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest
from quantbt.endpoint import QuantBTEndpoint
from tests.q12116.test_venue_attached_binding import binding, request as attached_request
from tests.orders_q12108.test_public_recorded_reports import endpoint as financial_endpoint
from tests.q12116.venue_profile_fixtures import context, execution_config, execution_index


def profile(ctx, account, label, *, activation=0, known=0, scheduled=0, until=None, service="ordinary",
            mode="historical_as_of", environment="synthetic"):
    scope = VenuePolicyScopeV1(ctx.profile.venue, environment, "fixture-region", "fixture-entity",
        account, "ordinary", "single_currency", "custody", "margin", "stp", "net", "cross",
        ctx.definition.instrument_id, ctx.venue_symbol, ctx.definition.units.settlement_asset, ctx.profile.venue, service)
    policy = VenuePolicyRevisionV1(scope, mode, sha256(label.encode()).hexdigest(), ctx.definition.fingerprint,
        scheduled, activation)
    basis = "current_rules_counterfactual" if mode == "current_policy_counterfactual" else "historical_vintage"
    return replace(ctx.profile, revision=label, window=RevisionWindowV1(activation or 0, known, until, basis), policy=policy)


def resolve(profiles, scope, effective, known, mode="historical_as_of"):
    return resolve_venue_policy(profiles, scope=scope, mode=mode, effective_at=effective, known_at=known)


def test_rollout_uses_account_effective_time_and_ignores_unseen_suffix():
    ctx = context("okx_swap")
    old = profile(ctx, "a", "old", until=25)
    new = profile(ctx, "a", "new", activation=25, known=10, scheduled=20)
    other = profile(ctx, "b", "other")
    timeline = old, new, other
    assert resolve(timeline, old.policy.scope, 24, 24).revision == "old"
    assert resolve(timeline, old.policy.scope, 25, 25).revision == "new"
    assert resolve(timeline, other.policy.scope, 25, 25).revision == "other"
    edited = replace(new, policy=replace(new.policy, source_sha256="f" * 64))
    assert resolve((old, edited, other), old.policy.scope, 24, 9).fingerprint == old.fingerprint
    assert old.policy.scope.instrument_id == other.policy.scope.instrument_id


def test_unknown_and_conflicting_transitions_are_typed():
    ctx = context("okx_swap")
    old = profile(ctx, "a", "old")
    unknown = profile(ctx, "a", "pending", activation=None, known=10, scheduled=20)
    assert resolve((old, unknown), old.policy.scope, 19, 19) == old
    assert resolve((old, unknown), old.policy.scope, 25, 9) == old
    with pytest.raises(ContractError, match="POLICY_ACTIVATION_UNKNOWN"):
        resolve((old, unknown), old.policy.scope, 25, 25)
    conflict = profile(ctx, "a", "conflict")
    with pytest.raises(ContractError, match="AMBIGUOUS_REVISION"):
        resolve((old, conflict), old.policy.scope, 25, 25)


def test_later_confirmation_only_resolves_unknown_at_its_knowledge_clock():
    ctx = context("okx_swap")
    old = profile(ctx, "a", "old", until=25)
    pending = profile(ctx, "a", "rollout", activation=None, known=10, scheduled=20)
    confirmed = profile(ctx, "a", "rollout", activation=25, known=30, scheduled=20)
    timeline = old, pending, confirmed
    with pytest.raises(ContractError, match="POLICY_ACTIVATION_UNKNOWN"):
        resolve(timeline, old.policy.scope, 26, 26)
    assert resolve(timeline, old.policy.scope, 30, 30) == confirmed


@pytest.mark.parametrize("venue,adapter,quantity_key,expected", [
    ("okx_swap", OKXSwapExecutionAdapter, "sz", "10"),
    ("binance_usdm", BinanceUsdMExecutionAdapter, "quantity", "0.010"),
])
def test_adapter_and_existing_order_command_preserve_resolved_policy(venue, adapter, quantity_key, expected):
    opening = pd.Timestamp("2026-11-19T00:00:00Z").value
    ctx = context(venue, decision_ns=opening, known_at_ns=opening)
    declared = profile(ctx, ctx.account_id, "profile")
    selected = resolve((declared,), declared.policy.scope, opening, opening)
    scoped = replace(ctx, profile=selected)
    mapped = adapter(scoped).translate(VenueOrderSpecV1(1, "limit", 10, limit_ticks=1000))
    assert mapped.payload[quantity_key] == expected
    command = mapped.to_order_command(pd.Timestamp("2026-11-19T01:00:00Z"),
        execution_config=execution_config(scoped), execution_index=execution_index(), allow_modeled_execution=True)
    metadata = command.metadata["venue_execution_mapping_v1"]
    assert metadata["venue_policy_v1"] == asdict(declared.policy)
    assert metadata["profile_fingerprint"] == declared.fingerprint
    assert metadata["decision_ns"] == metadata["known_at_ns"] == opening
    with pytest.raises(ContractError, match="POLICY_SCOPE_MISMATCH.*account_id"):
        adapter(replace(scoped, account_id="other-account"))
    with pytest.raises(ContractError, match="POLICY_SCOPE_MISMATCH.*venue_symbol"):
        adapter(replace(scoped, venue_symbol=scoped.venue_symbol.replace("ETH", "BTC")))


def test_binance_conditional_service_has_distinct_policy_scope():
    ctx = context("binance_usdm")
    ordinary = profile(ctx, ctx.account_id, "ordinary")
    conditional = profile(ctx, ctx.account_id, "algo", service="conditional")
    order = VenueOrderSpecV1(-1, "stop_market", 10, trigger_ticks=1000, trigger_source="mark")
    with pytest.raises(ContractError, match="POLICY_SERVICE_MISMATCH"):
        BinanceUsdMExecutionAdapter(replace(ctx, profile=ordinary)).translate(order)
    mapped = BinanceUsdMExecutionAdapter(replace(ctx, profile=conditional)).translate(order)
    assert mapped.route == "/fapi/v1/algoOrder"
    assert mapped.payload["workingType"] == "MARK_PRICE"
    assert mapped.to_metadata()["venue_policy_v1"]["scope"]["service"] == "conditional"


def test_order_lowering_requires_rebinding_after_account_policy_expires():
    opening = pd.Timestamp("2026-11-19T00:00:00Z").value
    ctx = context(decision_ns=opening - 2, known_at_ns=opening - 2)
    declared = profile(ctx, ctx.account_id, "old", until=opening)
    scoped = replace(ctx, profile=declared)
    mapped = BinanceUsdMExecutionAdapter(scoped).translate(VenueOrderSpecV1(1, "limit", 10, limit_ticks=1000))
    with pytest.raises(ContractError, match="POLICY_CHANGED_BEFORE_OPEN"):
        mapped.to_order_command(pd.Timestamp("2026-11-19T01:00:00Z"),
            execution_config=execution_config(scoped), execution_index=execution_index(), allow_modeled_execution=True)


@pytest.mark.parametrize("venue,adapter,quantity", [
    ("okx_swap", OKXSwapExecutionAdapter, 10), ("binance_usdm", BinanceUsdMExecutionAdapter, 0.01),
])
def test_public_order_simulation_preserves_policy_and_actual_fill(venue, adapter, quantity):
    index = execution_index()
    opening = int(index.asi8[0])
    ctx = context(venue, decision_ns=opening, known_at_ns=opening)
    declared = profile(ctx, ctx.account_id, "public", activation=opening, known=opening)
    scoped = replace(ctx, profile=declared)
    config = replace(execution_config(scoped), native_backend="rust", report_level="audit")
    raw = adapter(scoped).translate(VenueOrderSpecV1(1, "limit", 10, limit_ticks=1000, client_id="policy1"))
    command = raw.to_order_command(index[1], execution_config=config, execution_index=index,
        allow_modeled_execution=True)
    data = pd.DataFrame({"open": 100., "low": 100., "high": 100., "close": 100., "volume": 50.}, index=index)
    result = QuantBTEndpoint(config).simulate(data=data, order_commands=(command,))
    fill, = result.fills
    assert fill.order_id == "policy1" and fill.qty == pytest.approx(quantity) and fill.price == 100
    mapped = fill.metadata["venue_execution_mapping_v1"]
    assert mapped["profile_fingerprint"] == declared.fingerprint
    assert mapped["venue_policy_v1"]["account_effective_at_ns"] == opening


def test_public_native_attached_order_preserves_account_effective_policy():
    original = binding()
    ctx = original.mapping.context
    declared = profile(ctx, ctx.account_id, "attached", activation=1, scheduled=0, known=1, service="attached")
    adapter = OKXSwapExecutionAdapter(replace(ctx, profile=declared))
    mapping = adapter.translate(original.mapping.order, attached=original.mapping.attached)
    attached = replace(original, mapping=mapping,
        rule=replace(original.rule, profile_fingerprint=declared.fingerprint))
    request = attached_request(attached)
    quote = OrderExecutionOpportunity(event_id=3, source_id=103, source_sequence=0, economic_at=6,
        available_at=6, received_at=7, liquidity_id=20, symbol=0, side=1, price_ticks=1000,
        lots=5, role="taker", maximum_age_ns=10)
    fx = (FinancialPrice(1., 0, 0, maximum_age_ns=100),)
    marks = (FinancialPrice(100., 0, 0, maximum_age_ns=100),)
    risk = RiskRequest(frame=RiskFrame(0, 0, fx, marks), profiles=(RiskProfile(account=0, profile_id=1,
        revision=1, effective_at=0, available_at=0, maximum_age_ns=100, method="gross",
        collateral=(CollateralSchedule(0, (CollateralTier(None, 1.),)),), margin=MarginParameters(0.1, 0.005)),))
    request = replace(request, retention="audit", admission="model_proposal", fx=fx, marks=marks,
        opening_balances=((0, 0, (5000, 0, 0, 0, 0, 0, 0)),),
        order_bundle=replace(request.order_bundle, opportunities=(quote,), initial_risk=risk))
    result = financial_endpoint().simulate(financial_request=request, venue_binding=attached)
    observed = result.metadata["venue_attached_binding_v1"]
    assert observed["fingerprint"] == attached.fingerprint
    assert observed["mapping"]["profile_fingerprint"] == declared.fingerprint
    assert observed["mapping"]["venue_policy_v1"]["account_effective_at_ns"] == 1
    assert result.native.order_execution.original_fill_count == 1
    with pytest.raises(ValueError, match="one declared account"):
        financial_endpoint().simulate(financial_request=replace(request, accounts=(1,), opening_balances=()),
                                     venue_binding=attached)


def test_counterfactual_consent_and_actual_authority_are_separate():
    ctx = context()
    declared = profile(ctx, ctx.account_id, "scenario", activation=None, known=ctx.decision_ns + 1,
        mode="current_policy_counterfactual")
    assert resolve((declared,), declared.policy.scope, ctx.decision_ns, ctx.known_at_ns,
        mode="current_policy_counterfactual") == declared
    with pytest.raises(ContractError, match="POLICY_MODE_MISMATCH"):
        BinanceUsdMExecutionAdapter(replace(ctx, profile=declared))
    adapter = BinanceUsdMExecutionAdapter(replace(ctx, profile=declared, allow_counterfactual=True))
    mapped = adapter.translate(VenueOrderSpecV1(1, "limit", 10, limit_ticks=1000))
    assert mapped.to_metadata()["counterfactual"] is True
    unqualified = replace(declared, policy=replace(declared.policy,
        scope=replace(declared.policy.scope, environment="demo")))
    with pytest.raises(ContractError, match="POLICY_AUTHORITY_REQUIRED"):
        BinanceUsdMExecutionAdapter(replace(ctx, profile=unqualified, allow_counterfactual=True))


@pytest.mark.parametrize("change", [{"account_type": "portfolio_margin"}, {"collateral_mode": "multi_currency"}])
def test_declared_advanced_account_is_refused_before_ordinary_translation(change):
    ctx = context("okx_swap")
    declared = profile(ctx, ctx.account_id, "ordinary")
    advanced = replace(declared, policy=replace(declared.policy, scope=replace(declared.policy.scope, **change)))
    with pytest.raises(ContractError, match="UNSUPPORTED_POLICY_ACCOUNT"):
        OKXSwapExecutionAdapter(replace(ctx, profile=advanced))


def test_zero_and_missing_minimum_are_distinct_in_the_declared_currency():
    ctx = context("okx_swap", minimum_notional="0")
    assert ctx.minimum_notional == "0"
    for missing in (None, ""):
        with pytest.raises((TypeError, ValueError)):
            replace(ctx, minimum_notional=missing)


def test_legacy_mapping_and_attached_fingerprints_keep_exact_serialization():
    attached = binding()
    mapped = attached.mapping
    fields = asdict(attached)
    serialized = fields["mapping"]
    del serialized["context"]["profile"]["policy"]
    assert attached.fingerprint == sha256(canonical_json(fields).encode()).hexdigest()
    assert mapped.context.profile.fingerprint == sha256(canonical_json(serialized["context"]["profile"]).encode()).hexdigest()
    del serialized["payload_json"]
    serialized["payload"] = mapped.payload
    assert mapped.fingerprint == sha256(canonical_json(serialized).encode()).hexdigest()
    assert "venue_policy_v1" not in mapped.to_metadata()
