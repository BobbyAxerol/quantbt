"""AG169 independent audit: Competing reduce-only orders with a REVERSAL in between across V4/V5
Python & Rust!
  - Entry LONG 2.0 @ 100.0 (bar 1).
  - Reversal SELL 4.0 @ 100.0? No: two competing reduce_only=True orders (a qty=2, b qty=1)
    plus priority swap (a before b vs b before a) verifying:
      * Only available inventory (2.0) is closed by reduce_only orders;
      * The excess reduce_only slice is clipped/rejected (NEVER flips position to short!);
      * Exact signed qty, fees, and final flat position (0.0);
      * Intervening reversal (SELL 3.0 non-reduce-only flips +2 -> -1) flips which reduce_only
        side is eligible to close the new short (-1.0)!
  - Real-output mutation control through SAME comparator helper.

Goal: quantbt-ag-a535935-r166-r170 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261169.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from tests.q12116.test_r3_b_chronology import _command

SEED = 20261169
FEE_RATE = 1.0 / 256.0


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_reduce_only(
    actual_fills: list[tuple[str, float, float]],
    actual_pos: float,
    actual_fees: float,
    exp_fills: list[tuple[str, float, float]],
    exp_pos: float,
    exp_fees: float,
) -> None:
    """Shared comparator for real outputs and mutated real outputs."""
    assert actual_fills == exp_fills, f"fills mismatch: {actual_fills} != {exp_fills}"
    assert actual_pos == pytest.approx(exp_pos, abs=1e-9), f"pos mismatch: {actual_pos} != {exp_pos}"
    assert actual_fees == pytest.approx(exp_fees, abs=1e-12), f"fees mismatch: {actual_fees} != {exp_fees}"


def _frame():
    idx = pd.DatetimeIndex([
        "2026-06-03T01:00:00Z",
        "2026-06-03T02:00:00Z",
        "2026-06-03T03:00:00Z",
        "2026-06-03T04:00:00Z",
    ]).as_unit("ns")
    openings = tuple(int(t) - 3_600_000_000_000 for t in idx.asi8)
    frame = pd.DataFrame(
        {
            "open":  [100.0, 100.0, 100.0, 100.0],
            "high":  [100.0, 100.0, 100.0, 100.0],
            "low":   [100.0, 100.0, 100.0, 100.0],
            "close": [100.0, 100.0, 100.0, 100.0],
        },
        index=idx,
    )
    return frame, openings


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("b_first", (False, True))
def test_ag169_h1_competing_reduce_only_priority_swap(version: int, backend: str, b_first: bool):
    """H1: Long 2.0 @ 100.0, then two reduce_only SELL IOC orders (ro_a qty=2, ro_b qty=1)
    compete at bar 2. Priority swap flips winner strictly:
      - a_first: ro_a fills 2.0, ro_b fills 0 (position 0.0, NEVER short!).
      - b_first: ro_b fills 1.0, ro_a clipped to 1.0 (position 0.0, NEVER short!)."""
    frame, openings = _frame()
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    ro_a = _command(frame, 2, "ro_a", side=OrderSide.SELL, qty=2.0, kind=OrderType.MARKET, tif=TimeInForce.IOC, reduce_only=True)
    ro_b = _command(frame, 2, "ro_b", side=OrderSide.SELL, qty=1.0, kind=OrderType.MARKET, tif=TimeInForce.IOC, reduce_only=True)
    entry = _command(frame, 1, "entry", side=OrderSide.BUY, qty=2.0, kind=OrderType.MARKET)
    orders = (entry, ro_b, ro_a) if b_first else (entry, ro_a, ro_b)

    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=cls(openings, "OHLC"),
        input_mode="orders", profile="audit", backend=backend,
        account=AccountConfig(2000.0, leverage=5.0),
        fee_rate=FEE_RATE, slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    res = ep.simulate(data=frame, symbols=["X"], order_commands=orders)
    got_fills = [(f.order_id, float(f.qty), float(f.price)) for f in res.fills]
    got_pos = float(res.positions.iloc[-1].iloc[0])
    got_fees = float(res.fees.sum())

    exp_fills = (
        [("entry", 2.0, 100.0), ("ro_b", 1.0, 100.0), ("ro_a", 1.0, 100.0)]
        if b_first
        else [("entry", 2.0, 100.0), ("ro_a", 2.0, 100.0)]
    )
    exp_fees = 400.0 * FEE_RATE
    _assert_reduce_only(got_fills, got_pos, got_fees, exp_fills, 0.0, exp_fees)

    # Real-output mutation check through SAME comparator
    with pytest.raises(AssertionError, match="pos mismatch"):
        _assert_reduce_only(got_fills, -1.0, got_fees, exp_fills, 0.0, exp_fees)

    _record({
        "round": "AG169",
        "v": version,
        "backend": backend,
        "b_first": b_first,
        "fills": got_fills,
        "final_pos": got_pos,
        "seed": SEED,
    })


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ag169_h2_reversal_between_reduce_only_orders(version: int, backend: str):
    """H2: Long 2.0 (bar 1), SELL 3.0 reversal flips +2 -> -1 (bar 2), then reduce_only SELL 1.0
    (wrong side for short -> 0 fills!) and reduce_only BUY 2.0 (clipped to 1.0 -> flat 0.0!)."""
    frame, openings = _frame()
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    orders = (
        _command(frame, 1, "entry", side=OrderSide.BUY, qty=2.0, kind=OrderType.MARKET),
        _command(frame, 2, "rev", side=OrderSide.SELL, qty=3.0, kind=OrderType.MARKET),
        _command(frame, 3, "ro_wrong", side=OrderSide.SELL, qty=1.0, kind=OrderType.MARKET, tif=TimeInForce.IOC, reduce_only=True),
        _command(frame, 3, "ro_close", side=OrderSide.BUY, qty=2.0, kind=OrderType.MARKET, tif=TimeInForce.IOC, reduce_only=True),
    )
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=cls(openings, "OHLC"),
        input_mode="orders", profile="audit", backend=backend,
        account=AccountConfig(2000.0, leverage=5.0),
        fee_rate=FEE_RATE, slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    res = ep.simulate(data=frame, symbols=["X"], order_commands=orders)
    got_fills = [(f.order_id, float(f.qty), float(f.price)) for f in res.fills]
    got_pos = float(res.positions.iloc[-1].iloc[0])
    got_fees = float(res.fees.sum())
    exp_fills = [("entry", 2.0, 100.0), ("rev", 3.0, 100.0), ("ro_close", 1.0, 100.0)]
    exp_fees = 600.0 * FEE_RATE
    _assert_reduce_only(got_fills, got_pos, got_fees, exp_fills, 0.0, exp_fees)
    _record({"round": "AG169", "case": f"reversal_v{version}_{backend}", "fills": got_fills, "seed": SEED})
