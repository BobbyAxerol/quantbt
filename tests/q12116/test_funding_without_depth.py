"""A funding breach latches even if the forced order must wait for a book."""

import pandas as pd
import pytest
from quantbt import (
    AccountConfig,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    LiquidationCloseoutV2,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from quantbt.core.accounting_contracts import build_native_accounting_audit
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.funding_clock import FundingEventRates
from .test_gap_stop_competition import candle
from .test_r3_b_chronology import FLAT, _command, _market


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("buffer", [-1, 0, 1])
@pytest.mark.parametrize("depth", [0, 3, 10])
def test_funding_breach_while_armed_stop_has_no_liquidity(
    backend, clock, side, buffer, depth
):
    frame = _market(
        FLAT, FLAT, candle(side, -20), candle(side, 1), candle(side, 5), candle(side, 2)
    )
    mark = 100 - side * 20
    price = 100 + side * 5
    final = 100 + side * 2
    first = mark * 10 / 64
    second = price * (10 - depth) / 128
    # At the first fixing equity before funding exceeds MM in all three cases.
    cash = 200 + mark + 1000 / 256 + first + buffer
    rates = FundingEventRates(
        pd.Series([side / 64, side / 128], index=frame.index[[2, 4]])
    )
    cap = CandleFillCapacityV1(tuple((float(q),) for q in (0, 10, 0, 0, depth, 10)))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(
            tuple((frame.index - pd.Timedelta(hours=4)).asi8.tolist()),
            "OHLC",
            fill_capacity=cap,
        ),
        input_mode="orders",
        profile="audit",
        backend=backend,
        account=AccountConfig(
            cash,
            leverage=8.0,
            maintenance_ratio=0.1,
            liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=1 / 128),
        ),
        fee_rate=1 / 256,
        slippage_bps=0.0,
        use_funding=True,
        funding_rate=rates,
        qty_step=1.0,
    )
    enter, leave = (
        (OrderSide.BUY, OrderSide.SELL)
        if side == 1
        else (OrderSide.SELL, OrderSide.BUY)
    )
    orders = [
        _command(frame, 1, "entry", side=enter, qty=10),
        _command(
            frame,
            1,
            "sl",
            side=leave,
            qty=10,
            reduce_only=True,
            kind=OrderType.STOP_MARKET,
            trigger_price=100 - side * 5,
        ),
    ]
    result = ep.simulate(data=frame, symbols=["X"], order_commands=orders)
    breach = buffer <= 0
    assert result.liquidated == breach
    assert result.positions.iloc[:, 0].tolist() == [
        0,
        side * 10,
        side * 10,
        side * 10,
        side * (10 - depth),
        0,
    ]
    expected = [(side * 10, 100)]
    if depth:
        expected.append((-side * depth, price))
    if depth < 10:
        expected.append((-side * (10 - depth), final))
    assert [(f.signed_qty, f.price) for f in result.fills] == expected
    fees = (1000 + (3 if breach else 1) * (depth * price + (10 - depth) * final)) / 256
    assert result.fees.sum() == fees
    assert result.funding.sum() == first + second
    assert result.equity.iloc[2] == mark + buffer
    assert (
        result.equity.iloc[-1]
        == cash + 5 * depth + 2 * (10 - depth) - fees - first - second
    )
    assert build_native_accounting_audit(result).invariants["passed"]
