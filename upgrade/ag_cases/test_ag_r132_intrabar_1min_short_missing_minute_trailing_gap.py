"""AG132 independent audit: Strict 1min BAR1M intrabar re-check of AG114 H1 (fixing '1m'->'1min'!)
for BOTH Long and symmetric Short paths, missing full minute jump, and trailing/gap parity
across reference/numba/rust.

Goal: RETEST_AG81_107_AND_AG130_133_VI.md (per Codex REVIEW 09:21:31Z).
Pinned runtime: 374ab03 / native fix2 ELF 6c2f5566.
Seed: 20261132.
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

SEED = 20261132
SYM = "SYNTH.AG132"
MINUTE_NS = 60_000_000_000


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _strict_1min(rows):
    idx = pd.date_range("2026-04-01 00:00:00", periods=len(rows), freq="1min", tz="UTC").as_unit("ns")
    diffs = np.diff(idx.asi8)
    assert np.all(diffs == MINUTE_NS), f"expected exact 60s diffs, got {diffs}"
    opening = tuple(int(x) for x in (idx - pd.Timedelta("1min")).asi8)
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx, dtype=float).assign(volume=1000.0)
    for i in range(1, len(rows)):
        assert df["open"].iloc[i] == df["close"].iloc[i - 1], f"Open!=prev Close at {i}"
    return idx, opening, df


@pytest.mark.parametrize("side", ["long", "short"])
def test_ag132_h1_ag114_recheck_strict_1min_long_and_short(side: str):
    """H1: AG114 H1 re-run with strict freq='1min' (60s diffs, Open==prev Close) on BOTH Long & Short."""
    if side == "long":
        path_a = [[100, 100, 100, 100], [100, 100, 100, 100], [100, 105, 91, 100], [100, 110, 90, 100]]
        path_b = [[100, 100, 100, 100], [100, 100, 100, 100], [100, 108, 99, 100], [100, 110, 90, 100]]
        e_side, x_side, tp_px, sl_px, exp_delta = OrderSide.BUY, OrderSide.SELL, 107.0, 94.0, 13.0
    else:
        path_a = [[100, 100, 100, 100], [100, 100, 100, 100], [100, 109, 95, 100], [100, 110, 90, 100]]
        path_b = [[100, 100, 100, 100], [100, 100, 100, 100], [100, 101, 92, 100], [100, 110, 90, 100]]
        e_side, x_side, tp_px, sl_px, exp_delta = OrderSide.SELL, OrderSide.BUY, 93.0, 106.0, 13.0

    for p in (path_a, path_b):
        agg = (p[2][0], max(r[1] for r in p[2:]), min(r[2] for r in p[2:]), p[-1][3])
        assert agg == (100, 110, 90, 100)

    def _run(rows):
        idx, opening, df = _strict_1min(rows)
        cmds = [
            OrderCommand(timestamp=idx[1], symbol=SYM, side=e_side, qty=1.0, order_type=OrderType.MARKET, order_id="e"),
            OrderCommand(timestamp=idx[1], symbol=SYM, side=x_side, qty=1.0, order_type=OrderType.LIMIT, price=tp_px, reduce_only=True, oco_group_id="g", order_id="tp"),
            OrderCommand(timestamp=idx[1], symbol=SYM, side=x_side, qty=1.0, order_type=OrderType.STOP_MARKET, trigger_price=sl_px, reduce_only=True, oco_group_id="g", order_id="sl"),
        ]
        return QuantBTEndpoint.event_driven_chronological(
            chronology=ChronologicalOHLCV1(opening, "OHLC"), input_mode="orders", profile="audit", backend="rust",
            initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
        ).simulate(data={SYM: df}, order_commands=cmds)

    ra, rb = _run(path_a), _run(path_b)
    assert [f.order_id for f in ra.fills] == ["e", "sl"]
    assert [f.order_id for f in rb.fills] == ["e", "tp"]
    assert float(rb.equity.iloc[-1]) - float(ra.equity.iloc[-1]) == pytest.approx(exp_delta, abs=1e-9)

    bad_b = replace(rb, fills=(rb.fills[0], replace(rb.fills[1], order_id="sl")))
    with pytest.raises(AssertionError):
        assert [f.order_id for f in bad_b.fills] == ["e", "tp"]
    _record({"round": "AG132", "side": side, "minute_ns": MINUTE_NS, "nav_delta": exp_delta})


def test_ag132_h2_missing_full_minute_explicit_clock_no_fabricated_bar():
    """H2: Dropping minute 2 creates a 2-minute jump; chronological engine keeps exact bar count with zero fabricated bar."""
    base_idx = pd.date_range("2026-04-01 02:00:00", periods=5, freq="1min", tz="UTC").as_unit("ns")
    gapped_idx = base_idx.delete(2)  # 02:00, 02:01, [missing 02:02], 02:03, 02:04
    assert int(gapped_idx[2].value - gapped_idx[1].value) == 2 * MINUTE_NS
    opening = tuple(int(x) for x in (gapped_idx - pd.Timedelta("1min")).asi8)
    df = pd.DataFrame(
        [[100, 100, 100, 100], [100, 101, 99, 100], [100, 102, 95, 101], [101, 103, 100, 102]],
        columns=["open", "high", "low", "close"], index=gapped_idx, dtype=float,
    ).assign(volume=1000.0)
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening, "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
    ).simulate(
        data={SYM: df},
        order_commands=[OrderCommand(timestamp=gapped_idx[1], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET, order_id="e")],
    )
    assert len(res.equity) == 4
    assert list(res.equity.index) == list(gapped_idx)
    _record({"round": "AG132", "case": "missing_full_minute", "bars_out": len(res.equity)})


def test_ag132_h3_trailing_and_post_entry_gap_parity_long_short():
    """H3: Trailing stop parity across reference/numba/rust on both Long & Short with post-entry reversal."""
    for side in (1, -1):
        frame = reduced(tape(((100, 110), (110, 109, 110), (110, 103), (103, 111)), side), 60)
        intent = IntrabarIntentTape.from_arrays(
            entry_side=[side, 0, -side, 0, 0], entry_size=[4, 0, 2, 0, 0],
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
        assert len(set(eqs.values())) == 1, f"divergence side={side}: {eqs}"
    _record({"round": "AG132", "case": "trailing_parity_long_short", "runtimes": list(RUNTIMES)})
