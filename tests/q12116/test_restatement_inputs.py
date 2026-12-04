"""No-account preflight for exact recorded correction and callback policy."""

from dataclasses import replace
from decimal import Decimal

import pytest

from quantbt.core.financial_audit import required_capabilities
from quantbt.core.financial_execution_binding import prepare_financial_binding
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from .test_restatement_native_public import CASES, S, Policy, request


@pytest.mark.parametrize("case", CASES)
def test_exact_fee_recipe_and_transport(case):
    r = request(case)
    assert required_capabilities(r) == ("financial_outcome_audit_v1",)
    r.validate()
    envelope = FinancialExecutionRequestV1(financial=r)
    envelope.validate_components()
    assert r.operations[:2] == request("base").operations
    assert r.order_bundle.decision_times == (0, 5*S, 15*S, 25*S)
    assert r.as_of == 30*S
    assert Decimal(r.operations[1].price) - Decimal(r.operations[0].price) == 10
    fee = 10 + (10 if case == "base" else 30)
    assert Decimal(20000) + Decimal(10) - Decimal(fee)/100 == Decimal("20009.80" if case == "base" else "20009.60")
    if case != "base":
        op = r.operations[2]
        assert op.replacement == replace(r.operations[0], available_at=20*S, revision=1, fees=((0, 30, 201),))
        assert op.payload == (1,) and op.available_at == op.economic_at == 20*S


def test_distinct_prebound_vintages_and_no_actor_state_sharing():
    a, b = request("base"), request("late-fee")
    assert prepare_financial_binding(a).request_identity != prepare_financial_binding(b).request_identity
    p, q = Policy(), Policy()
    p.actions.append("sentinel")
    assert not q.actions and p.trace is not q.trace


def test_invalid_control_is_not_silently_a_baseline():
    with pytest.raises(ValueError, match="unknown fixed restatement control"):
        request("other")
