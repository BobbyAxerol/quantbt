"""AG-R022 (2/3): same-candle round trips, shared-wallet competition, packages and fill replay by hand.

Every expected number is derived in a comment from the documented contract
before any run. Fee is 0.1% one way, slippage zero, multiplier 1.
"""
from __future__ import annotations

import pandas as pd
import pytest

from quantbt import (
    ArbExecutionPolicy,
    ArbitrageLeg,
    BasisArbitrageSpec,
    BasketLegSpec,
    BasketSpec,
    BracketOrderSpec,
    CalendarSpreadSpec,
    ChronologicalOHLCV1,
    DcaGridSpec,
    FundingArbitrageSpec,
    HedgePolicy,
    HedgePolicyKind,
    IndexBasketArbSpec,
    OrderCommand,
    OrderIntent,
    OrderSide,
    OrderType,
    PackageExecutionKind,
    QuantBTEndpoint,
    SizingPolicy,
    SizingPolicyKind,
)

pytestmark = pytest.mark.filterwarnings("ignore")
IDX = pd.date_range("2026-01-01", periods=5, freq="4h", tz="UTC")  # funding settles on bars 2 and 4
both = pytest.mark.parametrize("backend", ("python", "rust"))


def bars(*rows, volume=1e6):
    return pd.DataFrame(list(rows), columns=["open", "high", "low", "close"], index=IDX[: len(rows)],
                        dtype=float).assign(volume=volume)


def flat(price):
    return (price,) * 4


def clock(n, path):
    return ChronologicalOHLCV1(tuple(int(v) for v in (IDX[:n] - pd.Timedelta(hours=4)).as_unit("ns").asi8), path)


def account(capital=10_000.0, leverage=10.0, funding=0.0):
    return dict(initial_capital=capital, leverage=leverage, maintenance_ratio=0.05, fee_rate=0.001,
                slippage_bps=0.0, use_funding=funding != 0.0, funding_rate=funding)


def fills(result):
    return [(float(f.price), float(f.signed_qty)) for f in result.fills]


# --------------------------------------------------------------------------- entry and exit inside one candle
@pytest.mark.parametrize("route", ("intrabar_bracket_reference", "intrabar_bracket", "intrabar_bracket_rust"))
@pytest.mark.parametrize("low,exit_price,final", [
    # Buy 10 @ open 100 (fee 1). High 111 reaches TP 110: +100 - 1.1 -> 10097.9.
    (100.0, 110.0, 10_097.9),
    # Adversarial: low 94 also reaches SL 95. The order is unknown, the default policy takes the stop:
    # -50 - 1 - 0.95 -> 9948.05.
    (94.0, 95.0, 9_948.05),
])
def test_r022_bracket_entry_and_exit_in_one_candle(route, low, exit_price, final):
    df = bars(flat(100), (100, 111, low, 105), flat(105)).assign(entry=[10.0, 0, 0], sl=0.05, tp=0.10)
    result = getattr(QuantBTEndpoint, route)(report_level="audit", **account()).backtest(
        data=df, signal_col="entry", symbols=["X"], intent_cols={"stop_value": "sl", "take_profit_value": "tp"})
    report = result.metadata["fills_report"]
    assert report["price"].tolist() == pytest.approx([100.0, exit_price])
    assert pd.DatetimeIndex(report["timestamp"]).nunique() == 1
    assert float(result.fees.sum()) == pytest.approx(1.0 + exit_price / 100.0, abs=1e-9)
    assert result.equity.tolist() == pytest.approx([10_000.0, final, final], abs=1e-6)


@pytest.mark.parametrize("backend", ("reference", "numba", "rust"))
@pytest.mark.parametrize("path,exit_price,final", [("OHLC", 110.0, 10_097.9), ("OLHC", 95.0, 9_948.05)])
def test_r022_chronological_bracket_declared_path_decides_the_same_candle(backend, path, exit_price, final):
    # The same ambiguous candle as above. OHLC visits 111 first (TP), OLHC visits 94 first (SL).
    df = bars(flat(100), (100, 111, 94, 105), flat(105)).assign(entry=[10.0, 0, 0], sl=0.05, tp=0.10)
    result = QuantBTEndpoint.intrabar_bracket_chronological(path=path, backend=backend, **account()).backtest(
        data=df, signal_col="entry", symbols=["X"], intent_cols={"stop_value": "sl", "take_profit_value": "tp"})
    assert result.metadata["fills_report"]["price"].tolist() == pytest.approx([100.0, exit_price])
    assert result.equity.tolist() == pytest.approx([10_000.0, final, final], abs=1e-6)


