"""AG-R022 (3/3): options, inverse contracts, walk-forward, Nautilus and report exports by hand.

Every expected number is derived in a comment before any run. Reports are
checked against the same hand ledger, not against another engine call.
"""
from __future__ import annotations

import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec,
    DcaGridSpec,
    OptionMarginConfig,
    OptionPackageIntent,
    OptionPackageLeg,
    OrderSide,
    QuantBTEndpoint,
)
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.walkforward import WalkForwardConfig
from tests.options.conftest import option_phase3_chain, option_phase3_registry  # noqa: F401
from tests.test_phase76_reactive_wfo import _ReactiveFactory

pytestmark = pytest.mark.filterwarnings("ignore")
CALL, PUT = "BTC-01FEB26-100000-C.DERIBIT", "BTC-01FEB26-110000-P.DERIBIT"


def bars(rows, index):
    rows = [r if isinstance(r, tuple) else (r,) * 4 for r in rows]
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=index, dtype=float).assign(volume=1e6)


# --------------------------------------------------------------------------- options (premium in BTC, 1 BTC = 100000)
def _option_run(chain, registry, legs, option_margin=None, **kwargs):
    packages = [OptionPackageIntent(timestamp_ns=int(t), package_id=f"p{i}", quantity=1.0,
                                    legs=(OptionPackageLeg(instrument_id=s, side=side, ratio=1.0),))
                for i, (t, s, side) in enumerate(legs)]
    return QuantBTEndpoint.options(
        initial_capital=20_000.0, reporting_currency="USD", initial_balances={"USD": 20_000.0},
        conversion_rates={"BTC": 100_000.0}, fee_rate=0.0001, option_margin=option_margin,
    ).backtest(chain=chain, instruments=registry, packages=packages, **kwargs)


@pytest.mark.parametrize("bid,final", [
    # Buy at ask 0.021 = 2100 + 0.21, sell at bid 0.020 = 2000 - 0.20 -> 19899.59.
    (0.020, 19_899.59),
    # Adversarial: bid 0.030 = 3000 - 0.30 -> 20899.49.
    (0.030, 20_899.49),
])
def test_r022_option_round_trip_pays_the_spread(option_phase3_chain, option_phase3_registry, bid, final):
    chain = option_phase3_chain.copy()
    t0, t1 = sorted(chain["timestamp_ns"].unique())
    row = chain["timestamp_ns"].eq(t1) & chain["instrument_id"].eq(CALL)
    chain.loc[row, ["bid_price", "ask_price", "mark_price"]] = [bid, bid + 0.001, bid + 0.0005]
    result = _option_run(chain, option_phase3_registry, [(t0, CALL, OrderSide.BUY), (t1, CALL, OrderSide.SELL)])
    assert result.fills_report["price"].astype(float).tolist() == pytest.approx([0.021, bid])
    assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)
    assert not result.liquidated


@pytest.mark.parametrize("settlement,final", [
    # Buy the 110000 put at 0.032 = 3200 + 0.32 -> 16799.68. Settled at 100000: 10000 / 100000 = 0.1 BTC
    # = 10000 -> 26799.68.
    (100_000.0, 26_799.68),
    # Adversarial: settled at 120000 it expires worthless.
    (120_000.0, 16_799.68),
])
def test_r022_option_cash_settlement(option_phase3_chain, option_phase3_registry, settlement, final):
    result = _option_run(
        option_phase3_chain, option_phase3_registry, [(option_phase3_chain["timestamp_ns"].min(), PUT, OrderSide.BUY)],
        settlement_events=[dict(symbol=PUT, timestamp_ns=int(pd.Timestamp("2026-02-01 08:00", tz="UTC").value),
                                settlement_price=settlement)])
    assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)


