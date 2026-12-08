from __future__ import annotations

import pandas as pd
import pytest

from quantbt import NativeEventBackend, NativeEventConfig
from quantbt.core.event import (
    ORDER_STATUS_CANCELED,
    ORDER_STATUS_REJECTED,
    REJECT_INSUFFICIENT_MARGIN,
)
from quantbt.core.orders import OrderIntent
from quantbt.core.schema import AccountConfig, ExecutionConfig, OrderSide, OrderType, TimeInForce


def _backend(initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, slippage_bps=0.0):
    return NativeEventBackend(
        NativeEventConfig(
            account=AccountConfig(initial_capital=initial_capital, leverage=leverage),
            execution=ExecutionConfig(slippage_bps=slippage_bps),
            fee_rate=fee_rate,
            use_funding=False,
        )
    )


def _bars():
    idx = pd.date_range("2024-01-01", periods=4, freq="1D", tz="UTC")
    close = pd.Series([100.0, 100.0, 110.0, 120.0], index=idx)
    high = pd.Series([100.0, 101.0, 112.0, 121.0], index=idx)
    low = pd.Series([100.0, 99.0, 94.0, 119.0], index=idx)
    return idx, close, high, low


def test_native_event_market_order_fills_at_close_and_marks_to_market():
    idx, close, high, low = _bars()
    orders = [
        OrderIntent(
            timestamp=idx[1],
            symbol="BTC",
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            qty=10.0,
            tif=TimeInForce.IOC,
        )
    ]

    result = _backend().run_orders(
        datetime_index=idx,
        orders=orders,
        closes={"BTC": close},
        highs={"BTC": high},
        lows={"BTC": low},
    )

    assert len(result.fills) == 1
    assert result.fills[0].price == 100.0
    assert result.positions["Position_BTC"].iloc[1] == 10.0
    assert result.equity.iloc[2] == 10_100.0


def test_native_event_limit_order_fills_at_touch_price():
    idx, close, high, low = _bars()
    orders = [
        OrderIntent(
            timestamp=idx[1],
            symbol="BTC",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            qty=10.0,
            price=99.0,
            tif=TimeInForce.GTC,
        )
    ]

    result = _backend().run_orders(
        datetime_index=idx,
        orders=orders,
        closes={"BTC": close},
        highs={"BTC": high},
        lows={"BTC": low},
    )

    assert len(result.fills) == 1
    assert result.fills[0].timestamp == idx[1]
    assert result.fills[0].price == 99.0
    assert result.equity.iloc[1] == 10_010.0
    assert result.equity.iloc[2] == 10_110.0


def test_native_event_gtc_limit_waits_until_future_touch():
    idx, close, high, low = _bars()
    orders = [
        OrderIntent(
            timestamp=idx[1],
            symbol="BTC",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            qty=10.0,
            price=95.0,
            tif=TimeInForce.GTC,
        )
    ]

    result = _backend().run_orders(
        datetime_index=idx,
        orders=orders,
        closes={"BTC": close},
        highs={"BTC": high},
        lows={"BTC": low},
    )

    assert len(result.fills) == 1
    assert result.fills[0].timestamp == idx[2]
    assert result.fills[0].price == 95.0
    assert result.positions["Position_BTC"].iloc[1] == 0.0
    assert result.positions["Position_BTC"].iloc[2] == 10.0


def test_legacy_reduce_only_fok_leaves_all_lots_for_the_following_ioc():
    idx, close, high, low = _bars()
    orders = [
        OrderIntent(idx[1], "BTC", OrderSide.BUY, OrderType.MARKET, 2., tif=TimeInForce.IOC),
        OrderIntent(idx[2], "BTC", OrderSide.SELL, OrderType.MARKET, 3.,
                    tif=TimeInForce.FOK, reduce_only=True, order_id="fok"),
        OrderIntent(idx[2], "BTC", OrderSide.SELL, OrderType.MARKET, 3.,
                    tif=TimeInForce.IOC, reduce_only=True, order_id="ioc"),
    ]
    result = _backend(fee_rate=.01).run_orders(idx, orders, {"BTC": close}, {"BTC": high}, {"BTC": low})
    assert result.metadata["order_report"]["status"].iloc[1] == ORDER_STATUS_CANCELED
    assert [(fill.order_id, fill.signed_qty) for fill in result.fills] == [(None, 2.), ("ioc", -2.)]
    assert result.fees.tolist() == [0., 2., 2.2, 0.]
    assert result.positions.iloc[-1, 0] == 0.
    assert result.equity.iloc[-1] == pytest.approx(10015.8)


def test_legacy_gtd_requires_the_typed_lifecycle_expiry():
    idx, close, high, low = _bars()
    order = OrderIntent(idx[1], "BTC", OrderSide.BUY, OrderType.LIMIT, 1.,
                        price=95., tif=TimeInForce.GTD)
    with pytest.raises(NotImplementedError, match="explicit expiry clock"):
        _backend().run_orders(idx, [order], {"BTC": close}, {"BTC": high}, {"BTC": low})