def _limit_entry_protected(n):
    link = dict(reduce_only=True, parent_order_id="in", activation_policy="on_parent_full_fill", oco_group_id="x")
    return (
        OrderCommand(IDX[n], symbol="X", side=OrderSide.BUY, order_type=OrderType.LIMIT, qty=10.0, price=98.0,
                     order_id="in"),
        OrderCommand(IDX[n], symbol="X", side=OrderSide.SELL, order_type=OrderType.LIMIT, qty=10.0, price=103.0,
                     order_id="tp", **link),
        OrderCommand(IDX[n], symbol="X", side=OrderSide.SELL, order_type=OrderType.STOP_MARKET, qty=10.0,
                     trigger_price=95.0, order_id="sl", **link),
    )


@both
@pytest.mark.parametrize("route", ("event_driven", "native_event_lifecycle"))
@pytest.mark.parametrize("path,ledger,final", [
    # Candle O100 H104 L97 C101. OLHC: buy 10 @ 98 on the way down, TP 103 on the way up.
    # +50 - 0.98 - 1.03 = 10047.99; flat at the 08:00 settlement, so no funding.
    ("OLHC", [(98.0, 10.0), (103.0, -10.0)], 10_047.99),
    # Adversarial OHLC: the high came before the entry and cannot fill the TP. Position stays open:
    # 10000 - 0.98 + 10*(101-98) = 10029.02, funding 10*101*0.01 = 10.1 -> 10018.92.
    ("OHLC", [(98.0, 10.0)], 10_018.92),
])
def test_r022_limit_entry_cannot_use_an_earlier_high(backend, route, path, ledger, final):
    df = bars(flat(100), flat(100), (100, 104, 97, 101), flat(101))
    kwargs = dict(execution_contract=clock(4, path), **account(funding=0.01))
    if route == "event_driven":
        ep = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit", backend=backend, **kwargs)
    else:
        ep = QuantBTEndpoint.native_event_lifecycle(native_backend=backend, **kwargs)
    result = ep.simulate(data=df, symbols=["X"], order_commands=_limit_entry_protected(2))
    assert fills(result) == ledger
    assert result.equity.tolist() == pytest.approx([10_000.0, 10_000.0, final, final], abs=1e-6)
    assert float(result.funding.sum()) == pytest.approx(0.0 if path == "OLHC" else 10.1, abs=1e-9)


@both
@pytest.mark.parametrize("path,exit_price,final", [
    # Buy 1 @ 100 (0.1). OHLC reaches TP 110 first: +10 - 0.1 - 0.11 = 10009.79.
    ("OHLC", 110.0, 10_009.79),
    # OLHC reaches SL 95 first: -5 - 0.1 - 0.095 = 9994.805.
    ("OLHC", 95.0, 9_994.805),
])
def test_r022_structured_bracket_exits_in_the_entry_candle(backend, path, exit_price, final):
    spec = BracketOrderSpec(symbol="X", entry_timestamp=IDX[1], side=OrderSide.BUY, qty=1.0,
                            take_profit_price=110.0, stop_loss_price=95.0)
    result = QuantBTEndpoint.native_event_bracket_orders(
        spec=spec, native_backend=backend, execution_contract=clock(3, path), **account(),
    ).simulate(data=bars(flat(100), (100, 111, 94, 105), flat(105)))
    assert fills(result) == [(100.0, 1.0), (exit_price, -1.0)]
    assert result.equity.tolist() == pytest.approx([10_000.0, final, final], abs=1e-6)


@both
@pytest.mark.parametrize("last,exit_price,final", [
    # Held through the 08:00 settlement at close 104: pays 1.04. TP 110 on bar 3:
    # +10 - 0.1 - 0.11 - 1.04 = 10008.75.
    ((104, 112, 104, 110), 110.0, 10_008.75),
    # Adversarial: SL 95 instead: -5 - 0.1 - 0.095 - 1.04 = 9993.765.
    ((104, 104, 94, 95), 95.0, 9_993.765),
])
def test_r022_structured_bracket_pays_funding_while_held(backend, last, exit_price, final):
    spec = BracketOrderSpec(symbol="X", entry_timestamp=IDX[1], side=OrderSide.BUY, qty=1.0,
                            take_profit_price=110.0, stop_loss_price=95.0)
    result = QuantBTEndpoint.native_event_bracket_orders(
        spec=spec, native_backend=backend, execution_contract=clock(4, "OHLC"), **account(funding=0.01),
    ).simulate(data=bars(flat(100), flat(100), (100, 104, 100, 104), last))
    assert fills(result) == [(100.0, 1.0), (exit_price, -1.0)]
    assert float(result.funding.sum()) == pytest.approx(1.04, abs=1e-9)
    assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)


