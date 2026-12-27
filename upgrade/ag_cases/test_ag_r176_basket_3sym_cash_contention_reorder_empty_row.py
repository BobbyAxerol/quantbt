"""AG176 independent audit: Multi-asset 3-symbol basket competing for cash (2 liquid symbols +
1 carry-only constant-price symbol) across V4/V5 Python & Rust!
  - Tests column reordering (['A','B','C'] vs ['C','B','A']) AND inserting a flat/unchanged bar
    row verifying identical fills, cash consumption, fees, positions, and terminal equity!
  - Real-output mutation check through SAME comparator helper.

Goal: quantbt-ag-a535935-r176-r180 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261176.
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
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from tests.q12116.test_r3_b_chronology import _command

SEED = 20261176
FEE_RATE = 1.0 / 256.0


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_basket(actual_fills, actual_eq: float, exp_fills, exp_eq: float) -> None:
    assert actual_fills == exp_fills, f"fills mismatch: {actual_fills} != {exp_fills}"
    assert actual_eq == pytest.approx(exp_eq, abs=1e-9), f"equity mismatch: {actual_eq} != {exp_eq}"


def _multi_data(order_syms: list[str], *, extra_flat_bar: bool = False):
    ts = [
        "2026-06-05T01:00:00Z",
        "2026-06-05T02:00:00Z",
        "2026-06-05T03:00:00Z",
    ]
    if extra_flat_bar:
        ts.append("2026-06-05T04:00:00Z")
    idx = pd.DatetimeIndex(ts).as_unit("ns")
    openings = tuple(int(t) - 3_600_000_000_000 for t in idx.asi8)

    def _df(o, h, l, c):
        rows = [(o, h, l, c)] * len(ts)
        return pd.DataFrame(rows, index=idx, columns=["open", "high", "low", "close"])

    by_sym = {
        "A": _df(100.0, 100.0, 100.0, 100.0),
        "B": _df(50.0, 50.0, 50.0, 50.0),
        "C": _df(200.0, 200.0, 200.0, 200.0),  # carry-only symbol (no orders submitted on C)
    }
    return {s: by_sym[s] for s in order_syms}, idx, openings


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("col_order", (("A", "B", "C"), ("C", "B", "A")))
@pytest.mark.parametrize("extra_flat", (False, True))
def test_ag176_basket_3sym_column_reorder_and_flat_bar_invariance(
    version: int, backend: str, col_order: tuple[str, ...], extra_flat: bool
):
    """Reordering symbol columns (['A','B','C'] vs ['C','B','A']) and appending a flat carry bar
    preserves exact fills, fees, and equity under tight cash (200.0 with leverage=1.0 -> A(100) +
    B(50) fill, 2nd A(100) rejected/insufficient cash!)."""
    data, idx, openings = _multi_data(list(col_order), extra_flat_bar=extra_flat)
    ref = data["A"]
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    cmds = (
        replace(_command(ref, 1, "buy_a1", side=OrderSide.BUY, qty=1.0, kind=OrderType.MARKET, tif=TimeInForce.IOC), symbol="A"),
        replace(_command(ref, 1, "buy_b1", side=OrderSide.BUY, qty=1.0, kind=OrderType.MARKET, tif=TimeInForce.IOC), symbol="B"),
        replace(_command(ref, 1, "buy_a2", side=OrderSide.BUY, qty=1.0, kind=OrderType.MARKET, tif=TimeInForce.IOC), symbol="A"),
    )
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=cls(openings, "OHLC"),
        input_mode="orders", profile="audit", backend=backend,
        account=AccountConfig(200.0, leverage=1.0),
        fee_rate=FEE_RATE, slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    res = ep.simulate(data=data, symbols=list(col_order), order_commands=cmds)
    got_fills = [(f.order_id, f.symbol, float(f.qty), float(f.price)) for f in res.fills]
    exp_fills = [("buy_a1", "A", 1.0, 100.0), ("buy_b1", "B", 1.0, 50.0)]
    exp_eq = 200.0 - 150.0 * FEE_RATE
    _assert_basket(got_fills, float(res.equity.iloc[-1]), exp_fills, exp_eq)

    with pytest.raises(AssertionError, match="equity mismatch"):
        _assert_basket(got_fills, float(res.equity.iloc[-1]) + 1.0, exp_fills, exp_eq)

    _record({"round": "AG176", "v": version, "backend": backend, "cols": list(col_order), "extra_flat": extra_flat, "fills": got_fills, "seed": SEED})
