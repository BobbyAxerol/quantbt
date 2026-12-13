"""Two strategies draw on one account. Resolve inventory at the actual fixing."""

from fractions import Fraction as F

import pandas as pd
import pytest

from quantbt import OrderCommand, OrderSide, OrderType

from .test_endpoint_target_equivalence import (
    V4,
    V5,
    FundingEventRates,
    Q,
    contract,
    market,
)


def account(backend, clock, side, capital, rate, reverse, close_move=0):
    idx, d = market(
        [100, 100, 100, 100 + side * 8 + close_move, 100 + side * 8 + close_move]
    )
    d["ETH"].loc[idx[3], ["open", "low" if close_move >= 0 else "high"]] = (
        100 + side * 8
    )
    d["BTC"] = market([96] * 5)[1]["ETH"]
    cmds = [
        OrderCommand(
            idx[i],
            symbol=symbol,
            order_id=owner,
            strategy_id=owner,
            order_type=OrderType.MARKET,
            side=OrderSide.BUY if sign == 1 else OrderSide.SELL,
            qty=q,
        )
        for i, symbol, owner, sign, q in [
            (1, "ETH", "a", side, 2),
            (3, "BTC", "b", -side, 1),
        ]
    ]
    return Q.event_driven_chronological(
        chronology=contract(clock, idx),
        input_mode="orders",
        backend=backend,
        profile="audit",
        initial_capital=float(capital),
        leverage=2.0,
        fee_rate=0.0,
        slippage_bps=0.0,
        use_funding=True,
        funding_rate=FundingEventRates(pd.Series(float(rate), index=idx[3:4])),
    ).simulate(
        data=d,
        symbols=["BTC", "ETH"] if reverse else ["ETH", "BTC"],
        order_commands=cmds,
    )


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("clock", (V4, V5))
@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("rate", (-1, 0, 1))
@pytest.mark.parametrize("edge", (-1, 0, 1))
def test_upl_and_paid_funding_finance_only_eligible_orders(
    backend, clock, side, rate, edge
):
    price = 100 + side * 8
    funding = F(rate * side, 32)
    required = price + 48
    opening = max(
        100, required - 16 + (2 * price * funding if clock is V5 else 0) + F(edge, 8)
    )
    eligible = opening + 16 - (2 * price * funding if clock is V5 else 0) >= required
    for reverse in [False, True]:
        out = account(backend, clock, side, opening, F(rate, 32), reverse)
        expected = [("a", 2 * side, 100)] + ([("b", -side, 96)] if eligible else [])
        assert [(f.order_id, f.signed_qty, f.price) for f in out.fills] == expected
        paid = funding * (2 * price - (96 if eligible and clock is V4 else 0))
        assert list(out.funding) == [0, 0, 0, paid, 0]
        assert list(out.equity) == [opening] * 3 + [opening + 16 - paid] * 2
        assert out.positions.iloc[-1, list(out.symbols).index("BTC")] == (
            -side if eligible else 0
        )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("move", [-6, 0, 9])
@pytest.mark.parametrize("capital", [139, 140, 141])
def test_a_later_mark_cannot_fund_an_open_on_a_second_symbol(backend, move, capital):
    out = account(backend, V4, 1, capital, 0, False, move)
    assert [f.order_id for f in out.fills] == ["a"] + (["b"] if capital >= 140 else [])
    assert out.equity.iloc[-1] == capital + 16 + 2 * move
