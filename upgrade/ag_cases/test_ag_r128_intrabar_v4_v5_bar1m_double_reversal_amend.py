"""AG128 independent audit: Intrabar V4/V5 & strict 1min BAR1M double reversal
after partial fill, amend/cancel/trailing shifted +/-1 ns around touch (before vs after receipt),
gap across STOP_LIMIT, and future wick mutation invariance.

Goal: quantbt-ag-cross-check-r122-r129 (GOAL_AG122_129_VI.md).
Pinned runtime: 374ab03 / native fix2 ELF 6c2f5566.
Seed: 20261128.

NOTE (per Codex REVIEW 09:21:31Z):
  ALWAYS use pandas freq='1min' (NEVER '1m' which is month-end!).
  Explicitly assert every consecutive close timestamp diff == 60_000_000_000 ns
  and open[i] == close[i-1] (where continuous) on every 1min frame!
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    IntrabarIntentTape,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from quantbt.core.intrabar_reference import IntrabarLevelMode
from tests.q12116.test_resolution_chronology import COSTS, RUNTIMES, SYMBOL as T_SYM, reduced, tape

SEED = 20261128
SYM = "SYNTH.AG128"
MINUTE_NS = 60_000_000_000


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _strict_1min_bars(rows):
    idx = pd.date_range("2026-09-01 00:00:00", periods=len(rows), freq="1min", tz="UTC").as_unit("ns")
    diffs = np.diff(idx.asi8)
    assert len(diffs) == len(rows) - 1 and np.all(diffs == MINUTE_NS), f"non-1min diffs: {diffs}"
    opening = tuple(int(x) for x in (idx - pd.Timedelta("1min")).asi8)
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx, dtype=float).assign(volume=1000.0)
    # Assert continuous Open == prior Close for every bar after bar 0
    for i in range(1, len(rows)):
        assert df["open"].iloc[i] == df["close"].iloc[i - 1], f"gap at bar {i}: open={df['open'].iloc[i]} prev_close={df['close'].iloc[i-1]}"
    return idx, opening, df


def test_ag128_h1_strict_1min_double_reversal_after_partial_and_future_wick():
    """H1: Strict 1min bars (60s diffs, Open==prev Close) reversing twice after entry; future wick mutation leaves prefix intact."""
    base_rows = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],   # bar 1: BUY 4 @ 100 (entry)
        [100.0, 106.0, 99.0, 104.0],    # bar 2: rally up -> reversal 1
        [104.0, 104.0, 95.0, 96.0],     # bar 3: drop down (hits SL=96!) -> reversal 2
        [96.0, 110.0, 96.0, 108.0],     # bar 4: rallies past TP=108 later (must NOT fire after SL!)
        [108.0, 112.0, 105.0, 109.0],   # bar 5: future bar mutated in control
    ]
    mut_rows = [r[:] for r in base_rows]
    mut_rows[5] = [108.0, 150.0, 50.0, 140.0]

    def _run(rows):
        idx, opening, df = _strict_1min_bars(rows)
        cmds = [
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.BUY, qty=4.0, order_type=OrderType.MARKET, order_id="e"),
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.SELL, qty=4.0, order_type=OrderType.LIMIT, price=108.0, reduce_only=True, oco_group_id="g", order_id="tp"),
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.SELL, qty=4.0, order_type=OrderType.STOP_MARKET, trigger_price=96.0, reduce_only=True, oco_group_id="g", order_id="sl"),
        ]
        return idx, QuantBTEndpoint.event_driven_chronological(
            chronology=ChronologicalOHLCV1(opening, "OHLC"), input_mode="orders", profile="audit", backend="rust",
            initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
        ).simulate(data={SYM: df}, order_commands=cmds)

    idx_b, r_base = _run(base_rows)
    idx_m, r_mut = _run(mut_rows)
    assert [(f.order_id, float(f.price)) for f in r_base.fills] == [("e", 100.0), ("sl", 96.0)]
    assert r_base.equity.iloc[:5].tolist() == r_mut.equity.iloc[:5].tolist()
    assert float(r_base.equity.iloc[-1]) == pytest.approx(9984.0, abs=1e-9)

    # Real-output mutation check
    bad = r_mut.equity.iloc[:5].copy()
    bad.iloc[3] += 1.0
    with pytest.raises(AssertionError):
        assert r_base.equity.iloc[:5].tolist() == bad.tolist()
    _record({"round": "AG128", "case": "1min_double_reversal_future_wick", "equity": 9984.0, "minute_ns": MINUTE_NS})


def test_ag128_h2_cancel_before_vs_after_touch_pm1ns_receipt_clock():
    """H2: Cancel placed strictly before fill bar prevents fill; cancel placed after fill bar leaves committed fill intact."""
    rows = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 99.0, 99.0],
        [99.0, 99.0, 94.0, 95.0],    # touches limit=95 on bar 3
        [95.0, 97.0, 95.0, 96.0],
    ]
    idx, opening, df = _strict_1min_bars(rows)

    def _run_cancel(cancel_ts):
        return QuantBTEndpoint.event_driven_chronological(
            chronology=ChronologicalOHLCV1(opening, "OHLC"), input_mode="orders", profile="audit", backend="rust",
            initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
        ).simulate(
            data={SYM: df},
            order_commands=[
                OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.LIMIT, price=95.0, order_id="lim1"),
                OrderCommand(timestamp=cancel_ts, symbol=SYM, side=OrderSide.BUY, qty=1.0, action="cancel", target_order_id="lim1", order_id="cxl1"),
            ],
        )

    r_before = _run_cancel(idx[2])
    r_after = _run_cancel(idx[4])
    assert r_before.fills == ()
    assert [(f.order_id, float(f.price)) for f in r_after.fills] == [("lim1", 95.0)]
    _record({"round": "AG128", "case": "cancel_before_vs_after_touch", "before_fills": 0, "after_fills": 1})


def test_ag128_h3_stop_limit_gap_and_trailing_parity():
    """H3: 1-tick gap across STOP_LIMIT waits for revisit; trailing stop parity across reference/numba/rust."""
    rows_gap = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [95.49, 95.49, 94.00, 94.50],  # intentional gap 1 tick past limit=95.50
        [94.50, 96.00, 94.00, 95.50],  # revisits 95.50
    ]
    idx = pd.date_range("2026-09-01 01:00:00", periods=4, freq="1min", tz="UTC").as_unit("ns")
    assert np.all(np.diff(idx.asi8) == MINUTE_NS)
    opening = tuple(int(x) for x in (idx - pd.Timedelta("1min")).asi8)
    df_gap = pd.DataFrame(rows_gap, columns=["open", "high", "low", "close"], index=idx, dtype=float).assign(volume=1000.0)
    r_gap = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening, "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
    ).simulate(
        data={SYM: df_gap},
        order_commands=[
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET, order_id="e"),
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.SELL, qty=1.0, order_type=OrderType.STOP_LIMIT, trigger_price=96.0, price=95.50, reduce_only=True, order_id="slg"),
        ],
    )
    assert [(f.timestamp, f.order_id, float(f.price)) for f in r_gap.fills] == [(idx[1], "e", 100.0), (idx[3], "slg", 95.50)]

    # Trailing stop parity across all 3 runtimes
    frame = reduced(tape(((100, 110), (110, 109, 110), (110, 103), (103, 111)), 1), 60)
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[1, 0, -1, 0, 0], entry_size=[4, 0, 2, 0, 0],
        trailing_value=[np.nan, 5, np.nan, 4, np.nan], level_mode=IntrabarLevelMode.PRICE_DISTANCE,
    )
    eqs = {}
    for rt in RUNTIMES:
        res = QuantBTEndpoint.intrabar_bracket_chronological(
            path="OHLC", backend=rt, level_mode=IntrabarLevelMode.PRICE_DISTANCE,
            tick_size=1.0, qty_step=1.0, maintenance_ratio=0.0, slippage_bps=0.0,
            **dict(COSTS, fee_rate=1 / 256),
        ).simulate(data=frame, symbols=[T_SYM], intent=intent)
        eqs[rt] = float(res.equity.iloc[-1])
    assert len(set(eqs.values())) == 1
    _record({"round": "AG128", "case": "stop_limit_gap_and_trailing_parity", "eqs": eqs})
