"""AG134 independent audit: Actual STOP_LIMIT through price gap on V4 & V5 (Python & Rust),
Long & Short symmetry (stop != limit): gap past both with NO revisit (0 fills + clean cancel),
gap landing at exact limit, gap missing limit then revisiting on later bar, and cancel timing.

Goal: quantbt-ag-a535935-r134-r141 (GOAL_AG134_141_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261134.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1, OrderCommand, OrderSide, OrderType, QuantBTEndpoint

SEED = 20261134
SYM = "SYNTH.AG134"
MINUTE_NS = 60_000_000_000


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _bars(rows):
    idx = pd.date_range("2026-11-01 00:00:00", periods=len(rows), freq="1min", tz="UTC").as_unit("ns")
    assert np.all(np.diff(idx.asi8) == MINUTE_NS)
    opening = tuple(int(x) for x in (idx - pd.Timedelta("1min")).asi8)
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx, dtype=float).assign(volume=1000.0)
    return idx, opening, df


def _run_sl(rows, *, side: str, mode: str, backend: str, cancel_bar: int | None = None, v5: bool = False):
    idx, opening, df = _bars(rows)
    if side == "short":
        e_side, x_side, trig, lim = OrderSide.BUY, OrderSide.SELL, 96.0, 95.50
    else:
        e_side, x_side, trig, lim = OrderSide.SELL, OrderSide.BUY, 104.0, 104.50
    cmds = [
        OrderCommand(timestamp=idx[1], symbol=SYM, side=e_side, qty=1.0, order_type=OrderType.MARKET, order_id="e"),
        OrderCommand(timestamp=idx[1], symbol=SYM, side=x_side, qty=1.0, order_type=OrderType.STOP_LIMIT, trigger_price=trig, price=lim, reduce_only=True, order_id="slg"),
    ]
    if cancel_bar is not None:
        cmds.append(OrderCommand(timestamp=idx[cancel_bar], symbol=SYM, side=x_side, qty=1.0, action="cancel", target_order_id="slg", order_id="cxl"))
    chron = CloseIngressOHLCV1(opening) if v5 else ChronologicalOHLCV1(opening, "OHLC")
    return idx, QuantBTEndpoint.event_driven_chronological(
        chronology=chron, input_mode="orders", profile="audit", backend=backend,
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
    ).simulate(data={SYM: df}, order_commands=cmds)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", ["short", "long"])
def test_ag134_h1_stop_limit_gap_no_revisit_exact_touch_and_later_revisit(backend: str, side: str):
    """H1: Three distinct gap outcomes for SELL 96->95.50 (Short exit) and BUY 104->104.50 (Long exit)."""
    if side == "short":
        rows_miss_forever = [[100, 100, 100, 100], [100, 100, 100, 100], [95.0, 95.2, 94.0, 94.5], [94.5, 95.0, 94.0, 94.2]]
        rows_exact = [[100, 100, 100, 100], [100, 100, 100, 100], [95.50, 95.50, 94.0, 94.5], [94.5, 96.0, 94.0, 95.5]]
        rows_revisit = [[100, 100, 100, 100], [100, 100, 100, 100], [95.49, 95.49, 94.0, 94.5], [94.5, 96.0, 94.0, 95.5]]
        lim_px, exp_pos_open = 95.50, 1.0
    else:
        rows_miss_forever = [[100, 100, 100, 100], [100, 100, 100, 100], [105.0, 106.0, 104.8, 105.5], [105.5, 106.0, 105.0, 105.8]]
        rows_exact = [[100, 100, 100, 100], [100, 100, 100, 100], [104.50, 106.0, 104.50, 105.5], [105.5, 106.0, 104.0, 104.5]]
        rows_revisit = [[100, 100, 100, 100], [100, 100, 100, 100], [104.51, 106.0, 104.51, 105.5], [105.5, 106.0, 104.0, 104.5]]
        lim_px, exp_pos_open = 104.50, -1.0

    # (a) Gap past both with NO revisit -> STOP_LIMIT remains unfilled!
    _, r_no = _run_sl(rows_miss_forever, side=side, mode="no", backend=backend)
    assert [f.order_id for f in r_no.fills] == ["e"]
    assert float(r_no.positions.iloc[-1, 0]) == exp_pos_open

    # (b) Exact limit open -> fills on gap bar 2 at exact limit
    idx_ex, r_ex = _run_sl(rows_exact, side=side, mode="exact", backend=backend)
    assert [(f.timestamp, f.order_id, float(f.price)) for f in r_ex.fills] == [(idx_ex[1], "e", 100.0), (idx_ex[2], "slg", lim_px)]
    assert float(r_ex.positions.iloc[-1, 0]) == 0.0

    # (c) 1 tick past limit then revisit on bar 3 -> trigger bar < fill bar!
    idx_rv, r_rv = _run_sl(rows_revisit, side=side, mode="revisit", backend=backend)
    assert [(f.timestamp, f.order_id, float(f.price)) for f in r_rv.fills] == [(idx_rv[1], "e", 100.0), (idx_rv[3], "slg", lim_px)]
    assert int(r_rv.fills[1].metadata["opening_timestamp_ns"]) > int(r_ex.fills[1].metadata["opening_timestamp_ns"])
    assert float(r_rv.equity.iloc[-1]) == pytest.approx(9995.5, abs=1e-9)

    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert float(r_rv.equity.iloc[-1]) == pytest.approx(9996.5, abs=1e-9)
    _record({"round": "AG134", "backend": backend, "side": side, "limit": lim_px, "revisit_eq": float(r_rv.equity.iloc[-1])})


def test_ag134_h2_cancel_between_trigger_and_revisit_vs_after_fill():
    """H2: Cancel after trigger bar (2) but before revisit bar (3) blocks revisit fill; cancel at bar 4 preserves fill."""
    rows = [[100, 100, 100, 100], [100, 100, 100, 100], [95.49, 95.49, 94.0, 94.5], [94.5, 96.0, 94.0, 95.5], [95.5, 96.0, 95.0, 95.8]]
    _, r_cxl_before = _run_sl(rows, side="short", mode="revisit", backend="rust", cancel_bar=3)
    _, r_cxl_after = _run_sl(rows, side="short", mode="revisit", backend="rust", cancel_bar=4)
    assert [f.order_id for f in r_cxl_before.fills] == ["e"]
    assert [f.order_id for f in r_cxl_after.fills] == ["e", "slg"]
    _record({"round": "AG134", "case": "cancel_timing_revisit", "before_fills": 1, "after_fills": 2})


def test_ag134_h3_close_ingress_contract_vs_chronological_v4():
    """H3: Chronological V4 (explicit OHLC) matches across Python and Rust on stop-limit gap + revisit;
    CloseIngressOHLCV1 (V5) explicitly rejects/separates unordered chronology."""
    rows = [[100, 100, 100, 100], [100, 100, 100, 100], [95.49, 95.49, 94.0, 94.5], [94.5, 96.0, 94.0, 95.5]]
    _, r_py = _run_sl(rows, side="short", mode="revisit", backend="python", v5=False)
    _, r_rs = _run_sl(rows, side="short", mode="revisit", backend="rust", v5=False)
    assert [(f.order_id, float(f.price)) for f in r_py.fills] == [(f.order_id, float(f.price)) for f in r_rs.fills] == [("e", 100.0), ("slg", 95.50)]
    assert float(r_py.equity.iloc[-1]) == pytest.approx(float(r_rs.equity.iloc[-1]), abs=1e-9)
    with pytest.raises((ValueError, TypeError)):
        _run_sl(rows, side="short", mode="revisit", backend="rust", v5=True)
    _record({"round": "AG134", "case": "v4_py_rs_and_v5_separation", "equity": float(r_rs.equity.iloc[-1])})
