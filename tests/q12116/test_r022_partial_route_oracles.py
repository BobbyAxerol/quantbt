"""AG-R022 (4/4): funding, margin, liquidation and ratios on the routes that only had a trading ledger.

Every number is derived in a comment from the documented contract. Fee is
0.1% one way and slippage zero unless a test says otherwise. A scalar
funding rate settles at 00:00, 08:00 and 16:00 UTC, so one daily bar
carries three settlements.
"""
from __future__ import annotations

from dataclasses import replace
from math import expm1, log, sqrt

import pandas as pd
import pytest

from quantbt import (
    OptionPackageIntent,
    OptionPackageLeg,
    OrderSide,
    QuantBTEndpoint,
    ReportingContractV1,
    ReportingRequest,
)
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.order_maintenance import maintenance_check
from quantbt.walkforward import WalkForwardConfig
from tests.options.conftest import option_phase3_chain, option_phase3_registry  # noqa: F401
from tests.q12116.test_r022_route_oracles_shared import IDX, _arbitrage, flat
from tests.q12116.test_r022_route_oracles_shared import bars as bars_4h
from tests.test_mac_p09_native_reference import _limit
from tests.test_mac_p11_joint import (
    A_ENTRY, A_OPEN, B_ENTRY, B_OPEN, MARK_AGE, ClockedAlpha, StaticAllocation, _inputs, _native_fills,
    _opportunity, _qualified_request, joint_request,
)
from tests.test_phase76_reactive_wfo import _ReactiveFactory

pytestmark = pytest.mark.filterwarnings("ignore")


def daily(index, close, lows=None):
    data = pd.DataFrame({k: close for k in ("open", "high", "low", "close")}, index=index, dtype=float)
    for day, low in (lows or {}).items():
        data.loc[day, "low"] = low
    return data.assign(volume=1e6)


def account(capital, funding=0.0, **kwargs):
    return dict(initial_capital=capital, leverage=10.0, maintenance_ratio=0.05, fee_rate=0.001, slippage_bps=0.0,
                use_funding=funding != 0.0, funding_rate=funding, **kwargs)


# --------------------------------------------------------------------------- walk-forward: one account across folds
QUARTERS = pd.date_range("2021-03-20", "2021-07-04", freq="1D", tz="UTC")  # folds start on Apr 1 and Jul 1


def walk(data, signal, **kwargs):
    def strategy(data, params, train_index, test_index, fold):
        return pd.Series({t: signal.get(t.strftime("%m-%d"), 0.0) for t in test_index}, dtype=float)

    result = QuantBTEndpoint.walk_forward(strategy, split_mode="2021-04-01", split_frequency="quarterly",
                                          **kwargs).backtest(data=data)
    return [float(result.equity.loc[f"2021-{day}"]) for day in ("06-29", "06-30", "07-01", "07-02", "07-04")], result


@pytest.mark.parametrize("july,ledger", [
    # 10 @ 100 on Jun 29, fee 1 -> 9999. Rate 0.01 x 3 settlements = 3% a day on the carried position.
    # Jun 30 @ 110: +100 - 33 = 10066. Jul 1 is a new fold, but the position is carried: -33 -> 10033.
    # Jul 2 @ 120: +100 - 36 = 10097. Jul 3: -36, exit fee 1.2 -> 10059.8.
    (1.0, [9_999.0, 10_066.0, 10_033.0, 10_097.0, 10_059.8]),
    # Adversarial: the new fold wants to be flat. It still owes the 33 of the position it inherited,
    # then sells 10 @ 110 for a fee of 1.1 -> 10031.9.
    (0.0, [9_999.0, 10_066.0, 10_031.9, 10_031.9, 10_031.9]),
])
def test_r022_walk_forward_inherited_position_pays_funding(july, ledger):
    price = pd.Series(100.0, index=QUARTERS)
    price.loc["2021-06-30":] = 110.0
    price.loc["2021-07-02":] = 120.0
    equity, result = walk(daily(QUARTERS, price), {"06-29": 1.0, "06-30": 1.0, "07-01": july, "07-02": july},
                          alloc_per_trade=1_000.0, **account(10_000.0, 0.01))
    assert equity == pytest.approx(ledger, abs=1e-6)


