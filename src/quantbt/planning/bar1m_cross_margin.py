"""Bind a declared gross pool to a native BAR1M trading campaign."""

from dataclasses import fields, replace

from ..contracts.data import _check
from ..core.financial_hedge import hedge_setup
from ..core.order_maintenance import BAR1M_DETECTION_KIND, MAX_BAR1M_MAINTENANCE_CHECKS
from ..core.order_risk_observations import OrderRiskObservationPlanV2
from ..core.risk import CrossMarginRiskProfileV1, RiskProfile, uses_portfolio_margin


def validate_bar1m_cross_margin(component, active, cross_market, *, hedge=False, additional_collateral=(), owned_funding=False):
    orders = component.order_bundle
    initial = orders.initial_risk
    report = component.risk_request
    stress = hedge and cross_market is None and uses_portfolio_margin(initial)
    _check(len(component.accounts) == 2 + len(additional_collateral)
           and component.accounts[2:] == additional_collateral
           and len(set(component.accounts)) == len(component.accounts)
           and (not additional_collateral or cross_market is not None)
           and type(orders.risk_observation_plan) is OrderRiskObservationPlanV2
           and initial is not None and report is not None
           and tuple(profile.account for profile in initial.profiles) == component.accounts
           and (stress or all(type(p) is RiskProfile and p.method == "gross" for p in initial.profiles))
           and report.profiles == initial.profiles
           and initial.frame.risk_currency == report.frame.risk_currency == component.reporting_currency
           and report.frame.as_of == component.as_of
           and not any(value for risk in (initial, report) for value in
                       (risk.scenarios if not stress else (), risk.obligations, risk.horizons, risk.commitments, risk.planner, risk.factor_bands))
           and (cross_market is not None or len(active.checks) == 1
                or hedge and active.maintenance.kind == BAR1M_DETECTION_KIND
                and (len(active.checks) == 2 or len(hedge_setup(component)) == 2)),
           "BAR1M_CROSS_MARGIN_SCOPE", "financial_request",
           "declare pool accounts with matching gross V2 policies and collateral-only roles "
           "and a supported maintenance profile")
    _check(not active.funding_pairs or hedge or (cross_market is not None
           and (owned_funding or active.maintenance.kind == BAR1M_DETECTION_KIND)
           and len(active.funding_pairs) <= MAX_BAR1M_MAINTENANCE_CHECKS // 2),
           "BAR1M_POOL_FUNDING_SCOPE", "funding",
           "pooled funding requires delayed two-market maintenance and a bounded funding schedule")


def bind_bar1m_cross_margin(component, pool_id):
    orders = component.order_bundle
    if uses_portfolio_margin(orders.initial_risk):
        _check(all(p.pool_id == pool_id for p in orders.initial_risk.profiles),
               "BAR1M_CROSS_MARGIN_SCOPE", "pool_id", "joint margin must preserve the declared pool")
        return component
    fields_to_copy = tuple(field.name for field in fields(RiskProfile) if field.name != "method")
    profiles = tuple(CrossMarginRiskProfileV1(pool_id=pool_id, **{
        name: getattr(profile, name) for name in fields_to_copy
    }) for profile in orders.initial_risk.profiles)
    return replace(component,
                   order_bundle=replace(orders, initial_risk=replace(orders.initial_risk, profiles=profiles)),
                   risk_request=replace(component.risk_request, profiles=profiles))
