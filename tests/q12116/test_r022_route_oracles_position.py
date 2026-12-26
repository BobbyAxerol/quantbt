"""AG-R022 (1/3): one hand-computed position ledger replayed through every single-symbol money route.

Common 4h tape, close labels 00:00, 04:00, 08:00, 12:00, 16:00 UTC. The legacy
schedule settles funding at 08:00 (bar 2) and 16:00 (bar 4). Fee 0.1% one way,
no slippage, multiplier 1. Entry is always executed at 100 on bar 1. The exit is
executed on bar 3, whose open and close are equal, so close-execution routes and
next-open routes share the same expected number.

Expected values below were derived from the documented contracts
(docs/endpoint.md, docs/ohlcv_execution.md) before any run.
"""
from __future__ import annotations

import warnings

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    OrderCommand,
    OrderIntent,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)

pytestmark = pytest.mark.filterwarnings("ignore")
IDX = pd.date_range("2026-01-01", periods=5, freq="4h", tz="UTC")
OPENING = tuple(int(v) for v in (IDX - pd.Timedelta(hours=4)).as_unit("ns").asi8)
FLAT = (100.0, 100.0, 100.0, 100.0)


def bars(b2, last):
    rows = [FLAT, FLAT, b2, (last,) * 4, (last,) * 4]
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=IDX).assign(volume=1e6)


def common(capital, rate):
    return dict(initial_capital=capital, leverage=10.0, maintenance_ratio=0.05, fee_rate=0.001,
                slippage_bps=0.0, use_funding=rate != 0.0)


def _signal(side):
    return pd.Series([0.0, side, side, 0.0, 0.0], index=IDX)


def run_pct(df, side, notional, capital, rate, runtime):
    # Weight times live equity is the target notional; equity on bar 1 is the opening capital.
    extra = dict(target_runtime="rust") if runtime == "rust" else {}
    ep = QuantBTEndpoint.pct_equity(alloc_per_trade=1.0, funding_rate=rate, **extra, **common(capital, rate))
    return ep.backtest(data=df, signal=_signal(side * notional / capital))


def run_signal(df, side, notional, capital, rate, backend):
    ep = QuantBTEndpoint.signal_notional(backend=backend, alloc_per_trade=notional, funding_rate=rate,
                                         **common(capital, rate))
    return ep.backtest(data=df, signal=_signal(side))


def run_prepared_signal(df, side, notional, capital, rate, _):
    ep = QuantBTEndpoint.signal_notional(alloc_per_trade=notional, funding_rate=rate, **common(capital, rate))
    return ep.prepare_service_context(data=df).backtest(signal=_signal(side))


def run_portfolio(df, side, notional, capital, rate, prepared):
    ep = QuantBTEndpoint.portfolio(alloc_per_trade=notional, funding_rate=rate, **common(capital, rate))
    target = pd.DataFrame({"X": _signal(side)})
    if prepared:
        return ep.prepare_service_context(data={"X": df}, symbols=["X"]).backtest(positions=target)
    return ep.backtest(data={"X": df}, positions=target, symbols=["X"])


def run_dca(df, side, notional, capital, rate, _):
    ep = QuantBTEndpoint.dca_ladder(alloc_per_trade=notional, dca_max_safety_orders=0, dca_take_profit_pct=0.0,
                                    funding_rate=rate, **common(capital, rate))
    return ep.backtest(data=df, signal=_signal(side))


def run_orders_v1(df, side, notional, capital, rate, _):
    qty, buy, sell = notional / 100.0, OrderSide.BUY, OrderSide.SELL
    entry, leave = (buy, sell) if side > 0 else (sell, buy)
    ep = QuantBTEndpoint.orders(funding_rate=rate, **common(capital, rate))
    return ep.simulate(data=df, symbols=["X"], orders=[
        OrderIntent(IDX[1], "X", entry, OrderType.MARKET, qty),
        OrderIntent(IDX[3], "X", leave, OrderType.MARKET, qty, reduce_only=True),
    ])