@pytest.mark.parametrize("alloc,ledger", [
    # Capital 1000 at 10x, flat price. Q2 trades 9900 once: two fees of 9.9 -> 980.2.
    # Q3 wants 9900 again: IM 990 + 9.9 > 980.2 -> refused. A fresh 1000 per fold would have accepted it.
    (9_900.0, [990.1, 980.2, 980.2, 980.2, 980.2]),
    # Adversarial 9700: 980.6 after Q2, Q3 needs 970 + 9.7 = 979.7 -> accepted, 970.9 then 961.2.
    (9_700.0, [990.3, 980.6, 970.9, 970.9, 961.2]),
])
def test_r022_walk_forward_second_fold_is_admitted_on_the_first_folds_equity(alloc, ledger):
    equity, result = walk(daily(QUARTERS, 100.0), {"06-29": 1.0, "07-01": 1.0, "07-02": 1.0},
                          alloc_per_trade=alloc, **account(1_000.0))
    assert equity == pytest.approx(ledger, abs=1e-6)
    assert not result.liquidated


@pytest.mark.parametrize("low,ledger", [
    # 50 @ 100, fee 5 -> 995. Low 84: 995 - 800 = 195 <= 5% * 4200 = 210 -> zero-equity terminal state.
    # Q3 still asks for a position, but the walk-forward account is one account: it stays at zero.
    (84.0, [995.0, 0.0, 0.0, 0.0, 0.0]),
    # Adversarial 85: 245 > 212.5 -> survives. Held into Q3 without a new fee, exit 5 -> 990.
    (85.0, [995.0, 995.0, 995.0, 995.0, 990.0]),
])
def test_r022_walk_forward_liquidation_ends_every_later_fold(low, ledger):
    equity, result = walk(daily(QUARTERS, 100.0, {"2021-06-30": low}),
                          {"06-29": 1.0, "06-30": 1.0, "07-01": 1.0, "07-02": 1.0},
                          alloc_per_trade=5_000.0, **account(1_000.0))
    assert equity == pytest.approx(ledger, abs=1e-6)
    assert bool(result.liquidated) is (low == 84.0)


def holdout(data, index, side, **kwargs):
    def strategy(data, params, train_index, test_index, fold):
        out = pd.Series(0.0, index=test_index)
        out[(test_index >= index[6]) & (test_index < index[9])] = side
        return out

    result = QuantBTEndpoint.train_test_split(strategy, test_start=index[6], **kwargs).backtest(data=data)
    return result.equity.loc[index[6]:].tolist(), result


DAYS = pd.date_range("2026-01-01", periods=10, freq="1D", tz="UTC")


@pytest.mark.parametrize("train_rate", (0.01, 0.05))
@pytest.mark.parametrize("side,ledger", [
    # Holdout: 10 @ 100, fee 1 -> 9999. Day 7: 3 settlements x 10 = 30 -> 9969.
    # Day 8 @ 120: +200 - 36 -> 10133. Day 9: -36, exit 1.2 -> 10095.8.
    (1.0, [9_999.0, 9_969.0, 10_133.0, 10_095.8]),
    # Short receives the same funding: 10029, 9865, 9899.8.
    (-1.0, [9_999.0, 10_029.0, 9_865.0, 9_899.8]),
])
def test_r022_train_test_split_funding_belongs_to_the_holdout(side, ledger, train_rate):
    # Adversarial: a five times higher rate that ends inside the train window must not change the holdout.
    rate = pd.Series(0.01, index=pd.date_range("2025-12-31", "2026-01-10", freq="8h", tz="UTC"))
    rate.loc[:DAYS[5]] = train_rate
    equity, _ = holdout(daily(DAYS, [100.0] * 8 + [120.0] * 2), DAYS, side, alloc_per_trade=1_000.0,
                        **{**account(10_000.0, 0.01), "funding_rate": rate})
    assert equity == pytest.approx(ledger, abs=1e-6)


