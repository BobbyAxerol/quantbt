"""Intervening stop execution distinguishes paths with the same buy VWAP."""

from fractions import Fraction

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderIntent,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("direction", [1, -1])
@pytest.mark.parametrize("excursion", [0, 1, 2, 5])
def test_protected_entry_before_scale_in(clock, backend, path, direction, excursion):
    idx = pd.date_range("2024-01-01", periods=6, freq="D", tz="UTC")
    opens = tuple(int((t - pd.Timedelta(hours=12)).value) for t in idx)
    prices = [
        100.0,
        100.0,
        100.0,
        100.0 + direction * 4,
        100.0 + direction * 6,
        100.0 + direction * 6,
    ]
    frame = pd.DataFrame(
        {k: prices for k in ("open", "high", "low", "close")}, index=idx
    )
    frame["volume"] = 100.0
    frame.loc[idx[2], "low" if direction == 1 else "high"] = (
        100.0 - direction * excursion
    )
    buy, sell = OrderSide.BUY, OrderSide.SELL
    entry, exit_side = (buy, sell) if direction == 1 else (sell, buy)
    level = 100.0 - direction * 2
    orders = [
        OrderIntent(idx[1], "X", entry, OrderType.MARKET, 1.0, order_id="first"),
        OrderIntent(
            idx[1],
            "X",
            exit_side,
            OrderType.STOP_MARKET,
            1.0,
            trigger_price=level,
            reduce_only=True,
            order_id="stop",
        ),
        OrderIntent(idx[3], "X", entry, OrderType.MARKET, 1.0, order_id="second"),
        OrderIntent(
            idx[4],
            "X",
            exit_side,
            OrderType.MARKET,
            1.0,
            reduce_only=True,
            order_id="exit",
        ),
    ]
    result = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(opens, path),
        input_mode="orders",
        backend=backend,
        profile="audit",
        initial_capital=1000.0,
        fee_rate=0.001,
        slippage_bps=0.0,
    ).simulate(data={"X": frame}, orders=orders)
    observed = [(idx.get_loc(f.timestamp), f.signed_qty, f.price) for f in result.fills]
    hit = excursion >= 2
    expected = [(1, direction, 100.0)]
    if hit:
        expected.append((2, -direction, level))
    expected += [(3, direction, prices[3]), (4, -direction, prices[4])]
    assert observed == expected
    assert result.positions.iloc[-1, 0] == (0 if hit else direction)
    fees = sum(Fraction(int(px), 1000) for _, _, px in expected)
    assert result.fees.sum() == pytest.approx(float(fees), abs=1e-13, rel=0)
    assert result.equity.iloc[-1] == pytest.approx(
        float(1000 + (0 if hit else 8) - fees), abs=1e-11, rel=0
    )
