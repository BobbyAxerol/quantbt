"""Nominal financial evaluation family, separate from dated market facts."""
from __future__ import annotations

from dataclasses import replace

from ..metrics._financial_wfo_identity import request_identity
from .financial_transport import financial_component
from .order_risk_observations import OrderRiskObservationPlanV2
from .risk import RiskProfile, uses_cross_margin


def _fixed_order_risk_contract(risk):
    if risk is None:
        return None
    # Dated marks/FX belong to the exact request witness. Only this bounded,
    # opening-effective rule profile has a nominal cross-window projection.
    if (risk.scenarios or risk.obligations or risk.horizons or risk.commitments
            or risk.planner is not None or risk.factor_bands or not risk.profiles):
        raise NotImplementedError("FINANCIAL_WFO_PROFILE_UNSUPPORTED: advanced order-risk family required")
    at = risk.frame.as_of
    if any(p.effective_at != at or p.available_at != at for p in risk.profiles):
        raise NotImplementedError("FINANCIAL_WFO_PROFILE_UNSUPPORTED: dated order-risk rule history")
    profiles = tuple((p.account, p.profile_id, p.revision, p.maximum_age_ns,
        p.method, p.collateral, p.margin) for p in risk.profiles)
    contract = ("fixed-opening-completion-envelope-v1", risk.schema_version,
                risk.frame.risk_currency, profiles)
    if uses_cross_margin(risk):
        contract += (tuple((p.account, p.pool_id) for p in risk.profiles if p.method == 'cross_gross'),)
    return contract


def financial_wfo_economics_identity(value):
    """Bind actual account definitions, opening state and execution rules.

    Event tapes, marks, dated revisions and horizons belong to the exact request
    witness instead. They must not make a future market suffix part of an older
    compatibility family. A family is not permission to reuse terminal results.
    """
    request = financial_component(value)
    orders, carry = request.order_bundle, request.carry_bundle
    if carry is not None and any(event.kind.startswith("ta_bar_") for event in carry.events):
        raise NotImplementedError("FINANCIAL_WFO_PROFILE_UNSUPPORTED: OHLC controller is a separately admitted APF replay")
    if orders is not None and (orders.fee_profiles or orders.definition_events
            or orders.algorithm_bundle is not None or orders.package_bundle is not None
            or orders.liquidity_bundle is not None):
        raise NotImplementedError("FINANCIAL_WFO_PROFILE_UNSUPPORTED: effective rules/algorithm/package/liquidity family required")
    order_contract = None if orders is None else (
        orders.schema_version, orders.profile, orders.instruments,
        _fixed_order_risk_contract(orders.initial_risk),
    )
    if orders is not None and orders.risk_observation_plan is not None:
        risk = orders.initial_risk
        if risk.frame.risk_currency != request.reporting_currency:
            raise NotImplementedError("FINANCIAL_WFO_PROFILE_UNSUPPORTED: order-risk price numeraire differs")
        def ages(prices):
            return tuple(None if p is None else p.maximum_age_ns for p in prices)
        order_contract += (orders.risk_observation_plan,
                           ages(risk.frame.fx), ages(risk.frame.marks))
    # Product/risk-dependent WFO needs an explicit nominal profile projection;
    # hashing a dated future frame would silently contaminate the family.
    terminal_risk = request.risk_request
    if request.product_bundle is not None:
        raise NotImplementedError("FINANCIAL_WFO_PROFILE_UNSUPPORTED: product/risk profile family required")
    if terminal_risk is not None:
        initial = None if orders is None else orders.initial_risk
        if (initial is None or type(orders.risk_observation_plan) is not OrderRiskObservationPlanV2
                or len(initial.profiles) != 1 or type(initial.profiles[0]) is not RiskProfile
                or initial.profiles[0].method != "gross" or len(request.accounts) != 1
                or len(request.currencies) != 1 or any(i.product != "linear" for i in request.instruments)
                or terminal_risk.frame.as_of != request.as_of
                or replace(terminal_risk, frame=replace(terminal_risk.frame, as_of=initial.frame.as_of)) != initial):
            raise NotImplementedError("FINANCIAL_WFO_PROFILE_UNSUPPORTED: fixed committed gross report required")
        order_contract += ("committed-gross-terminal-report-v1",)
    return request_identity(("quantbt.financial_wfo.economics.v1", request.accounts,
        request.currencies, request.reporting_currency, request.instruments,
        request.opening_balances, request.opening_positions, request.opening_reservations,
        request.opening_transfer_claims, request.haircuts, request.locked_collateral,
        request.profile_revision, request.admission, order_contract,
        None if carry is None else (carry.schema_version, carry.correction_policy)))