@pytest.mark.parametrize("alloc,low,ledger", [
    # IM 1000 + fee 10 > 1000 -> refused. 9900: 990 + 9.9 <= 1000 -> 990.1, exit 9.9 -> 980.2.
    (10_000.0, 100.0, [1_000.0] * 4),
    (9_900.0, 100.0, [990.1, 990.1, 990.1, 980.2]),
    # The 84 / 85 wick on the first held day, as in the walk-forward test.
    (5_000.0, 84.0, [995.0, 0.0, 0.0, 0.0]),
    (5_000.0, 85.0, [995.0, 995.0, 995.0, 990.0]),
])
def test_r022_train_test_split_margin_and_liquidation(alloc, low, ledger):
    equity, result = holdout(daily(DAYS, 100.0, {DAYS[7]: low}), DAYS, 1.0, alloc_per_trade=alloc, **account(1_000.0))
    assert equity == pytest.approx(ledger, abs=1e-6)
    assert bool(result.liquidated) is (low == 84.0)


# --------------------------------------------------------------------------- reactive walk-forward: a new account per fold
YEAR = pd.date_range("2024-01-01", periods=180, freq="1D", tz="UTC")  # close = 100 + day number


def reactive(capital, leverage, funding=0.0, low=None):
    close = pd.Series([100.0 + i for i in range(180)], index=YEAR)
    data = pd.DataFrame({"open": close - 1, "high": close + 0.5, "low": close - 1.5, "close": close, "volume": 1e6})
    if low is not None:
        data.loc[YEAR[63], "low"] = low
    kwargs = {**account(capital, funding), "leverage": leverage}
    runtime = QuantBTEndpoint.native_event_strategy(
        report_level="audit", execution_contract="event_lifecycle_v2_next_bar_close", native_backend="rust",
        reactive_kernel_mode="single_pass", reactive_runtime="numeric_every_bar_v1", **kwargs,
    ).prepare_reactive_walk_forward(
        data=data, strategy_factory=_ReactiveFactory(), symbols=["BTC"],
        walkforward_config=WalkForwardConfig(
            split_mode="2024-03-01", split_frequency="monthly", window_mode="rolling", train_window="45D",
            min_train_bars=20, min_test_bars=8, target_mode="signal_notional", optimization_mode="mode_1_decay",
            optimization_schedule="global", fold_boundary_position_policy="reset_flat",
            fold_account_policy="reset_flat", optuna_trials=0, is_subperiods=2, top_is_fraction=1.0,
            min_trades_per_year=None, trade_penalty_factor=None))
    try:
        result = runtime.backtest(params={"direction": 1.0})
    finally:
        runtime.close()
    folds = [(YEAR.get_loc(f.result.equity.index[0]), f.result) for f in result.fold_results]
    assert [s for s, _ in folds] == [60, 91, 121, 152]  # Mar 1, Apr 1, May 1, Jun 1
    return folds


def test_r022_reactive_folds_pay_funding_from_their_own_account():
    # Fold bar s: buy 1 at close 101 + s, sell at 105 + s. Fees 0.001 * (206 + 2s), price +4.
    # The position is carried into the closes 102+s .. 105+s (sum 414 + 4s), 3 settlements of 1% each.
    for s, result in reactive(20_000.0, 3.0, funding=0.01):
        assert float(result.equity.iloc[-1]) == pytest.approx(
            20_004.0 - 0.001 * (206 + 2 * s) - 0.03 * (414 + 4 * s), abs=1e-6)