@both
@pytest.mark.parametrize("last,exit_price,final", [
    # Base 1 @ 100, safety 1 @ 99 on bar 2 (close 99). Funding 2*99*0.01 = 1.98.
    # TP: 2 @ 103 -> +7; fees 0.1 + 0.099 + 0.206 = 0.405 -> 10004.615.
    ((99, 104, 99, 103), 103.0, 10_004.615),
    # Adversarial SL: 2 @ 95 -> -9; fees 0.1 + 0.099 + 0.19 = 0.389 -> 9988.631.
    ((99, 99, 94, 95), 95.0, 9_988.631),
])
def test_r022_structured_dca_funds_the_enlarged_position(backend, last, exit_price, final):
    spec = DcaGridSpec(symbol="X", entry_timestamp=IDX[1], side=OrderSide.BUY, base_qty=1.0, safety_order_count=1,
                       safety_qty=1.0, step_pct=0.01, entry_price=100.0, take_profit_price=103.0,
                       stop_loss_price=95.0, cycle_policy="cancel_pending_on_exit_v1")
    result = QuantBTEndpoint.native_event_dca_grid(
        spec=spec, native_backend=backend, execution_contract=clock(4, "OHLC"), **account(funding=0.01),
    ).simulate(data=bars(flat(100), flat(100), (100, 100, 98.5, 99), last))
    assert fills(result) == [(100.0, 1.0), (99.0, 1.0), (exit_price, -2.0)]
    assert float(result.funding.sum()) == pytest.approx(1.98, abs=1e-9)
    assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)


@both
@pytest.mark.parametrize("route", ("native_event_bracket_orders", "native_event_dca_grid"))
@pytest.mark.parametrize("low", (84.0, 85.0))
def test_r022_structured_orders_wick_liquidation(backend, route, low):
    # Capital 1000 at 10x, long 50 @ 100, fee 5 -> 995. No stop above the wick (SL 50, TP 200).
    #   84: 995 - 800 = 195 <= 50*84*5% = 210 -> liquidated; 85: 245 > 212.5 -> alive at 995.
    common = dict(symbol="X", entry_timestamp=IDX[1], side=OrderSide.BUY, take_profit_price=200.0,
                  stop_loss_price=50.0)
    spec = (BracketOrderSpec(qty=50.0, **common) if "bracket" in route
            else DcaGridSpec(base_qty=50.0, entry_price=100.0, cycle_policy="cancel_pending_on_exit_v1", **common))
    result = getattr(QuantBTEndpoint, route)(
        spec=spec, native_backend=backend, execution_contract=clock(4, "OHLC"), **account(capital=1_000.0),
    ).simulate(data=bars(flat(100), flat(100), (100, 100, low, 100), flat(100)))
    end = 0.0 if low == 84.0 else 995.0
    assert result.equity.tolist() == pytest.approx([1_000.0, 995.0, end, end], abs=1e-6)
    assert result.positions.iloc[:, 0].tolist() == pytest.approx([0.0, 50.0] + [end / 995.0 * 50.0] * 2, abs=1e-9)
    assert bool(result.liquidated) is (low == 84.0)


@pytest.mark.parametrize("high,ledger", [
    # Base 10 @ 100 (fee 1) -> 9999. Bar 2 closes 98: -20 -> 9979; the carried 10 lots pay
    # 10*98*0.01 = 9.8 -> 9969.2. Safety 990/99 = 10 @ 99 (fee 0.99, marked at 98: -10) -> 9958.21.
    # Bar 3 closes 100: +40 -> 9998.21. Average 99.5, TP 1% = 100.495. High 101 fills it:
    # -20*(100-100.495) = +9.9, fee 20*100.495*0.001 = 2.0099 -> 10006.1001.
    (101.0, [10_000.0, 9_999.0, 9_958.21, 10_006.1001, 10_006.1001]),
    # Adversarial: high 100.49 misses the TP by half a cent. The zero signal sells 20 @ 100, fee 2 -> 9996.21.
    (100.49, [10_000.0, 9_999.0, 9_958.21, 9_996.21, 9_996.21]),
])
def test_r022_dca_ladder_safety_fill_funding_and_take_profit(high, ledger):
    df = bars(flat(100), flat(100), (100, 100, 98, 98), (98, high, 98, 100), flat(100))
    result = QuantBTEndpoint.dca_ladder(
        alloc_per_trade=1_000.0, dca_safety_notional=990.0, dca_step_pct=0.01, dca_max_safety_orders=1,
        dca_take_profit_pct=0.01, **account(funding=0.01),
    ).backtest(data=df, signal=pd.Series([0.0, 2.0, 2.0, 0.0, 0.0], index=IDX))
    assert result.positions.iloc[:, 0].tolist() == pytest.approx([0.0, 10.0, 20.0, 0.0, 0.0], abs=1e-9)
    assert result.equity.tolist() == pytest.approx(ledger, abs=1e-6)


