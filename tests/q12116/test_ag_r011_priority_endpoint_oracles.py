"""AG-R011: Hand-computed financial ledger oracles for orders, portfolio, options, and two-alpha alpha_portfolio.

Every assertion compares the executed endpoint result against independent arithmetic
(fills, prices, fees, realized/unrealized PnL, and terminal equity/NAV).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    OptionPackageIntent,
    OptionPackageLeg,
    OrderIntent,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from tests.options.conftest import option_phase3_chain, option_phase3_registry  # noqa: F401
from tests.test_mac_p11_joint import (
    A_ENTRY,
    A_OPEN,
    B_CLOSE,
    B_ENTRY,
    B_EXIT,
    B_OPEN,
    _assert_economics,
    _run as _run_two_alpha,
)


def _bars(prices: dict[str, list[float]]) -> dict[str, pd.DataFrame]:
    n = len(next(iter(prices.values())))
    idx = pd.date_range("2026-01-01", periods=n, freq="1D", tz="UTC")
    out = {}
    for sym, closes in prices.items():
        c = np.asarray(closes, dtype=float)
        out[sym] = pd.DataFrame(
            {"open": c, "high": c + 1.0, "low": c - 1.0, "close": c, "volume": 1_000.0},
            index=idx,
        )
    return out


def test_ag_r011_orders_hand_computed_roundtrip_ledger():
    # event_v1 (src/quantbt/core/event.py:196 `for i in range(1, n_bars):`) treats bar 0 as
    # the non-executable initial snapshot.
    # Bar 1: close=100, low=99 -> limit buy 1 BTC @ 99 fills at 99 (fee 99*0.001=0.099),
    #        marked at close 100 -> equity = 10,000 + (100 - 99) - 0.099 = 10,000.901.
    # Bar 2: close=102 -> equity = 10,002.901.
    # Bar 3: close=104, high=105 -> limit sell 1 BTC @ 105 fills at 105 (fee 105*0.001=0.105),
    #        gross PnL = 105 - 99 = +6.0; total fees = 0.204; equity = 10,005.796.
    df = _bars({"BTC": [100.0, 100.0, 102.0, 104.0, 104.0]})["BTC"]
    idx = df.index
    buy = OrderIntent(
        timestamp=idx[1],
        symbol="BTC",
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        qty=1.0,
        price=99.0,
        tif=TimeInForce.GTC,
    )
    sell = OrderIntent(
        timestamp=idx[3],
        symbol="BTC",
        side=OrderSide.SELL,
        order_type=OrderType.LIMIT,
        qty=1.0,
        price=105.0,
        tif=TimeInForce.GTC,
    )
    ep = QuantBTEndpoint.orders(
        initial_capital=10_000.0,
        leverage=10.0,
        fee_rate=0.001,
        slippage_bps=0.0,
        use_funding=False,
    )
    res = ep.simulate(data=df, orders=[buy, sell], symbols=["BTC"])
    assert [(f.price, f.signed_qty) for f in res.fills] == [(99.0, 1.0), (105.0, -1.0)]
    assert [f.fee for f in res.fills] == pytest.approx([0.099, 0.105], abs=1e-9)
    assert float(res.fees.sum()) == pytest.approx(0.204, abs=1e-9)
    assert res.positions["Position_BTC"].tolist() == [0.0, 1.0, 1.0, 0.0, 0.0]
    assert res.equity.tolist() == pytest.approx(
        [10_000.0, 10_000.901, 10_002.901, 10_005.796, 10_005.796], abs=1e-6
    )


def test_ag_r011_portfolio_two_symbol_hand_computed_ledger():
    # alloc_per_trade=1000, fee_rate=0.001 one-way, zero slippage/funding:
    #   Day 1: open +10 BTC @ 100 (fee 1.0) and -20 ETH @ 50 (fee 1.0) -> equity 9,998.0
    #   Day 2: BTC 100->110 (+100), ETH 50->45 (+100) -> equity 10,198.0
    #   Day 3: close 10 BTC @ 110 (fee 1.1) and -20 ETH @ 45 (fee 0.9) -> fee 2.0 -> equity 10,196.0
    data = _bars({"BTC": [100.0, 100.0, 110.0, 110.0, 110.0], "ETH": [50.0, 50.0, 45.0, 45.0, 45.0]})
    idx = data["BTC"].index
    sig = pd.DataFrame(
        {"BTC": [0.0, 1.0, 1.0, 0.0, 0.0], "ETH": [0.0, -1.0, -1.0, 0.0, 0.0]},
        index=idx,
    )
    ep = QuantBTEndpoint.portfolio(
        initial_capital=10_000.0,
        alloc_per_trade=1_000.0,
        leverage=10.0,
        fee_rate=0.001,
        slippage_bps=0.0,
        use_funding=False,
    )
    res = ep.backtest(data=data, positions=sig, symbols=["BTC", "ETH"])
    assert res.positions["Position_BTC"].tolist() == [0.0, 10.0, 10.0, 0.0, 0.0]
    assert res.positions["Position_ETH"].tolist() == [0.0, -20.0, -20.0, 0.0, 0.0]
    assert res.fees.tolist() == pytest.approx([0.0, 2.0, 0.0, 2.0, 0.0], abs=1e-9)
    assert res.equity.tolist() == pytest.approx([10_000.0, 9_998.0, 10_198.0, 10_196.0, 10_196.0], abs=1e-6)


def test_ag_r011_options_hand_computed_fill_fee_and_nav(option_phase3_chain, option_phase3_registry):
    # Buy 1.0 Deribit inverse call @ ask 0.021 BTC, mark 0.0205 BTC, BTC=100,000 USD, fee_rate=0.0001:
    #   fee_btc = 0.021 * 0.0001 = 0.0000021 BTC -> fee_usd = 0.21 USD
    #   spread MtM = (0.0205 - 0.021) * 100,000 = -50.0 USD
    #   terminal equity = 20,000 - 50.0 - 0.21 = 19,949.79 USD
    t0 = int(option_phase3_chain["timestamp_ns"].min())
    inst_id = "BTC-01FEB26-100000-C.DERIBIT"
    package = OptionPackageIntent(
        timestamp_ns=t0,
        package_id="ag-r011-long-call",
        legs=(OptionPackageLeg(instrument_id=inst_id, side=OrderSide.BUY, ratio=1.0),),
        quantity=1.0,
    )
    ep = QuantBTEndpoint.options(
        initial_capital=20_000.0,
        reporting_currency="USD",
        initial_balances={"USD": 20_000.0},
        conversion_rates={"BTC": 100_000.0},
        fee_rate=0.0001,
    )
    res = ep.backtest(chain=option_phase3_chain, instruments=option_phase3_registry, packages=[package])
    fills = res.fills_report
    assert len(fills) == 1
    assert float(fills["price"].iloc[0]) == pytest.approx(0.021, abs=1e-12)
    assert float(fills["applied_fee"].iloc[0]) == pytest.approx(0.0000021, abs=1e-12)
    assert float(fills["fee_reporting_value"].iloc[0]) == pytest.approx(0.21, abs=1e-9)
    cash = res.metadata["cash_report"]
    assert float(cash["BTC"].iloc[-1]) == pytest.approx(-0.0210021, abs=1e-12)
    assert float(cash["USD"].iloc[-1]) == pytest.approx(20_000.0, abs=1e-9)
    assert res.equity.tolist() == pytest.approx([19_949.79, 19_949.79], abs=1e-6)


def test_ag_r011_alpha_portfolio_two_alpha_financial_ledger():
    # Real two-alpha shared-wallet financial execution (NOT release-policy metadata):
    #   alpha a: long 2 lots sym 0 @ 100, marked 110 -> unrealized +20, fee 0, funded claim 400
    #   alpha b: short 1 lot sym 1 @ 100, cover @ 90 -> realized +10, fee 0, funded claim 300
    #   treasury 300 -> NAV = 400 + 300 + 300 + 20 + 10 = 1030, residual = 0.
    result, actors = _run_two_alpha(exit_price=90)
    _assert_economics(result, 90)
    assert actors["a"].submitted == [(A_OPEN, A_ENTRY)]
    assert actors["b"].submitted == [(B_OPEN, B_ENTRY), (B_CLOSE, B_EXIT)]
    assert result.native_result.nav == 1030
    assert result.signed_attribution_residual == 0
