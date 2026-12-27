"""The harmful addition alone can cost more than both pending additions."""

import pytest

from .test_modeled_immediate_match_frontier import _command, _fills
from .test_native_maintenance_price_grid import _simulate
from .test_oma_ordinary_margin import gross
from .test_order_depth_cash_path import fee
from .test_physical_action_partial_cancel import _order_state


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("offsets", [(), (-20,), (20,), (20, -20), (-20, 20)])
def test_adverse_peer_alone_sets_the_cash_bound(sign, offsets):
    adds = tuple(
        _command(i, i, 0, sign, 2, 100 + sign * move)
        for i, move in enumerate(offsets, start=1)
    )
    stop = _command(10, 5, 0, -sign, 4, 100 - 10 * sign, reduce_only=True)
    result = _simulate(gross((*adds, stop), opening_lots=6 * sign, fees=(fee(1, 1),)))
    # Each peer holds two fees. The adverse peer alone moves basis
    # five ticks. Both together restore the opening average of 100.
    loss = 15 if 20 in offsets else 10
    held = 2 * len(adds) + 4 * (loss + 1)
    assert _order_state(result, 10)[:3] == (0, 4, "Working")
    assert _fills(result) == []
    (wallet,) = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert (wallet["available"], wallet["reserved"]) == (20000 - held, held)
    assert result.nav == 20000.0