@pytest.mark.parametrize("mark,liquidation_fee,final,breached", [
    # Sell the call at bid 0.020: +2000 - 0.20 cash. Mark 0.19 = 19000 owed -> equity 2999.8, below the 20%
    # maintenance 3800. Bought back at ask 0.195 = 19500. Liquidation has its own declared rate:
    # 0.0005 * 19500 = 9.75 -> 2490.05.
    (0.19, 0.0005, 2_490.05, True),
    # The rate defaults to zero and does not inherit the execution fee_rate -> 2499.8.
    (0.19, 0.0, 2_499.8, True),
    # Adversarial: mark 0.15 -> equity 6999.8, maintenance 3000 -> survives and pays nothing.
    (0.15, 0.0005, 6_999.8, False),
])
def test_r022_short_option_liquidation_buys_at_the_ask(option_phase3_chain, option_phase3_registry, mark,
                                                       liquidation_fee, final, breached):
    chain = option_phase3_chain.copy()
    t0, t1 = sorted(chain["timestamp_ns"].unique())
    row = chain["timestamp_ns"].eq(t1) & chain["instrument_id"].eq(CALL)
    chain.loc[row, ["bid_price", "ask_price", "mark_price"]] = [mark - 0.005, mark + 0.005, mark]
    result = _option_run(chain, option_phase3_registry, [(t0, CALL, OrderSide.SELL)],
                         option_margin=OptionMarginConfig(liquidation_fee_rate=liquidation_fee))
    assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)
    assert bool(result.liquidated) is breached


