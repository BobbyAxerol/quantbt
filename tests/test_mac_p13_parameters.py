"""Public joint candidate parameter identity and explicit retention scope."""

from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio import ComponentRegistry
from quantbt.contracts._shared import ContractError

from tests.test_mac_p11_joint import configuration


def _endpoint():
    spec, old, market, actors = configuration()
    a, b = spec.alphas
    a = replace(a, id="a.trend", strategy=replace(a.strategy, params={"target.lots": 1}))
    capital = replace(spec.capital_policy, params={"grant.limit": 100})
    registry = ComponentRegistry((
        replace(old.resolve(spec.alphas[0].strategy, "strategy").registration, parameter_schema={"target.lots": int}),
        old.resolve(b.strategy, "strategy").registration,
        replace(old.resolve(spec.capital_policy, "capital").registration, parameter_schema={"grant.limit": int}),
    ))
    spec = replace(spec, alphas=(a, b), capital_policy=capital)
    old_a, old_b = market.decision_times_by_alpha
    market = replace(market, decision_times_by_alpha=((a.id, old_a[1]), old_b))
    return QuantBTEndpoint.alpha_portfolio(spec=spec, market=market, registry=registry), actors


def test_joint_candidate_parameter_paths_are_typed_and_invalidate_run_identity():
    endpoint, actors = _endpoint()
    original = endpoint.validate()
    first = endpoint.with_parameters(((("alpha", "a.trend", "target.lots"), 2), (("capital", "grant.limit"), 350)))
    second = endpoint.with_parameters(((("capital", "grant.limit"), 350), (("alpha", "a.trend", "target.lots"), 2)))
    assert first.validate() == second.validate()
    assert first.validate().run_sha256 != original.run_sha256
    assert first.validate().financial_binding_sha256 == original.financial_binding_sha256
    assert first.spec.alphas[0].strategy.params["target.lots"] == 2
    assert first.spec.capital_policy.params["grant.limit"] == 350
    assert endpoint.spec.alphas[0].strategy.params["target.lots"] == 1
    assert endpoint.spec.capital_policy.params["grant.limit"] == 100
    assert not actors


@pytest.mark.parametrize(("overrides", "reason"), (
    ((("alpha.a.trend.target.lots", 2),), "INVALID_PARAMETER_PATH"),
    (((("alpha", "missing", "target.lots"), 2),), "INVALID_PARAMETER_PATH"),
    (((("alpha", "a.trend", "target.lots"), 2), (("alpha", "a.trend", "target.lots"), 3)), "DUPLICATE_PARAMETER_PATH"),
    (((("alpha", "a.trend", "target.lots"), True),), "PARAM"),
))
def test_bad_joint_candidate_parameter_never_starts_runtime(overrides, reason):
    endpoint, actors = _endpoint()
    with pytest.raises(ContractError, match=reason):
        endpoint.with_parameters(overrides)
    assert not actors


@pytest.mark.parametrize("retention", ("score", "compact"))
def test_joint_runtime_requires_audit_retention_before_factory(retention):
    endpoint, actors = _endpoint()
    with pytest.raises(ContractError, match="UNSUPPORTED_RETENTION"):
        replace(endpoint, spec=replace(endpoint.spec, retention=retention)).begin()
    assert not actors
