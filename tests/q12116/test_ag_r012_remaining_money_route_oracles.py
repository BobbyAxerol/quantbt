"""AG-R012: Hand-computed WIN and LOSS financial oracles (non-zero fees) for remaining money routes.

Routes covered (6 passing routes; dca_ladder stopped RED and logged in
K/logs/ag-r012-dca-ladder-red.log due to silent fee_rate/slippage_bps omission
in endpoint.py:_uses_pct_equity_costs):
  - pct_equity
  - signal_notional
  - arbitrage (StatArbPairSpec two-leg, ratio=(+1, -1), gross_notional=300)
  - native_event_dca_grid (cancel_pending_on_exit_v1, ChronologicalOHLCV1)
  - native_event_bracket_orders (ChronologicalOHLCV1)
  - metrics / full_report (hand-written equity curve + real signal_notional roundtrip)

All expected values are derived by hand arithmetic before execution.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ArbitrageLeg,
    ArbExecutionPolicy,
    BacktestResult,
    BracketOrderSpec,
    ChronologicalOHLCV1,
    DcaGridSpec,
    HedgePolicy,
    HedgePolicyKind,
    OrderSide,
    OrderType,
    PackageExecutionKind,
    QuantBTEndpoint,
    SizingPolicy,
    SizingPolicyKind,
    StatArbPairSpec,
    TimeInForce,
)
from quantbt.metrics import full_report, max_drawdown, total_return


def _ohlcv(rows: list[tuple[float, float, float, float]], freq: str = "1D") -> pd.DataFrame:
    idx = pd.date_range("2026-01-01", periods=len(rows), freq=freq, tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx).assign(volume=1_000.0)


def _flat_ohlcv(closes: list[float], freq: str = "1D") -> pd.DataFrame:
    return _ohlcv([(c, c, c, c) for c in closes], freq=freq)


def _chrono_clock(idx: pd.DatetimeIndex, step_ns: int) -> ChronologicalOHLCV1:
    idx_ns = idx.as_unit("ns")
    return ChronologicalOHLCV1(tuple(int(v) - step_ns for v in idx_ns.asi8), "OHLC")


# ---------------------------------------------------------------------------
# 1. pct_equity (alloc_per_trade=0.5, initial=10,000, fee_rate=0.001 one-way)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("end_price,expected_equity", [
    # WIN: bar 1 buy 50 @ 100 (fee 5.0) -> 9,995; bar 2 -> 120 (+1,000) -> 10,995;
    #      bar 3 sell 50 @ 120 (fee 6.0) -> 10,989. Total fees = 11.0.
    (120.0, [10_000.0, 9_995.0, 10_995.0, 10_989.0]),
    # LOSS: bar 1 buy 50 @ 100 (fee 5.0) -> 9,995; bar 2 -> 80 (-1,000) -> 8,995;
    #       bar 3 sell 50 @ 80 (fee 4.0) -> 8,991. Total fees = 9.0.
    (80.0, [10_000.0, 9_995.0, 8_995.0, 8_991.0]),
])
def test_ag_r012_pct_equity_win_and_loss(end_price, expected_equity):
    df = _flat_ohlcv([100.0, 100.0, end_price, end_price])
    sig = pd.Series([0.0, 1.0, 1.0, 0.0], index=df.index)
    ep = QuantBTEndpoint.pct_equity(
        initial_capital=10_000.0,
        alloc_per_trade=0.5,
        leverage=1.0,
        fee_rate=0.001,
        slippage_bps=0.0,
        use_funding=False,
    )
    res = ep.backtest(data=df, signal=sig)
    assert res.positions.iloc[:, 0].tolist() == pytest.approx([0.0, 50.0, 50.0, 0.0], abs=1e-9)
    assert res.metadata["fee_oneway"] == pytest.approx(0.001, abs=1e-12)
    assert res.metadata["slippage"] == pytest.approx(0.0, abs=1e-12)
    assert res.equity.tolist() == pytest.approx(expected_equity, abs=1e-6)


# ---------------------------------------------------------------------------
# 2. signal_notional (alloc_per_trade=1,000, initial=10,000, fee_rate=0.001)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("end_price,expected_fees,expected_equity", [
    # WIN: bar 1 buy 10 @ 100 (fee 1.0) -> 9,999; bar 2 -> 110 (+100) -> 10,099;
    #      bar 3 sell 10 @ 110 (fee 1.1) -> 10,097.9. Total fees = 2.1.
    (110.0, [0.0, 1.0, 0.0, 1.1], [10_000.0, 9_999.0, 10_099.0, 10_097.9]),
    # LOSS: bar 1 buy 10 @ 100 (fee 1.0) -> 9,999; bar 2 -> 90 (-100) -> 9,899;
    #       bar 3 sell 10 @ 90 (fee 0.9) -> 9,898.1. Total fees = 1.9.
    (90.0, [0.0, 1.0, 0.0, 0.9], [10_000.0, 9_999.0, 9_899.0, 9_898.1]),
])
def test_ag_r012_signal_notional_win_and_loss(end_price, expected_fees, expected_equity):
    df = _flat_ohlcv([100.0, 100.0, end_price, end_price])
    sig = pd.Series([0.0, 1.0, 1.0, 0.0], index=df.index)
    ep = QuantBTEndpoint.signal_notional(
        initial_capital=10_000.0,
        alloc_per_trade=1_000.0,
        leverage=1.0,
        fee_rate=0.001,
        slippage_bps=0.0,
        use_funding=False,
    )
    res = ep.backtest(data=df, signal=sig)
    assert res.positions.iloc[:, 0].tolist() == pytest.approx([0.0, 10.0, 10.0, 0.0], abs=1e-9)
    assert res.fees.tolist() == pytest.approx(expected_fees, abs=1e-9)
    assert res.equity.tolist() == pytest.approx(expected_equity, abs=1e-6)


# ---------------------------------------------------------------------------
# 3. arbitrage (two-leg StatArbPairSpec, gross=300, ratio=(+1, -1), fee=0.001)
#    Per basket.py:_compute_entry_units: gross_unit_notional = 100+50 = 150,
#    basket_units = 300/150 = 2.0 -> A=+2.0 @ 100, B=-2.0 @ 50, entry fee 0.3.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("a_end,b_end,exit_fee,expected_equity", [
    # WIN: A 100->110 (+20), B 50->45 (+10) -> gross +30, exit notional 220+90=310,
    #      exit fee 0.31 -> bar 1: 9,999.7; bar 2: 10,029.7; bar 3: 10,029.39.
    (110.0, 45.0, 0.31, [10_000.0, 9_999.7, 10_029.7, 10_029.39]),
    # LOSS: A 100->90 (-20), B 50->55 (-10) -> gross -30, exit notional 180+110=290,
    #       exit fee 0.29 -> bar 1: 9,999.7; bar 2: 9,969.7; bar 3: 9,969.41.
    (90.0, 55.0, 0.29, [10_000.0, 9_999.7, 9_969.7, 9_969.41]),
])
def test_ag_r012_arbitrage_stat_arb_win_and_loss(a_end, b_end, exit_fee, expected_equity):
    data = {
        "A": _flat_ohlcv([100.0, 100.0, a_end, a_end]),
        "B": _flat_ohlcv([50.0, 50.0, b_end, b_end]),
    }
    sig = pd.Series([0.0, 1.0, 1.0, 0.0], index=data["A"].index)
    spec = StatArbPairSpec(
        arb_id="ag-r012-stat-arb",
        legs=(ArbitrageLeg(symbol="A", ratio=1.0), ArbitrageLeg(symbol="B", ratio=-1.0)),
        hedge_policy=HedgePolicy(kind=HedgePolicyKind.BETA_NEUTRAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(kind=SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=300.0),
        execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind.BEST_EFFORT),
    )
    ep = QuantBTEndpoint.arbitrage(
        arb_type="stat_arb_pair",
        spec=spec,
        backend="native_event",
        account=AccountConfig(initial_capital=10_000.0, leverage=2.0),
        fee_rate=0.001,
        slippage_bps=0.0,
        use_funding=False,
    )
    res = ep.simulate(data=data, signal=sig)
    assert res.positions["Position_A"].tolist() == pytest.approx([0.0, 2.0, 2.0, 0.0], abs=1e-9)
    assert res.positions["Position_B"].tolist() == pytest.approx([0.0, -2.0, -2.0, 0.0], abs=1e-9)
    assert res.fees.tolist() == pytest.approx([0.0, 0.3, 0.0, exit_fee], abs=1e-9)
    assert res.equity.tolist() == pytest.approx(expected_equity, abs=1e-6)


# ---------------------------------------------------------------------------
# 4. native_event_dca_grid (cancel_pending_on_exit_v1, ChronologicalOHLCV1)
#    Base market buy 1.0 @ 100; safety limit buy 1.0 @ 99; TP 103; SL 95; fee 0.001.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("native_backend", ("python", "rust"))
def test_ag_r012_native_event_dca_grid_win(native_backend):
    # WIN: bar 1 base buy 1.0 @ 100 (fee 0.100).
    #      bar 2 OHLC (100, 104, 100, 103) -> TP fills 1.0 @ 103 (fee 0.103), safety canceled.
    #      Gross PnL = +3.0, fees = 0.203, terminal equity = 10,002.797.
    rows = [
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 104.0, 100.0, 103.0),
        (103.0, 103.0, 103.0, 103.0),
    ]
    df = _ohlcv(rows, freq="15min")
    clock = _chrono_clock(df.index, 900_000_000_000)
    spec = DcaGridSpec(
        symbol="BTC",
        entry_timestamp=df.index[1],
        side=OrderSide.BUY,
        package_id="AG-R012-DCA-WIN",
        base_qty=1.0,
        safety_order_count=1,
        safety_qty=1.0,
        step_pct=0.01,
        entry_price=100.0,
        take_profit_price=103.0,
        stop_loss_price=95.0,
        cycle_policy="cancel_pending_on_exit_v1",
    )
    ep = QuantBTEndpoint.native_event_dca_grid(
        spec=spec,
        execution_contract=clock,
        native_backend=native_backend,
        account=AccountConfig(initial_capital=10_000.0, leverage=2.0),
        fee_rate=0.001,
        slippage_bps=0.0,
        use_funding=False,
    )
    res = ep.simulate(data=df)
    assert [(f.price, f.signed_qty) for f in res.fills] == [(100.0, 1.0), (103.0, -1.0)]
    assert float(res.fees.sum()) == pytest.approx(0.203, abs=1e-9)
    assert float(res.equity.iloc[-1]) == pytest.approx(10_002.797, abs=1e-6)


@pytest.mark.parametrize("native_backend", ("python", "rust"))
def test_ag_r012_native_event_dca_grid_loss(native_backend):
    # LOSS: bar 1 base buy 1.0 @ 100 (fee 0.100).
    #       bar 2 OHLC (100, 100, 98.5, 99) -> safety fills 1.0 @ 99 (fee 0.099).
    #       bar 3 OHLC (99, 99, 94, 95) -> SL fills 2.0 @ 95 (fee 0.190).
    #       Gross PnL = (95-100) + (95-99) = -9.0, fees = 0.389, terminal equity = 9,990.611.
    rows = [
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 100.0, 98.5, 99.0),
        (99.0, 99.0, 94.0, 95.0),
    ]
    df = _ohlcv(rows, freq="15min")
    clock = _chrono_clock(df.index, 900_000_000_000)
    spec = DcaGridSpec(
        symbol="BTC",
        entry_timestamp=df.index[1],
        side=OrderSide.BUY,
        package_id="AG-R012-DCA-LOSS",
        base_qty=1.0,
        safety_order_count=1,
        safety_qty=1.0,
        step_pct=0.01,
        entry_price=100.0,
        take_profit_price=103.0,
        stop_loss_price=95.0,
        cycle_policy="cancel_pending_on_exit_v1",
    )
    ep = QuantBTEndpoint.native_event_dca_grid(
        spec=spec,
        execution_contract=clock,
        native_backend=native_backend,
        account=AccountConfig(initial_capital=10_000.0, leverage=2.0),
        fee_rate=0.001,
        slippage_bps=0.0,
        use_funding=False,
    )
    res = ep.simulate(data=df)
    assert [(f.price, f.signed_qty) for f in res.fills] == [(100.0, 1.0), (99.0, 1.0), (95.0, -2.0)]
    assert float(res.fees.sum()) == pytest.approx(0.389, abs=1e-9)
    assert float(res.equity.iloc[-1]) == pytest.approx(9_990.611, abs=1e-6)


# ---------------------------------------------------------------------------
# 5. native_event_bracket_orders (ChronologicalOHLCV1, MARKET buy 1.0 @ 100)
#    TP=110, SL=95, fee_rate=0.001.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("native_backend", ("python", "rust"))
@pytest.mark.parametrize("bar2,exit_price,expected_fees,expected_equity", [
    # WIN: entry 100 (fee 0.100), TP 110 (fee 0.110), gross +10.0, net +9.790 -> 10,009.790.
    ((100.0, 112.0, 100.0, 110.0), 110.0, 0.210, 10_009.790),
    # LOSS: entry 100 (fee 0.100), SL 95 (fee 0.095), gross -5.0, net -5.195 -> 9,994.805.
    ((100.0, 100.0, 94.0, 95.0), 95.0, 0.195, 9_994.805),
])
def test_ag_r012_native_event_bracket_orders_win_and_loss(
    native_backend, bar2, exit_price, expected_fees, expected_equity
):
    rows = [
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 100.0, 100.0, 100.0),
        bar2,
        (exit_price, exit_price, exit_price, exit_price),
    ]
    df = _ohlcv(rows, freq="15min")
    clock = _chrono_clock(df.index, 900_000_000_000)
    spec = BracketOrderSpec(
        symbol="BTC",
        entry_timestamp=df.index[1],
        exit_timestamp=df.index[2],
        side=OrderSide.BUY,
        qty=1.0,
        entry_order_type=OrderType.MARKET,
        take_profit_price=110.0,
        stop_loss_price=95.0,
        entry_tif=TimeInForce.IOC,
        exit_tif=TimeInForce.GTC,
        package_id="AG-R012-BRACKET",
    )
    ep = QuantBTEndpoint.native_event_bracket_orders(
        spec=spec,
        execution_contract=clock,
        native_backend=native_backend,
        account=AccountConfig(initial_capital=10_000.0, leverage=2.0),
        fee_rate=0.001,
        slippage_bps=0.0,
        use_funding=False,
    )
    res = ep.simulate(data=df)
    assert [(f.price, f.signed_qty) for f in res.fills] == [(100.0, 1.0), (exit_price, -1.0)]
    assert float(res.fees.sum()) == pytest.approx(expected_fees, abs=1e-9)
    assert float(res.equity.iloc[-1]) == pytest.approx(expected_equity, abs=1e-6)


# ---------------------------------------------------------------------------
# 6. metrics / full_report: hand-written equity curve + real roundtrip fees
#    equity = [100.0, 120.0, 90.0, 110.0], initial = 100.0
#    total_return = (110 - 100) / 100 = 0.10 (10.0%)
#    peak = [100, 120, 120, 120] -> max_drawdown = (120 - 90) / 120 = 0.25 (25.0%)
# ---------------------------------------------------------------------------
def test_ag_r012_metrics_full_report_hand_written_curve():
    idx = pd.date_range("2026-01-01", periods=4, freq="1D", tz="UTC")
    eq_vals = np.array([100.0, 120.0, 90.0, 110.0])
    eq = pd.Series(eq_vals, index=idx, name="equity")
    rets = eq.pct_change().fillna(0.0)
    pos = pd.DataFrame({"Position_BTC": [0.0, 1.0, 0.0, 1.0]}, index=idx)
    closes = pd.DataFrame({"Close_BTC": [100.0, 120.0, 90.0, 110.0]}, index=idx)
    res = BacktestResult(
        equity=eq,
        returns=rets,
        positions=pos,
        closes=closes,
        symbols=["BTC"],
        initial_capital=100.0,
        leverage=1.0,
    )
    assert total_return(res) == pytest.approx(0.10, abs=1e-12)
    assert max_drawdown(res) == pytest.approx(0.25, abs=1e-12)
    report = full_report(res)
    assert report["total_return_pct"] == pytest.approx(10.0, abs=1e-9)
    assert report["max_drawdown_pct"] == pytest.approx(25.0, abs=1e-9)
    assert report["final_equity"] == pytest.approx(110.0, abs=1e-9)
    # _array_number_of_trades counts constant position segments: 1 + count(diff(pos) != 0).
    assert report["position_state_count"] == 4
    assert report["num_trades"] == 4
    # Cross-check trade count and fees on a real signal_notional roundtrip:
    # buy 10 @ 100 (fee 1.0) -> 9,999; mark 110 -> 10,099; sell 10 @ 110 (fee 1.1) -> 10,097.9
    # total return = +97.9 / 10,000 = +0.979%, max drawdown = 1.1 / 10,099 (exit fee from peak 10,099),
    # total fee = 2.1, positions [0, 10, 10, 0] -> 3 constant segments (1 + 2 changes).
    df = _flat_ohlcv([100.0, 100.0, 110.0, 110.0])
    sig = pd.Series([0.0, 1.0, 1.0, 0.0], index=df.index)
    rt = QuantBTEndpoint.signal_notional(
        initial_capital=10_000.0, alloc_per_trade=1_000.0, leverage=1.0,
        fee_rate=0.001, slippage_bps=0.0, use_funding=False,
    ).backtest(data=df, signal=sig)
    assert float(rt.fees.sum()) == pytest.approx(2.1, abs=1e-9)
    rt_report = full_report(rt)
    assert rt_report["total_return_pct"] == pytest.approx(0.979, abs=1e-9)
    assert rt_report["max_drawdown_pct"] == pytest.approx(1.1 / 10_099.0 * 100.0, abs=1e-9)
    assert rt_report["final_equity"] == pytest.approx(10_097.9, abs=1e-6)
    assert rt_report["num_trades"] == 3
    assert rt_report["position_state_count"] == 3
