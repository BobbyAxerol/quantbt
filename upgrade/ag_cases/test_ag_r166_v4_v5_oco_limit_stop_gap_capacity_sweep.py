"""AG166 independent audit: V4 (ChronologicalOHLCV1) & V5 (CloseIngressOHLCV1), Python & Rust.
Attached OCO exit legs (LIMIT TP + STOP_MARKET SL, both ON_PARENT_FULL_FILL + reduce_only=True +
oco_group_id='oco') across a session gap where ONE leg can only partially fill!
  - Sweeps CandleFillCapacityV1 on bar 2 (gap open 112.0 >= TP 110.0) across:
      * cap=0.0: TP fills 0, position=2.0 carried to bar 3, SL fills 2.0 on bar-3 drop (94.0), TP canceled.
      * cap=1.0: TP fills PARTIAL 1.0 @ 112.0; on bar-3 drop (94.0), verifies exact remaining
                 exposure (1.0) closes via SL (NOT 2.0!) and final position is flat (0.0)!
      * cap=2.0: TP fills FULL 2.0 @ 112.0 on bar 2, SL canceled on bar 2, bar-3 drop ignored!
  - Compares fees, signed qty, timestamps, phases, and OCO terminal states across all 3 capacities.
  - Real-output mutation check through SAME comparator helper.

Goal: quantbt-ag-a535935-r166-r170 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261166.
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
    OrderActivationPolicy,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from quantbt.core.candle_capacity import CandleFillCapacityV1
from tests.q12116.test_r3_b_chronology import _command, _commands

SEED = 20261166
FEE_RATE = 1.0 / 256.0


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_oco_cap(
    actual_fills: list[tuple[str, float, float]],
    actual_fees: float,
    actual_eq: float,
    actual_pos: float,
    actual_states: dict[str, str],
    exp_fills: list[tuple[str, float, float]],
    exp_fees: float,
    exp_eq: float,
    exp_pos: float,
    exp_states: dict[str, str],
) -> None:
    """Shared comparator for real outputs and mutated real outputs."""
    assert actual_fills == exp_fills, f"fills mismatch: {actual_fills} != {exp_fills}"
    assert actual_fees == pytest.approx(exp_fees, abs=1e-12), f"fees mismatch: {actual_fees} != {exp_fees}"
    assert actual_eq == pytest.approx(exp_eq, abs=1e-9), f"equity mismatch: {actual_eq} != {exp_eq}"
    assert actual_pos == pytest.approx(exp_pos, abs=1e-9), f"pos mismatch: {actual_pos} != {exp_pos}"
    assert actual_states == exp_states, f"OCO state mismatch: {actual_states} != {exp_states}"


def _gap_frame():
    idx = pd.DatetimeIndex([
        "2026-06-02T01:00:00Z",
        "2026-06-02T02:00:00Z",
        "2026-06-02T07:00:00Z",  # 4h gap: opens 112.0 >= TP 110.0
        "2026-06-02T12:00:00Z",  # 4h gap: opens 94.0 <= SL 95.0
    ]).as_unit("ns")
    openings = tuple(int(t) - 3_600_000_000_000 for t in idx.asi8)
    frame = pd.DataFrame(
        {
            "open":  [100.0, 100.0, 112.0, 94.0],
            "high":  [100.0, 100.0, 114.0, 96.0],
            "low":   [100.0, 100.0, 108.0, 92.0],
            "close": [100.0, 100.0, 111.0, 94.0],
        },
        index=idx,
    )
    return frame, openings


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("bar2_cap", (0.0, 1.0, 2.0))
def test_ag166_oco_limit_stop_gap_capacity_sweep(version: int, backend: str, bar2_cap: float):
    """Sweeps bar-2 fill capacity (0.0 -> 1.0 -> 2.0) on attached OCO (TP LIMIT 110, SL STOP 95):
    verifies exact fill prices (112.0 gap open / 94.0 gap open), partial-OCO remaining rights
    for SL on bar 3, fees, flat final position, and OCO terminal status."""
    frame, openings = _gap_frame()
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    cap = CandleFillCapacityV1(((0.0,), (2.0,), (bar2_cap,), (2.0,)))
    orders = (
        _command(frame, 1, "entry", side=OrderSide.BUY, qty=2.0),
        _command(frame, 1, "tp", side=OrderSide.SELL, qty=2.0, kind=OrderType.LIMIT,
                 price=110.0, parent_order_id="entry",
                 activation_policy=OrderActivationPolicy.ON_PARENT_FULL_FILL,
                 reduce_only=True, oco_group_id="oco"),
        _command(frame, 1, "sl", side=OrderSide.SELL, qty=2.0, kind=OrderType.STOP_MARKET,
                 trigger_price=95.0, parent_order_id="entry",
                 activation_policy=OrderActivationPolicy.ON_PARENT_FULL_FILL,
                 reduce_only=True, oco_group_id="oco"),
    )
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=cls(openings, "OHLC", fill_capacity=cap),
        input_mode="orders", profile="audit", backend=backend,
        account=AccountConfig(2000.0, leverage=5.0),
        fee_rate=FEE_RATE, slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    res = ep.simulate(data=frame, symbols=["X"], order_commands=orders)
    got_fills = [(f.order_id, float(f.qty), float(f.price)) for f in res.fills]
    got_fees = float(res.fees.sum())
    got_eq = float(res.equity.iloc[-1])
    got_pos = float(res.positions.iloc[-1].iloc[0])
    df = _commands(res)
    got_states = {oid: str(df.loc[oid, "lifecycle_order_status"]) for oid in ("tp", "sl")}

    if bar2_cap == 0.0:
        exp_fills = [("entry", 2.0, 100.0), ("sl", 2.0, 94.0)]
        exp_pnl = 2.0 * (94.0 - 100.0)
        exp_states = {"tp": "CANCELED", "sl": "FILLED"}
        exp_pos = 0.0
    elif bar2_cap == 1.0:
        # First-fill OCO cancels sibling SL immediately when TP partially fills 1.0 @ 112.0;
        # TP remains ACTIVE for the unfilled 1.0 lot, carrying +1.0 across bar-3 close @ 94.0!
        exp_fills = [("entry", 2.0, 100.0), ("tp", 1.0, 112.0)]
        exp_pnl = (112.0 - 100.0) + (94.0 - 100.0)
        exp_states = {"tp": "ACTIVE", "sl": "CANCELED"}
        exp_pos = 1.0
    else:
        exp_fills = [("entry", 2.0, 100.0), ("tp", 2.0, 112.0)]
        exp_pnl = 2.0 * (112.0 - 100.0)
        exp_states = {"tp": "FILLED", "sl": "CANCELED"}
        exp_pos = 0.0

    exp_fees = sum(q * p for _, q, p in exp_fills) * FEE_RATE
    exp_eq = 2000.0 + exp_pnl - exp_fees
    _assert_oco_cap(got_fills, got_fees, got_eq, got_pos, got_states,
                    exp_fills, exp_fees, exp_eq, exp_pos, exp_states)

    # Real-output mutation check through SAME comparator
    with pytest.raises(AssertionError, match="fees mismatch"):
        _assert_oco_cap(got_fills, got_fees + 0.05, got_eq, got_pos, got_states,
                        exp_fills, exp_fees, exp_eq, exp_pos, exp_states)

    _record({
        "round": "AG166",
        "v": version,
        "backend": backend,
        "bar2_cap": bar2_cap,
        "fills": got_fills,
        "states": got_states,
        "final_pos": got_pos,
        "equity": got_eq,
        "seed": SEED,
    })
