"""Bind a declared two-account pool to a native BAR1M trading campaign."""

from dataclasses import fields, replace

from ..contracts.data import _check
from ..core.financial_hedge import hedge_setup
from ..core.order_maintenance import BAR1M_DETECTION_KIND
from ..core.order_risk_observations import OrderRiskObservationPlanV2
from ..core.risk import CrossMarginRiskProfileV1, RiskProfile


def validate_bar1m_cross_margin(component, active, cross_market, *, hedge=False):
    orders = component.order_bundle
    initial = orders.initial_risk
    report = component.risk_request
    _check(len(component.accounts) == 2 and len(set(component.accounts)) == 2
           and type(orders.risk_observation_plan) is OrderRiskObservationPlanV2
           and initial is not None and report is not None
           and tuple(profile.account for profile in initial.profiles) == component.accounts
           and all(type(profile) is RiskProfile and profile.method == "gross" for profile in initial.profiles)
           and report.profiles == initial.profiles
           and initial.frame.risk_currency == report.frame.risk_currency == component.reporting_currency
           and report.frame.as_of == component.as_of
           and not any(value for risk in (initial, report) for value in
                       (risk.scenarios, risk.obligations, risk.horizons, risk.commitments, risk.planner, risk.factor_bands))
           and (cross_market is not None or len(active.checks) == 1
                or hedge and active.maintenance.kind == BAR1M_DETECTION_KIND
                and (len(active.checks) == 2 or len(hedge_setup(component)) == 2)),
           "BAR1M_CROSS_MARGIN_SCOPE", "financial_request",
           "declare two pool accounts with matching gross V2 policies "
           "and a supported maintenance profile")
    _check(not active.funding_pairs or hedge or (cross_market is not None
           and active.maintenance.kind == BAR1M_DETECTION_KIND and len(active.funding_pairs) == 1),
           "BAR1M_POOL_FUNDING_SCOPE", "funding",
           "pooled funding requires one pair on delayed two-market maintenance")


def bind_bar1m_cross_margin(component, pool_id):
    orders = component.order_bundle
    fields_to_copy = tuple(field.name for field in fields(RiskProfile) if field.name != "method")
    profiles = tuple(CrossMarginRiskProfileV1(pool_id=pool_id, **{
        name: getattr(profile, name) for name in fields_to_copy
    }) for profile in orders.initial_risk.profiles)
    return replace(component,
                   order_bundle=replace(orders, initial_risk=replace(orders.initial_risk, profiles=profiles)),
                   risk_request=replace(component.risk_request, profiles=profiles))
