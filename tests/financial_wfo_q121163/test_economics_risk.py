"""Nominal rules are stable; actual dated request witnesses remain distinct."""
from dataclasses import replace

import pytest

from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.risk import MarginParameters, RiskFrame, RiskProfile, RiskRequest
from quantbt.metrics._financial_wfo_identity import request_identity

from .test_public_runtime import build, provider
from types import SimpleNamespace


def request(at=0, price=100.):
    from quantbt.core.financial_wfo import FinancialWfoPeriodV1, FinancialWfoPolicyV1
    period = FinancialWfoPeriodV1(opening_at_ns=at, closing_at_ns=at+2*86400_000_000_000,
        interval_ns=3600_000_000_000, first_action_at_ns=at+3600_000_000_000)
    value = build(SimpleNamespace(period=period, policies=(FinancialWfoPolicyV1(period=period,
        params={}),), retention="score")).request
    risk = RiskRequest(frame=RiskFrame(at,0,(),(FinancialPrice(price,at,at),)),
        profiles=(RiskProfile(0,1,1,at,at,10**18,"gross",(),MarginParameters(1.,.005)),))
    return replace(value, order_bundle=replace(value.order_bundle,initial_risk=risk))


def test_nominal_opening_risk_excludes_dated_valuation_but_exact_witness_does_not():
    first, later = request(), request(86400_000_000_000, 200.)
    assert financial_wfo_economics_identity(first) == financial_wfo_economics_identity(later)
    assert request_identity(first) != request_identity(later)
    risk = first.order_bundle.initial_risk
    profile = replace(risk.profiles[0], margin=MarginParameters(.5,.005))
    changed = replace(first,order_bundle=replace(first.order_bundle,
        initial_risk=replace(risk,profiles=(profile,))))
    assert financial_wfo_economics_identity(first) != financial_wfo_economics_identity(changed)


@pytest.mark.parametrize("field,value", [("horizons",(1,)),("planner",object())])
def test_advanced_risk_has_no_implicit_nominal_projection(field,value):
    first = request()
    risk = replace(first.order_bundle.initial_risk,**{field:value})
    with pytest.raises(NotImplementedError,match="advanced order-risk"):
        financial_wfo_economics_identity(replace(first,order_bundle=replace(first.order_bundle,initial_risk=risk)))


def test_dated_profile_not_silently_folded_into_opening_rule_family():
    first = request()
    risk = first.order_bundle.initial_risk
    profile = replace(risk.profiles[0],effective_at=1)
    with pytest.raises(NotImplementedError,match="dated order-risk"):
        financial_wfo_economics_identity(replace(first,order_bundle=replace(first.order_bundle,
            initial_risk=replace(risk,profiles=(profile,)))))