# --------------------------------------------------------------------------- several alphas, one wallet
@pytest.mark.parametrize("engine", ("orders", "event-python", "event-rust"))
@pytest.mark.parametrize("sequence,filled,final", [
    # Capital 1000 at 1x. Alpha a wants A 6 @ 100 (600 + 0.6), alpha b wants B @ 50.
    # a first: equity 999.4, used 600, free 399.4. B 8 needs 400 + 0.4 -> refused. A +10 -> 1059.4.
    ((("a", 6.0), ("b", 8.0)), {"A": 6.0, "B": 0.0}, 1_059.4),
    # B 7.9 needs 395 + 0.395 = 395.395 <= 399.4 -> both. +60 + 39.5 - 0.6 - 0.395 = 1098.505.
    ((("a", 6.0), ("b", 7.9)), {"A": 6.0, "B": 7.9}, 1_098.505),
    # Adversarial order: b first leaves 999.6 - 400 = 599.6 < 600.6, so a is refused. +40 - 0.4 = 1039.6.
    ((("b", 8.0), ("a", 6.0)), {"A": 0.0, "B": 8.0}, 1_039.6),
], ids=["second_refused", "both_fit", "priority_reversed"])
def test_r022_two_alphas_compete_for_one_wallet(engine, sequence, filled, final):
    data = {"A": bars(flat(100), flat(100), (100, 110, 100, 110), flat(110)),
            "B": bars(flat(50), flat(50), (50, 55, 50, 55), flat(55))}
    symbol = {"a": "A", "b": "B"}
    if engine == "orders":
        result = QuantBTEndpoint.orders(**account(1_000.0, 1.0)).simulate(
            data=data, symbols=["A", "B"],
            orders=[OrderIntent(IDX[1], symbol[a], OrderSide.BUY, OrderType.MARKET, q)
                    for a, q in sequence])
    else:
        result = QuantBTEndpoint.event_driven(
            input_mode="orders", profile="audit", backend=engine.split("-")[1], execution_contract=clock(4, "OHLC"),
            **account(1_000.0, 1.0),
        ).simulate(data=data, symbols=["A", "B"], order_commands=[
            OrderCommand(IDX[1], symbol=symbol[a], side=OrderSide.BUY, order_type=OrderType.MARKET, qty=q,
                         order_id=a, strategy_id=a) for a, q in sequence])
    assert {s: float(result.positions[f"Position_{s}"].iloc[-1]) for s in "AB"} == pytest.approx(filled)
    assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)


@pytest.mark.parametrize("alloc,units,final", [
    # Capital 1000 at 1x, two sleeves of 600: IM 1200 > 1000 - 1.2. The whole rebalance is refused.
    (600.0, 0.0, 1_000.0),
    # 499 each: IM 998 <= 1000 - 0.998 -> both. A +49.9, B +49.9 (10% each) -> 1098.802.
    (499.0, 4.99, 1_098.802),
])
def test_r022_portfolio_sleeves_share_one_buying_power_gate(alloc, units, final):
    data = {"A": bars(flat(100), flat(100), flat(110)), "B": bars(flat(50), flat(50), flat(55))}
    target = pd.DataFrame({"A": [0.0, 1.0, 1.0], "B": [0.0, 1.0, 1.0]}, index=IDX[:3])
    result = QuantBTEndpoint.portfolio(alloc_per_trade=alloc, **account(1_000.0, 1.0)).backtest(
        data=data, positions=target, symbols=["A", "B"])
    assert result.positions.iloc[-1].tolist() == pytest.approx([units, 2 * units], abs=1e-9)
    assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)


