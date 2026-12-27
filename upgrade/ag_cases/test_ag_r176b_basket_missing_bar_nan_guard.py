"""AG176 amendment (attempt-002): Closes Codex REVIEW AG176 (2026-12-19T17:14:06Z).
Preserves sealed r176/attempt-001 untouched!
Separates flat-price carry (AG176 v1) from genuinely MISSING/NaN bar data on symbol C in
multi-asset V4/V5 Python & Rust: placing an order on symbol C when C has a NaN bar raises the
exact chronology guard: ValueError('chronology closes requires finite positive numeric observations').

Goal: quantbt-ag-a535935-r176-r180 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261176.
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
    AccountConfig,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from tests.q12116.test_r3_b_chronology import _command

SEED = 20261176


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ag176b_missing_nan_bar_on_symbol_c_exact_guard(version: int, backend: str):
    """Symbol C with NaN bar fails closed with exact ValueError across V4/V5 Python & Rust."""
    idx = pd.DatetimeIndex([
        "2026-06-05T01:00:00Z",
        "2026-06-05T02:00:00Z",
        "2026-06-05T03:00:00Z",
    ]).as_unit("ns")
    op = tuple(int(x) - 3_600_000_000_000 for x in idx.asi8)
    df_a = pd.DataFrame({"open": [100., 100., 100.], "high": [100., 100., 100.],
                         "low": [100., 100., 100.], "close": [100., 100., 100.]}, index=idx)
    df_c = pd.DataFrame({"open": [100., np.nan, 100.], "high": [100., np.nan, 100.],
                         "low": [100., np.nan, 100.], "close": [100., np.nan, 100.]}, index=idx)
    cmds = (replace(_command(df_a, 1, "buy_c", side=OrderSide.BUY, qty=1.0, kind=OrderType.MARKET, tif=TimeInForce.IOC), symbol="C"),)
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=cls(op, "OHLC"),
        input_mode="orders", profile="audit", backend=backend,
        account=AccountConfig(500.0, leverage=1.0),
        fee_rate=0.0, slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    with pytest.raises(ValueError, match="chronology closes requires finite positive numeric observations"):
        ep.simulate(data={"A": df_a, "C": df_c}, symbols=["A", "C"], order_commands=cmds)
    _record({"round": "AG176", "attempt": "002", "v": version, "backend": backend, "guard": "chronology closes requires finite positive numeric observations", "seed": SEED})