@pytest.mark.parametrize("capital,filled", [
    # 1x leverage. Entry closes 161, 192, 222, 253; May needs 222 + 0.222 = 222.222.
    (222.2, [True, True, False, False]),
    (222.3, [True, True, True, False]),
])
def test_r022_reactive_folds_are_admitted_on_a_fresh_account(capital, filled):
    for (s, result), ok in zip(reactive(capital, 1.0), filled, strict=True):
        final = capital + 4.0 - 0.001 * (206 + 2 * s) if ok else capital
        assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)


@pytest.mark.parametrize("low,dead", [
    # March: buy 1 @ 161 with 30, fee 0.161 -> 29.839. Breach when 29.839 - (161 - L) <= 0.05 L: L <= 138.0642.
    (138.0, True),
    (138.1, False),
])
def test_r022_reactive_liquidation_stays_in_its_fold(low, dead):
    folds = reactive(30.0, 10.0, low=low)
    assert [bool(r.liquidated) for _, r in folds] == [dead, False, False, False]
    for s, result in folds:
        final = 0.0 if dead and s == 60 else 34.0 - 0.001 * (206 + 2 * s)
        assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)


# --------------------------------------------------------------------------- options: post-cost initial margin
@pytest.mark.parametrize("side,capital,final", [
    # Short 1 call at bid 0.020: +2000 - 0.2 cash, mark 0.0205 owes 2050 -> capital - 50.2.
    # Requirement max(2050, 15% of the 100000 underlying) = 15000 -> capital >= 15050.2.
    (OrderSide.SELL, 15_050.1, None),
    (OrderSide.SELL, 15_050.3, 15_000.1),
    # Long 1 call at ask 0.021: -2100 - 0.21 cash, premium value 2050, requirement 100% of it -> capital >= 2100.21.
    (OrderSide.BUY, 2_100.2, None),
    (OrderSide.BUY, 2_100.3, 2_050.09),
])
def test_r022_option_initial_margin_boundary(option_phase3_chain, option_phase3_registry, side, capital, final):
    chain = option_phase3_chain.copy()
    chain = chain[chain["timestamp_ns"].eq(chain["timestamp_ns"].min())].assign(index_price=100_000.0)
    package = OptionPackageIntent(
        timestamp_ns=int(chain["timestamp_ns"].iloc[0]), package_id="p", quantity=1.0,
        legs=(OptionPackageLeg(instrument_id="BTC-01FEB26-100000-C.DERIBIT", side=side, ratio=1.0),))
    result = QuantBTEndpoint.options(
        initial_capital=capital, reporting_currency="USD", initial_balances={"USD": capital},
        conversion_rates={"BTC": 100_000.0}, fee_rate=0.0001,
    ).backtest(chain=chain, instruments=option_phase3_registry, packages=[package])
    assert float(result.equity.iloc[-1]) == pytest.approx(capital if final is None else final, abs=1e-6)
    assert len(result.fills) == (0 if final is None else 1)
    assert not result.liquidated


# --------------------------------------------------------------------------- arbitrage: calendar, funding, index
BACKENDS = pytest.mark.parametrize("backend", ("native_event", "native_vectorized"))