@pytest.mark.parametrize("side,equity", [
    # A +10 @ 100 -> 110, B -20 @ 50 -> 45. Entry fee 2, +200, funding 11 - 9 = 2, exit fee 1.1 + 0.9 = 2.
    (1.0, [10_000.0, 9_998.0, 10_196.0, 10_194.0, 10_194.0]),
    # Adversarial mirror: -200 and the net funding is received.
    (-1.0, [10_000.0, 9_998.0, 9_800.0, 9_798.0, 9_798.0]),
])
def test_r022_portfolio_long_short_funding_nets_across_symbols(side, equity):
    data = {"A": bars(flat(100), flat(100), flat(110), flat(110), flat(110)),
            "B": bars(flat(50), flat(50), flat(45), flat(45), flat(45))}
    path = pd.Series([0.0, side, side, 0.0, 0.0], index=IDX)
    result = QuantBTEndpoint.portfolio(alloc_per_trade=1_000.0, **account(funding=0.01)).backtest(
        data=data, positions=pd.DataFrame({"A": path, "B": -path}), symbols=["A", "B"])
    assert result.equity.tolist() == pytest.approx(equity, abs=1e-6)
    assert result.fees.tolist() == pytest.approx([0.0, 2.0, 0.0, 2.0, 0.0], abs=1e-9)
    assert float(result.funding.sum()) == pytest.approx(2.0 * side, abs=1e-9)


@pytest.mark.parametrize("low", (84.0, 85.0))
def test_r022_portfolio_cross_margin_counts_the_quiet_leg(low):
    # Capital 1000 at 10x: +40 A @ 100 and -80 B @ 50, fee 8 -> 992. Only A has a wick.
    #   84: 992 - 640 = 352 <= 5%*(3360 + 4000) = 368 -> liquidated. A alone (168) would have survived.
    #   85: 992 - 600 = 392 >  5%*(3400 + 4000) = 370 -> survives; exit fee 8 -> 984.
    data = {"A": bars(flat(100), flat(100), (100, 100, low, 100), flat(100)),
            "B": bars(flat(50), flat(50), flat(50), flat(50))}
    path = pd.Series([0.0, 1.0, 1.0, 0.0], index=IDX[:4])
    result = QuantBTEndpoint.portfolio(alloc_per_trade=4_000.0, **account(1_000.0)).backtest(
        data=data, positions=pd.DataFrame({"A": path, "B": -path}), symbols=["A", "B"])
    tail = [0.0, 0.0] if low == 84.0 else [992.0, 984.0]
    assert result.equity.tolist() == pytest.approx([1_000.0, 992.0, *tail], abs=1e-6)
    assert bool(result.liquidated) is (low == 84.0)


# --------------------------------------------------------------------------- packages
PAIR = {"A": bars(flat(100), flat(100), flat(110), flat(110), flat(110)),
        "B": bars(flat(50), flat(50), flat(45), flat(45), flat(45)),
        "C": bars(*[flat(50)] * 5)}


@pytest.mark.parametrize("side,equity", [
    # Gross 300 over 1 A + 1 B = 150 per unit -> A +2, B -2, entry fee 0.3 -> 9999.7. +20 +10 -> 10029.7.
    # Funding on both legs 2*110*0.01 - 2*45*0.01 = 1.3 -> 10028.4. Exit 310 notional, fee 0.31 -> 10028.09.
    (1.0, [10_000.0, 9_999.7, 10_028.4, 10_028.09, 10_028.09]),
    # Adversarial mirror: -30, funding +1.3 -> 9971.0, exit fee 0.31 -> 9970.69.
    (-1.0, [10_000.0, 9_999.7, 9_971.0, 9_970.69, 9_970.69]),
])
def test_r022_basket_fees_and_funding_per_leg(side, equity):
    basket = BasketSpec("r022", (BasketLegSpec("A", 1.0), BasketLegSpec("B", -1.0)), 300.0)
    result = QuantBTEndpoint.basket(basket=basket, **account(funding=0.01)).simulate(
        data={s: PAIR[s] for s in "AB"}, signal=pd.Series([0.0, side, side, 0.0, 0.0], index=IDX))
    assert result.positions["Position_A"].tolist() == pytest.approx([0.0, 2 * side, 2 * side, 0.0, 0.0])
    assert result.positions["Position_B"].tolist() == pytest.approx([0.0, -2 * side, -2 * side, 0.0, 0.0])
    assert result.fees.tolist() == pytest.approx([0.0, 0.3, 0.0, 0.31, 0.0], abs=1e-9)
    assert float(result.funding.sum()) == pytest.approx(1.3 * side, abs=1e-9)
    assert result.equity.tolist() == pytest.approx(equity, abs=1e-6)


