"""AG148 independent audit: GTD expiry with session gaps & distinct open/close clocks across
V4 (ChronologicalOHLCV1) and V5 (CloseIngressOHLCV1), Python & Rust.
After partial stop-limit fill (2/4 @ 95.0), tests 3 exact expiry boundaries with OCO sibling:
  - bar-2 close (idx[2]): remaining 2.0 expire at bar 2 close (EXPIRED, fill=2.0)
  - bar-3 open after 4h gap (opening_ns[3]): remaining 2.0 expire BEFORE bar-3 improved reopen
  - bar-3 close (idx[3]) with improved reopen 98.0 > limit 95.0: remaining 2.0 fill @ 98.0 (retires sibling)
Also tests off-boundary GTD guard (+/-1s -> ValueError).

Goal: quantbt-ag-a535935-r148-r153 (GOAL_AG148_153_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261148.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.candle_capacity import CandleFillCapacityV1
from tests.q12116.test_r3_b_chronology import _command, _commands

SEED = 20261148


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_exec_summary(actual_fills, actual_eq: float, expected_fills, expected_eq: float) -> None:
    """Shared comparator for real output and mutated real output."""
    assert actual_fills == expected_fills, f"fills mismatch: {actual_fills} != {expected_fills}"
    assert actual_eq == pytest.approx(expected_eq, abs=1e-10), f"equity mismatch: {actual_eq} != {expected_eq}"


def _gap_frame_and_openings():
    """4 bars with a 4-hour session gap between bar 1->2 and bar 2->3 so opening_ns[k] > idx[k-1]."""
    idx = pd.DatetimeIndex([
        "2026-05-01T01:00:00Z",
        "2026-05-01T02:00:00Z",
        "2026-05-01T07:00:00Z",  # 4h gap after bar 1 close!
        "2026-05-01T12:00:00Z",  # 4h gap after bar 2 close!
    ]).as_unit("ns")
    openings = tuple(int(t) - 3_600_000_000_000 for t in idx.asi8)
    frame = pd.DataFrame(
        {
            "open":  [100.0, 100.0,  95.0,  98.0],  # bar 2 opens at 95 (triggers 96, hits limit 95); bar 3 reopens improved 98!
            "high":  [100.0, 100.0,  97.0, 100.0],
            "low":   [100.0, 100.0,  94.0,  97.0],
            "close": [100.0, 100.0,  95.0,  99.0],
        },
        index=idx,
    )
    return frame, openings


def _run_gtd(frame, openings, orders, version: int, backend: str, *, capacity=(0, 4, 2, 4), fee: float = 0.0):
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    cap = CandleFillCapacityV1(tuple((float(q),) for q in capacity))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=cls(openings, "OHLC", fill_capacity=cap),
        input_mode="orders", profile="audit", backend=backend,
        account=AccountConfig(2000.0, leverage=5.0),
        fee_rate=fee, slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    return ep.simulate(data=frame, symbols=["X"], order_commands=orders)


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("boundary_kind", ("bar2_close", "bar3_open_gap", "bar3_close_improve"))
def test_ag148_h1_gtd_partial_stoplimit_oco_across_session_gaps(version: int, backend: str, boundary_kind: str):
    """H1: After partial stop-limit fill (2/4 @ 95.0 on bar 2 cap=2), GTD expiry at bar2_close or
    bar3_open_gap expires remaining 2.0 before bar-3 improved reopen 98.0; expiry at bar3_close fills
    remaining 2.0 at improved reopen 98.0 (NOT 95.0) and retires OCO sibling tp_oco."""
    frame, openings = _gap_frame_and_openings()
    idx = frame.index
    if boundary_kind == "bar2_close":
        exp_ts = idx[2]
    elif boundary_kind == "bar3_open_gap":
        exp_ts = pd.Timestamp(openings[3], unit="ns", tz="UTC")
    else:
        exp_ts = idx[3]

    orders = (
        _command(frame, 1, "entry", side=OrderSide.BUY, qty=4.0),
        _command(frame, 1, "sl_gtd", side=OrderSide.SELL, qty=4.0, kind=OrderType.STOP_LIMIT,
                 trigger_price=96.0, price=95.0, reduce_only=True, oco_group_id="gtd_oco",
                 tif=TimeInForce.GTD, expires_at=exp_ts),
        _command(frame, 1, "tp_oco", side=OrderSide.SELL, qty=4.0, kind=OrderType.LIMIT,
                 price=112.0, reduce_only=True, oco_group_id="gtd_oco"),
    )
    out = _run_gtd(frame, openings, orders, version, backend, fee=1 / 256)
    got = [(f.order_id, float(f.qty), float(f.price)) for f in out.fills]
    states = _commands(out)
    fee_rate = 1 / 256

    if boundary_kind in ("bar2_close", "bar3_open_gap"):
        expected = [("entry", 4.0, 100.0), ("sl_gtd", 2.0, 95.0)]
        exp_fees = sum(q * p for _, q, p in expected) * fee_rate
        # 2 lots closed @ 95 (-10), 2 lots still open marked @ bar-3 close=99 (-2)
        exp_eq = 2000.0 - 10.0 - 2.0 - exp_fees
        _assert_exec_summary(got, float(out.equity.iloc[-1]), expected, exp_eq)
        assert states.loc["sl_gtd", "lifecycle_order_status"] == "EXPIRED"
        assert float(states.loc["sl_gtd", "fill_qty"]) == 2.0
        exp_events = out.metadata["chronology_lifecycle_v1"].query("event_name == 'expire' and order_id == 'sl_gtd'")
        assert len(exp_events) == 1
        want_phase = "CLOSE" if boundary_kind == "bar2_close" else "OPEN"
        assert str(exp_events.iloc[0]["phase"]) == want_phase
        assert float(out.positions.iloc[-1, 0]) == 2.0
    else:
        expected = [("entry", 4.0, 100.0), ("sl_gtd", 2.0, 95.0), ("sl_gtd", 2.0, 98.0)]
        exp_fees = sum(q * p for _, q, p in expected) * fee_rate
        # 2 lots @ 95 (-10) + 2 lots @ improved reopen 98 (-4) = -14 realized, flat!
        exp_eq = 2000.0 - 14.0 - exp_fees
        _assert_exec_summary(got, float(out.equity.iloc[-1]), expected, exp_eq)
        assert float(out.positions.iloc[-1, 0]) == 0.0
        assert states.loc["tp_oco", "lifecycle_order_status"] == "CANCELED"
        # Real-output mutation check: claiming 95.0 instead of improved 98.0 MUST fail comparator!
        mut = list(got)
        mut[-1] = ("sl_gtd", 2.0, 95.0)
        with pytest.raises(AssertionError, match="fills mismatch"):
            _assert_exec_summary(mut, float(out.equity.iloc[-1]), expected, exp_eq)

    _record({
        "round": "AG148", "v": version, "backend": backend, "boundary": boundary_kind,
        "fills": got, "sl_status": str(states.loc["sl_gtd", "lifecycle_order_status"]),
        "tp_status": str(states.loc["tp_oco", "lifecycle_order_status"]),
        "eq": float(out.equity.iloc[-1]),
    })


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("delta_s", (-1, 1))
def test_ag148_h2_off_boundary_gtd_expiry_rejected_explicitly(version: int, delta_s: int):
    """H2: GTD expires_at off an explicit opening/closing boundary fails closed with ValueError."""
    frame, openings = _gap_frame_and_openings()
    bad_ts = frame.index[2] + pd.Timedelta(seconds=delta_s)
    orders = (
        _command(frame, 1, "entry", side=OrderSide.BUY, qty=2.0),
        _command(frame, 1, "sl_bad", side=OrderSide.SELL, qty=2.0, kind=OrderType.STOP_LIMIT,
                 trigger_price=96.0, price=95.0, reduce_only=True,
                 tif=TimeInForce.GTD, expires_at=bad_ts),
    )
    with pytest.raises(ValueError, match="explicit opening or closing boundary"):
        _run_gtd(frame, openings, orders, version, "rust")
    _record({"round": "AG148", "case": "h2_off_boundary_guard", "v": version, "delta_s": delta_s, "refused": True})