@BACKENDS
@pytest.mark.parametrize("family,low,equity", [
    # A +2 @ 100, B -2 @ 50, capital 50 at 10x, fee 0.3 -> 49.7.
    # Breach on bar 3 when 49.7 - 2(100 - L) <= 0.05(2L + 100): L <= 81.7368. Exit fee 0.3.
    ("calendar", 81.7, [50.0, 49.7, 49.7, 0.0, 0.0]),
    ("calendar", 81.8, [50.0, 49.7, 49.7, 49.7, 49.4]),
    # Leg A paid 2*100*0.01 = 2 at 08:00 -> 47.7, so the same package now breaches at L <= 82.7895.
    ("funding", 82.75, [50.0, 49.7, 47.7, 0.0, 0.0]),
    ("funding", 82.85, [50.0, 49.7, 47.7, 47.7, 45.4]),
    # Third leg C -2 @ 50: fee 0.4 -> 49.6, maintenance 0.05(2L + 200): L <= 84.4211.
    ("index", 84.4, [50.0, 49.6, 49.6, 0.0, 0.0]),
    ("index", 84.45, [50.0, 49.6, 49.6, 49.6, 49.2]),
])
def test_r022_arbitrage_families_liquidation_boundary(backend, family, low, equity):
    data = {"A": bars_4h(flat(100), flat(100), flat(100), (100, 100, low, 100), flat(100)),
            "B": bars_4h(*[flat(50)] * 5), "C": bars_4h(*[flat(50)] * 5)}
    result = _arbitrage(family, backend, 0.01 if family == "funding" else 0.0, capital=50.0).simulate(
        data={s: data[s] for s in ("ABC" if family == "index" else "AB")},
        signal=pd.Series([0.0, 1.0, 1.0, 1.0, 0.0], index=IDX))
    assert result.equity.tolist() == pytest.approx(equity, abs=1e-6)
    assert bool(result.liquidated) is (equity[-1] == 0.0)


@BACKENDS
@pytest.mark.parametrize("family,required,final", [
    # 1x, all or none: gross 300 + 0.3, or 400 + 0.4 with the third leg. Then A 110, B 45: +30.
    ("calendar", 300.3, 330.1),
    # Leg A pays 2*110*0.01 = 2.2 on bar 2.
    ("funding", 300.3, 327.9),
    ("index", 400.4, 430.1),
])
def test_r022_arbitrage_families_atomic_margin_boundary(backend, family, required, final):
    data = {"A": bars_4h(flat(100), flat(100), flat(110)), "B": bars_4h(flat(50), flat(50), flat(45)),
            "C": bars_4h(*[flat(50)] * 3)}
    data = {s: data[s] for s in ("ABC" if family == "index" else "AB")}
    for capital, expected in ((required - 0.1, required - 0.1), (required + 0.1, final)):
        result = _arbitrage(family, backend, 0.01 if family == "funding" else 0.0, capital=capital, leverage=1.0,
                            policy="atomic_all_or_none").simulate(
            data=data, signal=pd.Series([0.0, 1.0, 1.0], index=IDX[:3]))
        assert float(result.equity.iloc[-1]) == pytest.approx(expected, abs=1e-6)


# --------------------------------------------------------------------------- two alphas, one wallet, one margin account
def shared_wallet(mark, mandate=False):
    base = joint_request().financial
    at = A_OPEN + 10
    clocks = (("a", (A_OPEN,)), ("b", (B_OPEN,)))
    orders = replace(base.order_bundle, decision_times=() if mandate else (B_OPEN, A_OPEN), opportunities=(
        _opportunity(1, at=B_OPEN + 5, symbol=1, side=-1, price=100, lots=12),
        _opportunity(2, at=A_OPEN + 5, symbol=0, side=1, price=100, lots=16),
        replace(_opportunity(3, at=at + 12, symbol=0, side=-1, price=43, lots=16), maximum_age_ns=2)))
    events = (CarryEvent(401, "mark", (0, MARK_AGE), at, at, 501, 0, reference=mark),)
    if mandate:
        events += (maintenance_check(event_id=605, source_id=705, source_sequence=0, at=at + 10, account=0, symbol=0,
                                     order_id=1001, task_id=1001, command_id=1001, maximum_lots=16, limit_ticks=43,
                                     causes=(401,)),)
    spec, registry, market = _inputs(
        _qualified_request(replace(base, order_bundle=orders, carry_bundle=CarryBundle(events))), clocks,
        lambda params: ClockedAlpha(0, {A_OPEN: _limit(A_ENTRY, side=1, lots=16, price=100)}),
        lambda params: ClockedAlpha(1, {B_OPEN: replace(_limit(B_ENTRY, side=-1, lots=12, price=100), symbol=1)}),
        lambda params: StaticAllocation({"a": "0.4", "b": "0.3"}))
    return QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec)