@pytest.mark.parametrize("route", ("basket", "arbitrage-native_event", "arbitrage-native_vectorized"))
@pytest.mark.parametrize("low", (84.0, 85.0))
def test_r022_package_liquidation_uses_the_whole_account(route, low):
    # +40 A @ 100, -80 B @ 50: the same 992 / 368 / 370 arithmetic as the portfolio test above.
    data = {"A": bars(flat(100), flat(100), (100, 100, low, 100), flat(100)), "B": bars(*[flat(50)] * 4)}
    signal = pd.Series([0.0, 1.0, 1.0, 0.0], index=IDX[:4])
    if route == "basket":
        ep = QuantBTEndpoint.basket(
            basket=BasketSpec("r022", (BasketLegSpec("A", 1.0), BasketLegSpec("B", -2.0)), 8_000.0),
            **account(1_000.0))
    else:
        ep = _arbitrage("basis", route.split("-")[1], 0.0, capital=1_000.0, ratio=(1.0, -2.0), qty=40.0)
    result = ep.simulate(data=data, signal=signal)
    tail = [0.0, 0.0] if low == 84.0 else [992.0, 984.0]
    assert result.equity.tolist() == pytest.approx([1_000.0, 992.0, *tail], abs=1e-6)
    assert bool(result.liquidated) is (low == 84.0)


def _arbitrage(family, backend, funding, capital=10_000.0, ratio=(1.0, -1.0), qty=2.0, leverage=10.0,
               policy="best_effort"):
    expiry = {"calendar": (pd.Timestamp("2026-06-26", tz="UTC"), pd.Timestamp("2026-09-25", tz="UTC"))}
    near, far = expiry.get(family, (None, None))
    legs = [ArbitrageLeg("A", ratio[0], funding_enabled=family == "funding", expiry=near),
            ArbitrageLeg("B", ratio[1], expiry=far)]
    hedge = HedgePolicy(HedgePolicyKind.DELTA_NEUTRAL, freeze_on_entry=True)
    sizing = SizingPolicy(SizingPolicyKind.TARGET_BASE_QTY, base_qty=qty)
    if family == "index":
        legs.append(ArbitrageLeg("C", -1.0))
        sizing = SizingPolicy(SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=400.0)
    kind = {"basis": BasisArbitrageSpec, "funding": FundingArbitrageSpec, "calendar": CalendarSpreadSpec,
            "index": IndexBasketArbSpec}[family]
    spec = kind(arb_id="r022", legs=tuple(legs), hedge_policy=hedge, sizing_policy=sizing,
                execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind(policy)))
    return QuantBTEndpoint.arbitrage(arb_type=family, spec=spec, backend=backend,
                                     **account(capital, leverage, funding=funding))


@pytest.mark.parametrize("backend", ("native_event", "native_vectorized"))
@pytest.mark.parametrize("side", (1.0, -1.0))
@pytest.mark.parametrize("family,entry_fee,exit_fee,funding", [
    # A +2 @ 100 -> 110, B -2 @ 50 -> 45: +30 on 300 notional in, 310 out.
    ("basis", 0.3, 0.31, 0.0),
    ("calendar", 0.3, 0.31, 0.0),
    # Only leg A is funding enabled: 2*110*0.01 = 2.2. Charging B as well would give 1.3.
    ("funding", 0.3, 0.31, 2.2),
    # Third leg C -2 @ 50 does not move: 400 notional in, 410 out.
    ("index", 0.4, 0.41, 0.0),
])
def test_r022_arbitrage_families_by_hand(backend, side, family, entry_fee, exit_fee, funding):
    # side -1 is the adversarial mirror: the gross result and funding change sign, the fees do not.
    symbols = "ABC" if family == "index" else "AB"
    result = _arbitrage(family, backend, funding and 0.01).simulate(
        data={s: PAIR[s] for s in symbols}, signal=pd.Series([0.0, side, side, 0.0, 0.0], index=IDX))
    held = 10_000.0 - entry_fee + side * (30.0 - funding)
    assert result.equity.tolist() == pytest.approx(
        [10_000.0, 10_000.0 - entry_fee, held, held - exit_fee, held - exit_fee], abs=1e-6)
    assert result.positions["Position_A"].tolist() == pytest.approx([0.0, 2 * side, 2 * side, 0.0, 0.0])
    assert float(result.fees.sum()) == pytest.approx(entry_fee + exit_fee, abs=1e-9)
    assert float(result.funding.sum()) == pytest.approx(side * funding, abs=1e-9)


# --------------------------------------------------------------------------- fill replay
def test_r022_fill_replay_v1_marks_away_from_the_fill_price():
    # Buy 10 @ 100 (fee 1) -> 9999. Bar 2 closes 110 but the sale printed 108: +80 - 1.08 -> 10077.92.
    # Adversarial: valuing the sale at the close would give 10097.9.
    tape = pd.DataFrame({"bar_index": [1, 2], "side": [1, -1], "qty": [10.0, 10.0], "price": [100.0, 108.0]})
    result = QuantBTEndpoint.fill_replay(**account()).backtest(
        data=bars(flat(100), flat(100), (100, 110, 100, 110)), symbols=["X"], fill_replay=tape)
    assert result.equity.tolist() == pytest.approx([10_000.0, 9_999.0, 10_077.92], abs=1e-6)
    assert result.fees.tolist() == pytest.approx([0.0, 1.0, 1.08], abs=1e-9)


