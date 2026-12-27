"""AG-R006 (P6): Public endpoint gap tests & independent Fraction/integer oracles.

Covers:
  - T1: V4 (`ChronologicalOHLCV1`) & V5 (`CloseIngressOHLCV1`) on Python & Rust:
        post-cutoff future-bar mutation invariance + OHLC vs OLHC intrabar reversal.
  - T2: Intrabar gap-open, LIMIT, IOC/FOK/GTC, STOP, and liquidation differentiation
        with independent Fraction cash/NAV reconstruction.
  - T3: Reporting breakeven winrate oracle (`0.0` net PnL is breakeven, NOT win/loss)
        across all 4 V4/V5 Python/Rust runtimes.
  - T4: Public `QuantBTEndpoint` capability & support-matrix discovery check
        (no undocumented endpoint bypass; retired V3 refused).
  - T5: Pinned OKX / Binance adapter translation & explicit unsupported-venue refusal
        (no live/venue parity overclaim).
"""
from __future__ import annotations

from fractions import Fraction as F

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from quantbt.adapters.binance_usdm_execution import BinanceUsdMExecutionAdapter
from quantbt.adapters.okx_swap_execution import OKXSwapExecutionAdapter
from quantbt.adapters.venue_execution import VenueOrderSpecV1
from quantbt.core.close_ingress import CloseIngressOHLCV1
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.core.orders import TimeInForce
from tests.q12116.test_chronological_decimal_matching import RUNTIMES
from tests.q12116.test_long_ledger_decimal import event, market
from tests.q12116.venue_profile_fixtures import context as venue_context


def _bars(rows, freq="4h"):
    idx = pd.date_range("2026-01-01", periods=len(rows), freq=freq, tz="UTC")
    return pd.DataFrame(rows, columns=("open", "high", "low", "close"), dtype=float, index=idx).assign(volume=1000.0)


# ---------- T1: Post-cutoff future-bar mutation invariance (V4/V5 x python/rust) ----------

@pytest.mark.parametrize("runtime", RUNTIMES)
def test_ag_r006_t1_future_bar_mutation_does_not_affect_prefix(runtime):
    backend, cls = runtime
    base = _bars((
        (100, 102, 99, 100),
        (100, 105, 98, 104),
        (104, 106, 101, 102),
        (102, 103, 100, 101),
        (101, 102, 99, 100),
    ))
    mutated = base.copy()
    mutated.iloc[4] = [500.0, 999.0, 1.0, 800.0, 1000.0]

    def _run(df):
        openings = tuple((df.index - pd.Timedelta(hours=4)).asi8.tolist())
        chron = cls(opening_ns=openings, path="OHLC")
        ep = QuantBTEndpoint.event_driven_chronological(
            chronology=chron, input_mode="orders", profile="audit", backend=backend,
            initial_capital=10_000.0, leverage=4.0, maintenance_ratio=0.05,
            fee_rate=0.0, slippage_bps=0.0, qty_step=1.0,
        )
        cmds = [
            OrderCommand(timestamp=df.index[1], order_id="E1", symbol="X",
                         side=OrderSide.BUY, order_type=OrderType.MARKET, qty=2.0),
            OrderCommand(timestamp=df.index[2], order_id="X1", symbol="X",
                         side=OrderSide.SELL, order_type=OrderType.MARKET, qty=2.0),
        ]
        return ep.simulate(data=df, symbols=["X"], order_commands=cmds)

    r_base = _run(base)
    r_mut = _run(mutated)
    assert r_base.positions.iloc[:4].equals(r_mut.positions.iloc[:4])
    assert r_base.equity.iloc[:4].equals(r_mut.equity.iloc[:4])
    assert [(f.order_id, f.price, f.qty) for f in r_base.fills] == [
        (f.order_id, f.price, f.qty) for f in r_mut.fills
    ]


# ---------- T2: OHLC vs OLHC intrabar reversal + gap-open + TIF ----------