@pytest.mark.parametrize("mark,nav,maintenance", [
    # Cash 1000, no fees. Alpha a long 16 A @ 100, alpha b short 12 B @ 100, maintenance 5% of gross.
    # Mark 43.4: 1000 - 905.6 = 94.4 < 0.05 * (694.4 + 1200) = 94.72. Alpha a alone needs 34.72:
    # b's short is what breaches the shared wallet.
    ("43.4", 94.4, 94.72),
    # Adversarial 43.5: 96 > 0.05 * (696 + 1200) = 94.8.
    ("43.5", 96.0, 94.8),
])
def test_r022_alpha_portfolio_measures_the_shared_breach_without_closing_it(mark, nav, maintenance):
    result = shared_wallet(mark).backtest()
    assert _native_fills(result) == [
        (B_ENTRY, 0, 1, B_OPEN + 5, -12, "100"), (A_ENTRY, 0, 0, A_OPEN + 5, 16, "100")]
    risk, = result.native_result.native.risk_summary()["actual"]["units"]
    assert (risk["nav"], risk["maintenance_margin"]) == pytest.approx((nav, maintenance), abs=1e-9)
    assert (risk["nav"] < risk["maintenance_margin"]) is (mark == "43.4")
    assert (result.alpha("a").unrealized, result.alpha("b").unrealized) == pytest.approx((nav - 1_000.0, 0.0))


def test_r022_alpha_portfolio_refuses_a_forced_close_mandate_before_any_account_opens():
    with pytest.raises(ContractError, match="UNSUPPORTED_CARRY_EVENT"):
        shared_wallet("43.4", mandate=True).validate()


# --------------------------------------------------------------------------- ratios on a five-point account
def ratio_run(freq):
    # 100 lots @ 100, no costs: equity 10000, 10000, 11000, 9900, 10890.
    index = pd.date_range("2026-01-01", periods=5, freq=freq, tz="UTC")
    endpoint = QuantBTEndpoint.signal_notional(
        backend="native_event", alloc_per_trade=10_000.0, initial_capital=10_000.0, leverage=10.0, fee_rate=0.0,
        slippage_bps=0.0, use_funding=False)
    result = endpoint.backtest(data=daily(index, [100.0, 100.0, 110.0, 99.0, 108.9]),
                               signal=pd.Series([0.0, 1.0, 1.0, 1.0, 1.0], index=index))
    assert result.equity.tolist() == pytest.approx([10_000.0, 10_000.0, 11_000.0, 9_900.0, 10_890.0])
    return endpoint, result


@pytest.mark.parametrize("days", (365, 252))
def test_r022_default_ratios_daily(days):
    # Daily closes give four returns 0, 10%, -10%, 10%: the first mark is only a base.
    # Mean 2.5%, squared deviations 6.25 + 56.25 + 156.25 + 56.25 = 275 (bp units of %^2), ddof 1.
    # The default Sortino divides by the RMS of the negative returns only (10%). Omega 20% / 10% = 2.
    # CAGR uses the elapsed 4 days of a 365.25-day year, whatever trading_days says. Max drawdown 10%.
    endpoint, _ = ratio_run("1D")
    report = endpoint.full_report(trading_days=days)
    cagr = expm1(log(1.089) * 365.25 / 4)
    assert report["sharpe"] == pytest.approx(0.025 / sqrt(0.0275 / 3) * sqrt(days))
    assert report["sortino"] == pytest.approx(0.025 / 0.10 * sqrt(days))
    assert report["omega"] == pytest.approx(2.0)
    assert report["cagr_pct"] == pytest.approx(100 * cagr)
    assert report["calmar"] == pytest.approx(cagr / 0.10)