def _replay_v2(fills_rows, closes, funding_rows=(), capital=10_000.0, **kwargs):
    columns = ["bar_index", "sequence", "event_id", "symbol", "signed_qty", "price", "fee"]
    return QuantBTEndpoint.fill_replay(accounting_backend="rust_v2", initial_capital=capital, leverage=10.0,
                                       maintenance_ratio=0.05, **kwargs).backtest(
        data=bars(*[flat(c) for c in closes]), symbols=["X"], fill_replay=pd.DataFrame(fills_rows, columns=columns),
        funding_replay=pd.DataFrame(funding_rows, columns=["bar_index", "sequence", "event_id", "symbol", "rate"]))


@pytest.mark.parametrize("phase,paid,equity", [
    # Buy 10 @ 100 (1) -> 9999. Close 110: +100. Sell 4 @ 108: -8 against the mark, fee 0.432 -> 10090.568.
    # After fills, 6 lots pay 6*110*0.01 = 6.6 -> 10083.968; sell 6 @ 110, fee 0.66 -> 10083.308.
    ("after_fills_at_close", 6.6, [10_000.0, 9_999.0, 10_083.968, 10_083.308]),
    # Adversarial phase: before fills all 10 lots pay 11 -> 10079.568 -> 10078.908.
    ("before_fills_at_close", 11.0, [10_000.0, 9_999.0, 10_079.568, 10_078.908]),
])
def test_r022_fill_replay_v2_partial_close_and_funding_phase(phase, paid, equity):
    result = _replay_v2([(1, 0, 1, "X", 10.0, 100.0, 1.0), (2, 0, 2, "X", -4.0, 108.0, 0.432),
                         (3, 0, 3, "X", -6.0, 110.0, 0.66)], (100, 100, 110, 110),
                        [(2, 1, 9, "X", 0.01)], funding_phase=phase)
    assert result.equity.tolist() == pytest.approx(equity, abs=1e-6)
    assert float(result.funding.sum()) == pytest.approx(paid, abs=1e-9)
    assert result.positions.iloc[:, 0].tolist() == [0.0, 10.0, 6.0, 0.0]


@pytest.mark.parametrize("close,end,fees", [
    # 50 @ 100, fee 5 -> 995. Mark 83: 145 <= 207.5 -> closed at the mark, fee 50*83*0.001 = 4.15.
    # This account keeps the signed remainder 140.85 instead of the zero-equity model.
    (83.0, 140.85, 9.15),
    # Adversarial: mark 85: 245 > 212.5 -> still open.
    (85.0, 245.0, 5.0),
])
def test_r022_fill_replay_v2_liquidation_is_an_executed_close(close, end, fees):
    result = _replay_v2([(1, 0, 1, "X", 50.0, 100.0, 5.0)], (100, 100, close), capital=1_000.0,
                        liquidation_fee_rate=0.001)
    assert result.equity.tolist() == pytest.approx([1_000.0, 995.0, end], abs=1e-6)
    assert float(result.fees.sum()) == pytest.approx(fees, abs=1e-9)
    assert bool(result.liquidated) is (close == 83.0)
    assert float(result.positions.iloc[-1, 0]) == (0.0 if close == 83.0 else 50.0)


