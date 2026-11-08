"""Nominal financial evaluation family, separate from dated market facts."""
from __future__ import annotations

from ..metrics._financial_wfo_identity import request_identity
from .financial_transport import financial_component


def financial_wfo_economics_identity(value):
    """Bind actual account definitions, opening state and execution rules.

    Event tapes, marks, dated revisions and horizons belong to the exact request
    witness instead. They must not make a future market suffix part of an older
    compatibility family. A family is not permission to reuse terminal results.
    """
    request = financial_component(value)
    orders, carry = request.order_bundle, request.carry_bundle
    order_contract = None if orders is None else (
        orders.schema_version, orders.profile, orders.instruments, orders.initial_risk,
    )
    # Product/risk-dependent WFO needs an explicit nominal profile projection;
    # hashing a dated future frame would silently contaminate the family.
    if request.product_bundle is not None or request.risk_request is not None or (
            orders is not None and orders.initial_risk is not None):
        raise NotImplementedError("FINANCIAL_WFO_PROFILE_UNSUPPORTED: product/risk profile family required")
    return request_identity(("quantbt.financial_wfo.economics.v1", request.accounts,
        request.currencies, request.reporting_currency, request.instruments,
        request.opening_balances, request.opening_positions, request.opening_reservations,
        request.opening_transfer_claims, request.haircuts, request.locked_collateral,
        request.profile_revision, request.admission, order_contract,
        None if carry is None else (carry.schema_version, carry.correction_policy)))
