"""The P00 topology exclusions stay explicit at MAC public preflight."""

from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio import ComponentRegistry
from quantbt.contracts._shared import ContractError
from quantbt.contracts.identity import InstrumentAliasV1
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_literal_options_lifecycle import plans as option_lifecycle_plans
from tests.test_mac_p11_joint import A_OPEN, configuration


@pytest.fixture
def portfolio(monkeypatch):
    spec, registry, market, _ = configuration()

    def forbidden(*args, **kwargs):
        pytest.fail("An excluded profile reached a factory or loaded the native owner")

    refs = [(alpha.strategy, "strategy") for alpha in spec.alphas]
    refs.append((spec.capital_policy, "capital"))
    registry = ComponentRegistry(tuple(
        replace(registry.resolve(ref, kind).registration, factory=forbidden) for ref, kind in refs
    ))
    monkeypatch.setattr("quantbt.alpha_portfolio._binding.native_financial_module", forbidden)
    return spec, registry, market


def _refusal(spec, registry, market, *, code, field):
    with pytest.raises(ContractError) as caught:
        QuantBTEndpoint.alpha_portfolio(spec=spec, registry=registry, market=market).validate()
    assert (caught.value.code, caught.value.field) == (code, field)
    return caught.value.details


@pytest.mark.parametrize("parents", [
    {"a": "root", "b": "a"},
    {"a": "b", "b": "a"},
    {"a": "unknown", "b": "root"},
], ids=["nested", "cycle", "unknown-parent"])
def test_preflight_refuses_hierarchy_before_interpreting_parents(portfolio, parents):
    spec, registry, market = portfolio
    config = spec.to_dict()
    config["topology"] = {"mode": "hierarchy", "parents": parents}
    assert _refusal(config, registry, market, code="INVALID_FIELDS", field="spec")["unknown"] == ["topology"]


def test_preflight_refuses_two_configured_physical_accounts(portfolio):
    spec, registry, market = portfolio
    config = spec.to_dict()
    config["accounts"].append(dict(config["accounts"][0], id="other"))
    config["initial_funds"].append(dict(config["initial_funds"][0], account_id="other"))
    config["alphas"][1]["account_id"] = "other"
    _refusal(config, registry, market, code="TOPOLOGY_UNSUPPORTED", field="accounts")


@pytest.mark.parametrize(("attribute", "value"), [
    ("mode", "segregated"),
    ("mode", "hybrid"),
    ("mode", "shared_hedge"),
    ("risk_profile", "portfolio_margin"),
    ("product", "option"),
    ("product", "inverse"),
])
def test_preflight_refuses_unqualified_account_profiles(portfolio, attribute, value):
    spec, registry, market = portfolio
    config = spec.to_dict()
    config["accounts"][0][attribute] = value
    _refusal(config, registry, market, code="UNSUPPORTED_EXECUTION_PROFILE", field="accounts[0]")


def test_preflight_refuses_shared_symbol_even_through_distinct_aliases(portfolio):
    spec, registry, market = portfolio
    first, second = spec.alphas
    config = spec.to_dict()
    config["alphas"][1]["instruments"] = ["A"]
    _refusal(config, registry, market, code="OVERLAPPING_OWNER_UNIVERSE", field="alphas[1].instruments")

    second_alias = InstrumentAliasV1("other-A", market.identities.resolve("A"))
    identities = replace(market.identities, aliases=(*market.identities.aliases, second_alias))
    aliased = replace(spec, alphas=(first, replace(second, instruments=(second_alias.alias,))))
    _refusal(aliased, registry, replace(market, identities=identities),
             code="ALPHA_INSTRUMENT_OWNERSHIP", field="b")


def test_preflight_refuses_foreign_reporting_and_second_native_currency(portfolio):
    spec, registry, market = portfolio
    foreign = dict(spec.to_dict(), reporting_currency="EUR")
    _refusal(foreign, registry, market, code="FX_PROFILE_UNSUPPORTED", field="reporting_currency")

    original = market.request.financial
    fx = (*original.fx, replace(original.fx[0], value=1.25))
    risk = replace(original.risk_request, frame=replace(original.risk_request.frame, fx=fx))
    orders = original.order_bundle
    initial = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, fx=fx))
    physical = replace(
        original, currencies=(*original.currencies, FinancialCurrency("1")), fx=fx,
        instruments=(original.instruments[0], replace(original.instruments[1], settlement=1)),
        risk_request=risk, order_bundle=replace(orders, initial_risk=initial),
    )
    expanded = replace(market, request=replace(market.request, financial=physical))
    _refusal(spec, registry, expanded, code="UNSUPPORTED_SETTLEMENT", field="initial_funds")


def test_preflight_refuses_transfer_topology_and_undeclared_transit(portfolio):
    spec, registry, market = portfolio
    at = A_OPEN + 10
    pending = FinancialOperation(701, 701, "transfer_pending", (7, 0, 1, 0, 30), at, at)
    settle = FinancialOperation(702, 702, "settle_transfer", (7, 10), at + 1, at + 1)
    refund = FinancialOperation(703, 703, "return_transfer", (7, 20), at + 2, at + 2)
    transit = (pending, settle, refund)
    financial = market.request.financial
    separate_accounts = replace(financial, accounts=(0, 1), operations=transit)
    request = FinancialExecutionRequestV1(financial=separate_accounts)
    capabilities = tuple(sorted({*request.handshake.required_capabilities, *market.request.handshake.required_capabilities}))
    request = replace(request, handshake=replace(request.handshake, required_capabilities=capabilities))
    _refusal(spec, registry, replace(market, request=request, capital_events=transit),
             code="UNSUPPORTED_ACCOUNT_TOPOLOGY", field="accounts")
    _refusal(spec, registry, replace(market, capital_events=transit),
             code="UNSUPPORTED_INTENT_SOURCE", field="market.capital_events")


def test_preflight_refuses_actual_standalone_option_lifecycle(portfolio):
    spec, registry, market = portfolio
    standalone = option_lifecycle_plans()[0]["request"]
    request = FinancialExecutionRequestV1(financial=standalone)
    _refusal(spec, registry, replace(market, request=request),
             code="UNSUPPORTED_EXECUTION_PROFILE", field="financial_request")
