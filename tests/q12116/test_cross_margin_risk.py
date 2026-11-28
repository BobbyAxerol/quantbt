"""Typed pooled margin authority is opt-in and old wheels refuse it before execution."""
from dataclasses import asdict, fields, replace
from types import SimpleNamespace
import sys

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.financial_replay import native_financial_module
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.risk import CROSS_MARGIN_CAPABILITY, CrossMarginRiskProfileV1
from quantbt.metrics._financial_wfo_identity import request_identity
from .test_live_order_risk_v2 import request


def with_pool(pool_id=71):
    root = request()
    initial = root.order_bundle.initial_risk
    profile = initial.profiles[0]
    values = {f.name: getattr(profile, f.name) for f in fields(profile) if f.name != 'method'}
    members = (CrossMarginRiskProfileV1(**values, pool_id=pool_id),
               CrossMarginRiskProfileV1(**dict(values, account=1), pool_id=pool_id))
    orders = replace(root.order_bundle, initial_risk=replace(initial, profiles=members))
    return replace(root, accounts=(0, 1), order_bundle=orders)


def test_pool_identity_is_explicit_and_distinguishes_the_collateral_group():
    pooled = with_pool()
    assert CROSS_MARGIN_CAPABILITY in FinancialExecutionRequestV1(financial=pooled).handshake.required_capabilities
    assert CROSS_MARGIN_CAPABILITY not in FinancialExecutionRequestV1(financial=request()).handshake.required_capabilities
    assert request_identity(pooled) != request_identity(with_pool(72))


def test_bounded_wfo_identity_keeps_the_exact_nominal_pool_membership():
    def bounded(root):
        orders = root.order_bundle
        return replace(root, order_bundle=replace(orders,
            initial_risk=replace(orders.initial_risk, obligations=(), horizons=())))
    assert financial_wfo_economics_identity(bounded(with_pool())) != financial_wfo_economics_identity(bounded(with_pool(72)))


@pytest.mark.parametrize('bad', [True, -1, 1 << 64, 4.0])
def test_invalid_pool_id_fails_typed_construction(bad):
    with pytest.raises(ValueError, match='pool_id'):
        with_pool(bad)


@pytest.mark.parametrize('enveloped', [False, True])
def test_old_native_refuses_before_owner(enveloped, monkeypatch):
    root = with_pool()
    envelope = FinancialExecutionRequestV1(financial=root)
    capabilities = tuple(c for c in envelope.handshake.required_capabilities if c != CROSS_MARGIN_CAPABILITY)
    calls = []
    fake = SimpleNamespace(
        q121_boundary_descriptor=lambda: asdict(replace(envelope.handshake, required_capabilities=capabilities)),
        run_financial_account_v1=lambda *args: calls.append(args),
    )
    monkeypatch.setitem(sys.modules, '_quantbt_native', fake)
    with pytest.raises(ContractError, match='MISSING_NATIVE_CAPABILITY.*financial_cross_margin_gross_v1'):
        native_financial_module(envelope if enveloped else root)
    assert calls == []


def test_cross_gross_orders_require_the_explicit_live_price_plan():
    root = with_pool()
    unsupported = replace(root, order_bundle=replace(root.order_bundle, risk_observation_plan=None))
    with pytest.raises(ValueError, match='live V2'):
        FinancialExecutionRequestV1(financial=unsupported)