def _commands(side, qty):
    entry, leave = (OrderSide.BUY, OrderSide.SELL) if side > 0 else (OrderSide.SELL, OrderSide.BUY)
    return (
        OrderCommand(IDX[1], symbol="X", side=entry, order_type=OrderType.MARKET, qty=qty, order_id="in"),
        OrderCommand(IDX[3], symbol="X", side=leave, order_type=OrderType.MARKET, qty=qty, order_id="out",
                     reduce_only=True),
    )


def run_event(df, side, notional, capital, rate, spec):
    factory, backend, path = spec
    clock = ChronologicalOHLCV1(OPENING, path)
    kwargs = dict(funding_rate=rate, **common(capital, rate))
    orders = _commands(side, notional / 100.0)
    if factory == "facade_orders":
        ep = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit", backend=backend,
                                          execution_contract=clock, **kwargs)
    elif factory == "facade_strategy":
        ep = QuantBTEndpoint.event_driven(input_mode="strategy", profile="audit", backend=backend,
                                          execution_contract=clock, **kwargs)
    elif factory.startswith("chronological_"):
        ep = QuantBTEndpoint.event_driven_chronological(chronology=clock, backend=backend,
                                                        input_mode=factory.split("_")[1], **kwargs)
    elif factory == "lifecycle":
        ep = QuantBTEndpoint.native_event_lifecycle(native_backend=backend, execution_contract=clock, **kwargs)
    elif factory == "prepared_market":
        ep = QuantBTEndpoint.native_event_lifecycle(
            native_backend=backend, execution_contract=clock,
            **{k: v for k, v in kwargs.items() if k != "funding_rate"})
        source = df.assign(funding_rate=rate, funding_event_mask=[False, False, True, False, True])
        return ep.simulate(
            data=None, symbols=["X"], order_commands=orders, calendar_contract="exact_v2",
            prepared_market=QuantBTEndpoint.prepare_market({"X": source}),
            prepared_instruments=QuantBTEndpoint.prepare_instruments(
                symbols=["X"], contract_size=1.0, leverage=10.0, fee_rate=0.001))
    else:
        ep = QuantBTEndpoint.native_event_strategy(
            native_backend=backend, execution_contract=clock, reactive_kernel_mode="single_pass",
            audit_mode="native_trace", report_level="audit", **kwargs)
    if factory in ("facade_orders", "chronological_orders", "lifecycle"):
        return ep.simulate(data=df, symbols=["X"], order_commands=orders)

    class Strategy:
        """Decides on the close before each execution bar, so commands take effect at the next open."""

        def on_bar_close(self, context):
            return {0: orders[:1], 2: orders[1:]}.get(context.bar_index, ())

    if factory == "prepared_strategy":
        return ep.prepare_native_event_strategy(data={"X": df}, symbols=["X"]).run(Strategy())
    return ep.simulate(data=df, symbols=["X"], strategy=Strategy())


def run_intrabar(df, side, notional, capital, rate, spec):
    kind, path = spec
    schedule = pd.Series([0.0, 0.0, rate, 0.0, rate], index=IDX)
    kwargs = dict(funding_rate=schedule, close_on_last_bar=False, report_level="audit", **common(capital, rate))
    if path is not None:
        ep = QuantBTEndpoint.intrabar_bracket_chronological(path=path, backend=kind.split("-")[0], **kwargs)
    else:
        name = {"numba": "intrabar_bracket", "rust": "intrabar_bracket_rust",
                "reference": "intrabar_bracket_reference"}[kind.split("-")[0]]
        ep = getattr(QuantBTEndpoint, name)(**kwargs)
    # A decision on the close of bar t executes at the open of bar t + 1.
    frame = df.assign(entry=[side * notional / 100.0, 0.0, 0.0, 0.0, 0.0],
                      leave=[False, False, True, False, False])
    cols = {"exit_long": "leave", "exit_short": "leave"}
    if kind.endswith("prepared"):
        from quantbt import IntrabarIntentTape

        intent = IntrabarIntentTape.from_arrays(
            entry_side=[side, 0, 0, 0, 0], entry_size=[notional / 100.0, 0, 0, 0, 0],
            technical_exit=[False, False, True, False, False])
        return ep.prepare_intrabar(data=df, symbols=["X"]).run(intent)
    return ep.backtest(data=frame, signal_col="entry", symbols=["X"], intent_cols=cols)


