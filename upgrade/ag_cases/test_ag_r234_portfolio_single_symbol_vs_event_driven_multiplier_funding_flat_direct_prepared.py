"""AG234 independent audit: Cross-route comparison between single-symbol
QuantBTEndpoint.event_driven_chronological (direct vs prepared via prepare_market
+ prepare_instruments, python & rust) and QuantBTEndpoint.portfolio
(native_portfolio) with multiplier=3.0 (!= 1), qty_step=1.0, funding_rate=0.001!

Timing contract documented upfront:
  - event_driven_chronological enters bar 1 open (100), pays funding at bar 1
    (100*3*0.001 = 0.300) and bar 2 (102*3*0.001 = 0.306), and exits bar 3
    open (104) before bar 3 funding -> equity = 10011.394.
  - portfolio enters after bar 1 funding, pays funding at bar 2 (0.306) and
    bar 3 (104*3*0.001 = 0.312), and exits flat at bar 3 -> equity = 10011.382.
  - Exact contract difference = +0.012 = (104 - 100) * 3 * 0.001!

Also checks below- vs above-lot-step threshold (w=0.002 -> 0 lots vs w=0.003 -> 1 lot),
future bar-4 close mutation (106 -> 200) prefix invariance, and portfolio
prepared_market guard rejection!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD]. Scope note [PARTIAL]: portfolio and
event_driven_chronological have distinct documented funding-bar timing contracts.
Seed: 20261234.
Route: QuantBTEndpoint.event_driven_chronological (python & rust, direct & prepared)
       + QuantBTEndpoint.portfolio (native_portfolio).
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

SEED = 20261234


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _bars(close4: float = 106.0) -> tuple[pd.DataFrame, tuple[int, ...]]:
    idx = pd.date_range("2026-01-01", periods=5, freq="8h", tz="UTC")
    df = pd.DataFrame(
        {
            "open": [100.0, 100.0, 102.0, 104.0, 106.0],
            "high": [101.0, 101.0, 103.0, 105.0, max(107.0, close4 + 1.0)],
            "low": [99.0, 99.0, 101.0, 103.0, min(105.0, close4 - 1.0)],
            "close": [100.0, 100.0, 102.0, 104.0, close4],
            "volume": [1000.0] * 5,
        },
        index=idx,
    )
    openings = tuple((idx - pd.Timedelta(hours=8)).asi8.tolist())
    return df, openings


def _compare_eq(got: list[float], exp: list[float]):
    assert len(got) == len(exp), (len(got), len(exp))
    for i, (g, e) in enumerate(zip(got, exp, strict=True)):
        assert g == pytest.approx(e, abs=1e-9), (i, g, e)


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag234_h1_event_driven_direct_vs_prepared_multiplier_funding_and_future_mutation(backend: str):
    df, openings = _bars(106.0)
    df_mut, _ = _bars(200.0)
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
        contract_size=3.0,
        qty_step=1.0,
        use_funding=True,
        funding_rate=0.001,
    )
    cmds = (
        replace(_command(df, 1, "buy1", side=OrderSide.BUY, kind=OrderType.MARKET, qty=1.0), symbol="A"),
        replace(_command(df, 3, "sell1", side=OrderSide.SELL, kind=OrderType.MARKET, qty=1.0), symbol="A"),
    )
    ed_dir = edc.simulate(data={"A": df}, symbols=["A"], order_commands=cmds)
    pm = edc.prepare_market({"A": df}, symbols=["A"])
    pi = edc.prepare_instruments(symbols=["A"], contract_size=3.0, leverage=10.0, fee_rate=0.0, qty_step=1.0)
    ed_prep = edc.simulate(symbols=["A"], prepared_market=pm, prepared_instruments=pi, order_commands=cmds)
    ed_mut = edc.simulate(data={"A": df_mut}, symbols=["A"], order_commands=cmds)

    # Independent Decimal oracle (multiplier=3, funding_rate=0.001):
    # b1: -100*3*0.001 = -0.300 -> 9999.700
    # b2: +2*3 - 102*3*0.001 = +5.694 -> 10005.394
    # b3: +2*3 (exit @104 before b3 funding) -> 10011.394
    exp = [float(D(x)) for x in ("10000", "9999.7", "10005.394", "10011.394", "10011.394")]
    got_dir = [float(x) for x in ed_dir.equity]
    got_prep = [float(x) for x in ed_prep.equity]
    got_mut = [float(x) for x in ed_mut.equity]
    _compare_eq(got_dir, exp)
    assert got_dir == got_prep
    assert got_dir == got_mut

    with pytest.raises(AssertionError):
        _compare_eq([*got_dir[:-1], got_dir[-1] + 0.01], exp)

    _record({"round": "AG234", "tag": "ENGINE", "route": f"edc_{backend}", "equity": got_dir, "prep_eq_dir": got_dir == got_prep})


def test_ag234_h2_h3_portfolio_lot_threshold_funding_diff_and_prepared_guard():
    df, _ = _bars(106.0)
    df_mut, _ = _bars(200.0)
    pf = QuantBTEndpoint.portfolio(
        portfolio_mode="longshort",
        backend="native_portfolio",
        initial_capital=10_000.0,
        leverage=1.0,
        fee_rate=0.0,
        slippage_bps=0.0,
        contract_size=3.0,
        qty_step=1.0,
        use_funding=True,
        funding_rate=0.001,
    )
    # Below lot step: 0.002 * 10000 = 200 < 300 (1 lot * 100 * 3) -> 0 lots
    sig_low = pd.DataFrame({"A": [0.0, 0.002, 0.002, 0.0, 0.0]}, index=df.index)
    r_low = pf.backtest(data={"A": df}, positions=sig_low)
    assert list(r_low.positions["Position_A"]) == [0.0] * 5
    _compare_eq([float(x) for x in r_low.equity], [10_000.0] * 5)

    # Above lot step: 0.003 * 10000 = 300 -> exact 1 lot
    sig_one = pd.DataFrame({"A": [0.0, 0.003, 0.003, 0.0, 0.0]}, index=df.index)
    r_one = pf.backtest(data={"A": df}, positions=sig_one)
    r_mut = pf.backtest(data={"A": df_mut}, positions=sig_one)
    assert list(r_one.positions["Position_A"]) == [0.0, 1.0, 1.0, 0.0, 0.0]

    # Independent Decimal oracle for portfolio timing:
    # b2: +2*3 - 102*3*0.001 = +5.694 -> 10005.694
    # b3: +2*3 - 104*3*0.001 = +5.688 -> 10011.382
    exp_pf = [float(D(x)) for x in ("10000", "10000", "10005.694", "10011.382", "10011.382")]
    got_pf = [float(x) for x in r_one.equity]
    _compare_eq(got_pf, exp_pf)
    assert got_pf == [float(x) for x in r_mut.equity]

    # Exact documented timing difference vs event_driven_chronological (10011.394 - 10011.382 = 0.012)
    timing_diff = D("10011.394") - D("10011.382")
    assert timing_diff == (D("104") - D("100")) * D("3") * D("0.001")

    # Guard: portfolio does not consume prepared_market/prepared_instruments
    pm = pf.prepare_market({"A": df}, symbols=["A"])
    pi = pf.prepare_instruments(symbols=["A"], contract_size=3.0, leverage=1.0, fee_rate=0.0, qty_step=1.0)
    with pytest.raises(ValueError, match="does not consume execution inputs"):
        pf.backtest(symbols=["A"], prepared_market=pm, prepared_instruments=pi, positions=sig_one)

    _record({"round": "AG234", "tag": "ENGINE+GUARD", "route": "portfolio", "equity": got_pf, "timing_diff": str(timing_diff)})
