"""OCO cancellation and available lots depend on the actual replacement fill."""

import pytest
from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from .test_r3_b_chronology import _market, _command, _run, _commands


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("budget", [0, 1, 2, 3, 4])
@pytest.mark.parametrize("profit", [True, False])
def test_atomic_replacement_contends_with_an_unrelated_ioc(
    version, backend, sign, budget, profit
):
    px = 100 + sign * (12 if profit else -10)
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, px, px)])
    opening, closing = (
        (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    )
    common = dict(side=closing, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=opening, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=100 + sign * 10, **common),
        _command(
            data,
            1,
            "sl",
            kind=OrderType.STOP_MARKET,
            trigger_price=100 - sign * 5,
            **common,
        ),
        _command(
            data,
            2,
            "new",
            action=OrderAction.REPLACE,
            target_order_id="tp",
            tif=TimeInForce.FOK,
            **common,
        ),
        _command(
            data,
            2,
            "other",
            side=closing,
            qty=1.0,
            reduce_only=True,
            tif=TimeInForce.IOC,
        ),
    ]
    out = _run(
        data, orders, version, backend, capacity=(0, 3, budget, 3, 3), fee=1 / 128
    )
    expected = [("entry", 3, 100)]
    if budget >= 3:
        expected.append(("new", 3, 100))
    else:
        if budget:
            expected.append(("other", 1, 100))
        expected.append(("tp" if profit else "sl", 3 - int(budget > 0), px))
    assert [(row.order_id, row.qty, row.price) for row in out.fills] == expected
    assert out.positions.iloc[-1, 0] == 0
    fee = sum(q * p for _, q, p in expected) / 128
    pnl = sign * sum(q * (p - 100) for _, q, p in expected[1:])
    assert out.fees.sum() == fee
    assert out.equity.iloc[-1] == 1000 + pnl - fee
    audit = _commands(out)
    assert not audit["working_qty"].any()
    assert audit.loc["new", "fill_qty"] == (3 if budget >= 3 else 0)