def test_r022_default_ratios_inside_one_day():
    # Adversarial clock: the same path in 16 hours. There is one daily close, so all five bar returns count,
    # including the first zero: mean 2%, squared deviations 0.0004*2 + 0.0064*2 + 0.0144 = 0.028, ddof 1.
    # 4-hour bars annualise with 365.25 * 6 periods. Under one day CAGR is the plain return 8.9%.
    endpoint, _ = ratio_run("4h")
    report = endpoint.metrics
    assert report["sharpe"] == pytest.approx(0.02 / sqrt(0.028 / 4) * sqrt(365.25 * 6))
    assert report["sortino"] == pytest.approx(0.02 / 0.10 * sqrt(365.25 * 6))
    assert report["omega"] == pytest.approx(2.0)
    assert report["cagr_pct"] == pytest.approx(8.9)
    assert report["calmar"] == pytest.approx(0.89)


def test_r022_reporting_contract_ratios_count_the_first_mark():
    # Reporting V1: the baseline shares the first timestamp, so the first mark is a return of zero and N = 5.
    # Mean 2%, sample SD sqrt(0.028 / 4). Sortino divides by sqrt(0.01 / 5), all observations.
    endpoint, result = ratio_run("1D")
    index = result.equity.index.as_unit("ns")
    report = endpoint.full_report(reporting=ReportingRequest(
        account=ReportingContractV1(
            scope="full", unit="account_period", currency="USDT", baseline_equity=10_000.0,
            baseline_time_ns=int(index[0].value), scope_end_ns=int(index[-1].value), sampling="observed_bar",
            annual_periods=365, equity_clock="bar_close"),
        result_identity="r022", partial_mask=(False,) * 5, return_witness="complete daily bars"))
    got = {m["metric_id"].removeprefix("reporting."): m["value"] for m in report["groups"]["account_period"]["metrics"]}
    cagr = expm1(log(1.089) * 365.25 / 4)
    assert got["period.sharpe"] == pytest.approx(0.02 / sqrt(0.028 / 4) * sqrt(365))
    assert got["period.sortino"] == pytest.approx(0.02 / sqrt(0.01 / 5) * sqrt(365))
    assert got["period.omega"] == pytest.approx(2.0)
    assert got["account.cagr_elapsed"] == pytest.approx(cagr)
    assert got["account.calmar"] == pytest.approx(cagr / 0.10)


@pytest.mark.parametrize("second_high,wins,net,factor", [
    # Trade 1: 10 @ 100 -> TP 110, +100 - 1 - 1.1 = 97.9. Trade 2: 10 @ 100 -> SL 95, -50 - 1 - 0.95 = -51.95.
    (100.0, 1, 45.95, 97.9 / 51.95),
    # Adversarial: trade 2 also reaches its target -> two wins and no loss, so the factor has no value.
    (110.0, 2, 195.8, None),
])
def test_r022_closed_outcomes_are_net_of_recorded_fees(second_high, wins, net, factor):
    low = 95.0 if second_high == 100.0 else 100.0
    data = bars_4h(flat(100), (100, 110, 100, 100), flat(100), (100, second_high, low, 100), flat(100))
    endpoint = QuantBTEndpoint.intrabar_bracket_rust(report_level="audit", **account(10_000.0))
    result = endpoint.backtest(data=data.assign(entry=[10.0, 0, 10.0, 0, 0], sl=0.05, tp=0.10), signal_col="entry",
                               symbols=["X"], intent_cols={"stop_value": "sl", "take_profit_value": "tp"})
    assert float(result.equity.iloc[-1]) == pytest.approx(10_000.0 + net)
    group = endpoint.full_report()["closed_outcomes_v1"]
    got = {m["metric_id"].split("closed_trade.")[-1]: m["value"] for m in group["metrics"]}
    assert got["closed_count"] == 2
    assert got["win_rate"] == pytest.approx(wins / 2)
    assert got["net_pnl"] == pytest.approx(net)
    assert got["expected_payoff"] == pytest.approx(net / 2)
    assert got["profit_factor"] == (None if factor is None else pytest.approx(factor))
