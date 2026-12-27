"""AG206 independent audit: Short stop-limit with TWO explicit tick paths having
IDENTICAL OHLC and IDENTICAL High-before-Low order, differing ONLY in whether
price returns to the short limit after stop activation! Also tests TP already
passed before entry and SL touched only at exact boundary. Hand-built tick
oracle + V4 vs V5 active-segment comparison (python == rust).

Explicit rule: Two OHLC paths are NOT treated as a profit envelope!

Seed: 20261206.
Route: QuantBTEndpoint.event_driven_chronological (V4 ChronologicalOHLCV1 & V5 CloseIngressOHLCV1, python & rust).

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Hand-built tick oracle separates revisiting vs non-revisiting paths sharing identical OHLC):
  Bar 1 OHLC=(100, 108, 88, 92) (High-before-Low, identical!). Short stop-limit trigger=90, limit=95, qty=2:
    * Path A ticks: [100, 108, 88, 96, 92] -> stop arms at 88, revisits 96>=95 -> fills 2@95!
    * Path B ticks: [100, 108, 88, 94, 92] -> stop arms at 88, max post-trigger=94<95 -> 0 fills!
- H2 (Chronological V4 vs V5 trigger timing, python==rust):
  V4 activates bar-1 command inside bar 1 (trigger bar=1); V5 close-ingress activates it at close
  of bar 1 (trigger bar=2). When revisit bar has high=94 (<limit 95), 0 fills; when high=95 (exact),
  fills short 2@95! (python == rust strictly.)
- H3 (Pre-passed TP before entry + exact-boundary SL + negative comparator check):
  TP=80 passed at bar 1 low=78 BEFORE entry fills -> never fills retroactively!
  SL=105 touched only at exact high=105 on bar 3 -> exits short 2@105, realized = 2*(95-105) = -20.
  Mutating expected equity by +1 fails AssertionError via SAME comparator.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from tests.q12116.test_r3_b_chronology import _command

SEED = 20261206


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _hand_tick_oracle(ticks: list[int], *, trigger: int, limit: int) -> tuple[bool, int | None]:
    armed = False
    for px in ticks:
        if not armed:
            if px <= trigger:
                armed = True
        else:
            if px >= limit:
                return True, limit
    return armed, None


def _compare_result(got_fills, got_eq: float, exp_fills, exp_eq: float):
    assert got_fills == exp_fills, (got_fills, exp_fills)
    assert got_eq == pytest.approx(exp_eq, abs=1e-9), (got_eq, exp_eq)


def test_ag206_h1_two_tick_paths_same_ohlc_high_before_low_oracle():
    path_a = [100, 108, 88, 96, 92]
    path_b = [100, 108, 88, 94, 92]
    assert (path_a[0], max(path_a), min(path_a), path_a[-1]) == (100, 108, 88, 92)
    assert (path_b[0], max(path_b), min(path_b), path_b[-1]) == (100, 108, 88, 92)
    assert path_a.index(108) < path_a.index(88)
    assert path_b.index(108) < path_b.index(88)

    assert _hand_tick_oracle(path_a, trigger=90, limit=95) == (True, 95)
    assert _hand_tick_oracle(path_b, trigger=90, limit=95) == (True, None)
    _record({"round": "AG206", "case": "h1_two_tick_paths_same_ohlc", "path_a": [True, 95], "path_b": [True, None]})


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("revisit_high", [94.0, 95.0])
def test_ag206_h2_h3_short_stoplimit_v4_v5_prepassed_tp_and_exact_sl(version: int, backend: str, revisit_high: float):
    rows = [
        (100.0, 100.0, 100.0, 100.0),         # bar 0: flat
        (100.0, 108.0, 78.0, 92.0),           # bar 1: low 78 passes future TP=80 BEFORE entry (arms V4)
        (92.0, revisit_high, 89.0, 92.0),     # bar 2: arms V5 (low=89<=90), exact limit boundary 95 vs miss 94
    ]
    if revisit_high == 95.0:
        rows.append((92.0, 105.0, 91.0, 100.0))  # bar 3: exact SL boundary 105

    idx = pd.date_range("2026-01-01", periods=len(rows), freq="4h", tz="UTC")
    df = pd.DataFrame(rows, columns=("open", "high", "low", "close"), index=idx).assign(volume=1000.0)
    openings = tuple((idx - pd.Timedelta(hours=4)).asi8.tolist())
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    chron = cls(opening_ns=openings, path="OHLC")

    cmds = [
        _command(
            df, 1, "sl_short",
            side=OrderSide.SELL, kind=OrderType.STOP_LIMIT,
            qty=2.0, trigger_price=90.0, price=95.0, tif=TimeInForce.GTC,
        ),
        _command(
            df, 1, "tp_buy",
            side=OrderSide.BUY, kind=OrderType.LIMIT,
            qty=2.0, price=80.0, reduce_only=True, tif=TimeInForce.GTC,
        ),
    ]
    if revisit_high == 95.0:
        cmds.append(_command(
            df, 2, "sl_buy",
            side=OrderSide.BUY, kind=OrderType.STOP_MARKET,
            qty=2.0, trigger_price=105.0, reduce_only=True, tif=TimeInForce.GTC,
        ))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=chron, input_mode="orders", backend=backend, profile="audit",
        initial_capital=1000.0, leverage=10.0, fee_rate=0.0, slippage_bps=0.0,
        qty_step=1.0, use_funding=False,
    )
    res = ep.simulate(data=df, symbols=["X"], order_commands=tuple(cmds))
    assert res.metadata["native_event_backend_resolved"] == backend

    got_fills = [(f.order_id, f.signed_qty, f.price) for f in res.fills]
    lc = res.metadata["chronology_lifecycle_v1"]
    triggers = lc[lc["event_name"] == "trigger"]["bar"].tolist()
    assert triggers[0] == (1 if version == 4 else 2)

    if revisit_high == 94.0:
        exp_fills, exp_eq = [], 1000.0
    else:
        exp_fills, exp_eq = [("sl_short", -2.0, 95.0), ("sl_buy", 2.0, 105.0)], 980.0

    _compare_result(got_fills, float(res.equity.iloc[-1]), exp_fills, exp_eq)
    with pytest.raises(AssertionError):
        _compare_result(got_fills, float(res.equity.iloc[-1]) + 1.0, exp_fills, exp_eq)

    _record({"round": "AG206", "v": version, "backend": backend, "high": revisit_high, "trig_bar": triggers[0], "fills": got_fills, "eq": float(res.equity.iloc[-1])})