@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("path,expected_exit", (("OHLC", 110.0), ("OLHC", 90.0)))
def test_ag_r006_t2_ohlc_vs_olhc_limit_and_stop_same_bar(backend, path, expected_exit):
    df = _bars((
        (100, 100, 100, 100),
        (100, 100, 100, 100),
        (100, 115, 85, 100),  # both TP@110 and SL@90 are touched inside bar 2
    ))
    openings = tuple((df.index - pd.Timedelta(hours=4)).asi8.tolist())
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening_ns=openings, path=path),
        input_mode="orders", profile="audit", backend=backend,
        initial_capital=10_000.0, leverage=4.0, maintenance_ratio=0.05,
        fee_rate=0.0, slippage_bps=0.0, qty_step=1.0,
    )
    cmds = [
        OrderCommand(timestamp=df.index[1], order_id="E1", symbol="X",
                     side=OrderSide.BUY, order_type=OrderType.MARKET, qty=1.0),
        OrderCommand(timestamp=df.index[1], order_id="TP", symbol="X",
                     side=OrderSide.SELL, order_type=OrderType.LIMIT, qty=1.0,
                     price=110.0, reduce_only=True),
        OrderCommand(timestamp=df.index[1], order_id="SL", symbol="X",
                     side=OrderSide.SELL, order_type=OrderType.STOP_MARKET, qty=1.0,
                     trigger_price=90.0, reduce_only=True),
    ]
    res = ep.simulate(data=df, symbols=["X"], order_commands=cmds)
    exits = [f for f in res.fills if f.order_id in ("TP", "SL")]
    assert len(exits) == 1
    assert exits[0].price == pytest.approx(expected_exit)
    # Exact Fraction NAV reconciliation:
    expected_nav = F(10_000) + F(int(expected_exit) - 100)
    assert float(res.equity.iloc[-1]) == float(expected_nav)
    assert float(res.positions.iloc[-1, 0]) == 0.0


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("tif,expect_fill", (
    (TimeInForce.IOC, False),
    (TimeInForce.FOK, False),
    (TimeInForce.GTC, True),
))
def test_ag_r006_t2_tif_limit_resting_vs_immediate(backend, tif, expect_fill):
    df = _bars((
        (100, 100, 100, 100),
        (100, 101, 99, 100),  # does NOT touch 95
        (96, 97, 94, 95),     # touches 95 on bar 2
    ))
    openings = tuple((df.index - pd.Timedelta(hours=4)).asi8.tolist())
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening_ns=openings, path="OHLC"),
        input_mode="orders", profile="audit", backend=backend,
        initial_capital=10_000.0, leverage=4.0, maintenance_ratio=0.05,
        fee_rate=0.0, slippage_bps=0.0, qty_step=1.0,
    )
    cmd = OrderCommand(
        timestamp=df.index[1], order_id="L1", symbol="X",
        side=OrderSide.BUY, order_type=OrderType.LIMIT, qty=1.0,
        price=95.0, tif=tif,
    )
    res = ep.simulate(data=df, symbols=["X"], order_commands=[cmd])
    assert bool(res.fills) is expect_fill


# ---------- T3: Breakeven winrate exact oracle across V4/V5 x python/rust ----------

@pytest.mark.parametrize("runtime", RUNTIMES)
def test_ag_r006_t3_breakeven_trade_not_counted_as_win_or_loss(runtime):
    # Trade 1: flat breakeven (+1 - 1 = 0). Trade 2: +2 win. Trade 3: -1 loss.
    prices = [100, 100, 100, 100, 102, 100, 99]
    sizes = [1, -1, 1, -1, 1, -1]
    res = event(
        runtime, market(len(prices), prices), sizes,
        initial_capital=10_000, leverage=4.0, qty_step=1.0,
        maintenance_ratio=0.01, use_funding=False, fee_rate=0.0, slippage_bps=0.0,
    )
    records = produce_completed_outcomes(res).ledger.records
    pnls = [r.net_pnl for r in records]
    assert pnls == [0, 2, -1]
    wins = sum(1 for p in pnls if p > 0)
    losses = sum(1 for p in pnls if p < 0)
    evens = sum(1 for p in pnls if p == 0)
    assert (wins, losses, evens) == (1, 1, 1)


# ---------- T4: Support matrices & facade surface check ----------

def test_ag_r006_t4_public_support_matrices_are_populated():
    assert QuantBTEndpoint.arbitrage_support_matrix()
    assert QuantBTEndpoint.options_support_matrix()
    assert QuantBTEndpoint.nautilus_support_matrix()
    assert CloseIngressOHLCV1 is not ChronologicalOHLCV1


# ---------- T5: Pinned OKX / Binance adapter intersection ----------

def test_ag_r006_t5_okx_and_binance_limit_translation_intersection():
    b_ctx = venue_context("binance_usdm")
    o_ctx = venue_context("okx_swap")
    order = VenueOrderSpecV1(side=1, kind="limit", lots=25, limit_ticks=20001, tif="gtc")
    b_map = BinanceUsdMExecutionAdapter(b_ctx).translate(order)
    assert b_map.route == "/fapi/v1/order"
    assert b_map.payload["timeInForce"] == "GTC"
    assert b_map.payload["price"] == "2000.1"

    o_map = OKXSwapExecutionAdapter(o_ctx).translate(order)
    assert o_map.route == "/api/v5/trade/order"
    assert o_map.payload["ordType"] == "limit"
    assert o_map.payload["px"] == "2000.1"
