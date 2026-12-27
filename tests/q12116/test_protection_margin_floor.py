"""An adequate cash reserve need not cover IM for residual exposure."""

from dataclasses import replace

import pytest

from .test_protection_pending_basis import THREE_OWNERS, bracket_request, plan

MM = "order risk worsens maintenance deficit"
IM = "order risk initial deficit requires a nonreversing risk reduction"


@pytest.mark.parametrize("price", [116, 120, 124])
@pytest.mark.parametrize("buffer", [9, 10, 11, 39, 40, 41])
def test_stop_requires_collateral_for_the_two_remaining_lots(price, buffer):
    # Three actual entry fees plus funding of six. Model one execution
    # each for the pending add and both stops. Six sell at the floor,
    # two residual lots at mark. No fill is posted by admission itself.
    debit = 3 + 6 + 3 + 616 + 2 * price - 6 * 1 - 2 * 100
    capital = debit + buffer
    req = bracket_request("trigger", 17, c_price=price)
    financed = replace(req.financial, opening_balances=((0, 1, (capital, 0, 0, 0, 0, 0, 0)),))
    out = plan(replace(req, financial=financed), THREE_OWNERS).simulate()
    (decision,) = [
        (r.report.kind, r.reason)
        for r in out.receipts
        if r.order_id == 203 and r.report.economic_at == 35
    ]
    if buffer < 10:
        assert decision == ("Rejected", MM)
    elif buffer < 40:
        assert decision == ("Rejected", IM)
    else:
        assert decision == ("Accepted", None)
    assert out.physical.nav == capital - 9 - 16
