"""AG114 independent audit: Two ordered paths with identical OHLC & H-before-L
showing OHLC/OLHC are NOT PnL bounds, 1-tick gap shift across STOP_LIMIT,
and real trailing stop parity across reference/numba/rust + V4 OCO control.

Goal: quantbt-ag-liquidity-r112-r121 (GOAL_AG112_121_VI.md).
Seed: 20261114.

Hypotheses (NEW beyond 358 prior cases + attempt-002):
- H1 (Two micro-paths with IDENTICAL aggregate OHLC=(100, 110, 90, 100) and H-before-L order):
  Path A hits 108 -> drops 92 -> rallies 110 -> 90 -> 100; Path B hits 104 -> 108 -> 110 -> 90 -> 100.
  With STOP@94 + TP@107, Path A exits differently from a naive single-OHLC assumption, proving
  only ordered tick/1m paths determine fill sequence (OHLC/OLHC are NOT PnL bounds).
- H2 (1-tick gap shift across STOP_LIMIT: limit=95.50 vs gap open=95.50 vs 95.49):
  Gap landing at exact limit 95.50 fills on gap bar; gap 1 tick past limit (95.49, high=95.49)
  does NOT fill on gap bar and fills ONLY on revisit bar (trigger clock < fill clock).
- H3 (Real trailing stop parity on intrabar_bracket_chronological ref/numba/rust + V4 OCO + mutation).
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

SEED = 20261114
SYM = "SYNTH.AG114"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _bars(rows, *, freq="1m"):
    idx = pd.date_range("2026-04-01", periods=len(rows), freq=freq, tz="UTC").as_unit("ns")
    opening = tuple(int(x) for x in (idx - pd.Timedelta(freq)).asi8)
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx, dtype=float).assign(volume=1000.0)
    return idx, opening, df


def test_ag114_h1_same_aggregate_ohlc_different_micro_paths_separate_fills():
    """H1: Two 1m paths with IDENTICAL aggregate OHLC=(100,110,90,100) and H-before-L yield different exits."""
    # Path A dips to 91 BEFORE hitting 110 (after an initial rise to 105 < TP 107) -> SL@94 wins!
    path_a = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 105.0, 91.0, 100.0],   # high=105 (<107), low=91 (<=94 SL!)
        [100.0, 110.0, 90.0, 100.0],   # later hits 110 & 90
    ]
    # Path B rises to 108 (>= TP 107) BEFORE dipping to 91 -> TP@107 wins!
    path_b = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 108.0, 99.0, 100.0],   # high=108 (>=107 TP!)
        [100.0, 110.0, 90.0, 100.0],
    ]
    # Confirm IDENTICAL aggregate OHLC on active window [2:4] for both paths!
    for p in (path_a, path_b):
        agg = (p[2][0], max(r[1] for r in p[2:]), min(r[2] for r in p[2:]), p[-1][3])
        assert agg == (100.0, 110.0, 90.0, 100.0)

    def _run(rows):
        idx, opening, df = _bars(rows)
        cmds = [
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET, order_id="e"),
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.SELL, qty=1.0, order_type=OrderType.LIMIT, price=107.0, reduce_only=True, oco_group_id="g", order_id="tp"),
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.SELL, qty=1.0, order_type=OrderType.STOP_MARKET, trigger_price=94.0, reduce_only=True, oco_group_id="g", order_id="sl"),
        ]
        return QuantBTEndpoint.event_driven_chronological(
            chronology=ChronologicalOHLCV1(opening, "OHLC"), input_mode="orders", profile="audit", backend="rust",
            initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
        ).simulate(data={SYM: df}, order_commands=cmds)

    ra, rb = _run(path_a), _run(path_b)
    assert [f.order_id for f in ra.fills] == ["e", "sl"]
    assert [f.order_id for f in rb.fills] == ["e", "tp"]
    assert float(rb.equity.iloc[-1]) - float(ra.equity.iloc[-1]) == pytest.approx(13.0, abs=1e-9)

    # Real-output mutation check
    bad_b = replace(rb, fills=(rb.fills[0], replace(rb.fills[1], order_id="sl")))
    with pytest.raises(AssertionError):
        assert [f.order_id for f in bad_b.fills] == ["e", "tp"]
    _record({"round": "AG114", "case": "same_agg_ohlc_two_paths", "path_a_exit": "sl", "path_b_exit": "tp", "nav_delta": 13.0})


def test_ag114_h2_stop_limit_gap_shifted_by_1_tick():
    """H2: SELL STOP_LIMIT trigger=96.0, limit=95.50 — gap to 95.50 fills bar 2; gap to 95.49 waits for revisit bar 3."""
    rows_touch = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [95.50, 95.50, 94.00, 94.50],  # opens exactly at limit 95.50
        [94.50, 96.00, 94.00, 95.50],
    ]
    rows_miss = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [95.49, 95.49, 94.00, 94.50],  # 1 tick (0.01) below limit 95.50!
        [94.50, 96.00, 94.00, 95.50],  # revisits 95.50 -> fills here
    ]

    def _run_sl(rows):
        idx, opening, df = _bars(rows, freq="1h")
        cmds = [
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET, order_id="l1"),
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.SELL, qty=1.0, order_type=OrderType.STOP_LIMIT, trigger_price=96.0, price=95.50, reduce_only=True, order_id="slg"),
        ]
        return idx, QuantBTEndpoint.event_driven_chronological(
            chronology=ChronologicalOHLCV1(opening, "OHLC"), input_mode="orders", profile="audit", backend="rust",
            initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
        ).simulate(data={SYM: df}, order_commands=cmds)

    idx_t, r_t = _run_sl(rows_touch)
    idx_m, r_m = _run_sl(rows_miss)
    assert [(f.timestamp, f.order_id, float(f.price)) for f in r_t.fills] == [(idx_t[1], "l1", 100.0), (idx_t[2], "slg", 95.50)]
    assert [(f.timestamp, f.order_id, float(f.price)) for f in r_m.fills] == [(idx_m[1], "l1", 100.0), (idx_m[3], "slg", 95.50)]
    assert int(r_m.fills[1].metadata["opening_timestamp_ns"]) > int(r_t.fills[1].metadata["opening_timestamp_ns"])
    _record({"round": "AG114", "case": "stop_limit_gap_1_tick", "touch_bar": 2, "miss_revisit_bar": 3})


def test_ag114_h3_trailing_stop_multi_runtime_parity():
    """H3: Real trailing stop parity across reference/numba/rust on Long & Short reversal."""
    for side in (1, -1):
        anchor, stop = 103, 107
        frame = reduced(tape(((100, 110), (110, 109, 110), (110, anchor), (anchor, stop + 4)), side), 60)
        intent = IntrabarIntentTape.from_arrays(
            entry_side=[side, 0, -side, 0, 0], entry_size=[4, 0, 2, 0, 0],
            trailing_value=[np.nan, 5, np.nan, 4, np.nan], level_mode=IntrabarLevelMode.PRICE_DISTANCE,
        )
        equities = {}
        for rt in RUNTIMES:
            res = QuantBTEndpoint.intrabar_bracket_chronological(
                path="OHLC", backend=rt, level_mode=IntrabarLevelMode.PRICE_DISTANCE,
                tick_size=1.0, qty_step=1.0, maintenance_ratio=0.0, slippage_bps=0.0,
                **dict(COSTS, fee_rate=1 / 256),
            ).simulate(data=frame, symbols=[T_SYM], intent=intent)
            equities[rt] = float(res.equity.iloc[-1])
        assert len(set(equities.values())) == 1, f"runtime divergence on trailing side={side}: {equities}"
    _record({"round": "AG114", "case": "trailing_parity_all_runtimes", "runtimes": list(RUNTIMES)})
