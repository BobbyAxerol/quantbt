"""A change in the FX price never grants more of the settlement asset."""

from dataclasses import replace

import pytest

from .test_physical_action_hedged_expiry import _prefix
from .test_physical_action_receipts import _actions, _metrics, _run


@pytest.mark.parametrize("cross", [True, False])
@pytest.mark.parametrize("rate", [1, 2, 3])
@pytest.mark.parametrize("sale", [95, 96, 100])
def test_fx_after_payable_keeps_the_physical_limit(cross, rate, sale):
    req, plan = _prefix(35, cross=cross)
    data = req.financial
    # Beta started with 100, and its short expiry posted a payable of 5.
    # Change both the FX observation and the executed conversion rate.
    carry = data.carry_bundle
    events = tuple(
        replace(row, reference=str(rate)) if row.event_id == 1006 else row
        for row in carry.events
    )
    operations = tuple(
        replace(op, payload=(1, 1, 0, -sale), price=str(rate))
        if op.operation_id == 51
        else op
        for op in data.operations
    )
    req = replace(
        req,
        financial=replace(
            data, operations=operations, carry_bundle=replace(carry, events=events)
        ),
    )
    if sale > 95:
        with pytest.raises(ValueError, match="InsufficientSpendable"):
            _run(req, plan)
        return

    result = _run(req, plan).with_action_fx_basis(req)
    balances = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert {(r["account"], r["currency"]): r["available"] for r in balances} == {
        (0, 0): 1335,
        (0, 1): 0,
        (1, 0): 1000 + 95 * rate - 1,
        (1, 1): 0,
    }
    # The opening basis is 100 units at 2, and the conversion costs one.
    beta = 95 * rate - 200 - 1
    assert [r["reporting_net_count"] for r in _actions(result).values()] == [135, beta]
    assert _metrics(result)["net_pnl"] == 135 + beta
