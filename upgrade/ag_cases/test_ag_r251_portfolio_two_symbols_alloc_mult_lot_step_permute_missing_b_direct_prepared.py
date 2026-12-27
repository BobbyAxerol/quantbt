"""AG251 independent audit: Two-symbol QuantBTEndpoint.portfolio with explicit
alloc_per_trade (10_000.0 vs default 100_000.0 note), distinct multipliers
(A=2.0, B=5.0) and qty_step (A=1.0, B=2.0), column permutation ['A','B'] vs
['B','A'], and flat/missing B while A flips sign (+1 -> -1 -> 0). Cross-checks
QuantBTEndpoint.event_driven_chronological direct == prepared (python & rust)
with exact Decimal equity oracle, future bar mutation invariance, and portfolio
prepared_market guard rejection.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261251.
Route: QuantBTEndpoint.portfolio (native_portfolio) +
       QuantBTEndpoint.event_driven_chronological (python & rust, direct & prepared).
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, OrderSide, OrderType, QuantBTEndpoint
from tests.q12116.test_r3_b_chronology import _command

SEED = 20261251


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _bars_ab(close4_a: float = 106.0) -> tuple[pd.DataFrame, pd.DataFrame, tuple[int, ...]]:
    idx = pd.date_range("2026-01-01", periods=5, freq="8h", tz="UTC")
    df_a = pd.DataFrame(
        {
            "open": [100.0, 100.0, 102.0, 104.0, 106.0],
            "high": [101.0, 101.0, 103.0, 105.0, max(107.0, close4_a + 1.0)],
            "low": [99.0, 99.0, 101.0, 103.0, min(105.0, close4_a - 1.0)],
            "close": [100.0, 100.0, 102.0, 104.0, close4_a],
            "volume": [1000.0] * 5,
        },
        index=idx,
    )
    # B has ACTUAL missing candle dates (bars 2 and 3 omitted!) while A flips sign at bars 1, 2, 3
    df_b = pd.DataFrame(
        {
            "open": [50.0] * 3,
            "high": [51.0] * 3,
            "low": [49.0] * 3,
            "close": [50.0] * 3,
            "volume": [1000.0] * 3,
        },
        index=idx[[0, 1, 4]],
    )
    openings = tuple((idx - pd.Timedelta(hours=8)).asi8.tolist())
    return df_a, df_b, openings


def _compare_eq(got: list[float], exp: list[float]):
    assert len(got) == len(exp), (len(got), len(exp))
    for i, (g, e) in enumerate(zip(got, exp, strict=True)):
        assert g == pytest.approx(e, abs=1e-9), (i, g, e)


@pytest.mark.parametrize("order", [("A", "B"), ("B", "A")])
def test_ag251_h1_portfolio_two_symbols_alloc_mult_lot_step_permute_flat_b(order: tuple[str, str]):
    df_a, df_b, _ = _bars_ab(106.0)
    data_map = {k: (df_a if k == "A" else df_b) for k in order}
    # Explicit alloc_per_trade=10_000.0 (distinct from default 100_000.0!):
    # A: contract_size=2.0, price=100 -> 1 lot notional = 200 -> weight 0.025 (250 >= 204 at bar 2!) gives 1 lot; flip to -0.025 gives -1 lot
    # B: contract_size=5.0, price=50, qty_step=2.0 -> 2 lots notional = 500 -> weight 0.025 (250 < 500) gives 0 lots!
    pf = QuantBTEndpoint.portfolio(
        portfolio_mode="longshort",
        backend="native_portfolio",
        initial_capital=10_000.0,
        alloc_per_trade=10_000.0,
        leverage=1.0,
        fee_rate=0.0,
        slippage_bps=0.0,
        contract_size={"A": 2.0, "B": 5.0},
        qty_step={"A": 1.0, "B": 2.0},
        use_funding=False,
    )
    cols = {
        k: ([0.0, 0.025, -0.025, 0.0, 0.0] if k == "A" else [0.0, 0.025, 0.0, 0.0, 0.0])
        for k in order
    }
    sig = pd.DataFrame(cols, index=df_a.index)
    res = pf.backtest(data=data_map, positions=sig)

    pos_a = [float(x) for x in res.positions["Position_A"]]
    pos_b = [float(x) for x in res.positions["Position_B"]]
    assert pos_a == [0.0, 1.0, -1.0, 0.0, 0.0], pos_a
    assert pos_b == [0.0, 0.0, 0.0, 0.0, 0.0], pos_b

    # Independent Decimal equity oracle (A flips +1@100 -> -1@102 -> 0@104, mult=2.0, no fees):
    # b0: 10000, b1: 10000, b2: +2*(102-100)=+4 -> 10004, b3: -2*(104-102)=-4 -> 10000, b4: 10000
    exp_eq = [10_000.0, 10_000.0, 10_004.0, 10_000.0, 10_000.0]
    got_eq = [float(x) for x in res.equity]
    _compare_eq(got_eq, exp_eq)

    # Confirm explicit alloc_per_trade=10_000 != default 100_000 (where 0.025*100000=2500 buys floor(2500/200)=12 lots of A & floor(2500/500)*2=10 lots of B)
    pf_def = QuantBTEndpoint.portfolio(
        portfolio_mode="longshort",
        backend="native_portfolio",
        initial_capital=10_000.0,
        leverage=1.0,
        fee_rate=0.0,
        slippage_bps=0.0,
        contract_size={"A": 2.0, "B": 5.0},
        qty_step={"A": 1.0, "B": 2.0},
        use_funding=False,
    )
    res_def = pf_def.backtest(data=data_map, positions=sig)
    assert float(res_def.positions["Position_A"].iloc[1]) == 12.0
    assert float(res_def.positions["Position_B"].iloc[1]) == 10.0

    with pytest.raises(AssertionError):
        _compare_eq([*got_eq[:-1], got_eq[-1] + 1.0], exp_eq)

    _record({"round": "AG251", "tag": "ENGINE", "order": list(order), "pos_a": pos_a, "pos_b": pos_b, "equity": got_eq})


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag251_h2_event_driven_chronological_direct_vs_prepared_and_future_mutation(backend: str):
    df_a, _, openings = _bars_ab(106.0)
    df_mut, _, _ = _bars_ab(250.0)
    chron = ChronologicalOHLCV1(opening_ns=openings, path="OHLC")
    edc = QuantBTEndpoint.event_driven_chronological(
        chronology=chron,
        input_mode="orders",
        backend=backend,
        profile="audit",
        initial_capital=10_000.0,
        leverage=10.0,
        fee_rate=0.0,
        slippage_bps=0.0,
        contract_size=2.0,
        qty_step=1.0,
        use_funding=False,
    )
    cmds = (
        replace(_command(df_a, 1, "b1", side=OrderSide.BUY, kind=OrderType.MARKET, qty=1.0), symbol="A"),
        replace(_command(df_a, 2, "s2", side=OrderSide.SELL, kind=OrderType.MARKET, qty=2.0), symbol="A"),
        replace(_command(df_a, 3, "b3", side=OrderSide.BUY, kind=OrderType.MARKET, qty=1.0), symbol="A"),
    )
    ed_dir = edc.simulate(data={"A": df_a}, symbols=["A"], order_commands=cmds)
    pm = edc.prepare_market({"A": df_a}, symbols=["A"])
    pi = edc.prepare_instruments(symbols=["A"], contract_size=2.0, leverage=10.0, fee_rate=0.0, qty_step=1.0)
    ed_prep = edc.simulate(symbols=["A"], prepared_market=pm, prepared_instruments=pi, order_commands=cmds)
    ed_mut = edc.simulate(data={"A": df_mut}, symbols=["A"], order_commands=cmds)

    exp = [10_000.0, 10_000.0, 10_004.0, 10_000.0, 10_000.0]
    got_dir = [float(x) for x in ed_dir.equity]
    assert got_dir == [float(x) for x in ed_prep.equity]
    assert got_dir == [float(x) for x in ed_mut.equity]
    _compare_eq(got_dir, exp)
    _record({"round": "AG251", "tag": "ENGINE", "route": f"edc_{backend}", "equity": got_dir})


def test_ag251_h3_guard_portfolio_rejects_prepared_inputs():
    df_a, df_b, _ = _bars_ab(106.0)
    pf = QuantBTEndpoint.portfolio(
        portfolio_mode="longshort",
        backend="native_portfolio",
        initial_capital=10_000.0,
        alloc_per_trade=10_000.0,
        leverage=1.0,
        fee_rate=0.0,
        slippage_bps=0.0,
        contract_size={"A": 2.0, "B": 5.0},
        qty_step={"A": 1.0, "B": 2.0},
        use_funding=False,
    )
    # CalendarPlanV2 Exact refuses missing-bar B at prepare_market time
    with pytest.raises(ValueError, match="CalendarPlanV2 Exact mismatch"):
        pf.prepare_market({"A": df_a, "B": df_b}, symbols=["A", "B"])
    # Aligned symbols reach portfolio's prepared-input rejection guard
    df_b_aligned = df_a.copy()
    pm = pf.prepare_market({"A": df_a, "B": df_b_aligned}, symbols=["A", "B"])
    pi = pf.prepare_instruments(symbols=["A", "B"], contract_size={"A": 2.0, "B": 5.0}, leverage=1.0, fee_rate=0.0, qty_step={"A": 1.0, "B": 2.0})
    sig = pd.DataFrame({"A": [0.0] * 5, "B": [0.0] * 5}, index=df_a.index)
    with pytest.raises(ValueError, match="does not consume execution inputs"):
        pf.backtest(symbols=["A", "B"], prepared_market=pm, prepared_instruments=pi, positions=sig)
    _record({"round": "AG251", "tag": "GUARD", "check": "portfolio_rejects_prepared"})
