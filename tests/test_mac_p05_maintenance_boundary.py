"""Public V4 post-cost maintenance threshold on both runtime owners."""

import pytest

from quantbt import OrderSide
from tests.q12116.test_r3_b_chronology import FLAT, _command, _market
from tests.q12116.test_r3_c_margin import _simulate_bars


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("capital,admitted", [(99., False), (100., False), (101., True)])
def test_same_point_post_fee_maintenance_and_reduce_only(backend, side, capital, admitted):
    frame = _market(FLAT, FLAT)
    opening, closing = ((OrderSide.BUY, OrderSide.SELL) if side == "long"
                        else (OrderSide.SELL, OrderSide.BUY))
    orders = [
        _command(frame, 1, "entry", side=opening),
        _command(frame, 1, "add", side=opening),
        _command(frame, 1, "exit", side=closing, reduce_only=True),
    ]
    result = _simulate_bars(frame, orders, backend, capital=capital, leverage=10.,
                            maintenance=.5, fee=.5)
    expected_fills = [("entry", 1., 100.), ("exit", 1., 100.)] if admitted else []
    assert [(row.order_id, row.qty, row.price) for row in result.fills] == expected_fills
    expected_fee = 100. if admitted else 0.
    assert result.fees.sum() == expected_fee
    assert result.equity.iloc[-1] == capital - expected_fee
    assert result.positions["Position_X"].iloc[-1] == 0.
    assert not result.liquidated