# --------------------------------------------------------------------------- inverse contract, BTC collateral
@pytest.mark.parametrize("side,exit_price,pnl_btc,nav", [
    # One lot is 100 USD. Long 100 -> 125: 100*(1/100 - 1/125) = +0.2 BTC. Two fees of 0.001 BTC.
    # (10 + 0.2 - 0.002) * 125 = 1274.75 USD. Linear arithmetic would wrongly book +25 USD.
    (1, 125, "0.2", 1_274.75),
    # Long 100 -> 80: 100*(1/100 - 1/80) = -0.25 BTC. (10 - 0.25 - 0.002) * 80 = 779.84.
    (1, 80, "-0.25", 779.84),
    # Short 100 -> 80 earns the convex +0.25 BTC: (10 + 0.25 - 0.002) * 80 = 819.84.
    (-1, 80, "0.25", 819.84),
])
def test_r022_inverse_contract_round_trip(side, exit_price, pnl_btc, nav):
    unit = 10 ** 12
    price = FinancialPrice(float(exit_price), 0, 0, maximum_age_ns=100)
    request = FinancialReplayRequest(
        (0,), (FinancialCurrency("0.01"), FinancialCurrency("0.000000000001")),
        (FinancialOperation(1, 1, "position_fill", (0, 0, side), 1, 1, price="100", fees=((1, unit // 1000, 11),)),
         FinancialOperation(2, 2, "position_fill", (0, 0, -side), 5, 5, price=str(exit_price),
                            fees=((1, unit // 1000, 12),))),
        10, 0, (FinancialPrice(1.0, 0, 0, maximum_age_ns=100), price),
        instruments=(FinancialInstrument(1, "1", multiplier="100", product="inverse"),),
        opening_balances=((0, 1, (10 * unit, 0, 0, 0, 0, 0, 0)),), marks=(price,), retention="audit")
    result = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").backtest(
        financial_request=FinancialExecutionRequestV1(financial=request))
    financial = result.native
    keys = [tuple(k) for k in financial.balance_keys.reshape(-1, 2).tolist()]
    cash = financial.balance_counts.reshape(-1, 7)[keys.index((0, 1)), 0]
    assert int(cash) == int((10 + float(pnl_btc) - 0.002) * unit + 0.5)
    assert financial.position_lots.tolist() == [0]
    assert financial.nav == pytest.approx(nav, abs=1e-6)


# --------------------------------------------------------------------------- walk-forward
COSTS = dict(initial_capital=10_000.0, leverage=10.0, alloc_per_trade=1_000.0, fee_rate=0.001, slippage_bps=0.0,
             use_funding=False)


@pytest.mark.parametrize("side,ledger", [
    # OOS starts on day 6: 10 @ 100 (fee 1). Day 8 closes 120: +-200. Exit day 9: 10*120*0.001 = 1.2.
    (1.0, [9_999.0, 9_999.0, 10_199.0, 10_197.8]),
    (-1.0, [9_999.0, 9_999.0, 9_799.0, 9_797.8]),
])
@pytest.mark.parametrize("train_shift", (0.0, 7.0))
def test_r022_train_test_split_ledger_ignores_train_prices(side, ledger, train_shift):
    # Adversarial: moving every train price by 7 must not change one OOS cent.
    index = pd.date_range("2026-01-01", periods=10, freq="1D", tz="UTC")
    data = bars([100 + train_shift] * 6 + [100, 100, 120, 120], index)

    def strategy(data, params, train_index, test_index, fold):
        # The in-sample scoring call passes the train window as both arguments; only the holdout trades here.
        out = pd.Series(0.0, index=test_index)
        out[(test_index >= index[6]) & (test_index < index[9])] = side
        return out

    result = QuantBTEndpoint.train_test_split(strategy, test_start=index[6], **COSTS).backtest(data=data)
    assert result.equity.loc[index[6]:].tolist() == pytest.approx(ledger, abs=1e-6)


@pytest.mark.parametrize("third_quarter,second,final", [
    # Jun 29: 10 @ 100, fee 1. Jun 30: +100 -> 10099. Q3 keeps the side, so the fold boundary costs nothing.
    # Jul 2: +100 -> 10199, exit 1.2 -> 10197.8.
    (1.0, 10_099.0, 10_197.8),
    # Adversarial flip on Jul 1 @ 110: close 1100 and open 1000, fee 2.1 -> 10096.9. Jul 2: -9.0909*10
    # = -90.9091; exit 9.0909*120*0.001 = 1.0909 -> 10004.9.
    (-1.0, 10_096.9, 10_004.9),
])
def test_r022_walk_forward_carries_one_position_over_the_fold_boundary(third_quarter, second, final):
    index = pd.date_range("2021-03-20", "2021-07-04", freq="1D", tz="UTC")
    price = pd.Series(100.0, index=index)
    price.loc["2021-06-30":] = 110.0
    price.loc["2021-07-02":] = 120.0
    folds = []

    def strategy(data, params, train_index, test_index, fold):
        folds.append(test_index[0])
        out = pd.Series(0.0, index=test_index)
        out.loc["2021-06-29":"2021-06-30"] = 1.0
        out.loc["2021-07-01":"2021-07-02"] = third_quarter
        return out

    result = QuantBTEndpoint.walk_forward(strategy, split_mode="2021-04-01", split_frequency="quarterly",
                                          **COSTS).backtest(data=bars(price.tolist(), index))
    assert {pd.Timestamp("2021-04-01", tz="UTC"), pd.Timestamp("2021-07-01", tz="UTC")} <= set(folds)
    at = lambda day: float(result.equity.loc[pd.Timestamp(day, tz="UTC")])  # noqa: E731
    assert [at("2021-06-28"), at("2021-06-29"), at("2021-06-30"), at("2021-07-01"), at("2021-07-04")] == pytest.approx(
        [10_000.0, 9_999.0, 10_099.0, second, final], abs=1e-6)


@pytest.mark.parametrize("direction", (1.0, -1.0))
def test_r022_reactive_walk_forward_restarts_each_fold_account(direction):
    # Close rises 1 per day from 100. The strategy orders on fold bar s and s+4; both fill on the next close:
    # entry 101+s, exit 105+s. Gross +-4 on 1 unit, fees 0.001*(206 + 2s). Every fold starts at 20000.
    index = pd.date_range("2024-01-01", periods=180, freq="1D", tz="UTC")
    close = [100.0 + i for i in range(180)]
    data = bars([(c - 1, c + 0.5, c - 1.5, c) for c in close], index)
    runtime = QuantBTEndpoint.native_event_strategy(
        initial_capital=20_000.0, leverage=3.0, maintenance_ratio=0.005, fee_rate=0.001, slippage_bps=0.0,
        use_funding=False, report_level="audit", execution_contract="event_lifecycle_v2_next_bar_close",
        native_backend="rust", reactive_kernel_mode="single_pass", reactive_runtime="numeric_every_bar_v1",
    ).prepare_reactive_walk_forward(
        data=data, strategy_factory=_ReactiveFactory(), symbols=["BTC"],
        walkforward_config=WalkForwardConfig(
            split_mode="2024-03-01", split_frequency="monthly", window_mode="rolling", train_window="45D",
            min_train_bars=20, min_test_bars=8, target_mode="signal_notional", optimization_mode="mode_1_decay",
            optimization_schedule="global", fold_boundary_position_policy="reset_flat",
            fold_account_policy="reset_flat", optuna_trials=0, is_subperiods=2, top_is_fraction=1.0,
            min_trades_per_year=None, trade_penalty_factor=None))
    try:
        result = runtime.backtest(params={"direction": direction})
    finally:
        runtime.close()
    assert len(result.fold_results) > 1
    for item in result.fold_results:
        s = index.get_loc(item.result.equity.index[0])
        assert float(item.result.equity.iloc[0]) == 20_000.0
        assert float(item.result.equity.iloc[-1]) == pytest.approx(
            20_000.0 + 4.0 * direction - 0.001 * (206 + 2 * s), abs=1e-6)


# --------------------------------------------------------------------------- Nautilus (maker 0.02%, taker 0.04%)
ETH = "ETHUSDT-PERP.BINANCE"
HOURS = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")


def _nautilus(route, **kwargs):
    pytest.importorskip("nautilus_trader")
    from quantbt.adapters.nautilus import NautilusBackendConfig

    config = dict(instrument_id=ETH, timeframe="1h", starting_balance=10_000.0, bypass_risk=True)
    if route == "nautilus_validation":
        config["trade_notional"] = kwargs["alloc_per_trade"]
    return getattr(QuantBTEndpoint, route)(
        initial_capital=10_000.0, use_funding=False, nautilus_config=NautilusBackendConfig(**config), **kwargs)


@pytest.mark.parametrize("bar,final", [
    # Buy 1 @ 100 taker 0.04; TP 110 maker 0.022 -> 10009.938.
    ((100, 112, 100, 111), 10_009.938),
    # Adversarial: SL 95 taker 0.038 -> 9994.922.
    ((100, 100, 94, 94), 9_994.922),
])
def test_r022_nautilus_bracket_ledger(bar, final):
    spec = BracketOrderSpec(symbol=ETH, entry_timestamp=HOURS[1], side=OrderSide.BUY, qty=1.0,
                            take_profit_price=110.0, stop_loss_price=95.0)
    result = _nautilus("nautilus_bracket_orders", spec=spec).simulate(
        data=bars([100, 100, 100, bar, bar[3]], HOURS))
    assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)
    assert float(result.positions.iloc[-1, 0]) == 0.0


@pytest.mark.parametrize("bar,final", [
    # Base 1 @ 100 taker 0.04, safety 1 @ 99 maker 0.0198. TP 2 @ 103 maker 0.0412: +7 -> 10006.899.
    ((99, 104, 99, 104), 10_006.899),
    # Adversarial: SL 2 @ 95 taker 0.076: -9 -> 9990.8642.
    ((99, 99, 94, 94), 9_990.8642),
])
def test_r022_nautilus_dca_ledger(bar, final):
    spec = DcaGridSpec(symbol=ETH, entry_timestamp=HOURS[1], side=OrderSide.BUY, base_qty=1.0, safety_order_count=1,
                       safety_qty=1.0, step_pct=0.01, entry_price=100.0, take_profit_price=103.0,
                       stop_loss_price=95.0)
    result = _nautilus("nautilus_dca_grid", spec=spec).simulate(
        data=bars([100, 100, (100, 100, 98.5, 99), bar, bar[3]], HOURS))
    assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)
    assert float(result.positions.iloc[-1, 0]) == 0.0


@pytest.mark.parametrize("side,ledger", [
    # 1000 / 100 = 10 units, taker 0.4. Close 110: +-100. Exit 1100 notional, taker 0.44.
    (1.0, [10_000.0, 9_999.6, 10_099.6, 10_099.16, 10_099.16]),
    (-1.0, [10_000.0, 9_999.6, 9_899.6, 9_899.16, 9_899.16]),
])
def test_r022_nautilus_validation_ledger(side, ledger):
    result = _nautilus("nautilus_validation", alloc_per_trade=1_000.0).simulate(
        data=bars([100, 100, 110, 110, 110], HOURS), symbols=[ETH],
        signal=pd.Series([0.0, side, side, 0.0, 0.0], index=HOURS))
    assert result.equity.tolist() == pytest.approx(ledger, abs=1e-6)


# --------------------------------------------------------------------------- reports and exports
@pytest.mark.parametrize("side,equity,drawdown", [
    # 10 @ 100 (fee 1), close 110, exit fee 1.1. Worst fall from a peak: 1.1 / 10099 = 0.0108922%.
    (1.0, [10_000.0, 9_999.0, 10_099.0, 10_097.9, 10_097.9], 100 * 1.1 / 10_099),
    # Adversarial mirror: final 9897.9, worst fall 102.1 / 10000 = 1.021%.
    (-1.0, [10_000.0, 9_999.0, 9_899.0, 9_897.9, 9_897.9], 1.021),
])
def test_r022_reports_and_csv_exports_repeat_the_hand_ledger(side, equity, drawdown, tmp_path, capsys):
    index = pd.date_range("2026-01-01", periods=5, freq="4h", tz="UTC")
    endpoint = QuantBTEndpoint.signal_notional(backend="native_event", **COSTS)
    result = endpoint.backtest(data=bars([100, 100, 110, 110, 110], index),
                               signal=pd.Series([0.0, side, side, 0.0, 0.0], index=index))
    assert result.equity.tolist() == pytest.approx(equity, abs=1e-6)
    rows = [(index[1], 10.0 * side, 100.0, 1.0), (index[3], -10.0 * side, 110.0, 1.1)]

    assert [(f.timestamp, f.signed_qty, f.price, pytest.approx(f.fee)) for f in endpoint.fills] == rows
    assert [(o.timestamp, float(o.qty)) for o in endpoint.latest_orders] == [(index[1], 10.0), (index[3], 10.0)]
    endpoint.export_fills(tmp_path / "fills.csv")
    endpoint.export_orders(tmp_path / "orders.csv")
    for fills in (endpoint.fills_report, pd.read_csv(tmp_path / "fills.csv")):
        assert pd.to_datetime(fills["timestamp"]).tolist() == [index[1], index[3]]
        assert fills["price"].tolist() == [100.0, 110.0]
        assert fills["qty"].tolist() == [10.0, 10.0]
        assert fills["fee"].tolist() == pytest.approx([1.0, 1.1])
    for orders in (endpoint.order_report, pd.read_csv(tmp_path / "orders.csv")):
        assert orders["fill_bar"].tolist() == [1, 3]
        assert orders["fill_price"].tolist() == [100.0, 110.0]
        assert orders["fill_fee"].tolist() == pytest.approx([1.0, 1.1])
    for report in (endpoint.full_report(), endpoint.metrics, endpoint.show_metrics()):
        assert report["final_equity"] == pytest.approx(equity[-1], abs=1e-6)
        assert report["total_return_pct"] == pytest.approx(equity[-1] / 100 - 100, abs=1e-9)
        assert report["max_drawdown_pct"] == pytest.approx(drawdown, abs=1e-9)
    assert capsys.readouterr().out.strip()