# --------------------------------------------------------------------------- post-cost margin at 1x leverage
@pytest.mark.parametrize("route,policy", [
    ("basket", "best_effort"),
    ("native_event", "best_effort"), ("native_vectorized", "best_effort"),
    ("native_event", "atomic_all_or_none"), ("native_vectorized", "atomic_all_or_none"),
])
@pytest.mark.parametrize("capital", (250.0, 301.0))
def test_r022_package_admission_follows_the_declared_policy(route, policy, capital):
    # +2 A @ 100, -2 B @ 50: gross 300, fee 0.3; then A 110, B 45.
    # Capital 301 leaves 300.7 >= 300 -> both legs: +30 -> 330.7.
    # Capital 250, atomic: 300 + 0.3 > 250 -> neither leg, equity stays 250.
    # Capital 250, best effort (legs in order): A needs 200.2 -> filled, equity 249.8, 49.8 free;
    # B needs 100.1 -> refused. One naked leg remains: +20 -> 269.8.
    if route == "basket":
        ep = QuantBTEndpoint.basket(
            basket=BasketSpec("r022", (BasketLegSpec("A", 1.0), BasketLegSpec("B", -1.0)), 300.0),
            **account(capital, 1.0))
    else:
        ep = _arbitrage("basis", route, 0.0, capital=capital, leverage=1.0, policy=policy)
    result = ep.simulate(data={s: PAIR[s].iloc[:3] for s in "AB"}, signal=pd.Series([0.0, 1.0, 1.0], index=IDX[:3]))
    if capital == 301.0:
        held, equity = [2.0, -2.0], [301.0, 300.7, 330.7]
    elif policy == "best_effort":
        held, equity = [2.0, 0.0], [250.0, 249.8, 269.8]
    else:
        held, equity = [0.0, 0.0], [250.0, 250.0, 250.0]
    assert result.positions[["Position_A", "Position_B"]].iloc[-1].tolist() == pytest.approx(held)
    assert result.equity.tolist() == pytest.approx(equity, abs=1e-6)


@pytest.mark.parametrize("route", ("native_event_bracket_orders-python", "native_event_bracket_orders-rust",
                                   "native_event_dca_grid-python", "native_event_dca_grid-rust", "fill_replay-rust_v2"))
@pytest.mark.parametrize("capital,units,final", [
    # Buy 10 @ 100 at 1x: needs 1000 after a fee of 1. Capital 1000 leaves 999 -> refused.
    (1_000.0, 0.0, 1_000.0),
    # Capital 1002 leaves 1001 -> filled. Close 101: +10 -> 1011.
    (1_002.0, 10.0, 1_011.0),
])
def test_r022_single_leg_admission_counts_the_fee(route, capital, units, final):
    name, backend = route.split("-")
    data = bars(flat(100), flat(100), (100, 101, 100, 101))
    if name == "fill_replay":
        result = QuantBTEndpoint.fill_replay(
            accounting_backend=backend, initial_capital=capital, leverage=1.0, maintenance_ratio=0.05,
        ).backtest(data=data, symbols=["X"], fill_replay=pd.DataFrame(
            [(1, 0, 1, "X", 10.0, 100.0, 1.0)],
            columns=["bar_index", "sequence", "event_id", "symbol", "signed_qty", "price", "fee"]))
    else:
        common = dict(symbol="X", entry_timestamp=IDX[1], side=OrderSide.BUY, take_profit_price=200.0,
                      stop_loss_price=50.0)
        spec = (BracketOrderSpec(qty=10.0, **common) if "bracket" in name
                else DcaGridSpec(base_qty=10.0, entry_price=100.0, cycle_policy="cancel_pending_on_exit_v1", **common))
        result = getattr(QuantBTEndpoint, name)(spec=spec, native_backend=backend, execution_contract=clock(3, "OHLC"),
                                                **account(capital, 1.0)).simulate(data=data)
    assert float(result.positions.iloc[-1, 0]) == units
    assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)


@pytest.mark.parametrize("route,leg_b,final", [
    # A +2 @ 100 (0.2) fills; B needs 100.1 and only 49.8 is free. Then A 20 and B 10: equity 89.8.
    # The basket keeps the naked leg until the exit: 40 * 0.1% = 0.04 -> 89.76.
    ("basket", 0.0, 89.76),
    # Arbitrage tries B again: 40 + 20 <= 89.78, fee 0.02. Exit 60 * 0.1% = 0.06 -> 89.72.
    ("native_event", -2.0, 89.72), ("native_vectorized", -2.0, 89.72),
])
def test_r022_best_effort_refused_leg_on_later_bars(route, leg_b, final):
    data = {"A": bars(*[flat(p) for p in (100, 100, 20, 20, 20)]),
            "B": bars(*[flat(p) for p in (50, 50, 10, 10, 10)])}
    if route == "basket":
        ep = QuantBTEndpoint.basket(
            basket=BasketSpec("r022", (BasketLegSpec("A", 1.0), BasketLegSpec("B", -1.0)), 300.0),
            **account(250.0, 1.0))
    else:
        ep = _arbitrage("basis", route, 0.0, capital=250.0, leverage=1.0)
    result = ep.simulate(data=data, signal=pd.Series([0.0, 1.0, 1.0, 1.0, 0.0], index=IDX))
    assert result.positions["Position_A"].tolist() == pytest.approx([0.0, 2.0, 2.0, 2.0, 0.0])
    assert result.positions["Position_B"].tolist() == pytest.approx([0.0, 0.0, leg_b, leg_b, 0.0])
    assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)