ROUTES = {
    "pct_equity": (run_pct, None),
    "pct_equity-rust": (run_pct, "rust"),
    "signal_notional": (run_signal, "native_vectorized"),
    "signal_notional-native_event": (run_signal, "native_event"),
    "prepare_service_context-signal": (run_prepared_signal, None),
    "prepare_service_context-portfolio": (run_portfolio, True),
    "portfolio": (run_portfolio, False),
    "dca_ladder": (run_dca, None),
    "orders": (run_orders_v1, None),
    "intrabar_bracket_reference": (run_intrabar, ("reference", None)),
    "intrabar_bracket": (run_intrabar, ("numba", None)),
    "intrabar_bracket_rust": (run_intrabar, ("rust", None)),
    "prepare_intrabar": (run_intrabar, ("numba-prepared", None)),
    "prepare_intrabar-rust": (run_intrabar, ("rust-prepared", None)),
    **{f"intrabar_bracket_chronological-{b}-{p}": (run_intrabar, (b, p))
       for b in ("reference", "numba", "rust") for p in ("OHLC", "OLHC")},
    **{f"{label}-{b}-{p}": (run_event, (factory, b, p))
       for label, factory in (("event_driven_orders", "facade_orders"), ("event_driven_strategy", "facade_strategy"),
                              ("event_driven_chronological_orders", "chronological_orders"),
                              ("event_driven_chronological_strategy", "chronological_strategy"),
                              ("native_event_lifecycle", "lifecycle"), ("native_event_strategy", "strategy"),
                              ("prepare_native_event_strategy", "prepared_strategy"),
                              ("prepare_market_instruments", "prepared_market"))
       for b in ("python", "rust") for p in ("OHLC", "OLHC")},
}
route = pytest.mark.parametrize("name", ROUTES)
LEGACY = ("pct_equity", "dca_ladder")  # BacktestResult without posted fee/funding series


def run(name, df, **kwargs):
    runner, option = ROUTES[name]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return runner(df, kwargs["side"], kwargs["notional"], kwargs["capital"], kwargs.get("rate", 0.0), option)


def check(name, result, equity, position, fees, funding=0.0):
    assert result.equity.tolist() == pytest.approx(equity, abs=1e-6)
    assert result.positions.iloc[:, 0].tolist() == pytest.approx(position, abs=1e-9)
    if name not in LEGACY:
        assert float(result.fees.sum()) == pytest.approx(fees, abs=1e-9)
        if name != "pct_equity-rust" or funding:
            assert float(result.funding.sum()) == pytest.approx(funding, abs=1e-9)