@pytest.mark.parametrize("missing_row", (False, True))
@pytest.mark.parametrize("prepared", (False, True))
def test_legacy_matching_requires_an_observed_close_for_all_time_in_force(missing_row, prepared):
    idx, close, high, low = _bars()
    close = close.mask(close.index == idx[2])
    if missing_row:
        close = close.dropna()
    backend = _backend(fee_rate=.01)
    orders = [
        OrderIntent(idx[2], "BTC", OrderSide.BUY, OrderType.MARKET, 1.,
                    tif=TimeInForce.IOC, order_id="market"),
        *(
            OrderIntent(idx[2], "BTC", OrderSide.BUY, OrderType.LIMIT, 1., price=120.,
                        tif=tif, order_id=tif.value)
            for tif in (TimeInForce.GTC, TimeInForce.IOC, TimeInForce.FOK)
        ),
    ]
    market = backend.prepare_market_arrays(idx, {"BTC": close}, {"BTC": high}, {"BTC": low}) if prepared else None
    result = backend.run_orders(idx, orders, {"BTC": close}, {"BTC": high}, {"BTC": low}, market_arrays=market)

    assert [(fill.order_id, fill.timestamp, fill.price) for fill in result.fills] == [
        (TimeInForce.GTC.value, idx[3], 120.),
    ]
    assert result.positions.iloc[:, 0].tolist() == [0., 0., 0., 1.]
    assert result.diagnostics["canceled_orders"].tolist() == [0, 0, 3, 0]
    assert result.fees.tolist() == [0., 0., 0., 1.2]
    assert result.equity.iloc[-1] == pytest.approx(9998.8)


def test_legacy_missing_close_wick_cannot_liquidate_carried_positions():
    idx, close, high, low = _bars()
    order = OrderIntent(idx[1], "BTC", OrderSide.BUY, OrderType.MARKET, 2., tif=TimeInForce.IOC)
    low.loc[idx[2]] = 1.
    close.loc[idx[2]] = float("nan")
    result = _backend(initial_capital=100.).run_orders(idx, [order], {"BTC": close}, {"BTC": high}, {"BTC": low})

    assert result.positions.iloc[:, 0].tolist() == [0., 2., 2., 2.]
    assert result.equity.tolist() == [100., 100., 100., 140.]


@pytest.mark.parametrize(("side", "limit", "range_price"), (
    (OrderSide.SELL, 108., 110.),
    (OrderSide.BUY, 92., 90.),
))
def test_prepared_market_does_not_repeat_an_earlier_wick(side, limit, range_price):
    idx, close, _, _ = _bars()
    close = pd.Series(100., index=idx)
    sparse_range = pd.Series([100., range_price, range_price], index=idx[[0, 1, 3]])
    closes = {"BTC": close}
    highs = {"BTC": sparse_range} if side is OrderSide.SELL else closes
    lows = {"BTC": sparse_range} if side is OrderSide.BUY else closes
    backend = _backend(initial_capital=1000.)
    orders = [
        OrderIntent(idx[2], "BTC", side, OrderType.LIMIT, 1., price=limit, tif=tif, order_id=tif.value)
        for tif in (TimeInForce.IOC, TimeInForce.FOK, TimeInForce.GTC)
    ]
    market = backend.prepare_market_arrays(idx, closes, highs, lows)
    for prepared in (None, market):
        result = backend.run_orders(idx, orders, closes, highs, lows, market_arrays=prepared)
        assert [(fill.order_id, fill.timestamp, fill.price) for fill in result.fills] == [
            (TimeInForce.GTC.value, idx[3], limit),
        ]
        assert result.diagnostics["canceled_orders"].tolist() == [0, 0, 2, 0]
        assert result.equity.tolist() == [1000., 1000., 1000., 1008.]


def test_native_event_ioc_limit_cancels_when_not_touched():
    idx, close, high, low = _bars()
    orders = [
        OrderIntent(
            timestamp=idx[1],
            symbol="BTC",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            qty=10.0,
            price=95.0,
            tif=TimeInForce.IOC,
        )
    ]

    result = _backend().run_orders(
        datetime_index=idx,
        orders=orders,
        closes={"BTC": close},
        highs={"BTC": high},
        lows={"BTC": low},
    )
    order_report = result.metadata["order_report"]

    assert len(result.fills) == 0
    assert order_report["status"].iloc[0] == ORDER_STATUS_CANCELED
    assert result.diagnostics["canceled_orders"].iloc[1] == 1


def test_native_event_rejects_order_above_buying_power():
    idx, close, high, low = _bars()
    orders = [
        OrderIntent(
            timestamp=idx[1],
            symbol="BTC",
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            qty=500.0,
            tif=TimeInForce.IOC,
        )
    ]

    result = _backend(leverage=1.0).run_orders(
        datetime_index=idx,
        orders=orders,
        closes={"BTC": close},
        highs={"BTC": high},
        lows={"BTC": low},
    )
    order_report = result.metadata["order_report"]

    assert len(result.fills) == 0
    assert order_report["status"].iloc[0] == ORDER_STATUS_REJECTED
    assert order_report["reject_code"].iloc[0] == REJECT_INSUFFICIENT_MARGIN
    assert result.positions["Position_BTC"].iloc[1] == 0.0
