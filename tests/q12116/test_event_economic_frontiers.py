"""Cash boundaries for V4 and V5 with decimal lots and independent opening clocks."""

from dataclasses import replace
from math import inf, nextafter

import pandas as pd
import pytest

from quantbt import OrderSide, QuantBTEndpoint
from tests.q12116.test_chronological_decimal_matching import (
    CALENDAR,
    OPENS,
    RUNTIMES,
    SYMBOL,
    order,
)


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
@pytest.mark.parametrize("cause", ("fee", "mark", "funding"))
def test_grid_margin_after_each_cash_change(runtime, side, cause):
    backend, clock = runtime
    entry = 10.0 if cause == "funding" else 100.0
    frame = pd.DataFrame(
        entry,
        index=CALENDAR + pd.Timedelta(hours=6),
        columns=["open", "high", "low", "close", "volume"],
    )
    opts = {}
    if cause == "funding":
        opts["funding_rate"] = pd.Series(
            [0.0, 0.0, side.sign / 32, 0.0, 0.0], index=CALENDAR + pd.Timedelta(hours=6)
        )
        equity = nextafter(3 / 32 + 3 / 128, inf)
        debit = 3 / 32
        mm = 1 / 128
    elif cause == "mark":
        frame.iloc[2:, :4] = 100.0 - side.sign * 10
        equity = nextafter(3 + (30 - side.sign * 3) / 64, inf)
        debit = 3.0
        mm = 1 / 64
    else:
        equity = 60 / 32
        debit = 30 / 32
        mm = 0.0
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(tuple(o + 21600 * 10**9 for o in OPENS), "OHLC"),
        input_mode="orders",
        backend=backend,
        profile="audit",
        initial_capital=equity,
        leverage=32.0,
        maintenance_ratio=mm,
        fee_rate=1 / 32 if cause == "fee" else 0.0,
        slippage_bps=0.0,
        use_funding=cause == "funding",
        qty_step=0.1,
        **opts,
    )

    command = replace(order("entry", side, 0.3), price=entry, timestamp=frame.index[1])
    out = ep.simulate(data=frame, order_commands=[command], symbols=[SYMBOL])
    assert len(out.fills) == 1 and not out.liquidated
    assert out.equity.iloc[-1] == equity - debit
    assert out.fees.sum() == (debit if cause == "fee" else 0.0)
    assert abs(out.funding.sum()) == (debit if cause == "funding" else 0.0)


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
@pytest.mark.parametrize("split", (False, True))
def test_closeout_with_decimal_lots_preserves_fees_on_unfilled_remainder(
    runtime, side, split
):
    from quantbt import AccountConfig, LiquidationCloseoutV1, LiquidationCloseoutV2
    from quantbt.core.candle_capacity import CandleFillCapacityV1

    backend, clock = runtime
    mark = 100.0 - 10 * side.sign
    frame = pd.DataFrame(
        100.0, index=CALENDAR, columns=["open", "high", "low", "close", "volume"]
    )
    frame.iloc[2:, :4] = mark
    qty = (0.1, 0.2) if split else (0.3,)
    capacity = (
        CandleFillCapacityV1(tuple((x,) for x in (0.0, 0.3, 0.1, 0.2, 1.0)))
        if split
        else None
    )
    closeout = LiquidationCloseoutV2 if split else LiquidationCloseoutV1
    account = AccountConfig(
        3.5 + 30 / 1024,
        leverage=32.0,
        maintenance_ratio=1 / 32,
        liquidation_execution=closeout(additional_fee_rate=1 / 512),
    )
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(OPENS, "OHLC", fill_capacity=capacity),
        input_mode="orders",
        backend=backend,
        profile="audit",
        account=account,
        fee_rate=1 / 1024,
        slippage_bps=0.0,
        use_funding=False,
        qty_step=0.1,
    )
    out = ep.simulate(
        data=frame, order_commands=[order("entry", side, 0.3)], symbols=[SYMBOL]
    )
    assert out.liquidated and out.liquidation_bar == (3 if split else 2)
    assert [round(abs(f.qty) * 10) for f in out.fills] == [
        3,
        *[round(q * 10) for q in qty],
    ]
    assert [f.price for f in out.fills] == [100.0, *[mark] * len(qty)]
    assert [f.fee for f in out.fills] == [
        30 / 1024,
        *[round(q * 10) * (10 - side.sign) * 3 / 1024 for q in qty],
    ]
    assert out.equity.iloc[-1] == 0.5 - (30 - side.sign * 3) * 3 / 1024
    assert out.positions.iloc[-1, 0] == 0.0