@route
@pytest.mark.parametrize("side,equity", [
    # Long 10 @ 100. Bar 1: 10000 - 10*100*0.001 = 9999.
    # Bar 2: +10*(110-100) = 10099; funding cost 10*110*0.01 = 11 -> 10088.
    # Bar 3: sell 10 @ 110, fee 1.1 -> 10086.9. Bar 4 settles funding on a flat book -> unchanged.
    (1.0, [10_000.0, 9_999.0, 10_088.0, 10_086.9, 10_086.9]),
    # Adversarial mirror. Short 10: 9999 - 100 = 9899; the short receives 11 -> 9910; fee 1.1 -> 9908.9.
    (-1.0, [10_000.0, 9_999.0, 9_910.0, 9_908.9, 9_908.9]),
], ids=["long_pays", "short_receives"])
def test_r022_roundtrip_with_one_funding_settlement(name, side, equity):
    result = run(name, bars((100.0, 110.0, 100.0, 110.0), 110.0), side=side, notional=1_000.0,
                 capital=10_000.0, rate=0.01)
    check(name, result, equity, [0.0, 10.0 * side, 10.0 * side, 0.0, 0.0], 2.1, 11.0 * side)
    margin = getattr(result, "margin", None)
    has_margin = margin is not None and "initial_margin" in margin
    # Only the legacy results and the reference bracket return no margin series.
    assert has_margin is not (name in LEGACY or "reference" in name)
    if has_margin:
        # Gross notional 1000 then 1100: initial margin at 10x is 100 then 110, maintenance at 5% is 50 then 55.
        assert margin["initial_margin"].tolist() == pytest.approx([0.0, 100.0, 110.0, 0.0, 0.0], abs=1e-9)
        assert margin["maintenance_margin"].tolist() == pytest.approx([0.0, 50.0, 55.0, 0.0, 0.0], abs=1e-9)


@route
@pytest.mark.parametrize("low", [84.0, 85.0], ids=["wick_84_liquidates", "wick_85_survives"])
def test_r022_wick_liquidation_boundary(name, low):
    # Capital 1000, 10x, long 50 @ 100, entry fee 5 -> 995. Maintenance ratio 5%.
    #   wick 84: 995 - 50*16 = 195 <= 50*84*0.05 = 210   -> liquidated, zero-equity terminal model.
    #   wick 85: 995 - 50*15 = 245 >  50*85*0.05 = 212.5 -> survives; bar 3 sells 50 @ 100, fee 5 -> 990.
    # Both candles close back at 100, so a close-only check would miss the breach.
    result = run(name, bars((100.0, 100.0, low, 100.0), 100.0), side=1.0, notional=5_000.0, capital=1_000.0)
    if low == 85.0:
        check(name, result, [1_000.0, 995.0, 995.0, 990.0, 990.0], [0.0, 50.0, 50.0, 0.0, 0.0], 10.0)
        assert not result.liquidated
        return
    fees = 5.0
    if name.startswith("intrabar_bracket_chronological"):
        # The ordered path stops where 995 - 50*(100-p) = 50*p*0.05: 47.5p = 4005, p = 4005/47.5.
        fees += 50.0 * (4_005.0 / 47.5) * 0.001
    elif "intrabar" in name:
        fees += 50.0 * 84.0 * 0.001  # the unordered bracket closes at the adverse extreme
    check(name, result, [1_000.0, 995.0, 0.0, 0.0, 0.0], [0.0, 50.0, 0.0, 0.0, 0.0], fees)
    assert result.liquidated


@route
@pytest.mark.parametrize("admitted", [True, False])
def test_r022_initial_margin_admission(name, admitted):
    # Capital 1000 at 10x on a flat 100 tape.
    #   notional 9900:  IM 990  + fee 9.9 = 999.9 <= 1000 -> filled; 990.1 after entry, 980.2 after exit.
    #   notional 10000: IM 1000 + fee 10  = 1010  >  1000 -> refused, the account must not move.
    # intrabar_bracket_v1 checks IM before the fee, so its refusal needs IM alone above equity (10100).
    pre_fee = "intrabar" in name and "chronological" not in name
    notional = 9_900.0 if admitted else (10_100.0 if pre_fee else 10_000.0)
    result = run(name, bars(FLAT, 100.0), side=1.0, notional=notional, capital=1_000.0)
    if admitted:
        check(name, result, [1_000.0, 990.1, 990.1, 980.2, 980.2], [0.0, 99.0, 99.0, 0.0, 0.0], 19.8)
    else:
        check(name, result, [1_000.0] * 5, [0.0] * 5, 0.0)
